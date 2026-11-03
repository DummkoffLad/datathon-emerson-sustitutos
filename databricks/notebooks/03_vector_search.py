# Databricks notebook source
# MAGIC %md
# MAGIC # 03 · Índice de búsqueda (Vector Search, modo híbrido)
# MAGIC Índice Delta Sync sobre `gold_chunks` con embeddings administrados por Databricks.
# MAGIC Cada chunk ya trae su encabezado de contexto (producto, PN, categoría, estatus, sección),
# MAGIC así que la búsqueda híbrida (vectores + BM25) encuentra tanto descripciones como part numbers.

# COMMAND ----------

# MAGIC %pip install databricks-vectorsearch --quiet
# MAGIC %restart_python

# COMMAND ----------

import time

from databricks.vector_search.client import VectorSearchClient

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("esquema", "emerson_sustitutos")
dbutils.widgets.text("vs_endpoint", "vs-emerson-sustitutos")
catalogo = dbutils.widgets.get("catalogo")
esquema = dbutils.widgets.get("esquema")
endpoint = dbutils.widgets.get("vs_endpoint")
tabla = f"{catalogo}.{esquema}.gold_chunks"
indice = f"{catalogo}.{esquema}.gold_chunks_index"

vsc = VectorSearchClient(disable_notice=True)

# COMMAND ----------

existentes = [e["name"] for e in vsc.list_endpoints().get("endpoints", [])]
if endpoint not in existentes:
    vsc.create_endpoint(name=endpoint, endpoint_type="STANDARD")
for _ in range(60):
    estado = vsc.get_endpoint(endpoint).get("endpoint_status", {}).get("state")
    print("endpoint:", estado)
    if estado == "ONLINE":
        break
    time.sleep(20)

# COMMAND ----------

try:
    idx = vsc.get_index(endpoint_name=endpoint, index_name=indice)
    idx.sync()
    print("Índice existente: sincronización lanzada")
except Exception:  # noqa: BLE001
    idx = vsc.create_delta_sync_index(
        endpoint_name=endpoint,
        index_name=indice,
        source_table_name=tabla,
        pipeline_type="TRIGGERED",
        primary_key="chunk_id",
        embedding_source_column="texto",
        embedding_model_endpoint_name="databricks-gte-large-en",
    )
    print("Índice creado")

for _ in range(90):
    status = idx.describe().get("status", {})
    print("índice:", status.get("detailed_state"), "listo:", status.get("ready"))
    if status.get("ready"):
        break
    time.sleep(20)

# COMMAND ----------

# Prueba: la consulta del enunciado, sólo productos activos, modo híbrido.
# El endpoint de embeddings puede tardar en despertar la primera vez; se reintenta.
for intento in range(5):
    try:
        resultado = idx.similarity_search(
            query_text="100 Gigabit Ethernet network adapter RDMA IPsec offload replacement for Intel E810",
            columns=["chunk_id", "pn", "status", "seccion"],
            filters={"status": "ACTIVE"},
            num_results=5,
            query_type="HYBRID",
        )
        break
    except Exception as exc:  # noqa: BLE001
        print(f"intento {intento + 1}: {str(exc)[:160]}")
        time.sleep(60)
else:
    raise RuntimeError("El endpoint de embeddings no respondió después de 5 intentos")
display(spark.createDataFrame(resultado["result"]["data_array"],
                              [c["name"] for c in resultado["manifest"]["columns"]]))
