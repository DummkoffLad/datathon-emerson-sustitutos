"""Cotización imprimible (HTML) a partir de una respuesta del asistente."""

from __future__ import annotations

import html
from datetime import date


def generar_html(resp: dict) -> str | None:
    lineas = []
    if resp.get("plan_pedido") and resp["plan_pedido"]["lineas"]:
        for l in resp["plan_pedido"]["lineas"]:
            lineas.append((l["pn"], l["unidades"], l["precio_usd"]))
    elif resp.get("recomendaciones"):
        rec = resp["recomendaciones"][0]
        lineas.append((rec["pn"], resp["intencion"].get("cantidad") or 1, rec["precio_usd"]))
    if not lineas:
        return None
    descripciones = {r["pn"]: r["descripcion"] for r in resp.get("recomendaciones", [])}
    if resp.get("original"):
        descripciones.setdefault(resp["original"]["pn"], resp["original"]["descripcion"])
    grados = {r["pn"]: r.get("grado") for r in resp.get("recomendaciones", [])}
    filas, total = [], 0.0
    for pn, unidades, precio in lineas:
        subtotal = unidades * (precio or 0)
        total += subtotal
        grado = grados.get(pn)
        filas.append(
            f"<tr><td><code>{html.escape(pn)}</code></td><td>{html.escape(descripciones.get(pn, ''))}</td>"
            f"<td>{'Grado ' + grado if grado else 'Producto solicitado'}</td>"
            f"<td style='text-align:right'>{unidades:,}</td><td style='text-align:right'>${precio:,.2f}</td>"
            f"<td style='text-align:right'>${subtotal:,.2f}</td></tr>")
    original = resp.get("original")
    referencia = (f"<p>Referencia: <b>{html.escape(original['descripcion'])}</b> "
                  f"(<code>{html.escape(original['pn'])}</code>), estatus {original['status']}.</p>") if original else ""
    faltante = resp.get("plan_pedido", {}) or {}
    nota_faltante = (f"<p><b>Pendiente:</b> {faltante['faltante']:,} unidades sin stock compatible.</p>"
                     if faltante.get("faltante") else "")
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>Cotización preliminar</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:860px;margin:32px auto;color:#1f2937}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #e5e7eb;padding:8px;font-size:14px}}
th{{text-align:left;background:#f3f4f6}}.total td{{font-weight:700}}small{{color:#6b7280}}</style></head><body>
<h2>Cotización preliminar</h2><small>Fecha: {date.today().isoformat()} · Vigencia: 15 días · Precios en USD del catálogo 2026</small>
{referencia}
<table><tr><th>Part number</th><th>Descripción</th><th>Compatibilidad</th><th>Unidades</th><th>Precio</th><th>Subtotal</th></tr>
{''.join(filas)}
<tr class="total"><td colspan="5">Total</td><td style="text-align:right">${total:,.2f}</td></tr></table>
{nota_faltante}
<p><small>Generada por el asistente de sustitución. La compatibilidad se calculó con los datasheets del fabricante;
los puntos marcados "a validar" requieren confirmación de ingeniería antes de la compra.</small></p>
</body></html>"""
