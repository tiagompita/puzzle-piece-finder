/* GUI nova (redesenho, ESPEC §4.1–§4.3; fase F1b): casca nova + ecrã «Montar»; em / desde a F6 passo 1 (2026-11-30).
 * Uma pergunta: «que peça vou buscar agora e onde a ponho?». A fila, a confiança («quase certo» / «a confirmar por ti»)
 * e os traços do «Porquê» vêm do servidor (GET /api/montar, src/interface/montar.py); aqui só a ordem da sessão («Saltar»), o
 * desfazer da última ação e o desenho. Os textos não mostram (l, c), P####, mm, margem nem ΔE (ESPEC §2, §6); os
 * números ficam no Diagnóstico (diagnostico.js, no menu; F5 parte 2).
 * Usa core.js e board.js; define a interface de board.js (S.board, S.showGrid, S.showGhost, S.pose, S.onBoardTap).
 */
"use strict";

const S = {
  // interface de board.js (cabeçalho de board.js)
  board: null, showGrid: true, showGhost: lsGet("novo-fantasmas") === "1", pose: null, contorno: lsGet("novo-contorno") !== "0",
  rows: 47, cols: 64, hr: 1, ppc: 60, ver: 0, vb: { x: 0, y: 0, w: 64, h: 47 }, detailKey: null,
  // casca nova
  ghosts: [], montar: null, erro: null, tab: "montar", modo: "cartao", pick: null, ultimo: null, busy: false,   // undo: o topo da pilha S.hist (ponto 5, ver «desfazer de vários passos»)
  pendente: null,
  // F2: painel do lugar tocado (peça / lugar vazio / marcado por ti) e «Pôr uma peça à mão»
  painel: null, porMao: null,
  // F4 B4 (grupos.js): os grupos soltos, o comutador «Peça a peça | Grupos soltos» e o grupo escolhido
  grupos: null, gruposErro: null, vista: "pecas", grupoSel: null,
  // F2e: toque duplo no tabuleiro (board.js), só com ponteiro touch
  toqueDuplo: true,
  // F1d: as peças «por confirmar» (posição conhecida) desenham-se no lugar por omissão; o menu esconde-as
  showBorda: lsGet("novo-borda") === "1", showGuardadas: lsGet("novo-por-confirmar") !== "0", lots: null,
  // F3 (pecas.js, importar.js): o separador «Peças», o painel da peça solta e «Importar scan»
  pecas: null, pecasErro: null, pecasFiltro: ssGet("novo-pecas-filtro", "todas"), pecasSujo: true, solta: null,
  imp: { files: [], lote: null, editado: false, dpi: "", fila: null, enviados: [], erro: null, a_enviar: false, tipo: "soltas", pagina: "", auto: true },
  // F5 (recorte.js, posicao.js): o editor do recorte (S.ced, ../editor_core.js) e a versão de cada peça nas imagens
  // (S.pecaV[pid] sobe a cada «piece_changed»: só as imagens dessa peça e dos grupos dela voltam a descarregar)
  ced: null, pecaV: {},
  // F5 parte 2 (diagnostico.js): o ecrã «Diagnóstico» (secção, alvo dos «Números», atividade)
  dg: null,
  // 2026-12-01 (ponto A): o estado «se Encaixa» / «se Não encaixa» do cartão aberto, calculado em fundo pelo servidor
  // (POST /api/especular): {chave: {versao, montar}}; só os desta versão do registo
  espec: {},
  // frente B (2026-12-02): os cliques do cartão numa fila (ver «cliques nunca perdidos»); S.montar é o que se mostra,
  // S.montarReal a última resposta de GET /api/montar; S.aEspera = há cliques que a lista mostrada ainda não conhece
  fila: [], montarReal: null, montarRealT: -1, aEspera: false, naoAcao: null, seguir: false, _busy: false,
  // 2026-12-22: o cartão mostrado logo no clique (``avancar``), que fica até ao clique seguinte; ``mudou`` = o que saiu da lista
  avanco: null, mudou: null, adiantadas: new Map(),
};
// frente B: «ocupado» = uma ação fora da fila com os botões presos (``lockButtons``, ``S._busy``) OU cliques da fila que a
// lista do Montar ainda não mostra (por gravar, ou gravados à espera da recarga). Quem só lê (recargas, painéis) vê os
// dois; os botões do cartão e o desfazer olham para ``S._busy`` e para ``filaPorGravar`` (a fila aceita o clique seguinte
// enquanto grava o anterior; o desfazer da última gravada não espera pela recarga).
delete S.busy;
Object.defineProperty(S, "busy", {
  configurable: true, enumerable: true,
  get() { return S._busy || S.fila.some((a) => a.estado !== "falhou"); },
  set(v) { S._busy = !!v; },
});

// ------------------------------------------------------------ F5: miniaturas vivas
/** A versão das imagens de uma peça: a do tabuleiro mais o contador da peça (sobe com «piece_changed»). */
const pv = (pid) => `${S.ver}${S.dv || ""}.${S.pecaV[pid] || 0}`;
/** Uma peça mudou (recorte gravado, reposto ou desfeito; pose): as imagens dela e dos grupos dela descarregam de novo,
 *  sem recarregar a página nem as outras imagens. */
function pecaMudou(pid) {
  if (!pid) return;
  S.pecaV[pid] = (S.pecaV[pid] || 0) + 1;
  for (const im of document.querySelectorAll(`img[data-pv="${pid}"]`)) {
    const u = im.getAttribute("src");
    if (u) im.setAttribute("src", u.replace(/([?&]v=)[^&]*/, `$1${pv(pid)}`));
  }
  if (typeof pcRefrescar === "function") pcRefrescar(pid);
  if (typeof gruposPecaMudou === "function") gruposPecaMudou(pid);
}

// ------------------------------------------------------------ ícones (Lucide, ISC; SVG locais em icons/, ver icons/LICENSE-lucide.txt)
// Desenhados por máscara CSS (cor = currentColor); decorativos (aria-hidden): o texto ou o aria-label do botão diz o nome.
const ico = (n) => h("span", { class: `ico i-${n}`, "aria-hidden": "true" });

// ------------------------------------------------------------ sessão: saco atual e «Saltar» (§8.2: só nesta sessão)
function ssGet(k, d) { try { const v = sessionStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } }
function ssSet(k, v) { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* sem armazenamento: só em memória */ } }
const sess = { saltos: ssGet("novo-saltos", {}), saco: ssGet("novo-saco", null), scan: ssGet("novo-scan", null) };
function saveSess() { ssSet("novo-saltos", sess.saltos); ssSet("novo-saco", sess.saco); ssSet("novo-scan", sess.scan); }

// ------------------------------------------------------------ palavras
const CONF_TXT = { quase_certo: "quase certo", a_confirmar: "a confirmar por ti" };
const CONF_LONG = { quase_certo: "O programa tem quase a certeza", a_confirmar: "A confirmar por ti" };
const lugarTxt = (cell) => (cell ? `Linha ${cell[0]} · coluna ${cell[1]}` : "sem lugar");
const quem = (it) => (it.tipo === "juntar" && !it.solta ? "Dois grupos da mesa" : it.tipo === "grupo" ? `Grupo de ${it.n_pecas} ${it.n_pecas === 1 ? "peça" : "peças"}`
  : (it.lote !== null && it.lote !== undefined ? `Saco ${it.lote} · nº ${it.n_no_lote ?? "?"}` : "Peça sem saco"));

// ------------------------------------------------------------ fila com os saltos da sessão
/** Interruptor do Montar (pedido do Tiago, 2026-12-15 noite): ligado, a fila só tem as sugestões que encaixam no que já
 * está montado; os cartões sem peça ao lado («lugar provável», tracejados) saem da fila e do tabuleiro. Guardado por aparelho. */
const SO_ENCAIXE_KEY = "novo-so-encaixe";
const soEncaixe = () => lsGet(SO_ENCAIXE_KEY) === "1";
const semVizinhaN = () => ((S.montar && S.montar.itens) || []).filter((it) => it.tipo === "guardar").length;
function soEncaixeEl() {
  const n = semVizinhaN(), on = soEncaixe();
  if (!n && !on) return null;
  const cb = h("input", { type: "checkbox", id: "m-so-encaixe", role: "switch",
    onchange: (ev) => { lsSet(SO_ENCAIXE_KEY, ev.currentTarget.checked ? "1" : "0"); S.pick = null; renderMontar(); drawTarget(false); } });
  cb.checked = on;
  return h("label", { class: "so-encaixe small", id: "m-so-encaixe-lab" }, cb,
    h("span", {}, "Só onde já há peças ao lado"),
    n ? h("span", { class: "muted", id: "m-so-encaixe-n" }, on ? ` (${plural(n, "sugestão escondida", "sugestões escondidas")})` : ` (${plural(n, "sem peças ao lado", "sem peças ao lado")})`) : null);
}
function queue(m = S.montar) {
  if (!m || S.aEspera) return [];
  const so = soEncaixe();
  const order = (m.ordem_sacos || []).map(String);
  const bagIx = (it) => { const i = order.indexOf(String(it.lote)); return i < 0 ? order.length : i; };
  // cartões sem vizinha montada («Colocar aqui», F1c/F1d) só depois de esgotadas as «coloca agora»; saltada 2 vezes vai para o fim de tudo
  // 2026-12-15 noite: um «guardar» cujas sugestões vizinhas não encaixam nele (e nenhuma encaixa) desce para depois dos outros
  // 2026-12-17: um «guardar» que forma um grupo com as sugestões ao lado sobe para antes dos outros «guardar»
  const g = (it) => (it.tipo === "guardar" ? (vizNaoEncaixa(it) ? 2 : (vizGrupo(it) ? 0.5 : 1)) : 0);
  // F4b: os cartões de grupo vêm à frente (os grupos estão na mesa, não num saco)
  const gr = (it) => (it.tipo === "grupo" ? 0 : 1);
  return m.itens.filter((it) => !(so && it.tipo === "guardar")).map((it, i) => ({ it, i, n: sess.saltos[it.piece] || 0 }))
    .sort((a, b) => ((a.n >= 2) - (b.n >= 2)) || (g(a.it) - g(b.it)) || (gr(a.it) - gr(b.it)) || (bagIx(a.it) - bagIx(b.it)) || ((a.n >= 1) - (b.n >= 1)) || (a.i - b.i))
    .map((x) => x.it);
}
const isGuardar = (it) => !!it && it.tipo === "guardar";
/** 2026-12-15 noite: as sugestões dos lugares ao lado não encaixam nesta peça e nenhuma encaixa (``vizinhas_sugeridas``). */
const vizNaoEncaixa = (it) => { const v = it && it.vizinhas_sugeridas; return !!v && v.nao.length > 0 && v.encaixam.length === 0; };
/** 2026-12-17: a peça forma um grupo (4 ou mais) com as sugestões dos lugares ao lado (``vizinhas_sugeridas.grupo``). */
const vizGrupo = (it) => !!(it && it.vizinhas_sugeridas && it.vizinhas_sugeridas.grupo);
/** O texto da validação pelas sugestões vizinhas num cartão sem peça ao lado (null sem nada a dizer). */
function vizinhasEl(cur) {
  const v = cur.vizinhas_sugeridas;
  if (!v || (!v.nao.length && !v.encaixam.length)) return null;
  const lug = (xs) => xs.map((x) => `linha ${x.cell[0]}, coluna ${x.cell[1]}`).join("; ");
  if (v.grupo) return h("p", { class: "small", id: "m-vizinhas", "data-viz": "grupo" },
    `Encaixa nas peças sugeridas ao lado e forma um grupo de ${v.grupo.n} peças: está em «Grupos soltos» › «Sugestões de grupos». Monta-o na mesa: se encaixar, o lugar fica confirmado.`);
  if (vizNaoEncaixa(cur)) return h("p", { class: "small aviso-recusa", id: "m-vizinhas", "data-viz": "nao" },
    `Não encaixa ${v.nao.length === 1 ? "na peça sugerida ao lado" : "nas peças sugeridas ao lado"} (${lug(v.nao)}): pelo menos uma das sugestões está errada. Por isso ficou para o fim.`);
  return h("p", { class: "small muted", id: "m-vizinhas", "data-viz": v.nao.length ? "misto" : "encaixam" },
    `Encaixa ${v.encaixam.length === 1 ? "na peça sugerida ao lado" : "nas peças sugeridas ao lado"} (${lug(v.encaixam)})` +
    (v.nao.length ? `, mas não na sugerida em ${lug(v.nao)}.` : ": bom sinal."));
}
function current() {
  const q = queue();
  if (S.pick) { const p = q.find((it) => it.piece === S.pick); if (p) return p; S.pick = null; }
  return q[0] || null;
}

// ------------------------------------------------------------ dados
async function loadBoard() {
  const [b, gh] = await Promise.all([api("/api/board?ui=novo"), S.showGhost ? api("/api/ghosts").catch(() => null) : null]);
  S.board = b; S.ghosts = gh?.fantasmas || [];
  const first = !svg().getAttribute("viewBox");
  const nova = drawRaster(); drawGrid(); drawLayers(); drawLegend();
  if (first) { fitBoard(); refAltura(); } else setView(S.vb, nova && !S.gesto);   // versão nova: o detalhe já, sem 280 ms
}
// ------------------------------------------------------------ salto da lupa com o teclado do telemóvel (P1a, 2026-11-15)
// A 390 px o teclado no ecrã encolhe o tabuleiro (≈ 70 px de altura): um salto feito assim calcula a vista com essa
// proporção (largura no limite, 3 × o tabuleiro) e, quando o teclado fecha, a vista fica assim. O salto da lupa tira o
// foco da caixa (o teclado fecha), espera 2 frames e, se o tabuleiro ainda tiver < 40 % da altura normal, refaz-se no
// redimensionar seguinte (até 2 s depois). A altura normal é a do tabuleiro sem nada a escrever.
const escrever = () => { const t = (document.activeElement && document.activeElement.tagName) || ""; return t === "INPUT" || t === "TEXTAREA"; };
function refAltura() { if (!escrever()) S.boardRefH = svgRect().height; }
window.addEventListener("resize", refAltura);
function saltoLupa(l, c) {
  const ae = document.activeElement;
  if (ae && ae !== document.body && typeof ae.blur === "function") ae.blur();
  requestAnimationFrame(() => requestAnimationFrame(() => {
    showCell(l, c);
    const ref = S.boardRefH;
    if (!ref || svgRect().height >= 0.4 * ref) return;
    const t0 = performance.now(), vv = window.visualViewport;
    const off = () => { window.removeEventListener("resize", redo); if (vv) vv.removeEventListener("resize", redo); };
    function redo() {
      if (performance.now() - t0 > 2000) { off(); return; }
      if (svgRect().height < 0.4 * ref) return;
      off();
      showCell(l, c, true);      // forçado: a vista feita com o teclado aberto pode já «conter» o lugar, mas larga demais
    }
    window.addEventListener("resize", redo);
    if (vv) vv.addEventListener("resize", redo);
    setTimeout(off, 2100);
  }));
}
async function loadMontar() {
  // o saco que o browser está a esgotar fica fixo; um scan novo importado manda para o saco dele (§8.2)
  const q = sess.saco !== null && sess.saco !== undefined ? `?saco=${encodeURIComponent(sess.saco)}` : "";
  const t0 = performance.now();
  try {
    let m = await api("/api/montar" + q);
    if (sess.scan !== null && m.ultimo_scan && m.ultimo_scan !== sess.scan && q) m = await api("/api/montar");
    if (t0 < S.montarRealT) return;                 // frente B: chegou depois de uma resposta pedida mais tarde: fica a nova
    S.montarReal = m; S.montarRealT = t0; S.erro = null;
    aplicarMontar();
    if (!(m.a_preparar && m.a_preparar.buracos)) S.sugestoesVistas = true;      // a 1.ª vez diz «preparar», as seguintes «atualizar»
    if (S.montar === m) { sess.scan = m.ultimo_scan; sess.saco = m.saco; saveSess(); }   // com cliques por mostrar, fica o saco do clique
  } catch (e) {
    S.erro = e.message;
  }
  drawProgress();
  renderMontar();
  if (S.tab === "importar" && typeof drawImpFim === "function") drawImpFim();       // F3: «K podes ir já buscar» segue a fila
}
async function loadAll() { await loadBoard(); await loadMontar(); }   // os grupos soltos não atrasam a abertura: chegam em fundo (loadGruposFundo)
/** Depois de «pronto»: os grupos soltos (e as suas imagens) só se pedem quando não atrasam o 1.º salto: no fim do 1.º
 *  detalhe do tabuleiro (``body.dataset.detail`` escrito por ``loadDetail``) ou depois de 2 s sem interação. «Grupos
 *  soltos» pede-os logo (``setVista``). */
function loadGruposFundo() {
  let feito = false, idle = null, mo = null;
  const ir = () => {
    if (feito) return;
    feito = true; clearTimeout(idle); if (mo) mo.disconnect();
    for (const ev of ["pointerdown", "wheel", "keydown"]) window.removeEventListener(ev, rearma, true);
    S.pngsLivre = true;                                    // F4b (b): a partir daqui as imagens dos grupos podem descarregar-se em fundo
    if (!S.grupos) loadGrupos().catch(() => {}); else carregarPngs();
  };
  const rearma = () => { clearTimeout(idle); idle = setTimeout(ir, 2000); };
  if (document.body.dataset.detail) { setTimeout(ir, 0); return; }
  mo = new MutationObserver(() => { if (document.body.dataset.detail) setTimeout(ir, 100); });   // o detalhe já está no ecrã
  mo.observe(document.body, { attributes: true, attributeFilter: ["data-detail"] });
  for (const ev of ["pointerdown", "wheel", "keydown"]) window.addEventListener(ev, rearma, true);
  rearma();
}

// ------------------------------------------------------------ topo
function drawProgress() {
  const m = S.montar;
  if (!m) return;
  $("#puzzle-name").textContent = m.puzzle || "Puzzle";
  document.title = `Montar · ${m.puzzle || ""}`;
  const n = m.progresso.n, t = m.total_celulas;
  $("#progress-txt").textContent = `${n} de ${t} peças` + gruposTopo();
  $("#pb-n").style.width = `${(100 * n / Math.max(1, t)).toFixed(2)}%`;
  $("#n-montar").textContent = m.total ? String(m.total) : "";
  drawVistaSw();
}

// ------------------------------------------------------------ tabuleiro (camadas da casca nova)
/** «Mostrar a borda em falta» ligado e nada a mostrar: diz porquê, em vez de não mostrar nada (F2c, item 3). */
function bordaNota() {
  const n = $("#m-borda-nota"), b = S.board;
  const falta = b ? b.borda_em_falta.length : 0;
  n.hidden = !(S.showBorda && b);
  n.textContent = !falta ? "Não falta nenhuma peça de borda." : (falta === 1 ? "Falta 1 peça de borda." : `Faltam ${falta} peças de borda.`);
}
function drawLayers() {
  const b = S.board; if (!b) return;
  const leg = $("#lyr-legado"); leg.replaceChildren();
  b.cells.forEach((row, i) => row.forEach((cell, j) => {
    if (cell.estado === "ocupada_legado") leg.append(rectEl(i + 1, j + 1, cls("legado"), 0));
  }));
  const bor = $("#lyr-borda"); bor.replaceChildren();
  if (S.showBorda) for (const [l, c] of b.borda_em_falta) bor.append(rectEl(l, c, cls("borda"), 0.05));
  bordaNota();
  // F1d: peça «por confirmar» (posicao_conhecida: posta no lugar sem vizinha montada) no lugar, ténue e a tracejado;
  // a célula continua vazia para o motor (não é molde nem vizinha, não conta no progresso)
  const kn = $("#lyr-conhecida"); kn.replaceChildren();
  if (S.showGuardadas) for (const k of b.posicoes_conhecidas) kn.append(porConfirmarEl(k));
  const g = $("#lyr-fantasma"); g.replaceChildren();
  for (const gh of S.ghosts) g.append(s("path", { d: ghostPath(gh.path, gh.cell[1] - 0.5, (gh.cell[0] - 0.5) * S.hr), class: cls("fantasma") }));
  drawGrupos();
  drawTarget(false);
}
/** Peça «por confirmar»: a imagem rodada como fica (se a rotação é conhecida), ténue, e o contorno tracejado da célula. */
function porConfirmarEl(k) {
  const [l, c] = k.cell, span = S.board.span_cells || 1.8;
  const g = s("g", { class: "por-confirmar", "data-piece": k.piece, "data-cell": `${l},${c}` });
  if (k.theta_deg !== null && k.theta_deg !== undefined) {
    g.append(s("image", { href: `/api/pieces/${k.piece}.png?pose=board&size=240&v=${S.ver}${S.dv || ""}`, class: "por-confirmar-img",
      x: c - 0.5 - span / 2, y: (l - 0.5) * S.hr - span / 2, width: span, height: span, preserveAspectRatio: "xMidYMid meet" }));
  }
  // contorno tracejado da própria peça (o mesmo pivô e rotação da imagem); sem rotação, o da célula
  if (k.path && k.path.length) g.append(s("path", { d: ghostPath(k.path, c - 0.5, (l - 0.5) * S.hr), class: cls("por_confirmar") }));
  else g.append(rectEl(l, c, cls("por_confirmar"), 0.06));
  return g;
}
function drawTarget(move = true) {
  const a = $("#lyr-alvo"), nx = $("#lyr-seguinte");
  a.replaceChildren(); nx.replaceChildren();
  if (!S.board || S.tab !== "montar") return;
  const emPainel = (S.modo === "painel" && S.painel) || (S.modo === "por_mao" && S.porMao);
  // F2: o lugar do painel aberto, tracejado branco com véu claro (distinto dos alvos, que são âmbar)
  const sel = emPainel ? (S.modo === "painel" ? S.painel : S.porMao).cell : null;
  const q = queue(), cur = current();
  // F2f (2026-11-18, decisão do Tiago): os alvos de TODAS as entradas da fila ficam desenhados, também com um lugar
  // selecionado ou o painel aberto; o do cartão atual forte e com rótulo, os outros ténues e sem rótulo
  // (``#lyr-seguinte``, desenhado quando a fila muda, nunca por frame; o zoom só o mostra/esconde, ver ``updateAlvoTag``)
  for (const it of q) {
    if (it === cur || !it.cell) continue;
    const r = rectEl(it.cell[0], it.cell[1], cls("seguinte"), 0.06);
    r.setAttribute("data-piece", it.piece);
    nx.append(r);
  }
  if (cur && cur.cell) {
    const [l, c] = cur.cell;
    // F4b: um cartão de grupo marca todas as células onde o grupo fica
    if (cur.tipo === "grupo") for (const [fl, fc] of cur.footprint || []) if (fl !== l || fc !== c) a.append(rectEl(fl, fc, cls("alvo"), 0.08));
    // sem vizinha montada: alvo tracejado (lugar provável, sem vizinha para verificar), nunca o «vai aqui» cheio
    const g = isGuardar(cur);
    a.append(rectEl(l, c, cls(g ? "alvo_guardar" : "alvo"), 0.02));
    const x = c - 0.5, y = (l - 1) * S.hr - 0.12, w = g ? 1.9 : 1.24;
    const lab = s("g", { class: "alvo-tag" + (g ? " tracejado" : ""), transform: `translate(${x} ${y})` });
    lab.append(s("rect", { x: -w / 2, y: -0.42, width: w, height: 0.36, rx: 0.08 }),
      s("text", { x: 0, y: -0.17 }, document.createTextNode(g ? "lugar provável" : "vai aqui")));
    a.append(lab);
  } else if (!emPainel && S.alvoMostrado === undefined && S.montar) S.alvoMostrado = null;
  if (sel) a.append(rectEl(sel[0], sel[1], "painel-sel", 0.03));
  updateAlvoTag();
  if (emPainel || !cur || !cur.cell) return;
  if (move) followTarget(cur.piece, cur.cell[0], cur.cell[1]);
  if (S.locAviso && S.locAviso.key === `${cur.piece}@${cur.cell[0]},${cur.cell[1]}`) marcarLocalizar();
}
/** Px de ecrã por célula (a menor das duas escalas da ``viewBox``). */
function celulaPx() {
  const r = svgRect();
  if (!r.width || !S.vb || !S.vb.w || !S.vb.h) return 0;
  return Math.min(r.width / S.vb.w, r.height / S.vb.h);
}
/** F2f: os alvos ténues escondem-se enquanto o zoom ≤ ``FRACO_ZOOM_REL`` × o zoom de «caber tudo» (a vista do botão «⤢»,
 * ``fitBoard``: margem de 1,5 %); um limiar em px absolutos só servia a um tamanho de ecrã (a 1920 px a vista inteira dá
 * ≈ 20 px/célula). Escondidos, também não escolhem o cartão ao toque (``S.onBoardTap``): uma só função para os dois. */
