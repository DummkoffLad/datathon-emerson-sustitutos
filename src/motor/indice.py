"""Chunks con contexto + búsqueda léxica BM25.

Cada sección de un datasheet se vuelve un chunk y se le antepone un encabezado
con producto, part number, categoría y estatus del catálogo (técnica de
"contextual retrieval"): así un fragmento como "TDP: 18W typical" sigue siendo
encontrable por "Intel E810" aunque el texto no lo repita.

Además se agrega una "ficha" sintética por producto, en español, generada de
los datos estructurados, para que consultas en español encuentren datasheets
escritos en inglés. En Databricks estos mismos chunks alimentan Vector Search
(modo híbrido); en local se usa BM25 puro, sin dependencias.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from . import taxonomia
from .compatibilidad import formatear

STOPWORDS = set("""
a al and are as at be by con de del el en es for from has in is it la las los
of on or para por que the to un una uno with y o se su sus this that
""".split())


def tokenizar(texto: str) -> list[str]:
    tokens = re.findall(r"[a-záéíóúñ0-9]+(?:[.\-+][a-z0-9]+)*", texto.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def expandir_consulta(consulta: str) -> str:
    extra = [en for es, en in taxonomia.EXPANSION_ES_EN.items() if es in consulta.lower()]
    return consulta + " " + " ".join(extra)


def ficha_producto(prod: dict) -> str:
    cat_es = taxonomia.CATEGORIAS_ES.get(prod["categoria"], prod["categoria"])
    partes = [
        f"Ficha de producto {prod['pn']}: {prod['descripcion']}.",
        f"Fabricante: {prod['fabricante']}. Categoría: {cat_es} ({prod['categoria']}).",
        f"Estatus comercial: {prod['status']}.",
    ]
    if prod["precio_usd"] is not None:
        partes.append(f"Precio: {prod['precio_usd']:,.2f} USD. Stock: {prod['stock']} unidades.")
    specs = []
    for attr in taxonomia.atributos(prod["categoria"]):
        spec = prod["specs"].get(attr.clave)
        if spec:
            specs.append(f"{attr.etiqueta}: {formatear(spec['valor'], attr.unidad)}")
    if specs:
        partes.append("Especificaciones: " + "; ".join(specs) + ".")
    return " ".join(partes)


def construir_chunks(productos: dict[str, dict]) -> list[dict]:
    chunks = []
    for pn, prod in productos.items():
        ds = prod.get("datasheet")
        base = {"pn": pn, "categoria": prod["categoria"], "status": prod["status"],
                "fabricante": prod["fabricante"]}
        chunks.append({**base, "chunk_id": f"{pn}::ficha", "archivo": "catálogo + specs extraídas",
                       "seccion": "Ficha de producto", "pagina": None, "texto": ficha_producto(prod),
                       "es_aviso": False})
        if not ds:
            continue
        for i, s in enumerate(ds["secciones"]):
            if not s["texto"]:
                continue
            encabezado = (f"[{prod['descripcion']} | PN {pn} | {prod['categoria']} | "
                          f"estatus catálogo: {prod['status']} | sección: {s['nombre']}]")
            chunks.append({**base, "chunk_id": f"{pn}::{i:02d}", "archivo": ds["archivo"],
                           "seccion": s["nombre"], "pagina": s["pagina"],
                           "texto": f"{encabezado}\n{s['texto']}", "es_aviso": s["es_aviso"]})
    return chunks


class IndiceBM25:
    def __init__(self, chunks: list[dict], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenizar(c["texto"])) for c in chunks]
        self.largos = [sum(d.values()) for d in self.docs]
        self.promedio = sum(self.largos) / max(len(self.largos), 1)
        df = Counter(t for d in self.docs for t in d)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def buscar(self, consulta: str, k: int = 10, filtro=None) -> list[dict]:
        terminos = tokenizar(expandir_consulta(consulta))
        resultados = []
        for i, doc in enumerate(self.docs):
            chunk = self.chunks[i]
            if filtro and not filtro(chunk):
                continue
            score = 0.0
            for t in terminos:
                tf = doc.get(t)
                if not tf:
                    continue
                norm = tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * self.largos[i] / self.promedio))
                score += self.idf.get(t, 0) * norm
            if score > 0:
                resultados.append({**chunk, "score": round(score, 3)})
        resultados.sort(key=lambda r: -r["score"])
        return resultados[:k]

    def productos(self, consulta: str, filtro=None, k: int = 10) -> dict[str, float]:
        """Score por producto = mejor chunk del producto."""
        mejores: dict[str, float] = {}
        for r in self.buscar(consulta, k=200, filtro=filtro):
            mejores[r["pn"]] = max(mejores.get(r["pn"], 0), r["score"])
        return dict(sorted(mejores.items(), key=lambda kv: -kv[1])[:k])
