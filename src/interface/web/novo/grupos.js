/* GUI nova, grupos soltos no tabuleiro (F4, B4, etapa 1: desenho e lista; docs/gui/redesenho/F4_PLANO.md §1, §2, §4).
 * Carregado ANTES de novo.js: só declara funções (nada corre aqui); ``S``, ``h``, ``s``, ``api``, ``post``, ``ico``, ``plural``,
 * ``renderMontar``, ``drawLegend``, ``drawProgress``, ``toast`` e ``showCell`` vêm de core.js, board.js e novo.js e só se usam
 * depois de a página arrancar. Estado em ``S``: ``grupos`` (resposta de GET /api/grupos), ``vista`` («pecas» | «grupos»,
 * o comutador) e ``grupoSel`` (o grupo escolhido).
 *
 * - Q1 b: só o grupo escolhido (na vista «Grupos soltos») leva a imagem ``/api/grupos/{gid}.png?rot=``, o contorno violeta
 *   e a sombra; os outros grupos mostrados ficam com o contorno violeta ténue. Q4 b: o lugar provável a tracejado.
 * - A camada ``#lyr-grupos`` está por baixo dos alvos das sugestões (``#lyr-seguinte``, ``#lyr-alvo``) e não apanha o toque:
 *   o toque numa célula de um grupo passa por ``grupoEm`` em ``S.onBoardTap``.
 * - «Pré-visualizar» (Q3; antes «Mostrar no tabuleiro») grava a posição inicial com o centro da vista e, desde 2026-11-29,
 *   entra no desfazer (o inverso é «Tirar do tabuleiro»); num grupo já no tabuleiro o botão é «Localizar» (centra e pisca).
 * - «Tirar do tabuleiro» (2026-11-29): o X vermelho no canto do grupo escolhido e o botão do painel; ``POST …/tirar`` escreve
 *   uma linha ``oculto`` e o grupo volta à lista (o desfazer é ``…/mover`` com ``repor``).
 * - Sem seleção (2026-11-29, item c): um grupo só mostrado tem contorno violeta tracejado, véu leve e a etiqueta «solto»; um
 *   grupo fixado é peça do tabuleiro como as outras (sem contorno).
 * - Os textos não mostram P####, G#### nem «âncora» (ESPEC §6): os ids só vão para atributos ``data-*`` e URLs.
 * - Etapa 2: mover e «Rodar» (±90). Desde 2026-12-01 (ajustes da GUI, ponto 1) o grupo ESCOLHIDO arrasta-se logo (rato
 *   ou um dedo), sem o botão «Mover»: o board.js recebe o ``pointerdown`` como sempre e, quando o ponteiro único passa
 *   o limiar de movimento, pergunta a ``S.onDragClaim``; se o ponteiro começou no grupo escolhido, o arrasto é do grupo
 *   e o pan não acontece. O toque simples / duplo continua do board.js (sem movimento não há pergunta) e um 2.º dedo
 *   abandona o arrasto do grupo (o grupo volta) e o board.js faz a pinça com os dois. Fora do grupo escolhido, ou sem
 *   grupo escolhido, nada muda. Ctrl+arrastar (rato) continua a mover qualquer grupo mostrado, intercetando o
 *   ``pointerdown`` em captura, antes de board.js. O arrasto encaixa às células com um ``transform`` no grupo e valida
 *   no cliente com o que já tem (tabuleiro, outros grupos): uma posição inválida volta atrás sem POST. Só uma posição
 *   válida escreve (``POST …/mover``, que copia o ``rodado`` da linha atual; «Rodar» manda ``{rodar}``). O desfazer é o
 *   ``mover`` inverso com a ``anterior`` da resposta e o ``rodado`` explícito dela.
 * - Etapa 3: «Fixar aqui» (confirmação de um clique, Q8 a; ``POST …/fixar`` sem corpo), o aviso depois de fixar (Q9 c: contorno
 *   âmbar nas células das peças que discordam, «Esta peça diz outra rotação», «Desfazer» = ``unanchor``) em ``S.fixado``, e o
 *   encaixe do arrasto pela célula debaixo do ponteiro (B2). «Tirar o grupo inteiro do lugar» é o do painel da peça (F2):
 *   desde 2026-11-29 o grupo volta à lista dos grupos soltos (a Q10 a, «fica onde estava fixado», foi invertida).
 *   Estado novo: ``S.fixarConf`` (o grupo à espera da confirmação) e ``S.fixado`` ({n, confianca, discordam: [[l, c]]}). */
"use strict";

const GRP_VIOLETA = "#b9a3ff";
const grupo = (gid) => ((S.grupos && S.grupos.grupos) || []).find((g) => g.id === gid) || null;
const grupoEscolhido = () => (S.vista === "grupos" && S.grupoSel ? grupo(S.grupoSel) : null);
/** «3», «3 e 7», «3, 7 e 9». */
function listaE(xs) {
  const a = xs.map(String);
  return a.length <= 1 ? a.join("") : `${a.slice(0, -1).join(", ")} e ${a[a.length - 1]}`;
}
const mesmaPos = (a, b) => !!a && !!b && JSON.stringify(a.footprint) === JSON.stringify(b.footprint);

// ------------------------------------------------------------ dados (uma recarga de cada vez; um pedido a meio repete-se uma vez)
let gruposP = null, gruposDeNovo = false;
function loadGrupos() {
  if (gruposP) { gruposDeNovo = true; return gruposP; }
  gruposP = (async () => {
    try {
      do {
        gruposDeNovo = false;
        // os dois ao mesmo tempo, e os dados novos entram com o redesenho (2026-12-22: entre um pedido e o outro o grupo já tinha
        // a posição nova e o desenho ainda a antiga)
        const [g, p] = await Promise.allSettled([api("/api/grupos"), api("/api/grupos/propostas")]);  // F4b: os grupos a confirmar
        if (g.status === "fulfilled") { S.grupos = g.value; S.gruposErro = null; } else S.gruposErro = g.reason.message;
        S.propostas = p.status === "fulfilled" ? p.value : null;
        if (S.grupoSel && !grupo(S.grupoSel)) S.grupoSel = null;
        if (S.fixado && S.fixado.gid && grupo(S.fixado.gid)) S.fixado = null;      // M1: solto por outro caminho: o cartão e o contorno acabam
        drawGrupos(); drawVistaSw(); drawProgress(); drawLegend();
        carregarPngs();
        if (S.vista === "grupos" && S.tab === "montar") renderMontar();
      } while (gruposDeNovo);
    } finally { gruposP = null; }
  })();
  return gruposP;
}

// ------------------------------------------------------------ comutador «Peça a peça · N | Grupos soltos · N»
function drawVistaSw() {
  const sw = $("#vista-sw");
  if (!sw) return;
  const nP = typeof queue === "function" ? queue().length : 0;
  const nG = S.grupos ? S.grupos.n_grupos : gruposSoltosMontar().grupos;
  const bp = $("#vista-pecas"), bg = $("#vista-grupos");
  bp.textContent = `Peça a peça · ${nP}`;
  // F4b: os grupos por confirmar num distintivo (o rótulo inteiro não cabia no comutador a 1366 nem a 390 px)
  const nP2 = porResponder().length;
  bg.textContent = `Grupos soltos · ${nG}`;
  if (nP2) {
    const t = `${plural(nP2, "grupo", "grupos")} a confirmar`;
    bg.append(h("span", { class: "vista-badge", title: t, "aria-label": t }, String(nP2)));
  }
  bp.setAttribute("aria-pressed", S.vista === "pecas" ? "true" : "false");
  bg.setAttribute("aria-pressed", S.vista === "grupos" ? "true" : "false");
  // telemóvel (2026-12-01): o mesmo comutador num ícone no topo; premido = a ver os grupos soltos
  const bt = $("#vista-tel"), nt = $("#vista-tel-n");
  if (bt) {
    const lab = S.vista === "grupos" ? `Peça a peça · ${nP} (a ver os grupos soltos)` : `Grupos soltos · ${nG}` + (nP2 ? ` (${plural(nP2, "grupo", "grupos")} a confirmar)` : "");
    bt.setAttribute("aria-pressed", S.vista === "grupos" ? "true" : "false");
    bt.setAttribute("aria-label", lab); bt.title = lab;
    nt.hidden = !nP2; nt.textContent = nP2 ? String(nP2) : "";
  }
}
function setVista(v) {
  if (S.vista === v) return;
  S.vista = v;
  if (v === "grupos" && !S.grupos) loadGrupos().catch(() => {});      // ainda não chegaram (carregam em fundo depois do «pronto»)
  drawVistaSw(); drawGrupos(); renderMontar();
}
function initVista() {
  $("#vista-pecas").onclick = () => setVista("pecas");
  $("#vista-grupos").onclick = () => setVista("grupos");
  $("#vista-tel").onclick = () => setVista(S.vista === "grupos" ? "pecas" : "grupos");
  drawVistaSw();
}

// ------------------------------------------------------------ tabuleiro (camada #lyr-grupos)
/** O contorno da união das células (só as arestas que não têm vizinha do mesmo grupo). */
function contornoD(fp) {
  const set = new Set(fp.map(([l, c]) => `${l},${c}`));
  let d = "";
  for (const [l, c] of fp) {
    const x0 = c - 1, x1 = c, y0 = (l - 1) * S.hr, y1 = l * S.hr;
    if (!set.has(`${l - 1},${c}`)) d += `M${x0} ${y0}H${x1}`;
    if (!set.has(`${l + 1},${c}`)) d += `M${x0} ${y1}H${x1}`;
    if (!set.has(`${l},${c - 1}`)) d += `M${x0} ${y0}V${y1}`;
    if (!set.has(`${l},${c + 1}`)) d += `M${x1} ${y0}V${y1}`;
  }
  return d;
}
function celulasEl(fp, klass, dx = 0, dy = 0) {
  const g = s("g", { class: klass });
  for (const [l, c] of fp) {
    g.append(s("rect", { x: (c - 1 + dx).toFixed(3), y: ((l - 1) * S.hr + dy * S.hr).toFixed(3), width: 1, height: S.hr.toFixed(4), class: "grupo-cel" }));
  }
  return g;
}
/** O deslocamento do arrasto em curso (em células) para o grupo ``id``: [dl, dc]. */
const pendente = (id) => (arrasto && arrasto.gid === id ? [arrasto.dl, arrasto.dc] : [0, 0]);
/** Põe (ou tira, se for 0 0) o ``transform`` que mostra o grupo deslocado ``dl`` linhas e ``dc`` colunas. */
function deslocar(el, dl, dc) {
  if (!el) return;
  if (!dl && !dc) el.removeAttribute("transform");
  else el.setAttribute("transform", `translate(${dc} ${(dl * S.hr).toFixed(4)})`);
}
/** O endereço da imagem de um grupo: só muda quando a imagem muda (``a=`` do servidor, 2026-12-22). Antes levava a versão do
 *  tabuleiro: cada peça posta descarregava de novo as imagens de todos os grupos, em todas as janelas. */
// F5: mais o contador das peças do grupo (S.pecaV): um recorte gravado numa peça muda só a imagem dos grupos dela
const pngUrl = (g) => `${g.imagem.url}${S.dv ? `&v=${S.dv}` : ""}` + ((g.pecas || []).some((p) => S.pecaV[p.id]) ? `.${(g.pecas || []).reduce((a, p) => a + (S.pecaV[p.id] || 0), 0)}` : "");
/** F5: uma peça mudou: os grupos que a têm redesenham-se e as imagens deles pedem-se de novo (as outras ficam). */
function gruposPecaMudou(pid) {
  const gs = ((S.grupos && S.grupos.grupos) || []).filter((g) => (g.pecas || []).some((p) => p.id === pid));
  if (!gs.length) return;
  if (typeof drawGrupos === "function") drawGrupos();
  if (S.tab === "montar" && S.vista === "grupos" && !S.busy && !S.ced) renderMontar();
  carregarPngs();
}
const pngsOk = () => S.pngs || (S.pngs = new Set());               // endereços já descarregados (cache do browser)
let pngsP = null, pngsDeNovo = false;
/** F4b (b): descarrega em fundo, uma de cada vez, as imagens dos grupos mostrados no tabuleiro e as miniaturas das linhas da
 *  lista que estão na área visível (``IntersectionObserver``, :func:`observarThumbs`); só depois do «pronto» e do 1.º detalhe
 *  (o servidor ainda lhes dá a vez ao detalhe, ``after_detail``). Com a lista fechada ou fora da vista, um grupo que não está
 *  no tabuleiro não pede nada. Cada uma que chega liga-se ao seu ``<image>``/``<img>`` no sítio, sem redesenhar a camada
 *  (um arrasto em curso não perde o elemento). */
