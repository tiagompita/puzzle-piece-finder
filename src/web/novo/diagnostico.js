/* GUI nova, F5 parte 2 (2026-11-30): ecrã «Diagnóstico» (ESPEC §4.11, maquete Diagnostico.dc.html), na largura toda
 * (#app.largo, como «Peças» e «Importar scan»), aberto pelo menu. É para onde vai tudo o que sai dos outros ecrãs: aqui,
 * e só aqui, aparecem o código interno das peças (P####), a classe e os milímetros.
 *
 * Secções (navegação à esquerda com contadores; a 390 px uma lista em cima):
 * 1. Números das sugestões: a peça (saco e nº, ou P####) ou o lugar (linha e coluna), a mesma entrada da lupa, ou vindo de
 *    «Ver números» no cartão e nos painéis; tabela Medida / Valor / Limite / Passa a partir de GET /api/pieces/{id},
 *    /api/cell/{l}/{c} e /api/holes/{l}/{c} (o que o servidor já devolve).
 *    Mais «Previsões guardadas» (GET /api/previsoes, ronda 2026-12-01): o programa contra a mesa, por tipo de sugestão e
 *    por sinal de «pensar à frente», com o estado do critério («ainda a juntar dados: N erros de 20»).
 * 2. Atividade: GET /api/atividade + SSE ``atividade``, filtro por tipo e nível, o ficheiro do registo e a fila de
 *    importação inteira (com ▲/▼).
 * 3. Problemas reportados: GET /api/reports (abertos / todos / eliminados), captura, nota, fechar / reabrir / eliminar /
 *    restaurar (POST /api/report/{id}/estado; reports.set_state), com «Desfazer».
 * 4. Peças suspeitas: GET /api/suspeitas, «Mostrar no tabuleiro», «Falso alarme» / «Restaurar» (com «Desfazer»), a lista
 *    dos falsos alarmes (ativo / obsoleto).
 * 5. Rejeições e acertos: GET /api/rejeicoes, «Anular» (acao undo_reject; o «Desfazer» volta a gravar a rejeição; F6: também
 *    os pares de peças soltas rejeitados, com o mesmo «Anular»), o
 *    contador das sugestões «alta» (GET /api/holes/alta) com «Reativar».
 * 6. Buracos: GET /api/holes por confiança (holes_core.js, o mesmo agrupamento da interface completa), as 3 candidatas
 *    com os números, «Encaixa» e «Não encaixa».
 * 7. Manutenção: GET /api/status (ativos, registos das peças, caches). Reconstruir os ativos desatualizados é automático no
 *    arranque do servidor (não há outro caminho no servidor).
 * 8. Validar juntas (ronda 2026-12-03): validacao.js (dgJuntas).
 * Usa core.js, holes_core.js, importar.js (impFilaLinhas) e novo.js (S, h, ico, api, post, toast, plural, showTab,
 * parsePeca, parsePosicao, lugarTxt, nomePeca, lightbox, doUndo, afterWrite, openPainel, setMenu).
 */
"use strict";

const DG_SECS = [["numeros", "Números das sugestões"], ["atividade", "Atividade do programa"], ["reports", "Problemas reportados"],
  ["suspeitas", "Peças suspeitas"], ["rejeicoes", "Respostas às sugestões"], ["buracos", "Buracos"], ["manutencao", "Manutenção"],
  ["juntas", "Validar juntas"]];
const DG_MAX_LINHAS = 300;
const DG_REP_TIPO = { mal_lida: "o recorte está mal", mal_colocada: "está no lugar errado", nao_encaixa: "não encaixa", outro: "outra coisa" };
const DG_REP_ESTADO = { aberto: "aberto", fechado: "fechado", eliminado: "eliminado" };
const DG_REP_ACAO = { close: ["Fechar", "reopen", "fechado"], reopen: ["Reabrir", "close", "reaberto"], delete: ["Eliminar", "restore", "eliminado"],
  restore: ["Restaurar", "delete", "restaurado"] };
const DG_GRAU = { impossivel: "impossível", melhor_rotacao: "melhor rotação", recorte: "recorte" };
const DG_ORIGEM_FRASE = { gemeo: "sugerida pela gémea", borda: "sugerida para a borda", buraco: "sugerida pelo encaixe", fronteira: "sugerida pelo encaixe",
  par: "sugerida como par de outra solta", teste: "em «Testar encaixes»", seccao: "sugerida com um grupo", manual: "posta à mão" };
const DG_ORIGEM = { gemeo: "gémea", borda: "borda", buraco: "molde do buraco", fronteira: "fronteira", par: "par de soltas", teste: "testar encaixes",
  seccao: "grupo", manual: "à mão" };

function dg() {
  if (!S.dg) S.dg = { sec: "numeros", alvo: null, conta: {}, act: { linhas: [], seq: 0, tipos: null, niveis: new Set(["info", "aviso", "erro"]), todos: [], ficheiro: null },
    repVer: "abertos", acaoAberta: null, holesOpen: new Set() };
  return S.dg;
}
const dgCell = (c) => (c ? `(${c[0]}, ${c[1]})` : "—");
const dgData = (t) => (t ? String(t).replace("T", " ").slice(0, 16) : "—");
const dgNum = (v, nd = 2, un = "") => (v === null || v === undefined || Number.isNaN(Number(v)) ? "—" : `${fmt(v, nd)}${un ? " " + un : ""}`);
const dgSaco = (x) => (x && x.lote !== null && x.lote !== undefined ? `saco ${x.lote} · nº ${x.n_no_lote ?? "?"}` : "sem saco");

/** Abre o Diagnóstico numa secção; ``alvo`` (Números): ``{pid}`` ou ``{cell: [l, c]}``. */
function abrirDiag(sec, alvo) {
  const D = dg();
  if (typeof setMenu === "function") setMenu(false);
  if (sec) D.sec = sec;
  if (alvo) D.alvo = alvo;
  showTab("diagnostico");
}
function renderDiagnostico() {
  const T = $("#tab-diagnostico");
  const D = dg();
  if (!T.dataset.built) {
    T.dataset.built = "1";
    const nav = h("nav", { class: "dg-nav", id: "dg-nav", "aria-label": "Secções do diagnóstico" });
    for (const [k, t] of DG_SECS) {
      nav.append(h("button", { type: "button", class: "dg-nav-b", "data-sec": k, onclick: () => { D.sec = k; drawDgNav(); drawDg(); } },
        h("span", {}, t), h("b", { class: "dg-n", "data-n": k })));
    }
    T.append(h("div", { class: "largo-cont dg" },
      h("div", { class: "dg-head" }, h("h2", { class: "dg-titulo" }, "Diagnóstico"),
        h("p", { class: "muted", id: "dg-sub" }, "Quase tudo aqui é para quem desenvolve e não é preciso para montar. "
          + "Só «Peças suspeitas», «Problemas reportados» e «Validar juntas» pedem uma resposta tua.")),
      h("div", { class: "dg-corpo" }, nav, h("div", { class: "dg-main", id: "dg-main", "aria-live": "polite" }))));
  }
  drawDgNav();
  drawDg();
  dgContar();
}
function drawDgNav() {
  const D = dg();
  for (const b of $$("#dg-nav .dg-nav-b")) {
    const on = b.dataset.sec === D.sec;
    b.classList.toggle("on", on); b.setAttribute("aria-current", on ? "true" : "false");
    const n = D.conta[b.dataset.sec];
    const el = b.querySelector(".dg-n");
    el.textContent = n === undefined || n === null ? "" : String(n);
  }
}
/** Os contadores da navegação (reports abertos, suspeitas, rejeições em vigor, buracos); cada um falha sozinho. */
async function dgContar() {
  const D = dg();
  const set = (k, v) => { D.conta[k] = v; drawDgNav(); };
  api("/api/reports").then((r) => set("reports", (r.reports || []).length)).catch(() => {});
  api("/api/suspeitas").then((r) => set("suspeitas", (r.items || []).filter((x) => !x.report_aberto).length)).catch(() => {});
  api("/api/rejeicoes").then((r) => set("rejeicoes", r.n + (r.n_pares || 0))).catch(() => {});
  api("/api/validacao_juntas").then((r) => set("juntas", r.amostra ? (r.progresso.n_itens - r.progresso.completos) || "" : "")).catch(() => {});
  api("/api/holes").then((r) => set("buracos", r.a_calcular ? "…" : ((r.resumo || {}).n_buracos ?? (r.buracos || []).length))).catch(() => {});
}
/** A faixa «Desfazer» do Diagnóstico (o mesmo S.undo de um nível das outras ações). */
function dgUltimo() {
  const u = S.undo;
  if (S.pendente) return h("div", { class: "ultimo", id: "dg-ultimo", "data-estado": "a_gravar" }, h("span", {}, S.pendente));
  if (!u || !u.msg || !u.dg || semInversa(u)) return null;
  const b = h("button", { class: "btn", type: "button", id: "dg-desfazer", onclick: () => doUndo() }, ico("undo-2"), "Desfazer");
  if (S.busy) b.disabled = true;
  return h("div", { class: "ultimo", id: "dg-ultimo", "data-tipo": u.tipo }, h("span", { class: "ultimo-txt" }, u.msg), b);
}
function drawDg() {
  const D = dg(), M = $("#dg-main");
  if (!M) return;
  M.dataset.sec = D.sec;
  M.replaceChildren();
  const ult = dgUltimo();
  if (ult) M.append(ult);
  const titulo = (DG_SECS.find((x) => x[0] === D.sec) || [null, ""])[1];
  M.append(h("h3", { class: "dg-sec-t" }, titulo));
  const box = h("div", { class: "dg-sec", id: `dg-${D.sec}` });
  M.append(box);
  const fn = { numeros: dgNumeros, atividade: dgAtividade, reports: dgReports, suspeitas: dgSuspeitas, rejeicoes: dgRejeicoes,
    buracos: dgBuracos, manutencao: dgManutencao, juntas: dgJuntas }[D.sec];
  Promise.resolve(fn(box)).catch((e) => { if (box.isConnected) box.replaceChildren(h("p", { class: "note" }, `Não consegui ler: ${e.message}`)); });
}
/** Uma escrita do Diagnóstico: «A gravar…», depois a faixa «Desfazer» com o pedido inverso; a secção recarrega. */
async function dgAcao(req, pend, undo) {
  if (S.busy) return;
  S.busy = true; S.pendente = pend; drawDg();
  try {
    const r = await post(req.url, req.body);
    if (r && r.error) throw new Error(r.error);
    const u = undo(r);
    // depois do «Desfazer»: redesenha quando o doUndo acabar de limpar a faixa (S.undo / S.pendente)
    S.undo = { painel: true, dg: true, depois: async () => { setTimeout(() => { if (S.tab === "diagnostico") { drawDg(); dgContar(); } }, 0); }, ...u }; S.fixado = null;
    S.pendente = null;
    toast(u.msg);
    await afterWrite();
  } catch (e) { S.pendente = null; toast(e.message, true); }
  finally { S.busy = false; S.pendente = null; if (S.tab === "diagnostico") { drawDg(); dgContar(); } }
}
const dgPost = (url, body) => ({ url, body });

