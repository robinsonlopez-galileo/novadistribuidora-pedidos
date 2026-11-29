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


class _Respuesta:
    def model_dump(self):
        return {"estado": "confirmado"}


class _Extraccion:
    latencia_s, tokens_entrada, tokens_salida, costo_usd = 0.01, 10, 2, 0.0001


class _Resultado:
    respuesta, extraccion = _Respuesta(), _Extraccion()


class ServicioConLimite:
    """Responde 429 las primeras veces, como OpenRouter con una cuenta nueva."""

    def __init__(self, fallos: int):
        self.fallos, self.llamadas = fallos, 0

    def interpretar(self, _solicitud):
        self.llamadas += 1
        if self.llamadas <= self.fallos:
            raise RuntimeError("TooManyRequestsResponseError: Rate limit exceeded: new-account-rpm")
        return _Resultado()


def test_un_429_se_reintenta_y_no_cuenta_como_error_ni_como_latencia():
    from pedidos.evaluacion.__main__ import Corrida

    corrida = Corrida("llm:x", ServicioConLimite(fallos=2), espera_429_s=0.05)
    salida = corrida.predecir("D1", "C001", "2026-11-23T15:20", ["2 fardos de kola"])
    medicion = corrida.mediciones["D1"]
    assert salida == {"estado": "confirmado"} and medicion["error"] is None
    assert corrida.reintentos_429 == 2 and medicion["latencia_s"] < 0.05


def test_otros_errores_no_se_reintentan():
    from pedidos.evaluacion.__main__ import Corrida

    class Roto:
        llamadas = 0

        def interpretar(self, _s):
            Roto.llamadas += 1
            raise ValueError("salida inválida")

    corrida = Corrida("llm:x", Roto(), espera_429_s=0.01)
    assert "error" in corrida.predecir("D1", "C001", "2026-11-23T15:20", ["hola"])
    assert Roto.llamadas == 1 and corrida.reintentos_429 == 0


def test_ritmo_espacia_las_solicitudes():
    import time

    from pedidos.evaluacion.__main__ import Ritmo

    ritmo, inicio = Ritmo(rpm=1200), time.monotonic()  # una cada 0.05 s
    for _ in range(4):
        ritmo.esperar()
    assert time.monotonic() - inicio >= 0.14
