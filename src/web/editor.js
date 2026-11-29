/* Editor de contorno por traços (docs/gui-design.md §18, contrato em docs/diagnostico/editor/TRACOS.md §7).
 *
 * Sobreposição de janela inteira (div#ced). O utilizador marca o scan com laço / pincel / borracha em três
 * marcas (peca / fundo / incerto); cada traço é desenhado já, em local, e o servidor resolve o contorno
 * (POST /api/pieces/{id}/contorno/resolver, debounce de 150 ms, 1 pedido em voo, respostas antigas
 * descartadas). As pegas de vértice ficam como retoque opcional do polígono resolvido. Tudo em px do recorte.
 * O motor (traços, resolução ao vivo, vértices, corpo do POST) está em editor_core.js; aqui só fica o anfitrião
 * da interface completa (a janela, a faixa da gémea, o texto do estado, voltar à gaveta).
 * Carregado antes de app.js (usa S, h, $, api, toast, fmt, cellTxt, loadAll, loadLots, openCell, openPiece
 * de app.js só em tempo de execução).
 */
"use strict";

/** Abre o editor na interface completa; ``back`` = {kind: "cell", cell} | {kind: "piece", pid}. */
function openContourEditor(pid, back) {
  return cedOpen(pid, Object.assign({}, CED_HOST_ANTIGO, { back: back || { kind: "piece", pid } }));
}
const CED_HOST_ANTIGO = {
  build: (E) => cedBuild(E),
  sugRender: (E) => cedSugRenderAntigo(E),
  status: (E, v) => cedStatusAntigo(E, v),
  confirmar: (txt) => Promise.resolve(confirm(txt)),
  sair(E) {
    const b = E.host.back;
    if (b && b.kind === "cell") openCell(b.cell[0], b.cell[1], { zoom: false });
    else if (b && b.kind === "piece") openPiece(b.pid);
  },
  async depoisDeGravar(r) {
    for (const m of r.mensagens || []) toast(m);
    if (r.invariantes && r.invariantes.length) toast("INVARIANTES: " + r.invariantes.join("; "), true);
    await loadAll();
    if (S.lots) loadLots().catch(() => {});
  },
};
// ------------------------------------------------------------ construção da janela
function cedBuild() {
  const E = S.ced, d = E.d, root = $("#ced");
  const who = d.lote !== null && d.lote !== undefined ? `Saco ${d.lote} · nº ${d.n_no_lote}` : d.piece;
  const b = (txt, fn, attrs = {}) => h("button", Object.assign({ class: "ced-b", type: "button", onclick: fn }, attrs), txt);
  const view = (kind, label, main) => h("div", { class: "ced-vw" + (main ? " main" : ""), "data-vista": kind },
    h("canvas", { id: main ? "ced-canvas" : `ced-v-${kind}`, tabindex: main ? "0" : null, "aria-label": main ? `contorno de ${d.piece} sobre o scan` : `${label} de ${d.piece}` }),
    h("span", { class: "ced-lab" }, label));
  const views = h("div", { id: "ced-views" },
    view("scan", "Scan + traços + contorno resolvido", true), view("atual", "Máscara atual", false),
    view("diff", "Diferença (ganho magenta, perda ciano)", false), view("final", "Recorte final", false));
  const tools = h("aside", { id: "ced-tools", "aria-label": "Ferramentas do editor de contorno" },
    h("div", { class: "ced-thead" }, h("h2", {}, `Contorno · ${who}`),
      b("▾", () => { $("#ced-tools").classList.toggle("min"); requestAnimationFrame(cedOnResize); }, { id: "ced-collapse", "aria-label": "Recolher a barra de ferramentas", title: "recolher / abrir a barra" }),
      b("Fechar", () => cedClose(), { id: "ced-close", title: "fechar (Esc)" })),
    h("div", { class: "ced-sug", id: "ced-sug", title: CED_SUG_TITLE, hidden: true }),
    h("div", { class: "ced-body" },
      h("p", { class: "small muted ced-who" }, `${d.piece} · ${d.scan_id}` + (d.celula ? ` · ${cellTxt(d.celula)}` : "") + ` · classe ${d.cls || "?"} · `,
        d.manual_override ? h("span", { class: "chip manual" }, "contorno manual") : "contorno da segmentação",
        d.override_pendente ? h("span", { class: "chip mid" }, "por aplicar") : null),
      h("div", { class: "ced-sec" }, h("span", { class: "ced-k" }, "Ferramenta"),
        h("div", { class: "ced-row" }, ...CED_FERRS.map(([k, t, key]) => b(`${t} (${key})`, () => cedSet({ tool: k }), { "data-ferr": k, title: `${t} (tecla ${key})` })))),
      h("div", { class: "ced-sec" }, h("span", { class: "ced-k" }, "Marca"),
        h("div", { class: "ced-row" }, ...CED_MARCAS.map(([k, t, key]) => b([h("i", { class: `ced-sw ${k}` }), `${t} (${key})`], () => cedSet({ marca: k }), { "data-marca": k, title: `${t} (tecla ${key})` })))),
      h("label", { class: "ced-sec ced-raio" }, h("span", { class: "ced-k" }, "Raio ", h("b", { id: "ced-raio-v" }, "8"), " px ([ e ])"),
        h("input", { id: "ced-raio", type: "range", min: "2", max: "60", step: "1", value: "8", oninput: (ev) => cedSet({ raio: Number(ev.target.value) }) })),
      h("p", { class: "small ced-active", id: "ced-active" }),
      h("div", { class: "ced-row" },
        b("Desfazer", () => cedUndo(), { id: "ced-undo", title: "desfazer (Ctrl+Z)" }),
        b("Refazer", () => cedRedo(), { id: "ced-redo", title: "refazer (Ctrl+Y ou Ctrl+Shift+Z)" }),
        b("Limpar traços", () => cedClear(), { id: "ced-clear" })),
      h("div", { class: "ced-row" },
        b("−", () => cedZoom(1 / 1.4), { "aria-label": "Afastar", title: "afastar (roda)" }),
        b("+", () => cedZoom(1.4), { "aria-label": "Aproximar", title: "aproximar (roda)" }),
        b("Ajustar", () => { cedFit(); cedDraw(); cedDrawViews(); }, { title: "ver o recorte inteiro" })),
      h("div", { class: "ced-sec" }, h("span", { class: "ced-k" }, "Vistas"),
        h("div", { class: "ced-row" }, ...CED_VISTAS.map(([k, t]) => b(t, () => cedSetVista(k), { "data-vista-btn": k })),
          b("Lado a lado", () => cedToggleMode(), { id: "ced-mode", title: "alternar entre as vistas lado a lado e uma de cada vez" }))),
      h("div", { class: "ced-row" }, b("Afinar vértices", () => cedToggleRetouch(), { id: "ced-vertices", "aria-pressed": "false", title: "retoque opcional: arrastar vértices do contorno resolvido (clique numa aresta: novo vértice · Delete: apaga)" })),
      h("p", { class: "small ced-status", id: "ced-status" }),
      h("p", { class: "small ced-busy", id: "ced-busy", "aria-live": "polite" }),
      h("p", { class: "small muted ced-help", title: CED_LEGENDA }, CED_AJUDA),
      h("p", { class: "small muted ced-legend", title: CED_LEGENDA }, CED_LEGENDA),
      h("label", { class: "ced-nota" }, h("span", { class: "small muted" }, "Nota (opcional)"),
        h("input", { id: "ced-nota", type: "text", maxlength: "200", value: d.nota || "", placeholder: "ex.: comido no lado de baixo" })),
      h("div", { class: "ced-row ced-save-row" },
        h("button", { class: "ced-b primary", type: "button", id: "ced-save", onclick: (ev) => cedSave(ev.currentTarget) }, "Gravar"),
        b("Cancelar", () => cedClose(), { id: "ced-cancel" }))));
  root.replaceChildren(views, tools);
}

