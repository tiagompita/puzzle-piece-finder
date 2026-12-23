"""Crescer e juntar grupos soltos na GUI nova (ronda 2026-12-17, src/encaixe/juntar.py): o cartão no Montar «peça a peça»
(pedido do Tiago), «Encaixa» junta a peça solta ao grupo e o «Desfazer» volta atrás.

Playwright (Chromium headless, ``slow``) sobre o projeto de ``tests/test_server_f4b.py`` com uma sugestão injetada."""

import os

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_f4b import _abrir, _snap, gb  # noqa: E402,F401
from test_server_juntar import _inject  # noqa: E402


def _ver(pg, sel):
	return pg.evaluate("""s => { const r = document.querySelector(s).getBoundingClientRect();
		return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.closest(s) !== null
			&& r.width > 0 && r.top >= 0 && r.bottom <= innerHeight; }""", sel)


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_mostra_a_peca_a_seta_e_o_lugar(gb, browser, vp):
	"""2026-12-21: a peça a ir buscar, a seta e o grupo com o lugar dela, também na faixa do telemóvel."""
	url, gui, ids = gb
	gid, prop = _inject(gui, ids)
	pg, errs = _abrir(browser, url, grupos=False)
	try:
		pg.set_viewport_size({"width": vp[0], "height": vp[1]})
		pg.evaluate(f"S.pick = {prop['id']!r}; renderMontar();")
		pg.wait_for_function("() => { const i = [...document.querySelectorAll('#m-juntar-fluxo img')]; return i.length === 2 && i.every(x => x.complete && x.naturalWidth > 0); }", timeout=20_000)
		if os.environ.get("PPF_SHOT"):
			pg.screenshot(path=f"{os.environ['PPF_SHOT']}_{vp[0]}.png")
		for s in (".juntar-peca", ".juntar-seta", ".card-juntar .grp-cartao-img", "#b-encaixa", "#b-nao"):
			assert _ver(pg, s), s
		x = [pg.locator(s).bounding_box()["x"] for s in (".juntar-peca", ".juntar-seta", ".card-juntar .grp-cartao-img")]
		assert x == sorted(x)
		pg.click(".juntar-peca")
		assert f"highlight={ids['W2']}" in pg.get_attribute("#lb-img", "src")
		assert not errs, errs
	finally:
		pg.close()


def test_voltar_no_topo_e_preso_ao_descer(gb, browser):
	"""2026-12-21: no telemóvel, o «Voltar» do painel de um lugar está à vista ao abrir e depois de descer tudo."""
	url, gui, ids = gb
	pg, errs = _abrir(browser, url, grupos=False)
	try:
		pg.set_viewport_size({"width": 390, "height": 700})
		for l, c in ((3, 5), next(tuple(p.celula) for p in gui.pr.pieces.values() if p.estado == "colocada")):
			pg.evaluate(f"openPainel({l}, {c})")
			pg.wait_for_selector("#painel #p-numeros", timeout=20_000)
			assert _ver(pg, "#p-voltar")
			pg.evaluate("() => { const t = document.querySelector('#tab-montar'); t.scrollTop = t.scrollHeight; }")
			assert pg.evaluate("document.querySelector('#tab-montar').scrollTop") > 0
			if os.environ.get("PPF_SHOT"):
				pg.evaluate("Promise.all(document.getAnimations().map(a => a.finished.catch(() => 0)))")
				pg.screenshot(path=f"{os.environ['PPF_SHOT']}_painel_{l}.png")
			assert _ver(pg, "#p-voltar")
			assert pg.locator("#p-voltar").bounding_box()["height"] >= 44
			pg.click("#p-voltar")
			assert pg.locator("#painel").count() == 0
		assert not errs, errs
	finally:
		pg.close()


def test_cartao_juntar_encaixa_e_desfazer(gb, browser):
	url, gui, ids = gb
	# sem as propostas do ficheiro (Q01 leva W, W2, W3): só o grupo de W e a solta W2
	gid, prop = _inject(gui, ids)
	before = _snap(gui.pr)
	pg, errs = _abrir(browser, url, grupos=False)
	try:
		sel = f".card-juntar[data-piece='{prop['id']}']"
		pg.evaluate(f"S.pick = {prop['id']!r}; renderMontar();")
		pg.wait_for_selector(sel, timeout=20_000)
		txt = pg.inner_text(sel)
		assert "junta a um grupo" in txt.lower() and "Encaixa no grupo de 1 peça." in txt and "peça nº" in txt
		assert pg.locator(f"{sel} #b-encaixa").inner_text().strip() == "Encaixa"
		assert pg.locator(f"{sel} #b-nao").inner_text().strip() == "Não encaixa"
		pg.click(f"{sel} #b-encaixa")
		pg.wait_for_function(f"!document.querySelector(\"{sel}\")", timeout=20_000)       # o cartão seguinte no clique; a gravação depois
		pg.wait_for_function("() => !S.busy && !S.fila.length", timeout=20_000)
		assert set(gui.pr.sections[gid].cells_local) == {ids["W"], ids["W2"]}
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_function("() => !S.busy && !S.pendente && !S.undo", timeout=20_000)
		pg.wait_for_function(f"() => {{ S.pick = {prop['id']!r}; renderMontar(); return !!document.querySelector(\"{sel}\"); }}", timeout=20_000)
		b = _snap(gui.pr)
		assert b[0] == before[0] and b[2] == before[2]
		assert not errs, errs
	finally:
		pg.close()
