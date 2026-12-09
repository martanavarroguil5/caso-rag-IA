"""Utilidades compartidas: rutas, configuración, HTTP, documentos e inventario de fuentes.

Formatos (anexo 1 del enunciado):
  - Los textos descargados (Wikipedia, ensayos web, prensa, transcripciones) se guardan
    como TXT en data/documentos/<tipo>/<slug>.txt
  - Los PDF se guardan tal cual en data/documentos/pdf/ y se leen página a página.
  - Las series se descargan como CSV/XLSX/JSON en data/series/descargas/ y se cargan en SQLite.

Cada archivo descargado queda registrado en data/inventario_fuentes.json con su URL de
origen, la fecha de descarga, el tipo de fuente y el idioma. Ese inventario es la base de la
trazabilidad: cada fragmento recuperado apunta a un archivo y el archivo a su origen.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DOCS = DATA / "documentos"
SERIES_DIR = DATA / "series"
DESCARGAS = SERIES_DIR / "descargas"
PROCESSED = DATA / "processed"
SOURCES = ROOT / "sources"
LOGS = ROOT / "logs"
FECHAS_JSON = DATA / "fechas_clave.json"
INVENTARIO = DATA / "inventario_fuentes.json"
DB_PATH = DATA / "economia.db"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger("rag")


# ---------------------------------------------------------------- configuración

def dtype_modelo():
    """Precisión con la que cargar los modelos locales (embeddings y reranker).

    Los pesos de Qwen3 vienen en bfloat16. En CPUs sin soporte nativo de bfloat16 (p. ej. un i5
    de 11.ª generación) esa precisión se emula y el cálculo es muchísimo más lento: en CPU se fuerza
    float32. En GPU NVIDIA, float16 (más rápido; vectores prácticamente idénticos)."""
    import torch
    return torch.float16 if torch.cuda.is_available() else torch.float32


def modelo_embeddings(nombre: str):
    """SentenceTransformer con la precisión adecuada al equipo (ver dtype_modelo)."""
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(nombre, model_kwargs={"dtype": dtype_modelo()})


def load_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
    except ImportError:
        pass


def env(name: str) -> str | None:
    load_env()
    return os.getenv(name) or None


def load_config() -> dict[str, Any]:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_yaml(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- HTTP (solo ingesta)

def http_session() -> requests.Session:
    """Sesión HTTP para DESCARGAR fuentes. La aplicación de consulta nunca la usa."""
    contacto = load_config().get("contacto", "sin-contacto")
    s = requests.Session()
    s.headers["User-Agent"] = f"RAG-HistoriaEconomica/1.0 (proyecto academico UAX; {contacto})"
    return s


def get_json(session: requests.Session, url: str, params: dict | None = None,
             retries: int = 3, pause: float = 2.0) -> Any:
    last_err: Exception | None = None
    for intento in range(1, retries + 1):
        try:
            r = session.get(url, params=params, timeout=90)
            if r.status_code == 429:
                time.sleep(pause * intento * 3)
                continue
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(pause * intento)
    raise RuntimeError(f"Fallo al pedir {url}: {last_err}")


def slugify(text: str, max_len: int = 80) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:max_len] or "sin-titulo"


# ---------------------------------------------------------------- inventario de fuentes

def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def load_inventario() -> dict[str, dict]:
    if INVENTARIO.exists():
        return json.loads(INVENTARIO.read_text(encoding="utf-8"))
    return {}


def save_inventario(inv: dict[str, dict]) -> None:
    INVENTARIO.parent.mkdir(parents=True, exist_ok=True)
    INVENTARIO.write_text(json.dumps(dict(sorted(inv.items())), ensure_ascii=False, indent=1),
                          encoding="utf-8")


def register_file(path: Path, meta: dict[str, Any]) -> None:
    """Registra (o actualiza) un archivo en el inventario de fuentes."""
    inv = load_inventario()
    clave = rel(path)
    entrada = {**inv.get(clave, {}), **{k: v for k, v in meta.items() if v is not None}}
    entrada.setdefault("fecha_descarga", ahora())
    entrada["formato"] = path.suffix.lstrip(".").lower()
    inv[clave] = entrada
    save_inventario(inv)


# ---------------------------------------------------------------- documentos de texto

def doc_path(tipo: str, slug: str) -> Path:
    return DOCS / tipo / f"{slug}.txt"


def save_doc(tipo: str, doc: dict[str, Any], slug: str | None = None) -> Path:
    """Guarda un texto descargado como TXT y lo registra en el inventario.

    doc necesita: title, text, lang; y debería llevar url. El resto de claves se guardan
    como metadatos en el inventario (autor, organismo, fecha de publicación...).
    """
    for campo in ("title", "text", "lang"):
        if not doc.get(campo):
            raise ValueError(f"Documento sin '{campo}': {doc.get('title')}")
    path = doc_path(tipo, slug or slugify(doc["title"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(doc["text"].strip() + "\n", encoding="utf-8")
    meta = {k: v for k, v in doc.items() if k != "text"}
    meta["tipo_fuente"] = tipo
    meta["fecha_descarga"] = ahora()
    register_file(path, meta)
    return path


def iter_documentos() -> Iterator[tuple[Path, dict]]:
    """Recorre todos los TXT/MD/PDF de data/documentos con sus metadatos de inventario."""
    inv = load_inventario()
    for path in sorted(DOCS.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".txt", ".md", ".pdf"):
            continue
        meta = inv.get(rel(path))
        if meta is None:
            log.warning("Sin entrada en el inventario (añade URL y fecha): %s", rel(path))
            meta = {"title": path.stem, "lang": "es", "tipo_fuente": path.parent.name}
        yield path, meta


# ---------------------------------------------------------------- fechas clave

def load_fechas() -> dict[str, Any]:
    with open(FECHAS_JSON, encoding="utf-8") as f:
        return json.load(f)


def save_fechas(data: dict[str, Any]) -> None:
    with open(FECHAS_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
