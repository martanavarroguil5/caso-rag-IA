"""Interfaz web en HTML (alternativa visual a Streamlit).

Uso:
    python -m src.web            # abre http://127.0.0.1:8000

Sirve web/ (HTML, CSS y JS sin dependencias externas: funciona sin conexión salvo la llamada al
LLM) y una API mínima:
    GET  /api/info        modelo, umbral y tamaño del corpus
    POST /api/preguntar   {"pregunta": "..."} -> NDJSON en directo: una línea por etapa
                          (plan, búsquedas, fuentes, series, redacción, validación) y al final
                          {"evento": "resultado", ...} con la respuesta, evidencias y series
    POST /api/exportar    exporta las 5 últimas respuestas al Excel de la demo

Escucha solo en 127.0.0.1. Las preguntas se atienden de una en una (el asistente no es
concurrente).
"""
from __future__ import annotations

import json
import queue
import re
import sqlite3
import threading
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from src import series_engine
from src.common import DATA, ROOT, log
from src.orchestrator import Asistente, Respuesta

WEB = ROOT / "web"
_asistente: Asistente | None = None
_carga = threading.Lock()
_turno = threading.Lock()


def asistente() -> Asistente:
    global _asistente
    with _carga:
        if _asistente is None:
            log.info("Cargando modelo de embeddings, índices y base de datos…")
            a = Asistente()
            _ = a.retriever
            _asistente = a
    return _asistente


# ------------------------------------------------------------------ serialización

def _x(periodo: str, anio: int) -> float:
    """Posición en el eje temporal: 2020-Q3 -> 2020,5; 2020-04 -> 2020,25; 2020 -> 2020."""
    if m := re.search(r"[Qq](\d)", periodo):
        return anio + (int(m.group(1)) - 1) / 4
    if m := re.fullmatch(r"\d{4}-(\d{2})", periodo):
        return anio + (int(m.group(1)) - 1) / 12
    return float(anio)


def series_grafico(r: Respuesta) -> list[dict]:
    """Observaciones de las series consultadas (mismo rango que el plan) para dibujarlas."""
    salida = []
    if not any(e.tipo == "serie" for e in r.evidencias):
        return salida
    con = series_engine.conexion()
    for e in r.evidencias:
        if e.tipo != "serie":
            continue
        s = con.execute("SELECT s.unidad, s.frecuencia, f.nombre fuente, i.nombre indicador FROM series s "
                        "JOIN fuentes f USING(fuente_id) JOIN indicadores i USING(indicador_id) WHERE serie_id=?",
                        (e.meta["serie_id"],)).fetchone()
        plan = next((p for p in r.plan.get("series", []) if e.meta["ambito"] in p["ambitos"]), {})
        puntos = [[_x(o["periodo"], o["anio"]), o["valor"], o["periodo"], o["nota"]]
                  for o in con.execute("SELECT periodo, anio, valor, nota FROM observaciones WHERE serie_id=? "
                                       "AND ambito_id=? AND anio BETWEEN ? AND ? ORDER BY anio, subperiodo",
                                       (e.meta["serie_id"], e.meta["ambito"], plan.get("desde") or 1800,
                                        plan.get("hasta") or 2100))]
        if puntos:
            salida.append({"n": e.n, "indicador": s["indicador"], "unidad": s["unidad"], "fuente": s["fuente"],
                           "ambito": e.meta["ambito"], "frecuencia": s["frecuencia"], "puntos": puntos})
    # No se cierra: es la conexión compartida (lru_cache) del motor de series
    return salida


def serializar(r: Respuesta) -> dict:
    citadas = {e.n for e in r.referencias_citadas()}
    evidencias = []
    for e in r.evidencias:
        m = e.meta
        evidencias.append({
            "n": e.n, "tipo": e.tipo, "citada": e.n in citadas, "referencia": e.referencia,
            "titulo": m.get("title") or e.referencia.split(" · ")[0], "editor": m.get("editor"),
            "ubicacion": m.get("ubicacion"), "url": m.get("url") or m.get("url_descarga"),
            "archivo": m.get("archivo"), "similitud": m.get("similitud"), "relevancia": m.get("relevancia"),
            "texto": e.texto[:6000],
        })
    return {"pregunta": r.pregunta, "texto": r.texto, "tipo": r.tipo, "abstencion": r.abstencion,
            "avisos": r.avisos, "latencias": r.latencias, "llm": r.llm, "plan": r.plan,
            "evidencias": evidencias, "series": series_grafico(r), "fecha": r.fecha}


# ------------------------------------------------------------------ rutas

async def inicio(_: Request):
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


def _contar(sql: str) -> int | None:
    try:
        with sqlite3.connect(DATA / "economia.db") as c:
            return c.execute(sql).fetchone()[0]
    except sqlite3.Error:
        return None


