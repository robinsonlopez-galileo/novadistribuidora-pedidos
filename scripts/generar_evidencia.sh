#!/usr/bin/env bash
# Genera toda la evidencia con el producto levantado (docker compose up -d --build) y la clave en .env:
#   1. comparación de alternativas en MLflow        → evidencia/comparacion.*  y detalle_*.csv
#   2. prueba de operación por HTTP y caída de MLflow → evidencia/pruebas_operacion.md
#   3. resumen exportado de MLflow                   → evidencia/mlflow_resumen.*
#   4. capturas de la interfaz de MLflow             → evidencia/capturas/*.png
# Requiere en la máquina: Python 3.10+, Google Chrome y  pip install httpx playwright
# Uso (Git Bash, en la carpeta del repositorio):  bash scripts/generar_evidencia.sh [opciones de la evaluación]
set -eu
PY=$(command -v python || command -v python3)

echo "=== 1. Comparación de alternativas (puede tardar 10 a 20 minutos) ==="
docker compose run --rm evaluacion --juez openai/gpt-5-mini "$@"

echo "=== 2. Prueba de operación ==="
"$PY" scripts/prueba_operacion.py

echo "=== 3. Resumen de MLflow ==="
docker compose run --rm --entrypoint python evaluacion scripts/exportar_evidencia.py --mlflow http://mlflow:5000

echo "=== 4. Capturas ==="
"$PY" scripts/capturas_mlflow.py

echo
echo "Listo: revise evidencia/comparacion.md y evidencia/capturas/."
