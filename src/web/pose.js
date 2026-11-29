/* Editar posicionamento — pose manual de uma peça colocada (docs/gui-design.md §20, docs/diagnostico/render/POSE_MANUAL.md).
 *
 * O tabuleiro é o editor: por cima dele (#pose-layer) vê-se o contorno das vizinhas (ciano, fixo) e a peça
 * com o scan (opaco a 85 %) e o contorno (âmbar) na pose candidata. A candidata só muda por ação explícita
 * do utilizador (arrastar, pega de rotação, Alt+roda, teclas, campos, e os dois botões «Pose automática» e
 * «Alinhar a 90°»): NÃO há snap automático. A cada mudança, debounce de 120 ms, 1 pedido em voo e respostas
 * antigas descartadas: POST /api/pieces/{id}/pose/avaliar (folgas, consistência), sem escrever nada.
 * Gravar = POST /api/pieces/{id}/pose (≈ 9 s), repor = POST /api/pieces/{id}/pose/repor (≈ 4 s).
 * O núcleo (geometria, camada, arrastar, avaliar, corpo do POST) está em pose_core.js; aqui fica o anfitrião da
 * interface completa (o painel na gaveta da célula, gravar e repor).
 * Usa globais de app.js ($, $$, h, s, S, api, toast, fmt, fitRect, clientToBoard, svg, openCell, loadAll, cellTxt).
 */
"use strict";

// ------------------------------------------------------------ botão / chip (usados por app.js)
function poseButton(pid) {
  return h("button", { class: "btn slim", type: "button", "data-pose-btn": pid, "aria-label": "Editar posicionamento",
    title: "ajustar levemente a rotação e a posição da peça no tabuleiro (sem encaixe automático)",
    disabled: S.pose ? true : null, onclick: () => openPoseEditor(pid) }, "⤧ Editar posicionamento");
}
function poseBadge(p) {
  const m = p && p.pose_manual;
  if (!m) return null;
  return h("div", { class: "manual-badge small", "data-pose-badge": p.id || "" },
    h("span", { class: "chip manual", title: "posição desenhada à mão: a peça fica fora das métricas de registo e de orientação" }, "pose manual"),
    h("span", { class: "muted" }, ` θ ${fmt(m.theta_deg, 1)}° · dx ${fmt(m.dx_mm, 1)} · dy ${fmt(m.dy_mm, 1)} mm` + (m.nota ? ` · ${m.nota}` : "")));
}

// ------------------------------------------------------------ abrir / fechar
async function openPoseEditor(pid) {
  if (S.ced) return;
  if (S.pose) { if (S.pose.pid === pid) return; if (!(await poseCancel())) return; }
  let d;
  try { d = await api(`/api/pieces/${pid}/pose`); } catch (e) { toast(e.message, true); return; }
  const e = d.efetiva;
  const P = S.pose = { pid, d, cand: { theta: r3(wrap180(e.theta_deg)), dx: r3(e.dx_mm), dy: r3(e.dy_mm) }, res: null, err: null, dirty: false,
    seq: 0, timer: null, inflight: false, again: false, busy: false, nota: "", limited: false, drag: null, tEval: null,
    host: { refresh: () => poseRefresh(), render: () => poseRender() } };
  $("#app").classList.remove("sheet-up");
  document.body.dataset.pose = pid;
  $$("[data-pose-btn]").forEach((b) => { b.disabled = true; });
  const [l, c] = d.cell;
  fitRect(c - 1 - 1.5, (l - 1) * S.hr - 1.5, c + 1.5, l * S.hr + 1.5, 0.02);
  poseBuildLayer();
  poseBuildPanel();
  poseMountPanel();
  poseRefresh();
  poseSchedule(0);
}


function poseClose() {
  const P = S.pose;
  if (P) { clearTimeout(P.timer); P.seq++; if (P.panel) P.panel.remove(); }
  S.pose = null;
  const lay = $("#pose-layer"); if (lay) lay.replaceChildren();
  delete document.body.dataset.pose;
  $$("[data-pose-btn]").forEach((b) => { b.disabled = false; });
}
async function poseCancel() {
  const P = S.pose; if (!P) return true;
  if (P.busy) return false;
  if (poseIsDirty(P) && !confirm("Descartar as alterações à posição da peça?")) return false;
  poseClose();
  return true;
}

