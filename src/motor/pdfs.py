"""Lectura de PDFs a texto, página por página.

En local usamos pypdf. En Databricks el texto viene de ai_parse_document y entra
directo a `catalogo.parsear_catalogo` / `datasheets.parsear_datasheet` con la
misma forma: una lista de páginas (str).
"""

from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader

NOMBRE_CATALOGO = "Catalogo_Comercial_Precios_Inventario_2026.pdf"


def leer_paginas(ruta: str | Path, layout: bool = False) -> list[str]:
    """Devuelve el texto de cada página. `layout=True` conserva columnas (tablas)."""
    lector = PdfReader(str(ruta))
    modo = "layout" if layout else "plain"
    return [pagina.extract_text(extraction_mode=modo) or "" for pagina in lector.pages]


def limpiar(texto: str) -> str:
    """Colapsa espacios dobles del texto justificado, conserva saltos de línea."""
    lineas = [re.sub(r"[ \t]+", " ", linea).strip() for linea in texto.splitlines()]
    return "\n".join(lineas)


def leer_carpeta(carpeta: str | Path) -> dict:
    """Lee todos los PDFs de la carpeta.

    Devuelve {"catalogo": [páginas en layout], "datasheets": {archivo: [páginas]}}.
    """
    carpeta = Path(carpeta)
    resultado = {"catalogo": None, "datasheets": {}}
    for ruta in sorted(carpeta.glob("*.pdf")):
        if ruta.name == NOMBRE_CATALOGO:
            resultado["catalogo"] = leer_paginas(ruta, layout=True)
        else:
            resultado["datasheets"][ruta.name] = [limpiar(p) for p in leer_paginas(ruta)]
    if resultado["catalogo"] is None:
        raise FileNotFoundError(f"No encontré {NOMBRE_CATALOGO} en {carpeta}")
    return resultado