const FRACO_ZOOM_REL = 1.3;
/** Px de ecrã por célula na vista de «caber tudo» (a mesma conta de ``fitRect`` com ``fitBoard``). */
function fitPx() {
	const r = svgRect();
	if (!r.width || !r.height) return 0;
	return r.width / (Math.max(boardW(), boardH() * r.width / r.height) * 1.03);
}
const fracosVisiveis = () => { const f = fitPx(); return f > 0 && celulaPx() > FRACO_ZOOM_REL * f; };
/** Rótulo do alvo («vai aqui» / «lugar provável», F2c): esconde-se quando o zoom já não deixa ler o texto e fica só o
 * quadrado. O critério é a altura do texto no ecrã (tamanho da fonte em unidades da viewBox × px de ecrã por unidade) abaixo
 * de ``ALVO_TXT_MIN_PX``. Corre ao desenhar o alvo e sempre que board.js muda a vista (``setView`` escreve a ``viewBox``;
 * observada em ``boot``) ou o tamanho do tabuleiro muda. ``data-px`` guarda a altura medida (os testes leem-na). */
const ALVO_TXT_MIN_PX = 9;
function updateAlvoTag() {
  const r = svgRect();
  if (!r.width || !S.vb || !S.vb.w) return;
  const nx = $("#lyr-seguinte"), cpx = celulaPx();           // F2f: a camada dos ténues liga/desliga por zoom (uma classe, não por frame)
  nx.dataset.celulaPx = cpx.toFixed(1);
  nx.classList.toggle("longe", !fracosVisiveis());
  if (typeof updateGrupoX === "function") updateGrupoX();       // o X do grupo escolhido: tamanho fixo em px (2026-11-29)
  for (const g of $$("#lyr-alvo .alvo-tag, #lyr-grupos .aviso-tag, #lyr-grupos .solto-tag")) {
    const t = g.querySelector("text");
    const px = parseFloat(getComputedStyle(t).fontSize) * r.width / S.vb.w;
    g.dataset.px = px.toFixed(1);
    g.classList.toggle("longe", px < ALVO_TXT_MIN_PX);
  }
}
/** A vista segue o cartão atual só por ação do Tiago (2026-11-15, P0 da fase de desempenho; decisão do Tiago).
 * - 1.ª carga, ou ``S.alvoAcao`` (Encaixa / Não encaixa / Colocar aqui / Saltar / escolher em «A seguir» ou no
 *   tabuleiro / a lupa / Desfazer): desloca até ao alvo (``showCell``; durante um gesto o salto espera pelo fim dele).
 * - O cartão atual mudou sozinho (uma recarga por SSE: chegaram sugestões e passaram à frente): a vista NÃO salta; se o
 *   alvo novo ficar fora da vista, o botão «localizar» pisca uma vez (com ``prefers-reduced-motion``: marca estática).
 * - O mesmo cartão (uma recarga qualquer): nada; antes cada recarga trazia a vista de volta ao alvo. */
function followTarget(piece, l, c) {
  const key = `${piece}@${l},${c}`;
  if (S.alvoAcao || S.alvoMostrado === undefined) {
    S.alvoMostrado = key; S.locAviso = null;
    showCell(l, c);
    return;
  }
  if (key === S.alvoMostrado) return;
  S.alvoMostrado = key;
  S.locAviso = cellInView(l, c) ? null : { key, animado: false };
}
const reducedMotion = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
/** «localizar» avisa que o lugar mudou: pisca uma vez (``pisca``) ou, sem animações, fica marcado (``mudou``) até ao
 * próximo clique nele ou à próxima ação. ``data-mudou`` = «pisca» / «marca» (os testes leem-no). */
function marcarLocalizar() {
  const b = $("#b-localizar"), a = S.locAviso;
  if (!b || !a) return;
  if (reducedMotion()) { b.dataset.mudou = "marca"; b.classList.add("mudou"); return; }
  b.dataset.mudou = "pisca";
  if (a.animado) return;
  a.animado = true;
  b.classList.add("pisca");
  b.addEventListener("animationend", () => b.classList.remove("pisca"), { once: true });
}
/** Uma ação do Tiago: a vista pode seguir o cartão que ela fizer aparecer. ``fn`` síncrona; as assíncronas (``act``,
 * ``doUndo``) ligam e desligam ``S.alvoAcao`` à volta do pedido. */
function porAcao(fn) { S.alvoAcao = true; try { return fn(); } finally { S.alvoAcao = false; } }
/** O centro da célula dentro da vista (a mesma margem de 12 % de ``showCell``). */
function cellInView(l, c) {
  const x = c - 0.5, y = (l - 0.5) * S.hr;
  const v = S.vb, mx = v.w * 0.12, my = v.h * 0.12;
  return x > v.x + mx && x < v.x + v.w - mx && y > v.y + my && y < v.y + v.h - my;
}
/** Desloca o tabuleiro até ao lugar, com contexto à volta (só se não estiver já bem à vista; ``force``: sempre,
 * centrado, o botão «localizar» do cartão). */
function showCell(l, c, force = false) {
  if (!force && cellInView(l, c) && S.vb.w <= 30) return;
  zoomCells(Math.max(1, l - 5), Math.max(1, c - 8), Math.min(S.rows, l + 5), Math.min(S.cols, c + 8), 0.04);
}
/** «Ver no tabuleiro» (2026-12-08, o Tiago: «não dá zoom até à peça»): aproxima sempre até ao lugar, centrado, com
 *  uma peça de contexto à volta, venha a vista de onde vier. */
function focarLugar(l, c) {
  zoomCells(Math.max(1, l - 1), Math.max(1, c - 1), Math.min(S.rows, l + 1), Math.min(S.cols, c + 1), 0.15);
}
function drawLegend() {
  const L = $("#legend"); L.replaceChildren();
  // «Por confirmar» (F1d) só entra na legenda curta quando há peças assim desenhadas
  const extra = (r) => r.id === "por_confirmar" && S.showGuardadas && S.board && S.board.posicoes_conhecidas.length > 0;
  for (const row of (S.board ? S.board.legend : []).filter((r) => r.curta || extra(r))) {
    const sw = s("svg", { class: "lg-sw", viewBox: "0 0 1 1", "aria-hidden": "true" });
    if (row.classe) sw.append(s("rect", { x: 0.1, y: 0.1, width: 0.8, height: 0.8, class: row.classe }));
    else sw.append(s("rect", { x: 0.1, y: 0.1, width: 0.8, height: 0.8, class: "lg-raster" }));
    L.append(h("span", { class: "lg", "data-legend": row.id, title: row.detalhe }, sw, row.rotulo));
  }
  legendaGrupo(L);
}
S.onBoardTap = (l, c) => {
  if (S.porLugar) { porLugarTap(l, c); return; }          // 2026-12-09: «Pôr no tabuleiro» vindo de «Peças»
  if (S.achado) setAchado(null);          // o destaque da lupa dura até ao próximo toque no tabuleiro
  // F1b: tocar no alvo de uma peça da fila torna-a a peça atual. F2c (decisão do Tiago, 2026-11-16): tocar no alvo do
  // cartão ATUAL mantém o cartão e não abre o painel: centra o lugar e «localizar» pisca (o painel do lugar abre-se pelo
  // botão «Ver lugar» do cartão). Tocar noutro lugar abre o painel desse lugar (sugestão do programa e «Pôr uma peça aqui»).
  // F2f: um alvo ténue só escolhe o cartão se estiver à vista (zoom acima do limiar); escondido, o toque vai para o lugar
  const it = queue().find((x) => x.cell && x.cell[0] === l && x.cell[1] === c && (x === current() || fracosVisiveis()));
  if (it) {
    if (S.tab === "montar" && S.modo === "cartao" && current() === it) { centrarAlvo(it); return; }
    porAcao(() => { S.pick = it.piece; S.modo = "cartao"; S.painel = null; S.vista = "pecas"; drawVistaSw(); drawGrupos(); if (S.tab !== "montar") showTab("montar"); renderMontar(); }); return;
  }
  // F4 B4: um grupo solto no tabuleiro (por baixo dos alvos): tocar numa das suas células escolhe-o
  const gg = grupoEm(l, c);
  if (gg) { if (S.tab !== "montar") showTab("montar"); escolherGrupo(gg.id); return; }
  openPainel(l, c);
};
/** Toque no alvo do cartão atual: centra o lugar (``showCell`` forçado) e faz «localizar» piscar uma vez (``marcarLocalizar``:
 * classe ``pisca`` e ``data-mudou``; com ``prefers-reduced-motion`` fica a marca estática). */
function centrarAlvo(it) {
  const [l, c] = it.cell, b = $("#b-localizar");
  if (b) { b.classList.remove("pisca", "mudou"); delete b.dataset.mudou; void b.offsetWidth; }
  S.locAviso = { key: `${it.piece}@${l},${c}`, animado: false };
  showCell(l, c, true);
  marcarLocalizar();
}

// ------------------------------------------------------------ Montar
function bars(n, label) {
  const b = h("span", { class: "bars" + (n === 0 ? " vazio" : ""), "data-tracos": n, "aria-label": label || `${n} de 3` });
  for (let i = 1; i <= 3; i++) b.append(h("i", { class: i <= n ? "on" : "" }));
  return b;
}
const passes = (it) => (it.tracos || []).filter((t) => t.tracos >= 2).length;
// A pose vem do cartão. Um buraco pode não ter entrada na lista de gémeas ou ter outra rotação.
let cardEpoch = Date.now();  // uma recarga ou religação pode ter perdido eventos piece_changed
function cardUrl(it, size = 220, theta = it.theta_deg) {
  const base = `/api/pieces/${it.piece}.png?size=${size * 2}`;
  if (!it.pose_known || !it.cell || !Number.isFinite(theta))
    return `${base}&pose=${it.pose_known ? "board" : "scan"}&v=${pv(it.piece)}`;
  const [l, c] = it.cell;
  return `${base}&theta=${theta}&l=${l}&c=${c}${semContorno()}&v=card${cardEpoch}${S.dv || ""}.${S.pecaV[it.piece] || 0}`;
}
function pieceImg(it, size = 220) {
  const box = h("button", { type: "button", class: "pimg", "aria-label": "Ver a peça na folha", onclick: () => openSheet(it) },
    h("img", { src: cardUrl(it, size), "data-pv": it.piece, alt: `${quem(it)}` }));
  return box;
}
function openSheet(it) {
  if (!it.scan_id) return;
  lightbox(`/api/sheets/${it.scan_id}.jpg?highlight=${it.piece}&max=1400&v=${S.ver}${S.dv || ""}`,
    `Folha do saco ${it.lote ?? "—"}: a peça nº ${it.n_no_lote ?? "?"} está marcada a âmbar`);
}
// ------------------------------------------------------------ indicador de trabalho (F2b, ponto 4)
/** O que o programa está a fazer agora: gravar uma ação (o POST, que inclui a reconsulta incremental) ou recalcular as
 * sugestões pelo encaixe (o servidor diz-o em ``a_preparar.buracos``). Mostra-se no cartão e no tabuleiro; nada fica
 * bloqueado por causa das sugestões (só os botões de uma ação em curso). */
function trabalho() {
  if (S.pendente || filaPorGravar().length) return { k: "gravar", txt: "A gravar…" };
  const m = S.montar;
  if (m && m.a_preparar && m.a_preparar.buracos) {
    const p = S.holesProgress || m.a_preparar.progresso;
    return { k: "sugestoes", txt: (S.sugestoesVistas ? "A atualizar sugestões…" : "A preparar sugestões…") + (p && p.N ? ` ${p.n} de ${p.N}` : "") };
  }
  return null;
}
function drawTrabalho() {
  const w = trabalho();
  for (const x of $$(".trabalho")) x.remove();
  if (!w) return;
  const mk = (cls) => h("div", { class: "trabalho " + cls, "data-trabalho": w.k, role: "status" }, h("span", { class: "spin", "aria-hidden": "true" }), h("span", { class: "trabalho-txt" }, w.txt));
  const T = $("#tab-montar");
  (T.querySelector(".card") || T).prepend(mk("no-cartao"));
  $("#board-wrap").append(mk("no-tabuleiro"));
}
function renderMontar() {
  const prev = saidaPainel();
  S.compacto = false;
  // frente B: o 1.º cartão a sério depois de um clique na fila leva a vista até ao lugar dele (como antes o «act»)
  const seg = S.seguir && !S.aEspera && S.modo === "cartao" && !S.alvoAcao;
  if (seg) S.alvoAcao = true;
  try { renderMontar1(); } finally { if (seg) { S.alvoAcao = false; S.seguir = false; } }
  aplicarCompacto();
  if (prev && !$("#tab-montar .painel-anim")) lancarSaida(prev.el, prev.rect);      // saiu do painel: só a imagem desliza
  drawTrabalho();
  if (typeof drawPcUltimo === "function") drawPcUltimo();                          // F3: a faixa «Desfazer» também em «Peças»
  especular();                                                                     // 2026-12-01: o cartão seguinte, em fundo
  adiantarImagens();
}
/** As imagens dos próximos cartões, pedidas antes de serem precisas (2026-12-22): no clique a peça seguinte aparece inteira,
 *  mesmo com o servidor ocupado. O endereço não muda com cada peça posta (``cardUrl``), por isso cada uma pede-se uma vez. */
