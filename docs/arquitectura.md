# Documentación técnica — La memoria económica (RAG)

> Borrador generado junto con el código. **Revisadlo y completadlo**: las secciones marcadas
> con ✏️ dependen de vuestras pruebas y decisiones finales.

## 1. Objetivo y requisitos del enunciado

| Requisito | Cómo se cumple |
|---|---|
| Responder sobre historia económica de 1900 a hoy | Corpus documental (PDF + TXT) y base de series (1900– con Jordà-Schularick-Taylor para 18 economías avanzadas, Maddison y FRED; 1960– con el Banco Mundial) |
| Un único LLM, solo para interpretar y redactar | `config.yaml > llm`: un modelo para las dos llamadas (plan y respuesta). Sin herramientas ni web (`src/llm.py`) |
| Recuperación solo sobre fuentes incorporadas | La app solo lee `data/` (Chroma, BM25, SQLite). Las descargas son un paso previo y separado |
| Cifras mediante código reproducible | SQL + Python en `src/series_engine.py`; el LLM solo copia cifras ya calculadas |
| Indicador, país, periodo, unidad y año base en cada resultado | Cada evidencia de serie los incluye; el prompt obliga a repetirlos |
| Varias fuentes con cifras distintas | Se devuelven todas las series del indicador (una por fuente) y se pide mostrar las diferencias |
| Agregados: territorios y método | Tabla `ambitos` con composición (Banco Mundial: desde los metadatos oficiales; Eurostat: EA20/EU27) y nota del método |
| «No dispongo de evidencia suficiente para responder» | Abstención en 3 puntos: fuera de alcance, umbral de similitud sin LLM y respuesta sin citas válidas |
| Toda afirmación verificable | Cita [n] obligatoria; validación de citas y de cifras; registro completo en `logs/` |
| PDF, TXT, descargas, CSV, Excel y bases de datos | Ver §4 |

## 2. Arquitectura

```mermaid
flowchart TD
    subgraph INGESTA["Ingesta (offline, antes de la demo)"]
        W[Wikipedia API] --> TXT[(TXT data/documentos)]
        WEB[Ensayos web] --> TXT
        V[Vídeos: subtítulos / Whisper] --> TXT
        PR[Prensa: Chronicling America, Guardian, NYT] --> TXT
        PDFm[PDF descargados a mano] --> PDF[(PDF data/documentos/pdf)]
        BM[Banco Mundial CSV] --> DESC[(data/series/descargas)]
        FMI[FMI JSON] --> DESC
        EU[Eurostat JSON-stat] --> DESC
        FR[FRED CSV] --> DESC
        MD[Maddison Excel] --> DESC
        JST[Jordà-Schularick-Taylor Excel] --> DESC
        MAN[CSV/Excel propios] --> DESC
        TXT & PDF --> INV[[inventario_fuentes.json: URL + fecha de descarga]]
        DESC --> INV
        TXT & PDF --> CH[Troceado con procedencia] --> EMB[Embeddings Qwen3-Embedding-0.6B] --> VDB[(Chroma)]
        CH --> BM25[(BM25)]
        DESC --> SQL[(SQLite economia.db)]
    end
    subgraph APP["Aplicación (en directo, sin red salvo el LLM)"]
        Q[Pregunta] --> P[LLM llamada 1: plan JSON]
        P --> VAL[Validación del plan con el catálogo]
        VAL -->|búsquedas es+en| HR[Búsqueda híbrida + RRF] 
        VDB & BM25 --> HR
        VAL -->|indicador, ámbitos, años| SE[Motor de series: SQL + cálculos Python]
        SQL --> SE
        HR & SE --> EV[Evidencias numeradas]
        EV --> UMB{¿Hay evidencia suficiente?}
        UMB -->|No| ABS[«No dispongo de evidencia suficiente para responder»]
        UMB -->|Sí| G[LLM llamada 2: respuesta con citas]
        G --> CHK[Validación: citas, cifras, abstención]
        CHK --> R[Respuesta + fuentes + avisos + latencias]
        R --> LOG[(logs/consultas.jsonl)] --> XLS[Excel de la demo]
        R --> UI[Interfaces: web HTML · Streamlit · terminal]
    end
```

