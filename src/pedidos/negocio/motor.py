"""Convierte lo que pidió el cliente (Interpretacion) en el pedido calculado con las políticas.

El modelo solo dice QUÉ pidió el cliente; aquí se decide todo lo demás: conversión de unidades,
pedido habitual, correcciones, agotados y sustitutos, precios, descuentos, crédito, fecha y estado.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from pedidos.datos import Catalogo, Cliente
from pedidos.esquemas import Interpretacion, ItemExtraido, Linea, Pendiente, RespuestaPedido, Sustitucion
from pedidos.negocio import calculos
from pedidos.negocio.mensaje import redactar_mensaje
from pedidos.texto import normalizar


@dataclass
class _Estado:
    cantidades: dict[str, int] = field(default_factory=dict)  # sku solicitado -> cantidad (orden de aparición)
    pendientes: list[Pendiente] = field(default_factory=list)
    descartados: list[str] = field(default_factory=list)  # sku inventados por el modelo, para la traza

    def pendiente(self, motivo: str, texto: str, opciones: list[str]) -> None:
        clave = (motivo, tuple(opciones), normalizar(texto))
        for p in self.pendientes:
            if (p.motivo, tuple(p.opciones), normalizar(p.texto)) == clave:
                return
            if motivo == "agotado_sin_sustituto" and p.motivo == motivo and p.opciones == opciones:
                return
        self.pendientes.append(Pendiente(motivo=motivo, texto=texto.strip(), opciones=opciones))

    def agregar(self, sku: str, cantidad: int) -> None:
        self.cantidades[sku] = self.cantidades.get(sku, 0) + cantidad

    def fijar(self, sku: str, cantidad: int) -> None:
        self.cantidades[sku] = cantidad

    def quitar(self, sku: str) -> None:
        self.cantidades.pop(sku, None)


def _skus_validos(item: ItemExtraido, catalogo: Catalogo, estado: _Estado) -> list[str]:
    validos: list[str] = []
    for sku in item.skus:
        sku = sku.strip().upper()
        if sku in catalogo.productos:
            if sku not in validos:
                validos.append(sku)
        else:
            estado.descartados.append(sku)
    return validos


def _aplicar_habitual(item: ItemExtraido, cliente: Cliente, catalogo: Catalogo, estado: _Estado) -> None:
    lineas = catalogo.ultimo_entregado.get(cliente.cliente_id)
    if not lineas:
        # Sin un pedido entregado no hay forma de saber qué es "lo de siempre": no se adivina.
        estado.pendiente("producto_ambiguo", item.texto or "lo de siempre", [])
        return
    for linea in lineas:
        if item.accion == "quitar":
            estado.quitar(linea.sku)
        else:
            estado.agregar(linea.sku, linea.cantidad)


def _aplicar_producto(item: ItemExtraido, catalogo: Catalogo, estado: _Estado) -> None:
    skus = _skus_validos(item, catalogo, estado)
    if item.accion == "quitar":
        for sku in skus:
            estado.quitar(sku)
        return
    if not skus:
        estado.pendiente("producto_no_existe", item.texto, [])
        return
    if len(skus) > 1:
        estado.pendiente("producto_ambiguo", item.texto, sorted(skus))
        return
    sku = skus[0]
    cantidad = calculos.a_unidades_venta(item.cantidad, item.unidad, catalogo.productos[sku])
    if cantidad is None:
        estado.quitar(sku)  # una corrección imposible de convertir no deja la cantidad anterior
        estado.pendiente("cantidad_no_convertible", item.texto, [sku])
        return
    if item.accion == "corregir":
        estado.fijar(sku, cantidad)
    else:
        estado.agregar(sku, cantidad)


def _resolver_disponibilidad(
    catalogo: Catalogo, estado: _Estado
) -> tuple[dict[str, int], list[Sustitucion]]:
    finales: dict[str, int] = {}
    sustituciones: list[Sustitucion] = []
    for sku, cantidad in estado.cantidades.items():
        producto = catalogo.productos[sku]
        if producto.disponible:
            finales[sku] = finales.get(sku, 0) + cantidad
            continue
        sustituto = catalogo.producto(producto.sustituto_sku) if producto.sustituto_sku else None
        if sustituto is not None and sustituto.disponible:
            finales[sustituto.sku] = finales.get(sustituto.sku, 0) + cantidad
            sustituciones.append(
                Sustitucion(sku_solicitado=sku, sku_entregado=sustituto.sku, cantidad=cantidad)
            )
        else:
            estado.pendiente("agotado_sin_sustituto", producto.nombre, [sku])
    return finales, sustituciones


def fuera_de_alcance(cliente: Cliente, fecha_hora: datetime) -> RespuestaPedido:
    return RespuestaPedido(
        cliente_id=cliente.cliente_id, estado="fuera_de_alcance", lineas=[], total=0.0,
        fecha_entrega=None, sustituciones=[], pendientes=[], motivos_revision=[],
        mensaje_cliente=redactar_mensaje(None, cliente, fecha_hora, catalogo=None),
    )


def armar_pedido(
    interpretacion: Interpretacion,
    cliente: Cliente,
    fecha_hora: datetime,
    catalogo: Catalogo,
    hora_corte: int = 14,
) -> tuple[RespuestaPedido, list[str]]:
    """Devuelve la respuesta del contrato y los sku inventados por el modelo (descartados)."""
    if not interpretacion.contiene_pedido or not interpretacion.items:
        return fuera_de_alcance(cliente, fecha_hora), []

    estado = _Estado()
    for item in interpretacion.items:
        if item.tipo == "pedido_habitual":
            _aplicar_habitual(item, cliente, catalogo, estado)
        else:
            _aplicar_producto(item, catalogo, estado)

    finales, sustituciones = _resolver_disponibilidad(catalogo, estado)
    if not finales and not estado.pendientes:
        return fuera_de_alcance(cliente, fecha_hora), estado.descartados

    lineas: list[Linea] = []
    total = Decimal(0)
    for sku, cantidad in finales.items():
        producto = catalogo.productos[sku]
        pct = calculos.descuento_pct(catalogo, producto.categoria, cantidad)
        sub = calculos.subtotal(cantidad, producto.precio, pct)
        total += sub
        lineas.append(Linea(
            sku=sku, cantidad=cantidad, precio_unitario=producto.precio,
            descuento_pct=pct if pct % 1 else int(pct), subtotal=float(sub),
        ))
    total = calculos.redondear(total)

    motivos: list[str] = []
    for p in estado.pendientes:
        if p.motivo not in motivos:
            motivos.append(p.motivo)
    if lineas and calculos.excede_credito(cliente, total):
        motivos.append("credito_excedido")

    estado_pedido = "requiere_revision" if motivos else "confirmado"
    entrega = calculos.fecha_entrega(fecha_hora, cliente, hora_corte)
    respuesta = RespuestaPedido(
        cliente_id=cliente.cliente_id,
        estado=estado_pedido,
        lineas=lineas,
        total=float(total),
        fecha_entrega=entrega.isoformat(),
        sustituciones=sustituciones,
        pendientes=estado.pendientes,
        motivos_revision=motivos,
        mensaje_cliente="",
    )
    respuesta.mensaje_cliente = redactar_mensaje(respuesta, cliente, fecha_hora, catalogo=catalogo)
    return respuesta, estado.descartados
