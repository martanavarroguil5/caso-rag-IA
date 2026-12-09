"""Observaciones numéricas: unión de JSON con catálogo y filas tabulares."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Iterator

from src.config.settings import CATALOG_FILE, OBSERVATIONS_FILE
from src.ingestion.readers import is_tabular, iter_blocks, iter_files


def iter_json_rows(folder: Path) -> Iterator[tuple[str, dict]]:
    """Une observaciones y catálogo por sus identificadores."""
    observations_path = folder / OBSERVATIONS_FILE
    if not observations_path.exists():
        return
    catalog_path = folder / CATALOG_FILE
    if not catalog_path.is_file():
        raise ValueError(f"{OBSERVATIONS_FILE} requiere {CATALOG_FILE} en la misma carpeta.")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8-sig"))
    records = json.loads(observations_path.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    for number, record in enumerate(records, 1):
        reference = f"{OBSERVATIONS_FILE} · observación {number}"
        try:
            indicator = catalog["indicadores"][record["indicador_id"]]
            source = catalog["fuentes"][record["fuente_id"]]
            source_name = source["nombre"]
            if source.get("url"):
                source_name = f'{source_name} ({source["url"]})'
            yield f"observación {number}", {
                "indicador": indicator["nombre"],
                "ambito": record["ambito"],
                "anio": record["anio"],
                "unidad": indicator["unidad"],
                "valor": record["valor"],
                "fuente": source_name,
            }
        except (KeyError, TypeError) as error:
            raise ValueError(f"Campo o identificador inválido en {reference}: {error}") from error


def iter_series_rows(folder: Path) -> Iterator[tuple[str, dict]]:
    """Produce (referencia, fila) de las observaciones JSON, CSV y XLSX."""
    for location, row in iter_json_rows(folder):
        yield f"{OBSERVATIONS_FILE} · {location}", row
    for path in iter_files(folder):
        if is_tabular(path):
            for location, text in iter_blocks(path):
                yield f"{path.relative_to(folder).as_posix()} · {location}", json.loads(text)
