
import os
import socket
import threading
import json
import argparse
import time
import random

from datetime import datetime, timezone

import psycopg

from comun.protocolo import (
    crear_mensaje,
    enviar_tcp,
    recibir_tcp,
    preparar_udp,
    recibir_udp
)


# =====================================================
# 1. CONFIGURACIÓN INICIAL
# =====================================================

zonas = {
    "A": {
        "capacidad": 80,
        "ocupados": 0,
        "bloqueada": False,
        "vehiculos": set()
    },
    "B": {
        "capacidad": 150,
        "ocupados": 0,
        "bloqueada": False,
        "vehiculos": set()
    },
    "C": {
        "capacidad": 40,
        "ocupados": 0,
        "bloqueada": False,
        "vehiculos": set()
    }
}

bloqueo = threading.Lock()
garitas = {}
paneles = set()

secuencia = 0
servidor_activo = True

socket_udp_servidor = None
socket_tcp_servidor = None

probabilidad_perdida = 0.0

INTERVALO_LATIDO = 2
TOLERANCIA_LATIDOS = 3

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://parkups:parkups@db:5432/parkups"
)


# =====================================================
# 2. CONEXIÓN Y REGISTRO EN POSTGRESQL
# =====================================================

def obtener_conexion_db():
    """Abre una conexión con PostgreSQL."""

    return psycopg.connect(DATABASE_URL)


def registrar_evento_db(evento, resultado, motivo):
    """Registra en PostgreSQL un evento aceptado o rechazado."""

    try:
        with obtener_conexion_db() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO eventos
                    (garita, zona, movimiento, placa, resultado, motivo)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        evento.get("garita"),
                        evento.get("zona"),
                        evento.get("mov"),
                        evento.get("placa"),
                        resultado,
                        motivo
                    )
                )

        print(
            f"[BD] Evento registrado: "
            f"{resultado} - {motivo}"
        )

    except psycopg.Error as error:
        print(f"[BD] Error registrando evento: {error}")
        raise


def consultar_historial_db(cantidad):
    """Consulta los últimos eventos almacenados en PostgreSQL."""

    try:
        with obtener_conexion_db() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT garita, zona, movimiento, placa,
                           fecha, resultado, motivo
                    FROM eventos
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (cantidad,)
                )

                filas = cursor.fetchall()

        registros = []

        for fila in reversed(filas):
            registros.append({
                "garita": fila[0],
                "zona": fila[1],
                "mov": fila[2],
                "placa": fila[3],
                "fecha": fila[4].isoformat() if fila[4] else None,
                "resultado": fila[5],
                "motivo": fila[6]
            })

        return registros

    except psycopg.Error as error:
        print(f"[BD] Error consultando historial: {error}")
        raise


# =====================================================
# 3. PROCESAMIENTO DE EVENTOS
# =====================================================

