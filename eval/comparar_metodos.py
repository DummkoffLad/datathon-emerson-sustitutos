"""Compara métodos de recomendación con el mismo set de preguntas y la misma calificación.

    python eval/comparar_metodos.py                                   # rag y motor (locales)
    METODOS=rag,motor,motor_llm,integral,agente_david python eval/comparar_metodos.py
    SALIDA=salida/otra.json ...        # para no pisar una corrida anterior

Conjuntos: eval/consultas.json (Santi), eval/casos_david.json (los 15 de David, convertidos)
y eval/holdout.json (10 preguntas nuevas, escritas antes de ver salidas de ningún método).
eval/descripciones.json: 32 búsquedas sin número de parte ("microcontrolador con bluetooth",
"sensor para medir vibraciones"), con la respuesta esperada sacada de las specs del catálogo.
eval/holdout_descripciones.json (30) y eval/holdout_descripciones_2.json (20): búsquedas por descripción
escritas antes de correr el motor, para medir generalización.

Métodos:
  rag           RAG ingenuo: BM25 sobre los chunks y primer producto ACTIVE (baseline de evaluar.py)
  motor         motor form-fit-function sin LLM (src/motor)
  motor_llm     el mismo motor con LLM para entender y resumir (LLM_PROVIDER=databricks, LLM_MODEL)
  integral      agente LLM (bucle de David) cuyas herramientas son el motor, con verificador y respaldo
                (src/motor/agente.py; LLM_MODEL y credenciales de Databricks)
  agente_david  agente LLM con tool calling del repo de David, contra su workspace
                (DATABRICKS_HOST, DATABRICKS_TOKEN, DAVID_REPO; opcionales DAVID_CATALOGO,
                DAVID_ESQUEMA, DATABRICKS_WAREHOUSE_ID)

Calificación común:
  acierto         el primer PN recomendado está en `top`; `top` vacío = no recomendar nada;
                  `acepta_ninguno` también acepta no recomendar; `menciona` = el texto nombra
                  al menos `menciona_min` de esos PN
  sin_prohibidos  ningún PN recomendado está en `no_debe`
  solo_activos    todo PN recomendado está ACTIVE
"""

from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "eval"))

from evaluar import baseline  # noqa: E402
from motor.base import construir_base  # noqa: E402
from motor.consulta import Motor  # noqa: E402

CONJUNTOS = {"santi": "consultas.json", "david": "casos_david.json", "holdout": "holdout.json",
             "descripcion": "descripciones.json", "holdout2": "holdout_descripciones.json",
             "holdout3": "holdout_descripciones_2.json"}
# Casos de Santi que se califican por tipo de respuesta: para comparar métodos se traducen a PN.
POR_TIPO = {"activo_cx7": ["MCX75310AAS-NEAT"], "activo_sin_stock": ["USB-2633"], "fuera_alcance": [],
            "cantidad_antes_del_pn": ["H100-SXM5"], "cantidad_cero": ["MCX75310AAS-NEAT"]}


def cargar_casos() -> list[dict]:
    casos = []
    for conjunto, archivo in CONJUNTOS.items():
        for c in json.loads((RAIZ / "eval" / archivo).read_text(encoding="utf-8")):
            if "top" not in c and "menciona" not in c:
                c = {**c, "top": POR_TIPO[c["id"]]}
            casos.append({**c, "conjunto": conjunto})
    return casos


def calificar(caso: dict, recs: list[str], texto: str, productos: dict) -> dict:
    top1 = recs[0] if recs else None
    if "menciona" in caso:
        nombrados = [pn for pn in caso["menciona"] if pn.lower() in (texto or "").lower()]
        acierto = len(nombrados) >= caso["menciona_min"]
    elif not caso["top"]:
        acierto = top1 is None
    else:
        acierto = top1 in caso["top"] or (caso.get("acepta_ninguno", False) and top1 is None)
    return {"acierto": acierto,
            "sin_prohibidos": not set(recs) & set(caso.get("no_debe", [])),
            "solo_activos": all(productos.get(pn, {}).get("status") == "ACTIVE" for pn in recs)}


# ----------------------------------------------------------------------
# Métodos: cada uno devuelve (recomendados en orden, texto, tokens)
# ----------------------------------------------------------------------
def metodo_rag(motor: Motor):
    return lambda q: (baseline(motor, q), "", 0)


