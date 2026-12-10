"""Diagnóstico › «Validar recortes» (2026-12-10) no browser (Playwright, ``slow``): a peça com a imagem, «Bem recortada»
avança, «Mal recortada» grava e abre o «Corrigir recorte» da peça, o desfazer repõe a resposta."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from src import validacao_recortes as VR  # noqa: E402
from test_gui_novo_f5 import _proj, _serve, _page  # noqa: E402


def test_ronda_de_recortes(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	d = VR.gerar_amostra(pr, n=5)
	assert len(d["pecas"]) >= 2
	gui, server, th, base = _serve(pr.path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			pg.evaluate("abrirDiag('recortes')")
			pg.wait_for_selector("#vr-img", timeout=30_000)
			pg.wait_for_function("document.querySelector('#vr-img').naturalWidth > 0", timeout=30_000)
			assert pg.inner_text("#vr-pos") == f"Peça 1 de {len(d['pecas'])}"
			pg.click("#vr-resp [data-r='bem']")
			pg.wait_for_function("document.querySelector('#vr-pos') && document.querySelector('#vr-pos').textContent.startsWith('Peça 2')", timeout=30_000)
			assert VR.respostas(pr)[d["pecas"][0]["pid"]] == "bem"
			pg.click("#vr-resp [data-r='mal']")
			pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)      # abre o «Corrigir recorte»
			assert VR.respostas(pr)[d["pecas"][1]["pid"]] == "mal"
			pg.click("#rc-voltar")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=30_000)
			pg.wait_for_selector("#vr-corrigir", timeout=30_000)                          # a peça mal recortada tem «Corrigir recorte»
			assert not errs and not dialogs, (errs, dialogs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)
