# Caso 03 · La memoria económica

**Machine Learning · Curso 2026–2027 · Universidad Alfonso X el Sabio (UAX)**

> **¿Puede una inteligencia artificial explicar un siglo de crisis?**
>
> Diseño de un sistema de recuperación y generación de conocimiento histórico-económico mediante *Retrieval-Augmented Generation* (RAG).

## Descripción

Un instituto de investigación económica quiere facilitar la consulta de más de un siglo de documentos históricos y series estadísticas mediante un asistente de inteligencia artificial. El reto consiste en desarrollar un prototipo capaz de responder preguntas sobre acontecimientos y tendencias económicas **con evidencias verificables**, distinguiendo la información sustentada de aquella para la que no se dispone de datos suficientes.

El sistema debe integrar fuentes heterogéneas, combinar la recuperación documental con consultas cuantitativas reproducibles y conservar la procedencia de los resultados.

## Material del caso

| Recurso | Descripción |
| --- | --- |
| **[Enunciado del caso](ENUNCIADO.pdf)** | Contexto, requisitos, anexos y dinámica de presentación. |
| **[Ejemplo básico de RAG](https://github.com/UAX-VCMT-26-27/aa-case-03-economic-rag/tree/main/examples/basic-rag)** | Implementación de referencia con Python, FAISS/Chroma y Ollama. **Material de apoyo opcional**. |
| **[Guía del ejemplo](https://github.com/UAX-VCMT-26-27/aa-case-03-economic-rag/blob/main/examples/basic-rag/README.md)** | Instalación, ejecución, arquitectura y consultas de demostración. |

> **Importante:** el ejemplo es únicamente una ayuda para comprender los componentes de un RAG. No constituye la solución al caso ni sustituye la selección y justificación de fuentes y tecnologías por parte de cada equipo.

## Objetivos

- Diseñar y ejecutar una **aplicación conversacional RAG** que responda preguntas sobre historia y economía desde 1900 hasta la actualidad.
- Integrar documentación y datos en formatos **PDF, TXT, CSV y Excel**, así como descargas previamente realizadas y mecanismos de persistencia en bases de datos.
- Recuperar evidencias con trazabilidad suficiente para identificar la fuente y la ubicación de la información.
- Resolver consultas cuantitativas mediante **código o consultas reproducibles**, respetando indicadores, unidades, periodos y ámbitos geográficos.
- Evaluar la calidad de las respuestas, detectar límites de las fuentes y **abstenerse cuando falte evidencia**.

## Requisitos clave

El equipo debe utilizar **un único modelo de lenguaje (LLM)** durante el flujo. Si se utiliza una API, su función se limita a interpretar preguntas y redactar respuestas a partir de evidencias previamente recuperadas por la aplicación: no se permite utilizar la búsqueda web ni herramientas de navegación del LLM para recuperar información.

La aplicación debe responder claramente **«No dispongo de evidencia suficiente para responder»** cuando no pueda justificar una respuesta. Las afirmaciones que sí presente deberán poder verificarse en las fuentes citadas.

**El PDF del enunciado es la referencia oficial y prevalece sobre este resumen.**

## Entregables

| Entregable | Contenido esperado |
| --- | --- |
| **Aplicación funcional** | Demostración en directo ante preguntas desconocidas de antemano. |
| **Repositorio de GitHub** | Código, instrucciones de ejecución y configuración del LLM utilizado. |
| **Documentación técnica** | Arquitectura, decisiones, fuentes, ingesta, recuperación, generación, pruebas y limitaciones. |
| **Plantilla Excel de evaluación** | Registro de las cinco respuestas de la demostración y sus evidencias, o indicación de evidencia insuficiente. La plantilla será facilitada por el profesor. |

La presentación incluye una introducción de **5 minutos** sobre la arquitectura y una demostración con **cinco preguntas seleccionadas por el profesor**, seguida de la revisión del repositorio y de las evidencias.

## Estructura del repositorio

```text
aa-case-03-economic-rag/
├── README.md
├── docs/
│   └── assignment/
│       └── ENUNCIADO.pdf
└── examples/          # solo en el repositorio del profesor
    └── basic-rag/
        ├── README.md
        ├── requirements.txt
        ├── data/          # Documentos y datos de demostración
        └── src/           # Código del ejemplo RAG
```

## Primeros pasos

1. **Lee el [enunciado completo](ENUNCIADO.pdf)** y sus anexos antes de seleccionar tecnologías o fuentes.
2. Define la arquitectura del sistema y cómo demostrarás la trazabilidad de las evidencias.
3. Si necesitas un punto de partida técnico, consulta el [ejemplo básico de RAG](https://github.com/UAX-VCMT-26-27/aa-case-03-economic-rag/blob/main/examples/basic-rag/README.md).
4. Prepara una aplicación ejecutable, documentación técnica y una demostración conforme a los requisitos del caso.
