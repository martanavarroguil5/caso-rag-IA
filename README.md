# La memoria económica · Asistente RAG de historia económica (1900–actualidad)

Caso 03 de Machine Learning (UAX, curso 2026–2027). Aplicación conversacional que responde
preguntas sobre historia económica **solo con evidencias de las fuentes incorporadas**, cita
cada afirmación, resuelve las cifras con código reproducible y responde
**«No dispongo de evidencia suficiente para responder»** cuando no hay respaldo.

- Documentación técnica: [`docs/arquitectura.md`](docs/arquitectura.md)
- Inventario de fuentes: [`docs/inventario_fuentes.md`](docs/inventario_fuentes.md) (se genera con `python -m src.inventario`)
- Enunciado y guía docente: [`docs/assignment/`](docs/assignment/) (repositorio del profesor, del que parte este; su README original está en [`docs/assignment/README.md`](docs/assignment/README.md))
- Ejemplo básico de RAG del profesor (material de apoyo, no forma parte de la solución): [`examples/basic-rag/`](examples/basic-rag/)
- Indexar en un equipo con GPU y copiar el índice: [`docs/indexar_en_gpu.md`](docs/indexar_en_gpu.md)
- Contexto para Claude Code: [`CLAUDE.md`](CLAUDE.md) y [`PROMPT_CLAUDE_CODE.md`](PROMPT_CLAUDE_CODE.md)
- Configuración del único LLM utilizado: [`config.yaml`](config.yaml), sección `llm`

## Cómo funciona (resumen)

1. **Ingesta (offline)**: se descargan documentos (TXT/PDF) y series (CSV/Excel/JSON) con su URL
   y fecha de descarga. Los textos se trocean e indexan (Chroma + BM25); las series se
   normalizan en SQLite.
2. **Consulta (en directo)**: el LLM interpreta la pregunta → la app recupera fragmentos
   (búsqueda híbrida) y cifras (SQL + cálculos en Python) → si no hay evidencia, se abstiene →
   el LLM redacta la respuesta citando [n] → la app valida citas y cifras → todo queda registrado.

## Instalación (Windows, PowerShell, en la carpeta del proyecto)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

1. En `config.yaml`, pon vuestro correo en `contacto` y elige el LLM en `llm`.
2. **LLM local (Ollama)**: instala Ollama y ejecuta `ollama pull qwen2.5:7b`.
   **LLM por API**: cambia `proveedor` y `modelo` y pon la clave en `.env`.
3. Opcional: claves gratuitas de The Guardian y del NYT en `.env` para la prensa posterior a 1963.

Si PowerShell no deja activar el entorno: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 1. Construir el corpus (una vez, antes de la demo)

**Opción más rápida en Windows:** doble clic en `construir.bat` (crea el entorno, instala y construye todo).

**Opción rápida: un solo comando** (descarga, carga, indexa y contrasta todo; puede tardar
bastante la primera vez):

```powershell
python -m src.pipeline --sin-prensa     # sin prensa histórica (más rápido)
python -m src.pipeline                  # todo, incluida la prensa
python -m src.pipeline --desde chunk    # retomar desde un paso concreto
```

Al terminar, revisad `entregables/diagnostico.md`: resume qué se descargó, qué falló
(títulos de Wikipedia inexistentes, URL caídas, series vacías...) y qué hay que corregir.

**Paso a paso** (lo mismo que hace el comando anterior):

```powershell
# Documentos -> data/documentos (TXT y PDF) + data/inventario_fuentes.json
python -m src.ingest_wikipedia
python -m src.ingest_web
python -m src.ingest_pdfs          # tras guardar PDF en data/documentos/pdf y anotarlos en sources/pdfs.yaml
python -m src.ingest_videos        # tras añadir vídeos a sources/videos.yaml (--whisper si no tienen subtítulos)
python -m src.ingest_newspapers    # prensa de los días de cada fecha clave

# Series -> data/series/descargas (CSV, JSON, Excel) -> data/economia.db (SQLite)
python -m src.download_series
python -m src.load_series   # incluye Maddison y Jordà-Schularick-Taylor (Excel descargados a mano, ver sources/descargas_manuales.yaml)

# Fechas clave: contraste con Wikipedia y prensa -> data/processed/informe_fechas.md
python -m src.verify_dates

# Índices
python -m src.chunk
python -m src.build_index          # la 1.ª vez descarga el modelo de embeddings (~1,2 GB). En CPU tarda días: ver docs/indexar_en_gpu.md

# Base de hechos contrastados (qué dice cada fuente sobre un mismo hecho)
python -m src.hechos todo          # extrae, verifica citas, agrupa, detecta discrepancias
# -> revisad data/hechos/revision_discrepancias.xlsx (columna "decision") y después:
python -m src.hechos revision-importar
python -m src.hechos agrupar

# Documentación del inventario
python -m src.inventario
```

