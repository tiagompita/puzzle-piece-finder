/* GUI nova, separador «Testar» (modo «Testar encaixes», 2026-11-28; src/interface/testes.py, GET /api/testes).
 * Carregado ANTES de novo.js: só declara funções; ``S``, ``h``, ``api``, ``post``, ``ico``, ``toast``, ``lugarTxt``,
 * ``showCell``, ``setAchado``, ``lightboxPeca``, ``afterWrite``, ``writeFailed`` e ``doUndo`` vêm de core.js e novo.js.
 *
 * Um conjunto fixo de lugares (céu de 1 vizinha, montanha, …) para o Tiago testar na mesa sugestões de pouca certeza.
 * Por lugar: a arte, as peças montadas ao lado e as candidatas (saco e nº, ou a folha do legado; imagem rodada como fica
 * no tabuleiro) com «Encaixa» (põe a peça no lugar) e «Não encaixa»; «Nenhuma encaixa» para o lugar. Cada resposta vai
 * para o log como teste (origem ``teste``: não conta nas sugestões «alta»). A resposta dada fica à vista e pode mudar-se
 * («Mudar resposta»), mesmo num lugar já testado; o desfazer de um nível é o da faixa (``S.undo.inversa``, Ctrl+Z).
 * Estado em ``S``: ``testes`` (a resposta do servidor), ``testeSet`` (o conjunto escolhido), ``testeLugar`` (o lugar
 * aberto: "l,c"), ``testeMais`` (lugares com «Ver mais»), ``testeMudar`` ("l,c|peça" com as opções abertas). */
"use strict";

const TESTE_RESP = { encaixa: "Encaixa", nao: "Não encaixa" };
const keyCell = (c) => `${c[0]},${c[1]}`;

async function loadTestes() {
  try { S.testes = await api("/api/testes"); S.testesErro = null; } catch (e) { S.testesErro = e.message; }
  if (S.tab === "testar") renderTestar();
}

function testeConjuntos() { return ((S.testes && S.testes.conjuntos) || []).filter((c) => c.ativo); }
function testeAtual() {
  const cs = testeConjuntos();
  if (!cs.length) return null;
  const sid = S.testeSet || lsGet("novo-teste-set");
  return cs.find((c) => c.id === sid) || cs[0];
}
function testeLugarAtual(cj) {
  const abertos = cj.lugares.filter((L) => !L.resolvido);
  const sel = S.testeLugar && cj.lugares.find((L) => keyCell(L.cell) === S.testeLugar);
  return sel || abertos[0] || null;
}

function testeBusy(on) { S.busy = on; $$("#tab-testar button").forEach((b) => { b.disabled = on; }); }

/** Uma resposta (``acao`` teste_*): grava, guarda o pedido inverso para «Desfazer» e recarrega. */
async function testeAct(body, pend, msg) {
  if (S.busy) return;
  testeBusy(true);
  S.testePendente = pend; renderTestar();
  try {
    const r = await post("/api/confirm", body);
    writeFailed(r);
    S.undo = { inversa: r.inversa ? [r.inversa] : null, msg, painel: false, testar: true, depois: loadTestes,
      razao: r.inversa ? undefined : "o servidor não deu o inverso desta resposta." };
    S.testePendente = null; S.testeMudar = null;
    await loadTestes();
    $("#tab-testar").scrollTop = 0;
    afterWrite();
  } catch (e) { S.testePendente = null; renderTestar(); toast(e.message, true); } finally { testeBusy(false); }
}

function testeUndoStrip() {
  if (S.testePendente) return h("div", { class: "ultimo", id: "t-ultimo", "data-estado": "a_gravar" }, h("span", {}, S.testePendente));
  const u = S.undo;
  if (!u || !u.msg || !u.testar || !u.inversa) return null;
  return h("div", { class: "ultimo", id: "t-ultimo" }, h("span", { class: "ultimo-txt" }, u.msg),
    h("button", { class: "btn", type: "button", id: "t-desfazer", onclick: () => doUndo() }, ico("undo-2"), "Desfazer"));
}

function irBuscar(cj) {
  const gs = cj.ir_buscar || [];
  // aberto por omissão no computador; no telemóvel fechado (o lugar a testar fica à vista), até o Tiago o abrir
  const pref = lsGet("novo-teste-buscar");
  const aberto = pref === null ? window.innerWidth > 900 : pref === "1";
  const box = h("details", { class: "t-buscar", id: "t-buscar", open: aberto ? true : null });
  box.addEventListener("toggle", () => lsSet("novo-teste-buscar", box.open ? "1" : "0"));
  const nPec = gs.reduce((n, g) => n + g.pecas.length, 0);
  box.append(h("summary", {}, gs.length ? `Ir buscar (${nPec} ${nPec === 1 ? "peça" : "peças"}, por saco)` : "Ir buscar: nada por buscar"));
  const sacos = gs.filter((g) => g.saco !== null && g.saco !== undefined);
  const folhas = gs.filter((g) => g.saco === null || g.saco === undefined);
  const linha = (g) => h("li", { "data-grupo": g.grupo }, h("b", {}, `${g.texto}: `), g.pecas.map((p) => `nº ${p.n ?? "?"}`).join(", "));
  if (sacos.length) box.append(h("ul", { class: "t-sacos" }, sacos.map(linha)));
  if (folhas.length) box.append(h("p", { class: "small muted" }, "Folhas do legado (sem saco):"), h("ul", { class: "t-folhas" }, folhas.map(linha)));
  return box;
}

