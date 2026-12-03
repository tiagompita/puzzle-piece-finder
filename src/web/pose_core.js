/* Núcleo do editor de pose manual, partilhado pela interface completa (pose.js) e pela GUI nova (novo/posicao.js;
 * F5, 2026-11-29e): geometria, camada SVG (#pose-layer: vizinhas, peça, pega de rotação), arrastar / rodar / roda,
 * teclas de deslocar, limites, avaliação ao vivo (POST /api/pieces/{id}/pose/avaliar, debounce, 1 pedido em voo,
 * respostas antigas descartadas) e o corpo do POST /pose. O estado vive em S.pose; o anfitrião dá
 * ``P.host = {refresh(), render()}`` (o painel). Limite de rotação opcional: ``P.limTheta`` = desvio máximo em graus
 * face à pose automática (GUI nova: 15); ``P.thetaPreso`` diz se a última mudança bateu nesse limite.
 * Usa globais de core.js e board.js ($, $$, s, S, api, fmt, clientToBoard). */
"use strict";

const POSE_DEBOUNCE_MS = 120;
const POSE_ROT_R = 1.1;             // pega de rotação, em células a partir do pivô
const POSE_EPS = 1e-6;
const r3 = (v) => Math.round(v * 1000) / 1000;
const fz = (v, nd) => fmt(Number(v.toFixed(nd)) + 0, nd);          // no «-0,0»
const wrap180 = (a) => { let x = ((a + 180) % 360 + 360) % 360 - 180; return x === -180 ? 180 : x; };

// ------------------------------------------------------------ geometria
function poseSvgTransform(P, c) {
  const d = P.d;
  const tx = (d.cell[1] - 0.5) + c.dx / d.w_mm, ty = (d.cell[0] - 0.5) * d.hr + c.dy / d.w_mm;
  return { tx, ty, str: `translate(${tx.toFixed(5)} ${ty.toFixed(5)}) rotate(${c.theta.toFixed(4)})` };
}
const poseClose2 = (a, b) => Math.abs(a - b) < POSE_EPS;
function poseIsDirty(P) {
  const e = P.d.efetiva, c = P.cand;
  return !(poseClose2(wrap180(c.theta - e.theta_deg), 0) && poseClose2(c.dx, e.dx_mm) && poseClose2(c.dy, e.dy_mm));
}

function poseBuildLayer() {
  const P = S.pose, d = P.d, lay = $("#pose-layer");
  lay.replaceChildren();
  const neigh = s("g", { id: "pose-neigh" });
  for (const dir of ["N", "E", "S", "W"]) {
    const n = d.vizinhas[dir];
    if (!n || !n.contorno || !n.contorno.length) continue;
    neigh.append(s("path", { class: "pose-neigh", "data-dir": dir, d: poseDraw(n.contorno), transform: n.svg.transform }));
  }
  lay.append(neigh);
  const g = s("g", { id: "pose-piece" });
  // desenho=1: com a regra da face ligada (src/face.py), a peça como o tabuleiro a desenha (sem a sombra do scanner);
  // desligada, o servidor devolve a mesma imagem de sempre
  g.append(s("image", { id: "pose-img", href: `/api/pieces/${P.pid}.png?pose=scan&size=600&desenho=1&v=${S.ver}`, x: -0.9, y: -0.9, width: 1.8, height: 1.8,
    opacity: 0.85, "pointer-events": "none" }));
  g.append(s("path", { id: "pose-hit", class: "pose-contour", d: poseDraw(d.contorno) }));
  g.append(s("line", { class: "pose-arm", x1: 0, y1: 0, x2: 0, y2: -POSE_ROT_R }));
  g.append(s("circle", { class: "pose-pivot", cx: 0, cy: 0, r: 0.035 }));
  g.append(s("circle", { id: "pose-rot-hit", class: "pose-rot-hit", cx: 0, cy: -POSE_ROT_R, r: 0.32 }));
  g.append(s("circle", { id: "pose-rot", class: "pose-rot", cx: 0, cy: -POSE_ROT_R, r: 0.11, "pointer-events": "none" }));
  lay.append(g);
  poseWireDrag($("#pose-hit"), "move");
  poseWireDrag($("#pose-rot-hit"), "rot");
}
function poseDraw(pts) { return "M" + pts.map(([x, y]) => `${x.toFixed(4)} ${y.toFixed(4)}`).join("L") + "Z"; }