// ------------------------------------------------------------ 1. Números das sugestões
function dgNumeros(box) {
  const D = dg();
  const fPeca = h("form", { class: "dg-q", id: "dg-f-peca", novalidate: true, autocomplete: "off" },
    h("label", { for: "dg-q-peca" }, "Peça"),
    h("input", { id: "dg-q-peca", type: "text", spellcheck: "false", autocapitalize: "characters", placeholder: "saco e nº, ex. 9 89, ou P1422" }),
    h("button", { class: "btn", type: "submit" }, ico("search"), "Ver"));
  const fPos = h("form", { class: "dg-q", id: "dg-f-pos", novalidate: true, autocomplete: "off" },
    h("label", { for: "dg-q-pos" }, "Lugar"),
    h("input", { id: "dg-q-pos", type: "text", spellcheck: "false", placeholder: "linha e coluna, ex. 1 29" }),
    h("button", { class: "btn", type: "submit" }, ico("search"), "Ver"));
  const msg = h("p", { class: "lupa-msg", id: "dg-q-msg", role: "alert", hidden: true });
  const out = h("div", { id: "dg-num-out" });
  fPeca.addEventListener("submit", async (e) => {
    e.preventDefault();
    const r = parsePeca($("#dg-q-peca").value);
    if (r.erro) { msg.hidden = false; msg.textContent = r.erro; return; }
    let pid = r.pid;
    if (!pid) {
      try { const x = await api(`/api/pieces/lookup?saco=${r.lote}&n=${r.n}`); pid = x.piece; if (!pid) throw new Error(x.estado_txt || `O saco ${r.lote} não tem a peça nº ${r.n}.`); }
      catch (err) { msg.hidden = false; msg.textContent = err.message; return; }
    }
    msg.hidden = true; D.alvo = { pid }; dgNumerosFill(out);
  });
  fPos.addEventListener("submit", (e) => {
    e.preventDefault();
    const r = parsePosicao($("#dg-q-pos").value);
    if (r.erro) { msg.hidden = false; msg.textContent = r.erro; return; }
    msg.hidden = true; D.alvo = { cell: [r.l, r.c] }; dgNumerosFill(out);
  });
  const sup = h("details", { class: "dg-razoes", id: "dg-suprimidas" }, h("summary", {}, "Sugestões não mostradas"));
  const prev = h("details", { class: "dg-razoes", id: "dg-previsoes" }, h("summary", {}, "Previsões guardadas: o programa contra a mesa"));
  box.append(h("div", { class: "dg-qs" }, fPeca, fPos), msg, out, sup, prev);
  dgNumerosFill(out);
  prev.addEventListener("toggle", () => { if (prev.open && !prev.dataset.feito) { prev.dataset.feito = "1"; dgPrevisoes(prev); } });
  api("/api/previsoes").then((r) => {
    const est = Object.values(r.estado || {});
    const sec = (r.modos || {}).prospetivo || {};
    const err = Math.max(0, ...((sec.sinais || []).map((c) => c.erros || 0)));
    const min = ((sec.sinais || [])[0] || {}).min_erros || 20;
    prev.querySelector("summary").textContent = "Previsões guardadas: " + (est.includes("pronto") ? "um sinal está pronto para decidir"
      : (est.includes("a_juntar") ? `ainda a juntar dados (${err} erros de ${min})` : `nenhum sinal passa (${err} erros)`));
  }).catch(() => {});
  api("/api/fetch").then((f) => {
    const xs = f.suprimidas || [];
    sup.querySelector("summary").textContent = `Sugestões não mostradas (${xs.length}): candidata única, por política`;
    sup.append(xs.length ? h("ul", { class: "small" }, xs.map((x) => h("li", {}, `${x.piece || "—"} (${dgSaco(x)}) → ${dgCell(x.cell)}: ${x.reason || x.motivo || ""}`)))
      : h("p", { class: "small muted" }, "Nenhuma."));
  }).catch(() => {});
}
// Registo de previsões (2026-12-01): GET /api/previsoes. O programa grava o que previa para cada buraco ANTES de a peça
// ser posta; aqui compara-se com o que ficou na mesa. Nada disto muda as sugestões: um sinal que passe o critério só
// aparece como «Pronto para decidir» (a decisão é do Tiago).
const DG_PREV_ESTADO = { a_juntar: "ainda a juntar dados", pronto: "pronto para decidir", nao_passa: "não passa", so_informacao: "só informação" };
const DG_PREV_REGRA = { alta: "alta", uma_vizinha: "1 vizinha", sem: "sem sugestão", testar_2a: "a testar 2a", testar_2b: "a testar 2b",
  testar_2c: "a testar 2c", testar_1a: "a testar 1a", testar_1b: "a testar 1b", testar_3: "a testar 3" };
