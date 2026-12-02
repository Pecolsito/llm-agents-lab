"""Sesión 1. Comparativa de proveedores sobre los mismos correos (genera comparativa.csv)."""
import csv

from llm_client import LLM

SISTEMA = ("Eres el asistente de atención al cliente de Tostadero Retiro S.L. "
           "Responde en español y en dos frases como máximo.")
CORREOS = [
    "¿Hacéis entregas los sábados en Chamberí?",
    "La cafetera gotea por el grupo 1 desde esta mañana.",
    "Quiero 15 kg de blend y dos cajas de vasos para el jueves.",
    "¿Por qué la factura de septiembre es más alta que la de agosto?",
    "Somos un hotel nuevo en Centro: ¿qué café nos recomendáis para el desayuno?",
]

with open("comparativa.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["proveedor", "correo", "segundos", "tokens_entrada", "tokens_salida",
                "coste_usd", "calidad_1a5", "respuesta"])
    
    for proveedor in ["openai", "claude", "gemini"]:
        llm = LLM(proveedor)
        for correo in CORREOS:
            r = llm.responder(SISTEMA, correo)
            # Una fila por respuesta, en el mismo orden que la cabecera.
            # calidad_1a5 se deja vacía ("") para puntuarla después a mano.
            w.writerow([proveedor, correo, f"{r.segundos:.2f}", r.tokens_entrada,
                        r.tokens_salida, r.coste_usd, "", r.texto])
            # Una línea por llamada para ver el avance (15 en total).
            print(f"{proveedor:7} {r.segundos:5.2f} s  {r.tokens_entrada:4}/{r.tokens_salida:<4} "
                  f"{correo[:45]}")

print("Hecho: abre comparativa.csv y puntúa la columna calidad_1a5 en equipo.")
