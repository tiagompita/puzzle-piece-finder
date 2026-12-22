/* Tabuleiro comum às interfaces web: raster do servidor (/api/board.jpg: arte + recortes reais) + sobreposição SVG no
 * mesmo viewBox (unidades de célula: x = coluna, y = linha * hr). Aqui: classes da legenda do servidor, geometria,
 * vista (zoom / deslocar), raster de detalhe com zoom, ponteiro (roda, pinça, arrastar) e grelha.
 *
 * INTERFACE COM A CASCA (declarada na F1b, 2026-11-11; tests/test_board_interface.py carrega este ficheiro só com ela).
 * A casca (novo/novo.js, a GUI em /; a GUI antiga saiu na F6 passo 2) declara o objeto global ``S`` e define nele:
 *   dados    S.board        resposta de /api/board (rows, cols, hr, board_ppc, versao, rotacao_gemea_deg, legend);
 *                           lido por drawRaster e pelas classes da legenda (cls).
 *   estado 1 S.showGrid     bool: a camada #lyr-grelha aparece (com zoom suficiente).
 *   estado 2 S.showGhost    bool: a camada #lyr-fantasma aparece (com zoom suficiente).
 *   estado 3 S.pose         null, ou um objeto enquanto um editor de pose está aberto: o toque não abre células e
 *                           Alt+roda vai para S.onPoseWheel em vez de fazer zoom.
 *   função   S.onPoseWheel(ev)       Alt+roda com S.pose ativo (novo/posicao.js). Opcional.
 *   gancho   S.onBoardTap(l, c, ev)  toque/clique sem arrastar numa célula (novo.js: painel do lugar). Opcional.
 *   opção    S.toqueDuplo    bool (F2e, só a GUI nova): com ponteiro touch, o toque simples espera 250 ms por um segundo
 *                           toque e o toque duplo aproxima 2x no ponto tocado (limite: célula = 1/3 do ecrã). Rato: igual.
 *   gancho   S.onDragClaim({x, y}, ev)  (2026-12-01, só a GUI nova: arrastar o grupo escolhido) perguntado UMA vez por
 *                           gesto, quando o ponteiro único passa o limiar de movimento (6 px) desde ``{x, y}`` (onde pousou,
 *                           px de ecrã); true = o gesto é da casca: sem pan nem toque até ao fim dele. Um 2.º dedo faz a
 *                           pinça como sempre (a casca larga o seu arrasto). Depois de uma pinça não se pergunta. Opcional.
 *   opção    S.contorno      false = imagens do tabuleiro sem o contorno escuro (2026-12-10; ``&contorno=0``). Opcional.
 * Campos de S que este ficheiro escreve e lê (a casca só lhes dá o valor inicial, se quiser): rows, cols, hr, ppc,
 * ver, rotGemea (drawRaster), vb (setView; {x, y, w, h} antes do primeiro fitBoard), detailKey, gesto (true entre o
 * 1.º pointerdown e o último pointerup/pointercancel no tabuleiro: arrastar ou pinça) e saltoPendente (um salto pedido
 * por zoomCells durante um gesto fica aqui e faz-se no fim do gesto; 2026-11-15, P0 da fase de desempenho) e dv (a
 * versão do desenho de /api/board, ``.desenho_v``, que entra no ``v=`` das imagens; 2026-12-10) e rasterQuer (o endereço
 * da última imagem do tabuleiro pedida: uma mais antiga que chegue depois não entra; 2026-12-15).
 * Precisa de core.js ($, s) e destes elementos: svg#board com #board-bg, #raster, #detail, #lyr-grelha e
 * #lyr-fantasma; botões #z-in, #z-out, #z-fit. Escreve body.dataset.raster / .detail (os testes esperam por eles).
 * Nada fora disto: nenhuma função ou variável global da casca.
 */
"use strict";

const legendRow = (id) => (S.board ? S.board.legend : []).find((r) => r.id === id) || {};
const cls = (id) => legendRow(id).classe;

// ------------------------------------------------------------ board geometry
const cellRect = (l, c, inset = 0) => ({ x: c - 1 + inset, y: (l - 1) * S.hr + inset * S.hr, w: 1 - 2 * inset,
  h: S.hr * (1 - 2 * inset) });