const DG_PREV_ORIGEM = { buraco: "cartão pelo encaixe", gemea: "gémea", mao: "posta à mão", teste: "testar encaixes", grupo: "grupo fixado", rejeicao: "«Não encaixa»" };
function dgPrevTab(tab, nomes, id) {
  const t = h("table", { class: "dg-tab", id },
    h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Rotuladas"), h("th", {}, "Certas"), h("th", {}, "Erradas"),
      h("th", {}, "Peça por digitalizar"), h("th", {}, "Rotação errada"))));
  const tb = h("tbody");
  const ks = Object.keys(tab || {});
  if (!ks.length) tb.append(h("tr", {}, h("td", { colspan: 6, class: "muted" }, "Nenhuma ainda.")));
  for (const k of ks) {
    const x = tab[k];
    tb.append(h("tr", {}, h("td", {}, nomes[k] || k), h("td", {}, String(x.n)),
      h("td", {}, `${x.certas}` + (x.precisao !== null ? ` (${Math.round(100 * x.precisao)} %)` : "")), h("td", {}, String(x.erros)),
      h("td", {}, String(x.fora_da_pool)), h("td", {}, x.rot_n ? `${x.rot_erradas} em ${x.rot_n}` : "—")));
  }
  t.append(tb);
  return t;
}
function dgPrevSinais(sinais, id) {
  const t = h("table", { class: "dg-tab", id },
    h("thead", {}, h("tr", {}, h("th", {}, "Sinal"), h("th", {}, "Amostras"), h("th", {}, "Erros"), h("th", {}, "AUC do sinal"),
      h("th", {}, "AUC da margem"), h("th", {}, "Diferença (IC 95 %)"), h("th", {}, "Estado"))));
  const tb = h("tbody");
  for (const c of sinais || []) {
    const ic = c.ic95_dif ? ` [${fmt(c.ic95_dif[0], 3)}; ${fmt(c.ic95_dif[1], 3)}]` : "";
    const est = c.estado === "a_juntar" ? `ainda a juntar dados: ${c.erros} erros de ${c.min_erros}` : (DG_PREV_ESTADO[c.estado] || c.estado);
    tb.append(h("tr", { "data-sinal": c.sinal, "data-estado": c.estado }, h("td", {}, c.rotulo || c.sinal), h("td", {}, String(c.n)),
      h("td", {}, String(c.erros)), h("td", {}, fmt(c.auc, 3)), h("td", {}, fmt(c.auc_margem, 3)),
      h("td", {}, c.dif !== undefined && c.dif !== null ? fmt(c.dif, 3) + ic : "—"), h("td", {}, est)));
  }
  t.append(tb);
  return t;
}
async function dgPrevisoes(box) {
  const wait = h("p", { class: "small muted" }, "A ler as previsões guardadas…");
  box.append(wait);
  let r;
  try { r = await api("/api/previsoes"); } catch (e) { wait.textContent = "Não foi possível ler as previsões: " + e.message; return; }
  wait.remove();
  const c = r.contagens || {};
  const pro = (r.modos || {}).prospetivo || {};
  const ret = (r.modos || {}).retrospetivo || {};
  box.append(
    h("p", { class: "small" }, "O programa guarda o que previa para cada lugar antes de a peça ser posta e compara depois com a mesa. "
      + "Nenhum número daqui muda as sugestões: quando um sinal passa o critério aparece «pronto para decidir» e a decisão é tua."),
    h("p", { class: "note small", id: "dg-prev-vies" }, r.vies || ""),
    h("p", { class: "small muted", id: "dg-prev-ficheiro" }, r.ligado === false ? "O registo está desligado neste servidor."
      : `${(r.ficheiro || {}).linhas || 0} estados guardados; ${c.decisoes || 0} decisões no registo, `
      + `${c.sem_previsao_atual || 0} sem previsão do momento (antes do registo ou enquanto o servidor estava fechado), `
      + `${c.provisorias || 0} ainda provisórias.`),
    h("h4", {}, `Desde que o registo existe (${pro.n || 0} rotuladas, ${pro.erros || 0} erradas)`),
    dgPrevSinais(pro.sinais, "dg-prev-sinais"),
    h("h5", {}, "Por tipo de sugestão no momento"), dgPrevTab(pro.por_regra, DG_PREV_REGRA, "dg-prev-regra"),
    h("h5", {}, "Por maneira como o lugar foi preenchido"), dgPrevTab(pro.por_origem, DG_PREV_ORIGEM, "dg-prev-origem"));
  if (ret.n) {
    box.append(h("details", { class: "dg-razoes", id: "dg-prev-retro" },
      h("summary", {}, `Recalculadas depois, sobre o registo antigo (${ret.n} rotuladas): só informação`),
      h("p", { class: "small muted" }, "Feitas com o código e as formas de hoje, não com o que estava no ecrã: não contam para decidir."),
      dgPrevSinais(ret.sinais, "dg-prev-sinais-retro"), dgPrevTab(ret.por_regra, DG_PREV_REGRA, "dg-prev-regra-retro"),
      dgPrevTab(ret.por_origem, DG_PREV_ORIGEM, "dg-prev-origem-retro")));
  }
}
function dgTabela(rows, id) {
  const t = h("table", { class: "dg-tab", id: id || null },
    h("thead", {}, h("tr", {}, h("th", {}, "Medida"), h("th", {}, "Valor"), h("th", {}, "Limite"), h("th", {}, "Passa"))));
  const tb = h("tbody");
  for (const [m, v, lim, passa] of rows) {
    tb.append(h("tr", { "data-passa": passa === true ? "sim" : (passa === false ? "nao" : "") },
      h("td", {}, m), h("td", {}, v ?? "—"), h("td", {}, lim ?? "—"), h("td", {}, passa === true ? "sim" : (passa === false ? "não" : "—"))));
  }
  t.append(tb);
  return t;
}
/** As medidas de uma proposta (entrada de /api/fetch). */
function dgLinhasProposta(e) {
  const enc = e.encaixe || {};
  const rows = [
    ["Origem", DG_ORIGEM[e.origin] || e.origin],
    ["Decisão", e.decision || "—"],
    ["Diferença de forma (d₁)", dgNum(e.d1_mm, 2, "mm")],
    ["Margem para a 2.ª candidata", dgNum(e.margin, 2)],
    ["Diferença de cor (ΔE)", dgNum(e.dE, 1)],
    ["Rotação", e.theta_deg === null || e.theta_deg === undefined ? "—" : `${fmt(e.theta_deg, 0)}°${e.pose_known ? "" : " (por confirmar)"}`],
  ];
  if (e.rank !== null && e.rank !== undefined) rows.push(["Posição no ranking", String(e.rank)]);
  if (e.score !== null && e.score !== undefined) rows.push(["Custo", dgNum(e.score, 3)]);
  if (enc.estado) rows.push(["Encaixe com as vizinhas", enc.estado + (enc.J !== undefined && enc.J !== null ? ` (J ${fmt(enc.J, 2)})` : ""), null, enc.estado === "ok" ? true : (enc.estado === "incompativel" ? false : null)]);
  if (e.decision_antes_encaixe) rows.push(["Decisão antes do encaixe", e.decision_antes_encaixe]);
  if (e.twin_id) rows.push(["Gémea", `${e.twin_id} em ${dgCell(e.twin_cell)}`]);
  if (e.query) rows.push(["Consulta", String(e.query)]);
  return rows;
}
function dgProposta(e) {
  const tit = `${e.piece || e.section || "—"} → ${dgCell(e.cell)} · ${DG_ORIGEM[e.origin] || e.origin}` + (e.piece ? ` (${dgSaco(e)})` : "");
  return h("div", { class: "dg-card", "data-piece": e.piece || "", "data-origin": e.origin || "" },
    h("strong", {}, tit), dgTabela(dgLinhasProposta(e)),
    (e.reasons || []).length ? h("details", { class: "dg-razoes" }, h("summary", {}, "Razões do programa"), h("ul", { class: "small" }, e.reasons.map((r) => h("li", {}, r)))) : null);
}
function dgBuracoTabela(hd) {
  const rows = [
    ["Confiança", hd.confianca || "—", null, null],
    ["Vizinhas montadas", String(hd.m ?? "—"), "≥ 2 para «alta»", hd.m === undefined ? null : hd.m >= 2],
    ["Margem (2.ª / 1.ª)", fmtMargin(hd.margem), "1,50", hd.margem === null || hd.margem === undefined ? null : hd.margem >= 1.5],
    ["Soltas com custo finito", `${hd.n_finitas ?? "—"} de ${hd.n_pool ?? "—"}`, null, null],
    ["Afetação conjunta", hd.parcial ? "parcial (ainda a calcular)" : (hd.atribuida || "—"), null, null],
  ];
  const cands = h("table", { class: "dg-tab dg-cands" }, h("thead", {}, h("tr", {}, h("th", {}, "#"), h("th", {}, "Peça"), h("th", {}, "Custo"), h("th", {}, "Rotação"))));
  const tb = h("tbody");
  for (const cd of hd.candidatas || []) tb.append(h("tr", { "data-piece": cd.piece }, h("td", {}, String(cd.rank)), h("td", {}, `${cd.piece} (${dgSaco(cd)})`),
    h("td", {}, dgNum(cd.J, 3)), h("td", {}, cd.theta_deg === null || cd.theta_deg === undefined ? "—" : `${fmt(cd.theta_deg, 0)}°`)));
  cands.append(tb);
  return h("div", { class: "dg-card", id: "dg-buraco-num" }, h("strong", {}, `Molde do buraco ${dgCell(hd.cell)}`), dgTabela(rows), h("p", { class: "small muted" }, "Outras candidatas:"), cands,
    (hd.razoes || []).length ? h("details", { class: "dg-razoes" }, h("summary", {}, "Razões do programa"), h("ul", { class: "small" }, hd.razoes.map((r) => h("li", {}, r)))) : null);
}
async function dgNumerosFill(out) {
  const D = dg(), a = D.alvo;
  if (!a) { out.replaceChildren(h("p", { class: "muted" }, "Escolhe uma peça ou um lugar, ou toca em «Ver números» num cartão ou num painel.")); return; }
  out.replaceChildren(h("p", { class: "muted" }, "A carregar…"));
  const parts = [];
  if (a.pid) {
    const p = await api(`/api/pieces/${a.pid}`);
    const pc = p.peca || p;
    parts.push(h("div", { class: "dg-alvo", id: "dg-alvo" }, h("strong", {}, `${pc.id} · ${dgSaco(pc)}` + (pc.celula ? ` → ${dgCell(pc.celula)}` : "")),
      h("div", { class: "small muted" }, `classe ${pc.cls || "—"} · ${pc.n_flat ?? "?"} lados lisos · estado ${pc.estado}` + (pc.seccao_id ? ` · grupo ${pc.seccao_id}` : ""))));
    parts.push(dgTabela([
      ["Cordas dos lados", (pc.chords_mm || []).map((x) => fmt(x, 2)).join(" · ") + " mm"],
      ["Área", dgNum(pc.area_mm2, 1, "mm²")],
      ["Rotação no tabuleiro", pc.theta_deg === null || pc.theta_deg === undefined ? "—" : `${fmt(pc.theta_deg, 1)}°`],
      ["Recorte", pc.contorno_manual ? `corrigido à mão${pc.contorno_nota ? ` (${pc.contorno_nota})` : ""}` : "automático"],
      ["Posição", pc.pose_manual ? `ajustada à mão (${fmt(pc.pose_manual.theta_deg, 1)}°, ${fmt(pc.pose_manual.dx_mm, 2)} / ${fmt(pc.pose_manual.dy_mm, 2)} mm)` : "automática"],
      ["Marcas", Object.keys(pc.flags || {}).join(", ") || "—"],
    ], "dg-peca-num"));
    const props = p.propostas || [];
    parts.push(h("h4", {}, props.length ? `Propostas (${props.length})` : "Sem propostas do programa"));
    for (const e of props) parts.push(dgProposta(e));
  } else {
    const [l, c] = a.cell;
    const [cel, hd] = await Promise.all([api(`/api/cell/${l}/${c}`), api(`/api/holes/${l}/${c}`).catch(() => null)]);
    const pc = cel.peca;
    parts.push(h("div", { class: "dg-alvo", id: "dg-alvo" }, h("strong", {}, `Lugar ${dgCell([l, c])} · ${cel.estado}`),
      h("div", { class: "small muted" }, pc ? `${pc.id} · ${dgSaco(pc)} · classe ${pc.cls || "—"}` : "sem peça")));
    const g = cel.gemea || {};
    parts.push(dgTabela([
      ["Fonte da ocupação", cel.fonte || "—"], ["Borda", cel.borda ? "sim" : "não"], ["Por confirmar (só na foto)", cel.por_confirmar ? "sim" : "não"],
      ["Como chegou", cel.origem || "—"],
      ["Gémea", g.cell ? `${dgCell(g.cell)} · ${g.estado || "—"}` + (g.peca ? ` · ${g.peca.id} (${dgSaco(g.peca)})` : "") : "—"],
      ...(cel.vizinhas || []).map((v) => [`Vizinha ${v.dir}`, `${dgCell(v.cell)} · ${v.estado}` + (v.peca_id ? ` · ${v.peca_id}` : "") + (v.fonte ? ` · fonte ${v.fonte}` : "")]),
    ], "dg-lugar-num"));
    if (hd && hd.buraco) parts.push(dgBuracoTabela(hd));
    else if (hd && hd.a_calcular) parts.push(h("p", { class: "note" }, "O molde dos buracos ainda está a ser calculado."));
    const props = cel.propostas || [];
    parts.push(h("h4", {}, props.length ? `Propostas para este lugar (${props.length})` : "Sem propostas para este lugar"));
    for (const e of props) parts.push(dgProposta(e));
  }
  if (out.isConnected) out.replaceChildren(...parts);
}

