"""Vista interna de Emerson: alertas proactivas, matriz, panorama de inventario, evaluación y catálogo."""

from __future__ import annotations

import importlib.util
import json

import pandas as pd
import streamlit as st

import estado
import ui
from estado import RAIZ, html
from motor import alertas as motor_alertas
from motor import paquete, taxonomia
from motor.compatibilidad import formatear

GRUPOS_EVAL = {"sustitucion": "Sustitución", "variante": "Variantes del part number", "typo": "Errores de dedo",
               "idioma": "En inglés", "descriptiva": "Descripción sin PN", "restriccion": "Con restricciones",
               "cantidad": "Con cantidad", "sin_sustituto": "Sin sustituto", "activo": "Producto activo",
               "seguridad": "Seguridad"}


def _no_activos() -> list[dict]:
    return [p for p in estado.motor().productos.values() if p["status"] != "ACTIVE"]


def alertas():
    m = estado.motor()
    r = motor_alertas.generar(m, motor_alertas.leer_base_instalada(estado.BASE_INSTALADA), estado.novedades())
    t = r["totales"]
    html('<div class="page-title">Alertas proactivas</div>'
         '<div class="page-sub">Clientes que tienen instaladas piezas que ya no se fabrican, y qué ofrecerles antes de '
         'que llamen. <b>Base instalada de ejemplo con clientes ficticios.</b></div>'
         + ui.kpis([
             ("Clientes afectados", str(t["clientes"]), f"{t['unidades']:,} unidades instaladas", ""),
             ("Piezas no activas instaladas", str(t["piezas"]), "en la base de clientes", ""),
             ("Venta posible", ui.dinero_corto(t["oportunidad_usd"]), "migrando al reemplazo", "good"),
             ("Sin reemplazo", str(t["sin_reemplazo"]), "riesgo de perder al cliente", ""),
         ]))
    solicitudes = estado.solicitudes()
    if solicitudes:
        filas = "".join(f"<tr><td class='l'>{s['hora']}</td><td><b>{ui.e(s['tipo'])}</b><small>{ui.e(s['detalle'])}</small></td>"
                        f"<td>{'<span class=mono>' + ui.e(s['pn']) + '</span>' if s['pn'] else ''}</td></tr>"
                        for s in reversed(solicitudes))
        html(f'<div class="section-title">Solicitudes de clientes ({len(solicitudes)})</div>'
             f"<div class='card' style='padding:6px 10px'><table class='t'>{filas}</table></div>")
    html('<div class="section-title">Qué ofrecer y a quién</div>')
    for n, a in enumerate(r["alertas"]):
        html(ui.tarjeta_alerta(a))
        c1, c2 = st.columns([4, 1.3], vertical_alignment="top")
        destinatarios = "el cliente" if len(a["correos"]) == 1 else f"{len(a['correos'])} clientes"
        with c1.expander(f"Correo listo para {destinatarios}"):
            pestanas = st.tabs([c["cliente"] for c in a["correos"]])
            for pestana, c in zip(pestanas, a["correos"]):
                with pestana:
                    st.code(f"Asunto: {c['asunto']}\n\n{c['cuerpo']}", language=None, wrap_lines=True)
        if a["rec"]:
            lineas = [{"pn": l["pn"], "descripcion": m.productos[l["pn"]]["descripcion"], "unidades": l["unidades"],
                       "precio_usd": l["precio_usd"]} for l in a["plan"]["lineas"]]
            c2.download_button("Paquete", paquete.documento(lineas, [{"original": a["original"], "rec": a["rec"]}]),
                               file_name=f"paquete_{a['pn']}.html", mime="text/html", icon=":material/download:",
                               key=f"paq_alerta_{n}", width="stretch")


