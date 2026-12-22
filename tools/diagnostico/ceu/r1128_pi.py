"""Ronda 2026-11-28 (c): pi alto? porque é que os buracos reais do céu parecem «peça ausente» (só leitura, numa cópia).

Mede, sem mudar regras:

1. leave-one-out (LOO) nas colocadas do céu, com 1 e 2 vizinhas (subconjuntos das vizinhas reais), com a peça no pool
   («presente») e sem ela («ausente»), estratificado pela fonte da peça (lote ``log`` / ``legado_scan``) e da vizinha;
   o mesmo com o pool reduzido a N (curva margem vs N);
2. mistura: os buracos reais do céu como pi*presente + (1-pi)*ausente, por máxima verosimilhança num histograma
   (d1, margem), com o «presente» de cada estrato;
3. duplicados não marcados: soltas com forma quase igual (``free_dist`` < 0,40 mm) e cor parecida a outra solta ou a uma
   colocada; nos buracos reais, quantas vezes a 2.ª candidata é um duplicado da 1.ª (margem baixa por isso);
4. zona: kNN de cor (mean_lab, k = 7) treinado nas colocadas; soltas «céu» contra células vazias do céu; candidatas de
   outra zona no top-3 dos buracos do céu;
5. precisão da opção (b) (m = 1, margem >= 1,5, d1 <= t_abs) e do top-3 em todas as m = 1, para pi em 0,5..0,95.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/r1128_pi.py <cópia> <rank.pkl> <saída.json>
"""
import collections
import itertools
import json
import math
import pickle
import random
import sys
import time

import numpy as np

from src.encaixe import fit
from src.leitura.shape import free_dist
from src.projeto.state import Project

T_DUP = 0.40          # re-scan da mesma peça 0,27 mm; peças distintas colocadas >= 0,52 (CEU §1)
DE_DUP = 8.0          # cor parecida (a gémea do céu é relva/vale: cor muito diferente)
NS = (60, 120, 250, None)
REPS = 5


def wilson(k, n, z=1.96):
	if n == 0:
		return (None, None)
	p = k / n
	d = 1 + z * z / n
	c = p + z * z / (2 * n)
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
	return (round((c - h) / d, 3), round((c + h) / d, 3))


def stats_from(J, idx_pool, x):
	"""d1, d2, margem e rank de x (None se ausente) sobre os índices idx_pool (+ x se não None)."""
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


