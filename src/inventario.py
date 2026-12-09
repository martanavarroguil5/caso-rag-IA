"""Genera docs/inventario_fuentes.md (entregable: inventario de fuentes) a partir del
inventario de archivos descargados y de la base de datos de series.

Uso:
    python -m src.inventario
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from datetime import datetime

from src.common import DB_PATH, ROOT, load_inventario


def main() -> None:
    inv = load_inventario()
    lineas = ["# Inventario de fuentes", "",
              f"Generado automáticamente el {datetime.now():%Y-%m-%d %H:%M} con `python -m src.inventario`.", "",
              "## Resumen por tipo de fuente y formato", "", "| Tipo de fuente | Formato | Archivos |", "|---|---|---|"]
    conteo = Counter((m.get("tipo_fuente", "?"), m.get("formato", "?")) for m in inv.values())
    lineas += [f"| {t} | {f} | {n} |" for (t, f), n in sorted(conteo.items())]

    lineas += ["", "## Documentos (PDF y TXT)", "",
               "| Archivo | Título | Editor / autor | Idioma | URL de origen | Fecha de descarga |", "|---|---|---|---|---|---|"]
    for archivo, m in inv.items():
        if m.get("tipo_fuente", "").startswith("serie/"):
            continue
        lineas.append(f"| `{archivo}` | {m.get('title', '')} | {m.get('editor') or m.get('autor') or ''} | "
                      f"{m.get('lang', '')} | {m.get('url') or '**FALTA**'} | {str(m.get('fecha_descarga', ''))[:10]} |")

    if DB_PATH.exists():
        con = sqlite3.connect(DB_PATH)
        lineas += ["", "## Series estadísticas (base de datos `data/economia.db`)", "",
                   "| Serie | Indicador | Fuente | Unidad | Año base | Periodo | Ámbitos | Archivo | URL | Descarga |",
                   "|---|---|---|---|---|---|---|---|---|---|"]
        for row in con.execute("""SELECT s.serie_id, i.nombre, f.nombre, s.unidad, s.anio_base, MIN(o.periodo), MAX(o.periodo),
                                  COUNT(DISTINCT o.ambito_id), s.archivo, s.url_descarga, s.fecha_descarga
                                  FROM series s JOIN indicadores i USING(indicador_id) JOIN fuentes f USING(fuente_id)
                                  JOIN observaciones o USING(serie_id) GROUP BY s.serie_id ORDER BY i.nombre"""):
            sid, ind, fue, uni, base, p0, p1, n, arch, url, fecha = row
            lineas.append(f"| `{sid}` | {ind} | {fue} | {uni} | {base or ''} | {p0}–{p1} | {n} | `{arch}` | "
                          f"{(url or '')[:80]} | {str(fecha or '')[:10]} |")

    salida = ROOT / "docs" / "inventario_fuentes.md"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(salida)


if __name__ == "__main__":
    main()
