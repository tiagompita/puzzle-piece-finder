/* 2026-12-10 (pedido do Tiago): Diagnóstico › «Validar recortes». Uma ronda de peças difíceis de recortar (muito detalhe
 * junto ao corte, cor parecida com o fundo), uma de cada vez: à esquerda o scan com o corte a laranja, à direita a peça
 * como fica no tabuleiro. «Bem recortada» avança; «Mal recortada» grava a resposta e abre o «Corrigir recorte» dessa
 * peça (o recorte que o Tiago guarda passa a ser a verdade dessa peça). As respostas vão por
 * POST /api/validacao_recortes/responder (só acrescentar; ``inversa`` = a resposta anterior), com o dgAcao do
 * Diagnóstico: desfazer e histórico. Sem números técnicos no ecrã.
 * Usa diagnostico.js (dgAcao, dgPost, drawDg, dgContar), recorte.js (abrirRecorte) e novo.js/core.js (S, h, api, lightbox).
 */
"use strict";

const VR_RESP = [["bem", "Bem recortada"], ["mal", "Mal recortada: corrigir"], ["nao_sei", "Não sei"]];
const VR_TXT = Object.fromEntries(VR_RESP);

function vr() {
  if (!S.vr) S.vr = { d: null, i: null };
  return S.vr;
}
const vrNome = (it) => (it.lote !== null && it.lote !== undefined ? `Saco ${it.lote} · nº ${it.n_no_lote ?? "?"}` : "Peça sem saco")
  + (it.celula ? ` · linha ${it.celula[0]}, coluna ${it.celula[1]}` : "");

/** A secção: a amostra, a peça ``S.vr.i`` (ou o fim). */
async function dgRecortes(box) {
  const V = vr();
  const d = await api("/api/validacao_recortes");
  V.d = d;
  if (!box.isConnected) return;
  if (!d.amostra) { box.append(h("p", { class: "muted", id: "vr-vazio" }, "Ainda não há peças para validar.")); return; }
  const n = d.itens.length, pg = d.progresso || {};
  if (V.i === null || V.i === undefined) {
    const k = d.itens.findIndex((x) => x.pid === pg.primeira_sem_resposta);
    V.i = k >= 0 ? k : 0;
  }
  V.i = Math.max(0, Math.min(V.i, n));
  box.append(h("p", { class: "vj-intro", id: "vr-intro" },
    "Peças difíceis de recortar. O recorte está bem? Se não, corrige-o: o teu recorte passa a ser o certo para essa peça e ajuda a afinar as outras."));
  const nav = (extra) => h("div", { class: "vj-nav" },
    h("strong", { id: "vr-pos" }, V.i < n ? `Peça ${V.i + 1} de ${n}` : "Fim"),
    h("button", { class: "btn", type: "button", id: "vr-ant", disabled: V.i === 0 ? true : null, onclick: () => { V.i -= 1; drawDg(); } }, "Anterior"),
    V.i < n ? h("button", { class: "btn", type: "button", id: "vr-seg", onclick: () => { V.i += 1; drawDg(); } }, "Seguinte") : null,
    pg.primeira_sem_resposta
      ? h("button", { class: "btn", type: "button", id: "vr-primeira", onclick: () => { V.i = d.itens.findIndex((x) => x.pid === pg.primeira_sem_resposta); drawDg(); } },
        "Próxima por responder")
      : null,
    h("span", { class: "small muted", id: "vr-prog" },
      `${pg.feitas || 0} de ${n} respondidas` + (pg.mal ? ` · ${pg.mal} mal recortadas, ${pg.corrigidas || 0} já corrigidas` : "")),
    extra || null);
  if (V.i >= n) {
    box.append(nav(), h("p", { class: "vj-fim", id: "vr-fim" }, pg.acabou ? "Obrigado, respondeste a todas." : `Faltam ${n - (pg.feitas || 0)} peças por responder.`));
    return;
  }
  const it = d.itens[V.i];
  box.append(nav());
  const src = `/api/validacao_recortes/img/${encodeURIComponent(it.pid)}.jpg?v=${S.ver}${S.dv || ""}.${it.manual ? 1 : 0}`;
  box.append(h("figure", { class: "vr-fig", "data-pid": it.pid },
    h("figcaption", {}, h("strong", {}, vrNome(it)),
      it.motivos.length ? h("span", { class: "small muted" }, ` · ${it.motivos.join(", ")}`) : null,
      it.manual ? h("span", { class: "chip-line vr-manual" }, "já tem o teu recorte") : null),
    h("button", { type: "button", class: "vj-img-b", "aria-label": "Ver em ecrã inteiro", onclick: () => lightbox(src, vrNome(it)) },
      h("img", { id: "vr-img", src, alt: "À esquerda o scan com o corte a laranja, à direita a peça como fica no tabuleiro" })),
    h("p", { class: "small muted" }, "À esquerda: o scan, com o corte a laranja. À direita: a peça como fica no tabuleiro.")));
  box.append(h("div", { class: "vj-resp", role: "group", "aria-label": "Resposta", id: "vr-resp" },
    h("strong", { class: "vj-q" }, "O recorte está bem?"),
    ...VR_RESP.map(([k, t]) => h("button", { type: "button", class: "btn" + (it.resposta === k ? " primary" : ""), "data-r": k,
      "aria-pressed": it.resposta === k ? "true" : "false", onclick: () => vrResponder(it, k) }, t)),
    it.resposta === "mal" || it.manual
      ? h("button", { type: "button", class: "btn", id: "vr-corrigir", onclick: () => abrirRecorte(it.pid, { tipo: "diagnostico" }) },
        ico("scissors"), "Corrigir recorte")
      : null));
}

/** Uma resposta; «Bem» e «Não sei» avançam, «Mal» abre o «Corrigir recorte» da peça (e fica nela). */
function vrResponder(it, resposta) {
  const V = vr();
  const idx = V.i, n = (V.d && V.d.itens) ? V.d.itens.length : 0;
  dgAcao(dgPost("/api/validacao_recortes/responder", { pid: it.pid, resposta }), "A gravar…", (res) => {
    if (resposta === "mal") setTimeout(() => abrirRecorte(it.pid, { tipo: "diagnostico" }), 0);
    else V.i = Math.min(idx + 1, n);
    return { tipo: "validar", msg: `${vrNome(it)}: «${VR_TXT[resposta]}».`, inversa: res.inversa,
      depois: async () => { V.i = idx; setTimeout(() => { if (S.tab === "diagnostico") { drawDg(); dgContar(); } }, 0); } };
  }, { tabuleiro: false });
}
