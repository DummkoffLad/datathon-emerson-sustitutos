# Asistente de sustitución de hardware descontinuado

**Datathon MICAI 2026 · Reto 1 (Emerson)**

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.66-FF4B4B?logo=streamlit&logoColor=white)
![Databricks](https://img.shields.io/badge/Databricks-Unity%20Catalog%20%C2%B7%20Vector%20Search%20%C2%B7%20Apps-FF3621?logo=databricks&logoColor=white)
![Evaluación](https://img.shields.io/badge/acierto-100%25%20en%2042%20casos-2ea44f)

![Búsqueda de la Intel E810 descontinuada: la app propone la ConnectX-7 y la BCM57508 con grado, precio, stock y lo que cambia](assets/captura.jpg)

Un cliente busca "A100", ve que ya no se fabrica y normalmente ahí se pierde la venta. Aquí, en lugar de "no disponible", ve el reemplazo:
- **grado de compatibilidad** (A/B/C, al estilo *form-fit-function* de la industria);
- **precio y stock**;
- **qué cambia** frente a la pieza original;
- **la cita del PDF** de donde sale cada dato.

Si no existe un reemplazo real, lo dice y un asesor lo busca. No inventa uno.

```
el cliente busca ──► reemplazo verificado ──► cotización + guía de validación ──► venta
Emerson se adelanta ──► alerta por cliente con pieza obsoleta instalada ──► correo listo
```

## Qué lo hace distinto

| Lo típico (RAG + chat) | Este asistente |
|---|---|
| Un chat donde el cliente tiene que explicar su problema | **Buscador**: escribe el número de parte y ve la ficha con el reemplazo, como en una tienda de componentes |
| El LLM "opina" qué sustituto sirve | **Reglas form-fit-function** dan el grado A/B/C/X; el LLM no decide nada y un verificador revisa precio, stock y estatus |
| Siempre recomienda algo | **Dice "no hay reemplazo"** cuando no lo hay (MPU-6050, IR3555) y lo manda a un asesor |
| Una pieza por pregunta | **Toda la lista del cliente** de una vez: semáforo, reemplazos, costo total, Excel |
| Una respuesta en pantalla | **Paquete de migración**: cotización + guía de lo que su ingeniero debe validar |
| Espera a que el cliente pregunte | **Alertas proactivas**: qué clientes tienen piezas obsoletas instaladas, qué ofrecerles y un correo listo |

## Resultados

| | Asistente | RAG típico (baseline) |
|---|---|---|
| Acierto del primer sustituto (37 casos) | **100%** | 40.5% |
| Nunca recomienda algo que no cumple la función | **100%** | 81.1% |
| Sólo recomienda productos ACTIVE | **100%** | 100% |
| Respuestas aprobadas por el verificador (42 casos) | **100%** | — |
| Latencia (sin LLM) | < 1 ms | — |

Las 42 consultas de [eval/consultas.json](eval/consultas.json) cubren:
- sustitución por part number y por descripción;
- typos ("E801", "MPU6500") y preguntas en inglés;
- restricciones de presupuesto y de capacidad (DAC, iWARP);
- cantidad mayor que el stock, cantidad escrita antes del part number («prométeme 500 H100») y presupuesto en pesos;
- piezas sin sustituto y prompt injection.

El set lo armamos nosotros a partir de los datasheets. Sirve como prueba de regresión, no como benchmark independiente.

### Comparación de métodos (64 casos, misma calificación para todos)

Evaluamos cinco formas de resolver el reto con las mismas preguntas:
- las 39 que tenía este repo en ese momento;
- las 15 del agente de [David](https://github.com/David-Espinoza2007/datathon-micai-2026-emerson), convertidas a este formato en [eval/casos_david.json](eval/casos_david.json);
- **10 de hold-out**, escritas antes de ver la salida de cualquier método: [eval/holdout.json](eval/holdout.json).

Todo con Llama 3.3 70B en Databricks Free Edition, el 3 de noviembre de 2026.

| Método | Este repo (39) | David (15) | Hold-out (10) | **Total** | Sin prohibidos | Latencia | Tokens/consulta |
|---|---|---|---|---|---|---|---|
| RAG ingenuo (baseline) | 43.6% | 66.7% | 60% | **51.6%** | 81.2% | < 1 ms | — |
| Agente LLM con herramientas UC (David) | 76.9% | 100% | 50% | **78.1%** | 89.1% | 9.1 s | 6,371 |
| Motor FFF sin LLM | 100% | 93.3% | 90% | **96.9%** | 100% | < 1 ms | — |
| Motor FFF + LLM (entender y resumir) | 100% | 93.3% | 90% | **96.9%** | 100% | 4.9 s | — |
| **Integral: agente + motor + verificador** | 100% | 93.3% | **100%** | **98.4%** | 100% | 4.2 s | 4,246 |

Cómo se leen los resultados:
- **La solución es la integral.** El LLM conversa y decide qué herramienta usar, pero las herramientas son el motor, así que la recomendación siempre la calculan las reglas. Un verificador revisa la respuesta final y, si no pasa, responde el motor (pasó en el 4.7 % de los casos). Contra el motor solo, suma las preguntas con varias piezas y los listados («¿qué descontinuados tienen sustituto?»).
- **La única falla de la integral es a propósito.** El caso de David esperaba el iCE40 como sustituto de la Artix-7 con presupuesto menor a $100. El sistema responde que no hay sustituto: el iCE40 tiene el 2 % de la lógica y el Agilex cuesta $1,450. Ofrecerlo sería venderle al cliente algo que no le sirve.
- **El agente LLM puro saca 100 % en su propio set y 50 % en el hold-out.** Recomienda la BCM57508 para iWARP (no lo soporta), el RP2040 cuando piden DAC, el iCE40 para la Artix-7 y un SSD M.2 de consumo para una bahía U.2 empresarial. Es la razón para que el LLM no decida.
- **Prender el LLM en el motor no sube el acierto**: agrega un resumen redactado y 5 s por consulta. Al principio lo bajaba, porque Llama copiaba las specs del original como requisitos y descartaba todo, incluso en la consulta del enunciado. Se corrigió en [consulta.py](src/motor/consulta.py): mandan las reglas y del LLM solo entran valores que existen en el catálogo.
- **Para ser honestos con el hold-out:** antes de dos arreglos (el plural «tarjetas de red de 100GbE» y que «cluster» exija multi-GPU), el motor sacaba 80 % ahí. Ese es el número de generalización. Los dos arreglos quedaron como casos de regresión.

### Búsquedas por descripción (32 casos)

[eval/descripciones.json](eval/descripciones.json) tiene 32 búsquedas sin número de parte: "microcontrolador con bluetooth", "sensor para medir vibraciones en un motor", "la GPU más barata", "SSD de más de 5 TB". La respuesta esperada salió de las specs del catálogo antes de correr el motor. En 7 casos lo correcto es no recomendar nada.

| | Motor antes | Motor ahora | RAG ingenuo |
|---|---|---|---|
| Acierto, sin recomendar nada prohibido | 22/32 (69 %) | **32/32** | 13/32 (41 %) |

El RAG atina el primer producto en 21 casos, pero en 8 de ellos también recomienda uno que no cumple.

Qué fallaba y qué se arregló en [consulta.py](src/motor/consulta.py) y [taxonomia.py](src/motor/taxonomia.py):
- **Requisitos que no se leían:** ADC de 16 bits en un microcontrolador, "200 Gb" sin la "E", transceptores de 25 Gbps, lanes PCIe, hilos, x86, HBM, capacidad de memoria, potencia en W, función USB-C o regulador, GPU para gaming. "Vibraciones" ahora pide un acelerómetro, así que ya no se recomienda el BME680 (que mide gas y humedad).
- **Un error real:** "1 MS/s" en mayúsculas se leía como 1 kS/s, y el AD7606 (200 kS/s) pasaba como si cumpliera.
- **Categorías:** "chip ADC" (adquisición de datos), "fuente USB-C" (potencia), "un micro con wifi y bluetooth para un sensor IoT" (microcontrolador, no sensor). Cuando dos categorías empatan, gana la que se nombra primero. "micro SD" y "tarjeta wifi" no caen en microcontrolador.
- **"El más barato":** entre los que cumplen, primero el de menor precio.

Los arreglos se hicieron después de ver las fallas, así que el número de generalización es el 69 % de antes; los 32 quedan como casos de regresión.

### Reglas que no generalizan, y el LLM de respaldo

Con búsquedas que el motor nunca vio, las reglas solas sacan 14/30. Escribir una regla por cada forma de pedir no escala. Por eso el LLM entra de respaldo, **sólo cuando en la pregunta queda algo que las reglas no usaron**:
- **Qué ve el LLM:** por categoría, cada atributo con los valores que existen en el catálogo, la unidad de los números o "sí". Se arma solo desde el catálogo, así que una categoría nueva lo tiene sin código.
- **Qué se le acepta:**
  - un número sólo si el cliente lo dijo, en cualquier escala (3 TB/s = 3000 GB/s); así se rechazó "TDP ≤ 0" para "la GPU más barata";
  - un sí/no sólo si es "sí"; así se rechazó "Wi-Fi incluye ble", que descartaba al ESP32;
  - un valor de lista sólo si existe en el catálogo ("Lattice" → "Lattice Semiconductor");
  - una categoría que las reglas no vieron sólo si la sostiene con algo del catálogo; "batería de litio" no se vuelve "Potencia".
- **Lo que no pasa por el LLM:** un número de parte sigue siendo determinista, y lo que entienden las reglas gana.

Resultados (acierto sin recomendar nada prohibido; Llama 3.3 70B en Databricks con temperatura 0; dos corridas; sin el resumen redactado):

| Conjunto | Reglas | Reglas + LLM de respaldo | Veces que entra el LLM |
|---|---|---|---|
| Los 67 de la comparación | 65/67 | 65/67 | 9 |
| Descripciones (32) | 32/32 | 32/32 | 10 |
| [Hold-out 2](eval/holdout_descripciones.json) (30) | 14/30 | 27 y 28 de 30 | 25 |
| [Hold-out 3](eval/holdout_descripciones_2.json) (20), **sin tocar** | 13/20 | **18/20** | 15 |

- **El número honesto es el hold-out 3:** se escribió al final y sacó 18/20 en su primera corrida. Después sólo cambió la temperatura y siguió en 18/20. En el hold-out 2 el respaldo sacó 21/30 en la primera corrida; lo demás llegó después de darle al LLM los valores del catálogo, un cambio general pero hecho viendo esas fallas.
- **El LLM no siempre responde igual:** con temperatura 0, 4 de 5 preguntas repetidas 10 veces dieron lo mismo las 10; "memoria de alto ancho de banda" aplicó su filtro sólo en 3 de 10, aunque el primer resultado fue correcto siempre. Por eso el hold-out 2 varía entre corridas.
- **Tiempo:** menos de 1 ms con reglas; unos 2 s cuando entra el LLM (la primera llamada tarda más porque crea el cliente), que es en 2 de cada 5 búsquedas de estos sets. Las respuestas se guardan, así que una pregunta repetida no vuelve a llamar.
- **Si el LLM falla:** una llamada espera 10 s como máximo (el peor caso medido fue de 12 s) y la búsqueda sigue con reglas. Después de una falla no se llama durante 60 s, así que las siguientes búsquedas no esperan. Sin este límite, el SDK de Databricks reintenta hasta 5 min ante un límite de tasa.
- **Lo que sigue fallando**, todo por reglas que ganan:
  - "conectar 100 sensores analógicos a la PC" cae en sensores, no en adquisición de datos;
  - "regulador de carga USB-C" pide dos funciones a la vez;
  - un SSD sin dato de doble puerto pasa como "sin dato" cuando debería descartarse.
- **Lo que no resuelve:** sacar las specs de los datasheets ([specs.py](src/motor/specs.py)) sigue siendo una función por categoría. Para una categoría nueva habría que leerlos con IA (`ai_extract` con la taxonomía como esquema).

Para reproducirla: `METODOS=rag,motor,motor_llm,integral,agente_david python eval/comparar_metodos.py`. Los métodos con LLM necesitan las credenciales de Databricks, y el del agente de David también su repo y sus tablas. Las tablas se reproducen con su `run_all`, que corrió de punta a punta en una cuenta nueva en 5 minutos. El resultado queda en [salida/comparacion_metodos.json](salida/comparacion_metodos.json).

### La app completa en cada combinación de switches

[eval/probar_modos.py](eval/probar_modos.py) corre la app real con `streamlit.testing.AppTest`. Activa los switches, escribe en la barra y revisa la respuesta. Cubre 5 combinaciones: todo apagado, solo agente, solo resumen, agente + resumen y Versión final. En cada una corre 23 búsquedas: pieza activa, stock insuficiente, descontinuada, con error de escritura, NRND, sin sustituto, requisitos, presupuesto, inyección, descripciones, dos piezas, una pieza más algo descrito de otra categoría, seguimiento, dudas técnicas, inventario, fuera de alcance y pregunta larga.

En cada respuesta revisa:
- que no haya errores en pantalla;
- que pase el verificador;
- que las recomendaciones estén activas, con el precio y el stock del catálogo;
- que no haya números de parte inventados;
- que dé lo esperado de cada caso.

Resultado: **115/115**. Todos los textos del agente y del LLM se revisaron además a mano contra los datasheets.

```bash
python eval/probar_modos.py
```

Sin credenciales de LLM también corre (los switches que necesitan LLM se quedan como están) y termina con código 1 si algo falla:

```bash
LLM_PROVIDER=none python eval/probar_modos.py salida.json todo_apagado
```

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
- interpreta lo que las reglas no entendieron de una pregunta libre, con filtros validados contra la pregunta y el catálogo (ver "Reglas que no generalizan");
- si se enciende «Resumen con LLM» en la barra lateral, redacta un resumen de 2 a 4 frases, que pasa por el verificador. Si el resumen menciona un part number o un monto que no está en los hechos, se descarta;
- en el chat, con Foundation Model APIs de Databricks, se vuelve **agente con herramientas** ([agente.py](src/motor/agente.py), interruptor «Asistente agéntico» en la barra lateral). Decide qué llamar: `consultar_motor` (una vez por pieza), `info_producto`, `listar_productos` o `buscar_specs`. Su respuesta pasa por un verificador: los PN deben estar activos y no descartados por el motor, los montos deben salir del catálogo y no puede haber PN inventados. Si no pasa, responde el motor. El bucle de tool calling viene del agente de David.

| Variable | Valores |
|---|---|
| `LLM_PROVIDER` | `anthropic` (Claude Opus 5.5 vía SDK oficial), `databricks` (Foundation Model APIs) o `none` |
| `ANTHROPIC_API_KEY` | credencial para `anthropic`; también funciona un perfil de `ant auth login` |
| `LLM_MODEL` | nombre del endpoint de serving, sólo para `databricks` |

Si no hay credenciales, el sistema avisa una vez y sigue en modo determinista.

### Databricks (Unity Catalog + ai_parse_document + Vector Search + App)

**Probado en un workspace de Databricks Free Edition.** Requisitos: [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/) con sesión iniciada (`databricks auth login`).

1. Esquema y volumen de Unity Catalog, y los PDFs al volumen (así entrarían desde el ERP o el área de producto):

```bash
databricks schemas create emerson_sustitutos workspace
```
```bash
databricks volumes create workspace emerson_sustitutos pdfs MANAGED
```
```bash
databricks fs cp -r --overwrite datos/pdfs dbfs:/Volumes/workspace/emerson_sustitutos/pdfs
```

2. Desplegar, correr el pipeline y arrancar la app:

```bash
databricks bundle deploy
```
```bash
databricks bundle run pipeline_sustitutos
```
```bash
databricks bundle run asistente
```

El bundle ([databricks.yml](databricks.yml)) crea un job de 5 tareas y la app. Los nombres se cambian con `--var catalogo=... --var esquema=...`.

| Notebook | Qué hace | Tablas |
|---|---|---|
| [00_preparar](databricks/notebooks/00_preparar.py) | esquema y volumen; verifica los 33 PDFs | volumen `pdfs` |
| [01_ingesta_parse](databricks/notebooks/01_ingesta_parse.py) | `ai_parse_document` (texto y tablas HTML) + pypdf como respaldo | `bronze_ai_parse`, `bronze_documentos` |
| [02_estructurar](databricks/notebooks/02_estructurar.py) | catálogo, specs, calidad, relaciones, chunks y matriz con el mismo motor | `silver_*`, `gold_chunks`, `gold_matriz_sustitucion`, `silver_linaje_parsing` |
| [03_vector_search](databricks/notebooks/03_vector_search.py) | endpoint + índice Delta Sync con `databricks-gte-large-en`, prueba híbrida | `gold_chunks_index` |
| [04_evaluacion](databricks/notebooks/04_evaluacion.py) | evaluación registrada en MLflow | `gold_evaluacion` |

**Resultado en el workspace:**
- `ai_parse_document` parseó los 33 documentos; el catálogo salió de sus tablas HTML.
- Con ese texto (distinto al de pypdf), la evaluación da **100% de acierto y 100% del verificador** en las 37 consultas, y la matriz tiene los mismos sustitutos que en local.
- El índice de Vector Search tiene los 130 fragmentos. En modo híbrido, la consulta del enunciado (E810 con RDMA e IPsec, sólo activos) devuelve primero la ConnectX-7 y después la BCM57508.
- La app de Databricks Apps **lee los PDFs directamente del volumen** (`PDFS_VOLUME` en [app.yaml](app.yaml)), con permiso de sólo lectura declarado en el bundle. Si alguien sube un datasheet nuevo al volumen, basta con "Recargar desde Unity Catalog" en la barra lateral.
- El LLM usa Foundation Model APIs (`databricks-meta-llama-3-3-70b-instruct`) con permiso `CAN_QUERY`. El respaldo entra solo cuando hace falta; el resumen viene apagado y se enciende en la barra lateral.

**Notas para Free Edition:**
- El cómputo serverless no siempre puede leer por FUSE los archivos grandes del bundle. Por eso los PDFs van en el volumen y los notebooks bajan el código del motor con la API del workspace.
- Permite un solo endpoint de Vector Search.
- Las Apps se detienen 24 h después de iniciarse; antes de la demo hay que correr `databricks bundle run asistente`.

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
| 5. Agente | Resuelve part numbers con tolerancia a typos; extrae requisitos, cantidad y presupuesto; usa contexto de conversación en seguimientos; arma el plan de pedido sin mezclar plataformas incompatibles. En el chat, un LLM con herramientas reparte la pregunta entre el motor, los listados y la búsqueda en datasheets | [consulta.py](src/motor/consulta.py), [agente.py](src/motor/agente.py) |
| 6. Verificador | Revisa que cada recomendación esté ACTIVE, que precio y stock coincidan con el catálogo, que no sea X, que cumpla los requisitos y que el plan no exceda el stock | [consulta.py](src/motor/consulta.py) |

**Grados:**
- **A**: iguala o supera todo lo verificable.
- **B**: ajustes menores (driver, consumo, núcleo de la misma familia).
- **C**: cambios importantes (otro zócalo o plataforma, otro ecosistema, otro fabricante de FPGA, pérdida crítica).
- **X**: no es sustituto; nunca se recomienda.

**La app** ([app.py](app.py)) tiene dos vistas en la barra de arriba.

Para el cliente ([vistas_cliente.py](vistas_cliente.py)):
- **Buscar pieza:** ficha del producto buscado; si ya no se fabrica, los sustitutos con lo que cambia cada uno, botón de cotización y plan de pedido. Si no hay reemplazo, "un asesor te consigue uno". Recuerda la pieza anterior ("¿y si necesito 150?") y, si adjuntas un Excel o CSV o pegas varias líneas, revisa la lista completa: semáforo, reemplazo, costo y plan de pedido por pieza ([lista.py](src/motor/lista.py)).
- **Mi cotización:** partidas, cantidades y total; descarga el **paquete de migración** (cotización + guía de validación por reemplazo, [paquete.py](src/motor/paquete.py)) o mándalo a un asesor.

Emerson interno ([vistas_emerson.py](vistas_emerson.py)):
- **Alertas:** cruza la base instalada con la matriz: clientes afectados, venta posible, correo listo por cliente y solicitudes que llegaron de la vista del cliente ([alertas.py](src/motor/alertas.py)). La base instalada es de **ejemplo, con clientes ficticios** ([datos/clientes_demo.csv](datos/clientes_demo.csv)).
- **Matriz, Panorama, Evaluación y Catálogo:** sustitutos por pieza, inventario que puede moverse, calidad de datos, sistema contra RAG y specs con evidencia.

La barra lateral (cerrada por defecto) tiene la configuración de la demo: fuente de datos, resumen con LLM y asistente agéntico.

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

1. **El cliente busca "A100":** ya no se recomienda para equipos nuevos y quedan 12 para mantenimiento. El reemplazo es la H100, pero con grado C: otro zócalo (SXM4 → SXM5) y +75% de consumo. Se agrega a la cotización.
2. **Busca "Intel E810":** ConnectX-7, grado B, recomendado por Intel en su datasheet. Pierde NVGRE y PTP queda "a validar". Se descarga el paquete de migración con la guía para su ingeniero.
3. **Busca "MPU-6050":** no hay reemplazo; el BME680 se descarta porque mide gas y humedad, no aceleración ni giro. Clic en "Quiero que un asesor me consiga uno".
4. **Buscar pieza → Lista de ejemplo:** 9 piezas, 8 en riesgo, 2 sin reemplazo, costo total y Excel.
5. **Emerson interno → Alertas:** 6 clientes con piezas obsoletas instaladas, venta posible y correo listo por cliente. Arriba aparece la solicitud del paso 3.
6. **Escalabilidad:** en la barra lateral se cambia la fuente a "Con productos nuevos (demo)". Las alertas marcan "Nuevo en catálogo": la E810 y el MPU-6050 ya tienen reemplazo, sin cambiar una línea de código.
7. **Evaluación:** sistema contra RAG ingenuo.

## Costos

[costos/TCO_asistente_sustitutos.xlsx](costos/TCO_asistente_sustitutos.xlsx) es el costo de la tecnología: un resumen en dólares y pesos, desarrollo, mantenimiento de un año, operación, TCO y ROI con sensibilidad. No incluye sueldos. Todo está en fórmulas y los supuestos son editables. Se regenera con `python costos/generar_tco.py`.

| | Todo en Databricks | Sin Vector Search |
|---|---|---|
| Construirlo (nube y LLM, una vez) | $651 | $242 |
| Operación mensual | $574 | $369 |
| Mantenimiento de un año | $281 | $281 |
| TCO primer año | $7,816 | $4,955 |
| TCO de cada año siguiente | $7,166 | $4,713 |

Con los supuestos base (200 solicitudes de piezas no disponibles al mes, +15 pts de conversión, 15% de margen), la utilidad es de **~$81k al año** y la tecnología se recupera en **~1.2 meses**. Las tarifas marcadas como "Verificar" deben confirmarse con el contrato de Databricks. La demo corre en Databricks Free Edition sin costo, pero ahí la app se detiene cada 24 horas.

**Cada búsqueda cuesta menos de un centavo de dólar:** $0 por número de parte, $0.0009 con el LLM de respaldo y $0.0027 si llega al agente. Lo que cuesta es tener el sistema encendido, no usarlo: con 5,000 búsquedas al mes en vez de 500, el total sube de $574 a $577.

El LLM cuesta unos $0.32 al mes con 500 consultas: Llama 3.3 70B en Databricks ($0.50 / $1.50 por millón de tokens), con los tokens medidos en búsquedas reales. La mezcla (60% sólo reglas, 25% respaldo, 15% agente) es un supuesto editable. Con Claude Opus 5.5 el mismo uso costaría unos $2.75 al mes. Casi todo el costo es tener encendidos la app y Vector Search.

## Estructura

```
datos/pdfs/            33 PDFs entregados (insumo)
datos/clientes_demo.csv base instalada de ejemplo (clientes ficticios) para las alertas
src/motor/             motor: pdfs, catalogo, datasheets, taxonomia, specs, enriquecer,
                       compatibilidad, indice, consulta, llm, cotizacion,
                       lista (reporte de lista), paquete (migración), alertas,
                       agente (LLM con herramientas del motor + verificador)
pipeline.py            PDFs -> salida/*.csv + resumen.json
app.py                 navegación de la app
vistas_cliente.py      buscar pieza (y listas), mi cotización
vistas_emerson.py      alertas, matriz, panorama, evaluación, catálogo
estado.py, ui.py       estado compartido y componentes visuales
app.yaml, .streamlit/  arranque en Databricks Apps y tema visual
eval/                  consultas de prueba + evaluador con baseline RAG; comparar_metodos.py,
                       casos de David y hold-out para la comparación de 5 métodos;
                       probar_modos.py, la app completa en cada combinación de switches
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

## Equipo

Hecho en equipo para el Datathon MICAI 2026:

- [DummkoffLad](https://github.com/DummkoffLad)
- [SunniestChain](https://github.com/SunniestChain)
- [David-Espinoza2007](https://github.com/David-Espinoza2007)
- Santi

Prototipo académico: no es un sitio oficial de Emerson. Emerson y su logotipo son marcas de Emerson Electric Co. Los datasheets de `datos/pdfs/` son los insumos que entregó el reto y los clientes de `datos/clientes_demo.csv` son ficticios.
