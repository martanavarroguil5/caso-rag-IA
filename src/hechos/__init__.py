"""Base de hechos contrastados: qué dice cada fuente sobre un mismo hecho.

Problema: con cientos de documentos, las fuentes se repiten, se complementan y a veces se
contradicen (fechas distintas, cifras distintas, interpretaciones distintas). Verificarlo a
mano es inviable. Este paquete lo automatiza y deja a las personas solo las discrepancias.

Pipeline (python -m src.hechos todo):
  1. extraccion  : cada frase con fecha o cifra de cada fragmento -> un HECHO con su cita literal
                   (extractor "reglas" hoy; extractor "llm" preparado, pendiente de autorización)
  2. citas       : comprueba que cada cita existe literalmente en su archivo original
  3. agrupacion  : agrupa hechos equivalentes de fuentes distintas (embeddings + fecha + entidades)
                   y clasifica cada grupo: consenso | fuente_unica | discrepancia
  4. revision    : exporta las discrepancias a Excel; las decisiones humanas se reimportan y se
                   conservan entre ejecuciones
  5. contraste   : en la app, para cada fragmento recuperado se añaden las demás fuentes de su
                   grupo y la discrepancia señalada, como evidencia citable

Archivos (data/hechos/):
  hechos.jsonl            todos los hechos extraídos (uno por línea)
  grupos.json             grupos con estado, fuentes y discrepancias  <- el "JSON de hechos"
  revisiones.json         decisiones humanas sobre discrepancias
  revision_discrepancias.xlsx   hoja para revisar a mano
  informe.md              resumen de la ejecución
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from src.common import DATA

HECHOS_DIR = DATA / "hechos"
HECHOS_JSONL = HECHOS_DIR / "hechos.jsonl"
GRUPOS_JSON = HECHOS_DIR / "grupos.json"
REVISIONES_JSON = HECHOS_DIR / "revisiones.json"
REVISION_XLSX = HECHOS_DIR / "revision_discrepancias.xlsx"
INFORME_MD = HECHOS_DIR / "informe.md"


def leer_jsonl(path: Path) -> Iterator[dict]:
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        for linea in f:
            if linea.strip():
                yield json.loads(linea)


def escribir_jsonl(path: Path, filas) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for fila in filas:
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            n += 1
    return n


def leer_json(path: Path, defecto):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else defecto


def escribir_json(path: Path, datos) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
