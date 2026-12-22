"""Fechar / abrir / editar um report não deita fora o ranking dos buracos (2026-12-15).

Os eventos de report são informativos: nada do que ``fit.rank_all`` lê muda. Antes, a versão do log mudava e o servidor
recalculava as sugestões (10–15 s no projeto real, «A atualizar sugestões…»). Uma escrita a sério continua a recalcular."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import pytest  # noqa: E402

from src.interface import server as S  # noqa: E402
from test_server_alta import _alta_project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=False)
	gui.holes_json(wait=True)
	yield gui, pr, ids
	gui.stop()


def test_report_nao_recalcula_as_sugestoes(env):
	gui, pr, ids = env
	h0 = gui.holes_json()
	v0 = gui.version()
	rep = gui.add_report({"tipo": "outro", "texto": "teste", "piece": ids["A"]})
	assert "error" not in rep
	for acao in ("close", "reopen", "close"):
		r = gui.set_report_state(rep["id"], acao, "nota")
		assert "error" not in r, r
	assert gui.version() > v0                       # o log cresceu
	h1 = gui.holes_json()                           # sem esperar: a cache serve
	assert not h1.get("a_calcular")
	assert h1 is h0                                 # o mesmo ranking, não recalculado
	assert gui.montar_json()["a_preparar"]["buracos"] is False


def test_igual_ao_recalculo_completo(env):
	gui, pr, ids = env
	rep = gui.add_report({"tipo": "outro", "texto": "x", "piece": ids["A"]})
	gui.set_report_state(rep["id"], "close", "")
	h1 = gui.holes_json()
	gui._holes = None
	gui._holes_alias = {}
	h2 = gui.holes_json(wait=True)
	strip = lambda h: [{k: v for k, v in b.items()} for b in h["buracos"]]  # noqa: E731
	assert strip(h1) == strip(h2)


def test_escrita_a_serio_continua_a_recalcular(env):
	gui, pr, ids = env
	from fastapi.testclient import TestClient
	client = TestClient(S.create_app(gui))
	rep = gui.add_report({"tipo": "outro", "texto": "x", "piece": ids["A"]})
	h0 = gui.holes_json()
	h = next(x for x in h0["buracos"] if x["cell"] == [2, 3])
	r = client.post("/api/holes/2/3/rejeitar", json={"piece": h["candidatas"][0]["piece"]})
	assert r.status_code == 200, r.text
	assert gui._holes_key() == (gui.version(), id(gui.pr))      # uma rejeição não é informativa: sem alias
	assert gui.holes_json(wait=True) is not h0
	assert rep["id"]
