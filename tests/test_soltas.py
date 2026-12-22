"""Encaixes entre peças soltas (src/encaixe/soltas.py, ronda 2026-12-15): ids, layout e ligações (partes puras)."""
import random

import numpy as np

from src.encaixe import soltas as SO

DIRS = ("N", "E", "S", "W")
STEP = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}


def _links_of(lay: dict) -> set:
	"""As ligações de um layout ``{peca: (r, c, rot)}`` (ids canónicos)."""
	at = {(r, c): (p, rot) for p, (r, c, rot) in lay.items()}
	out = set()
	for (r, c), (p, rp) in at.items():
		for d in ("E", "S"):
			dr, dc = STEP[d]
			q = at.get((r + dr, c + dc))
			if q is None:
				continue
			k = DIRS.index(d)
			i = (k + rp) % 4
			j = ((k + 2) % 4 + q[1]) % 4
			out.add(SO.link_id(p, i, q[0], j))
	return out


def _parse(lid):
	a, b = lid.split("-")
	return a.split(".")[0], int(a.split(".")[1]), b.split(".")[0], int(b.split(".")[1])


def test_ids_ida_e_volta():
	assert SO.link_id("P0002", 1, "P0001", 3) == "P0001.3-P0002.1"
	pid = SO.prop_id([("P0002", 1, "P0001", 3), ("P0003", 0, "P0001", 2)])
	assert pid == "J-P0001.2-P0003.0~P0001.3-P0002.1"
	assert SO.parse_id(pid) == [("P0001", 2, "P0003", 0), ("P0001", 3, "P0002", 1)]
	assert SO.parse_id("Q01+Q12") is None
	assert SO.parse_id("J-lixo") is None


def test_layout_reproduz_as_ligacoes_de_um_bloco_rodado():
	rng = random.Random(3)
	for _ in range(20):
		lay = {f"P{100 + 3 * r + c:04d}": (r, c, rng.randrange(4)) for r in range(2) for c in range(3)}
		links = sorted(_links_of(lay))
		rng.shuffle(links)
		got = SO.layout([_parse(l) for l in links])
		assert got is not None
		assert _links_of(got) == set(links)
		assert min(v[0] for v in got.values()) == 0 and min(v[1] for v in got.values()) == 0


def test_layout_recusa_incoerente():
	# P1 com P2 a este e P3 também a este (mesma célula)
	assert SO.layout([("P0001", 1, "P0002", 3), ("P0001", 1, "P0003", 3)]) is None
	# desligadas
	assert SO.layout([("P0001", 1, "P0002", 3), ("P0004", 1, "P0005", 3)]) is None


def test_agrupar_tira_a_ligacao_que_contradiz_e_junta_grupos():
	l = lambda a, i, b, j, c: {"a": a, "i": i, "b": b, "j": j, "custo": c, "margem": 2.0}
	ls = [l("P0001", 1, "P0002", 3, 0.1), l("P0003", 1, "P0004", 3, 0.2), l("P0002", 1, "P0003", 3, 0.3),
		  l("P0001", 1, "P0009", 3, 0.4)]          # a última põe P0009 onde já está P0002
	gs = SO.agrupar(ls)
	assert len(gs) == 1 and len(gs[0]) == 3
	assert {x["b"] for x in gs[0]} == {"P0002", "P0003", "P0004"}


