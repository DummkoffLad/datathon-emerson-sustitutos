# Databricks notebook source
# MAGIC %md
# MAGIC # 04 · Evaluación (sistema vs. RAG ingenuo) registrada en MLflow
# MAGIC Corre las 37 consultas de `eval/consultas.json`, compara contra el baseline y guarda
# MAGIC métricas en MLflow y el detalle en `gold_evaluacion`.

# COMMAND ----------

# MAGIC %pip install pypdf rapidfuzz --quiet
# MAGIC %restart_python

# COMMAND ----------

import importlib.util

import mlflow
import pandas as pd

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

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("esquema", "emerson_sustitutos")
dbutils.widgets.text("volumen", "pdfs")
catalogo = dbutils.widgets.get("catalogo")
esquema = dbutils.widgets.get("esquema")
volumen = dbutils.widgets.get("volumen")

spec = importlib.util.spec_from_file_location("evaluar", os.path.join(raiz, "eval", "evaluar.py"))
evaluar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluar)

# COMMAND ----------

resultado = evaluar.correr(usar_llm=False, carpeta_pdfs=f"/Volumes/{catalogo}/{esquema}/{volumen}")
with mlflow.start_run(run_name="evaluacion-sustitutos"):
    for k, v in resultado["sistema_mismos_casos_que_baseline"].items():
        mlflow.log_metric(f"sistema_{k}", v)
    for k, v in resultado["baseline_rag_ingenuo"].items():
        mlflow.log_metric(f"baseline_{k}", v)
    mlflow.log_metric("verificador_ok", resultado["sistema"]["verificador_ok"])
    mlflow.log_metric("latencia_p50_ms", resultado["latencia_ms"]["p50"])
    mlflow.log_dict(resultado, "evaluacion.json")

detalle = pd.DataFrame(resultado["detalle"]).astype(str)
spark.createDataFrame(detalle).write.mode("overwrite").saveAsTable(f"{catalogo}.{esquema}.gold_evaluacion")
print(resultado["sistema_mismos_casos_que_baseline"], resultado["baseline_rag_ingenuo"])
display(detalle)
