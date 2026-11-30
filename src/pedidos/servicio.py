"""Orquestación de una solicitud: cliente → extracción (LLM o reglas) → motor de negocio → respuesta."""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field

import mlflow
from mlflow.entities import SpanType

from pedidos.configuracion import Configuracion
from pedidos.datos import Catalogo
from pedidos.esquemas import RespuestaPedido, SolicitudPedido
from pedidos.extraccion import Extractor, ResultadoExtraccion
from pedidos.extraccion.reglas import ExtractorReglas
from pedidos.negocio.motor import armar_pedido

log = logging.getLogger("pedidos.servicio")

VENTANA_ERROR_LLM_S = 120


class ClienteNoExiste(LookupError):
    pass


@dataclass
class EstadoLLM:
    configurado: bool
    ultimo_error: str | None = None
    ultimo_error_ts: float | None = None
    solicitudes_respaldo: int = 0

    def con_falla_reciente(self) -> bool:
        return self.ultimo_error_ts is not None and time.time() - self.ultimo_error_ts < VENTANA_ERROR_LLM_S


@dataclass
class Resultado:
    respuesta: RespuestaPedido
    extraccion: ResultadoExtraccion
    latencia_s: float
    descartados: list[str] = field(default_factory=list)


def crear_extractor(config: Configuracion, catalogo: Catalogo, modelo: str | None = None,
                    version_prompt: str | None = None) -> Extractor:
    """Extractor principal según la configuración. Sin clave de OpenRouter se usa el de reglas."""
    if config.extractor == "reglas":
        return ExtractorReglas(catalogo)
    clave = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not clave or clave.endswith("..."):
        log.warning("OPENROUTER_API_KEY no está definida: se usa el extractor por reglas")
        return ExtractorReglas(catalogo)
    from pedidos.extraccion.llm import ExtractorLLM

    return ExtractorLLM(
        catalogo,
        modelo=modelo or config.modelo_llm,
        version_prompt=version_prompt or os.getenv("PROMPT_VERSION", "v2"),
        metodo=config.llm_metodo,
        estricto=config.llm_estricto,
        timeout_s=config.llm_timeout_s,
        reintentos=config.llm_reintentos,
        razonamiento=config.llm_razonamiento,
        max_tokens=config.llm_max_tokens,
    )


class ServicioPedidos:
    def __init__(self, config: Configuracion, catalogo: Catalogo, extractor: Extractor,
                 respaldo: Extractor | None = None):
        self.config = config
        self.catalogo = catalogo
        self.extractor = extractor
        self.respaldo = respaldo
        self.llm = EstadoLLM(configurado=extractor.nombre.startswith("llm:"))

    def _extraer(self, mensajes: list[str]) -> ResultadoExtraccion:
        with mlflow.start_span(name="extraccion", span_type=SpanType.PARSER) as span:
            span.set_inputs({"mensajes": mensajes, "extractor": self.extractor.nombre})
            try:
                resultado = self.extractor.interpretar(mensajes)
                if self.llm.configurado:
                    self.llm.ultimo_error_ts = None
            except Exception as error:  # noqa: BLE001 - cualquier fallo del proveedor activa el respaldo
                detalle = f"{type(error).__name__}: {str(error)[:300]}"
                log.warning("Falló el extractor %s: %s", self.extractor.nombre, detalle)
                self.llm.ultimo_error, self.llm.ultimo_error_ts = detalle, time.time()
                if self.respaldo is None:
                    raise
                self.llm.solicitudes_respaldo += 1
                resultado = self.respaldo.interpretar(mensajes)
                resultado.respaldo = True
                resultado.errores.append(detalle)
            span.set_outputs(resultado.interpretacion.model_dump())
            span.set_attributes({
                "extractor": resultado.extractor, "respaldo": resultado.respaldo,
                "latencia_s": round(resultado.latencia_s, 4),
                "tokens_entrada": resultado.tokens_entrada or 0, "tokens_salida": resultado.tokens_salida or 0,
                "costo_usd": resultado.costo_usd if resultado.costo_usd is not None else -1.0,
            })
            return resultado

    @mlflow.trace(name="interpretar_pedido", span_type=SpanType.CHAIN)
    def interpretar(self, solicitud: SolicitudPedido) -> Resultado:
        inicio = time.perf_counter()
        cliente = self.catalogo.clientes.get(solicitud.cliente_id)
        if cliente is None:
            raise ClienteNoExiste(solicitud.cliente_id)
        mensajes = [m for m in solicitud.mensajes if m.strip()]
        extraccion = self._extraer(mensajes)
        with mlflow.start_span(name="aplicar_politicas", span_type=SpanType.CHAIN) as span:
            span.set_inputs({"interpretacion": extraccion.interpretacion.model_dump(),
                             "cliente_id": cliente.cliente_id, "fecha_hora": solicitud.fecha_hora.isoformat()})
            respuesta, descartados = armar_pedido(
                extraccion.interpretacion, cliente, solicitud.fecha_hora, self.catalogo, self.config.hora_corte
            )
            span.set_outputs(respuesta.model_dump())
            if descartados:
                span.set_attribute("sku_descartados", descartados)
        latencia = time.perf_counter() - inicio
        if mlflow.get_current_active_span() is not None:
            self._etiquetar(cliente.cliente_id, respuesta, extraccion, latencia)
        return Resultado(respuesta=respuesta, extraccion=extraccion, latencia_s=latencia, descartados=descartados)

    @staticmethod
    def _etiquetar(cliente_id: str, respuesta: RespuestaPedido, extraccion: ResultadoExtraccion,
                   latencia: float) -> None:
        mlflow.update_current_trace(
            tags={
                "cliente_id": cliente_id,
                "estado": respuesta.estado,
                "extractor": extraccion.extractor,
                "respaldo": str(extraccion.respaldo).lower(),
                "motivos": ",".join(respuesta.motivos_revision) or "ninguno",
            },
            metadata={
                "latencia_s": f"{latencia:.4f}",
                "tokens_entrada": str(extraccion.tokens_entrada or 0),
                "tokens_salida": str(extraccion.tokens_salida or 0),
                "costo_usd": "" if extraccion.costo_usd is None else f"{extraccion.costo_usd:.8f}",
            },
        )