def metodo_motor(motor: Motor, usar_llm: bool):
    def responder(q):
        resp = motor.responder(q, usar_llm=usar_llm)
        recs = [r["pn"] for r in resp["recomendaciones"]]
        if resp["tipo"] == "producto_activo":  # ofrecer el mismo producto activo cuenta como recomendarlo
            recs = [resp["original"]["pn"]] + recs
        return recs, resp["texto"], 0
    return responder


class _Fila(dict):
    def asDict(self, recursive=False):
        return dict(self)


class _Resultado(list):
    def collect(self):
        return list(self)


class _Warehouse:
    """Lo único de `spark` que usa el agente de David: sql(query, args).collect() con filas .asDict()."""

    TIPOS = {"BOOLEAN": lambda v: v.lower() == "true", "INT": int, "LONG": int, "SHORT": int,
             "BYTE": int, "DOUBLE": float, "FLOAT": float, "DECIMAL": float}

    def __init__(self, w, warehouse_id):
        self.w, self.warehouse_id = w, warehouse_id

    def sql(self, query, args=None):
        from databricks.sdk.service.sql import StatementParameterListItem, StatementState

        args = dict(args or {})
        for k in [k for k, v in args.items() if v is None]:  # un parámetro vacío no llega como NULL
            query = re.sub(rf":{k}\b", "NULL", query)
            del args[k]
        r = self.w.statement_execution.execute_statement(
            statement=query, warehouse_id=self.warehouse_id, wait_timeout="50s",
            parameters=[StatementParameterListItem(name=k, value=str(v)) for k, v in args.items()])
        while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
            time.sleep(1)
            r = self.w.statement_execution.get_statement(r.statement_id)
        if r.status.state != StatementState.SUCCEEDED:
            raise RuntimeError(r.status.error.message if r.status.error else str(r.status.state))
        cols = [(c.name, str(c.type_name).split(".")[-1]) for c in r.manifest.schema.columns]
        filas = (r.result.data_array or []) if r.result else []
        return _Resultado(_Fila((n, None if v is None else self.TIPOS.get(t, str)(v)) for (n, t), v in zip(cols, f))
                          for f in filas)


def metodo_integral(motor: Motor):
    from motor.agente import TOOLS, Agente

    class AgenteMedido(Agente):
        """Mismo agente; solo cuenta los tokens que reporta el endpoint."""
        tokens = 0

        def _chat(self, mensajes):
            if self._w is None:
                from databricks.sdk import WorkspaceClient
                self._w = WorkspaceClient()
            r = self._w.api_client.do("POST", f"/serving-endpoints/{self.modelo}/invocations",
                                      body={"messages": mensajes, "tools": TOOLS, "temperature": 0, "max_tokens": 1500})
            uso = r.get("usage") or {}
            AgenteMedido.tokens += uso.get("prompt_tokens", 0) + uso.get("completion_tokens", 0)
            return r["choices"][0]["message"]

    ag, fuentes = AgenteMedido(motor), []

    def responder(q):
        antes = AgenteMedido.tokens
        r = ag.responder(q)
        fuentes.append(r["fuente"])
        return r["recomendacion"], r["respuesta"], AgenteMedido.tokens - antes
    responder.fuentes = fuentes
    return responder


def metodo_agente_david():
    from databricks.sdk import WorkspaceClient

    sys.path.insert(0, str(Path(os.environ["DAVID_REPO"]) / "notebooks"))
    import agente

    class AgenteMedido(agente.Agente):
        """Mismo agente; solo cuenta los tokens que reporta el endpoint."""
        tokens = 0

        def _chat(self, mensajes):
            r = self.w.api_client.do("POST", f"/serving-endpoints/{self.modelo}/invocations",
                                     body={"messages": mensajes, "tools": agente.TOOLS, "temperature": 0, "max_tokens": 1500})
            uso = r.get("usage") or {}
            AgenteMedido.tokens += uso.get("prompt_tokens", 0) + uso.get("completion_tokens", 0)
            return r["choices"][0]["message"]

    w = WorkspaceClient()
    warehouse = os.getenv("DATABRICKS_WAREHOUSE_ID") or next(iter(w.warehouses.list())).id
    ag = AgenteMedido(_Warehouse(w, warehouse), os.getenv("DAVID_CATALOGO", "datathon"),
                      os.getenv("DAVID_ESQUEMA", "emerson"))

    def responder(q):
        antes = AgenteMedido.tokens
        r = ag.responder(q)
        return r["recomendacion"], r["respuesta"], AgenteMedido.tokens - antes
    return responder


