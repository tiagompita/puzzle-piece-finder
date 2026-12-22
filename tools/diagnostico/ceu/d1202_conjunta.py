"""Ronda 2026-12-02 «o céu parou», ponto 2, medição B: a afetação conjunta sobe a precisão com π = 1?

Só leitura numa cópia (critérios fixados antes em privado/prompts/2026-12-02-ceu-parou.md). R ensaios (semente fixa); em cada
um, K peças colocadas da zona «ceu» na fronteira (com pelo menos uma célula vizinha vazia) saem do tabuleiro num
:class:`src.encaixe.especular.SpecProject` (eventos ``unplaced`` em memória: o log da cópia não muda) e voltam ao pool;
:func:`src.encaixe.fit.rank_all` (o do servidor) corre sobre esse estado com uma vista da cache (:func:`src.encaixe.especular.cache_view`).
Para as células das K com m >= 1 e d1 <= ``t_abs``, rótulo «a peça proposta == X»:

* V0: rank 1, sem afetação;
* V1: a afetação de hoje (:func:`src.encaixe.fit.assign` dentro do ``rank_all``): cartão só se ``assigned`` é o rank 1;
* V2: melhor-mútua: o rank 1 P de H e, entre todos os buracos da zona com m >= 1, o de menor custo para P é H.

O ranking completo de cada buraco (que o ``rank_all`` deita fora no fim) é apanhado embrulhando ``fit.assign``.
Também se guarda, para o ponto 3, cada buraco medido (m, d1, margem, regra de hoje, V0/V1/V2) em ``<saída>_buracos.json``.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1202_conjunta.py <cópia> <saída.json> [R] [K] [semente]
"""
import collections
import json
import sys
import time

import numpy as np

from src.encaixe import fit
from src.encaixe.especular import SpecProject, cache_view
from src.projeto.state import Project

SEED = 20261202          # B; B2 passes its own seed (5th argument)
BOOT = 2000
BANDS = ((0.0, 1.15), (1.15, 1.30), (1.30, 1.50), (1.50, float("inf")))


def band_of(mg):
	for lo, hi in BANDS:
		if lo <= mg < hi:
			return f"[{lo:.2f},{hi:.2f})"
	return None


def mclass(m):
	return "m=1" if m == 1 else ("m=2" if m == 2 else "m>=3")


def frontier(pr):
	prof = pr.profile
	out = []
	for p in pr.pieces.values():
		if p.estado != "colocada" or p.celula is None or not fit.uma_zone_ok(prof, p.celula):
			continue
		l, c = p.celula
		for dl, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
			q = (l + dl, c + dc)
			if prof.in_grid(*q) and pr.board[q]["estado"] != "colocada":
				out.append(p.id)
				break
	return sorted(out)


def prec(rows, key):
	sh = [r for r in rows if r[key] is not None]
	return (sum(r[key] for r in sh) / len(sh) if sh else None), len(sh)


