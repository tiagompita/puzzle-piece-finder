/* «Ajustar posição» (pose manual) na GUI nova (F5 parte 1, 2026-11-29e; ESPEC §4.4 e P8).
 *
 * O motor é o mesmo da interface completa: ../pose_core.js (camada #pose-layer, arrastar, pega de rotação, Alt+roda,
 * setas e Q/E, avaliação ao vivo, corpo do POST /pose). Aqui fica o anfitrião da GUI nova:
 *  - entrada pelo painel da peça no lugar › «Mais opções» › «Ajustar posição» (só peças colocadas);
 *  - por omissão só a peça e a pega de rotação; «Mostrar contornos» (desligado) mostra o contorno dela e das vizinhas;
 *  - folgas N/E/S/O como números no painel e a consistência numa frase; sem linhas no tabuleiro;
 *  - ajuste fino: a rotação fica presa a ±POS_LIM_GRAUS da rotação automática (rotações maiores: «Rodar» do grupo/lugar);
 *  - «Gravar» / «Repor automática» / «Cancelar»; «Pose automática» só pré-visualiza; sem «Alinhar a 90°»;
 *  - desfazer pela faixa (S.undo): gravar → repor a pose manual anterior ou a automática; repor → a manual de antes.
 */
"use strict";

const POS_LIM_GRAUS = 15;
const POS_DIRS = [["N", "Em cima"], ["E", "À direita"], ["S", "Em baixo"], ["W", "À esquerda"]];

async function abrirPosicao(pid) {
  if (S.pose || S.ced || S.busy) return;
  let d;
  try { d = await api(`/api/pieces/${pid}/pose`); } catch (e) { toast(e.message, true); return; }
  const e = d.efetiva;
  const P = S.pose = { pid, d, cand: { theta: r3(wrap180(e.theta_deg)), dx: r3(e.dx_mm), dy: r3(e.dy_mm) }, res: null, err: null, dirty: false,
    seq: 0, timer: null, inflight: false, again: false, busy: false, nota: "", limited: false, drag: null,
    limTheta: POS_LIM_GRAUS, thetaPreso: false, contornos: false, conf: false, painel: S.painel,
    host: { refresh: posRefresh, render: posAtualiza } };
  S.onPoseWheel = poseWheel;                // board.js: Alt+roda roda a peça
  document.body.dataset.pose = pid;
  const [l, c] = d.cell;
  fitRect(c - 1 - 1.5, (l - 1) * S.hr - 1.5, c + 1.5, l * S.hr + 1.5, 0.02);
  poseBuildLayer();
  posContornos(false);
  S.modo = "pose";
  renderMontar();
  posRefresh();
  poseSchedule(0);
}
function posFechar() {
  const P = S.pose;
  if (P) { clearTimeout(P.timer); P.seq++; }
  S.pose = null;
  const lay = $("#pose-layer"); if (lay) lay.replaceChildren();
  delete document.body.dataset.pose;
  if (S.modo === "pose") S.modo = P && P.painel ? "painel" : "cartao";
  renderMontar();
}
function posCancelar() {
  const P = S.pose; if (!P || P.busy) return;
  if (poseIsDirty(P) && !P.conf) { P.conf = true; renderMontar(); return; }
  posFechar();
}
function posContornos(on) {
  const P = S.pose; if (!P) return;
  P.contornos = on;
  const lay = $("#pose-layer"); if (lay) lay.classList.toggle("sem-contornos", !on);
}

