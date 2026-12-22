"""Revisão dos ensaios da outra IA sobre os pescoços da relva (2026-12-15 tarde).

Uso: PYTHONPATH=.:tools/diagnostico/relatorio_recorte python tools/diagnostico/relatorio_recorte/pescocos.py <cópia> [sementes]
Só lê. Reproduz as variantes de ``scratch/ensaios_pescocos_relva_1512.txt`` (PC do Tiago) e acrescenta o que lá
falta: várias sementes (amostragem e floresta), o controlo com o mesmo orçamento junto de TODA a fronteira, diferenças
emparelhadas por peça com intervalo bootstrap, e um teste fora da escolha: treino nos 114 exemplos anteriores a
2026-12-15 02:39, teste nos recortes manuais feitos depois (as peças da 2.ª ronda de votos que o Tiago corrigiu).
Variantes: base (19 sinais), tx (+8 de textura), pesc (400 das 1200 amostras a ≤ 0,5 mm dos pescoços da aresta),
tx+pesc, ctrl (400 a ≤ 0,5 mm de toda a aresta) e tx+ctrl.
"""
import os
import sys
from collections import defaultdict
from multiprocessing import Pool

import cv2
import numpy as np

SEEDS = [int(s) for s in (sys.argv[2] if len(sys.argv) > 2 else "0,1,2").split(",")]
sys.argv = sys.argv[:2]
import exp1 as E   # noqa: E402
import curva2 as C  # noqa: E402
from src.desenho import recorte_aprendido as RA   # noqa: E402

CORTE = "2026-12-15T02:39:00"
VARS = ["base", "tx", "pesc", "tx+pesc", "ctrl", "tx+ctrl"]
D = []


def prepara():
	todos = E.prepara(0.4)
	L = dict(RA.exemplos(E.pr))
	for d in todos:
		o = L[d["pid"]]
		d["novo"] = o["t"] >= CORTE
		d["pa"] = C.partes(np.asarray(o["aresta_px"], float).reshape(-1, 2), d["off_px"], d["mm"])
		f = d["f"]

		def avg(x, r):
			return cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1))

		def sd(x, r):
			return np.sqrt(np.maximum(0, avg(x * x, r) - avg(x, r) ** 2))
		l, g = f[..., 4].copy(), f[..., 12].copy()
		tx = [sd(l, r) for r in (2, 5, 10)] + [avg(g, r) for r in (2, 5, 10)] + [sd(f[..., i].copy(), 5) for i in (5, 6)]
		b = d["faixa"]
		d["x19"] = f[b]
		d["x27"] = np.hstack([f[b], np.stack(tx, -1)[b]]).astype(np.float32)
		d["y"] = d["gt"][b].astype(np.int32)
		near = {}
		for nome, sel in (("pesc", "pescoco"), ("ctrl", None)):
			idx = np.zeros(0, int)
			if d["pa"] is not None:
				pts, tags = d["pa"]
				pts = np.round(pts if sel is None else pts[tags == sel]).astype(int)
				pts = pts[(pts[:, 0] >= 0) & (pts[:, 1] >= 0) & (pts[:, 0] < b.shape[1]) & (pts[:, 1] < b.shape[0])]
				if len(pts):
					m = np.ones(b.shape, np.uint8); m[pts[:, 1], pts[:, 0]] = 0
					idx = np.nonzero(cv2.distanceTransform(m, cv2.DIST_L2, 5)[b] * d["mm"] <= 0.5)[0]
			near[nome] = idx
		d["near"] = near
		del d["f"]
	return todos


def treina(X, Y, seed):
	cv2.setRNGSeed(seed)
	rt = cv2.ml.RTrees_create()
	rt.setMaxDepth(RA.FUNDURA); rt.setMinSampleCount(RA.MIN_FOLHA); rt.setActiveVarCount(RA.VARS_ATIVAS)
	rt.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, RA.ARVORES, 0)); rt.setRegressionAccuracy(0)
	rt.train(X, cv2.ml.ROW_SAMPLE, Y.astype(np.float32))
	return rt


def amostra(d, var, rng):
	n = len(d["y"])
	ix = rng.choice(n, min(RA.AMOSTRAS, n), replace=False)
	ref = "pesc" if "pesc" in var else ("ctrl" if "ctrl" in var else None)
	if ref and len(d["near"][ref]):
		keep = rng.choice(d["near"][ref], min(len(d["near"][ref]), 400), replace=False)
		ix = np.r_[ix[:RA.AMOSTRAS - len(keep)], keep]
	x = d["x27"] if var.startswith("tx") else d["x19"]
	return x[ix], d["y"][ix]


