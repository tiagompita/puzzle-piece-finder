/* GUI nova, F3 (2026-11-29): separador «Peças» (ESPEC §4.7, §8.7 P9/P13; maquete Pecas.dc.html) e o painel da peça
 * solta (C20–C22 do inventário), usado também pela lupa.
 *
 * Peças: um bloco por saco (o mais recente em cima; as peças antigas num bloco por folha), grelha com o nº e a moldura
 * do estado; filtros Todas · Para ir buscar · Em grupos soltos · Já no tabuleiro · À espera, com a legenda nos próprios
 * filtros. As descartadas só aparecem em «Todas», riscadas. Os dados vêm de GET /api/pecas (src/interface/pecas.py). Com ~1500
 * peças: o filtro só esconde por CSS (não redesenha), os mosaicos são reaproveitados de um desenho para o seguinte e as
 * miniaturas só se pedem quando o mosaico entra na área visível (IntersectionObserver, até 4 de cada vez, 2 novas
 * tentativas como em grupos.js).
 * 2026-12-01 (ajustes da GUI): a barra dos filtros fica sempre à vista ao fazer scroll (``position: sticky``, ponto 3) e
 * há o filtro «Reportadas» (peças com report aberto, de qualquer outro filtro; marca ``data-rep`` e uma bandeira no
 * mosaico, ponto 4). No painel da peça, cada report aberto tem «Fechar» / «Eliminar» com «Desfazer» (reportBlock, novo.js).
 *
 * Painel da peça solta (``S.solta``): imagem, folha com a peça marcada, saco · nº, estado em palavras, «Ver o grupo»,
 * as propostas com «Ver lugar», «Corrigir recorte», «Algo está errado» e «Mais opções › Não é uma peça / está
 * repetida» (com confirmação antes e «Desfazer» depois: ação inversa ``undiscard``). Abre-se dentro de «Peças» (a
 * grelha fica escondida, com o filtro e o scroll guardados) ou no painel do Montar (vindo da lupa).
 * Usa core.js, novo.js (S, ico, quem, lugarTxt, openPainel, act/undo) e grupos.js (verGruposSoltos, escolherGrupo).
 */
"use strict";

const PC_FILTROS = [
  ["todas", "Todas"], ["buscar", "Para ir buscar"], ["grupo", "Em grupos soltos"], ["tabuleiro", "Já no tabuleiro"], ["espera", "À espera"],
  ["reportada", "Reportadas"],
];
const PC_FRASE = {
  espera: "Peças ainda sem lugar: soltas sem sugestão, pares e as que já puseste no lugar «por confirmar». Não vale a pena procurá-las agora.",
  buscar: "Peças com uma sugestão no Montar: vai buscá-las ao saco.",
  grupo: "Peças que fazem parte de um grupo solto, ainda fora do tabuleiro.",
  tabuleiro: "Peças já postas no tabuleiro.",
  reportada: "Peças com um problema reportado por ti e ainda aberto. Toca numa para o fechar ou eliminar.",
};
const PC_VAZIO = {
  todas: "Ainda não digitalizaste nenhuma peça.", buscar: "Nada para ir buscar agora.", grupo: "Nenhuma peça em grupos soltos.",
  tabuleiro: "Ainda nenhuma peça no tabuleiro.", espera: "Nenhuma peça à espera.", reportada: "Nenhuma peça com um problema reportado em aberto.",
};
const PC_THUMB = 128;          // px da miniatura pedida (o mosaico mostra ≈ 56 px; 2× para ecrãs densos)
const PC_PARALELO = 4;         // miniaturas a descarregar ao mesmo tempo
const PC_RECUO_MS = [500, 1500];

// estado em S (novo.js): pecas, pecasErro, pecasFiltro, pecasSujo, solta

// ------------------------------------------------------------ dados
let pecasP = null;
async function loadPecas() {
  if (pecasP) { loadPecas.deNovo = true; return pecasP; }
  pecasP = (async () => {
    try {
      do {
        loadPecas.deNovo = false;
        try { S.pecas = await api("/api/pecas"); S.pecasErro = null; S.pecasSujo = false; } catch (e) { S.pecasErro = e.message; }
      } while (loadPecas.deNovo);
      if (S.pecasV === undefined && S.pecas) {       // versão das miniaturas: a desta sessão (outra depois de uma religação)
        S.pecasV = S.pecas.versao;
        pcFila.push(...pcVis);
      }
      if (S.tab === "pecas") { renderPecas(); pcBomba(); }
    } finally { pecasP = null; }
  })();
  return pecasP;
}
/** Uma escrita (SSE) mudou as peças: recarrega já se o separador está à vista, senão na próxima vez que se abrir. */
let pecasTimer = null;
function pecasMudou() {
  S.pecasSujo = true;
  if (S.tab !== "pecas") return;
  clearTimeout(pecasTimer);
  pecasTimer = setTimeout(() => loadPecas().catch(() => {}), 400);
}

