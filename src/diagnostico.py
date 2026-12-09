"""Resumen del estado del sistema: qué se descargó, qué falló y qué falta.

Genera entregables/diagnostico.md. Lo ejecuta src.pipeline al final, o a mano:
    python -m src.diagnostico
"""
from __future__ import annotations

import json
import platform
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from importlib import metadata
from pathlib import Path

from src.common import DB_PATH, FECHAS_JSON, LOGS, PROCESSED, ROOT, SOURCES, load_inventario, load_yaml

PAQUETES = ["chromadb", "sentence-transformers", "torch", "rank-bm25", "pypdf", "openpyxl", "streamlit",
            "youtube-transcript-api", "yt-dlp", "requests", "pandas", "numpy"]
RE_PROBLEMA = re.compile(r"WARNING|ERROR|Traceback|✗|Error|No encontrados|Fallos|falló", re.I)


def version(p: str) -> str:
    try:
        return metadata.version(p)
    except metadata.PackageNotFoundError:
        return "no instalado"


def problemas_del_log(log_path: Path, maximo: int = 300) -> list[str]:
    if not log_path or not log_path.exists():
        return []
    lineas = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    salida, seguir = [], 0
    for linea in lineas:
        if linea.startswith("▶ "):
            salida.append(f"\n{linea}")
            seguir = 0
        elif RE_PROBLEMA.search(linea):
            salida.append(linea)
            seguir = 25 if ("Traceback" in linea or linea.rstrip().endswith(":")) else 0
        elif seguir and (linea.startswith(" ") or linea.startswith("\t") or seguir > 0):
            salida.append(linea)
            seguir -= 1
    return salida[:maximo]