def avalia(rt, d, var):
	b = d["faixa"]
	x = d["x27"] if var.startswith("tx") else d["x19"]
	f = np.zeros((*b.shape, x.shape[1]), np.float32); f[b] = x
	m = RA.prever(rt, f, b, d["ds"])
	r = E.metricas(m, d["gt"], d["mm"])
	z = C.por_parte(m, *d["pa"], d["mm"]).get("pescoco", (np.nan, np.nan)) if d["pa"] is not None else (np.nan, np.nan)
	r["pesc_sobra"], r["pesc_come"] = z
	return r


def corre(args):
	var, seed = args
	out = {}
	velhos = [d for d in D if not d["novo"]]
	fold = E.grupos(velhos, "folha")
	for k in range(5):
		rng = np.random.default_rng(seed)
		X, Y = [], []
		for d in velhos:
			if fold[d["pid"]] != k:
				x, y = amostra(d, var, rng); X.append(x); Y.append(y)
		rt = treina(np.vstack(X), np.concatenate(Y), seed)
		for d in velhos:
			if fold[d["pid"]] == k:
				out[("cv", d["pid"])] = avalia(rt, d, var)
	rng = np.random.default_rng(seed)
	X, Y = [], []
	for d in velhos:
		x, y = amostra(d, var, rng); X.append(x); Y.append(y)
	rt = treina(np.vstack(X), np.concatenate(Y), seed)
	for d in D:
		if d["novo"]:
			out[("novo", d["pid"])] = avalia(rt, d, var)
	return var, seed, out


KS = ["media", "p95", "comido", "sobra", "f025", "pesc_sobra", "pesc_come"]


def boot(diff, n=4000):
	rng = np.random.default_rng(1)
	diff = diff[np.isfinite(diff)]
	if not len(diff):
		return np.nan, np.nan, np.nan
	bs = rng.choice(diff, (n, len(diff))).mean(1)
	return diff.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


if __name__ == "__main__":
	D = prepara()
	print("exemplos:", len(D), "anteriores:", sum(not d["novo"] for d in D), "novos:", [d["pid"] for d in D if d["novo"]], flush=True)
	with Pool(int(os.environ.get("NPROC", "3")), initializer=None) as pool:
		res = pool.map(corre, [(v, s) for v in VARS for s in SEEDS])
	R = defaultdict(dict)                 # R[var][(conj, pid)] = métricas médias pelas sementes
	porsem = defaultdict(lambda: defaultdict(dict))
	for var, seed, out in res:
		for key, m in out.items():
			porsem[var][seed][key] = m
	for var in VARS:
		keys = porsem[var][SEEDS[0]].keys()
		for key in keys:
			R[var][key] = {k: float(np.nanmean([porsem[var][s][key][k] for s in SEEDS])) for k in KS}
	info = {d["pid"]: d for d in D}
	for conj, grupo, filtro in (("cv", "todas", lambda p: True), ("cv", "relva", lambda p: info[p]["zona"] == "relva"),
								("novo", "novas (relva/vale)", lambda p: True)):
		pids = [p for (c, p) in R["base"] if c == conj and filtro(p)]
		print(f"\n== {conj} · {grupo} (n = {len(pids)}, sementes {SEEDS}; média das sementes)")
		print(f"{'variante':9s} " + " ".join(f"{k:>10s}" for k in KS))
		for var in VARS:
			print(f"{var:9s} " + " ".join(f"{np.nanmean([R[var][(conj, p)][k] for p in pids]):10.4f}" for k in KS))
		print("  por semente, sobra nos pescoços (base → tx+pesc):",
			  [(s, round(float(np.nanmean([porsem['base'][s][(conj, p)]['pesc_sobra'] for p in pids])), 4),
				round(float(np.nanmean([porsem['tx+pesc'][s][(conj, p)]['pesc_sobra'] for p in pids])), 4)) for s in SEEDS])
		for var in VARS[1:]:
			txt = []
			for k in ("media", "comido", "sobra", "pesc_sobra", "pesc_come"):
				dif = np.array([R[var][(conj, p)][k] - R["base"][(conj, p)][k] for p in pids])
				mu, lo, hi = boot(dif)
				txt.append(f"{k} {mu:+.4f} [{lo:+.4f}, {hi:+.4f}]")
			print(f"  {var:8s} − base: " + "; ".join(txt))
