"""Sesión 3 · P2. Experimentos con el agente de s3_agente.py, sin tocar el fichero original.

Uso:  python s3_experimentos.py 1   (o 2, 3, 4)
  1. max_pasos=2: cómo se corta y qué recibe el cliente.
  2. (el rechazo de la aprobación se prueba con s3_agente.py respondiendo N)
  3. crear_incidencia SIN «Úsala solo si el cliente describe una avería» + «¿Revisáis las máquinas en agosto?»
  4. SISTEMA sin el paso 1 (identificar al cliente): ¿se inventa ids?
"""
import copy
import sys

from herramientas import DEFINICIONES, FUNCIONES
from s3_agente import SISTEMA, Agente, Herramienta

CORREO = ("Buenas, os escribo del Restaurante Lumbre. La cafetera de dos grupos no "
          "calienta y hoy no podemos servir cafés. ¿Además, cuándo llega el pedido pendiente?")


def crear_herramientas(definiciones=DEFINICIONES) -> list[Herramienta]:
    return [Herramienta(d["name"], d["description"], d["parameters"], FUNCIONES[d["name"]],
                        requiere_aprobacion=(d["name"] == "crear_incidencia"))
            for d in definiciones]


def experimento_1():
    print("### Experimento 1: max_pasos=2")
    print(Agente(SISTEMA, crear_herramientas(), max_pasos=2).ejecutar(CORREO))


def experimento_3():
    print("### Experimento 3: descripción de crear_incidencia sin la restricción")
    defs = copy.deepcopy(DEFINICIONES)
    for d in defs:
        if d["name"] == "crear_incidencia":
            d["description"] = d["description"].replace(
                " Úsala solo si el cliente describe una avería concreta.", "")
            print("Descripción usada:", d["description"])
    print(Agente(SISTEMA, crear_herramientas(defs)).ejecutar(
        "¿Revisáis las máquinas en agosto? Somos el Bar La Esquina."))


def experimento_4():
    print("### Experimento 4: SISTEMA sin el paso 1 del procedimiento")
    sistema = SISTEMA.replace("1. Identifica al cliente con buscar_cliente antes de usar su id.\n", "")
    print("SISTEMA usado:\n" + sistema)
    print(Agente(sistema, crear_herramientas()).ejecutar(CORREO))


if __name__ == "__main__":
    {"1": experimento_1, "3": experimento_3, "4": experimento_4}[sys.argv[1]]()
