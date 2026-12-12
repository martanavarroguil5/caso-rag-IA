"""Trocea los documentos (TXT y PDF de data/documentos) en fragmentos con procedencia.

Salida: data/processed/chunks.jsonl (un fragmento por línea) con:
  id, text, metadata{archivo, title, url, lang, tipo_fuente, editor, fecha_descarga,
                     [fecha_publicacion], ubicacion, anio_min, anio_max, chunk_index}

`ubicacion` es lo que se cita: "página 12", "sección Causes", "minuto 34:10"...

Decisión: fragmentos de ~1.200 caracteres (~200 palabras) con 200 de solapamiento,
cortando por párrafos y frases. El ejemplo del profesor usa 75 palabras; aquí se usa más
contexto porque los textos históricos encadenan causas y consecuencias en varias frases.

Las series numéricas NO se trocean: van a SQLite (src/load_series.py).
Las fechas clave solo se indexan si están verificadas, y como evidencia se usa el
extracto de la FUENTE que las confirma, nunca el contexto escrito a mano.

Uso:
    python -m src.chunk
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from src.common import PROCESSED, iter_documentos, load_config, load_fechas, log, rel

RE_ANIO = re.compile(r"\b(19\d{2}|20[0-3]\d)\b")
RE_MINUTO = re.compile(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]")
RE_SECCION = re.compile(r"^#+ (.+)$", re.M)


def partir(texto: str, tamano: int, solape: int) -> list[str]:
    """Parte por párrafos; si un párrafo es demasiado largo, por frases."""
    piezas: list[tuple[str, str]] = []  # (texto, separador con lo anterior)
    for p in re.split(r"\n\s*\n", texto):
        p = p.strip()
        if not p:
            continue
        if len(p) <= tamano:
            piezas.append((p, "\n\n"))
        else:
            frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", p) if f.strip()]
            piezas += [(f, "\n\n" if i == 0 else " ") for i, f in enumerate(frases)]

    fragmentos, actual = [], ""
    for pieza, sep in piezas:
        if len(pieza) > tamano:  # frase enorme (OCR, tablas): corte duro
            if actual:
                fragmentos.append(actual)
                actual = ""
            for i in range(0, len(pieza), tamano - solape):
                fragmentos.append(pieza[i: i + tamano])
            continue
        if actual and len(actual) + len(pieza) + 2 > tamano:
            fragmentos.append(actual)
            cola = actual[-solape:]
            corte = cola.find(" ")
            actual = (cola[corte + 1:] if corte >= 0 else cola) + sep + pieza
        else:
            actual = f"{actual}{sep}{pieza}" if actual else pieza
    if actual:
        fragmentos.append(actual)
    return fragmentos


def bloques(path: Path) -> list[tuple[str | None, str]]:
    """(página o None, texto) de un archivo."""
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        salida = []
        for n, page in enumerate(PdfReader(str(path)).pages, 1):
            t = (page.extract_text() or "").strip()
            if t:
                t = re.sub(r"-\n(\w)", r"\1", t)   # palabras partidas por guion
                t = re.sub(r"[ \t]+", " ", t)
                salida.append((f"página {n}", t))
        return salida
    return [(None, path.read_text(encoding="utf-8-sig"))]


def fragmentos_de_archivo(path: Path, meta: dict, tamano: int, solape: int) -> list[dict]:
    archivo = rel(path)
    base = {"archivo": archivo, "title": meta.get("title") or path.stem,
            "url": meta.get("url") or "", "lang": meta.get("lang", "es"),
            "tipo_fuente": meta.get("tipo_fuente", ""), "editor": meta.get("editor") or "",
            "fecha_descarga": meta.get("fecha_descarga") or "", "tipo": "documento"}
    if meta.get("fecha_publicacion"):   # de sources/*.yaml vía el inventario; Chroma no admite None
        base["fecha_publicacion"] = str(meta["fecha_publicacion"])
    salida, i = [], 0
    for pagina, texto in bloques(path):
        anios_bloque = [int(a) for a in RE_ANIO.findall(texto)]
        seccion, minuto = None, None
        for frag in partir(texto, tamano, solape):
            seccion = (RE_SECCION.findall(frag) or [seccion])[-1]
            m = RE_MINUTO.search(frag)
            minuto = m.group(1) if m else minuto
            if pagina:
                ubicacion = pagina
            elif minuto:
                ubicacion = f"minuto {minuto}"
            elif seccion:
                ubicacion = f"sección «{seccion}»"
            else:
                ubicacion = f"fragmento {i + 1}"
            anios = [int(a) for a in RE_ANIO.findall(frag)] or anios_bloque
            md = {**base, "ubicacion": ubicacion, "chunk_index": i}
            if anios:
                md["anio_min"], md["anio_max"] = min(anios), max(anios)
            salida.append({"id": f"{archivo}#{i}", "text": frag, "metadata": md})
            i += 1
    return salida


def fragmentos_de_fechas() -> list[dict]:
    """Solo fechas verificadas; el texto es el extracto de la fuente que la confirma."""
    salida = []
    for f in load_fechas()["fechas"]:
        ver = f.get("verificacion", {})
        if ver.get("estado") != "verificada":
            continue
        for j, ev in enumerate(e for e in ver.get("evidencias", []) if e.get("confirma") and e.get("detalle")):
            anio = int(f["fecha"][:4])
            salida.append({"id": f"fecha:{f['id']}#{j}",
                           "text": f"Fecha {f['fecha']}. {ev['detalle']}",
                           "metadata": {"archivo": "data/fechas_clave.json", "title": ev["fuente"],
                                        "url": ev.get("url") or "", "lang": "en",
                                        "tipo_fuente": f"fecha_clave/{ev['tipo']}", "editor": ev["fuente"],
                                        "fecha_descarga": ver.get("fecha_comprobacion", ""),
                                        "ubicacion": f"fecha clave {f['id']}", "tipo": "fecha_clave",
                                        "chunk_index": j, "anio_min": anio, "anio_max": anio}})
    return salida


def main() -> None:
    cfg = load_config()
    tamano, solape = cfg["troceado"]["tamano"], cfg["troceado"]["solape"]
    PROCESSED.mkdir(parents=True, exist_ok=True)
    salida = PROCESSED / "chunks.jsonl"
    n_docs = n_frag = 0
    with open(salida, "w", encoding="utf-8") as out:
        for path, meta in iter_documentos():
            n_docs += 1
            try:
                frags = fragmentos_de_archivo(path, meta, tamano, solape)
            except Exception as e:  # noqa: BLE001
                log.error("✗ %s: %s", rel(path), e)
                continue
            for c in frags:
                out.write(json.dumps(c, ensure_ascii=False) + "\n")
            n_frag += len(frags)
        if cfg["indice"].get("indexar_fechas_verificadas", True):
            for c in fragmentos_de_fechas():
                out.write(json.dumps(c, ensure_ascii=False) + "\n")
                n_frag += 1
    log.info("%d documentos -> %d fragmentos en %s", n_docs, n_frag, salida)


if __name__ == "__main__":
    main()
