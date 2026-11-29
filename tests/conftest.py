"""Catálogo sintético para las pruebas: no dependen de los datos publicados ni del modelo."""

from __future__ import annotations

from pathlib import Path

import pytest

from pedidos import sintetico
from pedidos.datos import cargar_catalogo

RAIZ = Path(__file__).resolve().parents[1]
PUBLICADOS = RAIZ / "publicados"


@pytest.fixture(scope="session")
def datos_dir(tmp_path_factory) -> Path:
    return sintetico.escribir(tmp_path_factory.mktemp("publicados"))


@pytest.fixture(scope="session")
def catalogo(datos_dir):
    return cargar_catalogo(datos_dir)


@pytest.fixture(scope="session", autouse=True)
def _sin_trazas():
    """Las pruebas no escriben trazas (ni crean mlruns/)."""
    import mlflow

    mlflow.tracing.disable()
    yield
