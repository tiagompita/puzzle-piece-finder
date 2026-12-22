"""GUI nova, F6 passo 1 (2026-11-30): o que passou da antiga para a nova, a 1366 e a 390 px (slow, Chromium).

Projeto sintético de ``test_query._project`` com as formas da segmentação (como ``test_gui_novo_f5._proj``, mas com as
duas peças soltas): P0001 em (2, 3), P0002 e P0003 soltas (o par T P0002/P0003 registado e rejeitado); os buracos à
volta de (2, 3) têm as duas soltas como candidatas.

* «Ver encaixe» no painel do lugar vazio: a candidata desenhada no tabuleiro (camada #lyr-encaixe), a faixa com
  «Voltar»; «Voltar» e Esc repõem a vista e o painel;
* «Ver encaixe» em Diagnóstico › Buracos: vai ao tabuleiro e «Voltar» regressa à mesma secção;
* Diagnóstico › Rejeições: os pares de peças soltas rejeitados, «Anular» e «Desfazer» (replay igual);
* botão direito numa miniatura de peça → «Copiar imagem» / «Guardar imagem»; «Mais opções» do painel da peça (no lugar
  e solta) com os dois botões; sem Clipboard (fora de localhost/https) só «Guardar imagem»;
* sem scroll horizontal; nenhum P#### fora do Diagnóstico.
"""

import os

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.interface import server as SV  # noqa: E402
from src.projeto.state import Project, replay  # noqa: E402
from test_gui_novo import _serve, browser  # noqa: E402,F401
from test_gui_novo_f5b import _diag, _sem_proibido, _sem_scroll, _separador, _texto_fora_do_diagnostico, _toca  # noqa: E402
from test_query import _project  # noqa: E402

VPS = [(1366, 768), (390, 844)]


def _proj(tmp_path):
	os.makedirs(tmp_path, exist_ok=True)
	from src.desenho import render
	from src.encaixe.query import run_query
	pr, placed, a, b = _project(tmp_path)
	sid = pr.piece(placed).scan_id
	r = render.rebuild_assets(pr, progress=None, scans=[sid], force_scans=[sid], motivo="teste", clean=False, register=False)
	assert not r["errors"], r["errors"]
	tid = pr.register_pair(a, b)
	pr.reject_pair(tid)
	pr.save()
	run_query(pr, use_image=False)
	return pr, placed, a, b, tid


@pytest.fixture
def f6(tmp_path):
	pr, placed, a, b, tid = _proj(tmp_path / "p")
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	url, server, th = _serve(gui)
	yield url, gui, (placed, a, b, tid)
	server.should_exit = True
	th.join(10)
	gui.stop()


def _abrir(browser, url, vp=(1366, 768), init=None, **ctx):
	phone = vp[0] <= 430
	cx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, has_touch=phone, is_mobile=phone, **ctx)
	pg = cx.new_page()
	if init:
		pg.add_init_script(init)
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	return pg, errs, phone


# ---------------------------------------------------------------- «Ver encaixe»
@pytest.mark.parametrize("vp", VPS)
def test_ver_encaixe_no_painel_voltar_e_esc(f6, browser, vp):
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		pg.evaluate("openPainel(3, 3)")
		btn = "#p-encaixe .encaixe-cand [data-ver-encaixe]"
		pg.wait_for_selector(btn, timeout=90_000)
		assert pg.locator("#painel").get_attribute("data-kind") == "vazio"
		_sem_proibido(_texto_fora_do_diagnostico(pg))
		_sem_scroll(pg)
		for fecho in ("voltar", "esc"):
			vb0 = pg.evaluate("JSON.stringify(S.vb)")
			_toca(pg, btn, phone)
			pg.wait_for_selector("#encaixe-bar", timeout=20_000)
			assert pg.locator("#lyr-encaixe #hole-piece image").count() == 1
			assert pg.locator("#lyr-encaixe .hole-neigh").count() >= 1
			assert pg.evaluate("JSON.stringify(S.vb)") != vb0                 # a vista foi ao buraco
			assert "Ver encaixe" in pg.inner_text("#encaixe-bar") and "linha 3" in pg.inner_text("#encaixe-bar")
			_sem_proibido(_texto_fora_do_diagnostico(pg))
			_sem_scroll(pg)
			if fecho == "voltar":
				_toca(pg, "#encaixe-voltar", phone)
			else:
				pg.keyboard.press("Escape")
			pg.wait_for_selector("#encaixe-bar", state="detached", timeout=10_000)
			assert pg.locator("#lyr-encaixe > *").count() == 0
			assert pg.evaluate("JSON.stringify(S.vb)") == vb0                 # a vista de antes
			assert pg.locator("#painel").get_attribute("data-kind") == "vazio"   # o painel do lugar continua aberto
		assert not errs, errs
	finally:
		pg.context.close()


