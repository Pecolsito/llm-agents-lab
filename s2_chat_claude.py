"""Sesión 2 · P4. El mismo asistente con herramientas de P3, pero con Claude (Messages API)."""
import json
import os

import anthropic
from dotenv import load_dotenv

from herramientas import FUNCIONES, para_claude
from s2_chat_herramientas import PREGUNTAS_P3, SISTEMA  # mismo SISTEMA y mismas preguntas que P3

load_dotenv()
cliente = anthropic.Anthropic()  # lee ANTHROPIC_API_KEY y ANTHROPIC_BASE_URL (OpenRouter)


def preguntar_claude(pregunta: str, max_vueltas: int = 5) -> str:
    mensajes: list = [{"role": "user", "content": pregunta}]
    for vuelta in range(1, max_vueltas + 1):
        r = cliente.messages.create(
            model=os.environ["ANTHROPIC_MODEL"],
            max_tokens=1024,          # obligatorio en la Messages API
            system=SISTEMA,           # el sistema va aparte, no dentro de messages
            tools=para_claude(),      # herramientas en el "dialecto" de Claude (input_schema)
            messages=mensajes,
        )
        print(f"  [vuelta {vuelta}] tokens entrada={r.usage.input_tokens} "
              f"salida={r.usage.output_tokens}")
        # Devolvemos al modelo lo que acaba de producir (texto + bloques tool_use)
        mensajes.append({"role": "assistant", "content": r.content})
        llamadas = [b for b in r.content if b.type == "tool_use"]
        if not llamadas:  # sin llamadas pendientes: es la respuesta final
            return "".join(b.text for b in r.content if b.type == "text")
        resultados = []
        for llamada in llamadas:  # ¡quien ejecuta es nuestro código, no el modelo!
            args = llamada.input  # en Claude los argumentos ya llegan como dict
            if llamada.name in FUNCIONES:
                resultado = FUNCIONES[llamada.name](**args)
            else:
                resultado = {"error": f"La herramienta {llamada.name} no existe."}
            print(f"  -> {llamada.name}({args}) = {str(resultado)[:80]}")
            resultados.append({
                "type": "tool_result",
                "tool_use_id": llamada.id,
                "content": json.dumps(resultado, ensure_ascii=False),
            })
        # En Claude los resultados vuelven en un mensaje con rol "user"
        mensajes.append({"role": "user", "content": resultados})
    return "No he podido completar la consulta en el número de pasos permitido."


if __name__ == "__main__":
    for p in PREGUNTAS_P3:
        print(f"\n=== {p}")
        print(preguntar_claude(p))
