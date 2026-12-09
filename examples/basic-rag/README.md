# RAG sobre historia económica

Ejemplo en Python para el caso de Machine Learning **La memoria económica**. Incluye un texto sobre Bretton Woods y un CSV con cifras de PIB simuladas.

## Estructura

```text
basic-rag/
├── data/                     # Corpus de ejemplo
│   ├── bretton_woods.txt
│   ├── simulated_gdp.csv
│   ├── catalog.json
│   └── observations.json
├── requirements.txt
└── src/
    ├── __main__.py           # Punto de entrada: python -m src
    ├── cli/main.py           # Interfaz de línea de comandos
    ├── config/settings.py    # Constantes (modelo de embeddings, tamaños, Ollama)
    ├── models/chunk.py       # Chunk: texto + fuente + ubicación
    ├── ingestion/
    │   ├── readers.py        # Lectura por formato: TXT/MD, PDF, CSV, XLSX
    │   └── chunking.py       # load_chunks: ingesta y fragmentación
    ├── series/
    │   ├── observations.py   # Unión de observations.json con catalog.json
    │   └── query.py          # query_series: consulta numérica reproducible
    ├── retrieval/search.py   # embed, search_faiss, search_chroma
    └── generation/ollama.py  # generate_answer: prompt y llamada a Ollama
```

## Ejecutar en Linux

Desde esta carpeta, con Python 3.10 o superior:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src data "¿Qué acuerdos se alcanzaron en Bretton Woods?" --backend faiss
python -m src data "¿Qué cifras hay para Europa en 2021?" --backend chroma
```

La primera consulta descarga el modelo de embeddings multilingüe. Ambos comandos muestran los fragmentos recuperados y su procedencia. Para generar una respuesta, inicia Ollama y descarga el modelo que vayas a utilizar:

```bash
ollama pull llama3.2
python -m src data "¿Qué instituciones surgieron de Bretton Woods?" --backend chroma --modelo llama3.2
```

## Cómo funciona

### Esquema general

```text
                         data/  (fuentes locales)
        TXT · MD · PDF · CSV · XLSX · catalog.json + observations.json
                                  │
                ┌─────────────────┴──────────────────┐
                │                                    │
                ▼                                    ▼
   ┌─────────────────────────┐        ┌──────────────────────────────┐
   │  A. PREGUNTA LIBRE      │        │  B. CONSULTA NUMÉRICA        │
   │  python -m src data     │        │  python -m src data --serie  │
   │  "¿pregunta?"           │        │  X --ambito Y --anio Z       │
   └────────────┬────────────┘        └──────────────┬───────────────┘
                │                                    │
   1. INGESTA   ▼                                    ▼
   Lectura por formato (readers.py)       Filtro exacto por indicador,
   Fragmentos + procedencia (Chunk):      ámbito y año (query_series).
   archivo · página/hoja/fila             Sin embeddings ni LLM.
                │                                    │
   2. EMBEDDINGS▼                                    │
   Cada fragmento y la pregunta se                   │
   convierten en vectores                            │
                │                                    │
   3. RECUPERACIÓN                                   │
   Similitud coseno (FAISS o Chroma)                 │
   → los 4 fragmentos más cercanos                   │
                │                                    │
   4. GENERACIÓN                                     │
   Pregunta + fragmentos numerados [1]..[4]          │
   → LLM local (Ollama), solo con --modelo           │
                │                                    ▼
                ▼                          Valor · unidad · fuente · fila
   Respuesta con citas [n] +                    o «No dispongo de
   lista de fuentes recuperadas               evidencia suficiente…»
```

### Cómo consulta las fuentes

| | A. Pregunta libre | B. Consulta numérica |
|---|---|---|
| **Qué busca** | Los fragmentos más parecidos en significado | Una observación concreta |
| **Método** | Búsqueda vectorial | Coincidencia exacta |
| **Usa el LLM** | Sí, si se indica `--modelo` | No |
| **Sirve para** | Contexto, causas, políticas | Cifras exactas y reproducibles |
| **Trazabilidad** | `[n] archivo · ubicación` | `archivo · fila` junto a cada valor |

Las fuentes solo se leen de `data/`: no hay búsqueda web ni llamadas a APIs externas. El LLM solo recibe la pregunta y los fragmentos recuperados, nunca el corpus completo.

### Etapas

1. **Ingesta.** PDF con texto, TXT y Markdown se dividen en fragmentos. Cada fila de CSV o XLSX se convierte en un registro con los nombres de sus columnas. Se conserva el archivo y la página, hoja o fila.
2. **Embeddings.** El mismo modelo vectoriza los fragmentos y la pregunta. FAISS construye un índice en memoria. Chroma guarda su colección en `.chroma_economia` y la reutiliza para el mismo corpus.
3. **Recuperación.** El motor devuelve hasta cuatro fragmentos por similitud coseno. Pueden inspeccionarse antes de generar.
4. **Generación.** Ollama recibe la pregunta y los fragmentos numerados. Se le pide citar las evidencias y reconocer cuándo son insuficientes. Las citas generadas se pueden contrastar con la salida del modo de recuperación.

## Introducir y consultar datos numéricos

Añade un CSV o XLSX a `data/` con una observación por fila y las columnas `indicador`, `ambito`, `anio`, `unidad`, `valor` y `fuente`. Usa [simulated_gdp.csv](data/simulated_gdp.csv) como plantilla. En Excel, escribe el año y el valor en celdas numéricas. En CSV, usa punto decimal con separador de columnas coma, o coma decimal con punto y coma. Para consultar una cifra directamente en los datos:

```bash
python -m src data --serie "Crecimiento del PIB real" --ambito Mundo --anio 2021
```

La consulta devuelve el valor, su unidad y la referencia al archivo y a la fila. Si no encuentra observaciones, responde «No dispongo de evidencia suficiente para responder.». Para ampliar el caso, incorpora datos descargados previamente y registra la URL y la fecha de descarga. Para comparar o agregar series, usa pandas o SQL y comprueba que coincidan el periodo, las unidades y las definiciones geográficas. Los PDF escaneados requieren OCR.

### Enlazar archivos JSON

Coloca [catalog.json](data/catalog.json) y [observations.json](data/observations.json) en la raíz de `data/`. En el catálogo, cada indicador y fuente se definen una vez. En las observaciones, `indicador_id` y `fuente_id` deben coincidir con las claves del catálogo. Puedes añadir `url` a una fuente para que aparezca en la referencia. Escribe `valor` como número JSON, con punto decimal y sin comillas.

```bash
python -m src data --serie "Crecimiento del PIB real" --ambito Mundo --anio 2022
```

Python une los archivos por los identificadores antes de consultar la serie o indexar sus observaciones en el RAG. Si un identificador no existe, el programa señala la observación que contiene la referencia incorrecta.
