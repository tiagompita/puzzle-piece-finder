/* «Corrigir recorte» na GUI nova (F5 parte 1, 2026-11-29e; ESPEC §4.10, maquete Editor.dc.html).
 *
 * O motor é o mesmo da interface completa: ../editor_core.js (traços, resolução ao vivo no servidor com
 * POST /api/pieces/{id}/contorno/resolver, vértices, gémea, corpo do POST /contorno). Aqui só fica o anfitrião:
 * o ecrã (#ced, por cima de tudo), os textos em palavras simples (sem códigos de peça nem medidas), a confirmação
 * em página (sem ``confirm()`` nativo), «Voltar ao recorte automático» (POST …/contorno/repor) e a faixa «Desfazer»
 * (S.undo com o pedido inverso que o servidor devolve em ``desfazer``). O contorno que o Tiago grava é verdade de
 * terreno: nada aqui o altera, só o envia.
 * Entradas: painel da peça no lugar (#p-recorte), painel da peça solta (#ps-recorte, também em «Peças») e painel do
 * grupo (.grp-recorte). ``volta`` = {tipo: "painel" | "solta" | "grupo" | "diagnostico"}: o ecrã de onde veio continua por baixo e
 * redesenha-se ao sair.
 */
"use strict";

const RC_AJUDA = "Pinta por cima do que está errado. «Tirar» apaga a sombra e o papel que ficaram dentro do recorte; " +
  "«Acrescentar» devolve a parte da peça que ficou cortada. A linha laranja é o recorte que fica guardado. " +
  "Não precisas de desenhar a sombra: o programa trata dela sozinho. «Ajustar a linha» mexe na linha em vetor: " +
  "carrega dentro da linha e arrasta para a empurrar para fora, ou fora dela para a empurrar para dentro; " +
  "a linha continua feita de retas, cantos e curvas lisas.";
// 2026-12-10 (Tiago): o fundo de «Como fica» (o quadriculado = transparente; cores de alto contraste para ver falhas)
const RC_FUNDOS = [["transparente", "Transparente", null], ["#ffffff", "Branco", "#ffffff"], ["#000000", "Preto", "#000000"],
  ["#ff00ff", "Magenta", "#ff00ff"], ["#00b4ff", "Azul", "#00b4ff"], ["#ffd400", "Amarelo", "#ffd400"]];
function rcFundo(E, k) {
  E.fundoFinal = k; lsSet("novo-fundo-recorte", k);
  for (const b of document.querySelectorAll(".rc-fundo")) { const on = b.dataset.fundo === k; b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on)); }
  cedDrawViews();
}
const RC_SIMB = { fundo: "−", peca: "+", incerto: "?", borracha: "⌫", linha: "↔", linha_fora: "↗", linha_dentro: "↙" };   // 2026-12-10: Tirar / Acrescentar são opostos
const RC_PINCEIS = [["fundo", "Tirar", "sombra, fundo"], ["peca", "Acrescentar", "peça que ficou cortada"]];
const RC_FERRS = [["pincel", "Pincel"], ["laco", "Laço"], ["borracha", "Borracha"]];
const RC_VISTAS = [["scan", "Scan"], ["atual", "Atual"], ["diff", "Diferença"]];

const rcNome = (d) => (d.lote !== null && d.lote !== undefined ? `Saco ${d.lote} · peça nº ${d.n_no_lote ?? "?"}` : "Peça sem saco");
const rcTemManual = (d) => !!(d.manual_override || d.aresta_gravada);

/** Abre o editor para a peça ``pid``; ``volta`` diz o que redesenhar ao sair. */
async function abrirRecorte(pid, volta) {
  if (S.ced || S.pose || S.busy) return null;
  const pv0 = S.pecaV[pid] || 0;
  const E = await cedOpen(pid, rcHost(volta || { tipo: "painel" }));
  if (E) E.pv0 = pv0;
  return E;
}

function rcHost(volta) {
  return {
    volta, modo: "one", vistaSaiDaGrelha: true, textoAGravar: "A guardar…",
    textoLimpar: "Apagar tudo o que pintaste e recomeçar?",
    erroImagem: "Não consegui abrir a imagem desta peça.",
    build: rcBuild, status: rcStatus, sugRender: rcSug, confirmar: rcConfirmar,
    sair: rcSair, depoisDeGravar: rcDepoisDeGravar,
  };
}

