"""Cruce catálogo <-> datasheets, relaciones de reemplazo, calidad de datos y
features derivadas.

- Unión: cada datasheet se liga a un part number del catálogo y se guarda con
  qué método (PN declarado, PN en el título o similitud de descripción).
- Relaciones: frases de los datasheets que recomiendan un reemplazo
  ("consider ...", "superseded by ...", "recommended as replacement for ...").
- Calidad: contradicciones internas, estatus y fechas contra el catálogo,
  precio y stock del datasheet contra el catálogo.
"""

from __future__ import annotations

import re
from datetime import date

from rapidfuzz import fuzz

from . import taxonomia
from .datasheets import oraciones
from .specs import extraer_specs

HOY = date(2026, 11, 2)
MESES = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], start=1)}

_UNIDAD = re.compile(r"^\d+(?:\.\d+)?(?:GbE|GB|TB|Gb|K|MB|W)$|^\d+-(?:Core|Bit|Channel)$", re.I)
_GENERICOS = {"HBM3", "DDR5", "LPDDR5X", "CORTEX-M0+", "CORTEX-M7", "WIFI+BLE", "DUAL-CORE", "M0+"}
_PALABRAS_REEMPLAZO = re.compile(
    r"replac|supersed|successor|migrat|in favor of|consider|alternativ|recommend", re.I)


