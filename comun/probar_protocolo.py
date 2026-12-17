
import socket

from protocolo import (
    crear_mensaje,
    enviar_tcp,
    recibir_tcp,
    preparar_udp,
    recibir_udp
)

# Prueba de comunicación TCP
emisor, receptor = socket.socketpair()

try:
    original = crear_mensaje(
        "EVENTO",
        garita="G1",
        zona="B",
        movimiento="ENTRADA",
        placa="GBA-1234"
    )

    enviar_tcp(emisor, original)
    recibido = recibir_tcp(receptor)

    print("MENSAJE TCP ENVIADO:")
    print(original)

    print("\nMENSAJE TCP RECIBIDO:")
    print(recibido)

    print("\nResultado TCP:", "CORRECTO" if original == recibido else "ERROR")

finally:
    emisor.close()
    receptor.close()


# Prueba de codificación y decodificación UDP
mensaje_udp = crear_mensaje("LATIDO", garita="G1", zona="B")
datos = preparar_udp(mensaje_udp)
recibido_udp = recibir_udp(datos)

print("\nMENSAJE UDP:")
print(recibido_udp)

print("\nResultado UDP:", "CORRECTO" if mensaje_udp == recibido_udp else "ERROR")
