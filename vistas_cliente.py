"""Vista del cliente: buscar una pieza, revisar una lista completa, armar la cotización y preguntar al asistente."""

from __future__ import annotations

import io
import re

import pandas as pd
import streamlit as st

import estado
import ui
from estado import html
from motor import lista, paquete, taxonomia

FRECUENTES = ["A100", "Intel E810", "MPU-6050", "NI USB-6001", "SAMD21", "WD SN860"]
PREGUNTAS = [
    ("Usábamos la Intel E810 y ya no la encuentro",
     "Necesito una tarjeta de red 100 Gigabit Ethernet con soporte RDMA y offload de IPsec. "
     "Usábamos la Intel E810 pero ya no la encuentro. ¿Qué alternativa me recomiendan?"),
    ("¿Con qué reemplazo el MPU-6050?", "Se nos acabó el MPU-6050, ¿con qué lo reemplazo?"),
    ("DAQ USB de 16 bits con 32 canales o más", "Busco un DAQ USB de 16 bits con al menos 32 canales"),
    ("Reemplazo del SAMD21 que tenga DAC", "reemplazo para SAMD21, necesito que tenga DAC"),
    ("Sustituto de la NI USB-6001", "Necesitamos sustituir la NI USB-6001"),
    ("Microcontrolador con WiFi", "Necesito un microcontrolador con WiFi"),
]


def _cantidad(resp: dict) -> int:
    return int(resp["intencion"].get("cantidad") or 1)


def _paquete_de(rec: dict, unidades: int, original: dict | None) -> str:
    lineas = [{"pn": rec["pn"], "descripcion": rec["descripcion"], "unidades": unidades, "precio_usd": rec["precio_usd"]}]
    migraciones = []
    if original and original["status"] != "ACTIVE" and rec.get("items"):
        migraciones.append({"original": paquete._con_datasheet(estado.motor(), original["pn"]), "rec": rec})
    return paquete.documento(lineas, migraciones)


def _acciones(rec: dict, unidades: int, original: dict | None, clave: str):
    c1, c2, c3 = st.columns([1.1, 2, 2], vertical_alignment="bottom")
    stock = rec.get("stock") or 0
    n = c1.number_input("Cantidad", min_value=1, value=max(1, min(unidades, stock)) if stock else unidades,
                        max_value=stock if stock >= 1 else None, step=1, key=f"cant_{clave}")
    if stock and unidades > stock:
        c1.caption(f"Pediste {unidades:,}; hay {stock:,} en stock.")
    reemplaza = original["pn"] if original and original["status"] != "ACTIVE" else None
    if c2.button("Agregar a mi cotización", type="primary", icon=":material/add_shopping_cart:",
                 key=f"add_{clave}", width="stretch"):
        estado.agregar(rec["pn"], n, reemplaza)
    c3.download_button("Paquete de migración" if reemplaza else "Cotización", _paquete_de(rec, n, original),
                       file_name=f"paquete_{rec['pn']}.html", mime="text/html", icon=":material/download:",
                       key=f"paq_{clave}", width="stretch")


def _alternativas(recs: list[dict], unidades: int, original: dict | None, clave: str):
    if not recs:
        return
    html('<div class="eyebrow" style="margin:20px 2px 0">Otras opciones</div>')
    reemplaza = original["pn"] if original and original["status"] != "ACTIVE" else None
    for r in recs:
        c1, c2 = st.columns([6, 1.2], vertical_alignment="center")
        with c1:
            html(ui.fila_alternativa(r))
        if c2.button("Agregar", key=f"alt_{clave}_{r['pn']}", icon=":material/add:", width="stretch"):
            estado.agregar(r["pn"], unidades, reemplaza)


def _avisos_cliente(resp: dict) -> str:
    # El aviso de stock NRND ya va en la ficha del producto buscado.
    return "".join(ui.aviso(a) for a in resp["avisos"] if not a.startswith("Todavía hay"))