def normalizar_pn(texto: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", texto.upper())


def alias_catalogo(catalogo: list[dict]) -> dict[str, str]:
    """Alias -> part number, sólo los que no son ambiguos."""
    candidatos: dict[str, set[str]] = {}

    def agregar(alias, pn):
        candidatos.setdefault(alias.lower(), set()).add(pn)

    for fila in catalogo:
        pn = fila["pn"]
        agregar(pn, pn)
        palabras = re.findall(r"[A-Za-z0-9][\w\-\+\.]*", fila["descripcion"])
        for p in palabras:
            if (re.search(r"\d", p) and re.search(r"[A-Za-z]", p)
                    and not _UNIDAD.match(p) and p.upper() not in _GENERICOS):
                agregar(p, pn)
        for a, b in zip(palabras, palabras[1:]):
            if (a.isdigit() and b.isalpha()) or (b.isdigit() and a.isalpha()):
                agregar(f"{a} {b}", pn)
    return {alias: next(iter(pns)) for alias, pns in candidatos.items() if len(pns) == 1}


def menciones(texto: str, alias: dict[str, str]) -> set[str]:
    encontrados = set()
    for a, pn in alias.items():
        if re.search(r"(?<![\w-])" + re.escape(a) + r"(?![\w])", texto, re.I):
            encontrados.add(pn)
    return encontrados


def unir(catalogo: list[dict], datasheets: list[dict]) -> dict[str, tuple[dict, str]]:
    """part number -> (datasheet, método de unión)."""
    por_pn = {normalizar_pn(f["pn"]): f for f in catalogo}
    union: dict[str, tuple[dict, str]] = {}
    for ds in datasheets:
        pn, metodo = None, None
        if ds["pn_doc"] and normalizar_pn(ds["pn_doc"]) in por_pn:
            pn, metodo = por_pn[normalizar_pn(ds["pn_doc"])]["pn"], "part number declarado en el datasheet"
        if pn is None:
            titulo = normalizar_pn(ds["titulo"])
            for clave, fila in por_pn.items():
                if len(clave) >= 4 and clave in titulo:
                    pn, metodo = fila["pn"], "part number contenido en el título"
                    break
        if pn is None:
            mejor = max(catalogo, key=lambda f: fuzz.token_set_ratio(ds["titulo"], f["descripcion"]))
            score = fuzz.token_set_ratio(ds["titulo"], mejor["descripcion"])
            if score >= 85:
                pn, metodo = mejor["pn"], f"similitud título-descripción ({score:.0f}/100)"
        if pn:
            union[pn] = (ds, metodo)
    return union


def _relaciones(productos: dict[str, dict], alias: dict[str, str]) -> list[dict]:
    relaciones = []
    for pn, prod in productos.items():
        ds = prod.get("datasheet")
        if not ds:
            continue
        activo = prod["status"] == "ACTIVE"
        for s in ds["secciones"]:
            for oracion in oraciones(s["texto"]):
                if not _PALABRAS_REEMPLAZO.search(oracion):
                    continue
                otros = menciones(oracion, alias) - {pn}
                cita = {"archivo": ds["archivo"], "seccion": s["nombre"], "pagina": s["pagina"], "evidencia": oracion}
                if not activo and not otros and re.search(r"\brecommends\b|\bconsider\b", oracion, re.I):
                    relaciones.append({"origen": pn, "destino": None, "tipo": "recomendacion_fuera_de_catalogo", **cita})
                for otro in otros:
                    destino_activo = productos[otro]["status"] == "ACTIVE"
                    if not activo and destino_activo:
                        tipo = "alternativa_del_fabricante" if re.search(r"alternativ", oracion, re.I) else "recomendado_por_fabricante"
                        relaciones.append({"origen": pn, "destino": otro, "tipo": tipo, **cita})
                    elif activo and not destino_activo and re.search(r"replacement for|replaces|in favor", oracion, re.I):
                        relaciones.append({"origen": otro, "destino": pn, "tipo": "declarado_por_el_sustituto", **cita})
    return relaciones


def _fecha_en_texto(texto: str, patron: str):
    m = re.search(patron, texto, re.I)
    if not m:
        return None
    mes = MESES.get(m.group("mes").lower())
    dia = int(m.group("dia")) if "dia" in m.groupdict() and m.group("dia") else None
    return int(m.group("anio")), mes, dia


def _calidad(prod: dict) -> list[dict]:
    pn = prod["pn"]
    problemas = []

    def agregar(tipo, severidad, detalle, evidencia=""):
        problemas.append({"pn": pn, "tipo": tipo, "severidad": severidad, "detalle": detalle, "evidencia": evidencia})

    ds = prod.get("datasheet")
    if not ds:
        agregar("sin_datasheet", "alta", "El producto del catálogo no tiene datasheet asociado.")
        return problemas
    for clave, spec in prod["specs"].items():
        if spec["conflicto"]:
            attr = taxonomia.atributo(prod["categoria"], clave)
            etiqueta = attr.etiqueta if attr else clave
            agregar("contradiccion_en_datasheet", "media",
                    f"{etiqueta}: el texto dice {spec['conflicto']['texto']} y el resumen dice "
                    f"{spec['conflicto']['resumen']}. Se usa el valor conservador ({spec['valor']}).",
                    spec["evidencia"])
    if ds["status_doc"] and ds["status_doc"] != prod["status"]:
        agregar("estatus_distinto", "alta",
                f"El datasheet dice {ds['status_doc']} y el catálogo dice {prod['status']}. Manda el catálogo.")
    if not ds["status_doc"] and prod["status"] != "ACTIVE":
        agregar("datasheet_sin_aviso", "baja",
                f"El catálogo lo marca {prod['status']} pero el datasheet no lo menciona; el estatus sale del catálogo.")
    if ds["precio_doc"] is not None and prod["precio_usd"] is not None and ds["precio_doc"] != prod["precio_usd"]:
        agregar("precio_distinto", "alta", f"Precio en datasheet ${ds['precio_doc']:,.2f} vs catálogo ${prod['precio_usd']:,.2f}.")
    if ds["stock_doc"] is not None and prod["stock"] is not None and ds["stock_doc"] != prod["stock"]:
        agregar("stock_distinto", "media", f"Stock en datasheet {ds['stock_doc']} vs catálogo {prod['stock']}.")
    texto = "\n".join(s["texto"] for s in ds["secciones"])
    meses = "|".join(MESES)
    f_desc = _fecha_en_texto(texto, rf"(?:as of|effective)\s+(?P<mes>{meses})\s+(?P<anio>\d{{4}})")
    if f_desc and prod["fecha_desc"]:
        anio, mes, _ = f_desc
        if (anio, mes) != tuple(int(x) for x in prod["fecha_desc"].split("-")[:2]):
            agregar("fecha_desc_distinta", "media",
                    f"El datasheet indica descontinuación en {mes:02d}/{anio} y el catálogo {prod['fecha_desc']}.")
    f_ult = _fecha_en_texto(texto, rf"Last (?:buy|order) date:\s*(?P<mes>{meses})\s+(?P<dia>\d+),\s*(?P<anio>\d{{4}})")
    if f_ult and prod["ultima_compra"]:
        anio, mes, dia = f_ult
        if f"{anio}-{mes:02d}-{dia:02d}" != prod["ultima_compra"]:
            agregar("ultima_compra_distinta", "media",
                    f"Última compra en datasheet {anio}-{mes:02d}-{dia:02d} vs catálogo {prod['ultima_compra']}.")
    if prod["status"] == "NRND" and prod["stock"] and prod["precio_usd"] is None:
        agregar("nrnd_sin_precio", "baja",
                f"NRND con {prod['stock']} unidades en stock pero sin precio publicado: requiere cotización.")
    return problemas


def _features(prod: dict) -> dict:
    specs = {k: v["valor"] for k, v in prod["specs"].items()}
    f = {}
    precio, stock = prod["precio_usd"], prod["stock"]
    f["valor_inventario_usd"] = round(precio * stock, 2) if precio and stock else 0.0
    attrs = taxonomia.atributos(prod["categoria"])
    f["completitud_specs"] = round(sum(1 for a in attrs if a.clave in specs) / len(attrs), 2) if attrs else None
    if prod["fecha_desc"]:
        f["dias_desde_descontinuacion"] = (HOY - date.fromisoformat(prod["fecha_desc"])).days
    if prod["ultima_compra"]:
        f["ventana_ultima_compra_abierta"] = date.fromisoformat(prod["ultima_compra"]) >= HOY
    metricas = {
        "Network": ("velocidad_gbe", "USD por Gbps"),
        "GPU": ("memoria_gb", "USD por GB de memoria"),
        "DAQ": ("canales_ai", "USD por canal analógico"),
        "Storage": ("capacidad_tb", "USD por TB"),
        "Memory": ("capacidad_gb", "USD por GB"),
        "FPGA": ("celdas_logicas", "USD por 1k celdas lógicas"),
        "CPU": ("nucleos", "USD por núcleo"),
    }
    if precio and prod["categoria"] in metricas:
        clave, nombre = metricas[prod["categoria"]]
        valor = specs.get(clave)
        if isinstance(valor, (int, float)) and valor:
            divisor = valor / 1000 if prod["categoria"] == "FPGA" else valor
            f["precio_por_desempeno"] = {"metrica": nombre, "valor": round(precio / divisor, 2)}
    return f


def construir(catalogo: list[dict], datasheets: list[dict]) -> dict:
    """Arma la base de productos enriquecida."""
    union = unir(catalogo, datasheets)
    alias = alias_catalogo(catalogo)
    productos: dict[str, dict] = {}
    for fila in catalogo:
        prod = dict(fila)
        ds, metodo = union.get(fila["pn"], (None, None))
        prod["datasheet"] = ds
        prod["metodo_union"] = metodo
        prod["specs"] = extraer_specs(ds, prod) if ds else {}
        productos[fila["pn"]] = prod
    relaciones = _relaciones(productos, alias)
    calidad = []
    for prod in productos.values():
        prod["features"] = _features(prod)
        calidad.extend(_calidad(prod))
    sin_unir = [ds["archivo"] for ds in datasheets if ds not in [d for d, _ in union.values()]]
    for archivo in sin_unir:
        calidad.append({"pn": None, "tipo": "datasheet_huerfano", "severidad": "media",
                        "detalle": f"{archivo} no se pudo ligar a ningún part number.", "evidencia": ""})
    return {"productos": productos, "relaciones": relaciones, "calidad": calidad, "alias": alias}