def shown_b(d1, m, calib):
	return d1 is not None and m is not None and d1 <= calib.t_abs and m >= calib.margin_min


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	R = pickle.load(open(argv[1], "rb"))
	prof = pr.profile
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache)["sigma"]
	loose_ids = [p.id for p in pr.loose_pieces()]
	sky_placed = [p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula is not None
				  and prof.zone_of(*p.celula) == "ceu"]
	fonte = {}
	for lc, c in pr.board.iter_cells():
		if c["estado"] == "colocada":
			fonte[c["peca_id"]] = c["fonte"]
	items = fit.pool_items(pr, pieces=loose_ids + sky_placed, cache=cache)
	pa = fit.pool_arrays(items)
	pos = {pid: i for i, pid in enumerate(pa.ids)}
	loose_idx = np.array([pos[p] for p in loose_ids if p in pos])
	rnd = random.Random(1128)

	# ---------------- 1. LOO
	samples = []
	for X in sky_placed:
		if X not in pos:
			continue
		qs = fit.hole_queries(pr, cells=[tuple(pr.piece(X).celula)], exclude_piece=X, cache=cache, dcache=dcache)
		if not qs:
			continue
		q = qs[0]
		subsets = [[s] for s in q.sides] + [list(c) for c in itertools.combinations(q.sides, 2)]
		for sub in subsets:
			h = fit.HoleQuery(cell=q.cell, sides=sub, zone=q.zone, f_required=q.f_required)
			J, rot, per, xs = fit.joint_costs(h, pa, calib, sigma)
			x = pos[X]
			p_ = stats_from(J, loose_idx, x)
			a_ = stats_from(J, loose_idx, None)
			row = {"X": X, "fx": fonte.get(X), "m": len(sub), "fv": "+".join(sorted({fonte.get(s.piece_id) or "?" for s in sub})),
				   "p": p_, "a": a_}
			if len(sub) == 1:
				row["N"] = {}
				for N in NS[:-1]:
					rr = []
					for _ in range(REPS):
						sub_idx = np.array(rnd.sample(list(loose_idx), N))
						rr.append((stats_from(J, sub_idx, x), stats_from(J, sub_idx, None)))
					row["N"][N] = rr
			samples.append(row)
	t_loo = time.time() - t0

	def agg(rows, key="p"):
		n = len(rows)
		top1 = sum(1 for r in rows if r[key][3] == 1)
		top3 = sum(1 for r in rows if r[key][3] is not None and r[key][3] <= 3)
		show = [r for r in rows if shown_b(r[key][0], r[key][2], calib)]
		ms = [r[key][2] for r in rows if r[key][2] is not None]
		d1s = [r[key][0] for r in rows if r[key][0] is not None]
		return {"n": n, "top1": round(top1 / n, 3) if n else None, "top3": round(top3 / n, 3) if n else None,
				"p_show_b": round(len(show) / n, 3) if n else None,
				"top1_se_mostra": round(sum(1 for r in show if r[key][3] == 1) / len(show), 3) if show else None,
				"margem_mediana": round(float(np.median(ms)), 3) if ms else None,
				"d1_mediana": round(float(np.median(d1s)), 3) if d1s else None}

	strata = collections.defaultdict(list)
	for r in samples:
		strata[(r["m"], "todas", "todas")].append(r)
		strata[(r["m"], r["fx"], "todas")].append(r)
		strata[(r["m"], r["fx"], r["fv"])].append(r)
	loo = {f"m{k[0]} X={k[1]} viz={k[2]}": {"presente": agg(v, "p"), "ausente": agg(v, "a")} for k, v in sorted(strata.items(), key=str)}

	# curva por N (m = 1)
	curve = {}
	for fx in ("log", "legado_scan"):
		rows = [r for r in samples if r["m"] == 1 and r["fx"] == fx]
		for N in NS[:-1]:
			pres = [rr[0] for r in rows for rr in r["N"][N]]
			abs_ = [rr[1] for r in rows for rr in r["N"][N]]
			curve[f"{fx} N={N}"] = {
				"top1": round(np.mean([p[3] == 1 for p in pres]), 3),
				"p_show_b_presente": round(np.mean([shown_b(p[0], p[2], calib) for p in pres]), 3),
				"p_show_b_ausente": round(np.mean([shown_b(p[0], p[2], calib) for p in abs_]), 3),
				"margem_mediana_presente": round(float(np.median([p[2] for p in pres if p[2] is not None])), 3)}
		curve[f"{fx} N={len(loose_idx)}"] = {k: v for k, v in agg(rows, "p").items() if k in ("top1", "p_show_b", "margem_mediana")}

	# ---------------- 2. mistura (buracos reais do céu)
	real = [h for h in R["holes"] if "cell" in h and prof.zone_of(*h["cell"]) == "ceu" and h.get("d1") is not None]
	mbins = np.array([1.0, 1.05, 1.1, 1.2, 1.3, 1.5, 2.0, np.inf])
	dbins = np.array([0, 0.6, 0.9, 1.2, 1.6, 2.2, np.inf])

	def hist(pairs):
		H = np.full((len(dbins) - 1, len(mbins) - 1), 0.5)      # +0,5 (Jeffreys) para não haver zeros
		for d1, m in pairs:
			if d1 is None or m is None:
				continue
			i = min(np.searchsorted(dbins, d1, side="right") - 1, len(dbins) - 2)
			j = min(max(np.searchsorted(mbins, m, side="right") - 1, 0), len(mbins) - 2)
			H[i, j] += 1
		return H / H.sum()

	def mle(real_pairs, P, A):
		Hr = hist(real_pairs) * len(real_pairs)
		best = None
		for pi in np.linspace(0, 1, 101):
			L = float((Hr * np.log(pi * P + (1 - pi) * A)).sum())
			if best is None or L > best[1]:
				best = (pi, L)
		# IC por razão de verosimilhança (queda de 1,92)
		ok = [pi for pi in np.linspace(0, 1, 101) if float((Hr * np.log(pi * P + (1 - pi) * A)).sum()) >= best[1] - 1.92]
		return round(best[0], 2), (round(min(ok), 2), round(max(ok), 2))

	mix = {}
	for m in (1, 2):
		rp = [(h["d1"], h["margin"]) for h in real if h["m"] == m]
		for fx in ("todas", "log", "legado_scan"):
			rows = [r for r in samples if r["m"] == m and (fx == "todas" or r["fx"] == fx)]
			if not rows or not rp:
				continue
			P = hist([(r["p"][0], r["p"][2]) for r in rows])
			A = hist([(r["a"][0], r["a"][2]) for r in rows])
			pi, ic = mle(rp, P, A)
			mix[f"m{m} presente={fx}"] = {"n_reais": len(rp), "n_loo": len(rows), "pi": pi, "ic": ic}
	real_m1 = [h for h in real if h["m"] == 1]
	real_summary = {
		"n_m1": len(real_m1), "n_m2": sum(1 for h in real if h["m"] == 2), "n_m3+": sum(1 for h in real if h["m"] >= 3),
		"margem_mediana_m1": round(float(np.median([h["margin"] for h in real_m1 if h["margin"] is not None])), 3),
		"d1_mediana_m1": round(float(np.median([h["d1"] for h in real_m1])), 3),
		"p_show_b_m1": round(np.mean([shown_b(h["d1"], h["margin"], calib) for h in real_m1]), 3)}

	# ---------------- 3. duplicados
	shp = {pid: cache.shape(pid) for pid in set(loose_ids) | {p.id for p in pr.pieces.values() if p.estado == "colocada"}}
	lab = {pid: np.asarray(pr.piece(pid).mean_lab, float) if pr.piece(pid).mean_lab else None for pid in shp}
	by_cls = collections.defaultdict(list)
	for pid, s in shp.items():
		if s is not None and s.ok:
			by_cls[pr.piece(pid).cls].append(pid)
	dup_pairs = []
	for pid in loose_ids:
		s = shp.get(pid)
		if s is None or not s.ok or lab.get(pid) is None:
			continue
		for o in by_cls[pr.piece(pid).cls]:
			if o == pid or (o in loose_ids and o < pid) or lab.get(o) is None:
				continue
			de = float(np.linalg.norm(lab[pid] - lab[o]))
			if de > DE_DUP:
				continue
			d = float(free_dist(s, shp[o])[0])
			if d < T_DUP:
				dup_pairs.append({"a": pid, "b": o, "b_estado": pr.piece(o).estado, "d_mm": round(d, 3), "dE": round(de, 1)})
	top2_dup = []
	for h in real_m1:
		c = h["candidates"]
		if len(c) >= 2 and shp.get(c[0]["id"]) is not None and shp.get(c[1]["id"]) is not None:
			d = float(free_dist(shp[c[0]["id"]], shp[c[1]["id"]])[0])
			top2_dup.append(d)
	dups = {"pares": dup_pairs, "n_solta_colocada": sum(1 for p in dup_pairs if p["b_estado"] == "colocada"),
			"n_solta_solta": sum(1 for p in dup_pairs if p["b_estado"] != "colocada"),
			"buracos_m1_top1_top2_mesma_forma": sum(1 for d in top2_dup if d < T_DUP), "n_buracos_m1": len(top2_dup),
			"top1_top2_dist_mediana": round(float(np.median(top2_dup)), 3) if top2_dup else None}

	# ---------------- 4. zona por cor
	train = [(lab[p.id], prof.zone_of(*p.celula)) for p in pr.pieces.values()
			 if p.estado == "colocada" and p.celula is not None and lab.get(p.id) is not None]
	TX = np.array([t[0] for t in train])
	TY = [t[1] for t in train]

	def knn(v, k=7, skip=None):
		d = np.linalg.norm(TX - v, axis=1)
		if skip is not None:
			d[skip] = np.inf
		nn = np.argsort(d)[:k]
		return collections.Counter(TY[i] for i in nn).most_common(1)[0][0]
	loo_ok = collections.Counter()
	for i, (v, z) in enumerate(train):
		loo_ok[(z, knn(v, skip=i))] += 1
	loose_zone = collections.Counter(knn(lab[p]) for p in loose_ids if lab.get(p) is not None)
	empty_by_zone = collections.Counter(prof.zone_of(*lc) for lc, c in pr.board.iter_cells() if not pr.board.occupied(lc))
	top3_zone = collections.Counter()
	for h in real_m1:
		for c in h["candidates"][:3]:
			if lab.get(c["id"]) is not None:
				top3_zone[knn(lab[c["id"]])] += 1
	zona = {"loo_confusao": {f"{a}->{b}": n for (a, b), n in sorted(loo_ok.items())}, "soltas_por_zona_prevista": dict(loose_zone),
			"vazias_por_zona": dict(empty_by_zone), "top3_buracos_ceu_m1_por_zona": dict(top3_zone),
			"n_treino_por_zona": dict(collections.Counter(TY))}

	# ---------------- 5. precisão da opção (b) e do top-3 com pi alto
	prec = {}
	for fx in ("log", "todas"):
		rows = [r for r in samples if r["m"] == 1 and (fx == "todas" or r["fx"] == fx)]
		ps = np.mean([shown_b(r["p"][0], r["p"][2], calib) for r in rows])
		pt1 = np.mean([r["p"][3] == 1 for r in rows if shown_b(r["p"][0], r["p"][2], calib)])
		as_ = np.mean([shown_b(r["a"][0], r["a"][2], calib) for r in rows])
		t3 = np.mean([r["p"][3] is not None and r["p"][3] <= 3 for r in rows])
		for pi in (0.5, 0.75, 0.85, 0.95):
			num = pi * ps * pt1
			den = pi * ps + (1 - pi) * as_
			prec[f"X={fx} pi={pi}"] = {"b_precisao_top1": round(num / den, 3) if den else None,
									   "b_buracos_esperados_mostrados_de_100": round(100 * den, 1),
									   "top3_todas_m1_verdadeira_no_top3": round(pi * t3, 3)}
		prec[f"X={fx} parametros"] = {"P_mostra_presente": round(float(ps), 3), "top1_se_mostra": round(float(pt1), 3),
									  "P_mostra_ausente": round(float(as_), 3), "top3_presente": round(float(t3), 3)}

	out = {"segundos": round(time.time() - t0, 1), "segundos_loo": round(t_loo, 1), "n_pool": int(len(loose_idx)),
		   "n_ceu_colocadas": len(sky_placed), "calib": {"t_abs": calib.t_abs, "margin_min": calib.margin_min},
		   "loo": loo, "curva_N": curve, "reais": real_summary, "mistura": mix, "duplicados": dups, "zona": zona,
		   "precisao": prec}
	with open(argv[2], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	with open(argv[2].replace(".json", "_amostras.pkl"), "wb") as f:
		pickle.dump(samples, f)
	print(json.dumps({k: out[k] for k in ("segundos", "reais", "mistura", "curva_N", "precisao")}, ensure_ascii=False, indent=1, default=str))
	print("duplicados:", {k: v for k, v in dups.items() if k != "pares"})
	print("zona:", json.dumps(zona, ensure_ascii=False))


if __name__ == "__main__":
	main()
