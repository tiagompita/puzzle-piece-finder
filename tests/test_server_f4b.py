"""F4b (ronda 2026-12-01): grupos montados pelo Tiago entre peças soltas, pelo servidor (TestClient).

Projeto sintético de ``tests/test_server_grupos.py`` (grelha 4 x 6; A colocada em (2,3); G1 = 1 peça do legado com
candidato (2,4) de margem 2,0; G2 = 2 peças sem lugar provável; W solta) mais 3 peças soltas W2..W4 (cópias de W) e um
``grupos_propostos.json`` com Q01 = W, W2, W3 em L. Cobre: ``GET /api/grupos/propostas``, as respostas pelo
``/api/confirm`` (``acao: grupo``) com o pedido inverso, o replay igual depois de desfazer, a lista «Grupos soltos»
com o grupo confirmado, o cartão de grupo do Montar (lugar provável com vizinha montada) com «Encaixa» = «Fixar» com
origem ``grupo`` e «Não encaixa» desfazível, e a origem ``grupo`` à parte no histórico.
"""

import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import montar as MT  # noqa: E402
from src.interface import server as S  # noqa: E402
from src.projeto.state import _replay_model, read_log  # noqa: E402
from test_server_grupos import _board_project, _cand  # noqa: E402


def _extra_pieces(pr, ids, n=3):
	p = pr.piece(ids["W"])
	for k in range(n):
		ids[f"W{k + 2}"] = pr.add_piece(p.scan_id, {"index_in_scan": 10 + k, "n_no_lote": 10 + k, "shape": pr.shape(ids["W"]),
													 "contour": pr.contour_px(ids["W"]), "bbox": list(p.bbox), "crop_path": p.crop_path})
	pr.save()


def _props(pr, ids):
	q = lambda pid, l, c, r: {"peca": pid, "saco": 4, "n_no_saco": pr.piece(pid).n_no_lote, "linha": l, "coluna": c, "rot": r}  # noqa: E731
	d = {"versao": 1, "propostas": [{"id": "Q01", "quadrados": [1], "margem": 1.1, "pecas": [
		q(ids["W"], 0, 0, 0), q(ids["W2"], 0, 1, 1), q(ids["W3"], 1, 0, 1)]}]}   # TBTB: tab against blank
	with open(pr.p("grupos_propostos.json"), "w", encoding="utf-8") as f:
		json.dump(d, f)


def _env(tmp_path):
	from src.encaixe.query import run_query
	pr, ids = _board_project(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=1.0))
	_extra_pieces(pr, ids)
	_props(pr, ids)
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	return gui, TestClient(S.create_app(gui)), ids


@pytest.fixture
def env(tmp_path):
	return _env(tmp_path)


def _snap(pr):
	m = _replay_model(read_log(pr.log_path), pr.profile)
	return m.pieces_state(), m.board.to_dict(), sorted(m.sections), dict(m.propostas_recusadas)


def test_propostas_and_tenho_assim_round_trip(env):
	gui, cl, ids = env
	before = _snap(gui.pr)
	d = cl.get("/api/grupos/propostas").json()
	assert d["n_por_responder"] == 1
	p = d["propostas"][0]
	assert p["id"] == "Q01" and p["estado"] == "por_responder" and p["n"] == 3
	assert [x["saco"] for x in p["pecas"]] == [4, 4, 4]
	png = cl.get(p["png"])
	assert png.status_code == 200 and png.headers["content-type"] == "image/png"
	r = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "tenho", "proposta": "Q01"}}).json()
	assert r.get("ok"), r
	gid = r["grupo"]["gid"]
	assert r["inversa"]["url"] == "/api/confirm" and r["inversa"]["body"]["grupo"]["acao"] == "dissolver"
	assert r["inversa"]["body"]["grupo"]["sections"] == [gid] and r["inversa"]["body"]["grupo"]["recusa"] is None
	d = cl.get("/api/grupos/propostas").json()
	assert d["n_por_responder"] == 0 and d["propostas"][0]["estado"] == "confirmada"
	gj = cl.get("/api/grupos").json()
	row = next(g for g in gj["grupos"] if g["id"] == gid)
	assert row["montado_por_ti"] is True and row["n"] == 3
	pc = cl.get("/api/pecas").json()
	filt = {x["id"]: x["filtro"] for b in pc["blocos"] for x in b["pecas"]}
	assert all(filt[ids[k]] == "grupo" for k in ("W", "W2", "W3"))
	m = cl.get("/api/montar").json()
	assert not [it for it in m["itens"] if it["tipo"] != "grupo" and it["piece"] in (ids["W"], ids["W2"], ids["W3"])]
	u = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert u.get("ok"), u
	assert _snap(gui.pr) == before
	assert gui.pr.check_invariants() == []