def matriz():
    df = estado.matriz()
    html('<div class="page-title">Matriz de sustitución</div>'
         '<div class="page-sub">Cada pieza no activa comparada contra todos los productos activos de su categoría. '
         'Se calcula una vez en el pipeline; el asistente sólo la consulta.</div>' + ui.leyenda_grados())
    filas = []
    for p in _no_activos():
        cands = df[(df["original"] == p["pn"]) & (df["grado"] != "X")].sort_values("rango")
        filas.append({"pn": p["pn"], "desc": p["descripcion"], "status": p["status"], "candidatos": [
            {"pn": c["candidato"], "grado": c["grado"], "precio": c["precio_usd"],
             "fabricante": bool(c["recomendado_por_fabricante"])} for _, c in cands.iterrows()]})
    html(ui.lista_matriz(filas))
    with st.expander("Tabla completa"):
        solo_no_activos = st.toggle("Sólo piezas no activas", value=True)
        vista = df[df["status_original"] != "ACTIVE"] if solo_no_activos else df
        st.dataframe(
            vista[["original", "status_original", "rango", "candidato", "grado", "score", "precio_usd", "stock",
                   "recomendado_por_fabricante", "perdidas", "a_validar"]],
            width="stretch", hide_index=True,
            column_config={"original": "Original", "status_original": "Estatus", "rango": "Rango",
                           "candidato": "Candidato", "grado": "Grado", "score": "Score",
                           "precio_usd": st.column_config.NumberColumn("Precio", format="$%.2f"),
                           "stock": "Stock", "recomendado_por_fabricante": st.column_config.CheckboxColumn("Fabricante"),
                           "perdidas": "Pierde", "a_validar": "A validar"})


def panorama():
    base = estado.motor().base
    productos = base["productos"]
    df = estado.matriz()
    activos = [p for p in productos.values() if p["status"] == "ACTIVE"]
    valor_activo = sum((p["precio_usd"] or 0) * (p["stock"] or 0) for p in activos)
    filas = []
    for p in _no_activos():
        f = df[(df["original"] == p["pn"]) & (df["rango"] == 1)]
        fila = {"pn": p["pn"], "desc": p["descripcion"], "status": p["status"], "categoria": p["categoria"],
                "stock": p["stock"] or 0, "sustituto": None, "grado": "X", "valor": 0.0}
        if not f.empty and f.iloc[0]["grado"] != "X":
            r = f.iloc[0]
            fila |= {"sustituto": r["candidato"], "sustituto_desc": productos[r["candidato"]]["descripcion"],
                     "grado": r["grado"], "precio": r["precio_usd"], "stock_sustituto": r["stock"],
                     "valor": r["precio_usd"] * r["stock"]}
        filas.append(fila)
    sin = [f for f in filas if not f["sustituto"]]
    nrnd = [f for f in filas if f["status"] == "NRND" and f["stock"] > 0]
    html('<div class="page-title">Panorama del inventario</div>'
         '<div class="page-sub">Qué piezas obsoletas tienen salida en el catálogo activo y cuánto inventario puede moverse.</div>'
         + ui.kpis([
             ("Inventario activo", ui.dinero_corto(valor_activo), f"{len(activos)} productos", ""),
             ("Inventario que sustituye obsoletos", ui.dinero_corto(sum(f["valor"] for f in filas)),
              f"{len(filas) - len(sin)} de {len(filas)} piezas con salida", "good"),
             ("Demanda sin cubrir", str(len(sin)), "piezas sin sustituto", ""),
             ("Unidades NRND vendibles", f"{sum(f['stock'] for f in nrnd):,}", "sin precio publicado", ""),
         ])
         + ui.tabla_panorama(filas))
    if sin:
        html(ui.aviso("Alerta para compras: " + ", ".join(
            f"{f['pn']} ({taxonomia.CATEGORIAS_ES.get(f['categoria'], f['categoria'])})" for f in sin)
            + " no tienen un producto activo que cumpla la misma función.", "warn"))
    if nrnd:
        html(ui.aviso("Stock NRND sin precio: " + ", ".join(f"{f['pn']} ({f['stock']} uds)" for f in nrnd)
                      + ". Conviene cotizarlo a clientes con equipos instalados antes de que pierda valor."))

    html('<div class="section-title">Calidad de datos</div>'
         '<div class="page-sub">Lo que encontró el pipeline al cruzar catálogo y datasheets. Ante una contradicción '
         'se usa el valor conservador y se avisa en la respuesta.</div>' + ui.tabla_calidad(base["calidad"]))
    with st.expander("Unión catálogo ↔ datasheet"):
        st.dataframe(pd.DataFrame([{
            "pn": p["pn"], "datasheet": p["datasheet"]["archivo"] if p["datasheet"] else None,
            "método": p["metodo_union"], "completitud": p["features"].get("completitud_specs") or 0,
        } for p in productos.values()]), width="stretch", hide_index=True,
            column_config={"completitud": st.column_config.ProgressColumn("Specs completas", min_value=0, max_value=1,
                                                                          format="percent")})
    with st.expander("Relaciones de reemplazo extraídas de los datasheets"):
        st.dataframe(pd.DataFrame(base["relaciones"]), width="stretch", hide_index=True)


