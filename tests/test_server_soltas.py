"""Grupos entre peças soltas pelo servidor (ronda 2026-12-15, src/soltas.py): a lista em ``GET /api/grupos/propostas``
com ``origem: soltas``, a imagem, as respostas «Encaixam» / «Não encaixam» pelo ``/api/confirm`` com o inverso, e o
cálculo real a seguir ao ranking dos buracos (sem erro no projeto sintético de ``tests/test_server_f4b.py``)."""

import pytest

pytest.importorskip("fastapi")

from src import soltas as SO  # noqa: E402
from test_server_f4b import _env, _snap  # noqa: E402


@pytest.fixture
def env(tmp_path):
	return _env(tmp_path)


def _inject(gui, ids):
	links = [(ids["W"], 1, ids["W2"], 3)]
	prop = SO.proposta_de_id(gui.pr, SO.prop_id(links))
	assert prop is not None
	prop.update(custo=0.5, margem=1.5)
	gui._soltas_prev = {"propostas": [prop], "n_ligacoes": 1, "n_soltas": 4, "n_pecas_monte": 4, "forma": "indice"}
	return prop


def test_lista_responde_e_desfaz(env):
	gui, cl, ids = env
	prop = _inject(gui, ids)
	before = _snap(gui.pr)
	d = cl.get("/api/grupos/propostas").json()
	row = next(p for p in d["propostas"] if p["id"] == prop["id"])
	assert row["origem"] == "soltas" and row["estado"] == "por_responder" and row["n"] == 2
	assert {q["peca"] for q in row["pecas"]} == {ids["W"], ids["W2"]}
	assert d["soltas"]["calculado"] is True
	assert cl.get(row["png"]).status_code == 200
	# «Encaixam» = tenho: um grupo do Tiago com as duas peças; o inverso desfaz para o estado de antes
	r = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "tenho", "proposta": prop["id"]}}).json()
	assert r.get("ok"), r
	gid = r["grupo"]["gid"]
	s = gui.pr.sections[gid]
	assert s.proposta == prop["id"] and s.fonte == "tiago" and set(s.cells_local) == {ids["W"], ids["W2"]}
	assert s.rot_local == {ids["W"]: 0, ids["W2"]: 0}
	assert s.cells_local[ids["W2"]][1] - s.cells_local[ids["W"]][1] == 1        # W2 a este de W
	r2 = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert r2.get("ok"), r2
	# «Não encaixam» = nao_tenho: a ligação passa a recusada (não volta a ser proposta); o inverso repõe
	r = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "nao_tenho", "proposta": prop["id"]}}).json()
	assert r.get("ok"), r
	assert SO.ligacoes_recusadas(gui.pr) == {SO.link_id(ids["W"], 1, ids["W2"], 3)}
	d = cl.get("/api/grupos/propostas").json()
	assert next(p for p in d["propostas"] if p["id"] == prop["id"])["estado"] == "recusada"
	r2 = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert r2.get("ok"), r2
	assert SO.ligacoes_recusadas(gui.pr) == set()
	b = _snap(gui.pr)
	assert b[0] == before[0] and b[1] == before[1] and b[3] == before[3]


def test_calculo_a_seguir_ao_ranking(env):
	gui, cl, ids = env
	gui.holes_json(wait=True)
	assert getattr(gui, "_soltas", None) is not None
	r = gui._soltas[1]
	assert set(r) >= {"propostas", "n_ligacoes", "n_soltas", "forma"}
	d = cl.get("/api/grupos/propostas").json()
	assert d["soltas"]["calculado"] is True and d["soltas"]["atual"] is True