// ------------------------------------------------------------ 2. Atividade
async function dgAtividade(box) {
  const A = dg().act;
  const d = await api(`/api/atividade?n=${DG_MAX_LINHAS}`);
  A.linhas = (d.linhas || []).slice(-DG_MAX_LINHAS);
  A.seq = Math.max(A.seq, ...A.linhas.map((r) => r.seq), 0);
  A.todos = [...new Set([...(d.tipos || []), ...A.linhas.map((r) => r.tipo)])];
  A.ficheiro = d.ficheiro || null;
  if (!box.isConnected) return;
  box.replaceChildren(
    h("p", { class: "small muted", id: "dg-act-ficheiro" }, A.ficheiro ? `O registo completo fica no ficheiro ${A.ficheiro} (um por dia).` : "Este servidor não grava o registo em disco."),
    h("div", { class: "dg-filtros", id: "dg-act-filtros" }),
    h("ol", { class: "dg-act", id: "dg-act" }),
    h("div", { class: "actions" }, h("button", { class: "btn", type: "button", id: "dg-act-limpar", onclick: () => { A.linhas = []; dgActLinhas(); } }, "Limpar a vista")),
    h("h4", {}, "Fila de importação"),
    h("ul", { class: "imp-fila", id: "dg-fila" }));
  dgActFiltros(); dgActLinhas();
  drawDgFila();
  if (!S.imp.fila) loadFila().then(drawDgFila).catch(() => {});
}
function dgActVisivel(rec) {
  const A = dg().act;
  return A.niveis.has(rec.nivel) && (!A.tipos || A.tipos.has(rec.tipo));
}
function dgActLinha(rec) {
  return h("li", { class: `dg-act-l ${rec.nivel}`, "data-tipo": rec.tipo, "data-nivel": rec.nivel },
    h("span", { class: "dg-act-t" }, String(rec.t || "").slice(11, 19)), h("span", { class: `dg-act-n ${rec.nivel}` }, rec.nivel),
    h("span", { class: "dg-act-k" }, rec.tipo), h("span", { class: "dg-act-m" }, rec.msg));
}
function dgActLinhas() {
  const ol = $("#dg-act");
  if (!ol) return;
  const A = dg().act;
  ol.replaceChildren(...A.linhas.filter(dgActVisivel).map(dgActLinha));
  ol.scrollTop = ol.scrollHeight;
}
function dgActFiltros() {
  const box = $("#dg-act-filtros"), A = dg().act;
  if (!box) return;
  box.replaceChildren();
  for (const t of A.todos) {
    const on = !A.tipos || A.tipos.has(t);
    box.append(h("button", { type: "button", class: "pc-chip dg-f", "aria-pressed": on ? "true" : "false", "data-tipo": t, onclick: () => {
      A.tipos = A.tipos || new Set(A.todos); if (A.tipos.has(t)) A.tipos.delete(t); else A.tipos.add(t);
      if (A.tipos.size === A.todos.length) A.tipos = null; dgActFiltros(); dgActLinhas(); } }, t));
  }
  for (const n of ["info", "aviso", "erro"]) {
    box.append(h("button", { type: "button", class: `pc-chip dg-f dg-nv ${n}`, "aria-pressed": A.niveis.has(n) ? "true" : "false", "data-nivel": n,
      onclick: () => { if (A.niveis.has(n)) A.niveis.delete(n); else A.niveis.add(n); dgActFiltros(); dgActLinhas(); } }, n));
  }
}
/** SSE ``atividade`` (novo.js): uma linha nova do registo. */
function dgAtividadeLinha(rec) {
  if (!S.dg || !rec || typeof rec.seq !== "number") return;
  const A = S.dg.act;
  if (rec.seq <= A.seq) return;
  A.seq = rec.seq;
  A.linhas.push(rec);
  if (A.linhas.length > DG_MAX_LINHAS) A.linhas.splice(0, A.linhas.length - DG_MAX_LINHAS);
  if (!A.todos.includes(rec.tipo)) { A.todos.push(rec.tipo); dgActFiltros(); }
  const ol = $("#dg-act");
  if (ol && S.tab === "diagnostico" && dgActVisivel(rec)) { ol.append(dgActLinha(rec)); ol.scrollTop = ol.scrollHeight; }
}
/** A fila inteira (os trabalhos acabados todos, não só os 3 últimos de «Importar scan»), com ▲/▼. */
function drawDgFila() {
  const ul = $("#dg-fila");
  if (!ul) return;
  const F = S.imp.fila;
  if (!F) { ul.replaceChildren(h("li", { class: "muted small" }, "A carregar…")); return; }
  const js = F.fila || [];
  ul.replaceChildren(...(js.length ? impFilaLinhas(js, true) : [h("li", { class: "muted small" }, "A fila está vazia.")]));
}

