"""Conocimiento de dominio por categoría: qué atributos importan, cómo se comparan
y qué tan grave es perder cada uno.

Es configuración genérica por categoría (no por part number): si mañana entra
otra tarjeta de red al catálogo, se evalúa con las mismas reglas.

comparacion:
  mayor     más es mejor (canales, memoria, velocidad)
  menor     menos es mejor (consumo)
  igual     tiene que coincidir (factor de forma, ecosistema de software)
  conjunto  el sustituto debe cubrir los elementos del original (protocolos RDMA)
  bool      capacidad presente / ausente (DAC, MIG)
  tipo      función del producto; si no coincide, NO es sustituto
  info      sólo se muestra

severidad (qué pasa si el sustituto es peor en ese atributo):
  media     -> grado B (compatible con consideraciones)
  alta      -> grado C (pérdida importante)
  rediseno  -> grado C (cambia plataforma, zócalo, toolchain o software)
  excluye   -> grado X (no es sustituto)
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Atributo:
    clave: str
    etiqueta: str
    unidad: str = ""
    comparacion: str = "mayor"
    peso: float = 1.0
    severidad: str = "media"
    umbral_alta: float = 0.5      # 'mayor': por debajo de esta proporción la pérdida es alta
    umbral_excluye: float = 0.0   # 'mayor': por debajo de esta proporción ya no es sustituto
    critico: bool = False         # si es crítico, cualquier pérdida es al menos alta


CATEGORIAS_ES = {
    "CPU": "Procesador (CPU)",
    "DAQ": "Adquisición de datos (DAQ)",
    "FPGA": "FPGA",
    "GPU": "GPU / acelerador",
    "Memory": "Memoria",
    "Microcontroller": "Microcontrolador",
    "Network": "Red",
    "Power": "Potencia",
    "Sensor": "Sensor",
    "Storage": "Almacenamiento",
}

A = Atributo

ATRIBUTOS: dict[str, list[Atributo]] = {
    "Network": [
        A("velocidad_gbe", "Velocidad máxima", "GbE", "mayor", 3, critico=True),
        A("pcie_gen", "PCIe (generación)", "Gen", "mayor", 1),
        A("pcie_lanes", "PCIe (carriles)", "x", "mayor", 0.5),
        A("rdma", "RDMA", "", "conjunto", 2),
        A("offloads", "Offloads", "", "conjunto", 1.5),
        A("sriov_vfs", "SR-IOV (funciones virtuales)", "VFs", "mayor", 0.5),
        A("ptp", "PTP / IEEE 1588", "", "bool", 0.5),
        A("tdp_w", "Consumo (TDP)", "W", "menor", 0.5),
    ],
    "GPU": [
        A("form_factor", "Factor de forma", "", "igual", 3, "rediseno"),
        A("ecosistema", "Ecosistema de software", "", "igual", 2, "rediseno"),
        A("clase", "Clase de producto", "", "igual", 1, "alta"),
        A("memoria_gb", "Memoria", "GB", "mayor", 3, critico=True),
        A("tipo_memoria", "Tipo de memoria", "", "info", 0),
        A("ancho_banda_gbs", "Ancho de banda de memoria", "GB/s", "mayor", 2),
        A("fp64_tflops", "FP64", "TFLOPS", "mayor", 1),
        A("fp32_tflops", "FP32", "TFLOPS", "mayor", 1),
        A("multi_gpu", "Interconexión multi-GPU", "", "bool", 1),
        A("mig", "Multi-Instance GPU (MIG)", "", "bool", 1),
        A("pcie_gen", "PCIe (generación)", "Gen", "mayor", 0.5),
        A("tdp_w", "Consumo (TDP)", "W", "menor", 1.5),
    ],
    "DAQ": [
        A("tipo", "Tipo de producto", "", "tipo", 0, "excluye"),
        A("canales_ai", "Entradas analógicas", "canales", "mayor", 3, critico=True),
        A("resolucion_bits", "Resolución", "bits", "mayor", 2, critico=True),
        A("tasa_sps", "Velocidad de muestreo", "S/s", "mayor", 2),
        A("canales_ao", "Salidas analógicas", "canales", "mayor", 1),
        A("dio", "Líneas digitales (DIO)", "líneas", "mayor", 1),
        A("contadores", "Contadores", "", "mayor", 1),
        A("usb_version", "USB (versión)", "", "mayor", 0.5),
        A("fabricante", "Fabricante / driver", "", "igual", 0.5, "media"),
    ],
    "Microcontroller": [
        A("arquitectura", "Núcleo", "", "igual", 2, "media"),
        A("familia_isa", "Arquitectura (ISA)", "", "igual", 2, "rediseno"),
        A("frecuencia_mhz", "Frecuencia", "MHz", "mayor", 1),
        A("flash_kb", "Flash interna", "KB", "mayor", 2),
        A("sram_kb", "SRAM", "KB", "mayor", 2),
        A("adc_canales", "Canales ADC", "canales", "mayor", 1),
        A("adc_bits", "Resolución ADC", "bits", "mayor", 1),
        A("dac", "DAC", "", "bool", 1),
        A("usb_host", "USB host", "", "bool", 0.5),
        A("wifi", "Wi-Fi", "", "bool", 0.5),
        A("ble", "Bluetooth LE", "", "bool", 0.5),
        A("gpio", "GPIO", "pines", "mayor", 0.5),
    ],
    "FPGA": [
        A("fabricante", "Fabricante / toolchain", "", "igual", 1, "rediseno"),
        A("celdas_logicas", "Celdas lógicas", "", "mayor", 3, critico=True, umbral_excluye=0.25),
        A("bram_kb", "Block RAM", "Kb", "mayor", 1),
        A("dsp", "Bloques DSP", "", "mayor", 1),
        A("io", "Pines de E/S", "", "mayor", 1, critico=True),
        A("transceptores", "Transceptores", "", "mayor", 1),
        A("velocidad_transceptor_gbps", "Velocidad por transceptor", "Gbps", "mayor", 0.5),
        A("pcie_gen", "PCIe endurecido (generación)", "Gen", "mayor", 0.5),
        A("proceso", "Proceso", "", "info", 0),
    ],
    "Memory": [
        A("tipo_memoria", "Tipo de memoria", "", "tipo", 0, "excluye"),
        A("capacidad_gb", "Capacidad", "GB", "mayor", 2),
        A("velocidad_mts", "Velocidad", "MT/s", "mayor", 1),
        A("voltaje_v", "Voltaje", "V", "info", 0),
    ],
    "Storage": [
        A("form_factor", "Factor de forma", "", "igual", 3, "rediseno"),
        A("clase", "Clase (empresarial / cliente)", "", "igual", 2, "alta"),
        A("capacidad_tb", "Capacidad", "TB", "mayor", 3, critico=True),
        A("pcie_gen", "PCIe (generación)", "Gen", "mayor", 1),
        A("lectura_mbs", "Lectura secuencial", "MB/s", "mayor", 1),
        A("escritura_mbs", "Escritura secuencial", "MB/s", "mayor", 1),
        A("endurance_dwpd", "Resistencia", "DWPD", "mayor", 1),
        A("dual_port", "Doble puerto", "", "bool", 1),
        A("plp", "Protección ante corte de energía", "", "bool", 1),
    ],
    "Power": [
        A("funcion", "Función", "", "tipo", 0, "excluye"),
        A("corriente_a", "Corriente", "A", "mayor", 2, critico=True),
        A("vin_v", "Voltaje de entrada", "V", "info", 0),
        A("vout_v", "Voltaje de salida", "V", "info", 0),
        A("potencia_w", "Potencia", "W", "mayor", 1),
    ],
    "Sensor": [
        A("magnitudes", "Magnitudes medidas", "", "tipo", 0, "excluye"),
        A("interfaz", "Interfaz", "", "conjunto", 1),
        A("dmp", "Procesador de movimiento integrado (DMP)", "", "bool", 0.5),
    ],
    "CPU": [
        A("tipo", "Tipo de producto", "", "tipo", 0, "excluye"),
        A("isa", "Arquitectura (ISA)", "", "igual", 2, "rediseno"),
        A("nucleos", "Núcleos", "", "mayor", 2),
        A("hilos", "Hilos", "", "mayor", 1),
        A("base_ghz", "Frecuencia base", "GHz", "mayor", 1),
        A("turbo_ghz", "Frecuencia turbo", "GHz", "mayor", 1),
        A("l3_mb", "Caché L3", "MB", "mayor", 1),
        A("canales_memoria", "Canales de memoria", "", "mayor", 1),
        A("lanes_pcie", "Carriles PCIe 5.0", "", "mayor", 1),
        A("tdp_w", "Consumo (TDP)", "W", "menor", 1),
    ],
}


def atributos(categoria: str) -> list[Atributo]:
    return ATRIBUTOS.get(categoria, [])


def atributo(categoria: str, clave: str) -> Atributo | None:
    for a in atributos(categoria):
        if a.clave == clave:
            return a
    return None


# Palabras (español e inglés) para reconocer la categoría en una consulta libre.
PALABRAS_CATEGORIA: dict[str, list[str]] = {
    "Network": ["tarjeta de red", "tarjetas de red", "nic", "ethernet", "gbe", "gigabit", "network", "rdma",
                "smartnic", "adaptador de red", "red de 100", "red de 200", "red de 400", "roce", "iwarp"],
    "GPU": ["gpu", "tarjeta gráfica", "tarjeta grafica", "tarjeta de video", "acelerador",
            "accelerator", "tensor core", "cuda", "entrenamiento de ia", "ai training", "inferencia"],
    "DAQ": ["daq", "adquisición de datos", "adquisicion de datos", "data acquisition",
            "entradas analógicas", "entradas analogicas", "analog input", "muestreo", "sampling",
            "adc", "convertidor analógico", "convertidor analogico", "convertidor a/d", "analog-to-digital"],
    "Microcontroller": ["microcontrolador", "mcu", "microcontroller", "arduino", "cortex-m", "micro"],
    "FPGA": ["fpga", "lógica programable", "logica programable", "logic cells", "celdas lógicas"],
    "Memory": ["memoria", "dram", "ddr5", "hbm", "lpddr", "ram"],
    "Storage": ["ssd", "almacenamiento", "disco", "nvme", "storage", "drive", "u.2", "m.2"],
    "Power": ["regulador", "vrm", "voltage regulator", "power stage", "etapa de potencia",
              "usb pd", "power delivery", "potencia", "fuente", "fuente de poder", "fuente de alimentación",
              "power supply", "usb-c", "usb c", "type-c", "cargador"],
    "Sensor": ["sensor", "imu", "acelerómetro", "acelerometro", "giroscopio", "gyroscope",
               "accelerometer", "humedad", "humidity", "presión", "presion", "pressure", "gas",
               "vibración", "vibracion", "vibration", "temperatura", "temperature"],
    "CPU": ["cpu", "procesador", "processor", "núcleos", "nucleos", "cores", "xeon", "epyc"],
}

# Expansión español -> inglés para la búsqueda léxica sobre datasheets en inglés.
EXPANSION_ES_EN: dict[str, str] = {
    "tarjeta de red": "network ethernet adapter controller nic",
    "red": "network ethernet",
    "memoria": "memory",
    "almacenamiento": "storage ssd nvme",
    "disco": "ssd drive storage",
    "acelerómetro": "accelerometer imu motion",
    "acelerometro": "accelerometer imu motion",
    "giroscopio": "gyroscope imu motion",
    "humedad": "humidity",
    "presión": "pressure",
    "presion": "pressure",
    "temperatura": "temperature",
    "microcontrolador": "microcontroller mcu",
    "tarjeta gráfica": "gpu",
    "tarjeta grafica": "gpu",
    "procesador": "processor cpu",
    "regulador": "voltage regulator power",
    "adquisición de datos": "data acquisition daq",
    "adquisicion de datos": "data acquisition daq",
    "canales": "channels",
    "entradas analógicas": "analog inputs",
    "entradas analogicas": "analog inputs",
    "salidas analógicas": "analog outputs",
    "salidas analogicas": "analog outputs",
    "bajo consumo": "low power",
    "cifrado": "encryption ipsec tls",
    "muestreo": "sampling rate",
    "servidor": "server data center",
    "centro de datos": "data center",
}
