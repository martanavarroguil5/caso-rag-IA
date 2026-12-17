<div align="center">

# 📜 La memoria económica

### Un asistente RAG que responde preguntas de historia económica de 1900 a hoy<br>con evidencias que se pueden comprobar, o no responde.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![LLM](https://img.shields.io/badge/LLM-Claude%20Haiku%205.5-D97757)](src/llm.py)
[![Embeddings](https://img.shields.io/badge/Embeddings-Qwen3--Embedding--0.6B-6F42C1)](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)
[![Vectores](https://img.shields.io/badge/Vectores-Chroma-FF6B6B)](src/build_index.py)
[![Series](https://img.shields.io/badge/Series-SQLite-003B57?logo=sqlite&logoColor=white)](src/load_series.py)
[![Tests](https://img.shields.io/badge/pytest-12%20pasan-2EA44F?logo=pytest&logoColor=white)](tests)

**Caso 03 · Machine Learning · Universidad Alfonso X el Sabio · 2026–2027**

<img src="docs/img/arquitectura_rag.gif" alt="Arquitectura: indexado de documentos con Qwen3-Embedding, búsqueda híbrida con vectores y BM25 y fusión RRF" width="900">

</div>

---

## ✨ Qué hace

Le preguntas, por ejemplo, *«¿Qué causó la hiperinflación alemana de 1923 y cómo se frenó?»* y:

1. **Busca en su propio corpus**, nunca en internet: 355 documentos troceados en 26.378 fragmentos y
   50 series estadísticas con 273.392 observaciones.
2. **Redacta la respuesta citando cada afirmación** con [n]. Cada cita se puede pulsar para ver el
   fragmento exacto, su fuente, su URL y su fecha de descarga.
3. **Calcula las cifras con SQL y Python**, nunca con el LLM, e indica el indicador, el país, el
   periodo, la unidad y la fuente. Si dos fuentes no coinciden, enseña las dos.
4. **Se abstiene si no hay pruebas**, con una frase literal:
   > No dispongo de evidencia suficiente para responder

<table>
<tr>
<td align="center"><b>355</b><br><sub>documentos</sub></td>
<td align="center"><b>26.378</b><br><sub>fragmentos indexados</sub></td>
<td align="center"><b>50</b><br><sub>series estadísticas</sub></td>
<td align="center"><b>273.392</b><br><sub>observaciones</sub></td>
<td align="center"><b>6</b><br><sub>fuentes de datos</sub></td>
<td align="center"><b>1</b><br><sub>único LLM</sub></td>
</tr>
</table>

## 🧭 Cómo responde

```mermaid
flowchart LR
    P([Pregunta]) --> PL["🧠 Plan<br/><sub>LLM · llamada 1</sub>"]
    PL --> B["🔎 Búsqueda híbrida<br/><sub>Qwen3 + BM25 → RRF</sub>"]
    PL --> S["📊 Series<br/><sub>SQL + Python</sub>"]
    B --> U{"¿Hay<br/>evidencia?"}
    S --> U
    U -- no --> A(["No dispongo de evidencia<br/>suficiente para responder"])
    U -- sí --> R["✍️ Respuesta con citas [n]<br/><sub>LLM · llamada 2</sub>"]
    R --> V["✅ Validación<br/><sub>citas y cifras</sub>"]
    V --> L[(Registro)]

    classDef llm fill:#FFF4D6,stroke:#E3A92B,color:#14213D
    classDef local fill:#EAF1FF,stroke:#3A6FD8,color:#14213D
    class PL,R llm
    class B,S,V,L local
```

El LLM solo interviene **dos veces**: para entender qué hay que buscar y para redactar con las
evidencias que se le dan. Todo lo demás es código local sobre datos ya incorporados.

<details>
<summary><b>🔬 El corazón: embeddings y búsqueda híbrida</b></summary>
<br>

<img src="docs/img/arquitectura_rag.png" alt="Diapositiva de embeddings y búsqueda híbrida" width="900">

- **Troceado:** fragmentos de 1.200 caracteres con 200 de solape, y cada uno guarda su procedencia
  (archivo, URL, página, fecha).
- **Embeddings:** `Qwen/Qwen3-Embedding-0.6B`, multilingüe y con 1.024 dimensiones. Una pregunta en
  español encuentra textos en inglés.
- **Búsqueda híbrida:** 24 candidatos por similitud coseno (Chroma) y 24 por palabras clave (BM25),
  fusionados con *Reciprocal Rank Fusion*: Σ 1/(60 + puesto).
- **Umbral 0,45:** si nada se parece lo suficiente y no hay series, la app se abstiene sin llamar al LLM.
- **Reranker** (`Qwen3-Reranker-0.6B`): está implementado, pero desactivado en CPU porque tarda más
  de un minuto por pregunta.

</details>

## 📏 Reglas del caso y cómo se cumplen

| Regla | Cómo se cumple |
| --- | --- |
| **Un único LLM** | Claude Haiku 5.5, configurado en [`config.yaml`](config.yaml) (`llm`). Solo planifica y redacta |
| **Solo fuentes incorporadas** | En consulta no hay ninguna llamada a la web: las descargas son un paso de ingesta previo y separado |
| **Todo verificable** | Citas [n] a fragmentos concretos; la app comprueba que existan y que cada cifra esté en las evidencias |
| **Cifras reproducibles** | Motor de series en SQL + Python ([`src/series_engine.py`](src/series_engine.py)), con unidad, año base y composición de los agregados |
| **Discrepancias visibles** | Si varias fuentes dan cifras distintas, se muestran todas, sin elegir una |
| **Formatos del corpus** | PDF, TXT, descargas con URL y fecha, CSV y Excel, base relacional (SQLite) y vectorial (Chroma) |

## 📈 Resultados

| Batería | Correctas | Recall de fuentes | Latencia media |
| --- | :---: | :---: | :---: |
| [`eval/preguntas.yaml`](eval/preguntas.yaml): 51 preguntas cualitativas, cuantitativas, mixtas y trampa | **50/51** | 0,94 | 12,1 s |
| [`eval/preguntas_limite.yaml`](eval/preguntas_limite.yaml): 20 preguntas pensadas para provocar falsas abstenciones | **20/20** | 0,93 | 13,8 s |

La única que falla depende de un PDF que no se pudo descargar, así que abstenerse es lo correcto. Las
preguntas trampa corrigen la premisa con evidencias. El histórico completo está en
[`docs/arquitectura.md`](docs/arquitectura.md) (§6).

## 🚀 Puesta en marcha

**Requisitos:** Windows con PowerShell y Python 3.10 o superior.

```powershell
git clone https://github.com/martanavarroguil5/caso-rag-IA.git
cd caso-rag-IA
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # y pon tu ANTHROPIC_API_KEY
```

> Si PowerShell no deja activar el entorno: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**1 · Construir el corpus** (una vez; los datos no están en el repositorio, ver [`data/README.md`](data/README.md))

```powershell
python -m src.pipeline --sin-prensa   # descarga, carga las series, trocea, indexa y contrasta
python -m src.pipeline --desde chunk  # retomar desde un paso
```

En Windows también vale con hacer doble clic en `construir.bat`. Al acabar,
`entregables/diagnostico.md` resume qué se descargó y qué falló. En CPU los embeddings tardan
mucho, así que el índice se construye mejor en un equipo con GPU y se copia: ver
[`docs/indexar_en_gpu.md`](docs/indexar_en_gpu.md).

**2 · Usar la aplicación**

```powershell
python -m src.web            # interfaz web → http://127.0.0.1:8000  (la de la demo)
python -m src.chat           # versión de terminal
streamlit run app.py         # interfaz alternativa en Streamlit
```

La web enseña el proceso en directo (plan, fragmentos y series). Las citas abren el fragmento en el
panel de evidencias y las series salen en gráficos interactivos. El botón **«Excel demo»** exporta las
cinco últimas respuestas.

**3 · Evaluar y preparar la entrega**

```powershell
python -m pytest -q                                          # pruebas sin red ni LLM
python -m src.evaluate                                       # batería principal → eval/resultados_*.xlsx
python -m src.evaluate --archivo eval/preguntas_limite.yaml  # batería límite
python -m src.export_excel 5                                 # 5 últimas respuestas → entregables/
```

<details>
<summary><b>⚙️ Construir el corpus paso a paso</b></summary>

```powershell
# Documentos → data/documentos + data/inventario_fuentes.json (URL y fecha de cada descarga)
python -m src.ingest_wikipedia
python -m src.ingest_web
python -m src.ingest_pdfs          # PDF anotados en sources/pdfs.yaml
python -m src.ingest_newspapers    # prensa de las fechas clave (opcional)

# Series → data/series/descargas → data/economia.db
python -m src.download_series
python -m src.load_series          # incluye Maddison y JST (Excel descargados a mano)

# Índices y base de hechos contrastados
python -m src.chunk
python -m src.build_index
python -m src.hechos todo
python -m src.inventario           # → docs/inventario_fuentes.md
```

</details>

## 🗂️ Estructura del repositorio

```text
caso-rag-IA/
├── src/                     Código de la solución
│   ├── ingest_*.py            Ingesta de documentos (únicos scripts con red, junto a download_series)
│   ├── download_series.py     Descarga de series (Banco Mundial, FMI, Eurostat, FRED)
│   ├── load_series.py         Normalización de las series en SQLite
│   ├── chunk.py               Troceado con procedencia
│   ├── build_index.py         Chroma + BM25
│   ├── retriever.py           Búsqueda híbrida con RRF
│   ├── series_engine.py       SQL y cálculos deterministas
│   ├── orchestrator.py        Pregunta → plan → evidencias → respuesta → validación
│   ├── llm.py                 Cliente del único LLM
│   ├── hechos/                Hechos contrastados entre fuentes
│   ├── web.py · chat.py       Interfaces web y de terminal
│   └── evaluate.py · export_excel.py · pipeline.py · diagnostico.py
├── web/                     Interfaz HTML (index.html, estilo.css, app.js)
├── app.py                   Interfaz alternativa en Streamlit
├── sources/                 Qué se descarga: listas editables en YAML
├── data/                    Corpus generado; en git solo el inventario y las fechas clave
├── eval/                    Baterías de preguntas y resultados en Excel
├── tests/                   Pruebas automáticas (pytest)
├── docs/                    Documentación técnica, enunciado e imágenes
├── entregables/             Informe de diagnóstico y Excel de la demo
├── config.yaml              LLM, embeddings, troceado, umbrales
└── requirements.txt
```

## 📚 Documentación

| Documento | Contenido |
| --- | --- |
| [`docs/arquitectura.md`](docs/arquitectura.md) | Arquitectura, decisiones, fuentes, ingesta, recuperación, generación, pruebas y limitaciones |
| [`docs/inventario_fuentes.md`](docs/inventario_fuentes.md) | Cada fuente con su URL y fecha de descarga |
| [`docs/indexar_en_gpu.md`](docs/indexar_en_gpu.md) | Cómo construir el índice en un equipo con GPU y traerlo |
| [`data/README.md`](data/README.md) | Qué datos hay, cuáles se generan y cómo |
| [`docs/assignment/`](docs/assignment/) | Enunciado del caso y guía docente |

## ⚠️ Limitaciones

- Antes de 1960 las cifras cubren sobre todo 18 economías avanzadas (Jordà-Schularick-Taylor) y
  Maddison. Para el resto se depende de los textos.
- No hay series de desigualdad ni de salario mínimo.
- La comprobación de cifras es literal: un redondeo correcto también genera un aviso.
- El umbral de similitud solo descarta lo claramente ajeno. La abstención fina la decide el LLM con
  las evidencias delante.

La lista completa está en [`docs/arquitectura.md`](docs/arquitectura.md) (§7).

---

<div align="center">
<sub>Fuentes: Wikipedia (ES/EN), Federal Reserve History, informes en PDF, Banco Mundial, FMI, Eurostat, FRED, Maddison Project y Jordà-Schularick-Taylor Macrohistory Database.</sub>
</div>