// ------------------------------------------------------------ 3. Problemas reportados
async function dgReports(box) {
  const D = dg();
  const q = D.repVer === "todos" ? "?todos=true" : (D.repVer === "eliminados" ? "?todos=true&eliminados=true" : "");
  const r = await api(`/api/reports${q}`);
  let reps = r.reports || [];
  if (D.repVer === "eliminados") reps = reps.filter((x) => x.estado === "eliminado");
  if (!box.isConnected) return;
  const sw = h("div", { class: "dg-filtros", role: "group", "aria-label": "Que reports mostrar", id: "dg-rep-ver" });
  for (const [k, t] of [["abertos", "Abertos"], ["todos", "Todos"], ["eliminados", "Eliminados"]]) {
    sw.append(h("button", { type: "button", class: "pc-chip", "data-ver": k, "aria-pressed": D.repVer === k ? "true" : "false",
      onclick: () => { D.repVer = k; D.acaoAberta = null; drawDg(); } }, t));
  }
  box.replaceChildren(sw);
  if (!reps.length) { box.append(h("p", { class: "muted", id: "dg-rep-vazio" }, "Nenhum report aqui.")); return; }
  const ul = h("ul", { class: "dg-lista", id: "dg-reps" });
  for (const rp of reps.slice().reverse()) ul.append(dgReport(rp));
  box.append(ul);
}
function dgReport(rp) {
  const D = dg();
  const li = h("li", { class: "dg-card dg-rep", "data-rep": rp.id, "data-estado": rp.estado });
  const cap = rp.captura ? h("button", { type: "button", class: "dg-cap", "aria-label": `Ver a captura do ${rp.id}`,
    onclick: () => lightboxFolha(`/api/reports/${rp.id}/captura`, `${rp.id}: o que estava no ecrã`) },
    h("img", { loading: "lazy", src: `/api/reports/${rp.id}/captura`, alt: "" })) : null;
  li.append(h("div", { class: "dg-rep-top" }, cap, h("div", {},
    h("strong", {}, `${rp.id} · ${DG_REP_TIPO[rp.tipo] || rp.tipo}`), h("span", { class: `dg-estado ${rp.estado}` }, DG_REP_ESTADO[rp.estado] || rp.estado),
    h("div", { class: "small muted" }, `${dgData(rp.t)} · ${rp.piece ? `${rp.piece} (${dgSaco(rp)})` : "sem peça"} · ${rp.cell ? dgCell(rp.cell) : "sem lugar"}` + (rp.vista ? ` · ${rp.vista}` : "")),
    rp.texto ? h("p", { class: "dg-rep-txt" }, `«${rp.texto}»`) : null,
    rp.nota ? h("p", { class: "small muted" }, `nota: ${rp.nota}`) : null,
    (rp.historico || []).length ? h("details", { class: "dg-razoes dg-hist" }, h("summary", {}, `Histórico (${rp.historico.length})`),
      h("ul", { class: "small" }, rp.historico.map((x) => h("li", {}, `${dgData(x.t)} · ${x.estado || x.evento || ""}` + (x.nota ? ` · ${x.nota}` : ""))))) : null)));
  const acoes = rp.estado === "aberto" ? ["close", "delete"] : (rp.estado === "fechado" ? ["reopen", "delete"] : ["restore"]);
  const aberta = D.acaoAberta && D.acaoAberta.id === rp.id ? D.acaoAberta : null;
  if (aberta) {
    const nota = h("textarea", { id: "dg-rep-nota", placeholder: "Nota (opcional): o que foi feito", "aria-label": "Nota" });
    if (aberta.acao === "edit") nota.value = rp.texto || "";
    li.append(h("div", { class: "dg-acao" }, nota, h("div", { class: "actions" },
      h("button", { class: "btn primary", type: "button", id: "dg-rep-ok", onclick: () => {
        D.acaoAberta = null;
        if (aberta.acao === "edit") {
          const antes = rp.texto || "";
          return dgAcao(dgPost(`/api/report/${rp.id}/edit`, { texto: nota.value }), "A gravar a nota…",
            () => ({ tipo: "report", msg: `${rp.id}: texto mudado.`, inversa: dgPost(`/api/report/${rp.id}/edit`, { texto: antes }) }));
        }
        const [, inv, palavra] = DG_REP_ACAO[aberta.acao];
        return dgAcao(dgPost(`/api/report/${rp.id}/estado`, { acao: aberta.acao, nota: nota.value }), "A gravar…",
          () => ({ tipo: "report", msg: `${rp.id} ${palavra}.`, inversa: dgPost(`/api/report/${rp.id}/estado`, { acao: inv, nota: "desfeito na GUI" }) }));
      } }, aberta.acao === "edit" ? "Gravar" : DG_REP_ACAO[aberta.acao][0]),
      h("button", { class: "btn", type: "button", onclick: () => { D.acaoAberta = null; drawDg(); } }, "Cancelar"))));
  } else {
    const row = h("div", { class: "actions" });
    for (const a of acoes) row.append(h("button", { class: "btn", type: "button", "data-acao": a, onclick: () => { D.acaoAberta = { id: rp.id, acao: a }; drawDg(); } }, DG_REP_ACAO[a][0]));
    if (rp.estado !== "eliminado") row.append(h("button", { class: "btn", type: "button", "data-acao": "edit", onclick: () => { D.acaoAberta = { id: rp.id, acao: "edit" }; drawDg(); } }, "Editar o texto"));
    if (rp.cell) row.append(h("button", { class: "btn", type: "button", "data-acao": "ver", onclick: () => dgMostrar(rp.cell) }, ico("map-pin"), "Mostrar no tabuleiro"));
    li.append(row);
  }
  return li;
}
function dgMostrar(cell) {
  showTab("montar");
  if (typeof openPainel === "function") openPainel(cell[0], cell[1]);
}

// ------------------------------------------------------------ 4. Peças suspeitas
// 2026-12-06 (o Tiago: «não está intuitivo no que é que a peça é suspeita»): cada suspeita diz em palavras o que o
// programa acha, mostra a peça como está agora ao lado de como o programa sugere, e pergunta como está na mesa. O mesmo
// bloco aparece no painel do lugar («Mostrar no tabuleiro»), com «Ajustar à mão». Os números ficam em «Detalhes técnicos».
const SUSP_DIR = { N: ["de cima", "de cima"], E: ["da direita", "da direita"], S: ["de baixo", "de baixo"], W: ["da esquerda", "da esquerda"] };
const SUSP_ROT = { 90: "90° para a direita", 180: "meia volta", 270: "90° para a esquerda" };
const suspGraus = (rot) => ((Number(rot) % 360) + 360) % 360;
/** Uma falha de lado (texto de consistency._fail_text) em palavras de quem monta, ou null se não a percebo. */
function suspLado(f) {
  if (/^lados F fora da borda/.test(f)) return "tem um lado liso virado para dentro do puzzle (os lados lisos só vão na borda)";
  const m = /^([NESW]) (.*)$/.exec(f || "");
  if (!m) return null;
  const [lado, peca] = SUSP_DIR[m[1]];
  const r = m[2];
  if (/^T↔T/.test(r)) return `o lado ${lado} e o da peça ${peca} são os dois encaixes salientes: não podem encaixar`;
  if (/^B↔B/.test(r)) return `o lado ${lado} e o da peça ${peca} são os dois encaixes reentrantes: não podem encaixar`;
  if (/^lado F/.test(r)) return `o lado ${lado} é liso, mas tem uma peça ao lado`;
  return `o lado ${lado} não tem bem a forma do lado da peça ${peca}`;
}
/** O que o programa quer dizer com a suspeita ``it`` (de GET /api/suspeitas), em palavras: ``{titulo, texto, lados,
 *  pergunta, graus}``; ``graus`` = a rotação sugerida (90 / 180 / 270, sentido dos ponteiros) ou null. */
function suspVista(it) {
  const graus = it.rot_alt_deg ? suspGraus(it.rot_alt_deg) : null;
  const lados = (it.falhas || []).map(suspLado).filter(Boolean);
  if (it.grau === "recorte") {
    const baia = (it.falhas || []).some((f) => /baía/.test(f));
    const gem = (it.falhas || []).some((f) => /gémea|cantos/.test(f));
    let texto = gem
      ? "A forma desta peça não bate com a da gémea dela (a peça com o mesmo corte, no lado oposto do puzzle). Normalmente quer dizer que o recorte comeu um bocado da peça ou apanhou um bocado do fundo."
      : "";
    if (baia) texto += (texto ? " " : "") + "O programa viu um bocado de encaixe que ficou fora do recorte.";
    if (it.excecao) texto += " Neste sítio o corte do puzzle não é igual ao do lado oposto, por isso pode estar tudo bem.";
    return { titulo: "O recorte pode estar mal lido", texto, lados: [], graus: null,
      pergunta: "Compara a peça com a gémea: a forma da peça está certa?" };
  }
  if (graus !== null) {
    const titulo = it.grau === "impossivel" ? "Não pode estar assim: deve estar rodada" : "Pode estar rodada";
    const texto = it.grau === "impossivel"
      ? `Como está no programa, há um lado que não pode encaixar na peça ao lado. Rodada ${SUSP_ROT[graus]}, já encaixa.`
      : `Comparando com as peças à volta, esta peça encaixa melhor rodada ${SUSP_ROT[graus]}.`;
    return { titulo, texto, lados, graus, pergunta: "Como está a peça na mesa?" };
  }
  return { titulo: "Não encaixa com as vizinhas de nenhuma maneira", lados, graus: null,
    texto: "Nenhuma rotação desta peça encaixa com as peças à volta. Pode estar no lugar errado, pode ser uma vizinha que está rodada, ou o recorte está mal lido.",
    pergunta: "Na mesa, a peça está bem neste lugar?" };
}
const suspNome = (it) => (it.lote !== null && it.lote !== undefined ? `Saco ${it.lote} · nº ${it.n_no_lote ?? "?"}` : "Peça do legado");
const suspImg = (pid, theta, alt, size = 160) => h("img", { class: "peca-img", loading: "lazy", alt, "data-pv": pid,
  src: theta === null || theta === undefined ? `/api/pieces/${pid}.png?pose=board&size=${size}&v=${pv(pid)}`
    : `/api/pieces/${pid}.png?theta=${Number(theta).toFixed(2)}&size=${size}&v=${pv(pid)}` });
/** O bloco de uma suspeita. ``ctx``: ``{act(req, pend, undo), ver(cell)?, ajustar(pid)?, recorte(pid)?, tecnico}``;
 *  ``act`` grava com «Desfazer» (dgAcao no Diagnóstico, actPainel no painel do lugar). Sem P#### nem números fora de
 *  «Detalhes técnicos» (que só o Diagnóstico mostra). */
