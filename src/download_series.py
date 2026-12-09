"""PASO DE INGESTA: descarga las series de sources/series.yaml a data/series/descargas/.

Se ejecuta UNA vez antes de la demo (o cuando se quiera actualizar el corpus). La
aplicación de consulta nunca descarga nada: solo lee la base SQLite generada después
con `python -m src.load_series`.

Cada archivo descargado queda en el inventario con su URL exacta y la fecha de descarga.

  Banco Mundial -> ZIP oficial con CSV de datos + CSV de metadatos de países (regiones)
  FMI WEO       -> JSON de la API DataMapper (+ nombres de países, regiones y grupos)
  Eurostat      -> JSON-stat de la API de difusión
  FRED          -> CSV oficial de fredgraph

Uso:
    python -m src.download_series            # todo
    python -m src.download_series --solo eurostat
"""
from __future__ import annotations

import argparse
import io
import zipfile

from src.common import DESCARGAS, SOURCES, http_session, load_yaml, log, register_file

BM_URL = "https://api.worldbank.org/v2/en/indicator/{codigo}"
FMI_URL = "https://www.imf.org/external/datamapper/api/v1/{codigo}"
EUROSTAT_URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{dataset}"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"

# Ámbitos que se piden a Eurostat (códigos de Eurostat: Grecia = EL)
EUROSTAT_GEOS = ["EA20", "EU27_2020", "ES", "DE", "FR", "IT", "PT", "EL", "IE", "NL",
                 "BE", "AT", "FI", "PL", "SE", "DK"]


def guardar(path, contenido: bytes, url: str, fuente: str, serie: dict | None, desc: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(contenido)
    register_file(path, {"title": desc, "url": url, "tipo_fuente": f"serie/{fuente}",
                         "editor": fuente, "serie_id": serie["id"] if serie else None,
                         "lang": "en"})


def banco_mundial(s, serie: dict) -> None:
    r = s.get(BM_URL.format(codigo=serie["codigo"]), params={"downloadformat": "csv"}, timeout=120)
    r.raise_for_status()
    carpeta = DESCARGAS / "banco_mundial" / serie["codigo"]
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        for nombre in z.namelist():
            if nombre.lower().endswith(".csv"):
                guardar(carpeta / nombre, z.read(nombre), r.url, "banco_mundial", serie,
                        f"Banco Mundial WDI {serie['codigo']} ({nombre})")


def fmi(s, serie: dict) -> None:
    r = s.get(FMI_URL.format(codigo=serie["codigo"]), timeout=120)
    r.raise_for_status()
    r.json()  # valida que es JSON
    guardar(DESCARGAS / "fmi" / f"{serie['codigo']}.json", r.content, r.url, "fmi_weo", serie,
            f"FMI WEO DataMapper {serie['codigo']}")


def fmi_nombres(s) -> None:
    """Nombres de países, regiones y grupos del FMI (para etiquetar ámbitos)."""
    for tipo in ("countries", "regions", "groups"):
        try:
            r = s.get(FMI_URL.format(codigo=tipo), timeout=60)
            r.raise_for_status()
            guardar(DESCARGAS / "fmi" / f"_{tipo}.json", r.content, r.url, "fmi_weo", None,
                    f"FMI DataMapper: lista de {tipo}")
        except Exception as e:  # noqa: BLE001
            log.warning("FMI %s: %s", tipo, e)


def eurostat(s, serie: dict) -> None:
    params = [("format", "JSON"), ("lang", "EN")] + [("geo", g) for g in EUROSTAT_GEOS]
    params += [(k, v) for k, v in (serie.get("filtros") or {}).items()]
    r = s.get(EUROSTAT_URL.format(dataset=serie["dataset"]), params=params, timeout=180)
    r.raise_for_status()
    datos = r.json()
    if "value" not in datos:
        raise RuntimeError(f"respuesta sin datos: {str(datos)[:300]}")
    guardar(DESCARGAS / "eurostat" / f"{serie['id']}.json", r.content, r.url, "eurostat", serie,
            f"Eurostat {serie['dataset']} {serie.get('filtros', {})}")


def fred(s, serie: dict) -> None:
    r = s.get(FRED_URL, params={"id": serie["codigo"]}, timeout=120)
    r.raise_for_status()
    if not r.text.strip() or "<html" in r.text[:200].lower():
        raise RuntimeError("FRED no devolvió un CSV")
    guardar(DESCARGAS / "fred" / f"{serie['codigo']}.csv", r.content, r.url, "fred", serie,
            f"FRED {serie['codigo']}")


DESCARGADORES = {"banco_mundial": banco_mundial, "fmi_weo": fmi, "eurostat": eurostat, "fred": fred}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", choices=list(DESCARGADORES), help="descargar solo una fuente")
    args = ap.parse_args()

    cat = load_yaml(SOURCES / "series.yaml")
    s = http_session()
    fallos = []
    if not args.solo or args.solo == "fmi_weo":
        fmi_nombres(s)
    for serie in cat["series"]:
        fn = DESCARGADORES.get(serie["fuente"])
        if fn is None or (args.solo and serie["fuente"] != args.solo):
            continue  # maddison y manual: descarga a mano
        try:
            fn(s, serie)
            log.info("✓ %s", serie["id"])
        except Exception as e:  # noqa: BLE001
            fallos.append(f"{serie['id']}: {e}")
            log.warning("✗ %s: %s", serie["id"], e)
    if fallos:
        log.warning("Series con error (revisa códigos en sources/series.yaml):\n  %s", "\n  ".join(fallos))
    log.info("Siguiente paso: python -m src.load_series")


if __name__ == "__main__":
    main()
