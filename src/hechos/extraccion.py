"""Paso 1: extracción de hechos atómicos de cada fragmento del corpus.

Un HECHO es una frase literal de una fuente que contiene al menos una fecha o una cifra,
con todo lo necesario para citarla y contrastarla:

  {"hecho_id": "a1b2c3d4e5f6",            # sha1(archivo + cita)
   "cita": "On 15 August 1971 the United States terminated convertibility...",  # LITERAL
   "archivo": "data/documentos/...", "ubicacion": "sección «Collapse»", "url": "...",
   "title": "...", "editor": "...", "lang": "en", "tipo_fuente": "wikipedia_en",
   "chunk_ids": ["...#3", "...#4"],         # fragmentos indexados que contienen la frase
   "fecha": "1971-08-15", "precision": "dia",           # fecha principal (la más precisa)
   "fechas": [{"iso": "1971-08-15", "precision": "dia", "texto": "15 August 1971"}],
   "cifras": [{"valor": 25.0, "unidad": "porcentaje", "texto": "25 percent"}],
   "entidades": ["United States"], "extractor": "reglas_v1"}

Extractores:
  - "reglas" (por defecto): expresiones regulares para fechas y cifras en inglés y español,
    entidades por mayúsculas (o spaCy si está instalado y activado en config.yaml).
    Rápido, sin coste, sin LLM. Limitación: la "frase" es el hecho; no separa dos hechos
    de una misma frase ni entiende negaciones.
  - "llm": PREPARADO PERO DESACTIVADO hasta confirmar con el profesor que el único LLM del
    sistema puede usarse también en la ingesta (ver extraer_llm()).
"""
from __future__ import annotations

import hashlib
import json
import re

from src.common import PROCESSED, load_config, log
from src.hechos import HECHOS_JSONL, escribir_jsonl

MESES_EN = ["january", "february", "march", "april", "may", "june", "july", "august",
            "september", "october", "november", "december"]
ABR_EN = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
          "sept": 9, "oct": 10, "nov": 11, "dec": 12}
MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
            "septiembre", "octubre", "noviembre", "diciembre"]
MES_NUM = {**{m: i + 1 for i, m in enumerate(MESES_EN)}, **ABR_EN,
           **{m: i + 1 for i, m in enumerate(MESES_ES)}, "setiembre": 9}
MES_RE = "|".join(sorted(MES_NUM, key=len, reverse=True))
ANIO = r"(19\d{2}|20[0-3]\d)"

PATRONES_FECHA = [  # (regex, precisión, función -> (año, mes, día))
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th|º)?\s+(?:de\s+)?({MES_RE})\.?,?\s+(?:de\s+|del\s+|of\s+)?{ANIO}\b", re.I),
     "dia", lambda m: (m[3], m[2], m[1])),
    (re.compile(rf"\b({MES_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+{ANIO}\b", re.I),
     "dia", lambda m: (m[3], m[1], m[2])),
    (re.compile(rf"\b({MES_RE})\.?,?\s+(?:de\s+|del\s+|of\s+)?{ANIO}\b", re.I),
     "mes", lambda m: (m[2], m[1], None)),
    (re.compile(rf"(?<![\d.,])\b{ANIO}\b(?!s\b|['’]s\b|[.,]\d)"), "año", lambda m: (m[1], None, None)),
]

MULT = {"trillion": 1e12, "billion": 1e9, "bn": 1e9, "million": 1e6, "mn": 1e6, "m": 1e6,
        "billones": 1e12, "mil millones": 1e9, "millones": 1e6, "millón": 1e6}
MONEDA = {"$": "USD", "us$": "USD", "dollars": "USD", "dólares": "USD", "us dollars": "USD",
          "€": "EUR", "euros": "EUR", "£": "GBP", "pounds": "GBP", "libras": "GBP",
          "¥": "JPY", "yen": "JPY", "marks": "DEM", "marcos": "DEM", "pesetas": "ESP"}
NUM = r"[-−]?\d+(?:[.,]\d+)*"
PATRONES_CIFRA = [
    (re.compile(rf"(?<![\w.]){NUM}\s?(?:%|percent\b|per cent\b|por ciento\b|por 100\b)", re.I), "porcentaje"),
    (re.compile(rf"(?<![\w.]){NUM}\s(?:percentage points|puntos porcentuales|p\.\s?p\.)", re.I), "puntos_porcentuales"),
    (re.compile(rf"(?:US\$|\$|€|£|¥)\s?{NUM}(?:\s?(?:trillion|billion|bn|million|mn|m)\b)?", re.I), "moneda"),
    (re.compile(rf"(?<![\w.]){NUM}\s(?:trillion|billion|million|billones|mil millones|millones)\s(?:of\s|de\s)?"
                r"(?:US dollars|dollars|euros|pounds|marks|yen|pesetas|dólares|libras|marcos)", re.I), "moneda"),
]