def resultado(resp: dict, clave: str):
    t, o, recs = resp["tipo"], resp["original"], resp["recomendaciones"]
    unidades = _cantidad(resp)
    cat = taxonomia.CATEGORIAS_ES.get(resp["intencion"]["categoria"], resp["intencion"]["categoria"])

    if t == "fuera_de_alcance":
        html(ui.vacio("No encontramos esa pieza",
                      "Revisa el número de parte o descríbela con otras palabras, por ejemplo «tarjeta de red de 100 Gb»."))
        html(_avisos_cliente(resp))
        return

    if t in ("sustitucion", "sustituto_con_cambios", "comparacion"):
        if o["status"] != "ACTIVE":
            siguiente = ("Lo más cercano que tenemos (requiere cambios)" if t == "sustituto_con_cambios"
                         else "Te recomendamos este reemplazo")
            html(ui.ficha_obsoleto(o) + f'<div class="then">{siguiente}</div>')
        else:
            html(ui.linea_original(o))
        html(ui.tarjeta_recomendacion(recs[0], o, None, "Reemplazo recomendado" if o["status"] != "ACTIVE" else "Comparación"))
        _acciones(recs[0], unidades, o, clave)
        _alternativas(recs[1:], unidades, o, clave)
    elif t == "sin_sustituto":
        siguiente = (resp.get("siguiente_paso") or "").replace("Buscar con abastecimiento un producto", "Un producto")
        html(ui.ficha_obsoleto(o) + ui.tarjeta_sin_resultado(
            "No tenemos un reemplazo directo",
            "Ningún producto del catálogo cumple la misma función, y no queremos venderte algo que no sirva. "
            "Un asesor puede conseguirte un equivalente.", None,
            ('<div class="note opp"><b>Lo que debe cumplir el reemplazo:</b> '
             + ui.e(siguiente.removeprefix("Un producto de ")) + "</div>") if siguiente else "",
            etiqueta="Sin reemplazo"))
        if st.button("Quiero que un asesor me consiga uno", type="primary", icon=":material/support_agent:",
                     key=f"asesor_{clave}"):
            estado.pedir_asesor("Sin reemplazo", o["pn"], f"Conseguir equivalente de {o['descripcion']}")
    elif t == "producto_activo":
        html(ui.tarjeta_activo(o, None))
        _acciones(o, unidades, None, clave)
        if recs:
            html(ui.aviso(f"Pediste {unidades:,} y hay {o['stock']:,} en stock. Estas opciones compatibles cubren el resto.", "warn"))
            _alternativas(recs, unidades, None, clave)
    elif t == "busqueda":
        html(f'<div class="then">{len(recs)} {"opción disponible" if len(recs) == 1 else "opciones disponibles"} en {ui.e(cat)}</div>')
        html(ui.tarjeta_recomendacion(recs[0], None, None, "Mejor opción"))
        _acciones(recs[0], unidades, None, clave)
        _alternativas(recs[1:], unidades, None, clave)
    elif t == "busqueda_sin_resultado":
        html(ui.tarjeta_sin_resultado(
            f"Ningún producto de {cat} cumple todo lo que pides", "Si puedes flexibilizar un requisito, esto es lo más cercano.",
            None, ui.tabla_faltantes(resp["descartados"]), etiqueta="Sin coincidencia"))
        if st.button("Quiero que un asesor me ayude", type="primary", icon=":material/support_agent:", key=f"asesor_{clave}"):
            estado.pedir_asesor("Búsqueda sin resultado", None, resp["pregunta"])

    html(_avisos_cliente(resp) + ui.pie(resp, cliente=True))
    with st.expander("Por qué lo recomendamos"):
        html(ui.detalles(resp, cliente=True))
        if recs and o and recs[0].get("items"):
            html('<div class="eyebrow" style="margin:16px 0 4px">Todas las especificaciones</div>'
                 + ui.tabla_comparacion(recs[0], o, solo_diferencias=False))


# ---------------------------------------------------------------- páginas
def _necesita_agente(resp: dict) -> bool:
    """El asistente entra solo cuando el motor no encontró la pieza o la pregunta mezcla piezas de distinto tipo."""
    if not estado.agente_disponible():
        return False
    productos = estado.motor().productos
    categorias = {productos[pn]["categoria"] for pn in resp["intencion"]["pns"]}
    return resp["tipo"] == "fuera_de_alcance" or len(categorias) > 1


def _consultar(texto: str, archivo=None) -> dict:
    if archivo is not None:
        try:
            df = lista.leer_tabla(archivo.name, archivo.getvalue())
        except Exception as error:  # archivo dañado o con otro formato
            return {"pregunta": f"📎 {archivo.name}", "error": f"No pude leer el archivo: {error}"}
        return {"pregunta": f"📎 {archivo.name}", "reporte": lista.analizar(estado.motor(), lista.normalizar(df))}
    resp = estado.motor().responder(texto, usar_llm=estado.usar_llm())
    if _necesita_agente(resp):
        historial = st.session_state.setdefault("historial_busqueda", [])
        agente = estado.agente().responder(texto, historial=historial)
        historial += [{"role": "user", "content": texto}, {"role": "assistant", "content": agente["respuesta"][:1500]}]
        return {"pregunta": texto, "resp": agente["resp_motor"], "agente": agente}
    return {"pregunta": texto, "resp": resp}


