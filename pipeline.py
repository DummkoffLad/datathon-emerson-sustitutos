"""Corre el pipeline completo y guarda las tablas generadas en salida/.

    python pipeline.py                      # usa datos/pdfs
    python pipeline.py --pdfs otra/carpeta --salida otra_salida
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "src"))

from motor import taxonomia  # noqa: E402
from motor.base import construir_base  # noqa: E402


def tablas(base: dict) -> dict[str, pd.DataFrame]:
    productos = base["productos"]
    catalogo = pd.DataFrame([{k: p[k] for k in ("pn", "descripcion", "fabricante", "categoria", "status",
                                                "fecha_desc", "ultima_compra", "precio_usd", "stock")}
                             | {"datasheet": p["datasheet"]["archivo"] if p["datasheet"] else None,
                                "metodo_union": p["metodo_union"],
                                "subcategoria": p["datasheet"]["subcategoria"] if p["datasheet"] else None,
                                "status_datasheet": p["datasheet"]["status_doc"] if p["datasheet"] else None,
                                **{f"f_{k}": (json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else v)
                                   for k, v in p["features"].items()}}
                             for p in productos.values()])
    specs = []
    for pn, p in productos.items():
        for clave, s in p["specs"].items():
            attr = taxonomia.atributo(p["categoria"], clave)
            specs.append({
                "pn": pn, "categoria": p["categoria"], "atributo": clave,
                "etiqueta": attr.etiqueta if attr else clave, "unidad": attr.unidad if attr else "",
                # Texto siempre (Spark no admite columnas con tipos mezclados); el número va en valor_num.
                "valor": s["valor"] if isinstance(s["valor"], str) else json.dumps(s["valor"], ensure_ascii=False),
                "valor_num": s["valor"] if isinstance(s["valor"], (int, float)) and not isinstance(s["valor"], bool) else None,
                "fuente": s["fuente"], "seccion": s["seccion"], "evidencia": s["evidencia"],
                "conflicto": json.dumps(s["conflicto"], ensure_ascii=False) if s["conflicto"] else None,
            })
    chunks = pd.DataFrame([{k: c[k] for k in ("chunk_id", "pn", "categoria", "status", "fabricante",
                                              "archivo", "seccion", "pagina", "es_aviso", "texto")}
                           for c in base["chunks"]])
    return {
        "catalogo": catalogo,
        "specs": pd.DataFrame(specs),
        "calidad": pd.DataFrame(base["calidad"]),
        "relaciones": pd.DataFrame(base["relaciones"]),
        "chunks": chunks,
        "matriz_sustitucion": pd.DataFrame(base["matriz"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdfs", default=str(RAIZ / "datos" / "pdfs"))
    parser.add_argument("--salida", default=str(RAIZ / "salida"))
    args = parser.parse_args()

    inicio = time.time()
    base = construir_base(args.pdfs)
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, df in tablas(base).items():
        df.to_csv(salida / f"{nombre}.csv", index=False, encoding="utf-8-sig")
        print(f"  {nombre:20s} {len(df):5d} filas -> {salida / (nombre + '.csv')}")

    productos = base["productos"].values()
    no_activos = [p for p in productos if p["status"] != "ACTIVE"]
    matriz = pd.DataFrame(base["matriz"])
    mejores = matriz[matriz["rango"] == 1].set_index("original")["grado"] if len(matriz) else {}
    resumen = {
        "documentos_procesados": base["documentos"],
        "productos": len(base["productos"]),
        "no_activos": len(no_activos),
        "con_sustituto_viable": sum(1 for p in no_activos if mejores.get(p["pn"]) in ("A", "B", "C")),
        "sin_sustituto": [p["pn"] for p in no_activos if mejores.get(p["pn"]) not in ("A", "B", "C")],
        "specs_extraidas": sum(len(p["specs"]) for p in productos),
        "contradicciones_detectadas": sum(1 for q in base["calidad"] if q["tipo"] == "contradiccion_en_datasheet"),
        "relaciones_de_reemplazo": len(base["relaciones"]),
        "chunks": len(base["chunks"]),
        "segundos": round(time.time() - inicio, 2),
    }
    (salida / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
