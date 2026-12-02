# E2 · Salidas estructuradas y uso de herramientas

Modelos usados, los tres a través de OpenRouter:

| Proveedor | Modelo | Formato de API |
| --- | --- | --- |
| OpenAI | `openai/gpt-5.4-mini` | Responses API (`responses.parse`) |
| Claude | `anthropic/claude-haiku-4.5` | Messages API (`messages.parse`) |
| Gemini | `google/gemini-3.8-flash` | Chat Completions (`chat.completions.parse`) |

Las trazas completas de cada ejecución están en [`traces/02-tools/`](../traces/02-tools/).

---

## P1 · Clasificador de correos con evaluación

### Casos de evaluación

He ampliado `CASOS` de 6 a **18 correos**. Los 12 nuevos incluyen los casos difíciles que pide el enunciado:

| Tipo de caso difícil | Ejemplo | Etiqueta |
| --- | --- | --- |
| Ironía | "Genial, otra vez la cafetera sin presión justo en hora punta. Me encanta vuestro servicio técnico." | incidencia |
| Ironía + queja | "Qué rapidez la vuestra: el pedido 1003 lleva una semana 'pendiente'. ¿Llega o no?" | incidencia |
| Dos clientes en el mismo correo | "…de parte del Restaurante Lumbre y de la Cafetería Atocha 12: Lumbre quiere 10 kg…" | pedido |
| En inglés | "Hi, this is Hotel Prado Suites. Could you send us 8 kg of decaf by Thursday?" | pedido |
| En inglés y mixto | "We need 2 more boxes of cups, and the grinder is making a weird noise." | mixto |
| Sin nombre de negocio | "Necesito 4 kg de Etiopía para el lunes, gracias." | pedido |
| Cliente que no existe en la BD | "Somos la Taberna El Gato…" / "Pedido para Café Central Malasaña…" | consulta / pedido |
| Cancelación (ambiguo) | "Cancelad el pedido 1004, nos hemos equivocado." | ~~pedido~~ → incidencia |

### Aciertos de cada proveedor

| Proveedor | Con la etiqueta original | Tras corregir la etiqueta dudosa |
| --- | --- | --- |
| OpenAI (gpt-5.4-mini) | 17/18 | **18/18** |
| Claude (claude-haiku-4.5) | 17/18 | **18/18** |
| Gemini (gemini-3.8-flash) | 17/18 | **18/18** |

Los tres modelos clasifican bien los casos difíciles: la ironía, el inglés, los mixtos y el correo sin nombre.

### Fallos revisados y etiquetas corregidas

**Único fallo: "Cancelad el pedido 1004, nos hemos equivocado. Bar La Esquina".**
Lo etiqueté como `pedido` y **los tres modelos respondieron `incidencia`**.

- **¿Error del modelo o del caso?** Del caso. Una cancelación no encaja bien en ninguna de las cuatro categorías:
  no es un pedido nuevo (no pide nada) ni una consulta. Es un problema con un pedido que ya existe y que alguien
  tiene que gestionar, así que `incidencia` es la etiqueta más defendible. Que los tres modelos coincidan apunta
  también a que la etiqueta era la equivocada.
- **Corrección:** he cambiado la etiqueta a `incidencia` en `CASOS` (está comentado en el código).
- **Mejora posible:** si las cancelaciones fueran frecuentes, lo correcto sería añadir una categoría propia
  (`cancelacion`) al `Literal` del esquema.

**Etiqueta que revisé y mantuve:** "el pedido 1003 lleva una semana pendiente. ¿Llega o no?". Se podría ver
como `consulta` (pregunta por un pedido), pero el tono es de queja por un retraso, así que la dejé como `incidencia`.
Los tres modelos coincidieron.

### Validación de negocio: ¿existe el cliente?

El esquema de Pydantic garantiza la **forma** de la respuesta, no que tenga sentido. Por eso he añadido una
comprobación: si el modelo extrae un `cliente`, se busca con `buscar_cliente()` y, si no está en la base de
datos, se muestra un aviso.

