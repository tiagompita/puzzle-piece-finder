"""Grupos entre peças soltas pelo servidor (ronda 2026-12-15, src/encaixe/soltas.py): a lista em ``GET /api/grupos/propostas``
com ``origem: soltas``, a imagem, as respostas «Encaixam» / «Não encaixam» pelo ``/api/confirm`` com o inverso, e o
cálculo real a seguir ao ranking dos buracos (sem erro no projeto sintético de ``tests/test_server_f4b.py``)."""

import pytest

pytest.importorskip("fastapi")

from src.encaixe import soltas as SO  # noqa: E402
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


def test_ponte_que_nao_encaixou_deixa_dois_grupos(tmp_path):
	"""2026-12-16 (pedido do Tiago): 5 peças em fila, a do meio (a «ponte») não encaixou. «Só algumas» com as outras 4
	marcadas regista dois grupos de 2 e recusa só as duas ligações da ponte; o inverso desfaz tudo (replay igual)."""
	from fastapi.testclient import TestClient
	from src.interface import server as S
	from src.encaixe.query import run_query
	from test_server_f4b import _extra_pieces
	from test_server_grupos import _board_project, _cand
	pr, ids = _board_project(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=1.0))
	_extra_pieces(pr, ids, n=4)
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	cl = TestClient(S.create_app(gui))
	a, b, c, d, e = ids["W"], ids["W2"], ids["W3"], ids["W4"], ids["W5"]
	links = [(a, 1, b, 3), (b, 1, c, 3), (c, 1, d, 3), (d, 1, e, 3)]
	prop = SO.proposta_de_id(gui.pr, SO.prop_id(links))
	gui._soltas_prev = {"propostas": [prop], "n_ligacoes": 4, "n_soltas": 5, "n_pecas_monte": 5, "forma": "indice"}
	before = _snap(gui.pr)
	r = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "diferente", "proposta": prop["id"],
																  "pecas": [a, b, d, e]}}).json()
	assert r.get("ok"), r
	gs = r["grupo"]["grupos"]
	assert [g["n"] for g in gs] == [2, 2]
	assert sorted(sorted(gui.pr.sections[g["gid"]].cells_local) for g in gs) == sorted([sorted([a, b]), sorted([d, e])])
	assert SO.ligacoes_recusadas(gui.pr) == {SO.link_id(*links[1]), SO.link_id(*links[2])}
	assert gui.pr.piece(c).estado in ("solta", "emparelhada") and gui.pr.piece(c).seccao_id is None
	row = next(p for p in cl.get("/api/grupos/propostas").json()["propostas"] if p["id"] == prop["id"])
	assert row["estado"] == "diferente"
	u = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert u.get("ok"), u
	b2 = _snap(gui.pr)
	sec = lambda st: {k: v.get("seccao_id") for k, v in st.items()}  # noqa: E731 - os pares entre as cópias vêm da reconsulta
	assert sec(b2[0]) == sec(before[0]) and b2[3] == before[3] and b2[2] == before[2]
	# refazer (o inverso do inverso) volta ao mesmo
	r2 = cl.post(u["inversa"]["url"], json=u["inversa"]["body"]).json()
	assert r2.get("ok") and [g["n"] for g in r2["grupo"]["grupos"]] == [2, 2]
	assert SO.ligacoes_recusadas(gui.pr) == {SO.link_id(*links[1]), SO.link_id(*links[2])}
	assert gui.pr.check_invariants() == []



