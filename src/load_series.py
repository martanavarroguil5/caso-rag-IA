"""Normaliza todas las series descargadas en una base relacional SQLite (data/economia.db).

No usa la red: solo lee archivos de data/series/descargas/ y data/series/manual/.

Esquema (ver docs/arquitectura.md):
  fuentes(fuente_id PK, nombre, url, licencia)
  indicadores(indicador_id PK, nombre, descripcion)
  series(serie_id PK, indicador_id FK, fuente_id FK, codigo_original, nombre_original,
         unidad, anio_base, tipo_magnitud, frecuencia, definicion, archivo, url_descarga,
         fecha_descarga)
  ambitos(ambito_id PK, nombre, tipo [pais|agregado], definido_por, composicion, nota)
  observaciones(serie_id FK, ambito_id FK, periodo, anio, subperiodo, valor, nota,
                archivo, ubicacion)   UNIQUE(serie_id, ambito_id, periodo)

Los valores ausentes NO se guardan (no se confunden con ceros). Las marcas de la fuente
(provisional, estimado, ruptura de serie, previsión) se guardan en `nota`.

Uso:
    python -m src.load_series
"""
from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from datetime import date
from pathlib import Path

from src.common import (DB_PATH, DESCARGAS, SERIES_DIR, SOURCES, load_inventario, load_yaml,
                        log, rel)

ESQUEMA = """
DROP TABLE IF EXISTS observaciones; DROP TABLE IF EXISTS series; DROP TABLE IF EXISTS ambitos;
DROP TABLE IF EXISTS indicadores; DROP TABLE IF EXISTS fuentes;
CREATE TABLE fuentes (fuente_id TEXT PRIMARY KEY, nombre TEXT NOT NULL, url TEXT, licencia TEXT);
CREATE TABLE indicadores (indicador_id TEXT PRIMARY KEY, nombre TEXT NOT NULL, descripcion TEXT);
CREATE TABLE series (
  serie_id TEXT PRIMARY KEY, indicador_id TEXT NOT NULL REFERENCES indicadores,
  fuente_id TEXT NOT NULL REFERENCES fuentes, codigo_original TEXT, nombre_original TEXT,
  unidad TEXT NOT NULL, anio_base TEXT, tipo_magnitud TEXT, frecuencia TEXT DEFAULT 'A',
  definicion TEXT, archivo TEXT, url_descarga TEXT, fecha_descarga TEXT);
CREATE TABLE ambitos (ambito_id TEXT PRIMARY KEY, nombre TEXT, tipo TEXT, definido_por TEXT,
  composicion TEXT, nota TEXT);
CREATE TABLE observaciones (
  serie_id TEXT NOT NULL REFERENCES series, ambito_id TEXT NOT NULL REFERENCES ambitos,
  periodo TEXT NOT NULL, anio INTEGER NOT NULL, subperiodo INTEGER, valor REAL NOT NULL,
  nota TEXT, archivo TEXT, ubicacion TEXT, UNIQUE (serie_id, ambito_id, periodo));
CREATE INDEX idx_obs ON observaciones (serie_id, ambito_id, anio);
"""

# Eurostat usa ISO-2 (y EL para Grecia); se normaliza a ISO-3 como el resto de fuentes.
ISO2_ISO3 = {"ES": "ESP", "DE": "DEU", "FR": "FRA", "IT": "ITA", "PT": "PRT", "EL": "GRC",
             "IE": "IRL", "NL": "NLD", "BE": "BEL", "AT": "AUT", "FI": "FIN", "PL": "POL",
             "SE": "SWE", "DK": "DNK", "LU": "LUX", "HR": "HRV", "CY": "CYP", "EE": "EST",
             "LV": "LVA", "LT": "LTU", "MT": "MLT", "SK": "SVK", "SI": "SVN", "BG": "BGR",
             "CZ": "CZE", "HU": "HUN", "RO": "ROU"}
EA20 = "AUT BEL HRV CYP EST FIN FRA DEU GRC IRL ITA LVA LTU LUX MLT NLD PRT SVK SVN ESP"
EU27 = EA20 + " BGR CZE DNK HUN POL ROU SWE"
AGREGADOS_EUROSTAT = {
    "EA20": ("Euro area – 20 countries (Eurostat)", EA20,
             "Composición fija de 20 países aplicada a toda la serie (Eurostat)."),
    "EU27_2020": ("European Union – 27 countries from 2020 (Eurostat)", EU27,
                  "Composición fija de 27 países (desde 2020) aplicada a toda la serie (Eurostat)."),
}
METODO_BM = ("Agregado calculado por el Banco Mundial a partir de los países miembros "
             "(ver la metodología de agregados de los World Development Indicators).")