def procesar_evento(evento):
    """Valida, procesa y registra entradas y salidas."""

    zona_id = evento.get("zona")
    movimiento = evento.get("mov")
    placa = evento.get("placa")
    garita_id = evento.get("garita")

    if (
        zona_id not in zonas
        or movimiento not in ("ENTRADA", "SALIDA")
        or not placa
        or not garita_id
    ):
        registrar_evento_db(
            evento, "RECHAZADO", "DATOS_INVALIDOS"
        )
        return crear_mensaje(
            "ERROR",
            motivo="DATOS_INVALIDOS"
        )

    with bloqueo:
        zona = zonas[zona_id]

        if movimiento == "ENTRADA":

            if zona["bloqueada"]:
                registrar_evento_db(
                    evento, "RECHAZADO", "ZONA_BLOQUEADA"
                )
                return crear_mensaje(
                    "NACK",
                    motivo="ZONA_BLOQUEADA",
                    zona=zona_id
                )

            if zona["ocupados"] >= zona["capacidad"]:
                registrar_evento_db(
                    evento, "RECHAZADO", "ZONA_LLENA"
                )
                return crear_mensaje(
                    "NACK",
                    motivo="ZONA_LLENA",
                    zona=zona_id,
                    libres=0
                )

            if placa in zona["vehiculos"]:
                registrar_evento_db(
                    evento, "RECHAZADO",
                    "VEHICULO_YA_REGISTRADO"
                )
                return crear_mensaje(
                    "NACK",
                    motivo="VEHICULO_YA_REGISTRADO",
                    zona=zona_id
                )

            zona["vehiculos"].add(placa)
            zona["ocupados"] += 1

        else:

            if placa not in zona["vehiculos"]:
                registrar_evento_db(
                    evento, "RECHAZADO",
                    "SALIDA_SIN_ENTRADA_PREVIA"
                )
                return crear_mensaje(
                    "NACK",
                    motivo="SALIDA_SIN_ENTRADA_PREVIA",
                    zona=zona_id
                )

            zona["vehiculos"].remove(placa)
            zona["ocupados"] -= 1

        registro = {
            "garita": garita_id,
            "zona": zona_id,
            "mov": movimiento,
            "placa": placa,
            "fecha": datetime.now(timezone.utc).isoformat()
        }

        registrar_evento_db(
            evento, "ACEPTADO", "EVENTO_ACEPTADO"
        )

        respuesta = crear_mensaje(
            "ACK",
            motivo="EVENTO_ACEPTADO",
            zona=zona_id,
            movimiento=movimiento,
            ocupados=zona["ocupados"],
            libres=zona["capacidad"] - zona["ocupados"]
        )

    publicar_estado()
    return respuesta


# =====================================================
# 4. ATENCIÓN DE CLIENTES TCP
# =====================================================

def atender_cliente_tcp(cliente, direccion):
    """Atiende mensajes TCP enviados por las garitas."""

    print(f"[TCP] Cliente conectado: {direccion}")

    try:
        while servidor_activo:
            try:
                mensaje = recibir_tcp(cliente)

                if mensaje.get("tipo") != "EVENTO":
                    respuesta = crear_mensaje(
                        "ERROR",
                        motivo="TIPO_DE_MENSAJE_NO_VALIDO"
                    )
                else:
                    respuesta = procesar_evento(mensaje)

                enviar_tcp(cliente, respuesta)

                print(f"[TCP] Recibido: {mensaje}")
                print(f"[TCP] Respuesta: {respuesta}")

            except (ConnectionError, OSError):
                print(f"[TCP] Cliente desconectado: {direccion}")
                break

            except (ValueError, json.JSONDecodeError) as error:
                print(f"[TCP] Mensaje inválido: {error}")

                try:
                    enviar_tcp(
                        cliente,
                        crear_mensaje(
                            "ERROR",
                            motivo="MENSAJE_INVALIDO"
                        )
                    )
                except OSError:
                    break

            except psycopg.Error as error:
                print(f"[BD] No se pudo procesar el evento: {error}")
                try:
                    enviar_tcp(
                        cliente,
                        crear_mensaje(
                            "ERROR",
                            motivo="ERROR_BASE_DATOS"
                        )
                    )
                except OSError:
                    break

    finally:
        cliente.close()
        print(f"[TCP] Conexión finalizada: {direccion}")


# =====================================================
# 5. SERVIDOR TCP DE EVENTOS
# =====================================================

def iniciar_servidor_tcp(host, puerto):
    """Inicia el servidor TCP de eventos."""

    global socket_tcp_servidor

    servidor = socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    )

    servidor.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1
    )

    servidor.bind((host, puerto))
    servidor.listen()
    servidor.settimeout(1)

    socket_tcp_servidor = servidor

    print(f"[TCP] Servidor escuchando en {host}:{puerto}")

    try:
        while servidor_activo:
            try:
                cliente, direccion = servidor.accept()

                hilo = threading.Thread(
                    target=atender_cliente_tcp,
                    args=(cliente, direccion),
                    daemon=True
                )
                hilo.start()

            except socket.timeout:
                continue

    except OSError as error:
        if servidor_activo:
            print(f"[TCP] Error: {error}")

    finally:
        servidor.close()
        print("[TCP] Servidor detenido")


