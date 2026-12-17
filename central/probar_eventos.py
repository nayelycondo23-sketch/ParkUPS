
from servidor import procesar_evento, zonas, historial

# Vehículo de prueba
evento_entrada = {
    "tipo": "EVENTO",
    "garita": "G-B1",
    "zona": "B",
    "mov": "ENTRADA",
    "placa": "GBA-1234"
}

print("1. PRUEBA DE ENTRADA")
print(procesar_evento(evento_entrada))
print("Ocupados en B:", zonas["B"]["ocupados"])

print("\n2. PRUEBA DE ENTRADA DUPLICADA")
print(procesar_evento(evento_entrada))

print("\n3. PRUEBA DE SALIDA")
evento_salida = evento_entrada.copy()
evento_salida["mov"] = "SALIDA"

print(procesar_evento(evento_salida))
print("Ocupados en B:", zonas["B"]["ocupados"])

print("\n4. PRUEBA DE SALIDA SIN ENTRADA PREVIA")
print(procesar_evento(evento_salida))

print("\n5. HISTORIAL")
print(historial)
