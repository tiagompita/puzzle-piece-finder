/* Ronda 2026-12-03 «juntas-validacao»: Diagnóstico › «Validar juntas». O Tiago vê, peça a peça, três desenhos da mesma
 * zona do tabuleiro (Hoje, A, B; imagens pré-calculadas em projects/<id>/validacao_juntas/img/) e responde a A e a B.
 * As respostas vão por POST /api/validacao_juntas/responder (só acrescentar a validacao_juntas.jsonl; o servidor devolve
 * ``inversa`` = o mesmo pedido com o valor anterior), por isso usam o dgAcao do Diagnóstico: desfazer de vários passos e
 * histórico. Sem números técnicos no ecrã. Ao responder a A e a B, avança para a peça seguinte.
 * Usa diagnostico.js (dg, dgAcao, dgPost, drawDg) e novo.js/core.js (S, h, api, ico, lightbox).
 */
"use strict";

// 2026-12-06 (o Tiago: «não percebo o que é suposto esta janela fazer»): cada desenho diz o que faz e o que pode
// correr mal, e as respostas são frases de quem olha. As chaves (o que se grava) não mudaram.
const VJ_A = [["recorte_certo", "Sim, está bem"], ["corta", "Não: comeu um bocado da peça"], ["sombra", "Não: ainda se vê a linha preta"],
  ["fundo", "Não: abriu um buraco entre as peças"], ["nao_sei", "Não sei"]];
const VJ_B = [["bom", "Sim, parece a imagem do puzzle"], ["linha_falsa", "Não: aparece uma linha ou mancha que não está no puzzle"], ["nao_sei", "Não sei"]];
const VJ_INFO = {
  hoje: ["Hoje", "Como o programa desenha agora: com a linha preta à volta das peças (a sombra que o scanner deixa)."],
  A: ["A · tira a sombra cortando", "Desenha só a parte colorida da peça, e encosta as peças por essa parte."],
  B: ["B · pinta a sombra", "As peças ficam onde estão; a faixa de sombra é pintada com a cor da própria peça."],
};
const VJ_Q = { A: "Em A, a peça do meio ficou bem?", B: "Em B, as juntas da peça do meio parecem a imagem do puzzle?" };
const VJ_TXT = { A: Object.fromEntries(VJ_A), B: Object.fromEntries(VJ_B) };

function vj() {
  if (!S.vj) S.vj = { d: null, i: null, linha: false };
  return S.vj;
}
const vjImg = (pid, v) => `/api/validacao_juntas/img/${encodeURIComponent(pid)}/${v}.jpg`;

