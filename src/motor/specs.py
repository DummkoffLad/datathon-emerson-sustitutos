"""Extracción de especificaciones normalizadas desde el texto del datasheet.

Cada atributo se busca por separado en (1) las secciones descriptivas y (2) el
bloque "Key Specifications Summary". Si las dos fuentes no coinciden se marca
un conflicto y se usa el valor conservador (el peor de los dos), porque un
sustituto recomendado con datos inflados es el error más caro para el negocio.

Las secciones de aviso (migración, descontinuación) se excluyen: describen a
OTRO producto y contaminarían las specs del original.
"""

from __future__ import annotations

import re

from . import taxonomia

PALABRAS_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "dual": 2,
}


def num(texto: str | None) -> float | None:
    if texto is None:
        return None
    texto = str(texto).strip().lower()
    if texto in PALABRAS_NUM:
        return float(PALABRAS_NUM[texto])
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", texto)
    return float(m.group().replace(",", "")) if m else None


def _snip(texto: str, m: re.Match, margen: int = 70) -> str:
    ini = max(0, m.start() - margen)
    fin = min(len(texto), m.end() + margen)
    return ("…" if ini else "") + texto[ini:fin].strip() + ("…" if fin < len(texto) else "")


def _escala_tasa(valor: float, unidad: str) -> float:
    u = unidad.lower()
    if u.startswith("m"):
        return valor * 1e6
    if u.startswith("k"):
        return valor * 1e3
    return valor


class Extractor:
    def __init__(self, ds: dict, prod: dict):
        self.ds = ds
        self.prod = prod
        self.categoria = prod["categoria"]
        self.secciones = [
            s for s in ds["secciones"]
            if not s["es_aviso"] and not s["nombre"].lower().startswith("key spec")
        ]
        self.resumen = ds["resumen"]
        self.texto = " ".join(s["texto"] for s in self.secciones)
        self.fuentes: dict[str, dict] = {}

    # --- búsqueda -------------------------------------------------------
    def buscar(self, patron: str, flags=re.I):
        for s in self.secciones:
            m = re.search(patron, s["texto"], flags)
            if m:
                return m, _snip(s["texto"], m), s["nombre"]
        return None, None, None

    def buscar_todas(self, patron: str, flags=re.I):
        for s in self.secciones:
            for m in re.finditer(patron, s["texto"], flags):
                yield m, _snip(s["texto"], m), s["nombre"]

    def hay(self, patron: str, flags=re.I) -> bool:
        return re.search(patron, self.texto, flags) is not None

    # --- registro -------------------------------------------------------
    def texto_valor(self, clave, valor, evidencia, seccion):
        if valor is not None:
            self.fuentes.setdefault(clave, {})["texto"] = (valor, evidencia, seccion)

    def desde(self, clave, patron, conv=num, grupo=1, flags=re.I):
        m, ev, sec = self.buscar(patron, flags)
        if m:
            self.texto_valor(clave, conv(m.group(grupo)), ev, sec)

    def maximo(self, clave, patron, conv):
        mejor = None
        for m, ev, sec in self.buscar_todas(patron):
            v = conv(m)
            if v is not None and (mejor is None or v > mejor[0]):
                mejor = (v, ev, sec)
        if mejor:
            self.texto_valor(clave, *mejor)

    def resumen_valor(self, clave, llave, conv):
        crudo = self.resumen.get(llave)
        if crudo is None:
            return
        try:
            valor = conv(crudo)
        except (ValueError, TypeError, AttributeError):
            valor = None
        if valor is not None:
            self.fuentes.setdefault(clave, {})["resumen"] = (
                valor, f"{llave}: {crudo}", "Key Specifications Summary")

    def fijo(self, clave, valor, evidencia, seccion="Catálogo / título"):
        if valor is not None:
            self.fuentes.setdefault(clave, {})["texto"] = (valor, evidencia, seccion)

    # --- combinación con detección de conflictos ------------------------
    def resultado(self) -> dict:
        salida = {}
        for clave, f in self.fuentes.items():
            attr = taxonomia.atributo(self.categoria, clave)
            comp = attr.comparacion if attr else "info"
            t, r = f.get("texto"), f.get("resumen")
            if t and r and comp == "conjunto":
                salida[clave] = _registro(set(t[0]) | set(r[0]), "texto+resumen",
                                          f"{t[1]} | {r[1]}", f"{t[2]} + {r[2]}")
            elif t and r and not _iguales(t[0], r[0]):
                valor = _conservador(comp, t[0], r[0])
                salida[clave] = _registro(
                    valor, "conflicto",
                    f"Texto: «{t[1]}» | Resumen: «{r[1]}»", f"{t[2]} / {r[2]}",
                    conflicto={"texto": _plano(t[0]), "resumen": _plano(r[0])},
                )
            else:
                origen = t or r
                salida[clave] = _registro(origen[0], "texto" if t else "resumen", origen[1], origen[2])
        return salida


