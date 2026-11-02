"""Asistente de sustitución de hardware descontinuado (Streamlit).

    streamlit run app.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "src"))

import ui  # noqa: E402
from motor import llm, taxonomia  # noqa: E402
from motor.base import construir_base  # noqa: E402
from motor.compatibilidad import formatear  # noqa: E402
from motor.consulta import Motor  # noqa: E402
from motor.cotizacion import generar_html  # noqa: E402

CARPETA_PDFS = Path(os.getenv("PDFS_DIR", RAIZ / "datos" / "pdfs"))
GRUPOS_EVAL = {"sustitucion": "Sustitución", "variante": "Variantes del part number", "typo": "Errores de dedo",
               "idioma": "En inglés", "descriptiva": "Descripción sin PN", "restriccion": "Con restricciones",
               "cantidad": "Con cantidad", "sin_sustituto": "Sin sustituto", "activo": "Producto activo",
               "seguridad": "Seguridad"}
SUGERENCIAS = [
    ("Intel E810 descontinuada",
     "Necesito una tarjeta de red 100 Gigabit Ethernet con soporte RDMA y offload de IPsec. "
     "Usábamos la Intel E810 pero ya no la encuentro. ¿Qué alternativa me recomiendan?"),
    ("60 GPUs para reemplazar A100", "Necesito 60 GPUs para reemplazar las A100"),
    ("Se acabó el MPU-6050", "Se nos acabó el MPU-6050, ¿con qué lo reemplazo?"),
    ("Sustituto de la NI USB-6001", "Necesitamos sustituir la NI USB-6001"),
    ("DAQ USB de 16 bits, 32+ canales", "Busco un DAQ USB de 16 bits con al menos 32 canales"),
    ("SAMD21 con DAC", "reemplazo para SAMD21, necesito que tenga DAC"),
]

st.set_page_config(page_title="Sustitutos · Catálogo 2026", page_icon=":material/swap_horiz:", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)


def html(fragmento: str):
    st.markdown(ui.compacto(fragmento), unsafe_allow_html=True)


@st.cache_resource(show_spinner="Procesando los PDFs del catálogo…")
def cargar_motor(carpeta: str) -> Motor:
    return Motor(construir_base(carpeta))


# Fuente de datos: los PDFs del reto, o la copia con productos nuevos de la prueba de escalabilidad.
FUENTES = {"PDFs del reto (33)": CARPETA_PDFS}
CARPETA_DEMO = RAIZ / "demo_escalabilidad" / "pdfs"
if any(CARPETA_DEMO.glob("*.pdf")):
    FUENTES["Con productos nuevos (demo)"] = CARPETA_DEMO

# ---------------------------------------------------------------- barra lateral
with st.sidebar:
    html('<div class="brand"><div class="logo">S</div><div><div class="nm">Sustitutos</div>'
         '<div class="tg">Catálogo comercial 2026</div></div></div>')
    fuente = next(iter(FUENTES))
    if len(FUENTES) > 1:
        fuente = st.selectbox("Fuente de datos", list(FUENTES),
                              help="La demo agrega 2 datasheets y 2 filas del ERP sin cambiar código "
                                   "(python demo_escalabilidad/correr_demo.py).")

if st.session_state.get("fuente") != fuente:
    st.session_state["fuente"] = fuente
    st.session_state["mensajes"] = []
    st.session_state["contexto"] = None

motor = cargar_motor(str(FUENTES[fuente]))
base = motor.base
productos = base["productos"]
matriz = pd.DataFrame(base["matriz"])
no_activos = [p for p in productos.values() if p["status"] != "ACTIVE"]
mejor = matriz[matriz["rango"] == 1].set_index("original")["grado"].to_dict() if len(matriz) else {}
con_sustituto = sum(1 for p in no_activos if mejor.get(p["pn"]) in ("A", "B", "C"))

with st.sidebar:
    html(f'<div class="side-stats"><b>{len(productos)}</b> productos · <b>{len(no_activos)}</b> no activos<br>'
         f'<b>{con_sustituto}</b> con sustituto · <b>{sum(len(p["specs"]) for p in productos.values())}</b> specs</div>')
    if base.get("actualizacion_catalogo"):
        st.caption("Desde el ERP: " + ", ".join(f"{c['pn']} ({c['cambio']})" for c in base["actualizacion_catalogo"]))
    st.divider()
    usar_llm = st.toggle("Interpretar con LLM", value=llm.disponible(), disabled=not llm.disponible(),
                         help="La recomendación siempre la calcula el motor determinista. El LLM sólo interpreta "
                              "la pregunta y redacta un resumen que pasa por el verificador.")
    st.caption(f"Proveedor: {llm.proveedor()}" if llm.disponible() else "Sin credenciales: modo determinista")
    if st.button("Nueva conversación", icon=":material/add:", width="stretch"):
        st.session_state["mensajes"] = []
        st.session_state["contexto"] = None
        st.rerun()

st.session_state.setdefault("mensajes", [])
st.session_state.setdefault("contexto", None)


# ---------------------------------------------------------------- respuesta
def respuesta(resp: dict, clave: str):
    t, o, recs = resp["tipo"], resp["original"], resp["recomendaciones"]
    cantidad = resp["intencion"]["cantidad"]
    cat = taxonomia.CATEGORIAS_ES.get(resp["intencion"]["categoria"], resp["intencion"]["categoria"])
    partes = []
    if resp.get("resumen_llm"):
        partes.append(f'<div class="lead">{ui.e(resp["resumen_llm"])}</div>')

    if t == "fuera_de_alcance":
        partes.append(ui.tarjeta_info(
            "Eso queda fuera de lo que hago",
            "Busco sustitutos para piezas descontinuadas y reviso precio y stock del catálogo 2026: GPU, CPU, FPGA, "
            "memoria, red, microcontroladores, almacenamiento, potencia, sensores y DAQ."))
    elif t == "producto_activo":
        partes.append(ui.tarjeta_activo(o, cantidad))
        partes.append(ui.alternativas(recs, "Para completar el pedido"))
    elif t == "busqueda":
        partes.append(ui.tarjeta_recomendacion(recs[0], None, cantidad, f"Mejor opción · {cat}"))
        partes.append(ui.alternativas(recs[1:]))
    elif t == "busqueda_sin_resultado":
        partes.append(ui.tarjeta_sin_resultado(
            f"Ningún producto activo de {cat} cumple todo", "Si puedes flexibilizar un requisito, esto es lo más cercano.",
            None, ui.tabla_faltantes(resp["descartados"]), etiqueta="Sin coincidencia"))
    else:
        if o:
            partes.append(ui.linea_original(o))
        if t == "sin_sustituto":
            partes.append(ui.tarjeta_sin_resultado(
                "No hay sustituto compatible en el catálogo activo",
                "Ningún producto disponible cumple la misma función. Recomendar uno sería un error técnico.",
                resp.get("siguiente_paso")))
        elif recs:
            titulo = {"comparacion": "Comparación",
                      "sustituto_con_cambios": "Lo más cercano · requiere cambios"}.get(t, "Recomendación")
            partes.append(ui.tarjeta_recomendacion(recs[0], o, cantidad, titulo))
            partes.append(ui.alternativas(recs[1:]))

    plan = resp["plan_pedido"]
    if plan and plan["lineas"]:
        partes.append(ui.tabla_plan(plan))
    partes += [ui.aviso(a) for a in resp["avisos"]]
    if t != "fuera_de_alcance":
        partes.append(ui.pie(resp))
    html("".join(partes))
    if t == "fuera_de_alcance":
        return

    with st.expander("Detalles: fuentes, descartados y verificación"):
        html(ui.detalles(resp))
        if recs and o and recs[0].get("items"):
            html('<div class="eyebrow" style="margin:16px 0 4px">Todas las especificaciones</div>'
                 + ui.tabla_comparacion(recs[0], o, solo_diferencias=False))
    cotizacion = generar_html(resp) if t not in ("sin_sustituto", "busqueda_sin_resultado") else None
    if cotizacion:
        st.download_button("Cotización preliminar", cotizacion, file_name="cotizacion.html", mime="text/html",
                           key=f"cot{clave}", icon=":material/download:")


tab_chat, tab_matriz, tab_panorama, tab_eval, tab_catalogo = st.tabs(
    ["Asistente", "Matriz", "Panorama", "Evaluación", "Catálogo"])

# ---------------------------------------------------------------- asistente
with tab_chat:
    mensajes = st.session_state["mensajes"]
    if not mensajes:
        html('<div class="hero-empty"><h1>¿Qué pieza necesitas reemplazar?</h1>'
             '<p>Escribe el part number descontinuado o describe lo que necesitas. Cada respuesta trae grado de '
             'compatibilidad, precio, stock y la fuente en el PDF.</p></div>')
    for i, msg in enumerate(mensajes):
        html(ui.pregunta(msg["pregunta"]))
        respuesta(msg["resp"], str(i))
    pregunta = st.chat_input("Part number o descripción de la pieza")
    if not mensajes:
        with st.container(key="sugerencias"):
            for inicio in range(0, len(SUGERENCIAS), 3):
                for columna, (i, (etiqueta, consulta)) in zip(
                        st.columns(3), enumerate(SUGERENCIAS[inicio:inicio + 3], start=inicio)):
                    if columna.button(etiqueta, key=f"sug{i}", width="stretch"):
                        pregunta = consulta
    if pregunta:
        with st.spinner("Buscando sustitutos compatibles…"):
            resp = motor.responder(pregunta, contexto=st.session_state["contexto"], usar_llm=usar_llm)
        st.session_state["contexto"] = resp["contexto"]
        mensajes.append({"pregunta": pregunta, "resp": resp})
        st.rerun()

# ---------------------------------------------------------------- matriz
with tab_matriz:
    html('<div class="page-title">Matriz de sustitución</div>'
         '<div class="page-sub">Cada pieza no activa comparada contra todos los productos activos de su categoría. '
         'Se calcula una vez en el pipeline; el asistente sólo la consulta.</div>' + ui.leyenda_grados())
    filas_mx = []
    for p in no_activos:
        cands = matriz[(matriz["original"] == p["pn"]) & (matriz["grado"] != "X")].sort_values("rango")
        filas_mx.append({"pn": p["pn"], "desc": p["descripcion"], "status": p["status"], "candidatos": [
            {"pn": c["candidato"], "grado": c["grado"], "precio": c["precio_usd"], "fabricante": bool(c["recomendado_por_fabricante"])}
            for _, c in cands.iterrows()]})
    html(ui.lista_matriz(filas_mx))
    with st.expander("Tabla completa"):
        solo_no_activos = st.toggle("Sólo piezas no activas", value=True)
        vista = matriz[matriz["status_original"] != "ACTIVE"] if solo_no_activos else matriz
        st.dataframe(
            vista[["original", "status_original", "rango", "candidato", "grado", "score", "precio_usd", "stock",
                   "recomendado_por_fabricante", "perdidas", "a_validar"]],
            width="stretch", hide_index=True,
            column_config={"original": "Original", "status_original": "Estatus", "rango": "Rango",
                           "candidato": "Candidato", "grado": "Grado", "score": "Score",
                           "precio_usd": st.column_config.NumberColumn("Precio", format="$%.2f"),
                           "stock": "Stock", "recomendado_por_fabricante": st.column_config.CheckboxColumn("Fabricante"),
                           "perdidas": "Pierde", "a_validar": "A validar"})

# ---------------------------------------------------------------- panorama
with tab_panorama:
    activos = [p for p in productos.values() if p["status"] == "ACTIVE"]
    valor_activo = sum((p["precio_usd"] or 0) * (p["stock"] or 0) for p in activos)
    filas = []
    for p in no_activos:
        f = matriz[(matriz["original"] == p["pn"]) & (matriz["rango"] == 1)]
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

# ---------------------------------------------------------------- evaluación
with tab_eval:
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
    if archivo_eval.exists():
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
    else:
        st.info("Todavía no hay resultados. Presiona «Correr evaluación».")

# ---------------------------------------------------------------- catálogo
with tab_catalogo:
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