function suspBloco(it, ctx) {
  const V = suspVista(it), nome = suspNome(it);
  const el = h("div", { class: "susp", "data-piece": it.piece, "data-grau": it.grau },
    h("strong", { class: "susp-t" }, V.titulo), V.texto ? h("p", { class: "susp-x" }, V.texto) : null);
  if (V.lados.length) el.append(h("div", { class: "small" }, "Como está agora:",
    h("ul", { class: "susp-lados" }, V.lados.map((x) => h("li", {}, x)))));
  const th = it.theta_deg;
  if (it.grau === "recorte") {
    const gem = it.gemea ? h("figure", { class: "susp-fig" }, suspImg(it.gemea, it.gemea_theta_deg === null || it.gemea_theta_deg === undefined ? null : it.gemea_theta_deg + 180, "a gémea"),
      h("figcaption", {}, "A gémea (rodada para comparar)")) : null;
    el.append(h("div", { class: "susp-figs" }, h("figure", { class: "susp-fig" }, suspImg(it.piece, th, nome), h("figcaption", {}, "Esta peça")), gem));
  } else if (V.graus !== null) {
    el.append(h("div", { class: "susp-figs" },
      h("figure", { class: "susp-fig", "data-fig": "agora" }, suspImg(it.piece, th, `${nome} como está agora`), h("figcaption", {}, "A) Como está no programa")),
      th === null || th === undefined ? null
        : h("figure", { class: "susp-fig sug", "data-fig": "sugerida" }, suspImg(it.piece, th + V.graus, `${nome} rodada ${SUSP_ROT[V.graus]}`),
          h("figcaption", {}, `B) Como o programa sugere (${SUSP_ROT[V.graus]})`))));
  } else {
    el.append(h("div", { class: "susp-figs" }, h("figure", { class: "susp-fig" }, suspImg(it.piece, th, nome), h("figcaption", {}, "Como está no programa"))));
  }
  el.append(h("p", { class: "susp-q" }, V.pergunta));
  const falso = (txt) => h("button", { class: "btn", type: "button", "data-acao": "falso", onclick: () =>
    ctx.act(dgPost(`/api/suspeitas/${it.piece}/falso-alarme`, { grau: it.grau, nota: "" }), "A gravar…",
      () => ({ tipo: "falso_alarme", msg: `${nome}: está certa, o programa deixa de avisar.`, inversa: dgPost(`/api/suspeitas/${it.piece}/restaurar`, { grau: it.grau }) })) },
  ico("check"), txt);
  const acoes = h("div", { class: "actions susp-acoes" });
  if (V.graus !== null) {
    if (it.rodavel) acoes.append(h("button", { class: "btn primary", type: "button", "data-acao": "rodar", onclick: () =>
      ctx.act(dgPost("/api/confirm", { acao: "rodar", piece: it.piece, graus: V.graus }), `A rodar ${nome.toLowerCase()}…`,
        (r) => ({ tipo: "rodar", msg: `${nome} rodada ${SUSP_ROT[V.graus]}: as sugestões à volta foram refeitas.`, inversa: r.inversa })) },
    ico("rotate-cw"), "Está como B: rodar"));
    acoes.append(falso("Está como A: está certa"));
  } else if (it.grau === "recorte") {
    if (ctx.recorte) acoes.append(h("button", { class: "btn primary", type: "button", "data-acao": "recorte", onclick: () => ctx.recorte(it.piece) },
      ico("scissors"), "Não: corrigir o recorte"));
    acoes.append(falso("Sim: o recorte está bem"));
  } else {
    acoes.append(falso("Sim: está certa"));
  }
  if (ctx.ajustar) acoes.append(h("button", { class: "btn", type: "button", "data-acao": "ajustar", onclick: () => ctx.ajustar(it.piece) },
    ico("frame"), "Nenhuma: ajustar à mão"));
  if (ctx.ver) acoes.append(h("button", { class: "btn", type: "button", "data-acao": "ver", onclick: () => ctx.ver(it.cell) }, ico("map-pin"), "Mostrar no tabuleiro"));
  el.append(acoes);
  if (V.graus !== null && !it.rodavel) el.append(h("p", { class: "small muted" },
    "Esta peça veio de um grupo do legado: para a rodar, tira-a do lugar e volta a pô-la."));
  if (ctx.tecnico) el.append(h("details", { class: "dg-razoes" }, h("summary", {}, "Detalhes técnicos"),
    h("div", { class: "small muted" }, `${it.piece} · ${dgCell(it.cell)} · ${DG_GRAU[it.grau] || it.grau}: ${it.texto || ""}`),
    (it.falhas || []).length ? h("div", { class: "small muted" }, it.falhas.join(" · ")) : null));
  return el;
}
async function dgSuspeitas(box) {
  const r = await api("/api/suspeitas");
  if (!box.isConnected) return;
  const all = r.items || [];
  const items = all.filter((x) => !x.report_aberto);
  const nRep = all.length - items.length;
  box.replaceChildren(h("p", { class: "dg-intro" }, "O programa compara cada peça posta com as peças à volta e com a gémea. Quando algo não bate, "
    + "aparece aqui: diz-lhe como está a peça na mesa. Nada muda sem a tua resposta, e cada resposta tem «Desfazer»."
    + (nRep ? ` ${plural(nRep, "outra peça suspeita tem", "outras peças suspeitas têm")} um problema reportado (ver «Problemas reportados»).` : "")));
  const ul = h("ul", { class: "dg-lista", id: "dg-susp" });
  if (!items.length) ul.append(h("li", { class: "muted", id: "dg-susp-vazio" }, "Sem suspeitas: tudo bate com as peças à volta."));
  for (const it of items) {
    const nome = suspNome(it);
    ul.append(h("li", { class: "dg-card dg-susp", "data-piece": it.piece, "data-grau": it.grau },
      h("div", { class: "susp-cab" }, h("strong", {}, nome), h("span", { class: "small muted" }, lugarTxt(it.cell))),
      suspBloco(it, { act: dgAcao, ver: dgMostrar, recorte: (pid) => abrirRecorte(pid, { tipo: "diagnostico" }), tecnico: true })));
  }
  box.append(ul);
  const fas = r.falsos_alarmes || [];
  const det = h("details", { class: "dg-falsos", id: "dg-falsos", open: fas.length ? true : null },
    h("summary", {}, `Disseste que estavam certas (${fas.length})`),
    h("p", { class: "small muted" }, "O programa não volta a avisar sobre estas, a não ser que a peça ou as vizinhas mudem. «Voltar a avisar» desfaz a tua resposta."));
  for (const f of fas) {
    const est = f.estado || (f.obsoleto ? "obsoleto" : "ativo");
    const estTxt = { ativo: "aviso calado", obsoleto: "a peça mudou: avisa outra vez", sem_suspeita: "já não é suspeita" }[est] || est;
    det.append(h("div", { class: "dg-card dg-falso", "data-piece": f.piece, "data-estado": est },
      h("strong", {}, `${lugarTxt(f.cell)}`), h("span", { class: `dg-estado ${est}` }, estTxt),
      h("div", { class: "small muted" }, `${dgData(f.t)} · ${f.piece} · ${DG_GRAU[f.grau] || f.grau}` + (f.nota ? ` · nota: ${f.nota}` : "")),
      h("div", { class: "actions" }, h("button", { class: "btn", type: "button", "data-acao": "restaurar", onclick: () =>
        dgAcao(dgPost(`/api/suspeitas/${f.piece}/restaurar`, { grau: f.grau }), "A gravar…",
          () => ({ tipo: "restaurar", msg: `${lugarTxt(f.cell)}: o programa volta a avisar.`, inversa: dgPost(`/api/suspeitas/${f.piece}/falso-alarme`, { grau: f.grau, nota: f.nota || "" }) })) }, "Voltar a avisar"))));
  }
  box.append(det);
}

