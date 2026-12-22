/* Guarda contra o clique «que caiu noutro botão» (2026-12-15).
 *
 * O Tiago deixa o rato em cima de um botão e clica quando quer; se, entretanto, a página mexer (uma imagem que chega, um
 * aviso que entra, uma lista que se atualiza), o clique cai no botão que o salto pôs debaixo do ponteiro (foi assim que
 * um grupo do céu saiu do lugar). A causa corrige-se guardando o espaço de tudo o que carrega depois (novo.css); esta
 * guarda é a rede para o que ainda mexer.
 *
 * Regra: um clique de rato é ignorado (com «O ecrã mexeu-se: clica outra vez.») quando
 * - o botão debaixo do clique NÃO é o que estava debaixo do rato quando o rato se mexeu pela última vez, e
 * - a página mudou (DOM, imagem carregada, fim de animação, janela) depois desse movimento, há menos de ``SALTO.ms``.
 * O mesmo botão redesenhado ou um pouco deslocado continua a ser o mesmo (chave = id, ou texto + dados do botão e do
 * bloco onde está: dois «Fechar» de reports diferentes são botões diferentes). Rolar a página com a roda ou as teclas é
 * o Tiago a apontar: o botão debaixo do rato volta a ler-se depois. Teclado (``detail`` 0), cliques feitos por código e
 * o toque nunca são travados: no toque não há ponteiro parado em cima de um botão, e travar toques logo depois de um
 * redesenho apanhava toques legítimos (medido nos testes de telemóvel).
 *
 * Exposto em ``window.SALTO`` (``ms``, ``travados``) para os testes; desligada sob ``navigator.webdriver`` (ver ``ms``). */
const SALTO = {
  // nos testes automáticos (``navigator.webdriver``) desligada: o robô clica dezenas de ms depois de cada redesenho, o que
  // num humano é o salto e num robô não; os testes da guarda (tests/test_gui_novo_salto.py) põem ``SALTO.ms = 400``
  ms: navigator.webdriver ? 0 : 400,
  sel: 'button, a[href], summary, [role="button"], input[type="checkbox"], input[type="radio"], select',
  bloco: '[id], [data-report], [data-rep], [data-cell], [data-piece], [data-pid], [data-grupo], [data-tipo]',
  mexeu: 0,         // último movimento real do rato (performance.now)
  rx: null, ry: null,
  sob: null,        // chave do botão debaixo do rato no último movimento (null = nenhum)
  mudou: 0,         // última mudança da página
  travados: 0,
};
function saltoAlvo(el) {
  const b = el && el.closest ? el.closest(SALTO.sel) : null;
  return b && !b.closest("#board") ? b : null;
}
function saltoChave(b) {
  if (!b) return null;
  if (b.id) return "#" + b.id;
  let k = (b.getAttribute("aria-label") || b.textContent || "").trim().slice(0, 80) + JSON.stringify(b.dataset);
  const a = b.parentElement && b.parentElement.closest(SALTO.bloco);
  if (a) k += "|" + (a.id ? "#" + a.id : JSON.stringify(a.dataset));
  return k;
}
function saltoLerSob() {
  if (SALTO.rx === null) return;
  SALTO.sob = saltoChave(saltoAlvo(document.elementFromPoint(SALTO.rx, SALTO.ry)));
  SALTO.mexeu = performance.now();
}
(function saltoIniciar() {
  const board = () => document.getElementById("board");
  const mudou = () => { SALTO.mudou = performance.now(); };
  new MutationObserver((recs) => {
    const b = board();
    const t = document.getElementById("toast");
    // o tabuleiro (arrastos, zoom) e os avisos flutuantes não mexem nos botões
    if (recs.every((r) => (b && b.contains(r.target)) || (t && t.contains(r.target)))) return;
    mudou();
  }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, characterData: true });
  for (const ev of ["load", "animationend", "transitionend"]) document.addEventListener(ev, mudou, true);
  window.addEventListener("resize", mudou);
  // rolar com a roda ou as teclas: o que fica debaixo do rato é o que o Tiago está a apontar
  for (const ev of ["wheel", "keydown"]) {
    window.addEventListener(ev, () => requestAnimationFrame(() => requestAnimationFrame(saltoLerSob)), { capture: true, passive: true });
  }
  window.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse" && e.pointerType !== "pen") return;
    if (e.clientX === SALTO.rx && e.clientY === SALTO.ry) return;   // sem movimento (o browser a atualizar o «hover»)
    SALTO.rx = e.clientX; SALTO.ry = e.clientY; SALTO.mexeu = performance.now();
    SALTO.sob = saltoChave(saltoAlvo(e.target));
  }, { capture: true, passive: true });
  window.addEventListener("click", (e) => {
    if (!e.isTrusted || e.detail === 0) return;                    // teclado ou código
    if (e.pointerType && e.pointerType !== "mouse" && e.pointerType !== "pen") return;   // toque
    const b = saltoAlvo(e.target);
    if (!b) return;
    const now = performance.now();
    if (SALTO.mudou <= SALTO.mexeu || now - SALTO.mudou >= SALTO.ms) return;
    if (saltoChave(b) === SALTO.sob) return;                        // o botão que estava debaixo do rato
    e.preventDefault();
    e.stopImmediatePropagation();
    SALTO.travados += 1;
    SALTO.sob = saltoChave(b);                                       // avisado: o clique seguinte no mesmo sítio conta
    if (typeof toast === "function") toast("O ecrã mexeu-se: clica outra vez.");
  }, true);
})();