// ------------------------------------------------------------ painel (na gaveta da célula)
function poseBuildPanel() {
  const P = S.pose, d = P.d;
  const num = (key, label, unit) => h("label", { class: "pose-f" }, h("span", {}, label),
    h("input", { type: "number", step: "0.1", "data-pose-f": key, inputmode: "decimal", "aria-label": `${label} (${unit})`,
      oninput: (ev) => poseSetFromInput(key, ev.target) }), h("em", {}, unit));
  P.panel = h("section", { id: "pose-panel", class: "pose-panel", "aria-label": "Editar posicionamento" },
    h("h2", {}, `Editar posicionamento · ${P.pid} em ${cellTxt(d.cell)}`),
    h("div", { class: "pose-fields" }, num("theta", "θ", "°"), num("dx", "dx", "mm"), num("dy", "dy", "mm")),
    h("div", { class: "actions" },
      h("button", { class: "btn slim", type: "button", "data-pose-act": "auto", title: "repõe os campos com a pose automática (não grava)", onclick: poseUseAuto }, "Pose automática"),
      h("button", { class: "btn slim", type: "button", "data-pose-act": "r90", title: "arredonda θ ao múltiplo de 90° mais próximo (não grava)", onclick: poseSnap90 }, "Alinhar a 90°")),
    h("div", { class: "pose-juntas", id: "pose-juntas", "aria-live": "polite" }),
    h("div", { class: "pose-cons small", id: "pose-cons" }),
    h("div", { class: "pose-diff small muted", id: "pose-diff" }),
    h("label", { class: "pose-nota" }, h("span", { class: "small muted" }, "nota (opcional)"),
      h("input", { type: "text", id: "pose-nota", maxlength: "200", placeholder: "porquê esta pose", oninput: (ev) => { P.nota = ev.target.value; } })),
    h("div", { class: "actions pose-save" },
      h("button", { class: "btn primary", type: "button", id: "pose-save", onclick: poseSave }, "Gravar"),
      d.manual ? h("button", { class: "btn", type: "button", id: "pose-reset", title: "apaga a pose manual e volta à pose automática", onclick: poseReset }, "Repor automática") : null,
      h("button", { class: "btn", type: "button", id: "pose-cancel", onclick: () => { poseCancel(); } }, "Cancelar")),
    h("p", { class: "small muted pose-help" },
      "Arrasta a peça (ou a bola âmbar para rodar). Setas ±0,1 mm (Shift ±0,5), Q/E ±0,1° (Shift ±1°), Alt+roda ±0,2°, Enter grava, Esc cancela. " +
      "Não há encaixe automático. A pose antiga continua visível no fundo até gravar."));
}
function poseMountPanel() {
  const P = S.pose; if (!P || !P.panel) return;
  // wide screens: under the piece card; phone (bottom sheet): right under the head so the gaps are visible without scrolling
  const narrow = window.matchMedia("(max-width: 900px)").matches;
  const anchor = narrow ? $("#tab-celula .cell-head") : $("#tab-celula .card");
  if (anchor) anchor.after(P.panel); else $("#tab-celula").prepend(P.panel);
}

const POSE_DIRS = { N: "Norte", E: "Este", S: "Sul", W: "Oeste" };
function poseGapClass(g) { const a = Math.abs(g); return a <= 0.3 ? "ok" : (a <= 0.8 ? "mid" : "bad"); }
function poseRender() {
  const P = S.pose; if (!P) return;
  const box = $("#pose-juntas");
  const res = P.res;
  box.replaceChildren(...["N", "E", "S", "W"].map((k) => {
    const j = res && res.juntas ? res.juntas[k] : null;
    const nb = P.d.vizinhas[k];
    const row = h("div", { class: "pose-j", "data-dir": k });
    row.append(h("b", {}, POSE_DIRS[k]), h("span", { class: "muted small" }, nb ? nb.piece : ""));
    if (!res) row.append(h("span", { class: "muted" }, "a medir…"));
    else if (!j || j.gap_mm === null || j.gap_mm === undefined) row.append(h("span", { class: "muted" }, "—"));
    else {
      const g = j.gap_mm;
      row.append(h("span", { class: `pose-gap ${poseGapClass(g)}` }, `${g >= 0 ? "+" : "−"}${fmt(Math.abs(g), 2)} mm`), h("span", { class: "small muted" }, g < 0 ? "sobrepõe" : "folga"));
    }
    return row;
  }));
  const cons = $("#pose-cons");
  if (P.err) { cons.textContent = P.err; cons.className = "pose-cons small bad"; }
  else if (!res) { cons.textContent = ""; cons.className = "pose-cons small"; }
  else {
    const c = res.consistencia || {};
    const lab = c.grau === "impossivel" ? "orientação impossível" : (c.grau === "melhor_rotacao" ? "há melhor rotação" : "orientação consistente");
    const worst = res.pior_mm === null || res.pior_mm === undefined ? "sem vizinhas" : `pior junta ${fmt(res.pior_mm, 2)} mm${res.pior_dir ? " (" + (POSE_DIRS[res.pior_dir] || res.pior_dir) + ")" : ""}`;
    cons.className = `pose-cons small ${c.grau === "impossivel" ? "bad" : (c.grau === "melhor_rotacao" ? "mid" : "ok")}`;
    cons.textContent = `${worst} · ${lab}${c.texto ? " — " + c.texto : ""}`;
  }
  const a = P.d.automatica, c = P.cand;
  $("#pose-diff").textContent = `face à automática: Δθ ${fz(wrap180(c.theta - a.theta_deg), 1)}° · Δdx ${fz(c.dx - a.dx_mm, 2)} · Δdy ${fz(c.dy - a.dy_mm, 2)} mm` +
    (res && res.ms !== undefined ? ` · ${fmt(res.ms, 0)} ms` : "") + (P.limited ? " · no limite do deslocamento" : "");
}
function poseRefresh() {
  const P = S.pose; if (!P) return;
  const c = P.cand, t = poseSvgTransform(P, c);
  const g = $("#pose-piece"); if (g) g.setAttribute("transform", t.str);
  for (const inp of $$("[data-pose-f]", P.panel)) {
    if (document.activeElement === inp) continue;
    inp.value = String(c[inp.dataset.poseF]);
  }
  P.dirty = poseIsDirty(P);
  poseRender();
}

