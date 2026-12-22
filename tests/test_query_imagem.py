"""Sugestões «pela imagem» na lista «ir buscar» (``query._step_image``, ronda 2026-12-22): onde entram, o que gravam e o que
fica de fora. A procura em si está em tests/test_localizar.py; aqui ``src.imagem.localizar.locate_pieces`` é uma resposta fixa."""
import json

import pytest

from src.encaixe import query as Q
from test_state import _add, _ok, proj, stub  # noqa: F401 - fixtures


def _place(pid, cell, **kw):
	return dict({"piece": pid, "cell": cell, "score": 0.4, "margem": 1.5, "certa": True, "theta_deg": 91.0, "forma": None, "d1_mm": None,
				 "phi_deg": None, "twin": None}, **kw)


@pytest.fixture
def loc(monkeypatch):
	"""``loc.places`` / ``loc.refused``: what the picture says; ``loc.calls``: what it was asked."""
	class Loc:
		places, refused, calls = [], [], []
	x = Loc()
	x.calls = []

	def locate_pieces(project, pids, art, *, rejected=(), taken=(), pause=None, write=True, limit=None):
		x.calls.append({"pids": list(pids), "rejected": set(rejected), "taken": set(taken), "write": write, "limit": limit})
		ok = lambda r: r["piece"] in pids and tuple(r["cell"]) not in taken and (r["piece"], tuple(r["cell"])) not in rejected
		return [dict(r) for r in x.places if ok(r)], [dict(r) for r in x.refused if ok(r)]
	monkeypatch.setattr("src.imagem.localizar.locate_pieces", locate_pieces)
	monkeypatch.setattr("src.projeto.profile.PuzzleProfile.zones", lambda self: {"z": {}})          # one zone, read by query._Ctx.localiza
	return x


def test_entram_a_seguir_as_gemeas_com_pose_e_razao(proj, stub, loc):  # noqa: F811
	pr = proj
	placed, t1, a, b, c = _add(pr, 5)
	pr.place(placed, (1, 2))                      # twin cell (4, 5)
	stub.twin_of.update({placed: t1, t1: placed})
	loc.places = [_place(a, (2, 2)), _place(b, (3, 4), certa=False, margem=1.12), _place(t1, (3, 3)), _place(c, (4, 5))]
	entries = Q.run_query(pr)
	im = {e["piece"]: e for e in entries if e["origin"] == "imagem"}
	assert set(im) == {a, b}                      # t1 has a twin proposal; the place of c is the one of t1
	assert t1 not in loc.calls[-1]["pids"] and (4, 5) in loc.calls[-1]["taken"]
	assert im[a]["decision"] == "aceite" and im[b]["decision"] == "ambigua"
	assert im[a]["theta_deg"] == 91.0 and im[a]["pose_known"] and im[a]["pose_reason"] == "pela imagem" and "theta_img" not in im[a]
	assert im[a]["margem_imagem"] == 1.5 and "2.º melhor lugar livre" in im[a]["reasons"][0]
	assert im[a]["encaixe"]["estado"] in ("nao_testado", "ok", "incompativel", "duvida")
	assert loc.calls[-1]["limit"] is None and loc.calls[-1]["write"]
	d = json.load(open(pr.p("fetch.json"), encoding="utf-8"))
	assert {e["piece"] for e in d["entries"] if e["origin"] == "imagem"} == {a, b} and a not in d["rest"]
	assert Q.run_query(pr) == entries             # the same again


def test_a_forma_da_gemea_confirma_ou_tira_da_lista(proj, stub, loc):  # noqa: F811
	pr = proj
	placed, a, b = _add(pr, 3)
	pr.place(placed, (1, 2))
	loc.places = [_place(a, (4, 5), forma="confirma", twin=placed, d1_mm=0.31, phi_deg=88.0, theta_deg=-95.0)]
	loc.refused = [_place(b, (2, 3), forma="contradiz", twin=placed, d1_mm=2.0)]
	e = [e for e in Q.run_query(pr) if e["origin"] == "imagem"]
	assert [x["piece"] for x in e] == [a] and any("a forma confirma" in r for r in e[0]["reasons"])
	s = [x for x in json.load(open(pr.p("fetch.json"), encoding="utf-8"))["suprimidas"] if x["origin"] == "imagem"]
	assert [(x["piece"], x["motivo"], x["cell"]) for x in s] == [(b, "forma_contradiz", [2, 3])]


def test_recusada_nao_volta_e_um_clique_nunca_espera_pela_primeira_vez(proj, stub, loc):  # noqa: F811
	from src.projeto.confirm import confirm
	pr = proj
	a, b = _add(pr, 2)
	loc.places = [_place(a, (2, 2)), _place(b, (3, 4))]
	Q.run_query(pr)
	r = confirm(pr, a, reject=True)
	assert "error" not in r
	assert not [e for e in r["entries"] if e["piece"] == a]
	assert (a, (2, 2)) in loc.calls[-1]["rejected"] and loc.calls[-1]["limit"] == Q.MAPS_PER_CLICK
	# «Encaixa»: the place, the pose and the origin come from the list
	r = confirm(pr, b, cell=(3, 4))
	assert "error" not in r
	assert pr.piece(b).celula == (3, 4) and pr.piece(b).theta_deg == 91.0
	ev = [e for e in pr.events() if e["action"] == "placed" and e["piece"] == b][-1]
	assert ev["origin"] == "imagem"
	_ok(pr)


def test_sem_localizacao_no_perfil_nada_muda(proj, stub, loc, monkeypatch):  # noqa: F811
	pr = proj
	a, = _add(pr, 1)
	loc.places = [_place(a, (2, 2))]
	monkeypatch.setattr("src.projeto.profile.PuzzleProfile.zone_locate", lambda self, z: None)
	assert Q.run_query(pr) == [] and loc.calls == []