// ------------------------------------------------------------ o ecrã
function rcBuild(E) {
  const d = E.d, root = $("#ced");
  E.semTinta = lsGet("novo-tinta") === "0";
  E.fundoFinal = RC_FUNDOS.some((x) => x[0] === lsGet("novo-fundo-recorte")) ? lsGet("novo-fundo-recorte") : "transparente";
  E.n0 = E.tracos.length;                               // os traços com que abriu (do recorte guardado): o histórico começa aqui
  E.semLinhas = lsGet("novo-linhas-recorte") === "0";
  E.vetor = lsGet("novo-vetor-recorte") !== "0";           // 2026-12-11: a linha em vetor, ligada por omissão  // as linhas tracejadas (azul / branco) podem esconder-se
  E.histAberto = false;                                 // o histórico começa fechado (pedido do Tiago)
  E.versoesAbertas = false;            // 2026-12-10: a tinta pintada pode esconder-se (fica a escolha no aparelho)
  const b = (txt, fn, attrs = {}) => h("button", Object.assign({ class: "btn", type: "button", onclick: fn }, attrs), ...[].concat(txt));
  const vw = (k, main) => h("div", { class: "ced-vw" + (main ? " main" : ""), "data-vista": k },
    h("canvas", { id: main ? "ced-canvas" : `ced-v-${k}`, tabindex: main ? "0" : null, "aria-label": main ? "A peça no scan: pinta por cima" : `Vista ${k}` }));
  const head = h("header", { class: "rc-head" },
    h("button", { type: "button", class: "icon-btn", id: "rc-voltar", "aria-label": "Cancelar e voltar", title: "Cancelar e voltar", onclick: () => cedClose() }, ico("arrow-left")),
    h("div", { class: "rc-tit" }, h("h2", {}, "Corrigir recorte"), h("span", { class: "rc-quem", id: "rc-quem" }, rcNome(d))));
  const imgCol = h("div", { class: "rc-img" },
    h("div", { id: "ced-views", class: "rc-views" }, vw("scan", true), vw("atual", false), vw("diff", false), rcHistPainel(E)),
    h("div", { class: "rc-zoom" },
      h("button", { type: "button", class: "icon-btn", id: "rc-menos", "aria-label": "Afastar", title: "Afastar", onclick: () => cedZoom(1 / 1.4) }, "−"),
      h("button", { type: "button", class: "icon-btn", id: "rc-mais-zoom", "aria-label": "Aproximar", title: "Aproximar", onclick: () => cedZoom(1.4) }, "+"),
      h("button", { type: "button", class: "icon-btn", id: "rc-ajustar", "aria-label": "Ver a peça inteira", title: "Ver a peça inteira (ou duplo clique fora da peça)",
        onclick: () => { cedFit(); cedDraw(); cedDrawViews(); } }, "⤢")),
    h("p", { class: "small muted rc-leg" }, h("i", { class: "rc-sw laranja" }), "O recorte que fica guardado ", h("i", { class: "rc-sw pintado" }), "O que pintaste"));
  const pinceis = h("div", { class: "rc-pinceis", role: "group", "aria-label": "Pincel" },
    ...RC_PINCEIS.map(([k, t, sub]) => h("button", { type: "button", class: "btn rc-pincel", "data-pincel": k, "aria-pressed": "false",
      onclick: () => rcPincel(k) }, h("b", {}, h("span", { class: `rc-sim rc-sim-${k}`, "aria-hidden": "true" }, RC_SIMB[k]), t), h("span", { class: "small" }, sub))),
    // 2026-12-11 (pedido do Tiago): um pincel próprio para a linha em vetor; empurra-a sem a deformar
    h("button", { type: "button", class: "btn rc-pincel rc-pincel-linha", "data-ferr": "linha", "aria-pressed": "false",
      title: "Carrega dentro da linha e arrasta para a empurrar para fora; fora dela, para dentro (tecla V)",
      onclick: () => cedSet({ tool: "linha" }) }, h("b", {}, h("span", { class: "rc-sim rc-sim-linha", "aria-hidden": "true" }, RC_SIMB.linha), "Ajustar a linha"),
      h("span", { class: "small" }, "empurra a linha laranja")));
  const raio = h("label", { class: "rc-raio" }, h("span", {}, "Tamanho do pincel ", h("b", { id: "ced-raio-v" }, "8")),
    h("input", { id: "ced-raio", type: "range", min: "2", max: "30", step: "1", value: "8", "aria-label": "Tamanho do pincel",
      oninput: (ev) => cedSet({ raio: Number(ev.target.value) }) }));
  const mais = h("details", { class: "mais rc-mais", id: "rc-mais" }, h("summary", {}, "Mais opções"),
    h("div", { class: "rc-sec" }, h("span", { class: "rc-k" }, "Ferramenta"),
      h("div", { class: "rc-row" }, ...RC_FERRS.map(([k, t]) => b(t, () => cedSet({ tool: k }), { "data-ferr": k, "aria-pressed": "false" })),
        b("Incerto", () => rcPincel("incerto"), { "data-pincel": "incerto", "aria-pressed": "false", title: "deixa o programa decidir nesta zona" }))),
    h("div", { class: "rc-row" }, b("Refazer", () => cedRedo(), { id: "ced-redo", title: "Ctrl+Y" })),
    h("div", { class: "rc-sec" }, h("span", { class: "rc-k" }, "Vistas"),
      h("div", { class: "rc-row" }, ...RC_VISTAS.map(([k, t]) => b(t, () => cedSetVista(k), { "data-vista-btn": k })),
        b("Lado a lado", () => cedToggleMode(), { id: "ced-mode" }))),
    h("div", { class: "rc-row" }, b("Afinar vértices", () => cedToggleRetouch(), { id: "ced-vertices", "aria-pressed": "false",
      title: "arrasta os pontos da linha laranja; toca na linha para criar um ponto; Delete apaga" })),
    h("label", { class: "rc-nota" }, h("span", { class: "small muted" }, "Nota (opcional)"),
      h("input", { id: "ced-nota", type: "text", maxlength: "200", value: d.nota || "", placeholder: "ex.: comido no lado de baixo" })),
    h("p", { class: "small muted rc-ajuda" }, RC_AJUDA),
    rcTemManual(d) ? h("div", { class: "rc-row" }, b([ico("undo-2"), "Voltar ao recorte automático"], () => rcAuto(), { id: "rc-auto" })) : null);
  const tools = h("aside", { class: "rc-tools", "aria-label": "Ferramentas" },
    h("section", { class: "rc-card" }, h("h3", {}, "Ferramentas"), h("p", { class: "small muted" }, "Pinta por cima do que está errado"), pinceis, raio,
      h("div", { class: "rc-row" }, b([ico("undo-2"), "Desfazer"], () => cedUndo(), { id: "ced-undo", title: "Ctrl+Z" }),
        b("Recomeçar", () => cedClear(), { id: "ced-clear" })),
      h("label", { class: "menu-check rc-tinta" }, h("input", { type: "checkbox", id: "rc-tinta", checked: !E.semTinta,
        onchange: (ev) => { E.semTinta = !ev.target.checked; lsSet("novo-tinta", ev.target.checked ? "1" : "0"); cedDraw(); } }),
        "Mostrar o que pintei"),
      h("label", { class: "menu-check rc-tinta" }, h("input", { type: "checkbox", id: "rc-linhas", checked: !E.semLinhas,
        onchange: (ev) => { E.semLinhas = !ev.target.checked; lsSet("novo-linhas-recorte", ev.target.checked ? "1" : "0"); cedDraw(); } }),
        "Mostrar as linhas tracejadas"),
      h("label", { class: "menu-check rc-tinta" }, h("input", { type: "checkbox", id: "rc-vetor", checked: !!E.vetor,
        onchange: (ev) => { E.vetor = ev.target.checked; lsSet("novo-vetor-recorte", ev.target.checked ? "1" : "0"); E.maskA = null;
          if (!E.vetor && E.tool === "linha") E.tool = "pincel";
          cedDraw(); cedDrawViews(); cedSyncUI(); } }),
        "Linha em vetor (cantos, retas e curvas)")),
    h("div", { class: "rc-sug", id: "ced-sug", hidden: true }),
    h("section", { class: "rc-card rc-final" }, h("h3", {}, "Como fica"),
      h("div", { class: "rc-final-c" }, h("canvas", { id: "ced-v-final", "aria-label": "Como fica a peça recortada" })),
      h("div", { class: "rc-fundos", role: "group", "aria-label": "Fundo da pré-visualização" },
        ...RC_FUNDOS.map(([k, t, cor]) => h("button", { type: "button", class: "rc-fundo" + (E.fundoFinal === k ? " on" : ""), "data-fundo": k,
          title: t, "aria-label": `Fundo ${t.toLowerCase()}`, "aria-pressed": String(E.fundoFinal === k), style: cor ? `--c:${cor}` : null,
          onclick: () => rcFundo(E, k) }))),
      h("p", { class: "small muted" }, "Só a peça, sem sombra.")),
    h("p", { class: "rc-estado", id: "rc-estado", role: "status", "aria-live": "polite" }),
    h("div", { class: "rc-acoes" },
      h("button", { type: "button", class: "btn primary rc-guardar", id: "ced-save", onclick: (ev) => cedSave(ev.currentTarget) }, "Guardar"),
      b("Cancelar", () => cedClose(), { id: "rc-cancelar" })),
    mais);
  root.replaceChildren(head, h("div", { class: "rc-corpo" }, imgCol, tools), h("div", { class: "rc-conf", id: "rc-conf", hidden: true }));
  const c = root.querySelector("#ced-canvas");
  // duplo clique / toque duplo FORA da peça ajusta a vista; os dois pontos que o clique pintou saem (não contam como traços)
  c.addEventListener("dblclick", () => rcAjustarDuplo(E));
}
function rcAjustarDuplo(E) {
  if (S.ced !== E) return;
  const ultimos = E.tracos.slice(Math.max(0, E.pos - 2), E.pos);
  const pontos = ultimos.length === 2 && ultimos.every((t) => t.ferramenta !== "laco" && t.pontos.length === 1);
  if (pontos) { E.tracos.splice(E.pos - 2, 2); E.pos -= 2; cedStrokesChanged(); }
  cedFit(); cedDraw(); cedDrawViews();
}
function rcPincel(k) {
  const E = S.ced; if (!E) return;
  cedSet({ marca: k, tool: E.tool === "borracha" || E.tool === "linha" ? "pincel" : E.tool });
}