// ------------------------------------------------------------ miniaturas (só as da área visível)
const pcVis = new Set(), pcOk = new Set(), pcFalhou = new Set();
let pcFila = [], pcAtivos = 0, pcObs = null;
// F5: a versão da sessão mais o contador da peça (S.pecaV, sobe com «piece_changed»): um recorte gravado muda só esta miniatura
const pcUrl = (pid) => `/api/pieces/${pid}.png?pose=scan&size=${PC_THUMB}&v=${S.pecasV ?? 0}.${S.pecaV[pid] || 0}`;
/** F5: a miniatura de ``pid`` volta a descarregar já, se está à vista (senão quando entrar na área visível). */
function pcRefrescar(pid) {
  const t = pcTiles.get(pid);
  if (!t || !pcVis.has(t.img)) return;
  pcFila.push(t.img);
  pcBomba();
}
async function pcDescarregar(u) {
  for (let i = 0; ; i++) {
    try {
      const im = new Image(); im.src = u; await im.decode();
      if (!im.naturalWidth) throw new Error("imagem vazia");
      return true;
    } catch (e) {
      if (i >= PC_RECUO_MS.length) { pcFalhou.add(u); console.error(`miniatura da peça falhou 3 vezes: ${u} (${e && e.message ? e.message : e})`); return false; }
      await new Promise((r) => setTimeout(r, PC_RECUO_MS[i]));
    }
  }
}
function pcBomba() {
  while (pcAtivos < PC_PARALELO && pcFila.length) {
    const img = pcFila.shift();
    const pid = img.dataset.pid, u = pcUrl(pid);
    if (!pcVis.has(img) || img.getAttribute("src") === u || pcFalhou.has(u)) continue;     // saiu da vista antes de começar
    if (pcOk.has(u)) { img.setAttribute("src", u); continue; }
    pcAtivos++;
    pcDescarregar(u).then((ok) => { if (ok) { pcOk.add(u); img.setAttribute("src", u); } })
      .finally(() => { pcAtivos--; pcBomba(); });
  }
}
function pcObservar() {
  if (typeof IntersectionObserver === "undefined") return;
  if (!pcObs) {
    pcObs = new IntersectionObserver((es) => {
      for (const e of es) {
        if (e.isIntersecting) { if (!pcVis.has(e.target)) { pcVis.add(e.target); pcFila.push(e.target); } }
        else pcVis.delete(e.target);
      }
      pcBomba();
    }, { root: $("#tab-pecas"), rootMargin: "300px 0px" });
  }
  for (const t of pcTiles.values()) if (!t.observado) { pcObs.observe(t.img); t.observado = true; }
}

