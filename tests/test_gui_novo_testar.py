"""Nível «a testar» na GUI nova (ronda 2026-12-01): o cartão do Montar diz a faixa em palavras simples e o painel de um
lugar sem peça digitalizada que encaixe diz «A peça deste lugar provavelmente ainda não foi digitalizada»."""
import copy

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.encaixe import fit as F  # noqa: E402
from src.interface import server as S  # noqa: E402
from test_gui_novo import _open, _serve, browser  # noqa: E402,F401
from test_server_alta import _alta_project  # noqa: E402

pytestmark = pytest.mark.slow


@pytest.fixture
def testar(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	d = copy.deepcopy(gui.holes_json(wait=True))
	h = next(x for x in d["buracos"] if x["cell"] == [2, 3])
	h.update(confianca="media", sugestao="testar_2a", margem=1.4, atribuida=h["candidatas"][0]["piece"])
	for x in d["buracos"]:
		if x is not h:
			x["sugestao"] = None
			x["ausente_provavel"] = True
	gui._holes = (gui._holes[0], d)
	gui.holes_json = lambda wait=False: d
	url, server, th = _serve(gui)
	yield url, gui, ids, d
	server.should_exit = True
	th.join(10)


def test_cartao_a_testar_e_frase_de_peca_por_digitalizar(testar, browser):
	url, gui, ids, d = testar
	pg, errs = _open(browser, url)
	try:
		card = pg.locator("#tab-montar .card")
		assert card.get_attribute("data-piece") == ids["A"]
		txt = pg.inner_text("#m-testar")
		assert txt.startswith("A testar:") and F.TESTAR_LABELS["testar_2a"] in txt and "Experimenta na mesa" in txt
		other = next(x for x in d["buracos"] if x["cell"] != [2, 3] and gui.pr.board[tuple(x["cell"])]["estado"] == "vazia")
		j = gui.cell_json(*other["cell"])
		assert j["ausente_provavel"] is True
		assert not errs, errs
	finally:
		pg.close()


@pytest.fixture
def fim(tmp_path, monkeypatch):
	"""Um buraco com a regra «fim da zona» (2026-12-02) e o interruptor ligado (``fim_zonas`` na calibração)."""
	import dataclasses
	orig = F.calibration
	monkeypatch.setattr(F, "calibration", lambda pr: dataclasses.replace(orig(pr), fim_zonas=("ceu",)))
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	d = copy.deepcopy(gui.holes_json(wait=True))
	h = next(x for x in d["buracos"] if x["cell"] == [2, 3])
	h.update(confianca="media", sugestao=F.REGRA_FIM, fim_prec=0.862, margem=1.2, atribuida=h["candidatas"][0]["piece"])
	for x in d["buracos"]:
		if x is not h:
			x["sugestao"] = None
	gui._holes = (gui._holes[0], d)
	gui.holes_json = lambda wait=False: d
	url, server, th = _serve(gui)
	yield url, gui, ids, d
	server.should_exit = True
	th.join(10)


def test_cartao_fim_da_zona_diz_a_frase(fim, browser):
	url, gui, ids, d = fim
	assert F.REGRA_FIM in gui.testar_json()["ordem"]
	pg, errs = _open(browser, url)
	try:
		card = pg.locator("#tab-montar .card")
		assert card.get_attribute("data-piece") == ids["A"]
		txt = pg.inner_text("#m-testar")
		assert txt.startswith("A testar:") and F.TESTAR_LABELS[F.REGRA_FIM] in txt
		assert not errs, errs
	finally:
		pg.close()


def test_telemovel_cartao_aberto_mostra_a_linha_a_testar(fim, browser):
	"""No telemóvel o botão «Testar encaixes» do menu fica escondido, mas a linha «A testar» do cartão aberto (que tem o mesmo
	id) aparece (2026-12-02: a regra de CSS escondia as duas)."""
	url, gui, ids, d = fim
	pg = browser.new_page(viewport={"width": 390, "height": 844})
	try:
		pg.goto(url + "/")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.locator("#b-mais-cartao").wait_for(state="visible", timeout=30_000)
		pg.click("#b-mais-cartao")
		line = pg.locator("#tab-montar .card p#m-testar")
		line.wait_for(state="visible", timeout=10_000)
		assert F.TESTAR_LABELS[F.REGRA_FIM] in line.inner_text()
		assert not pg.locator("#menu #m-testar").is_visible()
	finally:
		pg.close()
