"""Saco no «Encaixa» (ronda 2026-12-01 tarde, F): «mesmo saco até acabar as sugestões desse saco, em todos os níveis».

Projeto sintético :func:`test_server_alta._alta_project` com o ranking dos buracos fixado no teste (o motor não interessa
aqui, só a fila): (2,3) «alta» com A do saco 1, (1,2) «a testar» com D do saco 1, (2,5) «alta» com E do saco 2. Depois de
«Encaixa» em A o cartão seguinte tem de ser D (o saco 1 ainda tem um cartão «a testar»), com e sem o cálculo
especulativo do cartão seguinte. Antes da correção a ordem dos sacos só via os níveis de cima: o saco 1, só com um cartão
«a testar», saía da ordem e o cartão seguinte era E (saco 2)."""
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

LOTES = {"A": 1, "D": 1, "E": 2}
FIXO = (("A", (2, 3), "alta"), ("D", (1, 2), "testar_2a"), ("E", (2, 5), "alta"))


def _fake(gui, ids, modelo, pr, versao):
	"""O ranking fixado sobre o estado ``pr`` (o real ou o especulativo): só os buracos ainda vazios com a peça ainda solta."""
	rows = []
	for name, cell, regra in FIXO:
		pid = ids[name]
		if pr.board[cell]["estado"] != "vazia" or pr.piece(pid).estado not in ("solta", "emparelhada"):
			continue
		h = copy.deepcopy(modelo)
		c0 = dict(h["candidatas"][0], piece=pid, lote=LOTES[name], n_no_lote=1, rank=1)
		h.update(cell=list(cell), candidatas=[c0], atribuida=pid, confianca=("alta" if regra == "alta" else "media"),
				 sugestao=(None if regra == "alta" else regra), margem=(2.0 if regra == "alta" else 1.4))
		rows.append(h)
	return {"versao": versao, "a_calcular": False, "buracos": rows, "resumo": {}, "calib": {}}


@pytest.fixture
def sacos(tmp_path, monkeypatch):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	real = gui.holes_json(wait=True)
	modelo = next(x for x in real["buracos"] if x["cell"] == [2, 3])
	gui.holes_json = lambda wait=False: _fake(gui, ids, modelo, gui.pr, gui.version())
	orig_rank = F.rank_all
	# o cálculo especulativo corre rank_all sobre a cópia em memória: devolve o ranking fixado sobre essa cópia
	monkeypatch.setattr(F, "rank_all", lambda p, **kw: {"__fixo__": p} if p is not gui.pr else orig_rank(p, **kw))
	orig_payload = gui._holes_payload
	gui._holes_payload = lambda r, key, secs: (_fake(gui, ids, modelo, r["__fixo__"], key[0]) if "__fixo__" in r
											   else orig_payload(r, key, secs))
	url, server, th = _serve(gui)
	yield url, gui, ids
	server.should_exit = True
	th.join(10)


def _seguinte_mesmo_saco(pg, gui, ids):
	card = pg.locator("#tab-montar .card")
	assert card.get_attribute("data-piece") == ids["A"]
	pg.click("#b-encaixa")
	pg.wait_for_function("() => !S.pendente && !S.busy && S.montar.versao >= 0 && !document.querySelector("
						 f"'#tab-montar .card[data-piece=\"{ids['A']}\"]')", timeout=60_000)
	assert gui.pr.board[(2, 3)]["peca_id"] == ids["A"]
	assert card.get_attribute("data-piece") == ids["D"]                  # saco 1 ainda tem o cartão «a testar»
	assert pg.evaluate("() => S.montar.saco") == 1
	assert "Saco 1" in pg.inner_text("#tab-montar .card .bag")


def test_encaixa_segue_o_mesmo_saco_sem_especulacao(sacos, browser):
	url, gui, ids = sacos
	gui.especular = lambda body, wait_s=0.0: {"estado": "sem", "motivo": "desligado no teste"}
	pg, errs = _open(browser, url)
	try:
		_seguinte_mesmo_saco(pg, gui, ids)
		assert gui.spec_stats["usadas"] == 0
		assert not errs, errs
	finally:
		pg.close()


def test_encaixa_segue_o_mesmo_saco_com_especulacao(sacos, browser):
	url, gui, ids = sacos
	pg, errs = _open(browser, url)
	try:
		pg.wait_for_function("() => Object.values(S.espec).filter((e) => e.montar).length === 2", timeout=60_000)
		# a fila calculada em fundo para «Encaixa» já diz o saco 1 e a peça D
		assert pg.evaluate(f"() => Object.entries(S.espec).some(([k, e]) => k.includes('confirmar') && e.montar.saco === 1)")
		_seguinte_mesmo_saco(pg, gui, ids)
		assert not errs, errs
	finally:
		pg.close()
