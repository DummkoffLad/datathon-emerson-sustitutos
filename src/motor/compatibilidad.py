"""Comparación original vs candidato y grado de sustitución (estilo
form-fit-function de la industria de cross-reference).

  A  Reemplazo directo: iguala o supera todo lo que se pudo verificar.
  B  Compatible con ajustes menores: pierde algo no crítico o cambia algo
     que se resuelve sin rediseño (driver, consumo, núcleo de la misma familia).
  C  Sustituto con cambios importantes: otro zócalo/plataforma, otro
     ecosistema de software, otro fabricante de FPGA o una pérdida crítica.
  X  No es sustituto: cumple otra función o no alcanza la capacidad mínima.
"""

from __future__ import annotations

import math

from . import taxonomia

GRADOS = {
    "A": "Reemplazo directo",
    "B": "Compatible con ajustes menores",
    "C": "Sustituto con cambios importantes",
    "X": "No es sustituto",
}
ORDEN_GRADO = {"A": 0, "B": 1, "C": 2, "X": 3}
BONO_RELACION = {
    "recomendado_por_fabricante": 15,
    "declarado_por_el_sustituto": 10,
    "alternativa_del_fabricante": 8,
}

NOTAS_IGUAL = {
    ("GPU", "form_factor"): "zócalo/plataforma distinta ({r} → {c}): requiere un servidor compatible con {c}",
    ("GPU", "ecosistema"): "ecosistema distinto ({r} → {c}): hay que migrar y revalidar software",
    ("GPU", "clase"): "producto de clase {c}, no equivalente a {r}",
    ("DAQ", "fabricante"): "cambia el fabricante ({r} → {c}): validar driver y software de adquisición",
    ("FPGA", "fabricante"): "cambia el fabricante ({r} → {c}): otro toolchain, nuevo bitstream y rediseño de PCB",
    ("Microcontroller", "arquitectura"): "núcleo distinto ({r} → {c}): portar y revalidar firmware",
    ("Microcontroller", "familia_isa"): "arquitectura distinta ({r} → {c}): portar firmware y cambiar toolchain",
    ("Storage", "form_factor"): "factor de forma distinto ({r} → {c}): otra bahía o conector",
    ("Storage", "clase"): "clase {c} en lugar de {r}: revisar resistencia y disponibilidad 24/7",
    ("CPU", "isa"): "arquitectura distinta ({r} → {c})",
}


def formatear(valor, unidad: str = "") -> str:
    if valor is None:
        return "—"
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, list):
        if len(valor) == 2 and all(isinstance(x, (int, float)) for x in valor):
            return f"{_n(valor[0])}–{_n(valor[1])} {unidad}".strip()
        return ", ".join(map(str, valor)) if valor else "ninguno"
    if isinstance(valor, (int, float)):
        if unidad in ("Gen", "x"):
            return f"{unidad}{_n(valor)}"
        if unidad == "S/s":
            if valor >= 1e6:
                return f"{_n(valor / 1e6)} MS/s"
            return f"{_n(valor / 1e3)} kS/s"
        return f"{_n(valor)} {unidad}".strip()
    return str(valor)


def _n(x: float) -> str:
    if float(x).is_integer():
        return f"{int(x):,}"
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def _item(attr, r, c, estado, severidad=None, nota="", proporcion=None):
    return {
        "clave": attr.clave, "etiqueta": attr.etiqueta, "unidad": attr.unidad,
        "original": r["valor"] if r else None, "sustituto": c["valor"] if c else None,
        "original_txt": formatear(r["valor"] if r else None, attr.unidad),
        "sustituto_txt": formatear(c["valor"] if c else None, attr.unidad),
        "estado": estado, "severidad": severidad, "nota": nota, "proporcion": proporcion,
        "peso": attr.peso, "critico": attr.critico,
        "evidencia_original": r["evidencia"] if r else None,
        "evidencia_sustituto": c["evidencia"] if c else None,
    }