def test_ligacoes_melhor_mutuo_corte_e_recusadas():
	ids = ["P0001", "P0002", "P0003"]
	meta = [(0, 1), (1, 3), (2, 3)]                 # lado 1 de P1, lado 3 de P2, lado 3 de P3
	M = np.full((3, 3, 4), np.inf, np.float32)
	M[0, 1, 3], M[0, 2, 3] = 0.3, 0.9                # P1.1: P2.3 barato, P3.3 caro
	M[1, 0, 1] = 0.3
	M[2, 0, 1] = 0.5                                 # P3.3 quer P1.1, mas P1.1 prefere P2.3
	ls = SO.ligacoes(ids, meta, M)
	assert [(x["a"], x["b"]) for x in ls] == [("P0001", "P0002")]
	assert abs(ls[0]["margem"] - 3.0) < 1e-5
	assert SO.ligacoes(ids, meta, M, custo_max=0.2) == []
	# recusada a P1-P2: o melhor de P1.1 passa a P3.3 (custo 0,9), mútuo
	ls = SO.ligacoes(ids, meta, M, recusadas={SO.link_id("P0001", 1, "P0002", 3)}, custo_max=1.0)
	assert [(x["a"], x["b"]) for x in ls] == [("P0001", "P0003")]
	# só peças elegíveis
	assert SO.ligacoes(ids, meta, M, elegiveis={"P0001"}) == []


def test_agrupar_respeita_o_maximo_de_pecas():
	l = lambda a, b, c: {"a": a, "i": 1, "b": b, "j": 3, "custo": c, "margem": 2.0}      # uma fila a crescer para este
	ls = [l(f"P{k:04d}", f"P{k + 1:04d}", 0.1 * k) for k in range(1, 12)]
	gs = SO.agrupar(ls, max_pecas=5)
	assert [len({x["a"] for x in g} | {x["b"] for x in g}) for g in gs] == [5, 5, 2]


def test_grandes_so_mostra_grupos_de_4_ou_mais_pecas():
	"""Pedido do Tiago (2026-12-15): sem «spam» de pares; só grupos de MIN_PECAS (4) peças ou mais."""
	l = lambda a, b, c: {"a": a, "i": 1, "b": b, "j": 3, "custo": c, "margem": 2.0}
	ls = [l(f"P{k:04d}", f"P{k + 1:04d}", 0.1 * k) for k in range(1, 12)]
	gs = SO.agrupar(ls, max_pecas=5)                                                 # 5, 5 e 2 peças
	ok, fora = SO.grandes(gs)
	assert SO.MIN_PECAS == 4
	assert [len({x["a"] for x in g} | {x["b"] for x in g}) for g in ok] == [5, 5] and fora == 1
	assert SO.grandes(gs, min_pecas=6) == ([], 3)


def test_ligacoes_previstas_lugares_vizinhos_confirmados_pelo_encaixe(monkeypatch):
	"""2026-12-15 noite: sugestões de lugar em células vizinhas dão ligações só quando os lados virados um para o outro
	encaixam (:func:`veredito`); peça sugerida para dois lugares e peças não soltas ficam de fora."""
	from types import SimpleNamespace as NS
	from src.encaixe import fit as F
	pecas = {p: NS(estado="solta", same_as=None) for p in ("A", "B", "C", "D", "E")}
	pecas["E"].estado = "colocada"
	pr = NS(pieces=pecas, profile=None)
	dirs = {"N": 0, "E": 1, "S": 2, "W": 3}                      # todas na mesma pose: lado k virado para DIRS[k]
	monkeypatch.setattr(F, "board_dirs", lambda sh, th: dict(dirs))
	monkeypatch.setattr(F, "pool_items", lambda project, pieces, cache: [NS(id=p) for p in pieces])
	med = {("A", "B"): dict(cost=0.9, rms=0.3, dE=5.0, pen=0.0),          # encaixa pelo custo
		   ("A", "C"): dict(cost=2.6, rms=0.9, dE=20.0, pen=0.0)}         # forma não encaixa: contradição
	monkeypatch.setattr(SO, "_medidas_par", lambda project, items, a, i, b, j, calib: med[(a, b)])
	cache = NS(shape=lambda pid: object())
	ent = [{"piece": "A", "cell": [5, 5], "theta_deg": 0.0}, {"piece": "B", "cell": [5, 6], "theta_deg": 0.0},
		   {"piece": "C", "cell": [6, 5], "theta_deg": 0.0},
		   {"piece": "D", "cell": [4, 5], "theta_deg": 0.0}, {"piece": "D", "cell": [9, 9], "theta_deg": 0.0},   # dois lugares
		   {"piece": "E", "cell": [5, 4], "theta_deg": 0.0}]                                                     # já colocada
	pares = SO.pares_previstos(pr, ent, cache=cache, calib=None)
	assert sorted((x["a"], x["b"], x["veredito"]) for x in pares) == [("A", "B", "encaixam"), ("A", "C", "nao")]
	ls = SO.ligacoes_previstas(pr, ent, cache=cache, calib=None, pares=pares)
	assert [(x["a"], x["i"], x["b"], x["j"], x["origem"]) for x in ls] == [("A", 1, "B", 3, "lugar")]


