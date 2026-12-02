"""Sesión 4. Memoria persistente con LangChain: hilos (corto plazo) y preferencias (largo plazo).

Uso:  python s4_memoria_langchain.py <cliente_id> <hilo>
      p. ej. "python s4_memoria_langchain.py 1 lunes" y después "... 1 martes"."""
import os
import sqlite3
import sys
from dataclasses import dataclass

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langchain.tools import ToolRuntime, tool
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.sqlite import SqliteStore

load_dotenv()
MODELO = f"anthropic:{os.environ['ANTHROPIC_MODEL']}"


@dataclass
class Contexto:
    cliente_id: str  # lo fija la aplicación tras identificar al cliente; el modelo no puede cambiarlo
    thread_id: str   # hilo actual (<cliente>-<hilo>), para poder borrarlo al final (olvido completo)


# Hilos que hay que borrar cuando termine la llamada actual (ver olvidar_preferencias)
HILOS_PENDIENTES_DE_BORRAR: set[str] = set()


def _espacio(runtime: ToolRuntime[Contexto]) -> tuple[str, str]:
    return ("clientes", runtime.context.cliente_id)  # namespace: aísla la memoria de cada cliente


@tool
def recordar_preferencia(clave: str, valor: str, runtime: ToolRuntime[Contexto]) -> str:
    """Guarda una preferencia estable del cliente (horario de entrega, producto habitual,
    forma de contacto). No guardes datos personales sensibles ni datos de pago."""
    runtime.store.put(_espacio(runtime), clave, {"valor": valor})
    return f"Preferencia '{clave}' guardada."


@tool
def ver_preferencias(runtime: ToolRuntime[Contexto]) -> dict:
    """Devuelve las preferencias guardadas del cliente actual."""
    return {item.key: item.value["valor"] for item in runtime.store.search(_espacio(runtime))}


@tool
def olvidar_preferencias(runtime: ToolRuntime[Contexto]) -> str:
    """Borra todas las preferencias del cliente actual. Úsala si el cliente lo solicita."""
    # 1) Largo plazo: preferencias del store (memoria.db)
    for item in runtime.store.search(_espacio(runtime)):
        runtime.store.delete(_espacio(runtime), item.key)
    # 2) Corto plazo: TODOS los hilos del cliente en el checkpointer (hilos.db).
    #    Los thread_id tienen la forma "<cliente>-<hilo>", así que filtramos por ese prefijo
    #    (con el guion, para que el cliente "1" no borre los hilos del cliente "12").
    prefijo = f"{runtime.context.cliente_id}-"
    hilos = {c.config["configurable"]["thread_id"] for c in checkpointer.list(None)}
    for thread_id in hilos:
        if thread_id.startswith(prefijo) and thread_id != runtime.context.thread_id:
            checkpointer.delete_thread(thread_id)
    # 3) El hilo ACTUAL no se puede borrar aquí: el agente sigue ejecutándose y, al terminar
    #    este paso, volvería a guardar su estado en él. Lo borra la aplicación al acabar.
    HILOS_PENDIENTES_DE_BORRAR.add(runtime.context.thread_id)
    return "Preferencias y conversaciones eliminadas."


SISTEMA = """Eres el asistente comercial de Tostadero Retiro.
Al empezar cada conversación consulta ver_preferencias y tenlas en cuenta.
Cuando el cliente exprese una preferencia estable, guárdala con recordar_preferencia.
Si pide que olvides sus datos, usa olvidar_preferencias y confírmalo."""

# Dos almacenes distintos: hilos de conversación y memoria a largo plazo
checkpointer = SqliteSaver(sqlite3.connect("hilos.db", check_same_thread=False))
store = SqliteStore(sqlite3.connect("memoria.db", check_same_thread=False, isolation_level=None))
store.setup()

agente = create_agent(
    model=MODELO,
    tools=[recordar_preferencia, ver_preferencias, olvidar_preferencias],
    system_prompt=SISTEMA,
    context_schema=Contexto,
    checkpointer=checkpointer,
    store=store,
    middleware=[SummarizationMiddleware(model=MODELO, trigger=("tokens", 3000),
                                        keep=("messages", 10))],
)

if __name__ == "__main__":
    cliente_id, hilo = sys.argv[1], sys.argv[2]
    thread_id = f"{cliente_id}-{hilo}"
    config = {"configurable": {"thread_id": thread_id}}
    while texto := input("Cliente: ").strip():
        estado = agente.invoke({"messages": [{"role": "user", "content": texto}]},
                               config, context=Contexto(cliente_id=cliente_id, thread_id=thread_id))
        print("Asistente:", estado["messages"][-1].text)
        if thread_id in HILOS_PENDIENTES_DE_BORRAR:
            # El agente ya ha terminado: ahora sí podemos borrar el hilo actual sin que se
            # vuelva a crear. Cerramos la sesión, porque seguir hablando lo recrearía.
            checkpointer.delete_thread(thread_id)
            print("   (hilo actual borrado: fin de la sesión)")
            break
