"""Genera costos/TCO_asistente_sustitutos.xlsx (todas las cifras derivadas son fórmulas).

    python costos/generar_tco.py
"""

import re
import zipfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.properties import CalcProperties

SALIDA = Path(__file__).resolve().parent / "TCO_asistente_sustitutos.xlsx"
AZUL = Font(name="Arial", size=10, color="0000FF")
NEGRO = Font(name="Arial", size=10)
VERDE = Font(name="Arial", size=10, color="008000")
NEGRITA = Font(name="Arial", size=10, bold=True)
TITULO = Font(name="Arial", size=14, bold=True)
NOTA = Font(name="Arial", size=9, italic=True)
ENCABEZADO = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FONDO_ENC = PatternFill("solid", fgColor="1F3864")
AMARILLO = PatternFill("solid", fgColor="FFFF00")
GRIS = PatternFill("solid", fgColor="F2F2F2")
LINEA = Border(bottom=Side(style="thin", color="BFBFBF"))
USD = '$#,##0;($#,##0);"-"'
USD2 = '$#,##0.00;($#,##0.00);"-"'
USD4 = '$#,##0.0000;($#,##0.0000);"-"'
MXN = '$#,##0" MXN";($#,##0" MXN");"-"'
PCT = '0.0%;(0.0%);"-"'
NUM = '#,##0;(#,##0);"-"'
LLENO, AHORRO = "Todo en Databricks", "Sin Vector Search"

wb = Workbook()


def hoja(nombre, titulo, anchos, nota=None):
    ws = wb.create_sheet(nombre) if wb.active.title != "Sheet" else wb.active
    ws.title = nombre
    ws["A1"] = titulo
    ws["A1"].font = TITULO
    if nota:
        ws["A2"] = nota
        ws["A2"].font = NOTA
    for col, ancho in anchos.items():
        ws.column_dimensions[col].width = ancho
    return ws


def encabezados(ws, fila, textos):
    for i, t in enumerate(textos, start=1):
        c = ws.cell(row=fila, column=i, value=t)
        c.font, c.fill = ENCABEZADO, FONDO_ENC
        c.alignment = Alignment(wrap_text=True, vertical="center")


def texto(ws, fila, columna, valor, fuente=NEGRO):
    c = ws.cell(row=fila, column=columna, value=valor)
    c.font = fuente
    c.alignment = Alignment(wrap_text=True, vertical="top")
    return c


def numero(ws, fila, columna, valor, formato, fuente=None):
    c = ws.cell(row=fila, column=columna, value=valor)
    es_formula = isinstance(valor, str) and valor.startswith("=")
    c.font = fuente or ((VERDE if "!" in valor else NEGRO) if es_formula else AZUL)
    c.number_format = formato
    c.alignment = Alignment(vertical="top")
    return c


# ------------------------------------------------------------------ Supuestos
sup = hoja("Supuestos", "Supuestos (cambia las celdas azules y todo se recalcula)",
           {"A": 52, "B": 14, "C": 12, "D": 74, "E": 12},
           "Azul = dato que puedes cambiar · amarillo = supuesto importante · negro = fórmula · verde = viene de otra hoja. "
           "'Verificar' = confirmar antes de firmar un presupuesto.")
encabezados(sup, 3, ["Concepto", "Valor", "Unidad", "De dónde sale", "Estado"])
REF = {}


def r(concepto):
    return REF[concepto]