// ------------------------------------------------------------ o ecrã
const pcTiles = new Map();       // id da peça → {el, img, observado}: reaproveitados entre desenhos (as miniaturas ficam)
function pcTile(p) {
  let t = pcTiles.get(p.id);
  if (!t) {
    const img = h("img", { alt: "", "data-pid": p.id, width: 56, height: 56 });
    const flag = ico("flag"); flag.classList.add("pc-flag");
    const el = h("button", { type: "button", class: "pc-tile", "data-piece": p.id, onclick: () => abrirPeca(p.id) }, img,
      h("span", { class: "pc-n" }), h("span", { class: "pc-extra" }), flag);
    t = { el, img, observado: false };
    pcTiles.set(p.id, t);
  }
  const { el } = t;
  el.dataset.filtro = p.filtro;
  el.dataset.estado = p.estado;
  el.dataset.rep = p.reportada ? "1" : "0";
  el.classList.toggle("por-confirmar", !!p.por_confirmar);
  el.querySelector(".pc-n").textContent = p.n !== null && p.n !== undefined ? `nº ${p.n}` : "sem nº";
  const ex = p.filtro === "descartada" ? "posta de lado" : (p.grupo_n ? `grupo ${p.grupo_n}` : (p.repetida ? "repetida" : ""));
  el.querySelector(".pc-extra").textContent = ex;
  const txt = p.estado_txt + (p.reportada ? "; tem um problema reportado" : "");
  el.setAttribute("aria-label", `${p.n !== null && p.n !== undefined ? `nº ${p.n}` : "peça"}: ${txt}`);
  el.title = txt;
  return el;
}
function pcDot(k) {
  if (k === "todas") return null;
  if (k === "reportada") { const f = ico("flag"); f.classList.add("pc-dot-flag"); return f; }
  return h("span", { class: `pc-dot ${k}`, "aria-hidden": "true" });
}
function renderPecas() {
  const T = $("#tab-pecas");
  if (!T.dataset.built) {
    T.dataset.built = "1";
    T.append(h("div", { class: "largo-cont" }, h("div", { id: "pc-ultimo" }), h("div", { id: "pc-lista" }), h("div", { id: "pc-painel", hidden: true })));
  }
  drawPcUltimo();
  if (S.solta && S.solta.onde === "pecas") {
    const escrita = escritaAberta(T);
    renderSoltaEm($("#pc-painel")); reporEscrita(T, escrita);
    return;
  }
  $("#pc-painel").hidden = true; $("#pc-painel").replaceChildren();
  const L = $("#pc-lista");
  L.hidden = false;
  if (!S.pecas) {
    L.replaceChildren(h("div", { class: "empty", "data-estado": S.pecasErro ? "erro" : "a_carregar" },
      h("strong", {}, S.pecasErro ? "Não consegui ler as peças." : "A carregar…"), S.pecasErro ? h("p", {}, S.pecasErro) : null,
      S.pecasErro ? h("button", { class: "btn", type: "button", onclick: () => loadPecas() }, "Tentar de novo") : null));
    if (!pecasP) loadPecas();
    return;
  }
  if (S.pecasFeito === S.pecas && L.childElementCount) {         // os mesmos dados: só se volta a mostrar (filtro e scroll ficam)
    pcAplicaFiltro();
    pcFim(T);
    return;
  }
  S.pecasFeito = S.pecas;
  const P = S.pecas, c = P.contagens;
  const chips = h("div", { class: "pc-filtros", id: "pc-filtros", role: "group", "aria-label": "Mostrar" });
  for (const [k, t] of PC_FILTROS) {
    chips.append(h("button", { type: "button", class: "pc-chip", "data-f": k, "aria-pressed": String(S.pecasFiltro === k), onclick: () => pcFiltro(k) },
      pcDot(k), `${t} · ${c[k] || 0}`));
  }
  const blocos = h("div", { class: "pc-blocos", id: "pc-blocos" });
  for (const b of P.blocos) {
    const grid = h("div", { class: "pc-grid" });
    for (const p of b.pecas) grid.append(pcTile(p));
    const folhas = (b.folhas || []).filter((f) => f.scan_id);
    const reler = (f, i) => (b.lote !== null && b.lote !== undefined && f.kind === "soltas" ? relerBotao(b, f, i) : null);     // 2026-12-22
    const fl = !folhas.length ? null : (folhas.length === 1
      ? h("span", { class: "pc-folha-u" }, h("button", { type: "button", class: "linkish pc-folha", onclick: () => pcFolha(b, folhas[0], 0) }, ico("scan-line"), "Ver a folha"), reler(folhas[0], 0))
      : h("details", { class: "pc-folhas" }, h("summary", {}, `Folhas (${folhas.length})`),
        h("div", { class: "pc-folhas-l" }, folhas.map((f, i) => h("span", { class: "pc-folha-u" }, h("button", { type: "button", class: "btn", onclick: () => pcFolha(b, f, i) }, `Folha ${i + 1} · ${plural(f.n || 0, "peça", "peças")}`), reler(f, i))))));
    const cnt = {};
    for (const p of b.pecas) {
      cnt[p.filtro] = (cnt[p.filtro] || 0) + 1;
      if (p.reportada && p.filtro !== "descartada") cnt.reportada = (cnt.reportada || 0) + 1;
    }
    blocos.append(h("section", { class: "pc-bloco", id: `pc-${b.id}`, "data-bloco": b.id, "aria-label": b.titulo, "data-cont": JSON.stringify(cnt) },
      h("div", { class: "pc-bloco-head" }, h("h3", {}, b.titulo), h("span", { class: "muted pc-sub" }, b.subtitulo), fl), grid));
  }
  const vazio = h("div", { class: "empty pc-vazio", id: "pc-vazio", hidden: true }, h("strong", {}, ""),
    h("button", { class: "btn primary", type: "button", id: "pc-importar", onclick: () => showTab("importar") }, ico("scan-line"), "Importar scan"));
  L.replaceChildren(chips, h("p", { class: "small muted pc-frase", id: "pc-frase" }), blocos, vazio);
  // mosaicos que já não existem (outra peça, peça apagada): fora do mapa e do observador
  const vivos = new Set(P.blocos.flatMap((b) => b.pecas.map((p) => p.id)));
  for (const [pid, t] of pcTiles) if (!vivos.has(pid)) { if (pcObs) pcObs.unobserve(t.img); pcVis.delete(t.img); pcTiles.delete(pid); }
  pcAplicaFiltro();
  pcObservar();
  pcFim(T);
}
/** Depois de mostrar a lista: o scroll de antes do painel, ou o bloco pedido por «Ver o saco». */
function pcFim(T) {
  if (S.pecasScroll !== undefined) { T.scrollTop = S.pecasScroll; S.pecasScroll = undefined; }
  if (S.pecasIr && S.pecas.blocos.some((b) => b.lote === S.pecasIr)) {
    const el = $(`#pc-saco-${S.pecasIr}`); S.pecasIr = null;
    if (el) el.scrollIntoView({ block: "start" });
  }
  T.dataset.ready = "1";
}
function pcFolha(b, f, i) {
  lightboxFolha(`/api/sheets/${f.scan_id}.jpg?max=1400&v=${S.ver}${S.dv || ""}`, `${b.titulo}: folha ${i + 1}`);
}
/** O filtro só esconde por CSS (``data-f`` na lista) e os blocos que ficariam vazios; não redesenha os mosaicos. */
function pcAplicaFiltro() {
  const f = S.pecasFiltro, L = $("#pc-lista");
  if (!L || !S.pecas) return;
  L.dataset.f = f;
  $$("#pc-filtros .pc-chip").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.f === f)));
  let n = 0;
  for (const sec of $$("#pc-blocos .pc-bloco")) {
    const cnt = JSON.parse(sec.dataset.cont || "{}");
    const k = f === "todas" ? Object.entries(cnt).reduce((a, [q, x]) => a + (q === "reportada" ? 0 : x), 0) : (cnt[f] || 0);
    sec.hidden = !k; n += k;
  }
  const fr = $("#pc-frase");
  fr.textContent = PC_FRASE[f] || ""; fr.hidden = !PC_FRASE[f];
  const v = $("#pc-vazio");
  v.hidden = n > 0;
  v.querySelector("strong").textContent = PC_VAZIO[f] || "";
  $("#pc-importar").hidden = f !== "todas";
}
function pcFiltro(k) {
  S.pecasFiltro = k; ssSet("novo-pecas-filtro", k);
  pcAplicaFiltro();
  $("#tab-pecas").scrollTop = 0;
}
/** «Ver o saco» (fim de uma importação): Peças com o filtro «Todas» e o bloco do saco no topo. */
function verSaco(lote) {
  S.solta = S.solta && S.solta.onde === "pecas" ? null : S.solta;
  S.pecasFiltro = "todas"; ssSet("novo-pecas-filtro", "todas");
  S.pecasIr = lote;
  showTab("pecas");
  if (S.pecasSujo || !S.pecas) loadPecas();
}
/** A faixa da última ação (a mesma do Montar: ``S.undo``) no topo de «Peças». */
function drawPcUltimo() {
  const U = $("#pc-ultimo");
  if (!U) return;
  const u = S.undo;
  U.replaceChildren();
  if (S.pendente && S.tab === "pecas") { U.append(h("div", { class: "ultimo", "data-estado": "a_gravar" }, h("span", {}, S.pendente))); return; }
  if (!u || !u.msg || !u.pecas || semInversa(u)) return;
  const b = h("button", { class: "btn", type: "button", id: "pc-desfazer", onclick: () => doUndo() }, ico("undo-2"), "Desfazer");
  if (S.busy) b.disabled = true;
  U.append(h("div", { class: "ultimo", id: "pc-ultimo-faixa", "data-tipo": u.tipo }, h("span", { class: "ultimo-txt" }, u.msg), b));
}