@pytest.mark.parametrize("vp", VPS)
def test_ver_encaixe_no_diagnostico_e_voltar(f6, browser, vp):
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		_diag(pg, phone, "buracos")
		row = "#dg-buracos .dg-buraco[data-cell='3,3']"
		pg.wait_for_selector(row, state="attached", timeout=90_000)
		pg.evaluate("(s) => { document.querySelector(s).closest('details.dg-grupo').open = true; }", row)   # 2026-12-08: só o 1.º grupo vem aberto
		_toca(pg, f"{row} > summary", phone)
		btn = f"{row} .dg-cand [data-ver-encaixe]"
		pg.wait_for_selector(btn, timeout=30_000)
		_toca(pg, btn, phone)
		pg.wait_for_selector("#encaixe-bar", timeout=20_000)
		assert pg.evaluate("S.tab") == "montar" and pg.locator("#lyr-encaixe #hole-piece").count() == 1
		assert not pg.evaluate("document.querySelector('#app').classList.contains('largo')")   # o tabuleiro à vista
		_sem_scroll(pg)
		_toca(pg, "#encaixe-voltar", phone)
		pg.wait_for_selector("#tab-diagnostico.on #dg-main[data-sec='buracos']", timeout=20_000)
		pg.wait_for_selector(f"{row}[open]", timeout=30_000)                 # a mesma linha aberta
		assert pg.locator("#encaixe-bar").count() == 0
		assert not errs, errs
	finally:
		pg.context.close()


# ---------------------------------------------------------------- pares rejeitados
@pytest.mark.parametrize("vp", VPS)
def test_pares_rejeitados_anular_e_desfazer(f6, browser, vp):
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		_diag(pg, phone, "rejeicoes")
		par = f"#dg-pares .dg-par[data-pair='{tid}']"
		pg.wait_for_selector(par, timeout=30_000)
		assert a in pg.text_content(par) and b in pg.text_content(par)       # 2026-12-06: P#### em «Detalhes técnicos»
		assert " + " in pg.inner_text(par)
		_sem_scroll(pg)
		_toca(pg, f"{par} [data-acao=anular]", phone)
		pg.wait_for_selector("#dg-ultimo[data-tipo='anular_par']", timeout=30_000)
		pg.wait_for_selector(par, state="detached", timeout=30_000)       # 2026-12-08: sem pares, a secção sai
		assert Project.open(gui.pr.path).pairs[tid].estado == "proposto"
		_toca(pg, "#dg-desfazer", phone)
		pg.wait_for_selector(par, timeout=30_000)
		pr = Project.open(gui.pr.path)
		assert pr.pairs[tid].estado == "rejeitado"
		rb, rp = replay(pr.log_path, pr.profile)
		assert rb == pr.board and rp == pr.model.pieces_state()
		assert pr.check_invariants(disk=True) == []
		assert not errs, errs
	finally:
		pg.context.close()


# ---------------------------------------------------------------- copiar / guardar a imagem
def _direito(pg, sel):
	"""Botão direito no centro do elemento, sem o «scroll» automático do ``pg.click`` (2026-12-15: com a folha a ocupar
	o seu espaço o painel passa a rolar, e o «scroll» que o Playwright provoca fecha o menu, como deve)."""
	b = pg.locator(sel).bounding_box()
	pg.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, button="right")


def test_botao_direito_numa_miniatura_copiar_e_guardar(f6, browser):
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, accept_downloads=True)
	try:
		# 2026-12-01 tarde: esperar que o ranking dos buracos e o painel assentem; com o painel mais alto (botão «Está no lugar
		# certo, mas rodada») um redesenho a meio fechava o menu antes do clique (Playwright: «element was detached», 2 em 4
		# corridas depois de test_gui_novo_f4; 0 em 4 antes da ronda; com a espera 6 em 6)
		pg.wait_for_function("() => S.montar && !(S.montar.a_preparar && S.montar.a_preparar.buracos)", timeout=60_000)
		pg.evaluate("openPainel(2, 3)")
		pg.wait_for_selector("#p-peca img", timeout=30_000)
		pg.wait_for_function("() => S.painel && S.painel.d && !S.busy && !S.pendente", timeout=30_000)
		_direito(pg, "#p-peca img")
		pg.wait_for_selector("#ctx-menu", state="visible")
		assert pg.inner_text("#ctx-menu").splitlines() == ["Copiar imagem", "Guardar imagem"]
		assert pg.get_attribute("#ctx-menu [data-act=copiar]", "aria-disabled") is None     # localhost: com Clipboard
		with pg.expect_download() as dl:
			pg.click("#ctx-menu [data-act=guardar]")
		assert dl.value.suggested_filename == f"{placed}_board.png"
		assert pg.locator("#ctx-menu").count() == 0
		_direito(pg, "#p-peca img")
		pg.wait_for_selector("#ctx-menu", state="visible")
		pg.keyboard.press("Escape")                                          # Esc fecha só o menu
		assert pg.locator("#ctx-menu").count() == 0 and pg.locator("#painel").count() == 1
		assert not errs, errs
	finally:
		pg.context.close()


