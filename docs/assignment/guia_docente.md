# Guía docente: RAG para la Historia de la Economía de los siglos XX y XXI

**Guía metodológica y arquitectura de referencia | Ingeniería Matemática – UAX**

> El objetivo no es construir únicamente un chatbot, sino un sistema capaz de recuperar conocimiento histórico, consultar cifras económicas verificables y generar respuestas trazables. Esta guía complementa el caso práctico; no constituye una solución cerrada.

## 1. Problema y alcance

Diseñar un asistente especializado en historia económica desde 1900 hasta la actualidad, capaz de responder preguntas sobre acontecimientos, instituciones, políticas económicas e indicadores macroeconómicos. Entre los temas posibles se encuentran la Gran Depresión, Bretton Woods, la reconstrucción de posguerra, las crisis del petróleo, la globalización, la crisis financiera de 2008 y las consecuencias económicas de la pandemia.

El sistema debe distinguir tres tipos de preguntas:

| Tipo | Ejemplo | Mecanismo |
|---|---|---|
| Cualitativa | ¿Qué factores contribuyeron a la crisis de 1929? | Recuperación semántica y LLM |
| Cuantitativa | ¿Cuál fue el crecimiento del PIB real de España en 2008? | Consulta estructurada exacta |
| Mixta | Compara las causas y el impacto económico de las crisis de 1929 y 2008. | Recuperación semántica, consulta estructurada y cálculo reproducible |

La tercera modalidad es una ampliación del código de referencia. No todas las cifras históricas serán comparables ni estarán disponibles.

## 2. Arquitectura de referencia

El ejemplo Python proporciona dos rutas de ejecución independientes: una búsqueda semántica y una consulta directa de observaciones. La selección se realiza mediante argumentos de consola, no mediante un clasificador automático.

```mermaid
flowchart TD
    A[PDF / TXT / Markdown] --> C[Extracción de texto y metadatos]
    B[CSV / Excel / JSON] --> D[Lectura de registros y unión con catálogo]
    C --> E[Fragmentación: 75 palabras, solapamiento 15]
    D --> F[Filas serializadas como texto]
    E --> G[Sentence Transformers: embeddings]
    F --> G
    G --> H[FAISS o ChromaDB]
    Q[Usuario: argumentos CLI] --> R{Modo seleccionado}
    R -->|Pregunta libre| S[Embedding de la pregunta]
    S --> T[Recuperación por similitud: Top 4]
    H --> T
    T --> U{Modelo Ollama indicado?}
    U -->|Sí| V[LLM local: pregunta + evidencias]
    U -->|No| W[Mostrar evidencias]
    V --> X[Respuesta y referencias]
    R -->|--serie --ambito --anio| Y[Filtrado exacto y validación]
    D --> Y
    Y --> Z[Valor, unidad, año y fuente]
```

Los datos tabulares también se indexan como texto en la ruta semántica del ejemplo; sin embargo, la ruta numérica recupera el valor directamente del fichero y no utiliza embeddings ni LLM. Las APIs externas, SQL y la interfaz gráfica son posibles ampliaciones, no funcionalidades ya implementadas.

### Componentes del ejemplo Python

| Componente | Función del código | Responsabilidad |
|---|---|---|
| Extracción | `bloques()` | Leer TXT, MD, PDF, CSV y XLSX conservando ubicación |
| Preparación | `cargar()` | Fragmentar texto e incorporar registros tabulares y JSON |
| Modelo lógico | `filas_json()` | Resolver identificadores de indicadores y fuentes |
| Ruta numérica | `filas_series()`, `consultar_serie()` | Buscar por indicador, ámbito y año; validar valor y procedencia |
| Recuperación | `buscar_faiss()`, `buscar_chroma()` | Buscar fragmentos similares |
| Generación | `generar()` | Enviar evidencias a Ollama y solicitar referencias |
| Entrada | `main()` | Seleccionar modo mediante CLI |

## 3. Modelo metodológico

