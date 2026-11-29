"""Normalización de texto para comparar nombres de productos."""

from __future__ import annotations

import re
import unicodedata

_NO_ALFANUM = re.compile(r"[^a-z0-9.\s]")
_ESPACIOS = re.compile(r"\s+")


def sin_acentos(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni signos; conserva dígitos y el punto decimal."""
    t = sin_acentos(texto.lower())
    t = _NO_ALFANUM.sub(" ", t)
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)  # el punto solo sobrevive entre dígitos (1.5)
    return _ESPACIOS.sub(" ", t).strip()


def tokens(texto: str) -> list[str]:
    return normalizar(texto).split()


def distancia(a: str, b: str, maximo: int = 2) -> int:
    """Distancia de edición con transposiciones (birsa ~ brisa = 1). Devuelve maximo + 1 si la supera."""
    if abs(len(a) - len(b)) > maximo:
        return maximo + 1
    filas = [list(range(len(b) + 1))]
    for i in range(1, len(a) + 1):
        fila = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            costo = 0 if a[i - 1] == b[j - 1] else 1
            fila[j] = min(filas[i - 1][j] + 1, fila[j - 1] + 1, filas[i - 1][j - 1] + costo)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                fila[j] = min(fila[j], filas[i - 2][j - 2] + 1)
        if min(fila) > maximo:
            return maximo + 1
        filas.append(fila)
    return min(filas[-1][-1], maximo + 1)
