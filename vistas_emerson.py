"""Vista interna de Emerson: alertas proactivas, matriz, panorama de inventario, evaluación y catálogo."""

from __future__ import annotations

import importlib.util
import json
from collections import Counter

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
AZUL, GRIS = "#0b57d0", "#c3c2b7"


def _no_activos() -> list[dict]:
    return [p for p in estado.motor().productos.values() if p["status"] != "ACTIVE"]


def _vista(clave: str, opciones: list, formato=None):
    """Píldoras centradas; siempre hay una elegida. La llave lleva la fuente porque las opciones cambian con ella."""
    with st.container(key=f"seg_{clave}", horizontal_alignment="center"):
        return st.segmented_control(clave, opciones, default=opciones[0], required=True, format_func=formato,
                                    key=f"{clave}_{estado.fuente()}", label_visibility="collapsed")


@st.dialog("Correo listo para enviar", width="medium")
def _correos(a: dict):
    for pestana, c in zip(st.tabs([c["cliente"] for c in a["correos"]]), a["correos"]):
        with pestana:
            st.code(f"Asunto: {c['asunto']}\n\n{c['cuerpo']}", language=None, wrap_lines=True)


def alertas():
    m = estado.motor()
    r = motor_alertas.generar(m, motor_alertas.leer_base_instalada(estado.BASE_INSTALADA), estado.novedades())
    t = r["totales"]
    html(ui.encabezado(
        "Alertas", f"<b>{ui.dinero_corto(t['oportunidad_usd'])}</b> en ventas posibles",
        f"{t['clientes']} clientes tienen {t['unidades']:,} unidades instaladas de {t['piezas']} piezas no activas. "
        f"{t['sin_reemplazo']} no tienen reemplazo: ahí el riesgo es perder al cliente.",
        "Base instalada de ejemplo con clientes ficticios"))
    solicitudes = estado.solicitudes()
    if solicitudes:
        html(ui.entrantes(solicitudes))
    grupos = {"Todas": r["alertas"], "Con reemplazo": [a for a in r["alertas"] if a["rec"]],
              "Sin reemplazo": [a for a in r["alertas"] if not a["rec"]]}
    nuevas = [a for a in r["alertas"] if a["nuevo"]]
    if nuevas:
        grupos = {"Nuevas": nuevas, **grupos}
    vista = _vista("alertas", list(grupos), lambda g: f"{g} · {len(grupos[g])}")
    mayor = max((a["oportunidad_usd"] for a in r["alertas"]), default=0)
    with st.container(key="panel_alertas"):
        for a in grupos[vista]:
            with st.container(key=f"alerta_{a['pn']}"):
                c1, c2 = st.columns([6, 1], vertical_alignment="center")
                with c1:
                    html(ui.fila_alerta(a, mayor))
                with c2.container(key=f"acc_{a['pn']}"):
                    if st.button("Correo", key=f"correo_{a['pn']}", icon=":material/mail:", width="stretch"):
                        _correos(a)
                    if a["rec"]:
                        lineas = [{"pn": l["pn"], "descripcion": m.productos[l["pn"]]["descripcion"], "unidades": l["unidades"],
                                   "precio_usd": l["precio_usd"]} for l in a["plan"]["lineas"]]
                        st.download_button("Paquete", paquete.documento(lineas, [{"original": a["original"], "rec": a["rec"]}]),
                                           file_name=f"paquete_{a['pn']}.html", mime="text/html", icon=":material/download:",
                                           key=f"paq_alerta_{a['pn']}", width="stretch")


