"""«Testar encaixes» (2026-11-28): conjuntos fixos, respostas no log com origem ``teste``, estado, desfazer, mudar a
resposta e relatório (:mod:`src.interface.testes`, ações ``teste_*`` de ``POST /api/confirm``, ``GET /api/testes``).

Projeto sintético de :func:`test_consistency._row_project` (C (2,2), A (2,3), B (2,4) colocadas); A é tirada, por isso
(2,3) é um buraco com duas vizinhas e A a única solta. O conjunto tem (2,3) e (1,3) (este sem vizinha: congela com aviso),
ambos com A como candidata.
"""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.encaixe import fit
from src.interface import montar, server as S, testes as TS  # noqa: E402
from src.projeto.state import Project, replay  # noqa: E402
from test_consistency import _row_project  # noqa: E402


def _dados(tmp_path, a):
	d = {"seed": 1, "buracos": [
		{"cell": [2, 3], "m": 2, "d1": 0.5, "margin": 1.2, "confidence": "media", "top": [{"rank": 1, "id": a}]},
		{"cell": [1, 3], "m": 1, "d1": 0.7, "margin": 1.6, "confidence": "media", "top": [{"rank": 1, "id": a}]}]}
	fp = tmp_path / "dados.json"
	fp.write_text(json.dumps(d), encoding="utf-8")
	return str(fp)


@pytest.fixture
def env(tmp_path):
	pr, ids = _row_project(tmp_path)
	pr.unplace(ids["A"])
	pr.save()
	r = TS.congelar(pr, "t1", _dados(tmp_path, ids["A"]), nome="Teste", p_topk=0.9)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	return gui, TestClient(S.create_app(gui)), pr, ids, r


def _events(path, action):
	with open(os.path.join(path, "log.jsonl"), encoding="utf-8") as f:
		return [e for e in map(json.loads, f) if e["action"] == action]


def _ok(path):
	pr = Project.open(path)
	assert pr.check_invariants(disk=True) == []
	rb, _ = replay(pr.log_path, pr.profile)
	assert rb == pr.board
	return pr


def _st(path, sid="t1"):
	pr = Project.open(path)
	return TS.estado(pr, TS.get_set(pr, sid))


def _post(client, body):
	r = client.post("/api/confirm", json=body)
	assert r.status_code == 200, r.text
	return r.json()


def test_congelar_e_estado_inicial(env):
	gui, client, pr, ids, r = env
	s = r["conjunto"]
	assert [L["cell"] for L in s["lugares"]] == [[2, 3], [1, 3]]
	L0 = s["lugares"][0]
	assert L0["candidatas"][0]["piece"] == ids["A"] and L0["candidatas"][0]["theta_deg"] is not None
	assert {v["dir"] for v in L0["vizinhas"]} == {"E", "W"}
	assert any("(1, 3)" in w for w in r["avisos"])            # sem vizinha: fica no conjunto, com aviso
	with pytest.raises(ValueError):
		TS.congelar(pr, "t1", s["fonte"], nome="outra vez")
	st = _st(pr.path)
	assert st["testados"] == 0 and st["total"] == 2
	assert st["ir_buscar"] == [{"grupo": "saco:1", "saco": 1, "texto": "Saco 1", "pecas": [{"piece": ids["A"], "n": 2}]}]
	d = client.get("/api/testes").json()
	c = d["conjuntos"][0]
	assert c["id"] == "t1" and c["lugares"][0]["candidatas"][0]["img"].startswith(f"/api/pieces/{ids['A']}.png")
	assert c["lugares"][0]["arte"] == "/api/cell/2/3/zoom.jpg?side=art&dpi=150"


