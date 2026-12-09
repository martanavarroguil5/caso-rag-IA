"""Contrasta las fechas de data/fechas_clave.json con varias fuentes independientes.

Para cada fecha busca evidencias en:
  1. Wikipedia en inglés (y en español si hay artículo): ¿aparece esa fecha en el artículo?
  2. Prensa de la época (Chronicling America hasta 1963, The Guardian desde 1999, NYT
     si tienes clave): ¿hay noticias con las palabras clave en los días siguientes?
  3. Verificaciones manuales que hayáis anotado en "verificacion_manual".

Estados resultantes:
  verificada     -> confirmada por al menos 2 TIPOS de fuente distintos
                    (enciclopedia + prensa, enciclopedia + manual...)
  parcial        -> solo un tipo de fuente la confirma
  sin_confirmar  -> ninguna fuente la confirma: REVISAR A MANO (puede que la fecha
                    esté mal, o solo que la búsqueda automática no la encuentre)

Genera también un informe en data/processed/informe_fechas.md

Uso:
    python -m src.verify_dates                 # todas
    python -m src.verify_dates --id 1971-08-15_shock-nixon
    python -m src.verify_dates --sin-prensa    # solo Wikipedia (rápido)
"""
from __future__ import annotations

import argparse
import calendar
from datetime import date, datetime, timedelta

from src import prensa
from src.common import (PROCESSED, doc_path, http_session, load_config, load_fechas,
                        load_inventario, log, rel, save_fechas, slugify)
from src.ingest_wikipedia import fetch_article

MESES_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
            "September", "October", "November", "December"]
MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
            "septiembre", "octubre", "noviembre", "diciembre"]


def parse_fecha(f: dict) -> tuple[date, date]:
    """Devuelve (inicio, fin) del periodo que cubre la fecha según su precisión."""
    s, prec = f["fecha"], f.get("precision", "dia")
    if prec == "año":
        y = int(s[:4])
        return date(y, 1, 1), date(y, 12, 31)
    if prec == "mes":
        y, m = int(s[:4]), int(s[5:7])
        return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    ini = date.fromisoformat(s[:10])
    fin = date.fromisoformat(f["fecha_fin"]) if f.get("fecha_fin") else ini
    return ini, fin


def formatos_fecha(f: dict, lang: str) -> list[str]:
    """Formas en que la fecha puede aparecer escrita en un texto."""
    ini, _ = parse_fecha(f)
    prec = f.get("precision", "dia")
    if prec == "año":
        return [str(ini.year)]
    if lang == "es":
        mes = MESES_ES[ini.month - 1]
        if prec == "mes":
            return [f"{mes} de {ini.year}"]
        return [f"{ini.day} de {mes} de {ini.year}", f"{ini.day} de {mes}"]
    mes = MESES_EN[ini.month - 1]
    if prec == "mes":
        return [f"{mes} {ini.year}"]
    return [f"{ini.day} {mes} {ini.year}", f"{mes} {ini.day}, {ini.year}",
            f"{mes} {ini.day} {ini.year}", ini.isoformat()]


def texto_wikipedia(session, titulo: str, lang: str) -> tuple[str, str] | None:
    """Usa la copia descargada si existe; si no, la pide a la API."""
    path = doc_path(f"wikipedia_{lang}", slugify(titulo))
    if path.exists():
        meta = load_inventario().get(rel(path), {})
        return path.read_text(encoding="utf-8"), meta.get("url", "")
    art = fetch_article(session, titulo, lang)
    return (art["text"], art["url"]) if art else None


def comprobar_wikipedia(session, f: dict) -> list[dict]:
    evidencias = []
    for lang in ("en", "es"):
        titulo = f.get(f"wikipedia_{lang}")
        if not titulo:
            continue
        try:
            res = texto_wikipedia(session, titulo, lang)
        except Exception as e:  # noqa: BLE001
            log.warning("  Wikipedia %s falló: %s", lang, e)
            continue
        if not res:
            evidencias.append({"fuente": f"Wikipedia {lang}: {titulo}", "tipo": "enciclopedia",
                               "confirma": False, "detalle": "artículo no encontrado"})
            continue
        texto, url = res
        encontrados = [p for p in formatos_fecha(f, lang) if p.lower() in texto.lower()]
        detalle = ""
        if encontrados:
            i = texto.lower().find(encontrados[0].lower())
            detalle = "…" + " ".join(texto[max(0, i - 150): i + 150].split()) + "…"
        evidencias.append({"fuente": f"Wikipedia {lang}: {titulo}", "tipo": "enciclopedia",
                           "url": url, "confirma": bool(encontrados),
                           "detalle": detalle or "la fecha no aparece escrita en el artículo"})
    return evidencias