def buscar():
    """Una sola barra, como un buscador: número de parte, descripción o un archivo con la lista de piezas."""
    mensajes = st.session_state.setdefault("busquedas", [])
    if mensajes:
        _, c2 = st.columns([3, 1])
        if c2.button("Nueva búsqueda", icon=":material/add:", width="stretch"):
            st.session_state["busquedas"], st.session_state["historial_busqueda"] = [], []
            st.session_state.pop("frecuentes", None)  # si no, la última píldora se vuelve a buscar sola
            st.rerun()
    else:
        html('<div class="search-hero"><h1>Encuentra tu pieza o su reemplazo</h1>'
             '<p>Escribe el número de parte o descríbela. Si tienes muchas, adjunta tu lista '
             '(Excel o CSV) con el +.</p></div>')
    for i, msg in enumerate(mensajes):
        html(ui.pregunta(msg["pregunta"]))
        if msg.get("error"):
            st.error(msg["error"])
        elif msg.get("reporte"):
            _reporte_lista(msg["reporte"], f"b{i}")
        else:
            _respuesta_agente(msg.get("agente"))
            if msg["resp"] is not None:
                resultado(msg["resp"], f"b{i}")
    with st.container(key="barra"):  # en un contenedor la barra queda en línea, bajo el saludo, en vez de fija abajo
        entrada = st.chat_input("Número de parte o descripción… o adjunta tu lista", accept_file=True,
                                file_type=["csv", "xlsx", "xls"])
    pendiente = None
    if not mensajes:
        elegida = st.pills("Búsquedas frecuentes", FRECUENTES + ["Lista de ejemplo"], key="frecuentes",
                           label_visibility="collapsed")
        pendiente = elegida
    if entrada:
        texto = (entrada.text or "").strip()
        archivo = entrada.files[0] if entrada.files else None
        if texto or archivo:
            html(ui.BUSCANDO)
            with st.spinner("Buscando en el catálogo…"):
                mensajes.append(_consultar(texto, archivo))
            st.rerun()
    elif pendiente == "Lista de ejemplo":
        df = pd.read_csv(io.StringIO(lista.EJEMPLO))
        mensajes.append({"pregunta": "📎 lista de ejemplo", "reporte": lista.analizar(estado.motor(), lista.normalizar(df))})
        st.rerun()
    elif pendiente:
        html(ui.BUSCANDO)
        with st.spinner("Buscando en el catálogo…"):
            mensajes.append(_consultar(pendiente))
        st.rerun()


def mi_lista():
    html('<div class="page-title">Revisa toda tu lista de piezas</div>'
         '<div class="page-sub">Sube la lista de piezas de tu planta o equipo (Excel o CSV) o pégala. Te decimos cuáles '
         'están en riesgo, con qué reemplazarlas y cuánto cuesta migrar.</div>')
    c1, c2 = st.columns(2, gap="medium")
    archivo = c1.file_uploader("Sube tu lista", type=["csv", "xlsx", "xls"],
                               help="Una columna con el número de parte y, opcional, otra con la cantidad.")
    texto = c2.text_area("O pégala aquí", placeholder="A100, 8\nIntel E810, 8\nMPU-6050, 120", height=120)
    b1, b2, _ = st.columns([1.2, 1.4, 3])
    revisar = b1.button("Revisar lista", type="primary", icon=":material/fact_check:", width="stretch")
    ejemplo = b2.button("Usar lista de ejemplo", icon=":material/description:", width="stretch")
    df = None
    if ejemplo:
        df = pd.read_csv(io.StringIO(lista.EJEMPLO))
    elif revisar:
        if archivo is not None:
            try:
                df = lista.leer_tabla(archivo.name, archivo.getvalue())
            except Exception as error:  # archivo dañado o con otro formato
                st.error(f"No pude leer el archivo: {error}")
        elif texto.strip():
            df = lista.leer_texto(texto)
        else:
            st.warning("Sube un archivo o pega tu lista primero.")
    if df is not None:
        st.session_state["reporte_lista"] = lista.analizar(estado.motor(), lista.normalizar(df))

    rep = st.session_state.get("reporte_lista")
    if rep:
        _reporte_lista(rep, "pagina")


