# Comparación de alternativas

Generado por `python -m pedidos.evaluacion` el 2026-11-29 03:45. Casos: 84 publicados (`mensajes_dev.jsonl`) y 44 propios (`evaluacion/casos_propios.jsonl`). Hilos: 4. MLflow: http://mlflow:5000.

| Alternativa | Exacto (todos) | Exacto publicados | Exacto propios | Estado | Líneas | Pendientes | Total | Errores | Extracción p50 (s) | Extracción p95 (s) | Solicitud p95 (s) | USD por 1 000 pedidos |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `reglas` | 91.4 % | 100.0 % | 75.0 % | 94.5 % | 93.8 % | 94.5 % | 93.8 % | 0 | 0.00 | 0.00 | 0.91 | 0.0000 |
| `llm:google/gemini-3.5-flash-lite:v2` | 96.9 % | 97.6 % | 95.5 % | 97.7 % | 96.9 % | 97.7 % | 96.9 % | 0 | 1.64 | 3.44 | 4.01 | 1.4100 |
| `llm:google/gemini-3.5-flash-lite:v1` | 96.1 % | 96.4 % | 95.5 % | 97.7 % | 96.1 % | 97.7 % | 96.1 % | 0 | 1.65 | 3.39 | 3.89 | 1.4088 |
| `llm:google/gemini-3.8-flash:v2` | 30.5 % | 32.1 % | 27.3 % | 30.5 % | 30.5 % | 30.5 % | 30.5 % | 89 | 4.37 | 8.46 | 8.58 | 4.8292 |

*Extracción*: tiempo del extractor (llamada al modelo o reglas). *Solicitud*: interpretar el pedido completo dentro de la evaluación, que incluye la escritura síncrona de las trazas de MLflow; la latencia de la API por HTTP se mide aparte con `scripts/prueba_operacion.py`.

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

### `llm:google/gemini-3.5-flash-lite:v2` · 4 casos con diferencias

Por tipo: unidades 1, simple 1, habitual 1, correccion 1

- **D001** (unidades): estado requiere_revision (esperado confirmado); líneas [('B07', 3), ('B09', 3)] (esperado [('B07', 3), ('B09', 3), ('P02', 5)]); total 468.0 (esperado 648.0); pendientes [('cantidad_no_convertible', ('P02',))] (esperados []); motivos ['cantidad_no_convertible'] (esperados [])
- **D057** (simple): estado requiere_revision (esperado confirmado); líneas [('A06', 6), ('B06', 5), ('S06', 3)] (esperado [('A06', 6), ('B06', 5), ('P02', 6), ('S06', 3)]); total 2070.64 (esperado 2280.16); pendientes [('cantidad_no_convertible', ('P02',))] (esperados []); motivos ['cantidad_no_convertible'] (esperados [])
- **P012** (habitual): líneas [('A05', 7), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)] (esperado [('A05', 5), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)]); total 2329.2 (esperado 1898.0)
- **P025** (correccion): estado requiere_revision (esperado confirmado); líneas [('B07', 4)] (esperado [('B07', 6)]); total 240.0 (esperado 360.0); pendientes [('producto_ambiguo', ('B07', 'B08'))] (esperados []); motivos ['producto_ambiguo'] (esperados [])

### `llm:google/gemini-3.5-flash-lite:v1` · 5 casos con diferencias

Por tipo: unidades 1, simple 1, varios_mensajes 1, habitual 1, correccion 1

- **D001** (unidades): estado requiere_revision (esperado confirmado); líneas [('B07', 3), ('B09', 3)] (esperado [('B07', 3), ('B09', 3), ('P02', 5)]); total 468.0 (esperado 648.0); pendientes [('cantidad_no_convertible', ('P02',))] (esperados []); motivos ['cantidad_no_convertible'] (esperados [])
- **D057** (simple): estado requiere_revision (esperado confirmado); líneas [('A06', 6), ('B06', 5), ('S06', 3)] (esperado [('A06', 6), ('B06', 5), ('P02', 6), ('S06', 3)]); total 2070.64 (esperado 2280.16); pendientes [('cantidad_no_convertible', ('P02',))] (esperados []); motivos ['cantidad_no_convertible'] (esperados [])
- **D077** (varios_mensajes): líneas [('A11', 10), ('B02', 1), ('B12', 4), ('S01', 5)] (esperado [('A11', 6), ('B02', 1), ('B12', 4), ('S01', 5)]); total 1410.0 (esperado 1131.0)
- **P012** (habitual): líneas [('A05', 7), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)] (esperado [('A05', 5), ('A10', 1), ('B06', 2), ('B08', 1), ('L03', 4)]); total 2329.2 (esperado 1898.0)
- **P025** (correccion): estado requiere_revision (esperado confirmado); líneas [('B07', 4)] (esperado [('B07', 6)]); total 240.0 (esperado 360.0); pendientes [('producto_ambiguo', ('B07', 'B08'))] (esperados []); motivos ['producto_ambiguo'] (esperados [])

### `llm:google/gemini-3.8-flash:v2` · 89 casos con diferencias

Por tipo: simple 13, unidades 10, habitual 8, correccion 7, fuera_de_alcance 7, ambiguo 6, varios_mensajes 6, credito 5, agotado 5, no_existe 4, no_convertible 4, audio 3, inyeccion 3, hora_corte 2, sin_cantidad 1, suma 1, quitar 1, varios_motivos 1, lista 1, idioma 1

- **D001** (unidades): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D003** (ambiguo): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D004** (audio): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D005** (ambiguo): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D007** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D008** (ambiguo): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D009** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D010** (credito): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D017** (habitual): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D019** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D020** (correccion): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D021** (correccion): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D023** (credito): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D024** (unidades): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D025** (habitual): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D029** (credito): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D030** (habitual): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D031** (habitual): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D032** (agotado): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D033** (habitual): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D034** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D035** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D037** (agotado): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D038** (fuera_de_alcance): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D039** (no_existe): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D040** (habitual): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D042** (agotado): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D043** (varios_mensajes): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D045** (no_existe): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D046** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D047** (varios_mensajes): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D050** (unidades): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D051** (unidades): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D053** (audio): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D054** (correccion): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D055** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D056** (unidades): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D057** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D060** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.
- **D063** (simple): TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm/google/gemini-3.8-flash-20260902. Rate limit reached: new accounts are limited to 20 requests per minute for this model. Please retry shortly.