function rectEl(l, c, klass, inset = 0.04, extra = {}) {
  const r = cellRect(l, c, inset);
  return s("rect", { x: r.x.toFixed(4), y: r.y.toFixed(4), width: r.w.toFixed(4), height: r.h.toFixed(4), class: klass, ...extra });
}
function ghostPath(path, cx, cy) {
  if (!path || !path.length) return "";
  return "M" + path.map(([x, y]) => `${(cx + x).toFixed(3)} ${(cy + y * S.hr).toFixed(3)}`).join("L") + "Z";
}
const boardW = () => S.cols;
const boardH = () => S.rows * S.hr;

// ------------------------------------------------------------ view (zoom / pan)
const svg = () => $("#board");
function svgRect() { return svg().getBoundingClientRect(); }
function pxPerCell() { const r = svgRect(); return r.width / S.vb.w; }

/** ``now``: a jump (zoomCells: lupa, «localizar», «Ver no tabuleiro») asks for the detail at once; dragging, the
 * wheel, the pinch and the zoom buttons keep the 280 ms debounce (many views per second, only the last one matters). */
function setView(vb, now = false) {
  const r = svgRect();
  const asp = r.height / Math.max(1, r.width);
  let { x, y, w } = vb;
  w = Math.min(Math.max(w, 1.2), boardW() * 3);
  const hh = w * asp;
  // keep some of the board on screen
  x = Math.min(Math.max(x, -w * 0.8), boardW() - w * 0.2);
  y = Math.min(Math.max(y, -hh * 0.8), boardH() - hh * 0.2);
  S.vb = { x, y, w, h: hh };
  svg().setAttribute("viewBox", `${x} ${y} ${w} ${hh}`);
  const ppc = pxPerCell();
  $("#lyr-grelha").classList.toggle("off", !(S.showGrid && ppc >= 22));
  $("#lyr-fantasma").classList.toggle("off", !(S.showGhost && ppc >= 7));
  if (now) { clearTimeout(detailTimer); loadDetail(); } else scheduleDetail();
}
function fitRect(x0, y0, x1, y1, pad = 0.04, now = false) {
  const r = svgRect();
  const asp = r.height / Math.max(1, r.width);
  const bw = x1 - x0, bh = y1 - y0;
  let w = Math.max(bw, bh / asp) * (1 + 2 * pad);
  const hh = w * asp;
  // keep the view inside the board when the board is larger than the view (no empty band)
  const clamp = (v, size, total) => (size >= total ? (total - size) / 2 : Math.min(Math.max(v, 0), total - size));
  setView({ x: clamp(x0 + bw / 2 - w / 2, w, boardW()), y: clamp(y0 + bh / 2 - hh / 2, hh, boardH()), w }, now);
}
function fitBoard() { fitRect(0, 0, boardW(), boardH(), 0.015); }
/** A jump (lupa, «localizar», «Ver no tabuleiro», o cartão seguinte). Never under the finger: during a gesture
 * (``S.gesto``: dragging or pinching) the jump waits in ``S.saltoPendente`` until the last pointer goes up. */
function zoomCells(l0, c0, l1, c1, pad = 0.08) {
  if (S.gesto) { S.saltoPendente = [l0, c0, l1, c1, pad]; return; }
  fitRect(c0 - 1, (l0 - 1) * S.hr, c1, l1 * S.hr, pad, true);
}
function zoomAt(factor, cx, cy) {
  const r = svgRect();
  const px = cx === undefined ? 0.5 : (cx - r.left) / r.width;
  const py = cy === undefined ? 0.5 : (cy - r.top) / r.height;
  const mx = S.vb.x + px * S.vb.w, my = S.vb.y + py * S.vb.h;
  const w = S.vb.w / factor;
  const asp = r.height / Math.max(1, r.width);
  setView({ x: mx - px * w, y: my - py * w * asp, w });
}
function clientToBoard(cx, cy) {
  const r = svgRect();
  return { x: S.vb.x + (cx - r.left) / r.width * S.vb.w, y: S.vb.y + (cy - r.top) / r.height * S.vb.h };
}

