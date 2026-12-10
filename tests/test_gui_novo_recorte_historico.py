"""2026-12-10: no «Corrigir recorte», o histórico do recorte da peça (todas as versões, com «Voltar a esta versão»)
e o interruptor «Mostrar o que pintei» (a tinta dos traços gravados pode esconder-se).

Servidor: ``GET /api/pieces/{id}/contorno/historico`` (+ ``…/{n}.png``). Browser (Playwright, ``slow``): gravar um
recorte, voltar à versão automática pelo histórico (exato) e de novo à versão corrigida (exata); a tinta some do
desenho e a escolha fica no aparelho."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from fastapi.testclient import TestClient  # noqa: E402

from src import overrides as OV  # noqa: E402
from src import server as S  # noqa: E402
from test_gui_novo_f5 import _proj, _serve, _page, _state, _open_from_cell, _corner, _stroke, _settled, _lines  # noqa: E402
from test_contorno_repor import _save  # noqa: E402


def test_historico_no_servidor(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	cl = TestClient(S.create_app(gui))
	h0 = cl.get(f"/api/pieces/{placed}/contorno/historico").json()
	assert h0["linhas"] == 0 and len(h0["versoes"]) == 1
	assert h0["versoes"][0]["original"] and h0["versoes"][0]["atual"] and h0["versoes"][0]["repor"] is None
	_save(cl, placed)
	_save(cl, placed, 0.95)
	h = cl.get(f"/api/pieces/{placed}/contorno/historico").json()
	assert [v["n"] for v in h["versoes"]] == [1, 0, -1]                       # da mais recente para a mais antiga
	assert h["versoes"][0]["atual"] and h["versoes"][0]["repor"] is None
	assert h["versoes"][1]["repor"] == {"para": "registo", "n": 0, "linhas": 2}
	assert h["versoes"][2]["repor"] == {"para": "automatico", "linhas": 2}
	for n in (1, 0, -1):
		r = cl.get(f"/api/pieces/{placed}/contorno/historico/{n}.png")
		assert r.status_code == 200 and r.content[:4] == b"\x89PNG"
	assert cl.get(f"/api/pieces/{placed}/contorno/historico/7.png").status_code == 404
	# repor a versão 0 pelo corpo que o histórico deu
	assert cl.post(f"/api/pieces/{placed}/contorno/repor", json=h["versoes"][1]["repor"]).status_code == 200
	h2 = cl.get(f"/api/pieces/{placed}/contorno/historico").json()
	assert h2["versoes"][0]["desfeito"] and h2["versoes"][0]["atual"] and len(h2["versoes"]) == 4


@pytest.mark.slow
def test_historico_e_tinta_no_browser(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	path = pr.path
	gui, server, th, base = _serve(path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			auto = _state(path, placed)
			_open_from_cell(pg)
			c_in, c_edge, centre = _corner(pg)
			_stroke(pg, [c_in, c_edge])
			_settled(pg)
			pg.click("#ced-save")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			manual1 = _state(path, placed)
			assert manual1["manual"]
			# a tinta: ligada por omissão, desliga-se e a escolha fica
			_open_from_cell(pg)
			assert pg.is_checked("#rc-tinta") and pg.evaluate("!S.ced.semTinta")
			pg.uncheck("#rc-tinta")
			assert pg.evaluate("S.ced.semTinta && localStorage.getItem('novo-tinta') === '0'")
			# histórico: voltar ao automático
			pg.click("#rc-hist")
			pg.wait_for_selector(".rc-hist .rc-hv[data-n='-1'] button", timeout=30_000)
			assert pg.locator(".rc-hist .rc-hv").count() == 2
			assert pg.locator(".rc-hist .rc-hv.atual").get_attribute("data-n") == "0"
			pg.click(".rc-hist .rc-hv[data-n='-1'] button")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			pg.wait_for_function("!S.busy", timeout=60_000)
			assert _lines(path)[-1]["metodo"] == OV.REPOSICAO
			assert _state(path, placed) == auto
			# histórico: voltar à versão corrigida (a 1.ª linha)
			_open_from_cell(pg)
			assert not pg.is_checked("#rc-tinta")                                     # a escolha ficou no aparelho
			pg.click("#rc-hist")
			pg.wait_for_selector(".rc-hist .rc-hv[data-n='0'] button", timeout=30_000)
			pg.click(".rc-hist .rc-hv[data-n='0'] button")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			pg.wait_for_function("!S.busy", timeout=60_000)
			assert _state(path, placed) == manual1
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)
