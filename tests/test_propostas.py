"""Tests for :mod:`src.encaixe.propostas` (F4b, 2026-12-01): the proposals of groups the user assembled among loose pieces.

The merge of the 17 real 2×2 squares (``docs/diagnostico/grupos_soltos/quadrados_17.json``): 13 proposals, 1+12 and
7+8+16+17 merged, every link of every square still facing its partner in the merged frame; the choice of «Está
diferente» (connected, >= 2 pieces, all of the proposal); the state of a proposal from the log (synthetic project).
"""

import json
import os

import pytest

from src.encaixe import propostas as PR
from src.projeto.state import Project
from test_mesa import _add, proj  # noqa: F401 - fixtures

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = ("N", "E", "S", "W")
STEP = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}


@pytest.fixture(scope="module")
def quadrados():
	with open(os.path.join(REPO, "docs", "diagnostico", "grupos_soltos", "quadrados_17.json"), encoding="utf-8") as f:
		return json.load(f)


def test_merge_of_the_real_squares(quadrados):
	props = PR.fundir_quadrados(quadrados["grupos"])
	ids = [p["id"] for p in props]
	assert len(props) == 13
	assert "Q01+Q12" in ids and "Q07+Q08+Q16+Q17" in ids
	sizes = {p["id"]: len(p["pecas"]) for p in props}
	assert sizes["Q01+Q12"] == 7 and sizes["Q07+Q08+Q16+Q17"] == 11
	assert sum(sizes.values()) == len({q["peca"] for g in quadrados["grupos"] for q in g["pecas"]}) == 62
	by_piece = {}
	for p in props:
		for q in p["pecas"]:
			by_piece[q["peca"]] = (q["linha"], q["coluna"], q["rot"])
		assert min(q["linha"] for q in p["pecas"]) == 0 and min(q["coluna"] for q in p["pecas"]) == 0
	# every link of every square: side lado_a of a faces b in the merged frame (and lado_b of b faces a)
	n = 0
	for g in quadrados["grupos"]:
		for lk in g["ligacoes"]:
			ra, ca, rla = by_piece[lk["a"]]
			rb, cb, rlb = by_piece[lk["b"]]
			da = DIRS[(lk["lado_a"] - rla) % 4]
			db = DIRS[(lk["lado_b"] - rlb) % 4]
			assert (ra + STEP[da][0], ca + STEP[da][1]) == (rb, cb), lk
			assert (rb + STEP[db][0], cb + STEP[db][1]) == (ra, ca), lk
			n += 1
	assert n == 68


def test_merge_refuses_an_incoherent_shared_piece():
	g1 = {"n": 1, "margem": 1.1, "pecas": [{"peca": "A", "linha": 0, "coluna": 0, "rot": 0},
										  {"peca": "B", "linha": 0, "coluna": 1, "rot": 0}]}
	g2 = {"n": 2, "margem": 1.1, "pecas": [{"peca": "A", "linha": 0, "coluna": 0, "rot": 0},
										  {"peca": "B", "linha": 1, "coluna": 0, "rot": 0}]}
	with pytest.raises(ValueError):
		PR.fundir_quadrados([g1, g2])


def test_merge_turns_the_second_square():
	g1 = {"n": 1, "margem": 1.2, "pecas": [{"peca": "A", "linha": 0, "coluna": 0, "rot": 0},
										  {"peca": "B", "linha": 0, "coluna": 1, "rot": 0}]}
	# square 2 drawn a quarter turn anticlockwise: B has rot 1 there and C sits «north» of B
	g2 = {"n": 2, "margem": 1.1, "pecas": [{"peca": "B", "linha": 1, "coluna": 0, "rot": 1},
										  {"peca": "C", "linha": 0, "coluna": 0, "rot": 1}]}
	(p,) = PR.fundir_quadrados([g1, g2])
	lay = {q["peca"]: (q["linha"], q["coluna"], q["rot"]) for q in p["pecas"]}
	assert lay["B"][2] == 0 and lay["C"][2] == 0
	assert (lay["C"][0], lay["C"][1]) == (lay["B"][0], lay["B"][1] + 1)        # north in square 2 = east here
	assert p["margem"] == 1.1 and p["id"] == "Q01+Q02"


def _prop():
	return {"id": "Q99", "pecas": [{"peca": "A", "linha": 0, "coluna": 0, "rot": 0},
								   {"peca": "B", "linha": 0, "coluna": 1, "rot": 1},
								   {"peca": "C", "linha": 1, "coluna": 1, "rot": 2},
								   {"peca": "D", "linha": 1, "coluna": 0, "rot": 3}]}


def test_validar_escolha():
	p = _prop()
	assert PR.validar_escolha(p, ["A", "B"]) is None
	assert PR.validar_escolha(p, ["A", "B", "C"]) is None
	assert "duas" in PR.validar_escolha(p, ["A"])
	assert "duas" in PR.validar_escolha(p, ["A", "C"])          # duas peças soltas (na diagonal): nenhum grupo
	assert PR.validar_escolha(p, ["A"], recusa_possivel=True) is None
	assert "duas" in PR.validar_escolha(p, [], recusa_possivel=True)


