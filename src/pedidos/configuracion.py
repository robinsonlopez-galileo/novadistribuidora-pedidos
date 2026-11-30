"""Configuración del servicio por variables de entorno (ver .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _bool(nombre: str, defecto: bool) -> bool:
    valor = os.getenv(nombre)
    if valor is None or valor.strip() == "":
        return defecto
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes"}


@dataclass(frozen=True)
class Configuracion:
    # Datos publicados (carpeta con datos/*.parquet, politicas.md y ejemplos/)
    publicados_dir: Path
    # Modelo de lenguaje (OpenRouter)
    modelo_llm: str
    extractor: str  # "llm" o "reglas"
    llm_metodo: str  # "json_schema" o "function_calling"
    llm_estricto: bool
    llm_timeout_s: float
    llm_reintentos: int
    llm_razonamiento: str | None
    llm_max_tokens: int
    respaldo_reglas: bool
    # MLflow
    mlflow_uri: str
    mlflow_experimento: str
    intervalo_salud_s: float
    # Negocio
    hora_corte: int

    @property
    def datos_dir(self) -> Path:
        return self.publicados_dir / "datos"


def cargar() -> Configuracion:
    razonamiento = os.getenv("LLM_RAZONAMIENTO", "").strip() or None
    return Configuracion(
        publicados_dir=Path(os.getenv("PUBLICADOS_DIR", "publicados")),
        modelo_llm=os.getenv("MODELO_LLM", "google/gemini-3.5-flash-lite"),
        extractor=os.getenv("EXTRACTOR", "llm").strip().lower(),
        llm_metodo=os.getenv("LLM_METODO", "json_schema").strip(),
        llm_estricto=_bool("LLM_ESTRICTO", True),
        llm_timeout_s=float(os.getenv("LLM_TIMEOUT_S", "15")),
        llm_reintentos=int(os.getenv("LLM_REINTENTOS", "1")),
        llm_razonamiento=razonamiento,
        llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2000")),
        respaldo_reglas=_bool("RESPALDO_REGLAS", True),
        mlflow_uri=os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"),
        mlflow_experimento=os.getenv("MLFLOW_EXPERIMENTO", "pedidos-whatsapp"),
        intervalo_salud_s=float(os.getenv("INTERVALO_SALUD_S", "5")),
        hora_corte=int(os.getenv("HORA_CORTE", "14")),
    )
