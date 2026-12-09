"""Descarga artículos de Wikipedia (inglés y español) como texto plano.

Uso:
    python -m src.ingest_wikipedia            # descarga lo que falte
    python -m src.ingest_wikipedia --force    # vuelve a descargar todo
    python -m src.ingest_wikipedia --lang es  # solo un idioma
"""
from __future__ import annotations

import argparse
import re
import time

from src.common import (SOURCES, doc_path, get_json, http_session, load_yaml,
                        log, save_doc, slugify)

API = "https://{lang}.wikipedia.org/w/api.php"

# Secciones finales que no aportan contenido (se corta el texto a partir de ellas)
SECCIONES_FINALES = {
    "see also", "references", "notes", "further reading", "external links",
    "bibliography", "sources", "citations", "footnotes",
    "véase también", "referencias", "notas", "bibliografía", "enlaces externos",
    "fuentes", "lecturas adicionales",
}


def limpiar(texto: str) -> str:
    """Corta las secciones finales y normaliza títulos de sección."""
    lineas, salida = texto.splitlines(), []
    for linea in lineas:
        m = re.match(r"^(=+)\s*(.+?)\s*\1\s*$", linea)
        if m:
            titulo = m.group(2).strip()
            if titulo.lower() in SECCIONES_FINALES:
                break
            nivel = len(m.group(1)) - 1
            salida.append("\n" + "#" * nivel + " " + titulo)
            continue
        salida.append(linea)
    texto = "\n".join(salida)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def fetch_article(session, title: str, lang: str) -> dict | None:
    """Devuelve {'title','text','url'} o None si no existe."""
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "prop": "extracts|info", "explaintext": "1", "exsectionformat": "wiki",
        "inprop": "url", "redirects": "1", "titles": title,
    }
    data = get_json(session, API.format(lang=lang), params)
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing") or not pages[0].get("extract"):
        return None
    p = pages[0]
    return {"title": p["title"], "text": limpiar(p["extract"]), "url": p.get("fullurl")}


def category_members(session, category: str, lang: str, depth: int, max_pages: int) -> list[str]:
    """Títulos de los artículos de una categoría (con subcategorías hasta 'depth')."""
    prefijo = "Category:" if lang == "en" else "Categoría:"
    pendientes, vistos, titulos = [(prefijo + category, 0)], set(), []
    while pendientes and len(titulos) < max_pages:
        cat, d = pendientes.pop(0)
        if cat in vistos:
            continue
        vistos.add(cat)
        params = {"action": "query", "format": "json", "formatversion": "2",
                  "list": "categorymembers", "cmtitle": cat, "cmlimit": "500",
                  "cmtype": "page|subcat"}
        while True:
            data = get_json(session, API.format(lang=lang), params)
            for m in data.get("query", {}).get("categorymembers", []):
                if m["ns"] == 0:
                    titulos.append(m["title"])
                elif m["ns"] == 14 and d < depth:
                    pendientes.append((m["title"], d + 1))
            if "continue" not in data:
                break
            params.update(data["continue"])
    return titulos[:max_pages]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--lang", choices=["en", "es"])
    args = ap.parse_args()

    cfg = load_yaml(SOURCES / "wikipedia.yaml")
    session = http_session()
    ok, fallos = 0, []

    for lang, bloque in cfg.items():
        if args.lang and lang != args.lang:
            continue
        titulos = list(bloque.get("articulos") or [])
        for cat in bloque.get("categorias") or []:
            miembros = category_members(session, cat["nombre"], lang,
                                        cat.get("profundidad", 0), cat.get("max_paginas", 100))
            log.info("Categoría %s (%s): %d artículos", cat["nombre"], lang, len(miembros))
            titulos += miembros

        for title in dict.fromkeys(titulos):  # sin duplicados, en orden
            source = f"wikipedia_{lang}"
            if doc_path(source, slugify(title)).exists() and not args.force:
                continue
            try:
                art = fetch_article(session, title, lang)
            except Exception as e:  # noqa: BLE001
                fallos.append(f"{lang}: {title} ({e})")
                continue
            if not art:
                fallos.append(f"{lang}: {title} (no existe)")
                continue
            save_doc(source, {**art, "lang": lang, "editor": f"Wikipedia ({lang})",
                              "licencia": "CC BY-SA 4.0"}, slug=slugify(title))
            ok += 1
            log.info("✓ [%s] %s (%d caracteres)", lang, art["title"], len(art["text"]))
            time.sleep(0.3)  # ser amables con la API

    log.info("Descargados: %d", ok)
    if fallos:
        log.warning("No encontrados o con error (revisa sources/wikipedia.yaml):\n  %s",
                    "\n  ".join(fallos))


if __name__ == "__main__":
    main()
