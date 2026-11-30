from datetime import datetime

from ayudas import habitual, interp, item

from pedidos.negocio.motor import armar_pedido

LUNES = datetime(2026, 11, 23, 9, 0)


def pedir(catalogo, interpretacion, cliente="C001", fecha=LUNES):
    respuesta, _ = armar_pedido(interpretacion, catalogo.clientes[cliente], fecha, catalogo)
    return respuesta


def lineas(r):
    return [(x.sku, x.cantidad) for x in r.lineas]


def test_pedido_confirmado_con_precio_descuento_y_fecha(catalogo):
    r = pedir(catalogo, interp(item("kola 600", ["B01"], 12), item("cloro", ["L03"], 2)))
    assert r.estado == "confirmado"
    assert lineas(r) == [("B01", 12), ("L03", 2)]
    assert r.lineas[0].descuento_pct == 3 and r.lineas[0].subtotal == 1396.8  # 12 × 120 × 0.97
    assert r.total == 1612.8
    assert r.fecha_entrega == "2026-11-26"
    assert r.motivos_revision == [] and r.pendientes == []


def test_sin_pedido_es_fuera_de_alcance(catalogo):
    r = pedir(catalogo, interp(contiene_pedido=False))
    assert (r.estado, r.lineas, r.total, r.fecha_entrega) == ("fuera_de_alcance", [], 0.0, None)


def test_si_el_modelo_dice_que_no_hay_pedido_se_ignoran_los_items(catalogo):
    r = pedir(catalogo, interp(item("kola", ["B01"], 2), contiene_pedido=False))
    assert r.estado == "fuera_de_alcance"


def test_mismo_producto_se_suma_y_la_correccion_reemplaza(catalogo):
    r = pedir(catalogo, interp(item("kola", ["B01"], 2), item("kola", ["B01"], 3)))
    assert lineas(r) == [("B01", 5)]
    r = pedir(catalogo, interp(item("kola", ["B01"], 3), item("kola", ["B01"], 5, accion="corregir")))
    assert lineas(r) == [("B01", 5)]


def test_quitar_elimina_la_linea(catalogo):
    r = pedir(catalogo, interp(item("kola", ["B01"], 3), item("cloro", ["L03"], 1),
                               item("cloro", ["L03"], None, accion="quitar")))
    assert lineas(r) == [("B01", 3)]


def test_ambiguo_no_elige_y_lista_opciones(catalogo):
    r = pedir(catalogo, interp(item("aceite", ["A07", "A06"], 2), item("kola", ["B01"], 1)))
    assert r.estado == "requiere_revision"
    assert lineas(r) == [("B01", 1)]
    assert [(p.motivo, p.texto, p.opciones) for p in r.pendientes] == [("producto_ambiguo", "aceite", ["A06", "A07"])]
    assert r.motivos_revision == ["producto_ambiguo"]


def test_producto_que_no_se_vende(catalogo):
    r = pedir(catalogo, interp(item("cerveza", [], 2)))
    assert r.estado == "requiere_revision" and r.lineas == [] and r.total == 0
    assert r.pendientes[0].motivo == "producto_no_existe" and r.pendientes[0].opciones == []
    assert r.fecha_entrega == "2026-11-26"


def test_sku_inventado_por_el_modelo_se_descarta(catalogo):
    respuesta, descartados = armar_pedido(interp(item("pepsi", ["Z99"], 2)), catalogo.clientes["C001"], LUNES, catalogo)
    assert descartados == ["Z99"]
    assert respuesta.pendientes[0].motivo == "producto_no_existe"


def test_cantidad_no_convertible(catalogo):
    r = pedir(catalogo, interp(item("botellas de kola", ["B01"], 36, "unidades_sueltas")))
    assert r.estado == "requiere_revision"
    assert [(p.motivo, p.opciones) for p in r.pendientes] == [("cantidad_no_convertible", ["B01"])]


def test_agotado_con_sustituto_no_requiere_revision_y_se_suma(catalogo):
    r = pedir(catalogo, interp(item("aceite dorado", ["A06"], 2), item("palma real", ["A07"], 1)))
    assert r.estado == "confirmado"
    assert lineas(r) == [("A06", 3)]
    assert [(s.sku_solicitado, s.sku_entregado, s.cantidad) for s in r.sustituciones] == [("A07", "A06", 1)]


def test_agotado_sin_sustituto_usa_el_nombre_del_catalogo(catalogo):
    r = pedir(catalogo, interp(item("cafecito", ["A13"], 2)))
    assert [(p.motivo, p.texto, p.opciones) for p in r.pendientes] == [
        ("agotado_sin_sustituto", "Café Altura Instantáneo 50 g", ["A13"])]


def test_lo_de_siempre_usa_el_ultimo_entregado_con_agregados_y_exclusiones(catalogo):
    # Último entregado de C001: PED-2 (B01×3, A07×1, A13×2, S06×4). PED-3 está cancelado.
    r = pedir(catalogo, interp(habitual(), item("mani", ["S06"], None, accion="quitar"), item("cloro", ["L03"], 1)))
    assert lineas(r) == [("B01", 3), ("A06", 1), ("L03", 1)]
    assert [(s.sku_solicitado, s.sku_entregado) for s in r.sustituciones] == [("A07", "A06")]
    assert [p.opciones for p in r.pendientes] == [["A13"]]
    assert r.motivos_revision == ["agotado_sin_sustituto"]


def test_lo_de_siempre_sin_historial_no_se_adivina(catalogo):
    r = pedir(catalogo, interp(habitual()), cliente="C004")
    assert r.estado == "requiere_revision" and r.lineas == []
    assert r.pendientes[0].motivo == "producto_ambiguo"


def test_credito_excedido_calcula_las_lineas_igual(catalogo):
    r = pedir(catalogo, interp(item("kola", ["B01"], 3)), cliente="C003")  # 700 + 360 > 1000
    assert r.estado == "requiere_revision"
    assert r.motivos_revision == ["credito_excedido"]
    assert r.total == 360.0 and r.pendientes == []


def test_pendientes_repetidos_se_registran_una_vez(catalogo):
    r = pedir(catalogo, interp(item("aceite", ["A06", "A07"], 1), item("aceite", ["A07", "A06"], 2)))
    assert len(r.pendientes) == 1


def test_mensaje_al_cliente_es_coherente(catalogo):
    r = pedir(catalogo, interp(item("kola", ["B01"], 2), item("aceite", ["A06", "A07"], 1)))
    assert "2 fardos de Kola Norte 600 ml" in r.mensaje_cliente
    assert "Q240.00" in r.mensaje_cliente
    assert "asesor" in r.mensaje_cliente
    assert "jueves 26 de noviembre" in r.mensaje_cliente