def test_nao_tenho_and_diferente(env):
	gui, cl, ids = env
	before = _snap(gui.pr)
	r = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "nao_tenho", "proposta": "Q01"}}).json()
	assert r.get("ok") and cl.get("/api/grupos/propostas").json()["propostas"][0]["estado"] == "recusada"
	cl.post(r["inversa"]["url"], json=r["inversa"]["body"])
	assert _snap(gui.pr) == before
	bad = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "diferente", "proposta": "Q01",
																	"pecas": [ids["W2"], ids["W3"]]}}).json()
	assert "duas" in bad["error"]
	ok = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "diferente", "proposta": "Q01",
																   "pecas": [ids["W"], ids["W3"]]}}).json()
	gid = ok["grupo"]["gid"]
	assert gui.pr.sections[gid].cells_local == {ids["W"]: (0, 0), ids["W3"]: (1, 0)}
	assert cl.get("/api/grupos/propostas").json()["propostas"][0]["estado"] == "diferente"
	assert gui.pr.piece(ids["W2"]).estado in ("solta", "emparelhada")


def test_group_card_of_the_montar_fixes_and_undoes(env):
	"""G1 (legacy, likely place (2,4) next to A) gets a group card; «Encaixa» = «Fixar» with origin grupo; the undo
	(``unanchor`` with ``desfaz``) takes the decision out of the track record; «Não encaixa» hides the card, its undo
	brings it back."""
	gui, cl, ids = env
	m = cl.get("/api/montar").json()
	cards = [it for it in m["itens"] if it["tipo"] == "grupo"]
	assert [c["gid"] for c in cards] == [ids["G1"]]
	c = cards[0]
	assert m["itens"][0] is not None and m["itens"][0]["tipo"] == "grupo"
	assert c["decision"] == "lugar_provavel" and c["cell"] == [2, 4] and c["encaixa"]["url"].endswith("/fixar")
	assert ids["X"] not in [it["piece"] for it in m["itens"] if it["tipo"] != "grupo"]
	before = _snap(gui.pr)
	r = cl.post(c["encaixa"]["url"], json=c["encaixa"]["body"]).json()
	assert r.get("ok"), r
	a = gui.pr.sections[ids["G1"]].anchor
	assert a["anchored"] and a["origem"] == "grupo" and a["celula"] == [2, 4] and a["regra"] == "lugar_provavel"
	rec = MT.track_record(gui.pr.events(), gui.pr.profile)
	assert sum(v["acertos"] for k, v in rec.items() if k[0] == "grupo") == 1
	assert all(k[0] != "buraco" for k in rec)
	u = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert u.get("ok"), u
	assert _snap(gui.pr)[:2] == before[:2]
	rec = MT.track_record(gui.pr.events(), gui.pr.profile)
	assert not any(k[0] == "grupo" for k in rec)
	m = cl.get("/api/montar").json()
	c = next(it for it in m["itens"] if it["tipo"] == "grupo")
	n = cl.post(c["nao_encaixa"]["url"], json=c["nao_encaixa"]["body"]).json()
	assert n.get("ok"), n
	m = cl.get("/api/montar").json()
	assert not [it for it in m["itens"] if it["tipo"] == "grupo"]
	rec = MT.track_record(gui.pr.events(), gui.pr.profile)
	assert sum(v["falhas"] for k, v in rec.items() if k[0] == "grupo") == 1
	cl.post(n["inversa"]["url"], json=n["inversa"]["body"])
	m = cl.get("/api/montar").json()
	assert [it["gid"] for it in m["itens"] if it["tipo"] == "grupo"] == [ids["G1"]]
	assert gui.pr.check_invariants() == []


def test_placed_member_gives_the_group_card_and_no_duplicate(env):
	"""Ponto 4: W placed by hand (as P1284 tonight) and then «Tenho assim»: the group takes W as placed, the
	card «colocadas» puts the rest around it, «Encaixa» places only W2 and W3, no conflict, no duplicate."""
	from src.desenho.render import layout_theta
	gui, cl, ids = env
	pr = gui.pr
	th = layout_theta(pr.shape(ids["W"]), 0)
	r = cl.post("/api/confirm", json={"acao": "place", "piece": ids["W"], "cell": [3, 1], "theta_deg": th, "origin": "manual"}).json()
	assert r.get("ok"), r
	r = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "tenho", "proposta": "Q01"}}).json()
	gid = r["grupo"]["gid"]
	assert pr.piece(ids["W"]).estado == "colocada" and pr.piece(ids["W"]).seccao_id == gid
	m = cl.get("/api/montar").json()
	c = next(it for it in m["itens"] if it["tipo"] == "grupo" and it["gid"] == gid)
	assert c["decision"] == "colocadas" and (c["anchor"]["l0"], c["anchor"]["c0"], c["anchor"]["rot"]) == (3, 1, 0)
	f = cl.post(c["encaixa"]["url"], json=c["encaixa"]["body"]).json()
	assert f.get("ok"), f
	cells = [p.celula for p in pr.pieces.values() if p.estado == "colocada"]
	assert len(cells) == len(set(cells))
	assert pr.piece(ids["W2"]).celula == (3, 2) and pr.piece(ids["W3"]).celula == (4, 1)
	assert f["nao_avaliadas"].get(ids["W"]) == "ja_colocada"
	assert pr.check_invariants() == []