ABREVIATURAS = ["U.S.", "U.K.", "U.N.", "E.U.", "EE. UU.", "EE.UU.", "Mr.", "Mrs.", "Dr.", "St.", "No.",
                "vs.", "e.g.", "i.e.", "etc.", "approx.", "Inc.", "Ltd.", "Co.", "Corp.", "Jr.", "Sr.",
                "Jan.", "Feb.", "Mar.", "Apr.", "Jun.", "Jul.", "Aug.", "Sep.", "Sept.", "Oct.", "Nov.", "Dec.",
                "p. ej.", "aprox.", "núm."]
NO_ENTIDAD = {"the", "in", "on", "at", "after", "during", "however", "this", "these", "that", "it", "by", "from",
              "as", "while", "although", "since", "when", "with", "for", "but", "and", "a", "an", "its", "his",
              "el", "la", "los", "las", "en", "tras", "durante", "sin", "embargo", "este", "esta", "con", "por",
              "para", "desde", "cuando", "aunque", "un", "una", "su", "sus", "de", "del", "y"} | set(MES_NUM)
RE_ENTIDAD = re.compile(r"(?:[A-ZÁÉÍÓÚÑ][\w'’\-]+|[A-Z]{2,})(?:\s+(?:of|de|del|la|the|and|y|for|&)?\s*"
                        r"(?:[A-ZÁÉÍÓÚÑ][\w'’\-]+|[A-Z]{2,}))*")


def frases(texto: str) -> list[str]:
    """Parte en frases protegiendo abreviaturas habituales (U.S., Mr., Jan.)."""
    marca = "⁣"
    for a in ABREVIATURAS:
        texto = texto.replace(a, a.replace(".", marca))
    partes = re.split(r"(?<=[.!?])\s+(?=[\"“(¿¡]?[A-ZÁÉÍÓÚÑ0-9])", texto)
    salida = []
    for p in partes:
        for linea in p.split("\n"):  # títulos y líneas sueltas
            linea = linea.replace(marca, ".").strip()
            if linea and not linea.startswith("#"):
                salida.append(linea)
    return salida


def numero(txt: str, lang: str) -> float | None:
    t = txt.replace("−", "-").replace(" ", "")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        t = t.replace(",", "") if (lang == "en" and re.fullmatch(r"-?\d{1,3}(,\d{3})+", t)) else t.replace(",", ".")
    elif "." in t and lang == "es" and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def extraer_fechas(frase: str) -> list[dict]:
    usados, salida = [], []
    for regex, precision, partes in PATRONES_FECHA:
        for m in regex.finditer(frase):
            if any(a < m.end() and m.start() < b for a, b in usados):
                continue
            anio, mes, dia = partes(m)
            mes_n = MES_NUM.get(str(mes).lower().rstrip(".")) if mes else None
            if mes and not mes_n:
                continue
            if dia and not 1 <= int(dia) <= 31:
                continue
            iso = f"{anio}" + (f"-{mes_n:02d}" if mes_n else "") + (f"-{int(dia):02d}" if dia else "")
            usados.append((m.start(), m.end()))
            salida.append({"iso": iso, "precision": precision, "texto": m.group(0), "pos": m.start()})
    return sorted(salida, key=lambda f: f["pos"])


def extraer_cifras(frase: str, lang: str) -> list[dict]:
    salida, usados = [], []
    for regex, unidad in PATRONES_CIFRA:
        for m in regex.finditer(frase):
            if any(a < m.end() and m.start() < b for a, b in usados):
                continue
            txt = m.group(0)
            n = re.search(NUM, txt)
            valor = numero(n.group(0), lang) if n else None
            if valor is None:
                continue
            u = unidad
            if unidad == "moneda":
                bajo = txt.lower()
                for k, mult in sorted(MULT.items(), key=lambda kv: -len(kv[0])):
                    if re.search(rf"\b{re.escape(k)}\b", bajo):
                        valor *= mult
                        break
                simbolo = next((cod for k, cod in MONEDA.items() if k in bajo), "?")
                u = f"moneda:{simbolo}"
            usados.append((m.start(), m.end()))
            salida.append({"valor": valor, "unidad": u, "texto": txt})
    return salida


