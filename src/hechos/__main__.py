"""Uso:
    python -m src.hechos todo                 # extraer + citas + agrupar + informe + hoja de revisión
    python -m src.hechos extraer              # paso 1
    python -m src.hechos citas                # paso 2
    python -m src.hechos agrupar              # paso 3 (aplica las revisiones guardadas)
    python -m src.hechos revision-exportar    # paso 4: Excel con discrepancias
    python -m src.hechos revision-importar    # paso 4: guarda las decisiones del Excel
    python -m src.hechos informe              # data/hechos/informe.md
"""
import sys

from src.hechos import agrupacion, citas, extraccion, revision

PASOS = {
    "extraer": extraccion.main,
    "citas": citas.main,
    "agrupar": agrupacion.main,
    "revision-exportar": revision.exportar,
    "revision-importar": revision.importar,
    "informe": revision.informe,
}

orden = sys.argv[1] if len(sys.argv) > 1 else "todo"
if orden == "todo":
    for paso in ("extraer", "citas", "agrupar", "informe", "revision-exportar"):
        PASOS[paso]()
elif orden in PASOS:
    PASOS[orden]()
else:
    print(__doc__)
