"""Paso 2: verificación automática de citas.

Cada hecho debe contener una cita que aparezca LITERALMENTE (salvo espacios y saltos de línea)
en su archivo original: el TXT descargado o la página indicada del PDF. Si no aparece, el hecho
se marca como no verificado y no se usa en la aplicación.

Con el extractor de reglas todas las citas deberían verificarse (salen del propio texto); el
paso es imprescindible para el extractor LLM y para hechos añadidos a mano, porque impide que
entre en la base un texto que ninguna fuente dice.
"""
from __future__ import annotations

import re
from functools import lru_cache

from src.common import ROOT, log
from src.hechos import HECHOS_JSONL, escribir_jsonl, leer_jsonl


def normalizar(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip().lower()


@lru_cache(maxsize=64)
def texto_archivo(archivo: str) -> dict[str, str]:
    """{ubicación: texto normalizado}; para TXT, una sola clave ''."""
    path = ROOT / archivo
    if not path.exists():
        return {}
    if path.suffix.lower() == ".pdf":
        from src.chunk import bloques  # misma extracción que el troceado
        return {pagina: normalizar(t) for pagina, t in bloques(path)}
    return {"": normalizar(path.read_text(encoding="utf-8-sig"))}


def cita_en_fuente(cita: str, archivo: str, ubicacion: str = "") -> bool:
    paginas = texto_archivo(archivo)
    if not paginas:
        return False
    c = normalizar(cita)
    if ubicacion in paginas:
        return c in paginas[ubicacion]
    return any(c in t for t in paginas.values())


def main() -> None:
    hechos = list(leer_jsonl(HECHOS_JSONL))
    malos = 0
    for h in hechos:
        h["cita_verificada"] = cita_en_fuente(h["cita"], h["archivo"], h.get("ubicacion", ""))
        if not h["cita_verificada"]:
            malos += 1
            if malos <= 10:
                log.warning("Cita no encontrada en %s: %s", h["archivo"], h["cita"][:100])
    escribir_jsonl(HECHOS_JSONL, hechos)
    log.info("Citas verificadas: %d de %d (%d descartadas)", len(hechos) - malos, len(hechos), malos)

