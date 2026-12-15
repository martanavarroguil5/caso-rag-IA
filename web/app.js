/* La memoria económica · interfaz web (sin dependencias externas). */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const h = (tag, attrs = {}, ...hijos) => {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "html") el.innerHTML = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v);
  }
  for (const c of hijos.flat()) if (c != null) el.append(c instanceof Node ? c : document.createTextNode(c));
  return el;
};
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const NUM = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 3 });
const ENT = new Intl.NumberFormat("es-ES");
const MOV_REDUCIDO = matchMedia("(prefers-reduced-motion: reduce)").matches;
const COLORES = ["#e9b949", "#4fd1c5", "#a78bfa", "#ff7a6b", "#5ee6a0", "#7aa2ff", "#f472b6", "#fbbf24"];
const NO_EVIDENCIA = "No dispongo de evidencia suficiente para responder";

const estado = { respuestas: [], activa: -1, ocupada: false, filtro: "citadas" };

/* ================================================================== fondo animado */
(function fondo() {
  const cv = $("#fondo"), ctx = cv.getContext("2d");
  let w, h2, dpr, lineas = [], desplaz = 0, ultimo = 0;
  const paso = 7;
  function nueva(color, alfa, vol, base) {
    const pts = []; let y = base;
    for (let i = 0; i < Math.ceil(w / paso) + 40; i++) { y += (Math.random() - .5) * vol + (base - y) * .015; pts.push(y); }
    return { color, alfa, vol, base, pts };
  }
  function redimensionar() {
    dpr = Math.min(devicePixelRatio || 1, 1.5);
    w = innerWidth; h2 = innerHeight;
    cv.width = w * dpr; cv.height = h2 * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    lineas = [nueva("233,185,73", .22, 9, h2 * .62), nueva("79,209,197", .16, 7, h2 * .74), nueva("167,139,250", .10, 11, h2 * .5)];
  }
  function dibujar() {
    ctx.clearRect(0, 0, w, h2);
    ctx.strokeStyle = "rgba(255,255,255,0.035)"; ctx.lineWidth = 1;
    for (let x = (-desplaz % 120); x < w; x += 120) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h2); ctx.stroke(); }
    for (const l of lineas) {
      const g = ctx.createLinearGradient(0, 0, w, 0);
      g.addColorStop(0, `rgba(${l.color},0)`); g.addColorStop(.25, `rgba(${l.color},${l.alfa})`);
      g.addColorStop(.85, `rgba(${l.color},${l.alfa})`); g.addColorStop(1, `rgba(${l.color},0)`);
      ctx.strokeStyle = g; ctx.lineWidth = 1.6; ctx.beginPath();
      const off = desplaz % paso;
      l.pts.forEach((y, i) => { const x = i * paso - off; i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.stroke();
    }
  }
  function bucle(t) {
    if (!document.hidden && t - ultimo > 33) {
      const antes = Math.floor(desplaz / paso);
      desplaz += .35;
      if (Math.floor(desplaz / paso) > antes) for (const l of lineas) {
        const y = l.pts[l.pts.length - 1];
        l.pts.shift(); l.pts.push(y + (Math.random() - .5) * l.vol + (l.base - y) * .015);
      }
      dibujar(); ultimo = t;
    }
    requestAnimationFrame(bucle);
  }
  addEventListener("resize", () => { redimensionar(); dibujar(); });
  redimensionar(); dibujar();
  if (!MOV_REDUCIDO) requestAnimationFrame(bucle);
  addEventListener("pointermove", (e) => {
    document.documentElement.style.setProperty("--mx", e.clientX + "px");
    document.documentElement.style.setProperty("--my", e.clientY + "px");
  }, { passive: true });
})();

/* ================================================================== portada */
const HITOS = [
  [1923, "Weimar", "¿Qué causó la hiperinflación alemana de 1923 y cómo se frenó?"],
  [1929, "Gran Depresión", "¿Qué factores contribuyeron a la Gran Depresión y qué políticas se adoptaron para combatirla?"],
  [1944, "Bretton Woods", "¿Cómo cambió el sistema monetario internacional tras Bretton Woods?"],
  [1948, "Plan Marshall", "¿Cuál fue el objetivo del Plan Marshall y cuánto dinero movilizó?"],
  [1959, "Estabilización", "¿En qué consistió el Plan de Estabilización de 1959 en España?"],
  [1971, "Shock de Nixon", "¿Por qué se acabó el sistema de Bretton Woods?"],
  [1973, "Crisis del petróleo", "¿Qué relación existió entre las crisis del petróleo y la inflación de los años setenta?"],
  [1982, "Crisis de la deuda", "¿Por qué la crisis de la deuda de 1982 se llamó 'década perdida' en América Latina?"],
  [1992, "Maastricht", "¿Qué criterios de convergencia fijó el Tratado de Maastricht?"],
  [1997, "Crisis asiática", "¿Cómo empezó la crisis asiática de 1997?"],
  [2008, "Gran Recesión", "¿Cómo evolucionó el desempleo en España entre 2008 y 2015?"],
  [2012, "Crisis del euro", "Compara la deuda pública de Grecia, España e Italia en 2007 y en 2012."],
  [2020, "Pandemia", "¿Cómo evolucionó el PIB real de España durante la pandemia y la recuperación posterior?"],
  [2022, "Inflación", "Compara la inflación de Estados Unidos en 1980 y en 2022."],
];
const X0 = 1915, X1 = 2027, pos = (a) => ((a - X0) / (X1 - X0)) * 100;
(function portada() {
  // Reparto en 4 carriles (2 encima del eje, 2 debajo) para que las etiquetas nunca se pisen
  const cont = $("#hitos"), ultimo = [-1e9, -1e9, -1e9, -1e9], hueco = 13;
  HITOS.forEach(([anio, nombre, pregunta]) => {
    const c = [0, 1, 2, 3].find((k) => pos(anio) - ultimo[k] >= hueco) ?? 0;
    ultimo[c] = pos(anio);
    cont.append(h("button", { class: `hito carril-${c}`, style: `left:${pos(anio)}%`, "aria-label": `${anio}, ${nombre}: ${pregunta}`,
      onclick: () => preguntar(pregunta) },
      h("i"), h("span", { class: "etiqueta" }, h("b", {}, String(anio)), nombre), h("span", { class: "pregunta-hito" }, pregunta)));
  });
  for (let d = 1920; d <= 2020; d += 10) $("#decadas").append(h("span", { style: `left:${pos(d)}%` }, String(d)));
})();

