"""Crescer e juntar grupos soltos pelo servidor (ronda 2026-12-17, src/encaixe/juntar.py): o cartão ``juntar`` no Montar
«peça a peça», «Encaixa» pelo ``/api/confirm`` (o grupo cresce, desfazível pelo inverso), a imagem, e «Não encaixa»."""

import cv2
import numpy as np
import pytest

pytest.importorskip("fastapi")

from src.encaixe import juntar as JU  # noqa: E402
from test_server_f4b import _env, _snap  # noqa: E402


@pytest.fixture
def env(tmp_path):
	return _env(tmp_path)


def _inject(gui, ids):
	"""Um grupo do Tiago só com W; a solta W2 encaixa nele (lado 1 de W com o lado 3 de W2)."""
	gid = gui.pr.register_section(None, "seccao", {ids["W"]: (0, 0)}, rot_local={ids["W"]: 0}, fonte="tiago")
	gui.pr.save()
	gui._known_stat = None
	prop = JU.proposta_de_id(gui.pr, JU.prop_id([(ids["W"], 1, ids["W2"], 3)]))
	assert prop is not None and prop["tipo"] == "crescer" and prop["receptor"] == gid
	prop.update(custo=0.5, fortes=1)
	gui._soltas_prev = {"propostas": [], "juntar": [prop], "n_ligacoes": 0, "n_soltas": 4, "n_pecas_monte": 4, "forma": "indice"}
	return gid, prop


def test_cartao_encaixa_e_desfaz(env):
	gui, cl, ids = env
	gid, prop = _inject(gui, ids)
	before = _snap(gui.pr)
	m = cl.get("/api/montar").json()
	its = [it for it in m["itens"] if it["tipo"] == "juntar"]
	assert [it["piece"] for it in its] == [prop["id"]]
	it = its[0]
	assert it["solta"] == ids["W2"] and it["n_por_grupo"] == {gid: 1} and it["confianca"] == "a_confirmar"
	full = cl.get(it["png"])
	assert full.status_code == 200
	# 2026-12-21: o que ir buscar, e o grupo com o lugar dela destacado (mesma moldura; só a peça em «so»)
	assert it["novas"] == [ids["W2"]]
	a, d, s1 = (cv2.imdecode(np.frombuffer(x.content, np.uint8), cv2.IMREAD_UNCHANGED) for x in
				(full, cl.get(f"{it['png']}&novas={ids['W2']}"), cl.get(f"{it['png']}&novas={ids['W2']}&so=1")))
	assert a.shape == d.shape and s1.shape[1] < a.shape[1] and (s1[..., 3] > 0).any()
	mudou = (a != d).any(axis=2)
	h, w = mudou.shape
	assert mudou[:, w // 2:].mean() > 0.3 and mudou[:, :w // 4].mean() == 0      # W à esquerda fica igual; W2 à direita muda
	assert (d[..., :3] == (255, 220, 0)).all(axis=2).any()
	assert cl.get(f"{it['png']}&novas=P9999").status_code == 404
	r = cl.post(it["encaixa"]["url"], json=it["encaixa"]["body"]).json()
	assert r.get("ok"), r
	s = gui.pr.sections[gid]
	assert s.cells_local == {ids["W"]: (0, 0), ids["W2"]: (0, 1)} and prop["id"] in s.juntas
	assert gui.pr.piece(ids["W2"]).estado == "em_seccao"
	m = cl.get("/api/montar").json()
	assert not [x for x in m["itens"] if x["tipo"] == "juntar"]
	r2 = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert r2.get("ok"), r2
	assert _snap(gui.pr)[:3] == before[:3]
	m = cl.get("/api/montar").json()
	assert [x["piece"] for x in m["itens"] if x["tipo"] == "juntar"] == [prop["id"]]


def test_nao_encaixa_tira_o_cartao(env):
	gui, cl, ids = env
	gid, prop = _inject(gui, ids)
	it = next(x for x in cl.get("/api/montar").json()["itens"] if x["tipo"] == "juntar")
	r = cl.post(it["nao_encaixa"]["url"], json=it["nao_encaixa"]["body"]).json()
	assert r.get("ok"), r
	assert prop["id"] in gui.pr.model.propostas_recusadas
	assert not [x for x in cl.get("/api/montar").json()["itens"] if x["tipo"] == "juntar"]
	r2 = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert r2.get("ok") and prop["id"] not in gui.pr.model.propostas_recusadas
