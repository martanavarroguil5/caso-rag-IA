"""Prueba solo la recuperación de documentos desde la terminal (sin LLM).

Uso:
    python -m src.query "¿Por qué se acabó el sistema de Bretton Woods?"
    python -m src.query "crisis bancarias" --desde 1929 --hasta 1939
    python -m src.query "oil embargo" -k 5
"""
from __future__ import annotations

import argparse

from src.retriever import get_retriever


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pregunta")
    ap.add_argument("-k", type=int, default=6)
    ap.add_argument("--desde", type=int)
    ap.add_argument("--hasta", type=int)
    ap.add_argument("--en", help="la misma pregunta en inglés (mejora la búsqueda por palabras clave)")
    args = ap.parse_args()

    res = get_retriever().buscar(args.pregunta, k=args.k, desde=args.desde, hasta=args.hasta,
                                 consultas_extra=[args.en] if args.en else None)
    for i, r in enumerate(res, 1):
        m = r["metadata"]
        print(f"\n{'=' * 80}\n#{i}  {m['title']} · {m['ubicacion']}  ·  RRF {r['puntuacion']}"
              f"  ·  similitud {r['similitud']}")
        print(f"{m['archivo']}  {m.get('url', '')}")
        print("-" * 80)
        print(r["texto"][:700] + ("…" if len(r["texto"]) > 700 else ""))


if __name__ == "__main__":
    main()
