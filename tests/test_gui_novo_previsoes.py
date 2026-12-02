"""Registo de previsões (ronda 2026-12-01): o bloco «Previsões guardadas» do Diagnóstico › Números das sugestões
(GET /api/previsoes): o estado do critério por sinal («ainda a juntar dados: N erros de 20»), as tabelas por tipo de
sugestão e por origem, sem scroll horizontal a 390 px. Projeto sintético de ``test_gui_novo_f5b``."""
import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("playwright.sync_api")

from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_f5b import _abrir, _diag, _sem_scroll, _toca, f5b  # noqa: E402,F401


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_previsoes_no_diagnostico(f5b, browser, vp):
	url, gui, _x, _t, _p = f5b
	gui._prev_on = True
	gui._holes = None
	gui.holes_json(wait=True)
	assert gui.prev_wait(60) and gui.prev_stats["gravadas"] == 1
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		_diag(pg, phone, "numeros")
		pg.wait_for_function("document.querySelector('#dg-previsoes summary').textContent.includes('a juntar dados')",
							 timeout=30_000)
		_toca(pg, "#dg-previsoes summary", phone)
		pg.wait_for_selector("#dg-prev-sinais tbody tr", timeout=30_000)
		rows = pg.locator("#dg-prev-sinais tbody tr")
		assert rows.count() == 4
		for i in range(4):
			assert rows.nth(i).get_attribute("data-estado") == "a_juntar"
			assert "erros de 20" in rows.nth(i).inner_text()
		assert "fáceis" in pg.inner_text("#dg-prev-vies")
		assert "1 estados guardados" in pg.inner_text("#dg-prev-ficheiro")
		assert pg.locator("#dg-prev-regra").count() == 1 and pg.locator("#dg-prev-origem").count() == 1
		_sem_scroll(pg)
		assert not errs, errs
	finally:
		pg.close()