def test_partes_uma_ponte_que_falta_parte_o_grupo():
	p = {"id": "Q5", "pecas": [{"peca": x, "linha": 0, "coluna": i, "rot": 0} for i, x in enumerate("ABCDE")]}
	assert PR.partes(p, ["A", "B", "D", "E"]) == [["A", "B"], ["D", "E"]]
	assert PR.partes(p, ["A", "B", "C", "E"]) == [["A", "B", "C"], ["E"]]
	assert PR.validar_escolha(p, ["A", "B", "D", "E"]) is None
	assert "não são deste grupo" in PR.validar_escolha(p, ["A", "X"])


def test_layout_of_a_subset_is_normalised():
	cl, rl = PR.layout(_prop(), ["B", "C"])
	assert cl == {"B": (0, 0), "C": (1, 0)} and rl == {"B": 1, "C": 2}


def test_estado_from_the_log(proj):
	a, b, c, d = _add(proj, 4)
	prop = {"id": "Q42", "pecas": [{"peca": a, "linha": 0, "coluna": 0, "rot": 0},
								   {"peca": b, "linha": 0, "coluna": 1, "rot": 0},
								   {"peca": c, "linha": 1, "coluna": 0, "rot": 0}]}
	assert PR.estado(proj, prop)["estado"] == "por_responder"
	proj.decline_proposal("Q42", [a, b, c])
	assert PR.estado(proj, prop)["estado"] == "recusada"
	proj.restore_proposal("Q42")
	cl, rl = PR.layout(prop, [a, b])
	gid = proj.register_section(None, "seccao", cl, rot_local=rl, proposta="Q42", fonte="tiago")
	e = PR.estado(proj, prop)
	assert e["estado"] == "diferente" and e["grupo"] == gid
	proj.dissolve_section(gid)
	proj.discard(c)
	e = PR.estado(proj, prop)
	assert e["estado"] == "por_responder" and e["indisponiveis"] == {c: "descartada"}
	cl, rl = PR.layout(prop, [a, b])
	proj.register_section(None, "seccao", cl, rot_local=rl, proposta="Q42", fonte="tiago")
	assert PR.estado(proj, prop)["estado"] == "confirmada"
	sec = PR.secao_hipotetica(prop)
	assert sec.cells_local[c] == (1, 0) and sec.rot_local == {a: 0, b: 0, c: 0}


def test_contagem(proj):
	import json as _j
	a, b, c, d = _add(proj, 4)
	prop = {"id": "Q42", "pecas": [{"peca": a, "linha": 0, "coluna": 0, "rot": 0}, {"peca": b, "linha": 0, "coluna": 1, "rot": 0}]}
	prop2 = {"id": "Q43", "pecas": [{"peca": c, "linha": 0, "coluna": 0, "rot": 0}, {"peca": d, "linha": 0, "coluna": 1, "rot": 0}]}
	props = {"propostas": [prop, prop2]}
	assert PR.contagem(proj, props) == {"por_confirmar": 4, "propostas_por_confirmar": 2,
										"confirmadas": {"em_grupo_solto": 0, "colocadas": 0, "total": 0}, "recusadas": 0}
	cl, rl = PR.layout(prop)
	gid = proj.register_section(None, "seccao", cl, rot_local=rl, proposta="Q42", fonte="tiago")
	proj.decline_proposal("Q43", [c, d])
	proj.anchor_section(gid, 2, 2, 0)
	n = PR.contagem(proj, props)
	assert n["por_confirmar"] == 0 and n["confirmadas"] == {"em_grupo_solto": 0, "colocadas": 2, "total": 2} and n["recusadas"] == 2
	assert _j.dumps(n)


# ---------------------------------------------------------------- the Montar: group cards (src.interface.montar, pure)
def test_fila_group_cards_first_one_per_group_and_paused_rules():
	from src.interface import montar as MT
	g = lambda gid, dec, m=None: {"origin": "grupo", "gid": gid, "piece": "P1", "cell": [2, 2], "decision": dec,  # noqa: E731
								 "anchor": {"l0": 2, "c0": 2, "rot": 0}, "n_pecas": 3, "margin": m, "hole": None}
	e = {"piece": "P9", "cell": [5, 5], "grupo": "coloca_agora", "origin": "gemeo", "decision": "aceite", "lote": 3, "n_no_lote": 1,
		 "estado_atual": "solta"}
	q = MT.fila([e], None, {}, None, grupos=[g("G2", "uma_vizinha"), g("G1", "alta"), g("G1", "lugar_provavel")])
	tipos = [(it["tipo"], it.get("gid")) for it in q["itens"]]
	assert tipos == [("grupo", "G1"), ("grupo", "G2"), ("gemea", None)]
	it = q["itens"][0]
	assert it["encaixa"]["url"] == "/api/grupos/G1/fixar" and it["encaixa"]["body"]["origem"] == "grupo"
	assert it["nao_encaixa"]["url"] == "/api/grupos/G1/rejeitar" and it["confianca"] == "a_confirmar"
	q = MT.fila([e], {"em_pausa": True}, {}, None, grupos=[g("G1", "alta"), g("G2", "uma_vizinha")])
	assert [x.get("gid") for x in q["itens"] if x["tipo"] == "grupo"] == ["G2"]
	rec = {("grupo", None): {"n": 12, "acertos": 12, "falhas": 0, "wilson_lo": 0.81}}
	q = MT.fila([], None, rec, None, grupos=[g("G1", "alta"), g("G2", "uma_vizinha")])
	conf = {x["gid"]: x["confianca"] for x in q["itens"]}
	assert conf == {"G1": "quase_certo", "G2": "a_confirmar"}
