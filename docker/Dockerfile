# Imagen única del producto: la API (FastAPI) y el servidor de MLflow usan las mismas versiones.
FROM python:3.12.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/src \
    MLFLOW_DISABLE_AGENT_HINT=1

WORKDIR /app

COPY docker/requirements.txt /tmp/requirements.txt
RUN pip install --no-deps -r /tmp/requirements.txt && pip check

COPY pyproject.toml ./
COPY src ./src
COPY evaluacion ./evaluacion
COPY scripts ./scripts

# Usuario sin privilegios. /mlflow guarda la base de MLflow y sus artefactos (volumen).
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app \
    && mkdir -p /mlflow /app/evidencia \
    && chown -R app:app /mlflow /app/evidencia
USER app

EXPOSE 8000 5000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2); sys.exit(0)"

CMD ["uvicorn", "pedidos.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--timeout-graceful-shutdown", "5"]