function contar(el, fin) {
  if (fin == null) return;
  if (MOV_REDUCIDO) { el.textContent = ENT.format(fin); return; }
  const t0 = performance.now(), dur = 1600;
  const tick = (t) => {
    const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 4);
    el.textContent = ENT.format(Math.round(fin * e));
    if (p < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

/* «anthropic:claude-haiku-5-5» -> «Claude Haiku 5.5»; «ollama:qwen2.5:7b» -> «qwen2.5:7b (Ollama)» */
function nombreModelo(id = "") {
  const [prov, ...resto] = id.split(":"), m = resto.join(":") || prov;
  if (/^claude-/.test(m)) return m.replace(/^claude-/, "Claude ").replace(/-(\d+)-(\d+)$/, " $1.$2").replace(/ (\w)/g, (_, c) => " " + c.toUpperCase());
  return prov === "ollama" ? `${m} (Ollama)` : m;
}

async function cargarInfo() {
  try {
    const r = await fetch("/api/info");
    const i = await r.json();
    $("#nombre-llm").textContent = nombreModelo(i.llm);
    $("#pildora-llm").classList.add("lista");
    $("#pildora-llm").title = `Único LLM del sistema: ${i.llm} · umbral de similitud ${i.umbral}` + (i.reranker ? " · reranker activo" : "");
    for (const el of $$("[data-n]")) contar(el, i[el.dataset.n]);
  } catch {
    $("#nombre-llm").textContent = "Sin conexión con el servidor";
  }
}

/* ================================================================== markdown mínimo y seguro */
function enLinea(t) {
  t = esc(t);
  t = t.replace(/`([^`]+)`/g, "<code>$1</code>");
  t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  t = t.replace(/(^|[\s(«])\*([^*\s][^*]*?)\*(?=[\s).,;:»]|$)/g, "$1<em>$2</em>");
  t = t.replace(/\[(\d+(?:\s*[,;]\s*\d+)*)\](?!\()/g, (_, ns) =>
    ns.split(/\s*[,;]\s*/).map((n) => `<button class="cita" data-n="${n}" type="button">${n}</button>`).join(""));
  return t;
}
function markdown(src) {
  const lineas = String(src || "").replace(/\r/g, "").split("\n");
  let html = "", i = 0, parrafo = [];
  const cerrarP = () => { if (parrafo.length) { html += `<p>${enLinea(parrafo.join(" "))}</p>`; parrafo = []; } };
  const celdas = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
  while (i < lineas.length) {
    const l = lineas[i];
    if (!l.trim()) { cerrarP(); i++; continue; }
    let m;
    if ((m = l.match(/^\s*(#{1,4})\s+(.*)$/))) { cerrarP(); const n = Math.min(3, m[1].length + 0); html += `<h${n}>${enLinea(m[2])}</h${n}>`; i++; continue; }
    if (/^\s*([-*_])\1{2,}\s*$/.test(l)) { cerrarP(); html += "<hr>"; i++; continue; }
    if (/^\s*\|/.test(l) && i + 1 < lineas.length && /^\s*\|?\s*:?-{2,}/.test(lineas[i + 1])) {
      cerrarP();
      const cab = celdas(l); i += 2;
      let filas = "";
      while (i < lineas.length && /^\s*\|/.test(lineas[i])) { filas += "<tr>" + celdas(lineas[i]).map((c) => `<td>${enLinea(c)}</td>`).join("") + "</tr>"; i++; }
      html += `<table><thead><tr>${cab.map((c) => `<th>${enLinea(c)}</th>`).join("")}</tr></thead><tbody>${filas}</tbody></table>`;
      continue;
    }
    if (/^\s*([-*+]|\d+[.)])\s+/.test(l)) {
      cerrarP();
      const pila = [];
      while (i < lineas.length && (m = lineas[i].match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/))) {
        const nivel = Math.floor(m[1].replace(/\t/g, "  ").length / 2), tipo = /\d/.test(m[2]) ? "ol" : "ul";
        while (pila.length > nivel + 1) html += `</li></${pila.pop()}>`;
        if (pila.length < nivel + 1) { html += `<${tipo}>`; pila.push(tipo); } else html += "</li>";
        html += `<li>${enLinea(m[3])}`; i++;
        while (i < lineas.length && lineas[i].trim() && !/^\s*([-*+]|\d+[.)])\s+/.test(lineas[i]) && /^\s{2,}/.test(lineas[i])) { html += " " + enLinea(lineas[i].trim()); i++; }
      }
      while (pila.length) html += `</li></${pila.pop()}>`;
      continue;
    }
    parrafo.push(l.trim()); i++;
  }
  cerrarP();
  return html;
}

/* ================================================================== conversación */
const conv = $("#conversacion");
const bajar = () => scrollTo({ top: document.body.scrollHeight, behavior: MOV_REDUCIDO ? "auto" : "smooth" });

const ETAPAS = [["plan", "Interpretar"], ["documentos", "Buscar"], ["series", "Series"], ["redaccion", "Redactar"], ["validacion", "Validar"]];

function tarjetaProceso() {
  const etapas = h("div", { class: "etapas" });
  ETAPAS.forEach(([id, nombre], k) => {
    if (k) etapas.append(h("span", { class: "flecha-etapa" }, "›"));
    etapas.append(h("div", { class: "etapa", "data-e": id }, h("span", { class: "ico" }, String(k + 1)), nombre));
  });
  const detalle = h("div", { class: "detalle-proceso" });
  const t = h("article", { class: "tarjeta proceso" }, etapas, detalle);
  const marcar = (id, clase) => {
    const orden = ETAPAS.findIndex(([e]) => e === id);
    $$(".etapa", etapas).forEach((el, k) => {
      if (k < orden) { el.classList.remove("activa"); el.classList.add("hecha"); $(".ico", el).textContent = "✓"; }
      if (k === orden) { el.classList.toggle("activa", clase === "activa"); el.classList.toggle("hecha", clase === "hecha"); if (clase === "hecha") $(".ico", el).textContent = "✓"; }
    });
  };
  return { el: t, detalle, marcar };
}

function evento(p, ev) {
  switch (ev.evento) {
    case "plan": p.marcar("plan", "activa"); break;
    case "plan_listo": {
      p.marcar("plan", "hecha");
      if (ev.tipo === "fuera_de_alcance") { p.detalle.append(h("div", { class: "etiqueta-detalle" }, "Fuera del alcance del sistema")); break; }
      const qs = h("div", { class: "consultas" });
      (ev.busquedas || []).forEach((b, k) => qs.append(h("span", { class: "consulta", style: `animation-delay:${k * 120}ms`, title: b.en || "" }, b.es)));
      (ev.series || []).forEach((s, k) => qs.append(h("span", { class: "consulta", style: `animation-delay:${(k + 3) * 120}ms` },
        `${s.indicador} · ${(s.ambitos || []).join(", ")} · ${s.desde ?? "…"}–${s.hasta ?? "…"}`)));
      p.detalle.append(h("div", { class: "etiqueta-detalle" }, `Plan del LLM · consulta ${ev.tipo}`), qs);
      break;
    }
    case "documentos": p.marcar("documentos", "activa"); break;
    case "documentos_listos": {
      p.marcar("documentos", "hecha");
      if (!ev.fuentes?.length) break;
      const fs = h("div", { class: "fuentes-vivas" });
      ev.fuentes.forEach((f, k) => fs.append(h("span", { class: "fuente-viva", style: `animation-delay:${k * 90}ms` },
        h("span", { class: "barra-sim" }, h("i", { style: `width:${Math.round((f.similitud || 0) * 100)}%` })),
        h("span", {}, f.titulo || "fragmento"))));
      p.detalle.append(h("div", { class: "etiqueta-detalle" }, `${ev.fuentes.length} fragmentos recuperados de 26.170`), fs);
      break;
    }
    case "series": p.marcar("series", "activa"); break;
    case "series_listas": {
      p.marcar("series", "hecha");
      if (ev.series?.length) p.detalle.append(h("div", { class: "etiqueta-detalle" }, `${ev.series.length} series consultadas en SQLite`));
      break;
    }
    case "redaccion":
      p.marcar("redaccion", "activa");
      p.detalle.append(h("div", { class: "etiqueta-detalle" }, `Redactando con ${ev.evidencias} evidencias…`),
        h("div", { class: "esqueleto" }, h("i"), h("i"), h("i"), h("i")));
      break;
    case "validacion": p.marcar("validacion", "activa"); break;
  }
  bajar();
}

async function preguntar(texto) {
  texto = (texto || "").trim();
  if (!texto || estado.ocupada) return;
  estado.ocupada = true;
  $("#formulario").classList.add("ocupada");
  $("#portada").classList.add("oculta");
  const burbuja = h("div", { class: "burbuja-usuario" }, texto);
  conv.append(burbuja);
  const p = tarjetaProceso();
  conv.append(p.el);
  bajar();
  try {
    const resp = await fetch("/api/preguntar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pregunta: texto }) });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const lector = resp.body.getReader(), dec = new TextDecoder();
    let buf = "", final = null;
    for (;;) {
      const { value, done } = await lector.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let k;
      while ((k = buf.indexOf("\n")) >= 0) {
        const linea = buf.slice(0, k).trim(); buf = buf.slice(k + 1);
        if (!linea) continue;
        const ev = JSON.parse(linea);
        if (ev.evento === "resultado") final = ev;
        else if (ev.evento === "error") throw new Error(ev.mensaje);
        else evento(p, ev);
      }
    }
    if (!final) throw new Error("La respuesta llegó incompleta");
    estado.respuestas.push(final);
    const idx = estado.respuestas.length - 1;
    p.el.replaceWith(tarjetaRespuesta(final, idx));
    activar(idx, false); // en pantallas estrechas el panel se abre solo al pulsar una cita
  } catch (e) {
    p.el.replaceWith(h("article", { class: "tarjeta" }, h("p", { class: "error" }, `No se pudo completar la respuesta: ${e.message}`)));
  } finally {
    estado.ocupada = false;
    $("#formulario").classList.remove("ocupada");
    $("#pregunta").focus({ preventScroll: true });
    // al terminar, la vista queda en la pregunta y el principio de la respuesta (no al final)
    burbuja.scrollIntoView({ behavior: MOV_REDUCIDO ? "auto" : "smooth", block: "start" });
  }
}

/* ================================================================== respuesta */
const ESTADOS = { no: ["●", "Respondida con evidencias"], parcial: ["◐", "Respuesta parcial"], total: ["○", "Sin evidencia suficiente"] };
const NOMBRES_ETAPA = { llm_plan: "plan (LLM)", recuperacion_documentos: "búsqueda", reranking: "reranking", consulta_series: "series (SQL)",
  contraste_fuentes: "contraste", llm_respuesta: "redacción (LLM)" };
const COLOR_ETAPA = { llm_plan: "#a78bfa", recuperacion_documentos: "#4fd1c5", reranking: "#7aa2ff", consulta_series: "#5ee6a0",
  contraste_fuentes: "#f472b6", llm_respuesta: "#e9b949" };

function tarjetaRespuesta(r, idx) {
  const [ico, txt] = ESTADOS[r.abstencion] || ESTADOS.no;
  const total = r.latencias?.total;
  const t = h("article", { class: "tarjeta respuesta", "data-idx": idx },
    h("div", { class: "cabecera-respuesta" },
      h("span", { class: `sello-estado ${r.abstencion}` }, `${ico} ${txt}`),
      h("span", { class: "meta-respuesta" }, `${r.tipo || "—"} · ${total != null ? NUM.format(total) + " s" : ""}`)));

  const abstiene = r.abstencion === "total" || (r.texto || "").trim().startsWith(NO_EVIDENCIA);
  if (abstiene) {
    // Lo recuperado no se borra: se deja en el panel para que se vea qué se buscó y por qué se descartó
    const nDoc = r.evidencias.filter((e) => e.tipo !== "serie").length, nSer = r.evidencias.length - nDoc;
    const partes = [nDoc && `${nDoc} fragmento${nDoc > 1 ? "s" : ""}`, nSer && `${nSer} serie${nSer > 1 ? "s" : ""}`].filter(Boolean);
    const explicacion = partes.length
      ? `Se recuperaron ${partes.join(" y ")}, pero ninguno respalda una respuesta a esta pregunta, así que no se usa ninguno. Puedes revisarlos en el panel de evidencias.`
      : "No se recuperó nada relacionado con la pregunta.";
    t.append(h("div", { class: "abstencion" },
      h("div", { class: "sello-abstencion" }, "Sin evidencia"),
      h("p", {}, `«${NO_EVIDENCIA}.»`),
      h("small", {}, explicacion),
      partes.length ? h("button", { class: "accion", type: "button", onclick: () => activar(idx, true) }, "🔎 Ver lo que se descartó") : null));
  } else {
    const cuerpo = h("div", { class: "cuerpo", html: markdown(r.texto) });
    [...cuerpo.children].forEach((c, k) => (c.style.animationDelay = `${Math.min(k * 70, 1400)}ms`));
    const tipos = Object.fromEntries(r.evidencias.map((e) => [e.n, e.tipo]));
    $$(".cita", cuerpo).forEach((b) => { b.classList.add(tipos[b.dataset.n] || "desconocida"); });
    t.append(cuerpo);
  }

  // Sin respuesta no se dibujan gráficos: parecerían datos que la respaldan
  if (!abstiene) (r.series || []).length && agruparSeries(r.series).forEach((g) => t.append(grafico(g)));

  const citadas = r.evidencias.filter((e) => e.citada);
  if (citadas.length) {
    t.append(h("div", { class: "bloque" }, h("span", { class: "etiqueta-detalle" }, `Fuentes citadas · ${citadas.length}`),
      h("div", { class: "citadas" }, citadas.map((e) => h("div", { class: "citada", role: "button", tabindex: "0",
        onclick: (ev) => { if (ev.target.tagName !== "A") enfocar(idx, e.n); },
        onkeydown: (ev) => { if (ev.key === "Enter") enfocar(idx, e.n); } },
        h("span", { class: "num" }, `[${e.n}]`),
        h("span", { class: "tit" }, e.titulo, h("small", {}, [e.editor, e.ubicacion].filter(Boolean).join(" · "))),
        e.url ? h("a", { href: e.url, target: "_blank", rel: "noopener noreferrer", title: e.url }, "abrir ↗") : h("span"))))));
  }

  if (r.avisos?.length && !abstiene) {
    t.append(h("div", { class: "bloque" }, h("div", { class: "avisos" }, h("strong", {}, "Avisos de validación"),
      h("ul", {}, r.avisos.map((a) => h("li", {}, a))))));
  }

  const etapas = Object.entries(r.latencias || {}).filter(([k, v]) => k !== "total" && v > 0);
  if (etapas.length && total) {
    const barra = h("div", { class: "tiempos" });
    const segs = etapas.map(([k, v]) => { const i = h("i", { style: `background:${COLOR_ETAPA[k] || "#888"}`, title: `${NOMBRES_ETAPA[k] || k}: ${v} s` }); barra.append(i); return [i, v]; });
    requestAnimationFrame(() => setTimeout(() => segs.forEach(([i, v]) => (i.style.width = `${(v / total) * 100}%`)), 80));
    t.append(h("div", { class: "bloque" }, h("span", { class: "etiqueta-detalle" }, `Tiempo por etapa · ${NUM.format(total)} s`), barra,
      h("div", { class: "leyenda-tiempos" }, etapas.map(([k, v]) => h("span", { style: `--c:${COLOR_ETAPA[k] || "#888"}` }, `${NOMBRES_ETAPA[k] || k} ${NUM.format(v)} s`)))));
  }

  t.append(h("div", { class: "acciones" },
    r.evidencias.length ? h("button", { class: "accion", type: "button", onclick: () => activar(idx, true) }, `🔎 Ver las ${r.evidencias.length} evidencias`) : null,
    h("button", { class: "accion", type: "button", onclick: () => { navigator.clipboard?.writeText(r.texto); tostada("Respuesta copiada"); } }, "⧉ Copiar"),
    h("button", { class: "accion", type: "button", onclick: () => preguntar(r.pregunta) }, "↻ Repetir")));
  t.append(h("details", { class: "plan" }, h("summary", {}, "Cómo se ha buscado (plan del LLM)"),
    h("pre", {}, JSON.stringify(r.plan, null, 2))));

  t.addEventListener("click", (ev) => { const b = ev.target.closest(".cita"); if (b) enfocar(idx, +b.dataset.n); });
  t.addEventListener("pointerover", (ev) => { const b = ev.target.closest(".cita"); if (b) mostrarCita(b, r, +b.dataset.n); });
  t.addEventListener("pointerout", (ev) => { if (ev.target.closest(".cita")) ocultarCita(); });
  return t;
}

/* tarjeta flotante al pasar por una cita */
function mostrarCita(boton, r, n) {
  const e = r.evidencias.find((x) => x.n === n), c = $("#tarjeta-cita");
  if (!e) return;
  c.innerHTML = `<b>[${n}] ${esc(e.titulo)}</b><small>${esc([e.editor, e.ubicacion, e.similitud != null ? "similitud " + NUM.format(e.similitud) : ""].filter(Boolean).join(" · "))}</small><p>${esc(e.texto.slice(0, 420))}</p>`;
  const rc = boton.getBoundingClientRect();
  const x = Math.min(Math.max(12, rc.left - 150), innerWidth - 352);
  const arriba = rc.top > 220;
  c.style.left = x + "px";
  c.style.top = (arriba ? rc.top - 12 : rc.bottom + 12) + "px";
  c.style.transform = arriba ? "translateY(-100%)" : "none";
  c.classList.add("visible");
}
const ocultarCita = () => $("#tarjeta-cita").classList.remove("visible");

/* ================================================================== panel de evidencias */
const ICONO = { documento: "📄", serie: "📈", contraste: "⚖" };
function activar(idx, abrir) {
  estado.activa = idx;
  pintarPanel();
  document.body.classList.add("con-panel");
  if (abrir && innerWidth <= 1180) document.body.classList.add("panel-abierto");
}
function pintarPanel() {
  const r = estado.respuestas[estado.activa], cuerpo = $("#panel-cuerpo"), filtros = $("#filtros");
  cuerpo.innerHTML = ""; filtros.innerHTML = "";
  if (!r) { cuerpo.append(h("p", { class: "vacio" }, "Aquí aparecerán las evidencias.")); return; }
  const nCit = r.evidencias.filter((e) => e.citada).length;
  if (!nCit) estado.filtro = "todas";
  [["citadas", `Citadas ${nCit}`], ["todas", `Todas ${r.evidencias.length}`]].forEach(([f, t]) =>
    filtros.append(h("button", { class: `filtro ${estado.filtro === f ? "on" : ""}`, type: "button", onclick: () => { estado.filtro = f; pintarPanel(); } }, t)));
  cuerpo.append(h("p", { class: "vacio" }, `«${r.pregunta}»`));
  const descartadas = r.abstencion === "total" && r.evidencias.length > 0;
  if (descartadas) cuerpo.append(h("p", { class: "aviso-panel" },
    "El sistema se abstuvo: esto es lo que recuperó la búsqueda, pero ninguna evidencia respalda una respuesta, así que no se usó ninguna."));
  const lista = r.evidencias.filter((e) => estado.filtro === "todas" || e.citada);
  if (!lista.length) cuerpo.append(h("p", { class: "vacio" }, "Ninguna evidencia en esta respuesta."));
  lista.forEach((e, k) => {
    const cita = h("blockquote", {}, e.texto);
    cuerpo.append(h("div", { class: `evidencia ${e.tipo} ${e.citada ? "" : "no-citada"}`, id: `ev-${estado.activa}-${e.n}`, style: `animation-delay:${k * 50}ms` },
      h("header", {}, h("span", { class: "n" }, String(e.n)),
        h("div", {}, h("h3", {}, `${ICONO[e.tipo] || ""} ${e.titulo}`),
          h("div", { class: "sub" }, [e.editor, e.ubicacion, e.citada ? "citada" : descartadas ? "recuperada y descartada" : "recuperada, no citada"].filter(Boolean).join(" · ")))),
      e.similitud != null ? h("div", { class: "sim" }, "similitud", h("span", { class: "barra-sim" }, h("i", { style: `width:${Math.round(e.similitud * 100)}%` })), NUM.format(e.similitud)) : null,
      cita,
      h("div", { class: "pie" },
        h("button", { type: "button", onclick: (ev) => { cita.classList.toggle("abierta"); ev.target.textContent = cita.classList.contains("abierta") ? "▴ menos" : "▾ texto completo"; } }, "▾ texto completo"),
        e.url ? h("a", { href: e.url, target: "_blank", rel: "noopener noreferrer" }, "fuente original ↗") : null,
        e.archivo ? h("span", { class: "sub", title: e.archivo }, e.archivo.split("/").pop()) : null)));
  });
}
function enfocar(idx, n) {
  if (estado.activa !== idx || (estado.filtro === "citadas" && !estado.respuestas[idx].evidencias.find((e) => e.n === n)?.citada)) {
    if (!estado.respuestas[idx].evidencias.find((e) => e.n === n)?.citada) estado.filtro = "todas";
  }
  activar(idx, true);
  const el = document.getElementById(`ev-${idx}-${n}`);
  if (!el) return;
  $$(".evidencia.resaltada").forEach((x) => x.classList.remove("resaltada"));
  el.classList.add("resaltada");
  el.scrollIntoView({ behavior: MOV_REDUCIDO ? "auto" : "smooth", block: "center" });
  setTimeout(() => el.classList.remove("resaltada"), 2600);
}
$("#cerrar-panel").addEventListener("click", () => document.body.classList.remove("con-panel", "panel-abierto"));

/* ================================================================== gráficos SVG */
function agruparSeries(series) {
  const g = new Map();
  series.forEach((s) => { const k = `${s.indicador}|${s.unidad}`; if (!g.has(k)) g.set(k, []); g.get(k).push(s); });
  return [...g.values()];
}
function marcas(min, max, n = 5) {
  const rango = max - min || Math.abs(max) || 1, paso0 = rango / n, mag = Math.pow(10, Math.floor(Math.log10(paso0)));
  const paso = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((p) => rango / p <= n) || 10 * mag;
  const out = []; for (let v = Math.ceil(min / paso) * paso; v <= max + 1e-9; v += paso) out.push(+v.toFixed(10));
  return out;
}
function grafico(grupo) {
  const W = 760, H = 270, m = { l: 54, r: 16, t: 14, b: 30 }, NS = "http://www.w3.org/2000/svg";
  const sv = (tag, a = {}) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(a)) el.setAttribute(k, v); return el; };
  const todos = grupo.flatMap((s) => s.puntos);
  let xmin = Math.min(...todos.map((p) => p[0])), xmax = Math.max(...todos.map((p) => p[0]));
  if (xmin === xmax) { xmin -= 1; xmax += 1; }
  let ymin = Math.min(...todos.map((p) => p[1])), ymax = Math.max(...todos.map((p) => p[1]));
  if (ymin > 0 && ymin < (ymax - ymin) * .6) ymin = 0;
  const pad = (ymax - ymin) * .08 || 1; ymin -= ymin === 0 ? 0 : pad; ymax += pad;
  const X = (x) => m.l + ((x - xmin) / (xmax - xmin)) * (W - m.l - m.r), Y = (y) => H - m.b - ((y - ymin) / (ymax - ymin)) * (H - m.t - m.b);
  const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${grupo[0].indicador} (${grupo[0].unidad})` });
  const defs = sv("defs"); svg.append(defs);
  const rej = sv("g", { class: "rejilla" }), ejes = sv("g", { class: "ejes" });
  marcas(ymin, ymax).forEach((v) => { rej.append(sv("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }));
    const t = sv("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }); t.textContent = NUM.format(v); ejes.append(t); });
  marcas(xmin, xmax, 7).filter((v) => Number.isInteger(v)).forEach((v) => { const t = sv("text", { x: X(v), y: H - 8, "text-anchor": "middle" }); t.textContent = String(v); ejes.append(t); });
  svg.append(rej, ejes);
  if (ymin < 0 && ymax > 0) svg.append(sv("line", { class: "cero", x1: m.l, x2: W - m.r, y1: Y(0), y2: Y(0) }));
  const trazos = [];
  grupo.forEach((s, k) => {
    const c = COLORES[k % COLORES.length], d = s.puntos.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
    if (k === 0) {
      const gid = `grad-${Math.random().toString(36).slice(2)}`;
      const lg = sv("linearGradient", { id: gid, x1: 0, x2: 0, y1: 0, y2: 1 });
      lg.append(sv("stop", { offset: "0%", "stop-color": c, "stop-opacity": .28 }), sv("stop", { offset: "100%", "stop-color": c, "stop-opacity": 0 }));
      defs.append(lg);
      const base = Y(Math.max(ymin, Math.min(0, ymax)));
      svg.append(sv("path", { class: "area", d: `${d}L${X(s.puntos.at(-1)[0])},${base}L${X(s.puntos[0][0])},${base}Z`, fill: `url(#${gid})` }));
    }
    const path = sv("path", { class: "linea", d, stroke: c, style: `animation-delay:${k * 180}ms` });
    svg.append(path); trazos.push(path);
  });
  const cursor = sv("line", { class: "cursor", y1: m.t, y2: H - m.b }); svg.append(cursor);
  const puntosM = grupo.map((s, k) => { const ci = sv("circle", { class: "marca", r: 4.5, fill: COLORES[k % COLORES.length], stroke: "#0a0e16", "stroke-width": 2 }); svg.append(ci); return ci; });
  const capa = sv("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }); svg.append(capa);

  const caja = h("figure", { class: "grafico" },
    h("h4", {}, grupo[0].indicador), h("span", { class: "unidad" }, `Unidad: ${grupo[0].unidad} · cálculo y datos de la aplicación (SQL), no del LLM`),
    svg, h("div", { class: "leyenda" }, grupo.map((s, k) => h("span", { style: `--c:${COLORES[k % COLORES.length]}` }, h("i"), `[${s.n}] ${s.ambito} · ${s.fuente}`))));
  requestAnimationFrame(() => trazos.forEach((p) => { const L = p.getTotalLength(); p.style.strokeDasharray = L; p.style.strokeDashoffset = MOV_REDUCIDO ? 0 : L; }));

  const globo = h("div", { class: "globo" }); document.body.append(globo);
  capa.addEventListener("pointermove", (ev) => {
    const rc = svg.getBoundingClientRect(), xv = xmin + ((ev.clientX - rc.left) / rc.width * W - m.l) / (W - m.l - m.r) * (xmax - xmin);
    let cerca = null, dmin = Infinity;
    todos.forEach((p) => { const d = Math.abs(p[0] - xv); if (d < dmin) { dmin = d; cerca = p[0]; } });
    cursor.setAttribute("x1", X(cerca)); cursor.setAttribute("x2", X(cerca));
    let filas = "", periodo = "";
    grupo.forEach((s, k) => {
      const p = s.puntos.find((q) => Math.abs(q[0] - cerca) < 1e-6);
      if (!p) { puntosM[k].setAttribute("r", 0); return; }
      periodo = p[2]; puntosM[k].setAttribute("r", 4.5); puntosM[k].setAttribute("cx", X(p[0])); puntosM[k].setAttribute("cy", Y(p[1]));
      filas += `<div style="--c:${COLORES[k % COLORES.length]}">[${s.n}] ${esc(s.ambito)} · ${esc(s.fuente.split(" – ")[0])}: <b>${NUM.format(p[1])}</b>${p[3] ? ` <i>(${esc(p[3])})</i>` : ""}</div>`;
    });
    globo.innerHTML = `<b>${esc(periodo)}</b>${filas}`;
    globo.style.left = Math.min(ev.clientX + 14, innerWidth - 300) + "px"; globo.style.top = ev.clientY + 14 + "px"; globo.style.opacity = 1;
    caja.classList.add("activo");
  });
  capa.addEventListener("pointerleave", () => { globo.style.opacity = 0; caja.classList.remove("activo"); });
  return caja;
}

/* ================================================================== entrada y botones */
function tostada(t) {
  const el = $("#tostada"); el.textContent = t; el.classList.add("visible");
  clearTimeout(tostada.t); tostada.t = setTimeout(() => el.classList.remove("visible"), 2600);
}
const area = $("#pregunta");
area.addEventListener("input", () => { area.style.height = "auto"; area.style.height = Math.min(area.scrollHeight, 160) + "px"; });
area.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#formulario").requestSubmit(); } });
$("#formulario").addEventListener("submit", (e) => { e.preventDefault(); const t = area.value; area.value = ""; area.style.height = "auto"; preguntar(t); });
$("#nueva").addEventListener("click", () => {
  if (estado.ocupada) return;
  conv.innerHTML = ""; estado.respuestas = []; estado.activa = -1;
  document.body.classList.remove("con-panel", "panel-abierto");
  $$(".globo").forEach((g) => g.remove());
  $("#portada").classList.remove("oculta"); scrollTo({ top: 0 });
});
$("#exportar").addEventListener("click", async () => {
  try {
    const r = await (await fetch("/api/exportar", { method: "POST" })).json();
    tostada(r.ruta ? `Excel guardado en ${r.ruta}` : `No se pudo exportar: ${r.error}`);
  } catch (e) { tostada(`No se pudo exportar: ${e.message}`); }
});
addEventListener("keydown", (e) => { if (e.key === "Escape") { ocultarCita(); document.body.classList.remove("panel-abierto"); } });

/* ================================================================== página de fuentes */
const TIPOS_DOC = {
  pdf: ["📕", "Informes PDF"], wikipedia_en: ["🌐", "Wikipedia (inglés)"], wikipedia_es: ["🌐", "Wikipedia (español)"],
  web_federalreservehistory: ["🏛", "Federal Reserve History"], prensa: ["📰", "Prensa histórica"], video: ["🎞", "Vídeos"],
};
const FRECUENCIA = { A: "anual", Q: "trimestral", M: "mensual" };
const IDIOMA = { es: "español", en: "inglés" };
const pf = { datos: null, vista: "documentos", filtro: null, texto: "" };

async function abrirFuentes() {
  const sec = $("#pagina-fuentes");
  sec.hidden = false;
  document.body.style.overflow = "hidden";
  $("#pf-buscar").focus();
  if (!pf.datos) {
    try { pf.datos = await (await fetch("/api/fuentes")).json(); }
    catch (e) { $("#pf-lista").replaceChildren(h("p", { class: "error" }, `No se pudieron cargar las fuentes: ${e.message}`)); return; }
  }
  pintarFuentes();
}
function cerrarFuentes() {
  $("#pagina-fuentes").hidden = true;
  document.body.style.overflow = "";
}
const tipoDoc = (t) => TIPOS_DOC[t] || ["📄", t || "otros"];

function pintarFuentes() {
  const { documentos: docs, series } = pf.datos;
  const sumar = (xs, k) => xs.reduce((a, x) => a + (x[k] || 0), 0);
  const cifra = (n, t, oro) => h("div", { class: `pf-cifra ${oro ? "oro" : ""}` }, h("b", {}, ENT.format(n)), h("span", {}, t));
  $("#pf-resumen").replaceChildren(
    cifra(docs.length, "documentos", true),
    cifra(docs.filter((d) => d.tipo === "pdf").length, "informes en PDF"),
    cifra(docs.filter((d) => (d.tipo || "").startsWith("wikipedia")).length, "artículos de Wikipedia"),
    cifra(sumar(docs, "fragmentos"), "fragmentos indexados"),
    cifra(series.length, "series estadísticas", true),
    cifra(sumar(series, "observaciones"), "observaciones"));

  $$(".pf-pestana").forEach((b) => b.classList.toggle("on", b.dataset.vista === pf.vista));
  const esDocs = pf.vista === "documentos";
  const items = esDocs ? docs : series;
  const clave = esDocs ? (d) => d.tipo : (s) => s.fuente;
  const grupos = new Map();
  items.forEach((x) => grupos.set(clave(x), (grupos.get(clave(x)) || 0) + 1));
  if (pf.filtro && !grupos.has(pf.filtro)) pf.filtro = null;
  const chip = (valor, texto, n) => h("button", { class: `pf-chip ${pf.filtro === valor ? "on" : ""}`, type: "button",
    onclick: () => { pf.filtro = valor; pintarFuentes(); } }, texto, h("b", {}, String(n)));
  $("#pf-chips").replaceChildren(chip(null, "Todas", items.length),
    ...[...grupos].sort((a, b) => b[1] - a[1]).map(([g, n]) => chip(g, esDocs ? tipoDoc(g)[1] : g.split(" – ")[0], n)));

  const q = pf.texto.toLowerCase();
  const visibles = items.filter((x) => (!pf.filtro || clave(x) === pf.filtro) &&
    (!q || Object.values(x).some((v) => typeof v === "string" && v.toLowerCase().includes(q))));
  const lista = $("#pf-lista");
  lista.replaceChildren();
  if (!visibles.length) { lista.append(h("p", { class: "vacio" }, "Ninguna fuente coincide con la búsqueda.")); return; }
  visibles.forEach((x, k) => lista.append(esDocs ? filaDocumento(x, k) : filaSerie(x, k)));
}

function filaDocumento(d, k) {
  const [ico, nombreTipo] = tipoDoc(d.tipo);
  return h("div", { class: "pf-fila", style: `animation-delay:${Math.min(k * 12, 400)}ms` },
    h("span", { class: "pf-ico" }, ico),
    h("div", {}, h("h3", {}, d.titulo),
      h("div", { class: "pf-meta" }, [d.editor || nombreTipo, d.autor, IDIOMA[d.lang] || d.lang, d.paginas && `${d.paginas} páginas`,
        d.fecha_publicacion && `publicado en ${d.fecha_publicacion}`, d.fecha_descarga && `descargado el ${d.fecha_descarga}`].filter(Boolean).join(" · "),
        d.fragmentos ? null : h("span", { class: "nuevo" }, " · pendiente de indexar"))),
    h("div", { class: "pf-lado" }, h("b", {}, ENT.format(d.fragmentos)), "fragmentos",
      d.url ? h("div", {}, h("a", { href: d.url, target: "_blank", rel: "noopener noreferrer", title: d.url }, "origen ↗")) : null));
}

function filaSerie(s, k) {
  return h("div", { class: "pf-fila", style: `animation-delay:${Math.min(k * 25, 400)}ms` },
    h("span", { class: "pf-ico" }, "📈"),
    h("div", {}, h("h3", {}, `${s.indicador} — ${s.fuente}`),
      h("div", { class: "pf-meta" }, [s.unidad, FRECUENCIA[s.frecuencia] || s.frecuencia, s.anio_base && `año base ${s.anio_base}`,
        s.codigo_original && `código ${s.codigo_original}`, s.licencia, s.fecha_descarga && `descargado el ${s.fecha_descarga}`]
        .filter(Boolean).join(" · "))),
    h("div", { class: "pf-lado" }, h("b", {}, `${s.desde ?? "…"}–${s.hasta ?? "…"}`),
      `${ENT.format(s.observaciones)} obs · ${s.ambitos} ámbitos`,
      s.url_descarga ? h("div", {}, h("a", { href: s.url_descarga, target: "_blank", rel: "noopener noreferrer", title: s.url_descarga }, "descarga ↗")) : null));
}

$("#ver-fuentes").addEventListener("click", abrirFuentes);
$("#cerrar-fuentes").addEventListener("click", cerrarFuentes);
$("#pagina-fuentes").addEventListener("click", (e) => { if (e.target.id === "pagina-fuentes") cerrarFuentes(); });
$$(".pf-pestana").forEach((b) => b.addEventListener("click", () => { pf.vista = b.dataset.vista; pf.filtro = null; pintarFuentes(); }));
$("#pf-buscar").addEventListener("input", (e) => { pf.texto = e.target.value.trim(); if (pf.datos) pintarFuentes(); });
addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#pagina-fuentes").hidden) cerrarFuentes(); });

cargarInfo();
area.focus();