def main(argv=None):
	argv = argv or sys.argv[1:]
	R = int(argv[2]) if len(argv) > 2 else 12
	K = int(argv[3]) if len(argv) > 3 else 30
	seed = int(argv[4]) if len(argv) > 4 else SEED
	t0 = time.time()
	base = Project.open(argv[0])
	prof = base.profile
	calib = fit.calibration(base)
	cache = fit._Cache(base, calib)
	evs = base.events()
	front = frontier(base)
	rng = np.random.default_rng(seed)
	captured = {}
	orig_assign = fit.assign

	def spy(results):
		captured["rk"] = {tuple(r["cell"]): list(r.get("ranking") or []) for r in results if "error" not in r}
		return orig_assign(results)
	fit.assign = spy
	rows = []
	try:
		for t in range(R):
			pick = list(rng.choice(front, size=min(K, len(front)), replace=False))
			spec = SpecProject(base, events=evs)
			cell_of = {}
			for X in pick:
				cell_of[X] = tuple(spec.piece(X).celula)
				spec.unplace(X)
			res = fit.rank_all(spec, calib=calib, cache=cache_view(cache, spec), top=3)
			if "error" in res:
				print("ensaio", t, res["error"])
				continue
			rk = captured["rk"]
			holes = {tuple(h["cell"]): h for h in res["holes"] if "error" not in h}
			zone_holes = [c for c in holes if fit.uma_zone_ok(prof, c)]
			best_hole = {}
			for c in zone_holes:
				for e in rk.get(c, []):
					b = best_hole.get(e["id"])
					if b is None or e["J"] < b[0]:
						best_hole[e["id"]] = (e["J"], c)
			for X, cell in cell_of.items():
				h = holes.get(cell)
				if h is None or not h.get("candidates") or h.get("d1") is None or h["d1"] > calib.t_abs or h.get("d2") is None:
					continue
				c0 = h["candidates"][0]["id"]
				ok = c0 == X
				asg = h.get("assigned")
				v1 = ok if asg in (None, c0) else None
				v2 = ok if best_hole.get(c0, (None, None))[1] == cell else None
				rows.append({"ensaio": t, "X": X, "cell": list(cell), "m": h["m"], "d1": h["d1"], "margem": h["margin"],
							 "regra_hoje": fit.suggestion_rule(h["m"], h["d1"], h["d2"], calib), "sugestao": h.get("sugestao"),
							 "c0": c0, "v0": ok, "v1": v1, "v2": v2, "x_rank": next((i + 1 for i, e in enumerate(rk.get(cell, [])) if e["id"] == X), None)})
			print(f"ensaio {t}: {len(pick)} tiradas, {sum(1 for r in rows if r['ensaio'] == t)} buracos medidos, {round(time.time() - t0)} s", flush=True)
	finally:
		fit.assign = orig_assign
	out = {"R": R, "K": K, "semente": seed, "n_fronteira": len(front), "n_buracos": len(rows), "t_abs": calib.t_abs, "total": {}, "c2b": {},
		   "celulas": {}}
	for v in ("v0", "v1", "v2"):
		p, n = prec(rows, v)
		out["total"][v] = {"precisao": (round(p, 3) if p is not None else None), "n_cartoes": n, "certas": sum(1 for r in rows if r[v])}
	trials = sorted({r["ensaio"] for r in rows})
	brng = np.random.default_rng(seed + 1)
	for v in ("v1", "v2"):
		diffs = []
		for _ in range(BOOT):
			pick = brng.choice(trials, size=len(trials), replace=True)
			rr = [r for tt in pick for r in rows if r["ensaio"] == tt]
			pv, _ = prec(rr, v)
			p0, _ = prec(rr, "v0")
			if pv is not None and p0 is not None:
				diffs.append(pv - p0)
		pv, _ = prec(rows, v)
		p0, _ = prec(rows, "v0")
		d = pv - p0
		lo, hi = float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))
		out["c2b"][v] = {"diferenca": round(d, 3), "ic95": [round(lo, 3), round(hi, 3)], "passa": bool(d >= 0.05 and lo > 0)}
	cells = collections.defaultdict(list)
	for r in rows:
		cells[(mclass(r["m"]), band_of(r["margem"]))].append(r)
	for (mc, b), rr in sorted(cells.items()):
		d = {"n": len(rr), "hoje_sem_regra": sum(1 for r in rr if r["regra_hoje"] is None)}
		for v in ("v0", "v1", "v2"):
			p, n = prec(rr, v)
			d[v] = {"n": n, "precisao": (round(p, 3) if p is not None else None)}
		out["celulas"][f"{mc} {b}"] = d
	out["segundos"] = round(time.time() - t0, 1)
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	with open(argv[1].rsplit(".", 1)[0] + "_buracos.json", "w", encoding="utf-8") as f:
		json.dump(rows, f, ensure_ascii=False, indent=0)
	print("total", out["total"])
	print("c2b", out["c2b"])
	for k, v in out["celulas"].items():
		print(k, v)
	print("segundos", out["segundos"])


if __name__ == "__main__":
	main()
