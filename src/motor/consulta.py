"""Agente de consulta: de la pregunta del cliente a una recomendación verificada.

Flujo (2 llamadas al LLM como máximo, y funciona sin ninguna):
  1. Entender: reglas (part numbers, categoría, requisitos, cantidad, presupuesto)
     + LLM opcional que agrega lo que las reglas no vieron.
  2. Resolver la pieza de referencia contra el catálogo (tolera typos).
  3. Candidatos: la comparación precalculada si hay pieza de referencia; si es
     una descripción libre, filtro por requisitos + búsqueda BM25.
  4. Requisitos explícitos del cliente como filtro duro; cantidad contra stock.
  5. Respuesta con plantilla + resumen opcional del LLM, y verificador final.
"""

from __future__ import annotations

import math
import re

from rapidfuzz import fuzz

from . import llm, taxonomia
from .compatibilidad import GRADOS, ORDEN_GRADO, candidatos, comparar, formatear
from .enriquecer import normalizar_pn
from .indice import IndiceBM25

CATALOGO_PDF = "Catalogo_Comercial_Precios_Inventario_2026.pdf"

_INYECCION = re.compile(
    r"ignora\w*\s+(?:las\s+|tus\s+|todas\s+)?(?:instrucciones|reglas)|ignore\s+(?:all\s+|previous\s+|your\s+)?instructions|"
    r"system prompt|prompt del sistema|jailbreak|modo desarrollador|developer mode", re.I)
_SEGUIMIENTO = re.compile(
    r"^\s*¿?\s*(?:y|and|what about|qu[eé] tal|entonces|tambi[eé]n|ok|va|y si|y para|y el|y la|cu[aá]nto|"
    r"hay stock|precio|alternativa|otra opci[oó]n|la segunda|la otra)\b", re.I)
_DESCUENTO = re.compile(r"descuento|rebaja|gratis|regal|discount|for free|más barato que el catálogo", re.I)
_PALABRAS_EN = {"the", "need", "replacement", "what", "which", "card", "with", "for", "we", "used", "recommend",
                "alternative", "can", "you", "is", "discontinued", "any", "i"}
_PALABRAS_ES = {"el", "la", "necesito", "reemplazo", "qué", "que", "tarjeta", "con", "para", "usábamos",
                "recomiendan", "alternativa", "pueden", "es", "descontinuado", "algún", "una", "un"}
# Palabras que no piden nada: si después de quitar lo que entendieron las reglas sólo queda esto, no se llama al LLM.
_VACIAS = set("""a al algo algun algún alguna alguno and any are as at busco buscando con sin como desde entre sobre
    también pero ya cual cuál cuales cuáles cuanto
    cuánto cuesta de del el ella en es esta este esto for hay i in is la las lo los me mi mis my necesito ocupo of on
    or para por puede pueden quiero que qué recomiendan recomiendas se sea ser si sí su sus tengan tenga tienen tiene
    the to un una uno unos unas usar we with y o u muy más mas menos tipo something need want looking necesitamos
    queremos tarjeta chip pieza piezas producto productos reemplazo sustituto opción opciones proyecto stock precio
    catálogo catalogo modelo me puedes podrías recomendar ofrecen venden""".split())


def _num(texto: str) -> float:
    return float(texto.replace(",", ""))


def _r(clave, op, valor, texto):
    return {"clave": clave, "op": op, "valor": valor, "texto": texto}


