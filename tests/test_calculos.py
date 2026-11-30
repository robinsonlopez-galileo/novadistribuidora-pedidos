from datetime import datetime
from decimal import Decimal

import pytest

from pedidos.negocio import calculos


def test_sin_cantidad_es_una_unidad_de_venta(catalogo):
    assert calculos.a_unidades_venta(None, "no_indicada", catalogo.productos["B01"]) == 1


@pytest.mark.parametrize("cantidad,unidad,esperado", [
    (3, "unidad_venta", 3),
    (48, "unidades_sueltas", 2),      # 48 latas / 24 por fardo
    (36, "unidades_sueltas", None),   # 36 botellas de un fardo de 24: no se redondea
    (2, "docenas", 1),                # 24 unidades = 1 fardo
    (1, "docenas", None),             # 12 de 24: no exacto
    (0.5, "unidad_venta", None),      # medio fardo
    (0, "unidad_venta", None),
    (-2, "unidad_venta", None),
    (2.0, "unidad_venta", 2),
])
def test_conversion_de_unidades(catalogo, cantidad, unidad, esperado):
    assert calculos.a_unidades_venta(cantidad, unidad, catalogo.productos["B01"]) == esperado


def test_docena_exacta_en_caja_de_doce(catalogo):
    assert calculos.a_unidades_venta(1, "docenas", catalogo.productos["L03"]) == 1
    assert calculos.a_unidades_venta(0.5, "docenas", catalogo.productos["L03"]) is None


@pytest.mark.parametrize("cantidad,pct", [(9, 0), (10, 3), (19, 3), (20, 5), (100, 5)])
def test_descuento_por_escala_bebidas(catalogo, cantidad, pct):
    assert calculos.descuento_pct(catalogo, "bebidas", cantidad) == pct


def test_categoria_sin_escala_no_tiene_descuento(catalogo):
    assert calculos.descuento_pct(catalogo, "otra", 1000) == 0


def test_subtotal_redondea_mitad_hacia_arriba():
    # 3 × 84.15 × 0.95 = 239.8275 → 239.83 ; 1 × 0.125 → 0.13 (no 0.12 del redondeo bancario)
    assert calculos.subtotal(3, 84.15, 5) == Decimal("239.83")
    assert calculos.subtotal(1, 0.125, 0) == Decimal("0.13")
    assert calculos.subtotal(10, 156.0, 4) == Decimal("1497.60")


def test_credito_igual_al_limite_no_excede(catalogo):
    cliente = catalogo.clientes["C003"]  # límite 1000, saldo 700
    assert not calculos.excede_credito(cliente, Decimal("300.00"))
    assert calculos.excede_credito(cliente, Decimal("300.01"))


@pytest.mark.parametrize("fecha_hora,esperado", [
    ("2026-11-23T13:59", "2026-11-24"),  # lunes antes del corte → martes
    ("2026-11-23T14:00", "2026-11-27"),  # lunes a las 14:00 cuenta como martes → viernes
    ("2026-11-24T09:00", "2026-11-27"),  # martes (día de visita) → la siguiente, no la del mismo día
    ("2026-11-27T20:30", "2026-12-01"),  # viernes en la noche → sábado → martes
])
def test_fecha_de_entrega(catalogo, fecha_hora, esperado):
    cliente = catalogo.clientes["C002"]  # martes y viernes
    assert calculos.fecha_entrega(datetime.fromisoformat(fecha_hora), cliente, 14).isoformat() == esperado


def test_cliente_con_un_solo_dia_de_visita(catalogo):
    cliente = catalogo.clientes["C003"]  # sábado
    assert calculos.fecha_entrega(datetime(2026, 11, 28, 15, 0), cliente, 14).isoformat() == "2026-12-05"
    assert calculos.fecha_entrega(datetime(2026, 11, 27, 9, 0), cliente, 14).isoformat() == "2026-11-28"
