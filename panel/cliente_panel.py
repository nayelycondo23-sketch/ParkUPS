
import os
import socket
import time

from comun.protocolo import (
    crear_mensaje,
    preparar_udp,
    recibir_udp,
)


def mostrar_estado(estado):
    print("\n========== ESTADO PARKUPS ==========")

    if isinstance(estado, dict):
        print(f"Secuencia: {estado.get("seq", "N/D")}")

        zonas = estado.get("zonas", {})
        print("\nZonas:")

        if isinstance(zonas, dict):
            for nombre, datos in zonas.items():
                print(f"  {nombre}: {datos}")
        else:
            print(f"  {zonas}")

        garitas = estado.get("garitas", {})
        print("\nGaritas:")

        if isinstance(garitas, dict):
            for nombre, datos in garitas.items():
                print(f"  {nombre}: {datos}")
        else:
            print(f"  {garitas}")
    else:
        print(estado)

    print("====================================\n")


def iniciar_panel(host, puerto):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", 0))
    sock.settimeout(10)

    secuencia_anterior = None

    print("PANEL PARKUPS")
    print(f"Servidor central: {host}:{puerto}")
    print("Esperando actualizaciones UDP...\n")

    def suscribir():
        mensaje = crear_mensaje("SUSCRIBIR")
        datos = preparar_udp(mensaje)
        sock.sendto(datos, (host, puerto))

        print("[PANEL] Solicitud de suscripción enviada.")

    try:
        suscribir()

        while True:
            try:
                datos, direccion = sock.recvfrom(65535)
                mensaje = recibir_udp(datos)

                tipo = mensaje.get("tipo")
                contenido = mensaje.get("datos", mensaje)

                if tipo == "ESTADO":
                    if isinstance(contenido, dict):
                        secuencia = contenido.get("seq")

                        if (
                            secuencia is not None
                            and secuencia_anterior is not None
                            and secuencia > secuencia_anterior + 1
                        ):
                            perdidos = (
                                secuencia - secuencia_anterior - 1
                            )
                            print(
                                f"[PANEL] Paquetes perdidos: {perdidos}"
                            )

                        if secuencia is not None:
                            secuencia_anterior = secuencia

                    mostrar_estado(contenido)

                else:
                    print(f"[PANEL] Mensaje recibido: {mensaje}")

            except socket.timeout:
                print(
                    "[PANEL] No se recibieron actualizaciones. "
                    "Renovando suscripción..."
                )

                try:
                    suscribir()
                except OSError as error:
                    print(
                        f"[PANEL] No se pudo renovar la suscripción: "
                        f"{error}"
                    )

            except (OSError, ValueError) as error:
                print(f"[PANEL] Error de recepción: {error}")
                time.sleep(2)

                try:
                    suscribir()
                except OSError as error_envio:
                    print(
                        f"[PANEL] Error al volver a suscribirse: "
                        f"{error_envio}"
                    )

    except KeyboardInterrupt:
        print("\n[PANEL] Cerrando panel...")

    finally:
        sock.close()


def main():
    host = os.getenv("CENTRAL_HOST", "127.0.0.1")
    puerto = int(os.getenv("PORT_UDP", "5002"))

    iniciar_panel(host, puerto)


if __name__ == "__main__":
    main()
