"""Extractores: convierten los mensajes del cliente en una Interpretacion (qué pidió)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from pedidos.esquemas import Interpretacion


@dataclass
class ResultadoExtraccion:
    interpretacion: Interpretacion
    extractor: str
    latencia_s: float
    tokens_entrada: int | None = None
    tokens_salida: int | None = None
    costo_usd: float | None = None
    respaldo: bool = False
    errores: list[str] = field(default_factory=list)


class Extractor(Protocol):
    nombre: str

    def interpretar(self, mensajes: list[str]) -> ResultadoExtraccion: ...


class ErrorExtraccion(RuntimeError):
    """El extractor no pudo producir una interpretación válida."""
