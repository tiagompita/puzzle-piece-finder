"""Diagnóstico › «Escolher recortes» (2026-12-14) no browser (Playwright, ``slow``): a peça com as letras, trocar de
recorte muda a imagem no mesmo sítio (botão e tecla), «X é o melhor» grava e avança, «Nenhum está bom» grava e oferece o
«Corrigir recorte», o desfazer repõe."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from src.interface import recortes_voto as RV  # noqa: E402
from test_gui_novo_f5 import _proj, _serve, _page  # noqa: E402
from test_recortes_voto import DESENHO  # noqa: E402


def test_ronda_de_votos(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	gui, server, th, base = _serve(pr.path, str(tmp_path / "uploads"))
	cal = dict(gui.pr.profile.calibration or {})
	cal["desenho"] = dict(DESENHO)
	gui.pr.profile.calibration = cal
	RV.forget()
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			pg.evaluate("abrirDiag('votos')")
			pg.wait_for_selector("#rv-img", timeout=30_000)
			pg.wait_for_function("document.querySelector('#rv-img').naturalWidth > 0", timeout=30_000)
			itens = [x for x, _ in RV.pecas(gui.pr)]
			assert pg.inner_text("#rv-pos") == f"Peça 1 de {len(itens)}"
			letras = pg.eval_on_selector_all("#rv-letras .rv-l", "bs => bs.map(b => b.dataset.l)")
			assert len(letras) >= 2 and pg.get_attribute("#rv-letras .rv-l.on", "data-l") == letras[0]
			src0 = pg.get_attribute("#rv-img", "src")
			pg.click(f"#rv-letras [data-l='{letras[1]}']")
			assert pg.get_attribute("#rv-img", "src") != src0 and pg.inner_text("#rv-melhor") == f"{letras[1]} é o melhor"
			pg.keyboard.press("1")
			assert pg.get_attribute("#rv-img", "src") == src0
			pg.click(f"#rv-letras [data-l='{letras[1]}']")
			pg.click("#rv-melhor")
			pg.wait_for_function("document.querySelector('#rv-pos') && document.querySelector('#rv-pos').textContent.startsWith('Peça 2')", timeout=30_000)
			assert RV.votos(gui.pr)[itens[0]]["voto"] == RV.opcoes(gui.pr, itens[0])[1]["niveis"][0]
			pg.wait_for_selector("#rv-nenhum", timeout=30_000)
			pg.click("#rv-nenhum")
			pg.wait_for_selector("#rv-corrigir", timeout=30_000)                         # fica na peça, com «Corrigir recorte»
			assert RV.votos(gui.pr)[itens[1]]["voto"] == "nenhum" and pg.inner_text("#rv-pos").startswith("Peça 2")
			pg.click("#dg-desfazer")
			pg.wait_for_function("!document.querySelector('#rv-corrigir') && document.querySelector('#rv-nenhum')", timeout=30_000)
			assert itens[1] not in RV.votos(gui.pr)
			assert not errs and not dialogs, (errs, dialogs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)
