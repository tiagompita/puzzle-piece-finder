"""O cartão seguinte calculado antes do clique (ronda 2026-12-01, ponto A), no browser: com um cartão de buraco aberto a
página pede ``POST /api/especular`` (só o «Encaixa» desde 2026-12-22, 3 s depois de o cartão aparecer); no clique «Encaixa», com a mesma versão do registo, o
cartão seguinte aparece antes de a gravação acabar (a gravação fica presa no teste pelo bloqueio das escritas), e a
fila que a recarga traz depois é a mesma."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.interface import server as S  # noqa: E402
from test_gui_novo import _open, _serve, browser  # noqa: E402,F401
from test_server_alta import _alta_project  # noqa: E402

pytestmark = pytest.mark.slow


@pytest.fixture
def alta(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	gui.holes_json(wait=True)
	url, server, th = _serve(gui)
	yield url, gui, ids
	server.should_exit = True
	th.join(10)


def test_cartao_seguinte_antes_da_gravacao(alta, browser):
	url, gui, ids = alta
	pg, errs = _open(browser, url)
	try:
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == ids["A"]
		# a especulação do cartão («Encaixa») chega à página
		pg.wait_for_function("() => Object.values(S.espec).filter((e) => e.montar).length === 1", timeout=60_000)
		gui.wlock.acquire()                     # a gravação fica à espera: só a especulação pode mudar o cartão
		try:
			pg.click("#b-encaixa")
			# frente B (2026-12-02): o clique entra na fila (S.fila) e o cartão especulativo aparece já, sem esperar pela gravação
			pg.wait_for_function(f"() => S.fila.length === 1 && !document.querySelector('#tab-montar .card[data-piece=\"{ids['A']}\"]')",
								 timeout=10_000)
			assert pg.evaluate("() => S.montar.versao") < 0           # a fila especulativa
		finally:
			gui.wlock.release()
		pg.wait_for_function("() => !S.fila.length && !S.busy && S.montar.versao >= 0 && !(S.montar.a_preparar && S.montar.a_preparar.buracos)",
							 timeout=60_000)
		assert gui.spec_stats["usadas"] == 1
		assert not pg.locator(f"#tab-montar .card[data-piece='{ids['A']}']").count()
		assert gui.pr.board[(2, 3)]["peca_id"] == ids["A"]
		assert not errs, errs
	finally:
		pg.close()
