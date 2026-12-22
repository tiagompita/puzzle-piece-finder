"""Nível «a testar» (ronda 2026-12-01): as faixas novas não mudam as sugestões ``alta`` e ``uma_vizinha``.

A afetação por camadas põe as faixas depois das duas regras atuais; um buraco «a testar» só recebe uma peça que sobrou
delas. Prova: sobre buracos sintéticos aleatórios (custos, vizinhas e margens à sorte, peças partilhadas), as sugestões
``alta`` e ``uma_vizinha`` com o nível ligado são exatamente as de quando o nível está desligado (comportamento de antes).
"""
import copy
import random

import pytest

from src.encaixe import fit as F


def _holes(rnd, n_holes=40, n_pieces=25):
	cal = F.FitCalibration(t_abs=2.5, margin_one=1.5, testar_off=())
	out = []
	for h in range(n_holes):
		m = rnd.choice((1, 1, 2, 2, 3, 4))
		ids = rnd.sample([f"P{i:03d}" for i in range(n_pieces)], rnd.randint(2, 8))
		J = sorted(round(rnd.uniform(0.5, 3.0), 3) for _ in ids)
		ranking = [{"id": pid, "J": j, "rot": 0} for pid, j in zip(ids, J)]
		d1, d2 = J[0], J[1]
		out.append({"cell": (1 + h // 8, 1 + h % 8), "m": m, "d1": d1, "d2": d2, "margin": d2 / d1,
					"confidence": F.confidence(m, d1, d2, cal), "sugestao": F.suggestion_rule(m, d1, d2, cal),
					"ranking": ranking, "candidates": [{"id": e["id"], "J": e["J"], "rot": 0, "rank": i + 1}
														 for i, e in enumerate(ranking[:3])]})
	return out


def _shown(holes, rules):
	return {r: sorted((tuple(s["hole"]["cell"]), s["candidate"]["id"]) for s in F.suggestions(holes, r)) for r in rules}


@pytest.mark.parametrize("seed", range(30))
def test_alta_e_uma_vizinha_iguais_com_e_sem_o_nivel_a_testar(seed):
	rnd = random.Random(seed)
	new = _holes(rnd)
	old = copy.deepcopy(new)
	for h in old:                                   # antes: nenhum buraco «a testar» (o resto, camada final)
		if h["sugestao"] in F.TESTAR_RULES:
			h["sugestao"] = None
	assert any(h["sugestao"] in F.TESTAR_RULES for h in new)
	F.assign(new)
	F.assign(old)
	rules = (F.REGRA_ALTA, F.REGRA_UMA_VIZINHA)
	assert _shown(new, rules) == _shown(old, rules)


def test_a_testar_so_recebe_pecas_que_sobram():
	"""A 1.ª de um buraco «a testar» que um buraco «alta» também quer vai para o «alta»; o «a testar» fica sem cartão."""
	cal = F.FitCalibration(t_abs=2.5, margin_one=1.5)
	alta = {"cell": (1, 1), "m": 2, "d1": 1.2, "d2": 2.0, "margin": 2.0 / 1.2, "confidence": "alta", "sugestao": "alta",
			"ranking": [{"id": "A", "J": 1.2}, {"id": "B", "J": 2.0}], "candidates": [{"id": "A", "J": 1.2, "rank": 1}]}
	tst = {"cell": (1, 3), "m": 3, "d1": 1.0, "d2": 1.4, "margin": 1.4, "confidence": "media",
		   "sugestao": F.suggestion_rule(3, 1.0, 1.4, cal),
		   "ranking": [{"id": "A", "J": 1.0}, {"id": "C", "J": 1.4}], "candidates": [{"id": "A", "J": 1.0, "rank": 1}]}
	assert tst["sugestao"] == "testar_2a"
	F.assign([alta, tst])                           # por J sozinho, A iria para o «a testar» (1,0 < 1,2)
	assert alta["assigned"] == "A" and tst["assigned"] == "C"
	assert F.suggestions([alta, tst], "testar_2a") == []
	assert [s["candidate"]["id"] for s in F.suggestions([alta, tst], "alta")] == ["A"]


def test_contador_e_pausa_por_faixa():
	"""Cada faixa tem o seu contador e a sua pausa (3 rejeições nas últimas 20), independentes das outras regras."""
	class Pr:
		def __init__(self, evs):
			self.evs = evs

		def events(self):
			return self.evs
	ev = lambda a, regra: {"action": a, "origin": "buraco", "rank": 1, "regra": regra, "confianca": "media", "t": "x"}
	evs = [ev("hole_rejected", "testar_2a")] * 3 + [ev("hole_confirmed", "testar_1a")]
	pr = Pr(evs)
	c = F.rule_counter(pr, "testar_2a")
	assert c["em_pausa"] and c["falhas"] == 3
	assert not F.rule_counter(pr, "testar_1a")["em_pausa"] and F.rule_counter(pr, "testar_1a")["acertos"] == 1
	assert not F.rule_counter(pr, "uma_vizinha")["em_pausa"] and F.alta_counter(pr)["total"] == 0
	pr.evs = evs + [{"action": "holes_alta_resumed", "regra": "testar_2a", "t": "y"}]
	assert not F.rule_counter(pr, "testar_2a")["em_pausa"]
