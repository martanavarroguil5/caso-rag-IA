"""Paso 3: agrupación de hechos equivalentes y detección de discrepancias.

Dos hechos se consideran el MISMO hecho contado por fuentes distintas cuando:
  - sus frases son muy parecidas en significado (embeddings multilingües: funciona entre
    inglés y español), y
  - sus fechas son compatibles (1971 es compatible con 1971-08-15), salvo que la similitud
    sea muy alta: así se detectan fechas contradictorias del mismo hecho.
Para no encadenar hechos distintos, cada unión exige parecido con el centroide del grupo y
hay un tamaño máximo de grupo.

Estado de cada grupo:
  consenso       -> ≥ 2 fuentes independientes y sin contradicciones detectadas
  fuente_unica   -> el hecho solo aparece en una fuente (o en varias páginas de la misma)
  discrepancia   -> fechas o cifras distintas entre fuentes independientes: REVISAR A MANO
  y, tras la revisión humana (src/hechos/revision.py):
  resuelto | discrepancia_explicada | descartado
"""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict

import numpy as np

from src.common import load_config, log
from src.hechos import GRUPOS_JSON, HECHOS_DIR, HECHOS_JSONL, REVISIONES_JSON, escribir_json, leer_json, leer_jsonl

EMB_CACHE = HECHOS_DIR / "embeddings.npz"


def fuente_independiente(h: dict) -> str:
    """Clave de independencia: dos versiones de Wikipedia son la misma fuente."""
    ed = (h.get("editor") or "").lower()
    if "wikipedia" in ed or h.get("tipo_fuente", "").startswith("wikipedia"):
        return "wikipedia"
    return ed or (h.get("title") or h["archivo"]).lower()


def compatibles(a: str | None, b: str | None) -> bool:
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


def embeddings(hechos: list[dict]) -> np.ndarray:
    """Vectores normalizados de las citas, con caché en disco (data/hechos/embeddings.npz)."""
    cfg = load_config()["embeddings"]
    cache: dict[str, np.ndarray] = {}
    if EMB_CACHE.exists():
        z = np.load(EMB_CACHE, allow_pickle=False)
        if str(z["modelo"]) == cfg["modelo"]:
            cache = dict(zip(z["ids"].tolist(), z["vec"]))
    faltan = [h for h in hechos if h["hecho_id"] not in cache]
    if faltan:
        from sentence_transformers import SentenceTransformer

        log.info("Calculando embeddings de %d hechos nuevos (%d en caché)...", len(faltan), len(cache))
        modelo = SentenceTransformer(cfg["modelo"])
        vec = modelo.encode([cfg.get("prefijo_documento", "") + h["cita"] for h in faltan],
                            batch_size=cfg.get("lote", 16), normalize_embeddings=True, show_progress_bar=True)
        cache.update(zip((h["hecho_id"] for h in faltan), vec))
        ids = list(cache)
        np.savez(EMB_CACHE, ids=np.array(ids), vec=np.stack([cache[i] for i in ids]), modelo=cfg["modelo"])
    return np.stack([cache[h["hecho_id"]] for h in hechos]).astype(np.float32)


def agrupar(hechos: list[dict], V: np.ndarray, cfg: dict) -> list[list[int]]:
    u_norm, u_alto = cfg["umbral_similitud"], cfg["umbral_similitud_sin_fecha"]
    max_tam = cfg["max_tamano_grupo"]
    por_anio: dict[int, list[int]] = defaultdict(list)
    for i, h in enumerate(hechos):
        por_anio[int(h["fecha"][:4])].append(i)

    pares = []
    for anio, idx in por_anio.items():
        cand = idx + por_anio.get(anio + 1, [])
        S = V[idx] @ V[cand].T
        for a, i in enumerate(idx):
            for b in np.nonzero(S[a] >= u_norm)[0]:
                j = cand[b]
                if j <= i and anio == int(hechos[j]["fecha"][:4]):
                    continue  # cada par una vez
                s = float(S[a, b])
                if s >= u_alto or compatibles(hechos[i]["fecha"], hechos[j]["fecha"]):
                    pares.append((s, i, j))
    pares.sort(reverse=True)

    padre = list(range(len(hechos)))
    suma = {i: V[i].copy() for i in range(len(hechos))}
    tam = {i: 1 for i in range(len(hechos))}

    def raiz(x: int) -> int:
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for s, i, j in pares:
        ri, rj = raiz(i), raiz(j)
        if ri == rj or tam[ri] + tam[rj] > max_tam:
            continue
        ci, cj = suma[ri] / np.linalg.norm(suma[ri]), suma[rj] / np.linalg.norm(suma[rj])
        if float(ci @ cj) < u_norm - 0.05:  # el grupo entero debe parecerse, no solo un par
            continue
        padre[rj] = ri
        suma[ri] = suma[ri] + suma.pop(rj)
        tam[ri] += tam.pop(rj)

    grupos: dict[int, list[int]] = defaultdict(list)
    for i in range(len(hechos)):
        grupos[raiz(i)].append(i)
    return list(grupos.values())


