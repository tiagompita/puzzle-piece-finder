"""Crescer e juntar grupos soltos na GUI nova (ronda 2026-12-17, src/juntar.py): o cartão no Montar «peça a peça»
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
		if os.environ.get("PPF_SHOT"):
			pg.screenshot(path=os.environ["PPF_SHOT"])
		assert "junta a um grupo" in txt.lower() and "Encaixa no grupo de 1 peça." in txt and "peça nº" in txt
		assert pg.locator(f"{sel} #b-encaixa").inner_text().strip() == "Encaixa"
		assert pg.locator(f"{sel} #b-nao").inner_text().strip() == "Não encaixa"
		pg.click(f"{sel} #b-encaixa")
		pg.wait_for_function(f"!document.querySelector(\"{sel}\")", timeout=20_000)
		assert set(gui.pr.sections[gid].cells_local) == {ids["W"], ids["W2"]}
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_function(f"() => {{ S.pick = {prop['id']!r}; renderMontar(); return !!document.querySelector(\"{sel}\"); }}", timeout=20_000)
		b = _snap(gui.pr)
		assert b[0] == before[0] and b[2] == before[2]
		assert not errs, errs
	finally:
		pg.close()
