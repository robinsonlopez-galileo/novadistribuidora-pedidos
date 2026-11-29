"""API del servicio (contrato del Anexo del enunciado)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from pedidos import __version__
from pedidos.configuracion import Configuracion, cargar
from pedidos.datos import DatosInvalidos, cargar_catalogo
from pedidos.esquemas import RespuestaPedido, SolicitudPedido
from pedidos.extraccion.reglas import ExtractorReglas
from pedidos.observabilidad import MonitorMLflow
from pedidos.servicio import ClienteNoExiste, ServicioPedidos, crear_extractor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("pedidos.api")

_CAMPOS = {"cliente_id", "fecha_hora", "mensajes"}


def _motivo(error: dict) -> dict:
    ubicacion = [str(p) for p in error.get("loc", []) if p != "body"]
    campo = ".".join(ubicacion) or "cuerpo"
    tipo = error.get("type", "")
    if tipo == "json_invalid":
        return {"campo": "cuerpo", "motivo": "el cuerpo no es un JSON válido"}
    if tipo == "missing":
        texto = f"falta el campo obligatorio '{campo}'"
    elif tipo in {"model_type", "dict_type"} and campo == "cuerpo":
        texto = "el cuerpo debe ser un objeto JSON con cliente_id, fecha_hora y mensajes"
    else:
        texto = str(error.get("msg", "valor inválido")).removeprefix("Value error, ")
        if campo != "cuerpo" and not texto.startswith(campo.split(".")[0]):
            texto = f"{campo}: {texto}"
    return {"campo": campo, "motivo": texto}


class CuerpoEnUTF8:
    """Middleware ASGI: convierte a UTF-8 los cuerpos que no lo están.

    La consola de Windows (curl en Git Bash o cmd) envía los acentos en cp1252; sin esto FastAPI responde
    400 "There was an error parsing the body" y el cliente pierde el pedido. Se reintenta como cp1252 y,
    si tampoco sirve, como latin-1 (que nunca falla). Un JSON mal formado sigue siendo 422.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return
        partes, mas = [], True
        while mas:
            mensaje = await receive()
            if mensaje["type"] != "http.request":
                await self.app(scope, _repetir([mensaje], receive), send)
                return
            partes.append(mensaje.get("body", b""))
            mas = mensaje.get("more_body", False)
        cuerpo = b"".join(partes)
        try:
            cuerpo.decode("utf-8")
        except UnicodeDecodeError:
            try:
                texto = cuerpo.decode("cp1252")
            except UnicodeDecodeError:
                texto = cuerpo.decode("latin-1")
            cuerpo = texto.encode("utf-8")
            cabeceras = [(k, v) for k, v in scope["headers"] if k.lower() != b"content-length"]
            cabeceras.append((b"content-length", str(len(cuerpo)).encode()))
            scope = {**scope, "headers": cabeceras}
            log.info("Cuerpo recibido en una codificación distinta de UTF-8; convertido")
        await self.app(scope, _repetir([{"type": "http.request", "body": cuerpo, "more_body": False}], receive),
                       send)


def _repetir(mensajes: list, receive):
    pendientes = list(mensajes)

    async def recibir():
        return pendientes.pop(0) if pendientes else await receive()

    return recibir


def crear_app(servicio: ServicioPedidos | None = None, monitor=None,
              config: Configuracion | None = None) -> FastAPI:
    """Fábrica de la app. Las pruebas inyectan el servicio y un monitor sin red."""
    estado: dict = {"servicio": servicio, "monitor": monitor, "error_datos": None}

    @asynccontextmanager
    async def ciclo_de_vida(_app: FastAPI):
        cfg = config or cargar()
        if estado["servicio"] is None:
            try:
                catalogo = cargar_catalogo(cfg.datos_dir)
                principal = crear_extractor(cfg, catalogo)
                respaldo = ExtractorReglas(catalogo) if cfg.respaldo_reglas and principal.nombre != "reglas" else None
                estado["servicio"] = ServicioPedidos(cfg, catalogo, principal, respaldo)
                log.info("Servicio listo: %d productos, %d clientes, extractor %s",
                         len(catalogo.productos), len(catalogo.clientes), principal.nombre)
            except DatosInvalidos as error:
                estado["error_datos"] = str(error)
                log.error("No se pudieron cargar los datos publicados: %s", error)
        if estado["monitor"] is None:
            estado["monitor"] = MonitorMLflow(cfg.mlflow_uri, cfg.mlflow_experimento, cfg.intervalo_salud_s)
        estado["monitor"].iniciar()
        yield
        estado["monitor"].detener()

    app = FastAPI(
        title="NovaDistribuidora · Toma de pedidos por WhatsApp",
        version=__version__,
        lifespan=ciclo_de_vida,
    )
    app.add_middleware(CuerpoEnUTF8)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_request: Request, exc: RequestValidationError):
        errores = [_motivo(e) for e in exc.errors()]
        detalle = "Solicitud inválida: " + "; ".join(e["motivo"] for e in errores)
        return JSONResponse(status_code=422, content={"detail": detalle, "errores": errores})

    @app.post("/v1/pedidos/interpretar", response_model=RespuestaPedido)
    def interpretar(solicitud: SolicitudPedido):
        servicio = estado["servicio"]
        if servicio is None:
            return JSONResponse(status_code=503, content={"detail": f"Datos no disponibles: {estado['error_datos']}"})
        try:
            return servicio.interpretar(solicitud).respuesta
        except ClienteNoExiste:
            return JSONResponse(status_code=404, content={"detail": f"El cliente {solicitud.cliente_id} no existe"})

    @app.get("/health")
    def salud():
        servicio: ServicioPedidos | None = estado["servicio"]
        monitor = estado["monitor"]
        if servicio is None:
            return JSONResponse(status_code=503, content={
                "estado": "no_disponible", "motivo": f"Datos no disponibles: {estado['error_datos']}",
            })
        motivos = []
        mlflow_ok = bool(monitor and monitor.disponible)
        if not mlflow_ok:
            motivos.append(f"MLflow no disponible: {getattr(monitor, 'ultimo_error', None) or 'sin conexión'}; "
                           "las solicitudes se atienden y sus trazas quedan en cola hasta que vuelva")
        llm = servicio.llm
        if llm.configurado and llm.con_falla_reciente():
            motivos.append(f"El modelo de lenguaje falló recientemente ({llm.ultimo_error}); "
                           "se usa el respaldo por reglas")
        if not llm.configurado:
            motivos.append("Sin modelo de lenguaje configurado (falta OPENROUTER_API_KEY o EXTRACTOR=reglas): "
                           "se usa el extractor por reglas")
        cuerpo = {
            "estado": "degradado" if motivos else "ok",
            "motivo": " | ".join(motivos) if motivos else None,
            "dependencias": {
                "mlflow": mlflow_ok,
                "datos": True,
                "modelo_lenguaje": llm.configurado and not llm.con_falla_reciente(),
            },
            "extractor": servicio.extractor.nombre,
            "version": __version__,
        }
        return cuerpo

    return app


app = crear_app()