def extraer_entidades(frase: str) -> list[str]:
    ents = []
    for m in RE_ENTIDAD.finditer(frase):
        palabras = m.group(0).split()
        if m.start() == 0 and len(palabras) == 1 and not palabras[0].isupper():
            continue  # palabra inicial de frase con mayúscula (no es entidad)
        while palabras and palabras[0].lower() in NO_ENTIDAD:
            palabras.pop(0)
        e = " ".join(palabras)
        if len(e) >= 3 and e.lower() not in NO_ENTIDAD and not e.isdigit():
            ents.append(e)
    return list(dict.fromkeys(ents))


def extraer_reglas(chunk: dict) -> list[dict]:
    m = chunk["metadata"]
    lang = m.get("lang", "en")
    hechos = []
    for frase in frases(chunk["text"]):
        if not 25 <= len(frase) <= 600:
            continue
        fechas = extraer_fechas(frase)
        cifras = extraer_cifras(frase, lang)
        if not fechas and not cifras:
            continue
        principal = next((f for p in ("dia", "mes", "año") for f in fechas if f["precision"] == p), None)
        hechos.append({
            "hecho_id": hashlib.sha1(f"{m['archivo']}|{frase}".encode()).hexdigest()[:12],
            "cita": frase, "archivo": m["archivo"], "ubicacion": m.get("ubicacion", ""),
            "url": m.get("url", ""), "title": m.get("title", ""), "editor": m.get("editor", ""),
            "lang": lang, "tipo_fuente": m.get("tipo_fuente", ""), "chunk_ids": [chunk["id"]],
            "fecha": principal["iso"] if principal else None,
            "precision": principal["precision"] if principal else None,
            "fechas": [{k: v for k, v in f.items() if k != "pos"} for f in fechas],
            "cifras": cifras, "entidades": extraer_entidades(frase), "extractor": "reglas_v1"})
    return hechos


def extraer_llm(chunk: dict) -> list[dict]:
    """PENDIENTE DE AUTORIZACIÓN: extracción con el único LLM del sistema.

    Antes de activarlo, confirmar con el profesor que el enunciado ("un único LLM en todo el
    flujo"; "la API se limitará a interpretar la pregunta y redactar la respuesta") permite
    usarlo en la ingesta. Con un modelo local (Ollama) encaja mejor que con una API.

    Diseño previsto (no implementado a propósito):
      - entrada: el texto del fragmento;
      - salida: lista JSON de {"afirmacion", "cita_literal", "fecha", "precision", "cifras",
        "entidades", "tipo": "hecho|interpretacion"} con el mismo esquema que extraer_reglas;
      - la cita_literal se comprueba después con src.hechos.citas (si no aparece tal cual en
        el archivo, el hecho se descarta), así que el LLM no puede introducir texto inventado;
      - ventaja sobre las reglas: separa varios hechos de una misma frase, distingue hechos de
        interpretaciones y entiende frases sin fecha explícita.
    """
    raise NotImplementedError(
        "El extractor LLM está desactivado hasta confirmar con el profesor que el LLM puede usarse "
        "en la ingesta. Usa hechos.extractor: reglas en config.yaml.")


EXTRACTORES = {"reglas": extraer_reglas, "llm": extraer_llm}


def main() -> None:
    cfg = load_config().get("hechos", {})
    extractor = EXTRACTORES[cfg.get("extractor", "reglas")]
    ruta = PROCESSED / "chunks.jsonl"
    if not ruta.exists():
        raise SystemExit("Falta data/processed/chunks.jsonl: ejecuta antes python -m src.chunk")
    hechos: dict[str, dict] = {}
    n_chunks = 0
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            chunk = json.loads(linea)
            if chunk["metadata"].get("tipo") != "documento":
                continue  # las fechas clave ya son derivadas: no se extraen de nuevo
            n_chunks += 1
            for h in extractor(chunk):
                if h["hecho_id"] in hechos:  # la misma frase en dos fragmentos solapados
                    hechos[h["hecho_id"]]["chunk_ids"] += h["chunk_ids"]
                else:
                    hechos[h["hecho_id"]] = h
    n = escribir_jsonl(HECHOS_JSONL, hechos.values())
    con_fecha = sum(1 for h in hechos.values() if h["fecha"])
    con_cifra = sum(1 for h in hechos.values() if h["cifras"])
    log.info("%d fragmentos -> %d hechos (%d con fecha, %d con cifras) en %s",
             n_chunks, n, con_fecha, con_cifra, HECHOS_JSONL)
