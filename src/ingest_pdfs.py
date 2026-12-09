"""Descarga (si tienen URL) y registra los PDF de sources/pdfs.yaml en data/documentos/pdf/.

  - Entradas con "url": se descargan si el archivo no existe aún; la fecha de descarga se
    anota automáticamente. Se comprueba que lo descargado es de verdad un PDF.
  - Entradas sin "url" o con descargar: false: el PDF se deja a mano en la carpeta y la URL
    de origen y la fecha de descarga se anotan en el YAML.
  - PDF de la carpeta que no están en el YAML: se registran con aviso (faltará su URL).

Los PDF no se convierten: el troceado los lee página a página para citar "archivo · página N".

Uso:
    python -m src.ingest_pdfs            # descarga lo que falte y registra todo
    python -m src.ingest_pdfs --force    # vuelve a descargar los que tienen URL
"""
from __future__ import annotations

import argparse
import time

from pypdf import PdfReader

from src.common import DOCS, SOURCES, ahora, http_session, load_yaml, log, register_file

CARPETA = DOCS / "pdf"


def descargar(session, url: str, destino) -> None:
    r = session.get(url, timeout=180, allow_redirects=True)
    r.raise_for_status()
    if not r.content.startswith(b"%PDF"):
        raise RuntimeError(f"la URL no devolvió un PDF (Content-Type: {r.headers.get('Content-Type')})")
    destino.write_bytes(r.content)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    CARPETA.mkdir(parents=True, exist_ok=True)
    entradas = load_yaml(SOURCES / "pdfs.yaml").get("pdfs") or []
    meta = {m["archivo"]: m for m in entradas}
    session = http_session()
    fallos, descargados = [], 0

    for m in entradas:
        destino = CARPETA / m["archivo"]
        if m.get("url") and m.get("descargar", True) and (args.force or not destino.exists()):
            try:
                descargar(session, m["url"], destino)
                m["fecha_descarga"] = ahora()
                descargados += 1
                log.info("↓ %s", m["archivo"])
                time.sleep(1)
            except Exception as e:  # noqa: BLE001
                fallos.append(f"{m['archivo']}: {e}  ({m['url']})")
                continue

    for pdf in sorted(CARPETA.glob("*.pdf")):
        m = meta.get(pdf.name)
        if not m:
            log.warning("✗ %s no está en sources/pdfs.yaml: añade su URL y fecha de descarga", pdf.name)
            m = {}
        try:
            reader = PdfReader(str(pdf))
            n_pag = len(reader.pages)
            muestra = "".join((reader.pages[i].extract_text() or "") for i in range(min(5, n_pag)))
        except Exception as e:  # noqa: BLE001
            fallos.append(f"{pdf.name}: ilegible ({e})")
            continue
        if len(muestra.strip()) < 100:
            log.warning("✗ %s parece escaneado (sin texto extraíble): necesitaría OCR", pdf.name)
        datos = {"title": m.get("titulo") or pdf.stem, "url": m.get("url"), "lang": m.get("lang", "en"),
                 "editor": m.get("organismo"), "autor": m.get("autor"),
                 "fecha_publicacion": str(m["fecha_publicacion"]) if m.get("fecha_publicacion") else None,
                 "tipo_fuente": "pdf", "paginas": n_pag}
        if m.get("fecha_descarga"):
            datos["fecha_descarga"] = str(m["fecha_descarga"])
        register_file(pdf, datos)
        log.info("✓ %s (%d páginas)", pdf.name, n_pag)

    log.info("PDF descargados ahora: %d · registrados: %d", descargados, len(list(CARPETA.glob("*.pdf"))))
    if fallos:
        log.warning("PDF con problemas (corrige la URL en sources/pdfs.yaml o descárgalo a mano):\n  %s",
                    "\n  ".join(fallos))


if __name__ == "__main__":
    main()