# =====================================================
# 6. PROCESAMIENTO DE COMANDOS ADMINISTRATIVOS
# =====================================================

def procesar_comando_admin(mensaje):

    comando = mensaje.get("comando")
    zona_id = mensaje.get("zona")

    if comando == "CONSULTAR":

        with bloqueo:
            if zona_id:
                if zona_id not in zonas:
                    return crear_mensaje(
                        "NACK",
                        motivo="ZONA_NO_EXISTE"
                    )

                datos = zonas[zona_id]

                resultado = {
                    zona_id: {
                        "capacidad": datos["capacidad"],
                        "ocupados": datos["ocupados"],
                        "libres": (
                            datos["capacidad"] - datos["ocupados"]
                        ),
                        "bloqueada": datos["bloqueada"]
                    }
                }

            else:
                resultado = {
                    nombre: {
                        "capacidad": datos["capacidad"],
                        "ocupados": datos["ocupados"],
                        "libres": (
                            datos["capacidad"] - datos["ocupados"]
                        ),
                        "bloqueada": datos["bloqueada"]
                    }
                    for nombre, datos in zonas.items()
                }

        return crear_mensaje("ACK", zonas=resultado)

    elif comando == "CAPACIDAD":

        nueva_capacidad = mensaje.get("capacidad")

        if zona_id not in zonas:
            return crear_mensaje("NACK", motivo="ZONA_NO_EXISTE")

        if (
            not isinstance(nueva_capacidad, int)
            or isinstance(nueva_capacidad, bool)
            or nueva_capacidad < 0
        ):
            return crear_mensaje("NACK", motivo="CAPACIDAD_INVALIDA")

        with bloqueo:
            zona = zonas[zona_id]

            if nueva_capacidad < zona["ocupados"]:
                return crear_mensaje(
                    "NACK",
                    motivo="CAPACIDAD_MENOR_A_OCUPACION",
                    ocupados=zona["ocupados"]
                )

            zona["capacidad"] = nueva_capacidad

        publicar_estado()

        return crear_mensaje(
            "ACK",
            motivo="CAPACIDAD_ACTUALIZADA",
            zona=zona_id,
            capacidad=nueva_capacidad
        )

    elif comando in ("BLOQUEAR", "DESBLOQUEAR"):

        if zona_id not in zonas:
            return crear_mensaje("NACK", motivo="ZONA_NO_EXISTE")

        with bloqueo:
            zonas[zona_id]["bloqueada"] = (
                comando == "BLOQUEAR"
            )

        publicar_estado()

        return crear_mensaje(
            "ACK",
            motivo="ESTADO_ZONA_ACTUALIZADO",
            zona=zona_id,
            bloqueada=(comando == "BLOQUEAR")
        )

    elif comando == "HISTORIAL":

        cantidad = mensaje.get("cantidad", 10)

        if (
            not isinstance(cantidad, int)
            or isinstance(cantidad, bool)
            or cantidad < 1
        ):
            return crear_mensaje("NACK", motivo="CANTIDAD_INVALIDA")

        registros = consultar_historial_db(cantidad)

        return crear_mensaje(
            "ACK",
            motivo="HISTORIAL_CONSULTADO",
            registros=registros
        )

    return crear_mensaje(
        "ERROR",
        motivo="COMANDO_NO_RECONOCIDO"
    )


# =====================================================
# 7. ATENCIÓN DE CLIENTES ADMINISTRATIVOS
# =====================================================

def atender_cliente_admin(cliente, direccion):

    print(f"[ADMIN] Cliente conectado: {direccion}")

    try:
        while servidor_activo:
            try:
                mensaje = recibir_tcp(cliente)

                if mensaje.get("tipo") != "ADMIN":
                    respuesta = crear_mensaje(
                        "ERROR",
                        motivo="TIPO_DE_MENSAJE_NO_VALIDO"
                    )
                else:
                    respuesta = procesar_comando_admin(mensaje)

                enviar_tcp(cliente, respuesta)

                print(f"[ADMIN] Solicitud: {mensaje}")
                print(f"[ADMIN] Respuesta: {respuesta}")

            except (ConnectionError, OSError):
                break

            except (ValueError, json.JSONDecodeError) as error:
                print(f"[ADMIN] Mensaje inválido: {error}")
                break

            except psycopg.Error as error:
                print(f"[BD] Error en consulta administrativa: {error}")
                try:
                    enviar_tcp(
                        cliente,
                        crear_mensaje(
                            "ERROR",
                            motivo="ERROR_BASE_DATOS"
                        )
                    )
                except OSError:
                    break

    finally:
        cliente.close()
        print(f"[ADMIN] Conexión finalizada: {direccion}")