// detail raster: the visible cells composed at a higher ppc when zoomed in.
// One request in flight, the last one wins (2026-11-14, docs/diagnostico/gui/DETALHE.md): a new view aborts the
// previous fetch (no stale request holds one of the browser's 6 connections), the server drops a superseded one
// before composing (X-Detail-Client / X-Detail-Seq, Gui._region_jpg), and the JPEG is decoded off the paint path
// (img.decode) before the <image> gets its object URL; the previous object URL is revoked.
let detailTimer = null;
let detailCtl = null, detailObj = null, detailSeq = 0;
const detailClient = Math.random().toString(36).slice(2, 12);
function scheduleDetail() {
  clearTimeout(detailTimer);
  detailTimer = setTimeout(loadDetail, 280);
}
/** The detail of the current view at once (no 280 ms wait): a new board version (DETALHE.md §13). */
function detailNow() { clearTimeout(detailTimer); loadDetail(); }
function abortDetail() { if (detailCtl) { detailCtl.abort(); detailCtl = null; } }
function loadDetail() {
  const det = $("#detail");
  const need = pxPerCell() * (window.devicePixelRatio || 1);
  if (!S.board || need <= S.ppc * 1.1) { abortDetail(); det.setAttribute("visibility", "hidden"); S.detailKey = null; return; }
  const c0 = Math.max(1, Math.floor(S.vb.x) + 1 - 1), c1 = Math.min(S.cols, Math.ceil(S.vb.x + S.vb.w) + 1);
  const l0 = Math.max(1, Math.floor(S.vb.y / S.hr) + 1 - 1), l1 = Math.min(S.rows, Math.ceil((S.vb.y + S.vb.h) / S.hr) + 1);
  if (c1 < c0 || l1 < l0) return;
  const n = (c1 - c0 + 1) * (l1 - l0 + 1);
  let ppc = Math.min(240, Math.ceil(need / 20) * 20);
  ppc = Math.min(ppc, Math.floor(Math.sqrt(11e6 / n)));
  if (ppc <= S.ppc * 1.1) { abortDetail(); det.setAttribute("visibility", "hidden"); S.detailKey = null; return; }
  const key = `${l0},${c0},${l1},${c1}@${ppc}#${S.ver}${S.dv || ""}${semContorno()}`;
  if (key === S.detailKey) return;
  S.detailKey = key;
  abortDetail();
  const ctl = new AbortController();
  detailCtl = ctl;
  const url = `/api/board.jpg?ppc=${ppc}&region=${l0},${c0},${l1},${c1}&v=${S.ver}${S.dv || ""}${semContorno()}`;
  const headers = { "X-Detail-Client": detailClient, "X-Detail-Seq": String(++detailSeq) };
  fetch(url, { signal: ctl.signal, headers })
    .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.blob(); })
    .then(async (blob) => {
      const obj = URL.createObjectURL(blob);
      const img = new Image();
      img.src = obj;
      try { await img.decode(); } catch (e) { /* decoded by the <image> instead */ }
      if (ctl.signal.aborted || S.detailKey !== key) { URL.revokeObjectURL(obj); return; }
      det.setAttribute("href", obj);
      det.setAttribute("x", c0 - 1); det.setAttribute("y", (l0 - 1) * S.hr);
      det.setAttribute("width", c1 - c0 + 1); det.setAttribute("height", (l1 - l0 + 1) * S.hr);
      det.setAttribute("visibility", "visible");
      if (detailObj) URL.revokeObjectURL(detailObj);
      detailObj = obj;
      document.body.dataset.detail = key;
    })
    .catch(() => { if (!ctl.signal.aborted && S.detailKey === key) S.detailKey = null; })   // failed: the next view retries
    .finally(() => { if (detailCtl === ctl) detailCtl = null; });
}

/** F2e: toque duplo (só ``pointerType`` touch, só com ``S.toqueDuplo``). O toque simples espera ``DOUBLE_TAP_MS`` por um
 * segundo toque a menos de ``DOUBLE_TAP_PX``; o duplo aproxima 2x no ponto tocado, no máximo até uma célula ocupar 1/3 da
 * menor dimensão do ecrã (já no limite: não faz nada). Usa ``zoomAt``, a mesma função do zoom da roda. */