def _bloques_mapa(df: pd.DataFrame) -> list[dict]:
    """Por categoría: las piezas no activas, los activos que sirven y los enlaces con su grado. Lo que no tiene salida, al final."""
    productos = estado.motor().productos
    categorias: dict[str, list[dict]] = {}
    for p in _no_activos():
        categorias.setdefault(p["categoria"], []).append(p)
    bloques = []
    for categoria, origenes in categorias.items():
        filas = df[df["original"].isin([p["pn"] for p in origenes])]
        utiles = filas[filas["grado"] != "X"].sort_values("rango")
        destinos = list(dict.fromkeys(utiles["candidato"]))
        posicion = {p["pn"]: i for i, p in enumerate(origenes)}
        bloques.append({
            "categoria": taxonomia.CATEGORIAS_ES.get(categoria, categoria),
            "origenes": origenes,
            "destinos": [productos[pn] for pn in destinos],
            "enlaces": [{"o": posicion[c["original"]], "d": destinos.index(c["candidato"]), "grado": c["grado"],
                         "mejor": c["rango"] == 1, "fabricante": bool(c["recomendado_por_fabricante"])}
                        for _, c in utiles.iterrows()],
            "descartados": [pn for pn in dict.fromkeys(filas["candidato"]) if pn not in destinos],
        })
    return sorted(bloques, key=lambda b: (not b["destinos"], -len(b["enlaces"])))


