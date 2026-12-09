"""Consulta reproducible de series, sin pasar los números por el índice vectorial."""

from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterator

from src.config.settings import SERIES_COLUMNS
from src.series.observations import iter_series_rows


def query_series(folder: Path, indicator: str, scope: str, year: int) -> Iterator[str]:
    """Filtra observaciones por coincidencia exacta, sin distinguir mayúsculas."""
    for reference, row in iter_series_rows(folder):
        if not SERIES_COLUMNS.issubset(row):
            continue
        if str(row["indicador"]).strip().casefold() != indicator.strip().casefold():
            continue
        if str(row["ambito"]).strip().casefold() != scope.strip().casefold():
            continue
        try:
            period = Decimal(str(row["anio"]).strip())
            if not period.is_finite() or period != period.to_integral_value():
                raise ValueError("El año debe ser un entero.")
            if period != year:
                continue
            value = Decimal(str(row["valor"]).strip().replace(",", "."))
            if not value.is_finite():
                raise ValueError("El valor debe ser un número finito.")
            if any(not str(row[field] or "").strip() for field in ("unidad", "fuente")):
                raise ValueError("La observación requiere unidad y fuente.")
        except (InvalidOperation, ValueError) as error:
            raise ValueError(f"Observación inválida en {reference}. {error}") from error
        yield (
            f'{row["indicador"]} · {row["ambito"]} · {year} · {value:f} {row["unidad"]}\n'
            f'Fuente: {row["fuente"]} · {reference}'
        )
