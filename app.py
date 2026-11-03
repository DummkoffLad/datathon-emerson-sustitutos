"""Asistente de sustitución de hardware descontinuado (Streamlit).

    streamlit run app.py

Dos vistas: la del cliente (buscar pieza, revisar su lista, cotización, asistente) y la
interna de Emerson (alertas proactivas, matriz, panorama, evaluación, catálogo).
"""

from __future__ import annotations

import streamlit as st

import estado
import ui
import vistas_cliente as cliente
import vistas_emerson as emerson
from estado import RAIZ, html
from motor import llm

st.set_page_config(page_title="Sustitutos · Catálogo 2026", page_icon=":material/swap_horiz:", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown(ui.CSS, unsafe_allow_html=True)
st.logo(str(RAIZ / "assets" / "emerson.png"), size="large")

# ---------------------------------------------------------------- configuración de la demo
with st.sidebar:
    html('<div class="eyebrow" style="margin:8px 0 10px">Configuración de la demo</div>')
    fuentes = list(estado.FUENTES)
    if len(fuentes) > 1:
        elegida = st.selectbox("Fuente de datos", fuentes, index=fuentes.index(estado.fuente()),
                               help="La demo agrega 2 datasheets y 2 filas del ERP sin cambiar código "
                                    "(python demo_escalabilidad/correr_demo.py).")
        estado.cambiar_fuente(elegida)
    base = estado.motor().base
    productos = base["productos"]
    no_activos = [p for p in productos.values() if p["status"] != "ACTIVE"]
    con_sustituto = {f["original"] for f in base["matriz"] if f["rango"] == 1 and f["grado"] != "X"}
    html(f'<div class="side-stats"><b>{len(productos)}</b> productos · <b>{len(no_activos)}</b> no activos<br>'
         f'<b>{sum(1 for p in no_activos if p["pn"] in con_sustituto)}</b> con sustituto · '
         f'<b>{sum(len(p["specs"]) for p in productos.values())}</b> specs</div>')
    if base.get("actualizacion_catalogo"):
        st.caption("Desde el ERP: " + ", ".join(f"{c['pn']} ({c['cambio']})" for c in base["actualizacion_catalogo"]))
    if estado.VOLUMEN:
        st.caption(f"Leyendo {base['documentos']} PDFs de {estado.VOLUMEN}")
        if st.button("Recargar desde Unity Catalog", icon=":material/refresh:", width="stretch"):
            estado.recargar()
            st.rerun()
    st.divider()
    st.toggle("Versión final", key="version_final",
              help="El motor responde primero (instantáneo) y el LLM entra sólo cuando hace falta: interpreta lo "
                   "que las reglas no entienden y, si el motor no encontró la pieza o la pregunta es muy larga, "
                   "responde el agente. Sin resumen redactado: cada sustituto ya trae la explicación del motor.")
    final = estado.version_final()
    ayuda_resumen = ("Redacta un resumen que pasa por el verificador; agrega unos segundos a cada respuesta. "
                     "Lo que las reglas no entienden lo interpreta el LLM aunque esto esté apagado. "
                     "La recomendación siempre la calcula el motor determinista.")
    ayuda_agente = ("En el chat, el LLM decide qué herramientas del motor llamar (una por pieza, listas, "
                    "búsqueda en datasheets). La recomendación sigue siendo del motor y la respuesta pasa "
                    "por un verificador; si no pasa, responde el motor.")
    hay_agente = llm.proveedor() == "databricks" and llm.disponible()
    if final:  # fijos mientras manda la versión final (otra key porque es otro widget): sin resumen, con agente
        st.toggle("Resumen con LLM", value=False, disabled=True, key="resumir_final", help=ayuda_resumen)
    else:
        st.session_state.setdefault("resumir", False)
        st.toggle("Resumen con LLM", key="resumir", disabled=not llm.disponible(), help=ayuda_resumen)
    st.caption(f"Proveedor: {llm.proveedor()}" if llm.disponible() else "Sin credenciales: modo determinista")
    if hay_agente and final:
        st.toggle("Asistente agéntico", value=True, disabled=True, key="usar_agente_final", help=ayuda_agente)
    elif hay_agente:
        st.session_state.setdefault("usar_agente", True)
        st.toggle("Asistente agéntico", key="usar_agente", help=ayuda_agente)

# ---------------------------------------------------------------- navegación
n_carrito = len(estado.carrito())
estado.PAGINAS.update({
    "buscar": st.Page(cliente.buscar, title="Buscar pieza", icon=":material/search:", url_path="buscar", default=True),
    "cotizacion": st.Page(cliente.mi_cotizacion, title=f"Mi cotización ({n_carrito})" if n_carrito else "Mi cotización",
                          icon=":material/request_quote:", url_path="cotizacion"),
    "alertas": st.Page(emerson.alertas, title="Alertas", icon=":material/notifications_active:", url_path="alertas"),
    "matriz": st.Page(emerson.matriz, title="Matriz", icon=":material/account_tree:", url_path="matriz"),
    "panorama": st.Page(emerson.panorama, title="Panorama", icon=":material/inventory_2:", url_path="panorama"),
    "evaluacion": st.Page(emerson.evaluacion, title="Evaluación", icon=":material/analytics:", url_path="evaluacion"),
    "catalogo": st.Page(emerson.catalogo, title="Catálogo", icon=":material/menu_book:", url_path="catalogo"),
})
p = estado.PAGINAS
pagina = st.navigation({
    "": [p["buscar"], p["cotizacion"]],
    "Emerson interno": [p["alertas"], p["matriz"], p["panorama"], p["evaluacion"], p["catalogo"]],
}, position="top")
estado.registrar_pagina(pagina.url_path)
pagina.run()

st.markdown('<div class="legal">Prototipo del Datathon MICAI 2026, no es un sitio oficial de Emerson. '
            'Emerson y su logotipo son marcas de Emerson Electric Co.</div>', unsafe_allow_html=True)
