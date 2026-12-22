"""Crescer e juntar grupos soltos (src/encaixe/juntar.py, ronda 2026-12-17): layout das sugestões, ligações aceites e recusadas,
a gravação no registo (``section_reshaped``) e o desfazer."""
import numpy as np
import pytest

from src.encaixe import juntar as JU
from src.encaixe import soltas as SO
from src.projeto.confirm import confirm
from src.projeto.state import Project, StateError
from test_mesa import _add, proj  # noqa: F401 - fixtures


def _M(ids, sides, pares):
	"""Custos sintéticos: ``sides`` = [(peça, lado)] com linha em M; ``pares`` = {(a, i, b, j): custo} (simétricos)."""
	meta = [(ids.index(p), i) for p, i in sides]
	M = np.full((len(meta), len(ids), 4), np.inf, np.float32)
	row = {(p, i): r for r, (p, i) in enumerate(sides)}
	for (a, i, b, j), c in pares.items():
		if (a, i) in row:
			M[row[(a, i)], ids.index(b), j] = c
		if (b, j) in row:
			M[row[(b, j)], ids.index(a), i] = c
	return meta, M


def test_transformar_roda_e_desloca():
	lay = {"A": (0, 0, 0), "B": (0, 1, 1)}
	t = JU.transformar(lay, 1, 5, 5)          # um quarto de volta no sentido dos ponteiros: (0,1) -> (1,0)
	assert t["A"] == (5, 5, 3) and t["B"] == (6, 5, 0)


def test_montar_solta_e_conectora():
	layouts = {"G1": {"A": (0, 0, 0), "B": (0, 1, 0)}, "G2": {"D": (0, 0, 0), "E": (1, 0, 0)}}
	origem = {"A": "G1", "B": "G1", "D": "G2", "E": "G2", "X": None}
	# B lado 1 (este) com X lado 3; X lado 1 (este) com D lado 3
	lay = JU.montar(origem, [("B", 1, "X", 3), ("X", 1, "D", 3)], "G1", layouts)
	assert lay["X"] == (0, 2, 0) and lay["D"] == (0, 3, 0) and lay["E"] == (1, 3, 0)
	# o grupo 2 rodado: D com o lado 0 virado para X (oeste) -> o grupo roda um quarto de volta para a esquerda (E, que
	# estava a sul de D, fica a este)
	lay = JU.montar(origem, [("B", 1, "X", 3), ("X", 1, "D", 0)], "G1", layouts)
	assert lay["D"] == (0, 3, 1) and lay["E"] == (0, 4, 1)
	# duas peças na mesma célula: None
	assert JU.montar(origem, [("B", 1, "X", 3), ("A", 1, "X", 3)], "G1", layouts) is None


def test_propostas_crescer_conectora_e_recusa(proj):
	a, b, d, x, y = _add(proj, 5)
	g1 = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago")
	g2 = proj.register_section(None, "seccao", {d: (0, 0)}, rot_local={d: 0}, fonte="tiago")
	ids = sorted([a, b, d, x, y])
	sides = [(b, 1), (x, 3), (x, 1), (d, 3), (a, 2), (y, 0), (a, 1), (b, 3)]
	pares = {(b, 1, x, 3): 0.3, (x, 1, d, 3): 0.4, (a, 2, y, 0): 0.5, (a, 1, b, 3): 0.1}
	meta, M = _M(ids, sides, pares)
	ps = JU.propostas(proj, ids, meta, M)
	by = {tuple(p["soltas"]): p for p in ps}
	assert set(by) == {(x,), (y,)}
	pc = by[(x,)]
	assert pc["tipo"] == "juntar" and pc["grupos"] == sorted([g1, g2]) and pc["receptor"] == g1
	assert [q["peca"] for q in pc["pecas"]] == [a, b, x, d]
	assert by[(y,)]["tipo"] == "crescer" and by[(y,)]["grupos"] == [g1]
	# a mesma sugestão refaz-se pelo id
	again = JU.proposta_de_id(proj, pc["id"])
	assert again["local"] == pc["local"] and again["receptor"] == g1
	# uma ligação recusada tira a sugestão
	ps = JU.propostas(proj, ids, meta, M, recusadas={SO.link_id(a, 2, y, 0)})
	assert [tuple(p["soltas"]) for p in ps] == [(x,)]


