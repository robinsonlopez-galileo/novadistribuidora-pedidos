"""Pruebas con los datos publicados (se omiten si publicados/ no está, como en la CI).

Comprueban que el motor de negocio reproduce las 84 respuestas esperadas de mensajes_dev.jsonl
cuando recibe la interpretación correcta, y que casos_propios.jsonl está al día con el motor.
"""

import json
from datetime import datetime
from pathlib import Path

import pytest
from ayudas import interp, item

from pedidos.datos import cargar_catalogo
from pedidos.evaluacion.calificadores import comparar
from pedidos.negocio.motor import armar_pedido

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "publicados" / "datos"
DEV = RAIZ / "publicados" / "ejemplos" / "mensajes_dev.jsonl"

pytestmark = pytest.mark.skipif(not DEV.exists(), reason="faltan los archivos publicados en publicados/")


def _casos(ruta):
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip()]


def _interpretacion_oraculo(esperado):
    """La interpretación correcta, reconstruida desde la respuesta esperada."""
    items = []
    sustituido = {}
    for s in esperado["sustituciones"]:
        sustituido[s["sku_entregado"]] = sustituido.get(s["sku_entregado"], 0) + s["cantidad"]
        items.append(item("x", [s["sku_solicitado"]], s["cantidad"]))
    for linea in esperado["lineas"]:
        resto = linea["cantidad"] - sustituido.get(linea["sku"], 0)
        if resto > 0:
            items.append(item("x", [linea["sku"]], resto))
    for p in esperado["pendientes"]:
        items.append(item(p["texto"], p["opciones"], 1))
    return interp(*items, contiene_pedido=esperado["estado"] != "fuera_de_alcance")


def test_motor_reproduce_las_84_respuestas_publicadas():
    catalogo = cargar_catalogo(DATOS)
    fallos = []
    for caso in _casos(DEV):
        e, entrada = caso["esperado"], caso["entrada"]
        r, _ = armar_pedido(_interpretacion_oraculo(e), catalogo.clientes[entrada["cliente_id"]],
                            datetime.fromisoformat(entrada["fecha_hora"]), catalogo)
        if not comparar(r.model_dump(), e)["exacto"]:
            fallos.append(caso["id"])
    assert len(_casos(DEV)) == 84
    assert fallos == []


def test_casos_propios_al_dia_con_el_motor(tmp_path):
    import subprocess
    import sys

    salida = tmp_path / "casos.jsonl"
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "generar_casos_propios.py"), "--publicados",
                    str(RAIZ / "publicados"), "--salida", str(salida)], check=True, cwd=RAIZ,
                   env={"PYTHONPATH": str(RAIZ / "src"), "PATH": ""})
    assert salida.read_text(encoding="utf-8") == (RAIZ / "evaluacion" / "casos_propios.jsonl").read_text(
        encoding="utf-8")