def discrepancias(miembros: list[dict], tolerancia: float) -> list[dict]:
    salida = []
    # --- fechas: solo entre fuentes independientes y a igual precisión (día o mes)
    for prec in ("dia", "mes"):
        por_valor: dict[str, set] = defaultdict(set)
        for h in miembros:
            for f in h["fechas"]:
                if f["precision"] == prec:
                    por_valor[f["iso"]].add(fuente_independiente(h))
        # se comparan solo fechas del mismo año (otras fechas de la frase suelen ser otros hechos)
        por_anio = defaultdict(dict)
        for iso, fuentes in por_valor.items():
            por_anio[iso[:4]][iso] = fuentes
        for anio, valores in por_anio.items():
            todas = set().union(*valores.values())
            if len(valores) > 1 and len(todas) > 1:
                salida.append({"tipo": "fecha", "precision": prec,
                               "valores": {iso: sorted(f) for iso, f in sorted(valores.items())}})
        if salida:
            break
    # --- cifras: misma unidad, una sola cifra de esa unidad por frase, fuentes independientes
    por_unidad: dict[str, dict[str, float]] = defaultdict(dict)
    for h in miembros:
        conteo = Counter(c["unidad"] for c in h["cifras"])
        for c in h["cifras"]:
            if conteo[c["unidad"]] == 1:
                por_unidad[c["unidad"]].setdefault(fuente_independiente(h), c["valor"])
    for unidad, valores in por_unidad.items():
        if len(valores) < 2:
            continue
        vs = list(valores.values())
        lo, hi = min(vs), max(vs)
        if hi != lo and (hi - lo) > tolerancia * max(abs(hi), abs(lo)):
            salida.append({"tipo": "cifra", "unidad": unidad,
                           "valores": {f: v for f, v in sorted(valores.items(), key=lambda kv: kv[1])}})
    return salida


def aplicar_revision(grupo: dict, revisiones: list[dict]) -> None:
    ids = set(grupo["miembros"])
    mejor, mejor_j = None, 0.5
    for r in revisiones:
        otro = set(r["miembros"])
        j = len(ids & otro) / len(ids | otro)
        if j >= mejor_j:
            mejor, mejor_j = r, j
    if not mejor:
        return
    grupo["revision"] = {k: mejor[k] for k in ("decision", "nota", "fecha_revision", "revisor") if k in mejor}
    grupo["estado"] = {"error_de_fuente": "resuelto", "definicion_distinta": "discrepancia_explicada",
                       "debate_interpretativo": "discrepancia_explicada",
                       "falso_positivo": "consenso" if grupo["n_fuentes"] > 1 else "fuente_unica",
                       "grupo_incorrecto": "descartado"}.get(mejor["decision"], grupo["estado"])


def main() -> None:
    cfg = load_config()["hechos"]
    todos = [h for h in leer_jsonl(HECHOS_JSONL) if h.get("cita_verificada", True)]
    hechos = [h for h in todos if h.get("fecha")]
    if not hechos:
        raise SystemExit("No hay hechos fechados: ejecuta antes python -m src.hechos extraer")
    V = embeddings(hechos)
    indices = agrupar(hechos, V, cfg)
    revisiones = leer_json(REVISIONES_JSON, [])

    grupos = []
    for idx in indices:
        if len(idx) < 2:
            continue
        miembros = [hechos[i] for i in idx]
        fuentes = sorted({fuente_independiente(h) for h in miembros})
        centro = V[idx].mean(axis=0)
        rep = miembros[int(np.argmax(V[idx] @ centro))]
        fechas = Counter(h["fecha"] for h in miembros)
        disc = discrepancias(miembros, cfg["tolerancia_cifras"])
        estado = "discrepancia" if disc else ("consenso" if len(fuentes) > 1 else "fuente_unica")
        ids = sorted(h["hecho_id"] for h in miembros)
        g = {"grupo_id": "g_" + hashlib.sha1("".join(ids[:3]).encode()).hexdigest()[:10],
             "estado": estado, "resumen": rep["cita"][:300], "fecha": fechas.most_common(1)[0][0],
             "n_hechos": len(miembros), "n_fuentes": len(fuentes), "fuentes": fuentes,
             "discrepancias": disc, "miembros": ids,
             "citas": [{"hecho_id": h["hecho_id"], "fuente": fuente_independiente(h), "title": h["title"],
                        "archivo": h["archivo"], "ubicacion": h["ubicacion"], "url": h["url"],
                        "lang": h["lang"], "fecha": h["fecha"], "cita": h["cita"]} for h in miembros]}
        aplicar_revision(g, revisiones)
        grupos.append(g)

    grupos.sort(key=lambda g: (g["estado"] != "discrepancia", -g["n_fuentes"], g["fecha"]))
    escribir_json(GRUPOS_JSON, {"generado_con": cfg, "n_hechos": len(todos), "n_hechos_fechados": len(hechos),
                                "grupos": grupos})
    estados = Counter(g["estado"] for g in grupos)
    log.info("%d hechos fechados -> %d grupos con ≥2 hechos: %s", len(hechos), len(grupos), dict(estados))
