"""Reporte de obsolescencia para una lista de piezas del cliente (BOM o base instalada).

Cada fila se resuelve con el mismo motor del asistente: estatus, mejor sustituto,
plan de pedido con el stock real, fecha límite de última compra y costo.
"""

from __future__ import annotations

import io
import re

import pandas as pd

# Orden de prioridad para mostrar: lo más urgente primero.
ESTADOS = {
    "sin": "Sin reemplazo en catálogo",
    "cambios": "Reemplazo con cambios",
    "migrar": "Migrar a reemplazo",
    "stock": "Activo, stock insuficiente",
    "ok": "Disponible",
    "no_encontrado": "No está en el catálogo",
}
ORDEN = {k: i for i, k in enumerate(ESTADOS)}

_COL_PN = re.compile(r"part|^pn$|n[uú]m|parte|modelo|sku|c[oó]digo|producto|item|art[ií]culo|descrip", re.I)
_COL_CANT = re.compile(r"cant|qty|quant|unid|piezas|pzas|uds", re.I)
_COL_EQUIPO = re.compile(r"equipo|ubicaci|sistema|planta|[aá]rea|asset|l[ií]nea", re.I)


def leer_tabla(nombre: str, contenido: bytes) -> pd.DataFrame:
    if nombre.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(contenido))
    texto = contenido.decode("utf-8-sig", errors="replace")
    separador = ";" if texto.count(";") > texto.count(",") else ","
    return pd.read_csv(io.StringIO(texto), sep=separador)


def leer_texto(texto: str) -> pd.DataFrame:
    """Lista pegada a mano: una pieza por renglón, con la cantidad opcional al final ("A100, 20")."""
    filas = []
    for renglon in texto.splitlines():
        renglon = renglon.strip()
        if not renglon:
            continue
        m = re.match(r"^(.*?)[\s,;:x×\t]+(\d[\d,]*)\s*(?:uds?|unidades|pzas?|piezas)?\s*$", renglon, re.I)
        if m and re.search(r"[A-Za-z]", m.group(1)):
            filas.append({"pieza": m.group(1).strip(" ,;"), "cantidad": int(m.group(2).replace(",", ""))})
        else:
            filas.append({"pieza": renglon, "cantidad": None})
    return pd.DataFrame(filas, columns=["pieza", "cantidad"])


def normalizar(df: pd.DataFrame) -> list[dict]:
    """Detecta las columnas de pieza, cantidad y equipo aunque vengan con otros nombres."""
    columnas = [str(c) for c in df.columns]
    col_pn = next((c for c in columnas if _COL_PN.search(c)), columnas[0] if columnas else None)
    col_cant = next((c for c in columnas if c != col_pn and _COL_CANT.search(c)), None)
    if col_cant is None:
        numericas = [c for c in columnas if c != col_pn and pd.api.types.is_numeric_dtype(df[c])]
        col_cant = numericas[0] if numericas else None
    col_eq = next((c for c in columnas if c not in (col_pn, col_cant) and _COL_EQUIPO.search(c)), None)
    filas = []
    for _, r in df.iterrows():
        texto = str(r[col_pn]).strip() if col_pn is not None and pd.notna(r[col_pn]) else ""
        if not texto:
            continue
        cantidad = None
        if col_cant is not None and pd.notna(r[col_cant]):
            try:
                cantidad = max(int(float(str(r[col_cant]).replace(",", ""))), 0)
            except ValueError:
                cantidad = None
        equipo = str(r[col_eq]).strip() if col_eq is not None and pd.notna(r[col_eq]) else None
        filas.append({"texto": texto, "cantidad": cantidad or 1, "equipo": equipo})
    return filas


def analizar(motor, filas: list[dict]) -> dict:
    resultado = []
    for i, f in enumerate(filas):
        resultado.append(_fila(motor, i, f))
    resultado.sort(key=lambda r: (ORDEN[r["estado"]], -(r["costo_usd"] or 0)))
    resueltas = [r for r in resultado if r["estado"] != "no_encontrado"]
    return {
        "filas": resultado,
        "totales": {
            "piezas": len(resultado),
            "en_riesgo": sum(1 for r in resueltas if r["estado"] in ("migrar", "cambios", "sin")),
            "sin_reemplazo": sum(1 for r in resueltas if r["estado"] == "sin"),
            "no_encontradas": len(resultado) - len(resueltas),
            "costo_usd": round(sum(r["costo_usd"] or 0 for r in resueltas), 2),
            "unidades_pendientes": sum(r["faltante"] for r in resueltas),
            "fechas_limite": sorted({r["fecha_limite"] for r in resueltas if r["fecha_limite"]}),
        },
    }