/** A secção: carrega a amostra e as respostas e desenha a peça ``S.vj.i`` (ou o fim). */
async function dgJuntas(box) {
  const V = vj();
  const d = await api("/api/validacao_juntas");
  V.d = d;
  if (!box.isConnected) return;
  if (!d.amostra) {
    box.append(h("p", { class: "muted", id: "vj-vazio" }, "Ainda não há imagens para validar."));
    return;
  }
  const n = d.itens.length;
  const pg = d.progresso || {};
  if (V.i === null || V.i === undefined) {
    const k = d.itens.findIndex((x) => x.item === pg.primeira_sem_resposta);
    V.i = k >= 0 ? k : 0;
  }
  V.i = Math.max(0, Math.min(V.i, n));
  if (V.i >= n) { vjFim(box, d); return; }
  const it = d.itens[V.i];
  const nav = h("div", { class: "vj-nav" },
    h("strong", { id: "vj-pos" }, `Peça ${V.i + 1} de ${n}`),
    h("button", { class: "btn", type: "button", id: "vj-ant", disabled: V.i === 0 ? true : null, onclick: () => { V.i -= 1; drawDg(); } }, "Anterior"),
    h("button", { class: "btn", type: "button", id: "vj-seg", onclick: () => { V.i += 1; drawDg(); } }, "Seguinte"),
    pg.primeira_sem_resposta
      ? h("button", { class: "btn", type: "button", id: "vj-primeira", onclick: () => { V.i = d.itens.findIndex((x) => x.item === pg.primeira_sem_resposta); drawDg(); } },
        "Ir para a primeira sem resposta")
      : null,
    h("span", { class: "small muted", id: "vj-prog" }, `Respondidas: ${pg.completos || 0} de ${n}`));
  box.append(h("div", { class: "vj-intro", id: "vj-intro" },
    h("p", {}, h("strong", {}, "Para que serve: "), "entre as peças vê-se uma linha preta, que é a sombra que o scanner deixa à volta de cada peça. "
      + "Há duas maneiras de a tirar no desenho (A e B), e só os teus olhos dizem qual fica melhor. Nada muda no teu tabuleiro até decidires."),
    h("p", {}, h("strong", {}, "O que fazer: "), "em cada peça, compara A e B com «Hoje» e responde às duas perguntas "
      + "(toca numa imagem para a ver em grande). Quando respondes às duas, passa à peça seguinte."),
    h("p", { class: "small muted" }, `Algumas peças aparecem duas vezes de propósito: é para ver se as respostas batem certo. São ${n} no total; podes parar e voltar quando quiseres.`)),
  nav, h("p", { class: "vj-frase" }, "Olha para a peça do meio e para as juntas com as vizinhas."));
  if (it.aviso) box.append(h("p", { class: "note", id: "vj-aviso" }, it.aviso));
  const sw = h("label", { class: "vj-sw" }, h("input", { type: "checkbox", id: "vj-linha", checked: V.linha ? true : null,
    onchange: (e) => { V.linha = e.target.checked; const im = $("#vj-img-A"); if (im) im.src = vjImg(it.pid, V.linha ? "A_linha" : "A"); } }),
  h("span", {}, "Mostrar a linha por onde A cortou"));
  const fig = (v, rotulo, src, extra) => h("figure", { class: "vj-fig", "data-v": v },
    h("figcaption", {}, rotulo), h("p", { class: "small vj-o-que" }, VJ_INFO[v][1]),
    h("button", { type: "button", class: "vj-img-b", "aria-label": `Ver «${rotulo}» em ecrã inteiro`,
      onclick: (e) => { const im = e.currentTarget.querySelector("img"); lightbox(im.src, rotulo); } },
    h("img", { id: `vj-img-${v}`, src, alt: `Desenho ${rotulo}`, loading: "eager" })),
    extra || null);
  const grupo = (versao, opcoes) => h("div", { class: "vj-resp", role: "group", "aria-label": `Resposta a ${versao}`, id: `vj-resp-${versao}` },
    h("strong", { class: "vj-q" }, VJ_Q[versao]),
    ...opcoes.map(([k, t]) => h("button", { type: "button", class: "btn" + (it[versao] === k ? " primary" : ""), "data-r": k,
      "aria-pressed": it[versao] === k ? "true" : "false", onclick: () => vjResponder(it, versao, k) }, t)));
  box.append(h("div", { class: "vj-figs" },
    fig("hoje", VJ_INFO.hoje[0], vjImg(it.pid, "hoje")),
    fig("A", VJ_INFO.A[0], vjImg(it.pid, V.linha ? "A_linha" : "A"), h("div", { class: "vj-under" }, sw, grupo("A", VJ_A))),
    fig("B", VJ_INFO.B[0], vjImg(it.pid, "B"), h("div", { class: "vj-under" }, grupo("B", VJ_B)))));
  const ta = h("textarea", { id: "vj-nota", maxlength: String(d.nota_max || 500), rows: "2", placeholder: "Nota (opcional)" });
  ta.value = it.nota || "";
  box.append(h("div", { class: "vj-nota" }, h("label", { for: "vj-nota", class: "small muted" }, "Nota livre (opcional)"), ta,
    h("div", { class: "actions" }, h("button", { class: "btn", type: "button", id: "vj-nota-g", onclick: () => vjNota(it, ta.value) }, "Guardar nota"))));
}

function vjFim(box, d) {
  const V = vj();
  const pg = d.progresso || {};
  const n = d.itens.length;
  if (pg.acabou) box.append(h("p", { class: "vj-fim", id: "vj-fim" }, "Obrigado, respondeste a todas."));
  else box.append(h("p", { class: "vj-fim", id: "vj-fim" }, `Chegaste ao fim. Faltam ${n - (pg.completos || 0)} peças por responder.`));
  box.append(h("div", { class: "vj-nav" },
    h("button", { class: "btn", type: "button", id: "vj-ant", onclick: () => { V.i = n - 1; drawDg(); } }, "Anterior"),
    pg.primeira_sem_resposta
      ? h("button", { class: "btn", type: "button", id: "vj-primeira", onclick: () => { V.i = d.itens.findIndex((x) => x.item === pg.primeira_sem_resposta); drawDg(); } },
        "Ir para a primeira sem resposta")
      : null));
}

/** Uma resposta a A ou a B; quando o item fica com as duas, avança para a peça seguinte. O desfazer volta a essa peça. */
function vjResponder(it, versao, resposta) {
  const V = vj();
  const outra = versao === "A" ? "B" : "A";
  const completa = it[outra] !== null && it[outra] !== undefined;
  const idx = V.i;
  const n = (V.d && V.d.itens) ? V.d.itens.length : 0;
  dgAcao(dgPost("/api/validacao_juntas/responder", { item: it.item, versao, resposta }), "A gravar…", (res) => {
    if (completa) V.i = Math.min(idx + 1, n);
    return { tipo: "validar", msg: `Peça ${idx + 1}, ${versao}: «${VJ_TXT[versao][resposta]}».`, inversa: res.inversa,
      depois: async () => { V.i = idx; setTimeout(() => { if (S.tab === "diagnostico") { drawDg(); dgContar(); } }, 0); } };
  });
}
function vjNota(it, txt) {
  const V = vj();
  const idx = V.i;
  dgAcao(dgPost("/api/validacao_juntas/responder", { item: it.item, versao: "nota", nota: txt }), "A gravar…", (res) => ({
    tipo: "validar_nota", msg: `Peça ${idx + 1}: nota guardada.`, inversa: res.inversa,
    depois: async () => { V.i = idx; setTimeout(() => { if (S.tab === "diagnostico") { drawDg(); dgContar(); } }, 0); } }));
}
