# Databricks notebook source
# MAGIC %md
# MAGIC # 02 · Estructuración, enriquecimiento, chunks y matriz de sustitución
# MAGIC Usa el mismo motor (`src/motor`) que la app local. Tablas que produce:
# MAGIC
# MAGIC | Tabla | Contenido |
# MAGIC |---|---|
# MAGIC | `silver_catalogo` | 32 part numbers + unión con datasheet + features |
# MAGIC | `silver_specs` | specs normalizadas con evidencia y conflictos |
# MAGIC | `silver_calidad` | contradicciones y discrepancias catálogo vs datasheet |
# MAGIC | `silver_relaciones` | recomendaciones de reemplazo extraídas de los datasheets |
# MAGIC | `gold_chunks` | fragmentos con encabezado de contexto (fuente del índice vectorial) |
# MAGIC | `gold_matriz_sustitucion` | cada pieza vs. cada candidato: grado A/B/C/X, score, pérdidas |

# COMMAND ----------

# MAGIC %pip install pypdf rapidfuzz --quiet
# MAGIC %restart_python

# COMMAND ----------

import os
import sys
import tempfile

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.workspace import ExportFormat, ObjectType

# En Free Edition el cómputo serverless no siempre puede leer por FUSE los archivos
# grandes del bundle, así que el código del motor se baja con la API del workspace.
raiz_ws = os.path.abspath(os.path.join(os.getcwd(), "..", "..")).removeprefix("/Workspace")
w = WorkspaceClient()
raiz = tempfile.mkdtemp(prefix="bundle_")


def _bajar(ruta_ws: str):
    destino = os.path.join(raiz, os.path.relpath(ruta_ws, raiz_ws))
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "wb") as f:
        f.write(w.workspace.download(ruta_ws, format=ExportFormat.AUTO).read())


for carpeta in ("src", "eval"):
    for obj in w.workspace.list(f"{raiz_ws}/{carpeta}", recursive=True):
        if obj.object_type == ObjectType.FILE:
            _bajar(obj.path)
_bajar(f"{raiz_ws}/pipeline.py")
sys.path.insert(0, os.path.join(raiz, "src"))
sys.path.insert(0, raiz)

from motor import catalogo as m_catalogo  # noqa: E402
from motor import compatibilidad, datasheets, enriquecer, indice  # noqa: E402
from motor.pdfs import NOMBRE_CATALOGO, limpiar  # noqa: E402
from pipeline import tablas  # noqa: E402

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("esquema", "emerson_sustitutos")
catalogo = dbutils.widgets.get("catalogo")
esquema = dbutils.widgets.get("esquema")

# COMMAND ----------

docs = spark.table(f"{catalogo}.{esquema}.bronze_documentos").toPandas()
metodos = {}

fila_cat = docs[docs["archivo"] == NOMBRE_CATALOGO].iloc[0]
filas_catalogo = []
if fila_cat["tablas_html"] is not None and len(fila_cat["tablas_html"]):
    filas_catalogo = m_catalogo.parsear_catalogo_html(list(fila_cat["tablas_html"]))
    metodos[NOMBRE_CATALOGO] = "ai_parse_document (tablas HTML)"
if len(filas_catalogo) != 32:
    filas_catalogo = m_catalogo.parsear_catalogo(list(fila_cat["paginas_layout"]))
    metodos[NOMBRE_CATALOGO] = "pypdf layout (respaldo)"
print(f"Catálogo: {len(filas_catalogo)} filas vía {metodos[NOMBRE_CATALOGO]}")

hojas = []
for _, fila in docs[docs["archivo"] != NOMBRE_CATALOGO].iterrows():
    if isinstance(fila["texto_ai"], str) and len(fila["texto_ai"]) > 200:
        paginas, metodos[fila["archivo"]] = [limpiar(fila["texto_ai"])], "ai_parse_document"
    else:
        paginas, metodos[fila["archivo"]] = [limpiar(p) for p in fila["paginas_texto"]], "pypdf"
    hojas.append(datasheets.parsear_datasheet(fila["archivo"], paginas))

base = enriquecer.construir(filas_catalogo, hojas)
base["chunks"] = indice.construir_chunks(base["productos"])
base["matriz"] = compatibilidad.matriz(base["productos"], base["relaciones"])

# COMMAND ----------

nombres = {
    "catalogo": "silver_catalogo", "specs": "silver_specs", "calidad": "silver_calidad",
    "relaciones": "silver_relaciones", "chunks": "gold_chunks", "matriz_sustitucion": "gold_matriz_sustitucion",
}
for clave, df in tablas(base).items():
    destino = f"{catalogo}.{esquema}.{nombres[clave]}"
    sdf = spark.createDataFrame(df.astype(object).where(df.notna(), None))
    sdf.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(destino)
    print(f"{destino}: {sdf.count()} filas")

# El índice vectorial se sincroniza desde gold_chunks: requiere Change Data Feed.
spark.sql(f"ALTER TABLE {catalogo}.{esquema}.gold_chunks SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")

import pandas as pd  # noqa: E402

spark.createDataFrame(pd.DataFrame([{"archivo": a, "metodo_texto": m} for a, m in metodos.items()])) \
    .write.mode("overwrite").saveAsTable(f"{catalogo}.{esquema}.silver_linaje_parsing")

# COMMAND ----------

display(spark.table(f"{catalogo}.{esquema}.gold_matriz_sustitucion").where("status_original <> 'ACTIVE' AND rango <= 2"))
