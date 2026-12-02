"""Sesión 4 · P1. Conversación automática de 12 turnos con s4_compactar.py, con distintas
configuraciones de MANTENER y UMBRAL_TOKENS, para medir tokens y qué datos sobreviven.

Uso:  python s4_compactar_prueba.py <MANTENER> <UMBRAL_TOKENS>   (p. ej. 6 1000)"""
import sys

import s4_compactar as sc

TURNOS = [
    "Hola, soy Marta, del Hotel Prado Suites, cliente número 3.",
    "Queremos 30 kg de café Etiopía cada semana, entregados los lunes antes de las 9:00.",
    "¿Qué molino nos recomendáis para ese volumen?",
    "¿Y cuánto cuesta ese molino?",
    "Vale. ¿El café descafeinado lo tenéis en grano?",
    "Añadid 5 kg de descafeinado al pedido semanal.",
    "¿Hacéis factura mensual o por pedido?",
    "Preferimos factura mensual, con pago a 60 días.",
    "¿Podéis traer también vasos compostables?",
    "Dos cajas de vasos al mes, entonces.",
    "¿Ofrecéis formación para baristas?",
    # Pregunta de control: datos del primer y segundo turno
    "Recuérdame: ¿cómo me llamo, de qué hotel soy, cuánto Etiopía pedimos y qué día y hora?",
]

if __name__ == "__main__":
    sc.MANTENER, sc.UMBRAL_TOKENS = int(sys.argv[1]), int(sys.argv[2])
    print(f"### MANTENER={sc.MANTENER} UMBRAL_TOKENS={sc.UMBRAL_TOKENS}")
    historial: list[dict] = []
    tokens_historial, total_entrada, compactaciones = 0, 0, 0
    for n, texto in enumerate(TURNOS, 1):
        if len(historial) > sc.MANTENER and tokens_historial > sc.UMBRAL_TOKENS:
            historial = sc.compactar(historial)
            compactaciones += 1
            print("   (historial compactado)")
        historial.append({"role": "user", "content": texto})
        r = sc.llm.messages.create(model=sc.MODELO, max_tokens=800, system=sc.SISTEMA,
                                   messages=historial)
        tokens_historial = r.usage.input_tokens + r.usage.output_tokens
        total_entrada += r.usage.input_tokens
        respuesta = "".join(b.text for b in r.content if b.type == "text")
        historial.append({"role": "assistant", "content": respuesta})
        print(f"Turno {n:2} | entrada={r.usage.input_tokens:5} salida={r.usage.output_tokens:4} | "
              f"Cliente: {texto[:50]}")
    print(f"\nRespuesta a la pregunta de control:\n{respuesta}")
    print(f"\nTOTAL tokens de entrada (12 turnos): {total_entrada} · compactaciones: {compactaciones}")
