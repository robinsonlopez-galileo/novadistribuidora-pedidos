"""Extractor con LangChain y un modelo de OpenRouter, con salida estructurada."""

from __future__ import annotations

import time

from langchain_core.messages import HumanMessage, SystemMessage

from pedidos.datos import Catalogo
from pedidos.esquemas import Interpretacion
from pedidos.extraccion import ErrorExtraccion, ResultadoExtraccion
from pedidos.extraccion.prompt import bloque_mensajes, instrucciones


def crear_modelo(
    modelo: str,
    timeout_s: float = 20,
    reintentos: int = 1,
    razonamiento: str | None = None,
    max_tokens: int = 2000,
):
    """Modelo de OpenRouter. La clave se lee de OPENROUTER_API_KEY; nunca va en el código."""
    from langchain_openrouter import ChatOpenRouter

    parametros = dict(
        model=modelo,
        temperature=0,
        max_tokens=max_tokens,
        timeout=int(timeout_s * 1000),
        max_retries=reintentos,
        app_title="NovaDistribuidora pedidos",
        app_url="https://github.com/robinsonlopez-galileo/novadistribuidora-pedidos",
    )
    if razonamiento:
        parametros["reasoning"] = {"effort": razonamiento}
    return ChatOpenRouter(**parametros)


class ExtractorLLM:
    """prompt (instrucciones + catálogo) → modelo con salida estructurada → Interpretacion."""

    def __init__(
        self,
        catalogo: Catalogo,
        modelo: str,
        version_prompt: str = "v2",
        metodo: str = "json_schema",
        estricto: bool = True,
        llm=None,
        **opciones_modelo,
    ):
        self.modelo = modelo
        self.version_prompt = version_prompt
        self.nombre = f"llm:{modelo}:{version_prompt}"
        self._sistema = instrucciones(catalogo, version_prompt)
        llm = llm if llm is not None else crear_modelo(modelo, **opciones_modelo)
        self._cadena = llm.with_structured_output(
            Interpretacion,
            method=metodo,
            strict=estricto if metodo == "json_schema" else None,
            include_raw=True,
        )

    def interpretar(self, mensajes: list[str]) -> ResultadoExtraccion:
        inicio = time.perf_counter()
        salida = self._cadena.invoke(
            [SystemMessage(content=self._sistema), HumanMessage(content=bloque_mensajes(mensajes))],
            config={"run_name": "extraer_pedido", "tags": [self.nombre]},
        )
        latencia = time.perf_counter() - inicio
        crudo = salida.get("raw")
        interpretacion = salida.get("parsed")
        if interpretacion is None:
            raise ErrorExtraccion(f"El modelo no devolvió la salida estructurada: {salida.get('parsing_error')}")
        uso = getattr(crudo, "usage_metadata", None) or {}
        metadatos = getattr(crudo, "response_metadata", None) or {}
        costo = metadatos.get("cost")
        return ResultadoExtraccion(
            interpretacion=interpretacion,
            extractor=self.nombre,
            latencia_s=latencia,
            tokens_entrada=uso.get("input_tokens"),
            tokens_salida=uso.get("output_tokens"),
            costo_usd=float(costo) if costo is not None else None,
        )