function poseSnap90() {
  const P = S.pose; if (!P) return;
  poseSet({ theta: Math.round(P.cand.theta / 90) * 90 });
}

// ------------------------------------------------------------ teclado
function poseKey(e) {
  const P = S.pose; if (!P) return;
  const tag = (e.target && e.target.tagName) || "";
  const typing = tag === "TEXTAREA" || (tag === "INPUT");
  if (e.key === "Escape") { e.preventDefault(); poseCancel(); return; }
  if (e.key === "Enter") {
    if (tag === "BUTTON") return;                                // o botão focado trata o seu Enter
    if (tag === "INPUT" && e.target.dataset.poseF) { e.target.blur(); return; }
    e.preventDefault(); poseSave(); return;
  }
  if (typing) return;
  poseKeyMove(e);
}

// ------------------------------------------------------------ gravar / repor
function poseBusy(on, label) {
  const P = S.pose; if (!P) return;
  P.busy = on;
  for (const b of $$("button, input", P.panel)) b.disabled = on;
  const sv = $("#pose-save"), rs = $("#pose-reset");
  if (sv) sv.textContent = on && label === "save" ? "a gravar…" : "Gravar";
  if (rs) rs.textContent = on && label === "reset" ? "a repor…" : "Repor automática";
}
function poseJuntasTxt(j) {
  if (!j) return "";
  return ["N", "E", "S", "W"].filter((k) => j[k] && j[k].gap_mm !== null && j[k].gap_mm !== undefined)
    .map((k) => `${k} ${fmt(j[k].gap_mm, 2)}`).join(" · ");
}
async function poseSave() {
  const P = S.pose; if (!P || P.busy) return;
  if (!poseIsDirty(P) && !confirm("A pose não mudou. Gravar na mesma como pose manual?")) return;
  clearTimeout(P.timer);
  poseBusy(true, "save");
  const t0 = performance.now();
  try {
    const r = await api(`/api/pieces/${P.pid}/pose`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(poseSaveBody(P)) });
    const cell = P.d.cell;
    poseClose();
    toast(`pose gravada em ${fmt(r.segundos !== undefined ? r.segundos : (performance.now() - t0) / 1000, 1)} s · juntas ${poseJuntasTxt(r.juntas)} mm`);
    if (r.invariantes && r.invariantes.length) toast("INVARIANTES: " + r.invariantes.join("; "), true);
    if (S.tab === "celula") openCell(cell[0], cell[1], { zoom: false, keep: true });   // the chip first, the raster follows
    await loadAll();
  } catch (e) {
    toast(e.message, true);
    poseBusy(false);
  }
}
async function poseReset() {
  const P = S.pose; if (!P || P.busy) return;
  if (!confirm(`Repor a pose automática de ${P.pid}? A pose manual é apagada.`)) return;
  poseBusy(true, "reset");
  try {
    const r = await api(`/api/pieces/${P.pid}/pose/repor`, { method: "POST" });
    const cell = P.d.cell;
    poseClose();
    toast(`pose automática reposta em ${fmt(r.segundos, 1)} s · juntas ${poseJuntasTxt(r.juntas)} mm`);
    if (S.tab === "celula") openCell(cell[0], cell[1], { zoom: false, keep: true });
    await loadAll();
  } catch (e) {
    toast(e.message, true);
    poseBusy(false);
  }
}