def test_veredito_forma_conta_onde_a_cor_nao_decide():
	"""2026-12-17 (o Tiago via 4+ sugestões lado a lado e nenhum grupo): o custo <= 2,0 recusava 37 % das juntas certas na
	relva por causa da cor. Onde a cor não decide, a forma basta (rms <= 0,6, cor só como veto); no céu, o custo."""
	j = lambda **k: dict(dict(custo=2.6, rms=0.45, dE=21.0, pen=0.0, cor_decide=False), **k)
	assert SO.veredito(j()) == "encaixam"                                    # vale/relva: forma boa, cor de folhagem
	assert SO.veredito(j(cor_decide=True)) == "duvida"                       # céu: a cor manda
	assert SO.veredito(j(custo=1.5, cor_decide=True)) == "encaixam"
	assert SO.veredito(j(dE=32.0)) == "duvida"                               # cor acima do veto, abaixo da contradição
	assert SO.veredito(j(dE=40.0)) == "nao"                                  # cor claramente outra
	assert SO.veredito(j(rms=0.7)) == "duvida"
	assert SO.veredito(j(rms=0.9)) == "nao"                                  # forma claramente outra
	assert SO.veredito(j(pen=0.1)) == "duvida"                               # corda fora da tolerância
	assert SO.veredito(j(custo=float("inf"))) == "nao"                       # encaixe contra encaixe, lado liso
	assert SO.veredito({"custo": 2.7}) == "duvida" and SO.veredito({"custo": 0.9}) == "encaixam"   # só o custo


def test_validacao_vizinhas_marca_as_duas_e_nao_tira_nenhuma():
	"""2026-12-15 noite: duas sugestões vizinhas que não encaixam ficam as duas marcadas «nao» (não se sabe qual está
	errada); as que encaixam ficam «encaixam»; um lado impossível (custo infinito) conta como não encaixar; uma junta em
	dúvida não entra em nenhuma lista (2026-12-17); ``grupo`` diz o grupo de sugestões em que a peça entra."""
	pares = [{"a": "A", "i": 1, "b": "B", "j": 3, "custo": 0.9, "cell_a": [5, 5], "cell_b": [5, 6]},
			 {"a": "A", "i": 2, "b": "C", "j": 0, "custo": 2.7, "rms": 0.95, "cell_a": [5, 5], "cell_b": [6, 5]},
			 {"a": "C", "i": 1, "b": "D", "j": 3, "custo": float("inf"), "cell_a": [6, 5], "cell_b": [6, 6]},
			 {"a": "B", "i": 2, "b": "E", "j": 0, "custo": 2.7, "rms": 0.7, "dE": 20.0, "cell_a": [5, 6], "cell_b": [6, 6]}]
	v = SO.validacao_vizinhas(pares, {"A": {"id": "J-x", "n": 4}})
	assert v["A"] == {"encaixam": [{"peca": "B", "cell": [5, 6]}], "nao": [{"peca": "C", "cell": [6, 5]}], "grupo": {"id": "J-x", "n": 4}}
	assert v["B"] == {"encaixam": [{"peca": "A", "cell": [5, 5]}], "nao": []}
	assert v["C"]["encaixam"] == [] and [x["peca"] for x in v["C"]["nao"]] == ["A", "D"]
	assert v["D"] == {"encaixam": [], "nao": [{"peca": "C", "cell": [6, 5]}]}
	assert "E" not in v