SUPUESTOS = [
    ("Moneda", None, None, None, None, False),
    ("Pesos por dólar", 17.5, "MXN/USD", "Sin cotización confirmada de noviembre de 2026: usar el FIX de Banxico", "Verificar", True),
    ("Nube (Databricks)", None, None, None, None, False),
    ("Tarifa por DBU (serverless)", 0.07, "USD/DBU", "Guía externa de precios (databrickspricing.pages.dev); depende de nube, región y contrato", "Verificar", True),
    ("Vector Search Standard: DBU por hora por unidad", 4, "DBU/h", "Databricks docs: Serverless DBU consumption by SKU", "Docs", False),
    ("Unidades de Vector Search", 1, "unidades", "130 fragmentos; una unidad Standard soporta ~2M vectores", "Calculado", False),
    ("Horas encendido Vector Search al mes", 730, "h/mes", "Todo el día, todos los días", "Supuesto", False),
    ("Costo Databricks App por hora", 0.5, "USD/h", "Tamaño Medium = 0.5 DBU/h (docs de Databricks Apps); el precio por DBU de Apps no está confirmado", "Verificar", True),
    ("Horas encendida la app al mes", 730, "h/mes", "Todo el día, todos los días", "Supuesto", False),
    ("Corridas del pipeline al mes", 4, "corridas", "Volver a leer catálogo y datasheets cada semana", "Supuesto", False),
    ("Páginas por corrida", 34, "páginas", "Los 33 PDFs del catálogo y los datasheets", "Medido", False),
    ("ai_parse_document: precio por 1,000 páginas", 4.55, "USD", "Complejidad media (texto con tablas), precio de lista sin promoción", "Lista", False),
    ("Cómputo serverless por corrida", 0.85, "USD", "Notebooks, tablas, matriz e índice; menos de 1 minuto de trabajo real", "Verificar", True),
    ("Costo por corrida del pipeline",
     lambda: f"={r('Páginas por corrida')}*{r('ai_parse_document: precio por 1,000 páginas')}/1000+{r('Cómputo serverless por corrida')}",
     "USD", "Leer los PDFs más el cómputo", "Calculado", False),
    ("Uso y LLM", None, None, None, None, False),
    ("Consultas al mes", 500, "consultas", "Unas 25 por día hábil entre clientes y asesores", "Supuesto", True),
    ("Búsquedas que usan el LLM de respaldo", 0.25, "%", "Descripciones con palabras que las reglas no conocen", "Supuesto", True),
    ("Búsquedas que usan el agente", 0.15, "%", "No está en catálogo, preguntas técnicas o de inventario", "Supuesto", True),
    ("Búsquedas con resumen redactado", 0.0, "%", "Switch 'Resumen con LLM': apagado por omisión", "Supuesto", False),
    ("Búsquedas resueltas sólo con reglas (sin LLM)",
     lambda: f"=1-{r('Búsquedas que usan el LLM de respaldo')}-{r('Búsquedas que usan el agente')}",
     "%", "El resto: números de parte y descripciones que las reglas entienden. Cuestan 0 tokens", "Calculado", False),
    ("Tokens de entrada: LLM de respaldo", 1571, "tokens", "Promedio de 3 búsquedas reales, 1 llamada (Llama 3.3 70B, 2026-11-03)", "Medido", False),
    ("Tokens de salida: LLM de respaldo", 100, "tokens", "Mismas 3 búsquedas", "Medido", False),
    ("Tokens de entrada: agente", 5112, "tokens", "Promedio de 5 búsquedas reales, 2 a 3 llamadas (Llama 3.3 70B, 2026-11-03)", "Medido", False),
    ("Tokens de salida: agente", 120, "tokens", "Mismas 5 búsquedas", "Medido", False),
    ("Tokens de entrada: resumen", 1487, "tokens", "Una búsqueda real con el switch prendido", "Medido", False),
    ("Tokens de salida: resumen", 303, "tokens", "Misma búsqueda", "Medido", False),
    ("Tokens de entrada por consulta",
     lambda: (f"={r('Búsquedas que usan el LLM de respaldo')}*{r('Tokens de entrada: LLM de respaldo')}"
              f"+{r('Búsquedas que usan el agente')}*{r('Tokens de entrada: agente')}"
              f"+{r('Búsquedas con resumen redactado')}*{r('Tokens de entrada: resumen')}"),
     "tokens", "Promedio según el tipo de búsqueda. No descuenta las preguntas repetidas, que salen de caché", "Calculado", False),
    ("Tokens de salida por consulta",
     lambda: (f"={r('Búsquedas que usan el LLM de respaldo')}*{r('Tokens de salida: LLM de respaldo')}"
              f"+{r('Búsquedas que usan el agente')}*{r('Tokens de salida: agente')}"
              f"+{r('Búsquedas con resumen redactado')}*{r('Tokens de salida: resumen')}"),
     "tokens", "Promedio según el tipo de búsqueda", "Calculado", False),
    ("Tarifa por DBU (Model Serving)", 0.07, "USD/DBU", "Da los $0.50 / $1.50 por millón de tokens de la guía externa de precios", "Verificar", True),
    ("Llama 3.3 70B: DBU por millón de tokens de entrada", 7.143, "DBU/MTok", "Databricks: precios de Foundation Model Serving, pago por token", "Lista", False),
    ("Llama 3.3 70B: DBU por millón de tokens de salida", 21.429, "DBU/MTok", "Databricks: precios de Foundation Model Serving, pago por token", "Lista", False),
    ("Precio de entrada del LLM",
     lambda: f"={r('Llama 3.3 70B: DBU por millón de tokens de entrada')}*{r('Tarifa por DBU (Model Serving)')}",
     "USD/MTok", "Llama 3.3 70B en Databricks: el modelo que usa la app", "Calculado", False),
    ("Precio de salida del LLM",
     lambda: f"={r('Llama 3.3 70B: DBU por millón de tokens de salida')}*{r('Tarifa por DBU (Model Serving)')}",
     "USD/MTok", "Llama 3.3 70B en Databricks: el modelo que usa la app", "Calculado", False),
    ("Referencia: Claude Opus 5.5, entrada", 4, "USD/MTok", "Lista de precios de Anthropic (oct-2026). El código también puede usar este proveedor", "Lista", False),
    ("Referencia: Claude Opus 5.5, salida", 20, "USD/MTok", "Lista de precios de Anthropic (oct-2026)", "Lista", False),
    ("Mientras se construye", None, None, None, None, False),
    ("Meses de construcción", 2, "meses", "Tiempo con la nube contratada antes de salir", "Supuesto", True),
    ("Horas al mes con la app de pruebas encendida", 176, "h/mes", "8 horas por día hábil", "Supuesto", False),
    ("Corridas del pipeline mientras se construye", 60, "corridas", "Cada ajuste a la lectura de PDFs o a las reglas vuelve a correrlo", "Supuesto", False),
    ("Llamadas de prueba al LLM", 5000, "llamadas", "Probar reglas, agente y conjuntos de evaluación varias veces", "Supuesto", False),
    ("Tokens de entrada por llamada de prueba", 2000, "tokens", "Promedio de las llamadas medidas", "Medido", False),
    ("Tokens de salida por llamada de prueba", 100, "tokens", "Promedio de las llamadas medidas", "Medido", False),
    ("Mantenimiento técnico", None, None, None, None, False),
    ("Horas al mes con el ambiente de pruebas encendido", 40, "h/mes", "Probar cambios antes de pasarlos a la app real", "Supuesto", False),
    ("Evaluaciones completas al mes", 4, "corridas", "Una por semana, después de actualizar el catálogo", "Supuesto", False),
    ("Consultas por evaluación", 149, "consultas", "Los 6 conjuntos de prueba del repositorio", "Medido", False),
    ("Reindexaciones extra al mes", 2, "corridas", "Cuando cambian datasheets fuera de la corrida semanal", "Supuesto", False),
    ("Almacenamiento y respaldos al mes", 1, "USD", "Hoy son menos de 2 MB; alcanza de sobra para bitácoras e historial", "Supuesto", False),
    ("Negocio", None, None, None, None, False),
    ("Inventario objetivo a mover al año", 4000000, "USD", "Objetivo que planteó Emerson", "Emerson", False),
    ("Solicitudes de piezas no disponibles al mes", 200, "solicitudes", "Ajustar con el historial real de ventas", "Supuesto", True),
    ("Ticket promedio por solicitud", 1500, "USD", "El precio medio del catálogo activo ronda los $1,000", "Supuesto", True),
    ("Conversión actual (sin asistente)", 0.30, "%", "Hoy muchas solicitudes se pierden por falta de respuesta técnica", "Supuesto", True),
    ("Conversión con asistente", 0.45, "%", "Respuesta inmediata con sustituto, precio y stock", "Supuesto", True),
    ("Margen bruto", 0.15, "%", "Típico de distribución de hardware", "Supuesto", True),
]
FORMATOS = {"%": PCT, "USD/MTok": USD2, "DBU/MTok": "0.000", "MXN/USD": "0.00"}
fila = 4
for concepto, valor, unidad, nota, estado, clave in SUPUESTOS:
    if valor is None:
        sup.cell(row=fila, column=1, value=concepto).font = NEGRITA
        sup.cell(row=fila, column=1).fill = GRIS
        fila += 1
        continue
    sup.cell(row=fila, column=1, value=concepto).font = NEGRO
    calculado = callable(valor)
    c = sup.cell(row=fila, column=2, value=valor() if calculado else valor)
    c.font = NEGRO if calculado else AZUL
    if unidad in FORMATOS:
        c.number_format = FORMATOS[unidad]
    elif unidad in ("USD/DBU", "USD/h"):
        c.number_format = USD2
    else:
        c.number_format = NUM if unidad != "USD" else USD2 if calculado or valor < 100 else USD
    if clave:
        c.fill = AMARILLO
    sup.cell(row=fila, column=3, value=unidad).font = NEGRO
    sup.cell(row=fila, column=4, value=nota).font = NEGRO
    sup.cell(row=fila, column=5, value=estado).font = NEGRO
    for col in range(1, 6):
        sup.cell(row=fila, column=col).border = LINEA
    REF[concepto] = f"Supuestos!$B${fila}"
    fila += 1