def _comparar_atributo(categoria, attr, r, c):
    if r is None:
        if c is not None and attr.comparacion in ("bool", "conjunto") and c["valor"]:
            return _item(attr, r, c, "extra", nota=f"el sustituto agrega {formatear(c['valor'])}")
        return None
    if attr.comparacion == "info":
        return _item(attr, r, c, "info")
    if c is None or c["valor"] is None:
        sev = "media" if attr.critico else None
        return _item(attr, r, c, "desconocido", sev, "no especificado en el datasheet del sustituto: validar")
    rv, cv = r["valor"], c["valor"]

    if attr.comparacion == "mayor":
        if not rv:
            return _item(attr, r, c, "igual" if not cv else "mejor", proporcion=1.0)
        prop = cv / rv
        if prop >= 1.02:
            nota = ""
            if attr.clave == "pcie_gen":
                nota = f"compatible hacia atrás: en un slot Gen{int(rv)} opera a velocidad Gen{int(rv)}"
            elif attr.critico and prop > 4:
                nota = f"{prop:.1f}x el original: sobredimensionado (más costo y consumo)"
            return _item(attr, r, c, "mejor", nota=nota, proporcion=prop)
        if prop >= 0.98:
            return _item(attr, r, c, "igual", proporcion=1.0)
        if prop < attr.umbral_excluye:
            sev = "excluye"
        elif attr.critico or prop < attr.umbral_alta:
            sev = "alta"
        else:
            sev = attr.severidad
        nota = f"{prop:.0%} del original"
        if categoria == "Storage" and attr.clave == "capacidad_tb" and cv:
            nota += f"; se necesitarían {math.ceil(rv / cv)} unidades para igualar la capacidad"
        if categoria == "Microcontroller" and attr.clave == "flash_kb" and cv == 0:
            nota = "sin flash integrada: requiere memoria flash externa"
        return _item(attr, r, c, "peor", sev, nota, prop)

    if attr.comparacion == "menor":
        if cv <= rv * 1.1:
            return _item(attr, r, c, "mejor" if cv < rv * 0.9 else "igual")
        aumento = cv / rv - 1
        return _item(attr, r, c, "peor", attr.severidad,
                     f"+{aumento:.0%}: validar fuente de poder y enfriamiento", 1 / (1 + aumento))

    if attr.comparacion == "igual":
        if str(rv).lower() == str(cv).lower():
            return _item(attr, r, c, "igual")
        plantilla = NOTAS_IGUAL.get((categoria, attr.clave), "distinto ({r} → {c})")
        return _item(attr, r, c, "distinto", attr.severidad, plantilla.format(r=rv, c=cv))

    if attr.comparacion == "conjunto":
        faltan = sorted(set(rv) - set(cv))
        sobran = sorted(set(cv) - set(rv))
        if faltan:
            prop = 1 - len(faltan) / max(len(rv), 1)
            return _item(attr, r, c, "peor", attr.severidad, "no soporta: " + ", ".join(faltan), prop)
        return _item(attr, r, c, "mejor" if sobran else "igual",
                     nota=("agrega: " + ", ".join(sobran)) if sobran else "")

    if attr.comparacion == "bool":
        if rv and not cv:
            return _item(attr, r, c, "peor", attr.severidad, f"no tiene {attr.etiqueta}", 0.0)
        if cv and not rv:
            return _item(attr, r, c, "extra", nota=f"agrega {attr.etiqueta}")
        return _item(attr, r, c, "igual")

    if attr.comparacion == "tipo":
        if isinstance(rv, list):
            comunes = set(rv) & set(cv)
            if not comunes:
                return _item(attr, r, c, "distinto", "excluye",
                             f"mide {formatear(cv)}, el original mide {formatear(rv)}")
            if not set(rv) <= set(cv):
                return _item(attr, r, c, "peor", "alta", "no mide: " + ", ".join(sorted(set(rv) - set(cv))))
            return _item(attr, r, c, "igual")
        if str(rv).lower() != str(cv).lower():
            return _item(attr, r, c, "distinto", "excluye", f"es {cv}; el original es {rv}")
        return _item(attr, r, c, "igual")
    return None


def _puntaje_item(it) -> float | None:
    if it["estado"] in ("info", "extra") or it["peso"] == 0:
        return None
    if it["estado"] in ("mejor", "igual"):
        return 1.0
    if it["estado"] == "desconocido":
        return 0.6
    if it["estado"] == "distinto":
        return {"excluye": 0.0, "rediseno": 0.3, "alta": 0.3}.get(it["severidad"], 0.5)
    return max(0.0, min(1.0, it["proporcion"] if it["proporcion"] is not None else 0.0))