// ------------------------------------------------------------ tocar numa peça
function pcPeca(pid) { return S.pecas ? S.pecas.blocos.flatMap((b) => b.pecas).find((p) => p.id === pid) : null; }
/** Peça com lugar (no tabuleiro, ou posta «por confirmar») → o painel do lugar (F2); as outras → o painel da peça solta. */
function abrirPeca(pid) {
  const p = pcPeca(pid), T = $("#tab-pecas");
  S.pecasScroll = T.scrollTop;
  if (p && p.celula && (p.estado === "colocada" || p.estado === "posicao_conhecida")) {
    openPainel(p.celula[0], p.celula[1], null, true);
    return;
  }
  abrirSolta(pid, "pecas");
}
/** Abre o painel da peça solta em ``onde`` («pecas»: dentro do separador; «montar»: no painel ao lado do tabuleiro). */
async function abrirSolta(pid, onde) {
  S.solta = { pid, d: null, erro: null, seq: (S.solta ? S.solta.seq : 0) + 1, report: null, onde, confirmar: false };
  if (onde === "montar") {
    if (S.tab !== "montar") showTab("montar");
    if (S.vista !== "pecas") { S.vista = "pecas"; drawVistaSw(); drawGrupos(); }
    S.modo = "solta"; S.painel = null; S.porMao = null;
  }
  soltaRender();
  await refreshSolta();
}
async function refreshSolta() {
  const P = S.solta;
  if (!P) return;
  const seq = ++P.seq;
  try {
    const d = await api(`/api/pieces/${P.pid}`);
    if (S.solta !== P || P.seq !== seq) return;
    P.d = d; P.erro = null;
  } catch (e) { if (S.solta === P) P.erro = e.message; }
  if (S.solta === P) soltaRender();
}
function soltaRender() {
  const P = S.solta;
  if (!P) return;
  if (P.onde === "pecas") { if (S.tab === "pecas") renderPecas(); }
  else if (S.modo === "solta") renderMontar();
}
function fecharSolta() {
  const P = S.solta;
  S.solta = null;
  if (P && P.onde === "pecas") { renderPecas(); return; }
  if (S.modo === "solta") { S.modo = "cartao"; renderMontar(); }
}
/** O painel dentro de «Peças»: a grelha fica escondida (o filtro e o scroll ficam como estavam). */
function renderSoltaEm(box) {
  $("#pc-lista").hidden = true;
  box.hidden = false;
  box.replaceChildren(soltaEl(S.solta));
  $("#tab-pecas").scrollTop = 0;
}
const SOLTA_KICKER = { solta: "Peça solta", emparelhada: "Peça solta", em_seccao: "Peça num grupo", descartada: "Peça posta de lado",
  posicao_conhecida: "Peça por confirmar", colocada: "Peça no lugar" };