def comprobar_prensa(session, f: dict, ventana: int) -> list[dict]:
    terminos = f.get("prensa_busqueda") or []
    if not terminos:
        return []
    ini, fin = parse_fecha(f)
    if f.get("precision", "dia") == "dia":
        fin = fin + timedelta(days=ventana)  # las noticias salen al día siguiente
    articulos = prensa.buscar(session, terminos, ini, fin, n=5)
    relevantes = [a for a in articulos if prensa.contiene_todos(
        (a.get("titulo") or "") + " " + (a.get("texto") or ""), terminos)]
    if not articulos:
        return [{"fuente": "prensa", "tipo": "prensa", "confirma": False,
                 "detalle": f"sin resultados entre {ini} y {fin} (o sin API para ese periodo)"}]
    ev = [{"fuente": f"{a['periodico']} ({a.get('fecha')})", "tipo": "prensa",
           "url": a.get("url"), "confirma": True,
           "detalle": (a.get("titulo") or "")[:200]} for a in relevantes[:3]]
    if not ev:
        ev = [{"fuente": "prensa", "tipo": "prensa", "confirma": False,
               "detalle": f"{len(articulos)} noticias en esas fechas, pero sin todas las palabras clave"}]
    return ev


def estado(evidencias: list[dict]) -> str:
    tipos = {e["tipo"] for e in evidencias if e.get("confirma")}
    if len(tipos) >= 2:
        return "verificada"
    if tipos:
        return "parcial"
    return "sin_confirmar"


def informe(data: dict) -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    lineas = ["# Informe de verificación de fechas clave", "",
              f"Generado: {datetime.now():%Y-%m-%d %H:%M}", ""]
    conteo: dict[str, int] = {}
    for f in data["fechas"]:
        e = f.get("verificacion", {}).get("estado", "pendiente")
        conteo[e] = conteo.get(e, 0) + 1
    lineas += [f"- **{k}**: {v}" for k, v in sorted(conteo.items())] + [""]
    for est in ("sin_confirmar", "parcial", "verificada", "pendiente"):
        grupo = [f for f in data["fechas"] if f.get("verificacion", {}).get("estado", "pendiente") == est]
        if not grupo:
            continue
        lineas += [f"## {est} ({len(grupo)})", ""]
        for f in grupo:
            lineas.append(f"### {f['fecha']} — {f['titulo']}")
            for ev in f.get("verificacion", {}).get("evidencias", []):
                marca = "✅" if ev.get("confirma") else "❌"
                url = f" ({ev['url']})" if ev.get("url") else ""
                lineas.append(f"- {marca} {ev['fuente']}{url}: {ev.get('detalle', '')}")
            lineas.append("")
    (PROCESSED / "informe_fechas.md").write_text("\n".join(lineas), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", help="verificar solo esta fecha")
    ap.add_argument("--sin-prensa", action="store_true", help="no consultar hemerotecas")
    args = ap.parse_args()

    ventana = load_config()["prensa"]["ventana_dias"]
    data = load_fechas()
    session = http_session()

    for f in data["fechas"]:
        if args.id and f["id"] != args.id:
            continue
        log.info("%s  %s", f["fecha"], f["titulo"])
        evidencias = comprobar_wikipedia(session, f)
        if not args.sin_prensa:
            evidencias += comprobar_prensa(session, f, ventana)
        for m in f.get("verificacion_manual") or []:
            evidencias.append({"fuente": m.get("fuente", "manual"), "tipo": "manual",
                               "url": m.get("url"), "confirma": True, "detalle": m.get("nota", "")})
        f["verificacion"] = {"estado": estado(evidencias),
                             "fecha_comprobacion": datetime.now().isoformat(timespec="seconds"),
                             "evidencias": evidencias}
        log.info("  -> %s", f["verificacion"]["estado"])
        save_fechas(data)  # guarda tras cada fecha por si se interrumpe

    informe(data)
    log.info("Informe: data/processed/informe_fechas.md")


if __name__ == "__main__":
    main()
