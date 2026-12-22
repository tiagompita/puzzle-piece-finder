"""2026-12-15 (auditoria): duas imagens do tabuleiro a carregar ao mesmo tempo podem acabar fora de ordem; a mais
antiga não pode ficar por cima da mais recente (``drawRaster`` em ``src/interface/web/board.js``)."""
import pytest

sync_api = pytest.importorskip("playwright.sync_api")
from test_gui_novo import _open, base, browser  # noqa: E402,F401


def test_imagem_antiga_que_chega_depois_nao_substitui_a_nova(base, browser):  # noqa: F811
	url, gui, tw = base
	pg, errs = _open(browser, url)
	try:
		presas = []
		pg.route("**/api/board.jpg?*v=9001*", lambda route: presas.append(route))   # a 9001 fica presa
		pg.evaluate("""() => {
			S.board = Object.assign({}, S.board, {versao: 9001}); drawRaster();
			S.board = Object.assign({}, S.board, {versao: 9002}); drawRaster();
		}""")
		pg.wait_for_function("document.body.dataset.raster === '9002'", timeout=10_000)
		pg.wait_for_function("true")                   # deixa o handler da rota correr
		assert presas
		with pg.expect_request_finished(lambda r: "v=9001" in r.url, timeout=10_000):
			presas[0].continue_()                       # e só agora chega, depois da 9002
		pg.evaluate("() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")  # o onload já correu
		href = pg.evaluate("document.querySelector('#raster').getAttribute('href')")
		assert "v=9002" in href, href
		assert pg.evaluate("document.body.dataset.raster") == "9002"
		assert not errs
	finally:
		pg.close()
