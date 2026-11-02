# Asistente de sustitución de hardware descontinuado

**Datathon MICAI 2026 · Reto 1 (Emerson)**

Cuando un cliente pide una pieza que ya no se vende, el asistente le recomienda un sustituto del catálogo activo. La respuesta trae:
- **grado de compatibilidad** (A/B/C, al estilo *form-fit-function* de la industria);
- **precio y stock**;
- **qué gana y qué pierde** frente a la pieza original;
- **la cita del PDF** de donde sale cada dato.

Si no existe un sustituto real, lo dice. No inventa uno.

```
obsoleto ──► sustituto verificado ──► plan de pedido y cotización ──► venta
```

## Resultados

| | Asistente | RAG típico (baseline) |
|---|---|---|
| Acierto del primer sustituto (34 casos) | **100%** | 38.2% |
| Nunca recomienda algo que no cumple la función | **100%** | 82.4% |
| Sólo recomienda productos ACTIVE | **100%** | 100% |
| Respuestas aprobadas por el verificador (37 casos) | **100%** | — |
| Latencia (sin LLM) | < 1 ms | — |

Las 37 consultas de [eval/consultas.json](eval/consultas.json) cubren:
- sustitución por part number y por descripción;
- typos ("E801", "MPU6500") y preguntas en inglés;
- restricciones de presupuesto y de capacidad (DAC, iWARP);
- cantidad mayor que el stock;
- piezas sin sustituto y prompt injection.

El set lo armamos nosotros a partir de los datasheets. Sirve como prueba de regresión, no como benchmark independiente.

**Lo que encontró el pipeline en los datos:**
- **11 de 32** part numbers no están activos. **8** tienen sustituto y **3** no tienen ninguno en el catálogo:
  - MPU-6050: es un IMU y el único sensor activo es ambiental;
  - IR3555: es un VRM de 60 A y la única pieza activa de potencia es un controlador USB-PD de 5 A;
  - Cortex-A78: es un núcleo IP, no un procesador.
- **9 contradicciones** dentro de los propios datasheets, entre el texto y el resumen de specs: BCM57508, Agilex 7, IR3555 y SN860. Se usa el valor conservador y se avisa al cliente.
- **8 relaciones de reemplazo** que el fabricante declara en los datasheets (por ejemplo, "consider NVIDIA ConnectX-7…").
- **512 unidades NRND** (12 A100 y 500 Artix-7) siguen en stock sin precio publicado. Es una oportunidad de venta para clientes con equipos instalados.

## Cómo correrlo

### Local (Windows, macOS o Linux, Python 3.11+)

```bash
python -m venv .venv
```
```bash
.venv/Scripts/python -m pip install -r requirements.txt      # en macOS/Linux: .venv/bin/python
```
```bash
.venv/Scripts/python pipeline.py          # PDFs -> tablas en salida/ (menos de 1 s)
```
```bash
.venv/Scripts/python eval/evaluar.py      # métricas vs. RAG; termina con código 1 si la calidad cae
```
```bash
.venv/Scripts/python -m streamlit run app.py
```

La app se abre en http://localhost:8501. No necesita llaves de ningún servicio.

### LLM opcional

La recomendación **siempre** la calcula el motor determinista. Si hay un LLM configurado, sólo:
- interpreta preguntas libres;
- redacta un resumen de 2 a 4 frases, que pasa por el verificador. Si el resumen menciona un part number o un monto que no está en los hechos, se descarta.

| Variable | Valores |
|---|---|
| `LLM_PROVIDER` | `anthropic` (Claude Opus 5.5 vía SDK oficial), `databricks` (Foundation Model APIs) o `none` |
| `ANTHROPIC_API_KEY` | credencial para `anthropic`; también funciona un perfil de `ant auth login` |
| `LLM_MODEL` | nombre del endpoint de serving, sólo para `databricks` |

Si no hay credenciales, el sistema avisa una vez y sigue en modo determinista.

### Databricks (Unity Catalog + Vector Search + App)

Requisitos: [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/) autenticada con `databricks auth login --host <url-del-workspace>`.

```bash
databricks bundle deploy
```
```bash
databricks bundle run pipeline_sustitutos
```
```bash
databricks bundle run asistente
```

El job ([databricks.yml](databricks.yml)) crea todo en `workspace.emerson_sustitutos`. Esos nombres se pueden cambiar con `--var catalogo=... --var esquema=...`.

