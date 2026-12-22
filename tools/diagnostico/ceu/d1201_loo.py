"""Ronda 2026-12-01 «nível a testar»: leave-one-out das colocadas do céu com 1 a 4 vizinhas (pontos A(3), A(4) e B).

Só leitura numa cópia. Cada peça colocada X do céu sai do tabuleiro (``fit.hole_queries(exclude_piece=X)``); para cada
subconjunto não vazio das vizinhas reais (m = 1..4) calcula o custo conjunto contra o pool atual (``fit.pool_ids``) com X
(«presente») e sem X («ausente»): d1, d2, margem e o rank de X. Depois:

* A(3): P(d1 > t_abs ou nenhuma finita | presente) e | ausente, por m;
* A(4): m >= 3, d1 <= t_abs, margem < margin_min: top-1 com a peça presente, contra a «alta» (m >= 2, margem >= margin_min);
* B: por faixa do nível «a testar» (fronteiras fixadas antes, ``privado/prompts/2026-12-01-nivel-a-testar.md``):
  P(mostra | presente), P(certo | mostra), P(mostra | ausente) e a precisão com a peça no pool em fração pi
  (pi P(mostra|pres) P(certo|mostra) / (pi P(mostra|pres) + (1 - pi) P(mostra|aus))). A afetação conjunta não entra.

Estratos: peças de lotes (fonte ``log``, as que faltam são todas de lotes) e todas.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201_loo.py <cópia> <saída.json>
"""
import itertools
import json
import math
import pickle
import sys
import time

import numpy as np

from src.encaixe import fit
from src.projeto.state import Project

PIS = (0.5, 0.78, 0.9)
PI_REF = 0.78
# faixas fixadas antes de medir (nome, m_min, m_max, margem_min_incl, margem_max_excl); None = margin_min / margin_one
FAIXAS = (("testar_2a", 2, 4, 1.30, None), ("testar_2b", 2, 4, 1.15, 1.30), ("testar_2c", 2, 4, 0.0, 1.15),
		  ("testar_1a", 1, 1, 1.30, None), ("testar_1b", 1, 1, 1.15, 1.30))


def wilson(k, n, z=1.96):
	if n == 0:
		return (None, None)
	p = k / n
	d = 1 + z * z / n
	c = p + z * z / (2 * n)
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
	return (round((c - h) / d, 3), round((c + h) / d, 3))


def stats_from(J, idx_pool, x):
	ids = idx_pool if x is None else np.append(idx_pool, x)
	v = J[ids]
	fin = np.isfinite(v)
	if not fin.any():
		return None, None, None, None
	order = ids[fin][np.argsort(v[fin], kind="stable")]
	d1 = float(J[order[0]])
	d2 = float(J[order[1]]) if len(order) > 1 else None
	m = d2 / max(d1, fit.MIN_D1) if d2 is not None else None
	rk = None
	if x is not None:
		w = np.where(order == x)[0]
		rk = int(w[0]) + 1 if len(w) else None
	return d1, d2, m, rk


