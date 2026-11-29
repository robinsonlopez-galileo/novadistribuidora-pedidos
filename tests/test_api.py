import pytest
from ayudas import interp, item
from fastapi.testclient import TestClient

from pedidos.api import crear_app
from pedidos.configuracion import cargar
from pedidos.extraccion import ResultadoExtraccion
from pedidos.extraccion.reglas import ExtractorReglas
from pedidos.observabilidad import SinMonitor
from pedidos.servicio import ServicioPedidos

VALIDA = {"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20", "mensajes": ["2 fardos de kola 600", "y 1 de aceite"]}


class ExtractorFijo:
    """Hace de modelo de lenguaje: devuelve siempre la misma interpretación."""

    nombre = "llm:falso"

    def __init__(self, interpretacion=None, error: Exception | None = None):
        self.interpretacion = interpretacion
        self.error = error
        self.llamadas = 0

    def interpretar(self, mensajes):
        self.llamadas += 1
        if self.error:
            raise self.error
        return ResultadoExtraccion(interpretacion=self.interpretacion, extractor=self.nombre, latencia_s=0.01,
                                   tokens_entrada=100, tokens_salida=20, costo_usd=0.0001)


def cliente_http(catalogo, extractor, mlflow_ok=True, respaldo=True):
    servicio = ServicioPedidos(cargar(), catalogo, extractor, ExtractorReglas(catalogo) if respaldo else None)
    app = crear_app(servicio=servicio, monitor=SinMonitor(disponible=mlflow_ok, error="sin conexión"))
    return TestClient(app), servicio


@pytest.fixture
def api(catalogo):
    extractor = ExtractorFijo(interp(item("kola 600", ["B01"], 2), item("aceite", ["A06", "A07"], 1)))
    with cliente_http(catalogo, extractor)[0] as c:
        yield c


def test_respuesta_cumple_el_contrato(api):
    r = api.post("/v1/pedidos/interpretar", json=VALIDA)
    assert r.status_code == 200
    cuerpo = r.json()
    assert set(cuerpo) == {"cliente_id", "estado", "lineas", "total", "fecha_entrega", "sustituciones",
                           "pendientes", "motivos_revision", "mensaje_cliente"}
    assert cuerpo["estado"] == "requiere_revision"
    assert cuerpo["lineas"] == [{"sku": "B01", "cantidad": 2, "precio_unitario": 120.0, "descuento_pct": 0,
                                 "subtotal": 240.0}]
    assert cuerpo["total"] == 240.0 and cuerpo["fecha_entrega"] == "2026-11-26"
    assert cuerpo["pendientes"] == [{"motivo": "producto_ambiguo", "texto": "aceite", "opciones": ["A06", "A07"]}]


def test_cliente_id_se_normaliza(api):
    r = api.post("/v1/pedidos/interpretar", json={**VALIDA, "cliente_id": " c001 "})
    assert r.status_code == 200 and r.json()["cliente_id"] == "C001"


def test_cliente_inexistente_404(api):
    r = api.post("/v1/pedidos/interpretar", json={**VALIDA, "cliente_id": "C999"})
    assert r.status_code == 404
    assert "C999" in r.json()["detail"]


@pytest.mark.parametrize("cuerpo,fragmento", [
    ({"fecha_hora": "2026-11-23T15:20", "mensajes": ["hola"]}, "cliente_id"),
    ({"cliente_id": "C001", "mensajes": ["hola"]}, "fecha_hora"),
    ({"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20"}, "mensajes"),
    ({**VALIDA, "mensajes": []}, "vacía"),
    ({**VALIDA, "mensajes": ["   ", ""]}, "vacíos"),
    ({**VALIDA, "mensajes": "hola"}, "lista"),
    ({**VALIDA, "mensajes": [1, 2]}, "texto"),
    ({**VALIDA, "fecha_hora": "23/11/2026 15:20"}, "AAAA-MM-DDTHH:MM"),
    ({**VALIDA, "fecha_hora": "2026-11-31T10:00"}, "fecha_hora"),
    ({**VALIDA, "fecha_hora": "2026-11-23T25:00"}, "fecha_hora"),
    ({**VALIDA, "fecha_hora": "2026-11-23"}, "AAAA-MM-DDTHH:MM"),
    ({**VALIDA, "cliente_id": 1}, "cliente_id"),
    ({**VALIDA, "cliente_id": ""}, "cliente_id"),
])
def test_solicitudes_invalidas_422_con_motivo(api, cuerpo, fragmento):
    r = api.post("/v1/pedidos/interpretar", json=cuerpo)
    assert r.status_code == 422
    assert fragmento in r.json()["detail"]