| Notebook | Qué hace | Tablas |
|---|---|---|
| [00_preparar](databricks/notebooks/00_preparar.py) | esquema, volumen y copia de los 33 PDFs | volumen `pdfs` |
| [01_ingesta_parse](databricks/notebooks/01_ingesta_parse.py) | `ai_parse_document` (texto y tablas HTML) + pypdf como respaldo | `bronze_ai_parse`, `bronze_documentos` |
| [02_estructurar](databricks/notebooks/02_estructurar.py) | catálogo, specs, calidad, relaciones, chunks y matriz | `silver_*`, `gold_chunks`, `gold_matriz_sustitucion`, `silver_linaje_parsing` |
| [03_vector_search](databricks/notebooks/03_vector_search.py) | endpoint + índice Delta Sync con `databricks-gte-large-en`, prueba híbrida | `gold_chunks_index` |
| [04_evaluacion](databricks/notebooks/04_evaluacion.py) | evaluación registrada en MLflow | `gold_evaluacion` |

**Notas para Free Edition:**
- Permite un solo endpoint de Vector Search.
- Las Apps se detienen 24 h después de iniciarse; antes de la demo hay que correr `databricks bundle run asistente`.
- Si `ai_parse_document` no está disponible en la región, el pipeline usa pypdf y lo deja registrado en `silver_linaje_parsing`.

> El código de Databricks se escribió contra la documentación vigente pero **no se ha ejecutado en un workspace real**. Lo que sí está probado de punta a punta es el camino local (pipeline, evaluación y app).

## Cómo funciona

```
PDFs ─► 1 Parsing ─► 2 Estructura y calidad ─► 3 Índice ─► 4 Compatibilidad ─► 5 Agente ─► 6 Verificador ─► App
```

| Etapa | Técnica | Archivo |
|---|---|---|
| 1. Parsing | Catálogo: la tabla se reconstruye por coordenadas, porque en texto plano sale revuelta por columnas. Datasheets: secciones detectadas por forma (sin depender del formato) | [catalogo.py](src/motor/catalogo.py), [datasheets.py](src/motor/datasheets.py) |
| 2. Estructura | Specs normalizadas por categoría (GbE, GB/s, S/s, KB…), extraídas por separado del texto y del resumen. **Si no coinciden: conflicto + valor conservador.** Las secciones de "migración" se excluyen porque hablan de otro producto | [specs.py](src/motor/specs.py), [taxonomia.py](src/motor/taxonomia.py) |
| 2b. Enriquecimiento | Unión catálogo ↔ datasheet con método registrado; relaciones de reemplazo; precio, stock y fechas del datasheet contra el catálogo; precio por desempeño; valor de inventario | [enriquecer.py](src/motor/enriquecer.py) |
| 3. Chunks e índice | Un chunk por sección, con encabezado de contexto (producto, PN, categoría, estatus, sección), más una ficha en español por producto. BM25 local y Vector Search híbrido en Databricks | [indice.py](src/motor/indice.py) |
| 4. Compatibilidad | Reglas por categoría: duras (factor de forma, ecosistema, toolchain, función) y blandas (desempeño, consumo). Grado A/B/C/X más un score que premia la recomendación del fabricante, la cercanía y el precio | [compatibilidad.py](src/motor/compatibilidad.py) |
| 5. Agente | Resuelve part numbers con tolerancia a typos; extrae requisitos, cantidad y presupuesto; usa contexto de conversación en seguimientos; arma el plan de pedido sin mezclar plataformas incompatibles | [consulta.py](src/motor/consulta.py) |
| 6. Verificador | Revisa que cada recomendación esté ACTIVE, que precio y stock coincidan con el catálogo, que no sea X, que cumpla los requisitos y que el plan no exceda el stock | [consulta.py](src/motor/consulta.py) |

**Grados:**
- **A**: iguala o supera todo lo verificable.
- **B**: ajustes menores (driver, consumo, núcleo de la misma familia).
- **C**: cambios importantes (otro zócalo o plataforma, otro ecosistema, otro fabricante de FPGA, pérdida crítica).
- **X**: no es sustituto; nunca se recomienda.

**La app** ([app.py](app.py), componentes visuales en [ui.py](ui.py)) tiene cinco pestañas:
- **Asistente:** cada respuesta es una tarjeta con grado, precio, stock y sólo las specs que cambian; fuentes, descartados y verificación quedan en "Detalles"; cotización descargable;
- **Matriz:** cada pieza no activa con sus candidatos, grado y precio;
- **Panorama:** inventario que puede moverse, demanda sin cubrir y calidad de datos;
- **Evaluación:** sistema contra RAG ingenuo;
- **Catálogo:** specs de cada producto con la evidencia del PDF.

## Prueba de escalabilidad: agregar productos sin tocar código

```bash
.venv/Scripts/python demo_escalabilidad/correr_demo.py
```