# ------------------------------------------------------------------ Precios que se repiten
VECTOR_HORA = (f"={r('Vector Search Standard: DBU por hora por unidad')}*{r('Unidades de Vector Search')}*"
               f"{r('Tarifa por DBU (serverless)')}")
PIPELINE_CORRIDA = f"={r('Costo por corrida del pipeline')}"
APP_HORA = f"={r('Costo Databricks App por hora')}"
LLM_PRUEBA = (f"=({r('Tokens de entrada por llamada de prueba')}*{r('Precio de entrada del LLM')}+"
              f"{r('Tokens de salida por llamada de prueba')}*{r('Precio de salida del LLM')})/1000000")
LLM_CONSULTA = (f"=({r('Tokens de entrada por consulta')}*{r('Precio de entrada del LLM')}+"
                f"{r('Tokens de salida por consulta')}*{r('Precio de salida del LLM')})/1000000")


def renglones(ws, filas, anual=False):
    """filas: (qué, cantidad, unidad, precio). Devuelve la fila del total."""
    for i, (concepto, cantidad, unidad, precio) in enumerate(filas, start=4):
        texto(ws, i, 1, concepto)
        numero(ws, i, 2, cantidad, NUM)
        texto(ws, i, 3, unidad)
        numero(ws, i, 4, precio, USD4)
        numero(ws, i, 5, f"=B{i}*D{i}", USD2)
        if anual:
            numero(ws, i, 6, f"=E{i}*12", USD2)
    total = 4 + len(filas)
    ws.cell(row=total, column=1, value="Total").font = NEGRITA
    numero(ws, total, 5, f"=SUM(E4:E{total - 1})", USD2, NEGRITA)
    if anual:
        numero(ws, total, 6, f"=SUM(F4:F{total - 1})", USD2, NEGRITA)
    return total


