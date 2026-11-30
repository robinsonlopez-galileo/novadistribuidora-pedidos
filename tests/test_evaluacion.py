import copy

from pedidos.evaluacion.calificadores import comparar, contrato_valido, explicar

ESPERADO = {
    "estado": "requiere_revision",
    "lineas": [{"sku": "B01", "cantidad": 2, "precio_unitario": 120.0, "descuento_pct": 0, "subtotal": 240.0}],
    "total": 240.0, "fecha_entrega": "2026-11-26", "sustituciones": [],
    "pendientes": [{"motivo": "producto_ambiguo", "texto": "una caja de aceite", "opciones": ["A06", "A07"]}],
    "motivos_revision": ["producto_ambiguo"],
}


def obtenido(**cambios):
    r = {"cliente_id": "C001", "mensaje_cliente": "hola", **copy.deepcopy(ESPERADO)}
    r.update(cambios)
    return r


def test_respuesta_identica_es_exacta_aunque_cambie_el_texto_del_pendiente():
    o = obtenido(pendientes=[{"motivo": "producto_ambiguo", "texto": "aceite", "opciones": ["A07", "A06"]}])
    assert comparar(o, ESPERADO)["exacto"]


def test_detecta_cada_diferencia():
    o = obtenido(total=250.0, fecha_entrega="2026-11-27", motivos_revision=[])
    r = comparar(o, ESPERADO)
    assert not r["total"] and not r["fecha_entrega"] and not r["motivos_revision"] and not r["exacto"]
    assert "fecha 2026-11-27" in explicar(o, ESPERADO)


def test_sin_respuesta_falla_todo():
    assert not any(comparar({"error": "timeout"}, ESPERADO).values())


def test_contrato_valido_revisa_reglas_del_estado():
    assert contrato_valido(obtenido())[0]
    assert not contrato_valido(obtenido(estado="confirmado"))[0]
    assert not contrato_valido(obtenido(estado="fuera_de_alcance"))[0]
    assert not contrato_valido(obtenido(total=999.0))[0]