// ------------------------------------------------------------ 5. Rejeições e acertos
async function dgRejeicoes(box) {
  const [r, alta, uma, testar, buracos] = await Promise.all([api("/api/rejeicoes"), api("/api/holes/alta").catch(() => null),
    api("/api/holes/uma_vizinha").catch(() => null), api("/api/holes/testar").catch(() => null), api("/api/holes").catch(() => null)]);
  if (!box.isConnected) return;
  box.replaceChildren();
  // um cartão por regra (2026-11-30): «alta» e «1 vizinha» têm contador e pausa independentes
  // 2026-12-06 (o Tiago: «é imensa informação que não me diz nada»): uma frase por tipo de sugestão; a tabela fica em
  // «Números» (fechada). O que pede uma ação (pausa → «Reativar», rejeição por engano → «Anular») fica à vista.
  box.append(h("p", { class: "dg-intro" }, "O programa conta quantas das suas sugestões acertaram, para saber em quais pode confiar. "
    + "Não precisas de fazer nada aqui, a não ser que um tipo de sugestão esteja em pausa (aparece «Reativar») "
    + "ou que tenhas carregado em «Não encaixa» por engano (procura a peça em baixo e carrega em «Anular»)."));
  const regraCard = (d, id, nome, regra, sufixo) => {
    const c = d && d.contador;
    const ct = h("div", { class: "dg-card", id }, h("strong", {}, `Sugestões ${nome}`));
    if (!c) { ct.append(h("p", { class: "small muted" }, d && d.a_calcular ? "A calcular…" : "Ainda sem respostas.")); return ct; }
    const rot = (c.rotacao && c.rotacao.erradas) || 0;
    ct.append(h("p", { class: "dg-resumo" }, c.total
      ? `Respondeste a ${c.total}: ${plural(c.acertos, "estava certa", "estavam certas")}, ${plural(c.falhas, "errada", "erradas")}`
        + (rot ? ` (e ${plural(rot, "no lugar certo mas rodada", "no lugar certo mas rodadas")})` : "") + "."
      : "Ainda não respondeste a nenhuma."));
    ct.append(h("details", { class: "dg-razoes" }, h("summary", {}, "Números"), dgTabela([
      ["Lugar certo", String(c.acertos)], ["Lugar errado", String(c.falhas)], ["Total", String(c.total)],
      // 2026-12-01 tarde (C): «lugar certo, rotação errada» conta à parte e entra na pausa
      ["Rotação errada (no lugar certo)", String(rot)],
      ["Precisão", altaPct(c) + altaIc(c)],
      ["Falhas nas últimas decisões", c.janela ? `${c.janela.falhas} em ${c.janela.n}` : "—", "< 3 em 20", c.janela ? c.janela.falhas < 3 : null],
    ]), c.pausa_desligada ? h("p", { class: "small muted", id: "dg-sem-pausa" + sufixo },
      "Sem pausa por regra: um lugar com recusas repetidas para sozinho (pausa por lugar).") : null));
    if (d.em_pausa) {
      ct.append(h("p", { class: "note", id: "dg-pausa" + sufixo }, `Em pausa: falharam muitas seguidas, por isso as sugestões ${nome} saíram do Montar. «Reativar» volta a mostrá-las.`),
        h("div", { class: "actions" }, h("button", { class: "btn primary", type: "button", id: "dg-reativar" + sufixo, onclick: () =>
          dgAcao(dgPost("/api/holes/alta/reativar", { nota: "Diagnóstico", regra }), "A reativar…", () => ({ tipo: "reativar", msg: `Sugestões ${nome} reativadas.` })) }, "Reativar")));
    }
    return ct;
  };
  box.append(regraCard(alta, "dg-alta", "quase certas (várias peças à volta)", "alta", ""), regraCard(uma, "dg-uma", "com uma só peça ao lado", "uma_vizinha", "-uma"));
  // nível «a testar» (2026-12-01): um cartão por faixa ligada, cada uma com o seu contador, pausa e «Reativar»
  for (const regra of (testar && testar.ordem) || []) {
    const d = testar.faixas[regra];
    box.append(regraCard(d, "dg-" + regra, `«a testar»${d.rotulo ? ` (${d.rotulo})` : ""}`, regra, "-" + regra));
  }
  // 2026-12-03 (C): os lugares em pausa (só com a pausa por lugar ligada)
  const lp = ((buracos && buracos.buracos) || []).filter((x) => x.lugar_em_pausa);
  if (lp.length) {
    const ulp = h("ul", { class: "dg-lista", id: "dg-lugares-pausa" });
    for (const x of lp) ulp.append(h("li", { class: "dg-card", "data-cell": x.cell.join(",") },
      h("strong", {}, lugarTxt(x.cell)), h("div", { class: "small muted" }, `${x.lugar_em_pausa.recusas} recusas desde a última peça ao lado: volta a ter sugestões quando lhe puseres uma peça ao lado`)));
    box.append(h("h4", {}, `Lugares em pausa (${lp.length})`), ulp);
  }
  const rs = r.rejeicoes || [];
  box.append(h("h4", {}, `Peças que disseste que não encaixam (${rs.length})`),
    h("p", { class: "small muted" }, "O programa deixa de propor cada uma destas peças para esse lugar. Se carregaste em «Não encaixa» por engano, «Anular» deixa-a voltar."));
  const ul = h("ul", { class: "dg-lista", id: "dg-rej" });
  if (!rs.length) ul.append(h("li", { class: "muted", id: "dg-rej-vazio" }, "Nenhuma."));
  for (const x of rs) {
    const meta = x.meta || {};
    const mt = ["rank", "custo", "margem", "confianca", "m", "fit_version"].filter((k) => meta[k] !== undefined).map((k) => `${k} ${typeof meta[k] === "number" ? fmt(meta[k], k === "rank" || k === "m" ? 0 : 2) : meta[k]}`);
    const one = { piece: x.piece, cell: x.cell, origin: x.origin };
    ul.append(h("li", { class: "dg-card dg-rej", "data-piece": x.piece, "data-origin": x.origin || "" },
      h("div", { class: "dg-rep-top" }, h("img", { class: "dg-thumb peca-img", loading: "lazy", src: `/api/pieces/${x.piece}.png?pose=scan&size=96&v=${pv(x.piece)}`, alt: "", "data-pv": x.piece }),
        h("div", {}, h("strong", {}, `${dgSaco(x).replace(/^saco/, "Saco")} não vai em ${lugarTxt(x.cell).toLowerCase()}`),
          h("div", { class: "small muted" }, `${dgData(x.t)} · ${DG_ORIGEM_FRASE[x.origin] || "sugestão do programa"}` + (x.motivo ? ` · porquê: ${x.motivo}` : "")),
          h("details", { class: "dg-razoes" }, h("summary", {}, "Detalhes técnicos"),
            h("div", { class: "small muted" }, `${x.piece} ✕ ${dgCell(x.cell)}` + (mt.length ? ` · ${mt.join(", ")}` : ""))))),
      h("div", { class: "actions" }, h("button", { class: "btn", type: "button", "data-acao": "anular", onclick: () =>
        dgAcao(dgPost("/api/confirm", { acao: "undo_reject", rejeicoes: [one] }), "A anular…",
          (res) => ({ tipo: "anular", msg: `${dgSaco(x)}: pode voltar a ser sugerida para ${lugarTxt(x.cell).toLowerCase()}.`, inversa: res.inversa })) }, ico("undo-2"), "Anular"))));
  }
  box.append(ul);
  dgPares(box, r.pares || []);
}
/** F6 passo 1: os pares de peças soltas rejeitados («não são gémeas uma da outra»), com «Anular» (``undo_reject`` com
 *  ``{pair}``; o «Desfazer» volta a rejeitar o par). Um par cuja peça já não está solta não pode voltar (sem «Anular»). */
function dgPares(box, ps) {
  box.append(h("h4", {}, `Peças soltas que disseste que não são um par (${ps.length})`),
    h("p", { class: "small muted" }, "«Estas duas peças não são um par»: o programa deixa de as propor juntas. «Anular» faz o par poder voltar."));
  const ul = h("ul", { class: "dg-lista", id: "dg-pares" });
  if (!ps.length) ul.append(h("li", { class: "muted", id: "dg-pares-vazio" }, "Nenhum par rejeitado."));
  for (const x of ps) {
    const thumb = (p) => h("img", { class: "dg-thumb peca-img", loading: "lazy", src: `/api/pieces/${p.piece}.png?pose=scan&size=96&v=${pv(p.piece)}`, alt: "", "data-pv": p.piece });
    ul.append(h("li", { class: "dg-card dg-par", "data-pair": x.pair },
      h("div", { class: "dg-par-pecas" }, thumb(x.a), thumb(x.b)),
      h("strong", {}, `${dgSaco(x.a).replace(/^saco/, "Saco")} e ${dgSaco(x.b)} não são um par`),
      h("div", { class: "small muted" }, dgData(x.t) + (x.motivo ? ` · porquê: ${x.motivo}` : "")),
      h("details", { class: "dg-razoes" }, h("summary", {}, "Detalhes técnicos"), h("div", { class: "small muted" }, `${x.a.piece} + ${x.b.piece} · par ${x.pair}`)),
      x.anulavel
        ? h("div", { class: "actions" }, h("button", { class: "btn", type: "button", "data-acao": "anular", onclick: () =>
          dgAcao(dgPost("/api/confirm", { acao: "undo_reject", rejeicoes: [{ pair: x.pair }] }), "A anular…",
            (res) => ({ tipo: "anular_par", msg: `Par ${x.a.piece} + ${x.b.piece}: rejeição anulada.`, inversa: res.inversa })) }, ico("undo-2"), "Anular"))
        : h("p", { class: "small muted dg-par-fixo" }, x.bloqueio || "Já não pode voltar.")));
  }
  box.append(ul);
}

