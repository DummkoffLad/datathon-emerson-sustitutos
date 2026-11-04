"""Estado compartido de la app: motor por fuente de datos, cotización del cliente y solicitudes."""

from __future__ import annotations

import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "src"))

import ui  # noqa: E402
from motor.base import construir_base  # noqa: E402
from motor.consulta import Motor  # noqa: E402

CARPETA_PDFS = Path(os.getenv("PDFS_DIR", RAIZ / "datos" / "pdfs"))
BASE_INSTALADA = RAIZ / "datos" / "clientes_demo.csv"
PAGINAS: dict = {}  # app.py registra aquí las páginas para los enlaces entre vistas
# En Databricks Apps los PDFs se leen del volumen de Unity Catalog (p. ej. /Volumes/workspace/emerson_sustitutos/pdfs).
VOLUMEN = os.getenv("PDFS_VOLUME", "").rstrip("/")
FUENTES = {"Unity Catalog (volumen)": VOLUMEN} if VOLUMEN else {"PDFs del reto (33)": CARPETA_PDFS}
CARPETA_DEMO = RAIZ / "demo_escalabilidad" / "pdfs"
if any(CARPETA_DEMO.glob("*.pdf")):
    FUENTES["Con productos nuevos (demo)"] = CARPETA_DEMO


def html(fragmento: str):
    st.markdown(ui.compacto(fragmento), unsafe_allow_html=True)


def _bajar_volumen(ruta: str) -> Path:
    """Copia los archivos del volumen a disco local con la API de archivos de Databricks."""
    from databricks.sdk import WorkspaceClient

    w = WorkspaceClient()
    destino = Path(tempfile.mkdtemp(prefix="pdfs_uc_"))
    archivos = [a for a in w.files.list_directory_contents(ruta) if not a.is_directory]

    def bajar(archivo):
        (destino / archivo.name).write_bytes(w.files.download(archivo.path).contents.read())

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(bajar, archivos))
    return destino


@st.cache_resource(show_spinner="Procesando los PDFs del catálogo…")
def _cargar_motor(carpeta: str) -> Motor:
    if carpeta.startswith("/Volumes/"):
        carpeta = str(_bajar_volumen(carpeta))
    return Motor(construir_base(carpeta))


def recargar():
    _cargar_motor.clear()


def fuente() -> str:
    return st.session_state.get("fuente", next(iter(FUENTES)))


def cambiar_fuente(nueva: str):
    if nueva != fuente():
        st.session_state["fuente"] = nueva
        for clave in ("busquedas", "historial_busqueda", "contexto_busqueda", "carrito"):
            st.session_state.pop(clave, None)


def motor() -> Motor:
    return _cargar_motor(str(FUENTES[fuente()]))


def matriz() -> pd.DataFrame:
    return pd.DataFrame(motor().base["matriz"])


def novedades() -> set[str]:
    return {c["pn"] for c in motor().base.get("actualizacion_catalogo") or [] if c["cambio"] == "alta"}


def resumir() -> bool:
    return bool(st.session_state.get("resumir", False))


def registrar_pagina(ruta: str):
    """Marca si esta corrida es la primera en la página (se acaba de entrar desde otra)."""
    st.session_state["recien_entrada"] = st.session_state.get("pagina_actual") != ruta
    st.session_state["pagina_actual"] = ruta


def version_final() -> bool:
    """Motor primero en todas las páginas; el LLM entra solo cuando la pregunta lo necesita."""
    return bool(st.session_state.get("version_final", False))


def agente_disponible() -> bool:
    """El chat usa el agente (LLM + herramientas del motor) con Foundation Model APIs de Databricks."""
    from motor import llm
    return (llm.proveedor() == "databricks" and llm.disponible()
            and (version_final() or st.session_state.get("usar_agente", True)))


@st.cache_resource(show_spinner=False)
def _cargar_agente(carpeta: str):
    from motor.agente import Agente
    return Agente(_cargar_motor(carpeta))


def agente():
    return _cargar_agente(str(FUENTES[fuente()]))


# ---------------------------------------------------------------- cotización del cliente
def carrito() -> list[dict]:
    return st.session_state.setdefault("carrito", [])


def agregar(pn: str, unidades: int, reemplaza: str | None = None, avisar: bool = True, sumar: bool = False):
    """Agrega a la cotización sin pasarse del stock: no se cotiza lo que no se puede surtir."""
    tope = motor().productos[pn]["stock"] or 0
    if int(unidades) < 1:  # ni cero ni negativos
        return
    if tope <= 0:
        st.toast(f"{pn} no tiene stock", icon=":material/block:")
        return
    for item in carrito():
        if item["pn"] == pn:
            pedidas = item["unidades"] + int(unidades) if sumar else int(unidades)
            item["reemplaza"] = reemplaza or item.get("reemplaza")
            break
    else:
        item, pedidas = {"pn": pn, "reemplaza": reemplaza}, int(unidades)
        carrito().append(item)
    item["unidades"] = min(pedidas, tope)
    if avisar:
        st.toast(f"{pn} agregado a tu cotización" + (f": solo hay {tope:,} en stock" if pedidas > tope else ""),
                 icon=":material/check:")


def quitar(pn: str):
    st.session_state["carrito"] = [i for i in carrito() if i["pn"] != pn]


# ---------------------------------------------------------------- solicitudes a un asesor
def solicitudes() -> list[dict]:
    return st.session_state.setdefault("solicitudes", [])


def pedir_asesor(tipo: str, pn: str | None, detalle: str):
    solicitudes().append({"tipo": tipo, "pn": pn, "detalle": detalle,
                          "hora": datetime.now().strftime("%H:%M")})
    st.toast("Listo: un asesor recibió tu solicitud", icon=":material/support_agent:")