# ------------------------------------------------------------------ Desarrollo
dev = hoja("Desarrollo", "Cuánto cuesta en tecnología construirlo", {"A": 58, "B": 12, "C": 14, "D": 14, "E": 14},
           "Lo que se consume de nube y LLM mientras se construye. Se paga una vez.")
encabezados(dev, 3, ["Qué se usa", "Cantidad", "Unidad", "Precio (USD)", "Costo (USD)"])
meses = r("Meses de construcción")
fila_dev = renglones(dev, [
    ("Vector Search encendido mientras se construye", f"={r('Horas encendido Vector Search al mes')}*{meses}", "horas", VECTOR_HORA),
    ("App de pruebas en Databricks", f"={r('Horas al mes con la app de pruebas encendida')}*{meses}", "horas", APP_HORA),
    ("Leer los PDFs y reconstruir tablas, matriz e índice", f"={r('Corridas del pipeline mientras se construye')}", "corridas", PIPELINE_CORRIDA),
    ("Pruebas con el LLM (Llama 3.3 70B)", f"={r('Llamadas de prueba al LLM')}", "llamadas", LLM_PRUEBA),
])
DESARROLLO = f"Desarrollo!$E${fila_dev}"

# ------------------------------------------------------------------ Mantenimiento
man = hoja("Mantenimiento", "Cuánto cuesta en tecnología mantenerlo",
           {"A": 58, "B": 12, "C": 14, "D": 14, "E": 14, "F": 14},
           "Lo que consume cada mes cuidar que siga funcionando, además de tenerlo encendido.")
encabezados(man, 3, ["Qué se usa cada mes", "Cantidad", "Unidad", "Precio (USD)", "Costo al mes", "Costo al año"])
fila_man = renglones(man, [
    ("Ambiente de pruebas para revisar cambios", f"={r('Horas al mes con el ambiente de pruebas encendido')}", "horas", APP_HORA),
    ("Evaluaciones para confirmar que no se rompió nada",
     f"={r('Evaluaciones completas al mes')}*{r('Consultas por evaluación')}", "consultas", LLM_CONSULTA),
    ("Reindexar cuando cambian datasheets", f"={r('Reindexaciones extra al mes')}", "corridas", PIPELINE_CORRIDA),
    ("Almacenamiento y respaldos", "=1", "mes", f"={r('Almacenamiento y respaldos al mes')}"),
], anual=True)
MANTENIMIENTO_ANUAL = f"Mantenimiento!$F${fila_man}"

# ------------------------------------------------------------------ Operación mensual
op = hoja("Operacion_mensual", "Cuánto cuesta tenerlo encendido cada mes", {"A": 44, "B": 20, "C": 20, "D": 74},
          f"'{AHORRO}': la búsqueda corre dentro de la app, porque 32 productos caben en memoria. Conviene mientras el catálogo sea chico.")
encabezados(op, 3, ["Concepto", LLENO, AHORRO, "Cómo se calcula"])
LLM = (f"={r('Consultas al mes')}*({r('Tokens de entrada por consulta')}*{r('Precio de entrada del LLM')}+"
       f"{r('Tokens de salida por consulta')}*{r('Precio de salida del LLM')})/1000000")