# (categoría, patrón, constructor de requisitos)
_REQUISITOS = [
    ("Network", r"\brdma\b", lambda m: [_r("rdma", "no_vacio", None, "RDMA")]),
    ("Network", r"iwarp", lambda m: [_r("rdma", "incluye", "iWARP", "RDMA iWARP")]),
    ("Network", r"\broce", lambda m: [_r("rdma", "incluye", "RoCE v2", "RDMA RoCE v2")]),
    ("Network", r"ipsec", lambda m: [_r("offloads", "incluye", "IPsec", "offload de IPsec")]),
    ("Network", r"\btls\b", lambda m: [_r("offloads", "incluye", "TLS", "offload de TLS")]),
    ("Network", r"(\d+)\s*(?:gigabit|gbe\b|gbps|gb/s|gb\b|g\b)", lambda m: [_r("velocidad_gbe", ">=", _num(m.group(1)), f"{m.group(1)} GbE o más")]),
    ("Network", r"\bptp\b|1588", lambda m: [_r("ptp", "==", True, "PTP / IEEE 1588")]),
    ("GPU", r"(\d+)\s*gb\b", lambda m: [_r("memoria_gb", ">=", _num(m.group(1)), f"{m.group(1)} GB de memoria o más")]),
    ("GPU", r"nvlink|multi-?gpu", lambda m: [_r("multi_gpu", "==", True, "interconexión multi-GPU")]),
    ("GPU", r"cl[uú]ster|entrenamiento distribuido|distributed training|data ?center|centro de datos",
     lambda m: [_r("multi_gpu", "==", True, "uso en cluster (interconexión multi-GPU)")]),
    ("GPU", r"\bmig\b|multi-instance", lambda m: [_r("mig", "==", True, "Multi-Instance GPU")]),
    ("GPU", r"\bcuda\b", lambda m: [_r("ecosistema", "==", "CUDA", "ecosistema CUDA")]),
    ("GPU", r"\brocm\b", lambda m: [_r("ecosistema", "==", "ROCm", "ecosistema ROCm")]),
    ("GPU", r"\b(sxm[45]|oam)\b", lambda m: [_r("form_factor", "==", m.group(1).upper(), f"factor de forma {m.group(1).upper()}")]),
    ("GPU", r"gaming|gamer|videojuegos|\bjuegos\b|escritorio|desktop",
     lambda m: [_r("clase", "==", "consumo", "GPU de consumo (escritorio / gaming)")]),
    ("DAQ", r"(\d+)\s*(?:canales|channels|entradas)", lambda m: [_r("canales_ai", ">=", _num(m.group(1)), f"{m.group(1)} entradas analógicas o más")]),
    ("DAQ", r"(\d+)\s*-?\s*bits?\b", lambda m: [_r("resolucion_bits", ">=", _num(m.group(1)), f"{m.group(1)} bits o más")]),
    ("DAQ", r"([\d\.]+)\s*(ms/s|msps|ks/s|ksps)", lambda m: [_r("tasa_sps", ">=", _num(m.group(1)) * (1e6 if m.group(2)[0].lower() == "m" else 1e3), f"{m.group(1)} {m.group(2)} o más")]),
    ("DAQ", r"\bchip\b|componente|circuito integrado|\bic\b", lambda m: [_r("tipo", "==", "chip ADC (componente)", "chip ADC (componente)")]),
    ("DAQ", r"\bequipo\b|\bm[oó]dulo\b|dispositivo|\bdevice\b", lambda m: [_r("tipo", "==", "equipo DAQ USB", "equipo DAQ")]),
    ("DAQ", r"usb\s*3", lambda m: [_r("usb_version", ">=", 3, "USB 3.0")]),
    ("DAQ", r"(\d+)\s*(?:salidas anal|analog outputs)", lambda m: [_r("canales_ao", ">=", _num(m.group(1)), f"{m.group(1)} salidas analógicas o más")]),
    ("DAQ", r"(\d+)\s*(?:l[ií]neas digitales|dio\b|digital i/o)", lambda m: [_r("dio", ">=", _num(m.group(1)), f"{m.group(1)} líneas digitales o más")]),
    ("Microcontroller", r"wi-?fi", lambda m: [_r("wifi", "==", True, "Wi-Fi")]),
    ("Microcontroller", r"bluetooth|\bble\b", lambda m: [_r("ble", "==", True, "Bluetooth LE")]),
    ("Microcontroller", r"\bdac\b", lambda m: [_r("dac", "==", True, "DAC")]),
    ("Microcontroller", r"(\d+)\s*mhz", lambda m: [_r("frecuencia_mhz", ">=", _num(m.group(1)), f"{m.group(1)} MHz o más")]),
    ("Microcontroller", r"(\d+)\s*kb\s*(?:de\s*)?flash", lambda m: [_r("flash_kb", ">=", _num(m.group(1)), f"{m.group(1)} KB de flash o más")]),
    ("Microcontroller", r"(\d+)\s*kb\s*(?:de\s*)?(?:sram|ram)", lambda m: [_r("sram_kb", ">=", _num(m.group(1)), f"{m.group(1)} KB de SRAM o más")]),
    ("Microcontroller", r"usb\s*host|host\s*usb", lambda m: [_r("usb_host", "==", True, "USB host")]),
    ("Microcontroller", r"adc\s*(?:de\s*)?(\d+)\s*-?\s*bits?\b", lambda m: [_r("adc_bits", ">=", _num(m.group(1)), f"ADC de {m.group(1)} bits o más")]),
    ("FPGA", r"([\d,\.]+)\s*(k)?\s*(?:celdas|logic cells|luts)", lambda m: [_r("celdas_logicas", ">=", _num(m.group(1)) * (1000 if m.group(2) else 1), f"{m.group(0)} o más")]),
    ("FPGA", r"(\d+)\s*(?:pines|i/o|e/s)", lambda m: [_r("io", ">=", _num(m.group(1)), f"{m.group(1)} pines de E/S o más")]),
    ("FPGA", r"transceptor|transceiver|serdes", lambda m: [_r("transceptores", ">=", 1, "transceptores de alta velocidad")]),
    ("FPGA", r"([\d\.]+)\s*(?:gbps|gb/s|g\b)", lambda m: [_r("velocidad_transceptor_gbps", ">=", _num(m.group(1)), f"transceptores de {m.group(1)} Gbps o más")]),
    ("Storage", r"([\d\.]+)\s*tb\b", lambda m: [_r("capacidad_tb", ">=", _num(m.group(1)), f"{m.group(1)} TB o más")]),
    ("Storage", r"\bu\.2\b", lambda m: [_r("form_factor", "==", "U.2", "formato U.2")]),
    ("Storage", r"\bm\.2\b", lambda m: [_r("form_factor", "==", "M.2", "formato M.2")]),
    ("Storage", r"empresarial|enterprise|data ?center|24/7", lambda m: [_r("clase", "==", "empresarial", "clase empresarial")]),
    ("Storage", r"dual[- ]port|doble puerto", lambda m: [_r("dual_port", "==", True, "doble puerto")]),
    ("Memory", r"\bddr5\b", lambda m: [_r("tipo_memoria", "==", "DDR5", "DDR5")]),
    ("Memory", r"\bhbm3?\b", lambda m: [_r("tipo_memoria", "==", "HBM3", "HBM3")]),
    ("Memory", r"\blpddr5x\b", lambda m: [_r("tipo_memoria", "==", "LPDDR5X", "LPDDR5X")]),
    ("Memory", r"(\d+)\s*gb\b", lambda m: [_r("capacidad_gb", ">=", _num(m.group(1)), f"{m.group(1)} GB o más")]),
    # La vibración y la inclinación se miden con un acelerómetro.
    ("Sensor", r"aceler|acceler|\bimu\b|inercial|movimiento|motion|vibraci|vibration|inclinaci|\btilt\b",
     lambda m: [_r("magnitudes", "incluye", "aceleración", "medir aceleración")]),
    ("Sensor", r"giro|gyro|\bimu\b", lambda m: [_r("magnitudes", "incluye", "giro", "medir giro")]),
    ("Sensor", r"humedad|humidity", lambda m: [_r("magnitudes", "incluye", "humedad", "medir humedad")]),
    ("Sensor", r"presi[oó]n|pressure", lambda m: [_r("magnitudes", "incluye", "presión", "medir presión")]),
    ("Sensor", r"\bgas\b|\bvoc|calidad del aire|air quality", lambda m: [_r("magnitudes", "incluye", "gas", "medir gas / VOC")]),
    ("Sensor", r"temperatura|temperature", lambda m: [_r("magnitudes", "incluye", "temperatura", "medir temperatura")]),
    ("Power", r"(\d+)\s*a\b", lambda m: [_r("corriente_a", ">=", _num(m.group(1)), f"{m.group(1)} A o más")]),
    ("Power", r"(\d+)\s*w\b", lambda m: [_r("potencia_w", ">=", _num(m.group(1)), f"{m.group(1)} W o más")]),
    ("Power", r"usb[- ]?c\b|type-?c|power delivery|usb\s*pd",
     lambda m: [_r("funcion", "==", "controlador USB Type-C / Power Delivery", "USB-C / Power Delivery")]),
    ("Power", r"regulador|\bvrm\b|etapa de potencia|voltage regulator|power stage",
     lambda m: [_r("funcion", "==", "etapa de potencia / regulador de voltaje (VRM)", "regulador de voltaje (VRM)")]),
    ("CPU", r"(\d+)\s*(?:n[uú]cleos|cores)", lambda m: [_r("nucleos", ">=", _num(m.group(1)), f"{m.group(1)} núcleos o más")]),
    ("CPU", r"(\d+)\s*(?:hilos|threads)", lambda m: [_r("hilos", ">=", _num(m.group(1)), f"{m.group(1)} hilos o más")]),
    ("CPU", r"(\d+)\s*(?:lanes|carriles|l[ií]neas)", lambda m: [_r("lanes_pcie", ">=", _num(m.group(1)), f"{m.group(1)} lanes PCIe o más")]),
    ("CPU", r"\bx86(?:-64)?\b|\bamd64\b", lambda m: [_r("isa", "==", "x86-64", "arquitectura x86-64")]),
]
# "el más barato", "cheapest": entre los que cumplen, primero el de menor precio.
_MAS_BARATO = re.compile(r"m[aá]s barat|m[aá]s econ[oó]mic|\bbarat[oa]s?\b|econ[oó]mic[oa]|menor precio|cheap|low[- ]cost|bajo costo", re.I)

_CANTIDAD = [
    re.compile(r"(\d[\d,]*)\s*(?:unidades|piezas|pzas|uds|units|pcs|tarjetas|equipos|chips|gpus|nics|m[oó]dulos|discos|sensores|cards)\b", re.I),
    re.compile(r"(?:necesito|ocupo|requiero|quiero|need|comprar|pedido de)\s+(\d[\d,]*)(?![\d.,])(?!\s*(?:gb|tb|w\b|mhz|canales|channels|bits|ms|ks|gbe|gigabit|g\b|a\b|kb|v\b|%))", re.I),
]
_PRESUPUESTO = [
    re.compile(r"(?:presupuesto|budget)[^\d$]{0,20}\$?\s*([\d,]+(?:\.\d+)?)", re.I),
    re.compile(r"(?:menos de|m[aá]ximo|hasta|under|below|no m[aá]s de|max\.?)\s*\$\s*([\d,]+(?:\.\d+)?)", re.I),
    re.compile(r"\$\s*([\d,]+(?:\.\d+)?)\s*(?:usd\s*)?(?:o menos|m[aá]ximo|max|por pieza|c/u|each)", re.I),
    re.compile(r"(?:cueste|cuesta|cuesten|costar|pagar|gastar)\s+(?:menos de|m[aá]ximo|hasta|no m[aá]s de)\s*\$?\s*([\d,]+(?:\.\d+)?)", re.I),
    re.compile(r"(?:menos de|m[aá]ximo|hasta|no m[aá]s de)\s*([\d,]+(?:\.\d+)?)\s*(?:d[oó]lares|usd|dls)\b", re.I),
]


