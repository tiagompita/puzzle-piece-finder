"""Validação dos recortes (2026-12-10): ``src/validacao_recortes.py`` e ``/api/validacao_recortes*`` sobre o tabuleiro
sintético de ``tests/test_server_grupos.py``: a amostra escolhe peças colocadas sem contorno manual, as respostas
guardam-se só a acrescentar com ``inversa``, a imagem só para peças da amostra, valores inválidos 400, nada no log."""
import os
import sys

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from test_server_grupos import _env  # noqa: E402

from src import validacao_recortes as VR  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "diagnostico", "juntas"))
from indice import sha_indice  # noqa: E402


@pytest.fixture
def env(tmp_path):
	gui, cl, ids = _env(tmp_path)
	return gui, cl, ids


def test_sem_amostra_e_gerar(env):
	gui, cl, ids = env
	assert cl.get("/api/validacao_recortes").json() == {"amostra": False}
	d = VR.gerar_amostra(gui.pr, n=5)
	colocadas = {pid for pid, p in gui.pr.pieces.items() if p.estado == "colocada"}
	assert d["pecas"] and {x["pid"] for x in d["pecas"]} <= colocadas
	assert all(x["dificuldade"] >= y["dificuldade"] for x, y in zip(d["pecas"], d["pecas"][1:]))   # mais difíceis primeiro
	e = cl.get("/api/validacao_recortes").json()
	assert e["amostra"] and e["progresso"]["n"] == len(d["pecas"]) and e["progresso"]["feitas"] == 0


def test_responder_inversa_imagem_e_nada_no_log(env):
	gui, cl, ids = env
	d = VR.gerar_amostra(gui.pr, n=5)
	pid = d["pecas"][0]["pid"]
	antes = sha_indice(gui.pr.path)
	seq0 = gui.seq
	r = cl.post("/api/validacao_recortes/responder", json={"pid": pid, "resposta": "mal"})
	assert r.status_code == 200, r.text
	j = r.json()
	assert j["anterior"] is None and j["inversa"]["body"] == {"pid": pid, "resposta": None}
	assert "validacao_changed" in [n for _, n, _ in gui.events_after(seq0)]
	j2 = cl.post("/api/validacao_recortes/responder", json={"pid": pid, "resposta": "bem"}).json()
	assert j2["inversa"]["body"]["resposta"] == "mal"
	assert cl.post(j2["inversa"]["url"], json=j2["inversa"]["body"]).status_code == 200     # o desfazer
	e = cl.get("/api/validacao_recortes").json()
	assert e["itens"][0]["resposta"] == "mal" and e["progresso"]["mal"] == 1
	im = cl.get(f"/api/validacao_recortes/img/{pid}.jpg")
	assert im.status_code == 200 and im.content[:2] == b"\xff\xd8"
	fora = [p for p in gui.pr.pieces if p not in {x["pid"] for x in d["pecas"]}][0]
	assert cl.get(f"/api/validacao_recortes/img/{fora}.jpg").status_code == 404
	assert sha_indice(gui.pr.path) == antes                                           # log e índice iguais


@pytest.mark.parametrize("body", [{"pid": "P9999", "resposta": "bem"}, {"resposta": "bem"}, {"pid": None}])
def test_invalidos_400(env, body):
	gui, cl, ids = env
	d = VR.gerar_amostra(gui.pr, n=5)
	if body.get("pid") is None and "pid" in body:
		body = {"pid": d["pecas"][0]["pid"], "resposta": "otimo"}
	assert cl.post("/api/validacao_recortes/responder", json=body).status_code == 400
