"""Prueba de operación contra el producto levantado; escribe evidencia/pruebas_operacion.md.

Reproduce lo que hará el equipo docente:
  1. /health con todo arriba.
  2. Envía los casos (publicados y propios) y mide la latencia por HTTP y qué tan correctas son las respuestas.
  3. Envía solicitudes inválidas (422) y un cliente inexistente (404).
  4. Detiene MLflow, comprueba que la API sigue respondiendo y que /health dice "degradado"; lo reinicia y
     comprueba que vuelve a "ok" y que las trazas siguen llegando.

    pip install httpx
    python scripts/prueba_operacion.py                       # con docker compose (detiene y reinicia mlflow)
    python scripts/prueba_operacion.py --sin-caida           # sin tocar MLflow
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

import httpx

INVALIDAS = [
    ("falta cliente_id", {"fecha_hora": "2026-11-23T15:20", "mensajes": ["hola"]}, 422),
    ("falta mensajes", {"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20"}, 422),
    ("mensajes vacía", {"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20", "mensajes": []}, 422),
    ("mensajes solo con espacios", {"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20", "mensajes": [" "]}, 422),
    ("fecha mal formada", {"cliente_id": "C001", "fecha_hora": "23/11/2026 15:20", "mensajes": ["hola"]}, 422),
    ("fecha sin hora", {"cliente_id": "C001", "fecha_hora": "2026-11-23", "mensajes": ["hola"]}, 422),
    ("fecha imposible", {"cliente_id": "C001", "fecha_hora": "2026-02-30T10:00", "mensajes": ["hola"]}, 422),
    ("mensajes no es lista", {"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20", "mensajes": "hola"}, 422),
    ("cliente inexistente", {"cliente_id": "C999", "fecha_hora": "2026-11-23T15:20", "mensajes": ["hola"]}, 404),
]
PEDIDO = {"cliente_id": "C001", "fecha_hora": "2026-11-23T15:20",
          "mensajes": ["Buenas, mándeme 2 fardos de kola 600, una caja de aceite", "y 48 latas de energía max"]}


def percentil(valores, p):
    v = sorted(valores)
    k = (len(v) - 1) * p
    i = int(k)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (k - i)


def correcto(o: dict, e: dict) -> bool:
    def lineas(x):
        return sorted((y["sku"], y["cantidad"]) for y in x["lineas"])

    return (o["estado"] == e["estado"] and lineas(o) == lineas(e) and abs(o["total"] - e["total"]) < 0.005
            and o["fecha_entrega"] == e["fecha_entrega"]
            and sorted(o["motivos_revision"]) == sorted(e["motivos_revision"]))


def contar_trazas(mlflow_url: str) -> int | None:
    """Trazas del experimento de la API (paginando la búsqueda REST de MLflow 3)."""
    try:
        exp = httpx.get(f"{mlflow_url}/api/2.0/mlflow/experiments/get-by-name", timeout=10,
                        params={"experiment_name": "pedidos-whatsapp"}).json()["experiment"]["experiment_id"]
        total, token = 0, None
        while True:
            cuerpo = {"locations": [{"type": "MLFLOW_EXPERIMENT", "mlflow_experiment": {"experiment_id": exp}}],
                      "max_results": 500}
            if token:
                cuerpo["page_token"] = token
            r = httpx.post(f"{mlflow_url}/api/3.0/mlflow/traces/search", json=cuerpo, timeout=30).json()
            total += len(r.get("traces", []))
            token = r.get("next_page_token")
            if not token:
                return total
    except (httpx.HTTPError, KeyError):
        return None


def esperar(condicion, segundos: float) -> float | None:
    inicio = time.monotonic()
    while time.monotonic() - inicio < segundos:
        try:
            if condicion():
                return time.monotonic() - inicio
        except httpx.HTTPError:
            pass
        time.sleep(1)
    return None


def main() -> None:
    # La consola de Windows (o una tubería como `| tee`) usa cp1252; la salida lleva ↳, «», etc.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--mlflow", default="http://localhost:5000")
    p.add_argument("--casos", type=Path, nargs="+", default=[Path("publicados/ejemplos/mensajes_dev.jsonl"),
                                                              Path("evaluacion/casos_propios.jsonl")])
    p.add_argument("--detener", default="docker compose stop mlflow")
    p.add_argument("--iniciar", default="docker compose start mlflow")
    p.add_argument("--sin-caida", action="store_true")
    p.add_argument("--salida", type=Path, default=Path("evidencia/pruebas_operacion.md"))
    args = p.parse_args()

    api = httpx.Client(base_url=args.api, timeout=90)
    salud = api.get("/health").json()
    md = ["# Prueba de operación", "",
          f"Fecha: {time.strftime('%Y-%m-%d %H:%M')} · API `{args.api}` · extractor `{salud.get('extractor')}` · "
          f"`scripts/prueba_operacion.py`", "",
          "## 1. Estado inicial", "", "```json", json.dumps(salud, ensure_ascii=False, indent=2), "```", ""]

    # 2. Casos
    md += ["## 2. Casos por HTTP", "",
           "| Conjunto | Casos | HTTP 200 | Correctos* | Latencia media | p50 | p95 | máx |",
           "|---|---|---|---|---|---|---|---|"]
    todas = []
    for ruta in args.casos:
        if not ruta.exists():
            continue
        casos = [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines() if x.strip()]
        lat, ok200, buenos, fallos = [], 0, 0, []
        for c in casos:
            t = time.perf_counter()
            r = api.post("/v1/pedidos/interpretar", json=c["entrada"])
            lat.append(time.perf_counter() - t)
            if r.status_code == 200:
                ok200 += 1
                if correcto(r.json(), c["esperado"]):
                    buenos += 1
                else:
                    fallos.append(c["id"])
        todas += lat
        md.append(f"| `{ruta.name}` | {len(casos)} | {ok200} | {buenos} | {statistics.mean(lat):.2f} s | "
                  f"{percentil(lat, .5):.2f} s | {percentil(lat, .95):.2f} s | {max(lat):.2f} s |")
        if fallos:
            md.append(f"| ↳ con diferencias | {', '.join(fallos)} | | | | | | |")
    md += ["", "\\* Estado, líneas, total, fecha de entrega y motivos de revisión iguales a la respuesta esperada. "
           "El detalle por criterio está en `comparacion.md`.", ""]

    # 3. Inválidas
    md += ["## 3. Solicitudes inválidas", "", "| Caso | Esperado | Obtenido | Motivo devuelto |", "|---|---|---|---|"]
    for nombre, cuerpo, esperado in INVALIDAS:
        r = api.post("/v1/pedidos/interpretar", json=cuerpo)
        md.append(f"| {nombre} | {esperado} | {r.status_code} {'✓' if r.status_code == esperado else '✗'} | "
                  f"{r.json().get('detail', '')} |")
    r = api.post("/v1/pedidos/interpretar", content="{no es json", headers={"content-type": "application/json"})
    md.append(f"| JSON mal formado | 422 | {r.status_code} {'✓' if r.status_code == 422 else '✗'} | "
              f"{r.json().get('detail', '')} |")
    md.append("")

    # 4. Caída de MLflow
    if not args.sin_caida:
        md += ["## 4. Caída y regreso de MLflow", ""]
        time.sleep(10)  # deja que la cola de exportación entregue las trazas anteriores
        antes = contar_trazas(args.mlflow)
        subprocess.run(args.detener, shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t_degradado = esperar(lambda: api.get("/health").json()["dependencias"]["mlflow"] is False, 60)
        salud_caido = api.get("/health").json()
        lat = []
        for _ in range(5):
            t = time.perf_counter()
            r = api.post("/v1/pedidos/interpretar", json=PEDIDO)
            lat.append(time.perf_counter() - t)
            assert r.status_code == 200, r.text
        md += [f"- `{args.detener}`: /health pasó a `degradado` en {t_degradado:.0f} s." if t_degradado is not None
               else "- ERROR: /health no pasó a degradado en 60 s.",
               f"- Motivo informado: «{salud_caido.get('motivo')}»",
               f"- 5 pedidos con MLflow detenido: todos 200, latencia media {statistics.mean(lat):.2f} s.", ""]
        subprocess.run(args.iniciar, shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t_ok = esperar(lambda: api.get("/health").json()["dependencias"]["mlflow"], 180)
        api.post("/v1/pedidos/interpretar", json=PEDIDO)
        time.sleep(3)
        esperadas = (antes or 0) + len(lat) + 1
        t_trazas = esperar(lambda: (contar_trazas(args.mlflow) or 0) >= esperadas, 420)
        despues = contar_trazas(args.mlflow)
        md += [f"- `{args.iniciar}`: /health volvió a ver MLflow en {t_ok:.0f} s." if t_ok is not None
               else "- ERROR: MLflow no volvió en 180 s.",
               f"- Trazas en MLflow: {antes} antes de la caída y {despues} después del regreso "
               f"({len(lat)} solicitudes atendidas durante la caída y 1 después). "
               + (f"Las trazas de la caída llegaron {t_trazas:.0f} s después del regreso (quedaron en cola)."
                  if t_trazas is not None else "ERROR: faltan trazas de la caída."), ""]
    md += [f"Latencia de todas las solicitudes de la sección 2: p50 {percentil(todas, .5):.2f} s, "
           f"p95 {percentil(todas, .95):.2f} s.", ""]
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
