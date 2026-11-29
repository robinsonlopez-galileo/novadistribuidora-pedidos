"""Resume lo que hay en MLflow y lo escribe en evidencia/mlflow_resumen.md y evidencia/mlflow_resumen.json.

    pip install "mlflow==3.18.0"     # o dentro del contenedor:
    docker compose run --rm --entrypoint python evaluacion scripts/exportar_evidencia.py

Incluye: corridas de evaluación con sus métricas, trazas de la API agrupadas por estado, extractor y
respaldo, y el árbol de spans de una traza con su latencia, tokens y costo.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections import Counter
from pathlib import Path

import mlflow

logging.getLogger("mlflow").setLevel(logging.ERROR)

METRICAS = ["exacto", "exacto_publicado", "exacto_propio", "estado", "lineas", "pendientes", "total",
            "fecha_entrega", "motivos_revision", "contrato", "errores", "extraccion_p50_s", "extraccion_p95_s",
            "latencia_p95_s", "costo_por_1000_pedidos_usd", "tokens_entrada_medios", "tokens_salida_medios"]


def arbol(traza) -> list[str]:
    hijos: dict[str | None, list] = {}
    for s in traza.data.spans:
        hijos.setdefault(s.parent_id, []).append(s)
    lineas = []

    def visitar(span, nivel):
        dur = (span.end_time_ns - span.start_time_ns) / 1e9 if span.end_time_ns else 0
        extra = ""
        uso = span.attributes.get("mlflow.chat.tokenUsage")
        if uso:
            extra = f" · tokens {uso.get('input_tokens')} + {uso.get('output_tokens')}"
        if span.name == "extraccion":
            extra = (f" · extractor {span.attributes.get('extractor')} · respaldo {span.attributes.get('respaldo')}"
                     f" · costo USD {span.attributes.get('costo_usd')}")
        lineas.append(f"{'  ' * nivel}- `{span.name}` ({span.span_type}) {dur:.3f} s{extra}")
        for h in sorted(hijos.get(span.span_id, []), key=lambda s: s.start_time_ns):
            visitar(h, nivel + 1)

    for raiz in hijos.get(None, []):
        visitar(raiz, 0)
    return lineas


def main() -> None:
    # La consola de Windows (o una tubería como `| tee`) usa cp1252; la salida lleva ↳, «», etc.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--mlflow", default=os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    p.add_argument("--salida", type=Path, default=Path("evidencia"))
    args = p.parse_args()
    mlflow.set_tracking_uri(args.mlflow)
    md = ["# Resumen de MLflow", "", f"Servidor `{args.mlflow}` · generado con `scripts/exportar_evidencia.py`.", ""]
    datos: dict = {}

    evaluacion = mlflow.get_experiment_by_name("pedidos-evaluacion")
    if evaluacion:
        runs = mlflow.search_runs([evaluacion.experiment_id], output_format="list", order_by=["start_time ASC"])
        md += ["## Corridas de evaluación (experimento `pedidos-evaluacion`)", "",
               "| Corrida | " + " | ".join(METRICAS) + " |", "|---" * (len(METRICAS) + 1) + "|"]
        datos["corridas"] = []
        for r in runs:
            m = r.data.metrics
            datos["corridas"].append({"nombre": r.info.run_name, "run_id": r.info.run_id, "metricas": m})
            celdas = ["—" if k not in m else f"{m[k]:.3f}" for k in METRICAS]
            md.append(f"| `{r.info.run_name}` | " + " | ".join(celdas) + " |")
        md.append("")

    api = mlflow.get_experiment_by_name("pedidos-whatsapp")
    if api:
        trazas = mlflow.search_traces(locations=[api.experiment_id], max_results=1000, return_type="list")
        estados = Counter(t.info.tags.get("estado", "error") for t in trazas)
        extractores = Counter(t.info.tags.get("extractor", "—") for t in trazas)
        respaldo = Counter(t.info.tags.get("respaldo", "—") for t in trazas)
        latencias = sorted(float(t.info.trace_metadata.get("latencia_s") or 0) for t in trazas
                           if t.info.trace_metadata.get("latencia_s"))
        costos = [float(t.info.trace_metadata["costo_usd"]) for t in trazas if t.info.trace_metadata.get("costo_usd")]
        datos["trazas_api"] = {"total": len(trazas), "estados": estados, "extractores": extractores,
                               "respaldo": respaldo}
        md += ["## Trazas de la API (experimento `pedidos-whatsapp`)", "",
               f"- Trazas: {len(trazas)}",
               f"- Por estado del pedido: {dict(estados)}",
               f"- Por extractor: {dict(extractores)} · respaldo usado: {dict(respaldo)}"]
        if latencias:
            md.append(f"- Latencia registrada en la traza: p50 {latencias[len(latencias) // 2]:.3f} s, "
                      f"máx {latencias[-1]:.3f} s")
        if costos:
            md.append(f"- Costo total registrado: USD {sum(costos):.5f} en {len(costos)} solicitudes")
        con_llm = [t for t in trazas if any(s.span_type == "CHAT_MODEL" for s in t.data.spans)]
        ejemplo = (con_llm or [t for t in trazas if t.info.tags.get("estado")] or trazas)[:1]
        if ejemplo:
            t = ejemplo[0]
            md += ["", f"### Traza de ejemplo `{t.info.trace_id}`", "",
                   f"Entrada: `{json.dumps(t.data.spans[0].inputs, ensure_ascii=False, default=str)[:300]}`", ""]
            md += arbol(t)
        md.append("")

    args.salida.mkdir(parents=True, exist_ok=True)
    (args.salida / "mlflow_resumen.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (args.salida / "mlflow_resumen.json").write_text(json.dumps(datos, indent=2, default=str), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