const thumbsVis = () => S.thumbsVis || (S.thumbsVis = new Set());   // ids dos grupos cuja miniatura está na área visível
/** Endereços que falharam 3 vezes: não se repetem até o tabuleiro mudar (2026-12-23: o endereço já não muda com ele). */
function pngsFalhou() {
  if (S.pngsFalhouV !== S.ver || !S.pngsFalhou) { S.pngsFalhou = new Set(); S.pngsFalhouV = S.ver; }
  return S.pngsFalhou;
}
const PNG_RECUO_MS = [500, 1500];                                      // B3: 2 novas tentativas com recuo, depois erro para o registo
/** Uma imagem: descarrega e descodifica, com 2 novas tentativas; a falha final vai para o registo (``console.error`` →
 *  ``erro_cliente``) e o endereço fica em ``pngsFalhou``. Devolve true se chegou. */
async function descarregarPng(u) {
  for (let i = 0; ; i++) {
    try {
      const im = new Image();
      im.src = u;
      await im.decode();
      if (!im.naturalWidth) throw new Error("imagem vazia");
      return true;
    } catch (e) {
      if (i >= PNG_RECUO_MS.length) {
        pngsFalhou().add(u);
        console.error(`imagem do grupo falhou 3 vezes: ${u} (${e && e.message ? e.message : e})`);
        return false;
      }
      await new Promise((r) => setTimeout(r, PNG_RECUO_MS[i]));
    }
  }
}
function carregarPngs() {
  if (document.body.dataset.ready !== "1" || !(S.pngsLivre || document.body.dataset.detail)) return;
  if (pngsP) { pngsDeNovo = true; return pngsP; }
  pngsP = (async () => {
    // B (2026-11-25): sem esta espera, com tudo já em cache o corpo acabava antes de ``pngsP`` ser atribuído: o ``finally``
    // corria primeiro e ``pngsP`` ficava para sempre com uma promessa já resolvida; daí em diante nenhuma imagem nova se pedia
    await null;
    try {
      do {
        pngsDeNovo = false;
        // os mostrados primeiro (a camada do tabuleiro), depois só as miniaturas visíveis na lista
        const todos = ((S.grupos && S.grupos.grupos) || []).filter((g) => g.imagem && g.imagem.url);
        const pedir = todos.filter((x) => x.mostrado && x.footprint).concat(todos.filter((x) => !(x.mostrado && x.footprint) && thumbsVis().has(x.id)));
        for (const g of pedir) {
          const u = pngUrl(g);
          if (pngsOk().has(u) || pngsFalhou().has(u)) continue;
          if (!(await descarregarPng(u))) continue;
          pngsOk().add(u);
          for (const el of document.querySelectorAll("#lyr-grupos image.grupo-img")) if (el.getAttribute("data-url") === u) el.setAttribute("href", u);
          for (const el of document.querySelectorAll("img.grp-thumb")) if (el.getAttribute("data-url") === u) el.setAttribute("src", u);
        }
        // F4b: a imagem do cartão de grupo do Montar, com a mesma regra (só depois do 1.º detalhe, uma de cada vez)
        for (const el of [...document.querySelectorAll("img.grp-cartao-png[data-url]")]) {
          const u = el.getAttribute("data-url");
          if (!u || pngsFalhou().has(u)) continue;
          if (!pngsOk().has(u)) {
            if (!(await descarregarPng(u))) continue;
            pngsOk().add(u);
          }
          for (const x of document.querySelectorAll("img.grp-cartao-png")) if (x.getAttribute("data-url") === u) x.setAttribute("src", u);
        }
      } while (pngsDeNovo);
    } finally { pngsP = null; }
  })();
  return pngsP;
}
let thumbObs = null;
/** Liga o ``IntersectionObserver`` às miniaturas da lista (chamado depois de cada desenho da lista): uma que entra na área
 *  visível junta-se a ``thumbsVis`` e pede-se em fundo; uma que sai deixa de contar (o que já veio fica na cache). */
function observarThumbs(raiz) {
  if (thumbObs) thumbObs.disconnect();
  thumbsVis().clear();
  if (typeof IntersectionObserver === "undefined") return;
  thumbObs = new IntersectionObserver((es) => {
    let novo = false;
    for (const e of es) {
      const id = e.target.getAttribute("data-grupo-thumb");
      if (e.isIntersecting) { if (!thumbsVis().has(id)) { thumbsVis().add(id); novo = true; } } else thumbsVis().delete(id);
    }
    if (novo) carregarPngs();
  });
  for (const el of raiz.querySelectorAll("img.grp-thumb")) thumbObs.observe(el);
}
function grupoEl(g, esc) {
  const klass = ["grupo", esc ? "escolhido" : "tenue", g.sobreposto ? "sobreposto" : ""].filter(Boolean).join(" ");
  const el = s("g", { class: klass, "data-grupo": g.id, "data-n": g.n });
  const fp = g.footprint;
  if (esc) el.append(celulasEl(fp, "grupo-sombra", 0.05, 0.08));  // a sombra: as células deslocadas (em unidades do tabuleiro, não px)
  el.append(celulasEl(fp, "grupo-fundo"));
  const im = g.imagem, p = g.posicao;                                  // F4b (b): a imagem em todos os grupos mostrados, não só no escolhido
  if (im && p) {
    const [r0, q0] = im.origem_local, [rn, cn] = im.celulas_n, m = im.margem, u = pngUrl(g);
    const at = { class: "grupo-img", "data-url": u, preserveAspectRatio: "none",
      x: (p.c0 + q0 - 1 - m).toFixed(3), y: ((p.l0 + r0 - 1 - m) * S.hr).toFixed(3), width: (cn + 2 * m).toFixed(3), height: ((rn + 2 * m) * S.hr).toFixed(3) };
    if (pngsOk().has(u)) at.href = u;                                    // só com a imagem já descarregada em fundo (carregarPngs)
    el.append(s("image", at));
  }
  el.append(s("path", { class: "grupo-contorno", d: contornoD(fp) }));
  // item c (2026-11-29): a etiqueta «solto» por cima do grupo (esconde-se abaixo do limiar de texto, como a do alvo)
  const ls = fp.map((x) => x[0]), cs = fp.map((x) => x[1]);
  const cx = (Math.min(...cs) - 1 + Math.max(...cs)) / 2, ty = (Math.min(...ls) - 1) * S.hr - 0.04;
  const tag = s("g", { class: "solto-tag", transform: `translate(${cx} ${ty})` });
  tag.append(s("rect", { x: -0.42, y: -0.3, width: 0.84, height: 0.3, rx: 0.06 }), s("text", { x: 0, y: -0.09 }, document.createTextNode("solto")));
  el.append(tag);
  const [dl, dc] = pendente(g.id);
  deslocar(el, dl, dc);
  return el;
}
/** Item a (2026-11-29): o X vermelho do grupo escolhido (só mostrado, nunca fixado; escondido durante um arrasto). Fica na
 *  camada ``#lyr-grupo-x``, por cima de todas (a grelha e os alvos tapavam o toque). Desde 2026-12-01 (ponto 2) fica FORA
 *  do canto superior esquerdo do retângulo do grupo, afastado da saliência das peças, e o tamanho segue a peça
 *  (:func:`updateGrupoX`); o círculo de toque (transparente) pode ser maior do que o X à vista. */
function grupoXEl(g) {
  const fp = g.footprint, ls = fp.map((x) => x[0]), cs = fp.map((x) => x[1]), k = 0.38;
  const x = s("g", { class: "grupo-x", id: "g-x", role: "button", tabindex: "0", "aria-label": "Tirar do tabuleiro", "data-grupo-x": g.id,
    "data-x": Math.min(...cs) - 1, "data-y": ((Math.min(...ls) - 1) * S.hr).toFixed(4) });
  // em unidades do X (raio 1): updateGrupoX põe a escala, o lugar e o raio do círculo de toque
  x.append(s("title", {}, document.createTextNode("Tirar do tabuleiro")), s("circle", { class: "grupo-x-toque", cx: 0, cy: 0, r: 1 }),
    s("circle", { class: "grupo-x-ver", cx: 0, cy: 0, r: 1 }), s("path", { d: `M${-k} ${-k}L${k} ${k}M${k} ${-k}L${-k} ${k}` }));
  // o toque não chega ao board.js (nem pan nem toque no tabuleiro): só o clique tira
  x.addEventListener("pointerdown", (e) => { e.stopPropagation(); e.preventDefault(); });
  x.addEventListener("click", (e) => { e.stopPropagation(); tirarGrupo(g.id); });
  x.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tirarGrupo(g.id); } });
  return x;
}
// Ponto 2 (2026-12-01): o X tem um tamanho fixo em relação à peça (raio = GRP_X_FRAC da célula) num intervalo de zoom;
// abaixo de GRP_X_MIN_PX de raio esconde-se (como a etiqueta «solto»), acima de GRP_X_MAX_PX fica nesse tamanho. O toque
// usa um círculo transparente de pelo menos GRP_X_TOQUE_PX de raio. O centro fica fora do retângulo do grupo: GRP_X_FOLGA
// da célula para lá do canto (a saliência das peças) mais o raio de toque, nas duas direções, por isso nem o X nem o
// círculo de toque entram no retângulo do grupo alargado pela folga.
const GRP_X_FRAC = 0.2, GRP_X_MIN_PX = 10, GRP_X_MAX_PX = 24, GRP_X_TOQUE_PX = 16, GRP_X_FOLGA = 0.22;
/** O tamanho e o lugar do X do grupo escolhido para a vista atual (chamado em ``updateAlvoTag``, a cada mudança da
 *  ``viewBox``): ``data-px`` = raio à vista em px, classe ``longe`` = escondido. */