@pytest.mark.parametrize("vp", VPS)
def test_mais_opcoes_copiar_e_guardar(f6, browser, vp):
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, vp, accept_downloads=True)
	try:
		pg.evaluate("openPainel(2, 3)")                                       # peça no lugar
		pg.wait_for_selector("#p-mais", timeout=30_000)
		_toca(pg, "#p-mais > summary", phone)
		assert pg.locator("#p-copiar").is_visible() and pg.locator("#p-guardar").is_visible()
		bb = pg.locator("#p-guardar").bounding_box()
		assert bb["height"] >= 44 - 0.5
		with pg.expect_download() as dl:
			_toca(pg, "#p-guardar", phone)
		assert dl.value.suggested_filename == f"{placed}_board.png"
		_sem_scroll(pg)
		# a peça solta (separador «Peças»): também na pesquisa por toque
		_separador(pg, "pecas", phone)
		pg.wait_for_selector(f"#tab-pecas[data-ready='1'] .pc-tile[data-piece='{a}']", timeout=30_000)
		_toca(pg, f".pc-tile[data-piece='{a}']", phone)
		pg.wait_for_selector("#painel-solta #ps-mais", timeout=20_000)
		_toca(pg, "#ps-mais > summary", phone)
		assert pg.locator("#ps-copiar").is_visible() and pg.locator("#ps-guardar").is_visible()
		with pg.expect_download() as dl:
			_toca(pg, "#ps-guardar", phone)
		assert dl.value.suggested_filename.startswith(f"{a}_")
		_sem_proibido(_texto_fora_do_diagnostico(pg))
		_sem_scroll(pg)
		assert not errs, errs
	finally:
		pg.context.close()


def test_sem_clipboard_so_guardar(f6, browser):
	"""Fora de localhost/https não há Clipboard: o menu e «Mais opções» só têm «Guardar imagem»."""
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, init="Object.defineProperty(window, 'isSecureContext', { value: false });")
	try:
		assert pg.evaluate("canCopyPng()") is False
		pg.evaluate("openPainel(2, 3)")
		pg.wait_for_selector("#p-mais", timeout=30_000)
		pg.click("#p-mais > summary")
		assert pg.locator("#p-copiar").count() == 0 and pg.locator("#p-guardar").is_visible()
		_direito(pg, "#p-peca img")
		pg.wait_for_selector("#ctx-menu", state="visible")
		assert pg.inner_text("#ctx-menu").splitlines() == ["Guardar imagem"]
		assert not errs, errs
	finally:
		pg.context.close()


# ---------------------------------------------------------------- 2026-12-09: «Ver encaixe» com controlos e resposta
@pytest.mark.parametrize("vp", VPS)
def test_ver_encaixe_mostrar_rodar_arrastar_e_encaixa(f6, browser, vp):
	"""Na faixa do «Ver encaixe»: «Peça» esconde/mostra, «Rodar» roda 90°, arrastar a peça mexe só a peça (a vista fica),
	«Encaixa» grava a peça no lugar com a rotação dada e volta ao painel; «Desfazer» tira-a."""
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		pg.evaluate("openPainel(3, 3)")
		btn = "#p-encaixe .encaixe-cand [data-ver-encaixe]"
		pg.wait_for_selector(btn, timeout=90_000)
		pid = pg.get_attribute(btn, "data-ver-encaixe")
		_toca(pg, btn, phone)
		pg.wait_for_selector("#encaixe-bar #encaixe-sim", timeout=20_000)
		_sem_scroll(pg)
		_toca(pg, "#encaixe-mostrar", phone)
		assert pg.evaluate("getComputedStyle(document.querySelector('#hole-piece')).display") == "none"
		_toca(pg, "#encaixe-mostrar", phone)
		assert pg.evaluate("getComputedStyle(document.querySelector('#hole-piece')).display") != "none"
		_toca(pg, "#encaixe-rodar", phone)
		assert pg.evaluate("S.encaixe.rot") == 90
		# arrastar a peça: só ela se mexe
		vb = pg.evaluate("JSON.stringify(S.vb)")
		box = pg.locator("#hole-hit").bounding_box()
		x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
		if not phone:
			pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x + 30, y + 10, steps=5); pg.mouse.up()
			assert pg.evaluate("S.encaixe.dx") > 0 and pg.evaluate("JSON.stringify(S.vb)") == vb
		_toca(pg, "#encaixe-sim", phone)
		pg.wait_for_selector("#encaixe-bar", state="detached", timeout=30_000)
		pr = Project.open(gui.pr.path)
		assert pr.piece(pid).estado == "colocada" and tuple(pr.piece(pid).celula) == (3, 3)
		evs = [e for e in pr.events() if e.get("action") == "piece_rotated"]
		assert len(evs) == 1 and evs[0]["piece"] == pid and evs[0]["graus"] == 90
		pg.wait_for_function("S.undo && S.undo.tipo === 'encaixa'", timeout=10_000)
		pg.evaluate("doUndo()")
		pg.wait_for_function("!S.busy && (!S.undo || S.undo.tipo !== 'encaixa')", timeout=30_000)
		assert Project.open(gui.pr.path).piece(pid).estado == "solta"
		assert not errs, errs
	finally:
		pg.context.close()


