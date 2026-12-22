"""As caches do ranking dos buracos entre voltas (2026-12-15) não mudam o resultado.

``fit._ORIENT_MEMO`` (ΔE da orientação pela imagem), ``_Cache.dirs_memo`` (lados no tabuleiro das peças colocadas) e
``render._EDGE_HASH`` (hash da aresta pintada) só guardam o que já foi calculado: o ranking com elas, depois de uma
peça colocada, é igual ao de uma cache nova com as memórias vazias."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from src.encaixe import fit as F  # noqa: E402
from src.desenho import render as R  # noqa: E402
from test_server_alta import _alta_project  # noqa: E402


def _plain(r):
	return json.dumps({k: v for k, v in r.items() if k != "tiras"}, sort_keys=True, default=str)


def _fresh(pr, cal):
	F._ORIENT_MEMO.clear()
	R._EDGE_HASH.clear()
	return F.rank_all(pr, calib=cal, cache=F._Cache(pr, cal))


def test_memo_igual_ao_recalculo_completo(tmp_path):
	pr, ids = _alta_project(tmp_path)
	cal = F.calibration(pr)
	cache = F._Cache(pr, cal)
	r1 = F.rank_all(pr, calib=cal, cache=cache)
	assert "error" not in r1
	assert _plain(F.rank_all(pr, calib=cal, cache=cache)) == _plain(r1)       # 2.ª volta, tudo da memória
	h = next(x for x in r1["holes"] if x.get("candidates"))
	c = h["candidates"][0]
	pr.place(c["id"], tuple(h["cell"]), origin="buraco", theta_deg=c.get("theta_deg"))
	pr.save()
	r2 = F.rank_all(pr, calib=cal, cache=cache)
	assert _plain(r2) == _plain(_fresh(pr, cal))
	assert cache.dirs_memo                                                    # a memória foi usada


def test_progresso_acaba_numa_so_linha_quando_a_calibracao_muda(tmp_path):
	"""2026-12-22: no 1.º arranque depois de atualizar, as tiras e os lados em disco são de outra calibração; o total previsto não os contava
	todos e a linha «n/n» repetia-se por cada peça a mais (centenas de linhas no registo)."""
	pr, _ids = _alta_project(tmp_path)
	cal = F.calibration(pr)
	cache = F._Cache(pr, cal)
	F.rank_all(pr, calib=cal, cache=cache)
	assert cache.strips and not cache.strips_todo()
	cache.keys = {pid: "de antes" for pid in cache.keys}
	cache.profile_sha = "outro"                                                # os lados voltam a calcular-se
	assert set(cache.strips_todo()) == set(cache.involved())
	linhas = []
	F.rank_all(pr, calib=cal, cache=cache, progress=lambda n, N, secs: linhas.append((n, N)))
	assert linhas and linhas[0][0] == 0 and [n for n, N in linhas].count(linhas[0][1]) == 1


def test_lados_de_outro_perfil_contam_no_total_previsto(tmp_path):
	"""2026-12-22: no 1.º arranque depois de o perfil mudar só as tiras contavam: «990/990» a meio e depois minutos de silêncio."""
	pr, _ids = _alta_project(tmp_path)
	cal = F.calibration(pr)
	cache = F._Cache(pr, cal)
	assert set(cache.sides_todo()) == set(cache.involved())
	F.rank_all(pr, calib=cal, cache=cache)
	cache.save()
	F.SidesStore._stores.clear()                                               # outro arranque
	cache = F._Cache(pr, cal)
	assert not cache.sides_todo()
	F.SidesStore._stores.clear()
	cache = F._Cache(pr, cal)
	cache.profile_sha = "outro"
	assert set(cache.sides_todo()) == set(cache.involved())