function candidataRow(cj, L, cd) {
  const k = keyCell(L.cell);
  const row = h("li", { class: "t-cand" + (cd.indisponivel ? " indisp" : ""), "data-piece": cd.piece, "data-resposta": cd.resposta || "" });
  const img = h("img", { class: "t-img", src: cd.img, alt: "", loading: "lazy", onclick: () => lightboxPeca(cd.img, cd.texto) });
  const who = h("div", { class: "t-who" }, h("div", { class: "t-ord" }, `${cd.rank}.ª`), h("div", { class: "t-onde" }, cd.texto));
  row.append(img, who);
  const acts = h("div", { class: "t-acts" });
  if (cd.indisponivel) {
    who.append(h("div", { class: "small muted t-motivo" }, cd.indisponivel));
  } else if (cd.resposta) {
    who.append(h("div", { class: "t-resp " + cd.resposta }, cd.resposta === "encaixa" ? ico("check") : ico("x"), TESTE_RESP[cd.resposta]));
    const mk = `${k}|${cd.piece}`;
    if (S.testeMudar === mk) {
      const outras = ["encaixa", "nao", null].filter((x) => x !== cd.resposta);
      for (const p of outras) {
        acts.append(h("button", { class: "btn", type: "button", "data-para": p || "nenhuma",
          onclick: () => testeAct({ acao: "teste_mudar", conjunto: cj.id, cell: L.cell, piece: cd.piece, para: p },
            "A mudar a resposta…", `${cd.texto}: ${p ? TESTE_RESP[p].toLowerCase() : "sem resposta"}.`) },
        p ? TESTE_RESP[p] : "Sem resposta"));
      }
      acts.append(h("button", { class: "linkish", type: "button", onclick: () => { S.testeMudar = null; renderTestar(); } }, "Cancelar"));
    } else {
      acts.append(h("button", { class: "linkish t-mudar", type: "button", onclick: () => { S.testeMudar = mk; renderTestar(); } }, "Mudar resposta"));
    }
  } else if (!L.resolvido || L.resolvido === "nenhuma") {
    acts.append(h("button", { class: "btn primary t-sim", type: "button",
      onclick: () => testeAct({ acao: "teste_encaixa", conjunto: cj.id, cell: L.cell, piece: cd.piece }, `A pôr ${cd.texto.toLowerCase()} no lugar…`, `${cd.texto}: encaixa, ficou no lugar.`) },
    ico("check"), "Encaixa"));
    acts.append(h("button", { class: "btn t-nao", type: "button",
      onclick: () => testeAct({ acao: "teste_nao", conjunto: cj.id, cell: L.cell, piece: cd.piece }, "A gravar…", `${cd.texto}: não encaixa.`) },
    ico("x"), "Não encaixa"));
  }
  if (acts.childNodes.length) row.append(acts);
  return row;
}