function soltaEstado(pc, props) {
  if (pc.estado === "descartada") return ["descartada", "Posta de lado: não é uma peça ou está repetida."];
  if (pc.same_as) return ["repetida", "Segundo scan de outra peça: não conta como peça nova."];
  if (pc.estado === "em_seccao") return ["grupo", "Já faz parte de um grupo solto."];
  if (props.length) return ["sugestao", props.length === 1 ? "Tem uma sugestão de lugar." : `Tem ${props.length} sugestões de lugar.`];
  if (pc.estado === "emparelhada") return ["espera", "À espera: tem uma gémea provável entre as soltas, ainda sem lugar."];
  return ["espera", "À espera: ainda sem lugar."];
}
function soltaEl(P) {
  const box = h("div", { class: "card painel painel-anim", id: "painel-solta", "data-onde": P.onde });
  if (!P.animado && P.d) { P.animado = true; box.classList.add("entra"); }
  const vt = P.onde === "pecas" ? "Voltar às peças" : "Voltar à fila";
  const voltar = h("button", { type: "button", class: "btn", id: "ps-voltar", onclick: fecharSolta, "aria-label": vt }, ico("arrow-left"), vt);
  const d = P.d;
  if (!d) {
    box.dataset.kind = P.erro ? "erro" : "a_carregar";
    box.append(h("div", { class: "ps-head" }, voltar, h("strong", {}, P.erro ? "Não consegui ler esta peça." : "A carregar…")), P.erro ? h("p", { class: "small muted" }, P.erro) : null);
    return box;
  }
  const pc = d, nome = nomePeca(pc);
  const props = (d.propostas || []).filter((e) => e.cell);
  const [ek, et] = soltaEstado(pc, props);
  box.dataset.kind = pc.estado;
  box.append(h("div", { class: "ps-head" }, voltar, h("span", { class: "kicker" }, SOLTA_KICKER[pc.estado] || "Peça")),
    ...(pc.lote !== null && pc.lote !== undefined
      ? [h("div", { class: "bag" }, `Saco ${pc.lote}`), h("div", { class: "num" }, `nº ${pc.n_no_lote ?? "?"}`)]
      : [h("div", { class: "bag" }, "Peça antiga")]),
    h("div", { class: "estado", id: "ps-estado", "data-estado": ek }, et));
  const folha = pc.scan_id ? h("button", { type: "button", class: "folha-btn", id: "ps-folha", "aria-label": "Ampliar a folha que digitalizaste",
    onclick: () => lightboxFolha(`/api/sheets/${pc.scan_id}.jpg?highlight=${pc.id}&max=1400&v=${pv(pc.id)}`,
      `Folha do saco ${pc.lote ?? "—"}: a peça nº ${pc.n_no_lote ?? "?"} está marcada a âmbar`) },
    h("img", { src: `/api/sheets/${pc.scan_id}.jpg?highlight=${pc.id}&max=700&v=${pv(pc.id)}`, alt: "", "data-pv": pc.id }),
    h("span", {}, "Na folha que digitalizaste (toca para ampliar)")) : null;
  // C20: rodada como fica no tabuleiro quando há uma pose prevista; senão como foi digitalizada
  const pose = pc.pose_tabuleiro !== null && pc.pose_tabuleiro !== undefined ? "board" : "scan";
  box.append(h("div", { class: "painel-imgs" },
    h("div", {}, h("button", { type: "button", class: "pimg", id: "ps-peca", "aria-label": "Ampliar a peça",
      onclick: () => lightboxPeca(`/api/pieces/${pc.id}.png?pose=${pose}&size=700&v=${pv(pc.id)}`, nome) },
    h("img", { src: `/api/pieces/${pc.id}.png?pose=${pose}&size=240&v=${pv(pc.id)}`, alt: nome, "data-pv": pc.id })),
    h("div", { class: "small muted ps-pose", "data-pose": pose }, pose === "board" ? "rodada como fica no tabuleiro" : "como foi digitalizada")), folha));
  if (pc.estado === "em_seccao" && pc.seccao_id) {
    box.append(h("div", { class: "btn-col" }, h("button", { class: "btn", type: "button", id: "ps-grupo", onclick: () => {
      const gid = pc.seccao_id; S.solta = null; verGruposSoltos(); escolherGrupo(gid);
    } }, ico("layout-grid"), "Ver o grupo")));
  }
  if (props.length) {
    const ul = h("ul", { class: "ps-props", id: "ps-props" });
    for (const e of props) {
      const inQ = queue().find((it) => it.piece === e.piece && it.cell && it.cell[0] === e.cell[0] && it.cell[1] === e.cell[1]);
      ul.append(h("li", { "data-cell": `${e.cell[0]},${e.cell[1]}` }, h("span", {}, `Pode ir para a ${lugarTxt(e.cell).toLowerCase()}`),
        h("button", { class: "linkish", type: "button", onclick: () => { S.solta = null; if (inQ) { porAcao(() => { S.pick = inQ.piece; S.modo = "cartao"; showTab("montar"); renderMontar(); }); } else openPainel(e.cell[0], e.cell[1]); } },
          ico("map-pin"), inQ ? "Ver o cartão" : "Ver lugar")));
    }
    box.append(ul);
  }
  const col = h("div", { class: "btn-col" });
  if (pc.lote !== null && pc.lote !== undefined && ["solta", "emparelhada", "posicao_conhecida"].includes(pc.estado)) {
    col.append(h("button", { class: "btn primary", type: "button", id: "ps-por-tabuleiro", onclick: () => porLugarInicio(pc) },
      ico("map-pin"), "Pôr no tabuleiro"));                       // 2026-12-09: escolher o lugar tocando no tabuleiro
  }
  col.append(h("button", { class: "btn", type: "button", id: "ps-recorte",
    onclick: () => abrirRecorte(pc.id, { tipo: "solta", onde: P.onde, foco: "#ps-recorte" }) }, ico("scissors"), "Corrigir recorte"));
  box.append(col);
  reportBlock(box, { cell: null, reports_abertos: d.reports_abertos || [] }, pc, { P, render: soltaRender, refresh: refreshSolta, act: actSolta, vista: `novo/${P.onde}/peca` });
  // «Mais opções» (P9): pôr de lado (só soltas e pares: é o que o motor aceita) ou voltar a pôr nas peças
  const pode = ["solta", "emparelhada"].includes(pc.estado), volta = pc.estado === "descartada";
  const saco = volta ? null : sacoBloco(pc, P, soltaRender, actSolta);       // F5 parte 2: «Mudar de saco» (saco.js)
  {                                                                    // F6: «Copiar / Guardar imagem» está sempre
    const det = h("details", { class: "mais", id: "ps-mais" }, h("summary", {}, "Mais opções"));
    if (P.confirmar || P.saco || P.mais || P.redig) det.open = true;
    lembrarMais(det, P);
    if (!P.confirmar) det.append(...pngBotoes(pc.id, pose, "ps").filter(Boolean));
    if (pode && !P.confirmar) det.append(h("button", { class: "btn", type: "button", id: "ps-descartar", onclick: () => { P.confirmar = true; soltaRender(); } },
      ico("x"), "Não é uma peça / está repetida"));
    if (pode && P.confirmar) det.append(h("div", { class: "confirmar", id: "ps-confirmar", role: "alertdialog", "aria-label": "Pôr a peça de lado?" },
      h("p", {}, `Pôr ${nome.toLowerCase()} de lado? Sai das sugestões e das listas; podes desfazer.`),
      h("div", { class: "actions" },
        h("button", { class: "btn primary", type: "button", id: "ps-descartar-sim", onclick: () => doDescartar(pc) }, "Sim, pôr de lado"),
        h("button", { class: "btn", type: "button", id: "ps-descartar-nao", onclick: () => { P.confirmar = false; soltaRender(); } }, "Cancelar"))));
    if (volta) det.append(h("button", { class: "btn", type: "button", id: "ps-repor", onclick: () => doRepor(pc) }, ico("undo-2"), "Afinal é uma peça: voltar a pô-la nas peças"));
    if (saco && !P.confirmar) det.append(saco);
    const redig = volta || P.confirmar ? null : redigBloco(pc, P, soltaRender, actSolta);   // 2026-12-03
    if (redig) det.append(redig);
    box.append(det);
  }
  return box;
}
/** Uma ação do painel da peça solta: «A gravar…», a faixa «Desfazer» com o pedido inverso, e o painel e as peças
 *  recarregam. A faixa vive nos dois sítios (Montar e Peças): ``S.undo.pecas``. */
