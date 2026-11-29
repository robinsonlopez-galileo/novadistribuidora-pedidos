# evidencia/

Resultados de ejecutar el producto. Todo se reproduce con los scripts del repositorio; con el producto
levantado y la clave de OpenRouter en `.env`, `bash scripts/generar_evidencia.sh` los genera en orden.

| Archivo | Qué es | Cómo se genera |
|---|---|---|
| `comparacion.md` | Tabla de alternativas (calidad, latencia y costo) y análisis de fallos por caso | `docker compose run --rm evaluacion` |
| `comparacion.csv` · `comparacion.json` | Las mismas métricas en formato tabular | idem |
| `detalle_<alternativa>.csv` | Una fila por caso: cada criterio, latencias, tokens, costo y diferencias | idem (también es un artefacto de la corrida en MLflow) |
| `pruebas_operacion.md` | Casos por HTTP con su latencia, solicitudes inválidas (422 y 404), caída y regreso de MLflow con el conteo de trazas antes y después | `python scripts/prueba_operacion.py` |
| `mlflow_resumen.md` · `.json` | Corridas de evaluación con sus métricas, trazas de la API por estado y extractor, y el árbol de spans de una traza | `scripts/exportar_evidencia.py` |
| `capturas/` | Capturas de la interfaz de MLflow (trazas, detalle de una traza, corridas de evaluación, métricas, calificaciones por caso, dataset y comparación) | `python scripts/capturas_mlflow.py` |

## Corridas

- **Archivos de esta carpeta y `capturas/`**: segunda corrida con modelos reales (2026-11-28), API con
  `google/gemini-3.5-flash-lite` (v2), juez `openai/gpt-5-mini`, MLflow reiniciado desde cero antes de
  empezar. Es la evidencia de la elección del modelo (DECISIONES, D3).
- **`corrida_1/`**: primera corrida con modelos reales. Se conserva porque mostró dos fallas de medición
  que se corrigieron (límite de 20 solicitudes por minuto en `gemini-3.8-flash` y tope de tokens del juez)
  y el ajuste de la regla de unidades (DECISIONES, D3 y D4).
- **`capturas/ensayo_reglas/`**: ensayo previo sin clave de OpenRouter (`EXTRACTOR=reglas`).