/** banner about the twin's suggested outline (state: suggestion offered / adopted as the starting point). */
function cedSugRenderAntigo(E) {
  const el = $("#ced-sug"); if (!E || !el) return;
  const s = E.sug, b = (txt, fn, id) => h("button", { class: "ced-b", type: "button", id, onclick: fn }, txt);
  if (E.base && E.base.tipo === "gemea") {
    el.hidden = false;
    el.replaceChildren(h("span", {}, `Ponto de partida: contorno da gémea ${E.base.id} · `), b("Voltar ao automático", () => cedSugVoltar(), "ced-voltar-auto"));
  } else if (!s || E.sugIgnorada) {
    el.hidden = true; el.replaceChildren();
  } else if (s.utilizavel) {
    el.hidden = false;
    el.replaceChildren(h("span", {}, `Contorno sugerido pela gémea ${s.gemea} (RMS ${fmt(s.rms_mm, 2)} mm)`),
      h("div", { class: "ced-row" }, b("Usar como ponto de partida", () => cedSugUsar(), "ced-usar-gemea"), b("Ignorar", () => cedSugIgnorar(), "ced-ignorar-gemea")));
  } else {
    el.hidden = false;
    el.replaceChildren(h("span", {}, `Sugestão da gémea ${s.gemea} não utilizável: ${s.motivo || "sem motivo"}`));
  }
}
function cedStatusAntigo(E, v) {
  const el = $("#ced-status"); if (!el) return;
  let extra = "";
  const R = E.res;
  if (R && R.valido) {
    const ret = E.vt && E.vt.edited;
    if (!ret && R.indice_igual && R.aresta_delta_mm2 === 0) extra = " · igual ao contorno atual";
    else {
      if (!ret && typeof R.aresta_delta_mm2 === "number") extra += ` · aresta: Δ ${fmt(R.aresta_delta_mm2, 1)} mm²`;
      const auto = E.d.manual_override ? "igual ao atual" : "igual ao automático";
      extra += ret ? " · índice: recalculado ao gravar"
        : (R.indice_igual ? ` · índice: ${auto}` : ` · índice: ${fmt(R.area_indice_mm2, 1)} mm²`);
    }
  }
  el.replaceChildren((v.texto ? v.texto + extra : "") || (E.busy ? "" : "—"), ...(v.aviso ? [h("span", { class: "ced-warn" }, ` · ${v.aviso}`)] : []));
  el.classList.toggle("bad", !!v.aviso);
  const busy = $("#ced-busy");
  if (busy) busy.textContent = E.busy ? "a resolver…" : "";
}
