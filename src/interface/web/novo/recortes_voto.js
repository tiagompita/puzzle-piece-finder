/* 2026-12-14 (pedido do Tiago): Diagnóstico › «Escolher recortes». Uma peça de cada vez com 3 a 6 recortes diferentes
 * (do mais suave ao mais agressivo, em ordem baralhada: letras A a F; um deles pode ser o corte aprendido com os recortes manuais). Os botões das letras (ou as teclas 1 a 6) trocam
 * a imagem no mesmo sítio, para se ver a diferença; «Este é o melhor» grava o voto e avança; «Nenhum está bom» grava e
 * oferece o «Corrigir recorte». Os votos vão por POST /api/recortes_voto/votar (só acrescentar; ``inversa`` = o voto
 * anterior), com o dgAcao do Diagnóstico: desfazer e histórico. Servem para afinar o corte; nada se liga sozinho.
 * Usa diagnostico.js (dgAcao, dgPost, drawDg, dgContar), recorte.js (abrirRecorte) e novo.js/core.js (S, h, api, lightbox).
 */
"use strict";

const RV_NIVEL = { sombra: "Com a sombra", leve: "Corte leve", hoje: "Corte de hoje", curvas: "Mais corte nas curvas", tudo: "Mais corte em toda a volta", aprendido: "Aprendido com os teus recortes" };

function rv() {
  if (!S.rv) S.rv = { d: null, i: null, p: null, sel: null };
  return S.rv;
}
const rvNome = (it) => (it.lote !== null && it.lote !== undefined ? `Saco ${it.lote} · nº ${it.n_no_lote ?? "?"}` : "Peça sem saco")
  + (it.celula ? ` · linha ${it.celula[0]}, coluna ${it.celula[1]}` : "");
const rvSrc = (pid, letra) => `/api/recortes_voto/img/${encodeURIComponent(pid)}/${letra}.jpg?v=${S.ver}${S.dv || ""}`;

/** A secção: a ronda, a peça ``S.rv.i`` com as opções (ou o fim). */
async function dgVotos(box) {
  const V = rv();
  const d = await api("/api/recortes_voto");
  V.d = d;
  if (!box.isConnected) return;
  if (!d.amostra && d.motivo === "a_aprender") {
    box.append(h("p", { class: "muted", id: "rv-aprender" }, "A aprender com os teus recortes… (um ou dois minutos, só desta vez)"));
    setTimeout(() => { if (box.isConnected) drawDg(); }, 5000);
    return;
  }
  if (!d.amostra) { box.append(h("p", { class: "muted", id: "rv-vazio" }, "Ainda não há recortes para comparar.")); return; }
  const n = d.itens.length, pg = d.progresso || {};
  if (V.i === null || V.i === undefined) {
    const k = d.itens.findIndex((x) => x.pid === pg.primeira_sem_voto);
    V.i = k >= 0 ? k : 0;
  }
  V.i = Math.max(0, Math.min(V.i, n));
  box.append(h("p", { class: "vj-intro", id: "rv-intro" }, "Qual destes recortes é o mais parecido com a peça real? Troca entre eles e escolhe."));
  box.append(h("div", { class: "vj-nav" },
    h("strong", { id: "rv-pos" }, V.i < n ? `Peça ${V.i + 1} de ${n}` : "Fim"),
    h("button", { class: "btn", type: "button", id: "rv-ant", disabled: V.i === 0 ? true : null, onclick: () => { V.i -= 1; drawDg(); } }, "Anterior"),
    V.i < n ? h("button", { class: "btn", type: "button", id: "rv-seg", onclick: () => { V.i += 1; drawDg(); } }, "Seguinte") : null,
    pg.primeira_sem_voto
      ? h("button", { class: "btn", type: "button", id: "rv-primeira", onclick: () => { V.i = d.itens.findIndex((x) => x.pid === pg.primeira_sem_voto); drawDg(); } },
        "Próxima por votar")
      : null,
    h("span", { class: "small muted", id: "rv-prog" }, `${pg.feitas || 0} de ${n} votadas`)));
  if (V.i >= n) {
    box.append(h("p", { class: "vj-fim", id: "rv-fim" }, pg.acabou ? "Obrigado, votaste em todas." : `Faltam ${n - (pg.feitas || 0)} peças por votar.`));
    box.append(rvResumo(d.resumo));
    return;
  }
  const it = d.itens[V.i];
  const corpo = h("div", { id: "rv-corpo", "data-pid": it.pid }, h("p", { class: "muted", id: "rv-espera" }, "A preparar os recortes…"));
  box.append(corpo);
  if ((d.resumo || {}).n) box.append(rvResumo(d.resumo));
  const p = await api(`/api/recortes_voto/${encodeURIComponent(it.pid)}`);
  if (!corpo.isConnected) return;
  V.p = p;
  if (!p.opcoes.length) { corpo.replaceChildren(h("p", { class: "note", id: "rv-sem" }, "Esta peça não tem recortes para comparar.")); return; }
  for (const l of p.opcoes) { const im = new Image(); im.src = rvSrc(it.pid, l); }      // trocar sem esperar
  V.sel = p.opcoes.includes(p.voto) ? p.voto : p.opcoes[0];
  const img = h("img", { id: "rv-img", src: rvSrc(it.pid, V.sel), alt: "À esquerda o scan com a linha do corte, à direita a peça recortada" });
  const letras = h("div", { class: "rv-letras", role: "group", "aria-label": "Recortes", id: "rv-letras" },
    ...p.opcoes.map((l, k) => h("button", { type: "button", class: "btn rv-l", "data-l": l, title: `Tecla ${k + 1}`, onclick: () => rvVer(l) },
      l, p.voto === l ? h("span", { class: "rv-voto" }, " ✓") : null)));
  const resp = h("div", { class: "rv-resp", id: "rv-resp" },
    h("button", { type: "button", class: "btn primary", id: "rv-melhor", onclick: () => rvVotar(it, V.sel) }, `${V.sel} é o melhor`),
    h("button", { type: "button", class: "btn" + (p.voto === "nenhum" ? " primary" : ""), id: "rv-nenhum", "aria-pressed": p.voto === "nenhum" ? "true" : "false",
      onclick: () => rvVotar(it, "nenhum") }, "Nenhum está bom"),
    p.voto === "nenhum"
      ? h("button", { type: "button", class: "btn", id: "rv-corrigir", onclick: () => abrirRecorte(it.pid, { tipo: "diagnostico" }) }, ico("scissors"), "Corrigir recorte")
      : null);
  // as letras e o voto por cima da imagem: a 1366 × 768 ficam à vista sem deslizar
  corpo.replaceChildren(
    h("figure", { class: "vr-fig rv-fig" },
      h("figcaption", {}, h("strong", {}, rvNome(it)), it.reportada ? h("span", { class: "chip-line vr-manual" }, "reportaste esta peça") : null),
      h("div", { class: "rv-topo" }, letras, resp),
      h("button", { type: "button", class: "vj-img-b", "aria-label": "Ver em ecrã inteiro", onclick: () => lightbox(rvSrc(it.pid, V.sel), `${rvNome(it)} · ${V.sel}`) }, img),
      h("p", { class: "small muted" }, "À esquerda: o scan, com a linha do corte. À direita: a peça recortada. Clica na imagem para a ver maior.")));
  rvVer(V.sel);
}

