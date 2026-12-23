/* GUI nova, F3 (2026-11-29): separador «Importar scan» (ESPEC §4.8, §8.7 P11; maquete Importar.dc.html; I1–I9 do
 * inventário). Três passos: (1) os ficheiros (vários, imagem ou PDF; largar ou escolher), (2) o nº do saco, proposto pelo
 * servidor (``proximo_saco`` de GET /api/import_queue: o seguinte ao maior saco do projeto e da fila) e editável com
 * − / +, com a resolução em «Mais opções», (3) «Importar» → POST /api/ingest (a fila de importação que já existe). A
 * fila mostra-se em linhas compactas (saco, folhas k/n, estado em palavras, Cancelar / Repetir), ao vivo pelos SSE
 * ``queue_changed`` e ``ingest_progress``. No fim: «Encontrei N peças no saco L; K podes ir já buscar» com «Ir montar»
 * e «Ver o saco». As regras de captura são três desenhos simples.
 * F5 parte 2 (2026-11-30): ▲/▼ em cada trabalho em fila (POST /api/import_queue/{id}/mover {posicao}); «Mais opções» com o
 * tipo de folha («Peças soltas», «Peças já montadas (vista explodida)», «Blocos soltos»), a página pNN e «Fixar no
 * tabuleiro automaticamente» (POST /api/ingest com tipo, pagina e auto_anchor: o caminho do CLI --montado/--blocos);
 * a fila inteira também está no Diagnóstico › Atividade (impFilaLinhas).
 * 2026-12-15: «Parar» uma importação a correr e «Apagar» uma importação acabada (as peças das suas folhas postas de
 * lado, com confirmação na linha e «Desfazer»; depois «Repor» ou «Importar de novo»).
 * Usa core.js e novo.js (S, ico, h, api, post, showTab, plural, toastUndo, afterWrite) e pecas.js (verSaco).
 */
"use strict";

// estado em S.imp (novo.js)

const IMP_ESTADO = { em_fila: "na fila", a_correr: "a importar", concluido: "importado", falhado: "falhou", cancelado: "cancelado" };
const IMP_ACEITA = ".pdf,application/pdf,image/*";

async function loadFila() {
  try { S.imp.fila = await api("/api/import_queue"); S.imp.erro = null; } catch (e) { S.imp.erro = e.message; }
  if (!S.imp.editado && S.imp.fila && S.imp.fila.proximo_saco) S.imp.lote = S.imp.fila.proximo_saco;
  if (S.tab === "importar") { drawImpFila(); drawImpLote(); drawImpFim(); }
}
/** SSE ``queue_changed`` (o servidor manda a fila inteira). */
function filaMudou(d) {
  S.imp.fila = d;
  if (!S.imp.editado && d && d.proximo_saco) S.imp.lote = d.proximo_saco;
  if (S.tab === "importar") { drawImpFila(); drawImpLote(); drawImpFim(); }
  if (S.tab === "diagnostico" && typeof drawDgFila === "function") drawDgFila();
  relerFim(d.fila);
  if ((d.fila || []).some((j) => j.estado === "concluido" && S.imp.enviados.some((x) => x.job === j.id && !x.visto))) pecasMudou();
}
/** SSE ``ingest_progress``: o passo de agora de um trabalho a correr (folha k de n). */
function impProgresso(d) {
  if (!d || !d.job) return;
  S.imp.prog = S.imp.prog || {};
  S.imp.prog[d.job] = d;
  if (S.tab === "importar") drawImpFila();
}