const DOUBLE_TAP_MS = 250, DOUBLE_TAP_PX = 30;
function doubleTapZoom(cx, cy) {
  const cap = Math.min(window.innerWidth, window.innerHeight) / 3;
  const ppc = pxPerCell();
  if (ppc >= cap - 0.5) return;
  zoomAt(Math.min(2, cap / ppc), cx, cy);
}
function initPointer() {
  const el = svg();
  const ptrs = new Map();
  let start = null, pinch = null, moved = false, lastType = "mouse", tapPend = null;
  const fireTap = (e) => {
    const p = clientToBoard(e.clientX, e.clientY);
    const c = Math.floor(p.x) + 1, l = Math.floor(p.y / S.hr) + 1;
    if (typeof S.onBoardTap === "function") S.onBoardTap(l, c, e);   // the shell decides
  };
  const touchTap = (e) => {
    if (tapPend && Math.hypot(e.clientX - tapPend.x, e.clientY - tapPend.y) <= DOUBLE_TAP_PX) {
      clearTimeout(tapPend.timer); tapPend = null;
      doubleTapZoom(e.clientX, e.clientY);
      return;
    }
    if (tapPend) { clearTimeout(tapPend.timer); const p = tapPend; tapPend = null; fireTap(p.ev); }   // another place: the first was a single tap
    const pend = { x: e.clientX, y: e.clientY, ev: e };
    pend.timer = setTimeout(() => { if (tapPend === pend) { tapPend = null; fireTap(e); } }, DOUBLE_TAP_MS);
    tapPend = pend;
  };
  el.addEventListener("wheel", (e) => {
    if (e.ctrlKey || e.metaKey) return;   // Ctrl+wheel / trackpad pinch = browser page zoom
    if (S.pose && e.altKey) { e.preventDefault(); if (typeof S.onPoseWheel === "function") S.onPoseWheel(e); return; }   // Alt+wheel = rotate the piece (posicao.js)
    e.preventDefault();
    const f = Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0018));
    zoomAt(f, e.clientX, e.clientY);
  }, { passive: false });
  el.addEventListener("pointerdown", (e) => {
    lastType = e.pointerType;
    // Um toque primário é o 1.º dedo no ecrã: o que ainda estiver no mapa ficou pousado sem pointerup/pointercancel
    // (iOS) e deixaria um arrasto de um dedo a fazer pinça e os toques sem efeito. 2026-11-18.
    if (e.pointerType === "touch" && e.isPrimary && ptrs.size) { ptrs.clear(); pinch = null; start = null; }
    try { el.setPointerCapture(e.pointerId); } catch (err) { /* o ponteiro já acabou: segue sem captura */ }
    ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
    S.gesto = true;
    if (ptrs.size >= 2 && tapPend) { clearTimeout(tapPend.timer); tapPend = null; }   // um 2.º dedo cancela o toque pendente (nem simples nem duplo)
    if (ptrs.size === 1) { start = { x: e.clientX, y: e.clientY, vb: { ...S.vb } }; moved = false; }
    if (ptrs.size === 2) {
      const [a, b] = [...ptrs.values()];
      pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), vb: { ...S.vb }, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
      moved = true;
    }
  });
  el.addEventListener("pointermove", (e) => {
    if (!ptrs.has(e.pointerId)) return;
    ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const r = svgRect();
    if (ptrs.size >= 2 && pinch) {
      const [a, b] = [...ptrs.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      const f = d / Math.max(1, pinch.d);
      const px = (pinch.mx - r.left) / r.width, py = (pinch.my - r.top) / r.height;
      const mx = pinch.vb.x + px * pinch.vb.w, my = pinch.vb.y + py * pinch.vb.h;
      const w = pinch.vb.w / f, asp = r.height / r.width;
      const nmx = (a.x + b.x) / 2, nmy = (a.y + b.y) / 2;
      const qx = (nmx - r.left) / r.width, qy = (nmy - r.top) / r.height;
      setView({ x: mx - qx * w, y: my - qy * w * asp, w });
      return;
    }
    if (start && ptrs.size === 1) {
      if (start.reclamado) return;                                     // o gesto é da casca (S.onDragClaim): sem pan
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (Math.hypot(dx, dy) > 6) moved = true;
      if (moved && !start.perguntado) {
        start.perguntado = true;
        if (typeof S.onDragClaim === "function" && S.onDragClaim({ x: start.x, y: start.y }, e)) { start.reclamado = true; return; }
      }
      if (moved) {
        el.classList.add("dragging");
        setView({ x: start.vb.x - dx / r.width * start.vb.w, y: start.vb.y - dy / r.height * start.vb.h, w: start.vb.w });
      }
    }
  });
  /** Tira um dedo (``pointerup``/``pointercancel`` no tabuleiro ou fora dele, ``lostpointercapture``). Só um ``pointerup``
   * sobre o tabuleiro com o último dedo, sem movimento nem pinça, é um toque. */
  const up = (e) => {
    if (!ptrs.has(e.pointerId)) return;
    ptrs.delete(e.pointerId);
    el.classList.remove("dragging");
    if (ptrs.size < 2) pinch = null;
    if (ptrs.size === 0) {
      if (!moved && start && e.type === "pointerup" && !S.pose && (e.target === el || el.contains(e.target))) {
        if (S.toqueDuplo && e.pointerType === "touch") touchTap(e); else fireTap(e);
      }
      start = null; pinch = null; moved = false;
      S.gesto = false;
      const jp = S.saltoPendente;
      S.saltoPendente = null;
      if (jp) zoomCells(...jp);
    } else if (ptrs.size === 1) {
      const [a] = [...ptrs.values()];
      start = { x: a.x, y: a.y, vb: { ...S.vb }, perguntado: true };   // o que fica arrasta a partir de onde está, sem salto (moved continua true); depois de uma pinça é sempre pan
    }
  };
  el.addEventListener("pointerup", up);
  el.addEventListener("pointercancel", up);
  el.addEventListener("lostpointercapture", up);
  window.addEventListener("pointerup", up);
  window.addEventListener("pointercancel", up);
  el.addEventListener("dblclick", (e) => { if (S.toqueDuplo && lastType === "touch") return; zoomAt(2, e.clientX, e.clientY); });
  $("#z-in").onclick = () => zoomAt(1.6);
  $("#z-out").onclick = () => zoomAt(1 / 1.6);
  $("#z-fit").onclick = fitBoard;
  // 2026-12-01: the view follows the board's own size, not only the window's. On the phone the layout settles after the
  // first view (the card band, the menu row), so a view computed then kept the old aspect and the SVG letterboxed it
  // (an empty band above the board). Same centre and width; the height follows the new aspect.
  // Only after the first real view (the viewBox exists): before it, S.vb is a placeholder and a setView here would make
  // the app skip its first view (novo.js: «first = !viewBox»).
  const refit = () => {
    const r = svgRect();
    if (!S.vb || !r.width || !r.height || !svg().getAttribute("viewBox")) return;
    const hh = S.vb.w * r.height / r.width, y = S.vb.y + ((S.vb.h || hh) - hh) / 2;
    if (S.vb.h && Math.abs(hh / S.vb.h - 1) < 0.005) return;      // same aspect: nothing to redo (no extra detail request)
    // like fitRect: while the board is taller than the view, the view stays inside it (no empty band at an edge)
    setView({ x: S.vb.x, y: hh >= boardH() ? (boardH() - hh) / 2 : Math.min(Math.max(y, 0), boardH() - hh), w: S.vb.w });
  };
  if (typeof ResizeObserver === "function") new ResizeObserver(refit).observe(el);
  window.addEventListener("resize", refit);
}

