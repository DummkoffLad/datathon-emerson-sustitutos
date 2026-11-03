# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Ingesta: esquema, volumen y PDFs
# MAGIC Crea el esquema y el volumen de Unity Catalog y verifica que estén los PDFs.
# MAGIC
# MAGIC Los PDFs se suben al volumen con la CLI (es lo que haría el ERP o el área de producto):
# MAGIC
# MAGIC ```
# MAGIC databricks fs cp -r --overwrite datos/pdfs dbfs:/Volumes/workspace/emerson_sustitutos/pdfs
# MAGIC ```
# MAGIC
# MAGIC Si el volumen está vacío, se intenta copiarlos desde los archivos del bundle.

# COMMAND ----------

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("esquema", "emerson_sustitutos")
dbutils.widgets.text("volumen", "pdfs")
catalogo = dbutils.widgets.get("catalogo")
esquema = dbutils.widgets.get("esquema")
volumen = dbutils.widgets.get("volumen")

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalogo}.{esquema}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {catalogo}.{esquema}.{volumen}")

# COMMAND ----------

import os
import shutil

destino = f"/Volumes/{catalogo}/{esquema}/{volumen}"
pdfs = [n for n in os.listdir(destino) if n.lower().endswith(".pdf")]
if len(pdfs) < 33:
    # Respaldo: el notebook vive en <bundle>/files/databricks/notebooks y los PDFs en <bundle>/files/datos/pdfs.
    origen = os.path.abspath(os.path.join(os.getcwd(), "..", "..", "datos", "pdfs"))
    for nombre in sorted(os.listdir(origen)):
        if nombre.lower().endswith(".pdf") and nombre not in pdfs:
            shutil.copyfile(os.path.join(origen, nombre), os.path.join(destino, nombre))
    pdfs = [n for n in os.listdir(destino) if n.lower().endswith(".pdf")]
print(f"{len(pdfs)} PDFs en {destino}")
assert len(pdfs) >= 33, "Faltan PDFs: súbelos al volumen con 'databricks fs cp' (ver arriba)"
display(dbutils.fs.ls(destino))