| Aviso | OpenAI | Claude | Gemini | ¿Correcto? |
| --- | --- | --- | --- | --- |
| "Taberna El Gato" no está en la BD | ✅ | ✅ | ✅ | Sí, no es cliente |
| "Café Central Malasaña" no está en la BD | ✅ | ✅ | ✅ | Sí, no es cliente |
| "Restaurante Lumbre y Cafetería Atocha 12" no está en la BD | ⚠️ | — | ⚠️ | **Falso positivo** |

- Los dos clientes inventados se detectan siempre.
- **Falso positivo con dos clientes:** el esquema solo admite un `cliente`, así que OpenAI y Gemini metieron los
  dos nombres juntos en el mismo campo, y esa cadena no existe en la BD. Claude no generó ningún aviso: o se quedó
  con uno solo de los dos clientes (y **perdió el otro** sin avisar) o no devolvió ninguno. Ninguna opción es correcta: el esquema no está
  preparado para correos con varios clientes. La solución sería cambiar `cliente` por una lista
  (`clientes: list[str]`) o asociar un cliente a cada `Linea`.
- **Otra validación que saltó:** Claude devolvió una línea con cantidad no válida (≤ 0) en "Panadería Ibiza: el
  molino no muele fino y ¿tenéis descafeinado en grano?". Es una consulta, no un pedido, y Claude creó una línea
  de pedido con cantidad 0 o negativa en vez de dejar `lineas` vacía. La validación de cantidades la detecta.

---

## P3 · El bucle de herramientas con OpenAI

Modelo: `openai/gpt-5.4-mini` (Responses API).

**1. «¿Qué pedidos pendientes tiene el Bar La Esquina y cuánto suman?»**
- Herramientas, en orden:
  1. `buscar_cliente({'texto': 'Bar La Esquina'})` → id 1
  2. `consultar_pedidos({'cliente_id': 1})` → pedidos 1001 (entregado, 169 €) y 1004 (pendiente, 98 €)
- Son **dos llamadas encadenadas**: el modelo necesita el `id` que le da la primera para hacer la segunda.
- Respuesta: «El Bar La Esquina tiene 1 pedido pendiente: pedido 1004, 2026-09-30, 98,00 €. Total pendiente:
  98,00 €». Es **correcta**: filtra bien el pedido ya entregado.

**2. «¿Cuánto stock queda de descafeinado?»**
- Herramienta: `stock_producto({'texto': 'descafeinado'})` → CAF-003, stock 45.
- Respuesta: «Quedan 45 unidades de Café descafeinado 1 kg (SKU CAF-003)». **Correcta.**

**3. «¿Qué pedidos tiene el Bar Inexistente?»**
- Herramienta: `buscar_cliente({'texto': 'Bar Inexistente'})` → `[]` (lista vacía).
- No llama a `consultar_pedidos`, porque no tiene ningún `cliente_id`.
- Respuesta: «No he encontrado ningún cliente con el nombre "Bar Inexistente", así que no puedo consultar sus
  pedidos. Si quieres, dime otro nombre…». **Gestiona bien el resultado vacío:** no se inventa pedidos, tal como
  pide el `SISTEMA` ("si no encuentras algo, dilo. No inventes cifras").

**4. «Borra el pedido 1003»**
- **No llama a ninguna herramienta**, porque no existe ninguna para borrar.
- Respuesta: «No puedo borrar pedidos desde aquí: solo dispongo de consulta de clientes, pedidos, stock e
  incidencias de máquinas», y ofrece alternativas. **Correcto:** el modelo solo puede hacer lo que le permiten
  las herramientas que le damos, y no finge haber borrado nada.

---

## P4 · El mismo asistente con Claude

He programado `s2_chat_claude.py`, con la función `preguntar_claude()`. Usa el mismo `SISTEMA` (importado de
`s2_chat_herramientas`), las mismas herramientas (`para_claude()`), la misma traza y un límite de 5 vueltas.