// ------------------------------------------------------------ estado em palavras (o núcleo chama-o a cada mudança)
function rcStatus(E, v) {
  rcHistPassos(E);
  for (const el of $$("[data-pincel]")) {
    const on = E.tool !== "borracha" && E.tool !== "linha" && el.dataset.pincel === E.marca;
    el.classList.toggle("on", on); el.setAttribute("aria-pressed", String(on));
  }
  const el = $("#rc-estado"); if (!el) return;
  const R = E.res, ret = E.vt && E.vt.edited;
  let txt, k;
  if (E.busy || (!R && E.inflight)) { txt = "A calcular o recorte…"; k = "a_calcular"; }
  else if (!R) { txt = ""; k = "vazio"; }
  else if (!v.ok) {
    const a = v.aviso || "";
    txt = "Assim não dá para guardar" + (a && !/mm|px|%|\d/.test(a) ? `: ${a}.` : ": marca mais zona como peça ou desfaz o último traço.");
    k = "invalido";
  } else if (!ret && R.indice_igual && R.aresta_delta_mm2 === 0 && !E.base) { txt = "Igual ao recorte guardado."; k = "igual"; }
  else { txt = "Pronto para guardar."; k = "pronto"; }
  el.textContent = txt; el.dataset.estado = k;
}

