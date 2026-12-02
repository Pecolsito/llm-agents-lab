"""Sesión 2. Salidas estructuradas: de un correo libre a un objeto validado."""
import os
from typing import Literal

import anthropic
import openai
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

from herramientas import buscar_cliente

load_dotenv()


class Linea(BaseModel):
    producto: str = Field(description="Producto tal y como lo menciona el cliente")
    cantidad: int = Field(description="Unidades o kilos pedidos")


class CorreoClasificado(BaseModel):
    tipo: Literal["pedido", "incidencia", "consulta", "mixto"]
    cliente: str | None = Field(description="Nombre del negocio si aparece; si no, null")
    lineas: list[Linea] = Field(description="Vacía si no hay pedido")
    urgente: bool
    resumen: str = Field(description="Una sola frase en español")


SISTEMA = "Extraes información de correos de clientes de un distribuidor de café para hostelería."


def con_openai(correo: str) -> CorreoClasificado:
    r = openai.OpenAI().responses.parse(
        model=os.environ["OPENAI_MODEL"], instructions=SISTEMA, input=correo,
        text_format=CorreoClasificado,
    )
    return r.output_parsed


def con_claude(correo: str) -> CorreoClasificado:
    r = anthropic.Anthropic().messages.parse(
        model=os.environ["ANTHROPIC_MODEL"], max_tokens=1024, system=SISTEMA,
        messages=[{"role": "user", "content": correo}],
        output_format=CorreoClasificado,
    )
    return r.parsed_output


def con_gemini(correo: str) -> CorreoClasificado:
    if os.getenv("GEMINI_API_KEY"):  # opcional: API nativa de Gemini
        cliente = genai.Client()  # en una variable: si no, el SDK cierra el cliente antes de usarlo
        r = cliente.interactions.create(
            model=os.environ["GEMINI_MODEL"].removeprefix("google/"),
            system_instruction=SISTEMA, input=correo,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": CorreoClasificado.model_json_schema(),
            },
        )
        return CorreoClasificado.model_validate_json(r.output_text)
    # Por defecto, vía OpenRouter con Chat Completions
    cliente = openai.OpenAI(base_url="https://openrouter.ai/api/v1",
                            api_key=os.environ["OPENROUTER_API_KEY"])
    r = cliente.chat.completions.parse(
        model=os.environ["GEMINI_MODEL"],
        messages=[{"role": "system", "content": SISTEMA}, {"role": "user", "content": correo}],
        response_format=CorreoClasificado,
    )
    return r.choices[0].message.parsed


# Conjunto de evaluación: (correo, tipo esperado). Los 6 primeros vienen con el kit;
# del 7 en adelante son casos añadidos, varios difíciles a propósito.
CASOS = [
    # --- Casos del kit ---
    ("Necesito 20 kg del blend de hostelería para el viernes. Bar La Esquina.", "pedido"),
    ("El molino hace un ruido raro desde ayer, ¿podéis venir?", "incidencia"),
    ("¿Tenéis café descafeinado de especialidad?", "consulta"),
    ("Mandadme 5 kg de Etiopía y, de paso, la cafetera gotea. Lumbre.", "mixto"),
    ("URGENTE: sin café para mañana, 10 kg de blend. Hotel Prado Suites", "pedido"),
    ("Buenas, ¿la factura de septiembre ya está emitida?", "consulta"),
    # --- Casos añadidos ---
    # Ironía: suena positivo, pero es una avería
    ("Genial, otra vez la cafetera sin presión justo en hora punta. Me encanta vuestro "
     "servicio técnico. Bar La Esquina", "incidencia"),
    # Ironía + queja por un pedido que no llega (etiqueta discutible: ¿incidencia o consulta?)
    ("Qué rapidez la vuestra: el pedido 1003 lleva una semana 'pendiente'. ¿Llega o no? "
     "Restaurante Lumbre", "incidencia"),
    # Dos clientes en el mismo correo
    ("Os escribo de parte del Restaurante Lumbre y de la Cafetería Atocha 12: Lumbre quiere "
     "10 kg de blend y Atocha 12, tres cajas de vasos compostables.", "pedido"),
    # En inglés
    ("Hi, this is Hotel Prado Suites. Could you send us 8 kg of decaf by Thursday? Thanks!",
     "pedido"),
    # En inglés y mixto
    ("Hello! We need 2 more boxes of cups, and the grinder is making a weird noise. "
     "Panadería Ibiza", "mixto"),
    # Sin nombre de negocio
    ("Necesito 4 kg de Etiopía para el lunes, gracias.", "pedido"),
    # Cliente que NO existe en la base de datos (debe saltar el aviso)
    ("Somos la Taberna El Gato, en Lavapiés. ¿Qué precio tiene el molino on-demand?",
     "consulta"),
    ("Pedido para Café Central Malasaña: 6 kg de blend y 2 cajas de vasos.", "pedido"),
    # Mixto con consulta + avería
    ("Panadería Ibiza: el molino no muele fino y, ya que estamos, ¿tenéis descafeinado en "
     "grano?", "mixto"),
    ("¿Cuál es el horario de reparto en Arganzuela? Cafetería Atocha 12", "consulta"),
    # Urgente
    ("¡¡Se nos ha roto la cafetera de 2 grupos y abrimos en una hora!! Hotel Prado Suites",
     "incidencia"),
    # Cancelación. Etiqueta CORREGIDA tras revisar los fallos: la puse como "pedido", pero
    # no pide nada; es un problema con un pedido existente que hay que gestionar, así que
    # "incidencia" es más defendible (y es lo que respondieron los tres modelos).
    ("Cancelad el pedido 1004, nos hemos equivocado. Bar La Esquina", "incidencia"),
]

if __name__ == "__main__":
    for nombre, extraer in [("OpenAI", con_openai), ("Claude", con_claude), ("Gemini", con_gemini)]:
        aciertos = 0
        for correo, esperado in CASOS:
            resultado = extraer(correo)
            if resultado is None:  # el modelo no devolvió un objeto válido
                print(f"  [{nombre}] SIN RESPUESTA ESTRUCTURADA: {correo[:50]}...")
                continue
            if resultado.tipo == esperado:
                aciertos += 1
            else:  # imprimimos los fallos para poder revisarlos después
                print(f"  [{nombre}] FALLO: esperado={esperado}, obtenido={resultado.tipo} | "
                      f"{correo[:60]}...")
            # Validación de negocio: el esquema garantiza la forma, no que tenga sentido
            if any(l.cantidad <= 0 for l in resultado.lineas):
                print(f"  [{nombre}] cantidad no válida en: {correo[:40]}...")
            # Validación de negocio (P1.4): si hay cliente, tiene que existir en la base de datos
            if resultado.cliente and not buscar_cliente(resultado.cliente):
                print(f"  [{nombre}] AVISO: el cliente '{resultado.cliente}' no está en la "
                      f"base de datos | {correo[:50]}...")
        print(f"{nombre}: {aciertos}/{len(CASOS)} tipos correctos\n")