function renderImportar() {
  const T = $("#tab-importar");
  if (!T.dataset.built) {
    T.dataset.built = "1";
    T.append(h("div", { class: "largo-cont imp" },
      h("div", { class: "imp-main" },
        h("h2", { class: "imp-titulo" }, "Junta um saco novo"),
        h("ol", { class: "imp-passos" },
          h("li", { class: "imp-passo", id: "imp-p1" }, h("span", { class: "imp-num", "aria-hidden": "true" }, "1"),
            h("div", { class: "imp-corpo" }, h("strong", {}, "A folha digitalizada"), impDrop(), h("ul", { class: "imp-ficheiros", id: "imp-ficheiros" }))),
          h("li", { class: "imp-passo", id: "imp-p2" }, h("span", { class: "imp-num", "aria-hidden": "true" }, "2"),
            h("div", { class: "imp-corpo" }, h("strong", { id: "imp-lote-rot" }, "Número do saco onde as guardas"), impLote(),
              h("details", { class: "mais", id: "imp-mais" }, h("summary", {}, "Mais opções"),
                impTipo(),
                h("label", { class: "imp-dpi" }, "Resolução do scanner (dpi). Vazio: o ficheiro diz; senão 300.",
                  h("input", { type: "number", id: "imp-dpi", min: 50, max: 2400, step: 1, placeholder: "automático", inputmode: "numeric",
                    oninput: (e) => { S.imp.dpi = e.target.value.trim(); } }))))),
          h("li", { class: "imp-passo", id: "imp-p3" }, h("span", { class: "imp-num", "aria-hidden": "true" }, "3"),
            h("div", { class: "imp-corpo" },
              h("button", { class: "btn primary imp-go", type: "button", id: "imp-go", onclick: doImportar }, ico("scan-line"), "Importar"),
              h("p", { class: "small muted" }, "No fim digo-te quantas peças encontrei e quais podes ir já buscar.")))),
        h("div", { id: "imp-fim", "aria-live": "polite" }),
        h("h2", {}, "Importações"),
        h("ul", { class: "imp-fila", id: "imp-fila", "aria-live": "polite" })),
      impRegras()));
  }
  drawImpFicheiros(); drawImpLote(); drawImpTipo(); drawImpFila(); drawImpFim();
  loadFila();
}
// ------------------------------------------------------------ F5 parte 2: o tipo de folha (montadas / blocos)
const IMP_TIPOS = [
  ["soltas", "Peças soltas", "O normal: peças soltas de um saco, afastadas umas das outras."],
  ["montado", "Peças já montadas (vista explodida)",
    "Peças que já estavam montadas no tabuleiro, afastadas um pouco mas na mesma ordem. O programa procura o sítio do grupo pela imagem e pela forma."],
  ["blocos", "Blocos soltos", "Grupos de peças que encaixaste fora do tabuleiro, ainda sem lugar. Ficam na lista dos grupos soltos; nunca se fixam sozinhos."],
];
function impTipo() {
  const box = h("fieldset", { class: "imp-tipo", id: "imp-tipo" }, h("legend", {}, "Tipo de folha"));
  for (const [k, t] of IMP_TIPOS) {
    box.append(h("label", { class: "imp-tipo-o" }, h("input", { type: "radio", name: "imp-tipo", value: k, id: `imp-tipo-${k}`,
      onchange: () => { S.imp.tipo = k; drawImpTipo(); } }), h("span", {}, t)));
  }
  box.append(h("p", { class: "small muted", id: "imp-tipo-txt" }),
    h("div", { class: "imp-legado", id: "imp-legado" },
      h("label", { class: "imp-dpi" }, "Página (como está escrito na folha, por exemplo p05)",
        h("input", { type: "text", id: "imp-pagina", placeholder: "p05", spellcheck: "false", autocomplete: "off",
          oninput: (e) => { S.imp.pagina = e.target.value.trim(); } })),
      h("label", { class: "menu-check imp-auto" }, h("input", { type: "checkbox", id: "imp-auto", checked: true,
        onchange: (e) => { S.imp.auto = e.target.checked; } }), h("span", {}, "Fixar no tabuleiro automaticamente")),
      h("p", { class: "small muted" }, "Ligado: um grupo de que o programa tem a certeza fica logo fixado no tabuleiro. Desligado: todos ficam na lista dos grupos soltos, para os fixares tu."),
      h("p", { class: "small muted" }, "Uma folha destas vai sozinha (um ficheiro). Cada folha só se importa uma vez: a mesma folha outra vez dá erro.")));
  return box;
}
function drawImpTipo() {
  const t = S.imp.tipo || "soltas", leg = t !== "soltas";
  for (const [k] of IMP_TIPOS) { const r = $(`#imp-tipo-${k}`); if (r) r.checked = k === t; }
  const txt = $("#imp-tipo-txt"); if (txt) txt.textContent = (IMP_TIPOS.find((x) => x[0] === t) || [, , ""])[2];
  const L = $("#imp-legado"); if (L) L.hidden = !leg;
  const a = $("#imp-auto"); if (a) { a.checked = S.imp.auto !== false; a.disabled = t === "blocos"; }
  const lr = $("#imp-lote-linha"); if (lr) lr.hidden = leg;
  const rot = $("#imp-lote-rot"); if (rot) rot.textContent = leg ? "Estas peças não vão para um saco" : "Número do saco onde as guardas";
  const m = $("#imp-mais"); if (m && leg) m.open = true;
}
function impDrop() {
  const inp = h("input", { type: "file", id: "imp-file", multiple: true, accept: IMP_ACEITA, class: "imp-file-input",
    onchange: (e) => { impJunta(e.target.files); e.target.value = ""; } });
  const z = h("label", { class: "imp-drop", id: "imp-drop", for: "imp-file" }, inp, ico("scan-line"),
    h("span", { class: "imp-drop-t" }, "Larga aqui o ficheiro ou clica para escolher"),
    h("span", { class: "small muted" }, "imagem ou PDF do scanner; várias folhas podem ir juntas"));
  z.addEventListener("dragover", (e) => { e.preventDefault(); z.classList.add("sobre"); });
  z.addEventListener("dragleave", () => z.classList.remove("sobre"));
  z.addEventListener("drop", (e) => { e.preventDefault(); z.classList.remove("sobre"); if (e.dataTransfer) impJunta(e.dataTransfer.files); });
  return z;
}
function impJunta(list) {
  const ok = Array.from(list || []).filter((f) => /\.pdf$/i.test(f.name) || (f.type || "").startsWith("image/") || /\.(jpe?g|png|tiff?)$/i.test(f.name));
  if (list && list.length && !ok.length) toast("Escolhe uma imagem ou um PDF do scanner.", true);
  for (const f of ok) if (!S.imp.files.some((x) => x.name === f.name && x.size === f.size)) S.imp.files.push(f);
  S.imp.fim = null;
  drawImpFicheiros(); drawImpFim();
}
const tamanho = (n) => (n >= 1 << 20 ? `${(n / (1 << 20)).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} kB`);
function drawImpFicheiros() {
  const ul = $("#imp-ficheiros");
  if (!ul) return;
  ul.replaceChildren(...S.imp.files.map((f, i) => h("li", {}, h("span", { class: "imp-nome" }, f.name), h("span", { class: "small muted" }, tamanho(f.size)),
    h("button", { type: "button", class: "icon-btn", "aria-label": `Tirar ${f.name}`, title: "Tirar", onclick: () => { S.imp.files.splice(i, 1); drawImpFicheiros(); } }, ico("x")))));
  const b = $("#imp-go");
  if (b) b.disabled = !S.imp.files.length || S.imp.a_enviar;
}
function impLote() {
  const inp = h("input", { type: "number", id: "imp-lote", min: 1, step: 1, inputmode: "numeric", "aria-labelledby": "imp-lote-rot",
    oninput: (e) => { const v = parseInt(e.target.value, 10); S.imp.lote = Number.isFinite(v) ? v : null; S.imp.editado = true; drawImpNota(); } });
  const passo = (k) => () => { S.imp.lote = Math.max(1, (S.imp.lote || 1) + k); S.imp.editado = true; drawImpLote(); };
  return h("div", { class: "imp-lote", id: "imp-lote-linha" },
    h("button", { type: "button", class: "btn imp-mm", id: "imp-menos", "aria-label": "Saco anterior", onclick: passo(-1) }, "−"),
    inp,
    h("button", { type: "button", class: "btn imp-mm", id: "imp-mais-1", "aria-label": "Saco seguinte", onclick: passo(1) }, "+"),
    h("span", { class: "small muted", id: "imp-nota" }));
}
function drawImpLote() {
  const inp = $("#imp-lote");
  if (!inp) return;
  if (document.activeElement !== inp) inp.value = S.imp.lote ?? "";
  drawImpNota();
}
function drawImpNota() {
  const n = $("#imp-nota"), F = S.imp.fila;
  if (!n) return;
  const prox = F && F.proximo_saco, L = S.imp.lote;
  if (!L) n.textContent = "escreve o nº do saco";
  else if (prox && L === prox) n.textContent = "o seguinte ao último";
  else if (prox && L < prox) n.textContent = `o saco ${L} já existe: as peças juntam-se às que lá estão`;
  else n.textContent = "";
}
async function doImportar() {
  const I = S.imp;
  if (!I.files.length || I.a_enviar) return;
  const tipo = I.tipo || "soltas", leg = tipo !== "soltas";
  if (leg) {
    if (!/^p?\d{1,3}$/i.test(I.pagina || "")) { toast("Escreve a página da folha, por exemplo p05.", true); $("#imp-pagina").focus(); return; }
    if (I.files.length !== 1) { toast("Uma folha de montadas ou de blocos vai sozinha: escolhe só um ficheiro.", true); return; }
  } else if (!I.lote || I.lote < 1) { toast("Escreve o número do saco.", true); $("#imp-lote").focus(); return; }
  const fd = new FormData();
  if (leg) {
    fd.append("tipo", tipo); fd.append("pagina", I.pagina);
    fd.append("auto_anchor", tipo === "montado" && I.auto !== false ? "1" : "0");
  } else fd.append("lote", String(I.lote));
  if (I.dpi) fd.append("dpi", I.dpi);
  for (const f of I.files) fd.append("files", f, f.name);
  I.a_enviar = true; drawImpFicheiros();
  const b = $("#imp-go"); if (b) b.textContent = "A enviar…";
  try {
    const r = await api("/api/ingest", { method: "POST", body: fd });
    I.enviados.push({ job: r.job, lote: leg ? null : I.lote, folhas: r.folhas, avisos: r.avisos || [], erros: r.erros || [] });
    I.files = []; I.editado = false; I.fim = null;
    toast(leg ? `Folha ${I.pagina} na fila.` : `Saco ${I.lote} na fila (${plural(r.folhas, "folha", "folhas")}).`);
    await loadFila();
  } catch (e) { toast(e.message, true); }
  finally {
    I.a_enviar = false;
    const bb = $("#imp-go"); if (bb) bb.replaceChildren(ico("scan-line"), "Importar");
    drawImpFicheiros(); drawImpFila(); drawImpFim();
  }
}
// ------------------------------------------------------------ a fila
function impEstadoTxt(j) {
  if (j.tipo === "reler") return { em_fila: "à espera para ser lida de novo", a_correr: "a ler de novo…", concluido: j.texto ? `lida de novo: ${j.texto}` : "lida de novo",
    falhado: `não foi lida de novo: ${j.erro || "erro"}`, cancelado: "cancelada" }[j.estado] || j.estado;
  if (j.apagada) return "apagada (peças postas de lado)";
  if (j.estado === "a_correr" && j.parar) return "a parar depois desta folha…";
  if (j.estado === "cancelado" && j.parado) return `parada: ${plural(j.n_pecas || 0, "peça importada", "peças importadas")}`;
  if (j.estado === "a_correr") {
    const p = (S.imp.prog || {})[j.id];
    const k = p && p.k ? p.k : j.folhas_feitas + 1;
    return `a importar a folha ${Math.min(k, j.folhas_total)} de ${j.folhas_total}…`;
  }
  if (j.estado === "concluido") return `importado: ${plural(j.n_pecas || 0, "peça", "peças")}`;
  if (j.estado === "falhado") return "falhou" + (j.erro ? `: ${j.erro}` : "");
  return IMP_ESTADO[j.estado] || j.estado;
}
function drawImpFila() {
  const ul = $("#imp-fila");
  if (!ul) return;
  const F = S.imp.fila;
  if (!F) { ul.replaceChildren(h("li", { class: "muted small" }, S.imp.erro ? `Não consegui ler a fila: ${S.imp.erro}` : "A carregar…")); return; }
  const ativos = (F.fila || []).filter((j) => ["em_fila", "a_correr"].includes(j.estado));
  const fim = (F.fila || []).filter((j) => !["em_fila", "a_correr"].includes(j.estado)).slice(0, 3);
  const js = ativos.concat(fim);
  if (!js.length) { ul.replaceChildren(h("li", { class: "muted small", id: "imp-fila-vazia" }, "Nenhuma importação por agora.")); return; }
  ul.replaceChildren(...impFilaLinhas(js, false));
}
const IMP_LEG_TXT = { montado: "Folha de montadas", blocos: "Folha de blocos" };
/** O nome de um trabalho: «Saco 9», «Folha de montadas p05» ou «Saco 2, folha 1» (ler de novo uma só folha). */
const impJobNome = (j) => (j.tipo === "reler" ? `Saco ${j.lote}` + (j.folha_n ? `, folha ${j.folha_n}` : "") : IMP_LEG_TXT[j.tipo] ? `${IMP_LEG_TXT[j.tipo]} ${j.pagina_legado || ""}`.trim() : `Saco ${j.lote}`);
/** As linhas da fila (aqui e no Diagnóstico › Atividade): Cancelar / Repetir e, nos trabalhos em fila, ▲/▼ (mudar a
 *  ordem: POST …/mover {posicao}, 0 = a seguir). ``full``: com a hora e o erro por extenso. */