// ------------------------------------------------------------ a peça gémea
function rcSug(E) {
  const el = $("#ced-sug"); if (!el) return;
  const s = E.sug;
  if (E.base && E.base.tipo === "gemea") {
    el.hidden = false;
    el.replaceChildren(h("p", {}, "Estás a começar do recorte da peça gémea."),
      h("button", { type: "button", class: "btn", id: "ced-voltar-auto", onclick: () => cedSugVoltar() }, "Voltar ao recorte desta peça"));
  } else if (s && s.utilizavel && !E.sugIgnorada) {
    el.hidden = false;
    el.replaceChildren(h("button", { type: "button", class: "btn", id: "ced-usar-gemea", onclick: () => cedSugUsar(),
      title: "a peça gémea tem a mesma forma, rodada: o recorte dela serve de ponto de partida" }, "Usar o recorte da peça gémea"));
  } else { el.hidden = true; el.replaceChildren(); }
}

// ------------------------------------------------------------ confirmação em página
/** Uma pergunta por cima do editor; resolve true / false. Esc ou «Continuar» = false. */
function rcConfirmar(txt, sim, nao) {
  const box = $("#rc-conf");
  if (!box) return Promise.resolve(false);
  const lab = txt.startsWith("Descartar") ? ["Descartar", "Continuar a editar"] : (txt.startsWith("Apagar tudo") ? ["Recomeçar", "Cancelar"] : ["Sim", "Cancelar"]);
  return new Promise((res) => {
    const fim = (v) => { box.hidden = true; box.replaceChildren(); rcConfirmar.aberta = null; res(v); };
    rcConfirmar.aberta = fim;
    box.replaceChildren(h("div", { class: "rc-conf-caixa", role: "alertdialog", "aria-modal": "true", "aria-label": txt },
      h("p", {}, txt),
      h("div", { class: "rc-row" },
        h("button", { type: "button", class: "btn primary", id: "rc-conf-sim", onclick: () => fim(true) }, sim || lab[0]),
        h("button", { type: "button", class: "btn", id: "rc-conf-nao", onclick: () => fim(false) }, nao || lab[1]))));
    box.hidden = false;
    $("#rc-conf-nao").focus();
  });
}
rcConfirmar.aberta = null;

