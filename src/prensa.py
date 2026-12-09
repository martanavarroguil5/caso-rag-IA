"""Búsqueda en hemerotecas con API, usada para descargar prensa y para contrastar fechas.

- Chronicling America (Biblioteca del Congreso de EE. UU.): periódicos 1770-1963,
  texto completo (OCR), sin clave. Sirve para la primera mitad del siglo XX.
- The Guardian Open Platform: texto completo desde 1999. Clave gratuita (GUARDIAN_API_KEY).
- New York Times Article Search: todo el siglo XX y XXI, pero solo titular, resumen y
  primer párrafo. Clave gratuita (NYT_API_KEY). Límite: ~5 peticiones/minuto.

Hueco a tener en cuenta: entre 1964 y 1998 la única fuente automática es el NYT.
Para prensa española (hemeroteca de ABC, La Vanguardia, BNE) no hay API sencilla:
contrasta a mano y anótalo en "verificacion_manual" del JSON de fechas.
"""
from __future__ import annotations

import re
import time
from datetime import date

from src.common import env, log

CHRONAM_CLASSIC = "https://chroniclingamerica.loc.gov/search/pages/results/"
CHRONAM_LOC = "https://www.loc.gov/collections/chronicling-america/"
GUARDIAN = "https://content.guardianapis.com/search"
NYT = "https://api.nytimes.com/svc/search/v2/articlesearch.json"

_ultimo_nyt = 0.0


def extracto(texto: str, terminos: list[str], radio: int = 1500) -> str:
    """Recorta el texto alrededor del primer término encontrado (el OCR de una página entera es enorme)."""
    texto = re.sub(r"\s+", " ", texto or "")
    for t in terminos:
        i = texto.lower().find(t.lower())
        if i >= 0:
            return texto[max(0, i - radio): i + radio].strip()
    return texto[: 2 * radio].strip()


def contiene_todos(texto: str, terminos: list[str]) -> bool:
    t = (texto or "").lower()
    return all(x.lower() in t for x in terminos)


def chronicling_america(session, terminos: list[str], desde: date, hasta: date, n: int = 5) -> list[dict]:
    if desde.year > 1963:
        return []
    params = {"andtext": " ".join(terminos), "date1": desde.strftime("%m/%d/%Y"),
              "date2": hasta.strftime("%m/%d/%Y"), "dateFilterType": "range",
              "searchType": "advanced", "rows": n, "format": "json"}
    try:
        r = session.get(CHRONAM_CLASSIC, params=params, timeout=60)
        r.raise_for_status()
        items = r.json().get("items", [])
        return [{
            "api": "chronicling_america",
            "periodico": it.get("title"),
            "fecha": f"{it['date'][:4]}-{it['date'][4:6]}-{it['date'][6:]}" if it.get("date") else None,
            "titulo": f"{it.get('title')} ({it.get('date')}), p. {it.get('sequence')}",
            "url": "https://chroniclingamerica.loc.gov" + it.get("id", ""),
            "texto": extracto(it.get("ocr_eng", ""), terminos),
        } for it in items]
    except Exception as e:  # noqa: BLE001
        log.info("  API clásica de Chronicling America no disponible (%s); pruebo loc.gov", type(e).__name__)

    # Respaldo: API nueva de loc.gov (devuelve fragmentos, no la página completa)
    params = {"q": " ".join(terminos), "start_date": desde.isoformat(),
              "end_date": hasta.isoformat(), "fo": "json", "c": n}
    try:
        r = session.get(CHRONAM_LOC, params=params, timeout=60)
        r.raise_for_status()
        res = r.json().get("results", [])
    except Exception as e:  # noqa: BLE001
        log.warning("  Chronicling America falló: %s", e)
        return []
    salida = []
    for it in res:
        desc = it.get("description") or []
        texto = " ".join(desc) if isinstance(desc, list) else str(desc)
        salida.append({"api": "chronicling_america", "periodico": (it.get("partof_title") or [None])[0]
                       if isinstance(it.get("partof_title"), list) else it.get("partof_title"),
                       "fecha": it.get("date"), "titulo": it.get("title"),
                       "url": it.get("url") or it.get("id"), "texto": extracto(texto, terminos)})
    return salida


def guardian(session, terminos: list[str], desde: date, hasta: date, n: int = 5) -> list[dict]:
    key = env("GUARDIAN_API_KEY")
    if not key or desde.year < 1999:
        return []
    params = {"q": " AND ".join(f'"{t}"' for t in terminos), "from-date": desde.isoformat(),
              "to-date": hasta.isoformat(), "show-fields": "headline,bodyText",
              "page-size": n, "order-by": "relevance", "api-key": key}
    try:
        r = session.get(GUARDIAN, params=params, timeout=60)
        r.raise_for_status()
        res = r.json()["response"]["results"]
    except Exception as e:  # noqa: BLE001
        log.warning("  The Guardian falló: %s", e)
        return []
    time.sleep(1)
    return [{"api": "guardian", "periodico": "The Guardian",
             "fecha": x.get("webPublicationDate", "")[:10], "titulo": x.get("webTitle"),
             "url": x.get("webUrl"), "texto": (x.get("fields") or {}).get("bodyText", "")}
            for x in res]


def nyt(session, terminos: list[str], desde: date, hasta: date, n: int = 5) -> list[dict]:
    global _ultimo_nyt
    key = env("NYT_API_KEY")
    if not key:
        return []
    espera = 12.5 - (time.time() - _ultimo_nyt)  # máximo 5 peticiones por minuto
    if espera > 0:
        time.sleep(espera)
    params = {"q": " ".join(terminos), "begin_date": desde.strftime("%Y%m%d"),
              "end_date": hasta.strftime("%Y%m%d"), "sort": "relevance", "api-key": key}
    try:
        r = session.get(NYT, params=params, timeout=60)
        _ultimo_nyt = time.time()
        r.raise_for_status()
        docs = (r.json().get("response") or {}).get("docs") or []
    except Exception as e:  # noqa: BLE001
        log.warning("  NYT falló: %s", e)
        return []
    salida = []
    for d in docs[:n]:
        partes = [d.get("abstract"), d.get("lead_paragraph"), d.get("snippet")]
        texto = "\n".join(dict.fromkeys(p for p in partes if p))
        salida.append({"api": "nyt", "periodico": "The New York Times",
                       "fecha": (d.get("pub_date") or "")[:10],
                       "titulo": (d.get("headline") or {}).get("main"),
                       "url": d.get("web_url"), "texto": texto})
    return salida


def buscar(session, terminos: list[str], desde: date, hasta: date, n: int = 5) -> list[dict]:
    """Busca en todas las hemerotecas disponibles para ese periodo."""
    res = []
    for fn in (chronicling_america, guardian, nyt):
        res += fn(session, terminos, desde, hasta, n)
    return res
