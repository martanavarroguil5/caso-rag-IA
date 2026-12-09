"""Crea el índice vectorial (Chroma) y el índice de palabras clave (BM25).

Lee data/processed/chunks.jsonl y genera:
  data/chroma/        -> base vectorial persistente
  data/processed/bm25.pkl

La primera vez descarga el modelo de embeddings (Qwen3-Embedding-0.6B, ~1,2 GB).
Con ~26.000 fragmentos, en la CPU de un portátil tarda días; con una GPU NVIDIA, minutos.
Para indexar en otro equipo y copiar el resultado: docs/indexar_en_gpu.md.

Uso:
    python -m src.build_index            # reconstruye desde cero
"""
from __future__ import annotations

import json
import pickle

from tqdm import tqdm

from src.common import PROCESSED, ROOT, load_config, log
from src.retriever import tokenizar


def main() -> None:
    import chromadb
    from rank_bm25 import BM25Okapi
    from sentence_transformers import SentenceTransformer

    cfg = load_config()
    path = PROCESSED / "chunks.jsonl"
    with open(path, encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f]
    log.info("%d fragmentos", len(chunks))

    # --- BM25 (palabras clave: nombres propios, siglas, términos exactos) ---
    bm25 = BM25Okapi([tokenizar(c["text"]) for c in chunks])
    with open(PROCESSED / "bm25.pkl", "wb") as f:
        pickle.dump({"bm25": bm25, "ids": [c["id"] for c in chunks]}, f)
    log.info("✓ Índice BM25")

    # --- Vectorial ---
    emb_cfg = cfg["embeddings"]
    modelo = SentenceTransformer(emb_cfg["modelo"])
    if modelo.device.type == "cuda":
        modelo.half()  # media precisión en GPU: más rápido; vectores prácticamente idénticos
        log.info("GPU: %s", __import__("torch").cuda.get_device_name(0))
    else:
        log.warning("Sin GPU: indexar en CPU puede tardar muchas horas (ver docs/indexar_en_gpu.md)")
    client = chromadb.PersistentClient(path=str(ROOT / cfg["indice"]["carpeta_chroma"]))
    nombre = cfg["indice"]["coleccion"]
    # Caché: si ya existe la colección con el mismo modelo, se reutilizan los vectores de los
    # fragmentos cuyo id y texto no han cambiado (en CPU, recalcularlos todos tarda horas).
    cache: dict[str, list[float]] = {}
    if nombre in [c.name if hasattr(c, "name") else c for c in client.list_collections()]:
        vieja = client.get_collection(nombre)
        if (vieja.metadata or {}).get("modelo") == emb_cfg["modelo"]:
            textos_nuevos = {c["id"]: c["text"] for c in chunks}
            for i in range(0, vieja.count(), 5000):
                r = vieja.get(include=["embeddings", "documents"], limit=5000, offset=i)
                for id_, doc, vec in zip(r["ids"], r["documents"], r["embeddings"]):
                    if textos_nuevos.get(id_) == doc:
                        cache[id_] = list(vec)
            log.info("Vectores reutilizados de la colección anterior: %d", len(cache))
        client.delete_collection(nombre)
    col = client.create_collection(nombre, metadata={"hnsw:space": "cosine",
                                                     "modelo": emb_cfg["modelo"]})

    lote = 256
    for i in tqdm(range(0, len(chunks), lote), desc="Indexando"):
        bloque = chunks[i: i + lote]
        faltan = [c for c in bloque if c["id"] not in cache]
        if faltan:
            textos = [emb_cfg.get("prefijo_documento", "") + c["text"] for c in faltan]
            vectores = modelo.encode(textos, batch_size=emb_cfg["lote"], normalize_embeddings=True,
                                     show_progress_bar=False)
            cache.update({c["id"]: v.tolist() for c, v in zip(faltan, vectores)})
        col.add(ids=[c["id"] for c in bloque], documents=[c["text"] for c in bloque],
                metadatas=[c["metadata"] for c in bloque],
                embeddings=[cache[c["id"]] for c in bloque])
    log.info("✓ Índice vectorial: %d fragmentos en la colección '%s'", col.count(), nombre)


if __name__ == "__main__":
    main()
