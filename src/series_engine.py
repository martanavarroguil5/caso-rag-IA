"""Motor de consultas cuantitativas: SQL + cálculos deterministas en Python.

El LLM NUNCA calcula. Esta capa:
  1. consulta la base SQLite (data/economia.db) por indicador, ámbitos y periodo;
  2. devuelve TODAS las series disponibles de ese indicador (una por fuente), sin elegir
     una en silencio;
  3. calcula en Python lo que suele preguntarse (variación, máximo, mínimo, crecimiento
     acumulado compuesto...) y explica el método;
  4. formatea el resultado como evidencia citable: indicador, ámbito, periodo, unidad,
     año base, fuente, URL, fecha de descarga y archivo de origen.
"""
from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass, field
from functools import lru_cache

from src.common import DB_PATH


def fmt(x: float, dec: int | None = None) -> str:
    """Número en formato español (1.234.567,8). Sin `dec`, conserva la precisión del dato
    (hasta 3 decimales) para que la cifra coincida con la fuente."""
    if dec is None:
        if abs(x) >= 1000:
            dec = 0 if abs(x - round(x)) < 1e-9 or abs(x) >= 100000 else 1
        else:
            txt = f"{round(x, 3):.3f}".rstrip("0").rstrip(".")
            return txt.replace(".", ",")
    txt = f"{x:,.{dec}f}"
    return txt.replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class ResultadoSerie:
    serie: dict
    ambito: dict
    obs: list[dict]                       # [{periodo, anio, valor, nota, ubicacion}]
    calculos: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


@lru_cache(maxsize=1)
def conexion() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"No existe {DB_PATH}: ejecuta python -m src.load_series")
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


# ------------------------------------------------------------------ catálogo para el planificador

def catalogo_texto() -> str:
    """Resumen del catálogo que se envía al LLM para que interprete la pregunta."""
    con = conexion()
    lineas = ["INDICADORES DISPONIBLES (id: nombre -> series por fuente, unidad, frecuencia, años):"]
    for ind in con.execute("SELECT * FROM indicadores WHERE indicador_id IN (SELECT indicador_id FROM series) ORDER BY 1"):
        lineas.append(f"- {ind['indicador_id']}: {ind['nombre']}")
        for s in con.execute("""SELECT s.serie_id, f.nombre fuente, s.unidad, s.frecuencia, MIN(o.anio) a0, MAX(o.anio) a1,
                                COUNT(DISTINCT o.ambito_id) n, GROUP_CONCAT(DISTINCT o.ambito_id) cods
                                FROM series s JOIN fuentes f USING(fuente_id)
                                JOIN observaciones o USING(serie_id) WHERE s.indicador_id=? GROUP BY s.serie_id""",
                             (ind["indicador_id"],)):
            # con pocos ámbitos se listan, para que el plan pida el código que existe (p. ej. el WTI está en USA)
            amb = f"ámbitos: {' '.join(sorted(s['cods'].split(',')))}" if s["n"] <= 20 else f"{s['n']} ámbitos"
            lineas.append(f"    · {s['fuente']}: {s['unidad']} [{s['frecuencia']}] {s['a0']}-{s['a1']}, {amb}")
    lineas.append("\nÁMBITOS: los países se indican con su código ISO3 (ESP, DEU, USA, CHN...). "
                  "Agregados disponibles (código: nombre):")
    for a in con.execute("SELECT ambito_id, nombre, definido_por FROM ambitos WHERE tipo='agregado' ORDER BY definido_por, ambito_id"):
        lineas.append(f"  {a['ambito_id']}: {a['nombre']} ({a['definido_por']})")
    return "\n".join(lineas)


@lru_cache(maxsize=1)
def indicadores_validos() -> set[str]:
    return {r[0] for r in conexion().execute("SELECT DISTINCT indicador_id FROM series")}


@lru_cache(maxsize=1)
def ambitos_validos() -> set[str]:
    return {r[0] for r in conexion().execute("SELECT ambito_id FROM ambitos")}


# ------------------------------------------------------------------ consulta

