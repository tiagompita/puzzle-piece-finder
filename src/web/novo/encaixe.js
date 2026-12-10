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
  S.encaixe = { cell: [cell[0], cell[1]], piece, nome: nome || "a peça", prev, hd, idx, rot: 0, dx: 0, dy: 0, ver: true };
  if (S.tab !== "montar") showTab("montar");
  holeDraw($("#lyr-encaixe"), hd, idx);
  encaixeLigar();
  const [l, c] = cell;
  fitRect(c - 1 - 1.5, (l - 1) * S.hr - 1.5, c + 1.5, l * S.hr + 1.5, 0.02, true);
  drawEncaixeBar();
}
// 2026-12-09 (o Tiago: «no Ver encaixe não consigo fazer mais nada»): na mesma faixa, mostrar/esconder a peça, «Rodar»
// 90°, arrastar a peça para a acertar (só no ecrã) e responder «Encaixa» / «Não encaixa» sem voltar atrás. «Encaixa»
// grava a peça no lugar (POST /api/holes/{l}/{c}/confirmar) e, se a rodaste, a rotação (acao rodar); o arrasto não se grava.
function drawEncaixeBar() {
  const E = S.encaixe;
  const old = $("#encaixe-bar");
  if (old) old.remove();
  if (!E) return;
  const busy = !!E.busy;
  const bar = h("div", { class: "encaixe-bar", id: "encaixe-bar", role: "status" },
    h("div", { class: "encaixe-l1" },
      h("span", {}, h("b", {}, "Ver encaixe: "), `${E.nome} na ${lugarTxt(E.cell).toLowerCase()}`,
        h("span", { class: "encaixe-mais" }, ". Arrasta a peça para a acertar.")),
      h("button", { class: "btn", type: "button", id: "encaixe-voltar", onclick: fecharEncaixe }, ico("arrow-left"), "Voltar")),
    h("div", { class: "encaixe-l2" },
      h("label", { class: "encaixe-sw" }, h("input", { type: "checkbox", id: "encaixe-mostrar", role: "switch", checked: E.ver ? true : null,
        onchange: (e) => { E.ver = e.target.checked; encaixePose(); } }), h("span", {}, "Peça")),
      h("button", { class: "btn", type: "button", id: "encaixe-rodar", disabled: busy || null, onclick: () => { E.rot = (E.rot + 90) % 360; encaixePose(); } },
        ico("rotate-cw"), "Rodar"),
      h("span", { class: "encaixe-esp" }),
      h("button", { class: "btn primary", type: "button", id: "encaixe-sim", disabled: busy || null, onclick: () => encaixeResponder(true) }, ico("check"), "Encaixa"),
      h("button", { class: "btn", type: "button", id: "encaixe-nao", disabled: busy || null, onclick: () => encaixeResponder(false) }, ico("x"), "Não encaixa")));
  $("#board-wrap").append(bar);
  $("#encaixe-voltar").focus({ preventScroll: true });
}
/** A pose mostrada da candidata: a do ranking + o que o Tiago arrastou (``dx``/``dy``, em células) e rodou (``rot``). */
function encaixePose() {
  const E = S.encaixe, g = $("#hole-piece");
  if (!E || !g) return;
  const sv = ((E.hd.desenho || {}).candidatas || [])[E.idx].svg;
  const [tx, ty] = sv.translate;
  g.setAttribute("transform", `translate(${(tx + E.dx).toFixed(5)} ${(ty + E.dy).toFixed(5)}) rotate(${(sv.rotate_deg + E.rot).toFixed(4)})`);
  g.style.display = E.ver ? "" : "none";
}
/** Liga o arrasto à peça desenhada (um caminho transparente por cima do contorno; o tabuleiro não se mexe). */
function encaixeLigar() {
  const g = $("#hole-piece"), E = S.encaixe;
  if (!g || !E) return;
  const cont = ((E.hd.desenho || {}).candidatas || [])[E.idx].contorno;
  const hit = s("path", { class: "hole-hit", id: "hole-hit", d: holePath(cont) });
  g.append(hit);
  encaixePose();
  let D = null;
  hit.addEventListener("pointerdown", (e) => {
    if (e.button !== undefined && e.button !== 0) return;
    e.stopPropagation();
    hit.setPointerCapture(e.pointerId);
    const p = clientToBoard(e.clientX, e.clientY);
    D = { id: e.pointerId, x: p.x, y: p.y, dx: E.dx, dy: E.dy };
    hit.classList.add("grab");
  });
  hit.addEventListener("pointermove", (e) => {
    if (!D || D.id !== e.pointerId || S.encaixe !== E) return;
    e.stopPropagation();
    const p = clientToBoard(e.clientX, e.clientY);
    E.dx = D.dx + (p.x - D.x); E.dy = D.dy + (p.y - D.y);
    encaixePose();
  });
  const fim = (e) => { if (D && D.id === e.pointerId) { e.stopPropagation(); D = null; hit.classList.remove("grab"); } };
  hit.addEventListener("pointerup", fim);
  hit.addEventListener("pointercancel", fim);
}
/** «Encaixa» / «Não encaixa» no próprio «Ver encaixe»: grava, fecha o desenho (volta ao ecrã de antes) e deixa «Desfazer». */
async function encaixeResponder(sim) {
  const E = S.encaixe;
  if (!E || E.busy || S.busy) return;
  const [l, c] = E.cell, rot = E.rot;
  E.busy = true; drawEncaixeBar();
  try {
    const r = await post(`/api/holes/${l}/${c}/${sim ? "confirmar" : "rejeitar"}`, { piece: E.piece });
    if (r && r.error) throw new Error(r.error);
    let u;
    if (sim) {
      if (rot) {
        const rr = await post("/api/confirm", { acao: "rodar", piece: E.piece, graus: rot });
        if (rr && rr.error) toast(`A peça ficou no lugar, mas não consegui rodá-la: ${rr.error}`, true);
      }
      u = { tipo: "encaixa", msg: `${E.nome}: posta na ${lugarTxt(E.cell).toLowerCase()}.`,
        inversa: { url: "/api/confirm", body: { acao: "unplace", piece: E.piece, desfaz: true } } };
    } else {
      u = { tipo: "nao", msg: `${E.nome}: não encaixa na ${lugarTxt(E.cell).toLowerCase()}.`,
        inversa: { url: "/api/confirm", body: { acao: "undo_reject", rejeicoes: [{ piece: E.piece, cell: [l, c], origin: "buraco" }] } } };
    }
    S.undo = { painel: true, dg: true, ...u }; S.fixado = null;
    E.busy = false;
    fecharEncaixe();
    toastUndo(u.msg);
    await afterWrite(r);
    if (S.painel && S.modo === "painel") await refreshPainel();
    if (S.tab === "diagnostico" && typeof drawDg === "function") { drawDg(); dgContar(); }
  } catch (e) {
    E.busy = false;
    if (S.encaixe === E) drawEncaixeBar();
    toast(e.message, true);
  }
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