// ------------------------------------------------------------ painel
const posGap = (g) => (g < 0 ? `sobrepõe ${fmt(-g, 1)} mm` : `${fmt(g, 1)} mm de folga`);
function posFolgas() {
  const P = S.pose, res = P.res;
  return h("ul", { class: "pos-folgas", id: "pos-folgas" }, ...POS_DIRS.map(([k, t]) => {
    const j = res && res.juntas ? res.juntas[k] : null, nb = P.d.vizinhas[k];
    let txt, cl = "";
    if (!nb) txt = "sem peça ao lado";
    else if (!res) txt = "a medir…";
    else if (!j || j.gap_mm === null || j.gap_mm === undefined) txt = "não deu para medir";
    else { txt = posGap(Number(j.gap_mm.toFixed(1)) + 0); const a = Math.abs(j.gap_mm); cl = a <= 0.3 ? "ok" : (a <= 0.8 ? "mid" : "bad"); }
    return h("li", { "data-dir": k, class: cl }, h("b", {}, t), h("span", {}, txt));
  }));
}
function posFrase() {
  const P = S.pose, res = P.res;
  if (P.err) return ["bad", "Não consegui medir esta posição."];
  if (!res) return ["", ""];
  const g = (res.consistencia || {}).grau;
  if (g === "impossivel") return ["bad", "Assim a peça não pode estar certa: as vizinhas não encaixam nesta rotação."];
  if (g === "melhor_rotacao") return ["mid", "As vizinhas encaixam melhor noutra rotação."];
  return ["ok", "A rotação bate com as vizinhas."];
}
function posRodado() {
  const P = S.pose, a = P.d.automatica;
  const dv = Number(wrap180(P.cand.theta - a.theta_deg).toFixed(1)) + 0;
  return dv === 0 ? "Rotação igual à automática." : `Rodada ${fmt(Math.abs(dv), 1)}° ${dv > 0 ? "para a direita" : "para a esquerda"} em relação à automática.`;
}
function renderPosicao(T) {
  const P = S.pose, d = P.d;
  const box = h("div", { class: "card painel pos-painel", id: "pos-painel" });
  const pc = P.painel && P.painel.d ? P.painel.d.peca : null;
  box.append(...[h("span", { class: "kicker" }, "Ajustar posição"),
    pc && pc.lote !== null && pc.lote !== undefined ? h("div", { class: "bag" }, `Saco ${pc.lote} · nº ${pc.n_no_lote ?? "?"}`) : null].filter(Boolean),
    h("div", { class: "where" }, lugarLongo(d.cell)),
    h("p", { class: "small muted" }, "Arrasta a peça para a mover; arrasta a bola âmbar para rodar. Setas e Q / E para ajustes finos."),
    h("h3", { class: "pos-k" }, "Folgas com as vizinhas"), posFolgas());
  const [fk, ft] = posFrase();
  box.append(h("p", { class: `pos-cons ${fk}`, id: "pos-cons" }, ft),
    h("p", { class: "small muted", id: "pos-rodado" }, posRodado()),
    h("p", { class: "pos-aviso", id: "pos-aviso", hidden: !P.thetaPreso }, "Para rodar mais, usa «Rodar» no grupo ou no lugar."),
    h("label", { class: "menu-check pos-contornos" }, h("input", { type: "checkbox", id: "pos-contornos", checked: P.contornos ? true : null,
      onchange: (ev) => posContornos(ev.target.checked) }), "Mostrar contornos"));
  if (P.conf) {
    box.append(h("div", { class: "confirmar", id: "pos-conf", role: "alertdialog", "aria-label": "Descartar as alterações?" },
      h("p", {}, "Descartar as alterações à posição?"),
      h("div", { class: "actions" },
        h("button", { class: "btn primary", type: "button", id: "pos-conf-sim", onclick: posFechar }, "Descartar"),
        h("button", { class: "btn", type: "button", id: "pos-conf-nao", onclick: () => { P.conf = false; renderMontar(); } }, "Continuar a ajustar"))));
  }
  const col = h("div", { class: "btn-col" },
    h("button", { class: "btn primary big", type: "button", id: "pos-gravar", disabled: P.busy ? true : null, onclick: posGravar }, ico("check"), P.busy === "gravar" ? "A gravar…" : "Gravar"),
    h("button", { class: "btn", type: "button", id: "pos-auto", disabled: P.busy ? true : null, onclick: poseUseAuto,
      title: "mostra a posição automática (só grava com «Gravar»)" }, "Ver a posição automática"),
    d.manual ? h("button", { class: "btn", type: "button", id: "pos-repor", disabled: P.busy ? true : null, onclick: posRepor }, ico("undo-2"),
      P.busy === "repor" ? "A repor…" : "Repor automática") : null,
    h("button", { class: "btn", type: "button", id: "pos-cancelar", disabled: P.busy ? true : null, onclick: posCancelar }, "Cancelar"));
  box.append(col);
  T.append(box);
}
/** Atualiza só os números (o resto do painel fica; chamado a cada avaliação e a cada mudança da candidata). */
function posAtualiza() {
  const P = S.pose; if (!P) return;
  const f = $("#pos-folgas"); if (f) f.replaceWith(posFolgas());
  const c = $("#pos-cons"); if (c) { const [k, t] = posFrase(); c.className = `pos-cons ${k}`; c.textContent = t; }
  const r = $("#pos-rodado"); if (r) r.textContent = posRodado();
  const a = $("#pos-aviso"); if (a) a.hidden = !P.thetaPreso;
}
function posRefresh() {
  const P = S.pose; if (!P) return;
  const g = $("#pose-piece"); if (g) g.setAttribute("transform", poseSvgTransform(P, P.cand).str);
  P.dirty = poseIsDirty(P);
  posAtualiza();
}

// ------------------------------------------------------------ gravar / repor (com desfazer)
const posPoseReq = (pid, m) => ({ url: `/api/pieces/${pid}/pose`, body: { theta_deg: m.theta_deg, dx_mm: m.dx_mm, dy_mm: m.dy_mm, nota: m.nota || undefined } });
const posReporReq = (pid) => ({ url: `/api/pieces/${pid}/pose/repor`, body: {} });
async function posEscrever(req, qual, msg, inversa) {
  const P = S.pose; if (!P || P.busy) return;
  clearTimeout(P.timer);
  P.busy = qual; renderMontar();
  try {
    const r = await post(req.url, req.body);
    writeFailed(r);
    const pid = P.pid;
    posFechar();
    S.undo = { painel: true, tipo: "posicao", msg, inversa, depois: async () => { pecaMudou(pid); } };
    S.fixado = null;
    pecaMudou(pid);
    renderMontar();
    toastUndo(msg);
    await afterWrite();
    await refreshPainel();
  } catch (e) { if (S.pose === P) { P.busy = false; renderMontar(); } toast(e.message, true); }
}
function posGravar() {
  const P = S.pose; if (!P) return;
  const ant = P.d.manual;
  posEscrever({ url: `/api/pieces/${P.pid}/pose`, body: poseSaveBody(P) }, "gravar", "Posição gravada.",
    ant ? posPoseReq(P.pid, ant) : posReporReq(P.pid));
}
function posRepor() {
  const P = S.pose; if (!P || !P.d.manual) return;
  posEscrever(posReporReq(P.pid), "repor", "Posição automática reposta.", posPoseReq(P.pid, P.d.manual));
}

// ------------------------------------------------------------ teclas (novo.js chama posKey antes das suas)
function posKey(e) {
  const P = S.pose; if (!P) return false;
  if (e.key === "Escape") { e.preventDefault(); if (P.conf) { P.conf = false; renderMontar(); } else posCancelar(); return true; }
  const tag = (e.target && e.target.tagName) || "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "BUTTON") return false;
  if (e.key === "Enter") { e.preventDefault(); posGravar(); return true; }
  return poseKeyMove(e);
}
