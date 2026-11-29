# NovaDistribuidora · Toma de pedidos por WhatsApp con LLMs

Laboratorio 3 de Product Development (Maestría en Data Science, Universidad Galileo).

Los tenderos de NovaDistribuidora piden por WhatsApp como hablan: «mándeme 2 fardos de kola 600, una
caja de aceite y 48 latas de energía max». Este servicio convierte esos mensajes en un pedido
estructurado y verificable: líneas con precio, descuento y subtotal, total, fecha de entrega,
sustituciones de agotados, pendientes que requieren revisión humana y una confirmación para el cliente.

```
                    ┌──────────────────────────── API (FastAPI · :8000) ────────────────────────────┐
 POST /v1/pedidos/  │  validación ──► extractor ─────────────► motor de negocio ──► respuesta       │
 interpretar ──────►│  (422/404)      LangChain + OpenRouter    código probado:      (contrato del  │
                    │                 salida estructurada       unidades, agotados,   Anexo)         │
                    │                 (respaldo: reglas)        precios, descuentos,                │
                    │                 «qué pidió»               crédito, fecha, estado              │
                    └───────────────────────────┬──────────────────────────────────────────────────┘
                                                │ trazas (asíncronas; se pausan si MLflow cae)
                                                ▼
                                   MLflow (:5000) · trazas, evaluaciones, comparación de modelos
```

El modelo de lenguaje solo identifica **qué productos y cantidades** pidió el cliente (salida
estructurada); no ve precios ni disponibilidad. Todo lo demás lo calcula código probado, por eso ningún
mensaje puede alterar precios, descuentos ni condiciones. Detalle en [DECISIONES.md](DECISIONES.md).

## Levantar el producto desde cero

