"""Genera costos/TCO_asistente_sustitutos.xlsx (todas las cifras derivadas son fórmulas).

    python costos/generar_tco.py
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

SALIDA = Path(__file__).resolve().parent / "TCO_asistente_sustitutos.xlsx"
AZUL = Font(name="Arial", size=10, color="0000FF")
NEGRO = Font(name="Arial", size=10)
VERDE = Font(name="Arial", size=10, color="008000")
NEGRITA = Font(name="Arial", size=10, bold=True)
TITULO = Font(name="Arial", size=14, bold=True)
ENCABEZADO = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FONDO_ENC = PatternFill("solid", fgColor="1F3864")
AMARILLO = PatternFill("solid", fgColor="FFFF00")
GRIS = PatternFill("solid", fgColor="F2F2F2")
LINEA = Border(bottom=Side(style="thin", color="BFBFBF"))
USD = '$#,##0;($#,##0);"-"'
USD2 = '$#,##0.00;($#,##0.00);"-"'
USD4 = '$#,##0.0000;($#,##0.0000);"-"'
PCT = '0.0%;(0.0%);"-"'
NUM = '#,##0;(#,##0);"-"'

wb = Workbook()


def hoja(nombre, titulo, anchos):
    ws = wb.create_sheet(nombre) if wb.active.title != "Sheet" else wb.active
    ws.title = nombre
    ws["A1"] = titulo
    ws["A1"].font = TITULO
    for col, ancho in anchos.items():
        ws.column_dimensions[col].width = ancho
    return ws


def encabezados(ws, fila, textos):
    for i, t in enumerate(textos, start=1):
        c = ws.cell(row=fila, column=i, value=t)
        c.font, c.fill = ENCABEZADO, FONDO_ENC
        c.alignment = Alignment(wrap_text=True, vertical="center")


# ------------------------------------------------------------------ Supuestos
sup = hoja("Supuestos", "Supuestos del análisis de costos (editar celdas azules)",
           {"A": 52, "B": 14, "C": 12, "D": 70, "E": 14})
sup["A2"] = ("Leyenda: texto azul = dato editable · fondo amarillo = supuesto clave · "
             "negro = fórmula · verde = vínculo a otra hoja. Estado 'Verificar' = confirmar con el contrato/pricing vigente.")
sup["A2"].font = Font(name="Arial", size=9, italic=True)
encabezados(sup, 3, ["Concepto", "Valor", "Unidad", "Fuente / nota", "Estado"])
SUPUESTOS = [
    ("Plataforma Databricks", None, None, None, None, False),
    ("Tarifa por DBU (serverless)", 0.07, "USD/DBU", "Guía externa de precios (databrickspricing.pages.dev); depende de nube, región y contrato", "Verificar", True),
    ("Vector Search Standard: DBU por hora por unidad", 4, "DBU/h", "Databricks docs: Serverless DBU consumption by SKU (docs.databricks.com/aws/resources/pricing)", "Docs", False),
    ("Unidades de Vector Search", 1, "unidades", "130 chunks; una unidad Standard soporta ~2M vectores", "Calculado", False),
    ("Horas encendido Vector Search al mes", 730, "h/mes", "24/7 (365 × 24 / 12)", "Supuesto", False),
    ("Costo Databricks App por hora", 0.5, "USD/h", "Supuesto del equipo para una app pequeña siempre encendida", "Verificar", True),
    ("Horas encendida la app al mes", 730, "h/mes", "24/7", "Supuesto", False),
    ("Corridas del pipeline al mes", 4, "corridas", "Re-ingesta semanal del catálogo y datasheets", "Supuesto", False),
    ("Costo por corrida del pipeline", 1.0, "USD", "33 PDFs, < 1 min de cómputo serverless; incluye ai_parse_document", "Verificar", True),
    ("Uso y LLM", None, None, None, None, False),
    ("Consultas al mes", 500, "consultas", "Supuesto: ~25 consultas por día hábil (clientes + asesores)", "Supuesto", True),
    ("Tokens de entrada por consulta", 4000, "tokens", "2 llamadas: interpretar pregunta + resumen verificado", "Estimado", False),
    ("Tokens de salida por consulta", 1200, "tokens", "Incluye razonamiento adaptativo en esfuerzo bajo", "Estimado", False),
    ("Precio de entrada del LLM", 4, "USD/MTok", "Claude Opus 5.5, precio de lista Anthropic (oct-2026)", "Lista", False),
    ("Precio de salida del LLM", 20, "USD/MTok", "Claude Opus 5.5, precio de lista Anthropic (oct-2026)", "Lista", False),
    ("Equipo", None, None, None, None, False),
    ("Costo por hora: equipo del hackathon", 25, "USD/h", "Supuesto del equipo", "Supuesto", True),
    ("Costo por hora: ingeniero (productivización y mantenimiento)", 40, "USD/h", "Supuesto del equipo", "Supuesto", True),
    ("Horas de mantenimiento al mes", 8, "h/mes", "Actualizar taxonomía, revisar calidad de datos, correr evaluación", "Supuesto", False),
    ("Negocio (ROI)", None, None, None, None, False),
    ("Inventario objetivo a mover al año", 4000000, "USD", "Enunciado del reto (Emerson)", "Reto", False),
    ("Solicitudes de piezas no disponibles al mes", 200, "solicitudes", "Supuesto: ajustar con historial real de ventas", "Supuesto", True),
    ("Ticket promedio por solicitud", 1500, "USD", "Supuesto: precio medio del catálogo activo ronda los $1,000", "Supuesto", True),
    ("Conversión actual (sin asistente)", 0.30, "%", "Supuesto: hoy muchas solicitudes se pierden por falta de respuesta técnica", "Supuesto", True),
    ("Conversión con asistente", 0.45, "%", "Supuesto: respuesta inmediata con sustituto, precio y stock", "Supuesto", True),
    ("Margen bruto", 0.15, "%", "Supuesto típico de distribución de hardware", "Supuesto", True),
    ("Minutos de experto por solicitud (hoy)", 30, "min", "Búsqueda manual en datasheets y catálogo", "Supuesto", False),
    ("Minutos de experto por solicitud (con asistente)", 5, "min", "Sólo validación de los puntos marcados 'a validar'", "Supuesto", False),
    ("Costo por hora del experto técnico", 35, "USD/h", "Supuesto", "Supuesto", False),
]
REF = {}
fila = 4
for concepto, valor, unidad, nota, estado, clave in SUPUESTOS:
    if valor is None:
        sup.cell(row=fila, column=1, value=concepto).font = NEGRITA
        sup.cell(row=fila, column=1).fill = GRIS
        fila += 1
        continue
    sup.cell(row=fila, column=1, value=concepto).font = NEGRO
    c = sup.cell(row=fila, column=2, value=valor)
    c.font = AZUL
    c.number_format = PCT if unidad == "%" else (USD2 if unidad in ("USD/DBU", "USD/h") and valor < 10 else
                                                (USD if unidad == "USD" and valor >= 100 else NUM if unidad != "USD" else USD2))
    if clave:
        c.fill = AMARILLO
    sup.cell(row=fila, column=3, value=unidad).font = NEGRO
    sup.cell(row=fila, column=4, value=nota).font = NEGRO
    sup.cell(row=fila, column=5, value=estado).font = NEGRO
    for col in range(1, 6):
        sup.cell(row=fila, column=col).border = LINEA
    REF[concepto] = f"Supuestos!$B${fila}"
    fila += 1


def r(concepto):
    return REF[concepto]


# ------------------------------------------------------------------ Desarrollo
dev = hoja("Desarrollo", "Costo de desarrollo", {"A": 58, "B": 10, "C": 10, "D": 14, "E": 16})
encabezados(dev, 3, ["Actividad", "Horas", "Personas", "Tarifa (USD/h)", "Costo (USD)"])
FASES = [
    ("Fase 1 · Hackathon (prototipo funcional)", "Costo por hora: equipo del hackathon", [
        ("Ingesta y parsing (catálogo con tabla por coordenadas + 32 datasheets)", 6, 1),
        ("Extracción de specs, taxonomía por categoría y calidad de datos", 8, 1),
        ("Motor de compatibilidad (grados A/B/C/X) y matriz de sustitución", 8, 1),
        ("Agente de consulta, verificador y LLM opcional", 8, 1),
        ("App Streamlit (chat, matriz, oportunidad, calidad, evaluación)", 5, 1),
        ("Evaluación (37 consultas) y baseline RAG", 4, 1),
        ("Databricks: bundle, notebooks, Vector Search, MLflow", 6, 1),
        ("README, análisis de costos y pitch", 4, 1),
    ]),
    ("Fase 2 · Productivización (opcional, fuera del hackathon)", "Costo por hora: ingeniero (productivización y mantenimiento)", [
        ("Integración con ERP/CRM para precio y stock en vivo", 60, 1),
        ("Autenticación y permisos (SSO + Unity Catalog)", 24, 1),
        ("Ampliar taxonomía a nuevas categorías y fabricantes", 40, 1),
        ("Monitoreo, trazas y alertas de calidad", 24, 1),
        ("Piloto con asesores de ventas y ajuste de reglas", 24, 1),
    ]),
]
fila = 4
TOTALES_FASE = []
for nombre, tarifa, actividades in FASES:
    dev.cell(row=fila, column=1, value=nombre).font = NEGRITA
    dev.cell(row=fila, column=1).fill = GRIS
    fila += 1
    inicio = fila
    for act, horas, personas in actividades:
        dev.cell(row=fila, column=1, value=act).font = NEGRO
        dev.cell(row=fila, column=2, value=horas).font = AZUL
        dev.cell(row=fila, column=3, value=personas).font = AZUL
        t = dev.cell(row=fila, column=4, value=f"={r(tarifa)}")
        t.font, t.number_format = VERDE, USD2
        cst = dev.cell(row=fila, column=5, value=f"=B{fila}*C{fila}*D{fila}")
        cst.font, cst.number_format = NEGRO, USD
        fila += 1
    dev.cell(row=fila, column=1, value=f"Subtotal {nombre.split('·')[0].strip()}").font = NEGRITA
    h = dev.cell(row=fila, column=2, value=f"=SUM(B{inicio}:B{fila - 1})")
    h.font, h.number_format = NEGRITA, NUM
    s = dev.cell(row=fila, column=5, value=f"=SUM(E{inicio}:E{fila - 1})")
    s.font, s.number_format = NEGRITA, USD
    TOTALES_FASE.append(f"Desarrollo!$E${fila}")
    fila += 2

# ------------------------------------------------------------------ Operación mensual
op = hoja("Operacion_mensual", "Costo de operación mensual por escenario",
          {"A": 44, "B": 22, "C": 22, "D": 70})
encabezados(op, 3, ["Concepto", "Gestionado (Databricks)", "Lean (índice en memoria)", "Cómo se calcula"])
OPERACION = [
    ("Vector Search (endpoint Standard)",
     f"={r('Vector Search Standard: DBU por hora por unidad')}*{r('Unidades de Vector Search')}*"
     f"{r('Horas encendido Vector Search al mes')}*{r('Tarifa por DBU (serverless)')}",
     "=0", "DBU/h × unidades × horas × tarifa. En Lean se usa BM25 dentro de la app (32 productos caben en memoria)."),
    ("Databricks App (Streamlit)",
     f"={r('Costo Databricks App por hora')}*{r('Horas encendida la app al mes')}",
     f"={r('Costo Databricks App por hora')}*{r('Horas encendida la app al mes')}",
     "Costo por hora × horas encendida"),
    ("LLM (interpretar + resumir)",
     f"={r('Consultas al mes')}*({r('Tokens de entrada por consulta')}*{r('Precio de entrada del LLM')}+"
     f"{r('Tokens de salida por consulta')}*{r('Precio de salida del LLM')})/1000000",
     f"={r('Consultas al mes')}*({r('Tokens de entrada por consulta')}*{r('Precio de entrada del LLM')}+"
     f"{r('Tokens de salida por consulta')}*{r('Precio de salida del LLM')})/1000000",
     "Consultas × tokens × precio. La recomendación no depende del LLM: sin él el costo es 0 y el sistema sigue funcionando."),
    ("Pipeline (re-ingesta y matriz)",
     f"={r('Corridas del pipeline al mes')}*{r('Costo por corrida del pipeline')}",
     f"={r('Corridas del pipeline al mes')}*{r('Costo por corrida del pipeline')}",
     "Corridas × costo por corrida"),
    ("Almacenamiento (Delta + volumen)", "=0", "=0", "< 5 MB entre PDFs y tablas: costo despreciable"),
]
fila = 4
for concepto, gest, lean, nota in OPERACION:
    op.cell(row=fila, column=1, value=concepto).font = NEGRO
    for col, f in ((2, gest), (3, lean)):
        c = op.cell(row=fila, column=col, value=f)
        c.font, c.number_format = VERDE if "Supuestos!" in f else NEGRO, USD2
    op.cell(row=fila, column=4, value=nota).font = NEGRO
    op.cell(row=fila, column=4).alignment = Alignment(wrap_text=True)
    fila += 1
op.cell(row=fila, column=1, value="Total mensual").font = NEGRITA
for col in ("B", "C"):
    c = op[f"{col}{fila}"]
    c.value = f"=SUM({col}4:{col}{fila - 1})"
    c.font, c.number_format = NEGRITA, USD2
FILA_TOTAL_OP = fila
op.cell(row=fila + 1, column=1, value="Costo por consulta (sólo operación)").font = NEGRO
for col in ("B", "C"):
    c = op[f"{col}{fila + 1}"]
    c.value = f"=IFERROR({col}{fila}/{r('Consultas al mes')},0)"
    c.font, c.number_format = NEGRO, USD4

# ------------------------------------------------------------------ TCO anual
tco = hoja("TCO_anual", "Costo total de propiedad (TCO) anual", {"A": 52, "B": 22, "C": 22, "D": 60})
encabezados(tco, 3, ["Concepto", "Gestionado (Databricks)", "Lean (índice en memoria)", "Nota"])
FILAS_TCO = [
    ("Desarrollo · Fase 1 (hackathon)", f"={TOTALES_FASE[0]}", f"={TOTALES_FASE[0]}", "Costo único"),
    ("Desarrollo · Fase 2 (productivización)", f"={TOTALES_FASE[1]}", f"={TOTALES_FASE[1]}", "Costo único, opcional"),
    ("Operación (12 meses)", f"=Operacion_mensual!B{FILA_TOTAL_OP}*12", f"=Operacion_mensual!C{FILA_TOTAL_OP}*12", "Total mensual × 12"),
    ("Mantenimiento (12 meses)",
     f"={r('Horas de mantenimiento al mes')}*{r('Costo por hora: ingeniero (productivización y mantenimiento)')}*12",
     f"={r('Horas de mantenimiento al mes')}*{r('Costo por hora: ingeniero (productivización y mantenimiento)')}*12",
     "Horas al mes × tarifa × 12"),
]
for i, (concepto, g, l, nota) in enumerate(FILAS_TCO, start=4):
    tco.cell(row=i, column=1, value=concepto).font = NEGRO
    for col, f in ((2, g), (3, l)):
        c = tco.cell(row=i, column=col, value=f)
        c.font, c.number_format = VERDE, USD
    tco.cell(row=i, column=4, value=nota).font = NEGRO
tco["A9"] = "TCO año 1 (desarrollo + operación + mantenimiento)"
tco["A10"] = "TCO año 2 en adelante (operación + mantenimiento)"
tco["A11"] = "Costo de mantenimiento en un año"
tco["A12"] = "Costo total por consulta, año 2+"
for col in ("B", "C"):
    tco[f"{col}9"] = f"=SUM({col}4:{col}7)"
    tco[f"{col}10"] = f"={col}6+{col}7"
    tco[f"{col}11"] = f"={col}7"
    tco[f"{col}12"] = f"=IFERROR({col}10/({r('Consultas al mes')}*12),0)"
    for fila_t in (9, 10, 11):
        tco[f"{col}{fila_t}"].number_format = USD
        tco[f"{col}{fila_t}"].font = NEGRITA
    tco[f"{col}12"].number_format = USD2
    tco[f"{col}12"].font = NEGRO
for fila_t in (9, 10, 11):
    tco[f"A{fila_t}"].font = NEGRITA
tco["A12"].font = NEGRO

# ------------------------------------------------------------------ ROI
roi = hoja("ROI", "Retorno: ventas recuperadas y horas de experto ahorradas",
           {"A": 52, "B": 18, "C": 16, "D": 16, "E": 16, "F": 16, "G": 16})
LINEAS_ROI = [
    ("Ventas incrementales al año",
     f"={r('Solicitudes de piezas no disponibles al mes')}*12*{r('Ticket promedio por solicitud')}*"
     f"({r('Conversión con asistente')}-{r('Conversión actual (sin asistente)')})", USD),
    ("Utilidad bruta incremental al año", f"=B4*{r('Margen bruto')}", USD),
    ("Ahorro en horas de experto al año",
     f"={r('Solicitudes de piezas no disponibles al mes')}*12*({r('Minutos de experto por solicitud (hoy)')}-"
     f"{r('Minutos de experto por solicitud (con asistente)')})/60*{r('Costo por hora del experto técnico')}", USD),
    ("Beneficio total al año", "=B5+B6", USD),
    ("TCO año 1 (escenario gestionado)", "=TCO_anual!B9", USD),
    ("Beneficio neto año 1", "=B7-B8", USD),
    ("ROI año 1", "=IFERROR(B9/B8,0)", '0.0x;(0.0x);"-"'),
    ("Meses para recuperar la inversión", "=IFERROR(B8/(B7/12),0)", '0.0;(0.0);"-"'),
    ("Ventas incrementales como % del objetivo de inventario",
     f"=IFERROR(B4/{r('Inventario objetivo a mover al año')},0)", PCT),
]
encabezados(roi, 3, ["Indicador", "Valor"])
for i, (concepto, formula, fmt) in enumerate(LINEAS_ROI, start=4):
    roi.cell(row=i, column=1, value=concepto).font = NEGRITA if concepto.startswith(("Beneficio", "ROI")) else NEGRO
    c = roi.cell(row=i, column=2, value=formula)
    c.font = VERDE if "Supuestos!" in formula or "TCO_anual!" in formula else NEGRO
    c.number_format = fmt
nota_roi = roi.cell(row=4, column=2)
nota_roi.comment = Comment("Solicitudes × 12 × ticket × (conversión con asistente − conversión actual). "
                           "Todos los insumos son supuestos editables en la hoja Supuestos.", "Equipo")

roi["A15"] = "Sensibilidad: beneficio neto año 1 según mejora de conversión (filas) y ticket promedio (columnas)"
roi["A15"].font = NEGRITA
roi["A16"] = "Mejora de conversión \\ Ticket (USD)"
roi["A16"].font, roi["A16"].fill = ENCABEZADO, FONDO_ENC
tickets = [500, 1000, 1500, 2500, 4000]
mejoras = [0.05, 0.10, 0.15, 0.20, 0.25]
for j, t in enumerate(tickets):
    c = roi.cell(row=16, column=2 + j, value=t)
    c.font, c.number_format = Font(name="Arial", size=10, bold=True, color="0000FF"), USD
for i, m in enumerate(mejoras):
    fila_s = 17 + i
    c = roi.cell(row=fila_s, column=1, value=m)
    c.font, c.number_format = AZUL, PCT
    for j in range(len(tickets)):
        col = roi.cell(row=16, column=2 + j).column_letter
        f = (f"={r('Solicitudes de piezas no disponibles al mes')}*12*{col}$16*$A{fila_s}*{r('Margen bruto')}"
             f"+$B$6-$B$8")
        celda = roi.cell(row=fila_s, column=2 + j, value=f)
        celda.font, celda.number_format = NEGRO, USD

# ------------------------------------------------------------------ Fuentes
fu = hoja("Fuentes", "Fuentes y notas", {"A": 40, "B": 100})
FUENTES = [
    ("Vector Search DBU/h", "Databricks docs, Serverless DBU consumption by SKU: https://docs.databricks.com/aws/resources/pricing"),
    ("Tarifa USD/DBU", "Guía independiente (no oficial): https://databrickspricing.pages.dev/ai-pricing — verificar con databricks.com/pricing"),
    ("AI Functions (ai_parse_document)", "https://www.databricks.com/product/pricing/ai-functions"),
    ("Límites Free Edition", "https://docs.databricks.com/aws/en/getting-started/free-edition-limitations (1 endpoint de Vector Search; apps se detienen a las 24 h)"),
    ("Precio LLM", "Claude Opus 5.5: $4 / $20 por millón de tokens de entrada / salida (lista de precios de Anthropic, oct-2026)"),
    ("Objetivo de negocio", "Enunciado del reto: mover inventario por $4M USD al año"),
    ("Supuestos del equipo", "Todo lo marcado 'Supuesto' o 'Verificar' en la hoja Supuestos debe calibrarse con datos reales del distribuidor"),
]
encabezados(fu, 3, ["Dato", "Fuente"])
for i, (dato, fuente) in enumerate(FUENTES, start=4):
    fu.cell(row=i, column=1, value=dato).font = NEGRO
    fu.cell(row=i, column=2, value=fuente).font = NEGRO

for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A4"
from openpyxl.workbook.properties import CalcProperties  # noqa: E402

wb.calculation = CalcProperties(fullCalcOnLoad=True)   # Excel recalcula todo al abrir
SALIDA.parent.mkdir(exist_ok=True)
wb.save(SALIDA)
print(SALIDA)
