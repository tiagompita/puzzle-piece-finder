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

from src.desenho import overrides as OV  # noqa: E402
from src.interface import server as S  # noqa: E402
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
			# o histórico é uma janelinha aberta no canto da imagem (não bloqueia): cada pincelada aparece logo
			assert pg.get_attribute("#rc-histp", "data-aberto") == "0"               # começa fechado
			assert pg.is_checked("#rc-linhas") and pg.evaluate("!S.ced.semLinhas")     # as linhas tracejadas vêm ligadas
			pg.uncheck("#rc-linhas")
			assert pg.evaluate("S.ced.semLinhas && localStorage.getItem('novo-linhas-recorte') === '0'")
			pg.check("#rc-linhas")
			pg.click("#rc-hist")
			assert pg.get_attribute("#rc-histp", "data-aberto") == "1" and pg.locator("#rc-conf:not([hidden])").count() == 0
			assert pg.locator("#rc-passos .rc-passo").count() == 1                   # só «Ao abrir»
			_stroke(pg, [centre, c_in])
			pg.wait_for_function("document.querySelectorAll('#rc-passos .rc-passo').length === 2", timeout=10_000)
			assert pg.locator("#rc-passos .rc-passo.atual").get_attribute("data-pos") == "2"
			assert pg.locator("#rc-passos .rc-passo").nth(1).get_attribute("data-pos") == "2"   # de cima para baixo
			assert pg.locator("#rc-passos .rc-passo.atual .rc-sim-fundo").count() == 1          # «Tirar» com o seu símbolo
			n0 = pg.evaluate("S.ced.n0")
			pg.click(f"#rc-passos .rc-passo[data-pos='{n0}'] button")                # voltar ao passo «Ao abrir»
			pg.wait_for_function("S.ced.pos === S.ced.n0", timeout=10_000)
			assert pg.locator("#rc-passos .rc-passo.desfeito").count() == 1
			pg.click(f"#rc-passos .rc-passo[data-pos='{n0 + 1}'] button")            # e outra vez para a frente
			pg.wait_for_function("S.ced.pos === S.ced.n0 + 1", timeout=10_000)
			pg.click(f"#rc-passos .rc-passo[data-pos='{n0}'] button")
			pg.wait_for_function("S.ced.pos === S.ced.n0", timeout=10_000)
			_settled(pg)
			# recolher e voltar a abrir
			pg.click("#rc-hist")
			assert pg.get_attribute("#rc-histp", "data-aberto") == "0"
			pg.click("#rc-hist")
			# versões guardadas: voltar ao automático (secção recolhível dentro do histórico)
			assert pg.locator("#rc-versoes").is_hidden()
			pg.click("#rc-versoes-btn")
			pg.wait_for_selector("#rc-versoes .rc-hv[data-n='-1'] button", timeout=30_000)
			assert pg.locator("#rc-versoes .rc-hv").count() == 2
			assert pg.locator("#rc-versoes .rc-hv.atual").get_attribute("data-n") == "0"
			pg.click("#rc-versoes .rc-hv[data-n='-1'] button")
			pg.wait_for_selector("#rc-conf:not([hidden]) #rc-conf-sim", timeout=10_000)   # havia pinceladas por guardar
			pg.click("#rc-conf-sim")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			pg.wait_for_function("!S.busy", timeout=60_000)
			assert _lines(path)[-1]["metodo"] == OV.REPOSICAO
			assert _state(path, placed) == auto
			# histórico: voltar à versão corrigida (a 1.ª linha)
			_open_from_cell(pg)
			assert not pg.is_checked("#rc-tinta")                                     # a escolha ficou no aparelho
			pg.click("#rc-hist")
			pg.click("#rc-versoes-btn")
			pg.wait_for_selector("#rc-versoes .rc-hv[data-n='0'] button", timeout=30_000)
			pg.click("#rc-versoes .rc-hv[data-n='0'] button")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			pg.wait_for_function("!S.busy", timeout=60_000)
			assert _state(path, placed) == manual1
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


