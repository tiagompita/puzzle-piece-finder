"""Ronda 2026-12-02 «o céu parou», ponto 4: uma gémea ``ambigua`` numa zona sem ``dE_p90`` cuja imagem contradiz
claramente (ΔE > ``IMAGE_CONTRADICTS_DE``) deixa de ser proposta e vai para ``suprimidas``."""
from types import SimpleNamespace

from src.encaixe import query as Q, twin as T


class _Prof:
	def __init__(self):
		self._z = {"ceu": {"rows": [1, 14], "dE_p90": 50.0, "rotulo": "céu"},
				   "vale": {"rows": [28, 40], "dE_p90": None, "rotulo": "vale/aldeia"}}

	def zone_of(self, l, c):
		return "ceu" if l <= 14 else ("vale" if 28 <= l <= 40 else None)

	def zones(self):
		return self._z

	def zone_label(self, z):
		return self._z[z]["rotulo"]


def _pr():
	return SimpleNamespace(profile=_Prof(), pieces={"P1": SimpleNamespace(lote=9, n_no_lote=12)},
						   piece=lambda pid: SimpleNamespace(lote=9, n_no_lote=12))


def _res(decision, de):
	return {"decision": decision, "decision_shape": "ambigua",
			"candidates": [{"id": "P1", "d1_mm": 0.4, "image": {"dE": de}}, {"id": "P2", "d1_mm": 0.5, "image": None}]}


def test_contradiz_em_zona_sem_p90_acima_do_limiar():
	x = Q._image_contradiction(_pr(), "gemeo", _res("ambigua", 54.4), (36, 4), "P0148")
	assert x is not None and x["motivo"] == "imagem_contradiz" and x["piece"] == "P1" and x["cell"] == [36, 4]
	assert "a imagem contradiz" in x["reason"] and x["query"] == "P0148"


def test_nao_esconde_abaixo_do_limiar_nem_no_limiar():
	assert Q._image_contradiction(_pr(), "gemeo", _res("ambigua", 22.6), (36, 4), "Q") is None
	assert Q._image_contradiction(_pr(), "gemeo", _res("ambigua", Q.IMAGE_CONTRADICTS_DE), (36, 4), "Q") is None


def test_nao_mexe_em_zona_com_p90_nem_em_aceite_nem_sem_imagem():
	assert Q._image_contradiction(_pr(), "gemeo", _res("ambigua", 80.0), (5, 4), "Q") is None       # céu: p90 calibrado
	assert Q._image_contradiction(_pr(), "gemeo", _res("aceite", 80.0), (36, 4), "Q") is None
	assert Q._image_contradiction(_pr(), "gemeo", _res("ambigua", float("nan")), (36, 4), "Q") is None
	assert Q._image_contradiction(_pr(), "gemeo", _res("ambigua", None), (36, 4), "Q") is None
	assert Q._image_contradiction(_pr(), "gemeo", _res("ambigua", 80.0), (20, 4), "Q") is None      # célula fora das zonas


def _res_posto(decision, pct, passa):
	r = _res(decision, 18.0)
	r["candidates"][0]["image"]["rank"] = {"pct": pct, "q": 0.005, "passa": passa, "estado": "a_testar"}
	return r


def test_posto_da_imagem_acima_do_limite_suprime():
	"""Ronda 2026-12-16 «peças escuras»: P1848 (81 %) e P1890 (8 %) na relva, buscadas e recusadas pela cor."""
	for pct in (0.81, 0.08, 1.2 * Q.RANK_CONTRADICTS):
		x = Q._image_contradiction(_pr(), "gemeo", _res_posto("ambigua", pct, False), (36, 4), "Q")
		assert x is not None and x["motivo"] == "imagem_contradiz" and abs(x["posto"] - pct) < 1e-9
		assert "fica melhor noutras" in x["reason"]


def test_posto_abaixo_do_limite_ou_a_passar_nao_suprime():
	assert Q.RANK_CONTRADICTS == T.RANK_CONTRADICTS          # one limit, whoever reads it
	assert Q._image_contradiction(_pr(), "gemeo", _res_posto("ambigua", 0.8 * Q.RANK_CONTRADICTS, False), (36, 4), "Q") is None
	assert Q._image_contradiction(_pr(), "gemeo", _res_posto("ambigua", Q.RANK_CONTRADICTS, False), (36, 4), "Q") is None
	assert Q._image_contradiction(_pr(), "gemeo", _res_posto("ambigua", 0.004, True), (36, 4), "Q") is None
	assert Q._image_contradiction(_pr(), "gemeo", _res_posto("aceite", 0.5, False), (36, 4), "Q") is None
