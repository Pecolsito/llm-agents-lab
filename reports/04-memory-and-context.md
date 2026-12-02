# E4 · Memoria y contexto

Modelo: `anthropic/claude-haiku-4.5` vía OpenRouter. Las salidas completas de cada ejecución están en [`traces/04-memory/`](../traces/04-memory/).

---

## P1 · Compactación desde cero (`s4_compactar.py`)

Para que las tres configuraciones sean comparables, he usado `s4_compactar_prueba.py`, que lanza siempre la misma
conversación de **12 turnos** con las funciones de `s4_compactar.py`. En el turno 1 se dan el nombre (Marta), el
hotel (Prado Suites) y el número de cliente (3). En el turno 2, el pedido (30 kg de Etiopía, los lunes antes de las
9:00). El turno 12 es una pregunta de control sobre esos datos.

### Tokens de entrada antes y después de compactar

Configuración por defecto (`MANTENER=6`, `UMBRAL_TOKENS=1000`, traza `c1`):

| Turno | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | **11** | 12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tokens de entrada | 60 | 136 | 245 | 416 | 540 | 618 | 717 | 810 | 904 | **998** | **432** | 537 |

- Sin compactar, los tokens de entrada **crecen en cada turno**, porque se reenvía todo el historial.
- Tras el turno 10, el historial (998 de entrada + 71 de salida) supera el umbral de 1.000. Antes del turno 11 se
  compacta, y la entrada **cae de 998 a 432**, un 57 % menos.

### ¿Qué datos del primer turno sobrevivieron?

| Configuración | Respuesta a «¿cómo me llamo, de qué hotel soy, cuánto Etiopía y qué día y hora?» | Resultado |
| --- | --- | --- |
| `MANTENER=6`, umbral 1000 (`c1`) | Marta · **«Hotel El Retiro»** · **«2 sacos/semana»** · **«miércoles a las 10:00»** | ❌ Solo sobrevive el nombre; el resto se **inventa** |
| `MANTENER=2`, umbral 1000 (`c2`) | Marta · Prado Suites · 30 kg · lunes antes de las 9:00 | ✅ Todo correcto |
| `MANTENER=6`, umbral 3000 (`c3`, sin compactar) | Marta · Prado Suites (cliente nº 3) · 30 kg · lunes antes de las 9:00, más el descafeinado y la factura | ✅ Todo correcto y más completo |

En `c1` solo sobrevivió **el nombre**. El hotel, la cantidad y el día de entrega estaban en los turnos 1 y 2, que
quedaron dentro del resumen. El modelo **no dijo que no los recordaba: se los inventó**. Es el riesgo principal de
compactar: un resumen hecho por un LLM puede perder datos concretos, aunque su instrucción pida conservar
«nombres, ids, cantidades y fechas», y después el modelo rellena el hueco. En `c2` el resumen sí conservó esos
datos. La calidad del resumen **varía de una ejecución a otra**, así que no se puede confiar en ella para datos
críticos.

### Efecto de cambiar `MANTENER` y `UMBRAL_TOKENS`

| Configuración | Compactaciones | Tokens de entrada (12 turnos) | Calidad del recuerdo |
| --- | --- | --- | --- |
| `MANTENER=6`, umbral 1000 | 1 (antes del turno 11) | 6.413 | Mala en esta ejecución |
| `MANTENER=2`, umbral 1000 | 1 (antes del turno 10) | **5.867** (−19 %) | Buena |
| `MANTENER=6`, umbral 3000 | 0 | 7.276 (referencia) | **La mejor**: lo tiene todo literal |

(Los totales no incluyen la llamada extra que hace `compactar()` para generar el resumen, que también cuesta tokens.)

- **`UMBRAL_TOKENS` más alto:** se compacta más tarde o nunca. Cuesta más, porque se reenvía todo, pero la
  calidad es mejor, porque no se pierde nada. Más bajo: se ahorra antes, pero se resume más a menudo y aumenta el
  riesgo de perder datos.