```mermaid
flowchart LR
    A[Definir preguntas] --> B[Seleccionar fuentes]
    B --> C[Ingestar y normalizar]
    C --> D[Modelar e indexar]
    D --> E[Recuperar evidencias]
    E --> F[Responder o calcular]
    F --> G[Evaluar y auditar]
    G -->|Mejora iterativa| B
```

### Fase 1. Definir el problema

Identificar usuarios, cobertura temporal y geográfica, preguntas representativas y criterios de aceptación. Preparar preguntas de validación antes de ajustar el sistema.

### Fase 2. Adquirir información

Seleccionar documentos académicos, informes institucionales y series económicas. Fuentes candidatas: Banco Mundial, FRED, FMI, Eurostat, OCDE, Maddison Project y bancos centrales. Registrar autor o institución, título, enlace, periodo, fecha de extracción y metodología cuando corresponda. Comprobar disponibilidad y condiciones de uso; no asumir cobertura histórica completa.

### Fase 3. Preparar y normalizar

Extraer texto por página, limpiar duplicidades y conservar procedencia. Para series, normalizar nombres, ámbito, periodo, unidad y valor sin alterar el significado. Distinguir valores ausentes de ceros; PIB nominal de real; niveles de tasas de crecimiento; porcentajes de puntos porcentuales; moneda, año base y ajustes estacionales. Los PDF escaneados podrían requerir OCR, que el ejemplo no implementa.

### Fase 4. Modelar e indexar