# =====================================================
# 8. SERVIDOR TCP ADMINISTRATIVO
# =====================================================

def iniciar_servidor_admin(host, puerto):

    servidor = socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    )

    servidor.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1
    )

    servidor.bind((host, puerto))
    servidor.listen()
    servidor.settimeout(1)

    print(f"[ADMIN] Servidor escuchando en {host}:{puerto}")

    try:
        while servidor_activo:
            try:
                cliente, direccion = servidor.accept()

                hilo = threading.Thread(
                    target=atender_cliente_admin,
                    args=(cliente, direccion),
                    daemon=True
                )
                hilo.start()

            except socket.timeout:
                continue

    finally:
        servidor.close()
        print("[ADMIN] Servidor administrativo detenido")


# =====================================================
# 9. PUBLICAR ESTADOS A LOS PANELES
# =====================================================

def publicar_estado():
    """Envía el estado actual a los paneles suscritos."""

    global secuencia

    if socket_udp_servidor is None:
        return

    with bloqueo:
        secuencia += 1

        estado = crear_mensaje(
            "ESTADO",
            seq=secuencia,

            zonas={
                nombre: {
                    "capacidad": datos["capacidad"],
                    "ocupados": datos["ocupados"],
                    "libres": (
                        datos["capacidad"] - datos["ocupados"]
                    ),
                    "bloqueada": datos["bloqueada"]
                }
                for nombre, datos in zonas.items()
            },

            garitas={
                nombre: datos["estado"]
                for nombre, datos in garitas.items()
            }
        )

        destinatarios = list(paneles)

    datos_udp = preparar_udp(estado)

    for direccion in destinatarios:

        if random.random() < probabilidad_perdida:
            print(f"[UDP] ESTADO descartado para {direccion}")
            continue

        try:
            socket_udp_servidor.sendto(
                datos_udp,
                direccion
            )

        except OSError as error:
            print(f"[UDP] Error enviando estado: {error}")


# =====================================================
# 10. RECEPCIÓN DE MENSAJES UDP
# =====================================================

def iniciar_servidor_udp(host, puerto):
    """Recibe latidos de garitas y suscripciones de paneles."""

    global socket_udp_servidor

    servidor_udp = socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM
    )

    servidor_udp.bind((host, puerto))
    servidor_udp.settimeout(1)

    socket_udp_servidor = servidor_udp

    print(f"[UDP] Servidor escuchando en {host}:{puerto}")

    try:
        while servidor_activo:

            try:
                datos, direccion = servidor_udp.recvfrom(4096)

            except socket.timeout:
                continue

            try:
                mensaje = recibir_udp(datos)
                tipo = mensaje.get("tipo")

                if tipo == "LATIDO":

                    garita_id = mensaje.get("garita")
                    zona_id = mensaje.get("zona")

                    if not garita_id or zona_id not in zonas:
                        print("[UDP] Latido inválido")
                        continue

                    with bloqueo:
                        estado_anterior = garitas.get(
                            garita_id, {}
                        ).get("estado")

                        garitas[garita_id] = {
                            "zona": zona_id,
                            "ultima_vez": time.time(),
                            "estado": "ACTIVA"
                        }

                    print(f"[UDP] Latido recibido de {garita_id}")

                    if estado_anterior == "INACTIVA":
                        print(
                            f"[UDP] {garita_id} volvió a estar ACTIVA"
                        )
                        publicar_estado()

                elif tipo == "SUSCRIBIR":

                    with bloqueo:
                        paneles.add(direccion)

                    print(f"[UDP] Panel suscrito: {direccion}")
                    publicar_estado()

                else:
                    print(f"[UDP] Mensaje desconocido: {tipo}")

            except (ValueError, json.JSONDecodeError) as error:
                print(f"[UDP] Mensaje inválido: {error}")

    except OSError as error:
        if servidor_activo:
            print(f"[UDP] Error: {error}")

    finally:
        servidor_udp.close()
        print("[UDP] Servidor detenido")