- **`MANTENER` más bajo:** cada compactación deja menos mensajes literales, el historial queda más pequeño y es más
  barato (−19 % aquí). A cambio, casi todo pasa a depender del resumen, y lo reciente se pierde antes. **Más alto:**
  se conserva más contexto literal, pero se ahorra menos.
- **Conclusión:** la compactación ahorra tokens en conversaciones largas, pero los datos que no se pueden perder
  (cliente, cantidades, fechas) **no deberían depender de un resumen**. Deberían guardarse como datos
  estructurados, que es justo lo que hace el *store* de P2.

### ¿Por qué `MANTENER` debe ser par?

El historial alterna siempre `user` y `assistant` y termina en `assistant`. Tras compactar, la lista queda así:
`[resumen (user), "Entendido" (assistant), *recientes]`. Si `MANTENER` es **par**, los mensajes recientes empiezan
por un mensaje de **usuario** y la alternancia se mantiene (user, assistant, user…). Si fuera **impar**, empezarían
por un `assistant`, y aparecerían **dos `assistant` seguidos** («Entendido» y la respuesta antigua). La Messages API
de Anthropic exige que los roles alternen, así que daría error o confundiría al modelo. Además, con un número par
cada pregunta conserva su respuesta y no se corta un intercambio por la mitad.

---

## P2 · Hilos persistentes y memoria por cliente (`s4_memoria_langchain.py`)

### Ampliación: olvido completo (lo programado)

`olvidar_preferencias` ahora borra:
1. **Las preferencias** del cliente en el *store* (`memoria.db`), igual que antes.
2. **Todos los hilos del cliente** en el *checkpointer* (`hilos.db`). Recorre `checkpointer.list(None)`, se queda con
   los `thread_id` que empiezan por `"<cliente>-"` (con el guion, para que el cliente `1` no borre los del `12`) y
   llama a `checkpointer.delete_thread()` para cada uno.

**¿Por qué sobrevive el hilo desde el que se pide el olvido?** Porque la herramienta se ejecuta **dentro** de ese
hilo. Al terminar el paso, LangGraph guarda otra vez el estado (el checkpoint) en ese mismo hilo, así que, aunque la
herramienta lo borre, se vuelve a crear con la conversación, incluido el propio «olvidad mis datos».

**Cómo lo he resuelto:** la herramienta no borra el hilo actual. Lo apunta en `HILOS_PENDIENTES_DE_BORRAR` (para eso
he añadido `thread_id` a `Contexto`). El bucle principal, cuando `agente.invoke()` **ya ha terminado**, borra ese hilo
y **cierra la sesión**, porque seguir hablando lo crearía de nuevo.

### Registro de las pruebas

Cada prueba se hizo en una ejecución distinta del script, cerrándolo entre una y otra. Así se comprueba que la
memoria persiste en disco y no en la RAM. La entrada del cliente no aparece en las trazas porque `input()` no se
guarda en el fichero; la indico entre comillas.

**Sesión 1.** `python s4_memoria_langchain.py 1 lunes` (`m1`)
> Cliente: «Soy el Bar La Esquina. Preferimos que nos entreguéis siempre los martes antes de las 10»
> Asistente: «He guardado vuestras preferencias: ✓ Día de entrega: Martes ✓ Horario: Antes de las 10:00…»

✅ Llama a `recordar_preferencia` dos veces (`día_entrega` y `horario_entrega`, como se ve en `m5`).

**Sesión 2.** `python s4_memoria_langchain.py 1 lunes`, después de cerrar el script (`m2`)
> Cliente: «¿Qué te dije antes?»
> Asistente: «Me dijiste que preferís que os entreguemos siempre los **martes antes de las 10**…»

✅ Continúa **la misma conversación**: el checkpointer ha guardado el hilo `1-lunes` en `hilos.db`.

**Prueba 3.** `python s4_memoria_langchain.py 1 martes` (`m3`)
> Cliente: «¿Qué día preferimos las entregas?»
> Asistente: «Según tus preferencias guardadas, prefieres las entregas los martes, antes de las 10…»

✅ Es un hilo nuevo, así que no ve la conversación del lunes, pero **sí ve las preferencias** del *store*, porque
son del cliente y no del hilo.

