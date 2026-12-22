"""GUI nova, ronda 2026-12-03 («regras + redigitalizar»), a 1366 × 768 e 390 × 844:

* «Digitalizei esta peça de novo» no painel da peça no lugar › «Mais opções»: escolher a folha, as duas imagens lado a lado,
  o aviso do recorte corrigido à mão, «Usar a nova» grava ``piece_rescanned`` e o «Desfazer» do topo volta à folha antiga;
* o cartão de uma recusa que voltou (D, «recusa expira»): a frase «já recusaste esta peça aqui; agora tem mais peças à
  volta» no cartão do Montar.

``PPF_SHOTS`` = pasta das capturas, opcional. Sem esperas fixas: espera-se por condições."""
import copy
import os

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.encaixe import fit as F  # noqa: E402
from src.desenho import overrides as OV  # noqa: E402
from src.interface import server as S  # noqa: E402
from test_gui_novo import _open, _serve, browser  # noqa: E402,F401
from test_redigitalizar import folha_da_peca  # noqa: E402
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
	C = ids["C"]
	assert "error" not in OV.append_override(pr, C, pr.contour_px(C).reshape(-1, 2), nota="à mão")
	f = folha_da_peca(pr, C, tmp_path / "nova_c.png")
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	gui.holes_json(wait=True)
	url, server, th = _serve(gui)
	yield url, gui, ids, f
	server.should_exit = True
	th.join(10)


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_digitalizei_de_novo_e_desfazer(env, browser, vp):
	url, gui, ids, f = env
	C = ids["C"]
	sid0 = gui.pr.piece(C).scan_id
	pg, errs = _open(browser, url, *vp)
	try:
		pg.evaluate("() => openPainel(2, 2)")
		pg.wait_for_selector("#painel[data-kind='peca'] #p-mais", timeout=30_000)
		pg.evaluate("() => { document.querySelector('#p-mais').open = true; }")
		pg.click("#rd-abrir")
		pg.wait_for_selector("#rd-ficheiro", timeout=10_000)
		pg.set_input_files("#rd-ficheiro", f)
		pg.wait_for_selector("#rd-lado #rd-nova img", timeout=60_000)
		pg.wait_for_function("() => [...document.querySelectorAll('#rd-lado img')].every((i) => i.complete && i.naturalWidth > 0)", timeout=30_000)
		assert "deixa de ser usado" in pg.inner_text("#rd-manual")
		assert gui.pr.piece(C).scan_id == sid0                          # a pré-visualização não grava nada
		pg.locator("#rd-usar").scroll_into_view_if_needed()
		_shot(pg, f"redigitalizar_previsao_{vp[0]}.png")
		pg.click("#rd-usar")
		pg.wait_for_function("() => !S.pendente && !S.busy && S.undo && S.undo.tipo === 'redigitalizar'", timeout=60_000)
		p = gui.pr.piece(C)
		assert p.scan_id != sid0 and tuple(p.celula) == (2, 2) and gui.pr.model.scans[p.scan_id]["kind"] == "substituicao"
		assert not OV.has_override(gui.pr, C)
		_shot(pg, f"redigitalizar_feito_{vp[0]}.png")
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_function("() => !S.pendente && !S.busy && !(S.undo && S.undo.tipo === 'redigitalizar')", timeout=60_000)
		assert gui.pr.piece(C).scan_id == sid0 and OV.has_override(gui.pr, C)
		assert not pg.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
		assert not errs, errs
	finally:
		pg.close()


@pytest.fixture
def recusa(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	d = copy.deepcopy(gui.holes_json(wait=True))
	h = next(x for x in d["buracos"] if x["cell"] == [2, 3])
	assert h["atribuida"]
	h["recusa_expirada"] = h["atribuida"]
	gui.holes_json = lambda wait=False: d
	gui.especular = lambda body, wait_s=0.0: {"estado": "sem", "motivo": "desligado no teste"}
	url, server, th = _serve(gui)
	yield url, gui, h["atribuida"]
	server.should_exit = True
	th.join(10)


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_cartao_da_recusa_que_voltou(recusa, browser, vp):
	url, gui, pid = recusa
	pg, errs = _open(browser, url, *vp)
	try:
		card = pg.locator("#tab-montar .card")
		assert card.get_attribute("data-piece") == pid
		if vp[0] < 900 and pg.locator("#b-mais-cartao").count() and pg.locator("#b-mais-cartao").is_visible():
			pg.click("#b-mais-cartao")
		pg.wait_for_selector("#m-recusa", timeout=10_000)
		assert F.RECUSA_EXPIRA_TXT in pg.inner_text("#m-recusa")
		_shot(pg, f"recusa_voltou_{vp[0]}.png")
		assert not pg.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
		assert not errs, errs
	finally:
		pg.close()
