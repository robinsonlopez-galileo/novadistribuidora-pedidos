"""Trazas en MLflow sin que el servicio dependa de MLflow.

Las trazas se exportan en segundo plano (MLFLOW_ENABLE_ASYNC_TRACE_LOGGING): la solicitud termina
sin esperar a MLflow. Si MLflow se cae, la cola de exportación reintenta con espera creciente
durante unos minutos y entrega las trazas cuando vuelve, así que tampoco se pierden las de la
caída. Un hilo revisa MLflow cada pocos segundos con su propia consulta HTTP para que /health
informe el estado; también configura el experimento la primera vez que MLflow responde (si al
arrancar no responde, las solicitudes se atienden sin trazas hasta entonces).
"""

from __future__ import annotations

import logging
import os
import threading
import time

import httpx

log = logging.getLogger("pedidos.observabilidad")

# Exportación asíncrona con reintentos (2, 4, 8 … 120 s; unos 6 minutos en total) para sobrevivir a
# una caída temporal de MLflow sin bloquear solicitudes; tiempo de espera corto por intento.
os.environ.setdefault("MLFLOW_ENABLE_ASYNC_TRACE_LOGGING", "true")
os.environ.setdefault("MLFLOW_HTTP_REQUEST_MAX_RETRIES", "8")
os.environ.setdefault("MLFLOW_HTTP_REQUEST_BACKOFF_FACTOR", "2")
os.environ.setdefault("MLFLOW_HTTP_REQUEST_TIMEOUT", "10")
os.environ.setdefault("MLFLOW_ASYNC_TRACE_LOGGING_RETRY_TIMEOUT", "600")
os.environ.setdefault("MLFLOW_ASYNC_TRACE_LOGGING_MAX_QUEUE_SIZE", "5000")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")


class MonitorMLflow:
    def __init__(self, uri: str, experimento: str, intervalo_s: float = 5.0, timeout_s: float = 2.0):
        self.uri = uri.rstrip("/")
        self.experimento = experimento
        self.intervalo_s = intervalo_s
        self.timeout_s = timeout_s
        self.disponible = False
        self.ultimo_error: str | None = "sin revisar"
        self._configurado = False
        self._trazas_activas = False
        self._detener = threading.Event()
        self._hilo: threading.Thread | None = None
        self._candado = threading.Lock()

    # -- ciclo de vida ------------------------------------------------------------------

    def iniciar(self) -> None:
        import mlflow

        mlflow.set_tracking_uri(self.uri)
        self._desactivar_trazas()
        self.revisar()
        self._hilo = threading.Thread(target=self._ciclo, name="monitor-mlflow", daemon=True)
        self._hilo.start()

    def detener(self) -> None:
        self._detener.set()
        if self._trazas_activas:
            try:
                import mlflow

                mlflow.flush_trace_async_logging()
            except Exception:  # noqa: BLE001 - al apagar no importa el motivo
                pass

    def _ciclo(self) -> None:
        while not self._detener.wait(self.intervalo_s):
            self.revisar()

    # -- revisión -----------------------------------------------------------------------

    def _responde(self) -> tuple[bool, str | None]:
        try:
            r = httpx.get(f"{self.uri}/health", timeout=self.timeout_s)
            if r.status_code == 200:
                return True, None
            return False, f"MLflow respondió {r.status_code}"
        except httpx.HTTPError as error:
            return False, f"MLflow no responde en {self.uri} ({type(error).__name__})"

    def revisar(self) -> bool:
        ok, error = self._responde()
        with self._candado:
            if ok and not self._configurado:
                ok, error = self._configurar()
            if ok and not self.disponible:
                log.info("MLflow disponible en %s", self.uri)
            elif not ok and self.disponible:
                log.warning("MLflow no disponible: %s. Las trazas quedan en cola y se reintentan.", error)
            self.disponible = ok
            self.ultimo_error = error
            if self._configurado:
                self._activar_trazas()
        return ok

    def _configurar(self) -> tuple[bool, str | None]:
        import mlflow

        try:
            mlflow.set_experiment(self.experimento)
            mlflow.langchain.autolog(log_traces=True, silent=True)
            self._configurado = True
            log.info("Trazas de MLflow activas en %s (experimento %s)", self.uri, self.experimento)
            return True, None
        except Exception as error:  # noqa: BLE001 - cualquier fallo deja el servicio sin trazas
            return False, f"No se pudo configurar MLflow: {type(error).__name__}: {error}"

    def _activar_trazas(self) -> None:
        if not self._trazas_activas:
            import mlflow

            mlflow.tracing.enable()
            self._trazas_activas = True

    def _desactivar_trazas(self) -> None:
        """Al arrancar, hasta que MLflow responda por primera vez y se configure el experimento."""
        import mlflow

        mlflow.tracing.disable()
        self._trazas_activas = False


class SinMonitor:
    """Para pruebas: MLflow fijo como disponible o no, sin red."""

    def __init__(self, disponible: bool = True, error: str | None = None):
        self.disponible = disponible
        self.ultimo_error = error
        self.uri = "sin-mlflow"

    def iniciar(self) -> None: ...

    def detener(self) -> None: ...

    def revisar(self) -> bool:
        return self.disponible


def esperar(condicion, timeout_s: float, intervalo_s: float = 0.2) -> bool:
    limite = time.monotonic() + timeout_s
    while time.monotonic() < limite:
        if condicion():
            return True
        time.sleep(intervalo_s)
    return condicion()