## 2. Usar la aplicación

```powershell
python -m src.web                  # interfaz web HTML (recomendada para la demo): http://127.0.0.1:8000
streamlit run app.py               # interfaz Streamlit (alternativa)
python -m src.chat                 # versión de terminal
python -m src.chat "¿Cómo evolucionó el desempleo en España entre 2008 y 2015?"
```

La interfaz HTML enseña el proceso en directo (plan, fragmentos y series), las citas [n] se pueden
pulsar para ver el fragmento en el panel de evidencias, las series salen en gráficos interactivos y
el botón «Excel demo» exporta las 5 últimas respuestas. En la portada, cada hito de la línea de
tiempo lanza una pregunta de ejemplo.

En la terminal: `/evidencias` muestra todo lo recuperado, `/prompt` lo que se envió al LLM,
`/plan` el plan de búsqueda y `/excel 5` exporta las 5 últimas respuestas.

## 3. Evaluar y preparar la entrega

```powershell
python -m pytest -q                # pruebas automáticas de cálculos y extracción (sin red ni LLM)
python -m src.evaluate             # batería eval/preguntas.yaml -> eval/resultados_*.xlsx
python -m src.evaluate --archivo eval/preguntas_limite.yaml   # 20 preguntas límite (falsas abstenciones)
python -m src.export_excel 5       # últimas 5 respuestas -> entregables/respuestas_demo_*.xlsx
python -m src.query "Bretton Woods" -k 5   # solo recuperación, para depurar
```

## Estructura

```text
app.py                     Interfaz Streamlit
web/                       Interfaz web HTML (index.html, estilo.css, app.js); la sirve src/web.py
config.yaml                LLM, embeddings, troceado, umbrales
sources/                   QUÉ se descarga (listas editables)
  wikipedia.yaml web.yaml videos.yaml pdfs.yaml series.yaml descargas_manuales.yaml
data/
  documentos/              TXT y PDF del corpus
  series/descargas/        CSV / JSON / Excel descargados
  series/manual/           CSV / Excel propios (indicador, ambito, anio, unidad, valor, fuente, url, fecha_descarga)
  inventario_fuentes.json  URL y fecha de descarga de cada archivo
  fechas_clave.json        fechas clave y su verificación
  hechos/                  hechos.jsonl, grupos.json (consenso/discrepancias), revisiones.json
  economia.db              base relacional de series (SQLite)
  chroma/                  base vectorial
src/
  ingest_*.py, download_series.py      ingesta (únicos scripts con acceso a la red)
  load_series.py, chunk.py, build_index.py   normalización e indexación
  hechos/                  base de hechos contrastados (extracción, citas, grupos, revisión, contraste)
  orchestrator.py          flujo pregunta → plan → evidencias → respuesta → validación
  retriever.py             búsqueda híbrida (Chroma + BM25 + RRF)
  series_engine.py         SQL + cálculos deterministas
  llm.py                   cliente del único LLM (Ollama / Anthropic / OpenAI)
  pipeline.py, diagnostico.py   construcción completa con un comando + informe de estado
  web.py                   servidor de la interfaz HTML (Starlette, progreso en NDJSON)
  chat.py, evaluate.py, export_excel.py, inventario.py, verify_dates.py
tests/                     pruebas automáticas (pytest)
eval/preguntas.yaml        batería de pruebas
docs/                      documentación técnica
logs/consultas.jsonl       registro completo de cada consulta
```
