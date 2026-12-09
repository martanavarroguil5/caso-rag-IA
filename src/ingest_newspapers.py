"""Descarga noticias de prensa de los días de cada fecha clave (data/fechas_clave.json).

Así el chatbot puede contar cómo se vivió cada acontecimiento en su momento
("¿qué decían los periódicos el día después del crac del 29?").

Fuentes: ver src/prensa.py (Chronicling America sin clave; Guardian y NYT con clave en .env).

Uso:
    python -m src.ingest_newspapers [--force]
"""
from __future__ import annotations

import argparse
from datetime import timedelta

from src import prensa
from src.common import doc_path, http_session, load_config, load_fechas, log, save_doc
from src.verify_dates import parse_fecha


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cfg = load_config()["prensa"]
    session = http_session()
    total = 0
    for f in load_fechas()["fechas"]:
        terminos = f.get("prensa_busqueda") or []
        if not terminos:
            continue
        ini, fin = parse_fecha(f)
        if f.get("precision", "dia") == "dia":
            fin = fin + timedelta(days=cfg["ventana_dias"])
        if doc_path("prensa", f"{f['id']}__0").exists() and not args.force:
            continue
        log.info("%s  %s", f["fecha"], f["titulo"])
        articulos = prensa.buscar(session, terminos, ini, fin, n=cfg["max_articulos_por_fecha"])
        articulos = [a for a in articulos if len(a.get("texto") or "") > 200]
        for i, a in enumerate(articulos):
            save_doc("prensa", {
                "title": f"{a.get('periodico')} ({a.get('fecha')}): {a.get('titulo')}",
                "text": a["texto"], "url": a.get("url"), "lang": "en",
                "periodico": a.get("periodico"), "editor": a.get("periodico"), "fecha_publicacion": a.get("fecha"),
                "api": a["api"], "fecha_clave": f["id"],
            }, slug=f"{f['id']}__{i}")
        total += len(articulos)
        log.info("  %d noticias", len(articulos))
    log.info("Total noticias guardadas: %d", total)


if __name__ == "__main__":
    main()