# Un agregado del Banco Mundial se marca como «cobertura incompleta» si ese año tienen dato menos
# del 90 % de los países que lo tenían en el mejor de los 10 años anteriores (comprobado: el
# comercio mundial de 2025 se agrega con 170 países frente a 219 en 2023 y salta de 57 a 68 % del PIB).
UMBRAL_COBERTURA = 0.9
MIEMBROS_COBERTURA = {"EMU": EA20, "EUU": EU27}


class Cargador:
    def __init__(self) -> None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(DB_PATH)
        self.con.executescript(ESQUEMA)
        self.inv = load_inventario()
        self.cat = load_yaml(SOURCES / "series.yaml")
        self.manual = {str(Path(a["archivo"]).as_posix()): a for a in
                       (load_yaml(SOURCES / "descargas_manuales.yaml").get("archivos") or [])}
        for fid, f in self.cat["fuentes"].items():
            self.con.execute("INSERT INTO fuentes VALUES (?,?,?,?)",
                             (fid, f["nombre"], f.get("url"), f.get("licencia")))
        for iid, i in self.cat["indicadores"].items():
            self.con.execute("INSERT INTO indicadores VALUES (?,?,?)", (iid, i["nombre"], i.get("descripcion")))

    # ------------------------------------------------------------ utilidades
    def meta_archivo(self, path: Path) -> dict:
        m = self.inv.get(rel(path)) or self.manual.get(rel(path)) or {}
        return {"url": m.get("url"), "fecha": str(m.get("fecha_descarga") or "")}

    def serie(self, s: dict, path: Path, unidad: str | None = None, anio_base: str | None = None,
              nombre_original: str | None = None) -> None:
        m = self.meta_archivo(path)
        self.con.execute(
            "INSERT OR REPLACE INTO series VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (s["id"], s["indicador"], s["fuente"], s.get("codigo") or s.get("dataset"),
             nombre_original, unidad or s["unidad"], anio_base or s.get("anio_base"),
             s.get("tipo_magnitud"), s.get("frecuencia", "A"), s.get("definicion"),
             rel(path), m["url"], m["fecha"]))

    def ambito(self, aid: str, nombre: str, tipo: str, por: str, composicion: str = "", nota: str = "") -> None:
        self.con.execute("INSERT OR IGNORE INTO ambitos VALUES (?,?,?,?,?,?)",
                         (aid, nombre, tipo, por, composicion, nota))

    def obs(self, filas: list[tuple]) -> int:
        self.con.executemany("INSERT OR REPLACE INTO observaciones VALUES (?,?,?,?,?,?,?,?,?)", filas)
        return len(filas)

    # ------------------------------------------------------------ Banco Mundial
    def banco_mundial(self, s: dict) -> int:
        carpeta = DESCARGAS / "banco_mundial" / s["codigo"]
        datos = next(iter(sorted(carpeta.glob("API_*.csv"))), None)
        meta = next(iter(sorted(carpeta.glob("Metadata_Country*.csv"))), None)
        if not datos:
            return 0
        lineas = datos.read_text(encoding="utf-8-sig").splitlines()
        inicio = next(i for i, linea in enumerate(lineas) if linea.startswith('"Country Name"'))
        filas_csv = list(csv.DictReader(lineas[inicio:]))
        nombre_ind = filas_csv[0]["Indicator Name"] if filas_csv else ""
        base = re.search(r"constant (\d{4})", nombre_ind)
        anio_base = base.group(1) if base else None
        unidad = s["unidad"] + (f" de {anio_base}" if anio_base and "constantes" in s["unidad"] else "")
        self.serie(s, datos, unidad=unidad, anio_base=anio_base, nombre_original=nombre_ind)

        regiones: dict[str, dict] = {}
        if meta:
            for r in csv.DictReader(io.StringIO(meta.read_text(encoding="utf-8-sig"))):
                regiones[r["Country Code"]] = r
        miembros: dict[str, list[str]] = {}
        for cod, r in regiones.items():
            for grupo in (r.get("Region"), r.get("IncomeGroup")):
                if grupo:
                    miembros.setdefault(grupo, []).append(cod)

        def es_pais(cod: str) -> bool:
            return bool(regiones.get(cod, {}).get("Region")) if regiones else len(cod) == 3

        # países con dato en cada año, para detectar agregados calculados con menos países de lo
        # habitual (p. ej. el último año, con muchos países aún sin publicar)
        con_dato: dict[int, set[str]] = {}
        for fila in filas_csv:
            if es_pais(fila["Country Code"]):
                for col, v in fila.items():
                    if col and col.isdigit() and v not in ("", None):
                        con_dato.setdefault(int(col), set()).add(fila["Country Code"])
        todos = {c for c in regiones if es_pais(c)} or set().union(*con_dato.values())

        salida = []
        for n, fila in enumerate(filas_csv, start=inicio + 2):
            cod, nombre = fila["Country Code"], fila["Country Name"]
            pais = es_pais(cod)
            comp = " ".join(sorted(miembros.get(nombre, []))) if not pais else ""
            self.ambito(cod, nombre, "pais" if pais else "agregado", "banco_mundial",
                        comp, "" if pais else METODO_BM)
            # miembros para medir la cobertura: los de la metadata; zona euro y UE con su composición
            # actual (solo para esta comprobación); el resto, todos los países
            grupo = set(comp.split()) or set(MIEMBROS_COBERTURA.get(cod, "").split()) or todos
            valores = [(int(c), float(v)) for c, v in fila.items() if c and c.isdigit() and v not in ("", None)]
            notas: dict[int, str] = {}
            if not pais:
                # solo los últimos años (los que aún esperan datos de muchos países): un hueco a mitad de
                # serie en un grupo pequeño no se marca
                for anio, _ in sorted(valores, reverse=True):
                    cobertura = len(con_dato.get(anio, set()) & grupo)
                    referencia = max((len(con_dato.get(a, set()) & grupo) for a in range(anio - 10, anio)), default=0)
                    if not referencia or cobertura >= UMBRAL_COBERTURA * referencia:
                        break
                    quien = (f"de los {len(grupo)} territorios del agregado" if grupo is not todos else
                             f"de los {len(grupo)} países del Banco Mundial (composición del agregado no detallada)")
                    notas[anio] = (f"cobertura incompleta: este año solo {cobertura} {quien} tienen dato "
                                   f"(hasta {referencia} en los 10 años anteriores); no comparable con años anteriores")
            salida += [(s["id"], cod, str(anio), anio, None, v, notas.get(anio), rel(datos), f"fila {n}, columna {anio}")
                       for anio, v in valores]
        return self.obs(salida)

    # ------------------------------------------------------------ FMI
    def fmi(self, s: dict) -> int:
        path = DESCARGAS / "fmi" / f"{s['codigo']}.json"
        if not path.exists():
            return 0
        nombres, paises = {}, set()
        for tipo in ("countries", "regions", "groups"):
            p = DESCARGAS / "fmi" / f"_{tipo}.json"
            if p.exists():
                for cod, d in (json.loads(p.read_text(encoding="utf-8")).get(tipo) or {}).items():
                    nombres[cod] = (d or {}).get("label") or cod
                    if tipo == "countries":
                        paises.add(cod)
        self.serie(s, path)
        anio_descarga = int((self.meta_archivo(path)["fecha"] or str(date.today()))[:4])
        valores = json.loads(path.read_text(encoding="utf-8")).get("values", {}).get(s["codigo"], {})
        salida = []
        for cod, serie in valores.items():
            es_pais = cod in paises
            self.ambito(cod, nombres.get(cod, cod), "pais" if es_pais else "agregado", "fmi_weo", "",
                        "" if es_pais else "Agregado o grupo definido por el FMI (WEO).")
            for anio, v in (serie or {}).items():
                if v is None:
                    continue
                a = int(anio)
                nota = ("previsión del FMI" if a >= anio_descarga
                        else "puede ser estimación del FMI" if a == anio_descarga - 1 else None)
                salida.append((s["id"], cod, str(a), a, None, float(v), nota, rel(path),
                               f"values.{s['codigo']}.{cod}.{anio}"))
        return self.obs(salida)

    # ------------------------------------------------------------ Eurostat (JSON-stat)
    def eurostat(self, s: dict) -> int:
        path = DESCARGAS / "eurostat" / f"{s['id']}.json"
        if not path.exists():
            return 0
        d = json.loads(path.read_text(encoding="utf-8"))
        ids, tam = d["id"], d["size"]
        cats = {}
        for dim in ids:
            idx = d["dimension"][dim]["category"]["index"]
            if isinstance(idx, list):
                idx = {c: i for i, c in enumerate(idx)}
            cats[dim] = {i: c for c, i in idx.items()}
        etiquetas_geo = d["dimension"]["geo"]["category"].get("label", {})
        etiquetas_unit = d["dimension"].get("unit", {}).get("category", {}).get("label", {})

        celdas = []
        for k_str, v in d.get("value", {}).items():
            k, pos = int(k_str), {}
            for dim, n in zip(reversed(ids), reversed(tam)):
                pos[dim] = cats[dim][k % n]
                k //= n
            celdas.append((pos, v, (d.get("status") or {}).get(k_str)))

        unidad_elegida = None
        if s.get("unidades_preferidas"):
            disponibles = {p.get("unit") for p, _, _ in celdas}
            unidad_elegida = next((u for u in s["unidades_preferidas"] if u in disponibles), None)
            if not unidad_elegida:
                log.warning("✗ %s: ninguna unidad preferida disponible (%s)", s["id"], disponibles)
                return 0
            celdas = [c for c in celdas if c[0].get("unit") == unidad_elegida]
        anio_base = None
        if unidad_elegida and (m := re.match(r"CLV(\d{2})", unidad_elegida)):
            anio_base = "20" + m.group(1)
        unidad = s["unidad"] + (f" (año de referencia {anio_base})" if anio_base else "")
        nombre_orig = etiquetas_unit.get(unidad_elegida or (s.get("filtros") or {}).get("unit", ""), "")
        self.serie(s, path, unidad=unidad, anio_base=anio_base, nombre_original=nombre_orig or None)

        salida = []
        for pos, v, status in celdas:
            if v is None:
                continue
            geo, t = pos["geo"], str(pos["time"])
            if geo in AGREGADOS_EUROSTAT:
                nombre, comp, nota = AGREGADOS_EUROSTAT[geo]
                self.ambito(geo, nombre, "agregado", "eurostat", comp, nota)
                aid = geo
            else:
                aid = ISO2_ISO3.get(geo, geo)
                self.ambito(aid, etiquetas_geo.get(geo, geo), "pais", "eurostat")
            mq = re.match(r"(\d{4})-?Q(\d)", t)
            periodo, anio, sub = (f"{mq.group(1)}-Q{mq.group(2)}", int(mq.group(1)), int(mq.group(2))) \
                if mq else (t, int(t[:4]), None)
            notas = {"p": "provisional", "e": "estimado", "b": "ruptura de serie", "f": "previsión",
                     "d": "definición distinta", "u": "baja fiabilidad"}
            nota = ", ".join(notas.get(c, c) for c in (status or "")) or None
            salida.append((s["id"], aid, periodo, anio, sub, float(v), nota, rel(path),
                           f"geo={geo}, time={t}"))
        return self.obs(salida)

    # ------------------------------------------------------------ FRED
    def fred(self, s: dict) -> int:
        path = DESCARGAS / "fred" / f"{s['codigo']}.csv"
        if not path.exists():
            return 0
        self.serie(s, path)
        aid = s.get("ambito", "USA")
        self.ambito(aid, s.get("ambito_nombre", "United States"), "pais", "fred")
        salida = []
        lector = csv.reader(io.StringIO(path.read_text(encoding="utf-8-sig")))
        next(lector, None)
        for n, fila in enumerate(lector, start=2):
            if len(fila) < 2 or fila[1] in ("", "."):
                continue
            f, v = fila[0], float(fila[1])
            if s.get("frecuencia", "A") == "M":
                periodo, sub = f[:7], int(f[5:7])
            else:
                periodo, sub = f[:4], None
            salida.append((s["id"], aid, periodo, int(f[:4]), sub, v, None, rel(path), f"fila {n}"))
        return self.obs(salida)

    # ------------------------------------------------------------ Maddison (Excel)
    def maddison(self, s: dict) -> int:
        from openpyxl import load_workbook

        archivos = sorted((DESCARGAS / "maddison").glob("*.xlsx"))
        if not archivos:
            return 0
        path = archivos[-1]
        libro = load_workbook(path, read_only=True, data_only=True)
        hoja = next((h for h in libro.worksheets if h.title.lower().startswith("full")), libro.worksheets[0])
        filas = hoja.iter_rows(values_only=True)
        cab = [str(c).strip().lower() if c is not None else "" for c in next(filas)]
        # columna (gdppc por defecto) × columna2 opcional × factor: p. ej. PIB total = gdppc · pop (miles) / 1000
        try:
            i_cod, i_pais, i_anio, i_val = (cab.index("countrycode"), cab.index("country"),
                                            cab.index("year"), cab.index(s.get("columna", "gdppc")))
            i_val2 = cab.index(s["columna2"]) if s.get("columna2") else None
        except ValueError:
            log.warning("✗ Maddison: columnas inesperadas en %s: %s", path.name, cab)
            return 0
        self.serie(s, path)
        salida = []
        for n, f in enumerate(filas, start=2):
            if f[i_val] is None or f[i_anio] is None or (i_val2 is not None and f[i_val2] is None):
                continue
            v = float(f[i_val]) * (float(f[i_val2]) if i_val2 is not None else 1) * s.get("factor", 1)
            self.ambito(f[i_cod], f[i_pais], "pais", "maddison")
            a = int(f[i_anio])
            salida.append((s["id"], f[i_cod], str(a), a, None, v, None, rel(path),
                           f"hoja {hoja.title}, fila {n}"))
        libro.close()
        return self.obs(salida)

    # ------------------------------------------------------------ Jordà-Schularick-Taylor (Excel)
    def jst(self, s: dict) -> int:
        """Una columna de JST tal cual (× factor) o derivada con código: variación anual o ratio sobre el PIB."""
        from openpyxl import load_workbook

        archivos = sorted((DESCARGAS / "jst").glob("*.xlsx"))
        if not archivos:
            return 0
        path = archivos[-1]
        libro = load_workbook(path, read_only=True, data_only=True)
        hoja = libro.worksheets[0]
        it = hoja.iter_rows(values_only=True)
        cab = [str(c) if c is not None else "" for c in next(it)]
        filas = [(n, dict(zip(cab, f))) for n, f in enumerate(it, start=2)]
        libro.close()
        necesarias = {"year", "country", "iso", "gdp", s.get("columna"), s.get("columna2"), *(s.get("columnas") or [])} - {None}
        if not necesarias <= set(cab):
            log.warning("✗ JST: faltan columnas %s en %s", necesarias - set(cab), path.name)
            return 0
        self.serie(s, path)

        def num(x):
            return float(x) if isinstance(x, (int, float)) else None

        calculo, salida = s.get("calculo"), []
        anterior: dict[str, tuple[int, int, float]] = {}   # iso -> (año, fila, valor) del año previo
        for n, f in sorted(filas, key=lambda t: (t[1]["iso"], t[1]["year"])):
            iso, anio = f["iso"], int(f["year"])
            if calculo == "ratio_pib":
                partes, gdp = [num(f[c]) for c in s["columnas"]], num(f["gdp"])
                v = 100 * sum(partes) / gdp if None not in partes and gdp else None
                ubic = f"hoja {hoja.title}, fila {n} ({s['codigo']})"
            else:
                v = num(f[s["columna"]])
                if v is not None and s.get("columna2"):
                    c2 = num(f[s["columna2"]])
                    v = v * c2 if c2 is not None else None
                if v is not None and s.get("factor"):
                    v *= s["factor"]
                ubic = f"hoja {hoja.title}, fila {n}"
                if calculo == "variacion":
                    previo = anterior.get(iso)
                    anterior[iso] = (anio, n, v) if v is not None else None
                    if v is None or not previo or previo[0] != anio - 1 or previo[2] <= 0:
                        continue
                    v, ubic = 100 * (v / previo[2] - 1), f"hoja {hoja.title}, filas {previo[1]} y {n} ({s['codigo']})"
            if v is None or ("solo_valor" in s and v != s["solo_valor"]):   # eventos: solo los años en que ocurren
                continue
            self.ambito(iso, f["country"], "pais", "jst")
            salida.append((s["id"], iso, str(anio), anio, None, v, None, rel(path), ubic))
        return self.obs(salida)

    # ------------------------------------------------------------ CSV / Excel manuales
    def manuales(self) -> int:
        carpeta = SERIES_DIR / "manual"
        total = 0
        for path in sorted(carpeta.glob("*")):
            if path.suffix.lower() == ".csv":
                texto = path.read_text(encoding="utf-8-sig")
                dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t")
                filas = [(f"fila {n}", r) for n, r in enumerate(csv.DictReader(io.StringIO(texto), dialect=dialecto), 2)]
            elif path.suffix.lower() == ".xlsx":
                from openpyxl import load_workbook

                libro = load_workbook(path, read_only=True, data_only=True)
                filas = []
                for hoja in libro.worksheets:
                    it = hoja.iter_rows(values_only=True)
                    cab = [str(c) if c is not None else "" for c in next(it, ())]
                    filas += [(f"hoja {hoja.title}, fila {n}", dict(zip(cab, f))) for n, f in enumerate(it, 2)]
                libro.close()
            else:
                continue
            for ubic, r in filas:
                try:
                    valor = float(str(r["valor"]).replace(",", "."))
                    anio = int(float(str(r["anio"])))
                except (KeyError, TypeError, ValueError):
                    continue
                ind = str(r["indicador"]).strip()
                ind_id = ind if ind in self.cat["indicadores"] else re.sub(r"\W+", "_", ind.lower())
                self.con.execute("INSERT OR IGNORE INTO indicadores VALUES (?,?,?)", (ind_id, ind, None))
                fuente = str(r.get("fuente") or "manual")
                fid = re.sub(r"\W+", "_", fuente.lower())[:40]
                self.con.execute("INSERT OR IGNORE INTO fuentes VALUES (?,?,?,?)", (fid, fuente, r.get("url"), None))
                unidad_slug = re.sub(r"\W+", "_", str(r["unidad"]).lower())
                sid = f"manual_{fid}_{ind_id}_{unidad_slug}"[:120]
                self.con.execute(
                    "INSERT OR IGNORE INTO series VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (sid, ind_id, fid, None, ind, str(r["unidad"]), r.get("anio_base"), None, "A", None,
                     rel(path), r.get("url"), str(r.get("fecha_descarga") or "")))
                amb = str(r["ambito"]).strip()
                self.ambito(amb, amb, "pais" if len(amb) == 3 and amb.isupper() else "agregado", fid)
                total += self.obs([(sid, amb, str(anio), anio, None, valor, None, rel(path), ubic)])
        return total

    def cargar(self) -> None:
        funciones = {"banco_mundial": self.banco_mundial, "fmi_weo": self.fmi, "eurostat": self.eurostat,
                     "fred": self.fred, "maddison": self.maddison, "jst": self.jst}
        for s in self.cat["series"]:
            try:
                n = funciones[s["fuente"]](s)
            except Exception as e:  # noqa: BLE001
                log.error("✗ %s: %s", s["id"], e)
                continue
            (log.info if n else log.warning)("%s %s: %d observaciones", "✓" if n else "·", s["id"], n)
        n = self.manuales()
        if n:
            log.info("✓ series manuales: %d observaciones", n)
        # series sin observaciones (no descargadas) fuera, para no anunciarlas al planificador
        self.con.execute("DELETE FROM series WHERE serie_id NOT IN (SELECT DISTINCT serie_id FROM observaciones)")
        self.con.commit()
        tot = self.con.execute("SELECT COUNT(*), COUNT(DISTINCT serie_id), COUNT(DISTINCT ambito_id) FROM observaciones").fetchone()
        log.info("Base %s: %d observaciones, %d series, %d ámbitos", DB_PATH.name, *tot)


def registrar_descargas_manuales() -> None:
    """Anota en el inventario los archivos descargados a mano (URL y fecha de descarga)."""
    from src.common import ROOT, register_file

    for a in load_yaml(SOURCES / "descargas_manuales.yaml").get("archivos") or []:
        path = ROOT / a["archivo"]
        if not path.exists():
            log.warning("Descarga manual anotada pero no encontrada: %s", a["archivo"])
            continue
        register_file(path, {"title": a.get("titulo") or path.name, "url": a.get("url"),
                             "pagina": a.get("pagina"), "fecha_descarga": str(a["fecha_descarga"]),
                             "tipo_fuente": a.get("tipo_fuente", "serie/manual"), "lang": "en"})


def main() -> None:
    registrar_descargas_manuales()
    Cargador().cargar()


if __name__ == "__main__":
    main()
