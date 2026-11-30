/* GUI nova, F6 passo 1 (2026-11-30): «Ver encaixe», o «Pré-visualizar encaixe» da interface antiga.
 *
 * Desenha no tabuleiro (camada #lyr-encaixe) uma candidata do molde do buraco na célula e na pose do ranking, com as
 * vizinhas montadas (ciano), a partir do ``desenho`` de GET /api/holes/{l}/{c} (holeDraw de holes_core.js, o mesmo
 * desenho da antiga). Nenhuma lógica nova no servidor. Uma faixa por cima do tabuleiro diz o que se vê e tem «Voltar»
 * (também Esc), que repõe a vista e o ecrã de onde se veio (o painel do lugar fica como estava; o Diagnóstico volta à
 * mesma secção).
 *
 * Entradas: o painel do lugar vazio (a sugestão e «Peças que podem encaixar aqui») e Diagnóstico › Buracos.
 * Usa globais de core.js (h, $, api, toast), board.js (fitRect, setView, S.vb, S.hr) e novo.js (showTab, nomePeca,
 * lugarTxt, ico, S.painel).
 */
"use strict";

const ENC_CACHE = new Map();             // "l,c|versão" → resposta de /api/holes/{l}/{c} (a versão muda a cada escrita)
const ENC_MAX = 24;
/** GET /api/holes/{l}/{c}, guardado por versão do tabuleiro (o painel redesenha-se muitas vezes por SSE). */
async function encaixeHole(cell) {
  const k = `${cell[0]},${cell[1]}|${S.ver}`;
  if (ENC_CACHE.has(k)) return ENC_CACHE.get(k);
  const p = api(`/api/holes/${cell[0]}/${cell[1]}`);
  ENC_CACHE.set(k, p);
  if (ENC_CACHE.size > ENC_MAX) ENC_CACHE.delete(ENC_CACHE.keys().next().value);
  p.catch(() => ENC_CACHE.delete(k));
  return p;
}
/** O índice da candidata ``piece`` no desenho do buraco, ou -1. */
function encaixeIdx(hd, piece) {
  const cs = (hd && hd.buraco && hd.desenho && hd.desenho.candidatas) || [];
  return cs.findIndex((c) => c && c.piece === piece);
}
/** Abre «Ver encaixe» da peça ``piece`` no lugar ``cell``. ``nome``: como a peça aparece na faixa. */
async function verEncaixe(cell, piece, nome) {
  let hd;
  try { hd = await encaixeHole(cell); } catch (e) { toast(e.message, true); return; }
  const idx = encaixeIdx(hd, piece);
  if (idx < 0) { toast("Não há desenho do encaixe desta peça neste lugar.", true); return; }
  // a 2.ª «Ver encaixe» seguida guarda a vista e o ecrã de antes da 1.ª (o «Voltar» volta ao princípio)
  const prev = S.encaixe ? S.encaixe.prev : { vb: { ...S.vb }, tab: S.tab };
  S.encaixe = { cell: [cell[0], cell[1]], piece, nome: nome || "a peça", prev };
  if (S.tab !== "montar") showTab("montar");
  holeDraw($("#lyr-encaixe"), hd, idx);
  const [l, c] = cell;
  fitRect(c - 1 - 1.5, (l - 1) * S.hr - 1.5, c + 1.5, l * S.hr + 1.5, 0.02, true);
  drawEncaixeBar();
}
function drawEncaixeBar() {
  const E = S.encaixe;
  const old = $("#encaixe-bar");
  if (old) old.remove();
  if (!E) return;
  const bar = h("div", { class: "encaixe-bar", id: "encaixe-bar", role: "status" },
    h("span", {}, h("b", {}, "Ver encaixe: "), `${E.nome} na ${lugarTxt(E.cell).toLowerCase()}`,
      h("span", { class: "encaixe-mais" }, ", com as vizinhas a azul")),
    h("button", { class: "btn", type: "button", id: "encaixe-voltar", onclick: fecharEncaixe }, ico("arrow-left"), "Voltar"));
  $("#board-wrap").append(bar);
  $("#encaixe-voltar").focus({ preventScroll: true });
}
/** «Voltar» / Esc: tira o desenho e repõe a vista e o ecrã de antes. */
function fecharEncaixe() {
  const E = S.encaixe;
  if (!E) return false;
  S.encaixe = null;
  $("#lyr-encaixe").replaceChildren();
  drawEncaixeBar();
  if (E.prev.tab && E.prev.tab !== S.tab) showTab(E.prev.tab);
  setView(E.prev.vb, true);
  return true;
}
/** Botão «Ver encaixe» de uma candidata (``id`` opcional). */
function encaixeBtn(cell, piece, nome, extra = {}) {
  return h("button", { class: "btn", type: "button", "data-ver-encaixe": piece, onclick: () => verEncaixe(cell, piece, nome), ...extra },
    ico("eye"), "Ver encaixe");
}
/** O bloco «Peças que podem encaixar aqui» do painel de um lugar vazio (as 3 do molde do buraco, cada uma com «Ver
 *  encaixe»); preenche-se sozinho e põe «Ver encaixe» nas sugestões do painel (``[data-encaixe-slot]``) cuja peça
 *  tem desenho. Sem vizinha montada (não é um buraco) fica vazio e escondido. */
function encaixeBloco(cell) {
  const box = h("section", { class: "encaixe-bloco", id: "p-encaixe", hidden: true });
  encaixeHole(cell).then((hd) => {
    if (!box.isConnected) return;
    const painel = box.closest("#painel");
    for (const slot of painel ? $$("[data-encaixe-slot]", painel) : []) {
      const pid = slot.dataset.encaixeSlot;
      if (encaixeIdx(hd, pid) >= 0 && !slot.children.length) slot.append(encaixeBtn(cell, pid, slot.dataset.nome));
    }
    const cs = (hd && hd.buraco && hd.candidatas) || [];
    if (!cs.length) return;
    box.hidden = false;
    box.append(h("h4", {}, "Peças que podem encaixar aqui"),
      h("p", { class: "small muted" }, "Pela forma das peças à volta. «Ver encaixe» mostra-a no lugar, no tabuleiro."));
    const ul = h("ul", { class: "encaixe-lista" });
    for (const cd of cs.slice(0, 3)) {
      const nome = nomePeca(cd);
      ul.append(h("li", { class: "encaixe-cand", "data-piece": cd.piece },
        h("img", { class: "peca-img", loading: "lazy", src: `/api/pieces/${cd.piece}.png?pose=scan&size=96&v=${pv(cd.piece)}`, alt: "", "data-pv": cd.piece }),
        h("span", { class: "encaixe-nome" }, nome),
        encaixeIdx(hd, cd.piece) >= 0 ? encaixeBtn(cell, cd.piece, nome) : null));
    }
    box.append(ul);
  }).catch(() => { /* sem molde: o bloco fica escondido */ });
  return box;
}
