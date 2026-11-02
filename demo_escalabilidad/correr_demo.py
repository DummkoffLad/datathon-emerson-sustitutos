"""Prueba de escalabilidad: agregar productos nuevos SIN cambiar código.

    python demo_escalabilidad/correr_demo.py

Qué hace:
  1. Copia los 33 PDFs originales a demo_escalabilidad/pdfs/ (los originales no se tocan).
  2. Agrega 2 datasheets nuevos inventados (marcados DEMO) en PDF:
       - AN-100Q2: tarjeta de red 100GbE casi idéntica a la Intel E810.
       - AS-6AX:   sensor de movimiento (IMU) de 6 ejes, como el MPU-6050.
  3. Agrega sus precios y stock en actualizacion_catalogo.csv (simula el ERP).
  4. Corre el mismo pipeline sobre ambas carpetas y compara antes vs. después.

Resultado esperado: la E810 pasa de "ConnectX-7, grado B" a "AN-100Q2, grado A",
y el MPU-6050 pasa de "sin sustituto" a tener uno.
"""

from __future__ import annotations

import csv
import shutil
import sys
import textwrap
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from motor.base import ARCHIVO_ACTUALIZACION, construir_base  # noqa: E402
from motor.consulta import Motor  # noqa: E402

ORIGEN = RAIZ / "datos" / "pdfs"
DESTINO = Path(__file__).resolve().parent / "pdfs"

NUEVOS = {
    "acme-an-100q2-datasheet.pdf": [
        ("Acme Networks AN-100Q2 100GbE Adapter - DATASHEET", 13, True),
        ("Manufacturer: Acme Networks (DEMO)", 10, False),
        ("Part Number: AN-100Q2", 10, False),
        ("Category: Network / Network Controller", 10, False),
        ("Document Revision: Rev 1.0", 10, False),
        ("Language: en", 10, False),
        ("Overview", 11, True),
        ("The Acme Networks AN-100Q2 is a dual-port 100 Gigabit Ethernet adapter for cloud and enterprise "
         "servers. It supports 2x 100GbE via QSFP28 and a PCIe 4.0 x16 host interface, keeping the same "
         "cabling and slot as previous 100GbE deployments. Status: ACTIVE - currently available for purchase.", 10, False),
        ("Offload Capabilities", 11, True),
        ("RDMA: iWARP and RoCE v2 support. Tunnel offload: VXLAN, GENEVE, GRE, NVGRE. Inline IPsec and TLS "
         "encryption offload. SR-IOV: up to 512 virtual functions. Precision Time Protocol (PTP/IEEE 1588) "
         "hardware timestamping. TDP: 17W typical.", 10, False),
        ("Key Specifications Summary", 11, True),
        ("speed: 100GbE. pcie: gen4x16. sriov: 512VFs. offloads: IPsec_TLS. ports: 2x100G.", 10, False),
    ],
    "acme-as-6ax-datasheet.pdf": [
        ("Acme Sensors AS-6AX 6-Axis IMU - DATASHEET", 13, True),
        ("Manufacturer: Acme Sensors (DEMO)", 10, False),
        ("Part Number: AS-6AX", 10, False),
        ("Category: Sensor / IMU 6-Axis", 10, False),
        ("Document Revision: Rev 1.0", 10, False),
        ("Language: en", 10, False),
        ("Overview", 11, True),
        ("The AS-6AX is a 6-axis MEMS motion sensor combining a 3-axis gyroscope and a 3-axis accelerometer "
         "in a 3x3x0.8mm LGA package. Gyroscope: programmable full-scale range +/-125 to +/-2000 dps. "
         "Accelerometer: +/-2g to +/-16g. I2C interface up to 1 MHz and SPI up to 10 MHz.", 10, False),
        ("Key Specifications Summary", 11, True),
        ("gyro: 125-2000dps. accel: 2-16g. dof: 6axis. interface: I2C_SPI. size: 3x3mm.", 10, False),
    ],
}

ACTUALIZACION = [
    {"pn": "AN-100Q2", "descripcion": "Acme AN-100Q2 100GbE Adapter (DEMO)", "fabricante": "Acme Networks (DEMO)",
     "categoria": "Network", "status": "ACTIVE", "fecha_desc": "-", "ultima_compra": "-", "precio_usd": "990.00", "stock": "300"},
    {"pn": "AS-6AX", "descripcion": "Acme AS-6AX 6-Axis IMU (DEMO)", "fabricante": "Acme Sensors (DEMO)",
     "categoria": "Sensor", "status": "ACTIVE", "fecha_desc": "-", "ultima_compra": "-", "precio_usd": "6.50", "stock": "10000"},
]