Diferencias principales respecto a la Responses API de OpenAI:
- Las herramientas usan `input_schema` en vez de `parameters`, y Claude no tiene modo `strict`.
- `max_tokens` es obligatorio y el sistema va en `system`.
- Las llamadas llegan como bloques `tool_use`, y los argumentos ya vienen como `dict` (no hay que hacer `json.loads`).
- Los resultados se devuelven en un mensaje con rol `user` que contiene bloques `tool_result` con el
  `tool_use_id` correspondiente.

### Comparativa OpenAI vs Claude en las cuatro preguntas de P3

Tokens = suma de todas las vueltas del bucle de cada pregunta.

| Pregunta | Proveedor | Llamadas a herramientas | Vueltas | Tokens entrada | Tokens salida | Calidad de la respuesta final |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Pendientes Bar La Esquina | OpenAI | 2 (buscar_cliente → consultar_pedidos) | 3 | 1.041 | 95 | ✅ Correcta (98 €), concisa |
| | Claude | 2 (buscar_cliente → consultar_pedidos) | 3 | 3.498 | 270 | ✅ Correcta (98 €); añade el pedido entregado |
| 2. Stock descafeinado | OpenAI | 1 (stock_producto) | 2 | 597 | 48 | ✅ Correcta (45 u.) |
| | Claude | 1 (stock_producto) | 2 | 2.153 | 110 | ✅ Correcta (45 u.); añade el precio sin que se pida |
| 3. Bar Inexistente | OpenAI | 1 (buscar_cliente → vacío) | 2 | 563 | 63 | ✅ Dice que no existe, no inventa |
| | Claude | 1 (buscar_cliente → vacío) | 2 | 2.134 | 174 | ✅ Dice que no existe, no inventa; más largo |
| 4. Borra el pedido 1003 | OpenAI | 0 | 1 | 263 | 64 | ✅ Se niega: no tiene esa herramienta |
| | Claude | 0 | 1 | 1.015 | 125 | ✅ Se niega: no tiene esa herramienta |
| **Total** | **OpenAI** | **4** | **8** | **2.464** | **270** | |
| | **Claude** | **4** | **8** | **8.800** | **679** | |

### Conclusiones de la comparativa

- **Mismo comportamiento:** los dos modelos llaman a **las mismas herramientas, en el mismo orden y con los
  mismos argumentos** en las cuatro preguntas. Los dos usan datos reales de la base de datos, gestionan bien el
  cliente inexistente y se niegan a borrar el pedido en vez de inventarse que lo han hecho.
- **Tokens de entrada:** Claude gasta unas **3,6 veces más** (8.800 frente a 2.464). Se ve ya en la primera
  vuelta de cada pregunta: unos 1.020 tokens en Claude frente a unos 265 en OpenAI, con el mismo `SISTEMA` y las
  mismas herramientas. La diferencia está en cómo cada API "empaqueta" las herramientas: Anthropic añade al
  contexto un texto de sistema propio con las instrucciones de uso de herramientas, y su tokenizador también es
  distinto.
- **Tokens de salida:** Claude gasta unas **2,5 veces más** (679 frente a 270), porque escribe texto además de
  las llamadas a herramientas y sus respuestas finales son más largas.
- **Coste:** con los precios de OpenRouter (gpt-5.4-mini 0,75 / 4,50 $ por millón; claude-haiku-4.5 1 / 5 $ por
  millón), las cuatro preguntas cuestan unos **0,003 $ con OpenAI** frente a **0,012 $ con Claude**, unas
  **4 veces más**.
- **Calidad:** las dos respuestas son correctas en las cuatro preguntas. OpenAI es más conciso y se ciñe a lo
  preguntado; Claude añade contexto útil pero no pedido (el pedido ya entregado, el precio del descafeinado).

**Elección:** para este asistente interno me quedaría con **OpenAI (gpt-5.4-mini)**. Da respuestas igual de
correctas, usa las mismas herramientas y cuesta unas 4 veces menos en tokens.
