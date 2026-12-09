"""Interfaz web de la aplicación conversacional (Streamlit).

Uso:
    streamlit run app.py

Muestra, para cada respuesta: el texto con citas [n], las fuentes citadas, TODAS las
evidencias recuperadas, gráficos de las series consultadas, los mensajes exactos enviados al
LLM, los avisos de validación y la latencia de cada etapa.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import series_engine
from src.orchestrator import Asistente, Respuesta, formatear_fuentes

st.set_page_config(page_title="La memoria económica · RAG", page_icon="📈", layout="wide")


@st.cache_resource(show_spinner="Cargando modelo de embeddings, índices y base de datos…")
def asistente() -> Asistente:
    a = Asistente()
    _ = a.retriever  # carga el modelo de embeddings una sola vez
    return a


def grafico(r: Respuesta) -> None:
    filas = []
    for e in r.evidencias:
        if e.tipo != "serie":
            continue
        con = series_engine.conexion()
        s = con.execute("SELECT s.unidad, f.nombre fuente FROM series s JOIN fuentes f USING(fuente_id) WHERE serie_id=?",
                        (e.meta["serie_id"],)).fetchone()
        plan = next((p for p in r.plan.get("series", []) if e.meta["ambito"] in p["ambitos"]), {})
        for o in con.execute("SELECT periodo, valor FROM observaciones WHERE serie_id=? AND ambito_id=? "
                             "AND anio BETWEEN ? AND ? ORDER BY anio, subperiodo",
                             (e.meta["serie_id"], e.meta["ambito"], plan.get("desde") or 1800, plan.get("hasta") or 2100)):
            filas.append({"periodo": o["periodo"], "valor": o["valor"],
                          "serie": f"[{e.n}] {e.meta['ambito']} · {s['fuente']}", "unidad": s["unidad"]})
    if not filas:
        return
    df = pd.DataFrame(filas)
    for unidad, grupo in df.groupby("unidad"):
        st.caption(f"Unidad: {unidad}")
        st.line_chart(grupo.pivot_table(index="periodo", columns="serie", values="valor"))


ABSTENCION = {"no": "✅ respondida", "parcial": "🟡 respuesta parcial", "total": "⛔ abstención"}


def fuente_md(e) -> str:
    """Fuente citada en Markdown, con la URL como enlace si la hay."""
    url = e.meta.get("url") or e.meta.get("url_descarga")
    ref = e.referencia.replace(f" · {url}", "") if url else e.referencia
    return f"- **[{e.n}]** {ref}" + (f" · [abrir fuente]({url})" if url else "")


def mostrar(r: Respuesta) -> None:
    st.markdown(r.texto)
    citadas = r.referencias_citadas()
    if citadas:
        st.markdown("**Fuentes citadas**\n" + "\n".join(fuente_md(e) for e in citadas))
    if r.avisos:
        st.warning("**Avisos de validación**\n\n- " + "\n- ".join(r.avisos))
    etapas = " · ".join(f"{k.replace('_', ' ')} {v} s" for k, v in r.latencias.items() if k != "total")
    st.caption(f"{ABSTENCION.get(r.abstencion, r.abstencion)} · {r.tipo or '-'} · "
               f"**{r.latencias.get('total', '-')} s** ({etapas})")
    if any(e.tipo == "serie" for e in r.evidencias):
        with st.expander("📊 Series consultadas"):
            grafico(r)
    with st.expander(f"🔎 Todas las evidencias recuperadas ({len(r.evidencias)})"):
        for e in r.evidencias:
            sim = e.meta.get("similitud")
            st.markdown(f"**[{e.n}] {e.referencia}**" + (f"  · similitud {sim}" if sim is not None else ""))
            st.text(e.texto)
    with st.expander("🧠 Qué se envió al LLM"):
        st.caption(f"Modelo: {r.llm}")
        st.json(r.plan)
        for m in r.mensajes_llm:
            st.markdown(f"**Llamada: {m['llamada']}**")
            st.text_area("system", m["system"], height=150, key=f"{id(r)}{m['llamada']}s")
            st.text_area("user", m["user"], height=250, key=f"{id(r)}{m['llamada']}u")
            st.text_area("respuesta del modelo", m.get("respuesta", ""), height=150, key=f"{id(r)}{m['llamada']}r")


st.title("📈 La memoria económica")
st.caption("Asistente RAG de historia económica (1900–actualidad). Responde solo con evidencias de las "
           "fuentes incorporadas y cita cada afirmación.")

a = asistente()  # fuera de la barra lateral: así el aviso de carga se ve aunque esté plegada
with st.sidebar:
    st.markdown(f"**LLM:** `{a.llm.descripcion}`")
    st.markdown(f"**Umbral de similitud:** {a.rcfg['umbral_similitud']}")
    if st.button("Exportar últimas 5 respuestas a Excel"):
        from src.export_excel import exportar
        st.success(f"Guardado en {exportar(5)}")
    if st.button("Borrar conversación"):
        st.session_state.historial = []

st.session_state.setdefault("historial", [])
for r in st.session_state.historial:
    with st.chat_message("user"):
        st.markdown(r.pregunta)
    with st.chat_message("assistant"):
        mostrar(r)

EJEMPLOS = [
    "¿Qué factores contribuyeron a la Gran Depresión?",
    "¿Cómo evolucionó el desempleo en España entre 2008 y 2015?",
    "¿Qué relación hubo entre las crisis del petróleo y la inflación de los setenta?",
    "¿Quién ganó el Mundial de 2010?",
]
pregunta = st.chat_input("Pregunta sobre historia económica…")
if not st.session_state.historial and not pregunta:
    st.markdown("**Prueba con un ejemplo** (o escribe tu pregunta abajo):")
    for i, ej in enumerate(EJEMPLOS):
        if st.button(ej, key=f"ej{i}"):
            pregunta = ej

if pregunta:
    with st.chat_message("user"):
        st.markdown(pregunta)
    with st.chat_message("assistant"):
        with st.spinner("Buscando evidencias y redactando…"):
            r = asistente().responder(pregunta)
        mostrar(r)
    st.session_state.historial.append(r)
