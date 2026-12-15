"""«Parar» e «Apagar» uma importação na GUI nova (2026-12-15), Playwright (``slow``) sobre o projeto de
``tests/test_gui_novo_f3.py``: «Parar» numa importação a correr (pára no fim da folha em que vai), «Apagar» com a
confirmação na própria linha, «Desfazer» do aviso, «Repor» e «Importar de novo»; nenhum código interno no texto."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_f3 import _abrir, _sem_proibido, f3  # noqa: E402,F401
from test_ingest_multi import _scan  # noqa: E402


def test_parar_apagar_desfazer_repor_e_importar_de_novo(f3, browser):
	url, gui, ids, tmp, porta = f3
	a, b = _scan(tmp / "a.png", 2, seed=41), _scan(tmp / "b.png", 2, seed=42)
	pg, errs = _abrir(browser, url, tab="importar")
	try:
		pg.set_input_files("#imp-file", [a, b])
		pg.click("#imp-go")
		pg.wait_for_selector("#imp-fila li[data-estado='a_correr']", timeout=15_000)
		jid = pg.get_attribute("#imp-fila li[data-estado='a_correr']", "data-job")
		li = f"#imp-fila li[data-job='{jid}']"
		pg.click(f"{li} button[data-acao='parar']")
		pg.wait_for_function(f"document.querySelector(\"{li}\").innerText.includes('a parar depois desta folha')", timeout=15_000)
		assert pg.locator(f"{li} button[data-acao='parar']").count() == 0
		porta.set()
		pg.wait_for_selector(f"{li}[data-estado='cancelado']", timeout=120_000)
		assert "parada: 2 peças importadas" in pg.inner_text(li)
		assert "Continuar" in pg.inner_text(f"{li} button[data-acao='repetir']")
		vivas = [p.id for p in gui.pr.pieces.values() if p.lote == 5]
		assert len(vivas) == 2
		# «Apagar»: pergunta na linha, «Não» volta atrás, «Sim, apagar» põe as peças de lado
		pg.click(f"{li} button[data-acao='apagar']")
		assert "Pôr de lado 2 peças?" in pg.inner_text(li)
		pg.click(f"{li} button[data-acao='apagar-nao']")
		assert pg.locator(f"{li} button[data-acao='apagar']").count() == 1
		pg.click(f"{li} button[data-acao='apagar']")
		pg.click(f"{li} button[data-acao='apagar-sim']")
		pg.wait_for_function(f"document.querySelector(\"{li}\").innerText.includes('apagada')", timeout=30_000)
		assert all(gui.pr.piece(p).estado == "descartada" for p in vivas)
		assert pg.locator(f"{li} button[data-acao='repor']").count() == 1
		assert "Importar de novo" in pg.inner_text(f"{li} button[data-acao='repetir']")
		# o «Desfazer» do aviso repõe
		pg.click("#toast .undo-toast button")
		pg.wait_for_selector(f"{li} button[data-acao='apagar']", timeout=30_000)
		assert all(gui.pr.piece(p).estado == "solta" for p in vivas)
		# apagar de novo, «Repor» na linha, apagar e «Importar de novo»
		pg.click(f"{li} button[data-acao='apagar']")
		pg.click(f"{li} button[data-acao='apagar-sim']")
		pg.wait_for_selector(f"{li} button[data-acao='repor']", timeout=30_000)
		pg.click(f"{li} button[data-acao='repor']")
		pg.wait_for_selector(f"{li} button[data-acao='apagar']", timeout=30_000)
		assert all(gui.pr.piece(p).estado == "solta" for p in vivas)
		pg.click(f"{li} button[data-acao='apagar']")
		pg.click(f"{li} button[data-acao='apagar-sim']")
		pg.wait_for_selector(f"{li} button[data-acao='repor']", timeout=30_000)
		pg.click(f"{li} button[data-acao='repetir']")
		pg.wait_for_selector(f"{li}[data-estado='concluido']", timeout=120_000)
		novas = [p.id for p in gui.pr.pieces.values() if p.lote == 5 and p.estado != "descartada"]
		assert len(novas) == 4 and not set(novas) & set(vivas)
		_sem_proibido(pg.evaluate("document.body.innerText"))
		assert not errs, errs
	finally:
		pg.close()
