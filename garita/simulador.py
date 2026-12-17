
import argparse
import os
import random
import socket
import threading
import time
from datetime import datetime

from comun.protocolo import (
    crear_mensaje,
    enviar_tcp,
    preparar_udp,
    recibir_tcp
)


def generar_placa():
    letras = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    numeros = "0123456789"

    return (
        "".join(random.choices(letras, k=3))
        + "-"
        + "".join(random.choices(numeros, k=3))
    )


def enviar_latidos(host, puerto_udp, garita, zona, detener):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    while not detener.is_set():
        mensaje = crear_mensaje(
            "LATIDO",
            garita=garita,
            zona=zona,
            fecha=datetime.now().isoformat(),
        )

        try:
            datos = preparar_udp(mensaje)
            sock.sendto(datos, (host, puerto_udp))

        except OSError as error:
            print(f"[{garita}] Error enviando latido: {error}")

        detener.wait(2)

    sock.close()


def conectar_servidor(host, puerto_tcp):
    intentos = 0

    while True:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        try:
            sock.connect((host, puerto_tcp))

            print(
                f"[GARITA] Conectada al servidor "
                f"{host}:{puerto_tcp}"
            )

            return sock

        except OSError as error:
            intentos += 1
            espera = min(intentos * 2, 10)

            print(
                f"[GARITA] No se pudo conectar "
                f"({error}). Nuevo intento en {espera}s."
            )

            sock.close()
            time.sleep(espera)


def ejecutar_garita(
    host,
    puerto_tcp,
    puerto_udp,
    garita,
    zona,
    tasa,
):
    detener = threading.Event()

    hilo_latidos = threading.Thread(
        target=enviar_latidos,
        args=(host, puerto_udp, garita, zona, detener),
        daemon=True,
    )

    hilo_latidos.start()

    placas = set()

    print(f"\n--- {garita} iniciada ---")
    print(f"Servidor: {host}")
    print(f"Zona: {zona}")
    print(f"Tasa: {tasa} segundos")

    try:
        while True:
            sock = conectar_servidor(host, puerto_tcp)

            try:
                while True:
                    time.sleep(tasa)

                    if random.random() < 0.5 or not placas:
                        movimiento = "ENTRADA"
                        placa = generar_placa()
                        placas.add(placa)

                    else:
                        movimiento = "SALIDA"
                        placa = random.choice(list(placas))
                        placas.discard(placa)

                    mensaje = crear_mensaje(
                        "EVENTO",
                        garita=garita,
                        zona=zona,
                        mov=movimiento,
                        placa=placa,
                        fecha=datetime.now().isoformat(),
                    )

                    try:
                        enviar_tcp(sock, mensaje)
                        respuesta = recibir_tcp(sock)
                        print(f"[{garita}] Respuesta del servidor: {respuesta}")

                        print(
                            f"[{garita}] {movimiento} "
                            f"| Zona: {zona} | Placa: {placa}"
                        )

                    except (OSError, ConnectionError) as error:
                        print(
                            f"[{garita}] Error de comunicación: {error}"
                        )
                        break

            finally:
                sock.close()

            print(f"[{garita}] Reconectando con el servidor...")

    except KeyboardInterrupt:
        print(f"\n[{garita}] Deteniendo simulador...")

    finally:
        detener.set()
        hilo_latidos.join(timeout=3)


def main():
    hostname = socket.gethostname()

    parser = argparse.ArgumentParser(
        description="Simulador de garita ParkUPS"
    )

    parser.add_argument(
        "--host",
        default=os.getenv("CENTRAL_HOST", "127.0.0.1"),
    )

    parser.add_argument(
        "--port-tcp",
        type=int,
        default=int(os.getenv("PORT_TCP", "5000")),
    )

    parser.add_argument(
        "--port-udp",
        type=int,
        default=int(os.getenv("PORT_UDP", "5002")),
    )

    parser.add_argument(
        "--garita",
        default=os.getenv("GARITA_ID", f"G-{hostname}"),
    )

    parser.add_argument(
        "--zona",
        default=os.getenv("ZONA", "B"),
    )

    parser.add_argument(
        "--tasa",
        type=float,
        default=float(os.getenv("TASA", "6")),
    )

    args = parser.parse_args()

    ejecutar_garita(
        args.host,
        args.port_tcp,
        args.port_udp,
        args.garita,
        args.zona,
        args.tasa,
    )


if __name__ == "__main__":
    main()