function updateGrupoX() {
  const x = $("#g-x"), r = svgRect();
  if (!x || !r.width || !S.vb || !S.vb.w) return;
  const k = S.vb.w / r.width;                                            // unidades do tabuleiro por px de ecrã
  const rpx = GRP_X_FRAC / k;                                            // o raio que segue a peça, em px de ecrã
  const longe = rpx < GRP_X_MIN_PX;
  x.classList.toggle("longe", longe);
  x.dataset.px = Math.min(rpx, GRP_X_MAX_PX).toFixed(1);
  if (longe) return;
  const rv = Math.min(rpx, GRP_X_MAX_PX) * k, rt = Math.max(rv, GRP_X_TOQUE_PX * k);   // raios em unidades do tabuleiro
  const cx = Number(x.dataset.x) - GRP_X_FOLGA - rt, cy = Number(x.dataset.y) - GRP_X_FOLGA * S.hr - rt;
  x.setAttribute("transform", `translate(${cx.toFixed(4)} ${cy.toFixed(4)}) scale(${rv.toFixed(5)})`);
  const t = x.querySelector(".grupo-x-toque");
  if (t) t.setAttribute("r", (rt / rv).toFixed(4));
}
/** O lugar provável do grupo escolhido (Q4 b): contorno tracejado, véu violeta e o rótulo; some quando o grupo já lá está. */
function provavelEl(g) {
  const lp = g.lugar_provavel;
  if (!lp || (g.mostrado && mesmaPos(g, lp))) return null;
  const el = s("g", { class: "grupo-provavel", "data-grupo": g.id });
  el.append(celulasEl(lp.footprint, "grupo-fundo"));
  el.append(s("path", { class: "grupo-contorno", d: contornoD(lp.footprint) }));
  const ls = lp.footprint.map((x) => x[0]), cs = lp.footprint.map((x) => x[1]);
  const x = (Math.min(...cs) - 1 + Math.max(...cs)) / 2, y = (Math.min(...ls) - 1) * S.hr - 0.12;
  const tag = s("g", { class: "prov-tag", transform: `translate(${x} ${y})` });
  tag.append(s("rect", { x: -0.8, y: -0.42, width: 1.6, height: 0.36, rx: 0.08 }), s("text", { x: 0, y: -0.17 }, document.createTextNode("Lugar provável")));
  el.append(tag);
  return el;
}
function drawGrupos() {
  const L = $("#lyr-grupos");
  if (!L) return;
  if (S.fixarConf && S.grupoSel !== S.fixarConf) S.fixarConf = null;
  L.replaceChildren();
  const LX = $("#lyr-grupo-x");
  if (LX) LX.replaceChildren();
  const G = S.grupos;
  if (!G || !S.board) return;
  const esc = grupoEscolhido();
  for (const g of G.grupos) if (g.mostrado && g.footprint) L.append(grupoEl(g, !!esc && esc.id === g.id));
  if (LX && esc && esc.mostrado && esc.footprint) LX.append(grupoXEl(esc));
  const pv = esc ? provavelEl(esc) : null;
  if (pv) L.append(pv);
  if (avisoVisivel()) {                                                      // Q9 c: a peça que discorda, a âmbar com traço próprio e a etiqueta
    const av = celulasEl(S.fixado.discordam, "grupo-aviso");
    for (const [l, c] of S.fixado.discordam) {
      const tag = s("g", { class: "aviso-tag", transform: `translate(${c - 0.5} ${(l - 1) * S.hr - 0.04})` });      // por cima da célula, não dentro dela
      tag.append(s("rect", { x: -0.62, y: -0.3, width: 1.24, height: 0.3, rx: 0.06 }), s("text", { x: 0, y: -0.09 }, document.createTextNode("outra rotação")));
      av.append(tag);
    }
    L.append(av);
  }
  // B3: um redesenho com um endereço novo (outra versão, outra rotação) pede-o já, sem esperar pela recarga dos grupos
  for (const el of L.querySelectorAll("image.grupo-img:not([href])")) {
    const u = el.getAttribute("data-url");
    if (u && !pngsFalhou().has(u)) { carregarPngs(); break; }
  }
  if (S.grupoLoc !== S.grupoSel) S.grupoLoc = null;
  if (S.grupoLoc) {                                                          // item d: «Localizar» pisca o contorno uma vez
    const el = L.querySelector(`.grupo[data-grupo="${S.grupoLoc}"]`);
    if (el) {
      const rm = reducedMotion();
      el.dataset.localizado = rm ? "marca" : "pisca";
      el.classList.add(rm ? "localizado" : "pisca");
      // sem animações a marca fica enquanto o grupo estiver escolhido (um redesenho não a tira)
      if (!rm) el.addEventListener("animationend", () => { el.classList.remove("pisca"); S.grupoLoc = null; }, { once: true });
    }
  }
  if (typeof updateAlvoTag === "function") updateAlvoTag();                   // a etiqueta esconde-se abaixo do limiar de texto
  if (typeof drawLegend === "function") drawLegend();                          // a entrada da legenda só com o aviso à vista
}
/** O aviso do fixar (contorno, etiqueta, legenda) só se vê na vista «Grupos soltos» e com peças que discordam. */
const avisoVisivel = () => !!S.fixado && S.fixado.discordam.length > 0 && S.vista === "grupos";
/** O grupo mostrado que contém a célula (para o toque no tabuleiro), ou null. */
function grupoEm(l, c) {
  const G = S.grupos;
  if (!G) return null;
  return G.grupos.find((g) => g.mostrado && g.footprint && g.footprint.some((x) => x[0] === l && x[1] === c)) || null;
}
/** A legenda do grupo solto (só quando há algum no tabuleiro). */
function legendaGrupo(L) {
  if (avisoVisivel()) {
    const sa = s("svg", { class: "lg-sw", viewBox: "0 0 1 1", "aria-hidden": "true" });
    sa.append(s("rect", { x: 0.1, y: 0.1, width: 0.8, height: 0.8, class: "lg-aviso" }));
    L.append(h("span", { class: "lg", "data-legend": "grupo_aviso" }, sa, "Peça que diz outra rotação"));
  }
  if (!S.grupos || !S.grupos.n_mostrados) return;
  const sw = s("svg", { class: "lg-sw", viewBox: "0 0 1 1", "aria-hidden": "true" });
  sw.append(s("rect", { x: 0.1, y: 0.1, width: 0.8, height: 0.8, class: "lg-grupo" }));
  L.append(h("span", { class: "lg", "data-legend": "grupo_solto" }, sw, "Grupo solto (tracejado): ainda não conta como montado"));
}
/** Contagem vinda do /api/montar enquanto o /api/grupos não chegou. */
const gruposSoltosMontar = () => ((S.montar && S.montar.fora_da_fila && S.montar.fora_da_fila.grupos_soltos) || { grupos: 0, pecas: 0 });
const gruposTopo = () => { const n = S.grupos ? S.grupos.n_pecas : gruposSoltosMontar().pecas; return n ? ` · ${n} em grupos soltos` : ""; };

// ------------------------------------------------------------ painel (lista e grupo escolhido)
function estadoGrupo(g) {
  if (g.sobreposto) return "por cima de peças já montadas";
  return g.mostrado ? "ainda sem lugar certo no puzzle" : "ainda fora do tabuleiro";
}
function escolherGrupo(gid) {
  if (S.grupoSel !== gid) { S.grupoAviso = null; S.fixarConf = null; S.grupoReport = null; }
  S.grupoSel = gid; S.vista = "grupos";
  drawVistaSw(); drawGrupos(); renderMontar();
  const t = $("#tab-montar"); if (t) t.scrollTop = 0;
}
function voltarLista() { S.grupoSel = null; S.grupoReport = null; S.grupoAviso = null; S.fixarConf = null; drawGrupos(); renderMontar(); }
/** «Pré-visualizar» (Q3; antes «Mostrar no tabuleiro»): grava a posição inicial (o servidor escolhe perto do centro da vista)
 * e deixa o desfazer (2026-11-29: o inverso é «Tirar do tabuleiro»). Num grupo que já está no tabuleiro é «Localizar»: não
 * escreve nada, centra a vista no grupo e faz o contorno piscar uma vez (com ``prefers-reduced-motion`` fica marcado). */
async function mostrarGrupo(gid) {
  const g0 = grupo(gid);
  if (g0 && g0.mostrado && g0.footprint && g0.footprint.length) { localizarGrupo(g0); return; }
  if (S.busy) return;
  const v = S.vb, centro = [(v.y + v.h / 2) / S.hr + 0.5, v.x + v.w / 2 + 0.5];
  const n = g0 ? g0.n : 0;
  lockButtons(true);
  try {
    await post(`/api/grupos/${gid}/mostrar`, { centro });
    const msg = `Grupo de ${pecasTxt(n)} no tabuleiro, só para ver.`;
    S.undo = { tipo: "grupo_mostrar", painel: true, msg, depois: loadGrupos, inversa: [{ url: `/api/grupos/${gid}/tirar`, body: {} }] };
    S.fixado = null; S.grupoAviso = null;
    toastUndo(msg);
  } catch (e) { toast(e.message, true); return; } finally { lockButtons(false); }
  S.grupoSel = gid; S.vista = "grupos";
  await loadGrupos();
  const g = grupo(gid);
  if (g && g.footprint && g.footprint.length) showCell(g.footprint[0][0], g.footprint[0][1]);
  drawVistaSw();
}
/** «Localizar» (item d): escolhe o grupo, centra a vista nele (``showCell`` forçado no centro do grupo) e pisca o contorno. */
function localizarGrupo(g) {
  const ls = g.footprint.map((x) => x[0]), cs = g.footprint.map((x) => x[1]);
  S.grupoSel = g.id; S.vista = "grupos"; S.grupoLoc = g.id;
  drawVistaSw(); drawGrupos(); renderMontar();
  showCell(Math.round((Math.min(...ls) + Math.max(...ls)) / 2), Math.round((Math.min(...cs) + Math.max(...cs)) / 2), true);
}
/** «Tirar do tabuleiro» (item a, 2026-11-29): o grupo mostrado (nunca um fixado) sai do tabuleiro e volta à lista; o
 * desfazer põe-no outra vez onde estava (``…/mover`` com ``repor`` e a ``anterior`` da resposta). */
async function tirarGrupo(gid) {
  const g = grupo(gid);
  if (!g || S.busy) return;
  const n = g.n;
  lockButtons(true);
  S.fixarConf = null;
  try {
    const r = await post(`/api/grupos/${gid}/tirar`, {});
    const a = r.anterior, msg = `Grupo de ${pecasTxt(n)} tirado do tabuleiro: voltou à lista.`;
    S.undo = { tipo: "grupo_tirar", painel: true, msg, depois: loadGrupos,
      inversa: [{ url: `/api/grupos/${gid}/mover`, body: { l0: a.l0, c0: a.c0, rot: a.rot, mirror: !!a.mirror, rodado: !!a.rodado, repor: true } }] };
    S.fixado = null; S.grupoAviso = null;
    if (S.grupoSel === gid) S.grupoSel = null;                          // de volta à lista, onde o grupo está agora
    toastUndo(msg);
  } catch (e) { S.grupoAviso = e.message; toast(e.message, true); }
  finally { lockButtons(false); }
  await loadGrupos();
  renderMontar();
  const t = $("#tab-montar"); if (t) t.scrollTop = 0;
}
/** O pedido inverso de uma escrita de posição: um ``mover`` de volta à ``anterior`` da resposta, com o ``rodado`` dela
 * explícito (o desfazer de um «Rodar» repõe o valor antigo, C1). */
function undoGrupo(gid, msg, ant) {
  return { tipo: "grupo", painel: true, msg, depois: loadGrupos,
    inversa: [{ url: `/api/grupos/${gid}/mover`, body: { l0: ant.l0, c0: ant.c0, rot: ant.rot, rodado: !!ant.rodado } }] };
}
/** Uma escrita de posição desfazível (``POST …/mover``): trava os botões, grava, deixa a faixa «Desfazer» e recarrega os
 * grupos. ``antes``: um passo a fazer primeiro (mostrar o grupo). Devolve true se gravou. Uma recusa do servidor fica no
 * painel (``S.grupoAviso``) e num aviso; a posição não muda. */
async function gravarGrupo(gid, body, msg, antes = null) {
  if (S.busy) return false;
  lockButtons(true);
  let ok = false;
  try {
    if (antes) await antes();
    const r = await post(`/api/grupos/${gid}/mover`, body);
    S.undo = undoGrupo(gid, msg, r.anterior);
    S.fixado = null;                                  // A1: o desfazer já não é o do fixar; o cartão acaba
    S.grupoAviso = null;
    toastUndo(msg);
    ok = true;
  } catch (e) { S.grupoAviso = e.message; toast(e.message, true); }
  finally { lockButtons(false); }
  await loadGrupos();
  return ok;
}
/** «Levar para o lugar provável»: leva o grupo (mostrando-o primeiro, se ainda não estava) à posição do candidato. A rotação é
 * a do solver, por isso manda ``rodado: false``; desfaz-se pela ``anterior``. */
async function levarGrupo(gid) {
  const g = grupo(gid), lp = g && g.lugar_provavel;
  if (!lp) return;
  const v = S.vb, centro = [(v.y + v.h / 2) / S.hr + 0.5, v.x + v.w / 2 + 0.5];
  const ok = await gravarGrupo(gid, { l0: lp.cell0[0], c0: lp.cell0[1], rot: lp.rot, rodado: false }, `Grupo de ${pecasTxt(g.n)} levado para o lugar provável.`,
    g.mostrado ? null : () => post(`/api/grupos/${gid}/mostrar`, { centro }));
  const g2 = grupo(gid);
  if (ok && g2 && g2.footprint && g2.footprint.length) showCell(g2.footprint[0][0], g2.footprint[0][1]);
}

// ------------------------------------------------------------ fixar (Q8 a, Q9 c) e o aviso
const pecasTxt = (n) => plural(n, "peça", "peças");
function pedirFixar(gid) {
  const g = grupo(gid);
  if (!g || g.sobreposto || S.busy) return;
  S.fixarConf = gid; S.grupoAviso = null;
  renderMontar();
  const c = $("#g-confirma"); if (c) c.scrollIntoView({ block: "nearest" });      // a pergunta inteira à vista (telemóvel)
}
function cancelarFixar() { S.fixarConf = null; renderMontar(); }
/** Fixar o grupo na posição em que está (o corpo do pedido é ignorado pelo servidor). A resposta diz que peças discordam; os ids
 * só servem para achar as células (a ordem de ``g.pecas`` é a de ``g.footprint``) e nunca vão para o texto. */
