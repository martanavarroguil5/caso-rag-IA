"""Tipos de datos del dominio."""

from dataclasses import dataclass


@dataclass
class Chunk:
    """Fragmento indexable con su procedencia."""

    text: str
    source: str
    location: str
