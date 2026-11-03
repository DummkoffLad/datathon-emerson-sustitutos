"""Paquete de migración: cotización + guía de validación técnica + correo para el cliente.

Todo sale de la comparación del motor (specs con evidencia); nada se redacta libre.
"""

from __future__ import annotations

import hashlib
import html
from datetime import date

from .compatibilidad import GRADOS
from .consulta import ESTATUS_ES

GRADO_CORTO = {"A": "reemplazo directo", "B": "reemplazo con ajustes menores",
               "C": "reemplazo que requiere cambios importantes"}


def recomendacion_para(motor, original_pn: str, sustituto_pn: str, cantidad: int | None = None) -> dict | None:
    """Comparación completa original → sustituto, igual a la que usa el asistente."""
    for c in motor.candidatos_de(original_pn):
        if c["pn"] == sustituto_pn:
            return motor._recomendacion(c, {"requisitos": [], "cantidad": cantidad, "presupuesto": None})
    return None


def checklist(rec: dict, incluir_info: bool = True) -> list[str]:
    pasos, info = [], []
    for i in rec.get("items", []):
        if i["original"] is None:
            continue
        if i["estado"] in ("peor", "distinto"):
            detalle = i["nota"] or "confirma que tu aplicación no dependa de esto."
            pasos.append(f"{i['etiqueta']}: el original tiene {i['original_txt']} y el reemplazo "
                         f"{i['sustituto_txt']}. {detalle[0].upper() + detalle[1:]}")
        elif i["estado"] == "desconocido":
            pasos.append(f"{i['etiqueta']}: el datasheet de {rec['pn']} no lo indica (el original tiene "
                         f"{i['original_txt']}). Confírmalo con el fabricante o en una prueba.")
        elif i["estado"] == "mejor" and i["nota"] and i["clave"] in ("pcie_gen", "celdas_logicas"):
            info.append(f"{i['etiqueta']}: {i['nota']}.")
    if incluir_info:
        pasos += info
    pasos.append("Prueba el reemplazo en un equipo piloto antes de migrar todos los equipos.")
    return [p if p.endswith(".") else p + "." for p in pasos]


def _por_que(rec: dict, original: dict) -> str | None:
    for r in rec.get("relaciones", []):
        if r["tipo"] == "recomendado_por_fabricante":
            return f"{original['fabricante']} lo indica como reemplazo en su datasheet."
        if r["tipo"] == "alternativa_del_fabricante":
            return f"{original['fabricante']} lo sugiere como alternativa en su datasheet."
        if r["tipo"] == "declarado_por_el_sustituto":
            return f"El datasheet de {rec['pn']} lo declara reemplazo del original."
    if rec.get("grado") == "A":
        return "Iguala o supera cada especificación verificable del original."
    return None


def correo(original: dict, rec: dict | None, cantidad: int | None = None, cliente: str | None = None,
           siguiente_paso: str | None = None) -> dict:
    saludo = f"Hola, equipo de {cliente}:" if cliente else "Hola:"
    estatus = ESTATUS_ES.get(original["status"], original["status"]).lower()
    desde = f" desde {original['fecha_desc']}" if original.get("fecha_desc") else ""
    if rec is None:
        asunto = f"{original['pn']}: buscamos un equivalente para su operación"
        cuerpo = [saludo, "",
                  f"Le escribo porque el {original['descripcion']} ({original['pn']}) que usan está {estatus}{desde}.",
                  "Hoy no tenemos en catálogo un reemplazo que cumpla la misma función, y no queremos recomendarle "
                  "algo que no sirva. Nuestro equipo de abastecimiento ya está buscando un equivalente.",
                  ""]
        if siguiente_paso:
            cuerpo += [f"Lo que debe cumplir: {siguiente_paso.removeprefix('Buscar con abastecimiento ')}", ""]
        if original["status"] == "NRND" and original.get("stock"):
            cuerpo += [f"Mientras tanto quedan {original['stock']:,} unidades del original para mantenimiento; "
                       "si las necesita, se las aparto.", ""]
        cuerpo += ["Le aviso en cuanto tengamos opciones.", "", "Saludos,", "[Nombre del asesor]"]
        return {"asunto": asunto, "cuerpo": "\n".join(cuerpo)}

    asunto = f"Reemplazo para su {original['pn']}: {rec['descripcion']}"
    cuerpo = [saludo, "",
              f"Le escribo porque el {original['descripcion']} ({original['pn']}) que usan está {estatus}{desde}. "
              f"Para que su operación no se detenga, le recomendamos el {rec['descripcion']} ({rec['pn']}), "
              f"{GRADO_CORTO.get(rec['grado'], 'reemplazo')}.", "",
              f"- Precio: ${rec['precio_usd']:,.2f} por pieza; hoy tenemos {rec['stock']:,} en stock."]
    por_que = _por_que(rec, original)
    if por_que:
        cuerpo.append(f"- Por qué: {por_que}")
    pasos = checklist(rec, incluir_info=False)[:-1]
    if pasos:
        cuerpo.append("- Lo que su equipo técnico debe validar:")
        cuerpo += [f"    • {p}" for p in pasos[:4]]
    if cantidad:
        unidades = min(cantidad, rec["stock"] or 0)
        cuerpo += ["", f"Para {cantidad:,} unidades el total sería ${rec['precio_usd'] * unidades:,.2f}"
                   + ("." if unidades == cantidad else f" por las {unidades:,} que hay en stock; el resto se puede "
                                                       "apartar como pedido pendiente.")]
    cuerpo += ["", "Le adjunto la cotización y la guía de validación.", "", "Saludos,", "[Nombre del asesor]"]
    return {"asunto": asunto, "cuerpo": "\n".join(cuerpo)}


