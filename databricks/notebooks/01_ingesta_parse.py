# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Parsing de PDFs
# MAGIC 1. `ai_parse_document` sobre el volumen (texto y tablas en HTML por elemento).
# MAGIC 2. pypdf como respaldo y como fuente del catálogo en modo layout (columnas).
# MAGIC
# MAGIC Resultado: `bronze_documentos` con ambos textos y el método que usará el siguiente paso.

# COMMAND ----------

# MAGIC %pip install pypdf rapidfuzz --quiet
# MAGIC %restart_python

# COMMAND ----------

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("esquema", "emerson_sustitutos")
dbutils.widgets.text("volumen", "pdfs")
catalogo = dbutils.widgets.get("catalogo")
esquema = dbutils.widgets.get("esquema")
volumen = dbutils.widgets.get("volumen")
ruta = f"/Volumes/{catalogo}/{esquema}/{volumen}/"
tabla_ai = f"{catalogo}.{esquema}.bronze_ai_parse"

# COMMAND ----------

# Intento con ai_parse_document. Si la función no está disponible en la región o
# edición del workspace, el pipeline sigue con pypdf y lo deja registrado.
metodo_ai = True
try:
    spark.sql(f"""
        CREATE OR REPLACE TABLE {tabla_ai} AS
        WITH parseado AS (
          SELECT path, ai_parse_document(content) AS parsed
          FROM READ_FILES('{ruta}', format => 'binaryFile')
        )
        SELECT
          path,
          concat_ws('\\n', transform(try_cast(parsed:document:elements AS ARRAY<VARIANT>),
                                     e -> try_cast(e:content AS STRING))) AS texto_ai,
          filter(transform(try_cast(parsed:document:elements AS ARRAY<VARIANT>),
                           e -> CASE WHEN try_cast(e:type AS STRING) = 'table'
                                     THEN try_cast(e:content AS STRING) END),
                 x -> x IS NOT NULL) AS tablas_html,
          parsed
        FROM parseado
    """)
    print("ai_parse_document OK:", spark.table(tabla_ai).count(), "documentos")
except Exception as exc:  # noqa: BLE001
    metodo_ai = False
    print("ai_parse_document no disponible, se usa pypdf:", str(exc)[:300])

# COMMAND ----------

import os

import pandas as pd
from pypdf import PdfReader

filas = []
for nombre in sorted(os.listdir(ruta)):
    if not nombre.lower().endswith(".pdf"):
        continue
    lector = PdfReader(os.path.join(ruta, nombre))
    filas.append({
        "archivo": nombre,
        "path": "dbfs:" + os.path.join(ruta, nombre),
        "paginas_texto": [p.extract_text() or "" for p in lector.pages],
        "paginas_layout": [p.extract_text(extraction_mode="layout") or "" for p in lector.pages],
    })
pypdf_df = spark.createDataFrame(pd.DataFrame(filas))

if metodo_ai:
    ai = spark.table(tabla_ai).selectExpr("path", "texto_ai", "tablas_html")
    bronze = pypdf_df.join(ai, on="path", how="left")
else:
    bronze = pypdf_df.selectExpr("*", "CAST(NULL AS STRING) AS texto_ai", "CAST(NULL AS ARRAY<STRING>) AS tablas_html")

bronze.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalogo}.{esquema}.bronze_documentos")
display(spark.table(f"{catalogo}.{esquema}.bronze_documentos").selectExpr(
    "archivo", "size(paginas_texto) AS paginas", "length(texto_ai) AS chars_ai", "size(tablas_html) AS tablas"))