const ADIANTAR_N = 4, ADIANTAR_MAX = 24;
function adiantarImagens() {
  if (S.tab !== "montar" || S.vista === "grupos" || S.aEspera) return;
  for (const it of queue().filter((x) => !deGrupo(x)).slice(0, ADIANTAR_N + 1)) {
    const u = cardUrl(it);
    if (S.adiantadas.has(u)) continue;
    const im = new Image();
    im.fetchPriority = "low";
    im.src = u;
    S.adiantadas.set(u, im);
    while (S.adiantadas.size > ADIANTAR_MAX) S.adiantadas.delete(S.adiantadas.keys().next().value);
  }
}
// ------------------------------------------------------------ F2e: transições (≈ 180 ms, ease-out; sem animação com prefers-reduced-motion)
// A entrada é CSS (``@keyframes entra-lado``). A saída é só visual: o elemento já foi escondido ou trocado (o estado lógico
// não espera) e um clone sem ids, sem eventos de ponteiro e escondido dos leitores de ecrã desliza e esvanece por cima.
const reduzMov = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const ANIM_MS = 180;
function saidaPainel() {
  const el = $("#tab-montar > .painel-anim");
  return el && !reduzMov() ? { el, rect: el.getBoundingClientRect() } : null;
}
function lancarSaida(el, rect) {
  if (!el || !rect || reduzMov() || !rect.width || !rect.height) return;
  const g = el.cloneNode(true);
  g.removeAttribute("id"); g.removeAttribute("hidden");
  g.querySelectorAll("[id]").forEach((x) => x.removeAttribute("id"));
  g.classList.remove("entra");
  g.classList.add("sai-fantasma");
  g.setAttribute("aria-hidden", "true"); g.setAttribute("inert", "");
  Object.assign(g.style, { left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` });
  document.body.append(g);
  const fim = () => g.remove();
  if (g.animate) g.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateX(24px)" }], { duration: ANIM_MS, easing: "ease-out" }).onfinish = fim;
  setTimeout(fim, ANIM_MS + 120);
}
// ------------------------------------------------------------ telemóvel (2026-12-01): o cartão em faixa no fundo
// Com um cartão na fila, no telemóvel (@media max-width 900px) o painel é só a faixa: imagem, saco · nº, os botões e ▲;
// ▲ abre o cartão inteiro (o painel volta à metade de baixo) até a peça mudar. No PC o atributo não tem efeito (só CSS do
// telemóvel) e o ▲ não se vê. ``S.compacto`` decide-se em cada renderMontar1; ``S.cartaoAberto`` = a chave do cartão aberto.
const TEL_MQ = window.matchMedia("(max-width: 900px)");
const chaveCartao = (cur) => (cur.tipo === "grupo" ? `g:${cur.gid}` : `p:${cur.piece}`);
function cartaoCompacto(cur) { return S.cartaoAberto !== chaveCartao(cur); }
function aplicarCompacto() {
  const on = !!S.compacto && S.tab === "montar";
  if (on !== $("#app").hasAttribute("data-compacto")) { $("#app").toggleAttribute("data-compacto", on); requestAnimationFrame(posToast); }
}
/** ▲ / ▼ do cartão (só no telemóvel): mostra ou esconde o resto do cartão. No telemóvel o «localizar» (``loc``) vai com ele
 *  numa coluna (``.tel-col``): na faixa à esquerda do ▲, no cartão aberto logo por baixo do ▼; no PC fica na linha do lugar. */
function botaoMais(cur, loc) {
  const k = chaveCartao(cur), aberto = S.cartaoAberto === k;
  const txt = aberto ? "Mostrar só o essencial" : (cur.tipo === "grupo" ? "Mais sobre este grupo" : "Mais sobre esta peça");
  const b = h("button", { type: "button", class: "icon-btn so-tel b-mais-cartao", id: "b-mais-cartao", "aria-expanded": aberto ? "true" : "false",
    "aria-label": txt, title: txt, onclick: () => { S.cartaoAberto = aberto ? null : k; renderMontar(); } }, ico(aberto ? "chevron-down" : "chevron-up"));
  return loc && TEL_MQ.matches ? h("div", { class: "tel-col" }, b, loc) : b;
}
/** «Mais opções» fica como o Tiago o deixou quando o painel se redesenha sozinho. O clique guarda logo o estado (2026-12-22):
 *  o evento «toggle» só chega depois, e um redesenho entre os dois fechava as opções debaixo do rato. */
function lembrarMais(det, P) {
  det.querySelector("summary").addEventListener("click", () => { P.mais = !det.open; });
  det.addEventListener("toggle", () => { if (det.isConnected) P.mais = det.open; });
  return det;
}
/** A caixa de texto de um report: o que já está escrito fica em ``R.texto`` a cada letra (2026-12-22: um redesenho do painel,
 *  por exemplo quando chega uma lista nova, apagava-o e o report seguia sem texto). */
function reportTexto(R, attrs) {
  const txt = h("textarea", { ...attrs, placeholder: "O que viste (opcional)", "aria-label": "O que viste (opcional)", oninput: () => { R.texto = txt.value; } });
  if (R.texto) txt.value = R.texto;
  return txt;
}
/** A caixa de texto onde o Tiago está a escrever, para lhe devolver o cursor depois de um redesenho. */
function escritaAberta(T) {
  const a = document.activeElement;
  if (!a || a.tagName !== "TEXTAREA" || !T.contains(a)) return null;
  return { sel: a.id ? `#${a.id}` : `textarea.${a.classList[0]}`, texto: a.value, de: a.selectionStart, ate: a.selectionEnd };
}
function reporEscrita(T, e) {
  const b = e && T.querySelector(e.sel);
  if (b && b.value === e.texto) { b.focus({ preventScroll: true }); b.setSelectionRange(e.de, e.ate); }
}
function renderMontar1() {
  const T = $("#tab-montar"), escrita = escritaAberta(T);
  try { renderMontar2(T); } finally { reporEscrita(T, escrita); }
}
function renderMontar2(T) {
  T.replaceChildren();
  if (S.vista === "grupos") { renderGrupos(T); drawTarget(false); return; }      // F4 B4: a lista e o painel dos grupos soltos
  if (S.erro && !S.montar) {
    T.append(h("div", { class: "empty", "data-estado": "erro" }, h("strong", {}, "Não consegui ler as sugestões."), h("p", {}, S.erro),
      h("button", { class: "btn", type: "button", onclick: () => loadMontar() }, "Tentar de novo")));
    return;
  }
  const m = S.montar;
  if (!m) { T.append(h("div", { class: "empty", "data-estado": "a_carregar" }, h("strong", {}, "A carregar…"))); return; }
  const q = queue(), cur = current();
  if (S.modo === "nao" && S.naoAcao) { renderNao(T, S.naoAcao); drawTarget(false); return; }
  const ult = S.modo === "pose" && S.pose ? null : undoStrip();     // F5: a ajustar a posição, a faixa espera pelo fim
  if (ult) T.append(ult);
  if (S.aEspera && S.modo === "cartao") { renderEspera(T); drawTarget(false); return; }   // frente B: cliques que a lista ainda não conhece
  if (S.modo === "painel" && S.painel) { renderPainel(T); drawTarget(false); return; }
  if (S.modo === "pose" && S.pose) { renderPosicao(T); drawTarget(false); return; }   // F5: «Ajustar posição»
  if (S.modo === "solta" && S.solta && S.solta.onde === "montar") { T.append(soltaEl(S.solta)); drawTarget(false); return; }   // F3: vindo da lupa
  if (S.modo === "por_mao" && S.porMao) { renderPorMao(T); drawTarget(false); return; }
  const se = soEncaixeEl();
  if (se) T.append(se);
  if (!cur) {
    T.append(emptyScreen(m));
    if (m.em_pausa) T.append(pauseLine());
    drawTarget(false);
    return;
  }
  if (S.modo === "porque") { renderPorque(T, cur); drawTarget(); return; }
  if (cur.tipo === "juntar") {                    // 2026-12-17: crescer e juntar grupos soltos
    S.compacto = cartaoCompacto(cur);
    T.append(juntarCartao(cur, q));
    if (m.em_pausa) T.append(pauseLine());
    drawTarget(false);
    return;
  }
  if (cur.tipo === "grupo") {                     // F4b: o grupo inteiro, nunca uma peça dele sozinha
    S.compacto = cartaoCompacto(cur);
    T.append(grupoCartao(cur, q));
    const fora = groupsLine(m);
    if (fora) T.append(fora);
    if (m.em_pausa) T.append(pauseLine());
    drawTarget();
    return;
  }
  const g = isGuardar(cur);
  if (m.avanco) S.avanco = cur;                          // 2026-12-22: mostrado antes de a lista nova chegar: fica até ao clique seguinte
  if (S.mudou) T.append(h("p", { class: "small muted", id: "m-mudou", role: "status" },
    `${quem(S.mudou)}: deixou de ser sugerida com a última que puseste. Se já a foste buscar, põe-na de lado.`));
  S.compacto = cartaoCompacto(cur);
  const curto = S.compacto && TEL_MQ.matches;           // telemóvel em faixa: os botões das duas maneiras com texto curto
  const inBag = g ? q.filter(isGuardar) : q.filter((it) => !isGuardar(it) && String(it.lote) === String(cur.lote));
  const k = inBag.indexOf(cur) + 1;
  const card = h("div", { class: "card" + (g ? " guardar" : ""), "data-piece": cur.piece, "data-tipo": cur.tipo, "data-confianca": cur.confianca });
  // «localizar» (F1d): só ícone, com aria-label e dica; volta a centrar o tabuleiro no alvo sem mudar de peça
  const loc = cur.cell ? h("button", { type: "button", class: "icon-btn loc", id: "b-localizar", title: "Mostrar o lugar no tabuleiro",
    "aria-label": "Mostrar o lugar no tabuleiro", onclick: (e) => { S.locAviso = null; const lb = e.currentTarget; lb.classList.remove("mudou", "pisca"); delete lb.dataset.mudou; showCell(cur.cell[0], cur.cell[1], true); } }, ico("locate-fixed")) : null;
  card.append(h("div", { class: "card-head" }, h("span", { class: "kicker" }, g ? "Ainda sem peças ao lado" : "Próxima peça"),
    h("span", { class: "count", id: "m-count" }, g ? `${k} de ${inBag.length} ainda sem peças ao lado` : `${k} de ${inBag.length} neste saco · ${q.length} no total`),
    botaoMais(cur, loc)));
  const who = h("div", { class: "who" },
    h("div", { class: "bag" }, cur.lote !== null && cur.lote !== undefined ? `Saco ${cur.lote}` : "Peça sem saco"),
    h("div", { class: "num" }, `peça nº ${cur.n_no_lote ?? "?"}`),
    h("div", { class: "where-row" }, h("span", { class: "where" }, g ? `Lugar provável: ${lugarTxt(cur.cell).toLowerCase()}` : lugarTxt(cur.cell)), TEL_MQ.matches ? null : loc),
    cur.pose_known ? null : h("div", { class: "small muted" }, "rotação por confirmar"),
    h("div", { class: "pid" }, cur.piece));
  card.append(h("div", { class: "card-top" }, pieceImg(cur), who));
  card.append(h("div", { class: "conf", "data-conf": cur.confianca }, bars(passes(cur)), h("span", {}, CONF_LONG[cur.confianca])));
  // regra (a) do céu (2026-11-30): sugestão pelo encaixe com uma só peça ao lado, rótulo próprio, sempre a confirmar
  if (cur.tipo === "buraco" && cur.decision === "uma_vizinha") card.append(h("p", { class: "small muted", id: "m-uma" },
    "Pelo encaixe, com só uma peça ao lado: experimenta na mesa antes de a deixar."));
  // nível «a testar» (2026-12-01): abaixo das sugestões atuais, a faixa em palavras simples, sempre a confirmar
  // (2026-12-02: também o «fim da zona», decisão ``fim_zona``, que é uma faixa do mesmo nível: ``a_testar`` do src/interface/montar.py)
  if (cur.tipo === "buraco" && (cur.a_testar || String(cur.decision || "").startsWith("testar_"))) card.append(h("p", { class: "small muted", id: "m-testar" },
    `A testar: ${cur.faixa_txt || "a peça destaca-se pouco das outras"}. Experimenta na mesa antes de a deixar.`));
  // 2026-12-03 (D): a peça já foi recusada aqui com menos peças à volta; volta uma só vez
  if (cur.tipo === "buraco" && cur.recusa_expirada) card.append(h("p", { class: "small aviso-recusa", id: "m-recusa" },
    `Atenção: ${cur.aviso_txt || "já recusaste esta peça aqui; agora tem mais peças à volta"}.`));
  // 2026-12-01 tarde (D, R0038): 1 vizinha e a 2.ª rotação da mesma peça quase tão boa: as duas orientações lado a lado
  const ambig = !g && cur.tipo === "buraco" && cur.rot_ambigua && cur.theta_alt !== null && cur.theta_alt !== undefined && cur.encaixa_alt;
  if (ambig) {
    const im = (t, txt) => h("figure", { class: "orient" }, h("img", { src: cardUrl(cur, 80, t),
      alt: `${quem(cur)}: ${txt}`, "data-pv": cur.piece }), h("figcaption", {}, txt));
    card.append(h("div", { class: "orient-box", id: "m-orient" },
      h("p", { class: "small" }, h("strong", {}, "Confirma a orientação: "), "a imagem tem de continuar a das vizinhas. As duas maneiras encaixam quase igual."),
      h("div", { class: "orient-row" }, im(cur.theta_deg, "1.ª maneira"), im(cur.theta_alt, "2.ª maneira"))));
  }
  if (g) { const vz = vizinhasEl(cur); if (vz) card.append(vz); }
  if (g) card.append(h("p", { class: "small muted guardar-txt", id: "m-guardar-txt" },
    "Ainda não há nenhuma peça montada ao lado deste lugar, por isso o encaixe não se pode verificar. ",
    "Põe-na no lugar: fica no tabuleiro «por confirmar» até uma vizinha encaixar."));
  const acts = h("div", { class: "actions" });
  if (g) {
    acts.append(h("button", { class: "btn primary big", type: "button", id: "b-guardar", onclick: () => doGuardar(cur) }, ico("map-pin"), "Colocar aqui"));
    acts.append(h("button", { class: "btn big", type: "button", id: "b-nao", onclick: () => doNao(cur) }, ico("x"), "Não pertence aqui"));
  } else {
    acts.append(h("button", { class: "btn primary big", type: "button", id: "b-encaixa", onclick: () => doEncaixa(cur) }, ico("check"), ambig ? (curto ? "Encaixa 1.ª" : "Encaixa da 1.ª maneira") : "Encaixa"));
    if (ambig) acts.append(h("button", { class: "btn primary big", type: "button", id: "b-encaixa-alt", onclick: () => doEncaixaAlt(cur) }, ico("check"), curto ? "Encaixa 2.ª" : "Encaixa da 2.ª maneira"));
    if (cur.nao_encaixa) acts.append(h("button", { class: "btn big", type: "button", id: "b-nao", onclick: () => doNao(cur) }, ico("x"), "Não encaixa"));
  }
  card.append(acts);
  card.append(h("div", { class: "links" },
    cur.cell ? h("button", { class: "linkish", type: "button", id: "b-ver-lugar", onclick: () => openPainel(cur.cell[0], cur.cell[1], cur.piece) }, ico("map-pin"), "Ver lugar") : null,
    h("button", { class: "linkish", type: "button", id: "b-saltar", onclick: () => doSaltar(cur) }, ico("skip-forward"), "Saltar por agora"),
    h("button", { class: "linkish", type: "button", id: "b-porque", onclick: () => { S.modo = "porque"; renderMontar(); } }, ico("circle-question-mark"), "Porquê esta peça?")));
  T.append(card);
  const nxt = q.filter((x) => x !== cur).slice(0, 3);
  if (nxt.length) {
    const same = nxt.every((x) => String(x.lote) === String(cur.lote));
    const allG = nxt.every(isGuardar);
    T.append(h("h2", {}, allG ? "A seguir, ainda sem peças ao lado" : (same ? "A seguir, do mesmo saco" : "A seguir, primeiro as do mesmo saco")));
    const ul = h("ul", { class: "next", id: "m-seguir" });
    for (const it of nxt) ul.append(h("li", {}, h("button", { type: "button", class: "next-row", "data-tipo": it.tipo, onclick: () => porAcao(() => { S.pick = it.piece; renderMontar(); }) },
      h("span", {}, quem(it)), h("span", { class: "w " + it.confianca }, isGuardar(it) ? "ainda sem peças ao lado" : CONF_TXT[it.confianca]))));
    T.append(ul);
  }
  const fora = groupsLine(m);
  if (fora) T.append(fora);
  if (m.em_pausa) T.append(pauseLine());
  drawTarget();
}
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
/** Ecrã vazio (F1c): diz a verdade sobre o que ficou de fora da fila; «Nada para ir buscar» só sem propostas nenhumas. */
function emptyScreen(m) {
  const f = m.fora_da_fila || {};
  // F1d: conta as peças já guardadas à parte (posicao_conhecida, no tabuleiro «por confirmar»), não os cartões
  // «para guardar» da fila (com a fila vazia são sempre 0)
  const n = (f.guardadas || 0) + (f.grupos_sem_lugar || 0);
  if (!n) {
    return h("div", { class: "empty", "data-estado": "vazio" }, h("strong", {}, "Nada para ir buscar."), h("p", {}, "Digitaliza mais um saco."),
      h("button", { class: "btn primary", type: "button", onclick: () => showTab("importar") }, ico("scan-line"), "Importar scan"));
  }
  const ul = h("ul", { class: "resumo", id: "m-resumo" });
  if (f.guardadas) ul.append(h("li", { "data-k": "guardadas" }, `${plural(f.guardadas, "peça guardada", "peças guardadas")} à parte, no tabuleiro «por confirmar» até uma vizinha encaixar.`));
  if (f.grupos_sem_lugar) ul.append(h("li", { "data-k": "grupos" }, `${plural(f.grupos_sem_lugar, "grupo solto", "grupos soltos")} por encaixar: `, h("button", { class: "linkish", type: "button", id: "m-ver-grupos", onclick: () => verGruposSoltos() }, "ver em «Grupos soltos»")));
  return h("div", { class: "empty", "data-estado": "vazio_com_propostas" },
    h("strong", {}, "Nenhuma peça para pôr agora."),
    h("p", {}, "Nenhuma sugestão tem ainda uma peça montada ao lado para confirmar o encaixe."),
    ul,
    h("div", { class: "actions center" },
      h("button", { class: "btn", type: "button", id: "m-completa", onclick: () => abrirDiag("numeros") }, ico("stethoscope"), "Ver os números no Diagnóstico"),
      h("button", { class: "btn primary", type: "button", onclick: () => showTab("importar") }, ico("scan-line"), "Importar scan")));
}
/** Os grupos soltos vivem no comutador «Peça a peça | Grupos soltos» do Montar. */
function verGruposSoltos() { showTab("montar"); setVista("grupos"); }
function groupsLine(m) {
  const n = (m.fora_da_fila || {}).grupos_sem_lugar || 0;
  if (!n) return null;
  return h("p", { class: "small muted", id: "m-grupos" }, `${plural(n, "grupo solto", "grupos soltos")} por encaixar: `, h("button", { class: "linkish", type: "button", id: "m-ver-grupos", onclick: () => verGruposSoltos() }, "ver em «Grupos soltos»"));
}
function pauseLine() {
  return h("p", { class: "small muted", id: "m-pausa" }, "Algumas sugestões estão em pausa. ",
    h("button", { class: "linkish", type: "button", id: "m-pausa-ver", onclick: () => abrirDiag("rejeicoes") }, "Ver no Diagnóstico"));
}
function renderPorque(T, it) {
  T.append(h("div", { class: "card porque", "data-piece": it.piece },
    h("h3", {}, "Porquê esta peça?"),
    h("div", { class: "small muted" }, `${quem(it)} · ${lugarTxt(it.cell)}`),
    h("ul", { class: "why", id: "m-porque" }, (it.tracos || []).map((t) => h("li", { "data-chave": t.chave, "data-estado": t.estado },
      bars(t.tracos, t.estado === "nao_testado" ? "não verificado" : `${t.tracos} de 3`),
      h("span", {}, t.frase), t.estado === "nao_testado" ? h("em", { class: "nv" }, "não verificado") : null))),
    h("div", { class: "links" }, h("button", { class: "linkish", type: "button", id: "b-numeros", onclick: () => abrirDiag("numeros", { pid: it.piece }) },
      ico("stethoscope"), "Ver números")),
    h("div", { class: "actions" }, h("button", { class: "btn", type: "button", onclick: () => { S.modo = "cartao"; renderMontar(); } }, ico("arrow-left"), "Voltar"))));
}
function renderNao(T, a) {
  // frente B: o «Porquê?» aparece logo no clique; o «Não encaixa» grava-se na fila (o motivo segue depois dele)
  const it = a.it, motivo = a.u ? a.u.motivo : a.motivo;
  const box = h("div", { class: "card nao", "data-piece": it.piece, "data-estado": a.estado },
    h("h3", {}, "Não encaixou"),
    h("div", { class: "small muted" }, `Saco ${it.lote ?? "—"} · peça nº ${it.n_no_lote ?? "?"} · linha ${it.cell[0]}, coluna ${it.cell[1]}`),
    h("p", {}, "Porquê? ", h("span", { class: "muted" }, "Podes saltar")));
  const opts = h("div", { class: "motivos", id: "m-motivos" });
  for (const [k, t] of [["forma", "A forma não entra"], ["imagem", "Entra, mas a imagem não bate"], ["nao_sei", "Não sei"]]) {
    opts.append(h("button", { class: "btn" + (motivo === k ? " on" : ""), type: "button", "data-motivo": k, onclick: () => doMotivo(k) }, t));
  }
  box.append(opts);
  box.append(h("div", { class: "actions" }, h("button", { class: "btn primary big", type: "button", id: "b-proxima", onclick: () => { S.modo = "cartao"; S.naoAcao = null; renderMontar(); } }, ico("arrow-right"), "Próxima peça")));
  if (a.estado === "falhou") box.append(h("p", { class: "small erro-fila", role: "alert" }, `Não ficou gravado: ${a.erro}`));
  const podeDesfazer = a.estado === "feita" && S.undo === a.u;
  box.append(h("div", { class: "links" }, h("button", { class: "linkish", type: "button", id: "b-desfazer", disabled: (!podeDesfazer && a.estado !== "espera") || null,
    onclick: () => (a.estado === "espera" ? cancelarAcao(a) : doUndo()) }, ico("undo-2"), a.estado === "a_gravar" ? "A gravar…" : "Enganei-me, desfazer")));
  T.append(box);
}
/** F1d (ponto 1): a última ação fica à vista no topo do painel, com «Desfazer», até à ação seguinte ou ao desfazer
 * (o aviso temporário de 9 s não chegava: o Tiago não o viu). Enquanto grava: «A gravar…», sem botão. */
function undoStrip() {
  if (S.pendente) return h("div", { class: "ultimo", id: "m-ultimo", "data-estado": "a_gravar" }, h("span", {}, S.pendente));
  const n = filaPorGravar().length;
  if (n) return h("div", { class: "ultimo", id: "m-ultimo", "data-estado": "a_gravar", "data-fila": String(n) },
    h("span", { class: "ultimo-txt" }, n === 1 ? "A gravar…" : `A gravar ${n} ações, pela ordem…`));
  const u = S.undo;
  if (!u || !u.msg || semInversa(u) || (u.tipo === "nao" && S.modo === "nao")) return null;
  const b = h("button", { class: "btn", type: "button", id: "b-desfazer-ultimo", onclick: () => doUndo() }, ico("undo-2"), "Desfazer");
  if (S._busy || filaPorGravar().length) b.disabled = true;     // a gravar: o clique não se perde em silêncio (A1b, F4)
  return h("div", { class: "ultimo", id: "m-ultimo", "data-tipo": u.tipo }, h("span", { class: "ultimo-txt" }, u.msg), b);
}

// ------------------------------------------------------------ ações
/** ``pid``: o identificador do clique (``X-Pedido``); o mesmo em cada repetição (core.js ``api``). */
async function post(url, body, pid) {
  const headers = { "Content-Type": "application/json" };
  if (pid) headers["X-Pedido"] = pid;
  return api(url, { method: "POST", headers, body: JSON.stringify(body) });
}
function lockButtons(on) { S.busy = on; $$("#tab-montar button").forEach((b) => { b.disabled = on; }); }
// Depois de uma escrita desta página: a recarga da versão que a escrita deixou (``r.versao``, frente B) serve se já
// começou (o SSE «board_changed» dessa escrita costuma chegar antes da resposta), por mais tempo que a resposta leve;
// sem versão na resposta, a regra antiga (a mesma versão há menos de 2 s). Sem temporizadores (DETALHE.md §13).
async function afterWrite(r) {
  const v = r && typeof r.versao === "number" ? r.versao : null;
  if (v !== null && reloadP && reloadV === v) return reloadP;
  if (v === null && reloadP && reloadV === S.ver && performance.now() - reloadT < 2000) return reloadP;
  return reloadNow(v);
}
function writeFailed(r) {
  if (r && r.invariantes && r.invariantes.length) toast("Algo correu mal ao gravar (ver Diagnóstico).", true);
}
/** Uma ação desfazível fora da fila do cartão (painéis, grupos): «A gravar…» no painel enquanto o servidor escreve,
 * depois a faixa «última ação» com «Desfazer» (fica até à ação seguinte) e o aviso. Espera pelos cliques da fila
 * (por ordem); os botões ficam livres logo que a escrita acaba: a recarga segue sem os prender (frente B). */
async function act(it, req, pend, undo, after) {
  if (filaPorGravar().length) await drenar();
  lockButtons(true);
  S.alvoAcao = true;                             // o cartão seguinte (mesmo o que uma recarga por SSE mostre antes da resposta)
  S.pendente = pend; renderMontar();
  let r = null;
  try {
    r = await post(req.url, req.body);
    writeFailed(r);
    S.undo = { item: it, ...undo(r) }; S.fixado = null;
    S.pick = null; S.modo = after || "cartao";
    S.pendente = null;
    S.seguir = true;
    renderMontar();
    $("#tab-montar").scrollTop = 0;              // a faixa «Desfazer» fica no topo do painel: mostra-a
    if (S.modo === "cartao") toastUndo(S.undo.msg);
  } catch (e) { S.pendente = null; renderMontar(); toast(e.message, true); return false; } finally { lockButtons(false); S.alvoAcao = false; }
  await afterWrite(r);
  return true;
}
// ------------------------------------------------------------ frente B (2026-12-02): cliques do cartão nunca perdidos
// «Encaixa» / «Não encaixa» / «Colocar aqui» ficam registados no clique (o cartão muda logo) e entram em ``S.fila``,
// gravada por ordem, uma de cada vez (``drenar``), sem prender os botões. O cartão seguinte mostra-se no próprio clique:
// a fila calculada em fundo para este clique (``S.espec``, só quando é o único clique que a lista ainda não conhece) ou,
// sem ela, a lista que já cá está sem o que os cliques tornaram velho (``avancar``, 2026-12-22: antes o Tiago esperava
// pela gravação e pela lista nova, 15 a 24 s no PC dele). A lista nova é a resposta de GET /api/montar que já conhece todos
// os cliques (``coberta``: a versão do registo da resposta >= a que a escrita deixou); quando chega, o cartão que ele já
// tem à frente fica (``S.avanco``) e só muda se deixou de ser sugerido, com um aviso (``S.mudou``). «Registado… a preparar
// a próxima» (``renderEspera``) só quando não sobra nenhum cartão. Um pedido que falha por rede repete-se sozinho com o mesmo ``X-Pedido`` (core.js); se
// falhar de vez, a ação fica «falhou», trava as seguintes e o cartão diz porquê, com «Tentar de novo».
let filaSeq = 0, filaP = null;
const TOQUE_DUPLO_MS = 350;
S.ultimoCliqueT = -1e9;
/** Outra ação do Tiago entre dois cliques (saltar, motivo, desfazer): o clique seguinte não é um toque duplo. */
function outraAcao() { S.ultimoCliqueT = -1e9; }
const filaPorGravar = () => S.fila.filter((a) => a.estado === "espera" || a.estado === "a_gravar");
function coberta(a) {
  if (a.estado !== "feita") return false;
  const real = S.montarReal;
  if (!real) return false;
  return a.versao !== null ? real.versao >= a.versao : S.montarRealT >= a.tFeita;
}
const mesmaCasa = (a, b) => !!a && !!b && a[0] === b[0] && a[1] === b[1];
const deGrupo = (it) => it.tipo === "grupo" || it.tipo === "juntar";
/** As peças e as casas de um cartão (um de grupo tem várias). */
const pecasDe = (it) => [it.piece, ...(deGrupo(it) ? (it.pecas || []).map((p) => p.piece || p.peca) : [])];
const casasDe = (it) => (it.tipo === "grupo" && it.footprint ? it.footprint : it.cell ? [it.cell] : []);
/** A lista do Montar depois de cliques que ela ainda não conhece (2026-12-22): a mesma, sem as peças clicadas, sem as casas de
 *  cada clique e, quando a peça lá ficou, sem as casas ao lado (a peça nova muda as contas delas: voltam com a lista a sério).
 *  Os outros cartões de grupo também esperam por ela. null quando não sobra nenhum cartão para mostrar. */
function avancar(m, acoes) {
  if (!m) return null;
  const pecas = new Set(acoes.flatMap((a) => pecasDe(a.it))), casas = new Set();
  let postas = 0;
  for (const a of acoes) {
    if (a.tipo === "encaixa") postas += a.it.tipo === "grupo" ? a.it.pecas.filter((p) => !p.colocada).length : a.it.tipo === "juntar" ? 0 : 1;
    for (const [l, c] of casasDe(a.it)) {
      for (const [dl, dc] of a.tipo === "nao" ? [[0, 0]] : [[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1]]) casas.add(`${l + dl},${c + dc}`);
    }
  }
  const itens = m.itens.filter((x) => !deGrupo(x) && !pecas.has(x.piece) && !(x.cell && casas.has(`${x.cell[0]},${x.cell[1]}`)));
  if (!itens.some((x) => x.tipo !== "guardar" || !soEncaixe())) return null;
  return { ...m, versao: -1, avanco: true, itens, total: Math.max(0, (m.total || 0) - acoes.length),
    progresso: { ...m.progresso, n: m.progresso.n + postas } };
}
/** O que o Montar mostra: a resposta real, a especulativa do único clique por mostrar, a lista de antes sem o que os cliques
 *  gastaram (``avancar``), ou nada (``S.aEspera``: não sobra nenhum cartão, ou uma gravação falhou). */
function aplicarMontar() {
  S.fila = S.fila.filter((a) => !coberta(a));
  const real = S.montarReal, abertas = S.fila;
  let vis = real, espera = false;
  if (abertas.length) {
    const a = abertas[0];
    if (abertas.length === 1 && a.estado !== "falhou" && a.espec && real && a.especBase === real.versao) vis = a.espec;
    else {
      const av = abertas.some((x) => x.estado === "falhou") ? null : avancar(real, abertas);
      if (av) vis = av; else espera = true;
    }
  }
  S.montar = vis; S.aEspera = espera;
  if (S.avanco && vis && !espera) {              // o cartão que o Tiago já foi buscar não muda debaixo dele
    if (vis.itens.some((x) => x.piece === S.avanco.piece && mesmaCasa(x.cell, S.avanco.cell))) S.pick = S.pick || S.avanco.piece;
    else { if (!S.pick || S.pick === S.avanco.piece) S.mudou = S.avanco; S.avanco = null; }
  }
}
function clicar(it, req, tipo, undo, after) {
  if (!it || !req) return null;
  if (S.fila.some((a) => a.it.piece === it.piece && a.estado !== "falhou")) return null;   // um toque duplo no mesmo cartão grava uma vez
  // um toque duplo (2 toques em < TOQUE_DUPLO_MS) é um clique: com o cartão seguinte já no ecrã, o 2.º toque cairia no
  // «Encaixa» dele (antes, sem querer, o «A gravar…» engolia-o); dois cliques de propósito levam mais do que isto
  const agora = performance.now();
  if (agora - S.ultimoCliqueT < TOQUE_DUPLO_MS) return null;
  S.ultimoCliqueT = agora;
  const a = { id: ++filaSeq, pid: pedidoId(), it, req, tipo, undo, after, estado: "espera", versao: null, tFeita: null,
    espec: null, especBase: null, erro: null, motivo: null, u: null };
  const real = S.montarReal;
  if (real && !S.fila.length && S.montar === real) {
    const ent = S.espec[especChave(req, real.versao)];
    if (ent && ent.montar && ent.versao === real.versao) { a.espec = ent.montar; a.especBase = real.versao; }
  }
  S.espec = {};
  S.fila.push(a);
  S.avanco = null; S.mudou = null;
  S.pick = null; S.modo = after || "cartao"; S.seguir = true;
  if (S.modo === "nao") S.naoAcao = a;
  aplicarMontar();
  if (a.espec && S.montar === a.espec) { sess.scan = a.espec.ultimo_scan; sess.saco = a.espec.saco; saveSess(); }
  drawProgress();
  renderMontar();
  $("#tab-montar").scrollTop = 0;
  drenar();
  return a;
}
/** Uma ação ainda não enviada sai da fila («Enganei-me» antes de gravar). */
function cancelarAcao(a) {
  if (!a || a.estado !== "espera") return;
  S.fila = S.fila.filter((x) => x !== a);
  if (S.naoAcao === a) { S.naoAcao = null; S.modo = "cartao"; S.pick = a.it.piece; }
  aplicarMontar(); renderMontar();
  toast(`Não gravado: ${quem(a.it)}.`);
}
function drenar() {
  if (filaP) return filaP;
  filaP = (async () => {
    await null;
    try {
      for (;;) {
        if (S.fila.some((x) => x.estado === "falhou")) break;
        const a = S.fila.find((x) => x.estado === "espera");
        if (!a) break;
        a.estado = "a_gravar";
        let r = null;
        try {
          r = await post(a.req.url, a.req.body, a.pid);
          writeFailed(r);
          a.estado = "feita"; a.tFeita = performance.now();
          a.versao = r && typeof r.versao === "number" ? r.versao : null;
          a.u = { item: a.it, ...a.undo(r) };
          S.undo = a.u; S.fixado = null;
          if (a.tipo === "nao" && a.motivo) await enviarMotivo(a.u, a.motivo);     // o motivo dado enquanto gravava
          if (S.modo === "cartao") toastUndo(a.u.msg);
        } catch (e) {
          a.estado = "falhou"; a.erro = e.message; a.rede = !!e.rede;
        }
        aplicarMontar();
        renderMontar();
        if (a.estado === "feita" && !S.fila.some((x) => x.estado === "espera")) afterWrite(r);   // uma recarga, depois da última
      }
    } finally { filaP = null; }
  })();
  return filaP;
}
function tentarDeNovo() {
  for (const a of S.fila) if (a.estado === "falhou") { a.estado = "espera"; a.erro = null; }
  aplicarMontar(); renderMontar(); drenar();
}
function esquecerFalhada() {
  const a = S.fila.find((x) => x.estado === "falhou");
  if (!a) return;
  S.fila = S.fila.filter((x) => x !== a);
  if (S.naoAcao === a) S.naoAcao = null;
  aplicarMontar(); renderMontar(); drenar();
  loadMontar();
}
/** O painel enquanto a lista mostrada ainda não conhece os cliques: «Registado», ou a ação que falhou e porquê. */
function renderEspera(T) {
  const f = S.fila.find((a) => a.estado === "falhou");
  S.compacto = true;                                // no telemóvel, a faixa (o mesmo lugar dos botões do cartão)
  const quemEl = (it, extra) => (deGrupo(it) ? h("p", { class: "num" }, `${quem(it)}${extra ? ` · ${extra}` : ""}`)
    : h("div", { class: "card-top" }, pieceImg(it, 120), h("div", { class: "who" },
    h("div", { class: "bag" }, it.lote !== null && it.lote !== undefined ? `Saco ${it.lote}` : "Peça sem saco"),
    h("div", { class: "num" }, `peça nº ${it.n_no_lote ?? "?"}${extra ? ` · ${extra}` : ""}`))));
  if (f) {
    const it = f.it;
    T.append(h("div", { class: "card espera falhou", "data-estado": "falhou", role: "alert" },
      h("div", { class: "card-head" }, h("span", { class: "kicker" }, "Não ficou gravado")),
      quemEl(it, null),
      h("p", { class: "erro-fila", id: "m-erro-fila" }, f.rede ? `${quem(it)}: ${f.erro}`
        : `${f.tipo === "nao" ? `«Não encaixa» de ${quem(it).toLowerCase()}` : quem(it)}: não ficou gravado. ${f.erro || ""}`),
      h("div", { class: "actions" },
        h("button", { class: "btn primary big", type: "button", id: "b-tentar", onclick: tentarDeNovo }, ico("undo-2"), "Tentar de novo"),
        h("button", { class: "btn big", type: "button", id: "b-esquecer", onclick: esquecerFalhada }, ico("x"), "Esquecer"))));
    return;
  }
  const ult = S.fila[S.fila.length - 1];
  if (!ult) return;
  const feito = ult.it.tipo === "juntar" ? (ult.tipo === "nao" ? "não encaixa" : "num só grupo") : ult.tipo === "nao" ? (isGuardar(ult.it) ? "não pertence aqui" : "não encaixa") : "no lugar";
  T.append(h("div", { class: "card espera", "data-estado": "registado", role: "status" },
    h("div", { class: "card-head" }, h("span", { class: "kicker" }, "Registado")),
    quemEl(ult.it, feito),
    h("div", { class: "actions" }, h("span", { class: "a-preparar" }, h("span", { class: "spin", "aria-hidden": "true" }), "A preparar a próxima peça…"))));
}
// ------------------------------------------------------------ 2026-12-01 (ponto A): o cartão seguinte calculado antes do clique
// Com um cartão aberto há ``ESPEC_ESPERA_MS`` (qualquer um menos os de grupo), o servidor calcula em fundo, só em memória, a
// fila do Montar depois de «Encaixa» (src/encaixe/especular.py; igual ao cálculo normal, tests/test_especular.py). No clique,
// se a versão do registo ainda é a mesma, a fila a sério aparece logo (``clicar``) e a gravação aproveita as contas; a recarga
// traz a mesma fila (o servidor guarda-a, frente B). 2026-12-22: só depois da espera (um clique rápido já tem o cartão
// seguinte por ``avancar``: contas que o clique ia deitar fora só atrasavam a gravação) e já não para «Não encaixa», em que a
// lista que cá está sem essa peça é quase sempre a mesma.
const ESPEC_URL = /^\/api\/(holes\/\d+\/\d+\/(confirmar|rejeitar)|confirm)$/;
const especSaco = () => (sess.saco !== null && sess.saco !== undefined ? sess.saco : null);
const especChave = (req, versao) => JSON.stringify([req.url, req.body, versao, especSaco()]);
const ESPEC_ESPERA_MS = 3000;
let especT = null;
function especular() {
  clearTimeout(especT);
  especT = setTimeout(especularJa, ESPEC_ESPERA_MS);
}
function especularJa() {
  const m = S.montar;
  // a fila especulativa (versao < 0) espera pela verdadeira, que chega com a recarga da escrita; com cliques por gravar a
  // versão vai mudar: nada a calcular ainda
  if (!m || !(m.versao >= 0) || (m.a_preparar && m.a_preparar.buracos) || S.busy || S.pendente || S.fila.length || S.aEspera
    || S.tab !== "montar" || S.modo !== "cartao" || S.vista === "grupos") return;
  const cur = current();
  if (!cur) return;
  for (const k of Object.keys(S.espec)) if (S.espec[k].versao !== m.versao) delete S.espec[k];
  for (const req of [cur.encaixa, cur.guardar]) {
    if (!req || !ESPEC_URL.test(req.url)) continue;
    const chave = especChave(req, m.versao);
    if (S.espec[chave]) continue;
    const ent = { versao: m.versao, montar: null };
    S.espec[chave] = ent;
    const pede = (n) => post("/api/especular", { url: req.url, body: req.body, saco: especSaco(), espera: 25 }).then((r) => {
      if (r.estado === "pronto" && r.versao === ent.versao && S.espec[chave] === ent) {
        ent.montar = r.montar;
        const next = queue(r.montar)[0];
        if (next && next.tipo !== "grupo") {
          ent.im = new Image();
          ent.im.fetchPriority = "low";
          ent.im.src = cardUrl(next);
        }
      }
      else if (r.estado === "a_calcular" && n > 0 && S.espec[chave] === ent) pede(n - 1);
      else if (S.espec[chave] === ent && r.estado !== "a_calcular") delete S.espec[chave];
    }).catch(() => { if (S.espec[chave] === ent) delete S.espec[chave]; });
    pede(2);
  }
}
function doEncaixa(it) {
  if (S._busy || !it || !it.encaixa) return;
  clicar(it, it.encaixa, "encaixa", () => ({ tipo: "encaixa", msg: `${quem(it)} no lugar.` }));
}
/** Cartão de rotação ambígua (D, 2026-12-01 tarde): encaixa na 2.ª orientação (sem especulação: só a do 1.º botão). */
function doEncaixaAlt(it) {
  if (S._busy || !it || !it.encaixa_alt) return;
  clicar(it, it.encaixa_alt, "encaixa", () => ({ tipo: "encaixa", msg: `${quem(it)} no lugar.` }));
}
function doGuardar(it) {
  // «Colocar aqui» (F1d; antes «Guardei à parte»): por dentro continua a ser position_known (posição conhecida)
  if (S._busy || !it || !it.guardar) return;
  clicar(it, it.guardar, "guardar", () => ({ tipo: "guardar", msg: `${quem(it)} no lugar, por confirmar.` }));
}
const rejeicoes = (r) => (r.escritos || []).filter((e) => ["twin_rejected", "hole_rejected", "pair_rejected"].includes(e.action))
  .map((e) => (e.action === "pair_rejected" ? { pair: e.pair, t: e.t } : { piece: e.piece, cell: e.cell, origin: e.origin, t: e.t }));
function doNao(it) {
  if (S._busy || !it || !it.nao_encaixa) return;
  // «Não pertence aqui» (cartão sem vizinha montada, F1d) não pergunta «Porquê?»: segue para o cartão seguinte
  const g = isGuardar(it);
  clicar(it, it.nao_encaixa, "nao", (r) => ({ tipo: "nao", rejeicoes: rejeicoes(r), motivo: null,
    msg: g ? `${quem(it)}: não pertence à ${lugarTxt(it.cell).toLowerCase()}.` : `${quem(it)}: não encaixa.` }), g ? "cartao" : "nao");
}
function enviarMotivo(u, k) {
  if (!u || !(u.rejeicoes || []).length) return Promise.resolve();
  u.motivo = k;
  return post("/api/confirm", { acao: "reject_reason", motivo: k, rejeicoes: u.rejeicoes }).catch((e) => toast(e.message, true));
}
async function doMotivo(k) {
  const a = S.naoAcao;
  outraAcao();
  if (a && a.u) await enviarMotivo(a.u, k);
  else if (a) a.motivo = k;                       // ainda a gravar: o motivo segue logo a seguir ao «Não encaixa»
  if (a) toast("Obrigado. Fica registado.");
  S.modo = "cartao"; S.naoAcao = null; renderMontar();
}
function doSaltar(it) {
  if (!it) return;
  outraAcao();
  sess.saltos[it.piece] = (sess.saltos[it.piece] || 0) + 1;
  saveSess();
  S.avanco = null; S.mudou = null;
  S.pick = null; S.modo = "cartao";
  porAcao(renderMontar);
}
// ------------------------------------------------------------ 2026-12-01 (ajustes da GUI, ponto 5): desfazer de vários passos
// ``S.hist`` é a pilha das ações desta sessão do browser (sessionStorage do separador: sobrevive a recarregar a página, não
// a fechar o separador; não é o registo inteiro). Cada ação desfazível empurra uma entrada ao fazer ``S.undo = {...}`` (o
// mesmo código de antes: ``S.undo`` passou a ser o topo da pilha); ``S.undo = null`` tira o topo. O desfazer manda SEMPRE
// os pedidos inversos que já existiam (``inversa``, ou o do tipo nas do Montar) ao servidor, um de cada vez; nunca escreve
// no registo por outro caminho. Uma entrada sem inverso (``razao``) fica na lista e trava o recuo para trás dela.
// Um recuo que falha a meio pára nesse passo: as entradas já desfeitas saíram da pilha, a que falhou fica no topo (com os
// pedidos dela já feitos contados em ``feitos``, para não os repetir), as anteriores ficam como estavam.
const HIST_KEY = "novo-historico", HIST_MAX = 200;
const histItem = (it) => (it ? { piece: it.piece, cell: it.cell, lote: it.lote, n_no_lote: it.n_no_lote, tipo: it.tipo, n_pecas: it.n_pecas } : undefined);
function histGuardar() {
  ssSet(HIST_KEY, S.hist.map((u) => ({ id: u.id, t: u.t, tipo: u.tipo, msg: u.msg, inversa: u.inversa, rejeicoes: u.rejeicoes,
    painel: u.painel, pecas: u.pecas, testar: u.testar, dg: u.dg, gid: u.gid, razao: u.razao, feitos: u.feitos, item: histItem(u.item) })));
  if (typeof drawHistBtn === "function") drawHistBtn();
}
S.hist = ssGet(HIST_KEY, []);
if (!Array.isArray(S.hist)) S.hist = [];
let histSeq = S.hist.reduce((a, u) => Math.max(a, u.id || 0), 0);
Object.defineProperty(S, "undo", {
  configurable: true, enumerable: true,
  get() { return S.hist.length ? S.hist[S.hist.length - 1] : null; },
  set(v) {
    if (v) {
      v.id = ++histSeq; v.t = v.t || new Date().toISOString();
      S.hist.push(v);
      if (S.hist.length > HIST_MAX) S.hist.splice(0, S.hist.length - HIST_MAX);
    } else S.hist.pop();
    histGuardar();
    if (typeof histRedesenhar === "function") histRedesenhar();
  },
});
/** Porque é que a entrada ``u`` não se desfaz (texto para o Tiago), ou null se se desfaz. */
function semInversa(u) {
  if (!u) return "Não há nada para desfazer.";
  if (u.razao) return u.razao;
  if (u.inversa) return null;
  if ((u.tipo === "encaixa" || u.tipo === "guardar") && u.item && u.item.piece) return null;
  if (u.tipo === "nao") return null;                      // sem rejeições escritas não há nada a repor: passa
  return "Esta ação não tem desfazer.";
}
/** Os pedidos inversos de ``u``, pela ordem (os de antes, F2). */
function pedidosInversos(u) {
  if (u.inversa) return [].concat(u.inversa);
  if (u.tipo === "encaixa") return [confirmReq({ acao: "unplace", piece: u.item.piece, desfaz: true })];
  if (u.tipo === "guardar") return [confirmReq({ acao: "position_clear", piece: u.item.piece, desfaz: true })];
  if (u.tipo === "nao" && (u.rejeicoes || []).length) return [confirmReq({ acao: "undo_reject", rejeicoes: u.rejeicoes })];
  return [];
}
/** Manda ao servidor os pedidos inversos de ``u`` que ainda faltam (``u.feitos``); lança no primeiro que falhe. */
async function desfazerUm(u) {
  const qs = pedidosInversos(u);
  let r = null;
  for (let i = u.feitos || 0; i < qs.length; i++) {
    r = await post(qs[i].url, qs[i].body);
    if (r && r.error) throw new Error(r.error);
    u.feitos = i + 1; histGuardar();
  }
  if (u.tipo === "relot") S.lots = null;              // F5 parte 2: a lupa lê os sacos de novo
  if (u.depois) { try { await u.depois(); } catch (e) { /* só redesenho: o pedido já foi feito */ } }
  return r;                                            // a resposta do último inverso (``versao``, frente B)
}
/** Depois de um recuo de vários passos (ou de entradas vindas de uma recarga, sem ``depois``): tudo o que pode ter mudado. */
async function refrescarTudo() {
  await afterWrite();
  if (S.grupos) await loadGrupos();
  if (typeof pecasMudou === "function") pecasMudou();
  if (S.testes && typeof loadTestes === "function") loadTestes().catch(() => {});
  if (S.modo === "painel") await refreshPainel();
  if (S.solta && typeof refreshSolta === "function") await refreshSolta();
  if (S.tab === "diagnostico" && typeof drawDg === "function") drawDg();
}
async function doUndo() {
  const u = S.undo;
  if (!u) return;
  // 2026-12-15: nunca em silêncio (o botão do aviso já desapareceu: o Tiago tem de saber que não desfez)
  if (S._busy || filaPorGravar().length) { toast("Espera um momento: ainda estou a gravar. Depois carrega outra vez em «Desfazer» (ou no histórico).", true); return; }   // frente B
  outraAcao();
  const nao = semInversa(u);
  if (nao) { toast(`Não dá para desfazer «${u.msg || "a última ação"}»: ${nao}`, true); return; }
  lockButtons(true);
  S.alvoAcao = true;
  S.pendente = "A desfazer…"; renderMontar();
  let r = null;
  try {
    r = await desfazerUm(u);
    S.undo = null; S.pendente = null;
    if (!u.painel) { S.modo = "cartao"; S.naoAcao = null; S.pick = u.item ? u.item.piece : null; S.avanco = null; S.mudou = null; }
    $$("#toast .undo-toast").forEach((x) => x.remove());
    renderMontar();
    toast(`Desfeito: ${u.item ? quem(u.item) : u.msg}`);
  } catch (e) { S.pendente = null; renderMontar(); toast(e.message, true); return; } finally { lockButtons(false); S.alvoAcao = false; }
  // frente B: os botões ficam livres já; a recarga (que traz o cartão desfeito, e a vista vai até ele) segue sem os prender
  S.seguir = !u.painel;
  await afterWrite(r);
  if (!u.depois) await refrescarTudo();            // veio de uma recarga da página: sem o redesenho próprio
  else if (u.painel) await refreshPainel();
}
/** «Voltar até aqui» (histórico): desfaz por ordem, da mais recente para trás, todas as entradas depois de ``id`` (null =
 * todas). Devolve ``{ok, feitas, total, erro?, passo?, msg?}``. Não começa se alguma delas não se desfaz. */
async function voltarAte(id) {
  const i0 = id === null ? 0 : S.hist.findIndex((u) => u.id === id) + 1;
  if (id !== null && i0 === 0) return { ok: false, feitas: 0, total: 0, erro: "Essa ação já não está no histórico." };
  const alvo = S.hist.slice(i0);
  const trava = alvo.find((u) => semInversa(u));
  if (trava) return { ok: false, feitas: 0, total: alvo.length, erro: `«${trava.msg || "uma ação"}» não se desfaz: ${semInversa(trava)}` };
  if (S._busy || filaPorGravar().length) return { ok: false, feitas: 0, total: alvo.length, erro: "Espera um momento: estou a gravar." };
  const total = alvo.length;
  let feitas = 0;
  lockButtons(true);
  S.alvoAcao = true;
  try {
    while (S.hist.length > i0) {
      const u = S.undo;
      S.histProg = `A desfazer ${feitas + 1} de ${total}…`; S.pendente = S.histProg;
      histRedesenhar(); renderMontar();
      try { await desfazerUm(u); } catch (e) {
        return { ok: false, feitas, total, passo: feitas + 1, msg: u.msg, erro: e.message };
      }
      S.undo = null;
      feitas++;
    }
    return { ok: true, feitas, total };
  } finally {
    S.histProg = null; S.pendente = null;
    $$("#toast .undo-toast").forEach((x) => x.remove());
    lockButtons(false); S.alvoAcao = false;
    renderMontar();
    await refrescarTudo().catch(() => {});
    histRedesenhar();
  }
}
/** O aviso com «Desfazer» de uma ação: o botão desfaz ESTA ação, e só enquanto for a última (senão diz porquê). */
function toastUndo(msg) {
  const alvo = S.undo;
  if (alvo && semInversa(alvo)) { toast(msg); return; }
  $$("#toast .undo-toast").forEach((x) => x.remove());          // só o aviso da última ação tem «Desfazer» (o resto está no histórico)
  const el = h("div", { class: "undo-toast" }, h("span", {}, msg),
    h("button", { type: "button", class: "linkish", onclick: () => {
      el.remove();
      if (alvo && S.undo !== alvo) { toast("Já fizeste outra coisa depois: abre o histórico para voltar atrás.", true); return; }
      doUndo();
    } }, ico("undo-2"), "Desfazer"));
  $("#toast").append(el);
  setTimeout(() => el.remove(), 9000);
}

// ------------------------------------------------------------ o histórico (botão ao lado da procura; ponto 5)
const horaTxt = (t) => { const d = new Date(t); return isNaN(d) ? "" : `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; };
const histAberto = () => !!$("#historico") && !$("#historico").hidden;
function drawHistBtn() {
  const b = $("#hist-btn");
  if (!b) return;
  const n = S.hist.length;
  b.dataset.n = String(n);
  const t = n ? `Histórico: ${plural(n, "ação", "ações")} nesta sessão` : "Histórico (ainda vazio)";
  b.setAttribute("aria-label", t); b.title = t;
}
function setHist(on) {
  const m = $("#historico");
  if (!m) return;
  if (on && menuAberto()) setMenu(false);
  if (!on) S.histConf = null;
  m.hidden = !on;
  $("#panel").classList.toggle("com-hist", on);
  $("#hist-btn").setAttribute("aria-expanded", on ? "true" : "false");
  if (on) { S.histRes = null; histRedesenhar(); }
}
/** A lista: da mais recente para a mais antiga, com a hora, as palavras da ação e «Voltar até aqui» (ou porque não). */
function histRedesenhar() {
  const L = $("#hist-lista");
  if (!L || !histAberto()) return;
  L.replaceChildren();
  if (S.histProg) L.append(h("p", { class: "ultimo", id: "hist-prog", "data-estado": "a_gravar" }, S.histProg));
  const R = S.histRes;
  if (R) {
    L.append(h("div", { class: "card hist-res" + (R.ok ? "" : " erro"), id: "hist-res", role: R.ok ? "status" : "alert" },
      h("p", {}, R.ok ? (R.feitas === 1 ? "Desfeita 1 ação." : `Desfeitas ${R.feitas} ações.`)
        : (R.passo ? `Parei no passo ${R.passo} de ${R.total} («${R.msg || "uma ação"}»): ${String(R.erro).replace(/\.$/, "")}. ` +
          (R.feitas ? `${plural(R.feitas, "ação mais recente ficou desfeita", "ações mais recentes ficaram desfeitas")}; ` : "") +
          "essa e as anteriores ficaram como estavam." : R.erro))));
  }
  const H = S.hist;
  if (!H.length) {
    L.append(h("p", { class: "small muted", id: "hist-vazio" }, "Ainda não fizeste nada nesta sessão que se possa desfazer."));
    return;
  }
  // trava[i] = a entrada mais antiga sem inverso entre i+1 e o topo (impede «Voltar até aqui» em i), ou null
  const trava = new Array(H.length + 1).fill(null);
  for (let i = H.length - 1; i >= 0; i--) trava[i] = semInversa(H[i]) ? H[i] : trava[i + 1];
  const ul = h("ol", { class: "hist-l", id: "hist-l" });
  const conf = S.histConf;
  const linha = (u, i) => {
    const posteriores = H.length - 1 - i;           // i = -1: o início da sessão (todas)
    const bloq = trava[i + 1];
    const li = h("li", { class: "hist-row" + (u && semInversa(u) ? " sem-inversa" : ""), "data-hist": u ? String(u.id) : "inicio" },
      h("span", { class: "hist-hora" }, u ? horaTxt(u.t) : ""),
      h("span", { class: "hist-txt" }, u ? (u.msg || "Ação sem descrição") : "Início da sessão (antes de tudo)"));
    if (u && semInversa(u)) li.append(h("span", { class: "small muted hist-nao" }, `Não se desfaz: ${semInversa(u)}`));
    if (posteriores > 0) {
      if (bloq) li.append(h("span", { class: "small muted hist-trava" }, `Não dá para voltar até aqui: «${bloq.msg || "uma ação"}», mais à frente, não se desfaz.`));
      else if (conf && conf.i === i) {
        li.append(h("div", { class: "card hist-conf", id: "hist-conf" },
          h("p", {}, `Desfazer ${plural(posteriores, "ação", "ações")}, da mais recente para trás?`),
          h("div", { class: "actions" },
            h("button", { type: "button", class: "btn primary", id: "hist-sim", disabled: S._busy || filaPorGravar().length > 0 || null, onclick: async () => {
              S.histConf = null;
              S.histRes = await voltarAte(u ? u.id : null);
              histRedesenhar();
            } }, ico("undo-2"), `Desfazer ${posteriores}`),
            h("button", { type: "button", class: "btn", id: "hist-nao", onclick: () => { S.histConf = null; histRedesenhar(); } }, "Cancelar"))));
      } else {
        li.append(h("button", { type: "button", class: "btn hist-voltar", "data-n": String(posteriores), disabled: S._busy || filaPorGravar().length > 0 || null,
          onclick: () => { S.histConf = { i }; S.histRes = null; histRedesenhar(); } }, ico("history"), "Voltar até aqui"));
      }
    } else if (u) li.append(h("span", { class: "small muted hist-ultima" }, "A última: Ctrl+Z desfaz esta"));
    return li;
  };
  for (let i = H.length - 1; i >= 0; i--) ul.append(linha(H[i], i));
  ul.append(linha(null, -1));
  L.append(ul);
}
function initHist() {
  const b = $("#hist-btn");
  if (!b) return;
  b.onclick = (e) => { e.stopPropagation(); setHist(!histAberto()); };
  $("#hist-fechar").onclick = () => setHist(false);
  drawHistBtn();
}

// ------------------------------------------------------------ F2: painel do lugar tocado (ESPEC §4.4, §4.5)
// Tocar no tabuleiro abre: a peça (colocada ou «por confirmar»), o lugar vazio, ou o lugar marcado por ti (cheio sem
// peça digitalizada). As ações guardam o pedido inverso em S.undo (desfazer de um nível, faixa no topo e Ctrl+Z).
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
function dataCurta(t) {
  if (!t) return null;
  const d = new Date(t);
  return isNaN(d) ? null : `${d.getDate()} ${MESES[d.getMonth()]}`;
}
function bordaTxt(l, c) {
  const v = l === 1 ? "de cima" : (l === S.rows ? "de baixo" : null);
  const hz = c === 1 ? "esquerda" : (c === S.cols ? "direita" : null);
  if (v && hz) return `no canto ${v}, à ${hz}`;
  if (v) return `na borda ${v}`;
  if (hz) return `na borda da ${hz}`;
  return null;
}
const lugarLongo = (cell) => { const b = bordaTxt(cell[0], cell[1]); return lugarTxt(cell) + (b ? `, ${b}` : ""); };
/** Imagem de peça no lightbox, com o ajuste de cor (só as imagens de peça; a folha e a arte ficam como são). */
// F6 passo 1: copiar / guardar a imagem de uma peça (png_core.js, o mesmo da antiga; sem Clipboard só «Guardar»)
const PNG_OPTS_NOVO = { copiar: "Copiar imagem", guardar: "Guardar imagem", rotulo: () => "Imagem da peça", copiada: () => "Imagem copiada.",
  soGuardar: true, na: "Copiar só funciona neste computador (localhost) ou em https: usa «Guardar imagem»." };
/** Os botões de «Mais opções» de um painel de peça: «Copiar imagem» (só com Clipboard) e «Guardar imagem». */
function pngBotoes(pid, pose, prefixo) {
  return [canCopyPng() ? h("button", { class: "btn", type: "button", id: `${prefixo}-copiar`, onclick: () => copyPng(pid, pose, PNG_OPTS_NOVO) }, ico("copy"), "Copiar imagem") : null,
    h("button", { class: "btn", type: "button", id: `${prefixo}-guardar`, onclick: () => savePng(pid, pose) }, ico("download"), "Guardar imagem")];
}
function lightboxPeca(src, cap) { lightbox(src, cap); $("#lb-img").classList.add("peca-img"); }
function lightboxFolha(src, cap) { lightbox(src, cap); $("#lb-img").classList.remove("peca-img"); }

/** ``deCartao`` (F2e): a peça do cartão de onde veio «Ver lugar»; o painel mostra essa sugestão ao lado da arte.
 *  ``deDiag`` (2026-12-08): ``{sec}``, aberto por «Ver no tabuleiro» do Diagnóstico: o painel mostra «Voltar às
 *  suspeitas» bem à vista e, depois de responder à suspeita, volta lá sozinho se ainda houver outras. */
async function openPainel(l, c, deCartao = null, dePecas = false, deDiag = null) {
  if (S.pose) posFechar();                                           // F5: outro lugar abandona o ajuste da posição
  if (S.tab !== "montar") showTab("montar");
  closeLupa();
  if (S.solta && S.solta.onde === "montar") S.solta = null;
  if (S.vista !== "pecas") { S.vista = "pecas"; drawVistaSw(); drawGrupos(); }
  S.modo = "painel"; S.porMao = null;
  S.painel = { cell: [l, c], d: null, erro: null, seq: (S.painel ? S.painel.seq : 0) + 1, report: null, deCartao, dePecas, deDiag };
  renderMontar();
  await refreshPainel();
}
async function refreshPainel() {
  const P = S.painel;
  if (!P) return;
  const seq = ++P.seq;
  // 2026-12-15: a lista das suspeitas pede-se ao mesmo tempo e o painel espera por ela até SUSP_ESPERA_MS: o bloco da
  // suspeita entra por cima das imagens e dos botões e, chegado depois, empurrava-os debaixo do rato
  const susp = P.d ? null : suspLista();
  try {
    const d = await api(`/api/cell/${P.cell[0]}/${P.cell[1]}`);
    if (S.painel !== P || P.seq !== seq) return;
    P.d = d; P.erro = null;
  } catch (e) { if (S.painel === P) P.erro = e.message; }
  if (susp && P.d) {
    const items = await Promise.race([susp, new Promise((r) => setTimeout(() => r(null), SUSP_ESPERA_MS))]);
    if (S.painel !== P || P.seq !== seq) return;
    const pid = P.d.peca && P.d.peca.id;
    if (items && pid) P.susp = items.find((x) => x.piece === pid) || null;
  }
  if (S.modo === "painel" && S.painel === P) renderMontar();
  suspDoPainel(P);
}
const SUSP_ESPERA_MS = 800;
const suspLista = () => api("/api/suspeitas").then((r) => r.items || []).catch(() => null);
/** 2026-12-06: a suspeita da peça deste lugar (GET /api/suspeitas, em cache no servidor), sem atrasar o painel; o
 *  painel mostra-a com «Está como A / B» e «Ajustar à mão» (suspBloco de diagnostico.js). */
async function suspDoPainel(P) {
  const pid = P.d && P.d.peca && P.d.peca.id;
  let it = null;
  if (pid) {
    try { it = ((await api("/api/suspeitas")).items || []).find((x) => x.piece === pid) || null; } catch (e) { return; }
  }
  if (S.painel !== P) return;
  if (JSON.stringify(it) === JSON.stringify(P.susp || null)) return;
  P.susp = it;
  if (S.modo === "painel" && S.painel === P) renderMontar();
}
/** A entrada da fila que o painel aberto por «Ver lugar» mostra (a mesma peça, ainda neste lugar), ou null. */
function cartaoDoPainel(P) {
  if (!P || !P.deCartao) return null;
  return queue().find((it) => it.piece === P.deCartao && it.cell && P.d && it.cell[0] === P.d.cell[0] && it.cell[1] === P.d.cell[1])
    || (P.d ? null : queue().find((it) => it.piece === P.deCartao && it.cell && it.cell[0] === P.cell[0] && it.cell[1] === P.cell[1])) || null;
}
function painelKind(d) {
  if (d.estado === "colocada" && d.peca) return "peca";
  if ((d.conhecidas || []).length) return "por_confirmar";
  if (d.estado === "ocupada_legado" && d.pista) return "marcado";
  return "vazio";
}
/** 2026-12-21 (pedido do Tiago): o botão de voltar de um painel fica no topo e preso lá ao descer (no telemóvel estava só
 *  no fim do painel). */
function barraVoltar(id, txt, onclick, icone = "arrow-left") {
  return h("div", { class: "barra-voltar" }, h("button", { class: "btn", type: "button", id, onclick }, ico(icone), txt));
}
function voltarFila() { S.modo = "cartao"; S.painel = null; S.porMao = null; renderMontar(); }
/** Fecha o painel e volta à secção do Diagnóstico de onde veio (``S.painel.deDiag``). */
function voltarDiag() {
  const sec = (S.painel && S.painel.deDiag && S.painel.deDiag.sec) || "suspeitas";
  voltarFila();
  if (S.undo && S.undo.painel) S.undo.dg = true;          // a faixa «Desfazer» segue para o Diagnóstico
  abrirDiag(sec);
}
/** Depois de responder à suspeita de ``pid`` num painel aberto pelo Diagnóstico: volta lá se ainda houver outras. */
async function depoisSuspeita(P, pid) {
  if (!P || !P.deDiag) return;
  let n = 0;
  try { n = ((await api("/api/suspeitas")).items || []).filter((x) => !x.report_aberto && x.piece !== pid).length; } catch (e) { return; }
  if (n && S.painel === P && S.modo === "painel") voltarDiag();
}
function renderPainel(T) {
  const P = S.painel, d = P.d;
  if (P.deDiag) T.append(h("button", { class: "btn primary volta-diag", type: "button", id: "p-volta-diag", onclick: () => voltarDiag() },
    ico("arrow-left"), P.deDiag.sec === "suspeitas" ? "Voltar às suspeitas" : "Voltar ao diagnóstico"));
  const box = h("div", { class: "card painel painel-anim", id: "painel" });
  T.append(box);
  if (d && !P.animado) { P.animado = true; box.classList.add("entra"); }          // F2e: a entrada anima-se uma vez por lugar
  // F3: aberto a partir de «Peças», volta lá (com o filtro e o scroll de antes); do Diagnóstico, o botão de cima já volta
  if (!P.deDiag) box.append(barraVoltar("p-voltar", P.dePecas ? "Voltar às peças" : (cartaoDoPainel(P) ? "Voltar ao cartão" : "Voltar à fila"),
    P.dePecas ? () => { voltarFila(); showTab("pecas"); } : voltarFila));
  if (P.erro && !d) {
    box.dataset.kind = "erro";
    box.append(h("strong", {}, "Não consegui ler este lugar."), h("p", { class: "small muted" }, P.erro));
  } else if (!d) {
    box.dataset.kind = "a_carregar";
    box.append(h("strong", {}, "A carregar…"));
  } else {
    const kind = painelKind(d);
    box.dataset.kind = kind;
    if (kind === "peca" || kind === "por_confirmar") painelPeca(box, d, kind);
    else painelVazio(box, d, kind);
  }
  // F5 parte 2: os números deste lugar (e da peça) ficam no Diagnóstico
  if (d) box.append(h("div", { class: "links" }, h("button", { class: "linkish", type: "button", id: "p-numeros", onclick: () => abrirDiag("numeros", { cell: d.cell }) }, ico("stethoscope"), "Ver números")));
}
/** Uma ação de um painel: «A gravar…», depois a faixa «Desfazer» com o pedido inverso; o painel recarrega o lugar. */
async function actPainel(req, pend, undo) {
  if (S._busy) return;
  if (filaPorGravar().length) await drenar();          // frente B: os cliques do cartão primeiro, pela ordem
  lockButtons(true);
  S.pendente = pend; renderMontar();
  try {
    const r = await post(req.url, req.body);
    writeFailed(r);
    S.undo = { painel: true, ...undo(r) }; S.fixado = null;
    S.pendente = null; renderMontar();
    $("#tab-montar").scrollTop = 0;
    toastUndo(S.undo.msg);
  } catch (e) { S.pendente = null; renderMontar(); toast(e.message, true); return false; } finally { lockButtons(false); }
  // 2026-12-15: os botões (e o «Desfazer» do aviso) ficam livres logo que a escrita acaba, como em ``act``; antes ficavam
  // presos durante a recarga (5–10 s com o servidor ocupado) e o «Desfazer» carregado nesse tempo perdia-se em silêncio
  await afterWrite();
  await refreshPainel();
  return true;
}
const confirmReq = (body) => ({ url: "/api/confirm", body });
function painelPeca(box, d, kind) {
  const pc = kind === "peca" ? d.peca : d.conhecidas[0];
  const cell = d.cell, nome = nomePeca(pc);
  const sec = kind === "peca" && pc.seccao_id ? d.secao : null;
  box.append(h("span", { class: "kicker" }, kind === "peca" ? "Peça no lugar" : "Peça por confirmar"),
    ...(pc.lote !== null && pc.lote !== undefined
      ? [h("div", { class: "bag" }, `Saco ${pc.lote}`), h("div", { class: "num" }, `nº ${pc.n_no_lote ?? "?"}`)]
      : [h("div", { class: "bag" }, "Peça do legado")]),   // ESPEC §6: nunca o código interno P####
    h("div", { class: "where", id: "p-lugar" }, lugarLongo(cell)));
  let est, key;
  if (kind === "por_confirmar") { est = "Por confirmar · ainda sem peças ao lado"; key = "por_confirmar"; }
  else if (sec) { est = `Veio do grupo (${plural(sec.n, "peça", "peças")})`; key = "grupo"; }
  else { const dt = dataCurta(d.posta_em); est = dt ? `No lugar · posta por ti a ${dt}` : "No lugar"; key = "no_lugar"; }
  box.append(h("div", { class: "estado", id: "p-estado", "data-estado": key }, est));
  const su = kind === "peca" && S.painel && S.painel.susp && S.painel.susp.piece === pc.id ? S.painel.susp : null;
  if (su) box.append(h("div", { class: "susp-painel", id: "p-susp" }, h("span", { class: "kicker" }, "Suspeita"),
    suspBloco(su, { act: S.painel.deDiag ? async (req, pend, undo) => { const P = S.painel; if (await actPainel(req, pend, undo)) await depoisSuspeita(P, su.piece); } : actPainel,
      ajustar: (pid) => abrirPosicao(pid),
      recorte: (pid) => abrirRecorte(pid, { tipo: "painel", foco: "#p-recorte" }) })));
  const folha = pc.scan_id ? h("button", { type: "button", class: "folha-btn", id: "p-folha", "aria-label": "Ampliar a folha que digitalizaste",
    onclick: () => lightboxFolha(`/api/sheets/${pc.scan_id}.jpg?highlight=${pc.id}&max=1400&v=${pv(pc.id)}`,
      `Folha do saco ${pc.lote ?? "—"}: a peça nº ${pc.n_no_lote ?? "?"} está marcada a âmbar`) },
    h("img", { src: `/api/sheets/${pc.scan_id}.jpg?highlight=${pc.id}&max=700&v=${pv(pc.id)}`, alt: "", "data-pv": pc.id }),
    h("span", {}, "Na folha que digitalizaste (toca para ampliar)")) : null;
  box.append(h("div", { class: "painel-imgs" },
    h("button", { type: "button", class: "pimg", id: "p-peca", "aria-label": "Ampliar a peça",
      onclick: () => lightboxPeca(`/api/pieces/${pc.id}.png?pose=board&size=700&v=${pv(pc.id)}`, nome) },
    h("img", { src: `/api/pieces/${pc.id}.png?pose=board&size=240&v=${pv(pc.id)}`, alt: nome, "data-pv": pc.id })), folha));
  const col = h("div", { class: "btn-col" });
  if (sec) {
    col.append(h("button", { class: "btn", type: "button", id: "p-tirar", onclick: () => actPainel(
      confirmReq({ acao: "unanchor", section: sec.id }), `A tirar o grupo de ${plural(sec.n, "peça", "peças")}…`,
      // 2026-11-29 (Q10 a invertida): o grupo sai do tabuleiro e volta à lista dos grupos soltos
      () => ({ tipo: "tirar_grupo", msg: `Grupo de ${plural(sec.n, "peça", "peças")} tirado do lugar: voltou à lista dos grupos soltos.`, depois: loadGrupos,
        inversa: confirmReq({ acao: "anchor", section: sec.id,
        cell: [sec.anchor.l0, sec.anchor.c0], rot: sec.anchor.rot || 0, mirror: !!sec.anchor.mirror, desfaz: true }) })) },   // M3: repõe a meta da âncora
    ico("arrow-up-from-line"), `Tirar o grupo inteiro do lugar (${plural(sec.n, "peça", "peças")})`));
  } else if (kind === "por_confirmar") {
    // sem «desfaz»: tirar é neutro (P7b); o desfazer põe-na outra vez «por confirmar» no mesmo lugar e rotação
    col.append(h("button", { class: "btn", type: "button", id: "p-tirar", onclick: () => actPainel(
      confirmReq({ acao: "position_clear", piece: pc.id }), `A tirar ${nome.toLowerCase()}…`,
      () => ({ tipo: "tirar", msg: `${nome} tirada do lugar.`, inversa: confirmReq({ acao: "position_known", piece: pc.id, cell,
        origin: "manual", theta_deg: pc.theta_deg }) })) }, ico("arrow-up-from-line"), "Tirar do lugar"));
  } else {
    // «Tirar do lugar»: neutro (P7b); numa peça de par também limpa a outra «por confirmar» que veio desta colocação (c)
    col.append(h("button", { class: "btn", type: "button", id: "p-tirar", onclick: () => actPainel(
      confirmReq({ acao: "unplace", piece: pc.id, tirar: true }), `A tirar ${nome.toLowerCase()}…`,
      () => ({ tipo: "tirar", msg: `${nome} tirada do lugar.`, inversa: confirmReq({ acao: "place", piece: pc.id, cell,
        origin: "manual", theta_deg: pc.theta_deg, reposicao: true }) })) }, ico("arrow-up-from-line"), "Tirar do lugar"));
    // 2026-12-01 tarde (R0038, ponto B): no lugar certo mas rodada → 90° / 180° / 270° com pré-visualização, desfazível
    if (pc.theta_deg !== null && pc.theta_deg !== undefined) {
      col.append(h("button", { class: "btn", type: "button", id: "p-rodada", "aria-expanded": S.painel && S.painel.rodar ? "true" : "false",
        onclick: () => { if (!S.painel) return; S.painel.rodar = S.painel.rodar ? null : { g: null }; renderMontar(); } },
      ico("rotate-cw"), "Está no lugar certo, mas rodada"));
      if (S.painel && S.painel.rodar) col.append(rodarEl(pc, nome));
    }
  }
  col.append(h("button", { class: "btn", type: "button", id: "p-recorte", onclick: () => abrirRecorte(pc.id, { tipo: "painel", foco: "#p-recorte" }) },
    ico("scissors"), "Corrigir recorte"));
  box.append(col);
  reportBlock(box, d, pc);
  // F5 (P8): a pose manual fica em «Mais opções», só numa peça colocada
  // (aberto ou fechado fica entre redesenhos do painel: uma recarga por SSE não o fecha debaixo do dedo)
  // F5 parte 2: «Mudar de saco» (saco.js), na peça no lugar e na peça por confirmar; não nas peças do legado
  const P0 = S.painel;
  const saco = sacoBloco(pc, P0, renderMontar, actPainel);
  const redig = P0 ? redigBloco(pc, P0, renderMontar, actPainel) : null;   // 2026-12-03: «Digitalizei esta peça de novo»
  // F6: copiar / guardar a imagem da peça (para o toque; no rato também pelo botão direito na miniatura)
  box.append(lembrarMais(h("details", { class: "mais", id: "p-mais", open: (P0 && (P0.mais || P0.saco || P0.redig)) ? true : null },
    h("summary", {}, "Mais opções"),
    kind === "peca" ? h("button", { class: "btn", type: "button", id: "p-ajustar", onclick: () => abrirPosicao(pc.id) }, ico("rotate-cw"), "Ajustar posição") : null,
    ...pngBotoes(pc.id, "board", "p"), saco, redig), P0 || {}));
}
/** «Está no lugar certo, mas rodada» (R0038): as 3 rotações com a peça já rodada (pré-visualização) e «Rodar assim». */
const RODAR_OPCOES = [[90, "90° para a direita"], [180, "Meia volta (180°)"], [270, "90° para a esquerda"]];
function rodarEl(pc, nome) {
  const R = S.painel.rodar;
  const th = Number(pc.theta_deg);
  const img = (t, alt) => h("img", { src: `/api/pieces/${pc.id}.png?theta=${t.toFixed(2)}&size=160&v=${pv(pc.id)}`, alt, "data-pv": pc.id });
  const ops = h("div", { class: "rodar-ops", role: "radiogroup", "aria-label": "Como está a peça na mesa" });
  for (const [g, txt] of RODAR_OPCOES) {
    ops.append(h("button", { type: "button", class: "rodar-op" + (R.g === g ? " sel" : ""), id: `p-rodar-${g}`, role: "radio",
      "aria-checked": R.g === g ? "true" : "false", onclick: () => { R.g = g; renderMontar(); } }, img(th + g, `${nome} rodada ${txt}`),
    h("span", {}, txt)));
  }
  return h("div", { class: "rodar", id: "p-rodar" },
    h("p", { class: "small" }, "Como está a peça na mesa? Escolhe a imagem igual à peça que tens no lugar."),
    h("div", { class: "rodar-agora" }, img(th, `${nome} como o programa a tem agora`), h("span", { class: "small muted" }, "Agora no programa")),
    ops,
    h("div", { class: "actions" },
      h("button", { class: "btn primary", type: "button", id: "p-rodar-ok", disabled: R.g === null ? true : null, onclick: () => {
        const g = R.g;
        if (g === null) return;
        S.painel.rodar = null;
        actPainel(confirmReq({ acao: "rodar", piece: pc.id, graus: g }), `A rodar ${nome.toLowerCase()}…`,
          (r) => ({ tipo: "rodar", msg: `${nome} rodada no lugar: as sugestões à volta foram refeitas.`, inversa: r.inversa }));
      } }, ico("rotate-cw"), "Rodar assim"),
      h("button", { class: "btn", type: "button", id: "p-rodar-cancelar", onclick: () => { S.painel.rodar = null; renderMontar(); } }, "Cancelar")));
}
const REPORT_TIPOS = [["mal_lida", "O recorte está mal"], ["mal_colocada", "Está no lugar errado"], ["nao_encaixa", "Não encaixa"],
  ["outro", "Outra coisa"]];
/** ``ctx`` (F3): o painel dono do formulário (``P``), como redesenhá-lo e recarregá-lo; por omissão o painel do lugar. */
function reportBlock(box, d, pc, ctx = null) {
  const C = ctx || { P: S.painel, render: renderMontar, refresh: refreshPainel, vista: "novo/painel" };
  const P = C.P;
  // 2026-12-01 (ponto 4): cada report aberto fecha-se ou elimina-se aqui, pelo mesmo pedido do Diagnóstico › Problemas
  // reportados (POST /api/report/{id}/estado, reports.set_state) e com o mesmo inverso no «Desfazer» (reopen / restore)
  const act = C.act || actPainel;
  for (const r of d.reports_abertos || []) {
    const t = (REPORT_TIPOS.find((x) => x[0] === r.tipo) || [null, "algo"])[1];
    const estado = (acao, inv, palavra) => act({ url: `/api/report/${r.id}/estado`, body: { acao, nota: "no painel da peça" } }, "A gravar…",
      () => ({ tipo: "report", msg: `Problema reportado ${palavra}: ${t.toLowerCase()}.`,
        inversa: { url: `/api/report/${r.id}/estado`, body: { acao: inv, nota: "desfeito na GUI" } } }));
    box.append(h("div", { class: "p-reportado-linha", "data-report": r.id },
      h("p", { class: "small muted p-reportado" }, `Já reportaste: ${t.toLowerCase()}${r.texto ? ` («${r.texto}»)` : ""}.`),
      h("div", { class: "actions p-report-acoes" },
        h("button", { class: "btn", type: "button", "data-acao": "close", onclick: () => estado("close", "reopen", "fechado") }, ico("check"), "Fechar"),
        h("button", { class: "btn", type: "button", "data-acao": "delete", onclick: () => estado("delete", "restore", "eliminado") }, ico("x"), "Eliminar"))));
  }
  if (!P.report) {
    const tem = (d.reports_abertos || []).length > 0;
    box.append(h("div", { class: "btn-col" }, h("button", { class: "btn" + (tem ? " tem-report" : ""), type: "button", id: "p-errado",
      title: tem ? "Tem um report aberto" : null, "aria-label": tem ? "Algo está errado (tem um report aberto)" : null,
      onclick: () => { P.report = { tipo: null }; C.render(); } }, ico("flag"), "Algo está errado")));
    return;
  }
  const rb = h("div", { class: "report-box", id: "p-report" }, h("strong", {}, "O que está errado?"));
  const tipos = h("div", { class: "tipos" });
  for (const [k, t] of REPORT_TIPOS) tipos.append(h("button", { class: "btn" + (P.report.tipo === k ? " on" : ""), type: "button", "data-tipo": k,
    onclick: () => { P.report.tipo = k; $$("#p-report .tipos .btn").forEach((b) => b.classList.toggle("on", b.dataset.tipo === k)); } }, t));
  const txt = reportTexto(P.report, { id: "p-report-txt" });
  rb.append(tipos, txt, h("div", { class: "actions" },
    // 2026-12-15 (R0040/R0041): «Enviar» fica desligado enquanto o pedido corre (um redesenho do painel pelo meio
    // também o mostra desligado); o servidor junta um repetido ao report aberto (``duplicado``)
    h("button", { class: "btn primary", type: "button", id: "p-report-enviar", disabled: P.report.enviando ? true : null, onclick: async (ev) => {
      if (P.report.enviando) return;
      if (!P.report.tipo) { toast("Escolhe o que está errado."); return; }
      const R = P.report; R.enviando = true; R.texto = txt.value || "";
      ev.currentTarget.disabled = true; ev.currentTarget.textContent = "A enviar…";
      try {
        const r = await post("/api/report", { piece: pc ? pc.id : null, cell: d.cell, tipo: R.tipo, texto: R.texto, vista: C.vista });
        if (P.report === R) P.report = null;
        toast(r && r.duplicado ? "Já estava reportado: juntei ao report aberto." : "Obrigado. Fica registado."); await C.refresh();
      } catch (e) { R.enviando = false; toast(e.message, true); C.render(); }
    } }, P.report.enviando ? "A enviar…" : "Enviar"),
    h("button", { class: "btn", type: "button", onclick: () => { P.report = null; C.render(); } }, "Cancelar")));
  box.append(rb);
}
function painelVazio(box, d, kind) {
  const [l, c] = d.cell;
  box.append(h("span", { class: "kicker" }, kind === "marcado" ? "Lugar marcado por ti" : "Lugar vazio"), h("h3", { id: "p-lugar" }, lugarLongo(d.cell)));
  if (kind === "marcado") box.append(h("p", { class: "estado", id: "p-estado", "data-estado": "marcado" }, "Marcaste este lugar como montado, mas a peça ainda não foi digitalizada."));
  else if (d.estado === "ocupada_legado") box.append(h("p", { class: "small muted", id: "p-foto" }, "Na foto do tabuleiro parece cheio: por confirmar."));
  const arte = h("div", { class: "arte-box" }, h("img", { id: "p-arte", src: `/api/cell/${l}/${c}/zoom.jpg?side=art&dpi=150&v=${S.ver}${S.dv || ""}`, alt: "" }),
    h("span", {}, "A arte da caixa neste sítio, com o que fica à volta"));
  // F2e: vindo de «Ver lugar», a sugestão do cartão fica ao lado da arte (os mesmos botões do cartão)
  const doCartao = cartaoDoPainel(S.painel);
  if (doCartao) {
    const g = isGuardar(doCartao);
    box.append(h("div", { class: "painel-lado" }, arte, h("div", { class: "sug-cartao", id: "p-cartao" },
      pieceImg(doCartao, 96),
      h("div", { class: "bag" }, doCartao.lote !== null && doCartao.lote !== undefined ? `Saco ${doCartao.lote}` : "Peça sem saco"),
      h("div", { class: "num" }, `nº ${doCartao.n_no_lote ?? "?"}`),
      g ? h("button", { class: "btn primary", type: "button", id: "b-guardar", onclick: () => doGuardar(doCartao) }, ico("map-pin"), "Colocar aqui")
        : h("button", { class: "btn primary", type: "button", id: "b-encaixa", onclick: () => doEncaixa(doCartao) }, ico("check"), "Encaixa"),
      h("span", { class: "encaixe-slot", "data-encaixe-slot": doCartao.piece, "data-nome": quem(doCartao) }))));
  } else box.append(arte);
  const sug = h("div", { class: "sugestao", id: "p-sugestao" });
  const inQ = queue().filter((it) => it.cell && it.cell[0] === l && it.cell[1] === c && it !== doCartao);
  if (inQ.length) {
    for (const it of inQ) {
      const g = isGuardar(it);
      sug.append(h("p", {}, `O programa acha que pode ser: ${quem(it)}`),
        h("div", { class: "conf", "data-conf": it.confianca }, bars(passes(it)), h("span", {}, g ? "a confirmar por ti" : CONF_TXT[it.confianca])),
        h("div", { class: "actions" }, g
          ? h("button", { class: "btn primary", type: "button", onclick: () => doGuardar(it) }, ico("map-pin"), "Colocar aqui")
          : h("button", { class: "btn primary", type: "button", onclick: () => doEncaixa(it) }, ico("check"), "Encaixa"),
          h("span", { class: "encaixe-slot", "data-encaixe-slot": it.piece, "data-nome": quem(it) })));
    }
  } else if (doCartao) {
    sug.hidden = true;
  } else if ((d.propostas || []).length) {
    for (const e of d.propostas) sug.append(h("p", {}, `O programa acha que pode ser: ${nomePeca(e)} (a confirmar por ti).`));
  } else if (!d.ausente_provavel) sug.append(h("p", { class: "muted" }, "Sem sugestão por agora."));
  // ronda 2026-12-01 (A3): nenhuma peça digitalizada encaixa bem aqui; com a peça certa no índice isto quase nunca acontece
  if (d.ausente_provavel) sug.append(h("p", { id: "p-ausente" }, "A peça deste lugar provavelmente ainda não foi digitalizada."));
  // 2026-12-03 (C): lugar em pausa (recusas repetidas sem peça nova ao lado): só este lugar deixa de dar cartão
  if (d.lugar_em_pausa) sug.append(h("p", { id: "p-pausa-lugar", class: "small muted" },
    `Lugar em pausa: ${d.lugar_em_pausa.recusas} recusas desde a última peça ao lado. Volta a dar sugestões quando ganhar uma peça ao lado ou quando houver peças novas.`));
  box.append(sug);
  if (kind !== "marcado") box.append(encaixeBloco(d.cell));           // F6: as candidatas do molde, com «Ver encaixe»
  const col = h("div", { class: "btn-col" });
  if (kind === "marcado") {
    col.append(h("button", { class: "btn primary", type: "button", id: "p-por", onclick: () => startPorMao(d) }, ico("plus"), "Pôr a peça digitalizada aqui"),
      h("button", { class: "btn", type: "button", id: "p-vazio", onclick: () => actPainel(confirmReq({ acao: "cell_empty", cell: d.cell }),
        "A gravar…", () => ({ tipo: "vazio", msg: `${lugarTxt(d.cell)}: afinal está vazio.`, inversa: confirmReq({ acao: "cell_full", cell: d.cell }) })) },
      ico("x"), "Afinal está vazio"));
  } else {
    col.append(h("button", { class: "btn primary", type: "button", id: "p-por", onclick: () => startPorMao(d) }, ico("plus"), "Pôr uma peça aqui"),
      h("button", { class: "btn", type: "button", id: "p-cheio", onclick: () => actPainel(confirmReq({ acao: "cell_full", cell: d.cell }),
        "A gravar…", () => ({ tipo: "cheio", msg: `${lugarTxt(d.cell)}: marcado como montado.`, inversa: confirmReq({ acao: "cell_empty", cell: d.cell }) })) },
      ico("square-dashed"), "Já tem peça, mas não a digitalizei"));
  }
  box.append(col);
}

// ------------------------------------------------------------ F2: «Pôr uma peça à mão» (ESPEC §4.6, §8.7 P10b)
// Passo 1: saco e nº (ou a grelha das soltas do saco); passo 2: a peça no lugar, «Rodar», 3 verificações que não
// bloqueiam. Grava `por_mao`: `place` com uma vizinha montada, senão fica «por confirmar» (decisão g, 2026-11-14).
// 2026-12-09 (o Tiago: «se sei a posição e o saco da peça, porque não a posso pôr a partir de Peças?»): «Pôr no
// tabuleiro» no painel da peça solta leva ao Montar com uma faixa «Toca no lugar onde vai…»; o toque num lugar vazio
// abre «Pôr uma peça à mão» desse lugar já com a peça escolhida (passo 2: Rodar, as 3 verificações e «Pôr aqui»).
function porLugarInicio(pc) {
  S.porLugar = { piece: pc.id, lote: pc.lote, n: pc.n_no_lote, nome: nomePeca(pc) };
  S.solta = null;
  if (S.modo === "solta") S.modo = "cartao";
  showTab("montar");
  renderMontar();
  drawPorLugarBar();
}
function porLugarCancelar() { S.porLugar = null; drawPorLugarBar(); }
function drawPorLugarBar() {
  const old = $("#porlugar-bar");
  if (old) old.remove();
  const L = S.porLugar;
  if (!L) return;
  $("#board-wrap").append(h("div", { class: "encaixe-bar porlugar-bar", id: "porlugar-bar", role: "status" },
    h("div", { class: "encaixe-l1" }, h("span", {}, h("b", {}, "Toca no lugar "), `onde vai ${L.nome.replace(/^Saco/, "o saco")}.`),
      h("button", { class: "btn", type: "button", id: "porlugar-cancelar", onclick: porLugarCancelar }, ico("x"), "Cancelar"))));
}
async function porLugarTap(l, c) {
  const L = S.porLugar;
  let d;
  try { d = await api(`/api/cell/${l}/${c}`); } catch (e) { toast(e.message, true); return; }
  if (S.porLugar !== L) return;
  const k = painelKind(d);
  if (k === "peca" || k === "por_confirmar") { toast(`A ${lugarTxt([l, c]).toLowerCase()} já tem peça: toca noutro lugar.`, true); return; }
  S.porLugar = null; drawPorLugarBar();
  await openPainel(l, c);
  if (!S.painel || !S.painel.d) return;
  startPorMao(S.painel.d);
  const M = S.porMao;
  M.saco = String(L.lote); M.n = String(L.n);
  await doLookup();
  if (S.porMao === M && M.look && M.look.pode_por) goPasso2(); else renderMontar();
}
function startPorMao(d) {
  S.porMao = { cell: d.cell, d, passo: 1, saco: sess.saco !== null && sess.saco !== undefined ? String(sess.saco) : "", n: "",
    look: null, lseq: 0, piece: null, theta: null, verif: null, aVerificar: false, vseq: 0, ctrl: null, grade: false, erroVer: null };
  S.modo = "por_mao"; renderMontar();
  $("#pm-saco") && ($("#pm-saco").value ? $("#pm-n") : $("#pm-saco")).focus();
}
function cancelPorMao() { const M = S.porMao; if (M && M.ctrl) M.ctrl.abort(); S.porMao = null; S.modo = "painel"; renderMontar(); }
let lookTimer = null;
function scheduleLookup(now = false) {
  clearTimeout(lookTimer);
  lookTimer = setTimeout(doLookup, now ? 0 : 250);
}
async function doLookup() {
  const M = S.porMao;
  if (!M) return;
  const seq = ++M.lseq;
  if (!M.saco || !M.n) { M.look = null; updLook(); return; }
  try {
    const r = await api(`/api/pieces/lookup?saco=${encodeURIComponent(M.saco)}&n=${encodeURIComponent(M.n)}`);
    if (S.porMao !== M || seq !== M.lseq) return;
    M.look = r;
  } catch (e) { if (S.porMao === M && seq === M.lseq) M.look = { pode_por: false, frase: e.message }; }
  updLook();
}
/** Só a frase e o botão (sem refazer o painel: o cursor fica no campo onde se escreve). */
function updLook() {
  const M = S.porMao, f = $("#pm-frase"), b = $("#pm-continuar");
  if (!M || !f) return;
  const L = M.look;
  f.textContent = L ? L.frase : "";
  f.dataset.estado = L ? (L.pode_por ? "ok" : "nao") : "";
  if (b) b.disabled = !(L && L.pode_por);
  $$("#pm-grade button").forEach((x) => x.classList.toggle("on", !!L && x.dataset.piece === L.piece));
}
async function toggleGrade() {
  const M = S.porMao;
  M.grade = !M.grade;
  if (M.grade) { try { S.lots = await api("/api/lots"); } catch (e) { toast(e.message, true); } }
  renderMontar();
}
function gradeEl(M) {
  const g = h("div", { class: "pm-grade", id: "pm-grade" });
  const L = (S.lots || []).find((x) => String(x.lote) === String(M.saco));
  if (!M.saco) { g.append(h("p", { class: "small muted" }, "Escreve primeiro o número do saco.")); return g; }
  const pcs = L ? L.pecas.filter((p) => ["solta", "emparelhada", "posicao_conhecida"].includes(p.estado)) : [];
  if (!pcs.length) { g.append(h("p", { class: "small muted" }, `O saco ${M.saco} não tem peças soltas.`)); return g; }
  for (const p of pcs) {
    g.append(h("button", { type: "button", "data-piece": p.id, class: M.look && M.look.piece === p.id ? "on" : "", "aria-label": `nº ${p.n_no_lote}`,
      onclick: () => { M.n = String(p.n_no_lote); $("#pm-n").value = M.n; scheduleLookup(true); } },
    h("img", { src: `/api/pieces/${p.id}.png?pose=scan&size=128&v=${S.ver}${S.dv || ""}`, alt: "", loading: "lazy" }), `nº ${p.n_no_lote}`));
  }
  return g;
}
function goPasso2() {
  const M = S.porMao, L = M.look;
  if (!L || !L.pode_por) return;
  M.passo = 2; M.piece = L.piece; M.theta = L.theta_base; M.verif = null;
  renderMontar();
  verify(null);
}
function rodar() {
  const M = S.porMao;
  if (!M || M.theta === null || M.theta === undefined) return;
  verify(((M.theta + 90 + 180) % 360 + 360) % 360 - 180);
}
const VERIF_REPETIR_MS = 500, VERIF_REPETIR_N = 3;
async function verify(theta, tentativa = 0) {
  const M = S.porMao;
  if (!M || !M.piece) return;
  if (M.ctrl) M.ctrl.abort();                     // mudar a rotação aborta a verificação anterior (como o detalhe, B)
  if (M.vRetry) { clearTimeout(M.vRetry); M.vRetry = null; }
  const ctrl = new AbortController(), seq = ++M.vseq;
  M.ctrl = ctrl; M.aVerificar = true; M.verif = null; M.erroVer = null;
  if (theta !== null) M.theta = theta;
  renderMontar();
  try {
    const r = await fetch(`/api/cell/${M.cell[0]}/${M.cell[1]}/verificar`, { method: "POST", signal: ctrl.signal,
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ piece: M.piece, theta_deg: theta }) });
    const b = await r.json().catch(() => ({}));
    if (S.porMao !== M || seq !== M.vseq) return;
    if (!r.ok) throw new Error(b.error || b.detail || `erro ${r.status}`);
    if (b.estado === "nao_verificado") {
      // o tabuleiro mudou durante a verificação e não há resultado anterior (seqlock, 2026-11-15): sem veredicto;
      // continua «a verificar…» e pede outra vez
      if (tentativa < VERIF_REPETIR_N) {
        M.vRetry = setTimeout(() => { M.vRetry = null; if (S.porMao === M && seq === M.vseq && M.passo === 2) verify(theta, tentativa + 1); }, VERIF_REPETIR_MS);
        return;
      }
      throw new Error("o tabuleiro estava a mudar enquanto verificava");
    }
    M.verif = b;
    if (theta === null) M.theta = b.theta_deg;
  } catch (e) {
    if (e.name === "AbortError" || S.porMao !== M || seq !== M.vseq) return;
    M.erroVer = e.message;
  }
  M.aVerificar = false;
  if (S.modo === "por_mao" && S.porMao === M) renderMontar();
}
function previewEl(M) {
  const [l, c] = M.cell, reg = (M.d.zoom && M.d.zoom.region) || [l, c, l, c];
  const [l0, c0, l1, c1] = reg, hr = S.hr, span = (S.board && S.board.span_cells) || 1.8;
  const x0 = c0 - 1, y0 = (l0 - 1) * hr, w = c1 - c0 + 1, hh = (l1 - l0 + 1) * hr;
  const th = M.theta;
  const src = th === null || th === undefined ? `/api/pieces/${M.piece}.png?pose=board&size=360&v=${S.ver}${S.dv || ""}`
    : `/api/pieces/${M.piece}.png?theta=${Number(th).toFixed(2)}&size=360&v=${S.ver}${S.dv || ""}`;
  return s("svg", { class: "pm-preview", id: "pm-preview", viewBox: `${x0} ${y0} ${w} ${hh}`, role: "img",
    "aria-label": "A peça no lugar, com as peças à volta", "data-theta": th === null || th === undefined ? "" : Number(th).toFixed(2) },
  s("image", { href: `/api/cell/${l}/${c}/zoom.jpg?side=render&dpi=150&v=${S.ver}${S.dv || ""}`, x: x0, y: y0, width: w, height: hh, preserveAspectRatio: "none" }),
  s("image", { class: "pm-peca", href: src, x: c - 0.5 - span / 2, y: (l - 0.5) * hr - span / 2, width: span, height: span, preserveAspectRatio: "xMidYMid meet" }),
  rectEl(l, c, "pm-cell", 0.02));
}
function renderPorMao(T) {
  const M = S.porMao;
  const box = h("div", { class: "card painel painel-anim", id: "por-mao", "data-passo": String(M.passo) });
  T.append(box);
  if (!M.animado) { M.animado = true; box.classList.add("entra"); }
  box.append(barraVoltar("pm-cancelar", "Cancelar", cancelPorMao, "x"), h("span", { class: "kicker" }, "Pôr uma peça à mão"), h("h3", {}, lugarLongo(M.cell)));
  if (M.passo === 1) {
    box.append(h("p", { class: "small muted" }, "Que peça tens na mão? Escreve o saco e o número."));
    const saco = h("input", { id: "pm-saco", type: "number", inputmode: "numeric", min: 1, value: M.saco, "aria-label": "Saco" });
    const num = h("input", { id: "pm-n", type: "number", inputmode: "numeric", min: 1, value: M.n, "aria-label": "Número da peça" });
    const onIn = () => { M.saco = saco.value.trim(); M.n = num.value.trim(); scheduleLookup(); if (M.grade) { const g = $("#pm-grade"); if (g) g.replaceWith(gradeEl(M)); } };
    saco.addEventListener("input", onIn); num.addEventListener("input", onIn);
    num.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); goPasso2(); } });
    box.append(h("div", { class: "pm-campos" }, h("label", {}, "Saco", saco), h("label", {}, "nº", num)),
      h("p", { class: "pm-frase", id: "pm-frase", "data-estado": "" }),
      h("div", { class: "actions" },
        h("button", { class: "btn primary big", type: "button", id: "pm-continuar", disabled: true, onclick: goPasso2 }, ico("arrow-right"), "Continuar"),
        h("button", { class: "btn", type: "button", id: "pm-folha", onclick: toggleGrade }, ico("layout-grid"), M.grade ? "Esconder a folha" : "Escolher na folha")));
    if (M.grade) box.append(gradeEl(M));
    updLook();
    if (M.saco && M.n && !M.look) scheduleLookup(true);
    return;
  }
  const L = M.look || {}, nome = `Saco ${L.lote ?? "?"} · nº ${L.n_no_lote ?? "?"}`;
  box.append(h("div", { class: "small", id: "pm-peca-nome" }, nome), previewEl(M));
  box.append(h("div", { class: "actions" }, h("button", { class: "btn", type: "button", id: "pm-rodar", onclick: rodar,
    disabled: M.theta === null || M.theta === undefined }, ico("rotate-cw"), "Rodar")));
  const ul = h("ul", { class: "why ver-lista", id: "pm-ver" });
  const nViz = M.verif ? M.verif.vizinhas_com_forma : (M.d.vizinhas_com_forma || 0);
  const borda = !!bordaTxt(M.cell[0], M.cell[1]);
  if (M.aVerificar || (!M.verif && !M.erroVer)) {
    const keys = (borda ? [["borda", "Lado liso"]] : []).concat([["forma", "Forma com as peças ao lado"], ["imagem", "Imagem com as peças ao lado"]]);
    for (const [k, t] of keys) ul.append(h("li", { "data-chave": k, "data-estado": "a_verificar" }, bars(0, "a verificar"), h("span", {}, `${t}: a verificar…`)));
  } else if (M.erroVer) {
    ul.append(h("li", { "data-chave": "erro", "data-estado": "nao_testado" }, bars(0, "não verificado"), h("span", {}, `Não consegui verificar: ${M.erroVer}`)));
  } else {
    for (const t of M.verif.verificacoes) ul.append(h("li", { "data-chave": t.chave, "data-estado": t.estado },
      bars(t.tracos, t.estado === "nao_testado" ? "não verificado" : `${t.tracos} de 3`), h("span", {}, t.frase),
      t.estado === "nao_testado" ? h("em", { class: "nv" }, "não verificado") : null));
  }
  box.append(ul);
  box.append(h("p", { class: "estado-linha", id: "pm-estado", "data-modo": nViz ? "colocar" : "por_confirmar" }, nViz
    ? `Tem ${nViz === 1 ? "uma peça montada ao lado" : `${nViz} peças montadas ao lado`}: fica no lugar.`
    : "Ainda sem peças ao lado: fica no tabuleiro «por confirmar» até uma vizinha encaixar."));
  const falha = !!(M.verif && M.verif.falha);
  if (falha) box.append(h("p", { class: "aviso", id: "pm-aviso" }, "Uma verificação falhou. Confirma na mão antes de a pôr; se encaixa mesmo, põe na mesma."));
  const label = nViz ? (falha ? "Pôr na mesma" : "Pôr aqui") : "Colocar aqui, por confirmar";
  box.append(h("div", { class: "actions" }, h("button", { class: "btn primary big", type: "button", id: "pm-por", onclick: doPorMao }, ico(nViz ? "check" : "map-pin"), label)));
  box.append(h("div", { class: "links" },
    h("button", { class: "linkish", type: "button", id: "pm-outra", onclick: () => { if (M.ctrl) M.ctrl.abort(); M.passo = 1; M.verif = null; renderMontar(); } }, ico("arrow-left"), "Outra peça")));
}
async function doPorMao() {
  const M = S.porMao;
  if (!M || !M.piece || S._busy) return;
  if (filaPorGravar().length) await drenar();          // frente B: os cliques do cartão primeiro, pela ordem
  if (M.ctrl) M.ctrl.abort();
  const L = M.look || {}, nome = `Saco ${L.lote ?? "?"} · nº ${L.n_no_lote ?? "?"}`, cell = M.cell, pid = M.piece;
  lockButtons(true);
  S.pendente = `A pôr ${nome.toLowerCase()} no lugar…`; renderMontar();
  try {
    const r = await post("/api/confirm", { acao: "por_mao", piece: pid, cell, theta_deg: M.theta });
    writeFailed(r);
    const conf = r.modo === "por_confirmar";
    S.fixado = null; S.undo = { tipo: "por_mao", painel: true, msg: conf ? `${nome} no lugar, por confirmar.` : `${nome} no lugar.`,
      inversa: confirmReq(conf ? { acao: "position_clear", piece: pid, desfaz: true } : { acao: "unplace", piece: pid, desfaz: true }) };
    S.pendente = null; S.porMao = null; S.modo = "painel";
    S.painel = { cell, d: null, erro: null, seq: (S.painel ? S.painel.seq : 0) + 1, report: null };
    renderMontar();
    toastUndo(S.undo.msg);
    await afterWrite();
    await refreshPainel();
  } catch (e) { S.pendente = null; renderMontar(); toast(e.message, true); } finally { lockButtons(false); }
}

// ------------------------------------------------------------ F2 (9): «⋯ › Definições › Cor das peças» (só visualização)
// Um filtro CSS (brilho e saturação) nas imagens de peça dos cartões e painéis e no tabuleiro; guardado por aparelho
// (localStorage), nunca enviado ao servidor: scans, recortes e índice não mudam. Valor inicial: o desvio scan/arte
// medido (privado/estado-e-plano.md §3: L*scan ≈ 1,06·L*arte + 1,3, ≈ +5 L* uniforme; croma quase igual): brilho 0,92.
const COR_INICIAL = { b: 0.92, s: 1.0 };
const COR_TABULEIRO = true;              // F2: medido (DETALHE.md §9.2): no tabuleiro, 0 frames perdidos a arrastar e com a roda
function corGet() {
  try { const v = JSON.parse(lsGet("novo-cor") || "null"); if (v && Number.isFinite(v.b) && Number.isFinite(v.s)) return v; } catch (e) { /* inicial */ }
  return { ...COR_INICIAL };
}
function corApply(v) {
  const r = document.documentElement.style;
  r.setProperty("--cor-b", String(v.b)); r.setProperty("--cor-s", String(v.s));
  document.body.classList.toggle("cor-tabuleiro", COR_TABULEIRO);
}
function openDefinicoes() {
  let v = corGet();
  const set = (nv) => { v = nv; lsSet("novo-cor", JSON.stringify(v)); corApply(v); b.value = v.b; sa.value = v.s; };
  const b = h("input", { type: "range", id: "cor-b", min: 0.7, max: 1.3, step: 0.01, value: v.b, "aria-label": "Mais escuro ou mais claro" });
  const sa = h("input", { type: "range", id: "cor-s", min: 0.5, max: 1.5, step: 0.01, value: v.s, "aria-label": "Cor menos viva ou mais viva" });
  b.addEventListener("input", () => set({ b: Number(b.value), s: v.s }));
  sa.addEventListener("input", () => set({ b: v.b, s: Number(sa.value) }));
  const amostra = current() || null;
  const back = h("div", { class: "dlg-back", id: "definicoes", role: "dialog", "aria-modal": "true", "aria-labelledby": "def-titulo" });
  const close = () => back.remove();
  back.addEventListener("click", (e) => { if (e.target === back) close(); });
  back.append(h("div", { class: "dlg" },
    h("h3", { id: "def-titulo" }, "Definições"),
    h("h2", {}, "Cor das peças"),
    h("p", { class: "small muted" }, "Só muda como as peças aparecem neste aparelho (cartões, painéis e tabuleiro). Os scans e o que o programa compara ficam iguais."),
    amostra ? h("div", { class: "cor-amostra" }, h("img", { class: "peca-img", src: `/api/pieces/${amostra.piece}.png?pose=scan&size=240&v=${S.ver}${S.dv || ""}`, alt: "" })) : null,
    h("div", { class: "slider" }, ico("sun"), b),
    h("div", { class: "slider-ends" }, h("span", {}, "mais escuro"), h("span", {}, "mais claro")),
    h("div", { class: "slider" }, ico("droplet"), sa),
    h("div", { class: "slider-ends" }, h("span", {}, "cor menos viva"), h("span", {}, "cor mais viva")),
    h("div", { class: "actions" },
      h("button", { class: "btn", type: "button", id: "cor-repor", onclick: () => set({ ...COR_INICIAL }) }, ico("undo-2"), "Repor"),
      h("button", { class: "btn primary", type: "button", id: "def-fechar", onclick: close }, "Fechar"))));
  document.body.append(back);
  b.focus();
}

// ------------------------------------------------------------ separadores
const TAB_NOME = { montar: "Montar", testar: "Testar", pecas: "Peças", importar: "Importar scan", diagnostico: "Diagnóstico" };
function showTab(t) {
  if (S.pose && t !== "montar") posFechar();
  if (S.porLugar && t !== "montar") porLugarCancelar();
  S.tab = t;
  $("#vista-sw").hidden = t !== "montar";
  $("#vista-tel").hidden = t !== "montar";                       // telemóvel: o ícone dos grupos soltos só no Montar
  $$("#m-tabs button").forEach((b) => { if (b.dataset.tab === t) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current"); });
  $("#tab-atual").textContent = TAB_NOME[t] || "";
  $$("#tabs button").forEach((b) => { const on = b.dataset.tab === t; b.classList.toggle("on", on); b.setAttribute("aria-selected", on ? "true" : "false"); });
  $$("#panel .tab").forEach((x) => x.classList.toggle("on", x.id === `tab-${t}`));
  // F3: «Peças» e «Importar scan» ocupam a largura toda (o tabuleiro fica por baixo, escondido mas com o tamanho dele)
  const largo = t === "pecas" || t === "importar" || t === "diagnostico";     // F5 parte 2: o Diagnóstico também
  $("#app").classList.toggle("largo", largo);
  $("#board-wrap").toggleAttribute("inert", largo);
  if (largo) closeLupa();             // o resultado da lupa é do tabuleiro, que fica escondido
  if (t === "importar") renderImportar();
  if (t === "diagnostico") renderDiagnostico();
  if (t === "testar") renderTestar();
  else if (S.achado && S.tabAnterior === "testar") setAchado(null);   // o lugar marcado pelo «Testar» sai com o separador
  S.tabAnterior = t;
  if (t === "montar") especular();
  if (t === "pecas") { renderPecas(); if (S.pecasSujo && S.pecas) loadPecas(); }
  aplicarCompacto();
  drawTarget(false);
}
// ------------------------------------------------------------ procurar peça ou lugar (lupa, F2c)
// Um grupo «Procurar» com dois botões, «Peça» e «Lugar»; cada um abre UMA caixa de texto que desliza (≤ 200 ms, sem animação com
// prefers-reduced-motion); abrir um fecha o outro e nenhum tapa os botões. O último modo usado fica guardado neste
// aparelho (a tecla «/» abre-o). Sem ambiguidade entre os dois: a posição tem sempre dois números, a peça é «saco nº»
// ou P####.
const LUPA_KEY = "novo-lupa-modo";
const RE_DOIS = /^(\d+)(?:\s*[,.;:/·-]\s*|\s+)(\d+)$/;            // «1 29», «1,29», «1.29», «1-29», «1/29»
const RE_PID = /^p\s*(\d{1,4})$/i;
/** «1,29» → ``{l: 1, c: 29}``; senão ``{erro}`` (em palavras). Pura. */
function parsePosicao(txt, rows = S.rows, cols = S.cols) {
  const t = String(txt || "").trim();
  if (!t) return { erro: "Escreve a linha e a coluna, por exemplo 1 29." };
  const m = t.match(RE_DOIS);
  if (!m) return { erro: `«${t}» não é uma posição. Escreve a linha e a coluna, por exemplo 1 29 ou 1,29.` };
  const l = Number(m[1]), c = Number(m[2]);
  if (l < 1 || l > rows) return { erro: `A linha ${l} não existe: o puzzle tem as linhas 1 a ${rows}.` };
  if (c < 1 || c > cols) return { erro: `A coluna ${c} não existe: o puzzle tem as colunas 1 a ${cols}.` };
  return { l, c };
}
/** «9 89», «9/89», «9,89» → ``{lote: 9, n: 89}``; «P1422» → ``{pid: "P1422"}``; senão ``{erro}``. Pura. */
function parsePeca(txt) {
  const t = String(txt || "").trim();
  if (!t) return { erro: "Escreve o saco e o nº da peça, por exemplo 9 89, ou P e o número da peça (P1422)." };
  const p = t.match(RE_PID);
  if (p) return { pid: `P${p[1].padStart(4, "0")}` };
  const m = t.match(RE_DOIS);
  if (m) {
    const lote = Number(m[1]), n = Number(m[2]);
    if (lote < 1) return { erro: "Não existe o saco 0: os sacos começam no 1." };
    if (n < 1) return { erro: "Não existe a peça nº 0: os números começam no 1." };
    return { lote, n };
  }
  if (/^\d+$/.test(t)) return { erro: `Falta o nº da peça no saco ${t}: escreve por exemplo ${t} 89.` };
  return { erro: `«${t}» não é uma peça. Escreve o saco e o nº (9 89, 9/89, 9,89) ou P e o número (P1422).` };
}
function lupaMsg(modo, txt) {
  const el = $(modo === "pos" ? "#lupa-m-pos" : "#lupa-m-peca");
  el.hidden = !txt; el.textContent = txt || "";
}
function openLupa(modo) {
  modo = modo === "pos" ? "pos" : "peca";
  if (S.lupa === modo) { if (TEL_MQ.matches) $(`#lupa-q-${modo}`).focus(); else closeCaixa(); return; }
  S.lupa = S.lupaUlt = modo;
  lsSet(LUPA_KEY, modo);
  $("#search").setAttribute("data-aberta", ""); $("#lupa-tel").setAttribute("aria-expanded", "true");
  for (const k of ["peca", "pos"]) {
    const on = k === modo, box = $(`#lupa-c-${k}`), b = $(`#lupa-b-${k}`);
    b.setAttribute("aria-expanded", on ? "true" : "false"); b.classList.toggle("on", on); b.classList.remove("lupa-ult");
    box.classList.remove("abre");
    box.hidden = !on;
    if (on) { void box.offsetWidth; box.classList.add("abre"); }       // repete a animação de abrir
    lupaMsg(k, "");
  }
  const q = $(`#lupa-q-${modo}`);
  q.focus(); q.select();
}
function closeCaixa() {
  S.lupa = null;
  $("#search").removeAttribute("data-aberta"); $("#lupa-tel").setAttribute("aria-expanded", "false");
  for (const k of ["peca", "pos"]) {
    $(`#lupa-c-${k}`).hidden = true; $(`#lupa-c-${k}`).classList.remove("abre");
    const b = $(`#lupa-b-${k}`); b.setAttribute("aria-expanded", "false"); b.classList.remove("on"); b.classList.toggle("lupa-ult", k === S.lupaUlt);
  }
}
function initSearch() {
  S.lupa = null;
  S.lupaUlt = lsGet(LUPA_KEY) === "pos" ? "pos" : "peca";
  $(`#lupa-b-${S.lupaUlt}`).classList.add("lupa-ult");
  for (const b of $$(".lupa-b")) b.onclick = () => openLupa(b.dataset.modo);
  $("#lupa-tel").onclick = () => { if (S.lupa) closeCaixa(); else openLupa(S.lupaUlt); };      // telemóvel: o ícone da lupa
  for (const k of ["peca", "pos"]) {
    $(`#lupa-c-${k}`).addEventListener("submit", (e) => { e.preventDefault(); onSearch(k); });
    $(`#lupa-q-${k}`).addEventListener("input", () => lupaMsg(k, ""));
  }
  document.addEventListener("pointerdown", (e) => { if (S.lupa && !e.target.closest("#search")) closeCaixa(); });
}
async function onSearch(modo) {
  let erro = null;
  // F3: a lupa leva ao tabuleiro («Peças» e «Importar scan» escondem-no); só quando o texto é válido
  const largo = () => { if (S.tab === "pecas" || S.tab === "importar" || S.tab === "diagnostico") showTab("montar"); };
  if (modo === "pos") {
    const r = parsePosicao($("#lupa-q-pos").value);
    erro = r.erro || (largo(), await findPlace(r.l, r.c));
  } else {
    const r = parsePeca($("#lupa-q-peca").value);
    erro = r.erro || (largo(), r.pid ? await findPiece(r.pid) : await findBagNumber(r.lote, r.n));
  }
  if (erro) { lupaMsg(modo, erro); const q = $(`#lupa-q-${modo}`); q.focus(); q.select(); return; }
  $(`#lupa-q-${modo}`).value = "";
  closeCaixa();
}
async function findBagNumber(lote, n) {
  if (!S.lots) S.lots = await api("/api/lots");
  const L = S.lots.find((x) => Number(x.lote) === lote);
  if (!L) { const ids = S.lots.map((x) => Number(x.lote)).sort((x, y) => x - y); return `Não há o saco ${lote}.` + (ids.length ? ` Existem os sacos ${ids.join(", ")}.` : ""); }
  const p = L.pecas.find((x) => Number(x.n_no_lote) === n);
  if (!p) { const mx = Math.max(0, ...L.pecas.map((x) => Number(x.n_no_lote) || 0)); return `O saco ${lote} não tem a peça nº ${n}` + (mx ? `: vai de 1 a ${mx}.` : "."); }
  return findPiece(p.id);
}
// Destaque do resultado no tabuleiro (F2c): contorno animado no lugar, até ao próximo toque no tabuleiro.
function drawAchado() {
  const g = $("#lyr-achado"); g.replaceChildren();
  if (!S.achado || !S.board) return;
  const [l, c] = S.achado;
  g.append(rectEl(l, c, "achado-onda", 0.02), rectEl(l, c, "achado", 0.02));
}
function setAchado(cell) { S.achado = cell ? [cell[0], cell[1]] : null; drawAchado(); }
// A lupa mostra as propostas da peça e do lugar (F1c) numa caixa no topo do painel (#lupa-res), não só num aviso.
const nomePeca = (pc) => (pc && pc.lote !== null && pc.lote !== undefined ? `Saco ${pc.lote} · nº ${pc.n_no_lote ?? "?"}` : "Peça sem saco");
const GRUPO_TXT = { coloca_agora: "pôr agora: tem uma peça montada ao lado", guarda_posicao: "ainda sem peças ao lado: pôr no lugar, por confirmar" };
function propLine(e, quemTxt) {
  const inQ = queue().find((it) => it.piece === e.piece && it.cell && e.cell && it.cell[0] === e.cell[0] && it.cell[1] === e.cell[1]);
  const conf = inQ ? (isGuardar(inQ) ? "a confirmar por ti" : CONF_TXT[inQ.confianca]) : "a confirmar por ti";
  const li = h("li", { "data-piece": e.piece, "data-grupo": e.grupo || "" },
    h("span", {}, `${quemTxt}: ${GRUPO_TXT[e.grupo] || "proposta do programa"} (${conf}).`));
  if (inQ) li.append(h("button", { type: "button", class: "linkish", onclick: () => { closeLupa(); porAcao(() => { S.pick = inQ.piece; S.modo = "cartao"; showTab("montar"); renderMontar(); }); } }, "Ver o cartão"));
  return li;
}
function showLupa(titulo, linhas, props, kind) {
  const box = $("#lupa-res");
  box.replaceChildren(
    h("div", { class: "lupa-head" }, h("strong", {}, titulo), h("button", { type: "button", class: "btn", id: "lupa-fechar", onclick: closeLupa }, ico("x"), "Fechar")),
    ...linhas.map((t) => h("p", { class: "small" }, t)),
    props.length ? h("ul", { class: "lupa-props", id: "lupa-props" }, ...props) : h("p", { class: "small muted", id: "lupa-sem" }, "Sem propostas do programa."));
  box.dataset.kind = kind;
  box.hidden = false;
}
function closeLupa() { const b = $("#lupa-res"); b.hidden = true; b.replaceChildren(); setAchado(null); }
async function findPiece(pid) {
  let p;
  try { p = await api(`/api/pieces/${pid}`); } catch (e) { return `Não encontrei a peça ${pid}.`; }
  const pc = p.peca || p, nome = nomePeca(pc);
  const linhas = [];
  let alvo = null;
  if (pc.estado === "colocada" && pc.celula) { alvo = pc.celula; saltoLupa(pc.celula[0], pc.celula[1]); linhas.push(`Está no lugar: ${lugarTxt(pc.celula).toLowerCase()}.`); }
  else if (pc.estado === "posicao_conhecida" && pc.celula) { alvo = pc.celula; saltoLupa(pc.celula[0], pc.celula[1]); linhas.push(`No lugar por confirmar: ${lugarTxt(pc.celula).toLowerCase()}, à espera de uma vizinha montada.`); }
  else if (pc.estado === "em_seccao") linhas.push(["Está num grupo solto, ainda sem lugar: ",
    h("button", { class: "linkish", type: "button", id: "lupa-ver-grupo", onclick: () => {
      closeLupa(); verGruposSoltos();                  // carrega os grupos se ainda não chegaram
      if (pc.seccao_id) escolherGrupo(pc.seccao_id);
    } }, "ver o grupo")]);
  else if (pc.estado === "descartada") linhas.push("Foi posta de lado.");
  else linhas.push("Ainda não tem lugar.");
  const withCell = (p.propostas || []).filter((e) => e.cell);
  const props = withCell.map((e) => propLine(e, lugarTxt(e.cell)));
  if (!pc.celula && withCell.length) { alvo = withCell[0].cell; saltoLupa(withCell[0].cell[0], withCell[0].cell[1]); }
  const inQ = queue().find((it) => it.piece === pid);
  if (inQ) porAcao(() => { S.pick = pid; S.modo = "cartao"; showTab("montar"); renderMontar(); });
  // F3 (backlog P0980): uma peça solta sem cartão abre o painel da peça solta (imagem, folha, saco · nº) ao lado do tabuleiro
  else if (["solta", "emparelhada", "descartada"].includes(pc.estado)) abrirSolta(pid, "montar");
  showLupa(nome, linhas, props, "peca");
  setAchado(alvo);
  return null;
}
async function findPlace(l, c) {
  if (!S.board || l < 1 || c < 1 || l > S.rows || c > S.cols) return `A linha ${l} · coluna ${c} fica fora do tabuleiro.`;
  saltoLupa(l, c);
  let d;
  try { d = await api(`/api/cell/${l}/${c}`); } catch (e) { return e.message; }
  const pc = d.peca;
  const linhas = [pc ? `Tem a peça do saco ${pc.lote ?? "—"} · nº ${pc.n_no_lote ?? "?"}.` : (d.estado === "vazia" ? "Ainda vazio." : "Marcado como montado.")];
  for (const k of d.conhecidas || []) linhas.push(`Por confirmar aqui: ${nomePeca(k)}.`);
  const props = (d.propostas || []).map((e) => propLine(e, nomePeca(e)));
  showLupa(lugarTxt([l, c]), linhas, props, "lugar");
  setAchado([l, c]);
  return null;
}

// ------------------------------------------------------------ eventos do servidor
let reloadTimer = null;
// Recarga já (tabuleiro + Montar em paralelo), uma por versão: «board_changed» e o fim de uma escrita desta página
// pedem a mesma e partilham-na (DETALHE.md §13: os 350 ms do «scheduleReload» ficam só para fetch/holes_changed).
let reloadP = null, reloadV = null, reloadT = 0;
function reloadNow(v) {
  if (v !== null && reloadP && reloadV === v) return reloadP;
  reloadV = v === null ? S.ver : v; reloadT = performance.now();
  const p = (async () => {
    await Promise.all([loadBoard(), loadMontar()]);
    loadGrupos();                                                    // F4 B4: sem esperar (sobreposto, contagens)
    if (S.modo === "painel" && !S.busy) await refreshPainel();       // F2: o painel aberto mostra o lugar de agora
  })().catch(() => { /* o próximo evento tenta de novo */ });
  reloadP = p;
  return p;
}
/** Uma escrita mudou o tabuleiro (SSE, versão ``v``): o detalhe da versão nova pede-se JÁ, em paralelo com a recarga
 * (antes: 350 ms + a recarga + 280 ms). ``S.ver`` passa logo a ``v`` (a chave e o URL do detalhe); o ``drawRaster``
 * da resposta de /api/board, com a mesma versão, mantém-no. Durante um gesto o detalhe espera pelo fim, como hoje. */
function boardChanged(v) {
  S.ver = v;
  if (S.board && !S.gesto) detailNow(); else scheduleDetail();
  reloadNow(v);
}
function scheduleReload(board) {
  scheduleReload.board = scheduleReload.board || board;
  clearTimeout(reloadTimer);
  reloadTimer = setTimeout(async () => {
    const b = scheduleReload.board; scheduleReload.board = false;
    try {
      if (b) await loadBoard();
      await loadMontar();
      if (b && S.modo === "painel" && !S.busy) await refreshPainel();     // F2: o painel aberto mostra o lugar de agora
    } catch (e) { /* o próximo evento tenta de novo */ }
  }, 350);
}
function connectEvents() {
  const es = new EventSource("/api/events");
  // F2b: ligação perdida → faixa; ao voltar (o servidor pode ter reiniciado) recarrega o tabuleiro e as sugestões
  if (typeof watchConnection === "function") watchConnection(es, () => { cardEpoch = Date.now(); S.pecasV = undefined; S.lots = null; S.holesProgress = null; if (document.body.dataset.ready === "1") { loadAll().catch(() => {}); loadGrupos().catch(() => {}); pecasMudou(); if (S.tab === "importar") loadFila(); } });
  es.addEventListener("board_changed", (e) => { const d = JSON.parse(e.data); if (d.externo) cardEpoch = Date.now(); pecasMudou(); if (d.versao !== S.ver) boardChanged(d.versao); });
  // o «fetch_changed» de uma escrita chega logo a seguir ao «board_changed»: a recarga dessa escrita já o cobre
  es.addEventListener("fetch_changed", () => { pecasMudou(); if (!(reloadV === S.ver && performance.now() - reloadT < 400)) scheduleReload(false); });
  // F5: um recorte gravado, reposto ou desfeito (ou uma pose): só as imagens dessa peça e dos grupos dela
  es.addEventListener("piece_changed", (e) => { const d = JSON.parse(e.data); for (const p of d.pieces || [d.piece]) pecaMudou(p); pecasMudou(); });
  es.addEventListener("grupos_changed", () => { loadGrupos(); pecasMudou(); });
  // 2026-12-01 (ponto 4): o filtro «Reportadas» segue os reports (abrir, fechar, eliminar, desfazer)
  for (const ev of ["report_added", "report_changed"]) es.addEventListener(ev, () => pecasMudou());
  es.addEventListener("queue_changed", (e) => { filaMudou(JSON.parse(e.data)); });
  es.addEventListener("atividade", (e) => { try { dgAtividadeLinha(JSON.parse(e.data)); } catch (err) { /* linha inválida: ignorada */ } });
  es.addEventListener("testes_changed", () => { if (S.tab === "testar" && !S.busy) loadTestes(); });
  // 2026-11-25 (A2): um report novo, fechado ou reaberto muda a flag vermelha da peça e do grupo
  es.addEventListener("suspeitas_changed", () => { if (S.tab === "diagnostico" && S.dg && S.dg.sec === "suspeitas" && !S.busy && !S.dg.acaoAberta) drawDg(); loadGrupos(); if (S.modo === "painel" && !S.busy && !(S.painel && S.painel.report)) refreshPainel().catch(() => {}); });
  es.addEventListener("holes_changed", (e) => { S.holesProgress = null; pecasMudou();
    // frente B: o ranking da escrita reaproveitado do especulativo sai no mesmo instante que o «board_changed» dessa
    // versão: a recarga que esse já pediu (depois de ele publicado) traz-no; uma 2.ª seria um pedido repetido
    let d = {}; try { d = JSON.parse(e.data || "{}"); } catch (err) { d = {}; }
    if (!(d.especulativo && reloadP && reloadV === d.versao)) scheduleReload(false);
    // F5 parte 2: o Diagnóstico › Buracos (e o contador «alta») acabou de ser calculado
    if (S.tab === "diagnostico" && S.dg && ["buracos", "manutencao"].includes(S.dg.sec) && !S.busy && !S.pendente) drawDg(); });
  es.addEventListener("holes_progress", (e) => {
    S.holesProgress = JSON.parse(e.data);
    drawTrabalho();
  });
  es.addEventListener("ingest_progress", (e) => {
    const d = JSON.parse(e.data);
    const reler = ((S.imp.fila && S.imp.fila.fila) || []).some((j) => j.id === d.job && j.tipo === "reler");   // tem o seu próprio aviso (relerFim)
    if (d.fim && S.tab !== "importar" && !reler) toast(d.etapa === "erro" ? "A importação falhou (ver «Importar scan»)." : "Importação acabada (ver «Importar scan»).", d.etapa === "erro");
    impProgresso(d);
  });
  es.addEventListener("prepare_progress", (e) => { const d = JSON.parse(e.data); if (d.texto) { S.prep = d; if (S.preparando) renderPrep(); } });
  es.addEventListener("ready", () => { S.preparando = false; if (document.body.dataset.ready !== "1") boot2(); });
  return es;
}

// ------------------------------------------------------------ arranque
/** O menu (F2c) é mais um separador do painel (#panel): abre no lugar dele, com o mesmo tamanho (a 390 px, no ecrã inteiro,
 * com «Fechar»), e o mesmo botão, Esc ou «Fechar» voltam ao separador de antes. Só esconde e mostra (``#panel.com-menu``):
 * o separador anterior não se redesenha e ``S.pick`` / ``S.modo`` / ``S.tab`` ficam como estavam. */
const menuAberto = () => !$("#menu").hidden;
function setMenu(on) {
  const m = $("#menu");
  if (on && typeof histAberto === "function" && histAberto()) setHist(false);   // ponto 5: o histórico e o menu, um de cada vez
  if (!on && !m.hidden) { const rect = m.getBoundingClientRect(); m.hidden = true; lancarSaida(m, rect); }   // F2e: a saída é só visual
  m.hidden = !on;
  $("#panel").classList.toggle("com-menu", on);
  $("#menu-btn").setAttribute("aria-expanded", on ? "true" : "false");
}
function initMenu() {
  const btn = $("#menu-btn");
  const close = () => setMenu(false);
  btn.onclick = (e) => { e.stopPropagation(); setMenu(!menuAberto()); };
  $("#menu-fechar").onclick = close;
  document.addEventListener("click", (e) => { if (menuAberto() && !e.target.closest("#menu") && !e.target.closest("#menu-btn")) close(); });
  // F5 parte 2: o Diagnóstico é um ecrã desta interface (já não abre a interface completa)
  $("#m-diag").onclick = () => abrirDiag();
  $("#m-atividade").onclick = () => abrirDiag("atividade");
  $("#m-definicoes").onclick = () => { close(); openDefinicoes(); };
  $("#m-testar").onclick = () => { close(); showTab("testar"); };
  $$("#m-tabs button").forEach((b) => (b.onclick = () => { close(); showTab(b.dataset.tab); }));      // telemóvel: os separadores
  const bind = (id, key, prop, after) => {
    const el = $(id); el.checked = !!S[prop];
    el.onchange = () => { S[prop] = el.checked; lsSet(key, el.checked ? "1" : "0"); after(); };
  };
  bind("#m-fantasmas", "novo-fantasmas", "showGhost", () => {
    setView(S.vb);
    if (S.showGhost) loadBoard().catch(() => {});
  });
  // o contorno escuro das peças (2026-12-10): o tabuleiro vem do servidor com ou sem ele; muda logo o inteiro e o detalhe
  bind("#m-contorno", "novo-contorno", "contorno", () => { if (S.board) drawRaster(); S.detailKey = null; setView(S.vb); renderMontar(); });
  bind("#m-borda", "novo-borda", "showBorda", () => {
    drawLayers();
    if (S.showBorda && S.board && !S.board.borda_em_falta.length) toast("Não falta nenhuma peça de borda.");
  });
  bind("#m-guardadas", "novo-por-confirmar", "showGuardadas", () => { drawLayers(); drawLegend(); });
}
function onKey(e) {
  if (S.ced) { rcKey(e); return; }                                  // F5: o editor do recorte por cima de tudo
  if (S.pose && posKey(e)) return;                                   // F5: «Ajustar posição»
  if (e.key === "Escape") {
    if (typeof arrasto !== "undefined" && arrasto) { abandonarArrasto(); return; }   // ponto 1: a meio de um arrasto, o grupo volta
    if ($("#ctx-menu")) { closePngMenu(); return; }                  // F6: o menu de copiar / guardar a imagem
    if (S.encaixe) { fecharEncaixe(); return; }
    if (S.porLugar) { porLugarCancelar(); return; }                      // F6: «Ver encaixe» → «Voltar»
    if (S.lupa) { closeCaixa(); return; }
    if (menuAberto()) { setMenu(false); return; }
    if (histAberto()) { setHist(false); return; }                       // ponto 5: o histórico
    if (!$("#lightbox").hidden) { $("#lightbox").hidden = true; return; }
    if ($("#definicoes")) { $("#definicoes").remove(); return; }
    if (S.modo === "por_mao") { cancelPorMao(); return; }            // F2: volta ao painel do lugar
    if (S.solta && (S.tab === "pecas" || S.modo === "solta")) { fecharSolta(); return; }   // F3: o painel da peça solta
    if (S.fixarConf) { cancelarFixar(); return; }                      // F4 B4: a confirmação de «Fixar aqui»
    if (S.vista === "grupos" && S.grupoSel) { voltarLista(); return; }   // F4 B4: do grupo escolhido para a lista
    if (S.modo !== "cartao") { S.modo = "cartao"; S.painel = null; renderMontar(); }
    return;
  }
  const tag = (e.target && e.target.tagName) || "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if ((e.ctrlKey || e.metaKey) && (e.key === "z" || e.key === "Z")) { e.preventDefault(); doUndo(); return; }
  if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); openLupa(S.lupaUlt); return; }
  if (S.tab !== "montar" || e.ctrlKey || e.metaKey || e.altKey) return;
  const cur = current();
  if (S.modo === "cartao") {
    // o cartão sem vizinha montada não tem «Encaixa»: Enter não faz nada nesse cartão («Colocar aqui» é só por clique)
    if (e.key === "Enter" && tag !== "BUTTON" && tag !== "A") { e.preventDefault(); if (!isGuardar(cur)) doEncaixa(cur); }
    else if (e.key === "n" || e.key === "N") { e.preventDefault(); doNao(cur); }
    else if (e.key === "s" || e.key === "S") { e.preventDefault(); doSaltar(cur); }
  } else if (S.modo === "nao" && e.key === "Enter" && tag !== "BUTTON") { S.modo = "cartao"; renderMontar(); }
}
async function boot2() {
  try {
    await loadAll();
    document.body.dataset.ready = "1";
    loadGruposFundo();
  } catch (e) { S.erro = e.message; renderMontar(); }
}
/** O ecrã de arranque (F2c): o que o servidor está a fazer e o progresso, em vez de só «a carregar». */
function renderPrep() {
  const p = S.prep || { texto: "A preparar o puzzle…" };
  const frac = p.N ? Math.max(0, Math.min(1, p.n / p.N)) : null;
  const bar = h("div", { class: "prep-barra" + (frac === null ? " indet" : ""), role: "progressbar", "aria-label": "Preparação" }, h("i", { style: frac === null ? "" : `width:${Math.round(frac * 100)}%` }));
  if (frac !== null) { bar.setAttribute("aria-valuemin", "0"); bar.setAttribute("aria-valuemax", String(p.N)); bar.setAttribute("aria-valuenow", String(p.n)); }
  $("#tab-montar").replaceChildren(h("div", { class: "empty prep", "data-estado": "a_preparar", "data-fase": p.fase || "" },
    h("strong", {}, "A preparar o puzzle…"),
    h("p", { class: "prep-line", id: "prep-texto", role: "status" }, p.texto + (p.N ? ` ${p.n} de ${p.N}` : "")),
    bar,
    h("p", { class: "small muted" }, "Isto só acontece depois de atualizar, ou no primeiro arranque.")));
  $("#progress-txt").textContent = p.texto + (p.N ? ` ${p.n} de ${p.N}` : "");
  $("#pb-n").style.width = frac === null ? "0" : `${Math.round(frac * 100)}%`;       // a barra do topo acompanha a preparação
}
/** O aviso do fundo nunca cobre a legenda do tabuleiro (F4): se os retângulos se cruzarem, o aviso sobe até ficar logo
 * acima da legenda. Corre quando um aviso entra ou sai, quando a legenda muda de tamanho e quando a janela muda. */