def _registro(valor, fuente, evidencia, seccion, conflicto=None):
    return {"valor": _plano(valor), "fuente": fuente, "evidencia": evidencia,
            "seccion": seccion, "conflicto": conflicto}


def _plano(valor):
    if isinstance(valor, set):
        return sorted(valor)
    if isinstance(valor, tuple):
        return list(valor)
    return valor


def _iguales(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 0.02 * max(abs(a), abs(b), 1e-9)
    if isinstance(a, tuple) and isinstance(b, tuple):
        return all(_iguales(x, y) for x, y in zip(a, b))
    if isinstance(a, str) and isinstance(b, str):
        return a.lower() == b.lower()
    return a == b


def _conservador(comparacion, a, b):
    if isinstance(a, tuple) and isinstance(b, tuple):   # rangos: intersección
        return (max(a[0], b[0]), min(a[1], b[1]))
    if comparacion == "menor":
        return max(a, b)
    if comparacion == "bool":
        return a and b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return min(a, b)
    return a


# ---------------------------------------------------------------------------
# Extractores por categoría
# ---------------------------------------------------------------------------

def _red(e: Extractor):
    e.maximo("velocidad_gbe", r"(\d+)\s*(?:Gigabit Ethernet|GbE\b|Gb/s Ethernet)",
             lambda m: num(m.group(1)))
    e.resumen_valor("velocidad_gbe", "speed", lambda s: num(re.search(r"(\d+)\s*GbE", s, re.I).group(1)))
    e.desde("pcie_gen", r"PCIe\s*(?:Gen\s*)?(\d)(?:\.0)?\s*x(\d+)")
    e.desde("pcie_lanes", r"PCIe\s*(?:Gen\s*)?(\d)(?:\.0)?\s*x(\d+)", grupo=2)
    e.resumen_valor("pcie_gen", "pcie", lambda s: num(re.search(r"gen(\d)", s, re.I).group(1)))
    e.resumen_valor("pcie_lanes", "pcie", lambda s: num(re.search(r"x(\d+)", s, re.I).group(1)))
    e.desde("sriov_vfs", r"SR-IOV[^.]*?up\s*to\s*([\d,]+)\s*virtual functions")
    e.resumen_valor("sriov_vfs", "sriov", num)
    protocolos = set()
    if e.hay(r"iWARP"):
        protocolos.add("iWARP")
    if e.hay(r"RoCE\s*v?2"):
        protocolos.add("RoCE v2")
    if protocolos or e.hay(r"RDMA"):
        m, ev, sec = e.buscar(r"RDMA[^.]*")
        e.texto_valor("rdma", protocolos, ev, sec)
    offloads = {nombre for nombre, patron in [
        ("IPsec", r"IPsec"), ("TLS", r"\bTLS\b"), ("VXLAN", r"VXLAN"),
        ("GENEVE", r"GENEVE|Geneve"), ("GRE", r"\bGRE\b"), ("NVGRE", r"NVGRE"),
    ] if e.hay(patron, 0)}
    if offloads:
        m, ev, sec = e.buscar(r"(?:offload|IPsec|VXLAN)[^.]*")
        e.texto_valor("offloads", offloads, ev, sec)
    e.resumen_valor("offloads", "offloads",
                    lambda s: {p.replace("IPSEC", "IPsec") for p in re.split(r"[_/,]", s) if p})
    if e.hay(r"PTP|IEEE 1588"):
        m, ev, sec = e.buscar(r"(?:PTP|IEEE 1588)[^.]*")
        e.texto_valor("ptp", True, ev, sec)
    e.desde("tdp_w", r"TDP:\s*([\d\.]+)\s*W")


def _gpu(e: Extractor):
    for patron, g_tipo, g_gb in [
        (r"(HBM\d\w*|GDDR\d\w*)\s*memory:\s*(\d+)\s*GB", 1, 2),
        (r"(\d+)\s*GB\s*(?:of\s*)?(HBM\d\w*|GDDR\d\w*)", 2, 1),
        (r"(HBM\d\w*|GDDR\d\w*):\s*(\d+)\s*GB", 1, 2),
    ]:
        m, ev, sec = e.buscar(patron)
        if m:
            e.texto_valor("memoria_gb", num(m.group(g_gb)), ev, sec)
            e.texto_valor("tipo_memoria", m.group(g_tipo).upper().replace("HBM2E", "HBM2e"), ev, sec)
            break
    e.resumen_valor("memoria_gb", "memory", lambda s: num(re.search(r"(\d+)\s*GB", s).group(1)))
    for patron in [r"Memory bandwidth:\s*([\d,\.]+)\s*(GB/s|TB/s)",
                   r"([\d,\.]+)\s*(TB/s|GB/s)\s*(?:peak\s*)?(?:memory\s*)?bandwidth"]:
        m, ev, sec = e.buscar(patron)
        if m:
            valor = num(m.group(1)) * (1000 if m.group(2).upper().startswith("TB") else 1)
            e.texto_valor("ancho_banda_gbs", valor, ev, sec)
            break
    e.resumen_valor("ancho_banda_gbs", "bw", lambda s: num(re.search(r"(\d+)\s*GB", s).group(1)))
    e.desde("fp64_tflops", r"Peak FP64:\s*([\d\.]+)\s*TFLOPS")
    e.resumen_valor("fp64_tflops", "fp64", num)
    e.desde("fp32_tflops", r"Peak FP32:\s*([\d\.]+)\s*TFLOPS")
    e.resumen_valor("fp32_tflops", "fp32", num)
    e.desde("tdp_w", r"TDP:\s*(\d+)\s*W")
    e.resumen_valor("tdp_w", "tdp", num)
    e.desde("pcie_gen", r"PCIe\s*Gen\s*(\d)")
    e.resumen_valor("pcie_gen", "pcie", lambda s: num(re.search(r"gen(\d)", s, re.I).group(1)))

    # Factor de forma: el part number manda (A100-SXM4-80GB es SXM4 aunque exista versión PCIe).
    m_pn = re.search(r"SXM\d|OAM", e.prod["pn"], re.I)
    if m_pn:
        e.fijo("form_factor", m_pn.group().upper(), f"Part number {e.prod['pn']}", "Part number")
    else:
        m, ev, sec = e.buscar(r"Form factors?:\s*([^.]+)")
        if m:
            e.texto_valor("form_factor", re.search(r"SXM\d|OAM|PCIe", m.group(1), re.I).group(), ev, sec)
        elif e.hay(r"PCIe"):
            m, ev, sec = e.buscar(r"PCIe[^.]*")
            e.texto_valor("form_factor", "PCIe", ev, sec)
    if e.hay(r"ROCm"):
        m, ev, sec = e.buscar(r"ROCm[^.]*")
        e.texto_valor("ecosistema", "ROCm", ev, sec)
    elif e.hay(r"CUDA"):
        m, ev, sec = e.buscar(r"[^.]*CUDA[^.]*")
        e.texto_valor("ecosistema", "CUDA", ev, sec)
    sub = (e.ds.get("subcategoria") or "").lower()
    if "consumer" in sub or e.hay(r"not designed for data center"):
        e.fijo("clase", "consumo", f"Categoría del datasheet: {e.ds.get('subcategoria')}", "Encabezado")
    elif "data center" in sub or e.hay(r"data center GPU"):
        e.fijo("clase", "centro de datos", f"Categoría del datasheet: {e.ds.get('subcategoria') or 'data center GPU'}", "Encabezado")
    if e.hay(r"No NVLink"):
        m, ev, sec = e.buscar(r"No NVLink[^.]*")
        e.texto_valor("multi_gpu", False, ev, sec)
    elif e.hay(r"NVLink\s*\d|Infinity Fabric|NVSwitch"):
        m, ev, sec = e.buscar(r"(?:NVLink\s*\d|Infinity Fabric)[^.]*")
        e.texto_valor("multi_gpu", True, ev, sec)
    if e.hay(r"Multi-Instance GPU|\bMIG\b"):
        m, ev, sec = e.buscar(r"[^.]*(?:Multi-Instance GPU|MIG)[^.]*")
        e.texto_valor("mig", True, ev, sec)


def _daq(e: Extractor):
    sub = (e.ds.get("subcategoria") or "")
    if "ADC" in sub or (e.hay(r"serial or parallel output|SPI") and not e.hay(r"USB")):
        e.fijo("tipo", "chip ADC (componente)", f"Categoría del datasheet: {sub or 'ADC'}", "Encabezado")
    elif e.hay(r"USB"):
        e.fijo("tipo", "equipo DAQ USB", f"Categoría del datasheet: {sub or 'USB DAQ'}", "Encabezado")
    m, ev, sec = e.buscar(r"(\d+)\s*single-ended")
    if not m:
        m, ev, sec = e.buscar(r"with\s*(\d+)\s*channels")
    if m:
        e.texto_valor("canales_ai", num(m.group(1)), ev, sec)
    e.resumen_valor("canales_ai", "channels", num)
    for patron in [r"Resolution:\s*(\d+)\s*bits", r"(\d+)-bit\s+resolution", r"(\d+)-bit,?\s+simultaneous"]:
        m, ev, sec = e.buscar(patron)
        if m:
            e.texto_valor("resolucion_bits", num(m.group(1)), ev, sec)
            break
    e.resumen_valor("resolucion_bits", "resolution", num)
    e.maximo("tasa_sps", r"([\d\.]+)\s*(MS/s|kS/s|kSPS|MSPS)",
             lambda m: _escala_tasa(num(m.group(1)), m.group(2)))
    e.resumen_valor("tasa_sps", "rate",
                    lambda s: _escala_tasa(num(s), re.search(r"[MK]", s, re.I).group()))
    e.desde("canales_ao", r"(\w+)\s+(?:\d+-bit\s+)?analog outputs")
    e.resumen_valor("canales_ao", "ao", num)
    e.desde("dio", r"(\d+)\s*digital I/O")
    e.resumen_valor("dio", "dio", num)
    e.desde("contadores", r"(\w+)\s+(?:32-bit\s+)?counter")
    e.resumen_valor("contadores", "counters", num)
    e.maximo("usb_version", r"USB\s*(\d)\.\d", lambda m: num(m.group(1)))
    e.resumen_valor("usb_version", "interface",
                    lambda s: num(re.search(r"USB\s*(\d)", s, re.I).group(1)) if "USB" in s.upper() else None)
    e.fijo("fabricante", e.prod["fabricante"], f"Fabricante en catálogo: {e.prod['fabricante']}", "Catálogo")


def _mcu(e: Extractor):
    m, ev, sec = e.buscar(r"Cortex-M\d\+?|XTensa LX\d|Xtensa LX\d")
    if m:
        nucleo = m.group().replace("XTensa", "Xtensa")
        e.texto_valor("arquitectura", nucleo, ev, sec)
        e.texto_valor("familia_isa", "ARM" if "Cortex" in nucleo else "Xtensa", ev, sec)
    e.desde("frecuencia_mhz", r"up\s*to\s*(\d+)\s*MHz")
    e.resumen_valor("frecuencia_mhz", "freq", num)

    def a_kb(m):
        return num(m.group(1)) * (1024 if m.group(2).upper() == "MB" else 1)

    m, ev, sec = e.buscar(r"(\d+)\s*(KB|MB)\s*Flash")
    if m:
        e.texto_valor("flash_kb", a_kb(m), ev, sec)
    elif e.hay(r"External[^.]*Flash"):
        m, ev, sec = e.buscar(r"External[^.]*Flash[^.]*")
        e.texto_valor("flash_kb", 0.0, ev + " (flash externa, no integrada)", sec)
    e.resumen_valor("flash_kb", "flash",
                    lambda s: num(s) * (1024 if "MB" in s.upper() else 1))
    m, ev, sec = e.buscar(r"(\d+)\s*(KB|MB)\s*(?:on-chip\s*)?SRAM")
    if m:
        e.texto_valor("sram_kb", a_kb(m), ev, sec)
    e.resumen_valor("sram_kb", "sram", lambda s: num(s) * (1024 if "MB" in s.upper() else 1))
    e.desde("adc_canales", r"ADC[^.]*?up\s*to\s*(\d+)\s*channels")
    e.desde("adc_bits", r"(\d+)-bit\s*(?:SAR\s*)?ADC")
    e.resumen_valor("adc_canales", "adc",
                    lambda s: num(re.search(r"(\d+)ch", s).group(1)) if "ch" in s else None)
    e.resumen_valor("adc_bits", "adc", lambda s: num(re.search(r"(\d+)bit", s).group(1)))
    if e.hay(r"DAC:\s*none"):
        m, ev, sec = e.buscar(r"DAC:\s*none[^.]*")
        e.texto_valor("dac", False, ev, sec)
    elif e.hay(r"\d+-bit\s*DAC|DAC:\s*\d"):
        m, ev, sec = e.buscar(r"[^.]*\bDACs?\b[^.]*")
        e.texto_valor("dac", True, ev, sec)
    if e.hay(r"embedded host|\bOTG\b"):
        m, ev, sec = e.buscar(r"[^.]*(?:embedded host|OTG)[^.]*")
        e.texto_valor("usb_host", True, ev, sec)
    # "usb: device" en el resumen no niega el host: sólo es menos detallado que el texto.
    e.resumen_valor("usb_host", "usb", lambda s: True if ("otg" in s.lower() or "host" in s.lower()) else None)
    if e.hay(r"Wi-Fi|802\.11"):
        m, ev, sec = e.buscar(r"[^.]*(?:Wi-Fi|802\.11)[^.]*")
        e.texto_valor("wifi", True, ev, sec)
    if e.hay(r"Bluetooth|\bBLE\b"):
        m, ev, sec = e.buscar(r"[^.]*Bluetooth[^.]*")
        e.texto_valor("ble", True, ev, sec)
    e.desde("gpio", r"(\d+)\s*programmable GPIOs")
    e.resumen_valor("gpio", "gpio", num)


def _fpga(e: Extractor):
    e.fijo("fabricante", e.prod["fabricante"], f"Fabricante en catálogo: {e.prod['fabricante']}", "Catálogo")
    m, ev, sec = e.buscar(r"([\d\.]+)\s*million logic elements")
    if m:
        e.texto_valor("celdas_logicas", num(m.group(1)) * 1e6, ev, sec)
    else:
        e.desde("celdas_logicas", r"([\d,]+)\s*(?:logic cells|LUTs)")
    e.resumen_valor("celdas_logicas", "logic_cells",
                    lambda s: num(s) * (1000 if s.upper().endswith("K") else 1))
    e.desde("bram_kb", r"([\d,]+)\s*Kbits?\s*block RAM")
    e.resumen_valor("bram_kb", "bram", lambda s: num(s) * (1024 if s.lower().endswith("mb") else 1))
    e.desde("dsp", r"([\d,]+)\s*(?:variable-precision\s*)?DSP")
    e.resumen_valor("dsp", "dsp", num)
    e.desde("io", r"([\d,]+)\s*(?:user\s*)?I/O")
    e.resumen_valor("io", "io", num)
    e.desde("transceptores", r"(\d+)\s*(?:\w+\s+)?transceivers")
    e.resumen_valor("transceptores", "transceivers", num)
    e.desde("velocidad_transceptor_gbps", r"(?:at|supporting)\s*([\d\.]+)\s*Gb(?:ps|/s)")
    e.resumen_valor("velocidad_transceptor_gbps", "speed", num)
    e.desde("pcie_gen", r"PCIe\s*Gen\s*(\d)")
    e.resumen_valor("pcie_gen", "pcie5", lambda s: 5.0 if s.lower() == "yes" else None)
    m, ev, sec = e.buscar(r"(\d+)\s*nm|Intel 7")
    if m:
        e.texto_valor("proceso", m.group(), ev, sec)


def _memoria(e: Extractor):
    sub = e.ds.get("subcategoria") or ""
    m = re.search(r"LPDDR5X|DDR5|HBM3", sub + " " + e.texto)
    if m:
        e.fijo("tipo_memoria", m.group(), f"Categoría del datasheet: {sub}", "Encabezado")
    m, ev, sec = e.buscar(r"(\d+)\s*(GB|Gb)\b")
    if m:
        gb = num(m.group(1)) / (8 if m.group(2) == "Gb" else 1)
        e.texto_valor("capacidad_gb", gb, ev, sec)
    e.resumen_valor("capacidad_gb", "capacity",
                    lambda s: num(s) / (8 if re.search(r"\dGb", s) else 1))
    m, ev, sec = e.buscar(r"up\s*to\s*(\d+)\s*(MT/s|Mbps)")
    if m:
        e.texto_valor("velocidad_mts", num(m.group(1)), ev, sec)
    else:
        m, ev, sec = e.buscar(r"([\d\.]+)\s*Gbps per pin")
        if m:
            e.texto_valor("velocidad_mts", num(m.group(1)) * 1000, ev, sec)
    e.resumen_valor("velocidad_mts", "speed", num)
    e.desde("voltaje_v", r"([\d\.]+)\s*V\b")


def _almacenamiento(e: Extractor):
    m, ev, sec = e.buscar(r"U\.2|M\.2")
    if not m:
        titulo = e.ds["titulo"]
        m2 = re.search(r"U\.2|M\.2", titulo)
        if m2:
            e.fijo("form_factor", m2.group(), f"Título: {titulo}", "Título")
    else:
        e.texto_valor("form_factor", m.group(), ev, sec)
    if e.fuentes.get("form_factor") is None:
        m2 = re.search(r"U\.2|M\.2", e.ds["titulo"])
        if m2:
            e.fijo("form_factor", m2.group(), f"Título: {e.ds['titulo']}", "Título")
    sub = e.ds.get("subcategoria") or ""
    if "enterprise" in sub.lower() or e.hay(r"enterprise|data center"):
        e.fijo("clase", "empresarial", f"Categoría del datasheet: {sub}", "Encabezado")
    else:
        e.fijo("clase", "cliente / consumo", f"Categoría del datasheet: {sub}", "Encabezado")
    e.desde("capacidad_tb", r"([\d\.]+)\s*TB\s*capacity")
    e.resumen_valor("capacidad_tb", "capacity", num)
    if e.fuentes.get("capacidad_tb") is None:
        m2 = re.search(r"([\d\.]+)\s*TB", e.prod["descripcion"])
        if m2:
            e.fijo("capacidad_tb", num(m2.group(1)), f"Descripción en catálogo: {e.prod['descripcion']}", "Catálogo")
    e.desde("pcie_gen", r"PCIe\s*(?:Gen\s*)?(\d)(?:\.0)?\s*x\d")
    e.resumen_valor("pcie_gen", "interface", lambda s: num(re.search(r"PCIe(\d)", s, re.I).group(1)))

    def mbs(m):
        return num(m.group(1)) * (1000 if m.group(2).upper().startswith("GB") else 1)

    m, ev, sec = e.buscar(r"[Ss]equential read:?\s*(?:up\s*to\s*)?([\d,\.]+)\s*(MB/s|GB/s)")
    if m:
        e.texto_valor("lectura_mbs", mbs(m), ev, sec)
    e.resumen_valor("lectura_mbs", "seq_read", num)
    m, ev, sec = e.buscar(r"write:?\s*(?:up\s*to\s*)?([\d,\.]+)\s*(MB/s|GB/s)")
    if m:
        e.texto_valor("escritura_mbs", mbs(m), ev, sec)
    e.resumen_valor("escritura_mbs", "seq_write", num)
    e.desde("endurance_dwpd", r"(\d+)\s*drive writes per day")
    e.resumen_valor("endurance_dwpd", "endurance", num)
    if e.hay(r"dual-port"):
        m, ev, sec = e.buscar(r"[^.]*dual-port[^.]*")
        e.texto_valor("dual_port", True, ev, sec)
    if e.hay(r"power-loss protection"):
        m, ev, sec = e.buscar(r"[^.]*power-loss protection[^.]*")
        e.texto_valor("plp", True, ev, sec)


def _potencia(e: Extractor):
    sub = e.ds.get("subcategoria") or ""
    if e.hay(r"power stage|voltage regulator") or "VRM" in sub:
        e.fijo("funcion", "etapa de potencia / regulador de voltaje (VRM)", f"Categoría del datasheet: {sub}", "Encabezado")
    elif e.hay(r"Power Delivery|USB PD") or "PD" in sub:
        e.fijo("funcion", "controlador USB Type-C / Power Delivery", f"Categoría del datasheet: {sub}", "Encabezado")
    e.desde("corriente_a", r"(?:current:\s*)?(\d+)\s*A\b", flags=0)
    e.resumen_valor("corriente_a", "current", num)

    def rango(m):
        return (num(m.group(1)), num(m.group(2)))

    m, ev, sec = e.buscar(r"Input voltage:\s*([\d\.]+)\s*V?\s*to\s*([\d\.]+)\s*V")
    if m:
        e.texto_valor("vin_v", rango(m), ev, sec)
    e.resumen_valor("vin_v", "vin", lambda s: tuple(num(x) for x in re.findall(r"[\d\.]+", s)[:2]))
    m, ev, sec = e.buscar(r"Output voltage:\s*([\d\.]+)\s*V?\s*to\s*([\d\.]+)\s*V")
    if m:
        e.texto_valor("vout_v", rango(m), ev, sec)
    e.resumen_valor("vout_v", "vout", lambda s: tuple(num(x) for x in re.findall(r"[\d\.]+", s)[:2]))
    e.desde("potencia_w", r"\((\d+)\s*W\)")
    e.resumen_valor("potencia_w", "power_delivery", num)


def _sensor(e: Extractor):
    magnitudes = {nombre for nombre, patron in [
        ("giro", r"gyroscope"), ("aceleración", r"accelerometer"), ("gas", r"\bgas\b"),
        ("presión", r"pressure"), ("humedad", r"humidity"), ("temperatura", r"temperature"),
    ] if e.hay(patron)}
    if magnitudes:
        m, ev, sec = e.buscar(r"[^.]*(?:gyroscope|accelerometer|gas|pressure|humidity)[^.]*")
        e.texto_valor("magnitudes", magnitudes, ev, sec)
    interfaces = {i for i in ("I2C", "SPI") if e.hay(rf"\b{i}\b")}
    if interfaces:
        m, ev, sec = e.buscar(r"[^.]*\b(?:I2C|SPI)\b[^.]*")
        e.texto_valor("interfaz", interfaces, ev, sec)
    e.resumen_valor("interfaz", "interface", lambda s: {i for i in ("I2C", "SPI") if i in s.upper()})
    if e.hay(r"Digital Motion Processor|\bDMP\b"):
        m, ev, sec = e.buscar(r"[^.]*(?:Digital Motion Processor|DMP)[^.]*")
        e.texto_valor("dmp", True, ev, sec)
    e.resumen_valor("dmp", "dmp", lambda s: True if s.lower() == "yes" else None)


def _cpu(e: Extractor):
    if e.hay(r"licensed\s*as IP|IP core") or "Technical Reference Manual" in e.ds["titulo"]:
        e.fijo("tipo", "núcleo IP licenciable (para diseñar un SoC)", f"Título: {e.ds['titulo']}", "Overview")
    else:
        e.fijo("tipo", "procesador empaquetado", f"Categoría del datasheet: {e.ds.get('subcategoria')}", "Encabezado")
    if e.hay(r"\bArm\b|ARMv"):
        e.fijo("isa", "ARM", "Arquitectura Arm", "Overview")
    elif e.hay(r"Xeon|EPYC|Zen|AVX|x86"):
        e.fijo("isa", "x86-64", "Procesador x86 (Xeon / EPYC)", "Overview")
    m, ev, sec = e.buscar(r"(\d+)-core|up\s*to\s*(\d+)\s*cores")
    if m:
        e.texto_valor("nucleos", num(m.group(1) or m.group(2)), ev, sec)
    e.resumen_valor("nucleos", "cores", num)
    m, ev, sec = e.buscar(r"(\d+)-thread|(\d+)\s*threads")
    if m:
        e.texto_valor("hilos", num(m.group(1) or m.group(2)), ev, sec)
    e.resumen_valor("hilos", "threads", num)
    e.desde("base_ghz", r"Base (?:clock|frequency):?\s*([\d\.]+)\s*GHz")
    e.resumen_valor("base_ghz", "base", num)
    e.desde("turbo_ghz", r"(?:boost up to|Max Turbo:)\s*([\d\.]+)\s*GHz")
    e.resumen_valor("turbo_ghz", "turbo", num)
    e.desde("l3_mb", r"L3\s*(?:cache|Cache):?\s*([\d\.]+)\s*MB")
    e.resumen_valor("l3_mb", "l3", num)
    e.desde("canales_memoria", r"(\d+)-channel DDR5")
    e.resumen_valor("canales_memoria", "ddr5", num)
    m, ev, sec = e.buscar(r"(\d+)\s*lanes PCIe Gen5|PCIe 5\.0:\s*(\d+)\s*lanes")
    if m:
        e.texto_valor("lanes_pcie", num(m.group(1) or m.group(2)), ev, sec)
    e.resumen_valor("lanes_pcie", "pcie5", num)
    m, ev, sec = e.buscar(r"default\s*(\d+)\s*W|TDP:\s*(\d+)\s*W")
    if m:
        e.texto_valor("tdp_w", num(m.group(1) or m.group(2)), ev, sec)
    e.resumen_valor("tdp_w", "tdp", num)


EXTRACTORES = {
    "Network": _red, "GPU": _gpu, "DAQ": _daq, "Microcontroller": _mcu, "FPGA": _fpga,
    "Memory": _memoria, "Storage": _almacenamiento, "Power": _potencia, "Sensor": _sensor,
    "CPU": _cpu,
}


def extraer_specs(ds: dict, prod: dict) -> dict:
    """Devuelve {atributo: {valor, fuente, evidencia, seccion, conflicto}}."""
    e = Extractor(ds, prod)
    funcion = EXTRACTORES.get(prod["categoria"])
    if funcion:
        funcion(e)
    return e.resultado()