def test_nao_encaixa_so_exclui_deste_lugar_e_nao_conta_nas_sugestoes(env):
	gui, client, pr, ids, _ = env
	a = ids["A"]
	alta0 = fit.alta_counter(Project.open(pr.path))
	out = _post(client, {"acao": "teste_nao", "conjunto": "t1", "cell": [2, 3], "piece": a})
	ev = _events(pr.path, "hole_rejected")[-1]
	assert ev["origin"] == "teste" and ev["conjunto"] == "t1" and ev["rank"] == 1 and ev["fonte_viz"] == "lote"
	assert out["inversa"]["body"]["acao"] == "undo_reject"
	p1 = _ok(pr.path)
	assert fit._rejected_for(p1) == {(2, 3): {a}}               # só este lugar
	assert fit.alta_counter(p1) == alta0                        # o contador das sugestões «alta» não muda
	assert montar.track_record(p1.events(), p1.profile) == {}
	assert fit._hole_events(p1) == []                           # o relatório do molde (M11) só lê origem buraco
	st = _st(pr.path)
	assert st["lugares"][0]["resolvido"] == "nenhuma" and st["lugares"][0]["candidatas"][0]["resposta"] == "nao"
	assert st["lugares"][1]["resolvido"] is None                # o outro lugar com a mesma peça continua aberto
	assert st["testados"] == 1
	# repetir a mesma resposta é recusado (usa «Mudar resposta»)
	assert client.post("/api/confirm", json={"acao": "teste_nao", "conjunto": "t1", "cell": [2, 3], "piece": a}).status_code == 400
	# desfazer
	_post(client, out["inversa"]["body"])
	_ok(pr.path)
	assert _st(pr.path)["testados"] == 0


def test_encaixa_coloca_e_desfaz(env):
	gui, client, pr, ids, _ = env
	a = ids["A"]
	before = Project.open(pr.path).model.pieces_state()
	out = _post(client, {"acao": "teste_encaixa", "conjunto": "t1", "cell": [2, 3], "piece": a})
	p1 = _ok(pr.path)
	assert p1.piece(a).estado == "colocada" and tuple(p1.piece(a).celula) == (2, 3)
	assert _events(pr.path, "placed")[-1]["origin"] == "teste"
	assert _events(pr.path, "hole_confirmed")[-1]["origin"] == "teste"
	assert not _events(pr.path, "twin_confirmed")
	st = _st(pr.path)
	assert st["lugares"][0]["resolvido"] == "encaixa"
	assert st["lugares"][1]["candidatas"][0]["indisponivel"] == "já está colocada noutro lugar"
	assert st["lugares"][1]["resolvido"] == "sem_candidatas" and st["ir_buscar"] == []
	rel = TS.relatorio(p1)
	assert rel["total"]["posicoes"]["1"] == 1 and rel["total"]["pi_cru"] == 1.0 and rel["total"]["nenhuma"] == 0
	assert rel["por_zona"] and "lugares" not in rel
	assert "1 respondidos" in TS.format_relatorio(rel)
	_post(client, out["inversa"]["body"])                     # «Desfazer»: unplace desfaz
	p2 = _ok(pr.path)
	assert p2.piece(a).estado == "solta" and p2.model.pieces_state() == before
	assert _st(pr.path)["testados"] == 0
	assert TS.relatorio(p2)["total"]["respondidos"] == 0       # a resposta desfeita não conta


def test_mudar_resposta(env):
	gui, client, pr, ids, _ = env
	a = ids["A"]
	_post(client, {"acao": "teste_nao", "conjunto": "t1", "cell": [2, 3], "piece": a})
	out = _post(client, {"acao": "teste_mudar", "conjunto": "t1", "cell": [2, 3], "piece": a, "para": "encaixa"})
	p1 = _ok(pr.path)
	assert p1.piece(a).estado == "colocada"
	assert _st(pr.path)["lugares"][0]["candidatas"][0]["resposta"] == "encaixa"
	assert out["inversa"]["body"] == {"acao": "teste_mudar", "conjunto": "t1", "cell": [2, 3], "piece": a, "para": "nao"}
	_post(client, out["inversa"]["body"])                     # desfazer a mudança: volta a «Não encaixa»
	p2 = _ok(pr.path)
	assert p2.piece(a).estado == "solta"
	assert _st(pr.path)["lugares"][0]["candidatas"][0]["resposta"] == "nao"
	_post(client, {"acao": "teste_mudar", "conjunto": "t1", "cell": [2, 3], "piece": a, "para": None})
	assert _st(pr.path)["lugares"][0]["candidatas"][0]["resposta"] is None
	assert client.post("/api/confirm", json={"acao": "teste_mudar", "conjunto": "t1", "cell": [2, 3], "piece": a,
										   "para": None}).status_code == 400