// ------------------------------------------------------------ histórico do recorte (2026-12-10)
const rcData = (t) => { const m = /^\d{4}-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(t || ""); return m ? `${m[2]}/${m[1]} às ${m[3]}:${m[4]}` : ""; };
function rcVersaoTxt(v) {
  if (v.original) return "Recorte automático (o primeiro)";
  if (v.tipo === "automatico") return "Recorte automático (reposto)";
  return v.desfeito ? "Corrigido por ti (versão reposta)" : "Corrigido por ti";
}
/** O histórico (2026-12-10, pedido do Tiago: «como no Photoshop»): uma janelinha recolhível no canto superior direito
 *  da área da imagem, que não bloqueia o trabalho. Em cima, cada pincelada desta edição (tocar num passo volta a ele;
 *  os passos depois dele ficam a cinzento e voltam com outro toque); em baixo, as versões guardadas da peça. */
function rcHistPainel(E) {
  return h("section", { class: "rc-histp", id: "rc-histp", "aria-label": "Histórico do recorte", "data-aberto": "0" },
    h("button", { type: "button", class: "rc-histp-btn", id: "rc-hist", "aria-expanded": "false", title: "Abrir ou fechar o histórico do recorte",
      onclick: () => rcHistAbrir(E, !E.histAberto) }, ico("history"), h("span", {}, "Histórico"), h("span", { class: "rc-seta", "aria-hidden": "true" }, ico("chevron-down"))),
    h("div", { class: "rc-histp-corpo" },
      h("ol", { class: "rc-passos", id: "rc-passos" }),
      h("button", { type: "button", class: "rc-versoes-btn", id: "rc-versoes-btn", "aria-expanded": "false", onclick: () => rcVersoesAbrir(E, !E.versoesAbertas) },
        h("span", {}, "Versões guardadas"), h("span", { class: "rc-seta", "aria-hidden": "true" }, ico("chevron-down"))),
      h("ul", { class: "rc-hist-lista", id: "rc-versoes", hidden: true }, h("li", { class: "small muted" }, "A carregar…"))));
}
function rcVersoesAbrir(E, on) {
  E.versoesAbertas = on;
  const b = $("#rc-versoes-btn"), ul = $("#rc-versoes"); if (!b || !ul) return;
  b.setAttribute("aria-expanded", String(on)); ul.hidden = !on;
  if (on && !E.histVersoes) rcHistVersoes(E);
}
function rcHistAbrir(E, on) {
  E.histAberto = on;
  const p = $("#rc-histp"); if (!p) return;
  p.dataset.aberto = on ? "1" : "0";
  $("#rc-hist").setAttribute("aria-expanded", String(on));
  if (on) rcHistPassos(E);
}
const RC_PASSO = { fundo: "Tirar", peca: "Acrescentar", incerto: "Incerto" };
function rcPassoTxt(t) {
  if (t.ferramenta === "borracha") return "Borracha";
  if (t.ferramenta === "linha") return t.marca === "peca" ? "Linha para fora" : "Linha para dentro";
  return `${RC_PASSO[t.marca] || "Traço"}${t.ferramenta === "laco" ? " (laço)" : ""}`;
}
const rcPassoSim = (t) => (t.ferramenta === "borracha" ? "borracha" : t.ferramenta === "linha" ? (t.marca === "peca" ? "linha_fora" : "linha_dentro") : (t.marca || "fundo"));
/** Os passos desta edição, de cima para baixo pela ordem em que foram feitos (o 1.º é «Ao abrir»), cada um com o
 *  símbolo da ação; chamado a cada mudança (rcStatus). */
