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

## Ensayo local con el extractor por reglas

`capturas/ensayo_reglas/` y los archivos actuales de esta carpeta vienen de un ensayo **sin clave de
OpenRouter** (`EXTRACTOR=reglas`), con la API y un MLflow 3.18 locales: sirven como evidencia de las trazas,
la evaluación, la validación y la caída de MLflow. La comparación con los modelos de lenguaje se agrega
al ejecutar `scripts/generar_evidencia.sh` con la clave, que reescribe `comparacion.*`, `pruebas_operacion.md`
y `mlflow_resumen.*` y guarda las capturas en `capturas/`.
