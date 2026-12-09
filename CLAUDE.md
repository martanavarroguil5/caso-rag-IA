# CLAUDE.md — La memoria económica (RAG de historia económica)

Contexto para Claude Code. Léelo entero antes de tocar nada. Responde siempre en **español**.

## Qué es

Trabajo en grupo del caso 03 de Machine Learning (UAX, Ingeniería Matemática, 2026-27):
un asistente RAG que responde preguntas de historia económica de 1900 a hoy. El profesor hará
preguntas difíciles en directo. Enunciado y guía docente en `docs/assignment/`; repositorio del
profesor con un ejemplo: https://github.com/UAX-VCMT-26-27/aa-case-03-economic-rag

## Reglas del enunciado (no negociables)

1. **Un único LLM** en todo el flujo (`config.yaml > llm`). Solo interpreta la pregunta y redacta la
   respuesta. Si es una API, no puede hacer nada más.
2. **Recuperación solo sobre fuentes incorporadas.** Nada de llamadas a APIs ni búsqueda web en
   tiempo de consulta. Las descargas son un paso previo (ingesta), separado de la app.
3. **Toda afirmación verificable en las fuentes citadas.** El LLM no puede aportar conocimiento
   propio. Sin evidencia: «No dispongo de evidencia suficiente para responder» (literal).
4. **Cifras con código reproducible** (SQL + Python), nunca calculadas por el LLM. Indicar
   indicador, país, periodo, unidad y año base. Para agregados (mundo, zona euro...), qué
   territorios incluye y cómo se agrega. Si varias fuentes discrepan, mostrarlas todas.
5. Formatos obligatorios en el corpus: PDF, TXT, descargas (con URL y fecha de descarga), CSV y
   Excel, y bases de datos (relacional y vectorial).
6. Entregables: app conversacional, repositorio GitHub, documentación técnica
   (`docs/arquitectura.md`) y un Excel con 5 respuestas (`python -m src.export_excel 5`).

## Arquitectura (resumen; detalle en docs/arquitectura.md)

- Ingesta (únicos scripts con red): `src/ingest_*.py`, `src/download_series.py`.
  Documentos → TXT/PDF en `data/documentos/`; cada archivo con URL y fecha en
  `data/inventario_fuentes.json`. Series → `data/series/descargas/` → SQLite `data/economia.db`
  (`src/load_series.py`; modelo indicador → serie por fuente → observaciones).
- Índices: `src/chunk.py` (fragmentos con procedencia) → `src/build_index.py` (Chroma + BM25,
  embeddings `Qwen/Qwen3-Embedding-0.6B` multilingües; el índice se construye en un equipo con
  GPU y se copia: `docs/indexar_en_gpu.md`).
- Hechos contrastados: `src/hechos/` (frases con fecha o cifra → verificación de cita literal →
  agrupación entre fuentes → consenso/discrepancia → revisión humana en Excel → evidencia de
  contraste en la app). El extractor con LLM está **desactivado a propósito** hasta que el
  profesor confirme que se puede usar el LLM en la ingesta.
- App: `src/orchestrator.py` (plan con LLM → recuperación híbrida + series + contraste → umbral de
  abstención → respuesta con citas [n] → validación de citas y cifras → log en `logs/`).
  Interfaces: `streamlit run app.py` y `python -m src.chat`.
- Evaluación: `eval/preguntas.yaml` (52 preguntas) → `python -m src.evaluate`.

## Estado a 6-dic-2026

- El código está escrito y las pruebas deterministas pasan (`python -m pytest -q`), pero **nunca se
  ha ejecutado contra las fuentes reales**: no se ha descargado nada todavía.
- Hay URL y títulos no comprobados: artículos de `sources/wikipedia.yaml`, páginas de
  `sources/web.yaml`, PDF marcados `# patrón` en `sources/pdfs.yaml` y códigos de Eurostat, FMI y
  Banco Mundial en `sources/series.yaml`. Es normal que algunos fallen: corrígelos.
- Sin decidir: el LLM (Ollama local `qwen2.5:7b` por defecto, o una API).
- `data/fechas_clave.json`: 78 fechas en borrador, todas `pendiente`; su campo `contexto` NO es
  evidencia (solo se indexan las fechas verificadas, citando la fuente que las confirma).

## Entorno

Windows, PowerShell. Python ≥ 3.10 en `.venv`:
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt
```
Pon `PYTHONUTF8=1` si algún script falla con UnicodeEncodeError. La construcción completa es
`python -m src.pipeline --sin-prensa` (o doble clic en `construir.bat`); deja el informe en
`entregables/diagnostico.md` y el log en `logs/pipeline_*.log`. Retomar: `--desde <paso>`.

## Cómo trabajar

- Ejecuta por pasos largos en segundo plano o con `--solo`/`--desde`; tras cada paso lee el
  diagnóstico y corrige la causa (títulos, URL, códigos), no el síntoma.
- No cambies las reglas del enunciado para que algo "funcione" (p. ej., no dejes que el LLM
  complete con conocimiento propio ni metas cifras en el índice vectorial).
- No inventes URL ni fuentes: si una falla y no encuentras la correcta, déjalo anotado.
- No subas a git `.env`, `data/chroma/`, ni los PDF/descargas pesadas (ver `.gitignore`).
- Mantén actualizados `docs/arquitectura.md` (secciones ✏️) y el README cuando cambies algo.
