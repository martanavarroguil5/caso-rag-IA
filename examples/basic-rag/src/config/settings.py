"""Constantes de configuración compartidas por todo el paquete."""

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
TABULAR_FORMATS = {".csv", ".xlsx"}
CATALOG_FILE = "catalog.json"
OBSERVATIONS_FILE = "observations.json"
SERIES_COLUMNS = {"indicador", "ambito", "anio", "unidad", "valor", "fuente"}

# Ventanas de 75 palabras con 15 de solapamiento (paso de 60).
CHUNK_WORDS = 75
CHUNK_STEP = 60
TOP_K = 4

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_TIMEOUT_SECONDS = 120

INSUFFICIENT_EVIDENCE = "No dispongo de evidencia suficiente para responder."
