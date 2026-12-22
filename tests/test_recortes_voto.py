"""Votação dos recortes (2026-12-14): ``src/interface/recortes_voto.py`` e ``/api/recortes_voto*`` sobre o tabuleiro sintético de
``tests/test_server_grupos.py``: os níveis são variações do bloco ``desenho`` do perfil (o perfil não muda), níveis com
o mesmo desenho juntam-se, a ordem é baralhada mas fixa, os votos guardam-se só a acrescentar com ``inversa``, uma peça
reportada passa para a frente, valores inválidos 400, nada no log."""
import copy
import os
import sys

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from test_server_grupos import _env  # noqa: E402

from src.interface import recortes_voto as RV  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "diagnostico", "juntas"))
from indice import sha_indice  # noqa: E402

DESENHO = {"sem_sombra": True, "corte_mm": [1.0, -1.0], "corte_extra_mm": [[0.4, -0.9]]}


@pytest.fixture
def env(tmp_path):
	gui, cl, ids = _env(tmp_path)
	RV.forget()
	return gui, cl, ids


def _ligar(gui):
	cal = dict(gui.pr.profile.calibration or {})
	cal["desenho"] = dict(DESENHO)
	gui.pr.profile.calibration = cal


def test_sem_corte_tracado_nao_ha_ronda(env):
	gui, cl, ids = env
	cal = dict(gui.pr.profile.calibration or {})
	cal.pop("desenho", None)
	gui.pr.profile.calibration = cal
	assert cl.get("/api/recortes_voto").json() == {"amostra": False, "motivo": "sem_corte"}


def test_niveis_sao_variacoes_do_desenho_e_o_perfil_nao_muda(env):
	gui, cl, ids = env
	_ligar(gui)
	antes = copy.deepcopy(gui.pr.profile.calibration)
	assert RV.desenho_de(gui.pr, "sombra")["sem_sombra"] is False
	assert "corte_extra_mm" not in RV.desenho_de(gui.pr, "leve")
	assert "corte_cor" not in RV.desenho_de(gui.pr, "hoje")
	assert RV.desenho_de(gui.pr, "curvas")["corte_cor"] == "formas" and RV.desenho_de(gui.pr, "tudo")["corte_cor"] == "tudo"
	e = cl.get("/api/recortes_voto").json()                       # a amostra cria-se sozinha
	assert e["amostra"] and e["progresso"]["n"] >= 2 and e["progresso"]["feitas"] == 0
	pid = e["itens"][0]["pid"]
	ops = RV.opcoes(gui.pr, pid)
	assert 2 <= len(ops) <= len(RV.NIVEIS)
	assert sorted(nv for o in ops for nv in o["niveis"]) == sorted(RV.NIVEIS)      # cada nível numa só opção
	assert [o["letra"] for o in ops] == list(RV.LETRAS[:len(ops)])
	com, sem = (next(o for o in ops if nv in o["niveis"]) for nv in ("sombra", "hoje"))
	assert (com["rgba"][..., 3] > 127).sum() > (sem["rgba"][..., 3] > 127).sum()    # o corte tira a faixa da sombra
	RV.forget()
	assert [o["niveis"] for o in RV.opcoes(gui.pr, pid)] == [o["niveis"] for o in ops]      # ordem fixa
	assert gui.pr.profile.calibration == antes


def test_votar_inversa_imagem_resumo_e_nada_no_log(env):
	gui, cl, ids = env
	_ligar(gui)
	e = cl.get("/api/recortes_voto").json()
	pid = e["itens"][0]["pid"]
	antes = sha_indice(gui.pr.path)
	p = cl.get(f"/api/recortes_voto/{pid}").json()
	assert p["voto"] is None and len(p["opcoes"]) >= 2 and "niveis" not in p      # às cegas: só letras
	im = cl.get(f"/api/recortes_voto/img/{pid}/{p['opcoes'][0]}.jpg")
	assert im.status_code == 200 and im.content[:2] == b"\xff\xd8"
	assert cl.get(f"/api/recortes_voto/img/{pid}/Z.jpg").status_code == 404
	seq0 = gui.seq
	r = cl.post("/api/recortes_voto/votar", json={"pid": pid, "voto": p["opcoes"][1]})
	assert r.status_code == 200, r.text
	j = r.json()
	ops = RV.opcoes(gui.pr, pid)
	assert j["voto"] == ops[1]["niveis"][0] and j["anterior"] is None and j["inversa"]["body"] == {"pid": pid, "voto": None}
	assert "validacao_changed" in [n for _, n, _ in gui.events_after(seq0)]
	assert cl.get(f"/api/recortes_voto/{pid}").json()["voto"] == p["opcoes"][1]
	res = cl.get("/api/recortes_voto").json()
	assert res["progresso"]["feitas"] == 1 and res["resumo"]["n"] == 1
	for nv in RV.NIVEIS:
		assert res["resumo"]["niveis"][nv] == {"votos": int(nv in ops[1]["niveis"]), "mostrado": 1}
	j2 = cl.post("/api/recortes_voto/votar", json={"pid": pid, "voto": "nenhum"}).json()
	assert j2["anterior"] == j["voto"] and cl.get("/api/recortes_voto").json()["resumo"]["nenhum"] == 1
	assert cl.post(j2["inversa"]["url"], json=j2["inversa"]["body"]).status_code == 200      # o desfazer repõe o voto
	assert RV.votos(gui.pr)[pid]["voto"] == j["voto"]
	assert cl.post(j["inversa"]["url"], json=j["inversa"]["body"]).status_code == 200
	assert pid not in RV.votos(gui.pr)
	assert sha_indice(gui.pr.path) == antes                                           # log e índice iguais


def test_peca_reportada_passa_para_a_frente(env):
	gui, cl, ids = env
	_ligar(gui)
	e = cl.get("/api/recortes_voto").json()
	ultimo = e["itens"][-1]["pid"]
	r = cl.post("/api/report", json={"tipo": "mal_lida", "texto": "cor comida", "piece": ultimo})
	assert r.status_code == 200, r.text
	e2 = cl.get("/api/recortes_voto").json()
	assert e2["itens"][0]["pid"] == ultimo and e2["itens"][0]["reportada"] is True
	assert [it["pid"] for it in e2["itens"]].count(ultimo) == 1


@pytest.mark.parametrize("body", [{"pid": "P9999", "voto": "A"}, {"voto": "A"}, {"pid": "?", "voto": "Z"}, {"pid": "?", "voto": 3}])
def test_invalidos_400(env, body):
	gui, cl, ids = env
	_ligar(gui)
	e = cl.get("/api/recortes_voto").json()
	if body.get("pid") == "?":
		body = dict(body, pid=e["itens"][0]["pid"])
	assert cl.post("/api/recortes_voto/votar", json=body).status_code == 400
	assert cl.get("/api/recortes_voto/P9999").status_code == 404
