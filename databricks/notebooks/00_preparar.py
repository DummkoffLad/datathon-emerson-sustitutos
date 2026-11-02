# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Ingesta: esquema, volumen y carga de PDFs
# MAGIC Crea el esquema y el volumen de Unity Catalog y copia los 33 PDFs del bundle al volumen.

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

# El notebook vive en <bundle>/files/databricks/notebooks; los PDFs en <bundle>/files/datos/pdfs.
raiz = os.path.abspath(os.path.join(os.getcwd(), "..", ".."))
origen = os.path.join(raiz, "datos", "pdfs")
destino = f"/Volumes/{catalogo}/{esquema}/{volumen}"
copiados = 0
for nombre in sorted(os.listdir(origen)):
    if nombre.lower().endswith(".pdf"):
        shutil.copyfile(os.path.join(origen, nombre), os.path.join(destino, nombre))
        copiados += 1
print(f"{copiados} PDFs copiados a {destino}")
assert copiados == 33, "Se esperaban 33 PDFs (catálogo + 32 datasheets)"
display(dbutils.fs.ls(destino))
