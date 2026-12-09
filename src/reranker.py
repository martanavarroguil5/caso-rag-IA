"""Reordenación (reranking) de los fragmentos recuperados con un modelo cross-encoder local.

La búsqueda híbrida (vectorial + BM25 + RRF) trae candidatos rápido pero de forma aproximada:
compara la pregunta y cada fragmento por separado. El reranker lee la pregunta y el fragmento
JUNTOS y da una puntuación de relevancia más fina (0-1). Se aplica solo a los primeros
candidatos, porque en CPU es el paso más caro de la consulta.

Modelo por defecto: Qwen/Qwen3-Reranker-0.6B (config.yaml > reranker). Es un modelo local:
no hace llamadas a la red en tiempo de consulta y NO es un LLM generativo del flujo; solo
puntúa pares (pregunta, fragmento), igual que el modelo de embeddings.

Formato de entrada y puntuación según la ficha oficial del modelo: la probabilidad de que
responda «yes» a si el documento responde a la consulta.
"""
from __future__ import annotations

from functools import lru_cache

from src.common import load_config

INSTRUCCION = ("Given a question about economic history, judge whether the passage contains "
               "evidence that helps answer it")
PREFIJO = ("<|im_start|>system\nJudge whether the Document meets the requirements based on the "
           "Query and the Instruct provided. Note that the answer can only be \"yes\" or \"no\"."
           "<|im_end|>\n<|im_start|>user\n")
SUFIJO = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


class Reranker:
    def __init__(self, cfg: dict | None = None) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        cfg = cfg or load_config()["reranker"]
        self.cfg = cfg
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(cfg["modelo"], padding_side="left")
        from src.common import dtype_modelo
        self.modelo = AutoModelForCausalLM.from_pretrained(cfg["modelo"], dtype=dtype_modelo()).eval()
        if torch.cuda.is_available():
            self.modelo = self.modelo.to("cuda")
        self.id_si = self.tok.convert_tokens_to_ids("yes")
        self.id_no = self.tok.convert_tokens_to_ids("no")
        self.max_len = cfg.get("max_tokens", 1024)
        self._pre = self.tok.encode(PREFIJO, add_special_tokens=False)
        self._suf = self.tok.encode(SUFIJO, add_special_tokens=False)

    def puntuar(self, pregunta: str, textos: list[str]) -> list[float]:
        """Relevancia 0-1 de cada texto para la pregunta (mismo orden que textos)."""
        lote = self.cfg.get("lote", 4)
        cuerpo_max = self.max_len - len(self._pre) - len(self._suf)
        salida: list[float] = []
        for i in range(0, len(textos), lote):
            pares = [f"<Instruct>: {INSTRUCCION}\n<Query>: {pregunta}\n<Document>: {t}"
                     for t in textos[i: i + lote]]
            enc = self.tok(pares, padding=False, truncation="longest_first",
                           return_attention_mask=False, max_length=cuerpo_max)
            enc["input_ids"] = [self._pre + ids + self._suf for ids in enc["input_ids"]]
            enc = self.tok.pad(enc, padding=True, return_tensors="pt", max_length=self.max_len)
            enc = {k: v.to(self.modelo.device) for k, v in enc.items()}
            with self.torch.no_grad():
                logits = self.modelo(**enc).logits[:, -1, :].float()
            par = self.torch.stack([logits[:, self.id_no], logits[:, self.id_si]], dim=1)
            salida += self.torch.nn.functional.log_softmax(par, dim=1)[:, 1].exp().tolist()
        return salida


@lru_cache(maxsize=1)
def get_reranker() -> Reranker:
    return Reranker()
