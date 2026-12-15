"""As caches do ranking dos buracos entre voltas (2026-12-15) não mudam o resultado.

``fit._ORIENT_MEMO`` (ΔE da orientação pela imagem), ``_Cache.dirs_memo`` (lados no tabuleiro das peças colocadas) e
``render._EDGE_HASH`` (hash da aresta pintada) só guardam o que já foi calculado: o ranking com elas, depois de uma
peça colocada, é igual ao de uma cache nova com as memórias vazias."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from src import fit as F  # noqa: E402
from src import render as R  # noqa: E402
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