APP = f"={r('Costo Databricks App por hora')}*{r('Horas encendida la app al mes')}"
PIPELINE = f"={r('Corridas del pipeline al mes')}*{r('Costo por corrida del pipeline')}"
OPERACION = [
    ("Vector Search",
     f"={r('Vector Search Standard: DBU por hora por unidad')}*{r('Unidades de Vector Search')}*"
     f"{r('Horas encendido Vector Search al mes')}*{r('Tarifa por DBU (serverless)')}",
     "=0", "DBU por hora × unidades × horas × tarifa"),
    ("App (Streamlit en Databricks)", APP, APP, "Costo por hora × horas encendida"),
    ("LLM (respaldo y agente, Llama 3.3 70B)", LLM, LLM,
     "Consultas × tokens promedio × precio. Si el LLM falla, las reglas siguen respondiendo y el costo es 0"),
    ("Pipeline (volver a leer los PDFs)", PIPELINE, PIPELINE, "Corridas × costo por corrida"),
    ("Almacenamiento", "=0", "=0", "Menos de 5 MB entre PDFs y tablas: costo despreciable"),
]
for i, (concepto, lleno, ahorro, nota) in enumerate(OPERACION, start=4):
    texto(op, i, 1, concepto)
    numero(op, i, 2, lleno, USD2)
    numero(op, i, 3, ahorro, USD2)
    texto(op, i, 4, nota)
FILA_TOTAL_OP = 4 + len(OPERACION)
op.cell(row=FILA_TOTAL_OP, column=1, value="Total al mes").font = NEGRITA
op.cell(row=FILA_TOTAL_OP + 1, column=1, value="Total repartido entre las búsquedas del mes").font = NEGRO
op.cell(row=FILA_TOTAL_OP + 1, column=4, value="No es lo que cuesta una búsqueda: es casi todo costo fijo dividido entre pocas búsquedas. Con más uso baja").font = NEGRO
op.cell(row=FILA_TOTAL_OP + 3, column=1, value="Referencia: el LLM con Claude Opus 5.5").font = NEGRO
op.cell(row=FILA_TOTAL_OP + 3, column=4, value="Mismo uso con otro modelo. No suma al total: sólo muestra cuánto cambiaría").font = NEGRO
for col in ("B", "C"):
    numero(op, FILA_TOTAL_OP, "BC".index(col) + 2, f"=SUM({col}4:{col}{FILA_TOTAL_OP - 1})", USD2, NEGRITA)
    numero(op, FILA_TOTAL_OP + 1, "BC".index(col) + 2, f"=IFERROR({col}{FILA_TOTAL_OP}/{r('Consultas al mes')},0)", USD4)
    numero(op, FILA_TOTAL_OP + 3, "BC".index(col) + 2,
           f"={r('Consultas al mes')}*({r('Tokens de entrada por consulta')}*{r('Referencia: Claude Opus 5.5, entrada')}+"
           f"{r('Tokens de salida por consulta')}*{r('Referencia: Claude Opus 5.5, salida')})/1000000", USD2)
fila_uso = FILA_TOTAL_OP + 5
op.cell(row=fila_uso, column=1, value=f"Si hay más búsquedas ({LLENO})").font = NEGRITA
encabezados(op, fila_uso + 1, ["Búsquedas al mes", "Total al mes", "Repartido por búsqueda"])
for i, busquedas in enumerate((f"={r('Consultas al mes')}", 5000, 50000), start=fila_uso + 2):
    numero(op, i, 1, busquedas, NUM).alignment = Alignment(horizontal="left")
    numero(op, i, 2, f"=$B${FILA_TOTAL_OP}-$B$6+A{i}*{LLM_CONSULTA[1:]}", USD2)
    numero(op, i, 3, f"=IFERROR(B{i}/A{i},0)", USD4)
texto(op, fila_uso + 2, 4, "El total casi no se mueve: lo que cuesta es tener el sistema encendido, no usarlo")

# ------------------------------------------------------------------ TCO anual
tco = hoja("TCO_anual", "Costo total de la tecnología por año (TCO)", {"A": 52, "B": 20, "C": 20, "D": 58})
encabezados(tco, 3, ["Concepto", LLENO, AHORRO, "Nota"])
FILAS_TCO = [
    ("Construirlo", f"={DESARROLLO}", f"={DESARROLLO}-Desarrollo!$E$4", "Se paga una vez. Sin Vector Search tampoco se paga mientras se construye"),
    ("Tenerlo encendido 12 meses", f"=Operacion_mensual!B{FILA_TOTAL_OP}*12", f"=Operacion_mensual!C{FILA_TOTAL_OP}*12", "App, búsqueda, LLM y pipeline"),
    ("Mantenerlo 12 meses", f"={MANTENIMIENTO_ANUAL}", f"={MANTENIMIENTO_ANUAL}", "Pruebas, evaluaciones y reindexación"),
]
for i, (concepto, lleno, ahorro, nota) in enumerate(FILAS_TCO, start=4):
    texto(tco, i, 1, concepto)
    numero(tco, i, 2, lleno, USD)
    numero(tco, i, 3, ahorro, USD)
    texto(tco, i, 4, nota)