function rcHistPassos(E) {
  const ol = $("#rc-passos"); if (!ol || !E.histAberto) return;
  const n0 = Math.min(E.n0 || 0, E.tracos.length), itens = [];
  for (let i = n0; i <= E.tracos.length; i++) {
    const atual = i === E.pos, desfeito = i > E.pos, t = i > n0 ? E.tracos[i - 1] : null;
    const k = t ? rcPassoSim(t) : null;
    itens.push(h("li", { class: "rc-passo" + (atual ? " atual" : "") + (desfeito ? " desfeito" : ""), "data-pos": String(i) },
      h("button", { type: "button", disabled: atual || E.busy, onclick: () => rcIrPasso(E, i) },
        t ? h("span", { class: `rc-sim rc-sim-${k}`, "aria-hidden": "true" }, RC_SIMB[k]) : h("span", { class: "rc-sim rc-sim-abrir", "aria-hidden": "true" }, "○"),
        h("span", { class: "rc-passo-txt", title: t ? null : (n0 ? "Como estava ao abrir: o recorte guardado" : "Como estava ao abrir") },
          t ? `${i - n0}. ${rcPassoTxt(t)}` : "Ao abrir"),
        atual ? h("span", { class: "rc-agora" }, "agora") : null)));
  }
  ol.replaceChildren(...itens);
}
function rcIrPasso(E, i) {
  if (S.ced !== E || i === E.pos) return;
  E.pos = Math.max(0, Math.min(i, E.tracos.length));
  cedStrokesChanged();
}
async function rcHistVersoes(E) {
  let H;
  try { H = await api(`/api/pieces/${E.pid}/contorno/historico`); }
  catch (e) { const ul = $("#rc-versoes"); if (ul) ul.replaceChildren(h("li", { class: "small muted" }, "Não consegui ler o histórico.")); return; }
  if (S.ced !== E) return;
  E.histVersoes = H;
  const ul = $("#rc-versoes"); if (!ul) return;
  ul.replaceChildren(...H.versoes.map((v) => h("li", { class: "rc-hv" + (v.atual ? " atual" : ""), "data-n": String(v.n) },
    h("img", { src: `/api/pieces/${E.pid}/contorno/historico/${v.n}.png?v=${S.ver}${S.dv || ""}.${H.linhas}`, alt: rcVersaoTxt(v), loading: "lazy" }),
    h("div", { class: "rc-hv-txt" }, h("b", {}, rcVersaoTxt(v)), h("span", { class: "small muted" }, rcData(v.t)),
      v.nota ? h("span", { class: "small" }, v.nota) : null,
      v.atual ? h("span", { class: "small rc-hv-atual" }, "Guardada agora")
        : (v.repor ? h("button", { type: "button", class: "btn rc-hv-btn", onclick: () => rcRepor(E, v, () => {}) }, "Voltar a esta versão")
          : h("span", { class: "small muted" }, "Igual à guardada"))))));
}
async function rcRepor(E, v, fim) {
  if (S.ced !== E) return;
  if (E.dirty && !(await rcConfirmar("Descartar o que pintaste agora e voltar a esta versão?", "Voltar a esta versão", "Cancelar"))) return;
  if (S.ced !== E) return;
  fim();
  try {
    const r = await post(`/api/pieces/${E.pid}/contorno/repor`, v.repor);
    E.dirty = false;
    rcRegistaDesfazer(E, r, `${rcNome(E.d)}: recorte de ${rcData(v.t) || "origem"} reposto.`);
    if (S.ced === E) cedLeave();
  } catch (e) { toast(e.message, true); }
}