def test_contactos_de_um_quadrado_2x2():
	lay = {"A": (0, 0, 0), "B": (0, 1, 0), "C": (1, 0, 0), "D": (1, 1, 0)}
	cs = SO.contactos(lay)
	assert sorted(cs) == sorted([("A", 1, "B", 3), ("A", 2, "C", 0), ("B", 2, "D", 0), ("C", 1, "D", 3)])
	# os contactos de um layout são as ligações que o refazem
	assert {SO.link_id(*c) for c in cs} == _links_of(lay)


def test_agrupar_recusa_contacto_impossivel_que_nenhuma_ligacao_cobre():
	"""G0118 do Tiago (2026-12-16): 3 ligações fazem um 2x2 e o 4.º contacto (nunca testado) era encaixe contra encaixe."""
	l = lambda a, i, b, j, c: {"a": a, "i": i, "b": b, "j": j, "custo": c, "margem": 2.0}
	ls = [l("A", 1, "B", 3, 0.1), l("A", 2, "C", 0, 0.2), l("B", 2, "D", 0, 0.3)]     # falta C|D: C.1 contra D.3
	assert len(SO.agrupar(ls)[0]) == 3                                                # sem teste: o grupo junta tudo
	mau = {frozenset((("C", 1), ("D", 3)))}
	contacto = lambda a, i, b, j: frozenset(((a, i), (b, j))) not in mau
	gs = SO.agrupar(ls, contacto=contacto)
	assert [len(g) for g in gs] == [2]                                                # a ligação que põe D ao lado de C sai
	assert {(x["a"], x["b"]) for x in gs[0]} == {("A", "B"), ("A", "C")}


def test_contacto_de_lado_liso_ou_custo_infinito_nao_encaixa():
	ids = ["A", "B"]
	meta = [(0, 1), (1, 3)]                         # A.1 e B.3 são T/B; A.2 é liso (sem linha)
	M = np.full((2, 2, 4), np.inf, np.float32)
	M[0, 1, 3] = 0.4
	M[1, 0, 1] = 0.4
	ok = SO.contacto_de(ids, meta, M)
	assert ok("A", 1, "B", 3) and ok("B", 3, "A", 1)
	assert not ok("A", 2, "B", 0)                    # lado liso virado para dentro
	M[1, 0, 1] = np.inf
	assert not SO.contacto_de(ids, meta, M)("A", 1, "B", 3)


def test_contacto_de_ligacao_recusada_nao_volta_como_contacto():
	"""2.ª ronda da outra IA (2026-12-16): uma ligação recusada pelo Tiago não pode voltar como contacto implícito."""
	ids = ["A", "B"]
	meta = [(0, 1), (1, 3)]
	M = np.full((2, 2, 4), np.inf, np.float32)
	M[0, 1, 3] = M[1, 0, 1] = 0.4
	ok = SO.contacto_de(ids, meta, M, recusadas={SO.link_id("B", 3, "A", 1)})
	assert not ok("A", 1, "B", 3) and not ok("B", 3, "A", 1)