def _fila(motor, i: int, f: dict) -> dict:
    base = {"fila": i + 1, "texto": f["texto"], "cantidad": f["cantidad"], "equipo": f.get("equipo"),
            "pn": None, "descripcion": None, "status": None, "estado": "no_encontrado", "sustituto": None,
            "plan": None, "costo_usd": None, "faltante": 0, "fecha_limite": None, "nota": None}
    pns = motor.resolver_productos(f["texto"])
    if not pns:
        base["nota"] = "Revisa el número de parte o pregúntale al asistente."
        return base
    pn = pns[0]
    p = motor.productos[pn]
    cantidad = f["cantidad"]
    intencion = {"requisitos": [], "cantidad": cantidad, "presupuesto": None}
    base |= {"pn": pn, "descripcion": p["descripcion"], "status": p["status"]}

    if p["status"] == "ACTIVE":
        propio = {"pn": pn, "stock": p["stock"], "precio_usd": p["precio_usd"], "grado": "original"}
        opciones = [propio]
        if cantidad > (p["stock"] or 0):
            opciones += [motor._recomendacion(c, intencion) for c in motor.candidatos_de(pn) if c["grado"] in ("A", "B")]
        plan = motor._plan_pedido(opciones, cantidad)
        estado = "ok" if cantidad <= (p["stock"] or 0) else "stock"
        nota = None if estado == "ok" else f"Sólo hay {p['stock'] or 0:,} en stock; el resto sale de reemplazos directos."
        return base | {"estado": estado, "plan": plan, "costo_usd": plan["total_usd"], "faltante": plan["faltante"],
                       "nota": nota}

    viables = [c for c in motor.candidatos_de(pn) if c["grado"] != "X"]
    if p.get("ultima_compra") and p.get("features", {}).get("ventana_ultima_compra_abierta"):
        base["fecha_limite"] = p["ultima_compra"]
    if not viables:
        nota = "Un asesor de abastecimiento tiene que conseguir un equivalente."
        if p["status"] == "NRND" and p["stock"]:
            nota = f"Quedan {p['stock']:,} unidades del original para mantenimiento; pídeselas a un asesor."
        return base | {"estado": "sin", "nota": nota, "faltante": cantidad}

    mejor = motor._recomendacion(viables[0], intencion)
    if mejor["grado"] in ("A", "B"):
        opciones = [motor._recomendacion(c, intencion) for c in viables if c["grado"] in ("A", "B")]
    else:
        opciones = [mejor]
    plan = motor._plan_pedido(opciones, cantidad)
    if mejor["perdidas"]:
        i0 = mejor["perdidas"][0]
        nota = f"{i0['etiqueta']}: {i0['nota'] or i0['sustituto_txt']}"
    elif mejor["a_validar"]:
        nota = "Validar: " + ", ".join(i["etiqueta"] for i in mejor["a_validar"])
    else:
        nota = "Iguala o supera al original."
    if p["status"] == "NRND" and p["stock"]:
        nota = nota.rstrip(".") + f". Quedan {p['stock']:,} del original para mantenimiento."
    return base | {"estado": "cambios" if mejor["grado"] == "C" else "migrar", "sustituto": mejor, "plan": plan,
                   "costo_usd": plan["total_usd"], "faltante": plan["faltante"], "nota": nota}


def a_tabla(reporte: dict) -> pd.DataFrame:
    """Versión plana para descargar en Excel."""
    filas = []
    for r in reporte["filas"]:
        s = r["sustituto"] or {}
        filas.append({
            "pieza_solicitada": r["texto"], "equipo": r["equipo"], "cantidad": r["cantidad"],
            "part_number": r["pn"], "descripcion": r["descripcion"], "estatus": r["status"],
            "resultado": ESTADOS[r["estado"]], "reemplazo": s.get("pn"), "grado": s.get("grado"),
            "precio_reemplazo_usd": s.get("precio_usd"),
            "plan_de_pedido": "; ".join(f"{l['pn']} x{l['unidades']}" for l in (r["plan"] or {}).get("lineas", [])),
            "costo_usd": r["costo_usd"], "unidades_pendientes": r["faltante"],
            "fecha_limite_ultima_compra": r["fecha_limite"], "nota": r["nota"],
        })
    return pd.DataFrame(filas)


EJEMPLO = """equipo,part_number,cantidad
Servidor de analítica,A100-SXM4-80GB,8
Servidor de analítica,Intel E810,8
Servidor de analítica,WD SN860,16
Estación de pruebas,NI USB-6001,4
Estación de pruebas,USB-1608GX,2
Controlador de bombas,ATSAMD21G18A,120
Controlador de bombas,MPU-6050,120
Fuente de poder,IR3555,60
Gateway de planta,STM32H743ZIT6,40
"""
