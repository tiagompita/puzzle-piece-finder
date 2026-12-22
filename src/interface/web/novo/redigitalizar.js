/* GUI nova (ronda 2026-12-03): «Digitalizei esta peça de novo», em «Mais opções» do painel da peça (no lugar e solta).
 * Escolhe-se a folha nova (só esta peça); o servidor lê-a sem gravar nada (POST /api/pieces/{id}/redigitalizar/previsao)
 * e mostra as duas imagens lado a lado, os avisos (a forma muito diferente só avisa, nunca bloqueia) e, quando a peça
 * tem um recorte corrigido à mão, que esse recorte era da folha antiga e deixa de ser usado. «Usar a nova» →
 * POST /api/pieces/{id}/redigitalizar {token}; o «Desfazer» do topo é o pedido inverso que a resposta traz (volta à folha
 * antiga e ao recorte à mão). A peça fica com o mesmo saco, nº, estado e lugar. Sem P#### nem números técnicos.
 * Usa core.js e novo.js (S, h, ico, api, toast, nomePeca).
 */
"use strict";

const REDIG_AVISO_MANUAL = "O recorte que corrigiste à mão era da folha antiga e deixa de ser usado.";

/** O bloco dentro de um «Mais opções». ``P``: o estado do painel (S.painel ou S.solta, guarda ``P.redig``);
 *  ``rerender``: redesenha o painel; ``acao``: a função de ação desse painel (actPainel / actSolta). */
function redigBloco(pc, P, rerender, acao) {
  if (!pc || pc.lote === null || pc.lote === undefined || pc.estado === "descartada") return null;   // legado: sem saco
  const st = P.redig;
  if (!st) {
    return h("button", { class: "btn", type: "button", id: "rd-abrir", onclick: () => {
      P.redig = { prev: null, erro: null, a_ler: false, seq: 0 }; P.mais = true; rerender();
    } }, ico("scan-line"), "Digitalizei esta peça de novo");
  }
  const nome = nomePeca(pc);
  const inp = h("input", { type: "file", id: "rd-ficheiro", accept: "image/*,.pdf,application/pdf",
    "aria-label": "Folha nova desta peça", onchange: (e) => { const f = e.target.files && e.target.files[0]; if (f) redigLer(pc, P, rerender, f); } });
  const box = h("div", { class: "rd", id: "rd", role: "group", "aria-label": "Digitalizei esta peça de novo" },
    h("strong", {}, "Digitalizei esta peça de novo"),
    h("p", { class: "small muted" }, `Escolhe a folha nova, só com ${nome.toLowerCase()}. Fica com o mesmo saco, nº e lugar.`),
    inp);
  if (st.a_ler) box.append(h("p", { class: "small", id: "rd-estado", "aria-live": "polite" }, "A ler a folha…"));
  if (st.erro) box.append(h("p", { class: "small erro", id: "rd-erro", role: "alert" }, st.erro));
  const pv = st.prev;
  if (pv) {
    const fig = (src, cap, id) => h("figure", { class: "rd-fig", id }, h("img", { src, alt: `${nome}: ${cap.toLowerCase()}` }),
      h("figcaption", { class: "small muted" }, cap));
    box.append(h("div", { class: "rd-lado", id: "rd-lado" }, fig(pv.img_antes, "Agora", "rd-antes"), fig(pv.img_nova, "Nova", "rd-nova")));
    const av = redigAvisos(pv);
    if (av.length) box.append(h("ul", { class: "rd-avisos small", id: "rd-avisos" }, ...av.map((t) => h("li", {}, t))));
    if (pv.manual && !pv.igual) box.append(h("p", { class: "aviso-recusa", id: "rd-manual", role: "note" }, REDIG_AVISO_MANUAL));
  }
  box.append(h("div", { class: "actions" },
    pv && !pv.igual ? h("button", { class: "btn primary", type: "button", id: "rd-usar", onclick: () => redigUsar(pc, P, acao) }, "Usar a nova") : null,
    h("button", { class: "btn", type: "button", id: "rd-cancelar", onclick: () => { P.redig = null; rerender(); } }, pv && pv.igual ? "Fechar" : "Cancelar")));
  return box;
}
/** Os avisos da comparação em palavras de quem usa o programa (os números ficam no Diagnóstico). */
function redigAvisos(pv) {
  if (pv.igual) return ["Esta folha já é a desta peça: não há nada para trocar."];
  const c = pv.comparacao || {}, out = [];
  if (pv.n_pecas_folha && pv.n_pecas_folha > 1) out.push(`A folha tem ${pv.n_pecas_folha} peças: usei a mais parecida com esta.`);
  if (c.cls_antes && c.cls_depois && c.cls_antes !== c.cls_depois) out.push("Os lados (liso, lingueta, buraco) não batem com os da leitura antiga.");
  if (c.free_mm !== null && c.free_mm !== undefined && c.free_mm > 0.6) out.push("A forma nova é bastante diferente da antiga: confirma que é a mesma peça.");
  else if ((c.cordas_dif_mm || []).some((d) => Math.abs(d) > 0.3)) out.push("Alguns lados medem um pouco diferente da leitura antiga.");
  if (pv.reusar) out.push("Esta folha já tinha sido usada para esta peça: volta a ela.");
  return out;
}
async function redigLer(pc, P, rerender, f) {
  const st = P.redig;
  if (!st) return;
  const seq = ++st.seq;
  st.a_ler = true; st.erro = null; st.prev = null; rerender();
  const fd = new FormData();
  fd.append("file", f, f.name);
  try {
    const r = await api(`/api/pieces/${encodeURIComponent(pc.id)}/redigitalizar/previsao`, { method: "POST", body: fd });
    if (P.redig !== st || st.seq !== seq) return;
    st.prev = r;
  } catch (e) { if (P.redig === st && st.seq === seq) st.erro = e.message; }
  if (P.redig !== st || st.seq !== seq) return;
  st.a_ler = false; rerender();
}
function redigUsar(pc, P, acao) {
  const st = P.redig;
  if (!st || !st.prev || st.prev.igual) return;
  const tok = st.prev.token, nome = nomePeca(pc);
  P.redig = null;
  return acao({ url: `/api/pieces/${encodeURIComponent(pc.id)}/redigitalizar`, body: { token: tok } }, "A trocar pela folha nova…",
    (r) => ({ tipo: "redigitalizar", msg: `${nome} passa a usar a folha nova.`, inversa: r.inversa }));
}