function impFilaLinhas(js, full) {
  const pend = js.filter((j) => j.estado === "em_fila").length;
  return js.map((j) => {
    const acoes = [];
    if (j.estado === "em_fila" && pend > 1) {
      const p = j.posicao ?? 0;
      acoes.push(h("button", { type: "button", class: "btn imp-ord", "data-acao": "subir", "aria-label": `Pôr ${impJobNome(j)} mais cedo na fila`, title: "Mais cedo",
        disabled: p <= 0 ? true : null, onclick: () => impAcao(j, "mover", { posicao: p - 1 }) }, ico("chevron-up")));
      acoes.push(h("button", { type: "button", class: "btn imp-ord", "data-acao": "descer", "aria-label": `Pôr ${impJobNome(j)} mais tarde na fila`, title: "Mais tarde",
        disabled: p >= pend - 1 ? true : null, onclick: () => impAcao(j, "mover", { posicao: p + 1 }) }, ico("chevron-down")));
    }
    if (j.estado === "em_fila") acoes.push(h("button", { type: "button", class: "btn", "data-acao": "cancelar", onclick: () => impAcao(j, "cancelar") }, ico("x"), "Cancelar"));
    // 2026-12-15: «Parar» uma importação a correr (pára no fim da folha em que vai; as folhas feitas ficam)
    if (j.estado === "a_correr" && !j.parar && j.tipo !== "reler") acoes.push(h("button", { type: "button", class: "btn", "data-acao": "parar", onclick: () => impAcao(j, "parar") }, ico("square"), "Parar"));
    const conf = S.imp.apagar === j.id;
    if (j.tipo === "reler") {
      if (j.desfazer) acoes.push(h("button", { type: "button", class: "btn", "data-acao": "reler-desfazer", onclick: () => relerDesfazer(j) }, ico("undo-2"), "Desfazer"));
      if (j.estado === "falhado") acoes.push(h("button", { type: "button", class: "btn", "data-acao": "repetir", onclick: () => impAcao(j, "repetir") }, ico("rotate-cw"), "Repetir"));
    } else if (conf) {
      // «Apagar esta importação»: confirmação na própria linha
      acoes.push(h("span", { class: "small imp-apagar-q" }, `Pôr de lado ${plural(j.n_vivas || 0, "peça", "peças")}?`),
        h("button", { type: "button", class: "btn primary", "data-acao": "apagar-sim", onclick: () => impApagar(j, "apagar_importacao") }, "Sim, apagar"),
        h("button", { type: "button", class: "btn", "data-acao": "apagar-nao", onclick: () => { S.imp.apagar = null; impRedesenhar(); } }, "Não"));
    } else if (j.apagada) {
      acoes.push(h("button", { type: "button", class: "btn", "data-acao": "repor", onclick: () => impApagar(j, "repor_importacao") }, ico("undo-2"), "Repor"),
        h("button", { type: "button", class: "btn", "data-acao": "repetir", onclick: () => impAcao(j, "repetir") }, ico("rotate-cw"), "Importar de novo"));
    } else {
      if (j.estado === "falhado" || j.estado === "cancelado") acoes.push(h("button", { type: "button", class: "btn", "data-acao": "repetir", onclick: () => impAcao(j, "repetir") }, ico("rotate-cw"), j.parado ? "Continuar" : "Repetir"));
      if (["concluido", "cancelado", "falhado"].includes(j.estado) && (j.scans || []).length && j.n_vivas)
        acoes.push(h("button", { type: "button", class: "btn", "data-acao": "apagar", onclick: () => { S.imp.apagar = j.id; impRedesenhar(); } }, ico("trash"), "Apagar"));
    }
    return h("li", { class: "imp-job", "data-job": j.id, "data-estado": j.estado, "data-posicao": j.posicao ?? "" },
      h("span", { class: "imp-job-saco" }, impJobNome(j)),
      h("span", { class: "small muted" }, (j.tipo === "reler" ? "ler de novo" : `folhas ${j.folhas_feitas}/${j.folhas_total}`) + (full && j.t_adicionado ? ` · ${String(j.t_adicionado).replace("T", " ").slice(0, 16)}` : "")),
      h("span", { class: "imp-job-est" }, j.estado === "a_correr" ? h("span", { class: "spin", "aria-hidden": "true" }) : null, impEstadoTxt(j)),
      h("span", { class: "imp-job-acoes" }, acoes));
  });
}
function impRedesenhar() {
  if (S.tab === "importar") drawImpFila();
  if (S.tab === "diagnostico" && typeof drawDgFila === "function") drawDgFila();
}
/** «Apagar esta importação» / «Repor» (2026-12-15): POST /api/confirm {acao, job}; o desfazer é o pedido inverso. */
async function impApagar(j, acao) {
  if (S.imp.aGravar) return;
  S.imp.aGravar = true; S.imp.apagar = null;
  $$(".imp-job button").forEach((b) => { b.disabled = true; });
  const nome = impJobNome(j);
  try {
    const r = await post("/api/confirm", { acao, job: j.id });
    if (r && r.error) { toast(r.error, true); return; }
    writeFailed(r);
    const n = (r.pecas || []).length;
    const msg = acao === "apagar_importacao" ? `${nome}: importação apagada (${plural(n, "peça posta", "peças postas")} de lado).`
      : `${nome}: importação reposta (${plural(n, "peça volta", "peças voltam")}).`;
    S.undo = { tipo: acao, painel: true, msg, inversa: r.inversa }; S.fixado = null;
    toastUndo(msg);
    await loadFila();
    pecasMudou();
    await afterWrite(r);
  } catch (e) { toast(e.message, true); }
  finally { S.imp.aGravar = false; impRedesenhar(); }
}
// ------------------------------------------------------------ «Ler de novo» uma folha já importada (2026-12-22)
/** O botão «Ler de novo» de uma folha (em «Peças»): pergunta na própria linha e põe o trabalho na fila. As peças ficam com
 *  o mesmo número, saco e lugar; só o recorte muda, e entram as que faltavam (src/leitura/reler.py). */