function lugarCartao(cj, L) {
  const k = keyCell(L.cell);
  const card = h("div", { class: "card t-lugar", id: "t-lugar", "data-cell": k, "data-resolvido": L.resolvido || "" });
  const loc = h("button", { type: "button", class: "icon-btn loc", id: "t-localizar", title: "Mostrar o lugar no tabuleiro",
    "aria-label": "Mostrar o lugar no tabuleiro", onclick: () => { setAchado(L.cell); showCell(L.cell[0], L.cell[1], true); } }, ico("locate-fixed"));
  card.append(h("div", { class: "card-head" }, h("span", { class: "kicker" }, L.resolvido ? "Já testado" : "Lugar a testar"),
    h("span", { class: "where-row" }, h("span", { class: "where" }, lugarTxt(L.cell)), loc)));
  const top = h("div", { class: "t-top" },
    h("figure", { class: "t-arte" }, h("img", { src: L.arte, alt: "" }), h("figcaption", {}, "Arte deste sítio")));
  for (const v of L.vizinhas || []) {
    top.append(h("figure", { class: "t-viz" }, h("img", { src: v.img, alt: "" }), h("figcaption", {}, `Já montada ${DIR_TXT[v.dir] || ""}`)));
  }
  card.append(top);
  const mais = S.testeMais && S.testeMais.has(k);
  const n = mais ? cj.max : cj.mostrar;
  const vis = L.candidatas.slice(0, n);
  card.append(h("ul", { class: "t-cands" }, vis.map((cd) => candidataRow(cj, L, cd))));
  const links = h("div", { class: "links" });
  if (cj.max > cj.mostrar && !mais) links.append(h("button", { class: "linkish", type: "button", id: "t-ver-mais",
    onclick: () => { S.testeMais = S.testeMais || new Set(); S.testeMais.add(k); renderTestar(); } }, `Ver mais (até ${cj.max})`));
  const porResp = vis.filter((cd) => !cd.indisponivel && !cd.resposta);
  if (!L.resolvido && porResp.length) links.append(h("button", { class: "btn", type: "button", id: "t-nenhuma",
    onclick: () => testeAct({ acao: "teste_nenhuma", conjunto: cj.id, cell: L.cell, pieces: porResp.map((cd) => cd.piece) }, "A gravar…",
      `${lugarTxt(L.cell)}: nenhuma encaixa.`) }, ico("x"), "Nenhuma encaixa"));
  if (links.childNodes.length) card.append(links);
  if (L.resolvido) card.append(h("p", { class: "small muted" }, RESOLVIDO_TXT[L.resolvido] || ""));
  return card;
}
const DIR_TXT = { N: "em cima", S: "em baixo", W: "à esquerda", E: "à direita" };
const RESOLVIDO_TXT = { encaixa: "Encaixou uma das peças.", nenhuma: "Nenhuma das peças encaixou.",
  ocupado: "Este lugar já tem uma peça.", sem_candidatas: "Nenhuma das peças está disponível." };

function renderTestar() {
  const T = $("#tab-testar");
  if (!T) return;
  T.replaceChildren();
  if (!S.testes) {
    T.append(h("div", { class: "empty", "data-estado": S.testesErro ? "erro" : "a_carregar" }, h("strong", {}, S.testesErro ? "Não consegui ler os testes." : "A carregar…"),
      S.testesErro ? h("button", { class: "btn", type: "button", onclick: () => loadTestes() }, "Tentar de novo") : null));
    if (!S.testesErro) loadTestes();
    return;
  }
  const cj = testeAtual();
  if (!cj) { T.append(h("div", { class: "empty", "data-estado": "vazio" }, h("strong", {}, "Não há nada para testar agora."))); return; }
  const ult = testeUndoStrip();
  if (ult) T.append(ult);
  const cs = testeConjuntos();
  const head = h("div", { class: "t-head" });
  if (cs.length > 1) {
    const sw = h("div", { class: "t-sets", role: "group", "aria-label": "O que testar" });
    for (const c of cs) sw.append(h("button", { type: "button", class: "btn" + (c.id === cj.id ? " on" : ""), "aria-pressed": c.id === cj.id ? "true" : "false",
      "data-set": c.id, onclick: () => { S.testeSet = c.id; lsSet("novo-teste-set", c.id); S.testeLugar = null; renderTestar(); } }, c.nome));
    head.append(sw);
  }
  head.append(h("div", { class: "t-count", id: "t-count" }, `${cj.testados} de ${cj.total} testados`));
  T.append(head);
  T.append(irBuscar(cj));
  const L = testeLugarAtual(cj);
  if (L) {
    T.append(lugarCartao(cj, L));
    setAchado(L.cell);
  } else {
    T.append(h("div", { class: "empty", "data-estado": "feito" }, h("strong", {}, "Não há mais lugares por testar neste conjunto."),
      h("p", {}, "Podes mudar uma resposta na lista «Já testados».")));
  }
  const abertos = cj.lugares.filter((x) => !x.resolvido && x !== L);
  if (abertos.length) {
    T.append(h("h2", {}, "Outros lugares por testar"));
    T.append(h("ul", { class: "next", id: "t-outros" }, abertos.map((x) => h("li", {}, h("button", { type: "button", class: "next-row", "data-cell": keyCell(x.cell),
      onclick: () => { S.testeLugar = keyCell(x.cell); S.testeMudar = null; renderTestar(); showCell(x.cell[0], x.cell[1], true); } },
    h("span", {}, lugarTxt(x.cell)), h("span", { class: "w" }, `${x.candidatas.filter((c) => !c.indisponivel).length} peças`))))));
  }
  const feitos = cj.lugares.filter((x) => x.resolvido && x !== L);
  if (feitos.length) {
    const d = h("details", { class: "t-feitos", id: "t-feitos" }, h("summary", {}, `Já testados (${feitos.length})`));
    d.append(h("ul", { class: "next" }, feitos.map((x) => h("li", {}, h("button", { type: "button", class: "next-row", "data-cell": keyCell(x.cell),
      onclick: () => { S.testeLugar = keyCell(x.cell); S.testeMudar = null; renderTestar(); showCell(x.cell[0], x.cell[1], true); } },
    h("span", {}, lugarTxt(x.cell)), h("span", { class: "w" }, RESOLVIDO_TXT[x.resolvido] || ""))))));
    T.append(d);
  }
}
