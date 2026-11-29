"""Confirmación al cliente redactada a partir del pedido calculado (politicas.md, sección 9).

Se redacta con una plantilla y no con el modelo: así el mensaje nunca contradice el pedido, no
promete agotados ni pendientes y no puede mencionar precios distintos a los calculados.
"""

from __future__ import annotations

from datetime import date, datetime

from pedidos.datos import Catalogo, Cliente
from pedidos.esquemas import RespuestaPedido

_DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
    "septiembre", "octubre", "noviembre", "diciembre",
]
_PLURALES = {"fardo": "fardos", "caja": "cajas", "display": "displays", "quintal": "quintales"}


def saludo(fecha_hora: datetime) -> str:
    if fecha_hora.hour < 12:
        return "¡Buenos días!"
    if fecha_hora.hour < 19:
        return "¡Buenas tardes!"
    return "¡Buenas noches!"


def fecha_larga(dia: date) -> str:
    return f"el {_DIAS[dia.weekday()]} {dia.day} de {_MESES[dia.month - 1]}"


def _unidad(nombre: str, cantidad: int) -> str:
    return nombre if cantidad == 1 else _PLURALES.get(nombre, nombre + "s")


def _enumerar(partes: list[str]) -> str:
    if len(partes) <= 1:
        return "".join(partes)
    return ", ".join(partes[:-1]) + " y " + partes[-1]


def _quetzales(valor: float) -> str:
    return f"Q{valor:,.2f}"


def redactar_mensaje(
    respuesta: RespuestaPedido | None, cliente: Cliente, fecha_hora: datetime, catalogo: Catalogo | None
) -> str:
    inicio = saludo(fecha_hora)
    if respuesta is None or respuesta.estado == "fuera_de_alcance" or catalogo is None:
        return f"{inicio} Gracias por escribirnos. Un asesor le responderá en breve."

    partes: list[str] = [inicio]
    if respuesta.lineas:
        detalle = [
            f"{linea.cantidad} {_unidad(catalogo.productos[linea.sku].unidad_venta, linea.cantidad)} "
            f"de {catalogo.productos[linea.sku].nombre}"
            for linea in respuesta.lineas
        ]
        partes.append(f"Recibimos su pedido: {_enumerar(detalle)}.")
        partes.append(f"Total: {_quetzales(respuesta.total)}.")
    else:
        partes.append("Recibimos su mensaje.")

    for s in respuesta.sustituciones:
        pedido = catalogo.productos[s.sku_solicitado].nombre
        entregado = catalogo.productos[s.sku_entregado].nombre
        partes.append(f"{pedido} está agotado; le enviamos {entregado} en su lugar.")

    textos_pendientes = [p.texto for p in respuesta.pendientes]
    if textos_pendientes:
        partes.append(f"Sobre {_enumerar(textos_pendientes)}, un asesor le confirmará los detalles.")
    if "credito_excedido" in respuesta.motivos_revision:
        partes.append("Un asesor revisará su crédito antes de despacharlo.")
    elif respuesta.estado == "requiere_revision" and not textos_pendientes:
        partes.append("Un asesor le confirmará el pedido.")

    if respuesta.fecha_entrega and respuesta.lineas:
        dia = date.fromisoformat(respuesta.fecha_entrega)
        verbo = "Entrega prevista" if respuesta.estado == "requiere_revision" else "Entrega"
        partes.append(f"{verbo} {fecha_larga(dia)}.")
    partes.append("¡Gracias!")
    return " ".join(partes)
