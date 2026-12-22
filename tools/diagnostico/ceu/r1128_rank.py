"""Ronda 2026-11-28: ranking de todos os buracos contra as soltas, com o ranking inteiro (só leitura, numa cópia).

O mesmo caminho de :func:`src.encaixe.fit.rank_all` (calibração do perfil, sigma do tabuleiro, rejeições), mas guarda o
ranking completo de cada buraco (``rank_all`` deita-o fora), a afetação conjunta e as sugestões ``alta``.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/r1128_rank.py <cópia do projeto> <saída.pkl>
"""
import pickle
import sys
import time

from src.encaixe import fit
from src.projeto.state import Project


def run(path):
	pr = Project.open(path)
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	dcache = {}
	t0 = time.time()
	sg = fit.board_sigma(pr, cache, dcache)
	holes = fit.hole_queries(pr, cache=cache, dcache=dcache)
	items = fit.pool_items(pr, cache=cache)
	cache.save()
	pa = fit.pool_arrays(items)
	rej = fit._rejected_for(pr)
	res = [fit.rank_hole(h, pa, calib=calib, sigma=sg["sigma"], top=10, exclude=rej.get(tuple(h.cell), ())) for h in holes]
	assigned = fit.assign(res)
	for r in res:
		r["ranking"] = r.get("ranking", [])[:60]
	alta = fit.alta_suggestions([dict(r, assigned=assigned.get(tuple(r["cell"]))) for r in res]) if res else []
	return {"holes": res, "sigma": sg["sigma"], "assigned": {tuple(c): p for c, p in assigned.items()},
			"alta": alta, "n_pool": len(items), "pool_ids": [it.id for it in items], "calib": calib.to_dict(),
			"segundos": round(time.time() - t0, 1)}


def main(argv=None):
	argv = argv or sys.argv[1:]
	out = run(argv[0])
	with open(argv[1], "wb") as f:
		pickle.dump(out, f)
	print(f"{len(out['holes'])} buracos, pool {out['n_pool']}, {out['segundos']} s, alta servidas {len(out['alta'])}")


if __name__ == "__main__":
	main()