**Interfaces.** Las tres llaman al mismo `Asistente.responder` (`src/orchestrator.py`), así que la
lógica, el umbral y la validación son idénticos:

- **Web HTML** (`python -m src.web`, http://127.0.0.1:8000): servidor Starlette (`src/web.py`) y
  página estática sin dependencias externas (`web/index.html`, `estilo.css`, `app.js`). El servidor
  emite el progreso por etapas en NDJSON (`POST /api/preguntar`) gracias al parámetro `progreso` de
  `responder`, de modo que se ve en directo el plan del LLM, los fragmentos recuperados con su
  similitud y las series consultadas. La respuesta muestra las citas [n] como botones (al pasar el
  ratón se ve el fragmento; al pulsar, se resalta en el panel de evidencias), los gráficos de las
  series que devolvió SQLite (no del LLM), los avisos de validación y el tiempo por etapa. El texto
  del LLM se escapa antes de convertir el markdown. Solo escucha en `127.0.0.1`.
- **Streamlit** (`streamlit run app.py`): la versión anterior, más sobria.
- **Terminal** (`python -m src.chat`): con `/evidencias`, `/prompt`, `/plan` y `/excel`.

### 2.1 Qué recibe exactamente el LLM

Hay **dos llamadas** al mismo modelo, y ambas quedan guardadas literalmente en `logs/consultas.jsonl`
(y se ven en la app: «Qué se envió al LLM» o `/prompt` en la terminal):

1. **Plan**. *System*: instrucciones de planificación + catálogo de indicadores y ámbitos
   disponibles. *User*: la pregunta. Devuelve un JSON (tipo, búsquedas en español e inglés y
   series). El código descarta indicadores o ámbitos que no existen.
2. **Respuesta**. *System*: reglas (solo evidencias, cita [n], no calcular, unidades y años
   base, varias fuentes, abstención). *User*: la pregunta + las evidencias numeradas
   (fragmentos con su procedencia y tablas de series con sus cálculos) + notas de la aplicación
   (ámbitos sin datos, etc.).

El LLM **nunca** recibe el corpus completo, ni herramientas, ni acceso a la web.

## 3. Decisiones y justificación ✏️

| Decisión | Elección | Por qué | Alternativas |
|---|---|---|---|
| Idioma del corpus | Mayoría en inglés + fuentes en español | Mucha más cobertura y calidad institucional en inglés | Traducir el corpus (caro, errores) |
| Embeddings | `Qwen/Qwen3-Embedding-0.6B` (multilingüe, con instrucción en la pregunta) | Pregunta en español ↔ texto en inglés. En el MMTEB multilingüe (mayo 2025) saca 64,3 de media frente a 59,6 de bge-m3, con el mismo tamaño (~0,6 B parámetros), así que cabe y cuesta lo mismo en CPU. Los de 4 B y 8 B no caben en un portátil de 16 GB sin GPU | `BAAI/bge-m3`; `paraphrase-multilingual-MiniLM-L12-v2` (el del ejemplo; más ligero, peor) |
| Reranking ✏️ | `Qwen/Qwen3-Reranker-0.6B` sobre los 20 primeros candidatos, contra la pregunta original (`src/reranker.py`) | La búsqueda híbrida compara pregunta y fragmento por separado; el cross-encoder los lee juntos y ordena mejor. En una prueba con la pregunta sobre la hiperinflación de 1923, los fragmentos de Weimar sacaron 1,0 y 0,99 y los aleatorios ≈0. **Desactivado en el portátil**: en CPU (float32) tarda ~3,6 s por fragmento, más de 1 min por pregunta con 20 candidatos. Solo compensa si la app corre en un equipo con GPU | `BAAI/bge-reranker-v2-m3` (gana en MIRACL; Qwen gana en el informe de Qwen y en HAKARI-Bench); sin reranking |
| Motor vectorial | ChromaDB persistente | El índice se construye una vez; arranque rápido en la demo | FAISS (en memoria, recalcula) |
| Recuperación | Híbrida: vectorial + BM25, fusión RRF | BM25 acierta con nombres exactos (Smoot-Hawley, Volcker); la vectorial, con el significado | Solo vectorial |
| Consultas en dos idiomas | El plan genera la búsqueda en español e inglés | Mejora el BM25 sobre textos en inglés | Solo pregunta original |
| Fragmentos | ~1.200 caracteres, solape 200, cortes por párrafo y frase | Los textos históricos encadenan causa y consecuencia; 75 palabras partían argumentos | 75 palabras (ejemplo) |
| Datos numéricos | SQLite relacional, no en el índice vectorial | Los embeddings no recuperan bien cifras; SQL es exacto y reproducible | Indexar filas como texto (ejemplo) |
| Cálculos | Python determinista (variación, p.p., crecimiento compuesto, medias) | El LLM no debe calcular (requisito) | — |
| LLM ✏️ | Pruebas con **Claude Haiku 5.5** por API (`config.yaml > llm`, esfuerzo `medium`); elección final pendiente de confirmar con el profesor | Por API: rápido (plan 1-3 s, respuesta 10-15 s) y sigue bien las reglas (51/51 sin citas inventadas; corrige premisas falsas). Solo interpreta y redacta: no tiene acceso a web ni herramientas | Local con Ollama (`qwen2.5:7b`): sin coste, pero lento en este portátil sin GPU |
| Abstención | Umbral de similitud + reglas del prompt + respuesta sin citas = abstención | Requisito prioritario del enunciado | Solo prompt (menos fiable) |
| Series anteriores a 1960 ✏️ | **Jordà-Schularick-Taylor Macrohistory Database R6** (18 economías avanzadas, 1870-2020): inflación, paro, deuda pública, comercio, PIB real, tipos de interés. Inflación, crecimiento y ratios sobre el PIB los calcula `load_series.jst` a partir de las columnas originales (fórmula en el código de la serie y filas usadas en la ubicación de cada dato) | Los hitos del anexo 2 empiezan en el patrón oro y la Gran Depresión, y antes solo había PIB por habitante (Maddison) y EE. UU. (FRED). Contrastado con el Banco Mundial donde se solapan (inflación de EE. UU. 1974: 11,01 frente a 11,05; paro de España 2013: 26,09 en ambas). Licencia CC BY-NC-SA 4.0 (uso académico, con cita) | Mitchell, *International Historical Statistics* (de pago); series de cada banco central |
| Precio del petróleo | FRED `WTISPLC` (WTI al contado, mensual desde 1946) | La pregunta ilustrativa 5 (petróleo e inflación) necesitaba la cifra del crudo desde SQL, no solo desde los textos | Brent (FRED solo desde 1987) |
| Más columnas de JST y Maddison | Del mismo Excel de JST: precio de la vivienda, tipo de cambio frente al dólar, salarios nominales, ingresos y gasto del Estado central (% del PIB), bolsa (variación del precio y rentabilidad total) y años de inicio de crisis financieras sistémicas (indicador de tipo `evento`: solo se guardan los años con crisis). De Maddison: población y PIB total (= PIB por habitante × población, calculado por la aplicación) | Una batería de 14 preguntas difíciles (15-dic) mostró que vivienda, peseta, bolsa de 1929, crisis bancarias y el tamaño de la URSS solo tenían respuesta aproximada desde los textos o ninguna. Los datos ya estaban descargados | Nuevas fuentes (INE, BIS) con más descargas manuales |
| Agregados con cobertura incompleta | `load_series` marca un dato agregado del Banco Mundial como «cobertura incompleta» si ese año tiene dato menos del 90 % de los países del grupo que lo tenían en el mejor de los 10 años anteriores (solo los últimos años de la serie). El motor lo muestra con su nota, lo excluye de máximos, mínimos y variaciones y añade un aviso | El comercio mundial de 2025 se agrega con 138 países frente a 185 y salta del 56,7 % al 68,5 % del PIB: el asistente lo presentaba como «el valor más alto». Zona euro y UE se comparan con sus miembros; los agregados sin composición en la metadata, con todos los países | Borrar el último año (se perdería el dato y la fuente lo publica) |
| Tasa media compuesta | Para tasas de crecimiento anuales, el motor da también la tasa anual media compuesta (producto de (1 + tasa) elevado a 1/n) además de la media aritmética | Ante «crecimiento medio anual de China 1978-2018» el modelo decía que la tasa compuesta no estaba en las evidencias | Solo media aritmética |
| Fechas clave | JSON contrastado automáticamente; solo se indexan las verificadas citando la fuente | El contexto escrito por el equipo no es una fuente | — |

## 4. Fuentes e ingesta

Ver el inventario completo generado en [`inventario_fuentes.md`](inventario_fuentes.md).

El corpus descargado, los fragmentos, los índices y `economia.db` **no se versionan**: son contenido de
terceros o artefactos que se regeneran con la ingesta. En git solo están las listas de `sources/`, el
inventario con URL y fecha de cada descarga y las fechas clave (detalle en [`data/README.md`](../data/README.md)).

| Formato (anexo 1) | Qué contiene | Ingesta |
|---|---|---|
| PDF | Informes del FMI, Banco Mundial, ONU, BIS, CEPAL, artículos | Descarga manual + `src/ingest_pdfs.py`; lectura página a página |
| TXT | Wikipedia, ensayos de Federal Reserve History, prensa histórica, transcripciones de vídeos | `src/ingest_wikipedia.py`, `ingest_web.py`, `ingest_newspapers.py`, `ingest_videos.py` |
| Descargas | Todo lo anterior y las series, con URL y fecha en `data/inventario_fuentes.json` | `src/common.register_file` |
| CSV y Excel | Banco Mundial (CSV), FRED (CSV), Maddison (Excel), Jordà-Schularick-Taylor (Excel), series propias (CSV/Excel) | `src/download_series.py` + `src/load_series.py` |
| Bases de datos | Relacional: SQLite `data/economia.db`. Vectorial: Chroma `data/chroma` | `src/load_series.py`, `src/build_index.py` |

### 4.1 Modelo lógico de datos económicos

```mermaid
erDiagram
    INDICADORES ||--o{ SERIES : "se mide con"
    FUENTES ||--o{ SERIES : publica
    SERIES ||--o{ OBSERVACIONES : contiene
    AMBITOS ||--o{ OBSERVACIONES : "se refiere a"
    INDICADORES { string indicador_id PK
        string nombre
        string descripcion }
    FUENTES { string fuente_id PK
        string nombre
        string url
        string licencia }
    SERIES { string serie_id PK
        string indicador_id FK
        string fuente_id FK
        string unidad
        string anio_base
        string tipo_magnitud
        string frecuencia
        string archivo
        string url_descarga
        string fecha_descarga }
    AMBITOS { string ambito_id PK
        string nombre
        string tipo
        string composicion
        string nota }
    OBSERVACIONES { string serie_id FK
        string ambito_id FK
        string periodo
        int anio
        real valor
        string nota
        string ubicacion }
```

Diferencia con el ejemplo del profesor: se separa el **indicador** (concepto) de la **serie**
(indicador medido por una fuente concreta con su unidad y año base). Así una pregunta sobre el
desempleo en España devuelve a la vez la serie de Eurostat y la de la OIT/Banco Mundial, con sus
definiciones, en vez de elegir una en silencio. Restricción de unicidad: `(serie_id, ambito_id, periodo)`.
Los valores ausentes no se guardan (no se confunden con ceros) y las marcas de la fuente
(provisional, estimado, ruptura de serie, previsión del FMI) se guardan en `nota`.

## 5. Recuperación y generación

- **Documentos**: hasta 3 búsquedas por pregunta (cada una en español e inglés), 6 candidatos
  por búsqueda, fusión RRF y hasta 8 fragmentos al LLM. Se descartan los fragmentos con
  similitud coseno muy baja.
- **Series**: hasta 6 consultas (indicador × ámbitos × periodo) y hasta 12 series al LLM. Para
  cada serie: datos, máximo y mínimo, cambio en puntos porcentuales (tasas), variación acumulada
  compuesta (tasas de crecimiento), variación y tasa media compuesta (niveles), medias anuales
  (datos mensuales), avisos de años sin datos.
- **Abstención**:
  1. Pregunta fuera de alcance (según el plan) → abstención.
  2. Sin series y ningún fragmento por encima de `umbral_similitud` → abstención **sin llamar al LLM**.
  3. El LLM se abstiene (regla del prompt) o responde sin ninguna cita válida → abstención.
  4. Respuesta parcial: el LLM debe terminar con «Lo que no puedo responder con las evidencias disponibles».
- **Validación posterior**: elimina citas a evidencias inexistentes y avisa de cifras que no
  aparecen literalmente en las evidencias.

## 5 bis. Base de hechos contrastados (fuentes que coinciden o se contradicen)

Problema: con cientos de documentos es inviable verificar todo a mano, y las fuentes a veces
dan fechas o cifras distintas para el mismo hecho. El sistema **no decide qué es verdad**: muestra
qué dice cada fuente, detecta automáticamente las contradicciones y deja a las personas solo
esas contradicciones.

```mermaid
flowchart LR
    C[Fragmentos del corpus] --> E[1. Extracción: frases con fecha o cifra = hechos con cita literal]
    E --> V[2. Verificación: la cita existe tal cual en el archivo]
    V --> G[3. Agrupación: mismo hecho en fuentes distintas, embeddings + fechas]
    G --> D{3. ¿Coinciden fechas y cifras entre fuentes independientes?}
    D -->|Sí, ≥2 fuentes| CO[consenso]
    D -->|No| DI[discrepancia]
    DI --> R[4. Revisión humana en Excel: error de fuente, definición distinta, debate...]
    R --> G
    CO & DI --> APP[5. En la app: evidencia de CONTRASTE junto a los fragmentos recuperados]
```

- **Extractor**: por reglas (fechas en inglés y español, porcentajes, puntos porcentuales,
  cantidades monetarias, entidades). El extractor con LLM está preparado pero **desactivado**
  hasta confirmar con el profesor que el único LLM puede usarse en la ingesta.
- **Independencia de fuentes**: Wikipedia en inglés y en español cuentan como una sola fuente.
- **Discrepancias detectadas**: fechas distintas a igual precisión (día o mes) y cifras de la misma
  unidad que difieren más de `tolerancia_cifras` (5 %), siempre entre fuentes independientes.
- **Revisión**: `data/hechos/revision_discrepancias.xlsx` → decisiones en `data/hechos/revisiones.json`,
  que se conservan entre ejecuciones (se reasignan si el grupo comparte ≥ 50 % de sus hechos).
- **En la respuesta**: si un fragmento recuperado pertenece a un grupo con varias fuentes, se añade
  una evidencia «CONTRASTE DE FUENTES» con una cita por fuente y el estado. Si hay discrepancia, el
  prompt obliga a exponer cada versión con su fuente.
- **Limitaciones**: la unidad de hecho es la frase (no separa dos hechos de una frase ni entiende
  negaciones); las frases sin fecha no se agrupan; los umbrales de similitud se calibran con el
  corpus real (revisad una muestra de grupos de consenso para detectar agrupaciones erróneas).

## 6. Pruebas ✏️

`python -m src.evaluate` ejecuta `eval/preguntas.yaml` (las 8 preguntas del enunciado, preguntas
de abstención y preguntas difíciles) y genera un Excel con:
Recall de fuentes esperadas, abstención correcta, avisos, latencias y columnas de corrección,
fidelidad y completitud (0-2) para puntuar a mano.

`python -m src.evaluate --archivo eval/preguntas_limite.yaml` ejecuta 20 preguntas **límite**: todas
tienen respuesta en las fuentes (comprobado antes en `chunks.jsonl` y `economia.db`), pero son del
tipo que puede provocar una falsa abstención (cifras que solo están en textos, temas periféricos,
carga política, hechos de 2023-2025, datos dentro de un PDF largo, texto + serie, redacción
coloquial o en inglés). Abstenerse en ellas es un error.

| Fecha | Versión / cambio | Abstención correcta | Recall medio | Latencia media | Observaciones |
|---|---|---|---|---|---|
| 9-dic-2026 | Claude Haiku 5.5 + Qwen3-Embedding-0.6B (índice construido en GPU), sin reranker, umbral 0,45 | 50/51 | 0,92 | 16,9 s (máx. 39 s) | El único fallo (H23, informe del BPI de 2009) es un hueco del corpus: ese PDF no se pudo descargar y abstenerse es lo correcto. Las 4 trampas corrigen la premisa con evidencias. Parte del recall perdido era de la métrica (no casaba «chinese-economic-reform» con «Chinese economic reform»; corregido). Similitud máxima: 0,68-0,86 con respuesta y 0,52-0,67 en abstenciones con texto parecido → el umbral no puede separarlas y lo hace el LLM. Validación: 0 citas inventadas; 12/51 con avisos de cifras no literales (redondeos y cambios de escala como «billion» → «millones»; estos últimos ya se aceptan) |
| 9-dic-2026 | Igual, batería límite (`eval/preguntas_limite.yaml`) | 20/20 (ninguna falsa abstención) | 0,92 | 17,7 s | Todas dan el dato clave: petróleo ×4 en 1973-74, 1,0 % de la ONU para 2009 enterrado en un PDF de 687 fragmentos, pruebas de resistencia de 2012 del Banco de España, Argentina 1989 (texto) frente a 2023 (serie), Grecia −27,0 % calculado por el motor de series, y preguntas coloquiales o en inglés. Puntos débiles: en L02 (rublo, 1998) no recupera los artículos con el 34 % y el 60 % y responde con tipos de cambio y «dos tercios»; en L13 (Truss) es demasiado prudente con la causalidad. 4/20 con avisos de cifras (falsos positivos, p. ej. «se contraerá un 0,5 %» → «-0,5») |
| 9-dic-2026 | Prompt de respuesta **breve** (regla 11: unas 150 palabras de texto, respuesta directa, ≤ 4 viñetas, cifras en tablas, sin títulos ni conclusión; regla 3: datos de la tabla una sola vez). Las dos baterías | 50/51 y 20/20 (igual) | 0,92 y 0,92 (igual) | 20,2 s y 14,0 s | Petición del profesor: respuestas más cortas. Texto sin tablas: de 477 a 146 palabras de media (máx. 795 → 225) en la batería principal y de 514 a 148 en la límite. Respuestas con tabla: de 7/43 a 29/43. Avisos de cifras: de 19 a 9. Las 4 trampas siguen corrigiendo la premisa. Los gráficos no cambian: los dibuja la interfaz con los datos de SQLite |
| 12-dic-2026 | La **fecha de publicación** de cada documento (`fecha_publicacion` de `sources/*.yaml`) pasa del inventario a los metadatos de los fragmentos y a la referencia que ve el modelo («… · publicado en 2000-05 · página 9 · URL»). 27/29 PDF la tenían; se completan las dos que faltaban (CEPAL 1986-03, de la portada; Banco de España 2006, deducida del texto) | — | — | — | Antes el modelo adivinaba el año por el nombre del archivo («probablemente 2000»). Reindexado sin recalcular vectores (26.378 reutilizados, 13.523 fragmentos de PDF con fecha) |
| 15-dic-2026 | Series nuevas: **Jordà-Schularick-Taylor** (10 series, 18 países, 1870-2020) y **petróleo WTI** (FRED). Base: 40 series y 222.633 observaciones. Las dos baterías | 47/51 en la ejecución → **50/51** reales; 20/20 | 0,89 → 0,92 tras repetir; 0,92 | 16,7 s y 12,8 s | E6, E7 y E8 fallaron por un corte de conexión con la API de Anthropic (E6 y E7 con el error explícito; en E8 falló la llamada del plan y, sin series, se abstuvo). Repetidas a mano: las tres correctas, con JST como fuente adicional. Preguntas nuevas que antes no tenían series: paro de EE. UU. y Alemania en la Gran Depresión (24,9 % en 1933 y 17,2 % en 1932), deuda del Reino Unido tras la guerra (269,8 % en 1946), inflación en España 1939-1959, petróleo e inflación en los setenta (WTI junto a tres series de inflación) |
| 15-dic-2026 (tarde) | Tras una batería de 14 preguntas difíciles: 10 series nuevas (JST: vivienda, tipo de cambio, salarios, ingresos y gasto del Estado, bolsa, crisis financieras; Maddison: población y PIB total), agregados del Banco Mundial con **cobertura incompleta** marcados y fuera de los cálculos, **tasa media compuesta** en el motor y búsqueda en documentos también en preguntas cuantitativas. Base: 50 series y 273.392 observaciones | **50/51** y 20/20 | 0,94 y 0,93 | 12,1 s y 13,8 s | Solo falla H23 (hueco conocido). De las 14 preguntas: URSS frente a EE. UU. (antes abstención; ahora PIB total de Maddison, 2,15 frente a 4,91 billones de US$ de 2011), vivienda en España 1997-2007 (+213,5 %, JST), peseta 1959 (60,75 por dólar en JST junto a los 42 → 60 de los textos), bolsa 1929-1932 (−89 % del Dow en los textos y −68,1 % anual en JST, explicando que miden cosas distintas), crisis bancarias en España (6 desde 1900), China 1978-2018 (9,46 % compuesto y 9,54 % aritmético) y aranceles de 2025 (ya no presenta el 68,5 % del comercio mundial de 2025 como dato comparable). Siguen sin respuesta, correctamente: inflación de Argentina en 1950 y salario mínimo de 1980 (no están en las fuentes) |
| ✏️ | | | | | |

## 7. Limitaciones conocidas ✏️

- **Notas al pie separadas del texto en los PDF.** El troceado lee página a página y las notas quedan al
  final de la página, a menudo en otro fragmento que la frase que las cita. Ejemplo (9-dic): el Banco de
  España atribuye el impulso al buen gobierno corporativo a «los escándalos financieros recientes²» y la
  nota 2 («Enron (2001) y WorldCom (2002)») cae en el fragmento siguiente; si solo se recupera uno, el
  modelo no puede afirmar la relación (y no lo hace).
- Cobertura numérica anterior a 1960 limitada a 18 economías avanzadas (Jordà-Schularick-Taylor), más PIB por
  habitante, población y PIB total de Maddison para el resto y EE. UU. en FRED. No hay inflación, paro ni deuda
  de América Latina, Asia (salvo Japón) ni África antes de 1960: esas preguntas dependen de los textos. JST
  termina en 2020.
- Sin series de **desigualdad** (Gini, renta del 1 % más rico) ni de **salario mínimo**: solo lo que digan los textos.
- La bolsa de JST es anual (variación de un año a otro), no de máximo a mínimo: la caída de 1929-1932 sale
  menor que el −89 % del Dow Jones que citan los textos. Son medidas distintas y se muestran las dos.
- Los ingresos y el gasto públicos de JST son del Estado central, no de todas las administraciones públicas.
- La marca de «cobertura incompleta» es una regla aproximada (90 % de los países que tenían dato): no sabe qué
  países pesan más en el agregado.
- Si falla la llamada del **plan** (p. ej. sin conexión con la API), el plan de respaldo no pide series y las
  preguntas numéricas acaban en abstención: comprobar la conexión antes de la demo.
- Hiperinflaciones: la inflación calculada de Alemania en 1923 es del orden de 10¹¹ % (los precios de 1922
  son ~10⁻⁹ en la escala de JST). Es lo que dicen los datos, pero conviene leerlo junto a los textos.
- Los agregados de distintas fuentes no son comparables entre sí (p. ej. EMU del Banco Mundial
  frente a EA20 de Eurostat): se muestran por separado.
- Las previsiones del FMI se marcan como tales, pero conviven en la misma serie que los datos observados.
- La comprobación de cifras es literal: un redondeo del LLM genera un aviso aunque sea correcto.
- El umbral de similitud se calibra empíricamente y puede producir abstenciones injustas o respuestas
  con evidencia débil. Con Qwen3-Embedding las preguntas sin respuesta pero con texto parecido
  (0,52-0,67) se solapan con las que sí la tienen (desde 0,68): el umbral solo filtra lo claramente
  ajeno y la abstención fina depende del LLM.
- La validación comprueba que las citas existan y que las cifras estén en las evidencias, pero no
  detecta que el LLM invierta el sentido de una frase (en una prueba, Haiku escribió que la OECE fue
  sucesora de la OCDE, cuando es al revés). Por eso conviene revisar las respuestas de la demo.
- Los modelos de Qwen vienen en bfloat16; en CPUs sin soporte nativo hay que cargarlos en float32
  (`src/common.py > dtype_modelo`) o el cálculo es varias veces más lento.
- PDF escaneados sin OCR no se pueden leer.
- Wikipedia es una fuente secundaria: priorizad informes institucionales y artículos académicos.
