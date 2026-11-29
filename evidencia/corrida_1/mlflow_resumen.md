# Resumen de MLflow

Servidor `http://mlflow:5000` · generado con `scripts/exportar_evidencia.py`.

## Corridas de evaluación (experimento `pedidos-evaluacion`)

| Corrida | exacto | exacto_publicado | exacto_propio | estado | lineas | pendientes | total | fecha_entrega | motivos_revision | contrato | errores | extraccion_p50_s | extraccion_p95_s | latencia_p95_s | costo_por_1000_pedidos_usd | tokens_entrada_medios | tokens_salida_medios |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `reglas` | 0.914 | 1.000 | 0.750 | 0.945 | 0.938 | 0.945 | 0.938 | 0.984 | 0.945 | 1.000 | 0.000 | 0.000 | 0.001 | 0.912 | 0.000 | 0.000 | 0.000 |
| `llm:google/gemini-3.5-flash-lite:v2` | 0.969 | 0.976 | 0.955 | 0.977 | 0.969 | 0.977 | 0.969 | 1.000 | 0.977 | 1.000 | 0.000 | 1.637 | 3.437 | 4.005 | 1.410 | 4156.688 | 132.008 |
| `llm:google/gemini-3.5-flash-lite:v1` | 0.961 | 0.964 | 0.955 | 0.977 | 0.961 | 0.977 | 0.961 | 1.000 | 0.977 | 1.000 | 0.000 | 1.654 | 3.391 | 3.891 | 1.409 | 3340.727 | 162.648 |
| `llm:google/gemini-3.8-flash:v2` | 0.305 | 0.321 | 0.273 | 0.305 | 0.305 | 0.305 | 0.305 | 0.305 | 0.305 | 0.305 | 89.000 | 4.366 | 8.463 | 8.582 | 4.829 | 4170.333 | 453.718 |

## Trazas de la API (experimento `pedidos-whatsapp`)

- Trazas: 135
- Por estado del pedido: {'requiere_revision': 49, 'error': 1, 'confirmado': 75, 'fuera_de_alcance': 10}
- Por extractor: {'llm:google/gemini-3.5-flash-lite:v2': 134, '—': 1} · respaldo usado: {'false': 134, '—': 1}
- Latencia registrada en la traza: p50 1.101 s, máx 13.473 s
- Costo total registrado: USD 0.19002 en 134 solicitudes

### Traza de ejemplo `tr-b19fd7dd9f24e6e47b61179c5ab57c17`

Entrada: `{"solicitud": {"cliente_id": "C001", "fecha_hora": "2026-11-23 15:20:00", "mensajes": ["Buenas, mándeme 2 fardos de kola 600, una caja de aceite", "y 48 latas de energía max"]}}`

- `interpretar_pedido` (CHAIN) 1.355 s
  - `extraccion` (PARSER) 1.354 s · extractor llm:google/gemini-3.5-flash-lite:v2 · respaldo False · costo USD 0.0007223
    - `extraer_pedido` (CHAIN) 1.353 s
      - `RunnableParallel<raw>` (CHAIN) 1.337 s
        - `ChatOpenRouter` (CHAT_MODEL) 1.334 s · tokens 4180 + 215
      - `RunnableWithFallbacks` (CHAIN) 0.015 s
        - `RunnableAssign<parsed,parsing_error>` (CHAIN) 0.013 s
          - `RunnableParallel<parsed,parsing_error>` (CHAIN) 0.012 s
            - `RunnableSequence` (CHAIN) 0.005 s
              - `RunnableLambda` (CHAIN) 0.002 s
              - `PydanticOutputParser` (CHAIN) 0.001 s
            - `RunnableLambda` (CHAIN) 0.001 s
  - `aplicar_politicas` (CHAIN) 0.000 s

