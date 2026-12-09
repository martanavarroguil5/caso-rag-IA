"""Ejecuta la batería de pruebas (eval/preguntas.yaml) y genera un Excel de auditoría.

Métricas automáticas (separando recuperación y respuesta, como pide la guía):
  - Recall de fuentes esperadas: fuentes esperadas encontradas entre las evidencias / esperadas
  - Abstención correcta: en preguntas tipo "abstencion", ¿se abstuvo? En el resto, ¿NO se abstuvo?
  - Nº de avisos de validación (citas inventadas, cifras no encontradas...)
  - Latencia por etapa
Columnas manuales (0-2): corrección, fidelidad y completitud, para que las rellene el equipo.

Uso:
    python -m src.evaluate                # todas
    python -m src.evaluate --ids E4 A1    # algunas
"""
from __future__ import annotations

import argparse
from datetime import datetime

from src.common import ROOT, load_yaml, log
from src.export_excel import escribir
from src.orchestrator import Asistente, formatear_fuentes

COLUMNAS = ["ID", "Pregunta", "Tipo", "Respuesta esperada", "Fuentes esperadas", "Respuesta obtenida",
            "Fuentes citadas", "Recall fuentes esperadas", "Abstención", "Abstención correcta",
            "Avisos", "Similitud máx.", "Latencia total (s)", "Latencia LLM (s)", "Corrección (0-2)", "Fidelidad (0-2)",
            "Completitud (0-2)", "Observaciones"]


def recall(esperadas: list[str], r) -> float | None:
    if not esperadas:
        return None
    def norm(t: str) -> str:  # «chinese-economic-reform.txt» y «Chinese economic reform» deben coincidir
        return " ".join(t.lower().replace("-", " ").replace("_", " ").split())
    texto = norm(" ".join(f"{e.referencia} {e.meta}" for e in r.evidencias))
    return round(sum(1 for x in esperadas if norm(x) in texto) / len(esperadas), 2)


def similitud_max(r) -> float | None:
    """Mayor similitud coseno pregunta-fragmento entre las evidencias (para calibrar el umbral).
    None si no quedó ningún fragmento (todos por debajo del 80 % del umbral)."""
    sims = [e.meta.get("similitud") for e in r.evidencias if e.tipo == "documento"]
    sims = [s for s in sims if s is not None]
    return round(max(sims), 3) if sims else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--archivo", default="eval/preguntas.yaml",
                    help="batería YAML (p. ej. eval/preguntas_limite.yaml)")
    args = ap.parse_args()

    archivo = ROOT / args.archivo
    preguntas = load_yaml(archivo)["preguntas"]
    if args.ids:
        preguntas = [p for p in preguntas if p["id"] in args.ids]
    asistente = Asistente()
    _ = asistente.retriever  # carga los índices antes de medir latencias
    filas, aciertos_abst, recalls = [], 0, []
    for p in preguntas:
        log.info("%s  %s", p["id"], p["pregunta"])
        r = asistente.responder(p["pregunta"])
        rc = recall(p.get("fuentes_esperadas") or [], r)
        if rc is not None:
            recalls.append(rc)
        debe = p["tipo"] == "abstencion"
        ok = (r.abstencion == "total") == debe
        aciertos_abst += ok
        lat_llm = round(sum(v for k, v in r.latencias.items() if k.startswith("llm")), 2)
        filas.append([p["id"], p["pregunta"], p["tipo"], p.get("respuesta_esperada", ""),
                      ", ".join(p.get("fuentes_esperadas") or []), r.texto, formatear_fuentes(r),
                      rc, r.abstencion, "Sí" if ok else "NO", "\n".join(r.avisos),
                      similitud_max(r), r.latencias.get("total"), lat_llm, None, None, None, None])
        log.info("  -> abstención=%s (%s) recall=%s sim_max=%s %.1fs", r.abstencion, "ok" if ok else "MAL", rc,
                 similitud_max(r), r.latencias.get("total", 0))

    path = escribir(filas, ROOT / "eval" / f"resultados{archivo.stem.removeprefix('preguntas')}_{datetime.now():%Y%m%d_%H%M}.xlsx", COLUMNAS)
    log.info("Abstención correcta: %d/%d · Recall medio de fuentes: %s",
             aciertos_abst, len(preguntas), round(sum(recalls) / len(recalls), 2) if recalls else "-")
    log.info("Resultados: %s", path)


if __name__ == "__main__":
    main()