def _reporte_lista(rep: dict, clave: str):
    """Semáforo, costo y descargas de una lista de piezas (página Mi lista y archivo adjunto en la barra)."""
    t = rep["totales"]
    html(ui.kpis([
        ("Piezas revisadas", str(t["piezas"]), f"{t['no_encontradas']} no encontradas" if t["no_encontradas"] else "todas encontradas", ""),
        ("En riesgo", str(t["en_riesgo"]), "ya no se fabrican", ""),
        ("Sin reemplazo", str(t["sin_reemplazo"]), "un asesor las consigue", ""),
        ("Costo del pedido", ui.dinero_corto(t["costo_usd"]),
         f"faltan {t['unidades_pendientes']:,} uds" if t["unidades_pendientes"] else "todo con stock", ""),
    ]) + ui.tabla_lista(rep))

    lineas, migraciones, pendientes = [], [], []
    for r in rep["filas"]:
        for l in (r["plan"] or {}).get("lineas", []):
            lineas.append({"pn": l["pn"], "descripcion": estado.motor().productos[l["pn"]]["descripcion"],
                           "unidades": l["unidades"], "precio_usd": l["precio_usd"],
                           "reemplaza": r["pn"] if r["status"] != "ACTIVE" else None})
        if r["sustituto"]:
            migraciones.append({"original": paquete._con_datasheet(estado.motor(), r["pn"]), "rec": r["sustituto"]})
        if r["estado"] in ("sin", "no_encontrado"):
            pendientes.append({"pn": r["pn"] or r["texto"], "descripcion": r["descripcion"] or "",
                               "motivo": ui.ESTADO_LISTA[r["estado"]][0].lower()})
    c1, c2, c3, _ = st.columns([1.6, 1.4, 1.6, 1.4])
    if c1.button("Agregar todo a mi cotización", type="primary", icon=":material/add_shopping_cart:", width="stretch",
                 key=f"lista_add_{clave}"):
        for l in lineas:
            estado.agregar(l["pn"], l["unidades"], l["reemplaza"], avisar=False, sumar=True)
        st.toast(f"{len(lineas)} partidas agregadas a tu cotización", icon=":material/check:")
    excel = io.BytesIO()
    lista.a_tabla(rep).to_excel(excel, index=False)
    c2.download_button("Reporte en Excel", excel.getvalue(), file_name="reporte_obsolescencia.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/table_view:", width="stretch",
                       key=f"lista_xls_{clave}")
    if lineas:
        c3.download_button("Paquete de migración", paquete.documento(lineas, migraciones, pendientes=pendientes),
                           file_name="paquete_migracion.html", mime="text/html", icon=":material/download:", width="stretch",
                           key=f"lista_paq_{clave}")


def mi_cotizacion():
    items = estado.carrito()
    html('<div class="page-title">Mi cotización</div>'
         '<div class="page-sub">Precios y stock del catálogo 2026. Descarga el paquete con la guía de validación '
         'o mándalo a un asesor.</div>')
    if not items:
        html(ui.vacio("Tu cotización está vacía", "Busca una pieza y agrégala desde su ficha."))
        st.page_link(estado.PAGINAS["buscar"], label="Buscar una pieza", icon=":material/search:")
        return
    productos = estado.motor().productos
    total = 0.0
    for item in list(items):
        p = productos[item["pn"]]
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([5, 1.3, 1.4, 1], vertical_alignment="center")
            with c1:
                html(ui.item_carrito(p, item))
            tope = p["stock"] or None
            item["unidades"] = int(c2.number_input("Cantidad", min_value=1, max_value=tope,
                                                   value=min(item["unidades"], tope or item["unidades"]), step=1,
                                                   key=f"carrito_{item['pn']}", label_visibility="collapsed"))
            subtotal = (p["precio_usd"] or 0) * item["unidades"]
            total += subtotal
            aviso = (f"<small class='muted'>sólo hay {p['stock']:,} en stock</small>"
                     if item["unidades"] > (p["stock"] or 0) else "")
            with c3:
                html(f"<div style='text-align:right;font-weight:650'>{ui.dinero(subtotal)}{aviso}</div>")
            if c4.button("Quitar", icon=":material/delete:", key=f"quitar_{item['pn']}", help="Quitar de la cotización"):
                estado.quitar(item["pn"])
                st.rerun()
    html(ui.total("Total estimado (USD, sin impuestos)", ui.dinero(total)))
    empresa = st.text_input("Empresa", placeholder="Nombre de tu empresa (aparece en el paquete)")
    lineas = [{"pn": i["pn"], "descripcion": productos[i["pn"]]["descripcion"], "unidades": i["unidades"],
               "precio_usd": productos[i["pn"]]["precio_usd"]} for i in items]
    migraciones = []
    for i in items:
        if i.get("reemplaza"):
            rec = paquete.recomendacion_para(estado.motor(), i["reemplaza"], i["pn"], i["unidades"])
            if rec:
                migraciones.append({"original": paquete._con_datasheet(estado.motor(), i["reemplaza"]), "rec": rec})
    c1, c2, _ = st.columns([1.5, 1.5, 3])
    c1.download_button("Paquete de migración", paquete.documento(lineas, migraciones, cliente=empresa or None),
                       file_name="paquete_migracion.html", mime="text/html", icon=":material/download:",
                       type="primary", width="stretch")
    if c2.button("Enviar a un asesor", icon=":material/send:", width="stretch"):
        estado.pedir_asesor("Cotización", None, f"{empresa or 'Cliente sin nombre'}: {len(items)} partidas, "
                                                f"total ${total:,.2f}")