def test_mudar_posicoes_grava_o_grupo_como_esta_na_mesa(tmp_path):
	"""2026-12-21 (pedido do Tiago): as peças de uma sugestão encaixam todas, mas algumas noutro sítio do grupo.
	«Mudar posições» troca peças de célula (sem gravar nada), a imagem segue as posições novas, e «Gravar» regista o
	grupo nessas posições e recusa só as ligações da sugestão que deixaram de ser contactos; o inverso desfaz tudo."""
	from fastapi.testclient import TestClient
	from src.interface import server as S
	from src.encaixe.query import run_query
	from test_server_f4b import _extra_pieces
	from test_server_grupos import _board_project, _cand
	pr, ids = _board_project(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=1.0))
	_extra_pieces(pr, ids, n=3)
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	cl = TestClient(S.create_app(gui))
	a, b, c, d = ids["W"], ids["W2"], ids["W3"], ids["W4"]
	links = [(a, 1, b, 3), (b, 1, c, 3), (c, 1, d, 3)]
	prop = SO.proposta_de_id(gui.pr, SO.prop_id(links))
	gui._soltas_prev = {"propostas": [prop], "n_ligacoes": 3, "n_soltas": 4, "n_pecas_monte": 4, "forma": "indice"}
	before = _snap(gui.pr)
	url = f"/api/grupos/propostas/{prop['id']}/mover"
	# trocar b com c (c estava na célula 0,2): nada é gravado
	r = cl.post(url, json={"peca": b, "linha": 0, "coluna": 2}).json()
	assert "error" not in r, r
	assert sorted(r["mudadas"]) == sorted([b, c])
	lug = r["lugares"]
	assert lug[b][:2] == [0, 2] and lug[c][:2] == [0, 1] and lug[a][:2] == [0, 0] and lug[d][:2] == [0, 3]
	assert _snap(gui.pr)[0] == before[0]
	assert cl.get(r["png"]).status_code == 200
	# rodar uma peça no sítio
	r2 = cl.post(url, json={"lugares": lug, "peca": a, "rodar": True}).json()
	assert r2["lugares"][a][2] == (lug[a][2] + 1) % 4
	r2 = cl.post(url, json={"lugares": r2["lugares"], "peca": a, "rodar": True}).json()
	r2 = cl.post(url, json={"lugares": r2["lugares"], "peca": a, "rodar": True}).json()
	r2 = cl.post(url, json={"lugares": r2["lugares"], "peca": a, "rodar": True}).json()
	assert r2["lugares"] == lug
	# uma peça solta do resto do grupo: aviso, e «Gravar» recusa
	r3 = cl.post(url, json={"lugares": lug, "peca": d, "linha": 3, "coluna": 3}).json()
	assert r3["aviso"]
	bad = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "tenho", "proposta": prop["id"],
																	 "lugares": r3["lugares"]}})
	assert bad.status_code == 400
	# gravar como está na mesa
	w = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "tenho", "proposta": prop["id"], "lugares": lug}}).json()
	assert w.get("ok"), w
	gid = w["grupo"]["gid"]
	s = gui.pr.sections[gid]
	assert {k: list(v) for k, v in s.cells_local.items()} == {k: v[:2] for k, v in lug.items()}
	assert s.rot_local == {k: v[2] for k, v in lug.items()}
	# as três ligações da sugestão deixaram de ser contactos (b e c trocaram): ficam recusadas
	assert SO.ligacoes_recusadas(gui.pr) == {SO.link_id(*l) for l in links}
	row = next(p for p in cl.get("/api/grupos/propostas").json()["propostas"] if p["id"] == prop["id"])
	assert row["estado"] == "confirmada"
	u = cl.post(w["inversa"]["url"], json=w["inversa"]["body"]).json()
	assert u.get("ok"), u
	assert SO.ligacoes_recusadas(gui.pr) == set()
	sec = lambda st: {k: v.get("seccao_id") for k, v in st.items()}  # noqa: E731
	assert sec(_snap(gui.pr)[0]) == sec(before[0])
	# refazer volta às mesmas posições
	r4 = cl.post(u["inversa"]["url"], json=u["inversa"]["body"]).json()
	assert r4.get("ok"), r4
	s = gui.pr.sections[r4["grupo"]["gid"]]
	assert {k: list(v) for k, v in s.cells_local.items()} == {k: v[:2] for k, v in lug.items()}
	assert gui.pr.check_invariants() == []
