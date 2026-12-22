"""Rotação na GUI nova (ronda 2026-12-01 tarde, R0038).

B: painel da peça no lugar › «Está no lugar certo, mas rodada» › 90° / 180° / 270° com pré-visualização › «Rodar assim»
grava ``piece_rotated`` (a mesma ação do CLI ``--rodar``) e o «Desfazer» repõe a pose.
D: cartão de rotação ambígua (1 vizinha, 2.ª rotação da mesma peça quase tão boa): as duas orientações lado a lado com
«Confirma a orientação…» e «Encaixa da 2.ª maneira» grava a pose da 2.ª (``orientacao: alternativa``).

``PPF_SHOTS`` = pasta das capturas (1366 × 768 e 390 × 844), opcional."""
import copy
import os

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.interface import server as S  # noqa: E402
from test_gui_novo import _open, _serve, browser  # noqa: E402,F401
from test_server_alta import _alta_project  # noqa: E402

pytestmark = pytest.mark.slow
SHOTS = os.environ.get("PPF_SHOTS")


def _shot(pg, name):
	if SHOTS:
		os.makedirs(SHOTS, exist_ok=True)
		pg.screenshot(path=os.path.join(SHOTS, name))


@pytest.fixture
def env(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	gui.holes_json(wait=True)
	url, server, th = _serve(gui)
	yield url, gui, ids
	server.should_exit = True
	th.join(10)


def _wrap(a):
	a = a % 360.0
	return a - 360.0 if a > 180.0 else a


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_rodar_peca_no_lugar_e_desfazer(env, browser, vp):
	url, gui, ids = env
	C = ids["C"]
	th0 = gui.pr.piece(C).theta_deg
	pg, errs = _open(browser, url, *vp)
	try:
		pg.evaluate("() => openPainel(2, 2)")
		pg.wait_for_selector("#painel[data-kind='peca'] #p-rodada", timeout=30_000)
		pg.click("#p-rodada")
		pg.wait_for_selector("#p-rodar img", timeout=10_000)
		assert pg.locator("#p-rodar-ok").is_disabled()
		pg.click("#p-rodar-180")
		assert pg.get_attribute("#p-rodar-180", "aria-checked") == "true"
		pg.wait_for_function("() => [...document.querySelectorAll('#p-rodar img')].every((i) => i.complete && i.naturalWidth > 0)", timeout=30_000)
		_shot(pg, f"rodar_painel_{vp[0]}.png")
		pg.click("#p-rodar-ok")
		pg.wait_for_function("() => !S.pendente && !S.busy && S.undo && S.undo.tipo === 'rodar'", timeout=60_000)
		p = gui.pr.piece(C)
		assert tuple(p.celula) == (2, 2) and p.theta_deg == pytest.approx(_wrap(th0 + 180.0))
		ev = gui.pr.events()[-1] if gui.pr.events()[-1]["action"] == "piece_rotated" else next(
			e for e in reversed(gui.pr.events()) if e["action"] == "piece_rotated")
		assert ev["graus"] == 180 and ev["antes"] == pytest.approx(th0)
		_shot(pg, f"rodar_feito_{vp[0]}.png")
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_function("() => !S.pendente && !S.busy && !(S.undo && S.undo.tipo === 'rodar')", timeout=60_000)
		assert gui.pr.piece(C).theta_deg == pytest.approx(th0)
		assert not pg.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
		assert not errs, errs
	finally:
		pg.close()


@pytest.fixture
def ambigua(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	d = copy.deepcopy(gui.holes_json(wait=True))
	h = next(x for x in d["buracos"] if x["cell"] == [2, 3])
	c0 = h["candidatas"][0]
	c0.update(rot_ambigua=True, theta_alt=_wrap(c0["theta_deg"] + 180.0), margem_rot=1.05)
	h.update(confianca="media", sugestao="uma_vizinha", margem=1.8, atribuida=c0["piece"])
	for x in d["buracos"]:
		if x is not h:
			x["sugestao"] = None
	gui._holes = (gui._holes[0], d)
	gui.holes_json = lambda wait=False: d
	gui.especular = lambda body, wait_s=0.0: {"estado": "sem"}
	url, server, th = _serve(gui)
	yield url, gui, ids, c0
	server.should_exit = True
	th.join(10)


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_cartao_rotacao_ambigua_mostra_as_duas(ambigua, browser, vp):
	url, gui, ids, c0 = ambigua
	pg, errs = _open(browser, url, *vp)
	try:
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == ids["A"]
		if vp[0] < 900:                        # 2026-12-01: no telemóvel a frase está atrás do ▲ (as duas imagens à vista)
			assert pg.locator("#m-orient img").nth(1).is_visible()
			pg.click("#b-mais-cartao")
		assert "Confirma a orientação" in pg.inner_text("#m-orient")
		assert pg.locator("#m-orient img").count() == 2
		pg.wait_for_function("() => [...document.querySelectorAll('#m-orient img')].every((i) => i.complete && i.naturalWidth > 0)", timeout=30_000)
		_shot(pg, f"rotacao_ambigua_cartao_{vp[0]}.png")
		pg.click("#b-encaixa-alt")
		pg.wait_for_function("() => !S.pendente && !S.busy", timeout=60_000)
		p = gui.pr.piece(ids["A"])
		assert tuple(p.celula) == (2, 3) and p.theta_deg == pytest.approx(c0["theta_alt"])
		hc = next(e for e in reversed(gui.pr.events()) if e["action"] == "hole_confirmed")
		assert hc["orientacao"] == "alternativa"
		assert not pg.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
		assert not errs, errs
	finally:
		pg.close()