def _escapar(texto: str) -> str:
    return texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def escribir_pdf(ruta: Path, bloques: list[tuple[str, int, bool]]) -> None:
    """PDF mínimo de una página con Helvetica (sin dependencias)."""
    comandos, y = ["BT"], 800
    for texto, tamano, negrita in bloques:
        for linea in textwrap.wrap(texto, 95) or [""]:
            comandos.append(f"/{'F2' if negrita else 'F1'} {tamano} Tf 1 0 0 1 50 {y} Tm ({_escapar(linea)}) Tj")
            y -= tamano + 5
        y -= 4
    comandos.append("ET")
    flujo = "\n".join(comandos).encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
        b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"\nendstream",
    ]
    salida, posiciones = b"%PDF-1.4\n", []
    for i, obj in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    inicio_xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for pos in posiciones:
        salida += b"%010d 00000 n \n" % pos
    salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, inicio_xref)
    ruta.write_bytes(salida)


def preparar() -> None:
    if DESTINO.exists():
        shutil.rmtree(DESTINO)
    DESTINO.mkdir(parents=True)
    for pdf in ORIGEN.glob("*.pdf"):
        shutil.copyfile(pdf, DESTINO / pdf.name)
    for nombre, bloques in NUEVOS.items():
        escribir_pdf(DESTINO / nombre, bloques)
    with open(DESTINO / ARCHIVO_ACTUALIZACION, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(ACTUALIZACION[0]))
        escritor.writeheader()
        escritor.writerows(ACTUALIZACION)


def mejor(base: dict, pn: str) -> str:
    filas = [f for f in base["matriz"] if f["original"] == pn and f["rango"] == 1]
    if not filas or filas[0]["grado"] == "X":
        return "sin sustituto"
    f = filas[0]
    return f"{f['candidato']} (grado {f['grado']}, ${f['precio_usd']:,.2f})"


def resumen(base: dict) -> dict:
    no_activos = [p for p in base["productos"].values() if p["status"] != "ACTIVE"]
    return {
        "productos": len(base["productos"]),
        "documentos": base["documentos"],
        "con_sustituto": sum(1 for p in no_activos if mejor(base, p["pn"]) != "sin sustituto"),
        "no_activos": len(no_activos),
    }


def main() -> None:
    preparar()
    print(f"Carpeta de la demo: {DESTINO}")
    print("  + 2 PDFs nuevos:", ", ".join(NUEVOS))
    print(f"  + {ARCHIVO_ACTUALIZACION}: {len(ACTUALIZACION)} filas (simula el ERP)\n")

    t0 = time.perf_counter()
    antes = construir_base(ORIGEN)
    t1 = time.perf_counter()
    despues = construir_base(DESTINO)
    t2 = time.perf_counter()

    ra, rd = resumen(antes), resumen(despues)
    print(f"{'':34s}{'ANTES':>28s}{'DESPUÉS':>36s}")
    print(f"{'Documentos procesados':34s}{ra['documentos']:>28}{rd['documentos']:>36}")
    print(f"{'Productos en catálogo':34s}{ra['productos']:>28}{rd['productos']:>36}")
    print(f"{'Piezas no activas con sustituto':34s}{ra['con_sustituto']:>25}/{ra['no_activos']:<2}{rd['con_sustituto']:>33}/{rd['no_activos']:<2}")
    for pn in ("E810-CQDA2", "MPU-6050"):
        print(f"{'Mejor sustituto de ' + pn:34s}{mejor(antes, pn):>28s}{mejor(despues, pn):>36s}")
    print(f"{'Tiempo del pipeline':34s}{(t1 - t0):>27.2f}s{(t2 - t1):>35.2f}s")
    print("\nCambios aplicados desde el ERP:")
    for c in despues["actualizacion_catalogo"]:
        print(f"  - {c['pn']}: {c['cambio']} · {c['detalle']}")

    motor = Motor(despues)
    for pregunta in ("Usábamos la Intel E810, ¿qué me recomiendan?", "Se nos acabó el MPU-6050, ¿con qué lo reemplazo?"):
        r = motor.responder(pregunta, usar_llm=False)
        rec = r["recomendaciones"][0] if r["recomendaciones"] else None
        print(f"\nPregunta: {pregunta}")
        if rec:
            print(f"  -> {rec['pn']} · grado {rec['grado']} · ${rec['precio_usd']:,.2f} · {rec['stock']:,} uds · "
                  f"verificador {'OK' if r['verificacion']['ok'] else 'FALLA'}")
            print("     a validar:", ", ".join(i["etiqueta"] for i in rec["a_validar"]) or "nada")
        else:
            print("  -> sin sustituto")
    print("\nCódigo modificado: ninguno. Para verlo en la app: elige «Con productos nuevos (demo)» en la barra lateral.")


if __name__ == "__main__":
    main()