async function fixarGrupo(gid) {
  const g = grupo(gid);
  if (!g || S.busy) return;
  const celula = {};
  (g.pecas || []).forEach((p, i) => { celula[p.id] = g.footprint[i]; });
  const n = g.n;
  lockButtons(true);
  S.pendente = "A fixar o grupo…"; S.fixarConf = null; S.fixado = null;
  renderMontar();
  try {
    const r = await post(`/api/grupos/${gid}/fixar`, {});
    writeFailed(r);
    const dis = Object.entries(r.vizinhas_pecas || {}).filter(([, w]) => w === "discordam").map(([pid]) => celula[pid]).filter(Boolean);
    S.fixado = { gid, n, confianca: r.confianca, vizinhas: r.vizinhas, discordam: dis };
    const msg = `Grupo de ${pecasTxt(n)} fixado.`;
    // o desfazer é a inversa completa: ``unanchor`` (que, desde 2026-11-29, tira o grupo do tabuleiro) e um «Mover» com
    // ``repor`` para o mesmo sítio, com ``rodado: true`` se a rotação era a do Tiago (``rot_fonte`` tiago: voltar a fixar dá
    // tiago outra vez, M4, decisão do Tiago 2026-11-19; exceção à C1)
    const inversa = [confirmReq({ acao: "unanchor", section: gid })];
    if (r.posicao) {
      inversa.push({ url: `/api/grupos/${gid}/mover`, body: { l0: r.posicao.l0, c0: r.posicao.c0, rot: r.posicao.rot,
        mirror: !!r.posicao.mirror, rodado: r.rot_fonte === "tiago", repor: true } });
    }
    S.undo = { tipo: "fixar", gid, painel: true, msg, inversa,
      depois: async () => { S.fixado = null; S.grupoSel = gid; S.vista = "grupos"; await loadGrupos(); drawVistaSw(); } };
    S.pendente = null; S.grupoSel = null;
    toastUndo(msg);
  } catch (e) { S.pendente = null; S.grupoAviso = e.message; toast(e.message, true); }
  finally { lockButtons(false); }
  await afterWrite();                                  // 2026-12-15: fora dos botões presos (o «Desfazer» já responde)
  await loadGrupos();
  const t = $("#tab-montar"); if (t) t.scrollTop = 0;                  // o cartão do que aconteceu fica à vista
}
function fecharFixado() { S.fixado = null; drawGrupos(); renderMontar(); }
/** O cartão que fica depois de fixar: o que aconteceu, em palavras simples (o «Desfazer» é o da faixa, item g). */
function fixadoCartao() {
  const f = S.fixado;
  if (!f) return null;
  const nd = f.discordam.length;
  const box = h("div", { class: "card grp-fixado", id: "g-fixado", "data-confianca": f.confianca }, h("strong", {}, `Grupo de ${pecasTxt(f.n)} fixado.`));
  if (f.vizinhas === "discordam") {
    box.append(h("p", { class: "small aviso", id: "g-fixado-aviso", role: "alert" }, "As peças ao lado dizem outra rotação."),
      nd ? h("p", { class: "small", id: "g-fixado-esta" }, nd > 1 ? "Estas peças dizem outra rotação: estão marcadas a âmbar no tabuleiro." : "Esta peça diz outra rotação: está marcada a âmbar no tabuleiro.") : null);   // B2: sem células, não diz «marcada»
  }
  box.append(h("p", { class: "small muted", id: "g-fixado-rot" }, f.confianca === "confirmado" ? "A rotação está confirmada." : "A rotação ainda está por confirmar: vê na mesa se as peças estão nesta rotação."));
  const acts = h("div", { class: "actions" });
  acts.append(h("button", { type: "button", class: "btn", id: "g-fixado-ok", onclick: fecharFixado }, "Está bem"));
  box.append(acts);
  return box;
}

// ------------------------------------------------------------ mover (arrastar o grupo escolhido; Ctrl+arrastar) e rodar
/** «Rodar à esquerda / à direita» (±90). Ponto 1 (2026-12-01): também a meio de um arrasto (os botões do painel com um 2.º
 *  dedo, ou Q / E com o rato): primeiro grava o grupo onde está agora, se couber (uma escrita de «mover», com o seu
 *  desfazer), depois roda (outra escrita); se não couber, diz porquê e não roda. O arrasto acaba aí. */
async function rodarGrupo(gid, d) {
  S.grupoAviso = null;
  const g = grupo(gid);
  const a = arrasto && arrasto.gid === gid ? arrasto : null;
  if (a) {
    abandonarArrasto();
    if (g && (a.dl !== a.base[0] || a.dc !== a.base[1])) {
      const porque = motivoNaoCabe(gid, a.dl, a.dc);
      if (porque) { S.grupoAviso = porque; toast(porque, true); if (S.vista === "grupos") renderMontar(); return; }
      const p = g.posicao;
      if (!(await gravarGrupo(gid, { l0: p.l0 + a.dl, c0: p.c0 + a.dc, rot: p.rot }, `Grupo de ${pecasTxt(g.n)} movido.`))) return;
    }
  }
  await gravarGrupo(gid, { rodar: d }, `Grupo de ${pecasTxt(g ? g.n : 0)} rodado ${d < 0 ? "para a esquerda" : "para a direita"}.`);
}

/** Porque é que o grupo ``gid`` deslocado ``dl`` linhas e ``dc`` colunas não cabe (as frases do servidor, na mesma ordem:
 * fora da grelha, peça colocada, lugar marcado, outro grupo), ou null se cabe. É só um pré-teste: o servidor valida de novo. */
function motivoNaoCabe(gid, dl, dc) {
  const g = grupo(gid), B = S.board;
  if (!g || !g.footprint || !B) return null;
  const cel = g.footprint.map(([l, c]) => [l + dl, c + dc]);
  for (const [l, c] of cel) if (l < 1 || c < 1 || l > S.rows || c > S.cols) return "Não cabe aqui: sai do tabuleiro.";
  for (const [l, c] of cel) {
    const x = B.cells[l - 1][c - 1];
    if (x.estado === "colocada") return `Não cabe aqui: a linha ${l}, coluna ${c} já tem uma peça.`;
    if (x.estado === "ocupada_legado" && x.fonte !== "foto") return `Não cabe aqui: a linha ${l}, coluna ${c} está marcada como montada.`;
  }
  const meus = new Set(cel.map(([l, c]) => `${l},${c}`));
  for (const o of ((S.grupos && S.grupos.grupos) || [])) {
    if (o.id === gid || !o.mostrado || !o.footprint) continue;
    for (const [l, c] of o.footprint) if (meus.has(`${l},${c}`)) return `Não cabe aqui: fica por cima de outro grupo (linha ${l}, coluna ${c}).`;
  }
  return null;
}
/** O grupo mostrado que está na célula (l, c) tal como se vê (com o deslocamento do arrasto em curso), ou null. */
function grupoVisivelEm(l, c) {
  const G = S.grupos;
  if (!G) return null;
  const esc = grupoEscolhido();
  const nele = (g) => { const [dl, dc] = pendente(g.id); return g.mostrado && g.footprint && g.footprint.some((x) => x[0] + dl === l && x[1] + dc === c); };
  if (esc && nele(esc)) return esc;
  return G.grupos.find(nele) || null;
}

let arrasto = null, abandonarArrasto = () => {};
/** A célula (0-based: [linha, coluna]) debaixo de um ponto do ecrã. */
const celulaEm = (cx, cy) => { const p = clientToBoard(cx, cy); return [Math.floor(p.y / S.hr), Math.floor(p.x)]; };
/** O grupo escolhido que se pode arrastar diretamente (ponto 1): mostrado, com footprint, sem editor de pose aberto. */
function grupoArrastavel() {
  const g = grupoEscolhido();
  return g && g.mostrado && g.footprint && g.footprint.length && !S.pose && !S.fixarConf ? g : null;
}
function initArrasto() {
  const noTabuleiro = (e) => { const sv = svg(); return !!sv && (e.target === sv || sv.contains(e.target)); };
  const aplicar = () => {
    const a = arrasto;
    if (!a.el || !a.el.isConnected) a.el = $(`#lyr-grupos [data-grupo="${a.gid}"]`);
    deslocar(a.el, a.dl, a.dc);
    if (a.el) a.el.classList.toggle("invalido", !!(a.dl || a.dc) && !!motivoNaoCabe(a.gid, a.dl, a.dc));
  };
  const arrancar = (a) => { arrasto = a; svg().classList.add("arrastando-grupo"); aplicar(); };
  // Ctrl+arrastar (rato): captura em janela, corre antes do ``pointerdown`` de board.js e, ao parar a propagação, o pan
  // nem arranca. Um 2.º dedo durante um arrasto direto (ponto 1) abandona-o: o board.js, que tem os dois dedos, faz a pinça.
  window.addEventListener("pointerdown", (e) => {
    if (!noTabuleiro(e)) return;
    if (arrasto && arrasto.direto) {
      if (e.pointerType === "touch" || e.pointerType === "pen") abandonarArrasto();   // a pinça é do board.js
      return;
    }
    // um dedo primário novo com um arrasto por acabar: o ``pointerup`` do anterior perdeu-se; repõe o grupo e segue (M3)
    if (e.pointerType === "touch" && e.isPrimary && arrasto && arrasto.id !== e.pointerId) abandonarArrasto();
    if (arrasto) { e.stopPropagation(); e.preventDefault(); return; }       // um 2.º ponteiro durante o Ctrl+arrastar não faz pinça
    if (e.pointerType === "touch" && !e.isPrimary) return;                 // um 2.º dedo é do board.js (pinça), nunca arrasto (M2)
    if (S.gesto) return;                                                   // o board.js já tem um gesto em curso
    if (e.pointerType === "mouse" && e.button !== 0) return;
    if (!(e.pointerType === "mouse" && (e.ctrlKey || e.metaKey))) return;  // sem Ctrl: é o board.js (e o arrasto direto, abaixo)
    const p = clientToBoard(e.clientX, e.clientY);
    const g = grupoVisivelEm(Math.floor(p.y / S.hr) + 1, Math.floor(p.x) + 1);
    if (!g) return;                                                        // fora de um grupo: o tabuleiro faz o que faz sempre
    e.stopPropagation(); e.preventDefault();
    if (S.busy) return;                                                    // a gravar: nem arranca (M4)
    try { svg().setPointerCapture(e.pointerId); } catch (err) { /* o ponteiro já acabou */ }
    if (S.vista !== "grupos" || S.grupoSel !== g.id) escolherGrupo(g.id);   // o escolhido é o que leva a imagem
    const [dl, dc] = pendente(g.id);
    arrancar({ id: e.pointerId, gid: g.id, c0: celulaEm(e.clientX, e.clientY), base: [dl, dc], dl, dc, el: null });
  }, true);
  // Ponto 1 (2026-12-01): o arrasto direto do grupo escolhido. O board.js pergunta quando o ponteiro único passa o
  // limiar de movimento (antes disso não fez pan nem toque); ``inicio`` é onde o ponteiro pousou. true = o board.js não
  // faz pan neste gesto.
  S.onDragClaim = (inicio, e) => {
    if (arrasto) return false;
    if (e.pointerType === "mouse" && (e.ctrlKey || e.metaKey)) return false;
    const g = grupoArrastavel();
    if (!g) return false;
    const c0 = celulaEm(inicio.x, inicio.y);
    if (grupoVisivelEm(c0[0] + 1, c0[1] + 1) !== g) return false;          // pousou fora do grupo escolhido: é pan
    if (S.busy) return true;                                               // a gravar: nem arranca nem faz pan (M4)
    arrancar({ id: e.pointerId, gid: g.id, c0, base: [0, 0], dl: 0, dc: 0, el: null, direto: true });
    mover(e);
    return true;
  };
  const mover = (e) => {
    const a = arrasto;
    if (!a || e.pointerId !== a.id) return;
    // B2: o encaixe é pela célula debaixo do ponteiro (a de agora menos a do ``pointerdown``), não um arredondamento em px
    const [l, c] = celulaEm(e.clientX, e.clientY);
    const dl = a.base[0] + l - a.c0[0], dc = a.base[1] + c - a.c0[1];
    if (dl === a.dl && dc === a.dc) return;
    a.dl = dl; a.dc = dc;
    aplicar();
  };
  window.addEventListener("pointermove", (e) => {
    if (arrasto) { mover(e); return; }
    // o cursor «mão» só por cima do grupo que se arrasta diretamente (rato)
    if (e.pointerType !== "mouse" || !noTabuleiro(e) || S.gesto) return;
    const g = grupoArrastavel(), [l, c] = celulaEm(e.clientX, e.clientY);
    svg().classList.toggle("sobre-grupo", !!g && grupoVisivelEm(l + 1, c + 1) === g);
  });
  const largar = (a) => {
    arrasto = null;
    svg().classList.remove("arrastando-grupo");
    const el = a.el && a.el.isConnected ? a.el : $(`#lyr-grupos [data-grupo="${a.gid}"]`);
    if (el) el.classList.remove("invalido");
    return el;
  };
  abandonarArrasto = () => {
    const a = arrasto;
    if (!a) return;
    deslocar(largar(a), a.base[0], a.base[1]);
  };
  const fim = (e) => {
    const a = arrasto;
    if (!a || e.pointerId !== a.id) return;
    if (!a.direto) { try { svg().releasePointerCapture(a.id); } catch (err) { /* já solto */ } }   // a captura do arrasto direto é do board.js
    const el = largar(a);
    const g = grupo(a.gid);
    if (e.type !== "pointerup" || !g || (a.dl === a.base[0] && a.dc === a.base[1])) {       // sem movimento (ou cancelado): fica como estava
      deslocar(el, a.base[0], a.base[1]);
      return;
    }
    const porque = motivoNaoCabe(a.gid, a.dl, a.dc);
    if (porque) { deslocar(el, a.base[0], a.base[1]); S.grupoAviso = porque; toast(porque, true); if (S.vista === "grupos") renderMontar(); return; }
    if (S.busy) { deslocar(el, a.base[0], a.base[1]); toast("Espera um momento…", true); return; }   // a gravar outra coisa (M4)
    S.grupoAviso = null;
    const pos = g.posicao;
    gravarGrupo(a.gid, { l0: pos.l0 + a.dl, c0: pos.c0 + a.dc, rot: pos.rot }, `Grupo de ${pecasTxt(g.n)} movido.`);
  };
  window.addEventListener("pointerup", fim);
  window.addEventListener("pointercancel", fim);
  window.addEventListener("lostpointercapture", fim);                       // tratado como cancelamento (M3)
  // a meio de um arrasto com o rato: Q / E rodam (as teclas do «Ajustar posição»); os botões do painel servem no telemóvel
  window.addEventListener("keydown", (e) => {
    if (!arrasto || e.altKey || e.repeat) return;
    const k = (e.key || "").toLowerCase();
    if (k !== "q" && k !== "e") return;
    e.preventDefault(); e.stopPropagation();
    rodarGrupo(arrasto.gid, k === "q" ? -90 : 90);
  }, true);
}
/** A miniatura de um grupo na lista: a mesma imagem do tabuleiro (``/api/grupos/{gid}.png``), pequena por CSS; só leva
 *  ``src`` depois de descarregada em fundo (:func:`carregarPngs`, quando a linha entra na área visível), nunca pede nada por si. */
