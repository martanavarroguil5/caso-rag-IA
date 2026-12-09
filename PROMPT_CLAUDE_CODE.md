# Prompt para empezar en Claude Code

Abre una terminal en la carpeta del proyecto (p. ej. `C:\Users\<usuario>\Code\rag-historia-economica`),
ejecuta `claude` y pega esto:

---

Lee CLAUDE.md, README.md y docs/arquitectura.md, y los documentos de docs/assignment/, antes de hacer nada.

Objetivo de esta sesión: dejar el sistema construido y funcionando con las fuentes reales.

1. Prepara el entorno (.venv con Python ≥ 3.10 e instala requirements.txt) y ejecuta `python -m pytest -q`.
2. Ejecuta la construcción por pasos con `python -m src.pipeline --sin-prensa --solo <paso>` (o `--desde`),
   empezando por ingest_wikipedia, ingest_web, ingest_pdfs, download_series y load_series.
   Tras cada paso, lee el log y entregables/diagnostico.md y corrige lo que falle en sources/*.yaml
   (títulos de Wikipedia que no existen, URL de PDF caídas, códigos de series vacías). No inventes
   URL: si no encuentras la correcta, anótalo.
3. Sigue con verify_dates, chunk, build_index, hechos e inventario.
4. Resúmeme al final: cuántos documentos, fragmentos, series y hechos hay; qué falló y qué
   corregiste; qué queda pendiente.

No cambies las reglas del enunciado (único LLM, sin conocimiento propio del LLM, cifras por código,
abstención literal). Pregúntame antes de elegir el LLM: Ollama local o API.
