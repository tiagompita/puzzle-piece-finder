"""Regra «fim da zona» (ronda 2026-12-02 «o céu parou»): desligada por omissão; só numa zona que o utilizador declarou toda
digitalizada (``calibration.buraco.fim_de_zona``) e onde a imagem decide; faixas medidas (``FIT_FAIXAS``); pausa própria."""
from types import SimpleNamespace

from src.encaixe import fit as F


class _Prof:
	def __init__(self, cal=None):
		self.calibration = cal or {}
		self._z = {"ceu": {"rows": [1, 14], "dE_p90": 50.0}, "montanha": {"rows": [15, 27], "dE_p90": None}}

	def has_zone_rows(self):
		return True

	def zone_of(self, l, c):
		return "ceu" if l <= 14 else ("montanha" if l <= 27 else None)

	def zones(self):
		return self._z


def test_desligada_por_omissao_e_lida_do_perfil():
	assert F.FitCalibration().fim_zonas == ()
	assert F.FitCalibration.from_profile(_Prof({"buraco": {"t_abs": 2.6}})).fim_zonas == ()
	assert "fim_zonas" not in F.FitCalibration.from_profile(_Prof({"buraco": {"t_abs": 2.6}})).to_dict()
	cal = F.FitCalibration.from_profile(_Prof({"buraco": {"t_abs": 2.6, "fim_de_zona": ["ceu"]}}))
	assert cal.fim_zonas == ("ceu",) and cal.to_dict()["fim_zonas"] == ["ceu"]


def test_faixas_medidas():
	cal = F.FitCalibration(t_abs=2.5)
	assert F.fim_band(2, 1.0, 1.2, cal) == 1.0
	assert F.fim_band(2, 1.0, 1.0, cal) == 1.0
	assert F.fim_band(1, 1.0, 1.2, cal) == 0.862
	assert F.fim_band(1, 1.0, 1.05, cal) == 0.768
	assert F.fim_band(2, 1.0, 1.35, cal) is None            # margem que testar_2a já mostra
	assert F.fim_band(3, 1.0, 1.1, cal) is None             # m >= 3: testar_3
	assert F.fim_band(1, 2.6, 2.7, cal) is None             # d1 > t_abs: fora da medição
	assert F.fim_band(1, 1.0, None, cal) is None            # sem 2.ª candidata
	assert F.fim_band(1, 1.0, 1.1, F.FitCalibration()) is None   # sem t_abs calibrado


def test_zona_tem_de_ser_declarada_e_a_imagem_decidir():
	prof = _Prof()
	on = F.FitCalibration(t_abs=2.5, fim_zonas=("ceu", "montanha"))
	assert F.fim_zone_ok(prof, (8, 10), on)
	assert not F.fim_zone_ok(prof, (16, 10), on)            # montanha declarada mas sem dE_p90: não medido
	assert not F.fim_zone_ok(prof, (8, 10), F.FitCalibration(t_abs=2.5))          # interruptor desligado
	assert not F.fim_zone_ok(prof, (8, 10), F.FitCalibration(t_abs=2.5, fim_zonas=("montanha",)))
	off = F.FitCalibration(t_abs=2.5, fim_zonas=("ceu",), testar_off=F.TESTAR_RULES)  # «testar: false» também a desliga
	assert not F.fim_zone_ok(prof, (8, 10), off)


def test_pausa_propria_a_9_falhas_em_20():
	ev = lambda a, regra: {"action": a, "origin": "buraco", "rank": 1, "regra": regra, "confianca": "sem", "t": "x"}
	pr = SimpleNamespace(events=lambda: [ev("hole_rejected", F.REGRA_FIM)] * 8 + [ev("hole_confirmed", F.REGRA_FIM)] * 11)
	c = F.rule_counter(pr, F.REGRA_FIM)
	assert not c["em_pausa"] and c["janela"]["max_falhas"] == F.FIM_MAX_FALHAS == 9
	pr = SimpleNamespace(events=lambda: [ev("hole_rejected", F.REGRA_FIM)] * 9)
	assert F.rule_counter(pr, F.REGRA_FIM)["em_pausa"]
	pr = SimpleNamespace(events=lambda: [ev("hole_rejected", "testar_2a")] * 3)
	assert F.rule_counter(pr, "testar_2a")["em_pausa"] and F.rule_counter(pr, "testar_2a")["janela"]["max_falhas"] == 3


def test_afetacao_poe_fim_na_camada_dos_que_nao_mostram_nada():
	"""Como medido: um buraco ``fim_zona`` compete pela peça na mesma camada que um buraco sem regra (o de menor J ganha)."""
	fim = {"cell": (1, 1), "m": 1, "confidence": "sem", "sugestao": F.REGRA_FIM, "ranking": [{"id": "A", "J": 1.2}],
		   "candidates": [{"id": "A", "J": 1.2, "rank": 1}]}
	nada = {"cell": (1, 3), "m": 1, "confidence": "sem", "sugestao": None, "ranking": [{"id": "A", "J": 1.0}],
			"candidates": [{"id": "A", "J": 1.0, "rank": 1}]}
	F.assign([fim, nada])
	assert nada["assigned"] == "A" and fim["assigned"] is None
	assert F._assign_tier(fim) == F._assign_tier(nada)


def test_cadeia_sem_fecho_tambem_para_pecas_postas_pelo_fim():
	"""Uma peça posta pela regra ``fim_zona`` com 1 vizinha, que ainda só tem essa, trava um cartão de 1 vizinha ao lado."""
	board = {(5, 5): "colocada", (5, 4): "colocada"}
	prof = SimpleNamespace(in_grid=lambda l, c: 1 <= l <= 47 and 1 <= c <= 64)
	pr = SimpleNamespace(profile=prof, piece=lambda pid: SimpleNamespace(celula=(5, 5)),
						 board={k: {"estado": board.get(k, "vazia")} for k in [(l, c) for l in range(1, 48) for c in range(1, 65)]})
	hole = {"m": 1, "cell": (5, 6), "sides": [{"piece": "X"}]}
	assert F.chain_open(pr, hole, {"X": F.REGRA_FIM}) == "X"
	assert F.chain_open(pr, hole, {"X": "alta"}) is None
