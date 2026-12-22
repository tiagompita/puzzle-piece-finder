"""F3 (2026-11-29): ``GET /api/pecas`` (ecrã «Peças»), ``proximo_saco`` em ``GET /api/import_queue`` e o par
``discard`` / ``undiscard`` de ``POST /api/confirm`` (o «Desfazer» do «Descartar»), sobre o projeto sintético de
``tests/test_server_grupos.py`` (A colocada, W solta, X no grupo G1, Y e Z no grupo G2; saco 4)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from src.interface import server as S  # noqa: E402
from src.projeto.state import Project, _replay_model, read_log  # noqa: E402
from test_server_grupos import _board_project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	from src.encaixe.query import run_query
	pr, ids = _board_project(tmp_path)
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=True)
	yield gui, TestClient(S.create_app(gui)), ids
	gui.stop()


def test_api_pecas(env):
	gui, cl, ids = env
	r = cl.get("/api/pecas")
	assert r.status_code == 200
	d = r.json()
	assert [b["id"] for b in d["blocos"]] == ["saco-4"]
	f = {t["id"]: t["filtro"] for t in d["blocos"][0]["pecas"]}
	assert f[ids["A"]] == "tabuleiro"
	assert f[ids["X"]] == f[ids["Y"]] == f[ids["Z"]] == "grupo"
	assert f[ids["W"]] in ("espera", "buscar")
	assert d["contagens"]["todas"] == 5
	assert [t["n"] for t in d["blocos"][0]["pecas"]] == [1, 2, 3, 4, 5]


def test_proximo_saco_conta_a_fila(env):
	gui, cl, ids = env
	assert cl.get("/api/import_queue").json()["proximo_saco"] == 5          # saco 4 no projeto
	with gui._qcond:                       # o trabalhador não o pode começar enquanto o bloqueio (reentrante) é nosso
		gui.iq.add(9, [], [])
		assert gui.proximo_saco() == 10


def test_descartar_e_desfazer_pela_api(env):
	gui, cl, ids = env
	w = ids["W"]
	pr = gui.pr

	def estado():
		m = _replay_model(read_log(pr.log_path), pr.profile)
		return m.board, m.pieces_state(), dict(m.falsos_alarmes)
	antes = estado()
	r = cl.post("/api/confirm", json={"acao": "discard", "piece": w, "reason": "teste"})
	assert r.status_code == 200 and r.json().get("ok"), r.json()
	assert pr.piece(w).estado == "descartada"
	d = cl.get("/api/pecas").json()
	assert {t["id"]: t["filtro"] for t in d["blocos"][0]["pecas"]}[w] == "descartada"
	r = cl.post("/api/confirm", json={"acao": "undiscard", "piece": w})
	assert r.status_code == 200 and r.json().get("ok"), r.json()
	assert [e["action"] for e in r.json()["escritos"]][0] == "piece_undiscarded"
	assert estado() == antes
	assert Project.open(pr.path).check_invariants(disk=True) == []
	# só uma descartada se pode «desfazer»
	r = cl.post("/api/confirm", json={"acao": "undiscard", "piece": w})
	assert "error" in r.json()


def test_peca_traz_os_reports_abertos(env):
	gui, cl, ids = env
	d = cl.get(f"/api/pieces/{ids['W']}").json()
	assert d["reports_abertos"] == []
