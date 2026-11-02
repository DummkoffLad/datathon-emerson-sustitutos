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
import os
import sys

import mlflow
import pandas as pd

raiz = os.path.abspath(os.path.join(os.getcwd(), "..", ".."))
sys.path.insert(0, os.path.join(raiz, "src"))

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("esquema", "emerson_sustitutos")
catalogo = dbutils.widgets.get("catalogo")
esquema = dbutils.widgets.get("esquema")

spec = importlib.util.spec_from_file_location("evaluar", os.path.join(raiz, "eval", "evaluar.py"))
evaluar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluar)

# COMMAND ----------

resultado = evaluar.correr(usar_llm=False)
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