for fila_t, concepto in ((8, "TCO primer año"), (9, "TCO de cada año siguiente"), (10, "Mantenimiento de un año"), (11, "Total repartido entre las búsquedas, año 2 en adelante")):
    tco[f"A{fila_t}"] = concepto
    tco[f"A{fila_t}"].font = NEGRO if fila_t == 11 else NEGRITA
for col in ("B", "C"):
    tco[f"{col}8"] = f"=SUM({col}4:{col}6)"
    tco[f"{col}9"] = f"={col}5+{col}6"
    tco[f"{col}10"] = f"={col}6"
    tco[f"{col}11"] = f"=IFERROR({col}9/({r('Consultas al mes')}*12),0)"
    for fila_t in (8, 9, 10):
        tco[f"{col}{fila_t}"].number_format, tco[f"{col}{fila_t}"].font = USD, NEGRITA
    tco[f"{col}11"].number_format, tco[f"{col}11"].font = USD2, NEGRO
texto(tco, 11, 4, "No es lo que cuesta una búsqueda: incluye tener todo encendido. El costo real está en la hoja Resumen")

# ------------------------------------------------------------------ ROI
roi = hoja("ROI", "Qué regresa: ventas recuperadas",
           {"A": 56, "B": 18, "C": 16, "D": 16, "E": 16, "F": 16})
LINEAS_ROI = [
    ("Ventas extra al año",
     f"={r('Solicitudes de piezas no disponibles al mes')}*12*{r('Ticket promedio por solicitud')}*"
     f"({r('Conversión con asistente')}-{r('Conversión actual (sin asistente)')})", USD),
    ("Utilidad bruta de esas ventas", f"=B4*{r('Margen bruto')}", USD),
    (f"TCO primer año ({LLENO})", "=TCO_anual!B8", USD),
    ("Beneficio neto del primer año", "=B5-B6", USD),
    ("ROI del primer año", "=IFERROR(B7/B6,0)", '0.0x;(0.0x);"-"'),
    ("Meses para recuperar la inversión", "=IFERROR(B6/(B5/12),0)", '0.0;(0.0);"-"'),
    ("Ventas extra como % del inventario objetivo",
     f"=IFERROR(B4/{r('Inventario objetivo a mover al año')},0)", PCT),
]
encabezados(roi, 3, ["Indicador", "Valor"])
for i, (concepto, formula, formato) in enumerate(LINEAS_ROI, start=4):
    roi.cell(row=i, column=1, value=concepto).font = NEGRITA if concepto.startswith(("Utilidad", "Beneficio", "ROI", "Meses")) else NEGRO
    numero(roi, i, 2, formula, formato)
roi.cell(row=4, column=2).comment = Comment("Solicitudes × 12 × ticket × (conversión con asistente − conversión actual). "
                                            "Son supuestos: se cambian en la hoja Supuestos.", "Costos")
roi["A15"] = "¿Y si la mejora es otra? Beneficio neto del primer año según la mejora de conversión (filas) y el ticket (columnas)"
roi["A15"].font = NEGRITA
roi["A16"] = "Mejora de conversión \\ Ticket (USD)"
roi["A16"].font, roi["A16"].fill = ENCABEZADO, FONDO_ENC
tickets = [500, 1000, 1500, 2500, 4000]
mejoras = [0.05, 0.10, 0.15, 0.20, 0.25]
for j, ticket in enumerate(tickets):
    numero(roi, 16, 2 + j, ticket, USD, Font(name="Arial", size=10, bold=True, color="0000FF"))
for i, mejora in enumerate(mejoras):
    fila_s = 17 + i
    numero(roi, fila_s, 1, mejora, PCT)
    for j in range(len(tickets)):
        col = roi.cell(row=16, column=2 + j).column_letter
        numero(roi, fila_s, 2 + j, f"={r('Solicitudes de piezas no disponibles al mes')}*12*{col}$16*$A{fila_s}*{r('Margen bruto')}-$B$6",
               USD, NEGRO)

# ------------------------------------------------------------------ Resumen
cambio = r("Pesos por dólar")
res = hoja("Resumen", "Asistente de sustitutos: cuánto cuesta la tecnología y qué regresa", {"A": 36, "B": 15, "C": 18, "D": 82},
           f"Sólo tecnología: nube, LLM y procesamiento. Escenario {LLENO}; el detalle y los supuestos están en las demás hojas.")
