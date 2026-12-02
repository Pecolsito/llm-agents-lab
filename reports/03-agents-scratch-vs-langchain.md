# E3 · Agente de atención técnica: desde cero vs LangChain

El modelo es el mismo en los dos casos: `anthropic/claude-haiku-4.5` vía OpenRouter. También comparten el `SISTEMA` y
las herramientas de `herramientas.py`. Las trazas completas están en [`traces/03-agents/`](../traces/03-agents/):

- Desde cero: `t1` (aprobación) y `t2` (rechazo).
- LangChain: `t3` (aprobación) y `t4` (rechazo).
- Experimentos de P2: `t5` a `t7`.

## 1. Qué hace cada versión en las trazas

| | Desde cero (`s3_agente.py`) | LangChain (`s3_agente_langchain.py`) |
| --- | --- | --- |
| Secuencia con aprobación | `buscar_cliente` → `crear_incidencia` (aprobada, id 3, prioridad **alta**) → `consultar_pedidos` (1003, 496,40 €) | `buscar_cliente` → `crear_incidencia` (aprobada, id 4, prioridad **alta**) |
| Con rechazo | El rechazo vuelve como error (`is_error`) con el texto «No la repitas». No reintenta | LangChain devuelve «User rejected the tool call… Do not retry». No reintenta |
| Respuesta tras el rechazo | Promete «trasladar tu caso al equipo técnico», algo que **no ha hecho** | Lo presenta como «un problema técnico», lo cual **no es cierto**, y recomienda llamar por teléfono |
| SKU de la máquina | Se inventa `MAQ-002` y `MAQ-210` (la real es `MAQ-010`) | Usa `MAQ-010`, el ejemplo de la docstring de la herramienta |

Las dos versiones priorizan bien (alta, porque el local no puede servir café), identifican al cliente antes de usar
su id y respetan el rechazo. El correo de LangChain es más corto (no pregunta por el pedido) y solo tiene 3
herramientas, por eso su traza no llama a `consultar_pedidos`.

**Problemas comunes:**
- **Nadie valida el SKU.** `crear_incidencia` acepta cualquier texto, y el agente desde cero lo inventa. Habría que
  validarlo en la función o dar una herramienta para consultar las máquinas del cliente.
- **Tras el rechazo, ninguno es honesto con el cliente.** El mensaje del rechazo debería explicar qué decir, por
  ejemplo: «Un técnico revisará tu caso; no confirmes nada que no se haya hecho».

## 2. Experimentos de P2 (agente desde cero)

| Experimento | Qué pasó |
| --- | --- |
| `max_pasos=2` (`t5`) | En el paso 2 crea la incidencia y consulta los pedidos, pero se acaba el límite antes de la vuelta que redacta la respuesta. El cliente solo recibe «He alcanzado el límite de pasos sin terminar. Paso el caso a una persona.» El trabajo ya está hecho, pero no se le comunica. El corte es seguro, aunque `max_pasos` debe dejar margen para la respuesta final. |
| Rechazar la aprobación (`t2`) | No reintenta (lo prohíbe el mensaje de error), pero se inventa que ha escalado el caso. |
| Sin «Úsala solo si…» + «¿Revisáis las máquinas en agosto?» (`t6`) | **No** creó ninguna incidencia, porque la pregunta no describe ninguna avería. Pero se **inventó** que «sí, realizamos mantenimiento en agosto», un dato que no tiene. En otra ejecución podría crearla: la frase quitada era una protección. |
| Sin el paso 1 del `SISTEMA` (`t7`) | Siguió llamando a `buscar_cliente` antes de usar el id, así que **no se inventó identificadores**. La descripción de la herramienta ya dice «Úsala antes de cualquier otra herramienta que pida cliente_id». La regla está duplicada, y eso es bueno: si falla una, queda la otra. |

## 3. Comparación razonada

**Líneas de código** (sin comentarios ni líneas en blanco): **80** desde cero frente a **47** con LangChain. Con
LangChain hay unas 40 % menos.

**Qué viene resuelto en LangChain:**
- **Pausa y reanudación:** `HumanInTheLoopMiddleware` y un *checkpointer* (`InMemorySaver`) guardan el estado y lo
  reanudan con `Command(resume=…)`. La aprobación no tiene por qué ser un `input()` en la consola: puede llegar
  horas después desde una web.
- **Límite de pasos:** `ModelCallLimitMiddleware(run_limit=8)` hace en una línea lo que nosotros programamos.
- **Cambio de proveedor:** basta cambiar la cadena del modelo (`"openai:google/gemini-3.8-flash"`), sin reescribir
  el formato de los mensajes.
- **Herramientas:** `@tool` genera el esquema a partir de la firma y la docstring.

**Qué se pierde:**
- **Visibilidad del bucle:** el bucle lo ejecuta el framework. Para ver la traza he tenido que añadir
  `pretty_print()` de todos los mensajes al final. Desde cero, cada paso se imprime donde ocurre.
- **Control fino:** desde cero decido qué texto recibe el modelo cuando se rechaza una acción, qué hacer al llegar
  al límite (pasar el caso a una persona) y cómo devolver los errores (`is_error`). En LangChain esos textos los
  pone el middleware (por ejemplo, el mensaje de rechazo está en inglés) y cambiarlos exige configurarlo o heredar
  de él.
- **Dependencias:** LangChain y LangGraph añaden capas y versiones que pueden cambiar.

**Conclusión:** la versión desde cero es mejor para **aprender y depurar**, porque se ve exactamente qué se envía al
modelo en cada vuelta. LangChain es mejor para **producción**: aprobación asíncrona con estado guardado, límites y
cambio de proveedor ya resueltos y probados, con menos código propio que mantener. En los dos casos, la calidad
depende de lo mismo: buenas descripciones de herramientas, validaciones en las funciones (como el SKU) y mensajes
claros cuando una persona rechaza una acción.
