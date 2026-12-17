
import json
import socket
import struct


# Tipos de mensajes utilizados en ParkUPS
TIPOS_MENSAJE = [
    "EVENTO",
    "ACK",
    "NACK",
    "ERROR",
    "LATIDO",
    "SUSCRIBIR",
    "ESTADO",
    "ADMIN"
]


def crear_mensaje(tipo, **datos):
    """Construye un mensaje con formato JSON."""

    if tipo not in TIPOS_MENSAJE:
        raise ValueError("Tipo de mensaje no válido")

    mensaje = {
        "tipo": tipo,
        **datos
    }

    return mensaje


def codificar_mensaje(mensaje):
    """Convierte un mensaje a bytes JSON."""

    return json.dumps(
        mensaje,
        ensure_ascii=False
    ).encode("utf-8")


def decodificar_mensaje(datos):
    """Convierte bytes JSON a un diccionario."""

    mensaje = json.loads(datos.decode("utf-8"))

    if not isinstance(mensaje, dict):
        raise ValueError("El mensaje debe ser un objeto JSON")

    if mensaje.get("tipo") not in TIPOS_MENSAJE:
        raise ValueError("Tipo de mensaje desconocido")

    return mensaje


def recibir_bytes(sock, cantidad):
    """Recibe exactamente la cantidad de bytes solicitada."""

    datos = bytearray()

    while len(datos) < cantidad:
        bloque = sock.recv(cantidad - len(datos))

        if not bloque:
            raise ConnectionError("Conexión cerrada")

        datos.extend(bloque)

    return bytes(datos)


def enviar_tcp(sock, mensaje):
    """Envía un mensaje TCP con prefijo de longitud de 4 bytes."""

    datos = codificar_mensaje(mensaje)

    encabezado = struct.pack("!I", len(datos))

    sock.sendall(encabezado + datos)


def recibir_tcp(sock):
    """Recibe un mensaje TCP respetando su delimitación."""

    encabezado = recibir_bytes(sock, 4)

    longitud = struct.unpack("!I", encabezado)[0]

    if longitud == 0:
        raise ValueError("Mensaje vacío")

    datos = recibir_bytes(sock, longitud)

    return decodificar_mensaje(datos)


def preparar_udp(mensaje):
    """Prepara un mensaje JSON para enviarlo mediante UDP."""

    return codificar_mensaje(mensaje)


def recibir_udp(datos):
    """Decodifica un mensaje recibido mediante UDP."""

    return decodificar_mensaje(datos)