/** Mostra o recorte ``letra`` no mesmo sítio. */
function rvVer(letra) {
  const V = rv(), c = $("#rv-corpo"), img = $("#rv-img");
  if (!c || !img || !V.p || !V.p.opcoes.includes(letra)) return;
  V.sel = letra;
  img.src = rvSrc(c.dataset.pid, letra);
  for (const b of $$("#rv-letras .rv-l")) { const on = b.dataset.l === letra; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on ? "true" : "false"); }
  const m = $("#rv-melhor");
  if (m) m.textContent = `${letra} é o melhor`;
}

/** Um voto (uma letra ou «nenhum»); uma letra avança para a peça seguinte, «nenhum» fica na peça (com «Corrigir recorte»). */
function rvVotar(it, voto) {
  const V = rv();
  const idx = V.i, n = (V.d && V.d.itens) ? V.d.itens.length : 0;
  dgAcao(dgPost("/api/recortes_voto/votar", { pid: it.pid, voto }), "A gravar…", (res) => {
    if (voto !== "nenhum") V.i = Math.min(idx + 1, n);
    return { tipo: "validar", msg: `${rvNome(it)}: ${voto === "nenhum" ? "«Nenhum está bom»" : `escolheste o ${voto}`}.`, inversa: res.inversa,
      depois: async () => { V.i = idx; setTimeout(() => { if (S.tab === "diagnostico") { drawDg(); dgContar(); } }, 0); } };
  }, { tabuleiro: false });
}

/** «Os teus votos»: por tipo de recorte, quantas vezes foi escolhido (fechado por omissão: diz o que é cada letra). */
function rvResumo(r) {
  if (!r || !r.n) return h("span", {});
  const linhas = Object.entries(RV_NIVEL).map(([k, t]) => {
    const x = (r.niveis || {})[k] || { votos: 0, mostrado: 0 };
    return h("tr", {}, h("td", {}, t), h("td", {}, `${x.votos} de ${x.mostrado}`));
  });
  linhas.push(h("tr", {}, h("td", {}, "Nenhum está bom"), h("td", {}, `${r.nenhum} de ${r.n}`)));
  return h("details", { class: "dg-razoes", id: "rv-resumo" }, h("summary", {}, "Os teus votos até agora"),
    h("table", { class: "dg-tab" }, h("tbody", {}, linhas)));
}

document.addEventListener("keydown", (ev) => {
  if (S.tab !== "diagnostico" || !S.dg || S.dg.sec !== "votos" || ev.ctrlKey || ev.metaKey || ev.altKey) return;
  if (/^(INPUT|TEXTAREA|SELECT)$/.test((ev.target && ev.target.tagName) || "")) return;
  const V = rv(), k = Number(ev.key);
  if (V.p && k >= 1 && k <= V.p.opcoes.length && $("#rv-img")) { rvVer(V.p.opcoes[k - 1]); ev.preventDefault(); }
});
