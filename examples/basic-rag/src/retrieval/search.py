"""Recuperación por similitud coseno con FAISS o Chroma."""

import json
from dataclasses import asdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from src.config.settings import EMBEDDING_MODEL
from src.models.chunk import Chunk


@lru_cache(maxsize=1)
def load_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL)


def embed(texts: list[str]):
    """Vectoriza textos con el modelo de embeddings, normalizados."""
    return load_embedding_model().encode(texts, normalize_embeddings=True)


def search_faiss(chunks: list[Chunk], vectors, query, k: int) -> list[Chunk]:
    import faiss

    # Producto interno sobre vectores normalizados = similitud coseno.
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    _, positions = index.search(query, k)
    return [chunks[position] for position in positions[0]]


def search_chroma(chunks: list[Chunk], vectors, query, k: int, index_folder: Path) -> list[Chunk]:
    import chromadb

    # El nombre cambia si cambian el corpus o el modelo de embeddings.
    records = [asdict(chunk) for chunk in chunks]
    content = json.dumps([EMBEDDING_MODEL, records], ensure_ascii=False)
    fingerprint = sha256(content.encode("utf-8")).hexdigest()[:32]
    client = chromadb.PersistentClient(path=str(index_folder))
    collection = client.get_or_create_collection(
        name=f"economia-{fingerprint}",
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=None,
    )
    if collection.count() != len(chunks):
        for start in range(0, len(chunks), 256):
            end = min(start + 256, len(chunks))
            batch = chunks[start:end]
            collection.upsert(
                ids=[str(i) for i in range(start, end)],
                embeddings=vectors[start:end].tolist(),
                documents=[chunk.text for chunk in batch],
                metadatas=[{"source": chunk.source, "location": chunk.location} for chunk in batch],
            )
    result = collection.query(
        query_embeddings=query.tolist(),
        n_results=k,
        include=["documents", "metadatas"],
    )
    return [
        Chunk(text, metadata["source"], metadata["location"])
        for text, metadata in zip(result["documents"][0], result["metadatas"][0])
    ]
