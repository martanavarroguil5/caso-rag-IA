"""Paso 4: revisión humana de discrepancias e informe.

  exportar -> data/hechos/revision_discrepancias.xlsx con una fila por grupo en discrepancia:
              qué fuentes dicen qué (citas literales), y columnas para decidir.
  importar -> lee las decisiones del Excel y las guarda en data/hechos/revisiones.json.
              Se aplican al volver a agrupar (aunque el grupo cambie un poco: basta con que
              comparta al menos la mitad de sus hechos).

Decisiones posibles (columna "decision"):
  error_de_fuente        una fuente se equivoca; en "nota", cuál es la versión correcta y por qué

IMPORTANTE: la nota se envía al LLM junto con las citas, así que debe apoyarse en las fuentes
del corpus (p. ej. "coinciden Fed History y FMI WEO 2009, p. 12"), no en opiniones del equipo.
  definicion_distinta    ambas son correctas: miden cosas distintas (nominal/real, IPC/IPCA...)
  debate_interpretativo  interpretaciones historiográficas distintas, ambas legítimas
  falso_positivo         no hay contradicción real (p. ej. la frase habla de dos cifras distintas)
  grupo_incorrecto       las frases no hablan del mismo hecho: el grupo no se usa
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from src.common import log
from src.hechos import GRUPOS_JSON, INFORME_MD, REVISION_XLSX, REVISIONES_JSON, escribir_json, leer_json

DECISIONES = ["error_de_fuente", "definicion_distinta", "debate_interpretativo", "falso_positivo", "grupo_incorrecto"]
COLUMNAS = ["grupo_id", "fecha", "tipo", "detalle de la discrepancia", "qué dice cada fuente (citas literales)",
            "decision", "nota", "revisor"]


def describir(d: dict) -> str:
    if d["tipo"] == "fecha":
        return "Fechas distintas: " + "; ".join(f"{iso} según {', '.join(f)}" for iso, f in d["valores"].items())
    return (f"Cifras distintas ({d['unidad']}): "
            + "; ".join(f"{v:g} según {f}" for f, v in d["valores"].items()))


def exportar() -> None:
    grupos = leer_json(GRUPOS_JSON, {}).get("grupos", [])
    pendientes = [g for g in grupos if g["estado"] == "discrepancia"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Discrepancias"
    ws.append(COLUMNAS)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="7F1D1D")
    for g in pendientes:
        citas = "\n\n".join(f"[{c['fuente']}] {c['title']} · {c['ubicacion']}\n«{c['cita']}»" for c in g["citas"])
        ws.append([g["grupo_id"], g["fecha"], ", ".join(d["tipo"] for d in g["discrepancias"]),
                   "\n".join(describir(d) for d in g["discrepancias"]), citas, "", "", ""])
    dv = DataValidation(type="list", formula1='"' + ",".join(DECISIONES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"F2:F{max(2, len(pendientes) + 1)}")
    for col, ancho in zip("ABCDEFGH", [14, 12, 10, 50, 100, 22, 40, 12]):
        ws.column_dimensions[col].width = ancho
    for fila in ws.iter_rows(min_row=2):
        for c in fila:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    REVISION_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(REVISION_XLSX)
    log.info("%d discrepancias para revisar en %s", len(pendientes), REVISION_XLSX)


def importar() -> None:
    if not REVISION_XLSX.exists():
        raise SystemExit(f"No existe {REVISION_XLSX}")
    grupos = {g["grupo_id"]: g for g in leer_json(GRUPOS_JSON, {}).get("grupos", [])}
    revisiones = leer_json(REVISIONES_JSON, [])
    ws = load_workbook(REVISION_XLSX).active
    nuevas = 0
    for fila in ws.iter_rows(min_row=2, values_only=True):
        gid, decision, nota, revisor = fila[0], fila[5], fila[6], fila[7]
        if not gid or not decision:
            continue
        if decision not in DECISIONES:
            log.warning("Decisión no válida en %s: %s", gid, decision)
            continue
        if gid not in grupos:
            log.warning("Grupo %s ya no existe (vuelve a exportar la hoja)", gid)
            continue
        miembros = grupos[gid]["miembros"]
        revisiones = [r for r in revisiones if set(r["miembros"]) != set(miembros)]
        revisiones.append({"grupo_id": gid, "miembros": miembros, "decision": decision, "nota": nota or "",
                           "revisor": revisor or "", "fecha_revision": datetime.now().isoformat(timespec="seconds")})
        nuevas += 1
    escribir_json(REVISIONES_JSON, revisiones)
    log.info("%d decisiones importadas (%d en total). Vuelve a ejecutar: python -m src.hechos agrupar",
             nuevas, len(revisiones))


def informe() -> None:
    datos = leer_json(GRUPOS_JSON, {})
    grupos = datos.get("grupos", [])
    estados = Counter(g["estado"] for g in grupos)
    fuentes = Counter(f for g in grupos for f in g["fuentes"])
    lineas = ["# Base de hechos contrastados", "", f"Generado: {datetime.now():%Y-%m-%d %H:%M}", "",
              f"- Hechos extraídos: {datos.get('n_hechos', 0)} (fechados: {datos.get('n_hechos_fechados', 0)})",
              f"- Grupos con ≥ 2 hechos: {len(grupos)}", ""]
    lineas += [f"- **{e}**: {n}" for e, n in estados.most_common()]
    lineas += ["", "## Fuentes que más aportan a grupos", ""] + [f"- {f}: {n}" for f, n in fuentes.most_common(15)]
    lineas += ["", "## Discrepancias pendientes de revisión", ""]
    for g in [g for g in grupos if g["estado"] == "discrepancia"][:100]:
        lineas.append(f"### {g['grupo_id']} · {g['fecha']}")
        lineas += [f"- {describir(d)}" for d in g["discrepancias"]]
        lineas += [f"  - [{c['fuente']}] «{c['cita'][:250]}»" for c in g["citas"][:6]]
        lineas.append("")
    lineas += ["## Ejemplos de consenso (varias fuentes independientes)", ""]
    for g in [g for g in grupos if g["estado"] == "consenso"][:30]:
        lineas.append(f"- {g['fecha']} · {g['n_fuentes']} fuentes ({', '.join(g['fuentes'])}): «{g['resumen'][:200]}»")
    INFORME_MD.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    log.info("Informe: %s", INFORME_MD)
