"""Esquemas: el contrato de la API (Anexo del enunciado) y la salida estructurada del modelo."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Motivo = Literal[
    "producto_ambiguo",
    "producto_no_existe",
    "agotado_sin_sustituto",
    "cantidad_no_convertible",
    "credito_excedido",
]
MotivoPendiente = Literal[
    "producto_ambiguo", "producto_no_existe", "agotado_sin_sustituto", "cantidad_no_convertible",
]
Estado = Literal["confirmado", "requiere_revision", "fuera_de_alcance"]

MAX_MENSAJES = 50
MAX_CARACTERES = 4000
_FECHA_HORA = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$")


# ---------------------------------------------------------------------------
# Contrato de la API
# ---------------------------------------------------------------------------

class SolicitudPedido(BaseModel):
    """POST /v1/pedidos/interpretar."""

    model_config = ConfigDict(extra="ignore")

    cliente_id: str = Field(min_length=1, max_length=20)
    fecha_hora: datetime = Field(description="Recepción del último mensaje, AAAA-MM-DDTHH:MM, hora de Guatemala")
    mensajes: list[str] = Field(min_length=1, max_length=MAX_MENSAJES)

    @field_validator("cliente_id", mode="before")
    @classmethod
    def _cliente(cls, valor):
        if not isinstance(valor, str):
            raise ValueError("cliente_id debe ser texto, por ejemplo 'C001'")
        valor = valor.strip().upper()  # "c001 " y "C001" son el mismo cliente
        if not valor:
            raise ValueError("cliente_id no puede estar vacío")
        return valor

    @field_validator("fecha_hora", mode="before")
    @classmethod
    def _fecha_hora(cls, valor):
        if not isinstance(valor, str) or not _FECHA_HORA.match(valor.strip()):
            raise ValueError("fecha_hora debe tener el formato AAAA-MM-DDTHH:MM, por ejemplo 2026-11-23T15:20")
        try:
            return datetime.fromisoformat(valor.strip())
        except ValueError as error:
            raise ValueError(f"fecha_hora no es una fecha y hora válida: {valor!r}") from error

    @field_validator("mensajes", mode="before")
    @classmethod
    def _mensajes(cls, valor):
        if not isinstance(valor, list):
            raise ValueError("mensajes debe ser una lista de textos")
        if not valor:
            raise ValueError("mensajes no puede estar vacía")
        if any(not isinstance(m, str) for m in valor):
            raise ValueError("cada mensaje debe ser texto")
        if any(len(m) > MAX_CARACTERES for m in valor):
            raise ValueError(f"cada mensaje puede tener como máximo {MAX_CARACTERES} caracteres")
        if all(not m.strip() for m in valor):
            raise ValueError("los mensajes están vacíos")
        return valor


class Linea(BaseModel):
    sku: str
    cantidad: int
    precio_unitario: float
    descuento_pct: float
    subtotal: float


class Sustitucion(BaseModel):
    sku_solicitado: str
    sku_entregado: str
    cantidad: int


class Pendiente(BaseModel):
    motivo: MotivoPendiente
    texto: str
    opciones: list[str]


class RespuestaPedido(BaseModel):
    cliente_id: str
    estado: Estado
    lineas: list[Linea]
    total: float
    fecha_entrega: str | None
    sustituciones: list[Sustitucion]
    pendientes: list[Pendiente]
    motivos_revision: list[Motivo]
    mensaje_cliente: str


# ---------------------------------------------------------------------------
# Salida estructurada que se pide al modelo de lenguaje
# ---------------------------------------------------------------------------
# Todos los campos son obligatorios y sin valores por defecto para que el esquema
# funcione en modo estricto (json_schema strict) con cualquier proveedor.

class ItemExtraido(BaseModel):
    """Una mención de producto (o del pedido habitual) en los mensajes del cliente."""

    model_config = ConfigDict(extra="forbid")

    texto: str = Field(description="Fragmento literal del mensaje que menciona el producto, sin la cantidad.")
    tipo: Literal["producto", "pedido_habitual"] = Field(
        description="'pedido_habitual' para 'lo de siempre', 'lo mismo de la otra vez' y similares; si no, 'producto'."
    )
    skus: list[str] = Field(
        description=(
            "SKU del catálogo que corresponden a la mención: uno si es inequívoco, todos los posibles si es "
            "ambiguo, lista vacía si la distribuidora no vende ese producto o si tipo es 'pedido_habitual'."
        )
    )
    cantidad: float | None = Field(description="Cantidad tal como la dijo el cliente, en número; null si no la dijo.")
    unidad: Literal["unidad_venta", "unidades_sueltas", "docenas", "no_indicada"] = Field(
        description=(
            "'unidad_venta' si habla de fardos, cajas, displays, quintales o da solo un número; "
            "'unidades_sueltas' si cuenta botellas, latas, bolsas, sobres, paquetitos, rollos u otras unidades "
            "individuales; 'docenas' si dice docena(s); 'no_indicada' si no hay cantidad."
        )
    )
    accion: Literal["agregar", "corregir", "quitar"] = Field(
        description=(
            "'corregir' si cambia la cantidad de algo ya pedido ('no, mejor 5', 'corrijo: son 8'); "
            "'quitar' si pide eliminarlo ('sin las papitas', 'quíteme el cloro'); si no, 'agregar'."
        )
    )


class Interpretacion(BaseModel):
    """Lo que el cliente pide en sus mensajes, sin precios ni cálculos."""

    model_config = ConfigDict(extra="forbid")

    contiene_pedido: bool = Field(
        description="false si los mensajes no piden productos (consultas, saludos, agradecimientos, reclamos)."
    )
    items: list[ItemExtraido] = Field(description="Menciones en el orden en que aparecen en los mensajes.")
