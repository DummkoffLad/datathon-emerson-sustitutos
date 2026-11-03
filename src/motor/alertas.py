"""Alertas proactivas: qué clientes tienen instaladas piezas no activas y qué ofrecerles.

Cruza la base instalada (quién compró qué) con la matriz de sustitución. Cuando el
ERP da de alta un producto que resuelve una pieza sin reemplazo, la alerta lo marca
como nuevo.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pandas as pd

from .paquete import correo


def leer_base_instalada(ruta: str | Path) -> list[dict]:
    ruta = Path(ruta)
    if not ruta.exists():
        return []
    df = pd.read_csv(ruta, comment="#")
    return [{"cliente": r["cliente"], "sector": r.get("sector"), "pn": str(r["pn"]), "unidades": int(r["unidades"])}
            for _, r in df.iterrows()]


def generar(motor, instalada: list[dict], novedades: set[str] | None = None) -> dict:
    novedades = novedades or set()
    por_pn: dict[str, list[dict]] = defaultdict(list)
    for fila in instalada:
        pns = [fila["pn"]] if fila["pn"] in motor.productos else motor.resolver_productos(fila["pn"])
        if pns:
            por_pn[pns[0]].append(fila)

    alertas = []
    for pn, filas in por_pn.items():
        p = motor.productos[pn]
        if p["status"] == "ACTIVE":
            continue
        unidades = sum(f["unidades"] for f in filas)
        intencion = {"requisitos": [], "cantidad": unidades, "presupuesto": None}
        viables = [c for c in motor.candidatos_de(pn) if c["grado"] != "X"]
        original = {**motor._ficha(pn), "datasheet": p["datasheet"]["archivo"] if p.get("datasheet") else None}
        alerta = {"pn": pn, "original": original, "clientes": filas, "unidades": unidades, "rec": None,
                  "plan": None, "oportunidad_usd": 0.0, "nuevo": False, "motivos": []}
        if p.get("features", {}).get("ventana_ultima_compra_abierta") and p.get("ultima_compra"):
            alerta["motivos"].append(f"Última compra del original hasta {p['ultima_compra']}")
        if p["status"] == "NRND" and p["stock"]:
            alerta["motivos"].append(f"Quedan {p['stock']:,} unidades del original para mantenimiento")
        if viables:
            rec = motor._recomendacion(viables[0], intencion)
            opciones = ([motor._recomendacion(c, intencion) for c in viables if c["grado"] in ("A", "B")]
                        if rec["grado"] in ("A", "B") else [rec])
            plan = motor._plan_pedido(opciones, unidades)
            alerta |= {"rec": rec, "plan": plan, "oportunidad_usd": plan["total_usd"], "nuevo": rec["pn"] in novedades}
            if alerta["nuevo"]:
                alerta["motivos"].insert(0, f"Nuevo en catálogo: {rec['pn']} ya resuelve esta pieza")
            if plan["faltante"]:
                alerta["motivos"].append(f"El stock no alcanza para {plan['faltante']:,} unidades")
        else:
            alerta["motivos"].append("Sin reemplazo en catálogo: escalar a abastecimiento")
            alerta["siguiente_paso"] = motor._que_buscar(p)
        alerta["correos"] = [
            {"cliente": f["cliente"], "unidades": f["unidades"],
             **correo(original, alerta["rec"], f["unidades"], f["cliente"], alerta.get("siguiente_paso"))}
            for f in filas]
        alertas.append(alerta)

    alertas.sort(key=lambda a: (not a["nuevo"], a["rec"] is None, -a["oportunidad_usd"]))
    clientes = {f["cliente"] for a in alertas for f in a["clientes"]}
    return {
        "alertas": alertas,
        "totales": {
            "clientes": len(clientes),
            "piezas": len(alertas),
            "unidades": sum(a["unidades"] for a in alertas),
            "oportunidad_usd": round(sum(a["oportunidad_usd"] for a in alertas), 2),
            "sin_reemplazo": sum(1 for a in alertas if a["rec"] is None),
        },
    }
