# Resumen de MLflow

Servidor `http://mlflow:5000` · generado con `scripts/exportar_evidencia.py`.

## Corridas de evaluación (experimento `pedidos-evaluacion`)

| Corrida | exacto | exacto_publicado | exacto_propio | estado | lineas | pendientes | total | fecha_entrega | motivos_revision | contrato | errores | extraccion_p50_s | extraccion_p95_s | latencia_p95_s | costo_por_1000_pedidos_usd | tokens_entrada_medios | tokens_salida_medios |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `reglas` | 0.914 | 1.000 | 0.750 | 0.945 | 0.938 | 0.945 | 0.938 | 0.984 | 0.945 | 1.000 | 0.000 | 0.000 | 0.001 | 1.036 | 0.000 | 0.000 | 0.000 |
| `llm:google/gemini-3.5-flash-lite:v2` | 0.984 | 1.000 | 0.955 | 0.992 | 0.984 | 0.992 | 0.984 | 1.000 | 0.992 | 1.000 | 0.000 | 1.626 | 2.744 | 3.131 | 1.449 | 4235.047 | 144.789 |
| `llm:google/gemini-3.5-flash-lite:v1` | 0.969 | 0.976 | 0.955 | 1.000 | 0.977 | 0.992 | 0.977 | 1.000 | 1.000 | 1.000 | 0.000 | 1.583 | 3.769 | 4.129 | 1.423 | 3407.727 | 160.172 |
| `llm:google/gemini-3.8-flash:v2` | 0.984 | 1.000 | 0.955 | 0.984 | 0.984 | 0.984 | 0.984 | 0.984 | 0.984 | 0.984 | 2.000 | 4.429 | 8.040 | 8.279 | 5.031 | 4240.881 | 500.841 |

## Trazas de la API (experimento `pedidos-whatsapp`)

- Trazas: 135
- Por estado del pedido: {'requiere_revision': 47, 'error': 1, 'confirmado': 77, 'fuera_de_alcance': 10}
- Por extractor: {'llm:google/gemini-3.5-flash-lite:v2': 134, '—': 1} · respaldo usado: {'false': 134, '—': 1}
- Latencia registrada en la traza: p50 1.197 s, máx 1.997 s
- Costo total registrado: USD 0.18956 en 134 solicitudes

### Traza de ejemplo `tr-a95eec31e39c75e5ad65920c319a28d7`

Entrada: `{"solicitud": {"cliente_id": "C001", "fecha_hora": "2026-11-23 15:20:00", "mensajes": ["Buenas, mándeme 2 fardos de kola 600, una caja de aceite", "y 48 latas de energía max"]}}`

- `interpretar_pedido` (CHAIN) 1.615 s
  - `extraccion` (PARSER) 1.613 s · extractor llm:google/gemini-3.5-flash-lite:v2 · respaldo False · costo USD 0.00058186
    - `extraer_pedido` (CHAIN) 1.613 s
      - `RunnableParallel<raw>` (CHAIN) 1.596 s
        - `ChatOpenRouter` (CHAT_MODEL) 1.592 s · tokens 4247 + 151
      - `RunnableWithFallbacks` (CHAIN) 0.015 s
        - `RunnableAssign<parsed,parsing_error>` (CHAIN) 0.013 s
          - `RunnableParallel<parsed,parsing_error>` (CHAIN) 0.012 s
            - `RunnableSequence` (CHAIN) 0.007 s
              - `RunnableLambda` (CHAIN) 0.002 s
              - `PydanticOutputParser` (CHAIN) 0.001 s
            - `RunnableLambda` (CHAIN) 0.001 s
  - `aplicar_politicas` (CHAIN) 0.000 s

