"""Compara alternativas (extractor por reglas, modelos e instrucciones) en calidad, latencia y costo.

    python -m pedidos.evaluacion                                  # alternativas por defecto
    python -m pedidos.evaluacion --alternativas reglas llm:google/gemini-3.5-flash-lite:v2
    python -m pedidos.evaluacion --limite 5                       # prueba rápida
    python -m pedidos.evaluacion --sin-mlflow                     # solo archivos locales

Cada alternativa es una corrida de MLflow (mlflow.genai.evaluate) con sus trazas, los calificadores
por caso y métricas agregadas de latencia y costo. Los resultados quedan además en evidencia/.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from pedidos.configuracion import cargar
from pedidos.datos import cargar_catalogo
from pedidos.esquemas import SolicitudPedido
from pedidos.evaluacion.calificadores import CRITERIOS, comparar, explicar, juez_mensaje, scorers_mlflow
from pedidos.extraccion.reglas import ExtractorReglas
from pedidos.servicio import ServicioPedidos

ALTERNATIVAS_POR_DEFECTO = [
    "reglas",
    "llm:google/gemini-3.5-flash-lite:v2",
    "llm:google/gemini-3.5-flash-lite:v1",
    "llm:google/gemini-3.8-flash:v2",
]
# Precios de lista en OpenRouter (USD por millón de tokens de entrada / salida), consultados el
# 2026-11-28. Solo se usan si la respuesta de OpenRouter no trae usage.cost.
PRECIOS_LISTA = {
    "google/gemini-3.5-flash-lite": (0.30, 2.50),
    "google/gemini-3.8-flash": (0.75, 3.75),
    "openai/gpt-5-mini": (0.25, 2.00),
}


def leer_casos(rutas: list[Path]) -> list[dict]:
    casos = []
    for ruta in rutas:
        if not ruta.exists():
            print(f"AVISO: no existe {ruta}; se omite", file=sys.stderr)
            continue
        origen = "propio" if "propios" in ruta.name else "publicado"
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if linea.strip():
                caso = json.loads(linea)
                caso["origen"] = origen
                casos.append(caso)
    return casos


def crear_servicio(alternativa: str, cfg, catalogo) -> ServicioPedidos:
    if alternativa == "reglas":
        extractor = ExtractorReglas(catalogo)
    else:
        partes = alternativa.split(":", 2)
        modelo, version = partes[1], (partes[2] if len(partes) > 2 else "v2")
        from pedidos.extraccion.llm import ExtractorLLM

        extractor = ExtractorLLM(
            catalogo, modelo=modelo, version_prompt=version, metodo=cfg.llm_metodo, estricto=cfg.llm_estricto,
            timeout_s=cfg.llm_timeout_s, reintentos=cfg.llm_reintentos, razonamiento=cfg.llm_razonamiento,
            max_tokens=cfg.llm_max_tokens,
        )
    # Sin respaldo: se mide la alternativa tal cual; un fallo cuenta como error.
    return ServicioPedidos(cfg, catalogo, extractor, respaldo=None)


def _costo(alternativa: str, res) -> float | None:
    if res.costo_usd is not None:
        return res.costo_usd
    if alternativa == "reglas":
        return 0.0
    modelo = alternativa.split(":")[1]
    if modelo in PRECIOS_LISTA and res.tokens_entrada is not None:
        entrada, salida = PRECIOS_LISTA[modelo]
        return (res.tokens_entrada * entrada + (res.tokens_salida or 0) * salida) / 1e6
    return None


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return float("nan")
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p
    i, f = int(k), k - int(k)
    return ordenados[i] + (ordenados[min(i + 1, len(ordenados) - 1)] - ordenados[i]) * f


class Corrida:
    """Ejecuta una alternativa sobre los casos y guarda la medición de cada uno."""

    def __init__(self, alternativa: str, servicio: ServicioPedidos):
        self.alternativa = alternativa
        self.servicio = servicio
        self.mediciones: dict[str, dict] = {}

    def predecir(self, caso_id: str, cliente_id: str, fecha_hora: str, mensajes: list[str]) -> dict:
        inicio = time.perf_counter()
        try:
            solicitud = SolicitudPedido(cliente_id=cliente_id, fecha_hora=fecha_hora, mensajes=mensajes)
            resultado = self.servicio.interpretar(solicitud)
            salida = resultado.respuesta.model_dump()
            self.mediciones[caso_id] = {
                "latencia_s": time.perf_counter() - inicio,
                "latencia_extraccion_s": resultado.extraccion.latencia_s,
                "tokens_entrada": resultado.extraccion.tokens_entrada,
                "tokens_salida": resultado.extraccion.tokens_salida,
                "costo_usd": _costo(self.alternativa, resultado.extraccion),
                "error": None,
            }
            return salida
        except Exception as error:  # noqa: BLE001 - el error se registra como fallo del caso
            self.mediciones[caso_id] = {
                "latencia_s": time.perf_counter() - inicio, "latencia_extraccion_s": None,
                "tokens_entrada": None, "tokens_salida": None,
                "costo_usd": None, "error": f"{type(error).__name__}: {str(error)[:300]}",
            }
            return {"error": self.mediciones[caso_id]["error"]}


def _registros(casos: list[dict]) -> list[dict]:
    return [
        {
            "inputs": {"caso_id": c["id"], **c["entrada"]},
            "expectations": {"esperado": c["esperado"], "tipo": c.get("tipo", ""), "origen": c["origen"]},
        }
        for c in casos
    ]


def ejecutar_local(corrida: Corrida, casos: list[dict], hilos: int) -> dict[str, dict]:
    def uno(caso):
        return caso["id"], corrida.predecir(caso["id"], **caso["entrada"])

    with ThreadPoolExecutor(max_workers=hilos) as pool:
        return dict(pool.map(uno, casos))


def registrar_dataset(casos: list[dict], nombre: str):
    """Registra los casos como dataset de evaluación de MLflow (visible en la pestaña Datasets)."""
    import mlflow
    from mlflow.genai.datasets import create_dataset, search_datasets

    experimento = mlflow.get_experiment_by_name(os.getenv("MLFLOW_EXPERIMENTO_EVAL", "pedidos-evaluacion"))
    existentes = search_datasets(experiment_ids=experimento.experiment_id, filter_string=f"name = '{nombre}'")
    if existentes:
        return existentes[0]
    dataset = create_dataset(name=nombre, experiment_id=experimento.experiment_id,
                             tags={"publicados": str(sum(c["origen"] == "publicado" for c in casos)),
                                   "propios": str(sum(c["origen"] == "propio" for c in casos))})
    dataset.merge_records(_registros(casos))
    return dataset


def ejecutar_mlflow(corrida: Corrida, casos: list[dict], hilos: int, params: dict, datos=None,
                    juez: str | None = None) -> tuple[dict[str, dict], str]:
    import mlflow

    os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = str(hilos)
    salidas: dict[str, dict] = {}

    def predecir(caso_id, cliente_id, fecha_hora, mensajes):
        salida = corrida.predecir(caso_id, cliente_id, fecha_hora, mensajes)
        salidas[caso_id] = salida
        return salida

    with mlflow.start_run(run_name=corrida.alternativa) as run:
        mlflow.log_params(params)
        scorers = scorers_mlflow() + ([juez_mensaje(juez)] if juez else [])
        mlflow.genai.evaluate(data=datos if datos is not None else _registros(casos), predict_fn=predecir,
                              scorers=scorers)
        return salidas, run.info.run_id


def resumir(alternativa: str, casos: list[dict], salidas: dict[str, dict],
            mediciones: dict[str, dict]) -> tuple[dict, list[dict]]:
    filas = []
    for c in casos:
        obtenido = salidas.get(c["id"])
        notas = comparar(obtenido, c["esperado"])
        m = mediciones.get(c["id"], {})
        filas.append({
            "id": c["id"], "origen": c["origen"], "tipo": c.get("tipo", ""), **notas,
            "latencia_s": round(m.get("latencia_s") or 0, 4),
            "latencia_extraccion_s": round(m.get("latencia_extraccion_s") or 0, 4),
            "costo_usd": m.get("costo_usd"), "tokens_entrada": m.get("tokens_entrada"),
            "tokens_salida": m.get("tokens_salida"), "error": m.get("error"),
            "diferencias": explicar(obtenido, c["esperado"]) if not notas["exacto"] else "",
        })
    latencias = [f["latencia_s"] for f in filas if not f["error"]]
    extraccion = [f["latencia_extraccion_s"] for f in filas if not f["error"]]
    costos = [f["costo_usd"] for f in filas if f["costo_usd"] is not None]
    resumen = {"alternativa": alternativa, "casos": len(filas)}
    for origen in ("publicado", "propio"):
        sub = [f for f in filas if f["origen"] == origen]
        resumen[f"exacto_{origen}"] = sum(f["exacto"] for f in sub) / len(sub) if sub else float("nan")
    for criterio in ["exacto", *CRITERIOS]:
        resumen[criterio] = sum(f[criterio] for f in filas) / len(filas) if filas else float("nan")
    resumen.update({
        "errores": sum(1 for f in filas if f["error"]),
        "latencia_media_s": statistics.mean(latencias) if latencias else float("nan"),
        "latencia_p50_s": percentil(latencias, 0.5),
        "latencia_p95_s": percentil(latencias, 0.95),
        "extraccion_p50_s": percentil(extraccion, 0.5),
        "extraccion_p95_s": percentil(extraccion, 0.95),
        "costo_total_usd": sum(costos) if costos else float("nan"),
        "costo_por_pedido_usd": (sum(costos) / len(costos)) if costos else float("nan"),
        "costo_por_1000_pedidos_usd": (1000 * sum(costos) / len(costos)) if costos else float("nan"),
        "tokens_entrada_medios": statistics.mean([f["tokens_entrada"] for f in filas if f["tokens_entrada"]] or [0]),
        "tokens_salida_medios": statistics.mean([f["tokens_salida"] for f in filas if f["tokens_salida"]] or [0]),
    })
    return resumen, filas


def escribir_evidencia(salida: Path, resumenes: list[dict], detalles: dict[str, list[dict]], meta: dict) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    campos = list(resumenes[0].keys())
    with open(salida / "comparacion.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(resumenes)
    for alternativa, filas in detalles.items():
        nombre = alternativa.replace(":", "_").replace("/", "-")
        with open(salida / f"detalle_{nombre}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)

    def pct(x):
        return "—" if x != x else f"{100 * x:.1f} %"

    def seg(x):
        return "—" if x != x else f"{x:.2f}"

    def usd(x):
        return "—" if x != x else f"{x:.4f}"

    lineas = [
        "# Comparación de alternativas",
        "",
        f"Generado por `python -m pedidos.evaluacion` el {meta['fecha']}. Casos: {meta['n_publicados']} publicados "
        f"(`mensajes_dev.jsonl`) y {meta['n_propios']} propios (`evaluacion/casos_propios.jsonl`). "
        f"Hilos: {meta['hilos']}. MLflow: {meta['mlflow']}.",
        "",
        "| Alternativa | Exacto (todos) | Exacto publicados | Exacto propios | Estado | Líneas | Pendientes | "
        "Total | Errores | Extracción p50 (s) | Extracción p95 (s) | Solicitud p95 (s) | USD por 1 000 pedidos |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in resumenes:
        lineas.append(
            f"| `{r['alternativa']}` | {pct(r['exacto'])} | {pct(r['exacto_publicado'])} | {pct(r['exacto_propio'])} | "
            f"{pct(r['estado'])} | {pct(r['lineas'])} | {pct(r['pendientes'])} | {pct(r['total'])} | {r['errores']} | "
            f"{seg(r['extraccion_p50_s'])} | {seg(r['extraccion_p95_s'])} | {seg(r['latencia_p95_s'])} | "
            f"{usd(r['costo_por_1000_pedidos_usd'])} |"
        )
    lineas += [
        "",
        "*Extracción*: tiempo del extractor (llamada al modelo o reglas). *Solicitud*: interpretar el pedido "
        "completo dentro de la evaluación, que incluye la escritura síncrona de las trazas de MLflow; la latencia "
        "de la API por HTTP se mide aparte con `scripts/prueba_operacion.py`.",
        "",
        "## Fallos por alternativa", "",
    ]
    for alternativa, filas in detalles.items():
        fallos = [f for f in filas if not f["exacto"]]
        lineas.append(f"### `{alternativa}` · {len(fallos)} casos con diferencias")
        lineas.append("")
        por_tipo: dict[str, int] = {}
        for f in fallos:
            por_tipo[f["tipo"]] = por_tipo.get(f["tipo"], 0) + 1
        if por_tipo:
            orden = sorted(por_tipo.items(), key=lambda x: -x[1])
            lineas.append("Por tipo: " + ", ".join(f"{t} {n}" for t, n in orden))
            lineas.append("")
        for f in fallos[:40]:
            lineas.append(f"- **{f['id']}** ({f['tipo']}): {f['error'] or f['diferencias']}")
        lineas.append("")
    (salida / "comparacion.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    (salida / "comparacion.json").write_text(json.dumps({"meta": meta, "resumen": resumenes}, indent=2,
                                                        ensure_ascii=False, default=str), encoding="utf-8")


def main() -> None:
    cfg = cargar()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--alternativas", nargs="+", default=ALTERNATIVAS_POR_DEFECTO)
    p.add_argument("--casos", nargs="+", type=Path, default=[
        cfg.publicados_dir / "ejemplos" / "mensajes_dev.jsonl", Path("evaluacion/casos_propios.jsonl"),
    ])
    p.add_argument("--limite", type=int, default=0, help="usar solo los primeros N casos")
    p.add_argument("--hilos", type=int, default=4)
    p.add_argument("--salida", type=Path, default=Path("evidencia"))
    p.add_argument("--sin-mlflow", action="store_true")
    p.add_argument("--juez", default=os.getenv("MODELO_JUEZ", ""),
                   help="modelo de OpenRouter que califica el mensaje al cliente (vacío = sin juez)")
    args = p.parse_args()

    catalogo = cargar_catalogo(cfg.datos_dir)
    casos = leer_casos(args.casos)
    if args.limite:
        casos = casos[: args.limite]
    if not casos:
        sys.exit("No hay casos de evaluación.")

    usar_mlflow = not args.sin_mlflow
    if usar_mlflow:
        from pedidos.observabilidad import MonitorMLflow

        monitor = MonitorMLflow(cfg.mlflow_uri, os.getenv("MLFLOW_EXPERIMENTO_EVAL", "pedidos-evaluacion"))
        monitor.iniciar()
        monitor.detener()
        if not monitor.disponible:
            print(f"AVISO: {monitor.ultimo_error}. Se evalúa sin MLflow.", file=sys.stderr)
            usar_mlflow = False

    datos = None
    if usar_mlflow and not args.limite:
        datos = registrar_dataset(casos, f"casos-pedidos-{len(casos)}")
        print(f"Dataset de evaluación en MLflow: {datos.name} ({len(casos)} casos)", file=sys.stderr)

    resumenes, detalles = [], {}
    for alternativa in args.alternativas:
        clave = os.getenv("OPENROUTER_API_KEY", "").strip()
        if alternativa != "reglas" and (not clave or clave.endswith("...")):
            print(f"Se omite {alternativa}: falta OPENROUTER_API_KEY", file=sys.stderr)
            continue
        print(f"== {alternativa}: {len(casos)} casos", file=sys.stderr)
        corrida = Corrida(alternativa, crear_servicio(alternativa, cfg, catalogo))
        params = {"alternativa": alternativa, "casos": len(casos), "hilos": args.hilos,
                  "hora_corte": cfg.hora_corte, "llm_metodo": cfg.llm_metodo}
        inicio = time.perf_counter()
        if usar_mlflow:
            salidas, run_id = ejecutar_mlflow(corrida, casos, args.hilos, params, datos, args.juez or None)
        else:
            salidas, run_id = ejecutar_local(corrida, casos, args.hilos), None
        resumen, filas = resumir(alternativa, casos, salidas, corrida.mediciones)
        resumen["duracion_s"] = round(time.perf_counter() - inicio, 1)
        resumen["run_id"] = run_id
        if usar_mlflow:
            import mlflow

            with mlflow.start_run(run_id=run_id):
                mlflow.log_metrics({k: v for k, v in resumen.items()
                                    if isinstance(v, (int, float)) and v == v and k != "casos"})
                nombre = alternativa.replace(":", "_").replace("/", "-")
                ruta = args.salida / f"detalle_{nombre}.csv"
                args.salida.mkdir(parents=True, exist_ok=True)
                with open(ruta, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
                    w.writeheader()
                    w.writerows(filas)
                mlflow.log_artifact(str(ruta))
        resumenes.append(resumen)
        detalles[alternativa] = filas
        print(f"   exacto {resumen['exacto']:.1%} · p95 {resumen['latencia_p95_s']:.2f} s · "
              f"USD/1000 {resumen['costo_por_1000_pedidos_usd']:.4f} · errores {resumen['errores']}", file=sys.stderr)

    if not resumenes:
        sys.exit("No se evaluó ninguna alternativa.")
    meta = {
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "n_publicados": sum(1 for c in casos if c["origen"] == "publicado"),
        "n_propios": sum(1 for c in casos if c["origen"] == "propio"),
        "hilos": args.hilos, "mlflow": cfg.mlflow_uri if usar_mlflow else "no usado",
    }
    escribir_evidencia(args.salida, resumenes, detalles, meta)
    print(f"Evidencia escrita en {args.salida}/comparacion.md", file=sys.stderr)


if __name__ == "__main__":
    main()