def test_ver_encaixe_nao_encaixa(f6, browser):
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url)
	try:
		pg.evaluate("openPainel(3, 3)")
		btn = "#p-encaixe .encaixe-cand [data-ver-encaixe]"
		pg.wait_for_selector(btn, timeout=90_000)
		pid = pg.get_attribute(btn, "data-ver-encaixe")
		pg.click(btn)
		pg.wait_for_selector("#encaixe-nao", timeout=20_000)
		pg.click("#encaixe-nao")
		pg.wait_for_selector("#encaixe-bar", state="detached", timeout=30_000)
		assert (pid, (3, 3), "buraco") in Project.open(gui.pr.path).model.rejections
		assert pg.locator("#painel").count() == 1                          # de volta ao painel do lugar
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- 2026-12-09: «Pôr no tabuleiro» a partir de «Peças»
@pytest.mark.parametrize("vp", VPS)
def test_por_no_tabuleiro_a_partir_de_pecas(f6, browser, vp):
	"""Painel da peça solta › «Pôr no tabuleiro» → Montar com «Toca no lugar…»; um lugar ocupado recusa; o lugar vazio
	abre «Pôr uma peça à mão» já no passo 2 com a peça; «Pôr aqui» grava."""
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		_separador(pg, "pecas", phone)
		tile = f".pc-tile[data-piece='{a}']"
		pg.wait_for_selector(tile, timeout=30_000)
		_toca(pg, tile, phone)
		pg.wait_for_selector("#ps-por-tabuleiro", timeout=30_000)
		_toca(pg, "#ps-por-tabuleiro", phone)
		pg.wait_for_selector("#porlugar-bar", timeout=10_000)
		assert pg.evaluate("S.tab") == "montar"
		pl = Project.open(gui.pr.path).piece(placed).celula
		pg.evaluate("(lc) => S.onBoardTap(lc[0], lc[1])", list(pl))            # ocupado: continua à espera
		pg.wait_for_function("document.querySelector('#toast') && document.querySelector('#toast').innerText.includes('já tem peça')", timeout=10_000)
		assert pg.locator("#porlugar-bar").count() == 1
		pg.evaluate("S.onBoardTap(3, 3)")
		pg.wait_for_selector("#pm-por", timeout=30_000)
		assert pg.locator("#porlugar-bar").count() == 0 and pg.evaluate("S.porMao.piece") == a
		_toca(pg, "#pm-por", phone)
		pg.wait_for_function(f"!S.porMao", timeout=30_000)
		p = Project.open(gui.pr.path).piece(a)
		assert tuple(p.celula) == (3, 3) and p.estado in ("colocada", "posicao_conhecida")
		assert not errs, errs
	finally:
		pg.context.close()


def test_por_no_tabuleiro_cancelar_com_esc(f6, browser):
	url, gui, (placed, a, b, tid) = f6
	pg, errs, phone = _abrir(browser, url)
	try:
		_separador(pg, "pecas", phone)
		pg.wait_for_selector(f".pc-tile[data-piece='{a}']", timeout=30_000)
		pg.click(f".pc-tile[data-piece='{a}']")
		pg.click("#ps-por-tabuleiro")
		pg.wait_for_selector("#porlugar-bar", timeout=10_000)
		pg.keyboard.press("Escape")
		pg.wait_for_selector("#porlugar-bar", state="detached", timeout=10_000)
		assert pg.evaluate("S.porLugar") is None
		assert not errs, errs
	finally:
		pg.close()