// ------------------------------------------------------------ 6. Buracos
async function dgBuracos(box) {
  const D = dg();
  const [d, alta] = await Promise.all([api("/api/holes"), api("/api/holes/alta").catch(() => null)]);
  if (!box.isConnected) return;
  box.replaceChildren();
  if (d.a_calcular) { box.append(h("p", { class: "note" }, "A calcular os moldes dos buracos (a primeira vez demora alguns minutos).")); return; }
  const rr = d.resumo || {};
  if (rr.erro) { box.append(h("p", { class: "note" }, `Sem ranking de buracos: ${rr.erro}`)); return; }
  const pc = rr.por_confianca || {};
  box.append(h("p", { class: "small muted" }, `${rr.n_buracos ?? 0} buracos × ${rr.n_soltas ?? 0} soltas · alta ${pc.alta || 0} · média ${pc.media || 0} · sem candidata fiável ${pc.sem || 0}`));
  const rows = (d.buracos || []).filter((x) => x.candidatas.length || x.confianca !== "sem");
  const groups = new Map();
  for (const x of rows) { const g = holeGroupOf(x, alta); if (!groups.has(g)) groups.set(g, []); groups.get(g).push(x); }
  if (!rows.length) box.append(h("p", { class: "muted" }, "Nenhum buraco com candidatas."));
  for (const g of ["alta_pausa", "media", "baixa", "sem", "conflito", "alta_buscar"]) {
    const xs = groups.get(g);
    if (!xs || !xs.length) continue;
    const det = h("details", { class: "dg-grupo", "data-group": g, open: g !== "alta_buscar" && g !== "conflito" ? true : null },
      h("summary", {}, h("span", {}, HOLE_GROUP_TXT[g]), h("b", {}, ` ${xs.length}`), h("span", { class: "small muted" }, ` ${HOLE_GROUP_HELP[g]}`)));
    for (const x of xs) det.append(dgBuracoLinha(x, D));
    box.append(det);
  }
}
function dgBuracoLinha(x, D) {
  const key = `${x.cell[0]},${x.cell[1]}`, c0 = x.candidatas[0];
  const row = h("details", { class: "dg-buraco", "data-cell": key },
    h("summary", {}, h("strong", {}, dgCell(x.cell)), h("span", { class: "small muted" }, ` ${x.m} vizinha${x.m === 1 ? "" : "s"} · ${x.zona || ""} · ${HOLE_CONF_SHORT[x.confianca] || x.confianca}`),
      h("span", { class: "small" }, c0 ? ` → ${c0.piece} (${dgSaco(c0)})` + (x.margem !== null && x.margem !== undefined ? ` · margem ${fmtMargin(x.margem)}` : "") : " sem candidatas")));
  const body = h("div", { class: "dg-buraco-c" }, h("p", { class: "muted small" }, "A carregar as 3 melhores…"));
  row.append(body);
  row.addEventListener("toggle", () => {
    if (row.open) { D.holesOpen.add(key); dgBuracoFill(body, x.cell).catch((e) => body.replaceChildren(h("p", { class: "note" }, e.message))); }
    else D.holesOpen.delete(key);
  });
  if (D.holesOpen.has(key)) row.open = true;
  return row;
}
async function dgBuracoFill(body, cell) {
  const hd = await api(`/api/holes/${cell[0]}/${cell[1]}`);
  if (!body.isConnected) return;
  body.replaceChildren();
  if (!hd.buraco) { body.append(h("p", { class: "note" }, "Este lugar já não é um buraco.")); return; }
  body.append(dgBuracoTabela(hd));
  const [l, c] = cell;
  const ul = h("ul", { class: "dg-cand-l" });
  for (const cd of hd.candidatas || []) {
    ul.append(h("li", { class: "dg-card dg-cand", "data-piece": cd.piece, "data-rank": cd.rank },
      h("img", { class: "dg-thumb peca-img", loading: "lazy", src: `/api/pieces/${cd.piece}.png?pose=scan&size=120&v=${pv(cd.piece)}`, alt: "", "data-pv": cd.piece }),
      h("div", {}, h("strong", {}, `#${cd.rank} · ${cd.piece} (${dgSaco(cd)})`),
        h("div", { class: "small muted" }, `custo ${dgNum(cd.J, 3)}` + (cd.theta_deg !== null && cd.theta_deg !== undefined ? ` · rodar ${fmt(cd.theta_deg, 0)}°` : "")
          + (hd.atribuida === cd.piece ? " · atribuída a este buraco" : "") + (cd.melhor_para ? ` · é a melhor para ${dgCell(cd.melhor_para)}` : "")),
        (cd.por_lado || []).length ? h("ul", { class: "small dg-lados" }, cd.por_lado.map((ps) => h("li", {},
          `${ps.direction} ${ps.piece}: forma ${dgNum(ps.rms, 2, "mm")}` + (ps.dE !== null && ps.dE !== undefined ? ` · ΔE ${fmt(ps.dE, 1)}` : " · sem imagem")
          + ` · |ΔL| ${dgNum(ps.dl, 2, "mm")}` + (ps.pen > 0 ? ` (penalização ${fmt(ps.pen, 2)})` : "")))) : null,
        h("div", { class: "actions" },
          h("button", { class: "btn primary", type: "button", "data-hole-act": "confirmar", onclick: () =>
            dgAcao(dgPost(`/api/holes/${l}/${c}/confirmar`, { piece: cd.piece }), "A pôr a peça no lugar…",
              () => ({ tipo: "encaixa", msg: `${cd.piece} posta em ${dgCell(cell)}.`, inversa: dgPost("/api/confirm", { acao: "unplace", piece: cd.piece, desfaz: true }) })) }, ico("check"), "Encaixa"),
          h("button", { class: "btn", type: "button", "data-hole-act": "rejeitar", onclick: () =>
            dgAcao(dgPost(`/api/holes/${l}/${c}/rejeitar`, { piece: cd.piece }), "A gravar…",
              () => ({ tipo: "nao", msg: `${cd.piece}: não encaixa em ${dgCell(cell)}.`,
                inversa: dgPost("/api/confirm", { acao: "undo_reject", rejeicoes: [{ piece: cd.piece, cell: [l, c], origin: "buraco" }] }) })) }, ico("x"), "Não encaixa"),
          encaixeIdx(hd, cd.piece) >= 0 ? encaixeBtn(cell, cd.piece, dgSaco(cd).replace(/^saco/, "Saco")) : null))));
  }
  body.append(ul);
}

// ------------------------------------------------------------ 7. Manutenção
async function dgManutencao(box) {
  const st = await api("/api/status");
  if (!box.isConnected) return;
  const at = st.ativos || {}, pl = st.placements || {}, cp = st.cache_pecas || {};
  box.replaceChildren(
    dgTabela([
      ["Estado do servidor", st.estado || "—"], ["Trabalho", st.job || "nenhum"], ["Versão do registo", String(st.versao ?? "—")],
      ["Ativos desatualizados no arranque", String(at.desatualizados_antes ?? "—")], ["Folhas refeitas no arranque", String(at.refeitos ?? at.folhas ?? "—")],
      ["Ativos ainda desatualizados", String(at.restantes ?? "—"), "0", at.restantes === undefined || at.restantes === null ? null : at.restantes === 0],
      ["Registo das peças no tabuleiro", Object.entries(pl).map(([k, v]) => `${k} ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" · ") || "—"],
      ["Cache de peças prontas", Object.entries(cp).map(([k, v]) => `${k} ${v}`).join(" · ") || "—"],
      ["Fila de importação", st.fila ? `${st.fila.n_em_fila} em fila${st.fila.a_correr ? ", uma a correr" : ""}` : "desligada"],
    ], "dg-manut"),
    h("p", { class: "small muted", id: "dg-reconstruir" }, "Reconstruir os ativos desatualizados (recortes e imagens das peças depois de atualizar o programa) faz-se sozinho no arranque do servidor; não há outro botão para isso."),
    at.aviso ? h("p", { class: "note" }, at.aviso) : null,
    (at.erros || []).length ? h("ul", { class: "small" }, at.erros.map((e) => h("li", {}, String(e)))) : null,
    h("h4", {}, "Ficheiros das importações"),
    h("p", { class: "small muted", id: "dg-ficheiros" }, "Os ficheiros importados ficam na pasta de uploads do servidor dentro do repositório (as páginas dos PDF como JPEG ao lado): "
      + "junta-os ao git para o outro PC conseguir regenerar os recortes. Uma folha já importada (o mesmo ficheiro) é ignorada; no fim de cada "
      + "trabalho a lista das sugestões é recalculada para todas as peças soltas."),
    h("h4", {}, "Gestos e teclas"),
    h("ul", { class: "small", id: "dg-teclas" },
      h("li", {}, "Tabuleiro: roda ou pinça para aproximar; arrastar para mover; toque para abrir o lugar; toque duplo (touch) para aproximar."),
      h("li", {}, "Montar: Enter = Encaixa · N = Não encaixa · S = Saltar · Ctrl+Z = desfazer · / = procurar · Esc = fechar."),
      h("li", {}, "Grupos soltos: Ctrl+arrastar move o grupo escolhido."),
      h("li", {}, "Corrigir recorte e Ajustar posição: as teclas aparecem em «Mais opções» de cada ecrã.")),
    h("h4", {}, "Legenda completa do tabuleiro"),
    h("ul", { class: "small", id: "dg-legenda" }, h("li", { class: "muted" }, "A carregar…")));
  api("/api/legend").then((rows) => {
    const ul = $("#dg-legenda");
    if (ul) ul.replaceChildren(...(rows || []).map((r) => h("li", {}, h("strong", {}, r.rotulo || r.id), `: ${r.detalhe || r.texto || ""}`)));
  }).catch(() => {});
}