def _respuesta_agente(agente: dict | None):
    """Texto del agente (LLM + herramientas del motor) arriba de las tarjetas del motor."""
    if not agente:
        return
    if agente["fuente"] == "agente":
        st.markdown(re.sub(r"\n*\**RECOMENDACI[OÓ]N:.*$", "", agente["respuesta"].strip(), flags=re.I | re.S))
    else:
        st.caption("La respuesta del agente no pasó el verificador; se muestra la del motor.")
    with st.expander("Cómo llegó a la respuesta"):
        pasos = [f"{n}. `{t['herramienta']}` {t['args']}" for n, t in enumerate(agente["traza"], 1)]
        st.markdown("\n".join(pasos) or "Sin llamadas a herramientas.")
        fallas = [c["check"] for c in agente["verificacion"]["checks"] if not c["ok"]]
        st.caption("Verificador: " + ("aprobó la respuesta" if not fallas else "rechazó: " + "; ".join(fallas)))


def asistente():
    mensajes = st.session_state.setdefault("mensajes", [])
    st.session_state.setdefault("contexto", None)
    if mensajes:
        _, c2 = st.columns([3, 1])
        if c2.button("Nueva conversación", icon=":material/add:", width="stretch"):
            st.session_state["mensajes"], st.session_state["contexto"], st.session_state["historial"] = [], None, []
            st.rerun()
    else:
        html('<div class="hero-empty"><h1>¿No sabes el número de parte?</h1>'
             '<p>Describe lo que necesitas o lo que usabas. El asistente busca en el catálogo y te explica qué cambia.</p></div>')
    for i, msg in enumerate(mensajes):
        html(ui.pregunta(msg["pregunta"]))
        _respuesta_agente(msg.get("agente"))
        if msg["resp"] is not None:
            resultado(msg["resp"], f"chat{i}")
    pregunta = st.chat_input("Describe la pieza que necesitas")
    if not mensajes:
        with st.container(key="sugerencias"):
            for inicio in range(0, len(PREGUNTAS), 3):
                for columna, (i, (etiqueta, consulta)) in zip(
                        st.columns(3), enumerate(PREGUNTAS[inicio:inicio + 3], start=inicio)):
                    if columna.button(etiqueta, key=f"sug{i}", width="stretch"):
                        pregunta = consulta
    if pregunta:
        with st.spinner("Buscando en el catálogo…"):
            agente = None
            if estado.agente_disponible():
                historial = st.session_state.setdefault("historial", [])
                agente = estado.agente().responder(pregunta, historial=historial)
                resp = agente["resp_motor"]
                historial += [{"role": "user", "content": pregunta}, {"role": "assistant", "content": agente["respuesta"][:1500]}]
            else:
                resp = estado.motor().responder(pregunta, contexto=st.session_state["contexto"], usar_llm=estado.usar_llm())
        if resp is not None:
            st.session_state["contexto"] = resp["contexto"]
        mensajes.append({"pregunta": pregunta, "resp": resp, "agente": agente})
        st.rerun()
