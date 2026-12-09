"""Lectura de archivos por formato (TXT, MD, PDF, CSV, XLSX)."""

import csv
import json
from pathlib import Path
from typing import Iterator

from src.config.settings import TABULAR_FORMATS


def iter_files(folder: Path) -> Iterator[Path]:
    """Recorre los archivos de la carpeta, ignorando temporales de Excel."""
    for path in sorted(folder.rglob("*")):
        if path.is_file() and not path.name.startswith("~$"):
            yield path


def is_tabular(path: Path) -> bool:
    return path.suffix.lower() in TABULAR_FORMATS


def read_text_file(path: Path) -> Iterator[tuple[str, str]]:
    yield "texto", path.read_text(encoding="utf-8-sig")


def read_pdf(path: Path) -> Iterator[tuple[str, str]]:
    from pypdf import PdfReader

    for number, page in enumerate(PdfReader(path).pages, 1):
        yield f"página {number}", page.extract_text() or ""


def read_csv(path: Path) -> Iterator[tuple[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        sample = file.read(4096)
        file.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = "excel"
        reader = csv.DictReader(file, dialect=dialect)
        for record in reader:
            yield f"fila {reader.line_num}", json.dumps(record, ensure_ascii=False)


def read_xlsx(path: Path) -> Iterator[tuple[str, str]]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in workbook:
            rows = sheet.iter_rows(values_only=True)
            header = next(rows, ())
            for number, row in enumerate(rows, 2):
                record = {
                    str(key): value
                    for key, value in zip(header, row)
                    if key is not None and value is not None
                }
                if record:
                    text = json.dumps(record, ensure_ascii=False, default=str)
                    yield f"hoja {sheet.title}, fila {number}", text
    finally:
        workbook.close()


def iter_blocks(path: Path) -> Iterator[tuple[str, str]]:
    """Produce pares (ubicación, texto) con la procedencia de cada bloque."""
    match path.suffix.lower():
        case ".txt" | ".md":
            yield from read_text_file(path)
        case ".pdf":
            yield from read_pdf(path)
        case ".csv":
            yield from read_csv(path)
        case ".xlsx":
            yield from read_xlsx(path)