def test_cabe_no_tabuleiro_lados_lisos():
	"""Um lado liso põe a peça na borda do tabuleiro: nada do grupo para lá dela, e toda a linha extrema na borda."""
	# fila de 3 na horizontal, todas rot 0: lado 0 = N
	lay = {"A": (0, 0, 0), "B": (0, 1, 0), "C": (0, 2, 0)}
	assert SO.cabe_no_tabuleiro(lay, {})
	assert SO.cabe_no_tabuleiro(lay, {"A": {0}, "B": {0}, "C": {0}})            # borda de cima
	assert not SO.cabe_no_tabuleiro(lay, {"A": {0}, "B": {0}})                  # C na mesma fila sem liso a N
	assert SO.cabe_no_tabuleiro(lay, {"A": {0, 3}, "B": {0}, "C": {0}})         # canto NW
	assert not SO.cabe_no_tabuleiro(lay, {"B": {3}})                            # liso a W com A à esquerda
	assert not SO.cabe_no_tabuleiro(lay, {"A": {0}, "B": {0}, "C": {0, 2}})     # N e S no mesmo grupo
	# escada: A em cima, B por baixo de A, C à direita de B; A com liso a N, B e C não
	escada = {"A": (0, 0, 0), "B": (1, 0, 0), "C": (1, 1, 0)}
	assert SO.cabe_no_tabuleiro(escada, {"A": {0}})
	assert not SO.cabe_no_tabuleiro(escada, {"C": {0}})                         # C diz «borda de cima», mas A está numa linha acima
	# rotação: lado 1 com rot 1 olha para N
	assert SO.cabe_no_tabuleiro({"A": (0, 0, 1), "B": (0, 1, 1)}, {"A": {1}, "B": {1}})
	assert not SO.cabe_no_tabuleiro({"A": (0, 0, 1), "B": (1, 0, 1)}, {"B": {1}})


def test_agrupar_recusa_grupo_que_nao_cabe_no_tabuleiro():
	l = lambda a, i, b, j, c: {"a": a, "i": i, "b": b, "j": j, "custo": c, "margem": 2.0}
	ls = [l("A", 2, "B", 0, 0.1), l("B", 1, "C", 3, 0.2)]                      # A em cima de B, C à direita de B
	assert len(SO.agrupar(ls)[0]) == 2
	gs = SO.agrupar(ls, lisos={"B": {0}})                                     # B diz «borda de cima», mas A está por cima
	assert gs == []                                                           # e B com C sozinhos: C, na fila de cima, sem liso a N
	assert len(SO.agrupar(ls, lisos={"B": {0}, "C": {0}})) == 1 and len(SO.agrupar(ls, lisos={"B": {0}, "C": {0}})[0]) == 1

def _itens_sinteticos(n: int, seed: int = 3) -> list:
	from types import SimpleNamespace as NS
	from src.encaixe import fit as F
	rng = np.random.default_rng(seed)
	out = []
	for k in range(n):
		kinds = rng.choice(["T", "B", "F"], size=4, p=[0.45, 0.45, 0.1])
		sides = [NS(kind=str(kd), chord_mm=float(18 + rng.normal(0, 0.6)), profile=rng.normal(0, 0.3, (F.N_SIDE, 2)))
				 for kd in kinds]
		strips = rng.uniform(0, 100, (4, F.N_STRIP, 3)).astype(np.float32)
		out.append(NS(id=f"P{k:04d}", sides=sides, strips=strips))
	return out


def test_custos_memo_igual_ao_calculo_completo():
	"""2026-12-16: os custos do monte reaproveitados da chamada anterior (peças que saem, entram ou mudam) são os
	mesmos números, bit a bit, que o cálculo completo."""
	from src.encaixe import fit as F
	calib = F.FitCalibration()
	items = _itens_sinteticos(40)
	SO._MEMO.clear()
	SO.custos(items, calib, memo=True)
	mudada = list(items)
	mudada[7] = _itens_sinteticos(1, seed=99)[0]
	mudada[7].id = items[7].id
	novas = _itens_sinteticos(3, seed=5)
	for k, it in enumerate(novas):
		it.id = f"N{k}"
	for nova in (items[:5] + items[6:], items[3:], items + novas, mudada):
		m_inc, M_inc = SO.custos(nova, calib, memo=True)
		m_full, M_full = SO.custos(nova, calib)
		assert m_inc == m_full
		assert np.array_equal(M_inc, M_full)
		SO._MEMO.clear()
		SO.custos(items, calib, memo=True)
