"""Extractor determinista (sin LLM): reglas de texto y coincidencia aproximada con el catálogo.

Sirve como alternativa de comparación (calidad, latencia y costo frente al LLM) y como respaldo
cuando OpenRouter no responde. No pretende entender cualquier mensaje: cubre los patrones del
catálogo de problemas y, ante la duda, deja la mención como ambigua o inexistente.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field

from pedidos.datos import Catalogo
from pedidos.esquemas import Interpretacion, ItemExtraido
from pedidos.extraccion import ResultadoExtraccion
from pedidos.texto import distancia, sin_acentos

NUMEROS = {
    "un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13,
    "catorce": 14, "quince": 15, "dieciseis": 16, "veinte": 20, "veinticuatro": 24,
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "media": 0.5, "medio": 0.5,
}
UNIDADES_VENTA = {
    "fardo", "fardos", "fardito", "farditos", "caja", "cajas", "cajita", "cajitas", "display",
    "displays", "quintal", "quintales", "paca", "pacas", "bulto", "bultos",
}
UNIDADES_SUELTAS = {
    "botella", "botellas", "lata", "latas", "bolsa", "bolsas", "bolsita", "bolsitas", "unidad",
    "unidades", "paquete", "paquetes", "paquetito", "paquetitos", "frasco", "frascos", "sobres",
}
DOCENAS = {"docena", "docenas"}
MEDIDAS = {"ml", "g", "gr", "grs", "l", "lt", "lts", "litro", "litros", "lb", "lbs", "kg", "oz", "rollos", "rollo"}
GENERICOS = {
    "coca": "kola", "cocas": "kola", "gaseosa": "kola", "gaseosas": "kola", "refresco": "kola",
    "refrescos": "kola", "juguito": "jugo", "juguitos": "jugo", "jugos": "jugo", "manias": "mani",
    "mania": "mani",
}
VACIAS = {"de", "la", "el", "los", "las", "del", "y", "con", "en", "a", "al", "para", "su", "mi", "me",
          "le", "lo", "que", "por", "on", "roll", "x"}

HABITUAL = re.compile(
    r"\b(lo|mi pedido|el pedido) de (siempre|cada semana)\b|\blo mismo\b|\bpedido de siempre\b"
    r"|\b(del|el) ultimo pedido\b|\bla (vez|ocasion) pasada\b|\bla otra vez\b|\blo de la semana pasada\b"
)
QUITAR = re.compile(r"\b(?:sin|quiteme|quitele|quite|quitar|elimine|no me mande|ya no mande|ya no quiero)\b\s+(.*)")
CORRECCION = re.compile(r"\b(corrijo|correccion|mejor|que sean|son|perdon)\b")
NUM_TRAS_CLAVE = re.compile(r"\b(?:sean|son|mejor)\s+(\d+(?:\.\d+)?|[a-z]+)")
RELLENO = re.compile(
    r"\b(buenos dias|buen dia|buenas tardes|buenas noches|buenas|hola|que tal|don|dona|seno|sena|senora|"
    r"disculpe la hora|disculpe|por favor|porfavor|porfa|muchas gracias|gracias|saludos|dios lo bendiga|"
    r"que este bien|eso seria todo|eso es todo|seria todo|nada mas por hoy|nada mas|le hago mi pedido|"
    r"le paso el pedido|para el pedido|para esta semana|pedido|me hace favor de|me hace el favor de|"
    r"hagame el favor de|me puede mandar|mandeme|mandarme|mandar|me manda|manda|me apunta|apunteme|"
    r"apunte|me trae|traigame|trae|quiero|quisiera|queria|necesito|le encargo|encargo|fijese que|fijese|"
    r"este|eh|aja|mire|ah|tambien|pero|audio transcrito|ok|bueno|listo|ahi|no|corrijo|de una vez)\b"
)
_SEPARA_CANTIDAD = re.compile(
    r"\s(?=(?:\d+|un|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|doce|quince|veinte)\s+"
    r"(?:fardos?|farditos?|cajas?|cajitas?|displays?|quintal(?:es)?)\b)"
)


@dataclass
class _Indice:
    tokens: dict[str, set[str]]  # sku -> tokens de nombre, marca y alias
    medidas: dict[str, set[str]]  # sku -> números de la presentación
    peso: dict[str, float]  # token -> idf
    vocabulario: set[str] = field(default_factory=set)


def _norm(texto: str) -> str:
    t = sin_acentos(texto.lower())
    t = re.sub(r"[^a-z0-9.,:;?!\n\s-]", " ", t)
    t = t.replace("-", " ")
    return t


def _palabras(texto: str) -> list[str]:
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", texto)
    return [w for w in re.split(r"[\s,;:]+", t) if w]


def _es_numero(w: str) -> bool:
    return bool(re.fullmatch(r"\d+(\.\d+)?", w))


def construir_indice(catalogo: Catalogo) -> _Indice:
    tokens: dict[str, set[str]] = {}
    medidas: dict[str, set[str]] = {}
    for p in catalogo.productos.values():
        textos = [p.nombre, p.marca, p.presentacion] + catalogo.alias.get(p.sku, [])
        ts: set[str] = set()
        ms: set[str] = set()
        for texto in textos:
            for w in _palabras(_norm(texto)):
                if _es_numero(w):
                    ms.add(w)
                elif w not in VACIAS and w not in MEDIDAS and len(w) > 1:
                    ts.add(w)
        if p.unidad_venta == "quintal":
            ts.add("quintal")
        tokens[p.sku] = ts
        medidas[p.sku] = ms
    total = len(tokens)
    frecuencia: dict[str, int] = {}
    for ts in tokens.values():
        for w in ts:
            frecuencia[w] = frecuencia.get(w, 0) + 1
    peso = {w: 1 + math.log(total / f) for w, f in frecuencia.items()}
    return _Indice(tokens=tokens, medidas=medidas, peso=peso, vocabulario=set(peso))


class ExtractorReglas:
    nombre = "reglas"

    def __init__(self, catalogo: Catalogo):
        self._indice = construir_indice(catalogo)

    # -- coincidencia con el catálogo -------------------------------------------------

    def _coincidencias(self, palabra: str) -> list[tuple[str, int]]:
        palabra = GENERICOS.get(palabra, palabra)
        if palabra in self._indice.vocabulario:
            return [(palabra, 0)]
        if len(palabra) < 4 or not palabra.isalpha():
            return []
        limite = 1 if len(palabra) <= 5 else 2
        encontradas = []
        for v in self._indice.vocabulario:
            if v[0] != palabra[0] or len(v) < 4:
                continue
            d = distancia(palabra, v, limite)
            if d <= limite:
                encontradas.append((v, d))
        if not encontradas:
            return []
        mejor = min(d for _, d in encontradas)
        return [(v, d) for v, d in encontradas if d == mejor]

    def buscar(self, frase: str) -> tuple[list[str], bool]:
        """Devuelve (skus candidatos, hubo alguna palabra del catálogo)."""
        palabras = _palabras(frase)
        puntaje: dict[str, float] = {}
        usadas: dict[str, set[str]] = {}
        alguna = False
        for w in palabras:
            if _es_numero(w) or w in VACIAS or w in MEDIDAS:
                continue
            for v, d in self._coincidencias(w):
                alguna = True
                for sku, ts in self._indice.tokens.items():
                    if v in ts and v not in usadas.setdefault(sku, set()):
                        usadas[sku].add(v)
                        puntaje[sku] = puntaje.get(sku, 0) + self._indice.peso[v] * (1 - 0.15 * d)
        if not puntaje:
            return [], alguna
        mejor = max(puntaje.values())
        candidatos = [s for s, p in puntaje.items() if p >= mejor - 1e-9]
        numeros = {w for w in palabras if _es_numero(w)}
        if len(candidatos) > 1 and numeros:
            filtrados = [s for s in candidatos if self._indice.medidas[s] & numeros]
            if filtrados:
                candidatos = filtrados
        return sorted(candidatos), True

    # -- lectura de los mensajes ------------------------------------------------------

    @staticmethod
    def _segmentos(mensaje: str) -> list[tuple[str, bool]]:
        t = _norm(mensaje)
        t = t.replace("(audio transcrito)", " ").replace("audio transcrito", " ")
        t = re.sub(r"\blitros? y medio\b", "1.5 l", t)
        t = re.sub(r"\bmedia docena\b", "0.5 docena", t)
        t = re.sub(r"(\d)\s*(ml|g|l|lb)\b", r"\1 \2", t)
        piezas = re.split(r"\n|[;,!]|\.(?!\d)|(?<=\?)", t)
        segmentos: list[tuple[str, bool]] = []
        for pieza in piezas:
            pregunta = "?" in pieza
            pieza = pieza.replace("?", " ").replace("¿", " ")
            pieza = _SEPARA_CANTIDAD.sub(" | ", pieza)
            for parte in re.split(r"\|| y | tambien | aja | mire | ademas ", f" {pieza} "):
                if parte.strip():
                    segmentos.append((parte.strip(), pregunta))
        return segmentos

    def _cantidad(self, palabras: list[str], correccion: bool, texto: str):
        """(indice de la cantidad, valor, unidad)."""
        primero_producto = next(
            (i for i, w in enumerate(palabras) if not _es_numero(w) and w not in NUMEROS
             and w not in VACIAS and self._coincidencias(w)),
            len(palabras),
        )

        def valor(w: str):
            return float(w) if _es_numero(w) else NUMEROS.get(w)

        def es_medida(i: int) -> bool:
            return i + 1 < len(palabras) and palabras[i + 1] in MEDIDAS

        indice = None
        if correccion:
            m = NUM_TRAS_CLAVE.search(texto)
            if m and valor(m.group(1)) is not None:
                objetivo = m.group(1)
                indice = next((i for i, w in enumerate(palabras) if w == objetivo and not es_medida(i)), None)
        if indice is None and ":" in texto:
            despues = _palabras(texto.split(":", 1)[1])
            if despues and valor(despues[0]) is not None:
                objetivo = despues[0]
                ocurrencias = [i for i, w in enumerate(palabras) if w == objetivo]
                indice = ocurrencias[-1] if ocurrencias else None
        if indice is None:
            for i, w in enumerate(palabras):
                if w == "x" and i + 1 < len(palabras) and valor(palabras[i + 1]) is not None:
                    indice = i + 1
        if indice is None:
            for i, w in enumerate(palabras[:primero_producto]):
                if valor(w) is not None and not es_medida(i) and w not in {"media", "medio"}:
                    indice = i
                    break
        if indice is None:
            return None, None, "no_indicada"
        cantidad = valor(palabras[indice])
        siguiente = palabras[indice + 1] if indice + 1 < len(palabras) else ""
        if siguiente in DOCENAS:
            unidad = "docenas"
        elif siguiente in UNIDADES_SUELTAS:
            unidad = "unidades_sueltas"
        else:
            unidad = "unidad_venta"
        return indice, cantidad, unidad

    def _item(self, segmento: str, pregunta: bool, ultimo: ItemExtraido | None) -> list[ItemExtraido]:
        items: list[ItemExtraido] = []
        texto = segmento
        if HABITUAL.search(texto):
            items.append(ItemExtraido(texto="lo de siempre", tipo="pedido_habitual", skus=[], cantidad=None,
                                      unidad="no_indicada", accion="agregar"))
            texto = HABITUAL.sub(" ", texto)
            texto = re.sub(r"\b(que|de|del)\s*$", " ", texto.strip())
        quitar = QUITAR.search(texto)
        correccion = bool(CORRECCION.search(texto))
        if quitar:
            frase = RELLENO.sub(" ", quitar.group(1))
            skus, _ = self.buscar(frase)
            if skus:
                items.append(ItemExtraido(texto=frase.strip(), tipo="producto", skus=skus, cantidad=None,
                                          unidad="no_indicada", accion="quitar"))
            return items
        limpio = RELLENO.sub(" ", texto)
        palabras = _palabras(limpio)
        if not palabras or pregunta:
            return items
        indice, cantidad, unidad = self._cantidad(palabras, correccion, limpio)
        resto = [
            w for i, w in enumerate(palabras)
            if i != indice and not (indice is not None and i == indice + 1
                                    and w in UNIDADES_VENTA | UNIDADES_SUELTAS | DOCENAS)
            and w not in {"x", "sean", "son", "mejor", "corrijo", "perdon", "que"}
        ]
        while resto and resto[0] in VACIAS:
            resto.pop(0)
        frase = " ".join(resto).strip()
        skus, hay_catalogo = self.buscar(frase) if frase else ([], False)
        accion = "corregir" if correccion else "agregar"
        if not skus:
            if correccion and cantidad is not None and ultimo is not None and ultimo.tipo == "producto":
                items.append(ultimo.model_copy(update={"cantidad": cantidad, "unidad": unidad, "accion": "corregir"}))
            elif cantidad is not None and frase and not hay_catalogo and not correccion:
                items.append(ItemExtraido(texto=frase, tipo="producto", skus=[], cantidad=cantidad,
                                          unidad=unidad, accion="agregar"))
            return items
        items.append(ItemExtraido(texto=frase, tipo="producto", skus=skus, cantidad=cantidad,
                                  unidad=unidad, accion=accion))
        return items

    def interpretar(self, mensajes: list[str]) -> ResultadoExtraccion:
        inicio = time.perf_counter()
        items: list[ItemExtraido] = []
        for mensaje in mensajes:
            correccion_pendiente = False
            for segmento, pregunta in self._segmentos(mensaje):
                ultimo = next((i for i in reversed(items) if i.tipo == "producto" and i.accion != "quitar"), None)
                nuevos = self._item(segmento, pregunta, ultimo)
                if correccion_pendiente:
                    nuevos = [i.model_copy(update={"accion": "corregir"}) if i.accion == "agregar"
                              and i.tipo == "producto" else i for i in nuevos]
                # "no, mejor..." o "corrijo:" sin producto ni cantidad: aplica al segmento siguiente
                correccion_pendiente = (not nuevos and bool(CORRECCION.search(segmento))
                                        and not re.search(r"\d", segmento))
                items.extend(nuevos)
        interpretacion = Interpretacion(contiene_pedido=bool(items), items=items)
        return ResultadoExtraccion(
            interpretacion=interpretacion, extractor=self.nombre,
            latencia_s=time.perf_counter() - inicio, tokens_entrada=0, tokens_salida=0, costo_usd=0.0,
        )
