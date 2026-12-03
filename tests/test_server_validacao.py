"""Validação das juntas no servidor (ronda 2026-12-03): ``/api/validacao_juntas*`` sobre o tabuleiro sintético de
``tests/test_server_grupos.py`` com uma amostra e imagens falsas.

GET (amostra, respostas, progresso, aviso de peça que mudou de lugar), imagens só da amostra (nunca um caminho livre),
POST com ``inversa`` (o desfazer volta ao valor anterior), valores inválidos -> 400, SSE ``validacao_changed`` e
nenhuma escrita no log nem no índice.
"""
import json
import os

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from test_server_grupos import _env  # noqa: E402

from src import validacao as VA  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
import sys  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "diagnostico", "juntas"))
from indice import sha_indice  # noqa: E402


def _amostra(pr, pid_a, cel_a):
	am = {"formato": 1, "itens": [{"item": "i01", "ordem": 1, "pid": pid_a, "rep_de": None},
								  {"item": "i02", "ordem": 2, "pid": "P9999", "rep_de": None},
								  {"item": "i03", "ordem": 3, "pid": pid_a, "rep_de": "i01"}],
		  "pecas": {pid_a: {"celula": list(cel_a), "classe": "clara", "estrato": "claras"},
					"P9999": {"celula": [1, 1], "classe": "verde", "estrato": "verdes"}}}
	os.makedirs(os.path.join(VA.pasta(pr), "img", pid_a), exist_ok=True)
	with open(VA.amostra_path(pr), "w", encoding="utf-8") as f:
		json.dump(am, f)
	for v in VA.VARIANTES_IMG:
		with open(os.path.join(VA.pasta(pr), "img", pid_a, f"{v}.jpg"), "wb") as f:
			f.write(b"\xff\xd8falso-" + v.encode())
	return am


@pytest.fixture
def env(tmp_path):
	gui, cl, ids = _env(tmp_path)
	pr = gui.pr
	cel = tuple(pr.piece(ids["A"]).celula)
	_amostra(pr, ids["A"], cel)
	return gui, cl, ids


def test_get_amostra_progresso_e_aviso(env):
	gui, cl, ids = env
	d = cl.get("/api/validacao_juntas").json()
	assert d["amostra"] is True and [x["item"] for x in d["itens"]] == ["i01", "i02", "i03"]
	assert d["itens"][0]["aviso"] is None
	assert d["itens"][1]["aviso"]                        # P9999 não existe: a imagem é de antes
	assert d["progresso"]["primeira_sem_resposta"] == "i01" and d["progresso"]["completos"] == 0


def test_imagens_so_da_amostra(env):
	gui, cl, ids = env
	r = cl.get(f"/api/validacao_juntas/img/{ids['A']}/A_linha.jpg")
	assert r.status_code == 200 and r.content.endswith(b"A_linha") and r.headers["content-type"] == "image/jpeg"
	assert cl.get(f"/api/validacao_juntas/img/{ids['A']}/outra.jpg").status_code == 404
	assert cl.get("/api/validacao_juntas/img/P0000/A.jpg").status_code == 404
	assert cl.get("/api/validacao_juntas/img/..%2F..%2Flog/A.jpg").status_code == 404


def test_responder_inversa_sse_e_nada_no_log(env):
	gui, cl, ids = env
	antes = sha_indice(gui.pr.path)
	seq0 = gui.seq
	r = cl.post("/api/validacao_juntas/responder", json={"item": "i01", "versao": "A", "resposta": "corta"})
	assert r.status_code == 200, r.text
	j = r.json()
	assert j["anterior"] is None and j["inversa"]["body"] == {"item": "i01", "versao": "A", "resposta": None}
	assert "validacao_changed" in [n for _, n, _ in gui.events_after(seq0)]
	j2 = cl.post("/api/validacao_juntas/responder", json={"item": "i01", "versao": "A", "resposta": "recorte_certo"}).json()
	assert j2["inversa"]["body"]["resposta"] == "corta"
	# o desfazer: o pedido inverso
	inv = j2["inversa"]
	assert cl.post(inv["url"], json=inv["body"]).status_code == 200
	d = cl.get("/api/validacao_juntas").json()
	assert d["itens"][0]["A"] == "corta"
	n = cl.post("/api/validacao_juntas/responder", json={"item": "i01", "versao": "nota", "nota": "sombra em cima"}).json()
	assert n["inversa"]["body"] == {"item": "i01", "versao": "nota", "nota": None}
	assert cl.get("/api/validacao_juntas").json()["itens"][0]["nota"] == "sombra em cima"
	depois = sha_indice(gui.pr.path)
	assert depois == antes                                 # log e índice iguais por sha


@pytest.mark.parametrize("body", [
	{"item": "i01", "versao": "A", "resposta": "bom"},
	{"item": "i01", "versao": "B", "resposta": "fundo"},
	{"item": "i77", "versao": "A", "resposta": "corta"},
	{"item": "i01", "versao": "nota", "nota": "z" * 501},
	{"versao": "A", "resposta": "corta"},
])
def test_valores_invalidos_400(env, body):
	gui, cl, ids = env
	r = cl.post("/api/validacao_juntas/responder", json=body)
	assert r.status_code == 400 and "error" in r.json()
	assert not os.path.exists(VA.ficheiro(gui.pr))


def test_sem_amostra(tmp_path):
	gui, cl, ids = _env(tmp_path)
	assert cl.get("/api/validacao_juntas").json()["amostra"] is False
	assert cl.get(f"/api/validacao_juntas/img/{ids['A']}/A.jpg").status_code == 404