def matriz():
    df = estado.matriz()
    no_activos = _no_activos()
    comparadas = df[df["original"].isin([p["pn"] for p in no_activos])]
    piezas = comparadas[comparadas["grado"] != "X"]["original"].nunique()
    html(ui.encabezado(
        "Matriz", f"<b>{piezas} de {len(no_activos)}</b> piezas tienen salida",
        f"Cada pieza no activa contra todos los productos activos de su categoría: {len(comparadas)} comparaciones que se "
        "calculan una vez en el pipeline y el asistente sólo consulta."))
    if _vista("matriz", ["Mapa", "Tabla completa"]) == "Mapa":
        html(ui.leyenda_mapa() + ui.mapa(_bloques_mapa(df)))
        return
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
    # Un mismo producto puede ser el mejor sustituto de varias piezas: su inventario se cuenta una vez.
    valor_util = sum({f["sustituto"]: f["valor"] for f in filas if f["sustituto"]}.values())
    html(ui.encabezado(
        "Panorama", f"<b>{ui.dinero_corto(valor_util)}</b> listos para reemplazar lo obsoleto",
        f"Inventario activo que sirve de sustituto, de {ui.dinero_corto(valor_activo)} en {len(activos)} productos. "
        f"{len(filas) - len(sin)} de {len(filas)} piezas no activas tienen salida; este es el grado de su mejor sustituto:")
         + ui.barra_grados(Counter(f["grado"] for f in filas))
         + ui.lista_inventario(sorted(filas, key=lambda f: -f["valor"])))
    compras = ", ".join(f"<b>{ui.e(f['pn'])}</b> ({ui.e(taxonomia.CATEGORIAS_ES.get(f['categoria'], f['categoria']))})" for f in sin)
    ventas = ", ".join(f"<b>{ui.e(f['pn'])}</b> ({f['stock']:,} uds)" for f in nrnd)
    html(ui.pendientes(
        f"{compras} no tienen un producto activo que cumpla la misma función." if sin else "",
        f"Stock NRND sin precio: {ventas}. Conviene cotizarlo a clientes con equipos instalados antes de que pierda valor."
        if nrnd else ""))

    html(ui.seccion("Calidad de los datos", "Lo que encontró el pipeline al cruzar catálogo y datasheets. Ante una "
                                            "contradicción se usa el valor conservador y se avisa en la respuesta."))
    tipos = Counter(q["tipo"] for q in base["calidad"])
    if tipos:
        tipo = _vista("calidad", [t for t, _ in tipos.most_common()],
                      lambda t: f"{ui.TIPO_CALIDAD.get(t, t)} · {tipos[t]}")
        html(ui.lista_calidad([q for q in base["calidad"] if q["tipo"] == tipo]))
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
    archivo_eval = RAIZ / "salida" / "evaluacion.json"
    resultado = json.loads(archivo_eval.read_text(encoding="utf-8")) if archivo_eval.exists() else None
    if resultado:
        sistema, rag = resultado["sistema_mismos_casos_que_baseline"], resultado["baseline_rag_ingenuo"]
        html(ui.encabezado(
            "Evaluación", f"<b>{sistema['acierto_top1']:.0f}%</b> de acierto contra {rag['acierto_top1']:.1f}% de un RAG",
            f"{len(resultado['detalle_baseline'])} consultas comparadas con un RAG ingenuo, que recomienda el primer producto activo de "
            f"los fragmentos más parecidos. El sistema se prueba en {resultado['casos']} casos en total.")
             + ui.datos([(f"{resultado['sistema']['verificador_ok']:.0f}%", "pasan el verificador"),
                         (f"{resultado['latencia_ms']['p50']} ms", "latencia típica"),
                         (f"{resultado['latencia_ms']['max']} ms", "latencia máxima")])
             + '<div class="dos">'
             + ui.comparacion([("Acierto top-1", sistema["acierto_top1"], rag["acierto_top1"]),
                               ("Sin recomendaciones que no cumplen", sistema["sin_prohibidos"], rag["sin_prohibidos"]),
                               ("Sólo productos activos", sistema["solo_activos"], rag["solo_activos"])], AZUL, GRIS)
             + ui.fracciones("Aciertos por tipo de consulta",
                             [(GRUPOS_EVAL.get(k, k), v) for k, v in resultado["por_grupo"].items()])
             + "</div>")
    else:
        html(ui.encabezado("Evaluación", "Todavía no hay resultados", "Corre la evaluación para compararla contra el RAG ingenuo."))
    with st.container(key="correr", horizontal_alignment="center"):
        correr = st.button("Correr evaluación", icon=":material/play_arrow:")
    if correr:
        spec = importlib.util.spec_from_file_location("evaluar", RAIZ / "eval" / "evaluar.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        resultado = modulo.correr(usar_llm=False)
        archivo_eval.parent.mkdir(exist_ok=True)
        archivo_eval.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
        st.rerun()
    if resultado:
        with st.expander("Detalle por consulta"):
            st.dataframe(pd.DataFrame(resultado["detalle"])[["id", "grupo", "pregunta", "esperado", "obtenido", "tipo",
                                                             "acierto_top1", "sin_prohibidos", "verificador_ok"]],
                         width="stretch", hide_index=True)


def catalogo():
    base = estado.motor().base
    productos = base["productos"]
    activos = sum(p["status"] == "ACTIVE" for p in productos.values())
    html(ui.encabezado(
        "Catálogo", f"<b>{len(productos)}</b> productos, cada dato con su evidencia",
        f"{activos} activos y {len(productos) - activos} no activos. Las specs salen de los datasheets, con el texto exacto "
        "de donde se extrajo cada valor."))
    opciones = sorted(productos, key=lambda pn: (productos[pn]["categoria"], pn))
    mas_completo = max(opciones, key=lambda x: productos[x]["features"].get("completitud_specs") or 0)
    with st.container(key="selector"):
        pn = st.selectbox("Producto", opciones, index=opciones.index(mas_completo), label_visibility="collapsed",
                          format_func=lambda x: f"{x} · {productos[x]['descripcion']}")
    p = productos[pn]
    specs = []
    for attr in taxonomia.atributos(p["categoria"]):
        s = p["specs"].get(attr.clave)
        if s:
            specs.append({"etiqueta": attr.etiqueta, "valor": formatear(s["valor"], attr.unidad),
                          "seccion": s["seccion"] or s["fuente"], "evidencia": s["evidencia"]})
    html(ui.ficha_tecnica(p, taxonomia.CATEGORIAS_ES.get(p["categoria"]), specs))
    with st.expander("Fragmentos indexados para búsqueda"):
        for c in base["chunks"]:
            if c["pn"] == pn:
                st.code(c["texto"], language=None, wrap_lines=True)