# ---------------------------------------------------------------- documento imprimible
_CSS = """
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#0b0b0b;max-width:860px;margin:32px auto;padding:0 20px;}
h1{font-size:24px;margin:0 0 4px;} h2{font-size:17px;margin:28px 0 6px;} h3{font-size:14px;margin:16px 0 6px;color:#52514e;}
.sub{color:#52514e;font-size:13px;} .muted{color:#898781;font-size:12px;}
table{width:100%;border-collapse:collapse;font-size:13px;margin:6px 0;}
th{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#898781;border-bottom:1px solid #e1e0d9;padding:6px 8px;}
td{padding:7px 8px;border-bottom:1px solid #efeee9;font-variant-numeric:tabular-nums;vertical-align:top;}
td.r,th.r{text-align:right;} tr.total td{font-weight:700;border-top:1px solid #e1e0d9;border-bottom:none;}
code{font-family:ui-monospace,Consolas,monospace;font-size:12px;background:#f4f3ef;padding:1px 5px;border-radius:4px;}
.badge{display:inline-block;font-size:11px;font-weight:700;border:1px solid #c3c2b7;border-radius:999px;padding:1px 8px;}
ol li{margin:4px 0;font-size:13px;line-height:1.45;}
.sec{border-top:1px solid #e1e0d9;margin-top:26px;padding-top:4px;}
@media print{body{margin:0 auto;} .sec{break-inside:avoid;}}
"""


def _e(x) -> str:
    return html.escape("" if x is None else str(x))