// ------------------------------------------------------------ alterar a candidata (só por ação do utilizador)
function poseLimit(P, c) {
  const L = P.d.limites; let lim = false;
  const cl = (v, m) => { if (v > m) { lim = true; return m; } if (v < -m) { lim = true; return -m; } return v; };
  c.dx = r3(cl(c.dx, L.dx_max_mm)); c.dy = r3(cl(c.dy, L.dy_max_mm)); c.theta = r3(wrap180(c.theta));
  P.limited = lim;
  P.thetaPreso = false;
  if (P.limTheta) {                       // GUI nova: ajuste fino, até ±limTheta graus face à rotação automática
    const a = P.d.automatica.theta_deg, dv = wrap180(c.theta - a);
    if (Math.abs(dv) > P.limTheta + POSE_EPS) { c.theta = r3(wrap180(a + Math.sign(dv) * P.limTheta)); P.thetaPreso = true; }
  }
  return c;
}
function poseSet(patch) {
  const P = S.pose; if (!P || P.busy) return;
  const c = { ...P.cand };
  for (const k of ["theta", "dx", "dy"]) if (patch[k] !== undefined && Number.isFinite(patch[k])) c[k] = patch[k];
  P.cand = poseLimit(P, c);
  P.host.refresh();
  poseSchedule(POSE_DEBOUNCE_MS);
}
function poseSetFromInput(key, el) {
  const v = parseFloat(el.value);
  if (!Number.isFinite(v)) return;
  poseSet({ [key]: v });
}
function poseUseAuto() {
  const P = S.pose; if (!P) return;
  const a = P.d.automatica;
  poseSet({ theta: a.theta_deg, dx: a.dx_mm, dy: a.dy_mm });
}

// ------------------------------------------------------------ rato / toque
function poseBoardPt(e) { return clientToBoard(e.clientX, e.clientY); }
function poseWireDrag(el, mode) {
  el.addEventListener("pointerdown", (e) => {
    const P = S.pose; if (!P || P.busy) return;
    if (e.button !== undefined && e.button !== 0) return;     // botão do meio / direito: pan e menus ficam como estão
    e.stopPropagation();
    el.setPointerCapture(e.pointerId);
    const p0 = poseBoardPt(e), t = poseSvgTransform(P, P.cand);
    P.drag = { id: e.pointerId, mode, p0, c0: { ...P.cand }, a0: Math.atan2(p0.y - t.ty, p0.x - t.tx), pivot: t };
    el.classList.add("grab");
  });
  el.addEventListener("pointermove", (e) => {
    const P = S.pose, D = P && P.drag; if (!D || D.id !== e.pointerId) return;
    e.stopPropagation();
    const p = poseBoardPt(e), w = P.d.w_mm;
    if (D.mode === "move") poseSet({ dx: D.c0.dx + (p.x - D.p0.x) * w, dy: D.c0.dy + (p.y - D.p0.y) * w });
    else {
      const a = Math.atan2(p.y - D.pivot.ty, p.x - D.pivot.tx);
      poseSet({ theta: D.c0.theta + wrap180((a - D.a0) * 180 / Math.PI) });
    }
  });
  const end = (e) => {
    const P = S.pose, D = P && P.drag; if (!D || D.id !== e.pointerId) return;
    e.stopPropagation();
    P.drag = null; el.classList.remove("grab");
  };
  el.addEventListener("pointerup", end);
  el.addEventListener("pointercancel", end);
}
function poseWheel(e) {
  const P = S.pose; if (!P) return;
  poseSet({ theta: P.cand.theta + (e.deltaY < 0 ? 0.2 : -0.2) });
}

// ------------------------------------------------------------ avaliar ao vivo
function poseSchedule(delay) {
  const P = S.pose; if (!P) return;
  clearTimeout(P.timer);
  P.timer = setTimeout(poseFire, delay);
}
async function poseFire() {
  const P = S.pose; if (!P) return;
  if (P.inflight) { P.again = true; return; }
  P.inflight = true; P.again = false;
  const my = ++P.seq, c = { ...P.cand };
  try {
    const r = await api(`/api/pieces/${P.pid}/pose/avaliar`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theta_deg: c.theta, dx_mm: c.dx, dy_mm: c.dy }) });
    if (S.pose === P && my === P.seq) { P.res = r; P.err = null; P.host.render(); }
  } catch (e) {
    if (S.pose === P && my === P.seq) { P.err = e.message; P.host.render(); }
  } finally {
    P.inflight = false;
    if (S.pose === P && P.again) poseSchedule(0);
  }
}

/** As teclas de mover / rodar (setas ±0,1 mm, Shift ±0,5; Q/E ±0,1°, Shift ±1°); true se a tecla era destas. */
function poseKeyMove(e) {
  const P = S.pose; if (!P) return false;
  if (e.ctrlKey || e.metaKey || e.altKey) return false;
  const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  const sh = e.shiftKey, c = P.cand;
  const mm = sh ? 0.5 : 0.1, dg = sh ? 1 : 0.1;
  if (k === "ArrowRight") poseSet({ dx: c.dx + mm });
  else if (k === "ArrowLeft") poseSet({ dx: c.dx - mm });
  else if (k === "ArrowDown") poseSet({ dy: c.dy + mm });
  else if (k === "ArrowUp") poseSet({ dy: c.dy - mm });
  else if (k === "q") poseSet({ theta: c.theta - dg });
  else if (k === "e") poseSet({ theta: c.theta + dg });
  else return false;
  e.preventDefault();
  return true;
}
/** O corpo do POST /api/pieces/{id}/pose (as duas interfaces mandam exatamente isto). */
function poseSaveBody(P) {
  const c = P.cand;
  return { theta_deg: c.theta, dx_mm: c.dx, dy_mm: c.dy, nota: P.nota || undefined };
}