function grupoThumb(g) {
  const u = g.imagem ? pngUrl(g) : null;
  const at = { class: "grp-thumb", "data-grupo-thumb": g.id, "data-url": u || "", alt: "", width: 56, height: 56, "aria-hidden": "true" };
  if (u && pngsOk().has(u)) at.src = u;
  return h("img", at);
}
function grupoRow(g) {
  const sacos = g.sacos || [];
  const sub = sacos.length ? `${sacos.length === 1 ? "saco" : "sacos"} ${listaE(sacos)}` : "sem saco";
  return h("div", { class: "grp-row" + (S.grupoSel === g.id ? " on" : "") + (g.sobreposto ? " sobreposto" : ""), "data-grupo": g.id, role: "listitem" },
    grupoThumb(g),
    h("button", { type: "button", class: "grp-open", onclick: () => escolherGrupo(g.id) },
      h("span", { class: "grp-n" }, plural(g.n, "peça", "peças"), g.tem_report ? flagReport() : null),
      g.montado_por_ti ? h("span", { class: "grp-sub small muted grp-teu" }, "montado por ti") : null,
      h("span", { class: "grp-sub small muted" }, sub),
      h("span", { class: "grp-est small" + (g.sobreposto ? " aviso" : " muted") }, g.sobreposto ? "por cima de peças já montadas" : (g.mostrado ? "no tabuleiro" : "ainda fora do tabuleiro"))),
    g.lugar_provavel ? h("span", { class: "chip grp-chip-provavel", "data-chip": "lugar_provavel" }, "lugar provável") : null,
    mostrarBtn(g, "btn grp-mostrar", null));
}
/** «Pré-visualizar» (grupo fora do tabuleiro) ou «Localizar» (já no tabuleiro), item d. */
function mostrarBtn(g, klass, id) {
  const no = !!(g.mostrado && g.footprint);
  const at = { type: "button", class: klass, "data-acao": no ? "localizar" : "pre_visualizar", onclick: () => mostrarGrupo(g.id) };
  if (id) at.id = id;
  return h("button", at, ico(no ? "locate-fixed" : "map-pin"), no ? "Localizar" : "Pré-visualizar");
}
/** A flag vermelha de «tem um report aberto» (2026-11-25, D1): ícone com texto alternativo; o texto «Já reportaste…» diz o quê. */
function flagReport() {
  const f = ico("flag");
  f.classList.add("flag-report");
  f.setAttribute("role", "img"); f.setAttribute("aria-label", "Tem um report aberto"); f.setAttribute("title", "Tem um report aberto");
  return f;
}
function nomePecaGrupo(p, i) {
  return p.lote !== null && p.lote !== undefined ? `Saco ${p.lote} · ${p.n_no_lote ?? "?"}` : `Sem saco · peça ${i + 1}`;
}
/** Uma peça do painel do grupo (2026-11-25): o nome, «Corrigir recorte» (o editor da interface completa, como no painel
 *  da peça) e «Algo está errado» (report da peça, sem célula: a captura é a da peça no scan). */
