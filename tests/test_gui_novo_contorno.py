"""2026-12-10: interruptor «Mostrar o contorno das peças» no menu da GUI nova (:mod:`src.desenho.contorno`).

Ligado por omissão; desligado, o tabuleiro inteiro e o detalhe pedem ``contorno=0`` e a escolha fica guardada no
aparelho (volta igual depois de recarregar). Playwright (Chromium headless, ``slow``) sobre o projeto de
``tests/test_gui_novo.py``."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from test_gui_novo import base, browser, _open  # noqa: E402,F401


def _raster(pg):
	return pg.get_attribute("#raster", "href") or ""


def test_interruptor_do_contorno(base, browser):
	url, gui, tw = base
	pg, errs = _open(browser, url)
	try:
		pg.wait_for_function("() => (document.querySelector('#raster').getAttribute('href') || '').includes('board.jpg')", timeout=20_000)
		assert "contorno=0" not in _raster(pg)
		pg.click("#menu-btn")
		assert pg.is_checked("#m-contorno")
		pg.uncheck("#m-contorno")
		pg.wait_for_function("() => (document.querySelector('#raster').getAttribute('href') || '').includes('contorno=0')", timeout=20_000)
		pg.reload()
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_function("() => (document.querySelector('#raster').getAttribute('href') || '').includes('contorno=0')", timeout=20_000)
		pg.click("#menu-btn")
		assert not pg.is_checked("#m-contorno")
		pg.check("#m-contorno")
		pg.wait_for_function("() => !(document.querySelector('#raster').getAttribute('href') || '').includes('contorno=0')", timeout=20_000)
		assert errs == []
	finally:
		pg.close()