@pytest.mark.slow
def test_roda_com_shift_ctrl_e_fundo_da_previsualizacao(tmp_path):
	"""Shift + roda anda na vertical e Ctrl + roda na horizontal, sem zoom; o fundo de «Como fica» escolhe-se e fica."""
	pr, placed, tw, dec = _proj(tmp_path)
	gui, server, th, base = _serve(pr.path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			_open_from_cell(pg)
			box = pg.locator("#ced-canvas").bounding_box()
			pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
			v0 = pg.evaluate("({...S.ced.view})")
			pg.keyboard.down("Shift"); pg.mouse.wheel(0, 120); pg.keyboard.up("Shift")
			v1 = pg.evaluate("({...S.ced.view})")
			assert v1["z"] == v0["z"] and v1["cy"] != v0["cy"] and v1["cx"] == v0["cx"]
			pg.keyboard.down("Control"); pg.mouse.wheel(0, 120); pg.keyboard.up("Control")
			v2 = pg.evaluate("({...S.ced.view})")
			assert v2["z"] == v0["z"] and v2["cx"] != v1["cx"] and v2["cy"] == v1["cy"]
			pg.mouse.wheel(0, -120)
			assert pg.evaluate("S.ced.view.z") != v0["z"]                        # sem tecla: zoom, como antes
			assert pg.locator(".rc-fundo").count() == 6
			pg.click(".rc-fundo[data-fundo='#ff00ff']")
			assert pg.evaluate("S.ced.fundoFinal === '#ff00ff' && localStorage.getItem('novo-fundo-recorte') === '#ff00ff'")
			assert not errs and not dialogs, (errs, dialogs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


@pytest.mark.slow
def test_linha_em_vetor_no_editor(tmp_path):
	"""«Linha em vetor» ligada por omissão: o resolver manda a linha em vetor e é ela que se mostra e grava; desligada,
	volta a linha de píxeis."""
	pr, placed, tw, dec = _proj(tmp_path)
	gui, server, th, base = _serve(pr.path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			_open_from_cell(pg)
			c_in, c_edge, centre = _corner(pg)
			_stroke(pg, [c_in, c_edge])
			_settled(pg)
			assert pg.is_checked("#rc-vetor")
			assert pg.evaluate("Array.isArray(S.ced.res.contour_vetor) && S.ced.res.contour_vetor.length > 10")
			assert pg.evaluate("JSON.stringify(cedFinalPoly()) === JSON.stringify(S.ced.res.contour_vetor)")
			assert pg.evaluate("JSON.stringify(cedSaveBody(S.ced).contour) === JSON.stringify(S.ced.res.contour_vetor.map((p) => [p[0], p[1]]))")
			pg.uncheck("#rc-vetor")
			assert pg.evaluate("JSON.stringify(cedFinalPoly()) === JSON.stringify(S.ced.res.contour)")
			assert not errs and not dialogs, (errs, dialogs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


@pytest.mark.slow
def test_pincel_da_linha_no_editor(tmp_path):
	"""«Ajustar a linha» (2026-12-11): liga a linha em vetor; um traço que começa dentro da linha empurra-a para fora
	(o vetor cresce), fica no histórico como «Linha para fora» e o desfazer volta à linha de antes."""
	pr, placed, tw, dec = _proj(tmp_path)
	gui, server, th, base = _serve(pr.path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			_open_from_cell(pg)
			_settled(pg)
			pg.uncheck("#rc-vetor")
			pg.click("[data-ferr=linha]")
			assert pg.is_checked("#rc-vetor") and pg.evaluate("S.ced.tool === 'linha'")
			area = "(() => { const P = S.ced.res.contour_vetor; let a = 0; for (let i = 0, j = P.length - 1; i < P.length; j = i++) a += (P[j][0] + P[i][0]) * (P[j][1] - P[i][1]); return Math.abs(a / 2); })()"
			a0 = pg.evaluate(area)
			antes = pg.evaluate("JSON.stringify(S.ced.res.contour_vetor)")
			# o ponto mais à direita da linha (um lado ou a cabeça de um encaixe): de 6 px para dentro até 6 px para fora
			p = pg.evaluate("S.ced.res.contour_vetor.reduce((b, q) => (q[0] > b[0] ? q : b))")
			_stroke(pg, [[p[0] - 6, p[1]], [p[0] + 6, p[1]]])
			_settled(pg)
			assert pg.evaluate("S.ced.tracos[S.ced.pos - 1].ferramenta === 'linha' && S.ced.tracos[S.ced.pos - 1].marca === 'peca'")
			assert pg.evaluate("Array.isArray(S.ced.res.contour_vetor) && S.ced.res.contour_vetor.length > 10")
			assert pg.evaluate(area) > a0 + 5
			pg.click("#rc-hist")
			assert "Linha para fora" in pg.inner_text("#rc-passos")
			pg.click("#ced-undo")
			_settled(pg)
			assert pg.evaluate("JSON.stringify(S.ced.res.contour_vetor)") == antes
			assert not errs and not dialogs, (errs, dialogs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)