def comparar(ref: dict, cand: dict, relaciones: list[dict]) -> dict:
    categoria = ref["categoria"]
    if cand["categoria"] != categoria:
        return {"pn": cand["pn"], "grado": "X", "items": [], "score": 0.0,
                "motivo": f"categoría distinta ({cand['categoria']})"}
    items = []
    for attr in taxonomia.atributos(categoria):
        it = _comparar_atributo(categoria, attr, ref["specs"].get(attr.clave), cand["specs"].get(attr.clave))
        if it:
            items.append(it)

    severidades = {it["severidad"] for it in items if it["severidad"]}
    if "excluye" in severidades:
        grado = "X"
    elif severidades & {"rediseno", "alta"}:
        grado = "C"
    elif "media" in severidades:
        grado = "B"
    else:
        grado = "A"

    pares = [(it["peso"], _puntaje_item(it)) for it in items]
    pares = [(p, s) for p, s in pares if s is not None]
    spec = sum(p * s for p, s in pares) / sum(p for p, _ in pares) if pares else 0.5

    # Cercanía: entre equivalentes se prefiere el que menos se pasa del original.
    proporciones = [min(1.0, 1 / it["proporcion"]) for it in items
                    if it["proporcion"] and it["estado"] == "mejor" and it["proporcion"] > 0]
    cercania = sum(proporciones) / len(proporciones) if proporciones else 1.0

    rels = [r for r in relaciones if r["origen"] == ref["pn"] and r["destino"] == cand["pn"]]
    bono_rel = min(20, sum({BONO_RELACION.get(t, 0) for t in {r["tipo"] for r in rels}}))
    misma_sub = (ref.get("datasheet") or {}).get("subcategoria") and \
        (ref.get("datasheet") or {}).get("subcategoria") == (cand.get("datasheet") or {}).get("subcategoria")
    score = 70 * spec + 5 * cercania + bono_rel + (3 if misma_sub else 0) + \
        (2 if ref["fabricante"] == cand["fabricante"] else 0)
    if grado == "X":
        score *= 0.3   # un no-sustituto nunca debe verse "casi bueno"

    perdidas = [it for it in items if it["estado"] in ("peor", "distinto")]
    ganancias = [it for it in items if it["estado"] in ("mejor", "extra")]
    a_validar = [it for it in items if it["estado"] == "desconocido"]
    return {
        "pn": cand["pn"], "grado": grado, "grado_txt": GRADOS[grado],
        "score": round(score, 1), "spec_score": round(spec, 3), "cercania": round(cercania, 3),
        "items": items, "perdidas": perdidas, "ganancias": ganancias, "a_validar": a_validar,
        "relaciones": rels, "misma_subcategoria": bool(misma_sub),
    }


def candidatos(ref: dict, productos: dict[str, dict], relaciones: list[dict],
               solo_activos: bool = True) -> list[dict]:
    """Compara contra todos los productos de la categoría y ordena por grado y score."""
    resultado = []
    for pn, cand in productos.items():
        if pn == ref["pn"] or cand["categoria"] != ref["categoria"]:
            continue
        if solo_activos and cand["status"] != "ACTIVE":
            continue
        comp = comparar(ref, cand, relaciones)
        comp["precio_usd"] = cand["precio_usd"]
        comp["stock"] = cand["stock"]
        resultado.append(comp)
    precios = [c["precio_usd"] for c in resultado if c["precio_usd"] and c["grado"] != "X"]
    minimo = min(precios) if precios else None
    for c in resultado:
        bono_precio = 5 * minimo / c["precio_usd"] if minimo and c["precio_usd"] and c["grado"] != "X" else 0
        c["score"] = round(c["score"] + bono_precio, 1)
    resultado.sort(key=lambda c: (ORDEN_GRADO[c["grado"]], -c["score"]))
    return resultado


def matriz(productos: dict[str, dict], relaciones: list[dict]) -> list[dict]:
    """Tabla plana (original, candidato) para todos los productos."""
    filas = []
    for pn, ref in productos.items():
        for rango, c in enumerate(candidatos(ref, productos, relaciones), start=1):
            filas.append({
                "original": pn, "status_original": ref["status"], "categoria": ref["categoria"],
                "candidato": c["pn"], "rango": rango, "grado": c["grado"], "score": c["score"],
                "precio_usd": c["precio_usd"], "stock": c["stock"],
                "perdidas": "; ".join(f"{i['etiqueta']}: {i['nota'] or i['sustituto_txt']}" for i in c["perdidas"]),
                "ganancias": "; ".join(f"{i['etiqueta']}: {i['original_txt']} → {i['sustituto_txt']}" for i in c["ganancias"]),
                "a_validar": "; ".join(i["etiqueta"] for i in c["a_validar"]),
                "recomendado_por_fabricante": any(r["tipo"] == "recomendado_por_fabricante" for r in c["relaciones"]),
            })
    return filas