async function actSolta(req, pend, undo) {
  if (S.busy) return;
  lockButtons(true);
  $$("#tab-pecas button").forEach((b) => { b.disabled = true; });
  S.pendente = pend; soltaRender(); drawPcUltimo();
  try {
    const r = await post(req.url, req.body);
    writeFailed(r);
    S.undo = { painel: true, pecas: true, depois: async () => { await loadPecas(); await refreshSolta(); }, ...undo(r) }; S.fixado = null;
    S.pendente = null;
    if (S.solta) S.solta.confirmar = false;
    soltaRender(); drawPcUltimo();
    if (S.solta && S.solta.onde === "montar") renderMontar();
    toastUndo(S.undo.msg);
    await afterWrite();
    await Promise.all([loadPecas(), refreshSolta()]);
  } catch (e) { S.pendente = null; soltaRender(); drawPcUltimo(); toast(e.message, true); }
  finally { lockButtons(false); $$("#tab-pecas button").forEach((b) => { b.disabled = false; }); drawPcUltimo(); }
}
function doDescartar(pc) {
  const nome = nomePeca(pc);
  return actSolta(confirmReq({ acao: "discard", piece: pc.id, reason: "gui novo: não é peça / repetida" }), `A pôr ${nome.toLowerCase()} de lado…`,
    () => ({ tipo: "descartar", msg: `${nome} posta de lado.`, inversa: confirmReq({ acao: "undiscard", piece: pc.id }) }));
}
function doRepor(pc) {
  const nome = nomePeca(pc);
  return actSolta(confirmReq({ acao: "undiscard", piece: pc.id }), `A voltar a pôr ${nome.toLowerCase()} nas peças…`,
    () => ({ tipo: "repor", msg: `${nome} de volta às peças.`, inversa: confirmReq({ acao: "discard", piece: pc.id, reason: "gui novo: desfazer" }) }));
}
