"""Aplicación conversacional en la terminal.

Uso:
    python -m src.chat                          # modo conversación
    python -m src.chat "¿Qué fue Bretton Woods?"  # una sola pregunta

Comandos dentro del chat:
    /evidencias   todas las evidencias recuperadas en la última respuesta (texto completo)
    /prompt       mensajes exactos enviados al LLM en la última respuesta
    /plan         plan de búsqueda de la última respuesta
    /excel N      exporta las N últimas respuestas a Excel (plantilla de la demo)
    /salir
"""
from __future__ import annotations

import sys

from src.orchestrator import Asistente, Respuesta, formatear_fuentes

LINEA = "─" * 90


def mostrar(r: Respuesta) -> None:
    print(f"\n{LINEA}\n{r.texto}\n")
    citadas = formatear_fuentes(r)
    if citadas:
        print("Fuentes citadas:\n" + citadas)
    elif r.evidencias:
        print(f"(Se recuperaron {len(r.evidencias)} evidencias; ninguna citada. /evidencias para verlas)")
    if r.avisos:
        print("\nAvisos de validación:\n- " + "\n- ".join(r.avisos))
    lat = ", ".join(f"{k} {v}s" for k, v in r.latencias.items())
    print(f"\n[{r.tipo or '-'} · abstención: {r.abstencion} · {r.llm} · {lat}]\n{LINEA}")


def main() -> None:
    print("Cargando modelos e índices...")
    asistente = Asistente()
    _ = asistente.retriever  # carga ya el modelo de embeddings e índices (si no, la 1.ª pregunta tarda ~30 s más)
    ultima: Respuesta | None = None
    if len(sys.argv) > 1:
        mostrar(asistente.responder(" ".join(sys.argv[1:])))
        return
    print("Asistente de historia económica (1900-actualidad). Escribe /salir para terminar.")
    while True:
        try:
            q = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        if q in ("/salir", "/exit", "/quit"):
            break
        if q.startswith("/"):
            if not ultima and not q.startswith("/excel"):
                print("Todavía no hay ninguna respuesta.")
                continue
            if q == "/evidencias":
                for e in ultima.evidencias:
                    print(f"\n[{e.n}] {e.referencia}\n{e.texto}")
            elif q == "/prompt":
                for m in ultima.mensajes_llm:
                    print(f"\n===== LLAMADA: {m['llamada']}\n--- SYSTEM ---\n{m['system']}\n--- USER ---\n{m['user']}"
                          f"\n--- RESPUESTA DEL MODELO ---\n{m.get('respuesta', '')}")
            elif q == "/plan":
                print(ultima.plan)
            elif q.startswith("/excel"):
                from src.export_excel import exportar
                partes = q.split()
                print("Guardado en", exportar(int(partes[1]) if len(partes) > 1 else 5))
            else:
                print(__doc__)
            continue
        ultima = asistente.responder(q)
        mostrar(ultima)


if __name__ == "__main__":
    main()
