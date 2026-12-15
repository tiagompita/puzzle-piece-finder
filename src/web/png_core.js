/* Copiar / guardar a imagem de uma peça (PNG) na GUI (F6 passo 1, 2026-11-30; veio do app.js da interface antiga,
 * §19 do gui-design, que saiu na F6 passo 2).
 *
 * Fonte: /api/pieces/<id>.png?pose=board|scan&size=600 (só a peça, fundo transparente, sem sobreposições).
 * O Clipboard só existe num contexto seguro (localhost ou https): fora dele só aparece/funciona «Guardar».
 *
 * Interface:
 *   initPngMenu(seletor, opts)   botão direito numa miniatura que case com ``seletor`` (o <img> ou um contentor com um
 *                                <img> de /api/pieces/P####.png?…pose=board|scan) abre o menu #ctx-menu.
 *   showPngMenu(ev, pid, pose, opts) / closePngMenu() / copyPng(pid, pose, opts) / savePng(pid, pose)
 *   canCopyPng()                 true só com Clipboard de imagens (contexto seguro).
 *   ``opts``: {copiar, guardar: rótulos do menu; rotulo(pid): o nome do menu (acessibilidade); copiada(pid): o aviso depois
 *   de copiar; na: o aviso sem Clipboard; soGuardar: sem «Copiar» quando não há Clipboard (a GUI nova); a antiga mostra
 *   «Copiar» desligado com a explicação}.
 * Precisa de core.js (h, $, toast) e de S.ver.
 */
"use strict";

const piecePngUrl = (pid, pose) => `/api/pieces/${pid}.png?pose=${pose}&size=600&v=${S.ver}${S.dv || ""}`;
const canCopyPng = () => !!(window.isSecureContext && navigator.clipboard && navigator.clipboard.write && window.ClipboardItem);
const COPY_NA = "Copiar não disponível neste browser/endereço (precisa de localhost ou https): usa Guardar PNG";
const PNG_OPTS_ANTIGA = { copiar: "Copiar imagem (PNG)", guardar: "Guardar PNG", rotulo: (pid) => `Imagem de ${pid}`,
  copiada: (pid) => `Imagem de ${pid} copiada`, soGuardar: false, na: COPY_NA };
function closePngMenu() { const m = $("#ctx-menu"); if (m) m.remove(); }
async function savePng(pid, pose) {
  try {
    const r = await fetch(piecePngUrl(pid, pose));
    if (!r.ok) throw new Error(`erro ${r.status}`);
    const url = URL.createObjectURL(await r.blob());
    const a = h("a", { href: url, download: `${pid}_${pose}.png` });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  } catch (e) { toast(`Não consegui guardar a imagem: ${e.message}`, true); }
}
async function copyPng(pid, pose, opts = PNG_OPTS_ANTIGA) {
  if (!canCopyPng()) { toast(opts.na || COPY_NA, true); return; }
  const blobP = fetch(piecePngUrl(pid, pose)).then((r) => { if (!r.ok) throw new Error(`erro ${r.status}`); return r.blob(); });
  blobP.catch(() => {});
  try {
    try { await navigator.clipboard.write([new ClipboardItem({ "image/png": blobP })]); }
    catch (e1) { const b = await blobP; await navigator.clipboard.write([new ClipboardItem({ "image/png": b })]); }
    toast(opts.copiada(pid));
  } catch (e) {
    toast(`Não consegui copiar (${e.message || e}): a guardar a imagem`, true);
    savePng(pid, pose);
  }
}
function showPngMenu(ev, pid, pose, opts = PNG_OPTS_ANTIGA) {
  closePngMenu();
  const ok = canCopyPng();
  const m = h("div", { id: "ctx-menu", role: "menu", "aria-label": opts.rotulo(pid) },
    ok || !opts.soGuardar ? h("button", { type: "button", role: "menuitem", "data-act": "copiar", "aria-disabled": ok ? null : "true", class: ok ? "" : "off",
      title: ok ? null : (opts.na || COPY_NA), onclick: () => { closePngMenu(); copyPng(pid, pose, opts); } }, opts.copiar) : null,
    h("button", { type: "button", role: "menuitem", "data-act": "guardar", onclick: () => { closePngMenu(); savePng(pid, pose); } }, opts.guardar));
  document.body.append(m);
  const r = m.getBoundingClientRect();
  m.style.left = `${Math.max(4, Math.min(ev.clientX, innerWidth - r.width - 4))}px`;
  m.style.top = `${Math.max(4, Math.min(ev.clientY, innerHeight - r.height - 4))}px`;
  m.querySelector("button").focus({ preventScroll: true });   // 2026-12-15: sem isto o painel rolava e o «scroll» fechava o menu
}
const PNG_RE = /\/api\/pieces\/(P\d+)\.png\?(?:[^#]*&)?pose=(board|scan)/;
/** ``pid`` e ``pose`` da imagem de uma peça (o <img> ou o primeiro <img> de um contentor), ou null. */
function pngOf(el) {
  const img = el.tagName === "IMG" ? el : el.querySelector("img");
  const m = img && PNG_RE.exec(img.getAttribute("src") || "");
  return m ? { pid: m[1], pose: m[2] } : null;
}
/** Botão direito numa miniatura (``seletor``) → menu. A sobreposição SVG de .pimg (antiga) fica por cima do <img>,
 * por isso o ouvinte está no contentor e lê a pose do endereço da imagem. */
function initPngMenu(seletor, opts = PNG_OPTS_ANTIGA) {
  document.addEventListener("contextmenu", (ev) => {
    const box = ev.target.closest && ev.target.closest(seletor);
    if (!box) return;
    const p = pngOf(box);
    if (!p) return;
    ev.preventDefault();
    showPngMenu(ev, p.pid, p.pose, opts);
  });
  document.addEventListener("pointerdown", (ev) => { if (!ev.target.closest || !ev.target.closest("#ctx-menu")) closePngMenu(); }, true);
  window.addEventListener("scroll", closePngMenu, true);
  window.addEventListener("resize", closePngMenu);
  window.addEventListener("blur", closePngMenu);
}
