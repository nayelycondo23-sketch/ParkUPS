
import os
import socket

from comun.protocolo import (
    crear_mensaje,
    enviar_tcp,
    recibir_tcp,
)


HOST = os.getenv("CENTRAL_HOST", "127.0.0.1")
PUERTO = int(os.getenv("PORT_ADMIN", "5003"))


def ejecutar_comando(comando, zona=None, capacidad=None, cantidad=None):
    datos = {
        "comando": comando
    }

    if zona is not None:
        datos["zona"] = zona

    if capacidad is not None:
        datos["capacidad"] = capacidad

    if cantidad is not None:
        datos["cantidad"] = cantidad

    mensaje = crear_mensaje("ADMIN", **datos)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(10)
            sock.connect((HOST, PUERTO))

            enviar_tcp(sock, mensaje)
            respuesta = recibir_tcp(sock)

            print("\n--- RESPUESTA DEL SERVIDOR ---")
            print(respuesta)
            print("------------------------------\n")

    except ConnectionRefusedError:
        print(
            f"[ADMIN] No se pudo conectar con el servidor "
            f"{HOST}:{PUERTO}. Verifique que esté activo."
        )

    except socket.timeout:
        print("[ADMIN] Tiempo de espera agotado.")

    except OSError as error:
        print(f"[ADMIN] Error de comunicación: {error}")


def solicitar_entero(mensaje):
    while True:
        try:
            return int(input(mensaje))
        except ValueError:
            print("Ingrese un número entero válido.")


def menu():
    while True:
        print("\n========== ADMINISTRACIÓN PARKUPS ==========")
        print("1. CONSULTAR")
        print("2. CAPACIDAD")
        print("3. BLOQUEAR")
        print("4. DESBLOQUEAR")
        print("5. HISTORIAL")
        print("0. SALIR")
        print("============================================")

        opcion = input("Seleccione una opción: ").strip()

        if opcion == "1":
            ejecutar_comando("CONSULTAR")

        elif opcion == "2":
            zona = input("Ingrese la zona: ").strip().upper()
            capacidad = solicitar_entero(
                "Ingrese la nueva capacidad: "
            )
            ejecutar_comando(
                "CAPACIDAD",
                zona=zona,
                capacidad=capacidad,
            )

        elif opcion == "3":
            zona = input("Ingrese la zona que desea bloquear: ").strip().upper()
            ejecutar_comando("BLOQUEAR", zona=zona)

        elif opcion == "4":
            zona = input("Ingrese la zona que desea desbloquear: ").strip().upper()
            ejecutar_comando("DESBLOQUEAR", zona=zona)

        elif opcion == "5":
            cantidad = solicitar_entero(
                "¿Cuántos registros desea consultar?: "
            )
            ejecutar_comando("HISTORIAL", cantidad=cantidad)

        elif opcion == "0":
            print("Saliendo del administrador ParkUPS.")
            break

        else:
            print("Opción no válida. Intente nuevamente.")


def main():
    print("CLIENTE DE ADMINISTRACIÓN PARKUPS")
    print(f"Servidor central: {HOST}:{PUERTO}")
    menu()


if __name__ == "__main__":
    main()
