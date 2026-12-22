/* GUI nova, F5 parte 2 (2026-11-30): «Mudar de saco», em «Mais opções» do painel da peça (no lugar e solta).
 * Uma peça muda de saco com a folha inteira (o saco é da folha: todas as peças dessa folha mudam juntas; decisão
 * de 2026-11-30). Escolhe-se o saco; antes de confirmar o programa diz quantas peças mudam e o nº novo desta peça
 * (GET /api/relot/previsao, sem gravar). Confirmar → POST /api/confirm {acao: relot}, o mesmo caminho do
 * ``python -m src.projeto.confirm --relot``; o «Desfazer» do topo repõe o saco e os números de antes (a resposta traz o pedido
 * inverso). Não aparece em peças do legado (sem saco).
 * Usa core.js e novo.js (S, h, ico, api, toast, plural, confirmReq, nomePeca).
 */
"use strict";

/** O bloco «Mudar de saco» dentro de um «Mais opções». ``P``: o estado do painel (S.painel ou S.solta, guarda
 *  ``P.saco``); ``rerender``: redesenha o painel; ``acao``: a função de ação desse painel (actPainel / actSolta). */
function sacoBloco(pc, P, rerender, acao) {
  if (!pc || pc.lote === null || pc.lote === undefined || !pc.scan_id) return null;      // legado: sem saco
  const st = P.saco;
  if (!st) {
    return h("button", { class: "btn", type: "button", id: "ms-abrir", onclick: () => {
      P.saco = { lote: pc.lote, prev: null, erro: null, seq: 0 }; rerender(); sacoPrever(pc, P, rerender);
    } }, ico("package"), "Mudar de saco");
  }
  const inp = h("input", { type: "number", id: "ms-lote", min: 1, step: 1, inputmode: "numeric", value: st.lote ?? "",
    "aria-label": "Novo saco", oninput: (e) => { const v = parseInt(e.target.value, 10); st.lote = Number.isFinite(v) ? v : null; sacoPrever(pc, P, null); } });
  const passo = (k) => () => { st.lote = Math.max(1, (st.lote || 1) + k); inp.value = st.lote; sacoPrever(pc, P, null); };
  const box = h("div", { class: "ms", id: "ms", role: "group", "aria-label": "Mudar de saco" },
    h("strong", {}, "Mudar de saco"),
    h("p", { class: "small muted" }, "As peças de uma folha estão todas no mesmo saco: mudam juntas."),
    h("div", { class: "imp-lote" },
      h("button", { type: "button", class: "btn imp-mm", id: "ms-menos", "aria-label": "Saco anterior", onclick: passo(-1) }, "−"),
      inp,
      h("button", { type: "button", class: "btn imp-mm", id: "ms-mais", "aria-label": "Saco seguinte", onclick: passo(1) }, "+")),
    h("p", { class: "ms-prev", id: "ms-prev", "aria-live": "polite" }),
    h("div", { class: "actions" },
      h("button", { class: "btn primary", type: "button", id: "ms-sim", disabled: true, onclick: () => sacoMudar(pc, P, acao) }, "Mudar"),
      h("button", { class: "btn", type: "button", id: "ms-nao", onclick: () => { P.saco = null; rerender(); } }, "Cancelar")));
  queueMicrotask(() => sacoDesenhar(pc, P));
  return box;
}
/** A frase da previsão e o botão «Mudar» (só com uma previsão válida, de outro saco). Sem P#### nem números técnicos. */
function sacoDesenhar(pc, P) {
  const st = P.saco, el = $("#ms-prev"), b = $("#ms-sim");
  if (!st || !el || !b) return;
  const pv = st.prev;
  b.disabled = true;
  if (st.erro) { el.textContent = st.erro; el.dataset.estado = "erro"; return; }
  if (!st.lote) { el.textContent = "Escreve o nº do saco."; el.dataset.estado = "vazio"; return; }
  if (!pv || pv.lote_novo !== st.lote) { el.textContent = "A ver…"; el.dataset.estado = "a_ver"; return; }
  if (pv.igual) { el.textContent = `Já está no saco ${pv.lote_atual}.`; el.dataset.estado = "igual"; return; }
  const ns = Object.values(pv.numeros).map((x) => x[1]).sort((a, z) => a - z);
  const meu = (pv.numeros[pc.id] || [])[1];
  const existe = (pv.sacos || []).includes(st.lote);
  el.dataset.estado = "ok";
  if (pv.lote_atual === st.lote) {                     // o mesmo saco: só a numeração muda (números libertados)
    el.textContent = `Fica no saco ${st.lote}` + (ns.length > 1 ? `, com os nº ${ns[0]} a ${ns[ns.length - 1]}` : "") +
      `. Esta peça passa a ser o nº ${meu ?? "?"}.`;
    b.disabled = false;
    b.textContent = "Renumerar";
    return;
  }
  el.textContent = `${pv.n_pecas === 1 ? "Esta folha tem 1 peça" : `Esta folha tem ${pv.n_pecas} peças`}: ` +
    `${pv.n_pecas === 1 ? "muda" : "mudam todas"} do saco ${pv.lote_atual} para o saco ${st.lote}${existe ? " (que já existe)" : " (novo)"}` +
    (ns.length > 1 ? `, com os nº ${ns[0]} a ${ns[ns.length - 1]}` : "") + `. Esta peça passa a ser o nº ${meu ?? "?"}.`;
  b.disabled = false;
  b.textContent = `Mudar para o saco ${st.lote}`;
}
async function sacoPrever(pc, P, rerender) {
  const st = P.saco;
  if (!st) return;
  const seq = ++st.seq;
  st.erro = null;
  if (rerender) rerender(); else sacoDesenhar(pc, P);
  if (!st.lote || st.lote < 1) { st.prev = null; sacoDesenhar(pc, P); return; }
  try {
    const r = await api(`/api/relot/previsao?scan=${encodeURIComponent(pc.scan_id)}&lote=${st.lote}`);
    if (P.saco !== st || st.seq !== seq) return;
    st.prev = r;
  } catch (e) { if (P.saco === st && st.seq === seq) st.erro = e.message; }
  sacoDesenhar(pc, P);
}
function sacoMudar(pc, P, acao) {
  const st = P.saco;
  if (!st || !st.prev || st.prev.igual) return;
  const de = st.prev.lote_atual, para = st.lote, meu = (st.prev.numeros[pc.id] || [])[1];
  P.saco = null;
  S.lots = null;                                     // a lupa lê os sacos de novo
  return acao(confirmReq({ acao: "relot", scans: [pc.scan_id], lote: para }), `A mudar a folha para o saco ${para}…`,
    (r) => ({ tipo: "relot", msg: de === para ? `Saco ${para} renumerado: esta peça é agora o nº ${meu ?? "?"}.`
      : `Folha mudada do saco ${de} para o saco ${para}: esta peça é agora o nº ${meu ?? "?"}.`,
      inversa: r.inversa }));
}
