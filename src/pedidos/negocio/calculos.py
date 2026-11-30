"""Cantidades, precios, descuentos, crédito y fecha de entrega (politicas.md, secciones 2, 5, 6 y 7)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from pedidos.datos import Catalogo, Cliente, Producto

UNIDADES_POR_DOCENA = 12


def a_unidades_venta(cantidad: float | None, unidad: str, producto: Producto) -> int | None:
    """Convierte la cantidad pedida a unidades de venta. None si no hay conversión exacta.

    - Sin cantidad: 1 unidad de venta.
    - En unidades de venta (o sin unidad): debe ser un entero positivo.
    - Unidades sueltas o docenas: solo si dividen exactamente las unidades por empaque.
    """
    if cantidad is None:
        return 1
    valor = Decimal(str(cantidad))
    if valor <= 0:
        return None
    if unidad == "unidades_sueltas":
        sueltas = valor
    elif unidad == "docenas":
        sueltas = valor * UNIDADES_POR_DOCENA
    else:
        return int(valor) if valor == valor.to_integral_value() else None
    if sueltas != sueltas.to_integral_value():
        return None
    empaques, resto = divmod(int(sueltas), producto.unidades_por_empaque)
    if resto != 0 or empaques == 0:
        return None
    return empaques


def descuento_pct(catalogo: Catalogo, categoria: str, cantidad: int) -> float:
    """Mayor porcentaje de la escala de la categoría cuyo mínimo alcanza la cantidad de la línea."""
    pct = 0.0
    for minimo, porcentaje in catalogo.escalas.get(categoria, []):
        if cantidad >= minimo:
            pct = max(pct, porcentaje)
    return pct


def redondear(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def subtotal(cantidad: int, precio: float, pct: float) -> Decimal:
    """cantidad × precio × (1 − descuento/100), a 2 decimales (mitad hacia arriba)."""
    bruto = Decimal(cantidad) * Decimal(str(precio)) * (Decimal(1) - Decimal(str(pct)) / Decimal(100))
    return redondear(bruto)


def excede_credito(cliente: Cliente, total: Decimal) -> bool:
    return Decimal(str(cliente.saldo_pendiente)) + total > Decimal(str(cliente.limite_credito))


def fecha_recepcion_efectiva(fecha_hora: datetime, hora_corte: int) -> date:
    """Un pedido recibido a la hora de corte o después cuenta como recibido al día siguiente."""
    dia = fecha_hora.date()
    if fecha_hora.hour >= hora_corte:
        dia += timedelta(days=1)
    return dia


def fecha_entrega(fecha_hora: datetime, cliente: Cliente, hora_corte: int) -> date:
    """Primera visita de la ruta del cliente posterior a la fecha de recepción (sin feriados)."""
    base = fecha_recepcion_efectiva(fecha_hora, hora_corte)
    if not cliente.dias_visita:
        raise ValueError(f"El cliente {cliente.cliente_id} no tiene días de visita")
    for salto in range(1, 8):
        candidato = base + timedelta(days=salto)
        if candidato.weekday() in cliente.dias_visita:
            return candidato
    raise AssertionError("inalcanzable: siempre hay una visita en 7 días")
