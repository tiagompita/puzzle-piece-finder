"""Grupos entre peças soltas na GUI nova (ronda 2026-12-15, src/soltas.py): o separador «Sugestões de grupos» dentro
de «Grupos soltos» (pedido do Tiago: nunca no Montar peça a peça), separado de «Grupos que montaste: confirma», com
«Encaixam» / «Só algumas» / «Não encaixam» e o desfazer.

Playwright (Chromium headless, ``slow``) sobre o projeto de ``tests/test_server_f4b.py`` com uma proposta de soltas
injetada (W com W2 lado a lado), como o servidor a publica a seguir ao ranking dos buracos."""

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from test_gui_novo import browser, _vista  # noqa: E402,F401
from test_gui_novo_f4b import _abrir, _snap, gb  # noqa: E402,F401
from test_server_soltas import _inject  # noqa: E402


def test_bloco_soltas_encaixam_e_desfazer(gb, browser):
	url, gui, ids = gb
	prop = _inject(gui, ids)
	before = _snap(gui.pr)
	pg, errs = _abrir(browser, url, grupos=False)
	try:
		assert pg.inner_text("#vista-grupos .vista-badge") == "2"          # Q01 do ficheiro + a de soltas
		assert pg.locator("#m-soltas, [data-k='soltas']").count() == 0                   # nada no Montar peça a peça
		_vista(pg, "grupos")
		pg.wait_for_selector("#grp-abas")
		assert pg.locator("#grp-propostas .prop-card[data-proposta='Q01']").count() == 1
		assert pg.locator("#grp-soltas").count() == 0                                   # só no separador das sugestões
		assert pg.inner_text("#grp-aba-sugestoes").strip() == "Sugestões de grupos · 1"
		pg.click("#grp-aba-sugestoes")
		pg.wait_for_selector("#grp-soltas .prop-card[data-origem='soltas']")
		assert pg.get_attribute("#grp-aba-sugestoes", "aria-selected") == "true"
		assert "Sugestões de grupos (1)" in pg.inner_text("#grp-soltas-tit")
		assert pg.locator("#grp-propostas").count() == 0
		card = pg.locator("#grp-soltas .prop-card")
		txt = card.inner_text()
		assert "Junta 2 peças" in txt and "Experimenta na mesa" in txt
		assert card.locator("[data-acao='tenho']").inner_text().strip() == "Encaixam"
		assert card.locator("[data-acao='diferente']").inner_text().strip() == "Só algumas"
		assert card.locator("[data-acao='nao_tenho']").inner_text().strip() == "Não encaixam"
		card.locator("[data-acao='tenho']").click()
		pg.wait_for_function("!document.querySelector('#grp-soltas .prop-card')", timeout=15_000)
		assert "Ainda não há sugestões" in pg.inner_text("#grp-soltas")
		assert any(s.proposta == prop["id"] for s in gui.pr.sections.values())
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_selector("#grp-soltas .prop-card", timeout=15_000)
		b = _snap(gui.pr)
		assert b[0] == before[0] and b[1] == before[1]
		assert not errs, errs
	finally:
		pg.close()


def test_grupo_de_sugestoes_vizinhas_diz_onde_vai_no_tabuleiro(gb, browser):
	"""2026-12-17: um grupo feito por sugestões de lugar vizinhas (``lugares``) diz para que linhas e colunas foram
	sugeridas; o servidor passa ``lugares`` na lista."""
	url, gui, ids = gb
	prop = _inject(gui, ids)
	prop.update(pelo_lugar=1, lugares={ids["W"]: [35, 49], ids["W2"]: [35, 50]})
	pg, errs = _abrir(browser, url, grupos=False)
	try:
		_vista(pg, "grupos")
		pg.wait_for_selector("#grp-abas")
		pg.click("#grp-aba-sugestoes")
		pg.wait_for_selector("#grp-soltas .prop-card[data-origem='soltas'] [data-lugares]")
		t = pg.inner_text("#grp-soltas .prop-card [data-lugares]")
		assert "linha 35" in t and "colunas 49 a 50" in t
		assert not errs, errs
	finally:
		pg.close()