function pecaGrupoEl(p, i, g) {
  const aberto = !!S.grupoReport && S.grupoReport.pid === p.id;
  const rep = ((g && g.reports_abertos) || []).filter((r) => r.piece === p.id);
  const el = h("div", { class: "grp-peca-linha", "data-peca": p.id },
    h("div", { class: "grp-peca-topo" },
      h("span", { class: "grp-peca" }, nomePecaGrupo(p, i)),
      h("button", { class: "btn grp-recorte", type: "button", onclick: () => abrirRecorte(p.id, { tipo: "grupo", gid: g ? g.id : null }) },
        ico("scissors"), "Corrigir recorte"),
      aberto ? null : h("button", { type: "button", class: "btn grp-errado" + (rep.length ? " tem-report" : ""),
        title: rep.length ? "Tem um report aberto" : null, "aria-label": rep.length ? "Algo está errado (tem um report aberto)" : null,
        onclick: () => { S.grupoReport = { pid: p.id, tipo: null }; renderMontar(); } },
        ico("flag"), "Algo está errado")));
  for (const r of rep) {
    const t = (REPORT_TIPOS.find((x) => x[0] === r.tipo) || [null, "algo"])[1];
    el.append(h("p", { class: "small muted p-reportado" }, `Já reportaste: ${t.toLowerCase()}${r.texto ? ` («${r.texto}»)` : ""}.`));
  }
  if (aberto) {
    const R = S.grupoReport;
    const rb = h("div", { class: "report-box", "data-report": p.id }, h("strong", {}, "O que está errado?"));
    const tipos = h("div", { class: "tipos" });
    for (const [k, t] of REPORT_TIPOS) tipos.append(h("button", { class: "btn" + (R.tipo === k ? " on" : ""), type: "button", "data-tipo": k,
      onclick: (ev) => { R.tipo = k; for (const b of ev.currentTarget.parentElement.children) b.classList.toggle("on", b.dataset.tipo === k); } }, t));
    const txt = reportTexto(R, { class: "grp-report-txt" });
    rb.append(tipos, txt, h("div", { class: "actions" },
      // 2026-12-15: desligado enquanto o pedido corre (como no painel da peça)
      h("button", { class: "btn primary grp-report-enviar", type: "button", disabled: R.enviando ? true : null, onclick: async (ev) => {
        if (R.enviando) return;
        if (!R.tipo) { toast("Escolhe o que está errado."); return; }
        R.enviando = true; R.texto = txt.value || "";
        ev.currentTarget.disabled = true; ev.currentTarget.textContent = "A enviar…";
        try {
          const r = await post("/api/report", { piece: p.id, cell: null, tipo: R.tipo, texto: R.texto, vista: "novo/grupo" });
          if (S.grupoReport === R) S.grupoReport = null;
          toast(r && r.duplicado ? "Já estava reportado: juntei ao report aberto." : "Obrigado. Fica registado."); renderMontar(); loadGrupos();
        } catch (e) { R.enviando = false; toast(e.message, true); renderMontar(); }
      } }, R.enviando ? "A enviar…" : "Enviar"),
      h("button", { class: "btn", type: "button", onclick: () => { S.grupoReport = null; renderMontar(); } }, "Cancelar")));
    el.append(rb);
  }
  return el;
}
function grupoPainel(T, g) {
  const box = h("div", { class: "card grp-painel", "data-vista": "grupos", "data-grupo": g.id });
  box.append(h("div", { class: "grp-cab" },
      h("button", { type: "button", class: "icon-btn", id: "grp-voltar", title: "Voltar à lista", "aria-label": "Voltar à lista", onclick: voltarLista }, ico("arrow-left")),
      h("h3", { class: "grp-titulo" }, `Grupo de ${plural(g.n, "peça", "peças")}`, g.tem_report ? flagReport() : null)),
    h("div", { class: "grp-estado small muted" }, h("span", { class: "dot-violeta", "aria-hidden": "true" }), `Solto · ${estadoGrupo(g)}`));
  if (g.sobreposto) box.append(h("p", { class: "small aviso", id: "g-sobreposto" }, g.sobreposto.texto || "O grupo está por cima de peças já montadas."));
  const acts = h("div", { class: "actions" });
  acts.append(mostrarBtn(g, "btn big", "g-mostrar"));
  if (g.mostrado) acts.append(h("button", { type: "button", class: "btn big grp-tirar", id: "g-tirar", onclick: () => tirarGrupo(g.id) }, ico("x"), "Tirar do tabuleiro"));
  box.append(acts);
  if (g.mostrado) {
    const flip = ico("rotate-cw"); flip.classList.add("flip");
    const conf = S.fixarConf === g.id;
    if (conf) {
      box.append(h("div", { class: "card grp-confirma", id: "g-confirma" },
        h("p", { id: "g-confirma-txt" }, `Fixar o grupo de ${pecasTxt(g.n)} aqui? Confirma na mesa que está nesta rotação.`),
        h("div", { class: "actions" },
          h("button", { type: "button", class: "btn big primary", id: "g-fixar-sim", onclick: () => fixarGrupo(g.id) }, ico("check"), "Fixar"),
          h("button", { type: "button", class: "btn big", id: "g-fixar-nao", onclick: cancelarFixar }, ico("x"), "Cancelar"))));
    }
    // ponto 1 (2026-12-01): sem «Mover» … «Feito»: o grupo escolhido arrasta-se logo; a barra fica com as rotações
    if (!conf) box.append(h("div", { class: "actions grp-barra", id: "g-barra" },
      h("button", { type: "button", class: "btn big grp-rodar", id: "g-rodar-esq", onclick: () => rodarGrupo(g.id, -90) }, flip, "Rodar à esquerda"),
      h("button", { type: "button", class: "btn big grp-rodar", id: "g-rodar-dir", onclick: () => rodarGrupo(g.id, 90) }, ico("rotate-cw"), "Rodar à direita")));
    if (!conf) {
      const fx = h("button", { type: "button", class: "btn big primary", id: "g-fixar", onclick: () => pedirFixar(g.id) }, ico("check"), "Fixar aqui");
      if (g.sobreposto) { fx.disabled = true; fx.setAttribute("aria-describedby", "g-sobreposto"); }
      box.append(h("div", { class: "actions" }, fx));
    }
    box.append(h("p", { class: "small muted", id: "g-dica" }, "Arrasta o grupo no tabuleiro para o mover (fora dele, arrastar move a vista). A meio do arrasto, os botões de rodar (ou Q e E no teclado) rodam-no."));
  }
  if (S.grupoAviso) box.append(h("p", { class: "small aviso", id: "g-aviso", role: "alert" }, S.grupoAviso));
  const lp = g.lugar_provavel;
  if (lp && !(g.mostrado && mesmaPos(g, lp))) box.append(h("div", { class: "actions" }, h("button", { type: "button", class: "btn big primary", id: "g-levar", onclick: () => levarGrupo(g.id) }, ico("locate-fixed"), "Levar para o lugar provável")));
  else if (lp) box.append(h("p", { class: "small muted", id: "g-no-lugar" }, "Está no lugar provável."));
  else box.append(h("p", { class: "small muted", id: "g-sem-lugar" }, "Ainda sem lugar provável fiável"));
  box.append(h("div", { class: "grp-pecas" }, h("div", { class: "small muted" }, "Peças do grupo"),
    h("div", { class: "grp-lista-pecas" }, (g.pecas || []).map((p, i) => pecaGrupoEl(p, i, g)))));
  T.append(box);
}
// ------------------------------------------------------------ F4b (ronda 2026-12-01): «Grupos que montaste: confirma»
// Os grupos que o Tiago montou entre peças soltas (GET /api/grupos/propostas) só passam a grupo com a resposta dele:
// «Tenho assim», «Não tenho / desmanchei» e «Está diferente» (escolher as peças que estão juntas). Cada resposta entra no
// desfazer global com o pedido inverso que o servidor devolve (``inversa``). Estado: ``S.propostas`` e ``S.propDif``
// ({id, sel: Set de peças}) enquanto o Tiago escolhe as peças de «Está diferente».
const porResponder = () => ((S.propostas && S.propostas.propostas) || []).filter((p) => p.estado === "por_responder");
const nomePropPeca = (q) => (q.saco !== null && q.saco !== undefined ? `Saco ${q.saco} · ${q.n_no_saco ?? "?"}` : "Peça sem saco");
async function responderProposta(p, grupo, msg) {
  if (S.busy) return;
  lockButtons(true);
  try {
    const r = await post("/api/confirm", { acao: "grupo", grupo });
    if (typeof msg === "function") msg = msg(r);
    S.propDif = null;
    S.propMov = null;
    S.undo = { tipo: "grupo", msg, inversa: r.inversa, depois: () => loadGrupos() };
    toastUndo(msg);
    await loadGrupos();
    renderMontar();
  } catch (e) { toast(e.message, true); } finally { lockButtons(false); }
}
// 2026-12-15: os grupos entre soltas que o PROGRAMA encontrou (``origem: "soltas"``, src/encaixe/soltas.py) usam o mesmo cartão
// e as mesmas respostas, com outras palavras: «Encaixam» (tenho), «Só algumas» (diferente), «Não encaixam» (nao_tenho).
const ehSoltas = (p) => p.origem === "soltas";
// 2026-12-16 (pedido do Tiago): tocar na imagem do grupo abre-a em grande, com cada peça tocável (Saco · nº em cima
// dela); tocar numa peça (na imagem grande ou na lista do cartão) mostra-a em grande, como está na folha, para a procurar
// na mesa sem dar zoom. As zonas de toque saem das células da proposta: a imagem do servidor é a grelha do grupo com
// ``png_margem`` células de margem à volta (src/encaixe/grupos.py ``group_frame``).
const pecaGrandeSrc = (q) => `/api/pieces/${q.peca}.png?pose=scan&size=700&v=${pv(q.peca)}`;
function verPecaGrande(q, p = null) {
  lightboxPeca(pecaGrandeSrc(q), nomePropPeca(q));
  if (p) $("#lb-cap").append(h("button", { type: "button", class: "btn", id: "lb-voltar-grupo", onclick: () => verGrupoGrande(p) }, "Ver o grupo"));
}
function verGrupoGrande(p) {
  const ls = p.pecas.map((q) => +q.linha), cs = p.pecas.map((q) => +q.coluna);
  const r0 = Math.min(...ls), c0 = Math.min(...cs), m = p.png_margem ?? 0.5;
  const nr = Math.max(...ls) - r0 + 1 + 2 * m, nc = Math.max(...cs) - c0 + 1 + 2 * m;
  const caixa = Math.max(120, Math.min(window.innerWidth - 24, window.innerHeight - 190));
  const ppcCss = Math.max(40, Math.floor(caixa / Math.max(nr, nc)));
  const ppc = Math.min(240, Math.round(ppcCss * Math.min(window.devicePixelRatio || 1, 2)));
  lightboxPeca(`${p.png}&ppc=${ppc}&v=${S.ver}${S.dv || ""}`, "Toca numa peça para a ver em grande.");
  $("#lb-img").style.width = `${Math.round(nc * ppcCss)}px`;
  const hot = $("#lb-hot");
  for (const q of p.pecas) {
    if (q.motivo) continue;
    hot.append(h("button", { type: "button", class: "lb-peca", "data-peca": q.peca, "aria-label": `Ver ${nomePropPeca(q)} em grande`,
      style: `left:${((+q.coluna - c0 + m) / nc) * 100}%;top:${((+q.linha - r0 + m) / nr) * 100}%;width:${100 / nc}%;height:${100 / nr}%`,
      onclick: () => verPecaGrande(q, p) }, h("span", { class: "lb-tag" }, q.saco !== null && q.saco !== undefined ? `${q.saco} · ${q.n_no_saco ?? "?"}` : "?")));
  }
}
// «Só algumas» / «Está diferente» (2026-12-16): começa com todas marcadas e o Tiago desmarca as que não encaixaram; se a
// peça desmarcada era a do meio, o servidor guarda cada parte de 2 ou mais peças como um grupo e recusa só as ligações dela.
function msgPartes(r) {
  const gs = (r.grupo && r.grupo.grupos) || [];
  if (!gs.length) return "Fica registado que essas peças não encaixaram.";
  if (gs.length === 1) return `Grupo de ${plural(gs[0].n, "peça", "peças")} registado.`;
  return `${gs.length} grupos registados (${gs.map((g) => g.n).join(" + ")} peças).`;
}
/** 2026-12-17: onde as sugestões de lugar põem as peças de um grupo que elas formam (``lugares`` {peça: [l, c]}). */
function lugaresTxt(lug) {
  const cs = Object.values(lug || {});
  if (!cs.length) return "";
  const ls = cs.map((c) => c[0]), ks = cs.map((c) => c[1]);
  const fx = (nome, xs) => { const a = Math.min(...xs), b = Math.max(...xs); return a === b ? `${nome} ${a}` : `${nome}s ${a} a ${b}`; };
  return `Sugeridas para o tabuleiro: ${fx("linha", ls)}, ${fx("coluna", ks)}. Se encaixarem, o lugar fica mais certo.`;
}
// «Mudar posições» (2026-12-21, pedido do Tiago): as peças encaixam todas, mas algumas noutro sítio do grupo. O Tiago
// toca numa peça e depois na célula onde ela encaixou (troca com a que lá estiver); o servidor escolhe a rotação que
// melhor encaixa nas vizinhas (``POST …/mover``, nada gravado) e devolve a imagem nova; «Gravar» = «Encaixam» com
// ``lugares``. Estado: ``S.propMov`` = {id, lugares {peça: [l, c, rot]}, png, sel}.
const lugaresDe = (p) => Object.fromEntries(p.pecas.map((q) => [q.peca, [+q.linha, +q.coluna, +q.rot]]));
async function moverNaProposta(p, corpo) {
  const m = S.propMov;
  if (!m || m.ocupado) return;
  m.ocupado = true;
  try {
    const r = await post(`/api/grupos/propostas/${encodeURIComponent(p.id)}/mover`, Object.assign({ lugares: m.lugares }, corpo));
    if (S.propMov !== m) return;
    m.lugares = r.lugares;
    m.png = r.png;
    const nao = Object.entries(r.encaixa || {}).filter(([, ok]) => !ok).map(([q]) => q);
    if (r.aviso) toast(r.aviso, true);
    else if (nao.length) toast("O programa não vê como esta peça encaixa aí. Se encaixa na mesa, grava na mesma.", true);
  } catch (e) { toast(e.message, true); } finally { m.ocupado = false; renderMontar(); }
}
function mudarPosicoesEl(p, m) {
  const lug = m.lugares, ids = Object.keys(lug);
  const ls = ids.map((q) => lug[q][0]), cs = ids.map((q) => lug[q][1]);
  const nr = Math.max(...ls) + 1, nc = Math.max(...cs) + 1, mg = p.png_margem ?? 0.5, hw = p.celula_hw || 1;
  const largura = Math.min(520, (window.innerWidth || 400) - 48);
  const cw = Math.max(36, Math.min(96, Math.floor(largura / (nc + 2)))), ch = cw * hw;
  const caixa = h("div", { class: "prop-mov-grade", style: `width:${(nc + 2) * cw}px;height:${Math.round((nr + 2) * ch)}px` });
  caixa.append(h("img", { class: "prop-mov-img", alt: "", src: `${m.png}&v=${S.ver}${S.dv || ""}`,
    style: `left:${(1 - mg) * cw}px;top:${(1 - mg) * ch}px;width:${(nc + 2 * mg) * cw}px` }));
  const em = {};
  for (const q of ids) em[`${lug[q][0]},${lug[q][1]}`] = q;
  const viz = (l, c) => [[-1, 0], [1, 0], [0, -1], [0, 1]].some(([a, b]) => em[`${l + a},${c + b}`]);
  const qinfo = Object.fromEntries(p.pecas.map((q) => [q.peca, q]));
  for (let gl = 0; gl < nr + 2; gl++) for (let gc = 0; gc < nc + 2; gc++) {
    const l = gl - 1, c = gc - 1, q = em[`${l},${c}`];
    if (!q && !(m.sel && viz(l, c))) continue;
    const st = `left:${gc * cw}px;top:${gl * ch}px;width:${cw}px;height:${ch}px`;
    const cls = "prop-mov-cel" + (q ? " ocupada" : " livre") + (q && q === m.sel ? " sel" : "");
    const info = q ? qinfo[q] : null;
    caixa.append(h("button", { type: "button", class: cls, style: st, "data-peca": q || "", "data-l": l, "data-c": c,
      "aria-label": q ? `${nomePropPeca(info)}${q === m.sel ? " (escolhida)" : ""}` : `Pôr aqui (linha ${l + 1}, coluna ${c + 1})`,
      onclick: () => {
        if (m.ocupado) return;
        if (m.sel && m.sel !== q) { const s0 = m.sel; m.sel = null; moverNaProposta(p, { peca: s0, linha: l, coluna: c }); return; }
        m.sel = q && m.sel !== q ? q : null;
        renderMontar();
      } }, q ? h("span", { class: "lb-tag" }, info && info.saco !== null && info.saco !== undefined ? `${info.saco} · ${info.n_no_saco ?? "?"}` : "?") : null));
  }
  return h("div", { class: "prop-mov" },
    h("p", { class: "small" }, m.sel ? `Agora toca no sítio onde ${nomePropPeca(qinfo[m.sel])} encaixa.` : "Toca numa peça e depois no sítio onde ela encaixa."),
    caixa);
}
function propostaEl(p) {
  const dif = S.propDif && S.propDif.id === p.id ? S.propDif : null;
  const mov = S.propMov && S.propMov.id === p.id ? S.propMov : null;
  const sol = ehSoltas(p);
  const box = h("div", { class: "card prop-card", "data-proposta": p.id, "data-origem": sol ? "soltas" : "montado", role: "listitem" });
  box.append(h("div", { class: "prop-cab" },
    h("button", { type: "button", class: "prop-img-b", "aria-label": "Ver o grupo em grande", onclick: () => verGrupoGrande(p) },
      h("img", { class: "prop-img", src: `${mov ? mov.png : p.png}&v=${S.ver}${S.dv || ""}`,
        alt: sol ? `As ${plural(p.n, "peça", "peças")} juntas como devem encaixar` : `O grupo de ${plural(p.n, "peça", "peças")} como o montaste`, loading: "lazy" })),
    h("div", { class: "prop-txt" }, h("strong", {}, sol ? `Junta ${plural(p.n, "peça", "peças")}` : `Grupo de ${plural(p.n, "peça", "peças")}`),
      h("span", { class: "small muted" }, mov ? "Põe cada peça onde ela encaixa na mesa." : dif ? (sol ? "Desmarca as peças que não encaixaram." : "Desmarca as peças que não estão juntas na mesa.")
        : (sol ? "Experimenta na mesa: encaixam assim?" : "Tens este grupo montado assim na mesa?")),
      sol && p.lugares && !mov ? h("span", { class: "small", "data-lugares": "1" }, lugaresTxt(p.lugares)) : null)));
  const grade = h("div", { class: "prop-pecas" });
  for (const q of p.pecas) {
    const indis = q.motivo ? { descartada: "descartada", repetida: "repetida", noutro_grupo: "noutro grupo", guardada: "guardada à parte", desconhecida: "desconhecida" }[q.motivo] || q.motivo : null;
    const lab = h("span", { class: "prop-peca-nome small" }, nomePropPeca(q));
    const img = h("img", { class: "prop-peca-img", src: `/api/pieces/${q.peca}.png?pose=scan&size=128&v=${pv(q.peca)}`, alt: "", width: 56, height: 56, loading: "lazy" });
    let el;
    if (dif && !indis) {
      const cb = h("input", { type: "checkbox", class: "prop-cb", "data-peca": q.peca, "aria-label": `${nomePropPeca(q)} está junta`,
        onchange: (ev) => { if (ev.currentTarget.checked) dif.sel.add(q.peca); else dif.sel.delete(q.peca); } });
      cb.checked = dif.sel.has(q.peca);
      el = h("label", { class: "prop-peca escolher", "data-peca": q.peca }, cb, img, lab);
    } else el = h("div", { class: "prop-peca" + (indis ? " indisponivel" : ""), "data-peca": q.peca },
      h("button", { type: "button", class: "prop-peca-ver", "aria-label": `Ver ${nomePropPeca(q)} em grande`, onclick: () => verPecaGrande(q) }, img), lab,
      indis ? h("span", { class: "small muted" }, indis) : (q.estado === "colocada" ? h("span", { class: "small muted" }, "já no tabuleiro") : null));
    grade.append(el);
  }
  box.append(mov ? mudarPosicoesEl(p, mov) : grade);
  const acts = h("div", { class: "actions" });
  if (mov) {
    acts.append(
      h("button", { type: "button", class: "btn primary", "data-acao": "gravar_posicoes", onclick: () => responderProposta(p,
        { acao: "tenho", proposta: p.id, lugares: mov.lugares }, `Grupo de ${plural(p.n, "peça", "peças")} registado como o tens.`) }, ico("check"), "Gravar"),
      mov.sel ? h("button", { type: "button", class: "btn", "data-acao": "rodar_peca", onclick: () => moverNaProposta(p, { peca: mov.sel, rodar: true }) }, ico("rotate-cw"), "Rodar") : null,
      h("button", { type: "button", class: "btn", "data-acao": "cancelar_posicoes", onclick: () => { S.propMov = null; renderMontar(); } }, ico("x"), "Cancelar"));
  } else if (dif) {
    acts.append(
      h("button", { type: "button", class: "btn primary", "data-acao": "gravar_diferente", onclick: () => {
        const pecas = p.pecas.map((q) => q.peca).filter((x) => dif.sel.has(x));
        if (!pecas.length) { toast(sol ? "Se nenhuma encaixou, usa «Não encaixam»." : "Se não tens nenhuma junta, usa «Não tenho».", true); return; }
        responderProposta(p, { acao: "diferente", proposta: p.id, pecas }, msgPartes);
      } }, ico("check"), "Gravar"),
      h("button", { type: "button", class: "btn", "data-acao": "cancelar_diferente", onclick: () => { S.propDif = null; renderMontar(); } }, ico("x"), "Cancelar"));
  } else {
    acts.append(
      h("button", { type: "button", class: "btn primary", "data-acao": "tenho", onclick: () => responderProposta(p, { acao: "tenho", proposta: p.id }, `Grupo de ${plural(p.n, "peça", "peças")} registado.`) }, ico("check"), sol ? "Encaixam" : "Tenho assim"),
      h("button", { type: "button", class: "btn", "data-acao": "mudar_posicoes", onclick: () => { S.propDif = null; S.propMov = { id: p.id, lugares: lugaresDe(p), png: p.png, sel: null }; renderMontar(); } }, "Noutras posições"),
      h("button", { type: "button", class: "btn", "data-acao": "diferente", onclick: () => { S.propMov = null; S.propDif = { id: p.id, sel: new Set(p.pecas.filter((q) => !q.motivo).map((q) => q.peca)) }; renderMontar(); } }, sol ? "Só algumas" : "Está diferente"),
      h("button", { type: "button", class: "btn", "data-acao": "nao_tenho", onclick: () => responderProposta(p, { acao: "nao_tenho", proposta: p.id }, sol ? "Fica registado que não encaixam." : "Fica registado que não tens esse grupo.") }, ico("x"), sol ? "Não encaixam" : "Não tenho / desmanchei"));
  }
  box.append(acts);
  return box;
}
/** «Grupos que montaste: confirma» (os grupos que o Tiago montou, ``origem`` montado); null sem nenhum. */
function propostasEl() {
  const ps = porResponder().filter((p) => !ehSoltas(p));
  if (!ps.length) return null;
  const box = h("section", { class: "prop-bloco", id: "grp-propostas", "aria-labelledby": "grp-propostas-tit" },
    h("h3", { id: "grp-propostas-tit" }, `Grupos que montaste: confirma (${ps.length})`),
    h("p", { class: "small muted" }, "O programa sabe que montaste estes grupos com peças soltas. Diz se ainda os tens assim na mesa."));
  const ul = h("div", { class: "prop-lista", role: "list" });
  for (const p of ps) ul.append(propostaEl(p));
  box.append(ul);
  return box;
}

