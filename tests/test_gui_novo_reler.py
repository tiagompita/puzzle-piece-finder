"""«Ler de novo» uma folha na GUI nova (2026-12-22), Playwright (``slow``) sobre o projeto de ``tests/test_gui_novo_f3.py``: o
botão ao lado de «Ver a folha» em «Peças», a pergunta na própria linha, o aviso com o resultado e «Desfazer», a linha na
fila de «Importar scan» (sem «Apagar» nem «Parar»); a 390 px sem scroll horizontal; nenhum código interno no texto."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.leitura.ingest import ingest_scan  # noqa: E402
from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_f3 import _abrir, _sem_proibido, _sem_scroll, f3  # noqa: E402,F401
from test_ingest_multi import _scan  # noqa: E402
from test_reler import leitura_ma  # noqa: E402


def _folha_ma(gui, tmp):
	r = ingest_scan(gui.pr, _scan(tmp / "m.png", 4, seed=31), 9, segment=leitura_ma())
	gui._known_stat = gui._log_stat()
	return r["scan_id"], r["pieces"]


def test_ler_de_novo_e_desfazer(f3, browser):
	url, gui, ids, tmp, porta = f3
	sid, pcs = _folha_ma(gui, tmp)
	area = {p: gui.pr.piece(p).area_mm2 for p in pcs}
	pg, errs = _abrir(browser, url)
	try:
		box = f".pc-reler[data-folha='{sid}']"
		pg.click(f"{box} [data-acao='reler']")
		assert "Os números e o que já montaste ficam como estão" in pg.inner_text(box)
		pg.click(f"{box} [data-acao='reler-nao']")
		assert pg.locator(f"{box} [data-acao='reler']").count() == 1
		pg.click(f"{box} [data-acao='reler']")
		pg.click(f"{box} [data-acao='reler-sim']")
		pg.wait_for_function(f"document.querySelector(\"{box}\").innerText.includes('A ler de novo')", timeout=15_000)
		mini = f".pc-tile[data-piece='{pcs[0]}'] img"
		pg.wait_for_function(f"(document.querySelector(\"{mini}\").getAttribute('src') || '').includes('/api/pieces/')", timeout=30_000)
		velha = pg.get_attribute(mini, "src")
		porta.set()                                                               # a segmentação corre agora
		pg.wait_for_function("(document.querySelector('#toast .undo-toast') || {innerText: ''}).innerText.includes('lida de novo')", timeout=120_000)
		assert "Saco 9, folha 1 lida de novo: 3 peças com o mesmo número, mais 1 que faltava: nº 4." in pg.inner_text("#toast .undo-toast")
		assert all(gui.pr.piece(p).area_mm2 < 0.9 * a for p, a in area.items())
		pg.wait_for_function("document.querySelectorAll('#pc-saco-9 .pc-tile').length === 4", timeout=30_000)
		pg.wait_for_selector(f"{box} [data-acao='reler']", timeout=30_000)
		# 2026-12-23: a miniatura muda sozinha, sem recarregar a página
		pg.wait_for_function(f"document.querySelector(\"{mini}\").getAttribute('src') !== '{velha}'", timeout=30_000)
		assert pg.evaluate(f"document.querySelector(\"{mini}\").naturalWidth") > 0
		_sem_proibido(pg.evaluate("document.body.innerText"))
		# a linha na fila: o resultado e «Desfazer», nada de «Apagar» ou «Parar»
		pg.click("[data-tab='importar']")
		li = "#imp-fila li[data-estado='concluido']"
		pg.wait_for_selector(li, timeout=15_000)
		assert "Saco 9, folha 1" in pg.inner_text(li) and "mais 1 que faltava: nº 4" in pg.inner_text(li)
		assert pg.locator(f"{li} button").evaluate_all("(b) => b.map((x) => x.dataset.acao)") == ["reler-desfazer"]
		_sem_proibido(pg.evaluate("document.body.innerText"))
		pg.click(f"{li} button[data-acao='reler-desfazer']")
		pg.wait_for_function(f"!document.querySelector(\"{li} button[data-acao='reler-desfazer']\")", timeout=60_000)
		assert {p: gui.pr.piece(p).area_mm2 for p in pcs} == area
		assert not errs, errs
	finally:
		pg.close()


def test_390px_sem_scroll(f3, browser):
	url, gui, ids, tmp, porta = f3
	sid, _ = _folha_ma(gui, tmp)
	pg, errs = _abrir(browser, url, vp=(390, 844))
	try:
		pg.click(f".pc-reler[data-folha='{sid}'] [data-acao='reler']")
		_sem_scroll(pg)
		assert not errs, errs
	finally:
		pg.close()
