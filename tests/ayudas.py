"""Atajos para construir interpretaciones en las pruebas."""

from __future__ import annotations

from pedidos.esquemas import Interpretacion, ItemExtraido


def item(texto, skus, cantidad=None, unidad=None, accion="agregar", tipo="producto"):
    if unidad is None:
        unidad = "no_indicada" if cantidad is None else "unidad_venta"
    return ItemExtraido(texto=texto, tipo=tipo, skus=skus, cantidad=cantidad, unidad=unidad, accion=accion)


def habitual(texto="lo de siempre", accion="agregar"):
    return item(texto, [], None, "no_indicada", accion, tipo="pedido_habitual")


def interp(*items, contiene_pedido=True):
    return Interpretacion(contiene_pedido=contiene_pedido, items=list(items))