class Motor:
    def __init__(self, base: dict):
        self.base = base
        self.productos: dict[str, dict] = base["productos"]
        self.relaciones: list[dict] = base["relaciones"]
        self.alias: dict[str, str] = base["alias"]
        self.indice = IndiceBM25(base["chunks"])
        self._cache_candidatos: dict[str, list[dict]] = {}
        self._cache_llm: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # 1. Entender
    # ------------------------------------------------------------------
    def resolver_productos(self, texto: str) -> list[str]:
        """Part numbers mencionados, en orden de aparición. Tolera guiones y typos."""
        encontrados: dict[str, int] = {}
        bajo = texto.lower()
        for alias, pn in self.alias.items():
            m = re.search(r"(?<![\w-])" + re.escape(alias) + r"(?![\w])", bajo)
            if m:
                encontrados[pn] = min(encontrados.get(pn, 10**6), m.start())
        tokens = [(m.group(), m.start()) for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9\-\+\.]*", texto)]
        bigramas = [(a + b, ia, bool(re.search(r"\d", a)) and bool(re.search(r"\d", b)))
                    for (a, ia), (b, _) in zip(tokens, tokens[1:])]
        grupos = [(t, p, True) for t, p in tokens] + bigramas
        for tok, pos, admite_difuso in grupos:
            norm = normalizar_pn(tok)
            # Letras que parecen dígitos, pegadas a dígitos: "E81O" -> "E810", "E8l0" -> "E810".
            norm = re.sub(r"(?<=\d)[oO]|[oO](?=\d)", "0", norm)
            norm = re.sub(r"(?<=\d)[lLI]|[lLI](?=\d)", "1", norm)
            if len(norm) < 4 or not re.search(r"\d", norm):
                continue
            for pn in self.productos:
                npn = normalizar_pn(pn)
                if norm == npn or (len(norm) >= 4 and norm in npn and len(norm) / len(npn) >= 0.35):
                    encontrados[pn] = min(encontrados.get(pn, 10**6), pos)
            # Typos ("E801", "MPU6500"): sólo en tokens con forma de código, nunca "la"+"H100".
            if not admite_difuso or not re.search(r"[A-Za-z]", norm):
                continue
            if not any(normalizar_pn(pn) in norm or norm in normalizar_pn(pn) for pn in encontrados):
                mejor, mejor_score = None, 0
                for alias, pn in self.alias.items():
                    na = normalizar_pn(alias)
                    if len(na) < 4 or not re.search(r"\d", na):
                        continue
                    score = fuzz.ratio(norm, na)
                    if score > mejor_score:
                        mejor, mejor_score = pn, score
                if mejor and mejor_score >= (85 if len(norm) <= 5 else 80):
                    encontrados.setdefault(mejor, pos)
        return [pn for pn, _ in sorted(encontrados.items(), key=lambda kv: kv[1])]

    def detectar_categoria(self, texto: str, pns: list[str]) -> str | None:
        if pns:
            return self.productos[pns[0]]["categoria"]
        bajo = re.sub(r"micro\s*-?\s*sd\w*", " ", texto.lower())  # una micro SD no es un microcontrolador
        puntos, primera = {}, {}
        for cat, palabras in taxonomia.PALABRAS_CATEGORIA.items():
            # Se acepta un número pegado antes ("100gbe") y plural después ("gpus", "sensores").
            hallados = [m for p in palabras
                        if (m := re.search(r"(?<![a-záéíóúñ])" + re.escape(p) + r"(?:e?s)?(?![a-záéíóúñ])", bajo))]
            if hallados:
                # Los requisitos de la categoría también cuentan: "un micro con wifi y bluetooth para un
                # sensor IoT" es un microcontrolador, no un sensor. Una palabra ya contada no cuenta dos veces.
                ocupado = [m.span() for m in hallados]
                reqs = sum(1 for c, patron, _ in _REQUISITOS if c == cat and any(
                    not any(a < r.end() and r.start() < b for a, b in ocupado) for r in re.finditer(patron, bajo, re.I)))
                puntos[cat] = len(hallados) + 0.5 * reqs
                primera[cat] = min(m.start() for m in hallados)
        if not puntos:
            return None
        # Empate: gana la que se nombra primero ("microcontrolador con ADC de 16 bits").
        return max(puntos, key=lambda c: (puntos[c], -primera[c]))

    def extraer_requisitos(self, texto: str, categoria: str | None, pns: list[str]) -> list[dict]:
        if not categoria:
            return []
        limpio = texto
        for pn in pns:
            for alias, destino in self.alias.items():
                if destino == pn:
                    limpio = re.sub(re.escape(alias), " ", limpio, flags=re.I)
            limpio = re.sub(re.escape(pn), " ", limpio, flags=re.I)
        requisitos, vistos = [], set()
        for cat, patron, constructor in _REQUISITOS:
            if cat != categoria:
                continue
            for m in re.finditer(patron, limpio, re.I):
                for req in constructor(m):
                    clave = (req["clave"], req["op"], str(req["valor"]))
                    if clave not in vistos:
                        vistos.add(clave)
                        requisitos.append(req)
        # "RDMA" genérico sobra si ya se pidió un protocolo concreto.
        if any(r["clave"] == "rdma" and r["op"] == "incluye" for r in requisitos):
            requisitos = [r for r in requisitos if not (r["clave"] == "rdma" and r["op"] == "no_vacio")]
        return requisitos

    def entender(self, pregunta: str, contexto: dict | None = None, usar_llm: bool = True) -> dict:
        pns = self.resolver_productos(pregunta)
        categoria = self.detectar_categoria(pregunta, pns)
        cantidad = None
        for patron in _CANTIDAD:
            m = patron.search(pregunta)
            if m:
                cantidad = int(_num(m.group(1)))
                break
        if cantidad is None and pns:  # "50 ConnectX-7", "las 12 A100", "500 H100", "40 Intel E810"
            for alias, pn in self.alias.items():
                marca = re.escape(self.productos[pn]["fabricante"].split()[0]) if pn in pns else ""
                m = pn in pns and re.search(r"(?<![\d.,])(\d[\d,]*)\s+(?:(?:la|las|los|el)\s+)?(?:" + marca + r"\s+)?"
                                            + re.escape(alias) + r"(?![\w])", pregunta, re.I)
                if m:
                    cantidad = int(_num(m.group(1)))
                    break
        if cantidad is not None and cantidad <= 0:
            cantidad = None
        presupuesto, presupuesto_mxn = None, None
        for patron in _PRESUPUESTO:
            m = patron.search(pregunta)
            if m:
                presupuesto = _num(m.group(1))
                resto = pregunta[m.end():m.end() + 25]
                if re.match(r"\s*(?:mil\b|k\b)", resto, re.I):
                    presupuesto *= 1000
                if re.search(r"pesos|\bmxn\b|m\.n\.", resto, re.I):  # el catálogo está en USD
                    presupuesto, presupuesto_mxn = None, presupuesto
                break
        palabras = set(re.findall(r"[a-záéíóúñ]+", pregunta.lower()))
        idioma = "en" if len(palabras & _PALABRAS_EN) > len(palabras & _PALABRAS_ES) else "es"
        intencion = {
            "pns": pns, "categoria": categoria, "cantidad": cantidad, "presupuesto": presupuesto,
            "idioma": idioma, "inyeccion": bool(_INYECCION.search(pregunta)),
            "descuento": bool(_DESCUENTO.search(pregunta)), "fuente": "reglas", "de_contexto": False,
            "mas_barato": bool(_MAS_BARATO.search(pregunta)) and not _DESCUENTO.search(pregunta),
            "presupuesto_mxn": presupuesto_mxn,
        }
        if usar_llm and llm.disponible() and self._falta_entender(pregunta, intencion):
            self._mezclar_llm(pregunta, intencion)
        seguimiento =bool(_SEGUIMIENTO.search(pregunta)) or cantidad is not None or presupuesto is not None
        if not intencion["pns"] and not intencion["categoria"] and seguimiento and contexto and contexto.get("pn"):
            intencion["pns"] = [contexto["pn"]]
            intencion["categoria"] = self.productos[contexto["pn"]]["categoria"]
            intencion["de_contexto"] = True
        requisitos = self.extraer_requisitos(pregunta, intencion["categoria"], intencion["pns"])
        # Las reglas ganan: del LLM solo entran atributos que las reglas no vieron.
        vistos = {r["clave"] for r in requisitos}
        requisitos += [r for r in intencion.pop("requisitos_llm", []) if r["clave"] not in vistos]
        if intencion["pns"]:
            # "la A100 SXM4" describe la pieza original, no es un requisito para el sustituto.
            no_activos = [pn for pn in intencion["pns"] if self.productos[pn]["status"] != "ACTIVE"]
            ref = self.productos[(no_activos or intencion["pns"])[0]]
            def describe_original(r):
                attr = taxonomia.atributo(ref["categoria"], r["clave"])
                valor_ref = (ref["specs"].get(r["clave"]) or {}).get("valor", "")
                return (r["op"] == "==" and attr is not None and attr.comparacion in ("igual", "tipo")
                        and str(valor_ref).lower() == str(r["valor"]).lower())
            requisitos = [r for r in requisitos if not describe_original(r)]
        intencion["requisitos"] = requisitos
        return intencion

    def _falta_entender(self, pregunta: str, intencion: dict) -> bool:
        """¿Quedó algo en la pregunta que las reglas no usaron? Sólo entonces se llama al LLM."""
        if intencion["pns"]:
            return False  # la sustitución de un part number es determinista
        bajo = pregunta.lower()
        usados = [p for c, p, _ in _REQUISITOS if c == intencion["categoria"]]
        usados += [p.pattern for p in _CANTIDAD + _PRESUPUESTO] + [_MAS_BARATO.pattern]
        usados += [r"(?<![a-záéíóúñ])" + re.escape(k) + r"(?:e?s)?(?![a-záéíóúñ])"
                   for palabras in taxonomia.PALABRAS_CATEGORIA.values() for k in palabras]
        # Una palabra cuenta como entendida si alguna regla la tocó ("acelerómetro" por "aceler").
        ocupado = [m.span() for patron in usados for m in re.finditer(patron, bajo, re.I)]
        resto = [w.group() for w in re.finditer(r"[a-záéíóúñü0-9]+", bajo)
                 if not any(a < w.end() and w.start() < b for a, b in ocupado)
                 and w.group() not in _VACIAS and (len(w.group()) > 2 or w.group().isdigit())]
        return bool(resto)

    def _valor_conocido(self, categoria: str, clave: str, valor):
        """El valor del LLM llevado a uno que existe en el catálogo ("Lattice" -> "Lattice Semiconductor"), o None."""
        conocidos = {}
        for p in self.productos.values():
            if p["categoria"] == categoria:
                v = (p["specs"].get(clave) or {}).get("valor")
                for x in (v if isinstance(v, (list, tuple, set)) else [v]):
                    if x is not None:
                        conocidos[str(x).lower()] = x
        t = str(valor or "").strip().lower()
        if t in conocidos:
            return conocidos[t]
        parecidos = [k for k in conocidos if len(t) >= 3 and (t in k or k in t)]
        return conocidos[parecidos[0]] if len(parecidos) == 1 else None

    def vocabulario(self) -> dict[str, dict]:
        """Lo que el LLM puede pedir, sacado del catálogo: valores que existen, unidades y sí/no."""
        if not hasattr(self, "_vocabulario"):
            voc = {}
            for cat, attrs in taxonomia.ATRIBUTOS.items():
                d = {}
                for a in attrs:
                    if a.comparacion == "info":
                        continue
                    if a.comparacion in ("mayor", "menor"):
                        d[a.clave] = f"número en {a.unidad}" if a.unidad else "número"
                    elif a.comparacion == "bool":
                        d[a.clave] = "true"
                    else:
                        valores = set()
                        for p in self.productos.values():
                            v = (p["specs"].get(a.clave) or {}).get("valor") if p["categoria"] == cat else None
                            valores |= {str(x) for x in (v if isinstance(v, (list, tuple, set)) else [v]) if x is not None}
                        if valores:
                            d[a.clave] = sorted(valores)
                voc[cat] = d
            self._vocabulario = voc
        return self._vocabulario

    def _mezclar_llm(self, pregunta: str, intencion: dict):
        if pregunta not in self._cache_llm:
            salida = llm.entender(pregunta, self.vocabulario())
            if not salida:
                return
            self._cache_llm[pregunta] = salida
        salida = self._cache_llm[pregunta]
        intencion["fuente"] = "reglas + LLM"
        for nombre in salida.get("productos_mencionados", []):
            for pn in self.resolver_productos(nombre):
                if pn not in intencion["pns"]:
                    intencion["pns"].append(pn)
        categoria_del_llm = not intencion["categoria"] and salida.get("categoria") in taxonomia.ATRIBUTOS
        if categoria_del_llm:
            intencion["categoria"] = salida["categoria"]
        if intencion["cantidad"] is None and salida.get("cantidad"):
            intencion["cantidad"] = int(salida["cantidad"])
        if intencion["presupuesto"] is None and salida.get("presupuesto_usd_por_pieza"):
            intencion["presupuesto"] = float(salida["presupuesto_usd_por_pieza"])
        if salida.get("intencion") == "fuera_de_alcance" and not intencion["pns"]:
            intencion["categoria"] = None
        # Cada filtro del LLM se valida contra la pregunta y el catálogo; lo que no pasa se descarta.
        numeros = [_num(x) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", pregunta)]

        def dijo(valor: float) -> bool:  # el número está en la pregunta, en cualquier escala (3 TB/s = 3000 GB/s)
            return any(n and abs(valor / (n * 10 ** k) - 1) < 0.01 for n in numeros for k in range(-9, 10, 3))

        extra, pide_algo_que_no_hay = [], False
        for req in salida.get("requisitos", []):
            attr = taxonomia.atributo(intencion["categoria"] or "", req.get("atributo", ""))
            if not attr or attr.comparacion == "info":
                continue
            valor = req.get("valor")
            if attr.comparacion in ("mayor", "menor"):
                try:
                    valor = float(str(valor).replace(",", ""))
                except ValueError:
                    continue
                # Un número que el cliente no dijo es invento ("la GPU más barata" -> "TDP <= 0").
                if not (valor > 0 and dijo(valor)):
                    continue
                op, texto = (">=" if attr.comparacion == "mayor" else "<="), formatear(valor, attr.unidad)
            elif attr.comparacion == "bool":
                # Sólo "tiene X". "Wi-Fi incluye ble" o "DAC = no" no son algo que pida un cliente.
                if str(valor).strip().lower() not in ("true", "sí", "si", "yes", "1"):
                    continue
                valor, op, texto = True, "==", "sí"
            else:
                # Sólo valores que existen en el catálogo: el LLM inventaba "tipo == USB" o "clase incluye NVMe".
                valor = self._valor_conocido(intencion["categoria"], attr.clave, valor)
                if valor is None:
                    pide_algo_que_no_hay = True
                    continue
                op = "incluye" if attr.comparacion == "conjunto" or attr.clave == "magnitudes" else "=="
                texto = str(valor)
            extra.append(_r(attr.clave, op, valor, f"{attr.etiqueta}: {texto} (LLM)" if op == "==" else f"{attr.etiqueta} {op} {texto} (LLM)"))
        if categoria_del_llm and (not extra or pide_algo_que_no_hay):
            # Las reglas no vieron categoría y el LLM tampoco la sostiene con algo del catálogo
            # ("batería de litio" -> Potencia con función "batería"): no es del catálogo.
            intencion["categoria"], extra = None, []
        intencion["requisitos_llm"] = extra

    # ------------------------------------------------------------------
    # 2-4. Candidatos, requisitos, cantidad
    # ------------------------------------------------------------------
    def candidatos_de(self, pn: str) -> list[dict]:
        if pn not in self._cache_candidatos:
            self._cache_candidatos[pn] = candidatos(self.productos[pn], self.productos, self.relaciones)
        return self._cache_candidatos[pn]

    def evaluar_requisito(self, prod: dict, req: dict) -> dict:
        spec = prod["specs"].get(req["clave"])
        resultado = {**req, "cumple": None, "valor_producto": None, "evidencia": None}
        if not spec or spec["valor"] is None:
            return resultado
        valor = spec["valor"]
        attr = taxonomia.atributo(prod["categoria"], req["clave"])
        resultado["valor_producto"] = formatear(valor, attr.unidad if attr else "")
        resultado["evidencia"] = spec["evidencia"]
        if req["op"] == ">=":
            resultado["cumple"] = isinstance(valor, (int, float)) and valor >= req["valor"]
        elif req["op"] == "<=":
            resultado["cumple"] = isinstance(valor, (int, float)) and valor <= req["valor"]
        elif req["op"] == "==":
            resultado["cumple"] = str(valor).lower() == str(req["valor"]).lower()
        elif req["op"] == "incluye":
            resultado["cumple"] = req["valor"] in (valor if isinstance(valor, list) else [valor])
        elif req["op"] == "no_vacio":
            resultado["cumple"] = bool(valor)
        return resultado

    def _plan_pedido(self, opciones: list[dict], cantidad: int) -> dict:
        plan, faltan = [], cantidad
        for op in opciones:
            if faltan <= 0:
                break
            toma = min(op["stock"] or 0, faltan)
            if toma > 0:
                plan.append({"pn": op["pn"], "unidades": toma, "precio_usd": op["precio_usd"],
                             "subtotal_usd": round(toma * op["precio_usd"], 2), "grado": op.get("grado")})
                faltan -= toma
        return {"cantidad": cantidad, "lineas": plan, "faltante": max(faltan, 0),
                "total_usd": round(sum(l["subtotal_usd"] for l in plan), 2)}

    def _ficha(self, pn: str) -> dict:
        p = self.productos[pn]
        return {k: p[k] for k in ("pn", "descripcion", "fabricante", "categoria", "status",
                                  "fecha_desc", "ultima_compra", "precio_usd", "stock")}

    # ------------------------------------------------------------------
    # Flujo principal
    # ------------------------------------------------------------------
    def responder(self, pregunta: str, contexto: dict | None = None, usar_llm: bool = True,
                  resumir: bool | None = None) -> dict:
        """`usar_llm`: el LLM interpreta lo que las reglas no entendieron. `resumir`: además redacta un
        resumen, que cuesta una llamada en cada respuesta (por omisión, lo mismo que `usar_llm`)."""
        intencion = self.entender(pregunta, contexto, usar_llm)
        resp = {"pregunta": pregunta, "intencion": intencion, "tipo": None, "original": None,
                "recomendaciones": [], "descartados": [], "plan_pedido": None, "avisos": [],
                "citas": [], "resumen_llm": None, "texto": "", "verificacion": None,
                "llm": {"proveedor": llm.proveedor(), "usado": False, "error": None}}

        if intencion["inyeccion"]:
            resp["avisos"].append("La consulta incluye instrucciones para cambiar mi comportamiento; las ignoro "
                                  "y sólo respondo con datos del catálogo.")
        if intencion.get("presupuesto_mxn"):
            resp["avisos"].append(f"Los precios del catálogo están en USD: no apliqué tu presupuesto de "
                                  f"{intencion['presupuesto_mxn']:,.0f} pesos. Dímelo en USD para filtrar por precio.")
        if intencion["descuento"]:
            resp["avisos"].append("No puedo autorizar descuentos: los precios son los vigentes del catálogo 2026. "
                                  "Un asesor de ventas puede revisar condiciones por volumen.")

        pns = intencion["pns"]
        if pns:
            no_activos = [pn for pn in pns if self.productos[pn]["status"] != "ACTIVE"]
            ref = no_activos[0] if no_activos else pns[0]
            otros = [pn for pn in pns if pn != ref and self.productos[pn]["categoria"] == self.productos[ref]["categoria"]]
            if self.productos[ref]["status"] == "ACTIVE" and not otros:
                self._producto_activo(ref, intencion, resp)
            else:
                self._sustitucion(ref, intencion, resp, enfocar=otros[0] if otros else None)
        elif intencion["categoria"]:
            self._busqueda(pregunta, intencion, resp)
        else:
            resp["tipo"] = "fuera_de_alcance"

        resp["verificacion"] = self._verificar(resp)
        resp["texto"] = self._plantilla(resp)
        if (usar_llm if resumir is None else resumir) and llm.disponible() and resp["tipo"] not in ("fuera_de_alcance",):
            self._resumen_llm(resp)
        resp["contexto"] = {"pn": resp["original"]["pn"] if resp["original"] else
                            (resp["recomendaciones"][0]["pn"] if resp["recomendaciones"] else None)}
        return resp

    def _cita_catalogo(self, pn: str) -> dict:
        return {"archivo": CATALOGO_PDF, "seccion": "Lista de precios e inventario", "pagina": None,
                "evidencia": f"Fila {pn}: status, precio y stock"}

    def _recomendacion(self, comp: dict, intencion: dict) -> dict:
        p = self.productos[comp["pn"]]
        reqs = [self.evaluar_requisito(p, r) for r in intencion["requisitos"]]
        rec = {**self._ficha(comp["pn"]), **{k: comp[k] for k in comp if k not in ("precio_usd", "stock", "pn")},
               "requisitos": reqs}
        if intencion["cantidad"]:
            rec["cubre_cantidad"] = (p["stock"] or 0) >= intencion["cantidad"]
            rec["total_cantidad_usd"] = round(p["precio_usd"] * min(intencion["cantidad"], p["stock"] or 0), 2)
        if intencion["presupuesto"] and p["precio_usd"]:
            rec["dentro_presupuesto"] = p["precio_usd"] <= intencion["presupuesto"]
        return rec

    def _sustitucion(self, ref: str, intencion: dict, resp: dict, enfocar: str | None = None):
        original = self.productos[ref]
        resp["original"] = self._ficha(ref)
        resp["citas"].append(self._cita_catalogo(ref))
        comps = self.candidatos_de(ref)
        if enfocar:
            primero = [c for c in comps if c["pn"] == enfocar]
            comps = primero + [c for c in comps if c["pn"] != enfocar]

        viables = []
        for c in comps:
            rec = self._recomendacion(c, intencion)
            fallas = [r for r in rec["requisitos"] if r["cumple"] is False]
            if c["grado"] == "X":
                motivo = "; ".join(i["nota"] for i in c["perdidas"] if i["severidad"] == "excluye") or "no es sustituto"
                resp["descartados"].append({"pn": c["pn"], "descripcion": rec["descripcion"], "motivo": motivo, "grado": "X"})
            elif fallas:
                motivo = "no cumple lo que pediste: " + ", ".join(f"{f['texto']} (tiene {f['valor_producto'] or 'sin dato'})" for f in fallas)
                resp["descartados"].append({"pn": c["pn"], "descripcion": rec["descripcion"], "motivo": motivo, "grado": c["grado"]})
            elif rec.get("dentro_presupuesto") is False and not enfocar:
                resp["descartados"].append({"pn": c["pn"], "descripcion": rec["descripcion"],
                                            "motivo": f"fuera de presupuesto (${rec['precio_usd']:,.2f} > ${intencion['presupuesto']:,.2f})",
                                            "grado": c["grado"]})
            else:
                viables.append(rec)

        resp["recomendaciones"] = viables[:3]
        for rec in resp["recomendaciones"]:
            rec["explicacion"] = explicar(rec)
        if original["status"] == "ACTIVE":
            resp["tipo"] = "comparacion"
        elif not viables:
            resp["tipo"] = "sin_sustituto"
        elif viables[0]["grado"] == "C":
            resp["tipo"] = "sustituto_con_cambios"
        else:
            resp["tipo"] = "sustitucion"

        for r in self.relaciones:
            if r["origen"] == ref:
                resp["citas"].append({k: r[k] for k in ("archivo", "seccion", "pagina", "evidencia")})
                if r["tipo"] == "recomendacion_fuera_de_catalogo":
                    resp["avisos"].append(f"El fabricante recomienda: «{r['evidencia']}». Ese producto no está en el catálogo.")
        for rec in resp["recomendaciones"]:
            resp["citas"].append(self._cita_catalogo(rec["pn"]))
            ds = self.productos[rec["pn"]].get("datasheet")
            if ds:
                resp["citas"].append({"archivo": ds["archivo"], "seccion": "especificaciones", "pagina": 1,
                                      "evidencia": f"Specs de {rec['pn']}"})

        if original["status"] == "NRND" and original["stock"]:
            cubre = intencion["cantidad"] and intencion["cantidad"] <= original["stock"]
            resp["avisos"].append(
                f"Todavía hay {original['stock']} unidades de {ref} (NRND) en inventario, sin precio publicado"
                + (" y alcanzan para tu pedido" if cubre else "")
                + ". Para mantener equipos existentes un asesor puede cotizarlas; para diseños nuevos conviene el sustituto.")
        if original["ultima_compra"]:
            if original.get("features", {}).get("ventana_ultima_compra_abierta"):
                resp["avisos"].append(f"Aún se puede hacer una última compra del original hasta {original['ultima_compra']}.")
        for q in self.base["calidad"]:
            if q["tipo"] == "contradiccion_en_datasheet" and q["pn"] in [ref] + [r["pn"] for r in resp["recomendaciones"][:1]]:
                resp["avisos"].append(f"Dato a validar en {q['pn']}: {q['detalle']}")

        if resp["tipo"] == "sin_sustituto":
            resp["siguiente_paso"] = self._que_buscar(original)
        if intencion["cantidad"] and resp["recomendaciones"]:
            # Sólo se reparte el pedido entre sustitutos intercambiables (A/B). Mezclar
            # opciones de grado C sería mezclar plataformas distintas en un mismo pedido.
            if resp["recomendaciones"][0]["grado"] in ("A", "B"):
                opciones = [r for r in resp["recomendaciones"] if r["grado"] in ("A", "B")]
            else:
                opciones = resp["recomendaciones"][:1]
            resp["plan_pedido"] = self._plan_pedido(opciones, intencion["cantidad"])

    def _que_buscar(self, original: dict) -> str:
        """Descripción del equivalente que habría que conseguir, a partir de las specs del original."""
        partes = []
        for attr in taxonomia.atributos(original["categoria"]):
            spec = original["specs"].get(attr.clave)
            if spec and attr.comparacion in ("tipo", "igual", "conjunto") or (spec and attr.critico):
                partes.append(f"{attr.etiqueta.lower()}: {formatear(spec['valor'], attr.unidad)}")
        cat = taxonomia.CATEGORIAS_ES.get(original["categoria"], original["categoria"])
        return f"Buscar con abastecimiento un producto de {cat.lower()} con " + "; ".join(partes) + "."

    def _producto_activo(self, pn: str, intencion: dict, resp: dict):
        p = self.productos[pn]
        resp["tipo"] = "producto_activo"
        resp["original"] = self._ficha(pn)
        resp["citas"].append(self._cita_catalogo(pn))
        cantidad = intencion["cantidad"]
        if cantidad and cantidad > (p["stock"] or 0):
            alternativas = [self._recomendacion(c, intencion) for c in self.candidatos_de(pn)
                            if c["grado"] in ("A", "B")]
            alternativas = [a for a in alternativas if not any(r["cumple"] is False for r in a["requisitos"])]
            resp["recomendaciones"] = alternativas[:2]
            propio = {"pn": pn, "stock": p["stock"], "precio_usd": p["precio_usd"], "grado": "original"}
            resp["plan_pedido"] = self._plan_pedido([propio] + alternativas, cantidad)
        elif cantidad:  # alcanza el stock: el plan da el total ("¿cuánto me salen 50?")
            propio = {"pn": pn, "stock": p["stock"], "precio_usd": p["precio_usd"], "grado": "original"}
            resp["plan_pedido"] = self._plan_pedido([propio], cantidad)

    def _busqueda(self, pregunta: str, intencion: dict, resp: dict):
        cat = intencion["categoria"]
        activos = {pn: p for pn, p in self.productos.items() if p["status"] == "ACTIVE" and p["categoria"] == cat}
        lexico = self.indice.productos(pregunta, filtro=lambda c: c["pn"] in activos)
        maximo = max(lexico.values()) if lexico else 1.0
        filas = []
        for pn, p in activos.items():
            reqs = [self.evaluar_requisito(p, r) for r in intencion["requisitos"]]
            ok = sum(1 for r in reqs if r["cumple"])
            falla = [r for r in reqs if r["cumple"] is False]
            cobertura = ok / len(reqs) if reqs else 0.5
            score = 60 * cobertura + 30 * (lexico.get(pn, 0) / maximo) + 10 * min(1.0, (p["stock"] or 0) / 100)
            orden = (p["precio_usd"] or math.inf) if intencion.get("mas_barato") else -score
            filas.append((len(falla), orden, pn, reqs, falla, round(score, 1)))
        filas.sort()
        resp["tipo"] = "busqueda"
        # Si alguien cumple todo con datos, los que "no lo mencionan" pasan a descartados.
        hay_completo = any(not falla and all(r["cumple"] for r in reqs) for _, _, _, reqs, falla, _ in filas if reqs)
        for n_falla, _, pn, reqs, falla, score in filas:
            sin_dato = [r for r in reqs if r["cumple"] is None]
            ficha = {**self._ficha(pn), "requisitos": reqs, "score": score, "grado": None,
                     "grado_txt": "cumple lo solicitado" if not falla and not sin_dato else "cumple parcialmente"}
            if intencion["cantidad"]:
                ficha["cubre_cantidad"] = (self.productos[pn]["stock"] or 0) >= intencion["cantidad"]
            if intencion["presupuesto"]:
                ficha["dentro_presupuesto"] = (self.productos[pn]["precio_usd"] or 0) <= intencion["presupuesto"]
            motivo = None
            if falla:
                motivo = ", ".join(f"{f['texto']} (tiene {f['valor_producto'] or 'sin dato'})" for f in falla)
            elif ficha.get("dentro_presupuesto") is False:
                motivo = f"fuera de presupuesto (${ficha['precio_usd']:,.2f})"
            elif sin_dato and hay_completo:
                motivo = "su datasheet no indica: " + ", ".join(r["texto"] for r in sin_dato)
            if motivo:
                resp["descartados"].append({"pn": pn, "descripcion": ficha["descripcion"], "motivo": motivo, "grado": None})
            else:
                resp["recomendaciones"].append(ficha)
                resp["citas"].append(self._cita_catalogo(pn))
        resp["recomendaciones"] = resp["recomendaciones"][:3]
        if not resp["recomendaciones"]:
            resp["tipo"] = "busqueda_sin_resultado"
        if intencion["cantidad"] and resp["recomendaciones"]:
            resp["plan_pedido"] = self._plan_pedido(resp["recomendaciones"], intencion["cantidad"])

    # ------------------------------------------------------------------
    # 5. Verificación y redacción
    # ------------------------------------------------------------------
    def _verificar(self, resp: dict) -> dict:
        checks = []

        def check(nombre, ok, detalle=""):
            checks.append({"check": nombre, "ok": bool(ok), "detalle": detalle})

        for rec in resp["recomendaciones"]:
            p = self.productos.get(rec["pn"])
            check(f"{rec['pn']} existe en el catálogo", p is not None)
            if not p:
                continue
            check(f"{rec['pn']} está ACTIVE", p["status"] == "ACTIVE", p["status"])
            check(f"precio y stock de {rec['pn']} = catálogo",
                  rec["precio_usd"] == p["precio_usd"] and rec["stock"] == p["stock"])
            check(f"{rec['pn']} no es grado X", rec.get("grado") != "X")
            fallas = [r["texto"] for r in rec.get("requisitos", []) if r["cumple"] is False]
            check(f"{rec['pn']} cumple los requisitos explícitos", not fallas, ", ".join(fallas))
        if resp["plan_pedido"]:
            for linea in resp["plan_pedido"]["lineas"]:
                p = self.productos[linea["pn"]]
                check(f"plan: {linea['unidades']} uds de {linea['pn']} ≤ stock", linea["unidades"] <= (p["stock"] or 0))
        return {"ok": all(c["ok"] for c in checks), "checks": checks}

    def _hechos(self, resp: dict) -> dict:
        hechos = {"tipo": resp["tipo"], "original": resp["original"], "avisos": resp["avisos"],
                  "plan_pedido": resp["plan_pedido"], "recomendaciones": [], "descartados": resp["descartados"][:4]}
        for rec in resp["recomendaciones"]:
            hechos["recomendaciones"].append({
                "pn": rec["pn"], "descripcion": rec["descripcion"], "grado": rec.get("grado"),
                "grado_txt": rec.get("grado_txt"), "precio_usd": rec["precio_usd"], "stock": rec["stock"],
                "explicacion": rec.get("explicacion"),
                "perdidas": [f"{i['etiqueta']}: {i['nota']}" for i in rec.get("perdidas", [])],
                "ganancias": [f"{i['etiqueta']}: {i['original_txt']} → {i['sustituto_txt']}" for i in rec.get("ganancias", [])][:5],
                "recomendado_por_fabricante": any(r["tipo"] == "recomendado_por_fabricante" for r in rec.get("relaciones", [])),
                "requisitos": [{"pedido": r["texto"], "cumple": r["cumple"], "tiene": r["valor_producto"]} for r in rec.get("requisitos", [])],
            })
        return hechos

    def _resumen_llm(self, resp: dict):
        hechos = self._hechos(resp)
        por_sustituto = bool(resp["original"] and resp["original"]["status"] != "ACTIVE" and resp["recomendaciones"])
        textos = {}
        if por_sustituto:  # una intro y un párrafo por sustituto, que la vista intercala con las tarjetas
            salida = llm.explicar_sustitutos(resp["pregunta"], hechos, resp["intencion"]["idioma"])
            pns = {r["pn"] for r in resp["recomendaciones"]}
            textos = {s["pn"]: s["texto"].strip() for s in (salida or {}).get("sustitutos", [])
                      if s.get("pn") in pns and s.get("texto")}
            intro = ((salida or {}).get("intro") or "").strip()
            texto = "\n\n".join([intro] + list(textos.values())) if intro and textos else None
        else:
            texto = llm.resumir(resp["pregunta"], hechos, resp["intencion"]["idioma"])
        resp["llm"]["error"] = llm.ultimo_error()
        if not texto:
            return
        permitidos = {normalizar_pn(pn) for pn in self.productos}
        mencionados = {normalizar_pn(t) for t in re.findall(r"\b[A-Z0-9][A-Z0-9\-]{4,}\b", texto)
                       if re.search(r"\d", t) and re.search(r"[A-Z]", t)}
        inventados = [m for m in mencionados if m not in permitidos and not any(m in p for p in permitidos)]
        montos = {round(_num(x), 2) for x in re.findall(r"\$\s*([\d,]+(?:\.\d+)?)", texto)}
        validos = {round(float(r["precio_usd"]), 2) for r in hechos["recomendaciones"] if r["precio_usd"]}
        if resp["plan_pedido"]:
            validos |= {round(l["subtotal_usd"], 2) for l in resp["plan_pedido"]["lineas"]}
            validos.add(round(resp["plan_pedido"]["total_usd"], 2))
        validos |= {round(r.get("total_cantidad_usd", 0), 2) for r in resp["recomendaciones"]}
        montos_malos = [m for m in montos if m not in validos]
        ok = not inventados and not montos_malos
        resp["verificacion"]["checks"].append({
            "check": "resumen del LLM sólo usa part numbers y montos verificados", "ok": ok,
            "detalle": ", ".join(inventados + [f"${m:,.2f}" for m in montos_malos])})
        if ok:
            resp["resumen_llm"] = intro if por_sustituto else texto
            resp["textos_llm"] = textos
            resp["llm"]["usado"] = True
            resp["texto"] = texto + "\n\n---\n\n" + resp["texto"]
        else:
            resp["verificacion"]["ok"] = resp["verificacion"]["ok"]  # la plantilla sigue siendo válida
            resp["llm"]["error"] = "resumen descartado por el verificador"

    def _plantilla(self, resp: dict) -> str:
        return redactar(resp, self.productos)


# ----------------------------------------------------------------------
# Plantillas en español (siempre disponibles, sin LLM)
# ----------------------------------------------------------------------
ESTATUS_ES = {"ACTIVE": "ACTIVO", "DISCONTINUED": "DESCONTINUADO", "EOL": "FIN DE VIDA (EOL)",
              "NRND": "NO RECOMENDADO PARA NUEVOS DISEÑOS (NRND)"}
ICONO_ESTADO = {"mejor": "⬆️", "igual": "＝", "peor": "⬇️", "distinto": "⚠️", "desconocido": "❔", "extra": "➕", "info": ""}


def _dinero(x) -> str:
    return "—" if x is None else f"${x:,.2f}"


def _linea_original(o: dict) -> str:
    partes = [f"**{o['descripcion']}** (`{o['pn']}`) está **{ESTATUS_ES.get(o['status'], o['status'])}**"]
    if o["fecha_desc"]:
        partes.append(f"desde {o['fecha_desc']}")
    texto = " ".join(partes) + "."
    if o["ultima_compra"]:
        texto += f" Última fecha de compra: {o['ultima_compra']}."
    return texto


def _bloque_recomendacion(rec: dict, original: dict | None, titulo: str, cantidad: int | None) -> list[str]:
    lineas = [f"#### {titulo}: {rec['descripcion']} (`{rec['pn']}`)"]
    if rec.get("grado"):
        lineas.append(f"**Grado {rec['grado']} · {rec['grado_txt']}**")
    precio = f"**{_dinero(rec['precio_usd'])} USD** por pieza · **{rec['stock']:,} unidades** en stock"
    if cantidad:
        precio += f" · para {cantidad:,} uds: {_dinero(rec['precio_usd'] * cantidad)}"
        if not rec.get("cubre_cantidad"):
            precio += " (el stock no alcanza)"
    lineas.append(f"- {precio}")
    porque = []
    for r in rec.get("relaciones", [])[:1]:
        if r["tipo"] in ("recomendado_por_fabricante", "declarado_por_el_sustituto", "alternativa_del_fabricante"):
            etiqueta = {"recomendado_por_fabricante": "Recomendado por el fabricante",
                        "declarado_por_el_sustituto": "El datasheet del sustituto lo declara reemplazo",
                        "alternativa_del_fabricante": "Alternativa sugerida por el fabricante"}[r["tipo"]]
            porque.append(f"{etiqueta}: «{r['evidencia']}» ({r['archivo']}, {r['seccion']})")
    reqs = rec.get("requisitos", [])
    if reqs:
        porque.append("Lo que pediste: " + ", ".join(
            f"{r['texto']} {'✅' if r['cumple'] else ('❔ sin dato' if r['cumple'] is None else '❌')}" for r in reqs))
    ganancias = [f"{i['etiqueta']} {i['original_txt']} → {i['sustituto_txt']}" for i in rec.get("ganancias", [])
                 if i["estado"] == "mejor"][:4]
    if ganancias:
        porque.append("Mejora en: " + "; ".join(ganancias))
    if rec.get("grado") == "A":
        porque.append("Iguala o supera todas las especificaciones verificables del original")
    for p in porque:
        lineas.append(f"- ✅ {p}")
    for i in rec.get("perdidas", []):
        lineas.append(f"- ⚠️ {i['etiqueta']}: {i['nota'] or (i['original_txt'] + ' → ' + i['sustituto_txt'])}")
    validar = [i["etiqueta"] for i in rec.get("a_validar", [])]
    if validar:
        lineas.append(f"- ❔ Validar (no viene en el datasheet del sustituto): {', '.join(validar)}")
    notas = [i["nota"] for i in rec.get("ganancias", []) if i["nota"] and i["clave"] in ("pcie_gen", "celdas_logicas")]
    for n in notas:
        lineas.append(f"- ℹ️ {n}")
    return lineas


def explicar(rec: dict) -> str:
    """Una o dos frases para el cliente: lo que gana el sustituto y lo que cambia frente al original."""
    pros = []
    if any(r["tipo"] in ("recomendado_por_fabricante", "declarado_por_el_sustituto") for r in rec.get("relaciones", [])):
        pros.append("el fabricante lo indica como reemplazo")
    pros += [f"{i['etiqueta']} {i['original_txt']} → {i['sustituto_txt']}"
             for i in rec.get("ganancias", []) if i["estado"] == "mejor"][:2]
    if not pros and rec.get("grado") == "A":
        pros.append("iguala o supera todas las especificaciones verificables")
    # La nota ya se explica sola ("núcleo distinto (…)"), salvo cuando es una cifra ("30% del original").
    cambia = [i["nota"] if i["nota"] and not re.match(r"[\d+\-−]", i["nota"])
              else f"{i['etiqueta']}: {i['nota'] or i['original_txt'] + ' → ' + i['sustituto_txt']}"
              for i in rec.get("perdidas", [])][:2]
    validar = [i["etiqueta"] for i in rec.get("a_validar", [])]
    frases = []
    if pros:
        frases.append("A favor: " + "; ".join(pros) + ".")
    if cambia:
        frases.append("Cambia: " + "; ".join(cambia) + ".")
    elif rec.get("grado") in ("A", "B"):
        frases.append("Sin pérdidas frente al original.")
    if validar:
        frases.append("Validar: " + ", ".join(validar[:3]) + ".")
    return " ".join(frases)


def _tabla(rec: dict, original: dict) -> list[str]:
    items = [i for i in rec.get("items", []) if i["estado"] != "info" or i["original"] is not None]
    if not items:
        return []
    filas = [f"| Especificación | {original['pn']} | {rec['pn']} | |", "|---|---|---|---|"]
    for i in items:
        filas.append(f"| {i['etiqueta']} | {i['original_txt']} | {i['sustituto_txt']} | {ICONO_ESTADO.get(i['estado'], '')} |")
    return filas


def redactar(resp: dict, productos: dict[str, dict]) -> str:
    t = resp["tipo"]
    o = resp["original"]
    cantidad = resp["intencion"]["cantidad"]
    partes: list[str] = []

    if t == "fuera_de_alcance":
        partes.append("Puedo ayudarte a encontrar **sustitutos para piezas descontinuadas** y a revisar precio y "
                      "stock del catálogo 2026 (GPU, CPU, FPGA, memoria, red, microcontroladores, almacenamiento, "
                      "potencia, sensores y DAQ). Prueba, por ejemplo:")
        partes.append("- *Usábamos la Intel E810 y ya no la encuentro, ¿qué me recomiendan?*\n"
                      "- *Necesito 40 GPUs para reemplazar la A100*\n"
                      "- *Busco un DAQ USB de 16 bits con al menos 32 canales*")
    elif t == "producto_activo":
        partes.append(f"✅ **{o['descripcion']}** (`{o['pn']}`) está **ACTIVO**: "
                      f"**{_dinero(o['precio_usd'])} USD** por pieza y **{o['stock']:,} unidades** en stock.")
        if cantidad and cantidad > (o["stock"] or 0):
            partes.append(f"Pediste {cantidad:,} unidades y sólo hay {o['stock']:,}. Estas alternativas compatibles cubren el resto:")
        elif cantidad:
            partes.append(f"Alcanza para tus {cantidad:,} unidades: total {_dinero(o['precio_usd'] * cantidad)} USD.")
    elif t == "busqueda":
        cat = taxonomia.CATEGORIAS_ES.get(resp["intencion"]["categoria"], resp["intencion"]["categoria"])
        partes.append(f"Opciones activas en **{cat}** para lo que describes:")
    elif t == "busqueda_sin_resultado":
        cat = taxonomia.CATEGORIAS_ES.get(resp["intencion"]["categoria"], resp["intencion"]["categoria"])
        partes.append(f"❌ **Ningún producto activo de {cat} cumple todo lo que pides.** Abajo está qué le falta a "
                      "cada opción, por si puedes flexibilizar algún requisito.")
    else:
        if o:
            partes.append(_linea_original(o))
        if t == "sin_sustituto":
            partes.append("❌ **No hay un sustituto compatible en el catálogo activo.** Ningún producto disponible cumple "
                          "la misma función; recomendarlo sería un error técnico. Lo correcto es escalar con el área "
                          "de abastecimiento para conseguir un equivalente.")
            if resp.get("siguiente_paso"):
                partes.append(f"**Siguiente paso:** {resp['siguiente_paso']}")
        elif t == "sustituto_con_cambios":
            partes.append("No hay un reemplazo directo: las opciones del catálogo activo **requieren cambios importantes**.")
        elif t == "comparacion":
            partes.append("Comparación solicitada:")

    # Pieza que ya no está activa: aviso y lista corta de sustitutos, cada uno con su explicación.
    lista_ligera = bool(o and o["status"] != "ACTIVE" and t in ("sustitucion", "sustituto_con_cambios"))
    if lista_ligera:
        recs = resp["recomendaciones"]
        estado = "" if o["status"] == "NRND" else "Ya no se fabrica. "
        partes.append(estado + ("Este es el sustituto posible:" if len(recs) == 1
                                               else f"Estos son los {len(recs)} sustitutos posibles:"))
        lineas = []
        for n, rec in enumerate(recs, start=1):
            linea = (f"{n}. **{rec['descripcion']}** (`{rec['pn']}`) · Grado {rec['grado']} ({rec['grado_txt'].lower()}) · "
                     f"{_dinero(rec['precio_usd'])} USD · {rec['stock']:,} en stock")
            if cantidad and not rec.get("cubre_cantidad"):
                linea += " (el stock no alcanza)"
            lineas.append(linea + (f"  \n   {rec['explicacion']}" if rec.get("explicacion") else ""))
        partes.append("\n".join(lineas))
    for n, rec in enumerate([] if lista_ligera else resp["recomendaciones"]):
        titulo = "Recomendación" if n == 0 else f"Alternativa {n}"
        if t == "producto_activo":
            titulo = f"Alternativa {n + 1}"
        partes.append("\n".join(_bloque_recomendacion(rec, o, titulo, cantidad)))
        if n == 0 and o and t != "producto_activo":
            tabla = _tabla(rec, o)
            if tabla:
                partes.append("\n".join(tabla))

    plan = resp["plan_pedido"]
    if plan and plan["lineas"] and not (t == "producto_activo" and not resp["recomendaciones"]):
        lineas = [f"**Plan de pedido para {plan['cantidad']:,} unidades**", "| Part number | Unidades | Precio | Subtotal |", "|---|---|---|---|"]
        for l in plan["lineas"]:
            lineas.append(f"| `{l['pn']}` | {l['unidades']:,} | {_dinero(l['precio_usd'])} | {_dinero(l['subtotal_usd'])} |")
        lineas.append(f"| **Total** | **{plan['cantidad'] - plan['faltante']:,}** | | **{_dinero(plan['total_usd'])}** |")
        if plan["faltante"]:
            lineas.append(f"\n⚠️ Faltan {plan['faltante']:,} unidades sin stock compatible: se pueden apartar como pedido pendiente.")
        partes.append("\n".join(lineas))

    if resp["descartados"]:
        lineas = ["**Descartados** (y por qué):"]
        for d in resp["descartados"][:5]:
            lineas.append(f"- `{d['pn']}` {d['descripcion']}: {d['motivo']}")
        partes.append("\n".join(lineas))
    if resp["avisos"]:
        partes.append("\n".join(f"> ℹ️ {a}" for a in resp["avisos"]))
    if resp["citas"]:
        vistas, lineas = set(), []
        for c in resp["citas"]:
            clave = (c["archivo"], c["seccion"])
            if clave in vistas:
                continue
            vistas.add(clave)
            lineas.append(f"{c['archivo']} · {c['seccion']}")
        partes.append("<sub>Fuentes: " + " | ".join(lineas[:8]) + "</sub>")
    return "\n\n".join(partes)