El script:
1. Copia los 33 PDFs originales a `demo_escalabilidad/pdfs/`. Los originales no se tocan.
2. Agrega **2 datasheets inventados**, marcados como DEMO, en el mismo formato:
   - `AN-100Q2`: tarjeta de red de 100GbE.
   - `AS-6AX`: IMU de 6 ejes.
3. Agrega sus precios y stock en `actualizacion_catalogo.csv`, que simula el feed del ERP. Altas y cambios entran sin regenerar el PDF del catálogo.

| | Antes | Después |
|---|---|---|
| Documentos / productos | 33 / 32 | 35 / 34 |
| Piezas no activas con sustituto | 8/11 | 9/11 |
| Mejor sustituto de la E810 | ConnectX-7 · grado B · $1,250 | **AN-100Q2 · grado A · $990** |
| Mejor sustituto del MPU-6050 | sin sustituto | **AS-6AX · grado A · $6.50** (el DMP queda "a validar") |
| Código modificado | — | ninguno |

En la app, la barra lateral tiene un selector **"Fuente de datos → Con productos nuevos (demo)"** para mostrar el cambio en vivo.

**Lo que esta prueba no cubre:**
- **PDFs con otro formato.** Habría que leerlos con IA, con `ai_extract` y un esquema por categoría.
- **Categorías nuevas.** Cada una necesita su bloque de reglas en `taxonomia.py`.
- **Catálogos de miles de productos.** Habría que preseleccionar candidatos con Vector Search antes de aplicar las reglas.

## Guion de demo (5 min)

1. **Consulta del enunciado (E810):**
   - ConnectX-7, grado B, recomendado por Intel en su aviso;
   - cumple RDMA, IPsec y 100 GbE;
   - pierde NVGRE;
   - BCM57508 queda como alternativa más barata, pero no tiene iWARP.
2. **"Necesito 60 GPUs para reemplazar las A100":**
   - H100, pero grado C: otro zócalo (SXM4 → SXM5) y +75% de consumo;
   - plan de 45 unidades y 15 pendientes, sin mezclar con MI300X porque es otra plataforma;
   - aviso de que quedan 12 A100 NRND.
3. **"Se nos acabó el MPU-6050":** no hay sustituto. El BME680 se descarta porque mide gas y humedad, no aceleración ni giro.
4. **Pregunta libre del jurado.**
5. **Pestañas Evaluación y Panorama.**
6. **Escalabilidad:** se cambia "Fuente de datos" a "Con productos nuevos (demo)" y se repite la pregunta del MPU-6050. Ahora sí hay sustituto, y no se cambió una sola línea de código.

## Costos

[costos/TCO_asistente_sustitutos.xlsx](costos/TCO_asistente_sustitutos.xlsx) contiene desarrollo, operación mensual, mantenimiento anual, TCO por escenario y ROI con sensibilidad. Todo está en fórmulas y los supuestos son editables. Se regenera con `python costos/generar_tco.py`.

| | Gestionado (Databricks) | Lean (índice en memoria) |
|---|---|---|
| Operación mensual | $593 | $389 |
| Mantenimiento anual | $3,840 | $3,840 |
| TCO año 1 (incluye productivización) | $19,066 | $16,613 |
| TCO año 2+ | $10,961 | $8,508 |

Con los supuestos base (200 solicitudes de piezas no disponibles al mes, +15 pts de conversión, 15% de margen), el beneficio es de **~$116k al año** y la inversión se recupera en **~2 meses**. Las tarifas marcadas como "Verificar" deben confirmarse con el contrato de Databricks.

## Estructura

```
datos/pdfs/            33 PDFs entregados (insumo)
src/motor/             motor: pdfs, catalogo, datasheets, taxonomia, specs, enriquecer,
                       compatibilidad, indice, consulta, llm, cotizacion
pipeline.py            PDFs -> salida/*.csv + resumen.json
app.py, ui.py          app Streamlit y sus componentes visuales
app.yaml, .streamlit/  arranque en Databricks Apps y tema visual
eval/                  consultas de prueba + evaluador con baseline RAG
demo_escalabilidad/    prueba de escalabilidad (2 productos nuevos + feed del ERP)
databricks/notebooks/  pipeline en Databricks
databricks.yml         bundle (job + app)
costos/                Excel de TCO y su generador
```

## Limitaciones y siguientes pasos

- La taxonomía de atributos cubre las 10 categorías del catálogo. Una categoría nueva necesita su bloque de reglas en `taxonomia.py` y su extractor en `specs.py`.
- Las respuestas sin LLM están en español. Con LLM, el resumen sale en el idioma de la pregunta.
- Siguientes pasos:
  - registrar qué sustituto acepta cada cliente, para ajustar el ranking con datos reales;
  - conectar precio y stock en vivo desde el ERP;
  - exponer las herramientas como MCP para otros asistentes de la empresa.