encabezados(res, 3, ["", "Dólares", "Pesos", "Qué significa"])
RESUMEN = [
    ("Construirlo", "=TCO_anual!B4", "Un pago: la nube encendida mientras se arma, leer los PDFs una y otra vez y probar el LLM."),
    ("Tenerlo encendido un año", "=TCO_anual!B5", "Casi todo es tener prendidas la app y la búsqueda, todo el día. El LLM cuesta centavos."),
    ("Mantenerlo un año", "=TCO_anual!B6", "Un ambiente de pruebas, evaluaciones cada semana y volver a indexar cuando cambian datasheets."),
    ("Total del primer año", "=TCO_anual!B8", "Todo lo anterior junto."),
    ("Cada año siguiente", "=TCO_anual!B9", "Sólo encendido y mantenido."),
    ("Utilidad estimada al año", "=ROI!B5", "Margen de las ventas que hoy se pierden por no tener un sustituto a la mano. Depende de los supuestos."),
]
for i, (concepto, formula, significado) in enumerate(RESUMEN, start=4):
    negrita = concepto.startswith(("Total", "Utilidad"))
    texto(res, i, 1, concepto, NEGRITA if negrita else NEGRO)
    numero(res, i, 2, formula, USD, NEGRITA if negrita else None)
    numero(res, i, 3, f"=B{i}*{cambio}", MXN, NEGRITA if negrita else VERDE)
    texto(res, i, 4, significado)
    for col in range(1, 5):
        res.cell(row=i, column=col).border = LINEA
fila_res = 4 + len(RESUMEN)
texto(res, fila_res, 1, "Meses para recuperarlo", NEGRITA)
numero(res, fila_res, 2, "=ROI!B9", '0.0;(0.0);"-"', NEGRITA)
texto(res, fila_res, 4, "Con la utilidad estimada. Los precios de nube son los más firmes; la mejora en ventas es la apuesta.")
fila_b = fila_res + 2
res.cell(row=fila_b, column=1, value="Cuánto cuesta cada búsqueda").font = NEGRITA
res.cell(row=fila_b, column=4, value="Menos de un centavo de dólar. Lo que cuesta es tener el sistema encendido, no usarlo.").font = NEGRITA
BUSQUEDAS = [
    ("Por número de parte", "=0", "Las reglas la resuelven solas: no usa el LLM."),
    ("Descripción con LLM de respaldo", f"=({r('Tokens de entrada: LLM de respaldo')}*{r('Precio de entrada del LLM')}+"
     f"{r('Tokens de salida: LLM de respaldo')}*{r('Precio de salida del LLM')})/1000000", "Una llamada al LLM para entender las palabras que las reglas no conocen."),
    ("Pregunta que llega al agente", f"=({r('Tokens de entrada: agente')}*{r('Precio de entrada del LLM')}+"
     f"{r('Tokens de salida: agente')}*{r('Precio de salida del LLM')})/1000000", "La más cara: no está en catálogo o es una pregunta técnica; son 2 a 3 llamadas."),
    ("Promedio de todas", LLM_CONSULTA, "Con la mezcla de búsquedas de la hoja Supuestos."),
]
for i, (concepto, formula, significado) in enumerate(BUSQUEDAS, start=fila_b + 1):
    texto(res, i, 1, concepto)
    numero(res, i, 2, formula, '"$"0.0000')
    numero(res, i, 3, f"=B{i}*{cambio}", '"$"0.000" MXN"', VERDE)
    texto(res, i, 4, significado)
    for col in range(1, 5):
        res.cell(row=i, column=col).border = LINEA
fila_res = fila_b + len(BUSQUEDAS) - 1
res.cell(row=fila_res + 3, column=1, value="Lo que más mueve el resultado").font = NEGRITA
for i, punto in enumerate((
        "La app encendida 24/7 es el gasto más grande, y su costo por hora falta confirmarlo con el contrato.",
        "Vector Search es el segundo. Con 32 productos se puede prescindir de él: la hoja Operacion_mensual muestra cuánto se ahorra.",
        "La mejora en conversión es un supuesto y hay que medirla. La hoja ROI muestra qué pasa si es menor.",
        "La demo actual corre en Databricks Free Edition, sin costo, pero ahí la app se detiene cada 24 horas y no sirve para operar."), start=fila_res + 4):
    res.cell(row=i, column=1, value=punto).font = NEGRO
    res.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4)