def consultar(indicador: str, ambitos: list[str], desde: int | None, hasta: int | None) -> tuple[list[ResultadoSerie], list[str]]:
    """Devuelve (resultados, ámbitos sin datos)."""
    con = conexion()
    desde, hasta = desde or 1800, hasta or 2100
    resultados, sin_datos = [], []
    series = [dict(r) for r in con.execute(
        """SELECT s.*, f.nombre AS fuente_nombre, f.url AS fuente_url, f.licencia, i.nombre AS indicador_nombre
           FROM series s JOIN fuentes f USING(fuente_id) JOIN indicadores i USING(indicador_id)
           WHERE s.indicador_id=? ORDER BY s.fuente_id, s.serie_id""", (indicador,))]
    for amb in ambitos:
        fila_amb = con.execute("SELECT * FROM ambitos WHERE ambito_id=?", (amb,)).fetchone()
        encontrado = False
        for s in series:
            obs = [dict(r) for r in con.execute(
                """SELECT periodo, anio, subperiodo, valor, nota, archivo, ubicacion FROM observaciones
                   WHERE serie_id=? AND ambito_id=? AND anio BETWEEN ? AND ? ORDER BY anio, subperiodo""",
                (s["serie_id"], amb, desde, hasta))]
            if not obs:
                continue
            encontrado = True
            r = ResultadoSerie(serie=s, ambito=dict(fila_amb) if fila_amb else {"ambito_id": amb, "nombre": amb}, obs=obs)
            calcular(r, desde, hasta)
            resultados.append(r)
        if not encontrado:
            sin_datos.append(amb)
    return resultados, sin_datos


# ------------------------------------------------------------------ cálculos deterministas

def anuales(r: ResultadoSerie) -> list[tuple[int, float]]:
    """Valores anuales; si la serie es mensual, media anual (cálculo de la aplicación)."""
    if r.serie["frecuencia"] == "A":
        return [(o["anio"], o["valor"]) for o in r.obs]
    por_anio: dict[int, list[float]] = {}
    for o in r.obs:
        por_anio.setdefault(o["anio"], []).append(o["valor"])
    completos = 12 if r.serie["frecuencia"] == "M" else 4
    return [(a, sum(v) / len(v)) for a, v in sorted(por_anio.items()) if len(v) == completos]


def calcular(r: ResultadoSerie, desde: int, hasta: int) -> None:
    s, unidad, tipo = r.serie, r.serie["unidad"], (r.serie.get("tipo_magnitud") or "")
    if tipo == "evento":   # solo se guardan los años en que ocurre (p. ej. inicio de crisis bancaria)
        r.calculos.append(f"Años con el evento en el periodo pedido: {', '.join(o['periodo'] for o in r.obs)} "
                          f"({len(r.obs)} en total). " + (s.get("definicion") or
                          "Los años no listados del periodo cubierto por la fuente no lo registran."))
        return
    # agregados calculados con menos territorios de lo habitual: se muestran, pero no entran en los cálculos
    incompletos = [o["periodo"] for o in r.obs if (o.get("nota") or "").startswith("cobertura incompleta")]
    obs = [o for o in r.obs if o["periodo"] not in incompletos] or r.obs
    if incompletos:
        r.avisos.append(f"Agregado con cobertura incompleta en {', '.join(incompletos)} (menos países con dato que en "
                        f"años anteriores): esos valores no son comparables con el resto y se excluyen de los cálculos.")
    primero, ultimo = obs[0], obs[-1]
    vmax = max(obs, key=lambda o: o["valor"])
    vmin = min(obs, key=lambda o: o["valor"])
    r.calculos.append(f"Máximo: {fmt(vmax['valor'])} ({vmax['periodo']}); mínimo: {fmt(vmin['valor'])} ({vmin['periodo']}).")

    # tasas de crecimiento que se componen: PIB real y variaciones nominales (p. ej. precio de las acciones)
    es_tasa_crecimiento = "%" in unidad and ("variación" in unidad or "anual" in unidad) and tipo in ("real", "variacion")
    if s["frecuencia"] == "A":
        anios = [o["anio"] for o in obs]
        faltan = [a for a in range(max(desde, anios[0]), min(hasta, anios[-1]) + 1) if a not in anios]
        if faltan:
            r.avisos.append(f"Faltan datos para: {', '.join(map(str, faltan))}.")
        if desde > 1800 and anios[0] > desde:
            r.avisos.append(f"La serie empieza en {anios[0]} para este ámbito (pedido desde {desde}).")
        if hasta < 2100 and anios[-1] < hasta:
            r.avisos.append(f"El último dato disponible es de {anios[-1]} (pedido hasta {hasta}).")

    if len(obs) < 2:
        return
    if es_tasa_crecimiento and s["frecuencia"] == "A":
        factor = math.prod(1 + o["valor"] / 100 for o in obs[1:])
        r.calculos.append(
            f"Variación acumulada del nivel entre {primero['periodo']} y {ultimo['periodo']}: {fmt(100 * (factor - 1), 1)} % "
            f"(método: se componen las tasas de {obs[1]['periodo']} a {ultimo['periodo']}: producto de (1 + tasa/100) "
            f"menos 1; no es la suma de tasas).")
        n = len(obs) - 1
        r.calculos.append(f"Tasa anual media compuesta {primero['periodo']}-{ultimo['periodo']}: "
                          f"{fmt(100 * (factor ** (1 / n) - 1), 2)} % (método: (producto de (1 + tasa/100))^(1/{n}) − 1, "
                          f"sobre las {n} tasas de {obs[1]['periodo']} a {ultimo['periodo']}).")
        r.calculos.append(f"Media aritmética de las tasas anuales {primero['periodo']}-{ultimo['periodo']} "
                          f"({len(obs)} años): {fmt(sum(o['valor'] for o in obs) / len(obs), 2)} %.")
    elif "%" in unidad and tipo in ("tasa", "ratio"):
        dif = ultimo["valor"] - primero["valor"]
        r.calculos.append(f"Cambio {primero['periodo']}→{ultimo['periodo']}: {'+' if dif >= 0 else ''}{fmt(round(dif, 3))} puntos porcentuales "
                          f"(de {fmt(primero['valor'])} a {fmt(ultimo['valor'])}).")
    elif tipo in ("real", "nominal", "indice") and primero["valor"] > 0 and s["frecuencia"] == "A":
        var = 100 * (ultimo["valor"] / primero["valor"] - 1)
        n = ultimo["anio"] - primero["anio"]
        txt = f"Variación {primero['periodo']}→{ultimo['periodo']}: {fmt(var, 1)} % (método: 100·(final/inicial − 1))"
        if n > 1:
            tacc = 100 * ((ultimo["valor"] / primero["valor"]) ** (1 / n) - 1)
            txt += f"; tasa anual media compuesta: {fmt(tacc, 2)} %"
        r.calculos.append(txt + ".")
    # medias anuales solo para niveles o tasas mensuales; no para tasas de variación trimestrales
    if s["frecuencia"] == "M" or (s["frecuencia"] == "Q" and "variación" not in unidad):
        medias = anuales(r)
        if medias:
            etiqueta = "mensuales" if s["frecuencia"] == "M" else "trimestrales"
            r.calculos.append(f"Medias anuales de los datos {etiqueta} (cálculo de la aplicación, solo años completos): "
                              + "; ".join(f"{a}: {fmt(v, 2)}" for a, v in medias) + ".")