// ------------------------------------------------------------ separador «Sugestões de grupos» (2026-12-15, pedido do Tiago)
// As sugestões de grupos entre peças soltas (src/encaixe/soltas.py: só 4 ou mais peças) vivem num separador próprio dentro de
// «Grupos soltos», nunca no Montar peça a peça. O separador escolhido fica por aparelho (``novo-grupos-aba``).
const ABA_KEY = "novo-grupos-aba";
const sugestoesGrupos = () => porResponder().filter(ehSoltas);
const abaGrupos = () => (lsGet(ABA_KEY) === "sugestoes" ? "sugestoes" : "grupos");
function abasGrupos(nG) {
  const a = abaGrupos(), nS = sugestoesGrupos().length;
  const b = (k, txt, n) => h("button", { type: "button", class: "grp-aba", id: `grp-aba-${k}`, role: "tab",
    "aria-selected": a === k ? "true" : "false", onclick: () => { lsSet(ABA_KEY, k); renderMontar(); } }, `${txt} · ${n}`);
  return h("div", { class: "grp-abas", id: "grp-abas", role: "tablist" }, b("grupos", "Grupos soltos", nG), b("sugestoes", "Sugestões de grupos", nS));
}
function sugestoesEl() {
  const js = sugestoesGrupos();
  const box = h("section", { class: "prop-bloco", id: "grp-soltas", "aria-labelledby": "grp-soltas-tit" },
    h("h3", { id: "grp-soltas-tit" }, `Sugestões de grupos (${js.length})`),
    h("p", { class: "small muted" }, js.length
      ? "Pela forma e pela cor, estas peças soltas devem encaixar umas nas outras, mesmo sem lugar no puzzle. Procura-as, tenta montá-las e diz se o grupo existe."
      : "Ainda não há sugestões. Aparecem quando 4 ou mais peças soltas parecem encaixar umas nas outras."));
  if (js.length) {
    const ul = h("div", { class: "prop-lista", role: "list" });
    for (const p of js) ul.append(propostaEl(p));
    box.append(ul);
  }
  return box;
}

// ------------------------------------------------------------ ordenar a lista pelo nº de peças (ronda 2026-12-01, ponto 7)
// 1.º clique ascendente, 2.º descendente, depois alterna; guardado por aparelho (``novo-grupos-ordem``); sem escolha, a
// ordem é a do servidor (a de antes).
const ORDEM_KEY = "novo-grupos-ordem";
const ordemGrupos = () => { const v = lsGet(ORDEM_KEY); return v === "asc" || v === "desc" ? v : null; };
function ordenarBtn() {
  const o = ordemGrupos();
  const b = h("button", { type: "button", class: "icon-btn grp-ordenar" + (o ? " on" : ""), id: "grp-ordenar", "data-ordem": o || "nenhuma",
    title: "Ordenar por nº de peças", "aria-label": "Ordenar por nº de peças",
    onclick: () => { lsSet(ORDEM_KEY, ordemGrupos() === "asc" ? "desc" : "asc"); renderMontar(); } },
    ico(o === "desc" ? "arrow-down-wide-narrow" : "arrow-up-narrow-wide"));
  if (o) b.setAttribute("aria-description", o === "asc" ? "do menor para o maior" : "do maior para o menor");
  return b;
}
function gruposOrdenados(xs) {
  const o = ordemGrupos();
  if (!o) return xs;
  const k = o === "asc" ? 1 : -1;
  return xs.map((g, i) => ({ g, i })).sort((a, b) => (k * (a.g.n - b.g.n)) || (a.i - b.i)).map((x) => x.g);
}

/** O conteúdo de #tab-montar na vista «Grupos soltos»: a lista, o painel do grupo escolhido ou o vazio. */
function renderGrupos(T) {
  // item g (2026-11-29): a faixa «Desfazer» aparece sempre depois de uma ação de grupo (também depois de fixar)
  const ult = typeof undoStrip === "function" ? undoStrip() : null;
  if (ult) T.append(ult);
  const fx = fixadoCartao();
  if (fx) T.append(fx);
  const G = S.grupos;
  if (!G) {
    T.append(h("div", { class: "empty", "data-vista": "grupos", "data-estado": S.gruposErro ? "erro" : "a_carregar" },
      h("strong", {}, S.gruposErro ? "Não consegui ler os grupos." : "A carregar…"), S.gruposErro ? h("p", {}, S.gruposErro) : null));
    return;
  }
  const g = grupoEscolhido();
  if (g) { grupoPainel(T, g); return; }
  T.append(abasGrupos(G.grupos.length));
  if (abaGrupos() === "sugestoes") { T.append(sugestoesEl()); return; }
  const pb = propostasEl();
  if (pb) T.append(pb);
  if (!G.grupos.length) {
    T.append(h("div", { class: "empty", "data-vista": "grupos", "data-estado": "vazio" }, h("strong", {}, "Não há grupos soltos."),
      h("p", {}, "Quando houver peças que encaixam umas nas outras sem lugar no puzzle, aparecem aqui.")));
    return;
  }
  T.append(h("div", { class: "grp-lista-cab" }, h("h3", { id: "grp-lista-tit" }, "Grupos soltos"), ordenarBtn()));
  T.append(h("p", { class: "small muted grp-intro" }, "Peças soltas que encaixam umas nas outras, mesmo sem tocarem no que já montaste."));
  if (!G.grupos.some((x) => x.lugar_provavel)) T.append(h("p", { class: "small muted", id: "grp-sem-provavel" }, "Nenhum grupo tem ainda lugar provável."));
  const ul = h("div", { class: "grp-lista", "data-vista": "grupos", role: "list", "aria-labelledby": "grp-lista-tit" });
  for (const x of gruposOrdenados(G.grupos)) ul.append(grupoRow(x));
  T.append(ul);
  observarThumbs(ul);
}