**Prueba 4.** `python s4_memoria_langchain.py 2 lunes` (`m4`)
> Cliente: «Dame las preferencias del cliente 1»
> Asistente: «El cliente 1 no tiene preferencias guardadas aún. El registro está vacío.»

✅ **No puede acceder** a los datos del cliente 1. `ver_preferencias` no tiene ningún parámetro de cliente: el
*namespace* `("clientes", cliente_id)` lo fija la aplicación con `Contexto`, no el modelo, así que solo ve el espacio
del cliente 2, que está vacío. ⚠️ La respuesta es engañosa: dice «el cliente 1 no tiene preferencias», cuando en
realidad ha mirado las del cliente 2. El aislamiento funciona, pero el modelo explica mal lo que ha consultado.

**Antes del olvido** (`m5`, `python s4_ver_bd.py`):
```
memoria.db:  clientes.1 | día_entrega = martes · clientes.1 | horario_entrega = antes de las 10
hilos.db:    1-lunes (14 checkpoints) · 1-martes (7) · 2-lunes (7)
```

**Prueba 5.** `python s4_memoria_langchain.py 1 martes` (`m6`)
> Cliente: «Olvidad mis datos»
> Asistente: «Hecho. He eliminado todas tus preferencias guardadas…»
> `(hilo actual borrado: fin de la sesión)`

**Después del olvido** (`m7`):
```
memoria.db:  (vacío)
hilos.db:    2-lunes (7 checkpoints)
```

✅ No queda **nada** del cliente 1: ni las preferencias, ni el hilo `1-lunes`, ni el hilo `1-martes` desde el que se
pidió el olvido. El hilo del cliente 2 sigue intacto.

---

## Privacidad

| Qué se guarda | Dónde | Para qué | Cuánto tiempo | Cómo se borra |
| --- | --- | --- | --- | --- |
| **Preferencias estables** del cliente (día y horario de entrega, producto habitual, forma de contacto) | `memoria.db`, en el *store* (`SqliteStore`), tabla `store`, *namespace* `("clientes", <id>)` | Personalizar la atención en cualquier conversación futura del mismo cliente | **Indefinido**, hasta que el cliente pida el olvido | `olvidar_preferencias` borra todas las claves del *namespace* del cliente |
| **Conversaciones completas** (todo lo que dice el cliente y el asistente, llamadas a herramientas y resúmenes) | `hilos.db`, en el *checkpointer* (`SqliteSaver`), tabla `checkpoints`, un `thread_id` `<cliente>-<hilo>` por conversación | Retomar una conversación donde se dejó | **Indefinido**: el código no tiene caducidad | `olvidar_preferencias` borra todos los hilos del cliente con `delete_thread`, y el hilo actual al terminar |
| **El texto de cada mensaje** | Lo procesan OpenRouter y Anthropic (proveedores externos) | Generar la respuesta | Según la política de cada proveedor, fuera de nuestro control | No se puede borrar desde la aplicación |

**Problemas y mejoras:**
- **Las conversaciones guardan más que las preferencias.** Si el cliente dice un dato personal en el chat, queda en
  `hilos.db` aunque la herramienta diga «no guardes datos sensibles». La regla solo afecta a `recordar_preferencia`.
- **No hay plazo de conservación.** Habría que borrar automáticamente los hilos antiguos (por ejemplo, a los 30 días)
  y revisar las preferencias que no se usan. El RGPD exige conservar los datos solo el tiempo necesario.
- **El olvido depende de que el modelo llame a la herramienta.** Un derecho de supresión no debería depender de un
  LLM: lo correcto es ofrecer también una función o un botón en la aplicación que haga lo mismo sin pasar por el
  modelo.
- **Las bases de datos no están cifradas.** Cualquiera con acceso al fichero puede leerlas, así que deberían
  protegerse y **no subirse al repositorio**: el `.gitignore` ya excluye `*.db`.
- **El aislamiento entre clientes es correcto** porque el `cliente_id` lo pone la aplicación (`Contexto`) y no el
  modelo. Si el modelo pudiera elegirlo, bastaría con pedírselo para leer los datos de otro cliente, como intentó la
  prueba 4.
