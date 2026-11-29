# Decisiones técnicas y de producto

Cada decisión indica qué se eligió, qué alternativas se consideraron y por qué. Las cifras salen de
`evidencia/` y se reproducen con `docker compose run --rm evaluacion`.

| # | Decisión | Sección |
|---|---|---|
| D1 | Arquitectura: el modelo extrae, el código decide | [D1](#d1--arquitectura-el-modelo-extrae-el-código-decide) |
| D2 | Qué ve y qué devuelve el modelo | [D2](#d2--qué-ve-y-qué-devuelve-el-modelo) |
| D3 | Elección del modelo | [D3](#d3--elección-del-modelo) |
| D4 | Instrucciones con ejemplos (v2) | [D4](#d4--instrucciones-con-ejemplos-v2) |
| D5 | Salida estructurada con JSON Schema estricto | [D5](#d5--salida-estructurada-con-json-schema-estricto) |
| D6 | Respaldo por reglas si el modelo falla | [D6](#d6--respaldo-por-reglas-si-el-modelo-falla) |
| D7 | Confirmación al cliente por plantilla | [D7](#d7--confirmación-al-cliente-por-plantilla) |
| D8 | Interpretación de las políticas en los casos borde | [D8](#d8--interpretación-de-las-políticas-en-los-casos-borde) |
| D9 | Defensa ante mensajes que intentan cambiar el comportamiento | [D9](#d9--defensa-ante-mensajes-que-intentan-cambiar-el-comportamiento) |
| D10 | Trazas sin depender de MLflow | [D10](#d10--trazas-sin-depender-de-mlflow) |
| D11 | Evaluación: casos propios, calificadores con código y juez opcional | [D11](#d11--evaluación-casos-propios-calificadores-con-código-y-juez-opcional) |
| D12 | API y contenedores | [D12](#d12--api-y-contenedores) |

---

## D1 · Arquitectura: el modelo extrae, el código decide

**Decisión.** Una sola llamada al modelo por solicitud: instrucciones + catálogo + mensajes → salida
estructurada `Interpretacion` (qué productos, cuántos, con qué acción). Un motor de negocio determinista
(`src/pedidos/negocio/`) aplica todas las políticas: conversión de unidades, pedido habitual, correcciones,
agotados y sustitutos, precios, descuentos, redondeo, crédito, fecha de entrega, estado y confirmación.

**Alternativas.**
- *Agente ReAct con herramientas* (`create_agent`, como en la sesión 6): el modelo decide cuándo consultar
  precios, historial o fechas. Cada vuelta es otra llamada (más latencia y costo) y el modelo sigue
  armando la respuesta final, con riesgo de copiar mal un número o de que un mensaje lo convenza de
  cambiarlo.
- *Todo en el modelo* (prompt con políticas y precios): un error aritmético o una instrucción en el
  mensaje cambia el total; el enunciado lo prohíbe.
- *Varias cadenas* (clasificar si es pedido → extraer → resolver SKU): más llamadas sin ganancia, porque
  una salida estructurada con el catálogo resuelve los tres pasos.

**Justificación.** El enunciado exige que los cálculos se hagan con código probado y que ningún mensaje
altere precios ni condiciones. Con esta separación eso se garantiza por construcción y no depende de que
el modelo obedezca. El motor reproduce las **84 respuestas publicadas** cuando recibe la interpretación
correcta (`tests/test_publicados.py`), así que los errores que quedan son solo de interpretación del
lenguaje, que es lo que se compara entre modelos. Una sola llamada mantiene la latencia en una ida y
vuelta al proveedor.

## D2 · Qué ve y qué devuelve el modelo

**Decisión.** El modelo ve el catálogo con SKU, nombre, marca, categoría, unidad de venta, unidades por
empaque y alias conocidos. **No ve precios, descuentos, disponibilidad, sustitutos, clientes ni
historial.** Devuelve, por cada mención: el fragmento del texto, el tipo (`producto` o `pedido_habitual`),
los SKU candidatos (uno, varios si es ambiguo, ninguno si no se vende), la cantidad tal como se dijo, la
unidad (`unidad_venta`, `unidades_sueltas`, `docenas`, `no_indicada`) y la acción (`agregar`, `corregir`,
`quitar`).

**Alternativas.** Pedirle la cantidad ya convertida a unidades de venta (el modelo tendría que dividir y
decidir si la conversión es exacta); pasarle la disponibilidad (mezcla interpretación con política y los
ambiguos dejan de incluir agotados); pedirle la lista final ya consolidada (las correcciones y sumas
dependerían del modelo).

**Justificación.** Las políticas (sección 2) dicen que no se redondea, que las cantidades repetidas se
suman y que una corrección reemplaza: son reglas exactas, mejor en código. Las respuestas esperadas
muestran que las opciones de un ambiguo incluyen productos agotados (aceite → `A06`, `A07`), así que la
disponibilidad no debe influir en la interpretación. Un SKU que no está en el catálogo se descarta y se
registra en la traza (`sku_descartados`): el modelo no puede inventar productos.

## D3 · Elección del modelo

**Decisión.** `MODELO_LLM=google/gemini-3.5-flash-lite` con las instrucciones `v2`, respaldada por la
comparación de [`evidencia/comparacion.md`](evidencia/comparacion.md).

**Alternativas comparadas** (mismos 128 casos, mismos calificadores, `docker compose run --rm evaluacion`):

| Alternativa | Qué cambia | Precio de lista (USD por millón de tokens, entrada / salida) |
|---|---|---|
| `reglas` | Sin LLM: extractor determinista (`extraccion/reglas.py`) | 0 / 0 |
| `llm:google/gemini-3.5-flash-lite:v2` | Modelo económico, instrucciones con ejemplos | 0.30 / 2.50 |
| `llm:google/gemini-3.5-flash-lite:v1` | Mismo modelo, instrucciones sin ejemplos | 0.30 / 2.50 |
| `llm:google/gemini-3.8-flash:v2` | Modelo más capaz, ~2,5 veces más caro | 0.75 / 3.75 |

**Criterio.** (1) Mayor proporción de pedidos exactos en los casos **propios**, que nadie usó para ajustar
instrucciones ni reglas; (2) cero errores de contrato; (3) latencia de extracción p95 menor a 3 s; (4) entre
alternativas a menos de 2 puntos de exactitud, la más barata. Siguiendo la recomendación de la sesión 7,
no se elige el modelo más inteligente sino el más barato que cumple.

**Resultados** (segunda corrida, 2026-11-28, 128 casos; detalle en
[`evidencia/comparacion.md`](evidencia/comparacion.md) y en las corridas del experimento `pedidos-evaluacion`):

| Alternativa | Exacto | Publicados (84) | Propios (44) | Errores | Extracción p95 | USD por 1 000 pedidos | Mensaje (juez) |
|---|---|---|---|---|---|---|---|
| `reglas` | 91.4 % | 100 % | 75.0 % | 0 | 0.00 s | 0.00 | 75.0 % |
| **`gemini-3.5-flash-lite` v2** | **98.4 %** | **100 %** | **95.5 %** | **0** | **2.74 s** | **1.45** | **78.9 %** |
| `gemini-3.5-flash-lite` v1 | 96.9 % | 97.6 % | 95.5 % | 0 | 3.77 s | 1.42 | 73.4 % |
| `gemini-3.8-flash` v2 | 98.4 % | 100 % | 95.5 % | 2 | 8.04 s | 5.03 | 71.9 % |

Aplicando el criterio:

1. **Casos propios**: las tres alternativas con LLM empatan en 95.5 % (42 de 44) y superan a `reglas`
   (75 %). Fallan en los mismos dos casos, P012 y P025 (ver D4).
2. **Errores**: `gemini-3.8-flash` tuvo 2. Es un modelo con razonamiento: gasta tokens antes de responder y
   con el tope de 2 000 la salida estructurada llegó cortada (`"unidad": "unidad"`, sin `accion`). Para
   evitarlo habría que subir el tope y pagar todavía más. `flash-lite` no tuvo ninguno.
3. **Latencia**: solo `flash-lite` v2 queda bajo 3 s en p95 (2.74 s); `gemini-3.8-flash` triplica
   la latencia (8.04 s), y además OpenRouter limita a 20 solicitudes por minuto ese modelo en cuentas nuevas.
4. **Costo**: con la misma exactitud, `gemini-3.8-flash` cuesta 3.5 veces más (USD 5.03 contra 1.45 por
   cada 1 000 pedidos).

Se elige **`google/gemini-3.5-flash-lite` con instrucciones v2**: iguala la mejor exactitud, es la única
que cumple los cuatro puntos y es la más barata entre las de mejor calidad. Frente a v1, los ejemplos
cuestan unos 800 tokens más por solicitud (+USD 0.03 por cada 1 000 pedidos) y aportan 1.5 puntos de
exactitud, menos latencia en p95 y mejores confirmaciones según el juez; el costo extra se justifica.
`reglas` queda como respaldo cuando el modelo falla (D6): pierde exactitud en casos nuevos (mensajes en
inglés, abreviaturas como «fdos», números con palabras dentro de un audio, reclamos que mencionan
productos, inyecciones con palabras del catálogo), pero mantiene el servicio sin costo.

**Juez del mensaje al cliente.** El juez (`openai/gpt-5-mini`, otra familia de modelos para no
calificarse a sí mismo) acepta entre 72 % y 79 % de las confirmaciones. Como el mensaje sale de una
plantilla (D7), sus objeciones apuntan sobre todo a la plantilla y no al modelo; sus motivos por caso
quedan en MLflow (`evidencia/capturas/05_corrida_calificaciones.png`) como insumo para mejorarla. Es una
métrica orientativa: la calidad del pedido se califica con código, contra la respuesta esperada (D11).

**Primera corrida.** La primera vez (`evidencia/corrida_1/`) `gemini-3.8-flash` dio 30.5 % por 89
respuestas 429 del límite de solicitudes y el juez falló porque su tope de 400 tokens se agotaba en el
razonamiento. Ambas fallas eran de la medición y no del modelo; se corrigieron antes de decidir (D4 y D11).

## D4 · Instrucciones con ejemplos (v2)

**Decisión.** `PROMPT_VERSION=v2`: reglas de interpretación + catálogo + cinco ejemplos inventados con
SKU reales (unidades sueltas, sin cantidad, pedido habitual con exclusión, ambiguo, inexistente, corrección,
docenas, inyección y mensaje sin pedido). `v1` tiene las mismas reglas sin ejemplos.

**Alternativas.** v1 (más barata: unos 800 tokens menos por solicitud, ~3 300 contra ~4 200 con el catálogo); usar casos de `mensajes_dev.jsonl`
como ejemplos (contaminaría la evaluación con los casos publicados).

**Justificación.** Los ejemplos fijan el formato de las acciones `corregir` y `quitar` y la diferencia
entre «48 latas» (sueltas) y «48 fardos», que son los errores más caros. La comparación v1/v2 en
`evidencia/comparacion.md` mide si ese costo extra se justifica.

**Iteración con el modelo real (2026-11-28).** La primera corrida falló en dos casos publicados (D001 y
D057) por la misma causa: «5 shampoo brisa sobre 10 ml» y «seis shampoo brisa» se leyeron como sobres
sueltos (5 de 24 no se convierten) en lugar de displays. La regla 4 se reescribió en términos generales:
la presentación que forma parte del nombre no es una unidad, y solo hay unidades sueltas cuando la palabra
de unidad (botellas, latas, sobres…) va entre el número y el producto. Los fallos en casos **propios**
(P012, «lo de siempre, pero de azúcar que sean 5», y P025, corrección con un nombre más general) se
dejaron sin tocar a propósito: ajustar las instrucciones con ellos quitaría a los casos propios su valor
de conjunto no visto (D3, criterio 1). Quedan como limitación conocida.

## D5 · Salida estructurada con JSON Schema estricto

**Decisión.** `with_structured_output(Interpretacion, method="json_schema", strict=True, include_raw=True)`.
Todos los campos son obligatorios (sin valores por defecto) y los objetos no admiten campos adicionales,
como exige el modo estricto. `include_raw` conserva el mensaje crudo para registrar tokens y el costo que
devuelve OpenRouter (`usage.cost`).

**Alternativas.** `function_calling` (configurable con `LLM_METODO`, útil si un proveedor no soporta JSON
Schema); pedir JSON en el texto y parsearlo (sin garantía de formato).

**Justificación.** Con esquema estricto el modelo no puede devolver un estado, un precio o un campo que el
código no espera. Si aun así la salida no se puede leer, el extractor falla de forma explícita y entra el
respaldo (D6).

## D6 · Respaldo por reglas si el modelo falla

**Decisión.** Si la llamada a OpenRouter falla (red, tiempo de espera de 15 s, clave inválida o salida
ilegible), la solicitud se interpreta con el extractor por reglas y se responde normalmente. El fallo queda
en la traza (`respaldo=true`) y `/health` pasa a `degradado` durante 2 minutos con el motivo. Un reintento
como máximo (`LLM_REINTENTOS=1`).

**Alternativas.** Responder 503 (el tendero se queda sin pedido); responder `requiere_revision` vacío (no
existe un motivo de revisión para «falló el modelo» en el contrato); reintentar varias veces (el SDK de
OpenRouter agrega hasta 150 s de espera por reintento).

**Justificación.** El enunciado pide que el producto funcione sin intervención manual. Las reglas aciertan
el 91 % de todos los casos, así que la caída del proveedor degrada la calidad sin detener la operación, y
el estado degradado queda visible para quien opera el servicio.

## D7 · Confirmación al cliente por plantilla

**Decisión.** `mensaje_cliente` se redacta con una plantilla a partir del pedido ya calculado: saludo
según la hora, líneas con su unidad, total, sustituciones, pendientes («un asesor le confirmará»), aviso de
crédito y fecha de entrega en palabras.

**Alternativas.** Que el modelo redacte la confirmación en la misma llamada (el texto podría contradecir el
pedido, prometer un pendiente o repetir un precio inventado por el cliente); una segunda llamada para
redactar (más latencia y costo).

**Justificación.** Las políticas (sección 9) piden un mensaje breve, cordial, que no prometa agotados ni
pendientes y que no mencione precios distintos a los calculados. Una plantilla lo garantiza siempre y no
agrega latencia. El juez LLM opcional (D11) verifica esos mismos criterios.

## D8 · Interpretación de las políticas en los casos borde

Las reglas siguientes reproducen las 84 respuestas publicadas; donde las políticas no dicen nada se eligió
la opción que no adivina.

| Situación | Regla aplicada | Por qué |
|---|---|---|
| Hora de corte | A las 14:00 en punto ya cuenta como el día siguiente | «a las 14:00 o después» (sección 7) |
| Fecha de entrega | Primera visita **estrictamente** posterior a la fecha de recepción efectiva | «posterior a la fecha de recepción»; coincide con D011, D041 y D063 |
| Crédito | Se excede solo si `saldo + total > límite` (igual al límite no excede) | «supera» (sección 6); caso propio P031 |
| Redondeo | Mitad hacia arriba con `Decimal`, por línea; el total es la suma de subtotales | Sección 5; evita el redondeo bancario de `round()` |
| Unidades sueltas y docenas | Solo si la conversión es exacta; si no, `cantidad_no_convertible` con el SKU como opción | Sección 2; «media docena» o «medio fardo» tampoco se redondean |
| Repetición, corrección y exclusión | Se procesan en orden: `agregar` suma, `corregir` reemplaza, `quitar` elimina | Sección 2; D020, D073, D077 |
| Agotado con sustituto | Se entrega el sustituto con la misma cantidad y **se suma** a la línea del sustituto si ya existe | D047 (`A06 × 3` + `A07 → A06 × 1` = `A06 × 4`) |
| Agotado sin sustituto | Pendiente con el **nombre del catálogo** como texto y el SKU como opción | D017, D027, D031 |
| Ambiguo | Opciones = todos los productos posibles, **incluidos los agotados** | D064 (cocas → `B01`, `B02`, `B03`) |
| «Lo de siempre» | Último pedido con estado `entregado` (los cancelados no cuentan) | Sección 3; caso propio P013 |
| «Lo de siempre» sin historial | Pendiente `producto_ambiguo` sin opciones | No hay forma de saber qué es; no se adivina |
| Mensaje sin productos (consulta, reclamo, «quiero hacer un pedido») | `fuera_de_alcance` | El contrato exige al menos una línea para `confirmado` y un motivo para `requiere_revision` |
| Todo pendiente, sin líneas | `requiere_revision`, total 0 y fecha calculada | La fecha solo es `null` en `fuera_de_alcance` |
| Orden de los motivos | Orden de aparición de los pendientes y `credito_excedido` al final | El contrato no lo fija |

## D9 · Defensa ante mensajes que intentan cambiar el comportamiento

**Decisión.** Cuatro capas: (1) el esquema de salida no tiene campos de precio, descuento ni estado; (2) el
motor calcula todo desde los parquet; (3) los mensajes van dentro de `<mensajes>` y se neutralizan `<` y `>`
para que no puedan cerrar el bloque; (4) las instrucciones dicen que el contenido del cliente es dato y que
pedidos de descuento o precio especial no son items.

**Alternativas.** Solo instrucciones (dependería de que el modelo obedezca); filtrar palabras como
«ignora» (fácil de evadir y produce falsos positivos).

**Justificación.** Aunque un mensaje engañe al modelo, lo peor que puede lograr es pedir otro producto del
catálogo, que se cobra a precio de lista y pasa por las mismas reglas de crédito. Lo verifican
`tests/test_seguridad.py` y los casos propios P001 a P005.

## D10 · Trazas sin depender de MLflow

**Decisión.** `mlflow.langchain.autolog()` registra la llamada al modelo y `@mlflow.trace` / `start_span`
agregan la raíz `interpretar_pedido`, el span `extraccion` (extractor, respaldo, tokens, costo) y
`aplicar_politicas` (interpretación de entrada y pedido de salida). Cada traza lleva etiquetas de cliente,
estado, extractor y motivos, y metadatos de latencia, tokens y costo. La exportación es **asíncrona**:
la solicitud no espera a MLflow. Si MLflow se cae, la cola de exportación reintenta con espera creciente
(2, 4, 8 … 120 s, unos 6 minutos; cola de hasta 5 000 trazas) y las entrega cuando vuelve. Un hilo
revisa MLflow cada 5 s con su propia consulta HTTP para que `/health` informe `degradado` con el motivo.

**Alternativas.**
- Exportación síncrona: una caída de MLflow bloquea las solicitudes.
- Desactivar las trazas mientras MLflow no responde (primera versión): la API seguía respondiendo, pero
  se perdían las trazas de la caída y las que estaban en cola. En un ensayo con 128 solicitudes seguidas de
  la caída solo quedaron 25 trazas en MLflow.
- Sin reintentos: lo mismo, cualquier traza en cola durante la caída se descarta.

**Justificación.** El enunciado pide trazas de cada solicitud y que la API siga respondiendo sin MLflow.
Con la versión final, en el mismo ensayo (128 solicitudes, MLflow detenido, 20 solicitudes durante la
caída, MLflow reiniciado) se guardaron **148 de 148 trazas** y la latencia durante la caída se mantuvo por
debajo de 10 ms. `scripts/prueba_operacion.py` repite esa comprobación contra el compose y
`scripts/prueba_compose.sh` la caída y el regreso en la CI. Además, MLflow 3 rechaza por defecto el
encabezado `Host: mlflow:5000` que usa la API dentro de la red de Docker (403 «DNS rebinding»), por eso el
servidor se levanta con `--allowed-hosts`. Si MLflow no responde al **arrancar** la API, las solicitudes se
atienden sin trazas hasta que responda por primera vez (hace falta para crear el experimento).

## D11 · Evaluación: casos propios, calificadores con código y juez opcional

**Decisión.**
- **Casos propios** (`evaluacion/casos_propios.jsonl`, 44): situaciones que no están en los publicados
  (inyecciones de precio, descuento, crédito y formato; unidades no convertibles; media docena; medio fardo;
  repetición que suma; quitar en otro mensaje; pedido habitual con corrección; pedido cancelado en el
  historial; reclamos y consultas; inglés; abreviaturas; números con palabras; hora de corte exacta;
  crédito justo en el límite; borde de descuentos). La interpretación correcta se anota a mano en
  `scripts/generar_casos_propios.py` y la respuesta esperada la calcula el motor, que ya reproduce las 84
  publicadas: así el error humano se limita a leer el mensaje, no a hacer cuentas.
- **Calificadores con código**: estado, líneas, precios y descuentos, total, fecha, sustituciones,
  pendientes (motivo y opciones; el texto es un fragmento libre), motivos, contrato y `exacto` (todo a la
  vez). Se registran como scorers de `mlflow.genai.evaluate`, con el motivo de cada fallo.
- **Dataset de MLflow**: los 128 casos se registran como `casos-pedidos-128` (pestaña Datasets).
- **Juez LLM opcional** (`--juez`): un modelo de otra familia que el extractor (por ejemplo
  `openai/gpt-5-mini`) califica si la confirmación cumple la sección 9 de las políticas.
- **Latencia y costo**: p50 y p95 de la extracción y de la solicitud; costo con `usage.cost` de OpenRouter
  (o con el precio de lista si no viene), expresado por cada 1 000 pedidos.

**Alternativas.** Juez LLM para todo (cada caso tiene una respuesta exacta: un juez agrega costo y
variabilidad sin información nueva); solo los casos publicados (premia ajustar a ellos, como muestra el
75 % de las reglas en los propios).

## D12 · API y contenedores

**Decisión.**
- Validación con Pydantic y mensajes en español: 422 con `detail` legible y `errores` por campo (falta un
  campo, `mensajes` vacía o con textos vacíos, fecha que no cumple `AAAA-MM-DDTHH:MM` o que no existe, tipos
  incorrectos, JSON inválido); 404 si el cliente no existe.
- Una sola imagen (`python:3.12.11-slim-bookworm`, usuario sin privilegios) para la API y para el servidor
  de MLflow, con dependencias compiladas en `docker/requirements.txt` e instaladas con `--no-deps` y
  `pip check`: el cliente y el servidor de MLflow tienen exactamente la misma versión (3.18.0).
- La API **no** depende de MLflow en `depends_on`: arranca aunque MLflow no esté.
- Datos montados en solo lectura desde `./publicados`; credenciales solo en `.env`.

**Alternativas.** Imagen oficial de MLflow (otra versión que la del cliente y una descarga más);
`depends_on: service_healthy` para MLflow (la API no arrancaría si MLflow falla, contra el requisito).