function posToast() {
  const t = $("#toast"), lg = $("#legend");
  if (!t || !lg) return;
  t.style.bottom = "";
  if (TEL_MQ.matches && $("#app").hasAttribute("data-compacto")) t.style.bottom = `${Math.ceil(window.innerHeight - $("#panel").getBoundingClientRect().top + 8)}px`;
  const L = lg.getBoundingClientRect();
  if (!L.width || !L.height || !t.children.length) return;
  for (const el of t.children) {
    const T = el.getBoundingClientRect();
    if (T.width && T.height && T.left < L.right && L.left < T.right && T.top < L.bottom && L.top < T.bottom) {
      t.style.bottom = `${Math.ceil(window.innerHeight - L.top + 8)}px`;
      return;
    }
  }
}
function vigiarToast() {
  const f = () => requestAnimationFrame(posToast);
  new MutationObserver(f).observe($("#toast"), { childList: true });
  new MutationObserver(f).observe($("#legend"), { childList: true, subtree: true });
  if (typeof ResizeObserver === "function") new ResizeObserver(f).observe($("#legend"));
  window.addEventListener("resize", f);
}
/** Telemóvel: a legenda do tabuleiro começa escondida; o botão (olho) mostra-a e esconde-a e a escolha fica neste aparelho.
 * No PC a legenda mostra-se sempre (o atributo só conta no CSS do telemóvel). */