def test_nenhuma_e_relatorio(env):
	gui, client, pr, ids, _ = env
	a = ids["A"]
	out = _post(client, {"acao": "teste_nenhuma", "conjunto": "t1", "cell": [2, 3], "pieces": [a]})
	ev = _events(pr.path, "hole_rejected")[-1]
	assert ev["nenhuma"] is True and ev["origin"] == "teste"
	assert _st(pr.path)["lugares"][0]["resolvido"] == "nenhuma"
	rel = TS.relatorio(Project.open(pr.path))
	assert rel["total"]["respondidos"] == 1 and rel["total"]["nenhuma"] == 1 and rel["total"]["pi_cru"] == 0.0
	_post(client, out["inversa"]["body"])
	assert _st(pr.path)["lugares"][0]["resolvido"] is None


def test_recusas(env, tmp_path):
	gui, client, pr, ids, _ = env
	a = ids["A"]
	bad = [{"acao": "teste_nao", "conjunto": "nao_existe", "cell": [2, 3], "piece": a},
		   {"acao": "teste_nao", "conjunto": "t1", "cell": [4, 6], "piece": a},
		   {"acao": "teste_nao", "conjunto": "t1", "cell": [2, 3], "piece": ids["B"]},
		   {"acao": "teste_mudar", "conjunto": "t1", "cell": [2, 3], "piece": a, "para": "talvez"}]
	for b in bad:
		assert client.post("/api/confirm", json=b).status_code == 400, b
	p = Project.open(pr.path)
	TS.definir_regra(p, "r1", nome="regra", zona="ceu", m=1)
	assert TS.get_set(p, "r1")["ativo"] is False and TS.get_set(p, "r1")["lugares"] == []
	assert client.post("/api/confirm", json={"acao": "teste_nao", "conjunto": "r1", "cell": [2, 3], "piece": a}).status_code == 400
	assert {"id": "r1", "nome": "regra", "ativo": False} in client.get("/api/testes").json()["conjuntos"]
	assert not _events(pr.path, "hole_rejected")


def test_indisponivel_segundo_scan_e_folha_do_legado(env):
	gui, client, pr, ids, _ = env
	p = Project.open(pr.path)
	p.mark_same_as(ids["A"], ids["B"])
	p.save()
	st = _st(pr.path)
	c = st["lugares"][0]["candidatas"][0]
	assert c["indisponivel"] == "é a mesma peça que outra já digitalizada" and st["ir_buscar"] == []
	assert client.post("/api/confirm", json={"acao": "teste_nenhuma", "conjunto": "t1", "cell": [2, 3],
										   "pieces": [ids["A"]]}).status_code == 400
	# sem saco: onde encontrar em palavras de mesa
	p.pieces[ids["B"]].lote = None
	w = TS.onde_encontrar(p, ids["B"])
	assert w["saco"] is None and w["texto"].startswith("Folha do legado «") and w["grupo"].startswith("folha:")


def test_cli_listar_e_relatorio(env, capsys):
	gui, client, pr, ids, _ = env
	assert TS.main(["--project", pr.path, "--listar"]) == 0
	assert TS.main(["--project", pr.path, "--relatorio"]) == 0
	out = capsys.readouterr().out
	assert "t1 [ativo] Teste: 0 de 2 testados" in out and "total: sem respostas" in out