Requisitos: Docker con Docker Compose v2 (en Windows, Docker Desktop con WSL 2), unos 3 GB de memoria
para Docker, los puertos 8000 y 5000 libres y una clave de [OpenRouter](https://openrouter.ai/keys).

### Paso 1 · Clonar la versión entregada

```bash
git clone https://github.com/robinsonlopez-galileo/novadistribuidora-pedidos.git
cd novadistribuidora-pedidos
git checkout entrega-lab3
```

### Paso 2 · Colocar los archivos publicados en `publicados/`

Descomprima el archivo publicado en el GES **dentro de la carpeta `publicados/`**, en la raíz del
repositorio, sin subcarpetas intermedias:

```
novadistribuidora-pedidos/
├── docker-compose.yml
└── publicados/                  ← aquí
    ├── LEEME.md                 (ya viene en el repositorio)
    ├── politicas.md
    ├── catalogo_problemas.md
    ├── datos/
    │   ├── productos.parquet
    │   ├── sinonimos.parquet
    │   ├── precios_escala.parquet
    │   ├── clientes.parquet
    │   └── historial_pedidos.parquet
    └── ejemplos/
        └── mensajes_dev.jsonl
```

```bash
unzip lab3.zip -d publicados/    # en Windows también sirve «Extraer todo» hacia publicados\
ls publicados/datos              # deben verse los cinco .parquet
```

La carpeta se monta en solo lectura; los datos no entran al repositorio ni a las imágenes. Si falta un
archivo, `GET /health` responde 503 con el nombre del archivo faltante.

### Paso 3 · Configurar el `.env`

```bash
cp .env.example .env
```

Edite `.env` y ponga su clave en `OPENROUTER_API_KEY`. El modelo indicado en `MODELO_LLM` es el que
respalda la comparación de `evidencia/` (ver [DECISIONES.md](DECISIONES.md), D3). Sin clave el servicio
también funciona, con el extractor por reglas, y `/health` lo informa como `degradado`.

### Paso 4 · Construir y levantar

```bash
docker compose up -d --build
docker compose ps                # pedidos-api y pedidos-mlflow en running
curl http://localhost:8000/health
```

`/health` responde `{"estado": "ok", ...}` cuando el modelo y MLflow están disponibles. La interfaz
de MLflow queda en http://localhost:5000 (experimento `pedidos-whatsapp`).

## Uso

```bash
curl -X POST http://localhost:8000/v1/pedidos/interpretar \
  -H "Content-Type: application/json" \
  -d '{"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20",
       "mensajes": ["Buenas, mándeme 2 fardos de kola 600, una caja de aceite", "y 48 latas de energía max"]}'
```

Respuesta (resumida): `estado: requiere_revision`, líneas `B01 × 2` y `B11 × 4` (48 latas = 4 fardos),
`total: 840.0`, `fecha_entrega: 2026-11-26`, el aceite como pendiente `producto_ambiguo` con opciones
`A06` y `A07`, y la confirmación para el cliente.

Los acentos funcionan aunque la consola los envíe en cp1252 (curl en Git Bash o cmd de Windows): la API
convierte a UTF-8 cualquier cuerpo que no lo esté, en lugar de rechazarlo.

| Situación | Respuesta |
|---|---|
| Pedido válido | 200 con el contrato del Anexo; `estado` es `confirmado`, `requiere_revision` o `fuera_de_alcance` |
| Cliente inexistente | 404 con `detail` |
| Solicitud inválida (campos faltantes, `mensajes` vacía, fecha mal formada, JSON inválido) | 422 con `detail` que explica el motivo y `errores` por campo |
| MLflow caído | La API sigue respondiendo; `/health` → `degradado` con el motivo; las trazas quedan en cola y llegan cuando vuelve |
| OpenRouter falla | Responde con el extractor por reglas; `/health` → `degradado` durante 2 minutos |

## Reproducir la evaluación

Los casos son los 84 publicados (`publicados/ejemplos/mensajes_dev.jsonl`) y 44 propios
([`evaluacion/casos_propios.jsonl`](evaluacion/casos_propios.jsonl), mismo formato). Con el producto
levantado:

```bash
docker compose run --rm evaluacion
```

Compara cuatro alternativas (extractor por reglas, dos modelos y dos versiones de instrucciones). Cada una
queda como una corrida de MLflow (`mlflow.genai.evaluate`) en el experimento `pedidos-evaluacion`, con el
dataset `casos-pedidos-128`, las trazas, las calificaciones por caso y las métricas de latencia y costo.
Los resultados se escriben en `evidencia/comparacion.md`. Opciones:

```bash
docker compose run --rm evaluacion --alternativas reglas llm:google/gemini-3.5-flash-lite:v2 --limite 10
docker compose run --rm evaluacion --juez openai/gpt-5-mini      # agrega el juez LLM del mensaje al cliente
docker compose run --rm evaluacion --rpm google/gemini-3.8-flash=10   # límite de solicitudes por minuto
```

La prueba de operación reproduce lo que hará el equipo docente: envía los casos por HTTP y mide la
latencia, envía solicitudes inválidas, detiene MLflow, comprueba que la API sigue respondiendo con
`/health` en `degradado` y que, al reiniciarlo, llegan también las trazas de la caída:

```bash
pip install httpx playwright
python scripts/prueba_operacion.py           # → evidencia/pruebas_operacion.md
```

Toda la evidencia (comparación, prueba de operación, resumen de MLflow y capturas con el Chrome
instalado) se genera en un paso con:

```bash
bash scripts/generar_evidencia.sh            # ver evidencia/LEEME.md
```

## Requisitos del enunciado y dónde se cumplen

| Requisito | Dónde |
|---|---|
| LangChain con modelos de OpenRouter configurados en `.env` | `src/pedidos/extraccion/llm.py` (`ChatOpenRouter`), `MODELO_LLM` en `.env.example` |
| Lo que se consume del modelo, con salida estructurada | `Interpretacion` en `esquemas.py`; JSON Schema estricto (DECISIONES D5) |
| Cálculos del negocio con código probado | `src/pedidos/negocio/`; reproduce las 84 respuestas publicadas (`tests/test_publicados.py`) |
| Ningún mensaje altera precios, descuentos, crédito ni el comportamiento | DECISIONES D9; `tests/test_seguridad.py`; casos propios P001 a P005 |
| API con el contrato del Anexo, validación y pruebas sin modelo | `src/pedidos/api.py`, `tests/test_api.py`; `evidencia/pruebas_operacion.md` |
| Trazas de las solicitudes en MLflow | `servicio.py`, `observabilidad.py`; `evidencia/capturas/`, `evidencia/mlflow_resumen.md` |
| Conjunto de evaluación con casos propios y calificaciones | `evaluacion/casos_propios.jsonl` (44), `evaluacion/calificadores.py`, dataset `casos-pedidos-128` |
| Comparación de alternativas en calidad, latencia y costo | `python -m pedidos.evaluacion` → `evidencia/comparacion.md`; DECISIONES D3 |
| API y MLflow con `docker compose up`; datos y credenciales fuera de imágenes y repositorio | `docker-compose.yml`, `.dockerignore`, `.gitignore`, `.env.example` |
| Sin MLflow la API responde y `/health` lo refleja | DECISIONES D10; `scripts/prueba_operacion.py`; CI (`scripts/prueba_compose.sh`) |
| Archivo de contexto para el agente | `AGENTS.md` |
| Decisiones con alternativas y justificación, incluida la elección del modelo | `DECISIONES.md` |

## Desarrollo

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r docker/requirements-dev.txt
python -m pytest -q            # 89 pruebas, ninguna llama al modelo (2 usan publicados/ y se omiten sin él)
ruff check .
PYTHONPATH=src PUBLICADOS_DIR=publicados uvicorn pedidos.api:app --port 8000
```

La CI de GitHub Actions corre en cada Pull Request: ruff y pytest, y una prueba de punta a punta que
construye la imagen, levanta el compose con datos sintéticos, verifica el contrato, el 422, el 404, la
traza en MLflow y que la API siga respondiendo con MLflow detenido (`scripts/prueba_compose.sh`).

## Estructura

```
├── src/pedidos/
│   ├── esquemas.py          contrato de la API y salida estructurada del modelo
│   ├── datos.py             carga de los parquet publicados
│   ├── negocio/             cálculos, motor del pedido y confirmación (sin LLM)
│   ├── extraccion/          LangChain + OpenRouter, instrucciones y extractor por reglas
│   ├── servicio.py          orquestación y trazas
│   ├── observabilidad.py    monitor de MLflow
│   ├── api.py               FastAPI
│   ├── evaluacion/          calificadores y comparación de alternativas
│   └── sintetico.py         datos sintéticos para pruebas y CI
├── evaluacion/casos_propios.jsonl
├── tests/                   pytest
├── scripts/                 casos propios, prueba de operación, evidencia y capturas
├── docker/ · docker-compose.yml
├── evidencia/               comparación, medición de la API y capturas de MLflow
└── README.md · DECISIONES.md · AGENTS.md · .env.example
```

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `/health` responde 503 «Datos no disponibles» | Los parquet no están en `publicados/datos/`; revise el paso 2 y `docker compose restart api`. |
| `/health` dice «Sin modelo de lenguaje configurado» | Falta `OPENROUTER_API_KEY` en `.env`; después `docker compose up -d` para recargarlo. |
| `/health` dice que el modelo falló recientemente | Clave inválida, sin saldo o modelo inexistente: vea `docker compose logs api`. |
| MLflow no muestra trazas | Espere unos segundos (se envían en segundo plano) y revise que `/health` diga `"mlflow": true`. |
| `env file .env not found` | Falta el paso 3 (`cp .env.example .env`). |
| `There was an error parsing the body` con curl en Windows | Versión anterior a la conversión de codificación: `git pull` y `docker compose up -d --build`. |
| La evaluación muestra `TooManyRequests` / `Rate limit exceeded: new-account-rpm` | OpenRouter limita a 20 solicitudes por minuto algunos modelos en cuentas nuevas. La evaluación espera y reintenta (sin contar la espera en la latencia) y aplica 18/min a `google/gemini-3.8-flash`; para otro modelo use `--rpm MODELO=N`. |
| Puerto 5000 u 8000 ocupado | Libérelo o cambie el puerto publicado en `docker-compose.yml`. |

## Autoría

Robinson René López Hidalgo (26007448). Desarrollado con apoyo de Claude Code como agente de
programación, uso que el enunciado permite; las decisiones y la verificación del código son
responsabilidad del estudiante.
