"""Separador «Testar» da GUI nova (2026-11-28) em Chromium headless (slow), a 1366 × 768 e a 390 × 844.

Projeto sintético de :func:`test_consistency._row_project` (C (2,2), A (2,3), B (2,4) colocadas; A tirada: (2,3) é um
buraco com duas vizinhas e A a única solta); conjunto ``t1`` com (2,3) e (1,3), ambos com A como candidata.
"""

import json
import re

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src import server as SV, testes as TS  # noqa: E402
from src.state import Project  # noqa: E402
from test_consistency import _row_project  # noqa: E402
from test_gui_novo import FORBIDDEN, browser  # noqa: E402,F401  (fixture do Chromium)
from test_gui_novo_f2 import _serve  # noqa: E402


@pytest.fixture
def tt(tmp_path):
	pr, ids = _row_project(tmp_path)
	pr.unplace(ids["A"])
	pr.save()
	a = ids["A"]
	d = {"seed": 1, "buracos": [
		{"cell": [2, 3], "m": 2, "d1": 0.5, "margin": 1.2, "confidence": "media", "top": [{"rank": 1, "id": a}]},
		{"cell": [1, 3], "m": 1, "d1": 0.7, "margin": 1.6, "confidence": "media", "top": [{"rank": 1, "id": a}]}]}
	fp = tmp_path / "dados.json"
	fp.write_text(json.dumps(d), encoding="utf-8")
	TS.congelar(pr, "t1", str(fp), nome="Teste", p_topk=0.9)
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=False)
	server, th, url = _serve(gui)
	yield url, pr.path, a
	server.should_exit = True
	th.join(10)


def _open(browser, url, w, hh):
	ctx = browser.new_context(viewport={"width": w, "height": hh})
	pg = ctx.new_page()
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/novo/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	return ctx, pg, errs


def _count(pg, txt):
	pg.wait_for_function(f"document.querySelector('#t-count') && document.querySelector('#t-count').textContent === {json.dumps(txt)}", timeout=20_000)


def _estado(path, a):
	return Project.open(path).piece(a).estado


@pytest.mark.parametrize("w,hh", [(1366, 768), (390, 844)])
def test_testar_responder_desfazer_e_mudar(tt, browser, w, hh):
	url, path, a = tt
	ctx, pg, errs = _open(browser, url, w, hh)
	try:
		pg.click("#tabs button[data-tab='testar']")
		pg.wait_for_selector("#t-lugar[data-cell='2,3']", timeout=20_000)
		_count(pg, "0 de 2 testados")
		if not pg.evaluate("document.querySelector('#t-buscar').open"):
			pg.click("#t-buscar summary")                      # no telemóvel começa fechado
		assert "Saco 1: nº 2" in pg.inner_text("#t-buscar")
		txt = pg.inner_text("#tab-testar")
		assert "Linha 2 · coluna 3" in txt and "Saco 1 · nº 2" in txt
		for pat in FORBIDDEN:
			assert not re.search(pat, txt), (pat, txt)
		# «Não encaixa» → o lugar fica testado (a única candidata) e o outro lugar passa a ser o atual; «Desfazer» volta atrás
		pg.click("#t-lugar .t-cand .t-nao")
		_count(pg, "1 de 2 testados")
		pg.wait_for_selector("#t-desfazer")
		assert pg.get_attribute("#t-lugar", "data-cell") == "1,3"
		pg.click("#t-desfazer")
		_count(pg, "0 de 2 testados")
		# «Encaixa» põe a peça no lugar
		pg.wait_for_selector("#t-lugar[data-cell='2,3'] .t-sim")
		pg.click("#t-lugar[data-cell='2,3'] .t-sim")
		_count(pg, "1 de 2 testados")
		assert _estado(path, a) == "colocada"
		# a peça já não está disponível no outro lugar: sai da lista (sem contar); aberto, fica esbatida, com o motivo, sem botões
		pg.click("#t-feitos summary")
		pg.click("#t-feitos button[data-cell='1,3']")
		pg.wait_for_selector("#t-lugar[data-cell='1,3'] .t-cand.indisp")
		assert "já está colocada noutro lugar" in pg.inner_text("#t-lugar[data-cell='1,3']")
		assert pg.locator("#t-lugar[data-cell='1,3'] .t-cand button").count() == 0
		# «Mudar resposta» num lugar já testado
		if not pg.evaluate("document.querySelector('#t-feitos').open"):
			pg.click("#t-feitos summary")
		pg.click("#t-feitos button[data-cell='2,3']")
		pg.wait_for_selector("#t-lugar[data-cell='2,3'] .t-mudar")
		pg.click("#t-lugar[data-cell='2,3'] .t-mudar")
		pg.click("#t-lugar[data-cell='2,3'] button[data-para='nao']")
		pg.wait_for_selector("#t-lugar[data-cell='2,3'] .t-resp.nao", timeout=20_000)
		assert _estado(path, a) == "solta"
		if w == 390:
			over = pg.evaluate("document.scrollingElement.scrollWidth - window.innerWidth")
			assert over <= 0, over
			hts = pg.evaluate("[...document.querySelectorAll('#tab-testar .btn')].map((b) => b.getBoundingClientRect().height)")
			assert hts and min(hts) >= 44, hts
		assert not errs, errs
		assert Project.open(path).check_invariants(disk=True) == []
	finally:
		ctx.close()


def test_menu_abre_o_testar(tt, browser):
	url, path, a = tt
	ctx, pg, errs = _open(browser, url, 1366, 768)
	try:
		pg.click("#menu-btn")
		pg.click("#m-testar")
		pg.wait_for_selector("#tab-testar.on #t-lugar", timeout=20_000)
		pg.click("#t-lugar .t-cand .t-nao")
		_count(pg, "1 de 2 testados")
		pg.keyboard.press("Control+z")                          # o desfazer global também serve o «Testar»
		_count(pg, "0 de 2 testados")
		assert not errs, errs
	finally:
		ctx.close()
