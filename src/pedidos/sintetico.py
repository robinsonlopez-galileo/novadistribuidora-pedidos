"""Datos sintéticos con el formato de los archivos publicados (para pruebas y para la CI).

    python -m pedidos.sintetico publicados     # escribe publicados/datos/*.parquet

No son los datos del equipo docente: solo sirven para levantar el producto sin ellos.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

PRODUCTOS = [
    # sku, nombre, marca, categoria, presentacion, unidad_venta, upe, precio, disponible, sustituto
    ("B01", "Kola Norte 600 ml", "Kola Norte", "bebidas", "600 ml", "fardo", 24, 120.0, True, None),
    ("B02", "Kola Norte 1.5 L", "Kola Norte", "bebidas", "1.5 L", "fardo", 12, 144.0, True, None),
    ("B03", "Kola Norte 3 L", "Kola Norte", "bebidas", "3 L", "fardo", 6, 132.0, False, "B02"),
    ("B11", "Energía Max 473 ml", "Energía Max", "bebidas", "473 ml", "fardo", 12, 150.0, True, None),
    ("A01", "Arroz La Ceiba 1 lb", "La Ceiba", "abarrotes", "1 lb", "fardo", 25, 125.0, True, None),
    ("A06", "Aceite Girasol Dorado 750 ml", "Dorado", "abarrotes", "750 ml", "caja", 12, 228.0, True, None),
    ("A07", "Aceite Palma Real 750 ml", "Palma Real", "abarrotes", "750 ml", "caja", 12, 192.0, False, "A06"),
    ("A13", "Café Altura Instantáneo 50 g", "Altura", "abarrotes", "50 g", "caja", 24, 360.0, False, None),
    ("S06", "Maní Salado La Finca 50 g", "La Finca", "snacks", "24 bolsitas", "display", 24, 60.0, True, None),
    ("L03", "Cloro Blancura 1 L", "Blancura", "limpieza", "1 L", "caja", 12, 108.0, True, None),
    ("P01", "Jabón de Tocador Rosa 100 g", "Rosa", "cuidado_personal", "100 g", "caja", 24, 168.0, True, None),
]
ALIAS = [("B01", "kola 600"), ("B02", "kola de litro y medio"), ("B03", "kola de 3"), ("B11", "energia max"),
         ("A01", "arroz ceiba de libra"), ("A06", "aceite dorado"), ("A07", "aceite palma real"),
         ("S06", "mani la finca"), ("L03", "cloro blancura"), ("P01", "jabon rosa")]
ESCALAS = [("bebidas", 10, 3), ("bebidas", 20, 5), ("abarrotes", 5, 2), ("abarrotes", 10, 4),
           ("snacks", 10, 3), ("limpieza", 6, 3), ("limpieza", 12, 5), ("cuidado_personal", 6, 3)]
CLIENTES = [
    # id, tienda, propietario, municipio, dias, limite, saldo
    ("C001", "Tienda La Bendición", "Marta López", "Mixco", "lunes,jueves", 8000, 1200),
    ("C002", "Abarrotería Don Chema", "José Pérez", "Guatemala", "martes,viernes", 12000, 2500),
    ("C003", "Tienda Ajustada", "Rosa Ajú", "Villa Nueva", "sábado", 1000, 700),
    ("C004", "Tienda Sin Historial", "Ana Gómez", "Mixco", "miércoles", 5000, 0),
]
HISTORIAL = [
    ("PED-1", "C001", date(2026, 11, 2), "A01", 2, "entregado"),
    ("PED-2", "C001", date(2026, 11, 9), "B01", 3, "entregado"),
    ("PED-2", "C001", date(2026, 11, 9), "A07", 1, "entregado"),
    ("PED-2", "C001", date(2026, 11, 9), "A13", 2, "entregado"),
    ("PED-2", "C001", date(2026, 11, 9), "S06", 4, "entregado"),
    ("PED-3", "C001", date(2026, 11, 16), "L03", 9, "cancelado"),
    ("PED-4", "C002", date(2026, 11, 10), "B11", 2, "entregado"),
]


def escribir(destino: Path) -> Path:
    """Escribe destino/datos/*.parquet y devuelve la carpeta datos/."""
    d = destino / "datos"
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(PRODUCTOS, columns=["sku", "nombre", "marca", "categoria", "presentacion", "unidad_venta",
                                     "unidades_por_empaque", "precio", "disponible", "sustituto_sku"]
                 ).to_parquet(d / "productos.parquet")
    pd.DataFrame(ALIAS, columns=["sku", "alias"]).to_parquet(d / "sinonimos.parquet")
    pd.DataFrame(ESCALAS, columns=["categoria", "cantidad_minima", "descuento_pct"]).to_parquet(
        d / "precios_escala.parquet")
    pd.DataFrame(CLIENTES, columns=["cliente_id", "nombre_tienda", "propietario", "municipio", "dias_visita",
                                    "limite_credito", "saldo_pendiente"]).to_parquet(d / "clientes.parquet")
    h = pd.DataFrame(HISTORIAL, columns=["pedido_id", "cliente_id", "fecha_entrega", "sku", "cantidad", "estado"])
    h["fecha_entrega"] = pd.to_datetime(h["fecha_entrega"])
    h.to_parquet(d / "historial_pedidos.parquet")
    return d


if __name__ == "__main__":
    print(escribir(Path(sys.argv[1] if len(sys.argv) > 1 else "publicados")))