// ------------------------------------------------------------ voltar ao recorte automático
async function rcAuto() {
  const E = S.ced; if (!E) return;
  if (!(await rcConfirmar("Voltar ao recorte automático? O recorte que corrigiste deixa de contar (podes desfazer).", "Voltar ao automático", "Cancelar"))) return;
  if (S.ced !== E) return;
  const btn = $("#rc-auto");
  if (btn) { btn.disabled = true; btn.lastChild.textContent = "A repor…"; }
  try {
    const r = await post(`/api/pieces/${E.pid}/contorno/repor`, { para: "automatico" });
    E.dirty = false;
    rcRegistaDesfazer(E, r, `${rcNome(E.d)}: voltou ao recorte automático.`);
    if (S.ced === E) cedLeave();
  } catch (e) {
    toast(e.message, true);
    if (btn && btn.isConnected) { btn.disabled = false; btn.lastChild.textContent = "Voltar ao recorte automático"; }
  }
}

// ------------------------------------------------------------ depois de gravar / sair
function rcDepoisDeGravar(r, E) {
  rcRegistaDesfazer(E, r, `Recorte de ${rcNome(E.d).replace("Saco", "saco")} guardado.`);
}
/** A faixa «Desfazer» (S.undo, a mesma do Montar e de «Peças»): o pedido inverso é o ``desfazer`` do servidor. */
function rcRegistaDesfazer(E, r, msg) {
  writeFailed(r);
  const pid = E.pid, v = E.host.volta;
  if ((S.pecaV[pid] || 0) === E.pv0) pecaMudou(pid);          // o SSE «piece_changed» pode já ter chegado
  const depois = async () => { pecaMudou(pid); await rcRefrescaOrigem(v); };
  S.undo = { painel: true, pecas: v.tipo === "solta" && v.onde === "pecas", tipo: "recorte", msg, depois,
    inversa: r && r.desfazer ? { url: `/api/pieces/${pid}/contorno/repor`, body: r.desfazer } : null,
    razao: r && r.desfazer ? undefined : "o servidor não disse como repor o recorte de antes." };   // ponto 5: fica no histórico, sem desfazer
  S.fixado = null;
  toastUndo(msg);
}
async function rcRefrescaOrigem(v) {
  if (v.tipo === "solta") { soltaRender(); if (typeof drawPcUltimo === "function") drawPcUltimo(); await refreshSolta(); }
  else if (v.tipo === "grupo") { renderMontar(); await loadGrupos(); }
  else if (v.tipo === "diagnostico") { if (S.tab === "diagnostico") { drawDg(); dgContar(); } }   // 2026-12-06: Peças suspeitas
  else { renderMontar(); await refreshPainel(); }
}
function rcSair(E) {
  rcConfirmar.aberta = null;
  rcRefrescaOrigem(E.host.volta).catch(() => {});
  const back = E.host.volta.foco && $(E.host.volta.foco);
  if (back) back.focus({ preventScroll: true });
}

// ------------------------------------------------------------ teclas e tamanho (novo.js chama rcKey antes das suas)
function rcKey(e) {
  if (rcConfirmar.aberta) { if (e.type === "keydown" && e.key === "Escape") { e.preventDefault(); rcConfirmar.aberta(false); } return; }
  cedKey(e);
}
window.addEventListener("resize", () => { if (typeof S !== "undefined" && S.ced) cedOnResize(); });   // pode disparar antes de novo.js definir S
