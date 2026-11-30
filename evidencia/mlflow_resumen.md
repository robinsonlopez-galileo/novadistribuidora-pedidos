# Resumen de MLflow

Servidor `http://127.0.0.1:5000` · generado con `scripts/exportar_evidencia.py`.

## Corridas de evaluación (experimento `pedidos-evaluacion`)

| Corrida | exacto | exacto_publicado | exacto_propio | estado | lineas | pendientes | total | fecha_entrega | motivos_revision | contrato | errores | extraccion_p50_s | extraccion_p95_s | latencia_p95_s | costo_por_1000_pedidos_usd | tokens_entrada_medios | tokens_salida_medios |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `reglas` | 0.914 | 1.000 | 0.750 | 0.945 | 0.938 | 0.945 | 0.938 | 0.984 | 0.945 | 1.000 | 0.000 | 0.000 | 0.001 | 0.656 | 0.000 | 0.000 | 0.000 |

## Trazas de la API (experimento `pedidos-whatsapp`)

- Trazas: 135
- Por estado del pedido: {'requiere_revision': 51, 'error': 1, 'confirmado': 75, 'fuera_de_alcance': 8}
- Por extractor: {'reglas': 134, '—': 1} · respaldo usado: {'false': 134, '—': 1}
- Latencia registrada en la traza: p50 0.001 s, máx 0.006 s
- Costo total registrado: USD 0.00000 en 134 solicitudes

### Traza de ejemplo `tr-fd1721c608046664ea2ebac6fc5052be`

Entrada: `{"solicitud": {"cliente_id": "C001", "fecha_hora": "2026-11-23 15:20:00", "mensajes": ["Buenas, mándeme 2 fardos de kola 600, una caja de aceite", "y 48 latas de energía max"]}}`

- `interpretar_pedido` (CHAIN) 0.006 s
  - `extraccion` (PARSER) 0.001 s · extractor reglas · respaldo False · costo USD 0.0
  - `aplicar_politicas` (CHAIN) 0.000 s

