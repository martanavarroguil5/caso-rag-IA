"""Construye TODO el sistema con un solo comando y deja un informe de diagnóstico.

Uso (en la carpeta del proyecto, con el entorno activado):
    python -m src.pipeline                    # todo, incluida la prensa
    python -m src.pipeline --sin-prensa       # más rápido (la prensa tarda por los límites del NYT)
    python -m src.pipeline --desde chunk      # retomar desde un paso
    python -m src.pipeline --solo download_series load_series
    python -m src.pipeline --evaluar          # al final, ejecuta la batería de preguntas (necesita el LLM)

Cada paso se ejecuta aunque falle uno anterior opcional. Al terminar se generan:
    logs/pipeline_AAAAMMDD_HHMM.log      salida completa
    entregables/diagnostico.md           resumen para revisar (y para pasárselo a Claude)
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime

from src.common import LOGS, ROOT, SOURCES, load_yaml

# (nombre, módulo, argumentos, obligatorio)
PASOS = [
    ("ingest_wikipedia", "src.ingest_wikipedia", [], True),
    ("ingest_web", "src.ingest_web", [], False),
    ("ingest_pdfs", "src.ingest_pdfs", [], False),
    ("ingest_videos", "src.ingest_videos", [], False),
    ("download_series", "src.download_series", [], True),
    ("load_series", "src.load_series", [], True),
    ("verify_dates", "src.verify_dates", [], False),
    ("ingest_newspapers", "src.ingest_newspapers", [], False),
    ("chunk", "src.chunk", [], True),
    ("build_index", "src.build_index", [], True),
    ("hechos", "src.hechos", ["todo"], False),
    ("inventario", "src.inventario", [], False),
    ("evaluate", "src.evaluate", [], False),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", choices=[p[0] for p in PASOS])
    ap.add_argument("--solo", nargs="*", choices=[p[0] for p in PASOS])
    ap.add_argument("--sin-prensa", action="store_true")
    ap.add_argument("--evaluar", action="store_true")
    args = ap.parse_args()

    pasos = PASOS
    if args.desde:
        pasos = pasos[[p[0] for p in pasos].index(args.desde):]
    if args.solo:
        pasos = [p for p in pasos if p[0] in args.solo]
    if not args.evaluar and not (args.solo and "evaluate" in args.solo):
        pasos = [p for p in pasos if p[0] != "evaluate"]
    if args.sin_prensa:
        pasos = [p for p in pasos if p[0] != "ingest_newspapers"]
        pasos = [(n, m, (a + ["--sin-prensa"]) if n == "verify_dates" else a, o) for n, m, a, o in pasos]
    if not (load_yaml(SOURCES / "videos.yaml").get("videos")):
        pasos = [p for p in pasos if p[0] != "ingest_videos"]

    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / f"pipeline_{datetime.now():%Y%m%d_%H%M}.log"
    resultados = []
    with open(log_path, "w", encoding="utf-8") as log:
        for nombre, modulo, argumentos, obligatorio in pasos:
            cab = f"\n{'=' * 80}\n▶ {nombre}  ({datetime.now():%H:%M:%S})\n{'=' * 80}\n"
            print(cab, end="", flush=True)
            log.write(cab)
            t0 = time.perf_counter()
            entorno = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}  # Windows: ✓, ñ, tildes
            proc = subprocess.Popen([sys.executable, "-m", modulo, *argumentos], cwd=ROOT, env=entorno,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8", errors="replace")
            for linea in proc.stdout:
                print(linea, end="", flush=True)
                log.write(linea)
            codigo = proc.wait()
            seg = time.perf_counter() - t0
            resultados.append((nombre, codigo, seg, obligatorio))
            estado = "OK" if codigo == 0 else ("ERROR" if obligatorio else "error (opcional)")
            log.write(f"\n◀ {nombre}: {estado} en {seg:.0f} s\n")
            print(f"◀ {nombre}: {estado} en {seg:.0f} s", flush=True)
        log.write("\nRESUMEN\n" + "\n".join(f"{n}: código {c}, {s:.0f} s" for n, c, s, _ in resultados))

    from src.diagnostico import generar
    diag = generar(log_path, resultados)
    print("\n" + "=" * 80)
    for nombre, codigo, seg, obligatorio in resultados:
        print(f"  {'✓' if codigo == 0 else '✗'} {nombre:<20} {seg:6.0f} s" + ("" if codigo == 0 else "   ← revisar"))
    print(f"\nLog completo: {log_path}\nDiagnóstico: {diag}")
    if any(c != 0 and o for _, c, _, o in resultados):
        sys.exit(1)


if __name__ == "__main__":
    main()
