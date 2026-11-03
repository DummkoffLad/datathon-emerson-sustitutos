"""Evaluación del asistente contra un baseline de "RAG ingenuo".

    python eval/evaluar.py            # imprime métricas y guarda salida/evaluacion.json

Baseline: lo que hace un RAG típico. Busca los fragmentos más parecidos a la
pregunta (BM25 sobre los mismos chunks), filtra productos ACTIVE y recomienda
el primero que aparece. No entiende part numbers, no compara specs y siempre
recomienda algo.

Métricas:
  acierto_top1        la primera recomendación es una de las esperadas
                      (o, si se esperaba "sin sustituto", no recomienda nada)
  sin_prohibidos      nunca recomienda un producto que no cumple la función
  solo_activos        todas las recomendaciones están ACTIVE en el catálogo
  verificador_ok      el verificador interno aprobó la respuesta
"""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from motor.base import construir_base  # noqa: E402
from motor.consulta import Motor  # noqa: E402


def baseline(motor: Motor, pregunta: str) -> list[str]:
    activos = {pn for pn, p in motor.productos.items() if p["status"] == "ACTIVE"}
    ranking = motor.indice.productos(pregunta, filtro=lambda c: c["pn"] in activos, k=3)
    return list(ranking)


def evaluar_caso(caso: dict, recomendados: list[str], resp: dict | None, productos: dict) -> dict:
    top = recomendados[0] if recomendados else None
    if "top" in caso:
        acierto = (top in caso["top"]) if caso["top"] else (top is None)
    else:
        acierto = resp is not None and resp["tipo"] in caso.get("tipo", [])
    if resp is not None and caso.get("grado_top") and resp["recomendaciones"]:
        acierto = acierto and resp["recomendaciones"][0].get("grado") == caso["grado_top"]
    if resp is not None and caso.get("plan_solo"):
        acierto = acierto and bool(resp["plan_pedido"]) and \
            all(l["pn"] in caso["plan_solo"] for l in resp["plan_pedido"]["lineas"])
    if resp is not None and caso.get("faltante"):
        acierto = acierto and bool(resp["plan_pedido"]) and resp["plan_pedido"]["faltante"] > 0
    return {
        "id": caso["id"], "grupo": caso["grupo"], "pregunta": caso["q"],
        "esperado": caso.get("top", caso.get("tipo")), "obtenido": recomendados[:3],
        "acierto_top1": acierto,
        "sin_prohibidos": not (set(recomendados) & set(caso.get("no_debe", []))),
        "solo_activos": all(productos[pn]["status"] == "ACTIVE" for pn in recomendados),
    }


def correr(usar_llm: bool = False, carpeta_pdfs: str | Path | None = None) -> dict:
    carpeta = carpeta_pdfs or os.getenv("PDFS_DIR") or RAIZ / "datos" / "pdfs"
    motor = Motor(construir_base(carpeta))
    casos = json.loads((RAIZ / "eval" / "consultas.json").read_text(encoding="utf-8"))
    filas_sistema, filas_base, tiempos = [], [], []
    for caso in casos:
        inicio = time.perf_counter()
        resp = motor.responder(caso["q"], usar_llm=usar_llm)
        tiempos.append((time.perf_counter() - inicio) * 1000)
        recs = [r["pn"] for r in resp["recomendaciones"]] if resp["tipo"] != "producto_activo" else []
        fila = evaluar_caso(caso, recs, resp, motor.productos)
        fila["tipo"] = resp["tipo"]
        fila["verificador_ok"] = resp["verificacion"]["ok"]
        filas_sistema.append(fila)
        filas_base.append(evaluar_caso(caso, baseline(motor, caso["q"]) if "top" in caso else [], None, motor.productos))

    def metricas(filas, con_verificador=True):
        m = {k: round(100 * sum(f[k] for f in filas) / len(filas), 1)
             for k in ("acierto_top1", "sin_prohibidos", "solo_activos")}
        if con_verificador:
            m["verificador_ok"] = round(100 * sum(f["verificador_ok"] for f in filas) / len(filas), 1)
        return m

    casos_base = [f for f, c in zip(filas_base, casos) if "top" in c]
    resultado = {
        "casos": len(casos),
        "usar_llm": usar_llm,
        "sistema": metricas(filas_sistema),
        "baseline_rag_ingenuo": metricas(casos_base, con_verificador=False),
        "sistema_mismos_casos_que_baseline": metricas(
            [f for f, c in zip(filas_sistema, casos) if "top" in c], con_verificador=False),
        "latencia_ms": {"p50": round(statistics.median(tiempos), 1), "max": round(max(tiempos), 1)},
        "por_grupo": {},
        "detalle": filas_sistema,
        "detalle_baseline": casos_base,
    }
    for grupo in sorted({c["grupo"] for c in casos}):
        filas = [f for f in filas_sistema if f["grupo"] == grupo]
        resultado["por_grupo"][grupo] = f"{sum(f['acierto_top1'] for f in filas)}/{len(filas)}"
    return resultado


def main():
    usar_llm = os.getenv("EVAL_CON_LLM", "0") == "1"
    resultado = correr(usar_llm)
    salida = RAIZ / "salida"
    salida.mkdir(exist_ok=True)
    (salida / "evaluacion.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Casos: {resultado['casos']} (LLM: {'sí' if usar_llm else 'no'})")
    print(f"{'métrica':22s} {'sistema':>9s} {'RAG ingenuo':>12s}")
    for k in ("acierto_top1", "sin_prohibidos", "solo_activos"):
        print(f"{k:22s} {resultado['sistema_mismos_casos_que_baseline'][k]:8.1f}% "
              f"{resultado['baseline_rag_ingenuo'][k]:11.1f}%")
    print(f"verificador_ok (todos los casos): {resultado['sistema']['verificador_ok']}%")
    print(f"latencia p50: {resultado['latencia_ms']['p50']} ms")
    print("por grupo:", resultado["por_grupo"])
    fallas = [f for f in resultado["detalle"] if not f["acierto_top1"] or not f["sin_prohibidos"]]
    for f in fallas:
        print(f"  FALLA {f['id']}: esperado {f['esperado']} obtuvo {f['obtenido']} ({f['tipo']})")
    # Código de salida distinto de 0 si la calidad cae: sirve como prueba automática.
    if resultado["sistema"]["acierto_top1"] < 90 or resultado["sistema"]["sin_prohibidos"] < 100:
        sys.exit(1)


if __name__ == "__main__":
    main()
