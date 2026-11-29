"""ChatOpenRouter real con la llamada HTTP del SDK sustituida (sin red ni clave).

Verifica lo que viaja a OpenRouter (JSON Schema estricto, temperatura 0, mensajes de sistema y de
usuario) y que la respuesta se convierte en la Interpretacion con tokens y costo.
"""

import json
from datetime import datetime

import pytest

from pedidos.extraccion.llm import ExtractorLLM, crear_modelo
from pedidos.negocio.motor import armar_pedido

SALIDA = {"contiene_pedido": True, "items": [
    {"texto": "kola 600", "tipo": "producto", "skus": ["B01"], "cantidad": 2, "unidad": "unidad_venta",
     "accion": "agregar"},
    {"texto": "aceite", "tipo": "producto", "skus": ["A06", "A07"], "cantidad": 1, "unidad": "unidad_venta",
     "accion": "agregar"},
    {"texto": "latas de energía max", "tipo": "producto", "skus": ["B11"], "cantidad": 48,
     "unidad": "unidades_sueltas", "accion": "agregar"},
]}


class SDKFalso:
    def __init__(self, contenido):
        self.contenido = contenido
        self.recibido = None
        self.chat = self

    def send(self, messages, **params):
        self.recibido = {"messages": messages, **params}
        return {"id": "gen-1", "model": params["model"], "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": self.contenido}}],
                "usage": {"prompt_tokens": 2612, "completion_tokens": 141, "total_tokens": 2753, "cost": 0.00113}}


@pytest.fixture
def extractor(catalogo, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-prueba")

    def crear(contenido):
        llm = crear_modelo("google/gemini-3.5-flash-lite", timeout_s=5, reintentos=0)
        sdk = SDKFalso(contenido)
        llm.client = sdk
        return ExtractorLLM(catalogo, modelo="google/gemini-3.5-flash-lite", llm=llm), sdk

    return crear


def test_solicitud_con_json_schema_estricto_y_respuesta_completa(extractor, catalogo):
    ex, sdk = extractor(json.dumps(SALIDA))
    r = ex.interpretar(["Buenas, mándeme 2 fardos de kola 600, una caja de aceite", "y 48 latas de energía max"])
    formato = sdk.recibido["response_format"]
    assert formato["type"] == "json_schema" and formato["json_schema"]["strict"] is True
    assert formato["json_schema"]["schema"]["additionalProperties"] is False
    assert sdk.recibido["temperature"] == 0
    assert [m["role"] for m in sdk.recibido["messages"]] == ["system", "user"]
    assert (r.tokens_entrada, r.tokens_salida, r.costo_usd) == (2612, 141, 0.00113)
    pedido, _ = armar_pedido(r.interpretacion, catalogo.clientes["C001"], datetime(2026, 11, 23, 15, 20), catalogo)
    assert [(x.sku, x.cantidad) for x in pedido.lineas] == [("B01", 2), ("B11", 4)]
    assert pedido.total == 840.0 and pedido.fecha_entrega == "2026-11-26"


def test_respuesta_que_no_cumple_el_esquema_falla(extractor):
    from pedidos.extraccion import ErrorExtraccion

    ex, _ = extractor('{"contiene_pedido": true, "items": [{"sku": "B01", "precio": 1}]}')
    with pytest.raises(ErrorExtraccion):
        ex.interpretar(["2 fardos de kola 600"])
