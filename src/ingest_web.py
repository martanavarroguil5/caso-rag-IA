"""Descarga páginas web de texto (ensayos, artículos) listadas en sources/web.yaml.

Uso:
    python -m src.ingest_web [--force]
"""
from __future__ import annotations

import argparse
import re
import time
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from src.common import SOURCES, doc_path, http_session, load_yaml, log, save_doc, slugify


def extraer_texto(html: str) -> tuple[str, str]:
    """Devuelve (título, texto principal) de una página HTML."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
        tag.decompose()
    titulo = soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else (
        soup.title.get_text(strip=True) if soup.title else "")
    raiz = soup.find("article") or soup.find("main") or soup.body or soup
    bloques = []
    for el in raiz.find_all(["h2", "h3", "p", "li", "blockquote"]):
        t = el.get_text(" ", strip=True)
        if len(t) < 3:
            continue
        if el.name in ("h2", "h3"):
            bloques.append(f"\n## {t}")
        elif el.name == "li":
            bloques.append(f"- {t}")
        else:
            bloques.append(t)
    texto = "\n".join(bloques)
    return titulo, re.sub(r"\n{3,}", "\n\n", texto).strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    paginas = load_yaml(SOURCES / "web.yaml").get("paginas") or []
    session = http_session()
    fallos = []
    for p in paginas:
        url = p["url"]
        dominio = urlparse(url).netloc.replace("www.", "")
        source = "web_" + slugify(dominio.split(".")[0], 30)
        slug = slugify(urlparse(url).path)
        if doc_path(source, slug).exists() and not args.force:
            continue
        try:
            r = session.get(url, timeout=60)
            r.raise_for_status()
            titulo, texto = extraer_texto(r.text)
        except Exception as e:  # noqa: BLE001
            fallos.append(f"{url} ({e})")
            continue
        if len(texto) < 500:
            fallos.append(f"{url} (texto demasiado corto: ¿página dinámica o URL cambiada?)")
            continue
        save_doc(source, {"title": titulo or slug, "text": texto, "url": url,
                          "lang": p.get("lang", "en"), "editor": dominio}, slug=slug)
        log.info("✓ %s (%d caracteres)", titulo, len(texto))
        time.sleep(1)

    if fallos:
        log.warning("Fallos (revisa sources/web.yaml):\n  %s", "\n  ".join(fallos))


if __name__ == "__main__":
    main()
