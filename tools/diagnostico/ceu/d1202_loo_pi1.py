"""Ronda 2026-12-02 «o céu parou», ponto 2, medição A: leave-one-out independente do céu com π = 1.

Só leitura numa cópia. Cada peça colocada X da zona «ceu» (zona com ``dE_p90``) sai do tabuleiro
(``fit.hole_queries(exclude_piece=X)``); para cada subconjunto não vazio das vizinhas reais (m = 1..4) o custo conjunto
(``fit.joint_costs``) contra o pool de hoje (``fit.pool_ids``) com X. Rótulo: rank 1 == X. Precisão do rank 1 por m-classe
(1, 2, >= 3) e faixa de margem ([0, 1.15), [1.15, 1.30), [1.30, 1.50), >= 1.50), só d1 <= ``t_abs``; IC 95 % por
bootstrap das peças (as amostras da mesma peça não são independentes). Critérios em privado/prompts/2026-12-02-ceu-parou.md.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1202_loo_pi1.py <cópia> <saída.json>
"""
import collections
import itertools
import json
import sys
import time

import numpy as np

from src.encaixe import fit
from src.projeto.state import Project

BANDS = ((0.0, 1.15), (1.15, 1.30), (1.30, 1.50), (1.50, float("inf")))
BOOT = 2000
SEED = 20261202


def band_of(mg):
	for lo, hi in BANDS:
		if lo <= mg < hi:
			return f"[{lo:.2f},{hi:.2f})"
	return None


def mclass(m):
	return "m=1" if m == 1 else ("m=2" if m == 2 else "m>=3")


def boot_ci(rows, rng):
	"""IC 95 % da precisão por bootstrap das peças X."""
	by = collections.defaultdict(list)
	for r in rows:
		by[r["X"]].append(r["ok"])
	keys = list(by)
	if len(keys) < 2:
		return None
	vals = []
	for _ in range(BOOT):
		pick = rng.integers(0, len(keys), len(keys))
		k = sum(sum(by[keys[i]]) for i in pick)
		n = sum(len(by[keys[i]]) for i in pick)
		vals.append(k / n)
	return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)]


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	prof = pr.profile
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache)["sigma"]
	pool_ids = fit.pool_ids(pr)
	sky = [p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula is not None and fit.uma_zone_ok(prof, p.celula)]
	items = fit.pool_items(pr, pieces=pool_ids + sky, cache=cache)
	pa = fit.pool_arrays(items)
	pos = {pid: i for i, pid in enumerate(pa.ids)}
	pool_idx = np.array([pos[p] for p in pool_ids if p in pos])
	rows = []
	for X in sky:
		if X not in pos:
			continue
		qs = fit.hole_queries(pr, cells=[tuple(pr.piece(X).celula)], exclude_piece=X, cache=cache, dcache=dcache)
		if not qs:
			continue
		q = qs[0]
		ids = np.append(pool_idx, pos[X])
		for k in range(1, len(q.sides) + 1):
			for sub in itertools.combinations(q.sides, k):
				h = fit.HoleQuery(cell=q.cell, sides=list(sub), zone=q.zone, f_required=q.f_required)
				J, _rot, _per, _xs = fit.joint_costs(h, pa, calib, sigma)
				v = J[ids]
				fin = np.isfinite(v)
				if fin.sum() < 2:
					continue
				order = ids[fin][np.argsort(v[fin], kind="stable")]
				d1, d2 = float(J[order[0]]), float(J[order[1]])
				if d1 > calib.t_abs:
					continue
				mg = d2 / max(d1, fit.MIN_D1)
				rows.append({"X": X, "m": k, "d1": d1, "margem": mg, "ok": bool(order[0] == pos[X]),
							 "regra": fit.suggestion_rule(k, d1, d2, calib)})
	rng = np.random.default_rng(SEED)
	out = {"segundos": None, "n_pool": int(len(pool_idx)), "n_ceu_colocadas": len(sky), "n_amostras": len(rows),
		   "t_abs": calib.t_abs, "celulas": {}, "por_m": {}, "regra_hoje_none": {}}
	cells = collections.defaultdict(list)
	for r in rows:
		cells[(mclass(r["m"]), band_of(r["margem"]))].append(r)
	for (mc, b), rr in sorted(cells.items()):
		k = sum(r["ok"] for r in rr)
		out["celulas"][f"{mc} {b}"] = {"n": len(rr), "n_pecas": len({r['X'] for r in rr}), "certas": k,
									  "precisao": round(k / len(rr), 3), "ic95_boot_pecas": boot_ci(rr, rng)}
	for mc in ("m=1", "m=2", "m>=3"):
		rr = [r for r in rows if mclass(r["m"]) == mc]
		if rr:
			out["por_m"][mc] = {"n": len(rr), "precisao": round(sum(r["ok"] for r in rr) / len(rr), 3), "ic95": boot_ci(rr, rng)}
		rn = [r for r in rr if r["regra"] is None]
		if rn:
			out["regra_hoje_none"][mc] = {"n": len(rn), "precisao": round(sum(r["ok"] for r in rn) / len(rn), 3), "ic95": boot_ci(rn, rng)}
	out["segundos"] = round(time.time() - t0, 1)
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	for k, v in out["celulas"].items():
		print(k, v)
	print("por_m", out["por_m"])
	print("sem regra hoje", out["regra_hoje_none"])
	print("amostras", len(rows), "segundos", out["segundos"])


if __name__ == "__main__":
	main()
