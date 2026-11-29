"""Toma las capturas de MLflow para evidencia/capturas/ con Playwright y el Chrome instalado.

    pip install playwright httpx
    python scripts/capturas_mlflow.py                      # usa Google Chrome (channel="chrome")
    python scripts/capturas_mlflow.py --chrome /usr/bin/google-chrome

No descarga navegadores: usa el Chrome que ya está en la máquina. Busca solo los experimentos
pedidos-whatsapp y pedidos-evaluacion y la corrida de evaluación más reciente.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright


def experimento(base: str, nombre: str) -> str | None:
    r = httpx.get(f"{base}/api/2.0/mlflow/experiments/get-by-name", params={"experiment_name": nombre}, timeout=10)
    return r.json()["experiment"]["experiment_id"] if r.status_code == 200 else None


def corridas(base: str, exp: str) -> list[dict]:
    r = httpx.post(f"{base}/api/2.0/mlflow/runs/search", timeout=10,
                   json={"experiment_ids": [exp], "order_by": ["attributes.start_time DESC"], "max_results": 50})
    return r.json().get("runs", [])


def main() -> None:
    # La consola de Windows (o una tubería como `| tee`) usa cp1252; la salida lleva ↳, «», etc.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--mlflow", default="http://localhost:5000")
    p.add_argument("--salida", type=Path, default=Path("evidencia/capturas"))
    p.add_argument("--chrome", default=None, help="ruta del ejecutable de Chrome (por defecto, el instalado)")
    args = p.parse_args()
    base = args.mlflow.rstrip("/")
    args.salida.mkdir(parents=True, exist_ok=True)
    exp_api, exp_eval = experimento(base, "pedidos-whatsapp"), experimento(base, "pedidos-evaluacion")
    runs = corridas(base, exp_eval) if exp_eval else []

    with sync_playwright() as pw:
        opciones = {"args": ["--no-sandbox"]}
        opciones.update({"executable_path": args.chrome} if args.chrome else {"channel": "chrome"})
        navegador = pw.chromium.launch(**opciones)
        pagina = navegador.new_page(viewport={"width": 1680, "height": 1000})

        def cerrar_avisos():
            for texto in ("Got it", "Dismiss", "Skip"):
                try:
                    pagina.get_by_role("button", name=texto).first.click(timeout=1500)
                except Exception:  # noqa: BLE001 - el aviso puede no estar
                    pass
            pagina.keyboard.press("Escape")
            time.sleep(1)

        def foto(nombre: str, ruta: str, accion=None, espera: float = 7):
            pagina.goto(f"{base}/#{ruta}")
            time.sleep(espera)
            cerrar_avisos()
            if accion:
                try:
                    accion()
                    time.sleep(4)
                except Exception as error:  # noqa: BLE001
                    print(f"  aviso: no se pudo abrir el detalle de {nombre}: {error}")
            pagina.screenshot(path=str(args.salida / f"{nombre}.png"))
            print(f"  {args.salida / nombre}.png")

        if exp_api:
            foto("01_trazas_api", f"/experiments/{exp_api}/traces")
            foto("02_traza_detalle", f"/experiments/{exp_api}/traces",
                 accion=lambda: pagina.get_by_text('{"solicitud"').first.click())
        if exp_eval and runs:
            ultima = runs[0]["info"]["run_id"]
            foto("03_corridas_evaluacion", f"/experiments/{exp_eval}/evaluation-runs?selectedRunUuid={ultima}")
            foto("04_corrida_metricas", f"/experiments/{exp_eval}/runs/{ultima}")
            foto("05_corrida_calificaciones", f"/experiments/{exp_eval}/evaluation-runs?selectedRunUuid={ultima}",
                 accion=lambda: pagina.get_by_role("link", name=runs[0]["info"]["run_name"]).first.click())
            foto("06_dataset", f"/experiments/{exp_eval}/datasets")
            if len(runs) > 1:
                ids = ",".join(f'"{r["info"]["run_id"]}"' for r in runs)
                foto("07_comparacion", f"/compare-runs?runs=[{ids}]&experiments=[\"{exp_eval}\"]", espera=9)
        navegador.close()


if __name__ == "__main__":
    main()
