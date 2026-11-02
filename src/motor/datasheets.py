"""Parser de datasheets: título, estatus del fabricante, metadatos, secciones y
el bloque "Key Specifications Summary".

Hay dos formatos en los datos: el "clásico" (Product Status + secciones) y el
"nuevo" (Manufacturer / Part Number / Category + secciones + resumen). El parser
no depende de ninguno: detecta encabezados por forma, no por nombre.
"""

from __future__ import annotations

import re

CONECTORES = {"and", "of", "to", "for", "the", "with", "y", "de", "a"}
SECCIONES_AVISO = re.compile(r"migration|discontinu|replacement", re.I)

_STATUS_PATRONES = [
    (re.compile(r"Product Status:\s*(ACTIVE|DISCONTINUED|EOL|NRND)", re.I), None),
    (re.compile(r"NOT RECOMMENDED FOR NEW DESIGNS|Not Recommended for New Designs", re.I), "NRND"),
    (re.compile(r"END OF LIFE", re.I), "EOL"),
    (re.compile(r"\bDISCONTINUED\b"), "DISCONTINUED"),
    (re.compile(r"Status:\s*ACTIVE", re.I), "ACTIVE"),
]


def _es_encabezado(linea: str) -> bool:
    if not linea or len(linea) > 60 or ":" in linea or linea.endswith("."):
        return False
    palabras = linea.split()
    if len(palabras) > 7 or not palabras[0][0].isupper():
        return False
    return all(
        p[0].isupper() or p[0].isdigit() or p[0] == "(" or p.lower() in CONECTORES
        for p in palabras
    )


def _status_documento(texto: str) -> str | None:
    for patron, valor in _STATUS_PATRONES:
        m = patron.search(texto)
        if m:
            return valor or m.group(1).upper()
    return None


def parsear_resumen(texto: str) -> dict[str, str]:
    """'speed: 200GbE. pcie: gen4x16.' -> {'speed': '200GbE', 'pcie': 'gen4x16'}"""
    plano = re.sub(r"\s+", " ", texto).strip()
    resumen = {}
    for parte in re.split(r"\.\s+(?=[a-z_0-9]+:)", plano):
        if ":" not in parte:
            continue
        clave, valor = parte.split(":", 1)
        resumen[clave.strip().lower()] = valor.strip().rstrip(".").strip()
    return resumen


def parsear_datasheet(archivo: str, paginas: list[str]) -> dict:
    lineas = [(n + 1, l.strip()) for n, p in enumerate(paginas) for l in p.splitlines()]
    lineas = [(n, l) for n, l in lineas if l]
    titulo = re.sub(r"\s*-\s*DATASHEET\s*$", "", lineas[0][1]) if lineas else archivo

    metadatos: dict[str, str] = {}
    secciones: list[dict] = []
    actual = {"nombre": "Encabezado", "pagina": lineas[0][0] if lineas else 1, "lineas": []}
    for pagina, linea in lineas[1:]:
        m = re.match(r"^(Manufacturer|Part Number|Category|Document Revision|Language):\s*(.+)$", linea)
        if m and actual["nombre"] == "Encabezado":
            metadatos[m.group(1)] = m.group(2).strip()
            continue
        if _es_encabezado(linea):
            secciones.append(actual)
            actual = {"nombre": linea, "pagina": pagina, "lineas": []}
            continue
        actual["lineas"].append(linea)
    secciones.append(actual)

    for s in secciones:
        s["texto"] = re.sub(r"\s+", " ", " ".join(s.pop("lineas"))).strip()
        s["es_aviso"] = bool(SECCIONES_AVISO.search(s["nombre"]))
    secciones = [s for s in secciones if s["texto"] or s["nombre"] != "Encabezado"]

    texto = "\n".join(paginas)
    resumen = {}
    for s in secciones:
        if s["nombre"].lower().startswith("key specifications"):
            resumen = parsear_resumen(s["texto"])

    categoria_doc, subcategoria = None, None
    if "Category" in metadatos:
        partes = [p.strip() for p in metadatos["Category"].split(" / ", 1)]
        categoria_doc = partes[0]
        subcategoria = partes[1] if len(partes) > 1 else None

    pn_doc = metadatos.get("Part Number")
    if not pn_doc:
        m = re.search(r"Part Number:\s*([A-Za-z0-9][\w\-+]*)", texto)
        pn_doc = m.group(1).rstrip(".") if m else None

    precio_doc = re.search(r"Price:\s*\$([\d,]+(?:\.\d+)?)", texto)
    stock_doc = re.search(r"In stock:\s*([\d,]+)\s*units", texto, re.I)

    return {
        "archivo": archivo,
        "titulo": titulo,
        "status_doc": _status_documento(texto),
        "fabricante_doc": metadatos.get("Manufacturer"),
        "pn_doc": pn_doc,
        "categoria_doc": categoria_doc,
        "subcategoria": subcategoria,
        "revision": metadatos.get("Document Revision"),
        "secciones": secciones,
        "resumen": resumen,
        "precio_doc": float(precio_doc.group(1).replace(",", "")) if precio_doc else None,
        "stock_doc": int(stock_doc.group(1).replace(",", "")) if stock_doc else None,
        "paginas": len(paginas),
    }


def texto_propio(ds: dict) -> str:
    """Texto que describe al producto mismo (sin avisos que hablan de otros)."""
    return "\n".join(
        f"{s['nombre']}: {s['texto']}" for s in ds["secciones"] if not s["es_aviso"]
    )


def oraciones(texto: str) -> list[str]:
    return [o.strip() for o in re.split(r"(?<=[.!?])\s+(?=[A-Z])", texto) if o.strip()]
