"""Búsqueda híbrida: vectorial (significado) + BM25 (palabras exactas), fusionadas con RRF.

Solo consulta los índices locales (Chroma y BM25) construidos a partir de las fuentes
incorporadas: ninguna llamada a la red. Devuelve también la similitud coseno de cada
fragmento, que la aplicación usa para decidir si hay evidencia suficiente.

Se usará tal cual desde el chatbot. Para preguntas en español sobre documentos en
inglés, la parte vectorial funciona directamente (modelo multilingüe); la parte BM25
funciona mejor si además se busca con la pregunta traducida al inglés
(parámetro consultas_extra, que en el chatbot rellenará el LLM).
"""
from __future__ import annotations

import pickle
import re
import unicodedata
from functools import lru_cache

from src.common import PROCESSED, ROOT, load_config

RRF_K = 60


def tokenizar(texto: str) -> list[str]:
    texto = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [t for t in re.findall(r"[a-z0-9]+", texto) if len(t) > 1]


class Retriever:
    def __init__(self) -> None:
        import chromadb
        from sentence_transformers import SentenceTransformer

        cfg = load_config()
        self.emb_cfg = cfg["embeddings"]
        self.modelo = SentenceTransformer(self.emb_cfg["modelo"])
        client = chromadb.PersistentClient(path=str(ROOT / cfg["indice"]["carpeta_chroma"]))
        self.col = client.get_collection(cfg["indice"]["coleccion"])
        with open(PROCESSED / "bm25.pkl", "rb") as f:
            datos = pickle.load(f)
        self.bm25, self.bm25_ids = datos["bm25"], datos["ids"]

    def _filtro(self, desde: int | None, hasta: int | None, lang: str | None) -> dict | None:
        cond = []
        if desde is not None:
            cond.append({"anio_max": {"$gte": desde}})
        if hasta is not None:
            cond.append({"anio_min": {"$lte": hasta}})
        if lang:
            cond.append({"lang": lang})
        if not cond:
            return None
        return cond[0] if len(cond) == 1 else {"$and": cond}

    def vectorial(self, consulta: str, n: int, where: dict | None) -> list[str]:
        v = self.modelo.encode([self.emb_cfg.get("prefijo_pregunta", "") + consulta],
                               normalize_embeddings=True)[0]
        res = self.col.query(query_embeddings=[v.tolist()], n_results=n, where=where,
                             include=["distances"])
        for id_, dist in zip(res["ids"][0], res["distances"][0]):
            # distancia coseno -> similitud coseno
            self._similitud[id_] = max(self._similitud.get(id_, -1.0), 1.0 - dist)
        return res["ids"][0]

    def palabras_clave(self, consulta: str, n: int) -> list[str]:
        puntos = self.bm25.get_scores(tokenizar(consulta))
        orden = sorted(range(len(puntos)), key=lambda i: puntos[i], reverse=True)[:n]
        return [self.bm25_ids[i] for i in orden if puntos[i] > 0]

    def buscar(self, consulta: str, k: int = 8, desde: int | None = None,
               hasta: int | None = None, lang: str | None = None,
               consultas_extra: list[str] | None = None) -> list[dict]:
        """Devuelve los k fragmentos más relevantes con texto, metadatos y puntuación."""
        where = self._filtro(desde, hasta, lang)
        self._similitud: dict[str, float] = {}
        candidatos = 4 * k
        listas = []
        for q in [consulta, *(consultas_extra or [])]:
            listas.append(self.vectorial(q, candidatos, where))
            listas.append(self.palabras_clave(q, candidatos))

        puntuacion: dict[str, float] = {}
        for lista in listas:
            for pos, id_ in enumerate(lista):
                puntuacion[id_] = puntuacion.get(id_, 0.0) + 1.0 / (RRF_K + pos + 1)
        mejores = sorted(puntuacion, key=puntuacion.get, reverse=True)

        # aplica el filtro de época también a los resultados de BM25
        resultados = []
        for i in range(0, len(mejores), 100):
            datos = self.col.get(ids=mejores[i: i + 100], include=["documents", "metadatas"])
            por_id = {id_: (doc, meta) for id_, doc, meta in
                      zip(datos["ids"], datos["documents"], datos["metadatas"])}
            for id_ in mejores[i: i + 100]:
                if id_ not in por_id:
                    continue
                doc, meta = por_id[id_]
                if desde is not None and meta.get("anio_max", 9999) < desde:
                    continue
                if hasta is not None and meta.get("anio_min", 0) > hasta:
                    continue
                if lang and meta.get("lang") != lang:
                    continue
                sim = self._similitud.get(id_)
                resultados.append({"id": id_, "texto": doc, "metadata": meta,
                                   "puntuacion": round(puntuacion[id_], 4),
                                   "similitud": round(sim, 3) if sim is not None else None})
                if len(resultados) >= k:
                    return resultados
        return resultados


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    return Retriever()
