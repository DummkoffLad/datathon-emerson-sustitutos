"""Construcción completa de la base de conocimiento a partir de la carpeta de PDFs."""

from __future__ import annotations

from pathlib import Path

from . import catalogo, compatibilidad, datasheets, enriquecer, indice, pdfs

# Altas y cambios de precio/stock que llegarían del ERP, sin tocar el PDF del catálogo.
ARCHIVO_ACTUALIZACION = "actualizacion_catalogo.csv"


def construir_base(carpeta_pdfs: str | Path) -> dict:
    carpeta = Path(carpeta_pdfs)
    datos = pdfs.leer_carpeta(carpeta)
    filas = catalogo.parsear_catalogo(datos["catalogo"])
    bitacora = []
    if (carpeta / ARCHIVO_ACTUALIZACION).exists():
        filas, bitacora = catalogo.aplicar_actualizacion(
            filas, catalogo.leer_actualizacion(carpeta / ARCHIVO_ACTUALIZACION))
    hojas = [datasheets.parsear_datasheet(archivo, paginas) for archivo, paginas in datos["datasheets"].items()]
    base = enriquecer.construir(filas, hojas)
    base["chunks"] = indice.construir_chunks(base["productos"])
    base["matriz"] = compatibilidad.matriz(base["productos"], base["relaciones"])
    base["documentos"] = len(hojas) + 1
    base["actualizacion_catalogo"] = bitacora
    return base