# ----------------------------------------------------------------------
def main():
    metodos = [m.strip() for m in os.getenv("METODOS", "rag,motor").split(",") if m.strip()]
    motor = Motor(construir_base(os.getenv("PDFS_DIR") or RAIZ / "datos" / "pdfs"))
    fabricas = {"rag": lambda: metodo_rag(motor), "motor": lambda: metodo_motor(motor, False),
                "motor_llm": lambda: metodo_motor(motor, True), "integral": lambda: metodo_integral(motor),
                "agente_david": metodo_agente_david}
    casos = cargar_casos()
    resultado = {"casos": {k: sum(c["conjunto"] == k for c in casos) for k in CONJUNTOS}, "metodos": {}, "detalle": []}

    for m in metodos:
        responder = fabricas[m]()
        filas, tiempos, tokens = [], [], []
        for caso in casos:
            inicio = time.perf_counter()
            try:
                recs, texto, tk = responder(caso["q"])
            except Exception as exc:  # un caso que truena cuenta como fallo y no detiene la comparación
                recs, texto, tk = [], f"ERROR: {type(exc).__name__}: {exc}"[:500], 0
            tiempos.append((time.perf_counter() - inicio) * 1000)
            tokens.append(tk)
            fila = {"metodo": m, "id": caso["id"], "conjunto": caso["conjunto"], "pregunta": caso["q"],
                    "esperado": caso.get("top", caso.get("menciona")), "obtenido": recs[:3],
                    **calificar(caso, recs, texto, motor.productos)}
            if texto.startswith("ERROR"):
                fila["error"] = texto
            filas.append(fila)
            print(f"{m:13s} {caso['id']:28s} {'OK ' if fila['acierto'] else 'MAL'} {recs[:2]}", flush=True)

        def pct(fs, k):
            return round(100 * sum(f[k] for f in fs) / len(fs), 1) if fs else None

        resultado["metodos"][m] = {
            "acierto": {k: pct([f for f in filas if f["conjunto"] == k], "acierto") for k in CONJUNTOS} |
                       {"total": pct(filas, "acierto")},
            "sin_prohibidos": pct(filas, "sin_prohibidos"), "solo_activos": pct(filas, "solo_activos"),
            "latencia_ms_p50": round(statistics.median(tiempos), 1),
            "tokens_por_consulta": round(statistics.mean(tokens)) if any(tokens) else None,
        }
        if hasattr(responder, "fuentes"):  # integral: cuántas veces el verificador mandó al respaldo del motor
            resultado["metodos"][m]["respaldo_motor_pct"] = pct([{"r": f != "agente"} for f in responder.fuentes], "r")
        resultado["detalle"] += filas

    salida = Path(os.getenv("SALIDA") or RAIZ / "salida" / "comparacion_metodos.json")
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")

    n = resultado["casos"]
    print(f"\n| Método | Santi ({n['santi']}) | David ({n['david']}) | Hold-out ({n['holdout']}) | Total | "
          "Sin prohibidos | Solo ACTIVE | Latencia p50 | Tokens/consulta |")
    print("|---|---|---|---|---|---|---|---|---|")
    for m, r in resultado["metodos"].items():
        a = r["acierto"]
        print(f"| {m} | {a['santi']}% | {a['david']}% | {a['holdout']}% | {a['total']}% | {r['sin_prohibidos']}% | "
              f"{r['solo_activos']}% | {r['latencia_ms_p50']} ms | {r['tokens_por_consulta'] or '—'} |")
    print("\nFallos:")
    for f in resultado["detalle"]:
        if not (f["acierto"] and f["sin_prohibidos"] and f["solo_activos"]):
            print(f"  {f['metodo']:13s} {f['id']:28s} esperado {f['esperado']} · obtuvo {f['obtenido']}"
                  + (f" · {f['error']}" if f.get("error") else ""))


if __name__ == "__main__":
    main()
