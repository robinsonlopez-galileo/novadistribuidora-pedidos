#!/usr/bin/env bash
# Prueba de punta a punta del docker compose (la usa la CI con datos sintéticos y sin clave de OpenRouter):
# levanta API y MLflow, interpreta un pedido, verifica la traza en MLflow, detiene MLflow y comprueba que
# la API sigue respondiendo con /health "degradado", y que vuelve a "mlflow: true" al reiniciarlo.
set -euo pipefail

API=${API:-http://localhost:8000}
MLFLOW=${MLFLOW:-http://localhost:5000}
PEDIDO='{"cliente_id":"C001","fecha_hora":"2026-11-23T15:20","mensajes":["Buenas, mándeme 2 fardos de kola 600","y una caja de aceite"]}'

esperar() {  # esperar <descripción> <comando> <segundos>
  local limite=$((SECONDS + $3))
  until eval "$2" >/dev/null 2>&1; do
    if (( SECONDS > limite )); then echo "ERROR: $1 no ocurrió en $3 s"; docker compose logs --tail 80; exit 1; fi
    sleep 2
  done
  echo "OK: $1"
}

salud() { curl -sf "$API/health"; }

esperar "la API responde /health" "salud" 120
esperar "MLflow responde" "curl -sf $MLFLOW/health" 120
esperar "la API ve a MLflow" "salud | grep -q '\"mlflow\":true'" 60

respuesta=$(curl -sf -X POST "$API/v1/pedidos/interpretar" -H 'content-type: application/json' -d "$PEDIDO")
echo "$respuesta"
echo "$respuesta" | grep -q '"sku":"B01","cantidad":2' || { echo "ERROR: línea de kola esperada"; exit 1; }
echo "$respuesta" | grep -q '"motivo":"producto_ambiguo"' || { echo "ERROR: aceite debía ser ambiguo"; exit 1; }
codigo=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/v1/pedidos/interpretar" \
  -H 'content-type: application/json' -d '{"cliente_id":"C001","fecha_hora":"23/11/2026","mensajes":["x"]}')
[[ "$codigo" == "422" ]] || { echo "ERROR: se esperaba 422 y llegó $codigo"; exit 1; }
codigo=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/v1/pedidos/interpretar" \
  -H 'content-type: application/json' -d '{"cliente_id":"C999","fecha_hora":"2026-11-23T15:20","mensajes":["x"]}')
[[ "$codigo" == "404" ]] || { echo "ERROR: se esperaba 404 y llegó $codigo"; exit 1; }
echo "OK: contrato, 422 y 404"

EXP=$(curl -sf "$MLFLOW/api/2.0/mlflow/experiments/get-by-name?experiment_name=pedidos-whatsapp" \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['experiment']['experiment_id'])")
esperar "la traza llegó a MLflow (experimento $EXP)" "curl -sf -X POST $MLFLOW/api/3.0/mlflow/traces/search \
  -H 'content-type: application/json' -d '{\"locations\":[{\"type\":\"MLFLOW_EXPERIMENT\",\"mlflow_experiment\":{\"experiment_id\":\"'$EXP'\"}}],\"max_results\":1}' \
  | grep -q interpretar_pedido" 60

docker compose stop mlflow
esperar "/health pasa a degradado sin MLflow" "salud | grep -q '\"mlflow\":false'" 30
inicio=$(date +%s%N)
curl -sf -X POST "$API/v1/pedidos/interpretar" -H 'content-type: application/json' -d "$PEDIDO" >/dev/null
echo "OK: la API responde sin MLflow en $(( ($(date +%s%N) - inicio) / 1000000 )) ms"

docker compose start mlflow
esperar "MLflow vuelve y /health lo refleja" "salud | grep -q '\"mlflow\":true'" 120
echo "Prueba de punta a punta superada"