# ------------------------------------------------------------------ formato de evidencia

def _dato(o: dict) -> str:
    return f"{o['periodo']}: {fmt(o['valor'])}" + (f" ({o['nota']})" if o.get("nota") else "")


def evidencia_texto(r: ResultadoSerie, max_puntos: int = 40) -> str:
    s, a = r.serie, r.ambito
    cab = [f"Serie: {s['indicador_nombre']} — {a.get('nombre')} ({a['ambito_id']})",
           f"Unidad: {s['unidad']}" + (f" · Año base: {s['anio_base']}" if s.get("anio_base") else ""),
           f"Fuente: {s['fuente_nombre']} · código {s.get('codigo_original') or '-'}"
           + (f" ({s['nombre_original']})" if s.get("nombre_original") else ""),
           f"Archivo: {s.get('archivo')} · URL de descarga: {s.get('url_descarga') or s.get('fuente_url') or '-'}"
           f" · descargado: {s.get('fecha_descarga') or '-'}"]
    if a.get("tipo") == "agregado":
        comp = a.get("composicion") or ""
        cab.append(f"Ámbito agregado. {a.get('nota') or ''}"
                   + (f" Territorios incluidos ({len(comp.split())}): {comp}" if comp else " Composición: la definida por la fuente."))
    obs = r.obs
    if len(obs) > max_puntos:
        medias = anuales(r)
        if s["frecuencia"] != "A" and medias:
            datos = "; ".join(f"{y}: {fmt(v, 2)}" for y, v in medias) + " (medias anuales calculadas por la aplicación)"
        else:
            # Submuestreo para no saturar el prompt. La nota va DELANTE (si va al final, el LLM la
            # confunde con una marca del último dato), se conserva siempre el último periodo y las
            # notas de cada dato (p. ej. «previsión del FMI»). Los cálculos usan la serie completa.
            paso = math.ceil(len(obs) / max_puntos)
            idx = list(range(0, len(obs), paso))
            if idx[-1] != len(obs) - 1:
                idx.append(len(obs) - 1)
            datos = (f"[se muestra 1 de cada {paso} periodos, más el último, para abreviar; los cálculos de la "
                     f"aplicación usan los {len(obs)} datos] " + "; ".join(_dato(obs[i]) for i in idx))
    else:
        datos = "; ".join(_dato(o) for o in obs)
    lineas = cab + [f"Datos: {datos}"]
    if r.calculos:
        lineas.append("Cálculos de la aplicación (Python): " + " ".join(r.calculos))
    if r.avisos:
        lineas.append("Avisos: " + " ".join(r.avisos))
    return "\n".join(lineas)


def referencia_corta(r: ResultadoSerie) -> str:
    s = r.serie
    return (f"{s['fuente_nombre']} · {s['indicador_nombre']} ({s['unidad']}) · {r.ambito.get('nombre')} "
            f"· {r.obs[0]['periodo']}–{r.obs[-1]['periodo']} · {s.get('archivo')}")