def test_json_mal_formado_422(api):
    r = api.post("/v1/pedidos/interpretar", content="{no es json", headers={"content-type": "application/json"})
    assert r.status_code == 422
    assert "JSON" in r.json()["detail"]


@pytest.mark.parametrize("codificacion", ["cp1252", "latin-1"])
def test_cuerpo_con_acentos_desde_consola_de_windows(catalogo, codificacion):
    """curl en Git Bash/cmd envía los acentos en cp1252: debe atenderse igual que en UTF-8."""
    extractor = ExtractorFijo(interp(item("kola 600", ["B01"], 2)))
    cuerpo = ('{"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20", '
              '"mensajes": ["Buenas, mándeme 2 fardos de kola 600", "y algo de energía"]}')
    with cliente_http(catalogo, extractor)[0] as c:
        r = c.post("/v1/pedidos/interpretar", content=cuerpo.encode(codificacion),
                   headers={"content-type": "application/json"})
    assert r.status_code == 200, r.text
    assert r.json()["lineas"][0]["sku"] == "B01"


def test_json_mal_formado_con_acentos_sigue_siendo_422(api):
    r = api.post("/v1/pedidos/interpretar", content='{"mensajes": ["mándeme"'.encode("cp1252"),
                 headers={"content-type": "application/json"})
    assert r.status_code == 422 and "JSON" in r.json()["detail"]


def test_health_ok(catalogo):
    with cliente_http(catalogo, ExtractorFijo(interp()))[0] as c:
        r = c.get("/health")
    assert r.status_code == 200 and r.json()["estado"] == "ok"


def test_health_degradado_sin_mlflow_y_la_api_sigue_respondiendo(catalogo):
    extractor = ExtractorFijo(interp(item("kola", ["B01"], 2)))
    with cliente_http(catalogo, extractor, mlflow_ok=False)[0] as c:
        salud = c.get("/health")
        pedido = c.post("/v1/pedidos/interpretar", json=VALIDA)
    assert salud.status_code == 200
    assert salud.json()["estado"] == "degradado" and "MLflow" in salud.json()["motivo"]
    assert salud.json()["dependencias"]["mlflow"] is False
    assert pedido.status_code == 200 and pedido.json()["estado"] == "confirmado"


def test_si_el_modelo_falla_responde_con_el_respaldo_y_lo_informa(catalogo):
    extractor = ExtractorFijo(error=TimeoutError("OpenRouter no respondió"))
    c, servicio = cliente_http(catalogo, extractor)
    with c:
        r = c.post("/v1/pedidos/interpretar", json={**VALIDA, "mensajes": ["mándeme 2 fardos de kola 600"]})
        salud = c.get("/health").json()
    assert r.status_code == 200
    assert [(x["sku"], x["cantidad"]) for x in r.json()["lineas"]] == [("B01", 2)]
    assert servicio.llm.solicitudes_respaldo == 1
    assert salud["estado"] == "degradado" and "respaldo" in salud["motivo"]


def test_sin_respaldo_un_fallo_del_modelo_no_se_oculta(catalogo):
    c, _ = cliente_http(catalogo, ExtractorFijo(error=RuntimeError("caído")), respaldo=False)
    with c, pytest.raises(RuntimeError):
        c.post("/v1/pedidos/interpretar", json=VALIDA)