def evaluacion():
    html('<div class="page-title">Evaluación</div>'
         '<div class="page-sub">37 consultas de prueba (sustitución, typos, inglés, restricciones, sin sustituto, '
         'seguridad) contra un RAG ingenuo que recomienda el primer producto activo de los fragmentos más parecidos.</div>')
    archivo_eval = RAIZ / "salida" / "evaluacion.json"
    if st.button("Correr evaluación", icon=":material/play_arrow:"):
        spec = importlib.util.spec_from_file_location("evaluar", RAIZ / "eval" / "evaluar.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        resultado = modulo.correr(usar_llm=False)
        archivo_eval.parent.mkdir(exist_ok=True)
        archivo_eval.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    if not archivo_eval.exists():
        st.info("Todavía no hay resultados. Presiona «Correr evaluación».")
        return
    resultado = json.loads(archivo_eval.read_text(encoding="utf-8"))
    sistema, rag = resultado["sistema_mismos_casos_que_baseline"], resultado["baseline_rag_ingenuo"]
    html(ui.kpis([
        ("Acierto top-1", f"{sistema['acierto_top1']:.0f}%",
         f"{sistema['acierto_top1'] - rag['acierto_top1']:+.1f} pts vs RAG", "good"),
        ("Nunca recomienda algo que no cumple", f"{sistema['sin_prohibidos']:.0f}%",
         f"{sistema['sin_prohibidos'] - rag['sin_prohibidos']:+.1f} pts vs RAG", "good"),
        ("Verificador aprobado", f"{resultado['sistema']['verificador_ok']:.0f}%", "precios, stock y PNs", ""),
        ("Latencia p50", f"{resultado['latencia_ms']['p50']} ms", f"máx {resultado['latencia_ms']['max']} ms", ""),
    ]))
    azul, gris = "#2a78d6", "#c3c2b7"
    c1, c2 = st.columns([3, 2], gap="medium")
    with c1:
        html(ui.barras([
            ("Acierto top-1", [("Este sistema", sistema["acierto_top1"], azul), ("RAG ingenuo", rag["acierto_top1"], gris)]),
            ("Sin recomendaciones que no cumplen", [("Este sistema", sistema["sin_prohibidos"], azul),
                                                     ("RAG ingenuo", rag["sin_prohibidos"], gris)]),
            ("Sólo productos activos", [("Este sistema", sistema["solo_activos"], azul),
                                         ("RAG ingenuo", rag["solo_activos"], gris)]),
        ], [("Este sistema", azul), ("RAG ingenuo", gris)]))
    with c2:
        grupos = "".join(f"<tr><td class='l'>{ui.e(GRUPOS_EVAL.get(k, k))}</td><td class='r'><b>{v}</b></td></tr>"
                         for k, v in resultado["por_grupo"].items())
        html(f"<div class='card' style='margin-top:0;padding:8px 12px'><div class='eyebrow' style='margin:6px 10px'>"
             f"Aciertos por tipo de consulta</div><table class='t'>{grupos}</table></div>")
    with st.expander("Detalle por consulta"):
        st.dataframe(pd.DataFrame(resultado["detalle"])[["id", "grupo", "pregunta", "esperado", "obtenido", "tipo",
                                                         "acierto_top1", "sin_prohibidos", "verificador_ok"]],
                     width="stretch", hide_index=True)


def catalogo():
    base = estado.motor().base
    productos = base["productos"]
    html('<div class="page-title">Catálogo</div>'
         '<div class="page-sub">Specs extraídas de cada datasheet, con la evidencia textual de donde salió cada valor.</div>')
    opciones = sorted(productos, key=lambda pn: (productos[pn]["categoria"], pn))
    pn = st.selectbox("Producto", opciones, label_visibility="collapsed",
                      format_func=lambda x: f"{x} · {productos[x]['descripcion']}")
    p = productos[pn]
    specs = []
    for attr in taxonomia.atributos(p["categoria"]):
        s = p["specs"].get(attr.clave)
        if s:
            specs.append({"etiqueta": attr.etiqueta, "valor": formatear(s["valor"], attr.unidad),
                          "seccion": s["seccion"] or s["fuente"], "evidencia": s["evidencia"]})
    html(ui.ficha(p, taxonomia.CATEGORIAS_ES.get(p["categoria"])) + (ui.tabla_specs(specs) if specs else ""))
    with st.expander("Fragmentos indexados para búsqueda"):
        for c in base["chunks"]:
            if c["pn"] == pn:
                st.code(c["texto"], language=None, wrap_lines=True)
