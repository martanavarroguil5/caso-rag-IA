"""Paso 5 (en la aplicación): contraste de fuentes para los fragmentos recuperados.

Para cada fragmento que la búsqueda devuelve, se buscan los hechos extraídos de ese
fragmento y sus grupos. Si un grupo reúne varias fuentes, se construye una evidencia de
CONTRASTE con lo que dice cada fuente (citas literales) y su estado:
  - consenso: varias fuentes independientes coinciden -> refuerza la respuesta;
  - discrepancia / discrepancia_explicada / resuelto: el LLM debe exponer cada versión con su
    fuente (y la nota de la revisión humana, si existe) y no elegir una en silencio.
Los grupos "descartado" y los de una sola fuente no se usan. Solo lee data/hechos/grupos.json.
"""
from __future__ import annotations

from functools import lru_cache

from src.hechos import GRUPOS_JSON, leer_json
from src.hechos.revision import describir

USABLES = {"consenso", "discrepancia", "discrepancia_explicada", "resuelto"}


@lru_cache(maxsize=1)
def indice() -> tuple[dict[str, dict], dict[str, list[str]]]:
    """(grupos por id, ids de grupo por chunk_id)."""
    from src.hechos import HECHOS_JSONL, leer_jsonl

    grupos = {g["grupo_id"]: g for g in leer_json(GRUPOS_JSON, {}).get("grupos", [])
              if g["estado"] in USABLES and g["n_fuentes"] > 1}
    hecho_a_grupo = {hid: gid for gid, g in grupos.items() for hid in g["miembros"]}
    por_chunk: dict[str, list[str]] = {}
    for h in leer_jsonl(HECHOS_JSONL):
        gid = hecho_a_grupo.get(h["hecho_id"])
        if gid:
            for cid in h.get("chunk_ids", []):
                por_chunk.setdefault(cid, [])
                if gid not in por_chunk[cid]:
                    por_chunk[cid].append(gid)
    return grupos, por_chunk


def grupos_para(chunk_ids: list[str], maximo: int) -> list[dict]:
    grupos, por_chunk = indice()
    vistos, salida = set(), []
    for cid in chunk_ids:  # en el orden de relevancia de la búsqueda
        for gid in por_chunk.get(cid, []):
            if gid not in vistos:
                vistos.add(gid)
                salida.append(grupos[gid])
    # primero las discrepancias (son las que más cambian la respuesta), luego por nº de fuentes
    salida.sort(key=lambda g: (g["estado"] == "consenso", -g["n_fuentes"]))
    return salida[:maximo]


def evidencia_texto(g: dict, max_citas: int = 5) -> str:
    estado = {"consenso": f"CONSENSO: {g['n_fuentes']} fuentes independientes coinciden",
              "discrepancia": "DISCREPANCIA DETECTADA entre fuentes (sin revisar)",
              "discrepancia_explicada": "DISCREPANCIA EXPLICADA tras revisión humana",
              "resuelto": "DISCREPANCIA RESUELTA tras revisión humana"}[g["estado"]]
    lineas = [f"Contraste de fuentes sobre un mismo hecho ({g['fecha']}). Estado: {estado}."]
    for d in g.get("discrepancias", []):
        lineas.append(describir(d))
    if g.get("revision"):
        lineas.append(f"Revisión humana: {g['revision']['decision']}. {g['revision'].get('nota', '')}")
    # una cita por fuente independiente, para mostrar todas las versiones
    por_fuente: dict[str, dict] = {}
    for c in g["citas"]:
        por_fuente.setdefault(c["fuente"], c)
    for c in list(por_fuente.values())[:max_citas]:
        lineas.append(f"- {c['title']} ({c['fuente']}) · {c['ubicacion']} · {c['url'] or c['archivo']}: «{c['cita']}»")
    return "\n".join(lineas)


def referencia(g: dict) -> str:
    return f"Contraste de {g['n_fuentes']} fuentes ({', '.join(g['fuentes'][:5])}) · {g['fecha']} · data/hechos/grupos.json#{g['grupo_id']}"
