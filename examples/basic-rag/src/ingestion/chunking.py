"""Ingesta: conversión de la carpeta de datos en fragmentos con procedencia."""

import json
from pathlib import Path

from src.config.settings import CHUNK_STEP, CHUNK_WORDS, OBSERVATIONS_FILE
from src.ingestion.readers import is_tabular, iter_blocks, iter_files
from src.models.chunk import Chunk
from src.series.observations import iter_json_rows


def split_words(text: str, location: str) -> list[tuple[str, str]]:
    """Divide un texto en ventanas de palabras con solapamiento y referencia."""
    words = text.split()
    windows = []
    for start in range(0, len(words), CHUNK_STEP):
        window = words[start:start + CHUNK_WORDS]
        windows.append((" ".join(window), f"{location}, palabras {start + 1}–{start + len(window)}"))
        if start + CHUNK_WORDS >= len(words):
            break
    return windows


def load_chunks(folder: Path) -> list[Chunk]:
    chunks = []
    for path in iter_files(folder):
        source = path.relative_to(folder).as_posix()
        for location, text in iter_blocks(path):
            if is_tabular(path):
                chunks.append(Chunk(text, source, location))
                continue
            for window, reference in split_words(text, location):
                chunks.append(Chunk(window, source, reference))
    for location, row in iter_json_rows(folder):
        text = json.dumps(row, ensure_ascii=False, default=str)
        chunks.append(Chunk(text, OBSERVATIONS_FILE, location))
    return chunks
