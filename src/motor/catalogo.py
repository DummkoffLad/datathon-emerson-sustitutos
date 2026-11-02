"""Reconstrucción de la tabla del catálogo comercial.

El PDF trae una tabla cuyas celdas se parten en varias líneas ("Measurement
Computing" + "(MCC)"). Si se extrae como texto plano, el orden sale por columnas
y se mezcla. Por eso trabajamos con el texto en modo layout y asignamos cada
fragmento a la columna cuyo encabezado está más cerca a su izquierda.
"""

from __future__ import annotations

import re

STATUS_VALIDOS = {"ACTIVE", "DISCONTINUED", "EOL", "NRND"}

# (campo, patrón que localiza el encabezado en la línea de títulos)
COLUMNAS = [
    ("pn", r"Part Number"),
    ("descripcion", r"Descripci"),
    ("fabricante", r"Fabricante"),
    ("categoria", r"Categor"),
    ("status", r"Status"),
    ("fecha_desc", r"Fecha desc"),
    # En la página 2 "Última" queda en la línea de arriba y en el encabezado sólo está "compra".
    ("ultima_compra", r".ltima|compra"),
    ("precio_usd", r"Precio"),
    ("stock", r"Stock"),
]

_FRAGMENTO = re.compile(r"\S+(?: \S+)*")


def _posiciones_encabezado(linea: str) -> list[tuple[str, int]] | None:
    posiciones = []
    for campo, patron in COLUMNAS:
        m = re.search(patron, linea)
        if not m:
            return None
        posiciones.append((campo, m.start()))
    return posiciones


def _asignar(linea: str, posiciones: list[tuple[str, int]]) -> dict[str, str]:
    celdas: dict[str, list[str]] = {campo: [] for campo, _ in posiciones}
    for m in _FRAGMENTO.finditer(linea):
        inicio = m.start()
        campo = posiciones[0][0]
        for nombre, pos in posiciones:
            if inicio + 2 >= pos:
                campo = nombre
        celdas[campo].append(m.group())
    return {k: " ".join(v) for k, v in celdas.items() if v}


def _numero(valor: str | None) -> float | None:
    if valor is None:
        return None
    valor = valor.strip()
    if valor in {"", "-"}:
        return None
    return float(valor.replace(",", ""))


def _fecha(valor: str | None) -> str | None:
    if valor is None:
        return None
    valor = valor.strip()
    return None if valor in {"", "-"} else valor


def parsear_catalogo(paginas_layout: list[str]) -> list[dict]:
    """Convierte las páginas (texto en layout) en filas del catálogo."""
    filas: list[dict] = []
    for pagina in paginas_layout:
        posiciones = None
        actual = None
        for linea in pagina.splitlines():
            if not linea.strip():
                continue
            if posiciones is None:
                posiciones = _posiciones_encabezado(linea)
                continue
            celdas = _asignar(linea, posiciones)
            if "pn" in celdas and " " not in celdas["pn"]:
                actual = dict(celdas)
                filas.append(actual)
            elif actual is not None:
                # Línea de continuación: se pega a la celda de la fila anterior.
                for campo, valor in celdas.items():
                    if campo in ("pn", "status", "precio_usd", "stock"):
                        continue
                    actual[campo] = f"{actual.get(campo, '')} {valor}".strip()
    return [_normalizar(f) for f in filas if f.get("status") in STATUS_VALIDOS]


def parsear_catalogo_html(tablas_html: list[str]) -> list[dict]:
    """Variante para la salida de ai_parse_document (tablas en HTML)."""
    filas = []
    for tabla in tablas_html:
        renglones = re.findall(r"<tr[^>]*>(.*?)</tr>", tabla, flags=re.S | re.I)
        for renglon in renglones:
            celdas = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", renglon, flags=re.S | re.I)
            celdas = [re.sub(r"<[^>]+>", " ", c) for c in celdas]
            celdas = [re.sub(r"\s+", " ", c).strip() for c in celdas]
            if len(celdas) != len(COLUMNAS) or celdas[0].lower().startswith("part"):
                continue
            filas.append(dict(zip([c for c, _ in COLUMNAS], celdas)))
    return [_normalizar(f) for f in filas if f.get("status") in STATUS_VALIDOS]


def leer_actualizacion(ruta_csv) -> list[dict]:
    """Altas y cambios del catálogo que llegan del ERP (CSV con las mismas columnas que la tabla)."""
    import csv

    with open(ruta_csv, encoding="utf-8-sig", newline="") as f:
        return [_normalizar(fila) for fila in csv.DictReader(f) if fila.get("status") in STATUS_VALIDOS]


def aplicar_actualizacion(filas: list[dict], actualizacion: list[dict]) -> tuple[list[dict], list[dict]]:
    """Devuelve (catálogo actualizado, bitácora de cambios). Si el PN existe se reemplaza; si no, se agrega."""
    por_pn = {f["pn"]: f for f in filas}
    bitacora = []
    for nueva in actualizacion:
        anterior = por_pn.get(nueva["pn"])
        if anterior is None:
            bitacora.append({"pn": nueva["pn"], "cambio": "alta", "detalle": f"{nueva['descripcion']} ({nueva['status']})"})
        else:
            difs = [f"{k}: {anterior[k]} → {nueva[k]}" for k in nueva if nueva[k] != anterior.get(k)]
            bitacora.append({"pn": nueva["pn"], "cambio": "actualización", "detalle": "; ".join(difs) or "sin cambios"})
        por_pn[nueva["pn"]] = nueva
    return list(por_pn.values()), bitacora


def _normalizar(fila: dict) -> dict:
    return {
        "pn": fila["pn"].strip(),
        "descripcion": fila.get("descripcion", "").strip(),
        "fabricante": re.sub(r"\s+", " ", fila.get("fabricante", "")).strip(),
        "categoria": fila.get("categoria", "").strip(),
        "status": fila["status"].strip(),
        "fecha_desc": _fecha(fila.get("fecha_desc")),
        "ultima_compra": _fecha(fila.get("ultima_compra")),
        "precio_usd": _numero(fila.get("precio_usd")),
        "stock": None if _numero(fila.get("stock")) is None else int(_numero(fila.get("stock"))),
    }
