"""Critérios da validação das juntas (ronda 2026-12-03, ``tools/diagnostico/juntas/validacao/analise.py``) com respostas
sintéticas: a tabela do critério 1 nos limites, «fundo» como mau, escolha por tipo (só uma, as duas, empate -> B,
nenhuma -> hoje), mistura, sem decisão por poucas respostas ou «não sei» a mais, ressalvas, consistência das repetições
e o Wilson 95 % com a frase no texto.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "diagnostico", "juntas", "validacao"))
import analise as AN  # noqa: E402


def _amostra(n=None, estratos=None, reps=()):
	"""``n = {classe: k}`` peças por classe; ``estratos = {pid: estrato}``; ``reps = [(item_rep, item_orig)]``."""
	n = n or {"clara": 6, "escura": 6, "verde": 6}
	pecas, itens = {}, []
	i = 0
	for cl, k in n.items():
		for j in range(k):
			pid = f"{cl[0].upper()}{j:02d}"
			pecas[pid] = {"classe": cl, "estrato": (estratos or {}).get(pid, cl + "s")}
			i += 1
			itens.append({"item": f"i{i:02d}", "ordem": i, "pid": pid, "rep_de": None})
	por = {it["item"]: it for it in itens}
	for rep, orig in reps:
		i += 1
		itens.append({"item": rep, "ordem": i, "pid": por[orig]["pid"], "rep_de": orig})
	return {"itens": itens, "pecas": pecas}


def _items(am, classe):
	return [it["item"] for it in am["itens"] if not it["rep_de"] and am["pecas"][it["pid"]]["classe"] == classe]


def _fill(resp, items, versao, bons, maus, mau=None, neutro="nao_sei"):
	"""Os primeiros ``bons`` itens bons, os ``maus`` seguintes maus, o resto neutro."""
	b = {"A": "recorte_certo", "B": "bom"}[versao]
	m = mau or {"A": "corta", "B": "linha_falsa"}[versao]
	for k, it in enumerate(items):
		resp[(it, versao)] = b if k < bons else m if k < bons + maus else neutro


@pytest.mark.parametrize("bons,maus,ok", [
	(6, 0, True), (5, 1, False),                 # 6 não neutras: 0 maus tolerados (5/6 = 0,83 falha)
	(6, 1, True),                                # 7 com 1
	(12, 1, True), (11, 2, False),               # 13 com 1 passa, com 2 falha
	(12, 2, True), (11, 3, False),               # 14 com 2 passa, com 3 falha
	(17, 2, True), (16, 3, False),               # 19
	(5, 0, False),                               # < 6
])
def test_tabela_do_criterio_1(bons, maus, ok):
	assert AN.passa(bons, maus) is ok


def test_tabela_maus_tolerados_por_n():
	tol = {n: max(m for m in range(n + 1) if AN.passa(n - m, m)) for n in range(6, 20)}
	assert tol[6] == 0 and all(tol[n] == 1 for n in range(7, 14)) and all(tol[n] == 2 for n in range(14, 20))


def test_fundo_conta_como_mau_e_entra_no_diagnostico():
	am = _amostra()
	resp = {}
	for cl in ("clara", "escura", "verde"):
		_fill(resp, _items(am, cl), "A", 6, 0)
		_fill(resp, _items(am, cl), "B", 6, 0)
	resp[(_items(am, "escura")[0], "A")] = "fundo"
	res = AN.analisar(am, resp)
	e = res["tipos"]["escuras"]["versoes"]["A"]
	assert e["maus"] == 1 and e["estado"] == "falha" and e["fundo"] == 1
	assert res["diagnostico_A"]["escuras"] == {"corta": 0, "sombra": 0, "fundo": 1}


def test_escolha_por_tipo_e_mistura():
	am = _amostra()
	resp = {}
	cl, es, ve = (_items(am, c) for c in ("clara", "escura", "verde"))
	_fill(resp, cl, "A", 6, 0); _fill(resp, cl, "B", 4, 2)          # claras: só A passa
	_fill(resp, es, "A", 3, 3); _fill(resp, es, "B", 6, 0)          # escuras: só B passa
	_fill(resp, ve, "A", 6, 0); _fill(resp, ve, "B", 6, 0)          # verdes: as duas, empate -> B
	res = AN.analisar(am, resp)
	assert [res["tipos"][t]["escolha"] for t in AN.TIPOS] == ["A", "B", "B"]
	assert "empate" in res["tipos"]["verdes"]["motivo"]
	assert res["global"]["resultado"] == "mistura" and res["global"]["por_tipo"] == {"claras": "A", "escuras": "B", "verdes": "B"}


def test_as_duas_passam_ganha_a_com_mais_bons():
	am = _amostra(n={"clara": 8, "escura": 6, "verde": 6})
	resp = {}
	cl = _items(am, "clara")
	_fill(resp, cl, "A", 8, 0); _fill(resp, cl, "B", 7, 1)         # A 8/8, B 7/8 (0,875 passa)
	for c in ("escura", "verde"):
		_fill(resp, _items(am, c), "A", 6, 0); _fill(resp, _items(am, c), "B", 6, 0)
	res = AN.analisar(am, resp)
	assert res["tipos"]["claras"]["escolha"] == "A"
	assert res["global"]["resultado"] == "mistura"


def test_nenhuma_passa_fica_hoje_e_hoje_em_todos_nada_muda():
	am = _amostra()
	resp = {}
	for c in ("clara", "escura", "verde"):
		_fill(resp, _items(am, c), "A", 3, 3); _fill(resp, _items(am, c), "B", 4, 2)
	res = AN.analisar(am, resp)
	assert all(res["tipos"][t]["escolha"] == "hoje" for t in AN.TIPOS)
	assert res["global"]["resultado"] == "nada_muda" and res["global"]["propor_ligar"] is False


def test_mesma_versao_nos_tres_tipos():
	am = _amostra()
	resp = {}
	for c in ("clara", "escura", "verde"):
		_fill(resp, _items(am, c), "A", 4, 2); _fill(resp, _items(am, c), "B", 6, 0)
	res = AN.analisar(am, resp)
	assert res["global"]["resultado"] == "B" and res["global"]["propor_ligar"] is True


def test_nao_sei_a_mais_e_poucas_respostas_sem_decisao():
	am = _amostra(n={"clara": 9, "escura": 6, "verde": 6})
	resp = {}
	cl = _items(am, "clara")
	_fill(resp, cl, "A", 6, 0)        # 6 bons + 3 «não sei»: 3 = ⅓ das 9 -> ainda decide
	_fill(resp, cl, "B", 6, 0)
	for c in ("escura", "verde"):
		_fill(resp, _items(am, c), "A", 6, 0); _fill(resp, _items(am, c), "B", 6, 0)
	res = AN.analisar(am, resp)
	assert res["tipos"]["claras"]["escolha"] == "B"
	# um «não sei» a mais nas claras (4 > 3) -> sem decisão nesse tipo e no global
	resp[(cl[5], "A")] = "nao_sei"
	res = AN.analisar(am, resp)
	assert res["tipos"]["claras"]["escolha"] is None and res["tipos"]["claras"]["versoes"]["A"]["estado"] == "sem_decisao"
	assert res["global"]["resultado"] == "sem_decisao" and res["global"]["tipos_sem_decisao"] == ["claras"]
	# sem resposta também é neutro: escuras com 5 respondidas
	del resp[(_items(am, "escura")[0], "B")]
	res = AN.analisar(am, resp)
	assert res["tipos"]["escuras"]["versoes"]["B"]["estado"] == "sem_decisao"


def test_ressalvas_duvida_e_nuvens():
	am = _amostra(n={"clara": 12, "escura": 6, "verde": 6},
				  estratos={"C00": "duvida", "C01": "duvida", "C02": "duvida", "C03": "nuvens", "C04": "nuvens", "C05": "nuvens"})
	resp = {}
	cl = _items(am, "clara")              # i01..i12 = C00..C11
	for k, it in enumerate(cl):
		resp[(it, "A")] = "recorte_certo"
		resp[(it, "B")] = "bom"
	resp[(cl[0], "B")] = "linha_falsa"    # 2 maus em dúvidas em B (10/12 = 0,83 falha em B)
	resp[(cl[1], "B")] = "linha_falsa"
	resp[(cl[3], "A")] = "sombra"         # nuvens em A: 2/3 bons -> as nuvens falham; A 11/12 passa
	for c in ("escura", "verde"):
		_fill(resp, _items(am, c), "A", 6, 0); _fill(resp, _items(am, c), "B", 6, 0)
	res = AN.analisar(am, resp)
	t = res["tipos"]["claras"]
	assert t["escolha"] == "A" and "as nuvens falham em A" in t["ressalvas"]
	assert res["global"]["propor_ligar"] is False
	assert res["tipos"]["claras"]["versoes"]["B"]["duvida"]["maus"] == 2


def test_ressalva_duvida_na_versao_escolhida():
	am = _amostra(n={"clara": 14, "escura": 6, "verde": 6}, estratos={"C00": "duvida", "C01": "duvida"})
	resp = {}
	cl = _items(am, "clara")
	_fill(resp, cl, "A", 14, 0)
	resp[(cl[0], "A")] = "corta"
	resp[(cl[1], "A")] = "fundo"                       # 12/14 passa, os 2 maus nas dúvidas
	_fill(resp, cl, "B", 0, 14)                        # B falha
	for c in ("escura", "verde"):
		_fill(resp, _items(am, c), "A", 6, 0); _fill(resp, _items(am, c), "B", 4, 2)
	res = AN.analisar(am, resp)
	t = res["tipos"]["claras"]
	assert t["escolha"] == "A" and t["ressalvas"] == ["rever as peças de dúvida antes de ligar"]
	assert res["duvida"]["A"]["maus"] == 2
	assert res["global"]["resultado"] == "A" and res["global"]["propor_ligar"] is False


def test_consistencia_das_repeticoes():
	am = _amostra(reps=[("r1", "i01"), ("r2", "i07"), ("r3", "i13")])
	resp = {}
	for c in ("clara", "escura", "verde"):
		_fill(resp, _items(am, c), "A", 6, 0); _fill(resp, _items(am, c), "B", 6, 0)
	resp[("r1", "A")] = "corta"           # muda de bom para mau
	resp[("r2", "A")] = "recorte_certo"; resp[("r2", "B")] = "nao_sei"     # neutro não conta como mudança
	resp[("r3", "B")] = "bom"
	res = AN.analisar(am, resp)
	assert res["consistencia"]["n_muda"] == 1 and not res["global"]["inconsistente"]
	assert res["global"]["resultado"] == "B" and res["global"]["propor_ligar"] is True   # as repetições não contam nos tipos
	resp[("r3", "B")] = "linha_falsa"
	res = AN.analisar(am, resp)
	assert res["consistencia"]["n_muda"] == 2 and res["global"]["inconsistente"] and res["global"]["propor_ligar"] is False
	assert "inconsistente" in AN.texto(res)


def test_wilson_e_a_frase_no_texto():
	lo, hi = AN.wilson(6, 6)
	assert lo == pytest.approx(0.6097, abs=1e-3) and hi == 1.0
	lo, hi = AN.wilson(12, 14)
	assert lo == pytest.approx(0.6006, abs=1e-3) and hi == pytest.approx(0.9599, abs=1e-3)
	assert AN.wilson(0, 0) is None
	am = _amostra()
	resp = {}
	for c in ("clara", "escura", "verde"):
		_fill(resp, _items(am, c), "A", 6, 0); _fill(resp, _items(am, c), "B", 5, 1)
	tx = AN.texto(AN.analisar(am, resp, {"i01": "linha escura em cima"}))
	assert tx.count(AN.FRASE) == 6                                         # 3 tipos × 2 versões
	assert "Wilson 95 % [61 %, 100 %]" in tx
	assert "nota i01" in tx and "linha escura em cima" in tx