def test_juntar_grava_e_desfaz(proj):
	a, b, d, x = _add(proj, 4)
	g1 = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago")
	g2 = proj.register_section(None, "seccao", {d: (0, 0)}, rot_local={d: 2}, fonte="tiago")
	xid = JU.prop_id([(b, 1, x, 3), (x, 1, d, 1)])
	p = JU.proposta_de_id(proj, xid)
	assert p is not None and p["local"][d] == [0, 3, 2]
	r = confirm(proj, grupo={"acao": "juntar", "proposta": xid}, requery=False)
	assert "error" not in r, r
	assert g2 not in proj.sections
	s = proj.sections[g1]
	assert s.cells_local == {a: (0, 0), b: (0, 1), x: (0, 2), d: (0, 3)} and s.rot_local[d] == 2
	assert xid in s.juntas and JU.estado(proj, xid) == "aceite"
	assert proj.piece(x).estado == "em_seccao" and proj.piece(x).seccao_id == g1 and proj.piece(d).seccao_id == g1
	assert proj.check_invariants(disk=True) == []
	assert confirm(proj, grupo={"acao": "juntar", "proposta": xid}, requery=False)["error"]
	# o registo relido dá o mesmo
	pr2 = Project.open(proj.path)
	assert pr2.sections[g1].cells_local == s.cells_local and g2 not in pr2.sections
	inv = r["grupo"]["inversa"]
	r2 = confirm(proj, grupo=inv["grupo"], requery=False)
	assert "error" not in r2, r2
	assert proj.sections[g1].cells_local == {a: (0, 0), b: (0, 1)} and proj.sections[g1].juntas == []
	assert proj.sections[g2].cells_local == {d: (0, 0)} and proj.piece(d).seccao_id == g2
	assert proj.piece(x).estado == "solta" and proj.piece(x).seccao_id is None
	assert proj.check_invariants(disk=True) == []
	assert JU.estado(proj, xid) == "por_responder"
	# e outra vez para a frente (o desfazer do desfazer)
	r3 = confirm(proj, grupo=r2["grupo"]["inversa"]["grupo"], requery=False)
	assert "error" not in r3 and g2 not in proj.sections


def test_nao_encaixa_recusa_as_ligacoes(proj):
	a, x = _add(proj, 2)
	proj.register_section(None, "seccao", {a: (0, 0)}, rot_local={a: 0}, fonte="tiago")
	xid = JU.prop_id([(a, 1, x, 3)])
	r = confirm(proj, grupo={"acao": "nao_tenho", "proposta": xid}, requery=False)
	assert "error" not in r, r
	assert SO.link_id(a, 1, x, 3) in SO.ligacoes_recusadas(proj)
	assert JU.estado(proj, xid) == "recusada"
	confirm(proj, grupo=r["grupo"]["inversa"]["grupo"], requery=False)
	assert SO.link_id(a, 1, x, 3) not in SO.ligacoes_recusadas(proj)


def test_reshape_recusa_grupo_no_tabuleiro_e_peca_noutro_grupo(proj):
	a, b, x = _add(proj, 3)
	g1 = proj.register_section(None, "seccao", {a: (0, 0)}, rot_local={a: 0}, fonte="tiago")
	proj.register_section(None, "seccao", {x: (0, 0)}, rot_local={x: 0}, fonte="tiago")
	with pytest.raises(StateError):
		proj.reshape_section(g1, {a: (0, 0), x: (0, 1)}, {a: 0, x: 0})     # x está noutro grupo, não absorvido
	with pytest.raises(StateError):
		proj.reshape_section(g1, {b: (0, 1)}, {b: 0})                       # o grupo novo tem de ter as peças de antes
	with pytest.raises(StateError):
		proj.unreshape_section(g1)


def test_recusadas_dos_grupos_so_algumas(proj):
	a, b, x = _add(proj, 3)
	jid = SO.prop_id([(a, 1, b, 3), (b, 1, x, 3)])
	g = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, proposta=jid, fonte="tiago")
	lays = {g: JU.layout_grupo(proj, g)}
	assert JU.recusadas_dos_grupos(proj, lays) == {SO.link_id(b, 1, x, 3)}


def test_fila_do_montar_cartao_juntar_no_fim_do_saco():
	from src.interface import montar as MT
	ent = [{"piece": "P0001", "cell": [5, 5], "origin": "gemeo", "decision": "aceite", "grupo": "coloca_agora", "lote": 3,
			"n_no_lote": 1, "estado_atual": "solta"}]
	jun = [{"id": "X-P0009.1-P0100.3", "tipo": "crescer", "grupos": ["G0001"], "receptor": "G0001", "soltas": ["P0009"],
			"pecas": [{"peca": "P0100", "saco": None, "n_no_saco": None, "linha": 0, "coluna": 0, "rot": 0, "grupo": "G0001"},
					  {"peca": "P0009", "saco": 3, "n_no_saco": 9, "linha": 0, "coluna": 1, "rot": 0, "grupo": None}],
			"contactos": 1, "fortes": 1, "custo": 0.5},
		   {"id": "X-P0001.1-P0100.1", "tipo": "crescer", "grupos": ["G0001"], "receptor": "G0001", "soltas": ["P0001"],
			"pecas": [], "contactos": 1, "fortes": 1, "custo": 0.5}]
	q = MT.fila(ent, None, {}, None, juntar=jun)
	tipos = [(it["tipo"], it["piece"]) for it in q["itens"]]
	# a solta P0001 já tem um cartão do tabuleiro: esse manda (o cartão de juntar dela não entra)
	assert tipos == [("gemea", "P0001"), ("juntar", "X-P0009.1-P0100.3")]
	j = q["itens"][1]
	assert j["lote"] == 3 and j["n_no_lote"] == 9 and j["confianca"] == "a_confirmar" and j["n_por_grupo"] == {"G0001": 1}
	assert j["encaixa"]["body"]["grupo"] == {"acao": "juntar", "proposta": "X-P0009.1-P0100.3"}
	assert q["n_juntar"] == 1
