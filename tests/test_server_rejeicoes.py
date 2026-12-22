"""Diagnóstico › Rejeições e acertos (F5 parte 2, 2026-11-30): ``GET /api/rejeicoes`` (:func:`src.interface.diagnostico.rejeicoes`,
só leitura, cache pela versão do log), «Anular» = ``acao: undo_reject`` com a inversa ``redo_reject``, que volta a
gravar a rejeição original (mesmo tipo de evento e a mesma meta); ``undone_decisions`` deixa de contar a anulada."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import diagnostico as DG  # noqa: E402
from src.interface import server as S  # noqa: E402
from src.projeto.state import Project, replay, undone_decisions  # noqa: E402
from test_query import _project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	from src.encaixe.query import run_query
	pr, placed, tw, dec = _project(tmp_path)
	# uma rejeição do molde do buraco com meta (o que «Não encaixa» grava), antes do servidor
	pr.hole_reject(dec, (2, 2), meta={"rank": 2, "custo": 1.25, "margem": 1.1, "confianca": "media", "m": 1,
									 "fit_version": "teste"})
	pr.save()
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	yield gui, TestClient(S.create_app(gui)), pr.path, tw, dec
	gui.stop()


def _rej(cl):
	r = cl.get("/api/rejeicoes")
	assert r.status_code == 200, r.text
	return r.json()["rejeicoes"]


def test_lista_anular_e_repor(env):
	gui, cl, path, tw, dec = env
	rs = _rej(cl)
	assert [(x["piece"], x["cell"], x["origin"], x["acao"]) for x in rs] == [(dec, [2, 2], "buraco", "hole_rejected")]
	assert rs[0]["meta"]["rank"] == 2 and rs[0]["meta"]["confianca"] == "media" and rs[0]["t"] and rs[0]["lote"] == 3
	# «Não é esta» da gémea + «Porquê?»: entra na lista com o motivo, mais recente primeiro
	r = cl.post("/api/confirm", json={"acao": "reject", "piece": tw})
	assert r.status_code == 200, r.text
	t_rej = next(x["t"] for x in _rej(cl) if x["piece"] == tw)
	r = cl.post("/api/confirm", json={"acao": "reject_reason", "motivo": "imagem",
									  "rejeicoes": [{"piece": tw, "cell": [3, 4], "origin": "gemeo", "t": t_rej}]})
	assert r.status_code == 200, r.text
	rs = _rej(cl)
	assert [x["piece"] for x in rs] == [tw, dec] and rs[0]["motivo"] == "imagem" and rs[0]["acao"] == "twin_rejected"
	# «Anular» a do buraco; o desfazer volta a gravá-la igual
	one = {"piece": dec, "cell": [2, 2], "origin": "buraco"}
	r = cl.post("/api/confirm", json={"acao": "undo_reject", "rejeicoes": [one]})
	assert r.status_code == 200, r.text
	inv = r.json()["inversa"]
	assert inv["body"]["acao"] == "redo_reject" and inv["body"]["rejeicoes"] == [one]
	assert [x["piece"] for x in _rej(cl)] == [tw]
	pr = Project.open(path)
	evs = pr.events()
	und = undone_decisions(evs)
	k_old = next(i for i, e in enumerate(evs) if e.get("action") == "hole_rejected")
	assert k_old in und
	r = cl.post(inv["url"], json=inv["body"])
	assert r.status_code == 200, r.text
	assert r.json()["inversa"]["body"]["acao"] == "undo_reject"
	rs = _rej(cl)
	assert [x["piece"] for x in rs] == [dec, tw]                         # reposta agora: a mais recente
	back = next(x for x in rs if x["piece"] == dec)
	assert back["meta"] == {"rank": 2, "custo": 1.25, "margem": 1.1, "confianca": "media", "m": 1, "fit_version": "teste"}
	pr = Project.open(path)
	assert (dec, (2, 2), "buraco") in pr.model.rejections
	rb, rp = replay(pr.log_path, pr.profile)
	assert rb == pr.board and rp == pr.model.pieces_state()
	assert pr.check_invariants(disk=True) == []
	# repor uma rejeição que já está em vigor é um erro (nada gravado)
	n0 = len(pr.events())
	r = cl.post("/api/confirm", json={"acao": "redo_reject", "rejeicoes": [one]})
	assert r.status_code == 400 and "já tem" in r.json()["error"]
	assert len(Project.open(path).events()) == n0


def test_cache_pela_versao(env):
	gui, cl, path, tw, dec = env
	a = gui.rejeicoes_json()
	assert gui.rejeicoes_json()["rejeicoes"] is a["rejeicoes"]           # mesma versão: a mesma lista
	cl.post("/api/confirm", json={"acao": "reject", "piece": tw})
	b = gui.rejeicoes_json()
	assert b["versao"] != a["versao"] and b["n"] == 2


def test_rejeicoes_puro():
	class P:
		lote, n_no_lote = 7, 3
	evs = [{"t": "2026-11-01T10:00:00", "action": "hole_rejected", "piece": "P1", "cell": [1, 2], "origin": "buraco", "rank": 1},
		   {"t": "2026-11-01T10:00:05", "action": "rejection_noted", "piece": "P1", "cell": [1, 2], "origin": "buraco",
			"motivo": "forma", "ref_t": "2026-11-01T10:00:00"},
		   {"t": "2026-11-02T10:00:00", "action": "twin_rejected", "piece": "P2", "cell": [4, 4], "origin": "gemeo"}]
	out = DG.rejeicoes(evs, {("P1", (1, 2), "buraco"), ("P2", (4, 4), "gemeo")}, {"P1": P(), "P2": P()})
	assert [x["piece"] for x in out] == ["P2", "P1"]
	assert out[1]["motivo"] == "forma" and out[1]["meta"] == {"rank": 1} and out[0]["motivo"] is None
	assert DG.rejection_event(evs, "P2", (4, 4), "gemeo")["t"] == "2026-11-02T10:00:00"
	assert DG.rejection_event(evs, "P2", (4, 4), "buraco") is None