# =====================================================
# 11. DETECCIÓN DE GARITAS INACTIVAS
# =====================================================

def detectar_garitas_inactivas():

    while servidor_activo:

        time.sleep(INTERVALO_LATIDO)

        ahora = time.time()
        hubo_cambios = False

        with bloqueo:
            for datos in garitas.values():

                tiempo_sin_latido = (
                    ahora - datos["ultima_vez"]
                )

                if tiempo_sin_latido > (
                    INTERVALO_LATIDO * TOLERANCIA_LATIDOS
                ):

                    if datos["estado"] != "INACTIVA":

                        datos["estado"] = "INACTIVA"
                        hubo_cambios = True

                        print("[UDP] Una garita pasó a INACTIVA")

        if hubo_cambios:
            publicar_estado()


# =====================================================
# 12. INICIO GENERAL DEL SERVIDOR
# =====================================================

def main():

    global servidor_activo
    global probabilidad_perdida

    parser = argparse.ArgumentParser(
        description="Servidor central ParkUPS"
    )

    parser.add_argument(
        "--host",
        default=os.getenv("HOST", "0.0.0.0")
    )

    parser.add_argument(
        "--port-tcp",
        type=int,
        default=int(os.getenv("PORT_TCP", "5000"))
    )

    parser.add_argument(
        "--port-admin",
        type=int,
        default=int(os.getenv("PORT_ADMIN", "5003"))
    )

    parser.add_argument(
        "--port-udp",
        type=int,
        default=int(os.getenv("PORT_UDP", "5002"))
    )

    parser.add_argument(
        "--perdida",
        type=float,
        default=float(os.getenv("PERDIDA", "0.0"))
    )

    args = parser.parse_args()

    if not 0 <= args.perdida <= 1:
        parser.error("--perdida debe estar entre 0 y 1")

    probabilidad_perdida = args.perdida

    print("===================================")
    print("       SERVIDOR CENTRAL PARKUPS")
    print("===================================")
    print(f"TCP: {args.host}:{args.port_tcp}")
    print(f"UDP: {args.host}:{args.port_udp}")
    print(f"ADMIN: {args.host}:{args.port_admin}")
    print(f"Pérdida UDP: {probabilidad_perdida}")
    print("===================================")

    # Comprobar conexión con PostgreSQL antes de iniciar.
    try:
        with obtener_conexion_db() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute("SELECT 1")

        print("[BD] Conexión con PostgreSQL establecida.")

    except psycopg.Error as error:
        print(f"[BD] No se pudo conectar con PostgreSQL: {error}")
        raise SystemExit(1)

    hilo_udp = threading.Thread(
        target=iniciar_servidor_udp,
        args=(args.host, args.port_udp),
        daemon=True
    )

    hilo_tcp = threading.Thread(
        target=iniciar_servidor_tcp,
        args=(args.host, args.port_tcp),
        daemon=True
    )

    hilo_admin = threading.Thread(
        target=iniciar_servidor_admin,
        args=(args.host, args.port_admin),
        daemon=True
    )

    hilo_inactividad = threading.Thread(
        target=detectar_garitas_inactivas,
        daemon=True
    )

    hilo_udp.start()
    hilo_tcp.start()
    hilo_inactividad.start()
    hilo_admin.start()

    try:
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n[INFO] Deteniendo servidor ParkUPS...")

    finally:
        servidor_activo = False

        if socket_udp_servidor:
            socket_udp_servidor.close()

        if socket_tcp_servidor:
            socket_tcp_servidor.close()

        print("[INFO] Servidor detenido correctamente")


if __name__ == "__main__":
    main()
