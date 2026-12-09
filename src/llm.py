"""Cliente del ÚNICO modelo de lenguaje del sistema (configurado en config.yaml > llm).

El mismo modelo se usa en las dos llamadas del flujo:
  1. interpretar la pregunta (plan de búsqueda en JSON);
  2. redactar la respuesta a partir de las evidencias que le entrega la aplicación.
Nunca recibe herramientas de búsqueda ni navegación: solo texto.

Proveedores soportados (se usa UNO):
  ollama     -> modelo local (http://localhost:11434). Sin coste, más lento en CPU.
  anthropic  -> API de Claude (ANTHROPIC_API_KEY en .env).
  openai     -> cualquier API compatible con OpenAI (OPENAI_API_KEY; base_url configurable).
"""
from __future__ import annotations

import json
import re
import time

import requests

from src.common import env, load_config


class LLMError(RuntimeError):
    pass


class LLM:
    def __init__(self, cfg: dict | None = None) -> None:
        cfg = cfg or load_config()["llm"]
        self.proveedor = cfg["proveedor"]
        self.modelo = cfg["modelo"]
        self.temperatura = cfg.get("temperatura", 0)
        self.max_tokens = cfg.get("max_tokens", 1500)
        self.esfuerzo = cfg.get("esfuerzo", "medium")
        self.timeout = cfg.get("timeout_seg", 180)
        self.num_ctx = cfg.get("num_ctx", 16384)
        self.base_url = cfg.get("base_url")

    @property
    def descripcion(self) -> str:
        return f"{self.proveedor}:{self.modelo}"

    def chat(self, system: str, user: str, json_mode: bool = False) -> tuple[str, float]:
        """Devuelve (texto, segundos)."""
        t0 = time.perf_counter()
        try:
            fn = {"ollama": self._ollama, "anthropic": self._anthropic, "openai": self._openai}[self.proveedor]
        except KeyError as e:
            raise LLMError(f"Proveedor desconocido: {self.proveedor}") from e
        texto = fn(system, user, json_mode)
        return texto.strip(), time.perf_counter() - t0

    # ---------------------------------------------------------------- proveedores
    def _ollama(self, system: str, user: str, json_mode: bool) -> str:
        url = (self.base_url or "http://localhost:11434").rstrip("/") + "/api/chat"
        payload = {"model": self.modelo, "stream": False,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                   "options": {"temperature": self.temperatura, "num_ctx": self.num_ctx,
                               "num_predict": self.max_tokens}}
        if json_mode:
            payload["format"] = "json"
        try:
            r = requests.post(url, json=payload, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            raise LLMError(f"Ollama no responde en {url} (¿está arrancado y descargado '{self.modelo}'?): {e}") from e
        return r.json()["message"]["content"]

    def _anthropic(self, system: str, user: str, json_mode: bool) -> str:
        # SDK oficial. Sin temperature (Haiku 5.5 la rechaza) y sin herramientas: solo texto.
        import anthropic

        key = env("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("Falta ANTHROPIC_API_KEY en .env")
        client = anthropic.Anthropic(api_key=key, timeout=self.timeout,
                                     **({"base_url": self.base_url} if self.base_url else {}))
        try:
            r = client.messages.create(
                model=self.modelo, max_tokens=self.max_tokens, system=system,
                output_config={"effort": self.esfuerzo},
                messages=[{"role": "user", "content": user}])
        except anthropic.AuthenticationError as e:
            raise LLMError("API de Anthropic: clave no válida (revisa ANTHROPIC_API_KEY en .env)") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"API de Anthropic: {e.status_code} {e.message[:300]}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError(f"API de Anthropic: sin conexión ({e})") from e
        if r.stop_reason == "refusal":
            raise LLMError("El modelo rechazó la petición (stop_reason=refusal)")
        if r.stop_reason == "max_tokens":
            raise LLMError("Respuesta cortada por max_tokens: súbelo en config.yaml")
        return "".join(b.text for b in r.content if b.type == "text")

    def _openai(self, system: str, user: str, json_mode: bool) -> str:
        key = env("OPENAI_API_KEY") or "sin-clave"
        url = (self.base_url or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        body = {"model": self.modelo, "temperature": self.temperatura, "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        r = requests.post(url, json=body, timeout=self.timeout, headers={"Authorization": f"Bearer {key}"})
        if r.status_code >= 400:
            raise LLMError(f"API compatible con OpenAI: {r.status_code} {r.text[:300]}")
        return r.json()["choices"][0]["message"]["content"]


def extraer_json(texto: str) -> dict:
    """Extrae el primer objeto JSON de una respuesta (tolera ```json ... ```)."""
    texto = re.sub(r"^```(?:json)?|```$", "", texto.strip(), flags=re.M).strip()
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", texto, re.S)
        if not m:
            raise
        return json.loads(m.group(0))
