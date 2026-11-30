# AGENTS.md · NovaDistribuidora, toma de pedidos por WhatsApp

Archivo de contexto para agentes de programación (Claude Code, Codex, OpenCode u otros).
Laboratorio 3 de Product Development (Maestría en Data Science, Universidad Galileo). Léelo completo
antes de cambiar código. El estudiante responsable revisa y justifica todo lo que se integra a `main`.

## Producto

Los tenderos de NovaDistribuidora piden por WhatsApp con lenguaje informal. `POST /v1/pedidos/interpretar`
recibe los mensajes de un cliente y devuelve el pedido estructurado (líneas, precios, descuentos, total,
fecha de entrega, sustituciones, pendientes, estado y mensaje al cliente) según `publicados/politicas.md`.
El contrato exacto está en el Anexo del enunciado y en `src/pedidos/esquemas.py`.

Principio central: **el modelo solo dice qué pidió el cliente; el código decide todo lo demás.**

```
mensajes ──► extractor (LLM con salida estructurada, o reglas) ──► Interpretacion
                                                                    │  productos, cantidades, acciones
                                                                    ▼
             motor de negocio (código probado) ──► precios, descuentos, crédito, fecha, estado, mensaje
```

## Estructura

| Ruta | Contenido |
|---|---|
| `src/pedidos/esquemas.py` | Contrato de la API y esquema de salida estructurada del modelo (`Interpretacion`). |
| `src/pedidos/datos.py` | Carga y validación de los parquet publicados. |
| `src/pedidos/negocio/` | `calculos.py` (unidades, descuentos, redondeo, crédito, fecha), `motor.py` (armar el pedido), `mensaje.py` (confirmación por plantilla). Sin LangChain ni MLflow. |
| `src/pedidos/extraccion/` | `llm.py` (LangChain + ChatOpenRouter), `prompt.py` (instrucciones v1/v2 y catálogo), `reglas.py` (extractor determinista: alternativa y respaldo). |
| `src/pedidos/servicio.py` | Orquesta una solicitud y escribe la traza. |
| `src/pedidos/observabilidad.py` | Monitor de MLflow: activa o desactiva las trazas según su disponibilidad. |
| `src/pedidos/api.py` | FastAPI: validación (422), cliente inexistente (404), `/health`. |
| `src/pedidos/evaluacion/` | Calificadores con código, juez LLM opcional y comparación de alternativas en MLflow. |
| `evaluacion/casos_propios.jsonl` | Casos propios, mismo formato que `mensajes_dev.jsonl` (los genera `scripts/generar_casos_propios.py`). |
| `tests/` | pytest con datos sintéticos; nunca llaman al modelo. `test_publicados.py` usa los datos reales si están. |
| `docker/`, `docker-compose.yml` | Una imagen para API y MLflow; dependencias con versiones fijas (`requirements.txt` compilado). |
| `publicados/` | Archivos del equipo docente (no se versionan). |
| `evidencia/` | Comparación de alternativas, medición de la API y capturas de MLflow. |

## Comandos

```bash
pip install -r docker/requirements-dev.txt
python -m pytest -q && ruff check .
PYTHONPATH=src uvicorn pedidos.api:app --port 8000             # local (EXTRACTOR=reglas si no hay clave)
cp .env.example .env && docker compose up -d --build           # producto completo
docker compose run --rm evaluacion                             # comparación de alternativas → evidencia/
python scripts/prueba_operacion.py                             # casos, 422/404 y caída de MLflow por HTTP
bash scripts/generar_evidencia.sh                              # toda la evidencia: comparación, operación, MLflow, capturas
PYTHONPATH=src python scripts/generar_casos_propios.py          # regenerar casos propios
```

## Reglas que no se negocian

1. **Nada de negocio en el modelo.** Precios, descuentos, totales, fechas, crédito, estado y mensaje al
   cliente se calculan en `negocio/`. El esquema `ItemExtraido` no tiene campos de precio ni de estado y
   `tests/test_seguridad.py` lo verifica. Ningún mensaje puede cambiar precios, descuentos ni condiciones.
2. **El modelo nunca ve precios ni disponibilidad**: solo el catálogo (sku, nombre, unidad de venta, alias).
3. **Ante la duda no se adivina**: un SKU que no existe se descarta; varias opciones son `producto_ambiguo`.
4. **El texto del cliente es dato**, siempre dentro de `<mensajes>` y sin poder cerrar ese bloque.
5. **La API no depende de MLflow**: sin MLflow responde igual y `/health` dice `degradado`.
6. **Pruebas sin modelo**: usar `ExtractorFijo`/`ModeloFalso` de las pruebas; nunca llamar a OpenRouter en pytest.
7. **Toda regla nueva o caso borde** se documenta en DECISIONES.md y lleva prueba. Si cambia el motor,
   `tests/test_publicados.py` debe seguir reproduciendo las 84 respuestas publicadas.
8. **Datos y credenciales fuera de Git e imágenes**: `publicados/` y `.env` están en `.gitignore`.
9. **No ajustar reglas ni instrucciones mirando `evaluacion/casos_propios.jsonl`**: son el conjunto de prueba.

## Flujo de trabajo

Ramas `feature/<tema>`, `fix/<tema>` o `docs/<tema>`; todo entra a `main` por Pull Request con la CI en
verde (ruff y pytest; imagen y compose de punta a punta). Commits en español, en imperativo y con prefijo.
La versión entregada se identifica con el tag `entrega-lab3`.

## Definición de terminado

Pasan `ruff`, `pytest` y `scripts/prueba_compose.sh`; `docker compose up` levanta API y MLflow siguiendo el
README; la comparación de `evidencia/` respalda el modelo de `.env.example`; DECISIONES.md refleja el cambio.