Construir el catálogo de indicadores y fuentes. Dividir documentos en fragmentos, generar embeddings multilingües y crear el índice vectorial. El ejemplo utiliza ventanas de 75 palabras con paso de 60, `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, vectores normalizados y hasta cuatro resultados. Son parámetros de referencia, no valores óptimos garantizados.

FAISS utiliza producto interno sobre vectores normalizados (equivalente a similitud coseno); Chroma utiliza distancia coseno y almacenamiento persistente. El ejemplo calcula los embeddings en cada ejecución incluso si la colección Chroma ya existe; optimizar esta operación es una mejora posible.

### Fase 5. Recuperar y generar

Para preguntas históricas, convertir la pregunta en un embedding, recuperar evidencias y construir el contexto del LLM. Para cifras, aplicar filtros exactos y devolver la observación original. Si hay varias fuentes coincidentes, conservarlas e identificar diferencias, sin elegir silenciosamente una cifra.

El prompt de referencia exige responder en español, usar solo evidencias, citar referencias, mantener unidades y periodos, no inferir cifras ni calcular agregados desde fragmentos, e indicar insuficiencia de evidencia. Estas instrucciones reducen riesgos, pero no garantizan veracidad.

### Fase 6. Evaluar y mejorar

Evaluar recuperación y respuesta por separado. Verificar si se recuperaron las fuentes pertinentes, si las afirmaciones se desprenden de ellas y si los valores coinciden con la fuente original. Registrar errores, ajustar el corpus, fragmentación o recuperación y repetir pruebas con preguntas no usadas durante el desarrollo.

## 4. Modelo lógico de datos económicos

```mermaid
erDiagram
    INDICADORES ||--o{ OBSERVACIONES : identifica
    FUENTES ||--o{ OBSERVACIONES : documenta
    INDICADORES {
        string indicador_id PK
        string nombre
        string unidad
    }
    FUENTES {
        string fuente_id PK
        string nombre
        string url
    }
    OBSERVACIONES {
        string indicador_id FK
        string fuente_id FK
        string ambito
        int anio
        decimal valor
    }
```

Los identificadores de catálogo son claves lógicas. Los ficheros JSON no son una base relacional SQL: Python realiza la unión mediante diccionarios y comprueba referencias. No existe una clave primaria explícita para observaciones en el ejemplo. Para una implementación SQL se podría añadir `observacion_id`, claves foráneas y una restricción de unicidad apropiada a la granularidad, revisión y fuente de cada serie.

### `catalogo.json` (ejemplo didáctico simulado)

```json
{
  "indicadores": {
    "PIB_REAL_CREC": {"nombre": "Crecimiento del PIB real", "unidad": "Porcentaje"}
  },
  "fuentes": {
    "SIM": {"nombre": "Datos simulados"}
  }
}
```

### `observaciones.json` (ejemplo didáctico simulado)

```json
[
  {"indicador_id": "PIB_REAL_CREC", "fuente_id": "SIM", "ambito": "Mundo", "anio": 2021, "valor": 5.2}
]
```

### Alternativa CSV

```csv
indicador,ambito,anio,unidad,valor,fuente
Crecimiento del PIB real,Mundo,2021,Porcentaje,5.2,Datos simulados
```

En Excel se utilizan las mismas columnas, con año y valor como celdas numéricas. Los ejemplos son alternativos: no duplicar una misma observación en varios formatos salvo que se gestione la deduplicación.

## 5. Ejecución del código de referencia

Estructura sugerida (usar `rag.py` como nombre del fichero Python):

```text
proyecto/
├── rag.py
├── datos/
│   ├── documentos/
│   │   ├── informe.pdf
│   │   └── historia.txt
│   ├── catalogo.json
│   └── observaciones.json
└── .chroma_economia/   # generado al utilizar Chroma
```

Dependencias orientativas (Python 3.10 o superior por el uso de `match`):

```bash
pip install sentence-transformers pypdf openpyxl faiss-cpu
# Alternativa vectorial:
pip install chromadb
```

Para la generación local debe estar instalado y ejecutándose Ollama, con el modelo seleccionado disponible. Sustituir `NOMBRE_MODELO` por su nombre real. Verificar compatibilidad de versiones en el entorno elegido.

```bash
# Recuperar evidencias, sin LLM
python rag.py datos "¿Qué fue Bretton Woods?" --backend faiss

# Recuperar evidencias y generar respuesta
python rag.py datos "¿Qué factores explican la crisis de 1929?" --backend chroma --modelo NOMBRE_MODELO

# Consultar directamente una cifra del ejemplo simulado
python rag.py datos --serie "Crecimiento del PIB real" --ambito Mundo --anio 2021
```

Resultado esperado del último comando si se utiliza el JSON anterior:

```text
Crecimiento del PIB real · Mundo · 2021 · 5.2 Porcentaje
Fuente: Datos simulados · observaciones.json · observación 1
```

No es una cifra histórica validada: solo comprueba el funcionamiento de la ruta estructurada. Los comandos no se han ejecutado como parte de esta guía.

## 6. Ejemplos de consultas y criterios de respuesta

| Pregunta | Evidencia esperada | Validación |
|---|---|---|
| ¿Por qué se produjo la Gran Depresión? | Documentos históricos y estudios económicos | Distinguir causas, consecuencias e interpretaciones |
| ¿Qué cambió con Bretton Woods? | Documentación institucional e histórica | Fechas, instituciones y mecanismos monetarios |
| ¿Cómo afectó la crisis del petróleo de 1973? | Informes y estudios de la época o retrospectivos | Contextualizar alcance y periodo |
| ¿Cuál fue la inflación de España en 2022? | Serie oficial con definición del indicador | Distinguir media anual de variación interanual de diciembre |
| ¿Cuánto cayó el PIB real durante 2008–2009? | Serie comparable y años relevantes | Aclarar ámbito y calcular fuera del LLM |
| Compara 1929 y 2008 | Documentos y series comparables | Separar contexto histórico, cifras y limitaciones |
| ¿Cuál era el PIB de una región sin datos disponibles? | Búsqueda sin evidencia suficiente | Reconocer la ausencia; no inventar valores |

### Ejemplo de cálculo reproducible (ampliación)

Con dos niveles comparables del PIB real, la variación porcentual entre periodos se calcula mediante:

$$g = 100\left(\frac{PIB_{t_1}}{PIB_{t_0}}-1\right)$$

Si los valores simulados son 100 y 95, la variación es −5 %. El cálculo debe realizarse mediante Python o SQL, no por generación libre del LLM. Verificar que el denominador no sea cero y que las unidades y definiciones sean compatibles. Si los datos son tasas anuales, la variación acumulada requiere componer los factores de crecimiento, no sumar porcentajes indiscriminadamente.

## 7. Evolución hacia un RAG híbrido

La siguiente arquitectura es una propuesta de ampliación, no una descripción de lo que ya hace `rag.py`.

```mermaid
flowchart TD
    U[Usuario] --> O[Orquestador: intención y parámetros]
    O -->|Histórica| V[Recuperación vectorial]
    O -->|Numérica| S[SQL / API / consulta estructurada]
    O -->|Mixta| V
    O -->|Mixta| S
    V --> E[Paquete de evidencias]
    S --> C[Motor de cálculo determinista]
    C --> E
    E --> L[LLM: síntesis y referencias]
    L --> A[Validación y respuesta]
    A --> T[Registro y auditoría]
```

Decisiones que debe justificar el equipo: almacenamiento relacional o documental, modelo de embeddings, motor vectorial, tamaño de fragmentos, Top-K, estrategia de recuperación, LLM local o remoto, gestión de fuentes, actualización del corpus, interfaz y mecanismos de evaluación. Si se introduce SQL generado por un LLM, usar permisos de solo lectura y validar consultas antes de ejecutarlas.

## 8. Evaluación metodológica

| Dimensión | Métrica o comprobación propuesta |
|---|---|
| Recuperación | Recall@K = evidencias relevantes recuperadas / evidencias relevantes conocidas; Precision@K = resultados relevantes / resultados recuperados |
| Corrección factual | Contraste de afirmaciones con fuentes verificadas |
| Fidelidad | Proporción de afirmaciones respaldadas por evidencias |
| Exactitud numérica | Coincidencia de valor, unidad, ámbito y periodo; tolerancia justificada cuando proceda |
| Referencias | Fuente y ubicación correctas y localizables |
| Completitud | Cobertura de los aspectos solicitados |
| Abstención | Reconocimiento de preguntas sin evidencia suficiente |
| Rendimiento | Latencia de recuperación y generación; recursos consumidos |

### Plantilla de auditoría (compatible con Excel)

| ID | Pregunta | Tipo | Respuesta esperada | Fuente esperada | Respuesta obtenida | Corrección (0–2) | Fidelidad (0–2) | Completitud (0–2) | Observaciones |
|---|---|---|---|---|---|---|---|---|---|
| P01 | ¿Qué fue Bretton Woods? | Histórica | A preparar por evaluador | Documento de referencia | | | | | |
| P02 | Crecimiento PIB real Mundo 2021 | Numérica simulada | 5.2 % | Datos simulados | | | | | |
| P03 | Pregunta sin evidencia | Abstención | Reconocer falta de datos | No aplicable | | | | | |

Escala orientativa: 0 = incorrecto o ausente, 1 = parcial, 2 = correcto. Esta plantilla es una propuesta de trabajo y no sustituye los criterios oficiales del enunciado.

## 9. Entregables y recomendaciones

- Diagrama de arquitectura y justificación de decisiones.
- Inventario de fuentes, modelo lógico y descripción de los procesos de ingesta.
- Prototipo funcional reproducible, instrucciones de instalación y ejecución.
- Batería de pruebas con preguntas cualitativas, cuantitativas y, si se implementa, mixtas.
- Registro de resultados, limitaciones y propuestas de mejora.
- Preparación de la presentación y demostración en directo conforme al enunciado oficial.

El código de referencia no incluye ingesta de APIs, SQL, autenticación, orquestación automática, cálculos agregados, interfaz web ni comprobación automática de citas. Son decisiones y posibles mejoras del equipo, sujetas a los requisitos del caso. No confundir una respuesta fluida con una respuesta correcta: la trazabilidad y la calidad del dato son centrales.

---
**Base de esta guía:** fichero Python docente facilitado (`rag.py`, compartido como texto), especialmente las funciones de ingesta, consulta de series, indexación y generación. Los JSON de ejemplo se han reconstruido a partir del esquema que consume el código; no se han inspeccionado los ficheros JSON originales. Los diagramas Mermaid requieren un visor Markdown compatible. Las propuestas de arquitectura híbrida, métricas y cálculos amplían el ejemplo de referencia.