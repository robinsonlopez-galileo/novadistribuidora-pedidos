"""Carga y validación de los datos publicados (catálogo, alias, escalas, clientes, historial)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

ARCHIVOS = {
    "productos": "productos.parquet",
    "sinonimos": "sinonimos.parquet",
    "precios_escala": "precios_escala.parquet",
    "clientes": "clientes.parquet",
    "historial": "historial_pedidos.parquet",
}

DIAS_SEMANA = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]


class DatosInvalidos(RuntimeError):
    """Faltan archivos publicados o no tienen las columnas esperadas."""


@dataclass(frozen=True)
class Producto:
    sku: str
    nombre: str
    marca: str
    categoria: str
    presentacion: str
    unidad_venta: str
    unidades_por_empaque: int
    precio: float
    disponible: bool
    sustituto_sku: str | None


@dataclass(frozen=True)
class Cliente:
    cliente_id: str
    nombre_tienda: str
    propietario: str
    dias_visita: tuple[int, ...]  # 0 = lunes … 6 = domingo
    limite_credito: float
    saldo_pendiente: float


@dataclass(frozen=True)
class LineaHistorial:
    sku: str
    cantidad: int


@dataclass
class Catalogo:
    productos: dict[str, Producto]
    alias: dict[str, list[str]]  # sku -> alias conocidos
    escalas: dict[str, list[tuple[int, float]]]  # categoria -> [(minimo, pct)] ascendente
    clientes: dict[str, Cliente]
    ultimo_entregado: dict[str, list[LineaHistorial]] = field(default_factory=dict)
    fecha_ultimo_entregado: dict[str, date] = field(default_factory=dict)

    def producto(self, sku: str) -> Producto | None:
        return self.productos.get(sku)


def _dia(nombre: str) -> int:
    from pedidos.texto import sin_acentos

    clave = sin_acentos(nombre.strip().lower())
    if clave not in DIAS_SEMANA:
        raise DatosInvalidos(f"Día de visita desconocido: {nombre!r}")
    return DIAS_SEMANA.index(clave)


def _leer(datos_dir: Path, clave: str, columnas: set[str]) -> pd.DataFrame:
    ruta = datos_dir / ARCHIVOS[clave]
    if not ruta.exists():
        raise DatosInvalidos(f"Falta el archivo {ruta}")
    df = pd.read_parquet(ruta)
    faltan = columnas - set(df.columns)
    if faltan:
        raise DatosInvalidos(f"A {ruta.name} le faltan las columnas {sorted(faltan)}")
    return df


def _texto_o_none(valor) -> str | None:
    if valor is None or (isinstance(valor, float) and pd.isna(valor)) or pd.isna(valor):
        return None
    valor = str(valor).strip()
    return valor or None


def cargar_catalogo(datos_dir: Path) -> Catalogo:
    p = _leer(datos_dir, "productos", {
        "sku", "nombre", "marca", "categoria", "presentacion", "unidad_venta",
        "unidades_por_empaque", "precio", "disponible", "sustituto_sku",
    })
    productos = {
        str(r.sku): Producto(
            sku=str(r.sku), nombre=str(r.nombre), marca=str(r.marca), categoria=str(r.categoria),
            presentacion=str(r.presentacion), unidad_venta=str(r.unidad_venta),
            unidades_por_empaque=int(r.unidades_por_empaque), precio=float(r.precio),
            disponible=bool(r.disponible), sustituto_sku=_texto_o_none(r.sustituto_sku),
        )
        for r in p.itertuples(index=False)
    }

    s = _leer(datos_dir, "sinonimos", {"sku", "alias"})
    alias: dict[str, list[str]] = {}
    for r in s.itertuples(index=False):
        if str(r.sku) in productos:
            alias.setdefault(str(r.sku), []).append(str(r.alias))

    e = _leer(datos_dir, "precios_escala", {"categoria", "cantidad_minima", "descuento_pct"})
    escalas: dict[str, list[tuple[int, float]]] = {}
    for r in e.sort_values(["categoria", "cantidad_minima"]).itertuples(index=False):
        escalas.setdefault(str(r.categoria), []).append((int(r.cantidad_minima), float(r.descuento_pct)))

    c = _leer(datos_dir, "clientes", {
        "cliente_id", "nombre_tienda", "propietario", "dias_visita", "limite_credito", "saldo_pendiente",
    })
    clientes = {
        str(r.cliente_id): Cliente(
            cliente_id=str(r.cliente_id), nombre_tienda=str(r.nombre_tienda),
            propietario=str(r.propietario),
            dias_visita=tuple(sorted({_dia(d) for d in str(r.dias_visita).split(",") if d.strip()})),
            limite_credito=float(r.limite_credito), saldo_pendiente=float(r.saldo_pendiente),
        )
        for r in c.itertuples(index=False)
    }

    h = _leer(datos_dir, "historial", {"pedido_id", "cliente_id", "fecha_entrega", "sku", "cantidad", "estado"})
    catalogo = Catalogo(productos=productos, alias=alias, escalas=escalas, clientes=clientes)
    entregados = h[h["estado"].astype(str).str.lower() == "entregado"].copy()
    entregados["fecha_entrega"] = pd.to_datetime(entregados["fecha_entrega"])
    # "Lo de siempre" = último pedido entregado (fecha de entrega más reciente; empate: mayor pedido_id)
    for cliente_id, grupo in entregados.groupby("cliente_id"):
        ultimo = grupo.sort_values(["fecha_entrega", "pedido_id"]).iloc[-1]
        lineas = grupo[grupo["pedido_id"] == ultimo["pedido_id"]]
        catalogo.ultimo_entregado[str(cliente_id)] = [
            LineaHistorial(sku=str(r.sku), cantidad=int(r.cantidad)) for r in lineas.itertuples(index=False)
        ]
        catalogo.fecha_ultimo_entregado[str(cliente_id)] = ultimo["fecha_entrega"].date()
    return catalogo