def documento(lineas: list[dict], migraciones: list[dict], cliente: str | None = None,
              pendientes: list[dict] | None = None) -> str:
    """lineas: [{pn, descripcion, unidades, precio_usd}]; migraciones: [{original, rec}]."""
    hoy = date.today()
    folio = "COT-" + hoy.strftime("%Y%m%d") + "-" + hashlib.sha1(
        "|".join(f"{l['pn']}:{l['unidades']}" for l in lineas).encode()).hexdigest()[:6].upper()
    filas, total = "", 0.0
    for l in lineas:
        subtotal = (l["precio_usd"] or 0) * l["unidades"]
        total += subtotal
        filas += (f"<tr><td><code>{_e(l['pn'])}</code></td><td>{_e(l['descripcion'])}</td>"
                  f"<td class='r'>{l['unidades']:,}</td><td class='r'>${(l['precio_usd'] or 0):,.2f}</td>"
                  f"<td class='r'>${subtotal:,.2f}</td></tr>")
    pend = ""
    for p in pendientes or []:
        pend += f"<li><code>{_e(p['pn'])}</code> {_e(p['descripcion'])}: {_e(p['motivo'])}</li>"
    if pend:
        pend = f"<h3>Pendiente</h3><ul>{pend}</ul>"

    secciones = ""
    for n, m in enumerate(migraciones, start=1):
        o, rec = m["original"], m["rec"]
        cambios = ""
        for i in rec.get("items", []):
            if i["original"] is None and i["estado"] != "extra":
                continue
            marca = {"mejor": "mejor", "extra": "agrega", "peor": "menor", "distinto": "distinto",
                     "desconocido": "sin dato", "igual": "igual"}.get(i["estado"], "")
            cambios += (f"<tr><td>{_e(i['etiqueta'])}</td><td>{_e(i['original_txt'])}</td>"
                        f"<td>{_e(i['sustituto_txt'])}</td><td>{marca}</td></tr>")
        pasos = "".join(f"<li>{_e(p)}</li>" for p in checklist(rec))
        por_que = _por_que(rec, o)
        fuentes = sorted({r["archivo"] for r in rec.get("relaciones", [])}
                         | ({o["datasheet"]} if o.get("datasheet") else set()))
        bloque_por_que = '<p class="sub">' + _e(por_que) + "</p>" if por_que else ""
        bloque_fuentes = ('<p class="muted">Fuentes: ' + _e(", ".join(fuentes)) + " y Catálogo Comercial 2026.</p>"
                          if fuentes else "")
        estatus = _e(ESTATUS_ES.get(o["status"], o["status"]).lower())
        secciones += f"""<div class="sec">
<h2>{n}. <code>{_e(o['pn'])}</code> → <code>{_e(rec['pn'])}</code> <span class="badge">Grado {_e(rec['grado'])} · {_e(GRADOS.get(rec['grado'], ''))}</span></h2>
<div class="sub">{_e(o['descripcion'])} ({estatus}) → {_e(rec['descripcion'])}</div>
{bloque_por_que}
<h3>Comparación de especificaciones</h3>
<table><tr><th>Especificación</th><th>{_e(o['pn'])}</th><th>{_e(rec['pn'])}</th><th></th></tr>{cambios}</table>
<h3>Guía de validación para tu ingeniero</h3><ol>{pasos}</ol>
{bloque_fuentes}
</div>"""

    para = f"<div class='sub'>Para: <b>{_e(cliente)}</b></div>" if cliente else ""
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{folio}</title>
<style>{_CSS}</style></head><body>
<h1>Paquete de migración</h1>
<div class="sub">Folio {folio} · {hoy.isoformat()} · precios y stock del Catálogo Comercial 2026</div>{para}
<h2>Cotización</h2>
<table><tr><th>Part number</th><th>Descripción</th><th class='r'>Unidades</th><th class='r'>Precio</th><th class='r'>Subtotal</th></tr>
{filas}<tr class="total"><td colspan="4">Total (USD)</td><td class='r'>${total:,.2f}</td></tr></table>
<p class="muted">Precios en USD sin impuestos. Cotización preliminar sujeta a confirmación de un asesor.</p>
{pend}{secciones}
</body></html>"""


def desde_respuesta(motor, resp: dict) -> str | None:
    """Paquete a partir de una respuesta del asistente (plan de pedido o recomendación principal)."""
    recs = {r["pn"]: r for r in resp.get("recomendaciones", [])}
    o = resp.get("original")
    lineas = []
    if resp.get("plan_pedido") and resp["plan_pedido"]["lineas"]:
        for l in resp["plan_pedido"]["lineas"]:
            desc = recs[l["pn"]]["descripcion"] if l["pn"] in recs else motor.productos[l["pn"]]["descripcion"]
            lineas.append({"pn": l["pn"], "descripcion": desc, "unidades": l["unidades"], "precio_usd": l["precio_usd"]})
    elif resp.get("recomendaciones"):
        r0 = resp["recomendaciones"][0]
        lineas.append({"pn": r0["pn"], "descripcion": r0["descripcion"],
                       "unidades": resp["intencion"].get("cantidad") or 1, "precio_usd": r0["precio_usd"]})
    elif resp.get("tipo") == "producto_activo" and o:
        lineas.append({"pn": o["pn"], "descripcion": o["descripcion"],
                       "unidades": resp["intencion"].get("cantidad") or 1, "precio_usd": o["precio_usd"]})
    if not lineas:
        return None
    migraciones = []
    if o and o["status"] != "ACTIVE":
        vistos = set()
        for l in lineas:
            rec = recs.get(l["pn"])
            if rec and rec.get("items") and l["pn"] not in vistos:
                vistos.add(l["pn"])
                migraciones.append({"original": _con_datasheet(motor, o["pn"]), "rec": rec})
    pendientes = []
    plan = resp.get("plan_pedido") or {}
    if plan.get("faltante"):
        pendientes.append({"pn": o["pn"] if o else "", "descripcion": o["descripcion"] if o else "",
                           "motivo": f"faltan {plan['faltante']:,} unidades sin stock compatible"})
    return documento(lineas, migraciones, pendientes=pendientes)


def _con_datasheet(motor, pn: str) -> dict:
    p = motor.productos[pn]
    ficha = {k: p[k] for k in ("pn", "descripcion", "fabricante", "categoria", "status", "fecha_desc",
                               "ultima_compra", "precio_usd", "stock")}
    ficha["datasheet"] = p["datasheet"]["archivo"] if p.get("datasheet") else None
    return ficha
