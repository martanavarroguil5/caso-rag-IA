"""Interfaz de línea de comandos.

Consulta reproducible, sin pasar los números por el índice vectorial:
    python -m src data --serie "Crecimiento del PIB real" --ambito Mundo --anio 2021
"""

import argparse
from pathlib import Path
from urllib.error import URLError

from src.config.settings import INSUFFICIENT_EVIDENCE, TOP_K
from src.generation.ollama import generate_answer
from src.ingestion.chunking import load_chunks
from src.retrieval.search import embed, search_chroma, search_faiss
from src.series.query import query_series


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m src", description=__doc__)
    parser.add_argument("carpeta", type=Path, help="Carpeta de documentos y datos")
    parser.add_argument("pregunta", nargs="?")
    parser.add_argument("--serie", help="Indicador de una consulta numérica directa")
    parser.add_argument("--ambito", help="País, región o ámbito de la serie")
    parser.add_argument("--anio", type=int, help="Año de la observación")
    parser.add_argument("--backend", choices=("faiss", "chroma"), default="faiss")
    parser.add_argument("--indice", type=Path, default=Path(".chroma_economia"))
    parser.add_argument("--modelo", help="Modelo local de Ollama. Sin él se muestran las evidencias.")
    return parser


def run_series_query(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if not args.serie.strip() or not (args.ambito or "").strip() or args.anio is None:
        parser.error("La consulta numérica requiere --serie, --ambito y --anio.")
    if args.pregunta is not None or args.modelo is not None:
        parser.error("La consulta numérica directa se ejecuta sin pregunta libre ni --modelo.")
    try:
        observations = list(query_series(args.carpeta, args.serie, args.ambito, args.anio))
    except ValueError as error:
        parser.error(str(error))
    print("\n\n".join(observations) or INSUFFICIENT_EVIDENCE)


def run_rag_query(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if not (args.pregunta or "").strip():
        parser.error("Indica una pregunta para el RAG o usa --serie para consultar una observación.")
    try:
        chunks = load_chunks(args.carpeta)
    except ValueError as error:
        parser.error(str(error))
    if not chunks:
        parser.error("No hay contenido indexable en la carpeta.")

    vectors = embed([chunk.text for chunk in chunks])
    query = embed([args.pregunta])
    k = min(TOP_K, len(chunks))
    if args.backend == "faiss":
        retrieved = search_faiss(chunks, vectors, query, k)
    else:
        retrieved = search_chroma(chunks, vectors, query, k, args.indice)

    references = [f"[{i}] {chunk.source} · {chunk.location}" for i, chunk in enumerate(retrieved, 1)]
    evidence = "\n\n".join(f"{ref}\n{chunk.text}" for ref, chunk in zip(references, retrieved))
    if not args.modelo:
        print(evidence)
        return
    try:
        answer = generate_answer(args.pregunta, evidence, args.modelo)
    except URLError as error:
        parser.exit(1, f"Error de Ollama ({args.modelo}): {error}\n")
    print(answer)
    print("\nFuentes recuperadas\n" + "\n".join(references))


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if not args.carpeta.is_dir():
        parser.error(f"No existe la carpeta {args.carpeta}")
    if args.serie is not None:
        run_series_query(parser, args)
        return
    if args.ambito is not None or args.anio is not None:
        parser.error("--ambito y --anio requieren --serie.")
    run_rag_query(parser, args)


if __name__ == "__main__":
    main()