/** O contorno escuro das peças (2026-12-10): ``S.contorno === false`` pede o tabuleiro sem ele (interruptor do menu). */
function semContorno() { return S.contorno === false ? "&contorno=0" : ""; }

/** Board geometry from ``S.board`` (/api/board) + the cached full-board raster (#board-bg, #raster). */
function drawRaster() {
  const b = S.board;
  const verChanged = S.ver !== b.versao;
  S.rows = b.rows; S.cols = b.cols; S.hr = b.hr; S.rotGemea = b.rotacao_gemea_deg; S.ppc = b.board_ppc; S.ver = b.versao;
  S.dv = b.desenho_v ? `.${b.desenho_v}` : "";   // arranque do servidor + regra do desenho: entra no v= das imagens
  $("#board-bg").setAttribute("width", boardW()); $("#board-bg").setAttribute("height", boardH());
  const r = $("#raster");
  r.setAttribute("width", boardW()); r.setAttribute("height", boardH());
  const url = `/api/board.jpg?ppc=${S.ppc}&v=${S.ver}${S.dv || ""}${semContorno()}`;
  // 2026-12-15 (auditoria): duas imagens a carregar ao mesmo tempo podem acabar fora de ordem; só a última pedida
  // entra (antes a mais antiga podia ficar por cima da nova até à recarga seguinte)
  if (r.getAttribute("href") !== url && S.rasterQuer !== url) {
    S.rasterQuer = url;
    const ver = S.ver;
    const img = new Image();
    img.onload = () => {
      if (S.rasterQuer !== url) return;
      r.setAttribute("href", url); document.body.dataset.raster = String(ver);
    };
    img.onerror = () => { if (S.rasterQuer === url) S.rasterQuer = null; };
    img.src = url;
  }
  // a new version: the detail of the old one is stale. The same version (a reload after the GUI already moved to it,
  // boardChanged): the detail asked for it stays (no second request of the same region)
  if (verChanged) S.detailKey = null;
  return verChanged;
}
/** Cell grid (#lyr-grelha; shown by setView only when zoomed in enough). */
function drawGrid() {
  let d = "";
  for (let c = 0; c <= S.cols; c++) d += `M${c} 0V${boardH().toFixed(4)}`;
  for (let l = 0; l <= S.rows; l++) d += `M0 ${(l * S.hr).toFixed(4)}H${S.cols}`;
  $("#lyr-grelha").replaceChildren(s("path", { d, class: cls("grelha") }));
}