def rates(rows, show, key_ok=lambda st: st[3] == 1):
	"""P(mostra|pres), P(certo|mostra), P(mostra|aus), precisão por pi."""
	n = len(rows)
	if not n:
		return None
	shp = [r for r in rows if show(r["m"], r["p"])]
	ok = sum(1 for r in shp if key_ok(r["p"]))
	sha = sum(1 for r in rows if show(r["m"], r["a"]))
	ps, pa = len(shp) / n, sha / n
	pc = ok / len(shp) if shp else None
	d = {"n": n, "n_pecas": len({r["X"] for r in rows}), "n_mostra_presente": len(shp), "certas": ok,
		 "P_mostra_presente": round(ps, 3), "P_certo_se_mostra": (round(pc, 3) if pc is not None else None),
		 "ic_certo": wilson(ok, len(shp)), "P_mostra_ausente": round(pa, 3)}
	for pi in PIS:
		den = pi * ps + (1 - pi) * pa
		d[f"precisao_pi{pi}"] = round(pi * ps * (pc or 0) / den, 3) if den else None
	return d


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	prof = pr.profile
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache)["sigma"]
	t_abs, mmin, mone = calib.t_abs, calib.margin_min, calib.margin_one
	pool_ids = fit.pool_ids(pr)
	sky = [p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula is not None and fit.uma_zone_ok(prof, p.celula)]
	fonte = {c["peca_id"]: c["fonte"] for lc, c in pr.board.iter_cells() if c["estado"] == "colocada"}
	items = fit.pool_items(pr, pieces=pool_ids + sky, cache=cache)
	pa = fit.pool_arrays(items)
	pos = {pid: i for i, pid in enumerate(pa.ids)}
	pool_idx = np.array([pos[p] for p in pool_ids if p in pos])
	samples = []
	for X in sky:
		if X not in pos:
			continue
		qs = fit.hole_queries(pr, cells=[tuple(pr.piece(X).celula)], exclude_piece=X, cache=cache, dcache=dcache)
		if not qs:
			continue
		q = qs[0]
		for k in range(1, len(q.sides) + 1):
			for sub in itertools.combinations(q.sides, k):
				h = fit.HoleQuery(cell=q.cell, sides=list(sub), zone=q.zone, f_required=q.f_required)
				J, _rot, _per, _xs = fit.joint_costs(h, pa, calib, sigma)
				samples.append({"X": X, "fx": fonte.get(X), "m": k, "m_real": len(q.sides),
								"p": stats_from(J, pool_idx, pos[X]), "a": stats_from(J, pool_idx, None)})
	t_loo = time.time() - t0

	def over(st):
		return st[0] is None or st[0] > t_abs

	def alta(m, st):
		return m >= 2 and st[0] is not None and st[0] <= t_abs and st[2] is not None and st[2] >= mmin

	def uma(m, st):
		return m == 1 and st[0] is not None and st[0] <= t_abs and st[2] is not None and st[2] >= mone

	def faixa(nome, lo_m, hi_m, lo, hi):
		hi = hi if hi is not None else (mmin if lo_m >= 2 else mone)

		def f(m, st):
			return lo_m <= m <= hi_m and st[0] is not None and st[0] <= t_abs and st[2] is not None and lo <= st[2] < hi
		return f

	def m3_baixa(m, st):
		return m >= 3 and st[0] is not None and st[0] <= t_abs and st[2] is not None and st[2] < mmin

	out = {"segundos_loo": round(t_loo, 1), "n_pool": int(len(pool_idx)), "n_ceu_colocadas": len(sky), "n_amostras": len(samples),
		   "calib": {"t_abs": t_abs, "margin_min": mmin, "margin_one": mone}, "A3": {}, "A4": {}, "B": {}, "ref": {}}
	for fx in ("log", "todas"):
		S = [r for r in samples if fx == "todas" or r["fx"] == fx]
		for m in (1, 2, 3, 4):
			rows = [r for r in S if r["m"] == m]
			if not rows:
				continue
			fp = sum(1 for r in rows if over(r["p"])) / len(rows)
			fa = sum(1 for r in rows if over(r["a"])) / len(rows)
			post = (PI_REF * fp / (PI_REF * fp + (1 - PI_REF) * fa)) if (fp + fa) else None
			out["A3"][f"X={fx} m={m}"] = {"n": len(rows), "P_d1>t_abs_presente": round(fp, 3),
										  "ic_presente": wilson(sum(1 for r in rows if over(r['p'])), len(rows)),
										  "P_d1>t_abs_ausente": round(fa, 3),
										  "P_presente_se_d1>t_abs_pi0.78": (round(post, 3) if post is not None else None)}
		out["ref"][f"alta X={fx}"] = rates(S, alta)
		out["ref"][f"uma_vizinha X={fx}"] = rates(S, uma)
		out["A4"][f"m>=3 margem<min X={fx}"] = rates(S, m3_baixa)
		out["A4"][f"alta m>=3 X={fx}"] = rates([r for r in S if r["m"] >= 3], alta)
		for nome, lo_m, hi_m, lo, hi in FAIXAS:
			out["B"][f"{nome} X={fx}"] = rates(S, faixa(nome, lo_m, hi_m, lo, hi))
			out["B"][f"{nome} X={fx} top3"] = rates(S, faixa(nome, lo_m, hi_m, lo, hi), key_ok=lambda st: st[3] is not None and st[3] <= 3)
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	with open(argv[1].replace(".json", "_amostras.pkl"), "wb") as f:
		pickle.dump(samples, f)
	for sec in ("A3", "ref", "A4", "B"):
		for k, v in out[sec].items():
			print(sec, k, v)
	print("segundos", round(time.time() - t0, 1), "amostras", len(samples))


if __name__ == "__main__":
	main()