function relerBotao(b, f, i) {
  const box = h("span", { class: "pc-reler", "data-folha": f.scan_id });
  const aCorrer = () => ((S.imp.fila && S.imp.fila.fila) || []).some((j) => j.tipo === "reler" && j.folha === f.scan_id && ["em_fila", "a_correr"].includes(j.estado));
  const espera = () => box.replaceChildren(h("span", { class: "small muted", role: "status" }, h("span", { class: "spin", "aria-hidden": "true" }), "A ler de novo…"));
  const normal = () => {
    if (aCorrer()) { espera(); return; }
    box.replaceChildren(h("button", { type: "button", class: "linkish", "data-acao": "reler", title: "Volta a recortar as peças desta folha, com a mesma imagem", onclick: pergunta },
      ico("rotate-cw"), "Ler de novo"));
  };
  const pergunta = () => {
    box.replaceChildren(h("span", { class: "small" }, "Recortar outra vez as peças desta folha? Os números e o que já montaste ficam como estão."),
      h("button", { type: "button", class: "btn primary", "data-acao": "reler-sim", onclick: async () => {
        espera();
        try {
          const r = await post(`/api/scans/${f.scan_id}/reler`, {});
          relidasDaqui().add(r.job);
          toast(`${b.titulo}, folha ${i + 1}: a ler de novo. Aviso quando acabar.`);
        } catch (e) { toast(e.message, true); normal(); }
      } }, "Ler de novo"),
      h("button", { type: "button", class: "btn", "data-acao": "reler-nao", onclick: normal }, "Não"));
    box.querySelector('[data-acao="reler-sim"]').focus();
  };
  normal();
  return box;
}
const relidasDaqui = () => S.imp.relidas || (S.imp.relidas = new Set());   // trabalhos pedidos nesta página, ainda por anunciar
/** O fim de uma leitura pedida nesta página: a faixa com o resultado e «Desfazer». */
function relerFim(fila) {
  for (const j of fila || []) {
    if (j.tipo !== "reler" || !relidasDaqui().has(j.id) || !["concluido", "falhado", "cancelado"].includes(j.estado)) continue;
    S.imp.relidas = new Set([...S.imp.relidas].filter((x) => x !== j.id));
    pecasMudou();
    if (j.estado !== "concluido") { toast(`${impJobNome(j)}: ${impEstadoTxt(j)}`, true); continue; }
    const msg = `${impJobNome(j)} lida de novo: ${j.texto}.`;
    S.undo = { tipo: "reler", painel: true, msg, inversa: { url: "/api/confirm", body: { acao: "reler_desfazer", scan: j.folha } } };
    S.fixado = null;
    toastUndo(msg);
  }
}
async function relerDesfazer(j) {
  if (S.imp.aGravar) return;
  S.imp.aGravar = true;
  $$(".imp-job button").forEach((b) => { b.disabled = true; });
  try {
    const r = await post("/api/confirm", { acao: "reler_desfazer", scan: j.folha });
    writeFailed(r);
    toast(`${impJobNome(j)}: voltou à leitura anterior.`);
    await loadFila();
    pecasMudou();
    await afterWrite(r);
  } catch (e) { toast(e.message, true); }
  finally { S.imp.aGravar = false; impRedesenhar(); }
}
async function impAcao(j, acao, body) {
  try {
    const r = await api(`/api/import_queue/${j.id}/${acao}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    if (r && r.error) toast(r.error, true);
    else if (r && r.fila) filaMudou(r);
    if (acao === "repetir") { const x = S.imp.enviados.find((e) => e.job === j.id); if (x) x.visto = false; }
  } catch (e) { toast(e.message, true); }
}
// ------------------------------------------------------------ o fim de uma importação
/** O último trabalho enviado desta página que acabou: a mensagem com quantas peças entraram e quantas se podem ir já
 *  buscar (itens do Montar com esse saco), «Ir montar» e «Ver o saco». */
function drawImpFim() {
  const box = $("#imp-fim");
  if (!box) return;
  const F = S.imp.fila, jobs = (F && F.fila) || [];
  let alvo = null;
  for (const e of S.imp.enviados.slice().reverse()) {
    const j = jobs.find((x) => x.id === e.job);
    if (j && ["concluido", "falhado"].includes(j.estado)) { alvo = { e, j }; break; }
    if (j) break;                                          // o último enviado ainda corre: nada a dizer por agora
  }
  if (!alvo) { box.replaceChildren(); return; }
  const { e, j } = alvo;
  e.visto = true;
  if (j.estado === "falhado") {
    box.replaceChildren(h("div", { class: "imp-fim erro", "data-estado": "falhado" }, h("strong", {}, `A importação ${IMP_LEG_TXT[j.tipo] ? "da " + impJobNome(j).toLowerCase() : "do saco " + j.lote} falhou.`),
      j.erro ? h("p", { class: "small" }, j.erro) : null,
      h("div", { class: "actions" }, h("button", { class: "btn", type: "button", onclick: () => impAcao(j, "repetir") }, ico("rotate-cw"), "Repetir"))));
    return;
  }
  const L = j.lote, n = j.n_pecas || 0;
  if (IMP_LEG_TXT[j.tipo]) {                                  // F5 parte 2: uma folha de montadas / blocos não tem saco
    box.replaceChildren(h("div", { class: "imp-fim", "data-estado": "concluido", "data-tipo": j.tipo },
      h("strong", { id: "imp-fim-txt" }, `Encontrei ${plural(n, "peça", "peças")} na ${impJobNome(j).toLowerCase()}.`),
      h("div", { class: "actions" },
        h("button", { class: "btn primary", type: "button", id: "imp-ver-grupos", onclick: () => verGruposSoltos() }, ico("layout-grid"), "Ver os grupos soltos"))));
    return;
  }
  const k = ((S.montar && S.montar.itens) || []).filter((it) => String(it.lote) === String(L)).length;
  const txt = `Encontrei ${plural(n, "peça", "peças")} no saco ${L}` + (n ? `; ${k === 0 ? "nenhuma para ir buscar já" : (k === 1 ? "1 podes ir já buscar" : `${k} podes ir já buscar`)}.` : ".");
  box.replaceChildren(h("div", { class: "imp-fim", "data-estado": "concluido", "data-lote": L, "data-k": k },
    h("strong", { id: "imp-fim-txt" }, txt),
    (j.avisos || []).length ? h("p", { class: "small muted" }, `Avisos: ${j.avisos.join("; ")}`) : null,
    h("div", { class: "actions" },
      h("button", { class: "btn primary", type: "button", id: "imp-ir-montar", onclick: () => { sess.saco = null; saveSess(); showTab("montar"); loadMontar(); } }, ico("puzzle"), "Ir montar"),
      h("button", { class: "btn", type: "button", id: "imp-ver-saco", onclick: () => verSaco(L) }, ico("layout-grid"), "Ver o saco"))));
}
// ------------------------------------------------------------ as regras de captura (P11: desenhos simples)
function impRegras() {
  const sv = (kids) => s("svg", { viewBox: "0 0 96 64", class: "imp-desenho", "aria-hidden": "true" }, ...kids);
  const peca = (x, y, cor) => s("rect", { x, y, width: 18, height: 16, rx: 3, fill: cor });
  const verde = sv([s("rect", { x: 2, y: 2, width: 92, height: 60, rx: 6, fill: "#2f9e57" }), peca(14, 12, "#ead9a4"), peca(46, 30, "#a9c6e3"), peca(66, 10, "#d9c08a")]);
  const afast = sv([s("rect", { x: 2, y: 2, width: 92, height: 60, rx: 6, fill: "#2f9e57" }), peca(10, 22, "#ead9a4"), peca(39, 22, "#a9c6e3"), peca(68, 22, "#d9c08a"),
    s("path", { d: "M30 46h8M59 46h8", stroke: "#ecebe7", "stroke-width": 2, "stroke-linecap": "round" })]);
  const dpi = sv([s("rect", { x: 8, y: 14, width: 80, height: 40, rx: 6, fill: "#323742" }), s("rect", { x: 14, y: 8, width: 68, height: 8, rx: 3, fill: "#4a505c" }),
    s("text", { x: 48, y: 41, "text-anchor": "middle", "font-size": 16, "font-weight": 700, fill: "#f2b43c" }, document.createTextNode("300"))]);
  return h("aside", { class: "imp-regras", "aria-label": "Para o scan sair bem" }, h("h2", {}, "Para o scan sair bem"),
    h("ul", {},
      h("li", {}, verde, h("span", {}, "Fundo verde por trás das peças")),
      h("li", {}, afast, h("span", {}, "Peças afastadas, sem se tocarem")),
      h("li", {}, dpi, h("span", {}, "Scanner a 300 dpi, imagem para cima"))));
}