async def info(_: Request):
    a = asistente()
    try:
        inventario = json.loads((DATA / "inventario_fuentes.json").read_text(encoding="utf-8"))
        documentos = sum(1 for k in inventario if k.startswith("data/documentos/"))
    except (OSError, ValueError, TypeError):
        documentos = None
    return JSONResponse({
        "llm": a.llm.descripcion, "umbral": a.rcfg["umbral_similitud"],
        "fragmentos": a.retriever.col.count(), "documentos": documentos,
        "series": _contar("SELECT COUNT(*) FROM series"),
        "observaciones": _contar("SELECT COUNT(*) FROM observaciones"),
        "ambitos": _contar("SELECT COUNT(*) FROM ambitos"),
        "reranker": bool((a.cfg.get("reranker") or {}).get("activo")),
    })


_fragmentos_cache: dict = {}


def fragmentos_por_archivo() -> dict[str, int]:
    """Fragmentos de cada archivo en chunks.jsonl (se relee solo si el archivo cambia)."""
    path = DATA / "processed" / "chunks.jsonl"
    try:
        marca = path.stat().st_mtime
    except OSError:
        return {}
    if _fragmentos_cache.get("marca") != marca:
        cuenta: dict[str, int] = {}
        with open(path, encoding="utf-8") as f:
            for linea in f:
                archivo = json.loads(linea)["metadata"].get("archivo", "")
                cuenta[archivo] = cuenta.get(archivo, 0) + 1
        _fragmentos_cache.update(marca=marca, cuenta=cuenta)
    return _fragmentos_cache["cuenta"]


async def fuentes(_: Request):
    """Catálogo de lo incorporado: documentos (con URL y fecha de descarga) y series de SQLite."""
    try:
        inventario = json.loads((DATA / "inventario_fuentes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        inventario = {}
    frags = fragmentos_por_archivo()
    documentos = [{
        "archivo": k, "titulo": v.get("title") or Path(k).stem, "editor": v.get("editor"), "autor": v.get("autor"),
        "tipo": v.get("tipo_fuente"), "lang": v.get("lang"), "url": v.get("url"), "paginas": v.get("paginas"),
        "fecha_publicacion": str(v.get("fecha_publicacion") or "")[:10], "fecha_descarga": (v.get("fecha_descarga") or "")[:10], "fragmentos": frags.get(k, 0),
    } for k, v in inventario.items() if k.startswith("data/documentos/")]
    documentos.sort(key=lambda d: (d["tipo"] or "", (d["titulo"] or "").lower()))
    series = []
    con = series_engine.conexion()
    for s in con.execute(
            "SELECT s.serie_id, i.nombre indicador, f.nombre fuente, f.licencia, s.unidad, s.anio_base, s.frecuencia, "
            "s.codigo_original, s.url_descarga, s.fecha_descarga, COUNT(o.valor) observaciones, "
            "COUNT(DISTINCT o.ambito_id) ambitos, MIN(o.anio) desde, MAX(o.anio) hasta "
            "FROM series s JOIN indicadores i USING(indicador_id) JOIN fuentes f USING(fuente_id) "
            "LEFT JOIN observaciones o USING(serie_id) GROUP BY s.serie_id ORDER BY i.nombre, f.nombre"):
        d = dict(s)
        d["fecha_descarga"] = (d["fecha_descarga"] or "")[:10]
        series.append(d)
    return JSONResponse({"documentos": documentos, "series": series})


async def preguntar(request: Request):
    cuerpo = await request.json()
    pregunta = str(cuerpo.get("pregunta", "")).strip()[:1000]
    if not pregunta:
        return JSONResponse({"error": "Pregunta vacía"}, status_code=400)
    cola: queue.Queue = queue.Queue()

    def trabajar() -> None:
        with _turno:
            try:
                r = asistente().responder(pregunta, progreso=lambda etapa, datos: cola.put(
                    {"evento": etapa, **datos}))
                cola.put({"evento": "resultado", **serializar(r)})
            except Exception as e:  # noqa: BLE001
                log.exception("Error respondiendo")
                cola.put({"evento": "error", "mensaje": f"{type(e).__name__}: {e}"})
            finally:
                cola.put(None)

    threading.Thread(target=trabajar, daemon=True).start()

    def flujo():
        while (msg := cola.get()) is not None:
            yield json.dumps(msg, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(flujo(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


async def exportar(_: Request):
    from src.export_excel import exportar as exp
    try:
        path = exp(5)
    except Exception as e:  # noqa: BLE001
        return JSONResponse({"error": str(e)}, status_code=500)
    return JSONResponse({"ruta": str(path.relative_to(ROOT))})


class SinCache(StaticFiles):
    """El navegador revalida siempre (304 si no cambió): tras editar web/ no se queda con la versión vieja."""

    def file_response(self, *args, **kwargs):
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


app = Starlette(routes=[
    Route("/", inicio),
    Route("/api/info", info),
    Route("/api/fuentes", fuentes),
    Route("/api/preguntar", preguntar, methods=["POST"]),
    Route("/api/exportar", exportar, methods=["POST"]),
    Mount("/static", SinCache(directory=WEB), name="static"),
])


def main() -> None:
    import argparse

    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8000)
    args = ap.parse_args()
    asistente()  # carga antes de abrir el puerto: la primera pregunta no espera
    log.info("Interfaz lista en http://127.0.0.1:%d", args.puerto)
    uvicorn.run(app, host="127.0.0.1", port=args.puerto, log_level="warning")


if __name__ == "__main__":
    main()
