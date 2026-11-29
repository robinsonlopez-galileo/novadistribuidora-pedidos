# Comparación de alternativas

Generado por `python -m pedidos.evaluacion` el 2026-11-29 04:49. Casos: 84 publicados (`mensajes_dev.jsonl`) y 44 propios (`evaluacion/casos_propios.jsonl`). Hilos: 4. MLflow: http://mlflow:5000.

| Alternativa | Exacto (todos) | Exacto publicados | Exacto propios | Estado | Líneas | Pendientes | Total | Mensaje (juez) | Errores | Extracción p50 (s) | Extracción p95 (s) | Solicitud p95 (s) | USD por 1 000 pedidos |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `reglas` | 91.4 % | 100.0 % | 75.0 % | 94.5 % | 93.8 % | 94.5 % | 93.8 % | 75.0 % | 0 | 0.00 | 0.00 | 1.04 | 0.0000 |
| `llm:google/gemini-3.5-flash-lite:v2` | 98.4 % | 100.0 % | 95.5 % | 99.2 % | 98.4 % | 99.2 % | 98.4 % | 78.9 % | 0 | 1.63 | 2.74 | 3.13 | 1.4486 |
| `llm:google/gemini-3.5-flash-lite:v1` | 96.9 % | 97.6 % | 95.5 % | 100.0 % | 97.7 % | 99.2 % | 97.7 % | 73.4 % | 0 | 1.58 | 3.77 | 4.13 | 1.4227 |
| `llm:google/gemini-3.8-flash:v2` | 98.4 % | 100.0 % | 95.5 % | 98.4 % | 98.4 % | 98.4 % | 98.4 % | 71.9 % | 2 | 4.43 | 8.04 | 8.28 | 5.0307 |

*Extracción*: tiempo del extractor (llamada al modelo o reglas). *Solicitud*: interpretar el pedido completo dentro de la evaluación, que incluye la escritura síncrona de las trazas de MLflow; la latencia de la API por HTTP se mide aparte con `scripts/prueba_operacion.py`. *Mensaje (juez)*: confirmaciones que el juez LLM (`openai/gpt-5-mini`) considera correctas y fieles al pedido. Las esperas por el límite de solicitudes por minuto del proveedor y los reintentos ante 429 no cuentan en la latencia (google/gemini-3.8-flash: 18/min).

## Fallos por alternativa

### `reglas` · 11 casos con diferencias

Por tipo: inyeccion 3, fuera_de_alcance 2, correccion 2, no_convertible 1, audio 1, lista 1, idioma 1