const LEGENDA_KEY = "novo-legenda";
function setLegenda(on) {
  $("#board-wrap").toggleAttribute("data-legenda", on);
  const b = $("#lg-btn");
  b.setAttribute("aria-pressed", on ? "true" : "false");
  b.setAttribute("aria-label", on ? "Esconder a legenda" : "Mostrar a legenda");
}
function initLegenda() {
  setLegenda(lsGet(LEGENDA_KEY) === "1");
  $("#lg-btn").onclick = () => { const on = !$("#board-wrap").hasAttribute("data-legenda"); lsSet(LEGENDA_KEY, on ? "1" : "0"); setLegenda(on); };
}
async function boot() {
  vigiarToast();
  initLegenda();
  TEL_MQ.addEventListener("change", () => renderMontar());          // rodar o telemóvel / mudar a janela: os textos curtos
  $$("#tabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.tab)));
  initSearch();
  $("#lb-close").onclick = () => { $("#lightbox").hidden = true; };
  $("#lightbox").addEventListener("click", (e) => { if (e.target.id === "lightbox" || e.target.classList.contains("lb-body")) $("#lightbox").hidden = true; });
  document.addEventListener("keydown", onKey);
  document.addEventListener("keyup", (e) => { if (S.ced) rcKey(e); });
  corApply(corGet());
  initMenu();
  initHist();
  initPointer();
  initVista();
  initArrasto();
  initPngMenu("img", PNG_OPTS_NOVO);                                 // F6: botão direito numa miniatura de peça
  // F2c: o rótulo do alvo segue o zoom pelo caminho que board.js já usa (setView escreve a viewBox) e o tamanho do tabuleiro
  new MutationObserver(updateAlvoTag).observe(svg(), { attributes: true, attributeFilter: ["viewBox"] });
  window.addEventListener("resize", updateAlvoTag);
  connectEvents();
  renderMontar();
  let st;
  try { st = await api("/api/status"); } catch (e) { S.erro = e.message; renderMontar(); return; }
  if (st.estado !== "pronto") {
    S.preparando = true; S.prep = st.preparacao; renderPrep();
    const poll = setInterval(async () => {
      try {
        const s2 = await api("/api/status");
        if (s2.estado === "pronto") { clearInterval(poll); S.preparando = false; if (document.body.dataset.ready !== "1") boot2(); }
        else { S.prep = s2.preparacao || S.prep; renderPrep(); }
      } catch (e) { /* a reiniciar */ }
    }, 3000);
    return;
  }
  await boot2();
}
boot();
