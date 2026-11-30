import pytest
from ayudas import interp, item
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from pedidos.extraccion import ErrorExtraccion
from pedidos.extraccion.llm import ExtractorLLM
from pedidos.extraccion.prompt import instrucciones
from pedidos.extraccion.reglas import ExtractorReglas


class ModeloFalso:
    """Sustituye a ChatOpenRouter: registra la llamada y devuelve una salida estructurada fija."""

    def __init__(self, parsed, costo=0.00042):
        self.parsed = parsed
        self.costo = costo
        self.recibido = None
        self.opciones = None

    def with_structured_output(self, schema, **opciones):
        self.opciones = {"schema": schema, **opciones}

        def responder(mensajes):
            self.recibido = mensajes
            crudo = AIMessage(content="{}", usage_metadata={"input_tokens": 3100, "output_tokens": 90,
                                                            "total_tokens": 3190},
                              response_metadata={"cost": self.costo})
            return {"raw": crudo, "parsed": self.parsed, "parsing_error": None}

        return RunnableLambda(responder)


def test_extractor_llm_usa_salida_estructurada_y_registra_uso(catalogo):
    esperado = interp(item("kola 600", ["B01"], 2))
    modelo = ModeloFalso(esperado)
    ex = ExtractorLLM(catalogo, modelo="proveedor/modelo", llm=modelo)
    r = ex.interpretar(["mándeme 2 fardos de kola 600"])
    assert r.interpretacion == esperado
    assert (r.tokens_entrada, r.tokens_salida, r.costo_usd) == (3100, 90, 0.00042)
    assert modelo.opciones["method"] == "json_schema" and modelo.opciones["include_raw"] is True
    sistema, humano = modelo.recibido
    assert "B01 | Kola Norte 600 ml" in sistema.content
    assert "[1] mándeme 2 fardos de kola 600" in humano.content


def test_extractor_llm_falla_si_no_hay_salida_estructurada(catalogo):
    ex = ExtractorLLM(catalogo, modelo="proveedor/modelo", llm=ModeloFalso(None))
    with pytest.raises(ErrorExtraccion):
        ex.interpretar(["hola"])


def test_instrucciones_v1_sin_ejemplos_y_v2_con_ejemplos(catalogo):
    assert "EJEMPLOS" not in instrucciones(catalogo, "v1")
    assert "EJEMPLOS" in instrucciones(catalogo, "v2")
    with pytest.raises(ValueError):
        instrucciones(catalogo, "v9")


@pytest.mark.parametrize("mensaje,esperado", [
    ("mándeme 3 fardos de kola 600 y 48 latas de energia max", [("B01", 3, "unidad_venta"),
                                                                ("B11", 48, "unidades_sueltas")]),
    ("una docena de cloro blancura", [("L03", 1, "docenas")]),
    ("kola de litro y medio: 4", [("B02", 4, "unidad_venta")]),
    ("y unas manias la finca", [("S06", None, "no_indicada")]),
])
def test_reglas_cantidades_y_unidades(catalogo, mensaje, esperado):
    items = ExtractorReglas(catalogo).interpretar([mensaje]).interpretacion.items
    assert [(i.skus[0], i.cantidad, i.unidad) for i in items] == esperado


def test_reglas_ambiguo_inexistente_habitual_y_correccion(catalogo):
    ex = ExtractorReglas(catalogo)
    items = ex.interpretar(["lo de siempre y 2 cajas de aceite, 3 cajas de cerveza",
                            "3 fardos de kola 600, no, mejor que sean 5", "pero sin el cloro"]).interpretacion.items
    resumen = [(i.tipo, i.skus, i.cantidad, i.accion) for i in items]
    assert resumen[0] == ("pedido_habitual", [], None, "agregar")
    assert ("producto", ["A06", "A07"], 2, "agregar") in resumen
    assert ("producto", [], 3, "agregar") in resumen
    assert ("producto", ["B01"], 5, "corregir") in resumen
    assert ("producto", ["L03"], None, "quitar") in resumen


def test_reglas_mensaje_sin_pedido(catalogo):
    r = ExtractorReglas(catalogo).interpretar(["¿A qué hora pasa el camión?", "gracias don"])
    assert r.interpretacion.contiene_pedido is False