def generar(log_path: Path | None = None, resultados: list | None = None) -> Path:
    if log_path is None:
        logs = sorted(LOGS.glob("pipeline_*.log"))
        log_path = logs[-1] if logs else None
    L = [f"# Diagnóstico del sistema · {datetime.now():%Y-%m-%d %H:%M}", "",
         f"- Python {sys.version.split()[0]} · {platform.system()} {platform.release()} · {platform.machine()}",
         "- Paquetes: " + ", ".join(f"{p} {version(p)}" for p in PAQUETES)]
    try:
        import torch
        L.append(f"- GPU (CUDA): {'sí' if torch.cuda.is_available() else 'no'}")
    except ImportError:
        pass
    cfg_llm = load_yaml(ROOT / "config.yaml").get("llm", {})
    L.append(f"- LLM configurado: {cfg_llm.get('proveedor')}:{cfg_llm.get('modelo')}")

    if resultados:
        L += ["", "## Pasos", "", "| Paso | Resultado | Segundos |", "|---|---|---|"]
        L += [f"| {n} | {'OK' if c == 0 else ('ERROR' if o else 'error (opcional)')} | {s:.0f} |"
              for n, c, s, o in resultados]

    # ------------------------------------------------ corpus documental
    inv = load_inventario()
    docs = {k: v for k, v in inv.items() if not str(v.get("tipo_fuente", "")).startswith("serie/")}
    L += ["", "## Corpus documental", "", f"- Archivos registrados: {len(docs)}"]
    por_tipo = Counter(v.get("tipo_fuente", "?") for v in docs.values())
    tam = Counter()
    for k, v in docs.items():
        p = ROOT / k
        if p.exists():
            tam[v.get("tipo_fuente", "?")] += p.stat().st_size
    L += [f"  - {t}: {n} archivos, {tam[t] / 1e6:.1f} MB" for t, n in por_tipo.most_common()]
    sin_url = [k for k, v in docs.items() if not v.get("url")]
    if sin_url:
        L.append(f"- ⚠ Sin URL de origen ({len(sin_url)}): " + ", ".join(sin_url[:15]))
    wiki_cfg = load_yaml(SOURCES / "wikipedia.yaml")
    pedidos = sum(len(b.get("articulos") or []) for b in wiki_cfg.values())
    obtenidos = sum(n for t, n in por_tipo.items() if t.startswith("wikipedia"))
    L.append(f"- Wikipedia: {obtenidos} artículos descargados de {pedidos} listados")

    chunks = PROCESSED / "chunks.jsonl"
    if chunks.exists():
        n = sum(1 for _ in open(chunks, encoding="utf-8"))
        L.append(f"- Fragmentos indexables: {n}")
    try:
        import chromadb
        cfg = load_yaml(ROOT / "config.yaml")["indice"]
        col = chromadb.PersistentClient(path=str(ROOT / cfg["carpeta_chroma"])).get_collection(cfg["coleccion"])
        L.append(f"- Fragmentos en Chroma: {col.count()}")
    except Exception as e:  # noqa: BLE001
        L.append(f"- Chroma: no disponible ({type(e).__name__})")

    # ------------------------------------------------ series
    L += ["", "## Series estadísticas", ""]
    cat = load_yaml(SOURCES / "series.yaml")
    if DB_PATH.exists():
        con = sqlite3.connect(DB_PATH)
        filas = {r[0]: r for r in con.execute(
            "SELECT serie_id, COUNT(*), COUNT(DISTINCT ambito_id), MIN(periodo), MAX(periodo) FROM observaciones GROUP BY serie_id")}
        L += ["| Serie | Observaciones | Ámbitos | Periodo |", "|---|---|---|---|"]
        for s in cat["series"]:
            r = filas.get(s["id"])
            L.append(f"| {s['id']} | {r[1] if r else '⚠ 0'} | {r[2] if r else ''} | {f'{r[3]}–{r[4]}' if r else ''} |")
        manuales = [k for k in filas if k.startswith("manual_")]
        if manuales:
            L.append(f"\nSeries manuales: {len(manuales)}")
        for clave in ("ESP", "EA20", "EMU", "WLD", "USA", "ECS", "EAS"):
            ok = con.execute("SELECT COUNT(*) FROM observaciones WHERE ambito_id=?", (clave,)).fetchone()[0]
            L.append(f"- Ámbito {clave}: {ok} observaciones")
    else:
        L.append("⚠ No existe data/economia.db")

    # ------------------------------------------------ fechas y hechos
    if FECHAS_JSON.exists():
        fechas = json.loads(FECHAS_JSON.read_text(encoding="utf-8"))["fechas"]
        est = Counter(f.get("verificacion", {}).get("estado", "pendiente") for f in fechas)
        L += ["", "## Fechas clave", "", ", ".join(f"{k}: {v}" for k, v in est.most_common())]
        sin = [f"{f['fecha']} {f['titulo']}" for f in fechas if f.get("verificacion", {}).get("estado") == "sin_confirmar"]
        L += [f"- sin confirmar: {x}" for x in sin[:40]]
    grupos_path = ROOT / "data" / "hechos" / "grupos.json"
    if grupos_path.exists():
        g = json.loads(grupos_path.read_text(encoding="utf-8"))
        est = Counter(x["estado"] for x in g["grupos"])
        L += ["", "## Hechos contrastados", "",
              f"- Hechos: {g.get('n_hechos')} (fechados {g.get('n_hechos_fechados')}) · grupos: {len(g['grupos'])}",
              "- " + ", ".join(f"{k}: {v}" for k, v in est.most_common())]
        for x in [x for x in g["grupos"] if x["estado"] == "consenso"][:5]:
            L.append(f"  - consenso {x['fecha']} ({', '.join(x['fuentes'])}): «{x['resumen'][:150]}»")
        for x in [x for x in g["grupos"] if x["estado"] == "discrepancia"][:10]:
            L.append(f"  - discrepancia {x['fecha']}: " + " | ".join(f"[{c['fuente']}] {c['cita'][:120]}" for c in x["citas"][:3]))

    # ------------------------------------------------ evaluación
    evals = sorted((ROOT / "eval").glob("resultados_*.xlsx"))
    if evals:
        from openpyxl import load_workbook
        ws = load_workbook(evals[-1], read_only=True).active
        filas = list(ws.iter_rows(values_only=True))
        cab, datos = filas[0], filas[1:]
        i_ok, i_lat, i_rec = cab.index("Abstención correcta"), cab.index("Latencia total (s)"), cab.index("Recall fuentes esperadas")
        lat = [r[i_lat] for r in datos if isinstance(r[i_lat], (int, float))]
        rec = [r[i_rec] for r in datos if isinstance(r[i_rec], (int, float))]
        L += ["", f"## Evaluación ({evals[-1].name})", "",
              f"- Abstención correcta: {sum(1 for r in datos if r[i_ok] == 'Sí')}/{len(datos)}",
              f"- Recall medio de fuentes esperadas: {sum(rec) / len(rec):.2f}" if rec else "- Recall: -",
              f"- Latencia media: {sum(lat) / len(lat):.1f} s" if lat else "- Latencia: -"]
        L += [f"  - {r[0]}: abstención {r[cab.index('Abstención')]} ({r[i_ok]}), recall {r[i_rec]}" for r in datos]

    # ------------------------------------------------ problemas
    problemas = problemas_del_log(log_path) if log_path else []
    if problemas:
        L += ["", "## Avisos y errores del log", "", "```", *problemas, "```"]

    salida = ROOT / "entregables" / "diagnostico.md"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text("\n".join(L) + "\n", encoding="utf-8")
    return salida


if __name__ == "__main__":
    print(generar())