# ------------------------------------------------------------------ Fuentes
fu = hoja("Fuentes", "Fuentes y notas", {"A": 40, "B": 112})
FUENTES = [
    ("Vector Search DBU/h", "Databricks docs, Serverless DBU consumption by SKU: https://docs.databricks.com/aws/resources/pricing"),
    ("Tarifa USD/DBU", "Guía independiente (no oficial): https://databrickspricing.pages.dev/ai-pricing. Verificar con databricks.com/pricing"),
    ("ai_parse_document", "Complejidad media: 60 a 65 DBU por 1,000 páginas, $4.20 a $4.55 en US East: https://www.databricks.com/product/pricing/ai-functions"),
    ("Alcance", "Sólo tecnología. No incluye sueldos ni horas de personas"),
    ("Tamaño de Databricks Apps", "https://docs.databricks.com/gcp/en/dev-tools/databricks-apps/compute-size"),
    ("Precio LLM", "Llama 3.3 70B: 7.143 / 21.429 DBU por millón de tokens de entrada / salida: https://www.databricks.com/product/pricing/foundation-model-serving"),
    ("Tokens por búsqueda", "Medidos el 2026-11-03 con el uso que devuelve el endpoint, en búsquedas reales por el mismo camino que la app"),
    ("Mezcla de búsquedas", "Supuesto: calibrar con el uso real. En las pruebas el LLM entró en 59 de 149 búsquedas, pero esos conjuntos son casi todos descripciones"),
    ("Referencia Claude Opus 5.5", "$4 / $20 por millón de tokens de entrada / salida (lista de precios de Anthropic, oct-2026)"),
    ("Objetivo de negocio", "Mover inventario por $4M USD al año, según lo planteado por Emerson"),
    ("Supuestos", "Todo lo marcado 'Supuesto' o 'Verificar' debe calibrarse con datos reales del distribuidor"),
]
encabezados(fu, 3, ["Dato", "Fuente"])
for i, (dato, fuente) in enumerate(FUENTES, start=4):
    texto(fu, i, 1, dato)
    texto(fu, i, 2, fuente)

ORDEN = ["Resumen", "Desarrollo", "Mantenimiento", "Operacion_mensual", "TCO_anual", "ROI", "Supuestos", "Fuentes"]
wb._sheets = [wb[n] for n in ORDEN]
wb.active = 0
for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
    ws.sheet_view.tabSelected = ws.title == "Resumen"
    ws.freeze_panes = "A4"
wb.calculation = CalcProperties(fullCalcOnLoad=True)   # Excel recalcula todo al abrir
SALIDA.parent.mkdir(exist_ok=True)
wb.save(SALIDA)


# ------------------------------------------------------------------ Resultados guardados
# openpyxl sólo escribe fórmulas: sin esto, una vista previa o pandas verían las celdas vacías.
def resultados() -> dict:
    """{(hoja, celda): valor} de todas las fórmulas. Sólo usan + - * /, SUM e IFERROR."""
    memo = {}

    def celda(hoja_, ref):
        ref = ref.replace("$", "")
        if (hoja_, ref) not in memo:
            v = wb[hoja_][ref].value
            memo[hoja_, ref] = evaluar(hoja_, v[1:]) if isinstance(v, str) and v.startswith("=") else (v or 0)
        return memo[hoja_, ref]

    def rango(hoja_, inicio, fin):
        return [celda(hoja_, c.coordinate) for fila_r in wb[hoja_][f"{inicio}:{fin}".replace("$", "")] for c in fila_r]

    def evaluar(hoja_, formula):
        def traducir(m):
            h = m.group(1) or hoja_
            return f"rango({h!r},{m.group(2)!r},{m.group(3)!r})" if m.group(3) else f"celda({h!r},{m.group(2)!r})"
        codigo = re.sub(r"(?:(\w+)!)?(\$?[A-Z]{1,2}\$?\d+)(?::(\$?[A-Z]{1,2}\$?\d+))?", traducir, formula)
        return eval(codigo, {"celda": celda, "rango": rango, "SUM": sum, "IFERROR": lambda valor, _: valor})

    return {(ws.title, c.coordinate): celda(ws.title, c.coordinate) for ws in wb.worksheets for fila_r in ws.iter_rows()
            for c in fila_r if isinstance(c.value, str) and c.value.startswith("=")}


def guardar_resultados():
    valores = resultados()
    with zipfile.ZipFile(SALIDA) as z:
        partes = {n: z.read(n) for n in z.namelist()}
    for i, ws in enumerate(wb.worksheets, start=1):
        nombre = f"xl/worksheets/sheet{i}.xml"

        def poner(m):
            return f"{m.group(1)}<v>{valores[ws.title, m.group(2)]!r}</v></c>"
        partes[nombre] = re.sub(r'(<c r="([A-Z]+\d+)"[^>]*><f>[^<]*</f>)<v ?/>\s*</c>', poner,
                                partes[nombre].decode("utf-8")).encode("utf-8")
    with zipfile.ZipFile(SALIDA, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in partes.items():
            z.writestr(nombre, contenido)


guardar_resultados()
print(SALIDA)
