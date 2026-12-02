# E1 · Análisis de la comparativa de proveedores

Datos de `comparativa.csv`: los mismos 5 correos de clientes de Tostadero Retiro, con el mismo mensaje de sistema
("responde en español y en dos frases como máximo"), enviados a tres modelos a través de OpenRouter.
Precios de openrouter.ai/models a 16/10/2026, en USD por millón de tokens (entrada / salida).

## Resumen por modelo (media de los 5 correos)

| Modelo | Precio (in / out) | Latencia media | Tokens de salida medios | Coste medio por correo | Calidad media (1-5) |
| --- | --- | --- | --- | --- | --- |
| openai/gpt-5.4-mini | 0,75 / 4,50 | **1,31 s** | **54** | **0,000284 $** | **4,0** |
| anthropic/claude-haiku-4.5 | 1,00 / 5,00 | 1,94 s | 71 | 0,000422 $ | 3,2 |
| google/gemini-3.8-flash | 0,75 / 3,75 (con 50 % de descuento) | 4,54 s | 455 | 0,001739 $ | 3,6 |

### Criterios de calidad

He puntuado cada respuesta de 1 a 5 según: si resuelve o encauza el correo, si respeta las dos frases, si pide los
datos que faltan y, sobre todo, si **no se inventa** políticas o productos de la empresa que el modelo no conoce.

- Las respuestas mejor valoradas (5) son las del pedido de 15 kg: los tres modelos confirman el pedido y piden lo
  que falta (dirección, código de cliente, grano o molido).
- **Gemini** redacta bien, pero se inventa datos: entregas en sábado "para pedidos antes del viernes al mediodía"
  y un producto llamado "Blend Retiro" con muestras gratuitas. En atención al cliente, prometer algo que no existe
  es un problema serio.
- **Claude** rompe el personaje en la factura ("No tengo acceso a tus facturas… contacta con atención al cliente",
  cuando él *es* la atención al cliente) y en la cafetera le dice al cliente que revise la junta él mismo.
- **OpenAI** es el más prudente: cuando no sabe algo, pide el dato que falta en lugar de inventarlo.

## ¿Por qué Gemini gasta muchos más tokens de salida?

Gemini 3.8 Flash gasta de media **455 tokens de salida** por respuesta, frente a 54 de GPT-5.4 mini y 71 de
Claude Haiku 4.5, aunque los tres textos tienen una longitud parecida (dos frases).

La razón es que Gemini 3.8 Flash es un **modelo de razonamiento**: antes de escribir la respuesta genera una
"cadena de pensamiento" interna que no vemos en el texto, pero que **se factura como tokens de salida**. Es decir,
de esos ~455 tokens, solo unos 50-60 son la respuesta visible y el resto (~400) es razonamiento.

Se ve muy claro en la prueba de P3 con `max_tokens=20`: GPT y Claude devolvieron una frase cortada a los 20 tokens,
pero Gemini devolvió el **texto vacío**, porque gastó todo el presupuesto pensando y no le quedó nada para
contestar. Por eso también es el más lento (4,5 s de media): generar esos tokens extra lleva tiempo.

Para tareas sencillas como estas, ese razonamiento no mejora la respuesta y multiplica el coste y la latencia.

## ¿Qué modelo elegiría para contestar 2.000 correos al mes?

Proyección a 2.000 correos al mes, con el coste medio por correo de la tabla:

| Modelo | Coste estimado / mes | Latencia media | Calidad media |
| --- | --- | --- | --- |
| **openai/gpt-5.4-mini** | **≈ 0,57 $** | **1,31 s** | **4,0** |
| anthropic/claude-haiku-4.5 | ≈ 0,84 $ | 1,94 s | 3,2 |
| google/gemini-3.8-flash | ≈ 3,48 $ (≈ 6,96 $ sin el descuento) | 4,54 s | 3,6 |

**Elegiría `openai/gpt-5.4-mini`**, porque es el mejor en los tres criterios a la vez:

1. **Coste:** es el más barato (≈ 0,57 $/mes), unas 6 veces menos que Gemini, que además tiene un descuento
   temporal del 50 %; si se acaba, Gemini costaría unas 12 veces más.
2. **Latencia:** es el más rápido (1,31 s de media, frente a 4,54 s de Gemini), lo que importa si las respuestas
   se generan mientras el cliente espera.
3. **Calidad:** tiene la nota media más alta (4,0) y, sobre todo, no se inventa información de la empresa:
   cuando le falta un dato, lo pide.

A este volumen el coste es bajo con cualquiera de los tres, así que el factor decisivo es la calidad y la fiabilidad.
Aun así, ninguna respuesta debería enviarse sin control: el modelo no conoce los horarios, precios ni facturas
reales de Tostadero Retiro. En una versión real habría que darle esa información (o herramientas para consultarla,
lo que veremos en la sesión 2) o que una persona revise las respuestas antes de enviarlas.

*Limitación:* son solo 5 correos y una ejecución por modelo; los tiempos varían entre ejecuciones y la puntuación
de calidad es subjetiva. Para una decisión real habría que probar con más correos.