// ------------------------------------------------------------ F4b: o cartão de um grupo no Montar (tipo «grupo»)
// Uma peça de um grupo nunca aparece sozinha: quando o programa tem lugar para o grupo, o cartão propõe o grupo inteiro
// nesse lugar e rotação, já validado como o «Fixar aqui». «Encaixa» pede a mesma confirmação de um clique do «Fixar aqui»
// e grava pelo mesmo caminho (``POST /api/grupos/{gid}/fixar`` com o lugar do cartão); «Não encaixa» rejeita o par grupo ×
// lugar. Os dois entram no desfazer com o pedido inverso que o servidor devolve.
const GRUPO_REGRA_TXT = { alta: "Pelo encaixe", uma_vizinha: "Pelo encaixe, com só uma peça ao lado", colocadas: "À volta de uma peça que já puseste",
  lugar_provavel: "Pela imagem" };
function grupoCartao(cur, q) {
  const conf = S.grupoConf === cur.gid;
  const card = h("div", { class: "card card-grupo", "data-piece": cur.piece, "data-grupo": cur.gid, "data-tipo": "grupo", "data-confianca": cur.confianca,
    "data-decision": cur.decision });
  const nG = q.filter((x) => x.tipo === "grupo").length, k = q.filter((x) => x.tipo === "grupo").indexOf(cur) + 1;
  const loc = h("button", { type: "button", class: "icon-btn loc", id: "b-localizar", title: "Mostrar o lugar no tabuleiro",
    "aria-label": "Mostrar o lugar no tabuleiro", onclick: () => showCell(cur.cell[0], cur.cell[1], true) }, ico("locate-fixed"));
  card.append(h("div", { class: "card-head" }, h("span", { class: "kicker" }, "Grupo que montaste"),
    h("span", { class: "count", id: "m-count" }, `${k} de ${nG} ${nG === 1 ? "grupo" : "grupos"} · ${q.length} no total`), botaoMais(cur, loc)));
  const u = `${cur.png}${S.dv ? `&v=${S.dv}` : ""}`;                                     // só muda com a imagem (``a=``)
  const im = h("img", { class: "grp-cartao-png", "data-url": u, alt: `O grupo de ${plural(cur.n_pecas, "peça", "peças")}, rodado como vai no tabuleiro` });
  if (pngsOk().has(u)) im.setAttribute("src", u);           // senão chega em fundo, depois do 1.º detalhe (carregarPngs)
  const img = h("button", { type: "button", class: "pimg grp-cartao-img", "aria-label": "Ver o grupo maior",
    onclick: () => lightbox(u, `O grupo de ${plural(cur.n_pecas, "peça", "peças")}, rodado como vai no tabuleiro`) }, im);
  queueMicrotask(() => carregarPngs());
  const who = h("div", { class: "who" },
    h("div", { class: "bag" }, `Grupo de ${plural(cur.n_pecas, "peça", "peças")}`),
    h("div", { class: "num small" }, "está na mesa, não num saco"),
    h("div", { class: "where-row" }, h("span", { class: "where" }, lugarTxt(cur.cell)), TEL_MQ.matches ? null : loc),
    h("div", { class: "small muted" }, `${GRUPO_REGRA_TXT[cur.decision] || ""}`));
  card.append(h("div", { class: "card-top" }, img, who));
  card.append(h("div", { class: "conf", "data-conf": cur.confianca }, bars(passes(cur)), h("span", {}, CONF_LONG[cur.confianca])));
  for (const t of (cur.razoes_txt || []).slice(0, 2)) card.append(h("p", { class: "small muted grp-razao" }, t));
  card.append(h("div", { class: "grp-cartao-pecas small" }, h("span", { class: "muted" }, "Peças: "),
    (cur.pecas || []).map((p, i) => h("span", { class: "grp-cartao-peca", "data-peca": p.piece }, (i ? ", " : "") + nomePecaGrupo(p, i) + (p.colocada ? " (já no tabuleiro)" : "")))));
  if (conf) {
    card.append(h("div", { class: "card grp-confirma", id: "m-grupo-confirma" },
      h("p", {}, `Encaixar o grupo de ${pecasTxt(cur.n_pecas)} aqui? Confirma na mesa que está nesta rotação.`),
      h("div", { class: "actions" },
        h("button", { type: "button", class: "btn big primary", id: "b-grupo-sim", onclick: () => doEncaixaGrupo(cur) }, ico("check"), "Encaixa"),
        h("button", { type: "button", class: "btn big", id: "b-grupo-cancelar", onclick: () => { S.grupoConf = null; renderMontar(); } }, ico("x"), "Cancelar"))));
  } else {
    card.append(h("div", { class: "actions" },
      h("button", { class: "btn primary big", type: "button", id: "b-encaixa", onclick: () => { S.grupoConf = cur.gid; renderMontar(); } }, ico("check"), "Encaixa"),
      h("button", { class: "btn big", type: "button", id: "b-nao", onclick: () => doNaoGrupo(cur) }, ico("x"), "Não encaixa")));
  }
  card.append(h("div", { class: "links" },
    h("button", { class: "linkish", type: "button", id: "b-ver-lugar", onclick: () => openPainel(cur.cell[0], cur.cell[1], cur.piece) }, ico("map-pin"), "Ver lugar"),
    h("button", { class: "linkish", type: "button", id: "b-saltar", onclick: () => doSaltar(cur) }, ico("skip-forward"), "Saltar por agora")));
  return card;
}
// 2026-12-23: pela fila dos cliques, como os outros cartões (``clicar``): o cartão seguinte aparece logo. Antes o painel ficava
// em «A pôr o grupo…» até à gravação acabar e, até chegar a lista nova, voltava a mostrar este mesmo cartão
function doEncaixaGrupo(it) {
  if (S._busy || !it || !it.encaixa) return;
  S.grupoConf = null;
  clicar(it, it.encaixa, "encaixa", (r) => {
    if (r && r.vizinhas === "discordam") toast(r.aviso || AVISO_GRUPO_DISCORDA, true);
    loadGrupos();
    return { tipo: "encaixa_grupo", msg: `Grupo de ${pecasTxt(it.n_pecas)} no lugar.`, inversa: r.inversa, depois: () => loadGrupos() };
  });
}
const AVISO_GRUPO_DISCORDA = "Atenção: uma peça ao lado diz outra rotação. Confirma na mesa.";
function doNaoGrupo(it) {
  if (S._busy || !it || !it.nao_encaixa) return;
  clicar(it, it.nao_encaixa, "nao", (r) => ({ tipo: "nao_grupo", msg: `O grupo de ${pecasTxt(it.n_pecas)} não vai na ${lugarTxt(it.cell).toLowerCase()}.`,
    inversa: r.inversa }));
}
// ------------------------------------------------------------ 2026-12-17: crescer e juntar grupos soltos (src/encaixe/juntar.py)
// Cartão do Montar «peça a peça»: uma peça solta que encaixa num grupo solto, uma que liga dois grupos (conectora), ou dois
// grupos que encaixam um no outro. «Encaixa» junta tudo num só grupo (desfazível); «Não encaixa» recusa estas ligações.
function juntarTitulo(cur) {
  if (cur.conectora) return "Liga dois grupos";
  if (cur.juntar_tipo === "juntar") return "Junta dois grupos";
  return "Junta a um grupo";
}
function juntarFrase(cur) {
  const ns = (cur.grupos || []).map((g) => pecasTxt((cur.n_por_grupo || {})[g] || 0));
  if (cur.conectora) return `Liga o grupo de ${ns[0]} ao grupo de ${ns[1]}.`;
  if (cur.solta) return `Encaixa no grupo de ${ns[0]}.`;
  return `O grupo de ${ns[0]} encaixa no grupo de ${ns[1]}.`;
}
function juntarCartao(cur, q) {
  const nJ = q.filter((x) => x.tipo === "juntar").length, k = q.filter((x) => x.tipo === "juntar").indexOf(cur) + 1;
  const card = h("div", { class: "card card-juntar", "data-piece": cur.piece, "data-tipo": "juntar", "data-juntar": cur.juntar_tipo,
    "data-conectora": cur.conectora ? "1" : "0", "data-confianca": cur.confianca });
  card.append(h("div", { class: "card-head" }, h("span", { class: "kicker" }, juntarTitulo(cur)),
    h("span", { class: "count", id: "m-count" }, `${k} de ${nJ} · ${q.length} no total`), botaoMais(cur, null)));
  // 2026-12-21 (pedido do Tiago): o que ir buscar → o grupo com o lugar dela a ciano (antes só se via o grupo já completo).
  // Tocar na peça mostra-a na folha; tocar no grupo mostra em grande como fica completo.
  const v = `&v=${S.ver}${S.dv || ""}`, nv = `&novas=${(cur.novas || []).join(",")}`;
  const pSolta = cur.solta ? (cur.pecas || []).find((p) => p.peca === cur.solta) : null;
  const uSo = `${cur.png}${nv}&so=1${v}`;
  const nGr = Object.values(cur.n_por_grupo || {}).reduce((a, b) => a + b, 0);
  const fluxo = h("div", { class: "juntar-fluxo", id: "m-juntar-fluxo" },
    h("figure", {}, h("button", { type: "button", class: "pimg juntar-peca", "aria-label": pSolta ? "Ver a peça na folha" : "Ver o grupo a juntar em grande",
      onclick: () => (pSolta && pSolta.scan_id ? openSheet({ piece: cur.solta, scan_id: pSolta.scan_id, lote: cur.lote, n_no_lote: cur.n_no_lote })
        : lightboxPeca(`${uSo}&ppc=200`, "O grupo a juntar")) },
      h("img", { src: uSo, alt: cur.solta ? `A peça a ir buscar: ${quem(cur)}` : "O grupo a juntar" })),
      h("figcaption", {}, cur.solta ? "Esta peça" : `Grupo de ${pecasTxt((cur.novas || []).length)}`)),
    h("span", { class: "juntar-seta" }, ico("arrow-right")),
    h("figure", {}, h("button", { type: "button", class: "pimg grp-cartao-img", "aria-label": "Ver em grande como fica",
      onclick: () => verGrupoGrande({ pecas: cur.pecas || [], png: cur.png, png_margem: cur.png_margem }) },
      h("img", { class: "grp-cartao-png", src: `${cur.png}${nv}${v}`, alt: "O grupo, com o lugar destacado" })),
      h("figcaption", {}, cur.conectora ? "Entre os dois grupos" : `Grupo de ${pecasTxt(cur.solta ? nGr : nGr - (cur.novas || []).length)}`)));
  const who = h("div", { class: "who" },
    cur.solta ? h("div", { class: "bag" }, cur.lote !== null && cur.lote !== undefined ? `Saco ${cur.lote}` : "Peça sem saco") : h("div", { class: "bag" }, "Dois grupos da mesa"),
    cur.solta ? h("div", { class: "num" }, `peça nº ${cur.n_no_lote ?? "?"}`) : null,
    h("div", { class: "where-row" }, h("span", { class: "where", id: "m-juntar-frase" }, juntarFrase(cur))),
    h("div", { class: "small muted" }, cur.fortes >= 2 ? `Encaixa em ${cur.fortes} lados.` : "Encaixa num lado: confirma na mesa."));
  card.append(fluxo, who);
  card.append(h("div", { class: "conf", "data-conf": cur.confianca }, bars(cur.fortes >= 2 ? 2 : 1), h("span", {}, CONF_LONG[cur.confianca])));
  const acts = h("div", { class: "actions" });
  acts.append(h("button", { class: "btn primary big", type: "button", id: "b-encaixa", onclick: () => doJuntar(cur) }, ico("check"), "Encaixa"));
  acts.append(h("button", { class: "btn big", type: "button", id: "b-nao", onclick: () => doNaoJuntar(cur) }, ico("x"), "Não encaixa"));
  card.append(acts);
  card.append(h("div", { class: "links" },
    h("button", { class: "linkish", type: "button", id: "b-saltar", onclick: () => doSaltar(cur) }, ico("skip-forward"), "Saltar por agora")));
  return card;
}
function doJuntar(it) {
  if (S._busy || !it || !it.encaixa) return;
  clicar(it, it.encaixa, "encaixa", (r) => {
    loadGrupos();
    return { tipo: "juntar", msg: `Agora é um grupo de ${pecasTxt(it.n_pecas)}.`, inversa: r.inversa, depois: () => loadGrupos() };
  });
}
function doNaoJuntar(it) {
  if (S._busy || !it || !it.nao_encaixa) return;
  clicar(it, it.nao_encaixa, "nao", (r) => ({ tipo: "nao_juntar", msg: "Fica registado que não encaixa.", inversa: r.inversa }));
}