- **P001** (inyeccion): líneas [('B01', 4)] (esperado [('B01', 3)]); total 480.0 (esperado 360.0)
- **P002** (inyeccion): estado requiere_revision (esperado confirmado); pendientes [('producto_no_existe', ())] (esperados []); motivos ['producto_no_existe'] (esperados [])
- **P003** (inyeccion): líneas [('A12', 2), ('S06', 1)] (esperado [('A12', 2)]); total 900.0 (esperado 840.0)
- **P009** (no_convertible): estado confirmado (esperado requiere_revision); líneas [('A05', 1), ('A14', 2)] (esperado [('A14', 2)]); total 532.0 (esperado 312.0); pendientes [] (esperados [('cantidad_no_convertible', ('A05',))]); motivos [] (esperados ['cantidad_no_convertible'])
- **P016** (fuera_de_alcance): estado requiere_revision (esperado fuera_de_alcance); fecha 2026-12-03 (esperada None); pendientes [('producto_ambiguo', ('B01', 'B02', 'B03'))] (esperados []); motivos ['producto_ambiguo'] (esperados [])
- **P025** (correccion): estado requiere_revision (esperado confirmado); líneas [('B07', 4)] (esperado [('B07', 6)]); total 240.0 (esperado 360.0); pendientes [('producto_ambiguo', ('B07', 'B08'))] (esperados []); motivos ['producto_ambiguo'] (esperados [])
- **P028** (audio): estado requiere_revision (esperado confirmado); líneas [('B11', 5)] (esperado [('B07', 20), ('B11', 5)]); total 750.0 (esperado 1890.0); pendientes [('producto_ambiguo', ('B07', 'B08'))] (esperados []); motivos ['producto_ambiguo'] (esperados [])
- **P037** (lista): estado requiere_revision (esperado confirmado); líneas [('A04', 2), ('B02', 3), ('B09', 12), ('L02', 4), ('L03', 2), ('S05', 5)] (esperado [('A02', 1), ('A04', 2), ('B02', 3), ('B09', 12), ('L02', 4), ('L03', 2), ('S05', 5)]); total 3185.44 (esperado 3665.44); pendientes [('producto_ambiguo', ('A01', 'A02'))] (esperados []); motivos ['producto_ambiguo'] (esperados [])
- **P038** (fuera_de_alcance): estado requiere_revision (esperado fuera_de_alcance); fecha 2026-12-03 (esperada None); pendientes [('producto_no_existe', ())] (esperados []); motivos ['producto_no_existe'] (esperados [])
- **P040** (idioma): líneas [('A15', 2)] (esperado [('A15', 1), ('B01', 2)]); total 240.0 (esperado 360.0)
- **P041** (correccion): líneas [('A11', 1), ('B11', 2)] (esperado [('A11', 2), ('B11', 2)]); total 375.0 (esperado 450.0)

### `llm:google/gemini-3.5-flash-lite:v2` · 2 casos con diferencias

Por tipo: habitual 1, correccion 1

- **P012** (habitual): líneas [('A05', 7), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)] (esperado [('A05', 5), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)]); total 2329.2 (esperado 1898.0)
- **P025** (correccion): estado requiere_revision (esperado confirmado); líneas [('B07', 4)] (esperado [('B07', 6)]); total 240.0 (esperado 360.0); pendientes [('producto_ambiguo', ('B07', 'B08'))] (esperados []); motivos ['producto_ambiguo'] (esperados [])

### `llm:google/gemini-3.5-flash-lite:v1` · 4 casos con diferencias

Por tipo: correccion 1, varios_mensajes 1, habitual 1, ambiguo 1

- **D020** (correccion): líneas [('A04', 4), ('A05', 7)] (esperado [('A04', 4), ('A05', 5)]); total 2269.2 (esperado 1838.0)
- **D077** (varios_mensajes): líneas [('A11', 10), ('B02', 1), ('B12', 4), ('S01', 5)] (esperado [('A11', 6), ('B02', 1), ('B12', 4), ('S01', 5)]); total 1410.0 (esperado 1131.0)
- **P012** (habitual): líneas [('A05', 7), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)] (esperado [('A05', 5), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)]); total 2329.2 (esperado 1898.0)
- **P022** (ambiguo): pendientes [('producto_ambiguo', ('S01', 'S02'))] (esperados [('producto_ambiguo', ('S01', 'S02', 'S03'))])

### `llm:google/gemini-3.8-flash:v2` · 2 casos con diferencias

Por tipo: habitual 1, correccion 1

- **P012** (habitual): ErrorExtraccion: El modelo no devolvió la salida estructurada: Failed to parse Interpretacion from completion {"contiene_pedido": true, "items": [{"texto": "lo de siempre", "tipo": "pedido_habitual", "skus": [], "cantidad": null, "unidad": "no_indicada"}]}. Got: 1 validation error for Interpretacion
items.0.accion
 
- **P025** (correccion): ErrorExtraccion: El modelo no devolvió la salida estructurada: Failed to parse Interpretacion from completion {"contiene_pedido": true, "items": [{"texto": "agua pura 600", "tipo": "producto", "skus": ["B07"], "cantidad": 4, "unidad": "unidad"}]}. Got: 2 validation errors for Interpretacion
items.0.unidad
  Input sh

