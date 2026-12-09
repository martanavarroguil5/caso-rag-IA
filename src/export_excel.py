"""Exporta respuestas registradas (logs/consultas.jsonl) a Excel.

Sirve para rellenar la plantilla de la demo: las cinco respuestas con sus referencias o la
indicación de evidencia insuficiente. Si el profesor entrega su propia plantilla, copia las
columnas de este archivo en ella.

Uso:
    python -m src.export_excel          # últimas 5 respuestas
    python -m src.export_excel 8        # últimas 8
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from src.common import LOGS, ROOT

COLUMNAS = ["ID", "Fecha", "Pregunta", "Tipo", "Respuesta completa", "Referencias citadas",
            "Evidencia insuficiente", "Avisos de validación", "Latencia total (s)", "LLM utilizado",
            "Nº evidencias recuperadas"]


def leer_log() -> list[dict]:
    path = LOGS / "consultas.jsonl"
    if not path.exists():
        return []
    return [json.loads(linea) for linea in path.read_text(encoding="utf-8").splitlines() if linea.strip()]


def fila(i: int, r: dict) -> list:
    citas = {int(c) for c in re.findall(r"\[(\d+)\]", r["texto"])}
    refs = "\n".join(f"[{e['n']}] {e['referencia']}" for e in r["evidencias"] if e["n"] in citas)
    insuf = {"total": "Sí", "parcial": "Parcial", "no": "No"}[r["abstencion"]]
    return [f"P{i:02d}", r["fecha"], r["pregunta"], r.get("tipo", ""), r["texto"], refs or "—", insuf,
            "\n".join(r.get("avisos", [])), r["latencias"].get("total"), r.get("llm", ""), len(r["evidencias"])]


def escribir(filas: list[list], path: Path, columnas: list[str] = COLUMNAS) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Respuestas"
    ws.append(columnas)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3864")
    for f in filas:
        ws.append(f)
    anchos = {"Pregunta": 40, "Respuesta completa": 90, "Referencias citadas": 70, "Avisos de validación": 40,
              "Respuesta obtenida": 90, "Respuesta esperada": 40, "Fuentes esperadas": 30, "Observaciones": 30}
    for i, col in enumerate(columnas, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = anchos.get(col, 16)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def exportar(n: int = 5) -> Path:
    registros = [r for r in leer_log()][-n:]
    path = ROOT / "entregables" / f"respuestas_demo_{datetime.now():%Y%m%d_%H%M}.xlsx"
    return escribir([fila(i, r) for i, r in enumerate(registros, 1)], path)


if __name__ == "__main__":
    print(exportar(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
