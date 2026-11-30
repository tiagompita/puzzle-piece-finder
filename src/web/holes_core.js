/* Núcleo do molde do buraco partilhado pelas duas GUIs (F5 parte 2, 2026-11-30): rótulos da confiança, os grupos da
 * página «Buracos» (holes.js na interface completa, Diagnóstico › Buracos na nova) e a formatação dos números. Puro
 * (menos ``holeDraw``): só usa ``fmt`` de core.js. A lógica é a de antes (só mudou de ficheiro).
 */
"use strict";

const HOLE_CONF_TXT = { alta: "confiança alta", media: "confiança média", sem: "sem candidata fiável" };
const HOLE_CONF_SHORT = { alta: "alta", media: "média", sem: "sem fiável" };
const fmtMargin = (m) => (m === null || m === undefined ? "—" : (m > 999 ? "> 999" : fmt(m, 2)));
const altaPct = (c) => (c && c.precisao !== null && c.precisao !== undefined ? `${fmt(100 * c.precisao, 0)} %` : "—");
const altaIc = (c) => (c && c.ic95 ? ` (IC 95 % ${fmt(100 * c.ic95[0], 0)}–${fmt(100 * c.ic95[1], 0)} %)` : "");
/** Rótulo da página «Buracos» (decisão de GUI, M11_CRITERIOS §8): `media` com 1 vizinha mostra-se como «baixa». */
const HOLE_GROUP_TXT = { alta_pausa: "alta · em pausa", alta_buscar: "alta · em «Vai buscar»", conflito: "alta · afetação em conflito",
  media: "média", baixa: "baixa (1 vizinha)", sem: "sem candidata fiável" };
const HOLE_GROUP_HELP = {
  alta_pausa: "≥ 3 rejeições nas últimas 20 decisões alta: estas sugestões saíram de «Vai buscar» até as reativares.",
  alta_buscar: "já estão em «Vai buscar»; ficam aqui só para referência.",
  conflito: "a candidata nº 1 ficou atribuída a outro buraco na afetação conjunta: não é sugestão.",
  media: "≥ 2 vizinhas mas margem < 1,5, ou candidata única com margem: confirma pelo encaixe físico.",
  baixa: "vizinha única: o molde não chega para decidir; nunca é alta.",
  sem: "nenhuma solta passa a rejeição com margem; as 3 mais próximas ficam só para orientar.",
};
/** O grupo de um buraco de ``GET /api/holes`` (``x``) com o estado ``alta`` (``buracos_alta`` de /api/fetch, ou null). */
function holeGroupOf(x, alta) {
  if (x.confianca === "alta") {
    const c0 = x.candidatas[0];
    if (!c0 || c0.rank !== 1 || (x.atribuida && x.atribuida !== c0.piece)) return "conflito";
    return alta && alta.em_pausa ? "alta_pausa" : "alta_buscar";
  }
  if (x.confianca === "media") return x.m === 1 ? "baixa" : "media";
  return "sem";
}

// ------------------------------------------------------------ desenho da candidata no buraco (F6 passo 1: «Ver encaixe»)
// Movido de holes.js (a interface completa desenha igual): a candidata (âmbar) na pose do ranking e as vizinhas (ciano),
// a partir do ``desenho`` de GET /api/holes/{l}/{c}. Usa ``s`` e ``S.ver`` de core.js / da casca.
const HOLE_SPAN = 1.8;          // células: o PNG da peça (pose=scan) tem o centro do corpo no meio e cobre 1,8 células
function holePath(pts) { return "M" + pts.map(([x, y]) => `${x.toFixed(4)} ${y.toFixed(4)}`).join("L") + "Z"; }
/** Desenha em ``lay`` (um <g> do tabuleiro) as vizinhas e a candidata ``idx`` de ``hd.desenho``; devolve true se havia a
 *  candidata. ``opacidade``: a da imagem da peça. */
function holeDraw(lay, hd, idx, opacidade = 0.88) {
  lay.replaceChildren();
  const dr = hd.desenho || {};
  for (const d of ["N", "E", "S", "W"]) {
    const n = dr.vizinhas && dr.vizinhas[d];
    if (!n || !n.contorno || !n.contorno.length) continue;
    lay.append(s("path", { class: "hole-neigh", d: holePath(n.contorno), transform: n.svg.transform }));
  }
  const cand = dr.candidatas && dr.candidatas[idx];
  if (!cand) return false;
  const g = s("g", { transform: cand.svg.transform, id: "hole-piece" });
  g.append(s("image", { href: `${cand.img}&v=${S.ver}`, x: -HOLE_SPAN / 2, y: -HOLE_SPAN / 2, width: HOLE_SPAN, height: HOLE_SPAN, opacity: opacidade, "pointer-events": "none" }));
  g.append(s("path", { class: "hole-cand", d: holePath(cand.contorno) }));
  lay.append(g);
  return true;
}
