"""Teste de imagem por posto (rank) por zona: medição com os critérios de ``docs/diagnostico/imagem/ZONAS_CRITERIOS.md``.

Só leitura de uma CÓPIA do projeto com os ativos refeitos (``render.rebuild_stale``). Escreve
``docs/diagnostico/imagem/zonas_rank.json``.

    python tools/diagnostico/imagem/zonas_rank.py --project <cópia>
"""

import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if REPO not in sys.path:
	sys.path.insert(0, REPO)

from src.desenho import render as R  # noqa: E402
from src.imagem.locate import CellArt, body_beta_deg, cell_scores, render_item, snap_theta  # noqa: E402
from src.projeto.state import Project  # noqa: E402

DOC = os.path.join(REPO, "docs", "diagnostico", "imagem")
SEED = 20261206
K_NEG = 8
QS = (0.02, 0.05, 0.10)
SIGMA_BLUR = 1.5
CONTROL_N = 120


def wilson(k, n, z=1.96):
	if n == 0:
		return [None, None, None]
	p = k / n
	d = 1 + z * z / n
	c = (p + z * z / (2 * n)) / d
	h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
	return [round(p, 4), round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def auc(pos, neg):
	pos, neg = np.asarray(pos, float), np.asarray(neg, float)
	if len(pos) == 0 or len(neg) == 0:
		return None
	s = sum(np.sum(p < neg) + 0.5 * np.sum(p == neg) for p in pos)
	return float(s / (len(pos) * len(neg)))


def blurred_art(art: CellArt) -> CellArt:
	"""A copy of ``art`` with the Lab raster blurred (σ = SIGMA_BLUR art px); the validity mask is kept."""
	lab = np.stack([cv2.GaussianBlur(art.lab[..., k].astype(np.float32), (0, 0), SIGMA_BLUR) for k in range(3)], -1)
	b = CellArt(lab=lab, cell_px=art.cell_px, cell_lab_mean=art.cell_lab_mean, pitch_mm=art.pitch_mm, l_shift=art.l_shift,
				rgb=art.rgb, valid=art.valid)
	return b


def blur_render(rnd: dict) -> dict:
	m = rnd["mask"].astype(np.float32)
	lab = rnd["lab"].astype(np.float32)
	num = np.stack([cv2.GaussianBlur(lab[..., k] * m, (0, 0), SIGMA_BLUR) for k in range(3)], -1)
	den = cv2.GaussianBlur(m, (0, 0), SIGMA_BLUR)[..., None]
	out = dict(rnd)
	out["lab"] = np.where(den > 1e-3, num / np.maximum(den, 1e-3), lab).astype(np.float64)
	return out


def mean_scores(rnd: dict, art: CellArt) -> np.ndarray:
	"""V3: ΔE between the piece's mean Lab and every cell's mean Lab (texture-blind)."""
	S = rnd["lab"][rnd["mask"]]
	if len(S) == 0:
		return np.full((art.rows, art.cols), np.inf)
	mu = S.mean(0)
	d = np.sqrt(((art.cell_lab_mean - mu) ** 2).sum(-1))
	return np.where(np.isfinite(d), d, np.inf)


def pct_of(sc: np.ndarray, cell, zone_mask: np.ndarray) -> float:
	"""Fraction of the zone's cells (outside the 3x3 of ``cell``) with a score <= the score of ``cell``."""
	l, c = cell[0] - 1, cell[1] - 1
	m = zone_mask.copy()
	m[max(0, l - 1):l + 2, max(0, c - 1):c + 2] = False
	v = sc[m]
	v = v[np.isfinite(v)]
	s0 = sc[l, c]
	if not np.isfinite(s0) or len(v) == 0:
		return float("nan")
	return float(np.mean(v <= s0))


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--project", required=True)
	ap.add_argument("--out", default=os.path.join(DOC, "zonas_rank.json"))
	a = ap.parse_args()
	pr = Project.open(a.project)
	prof = pr.profile
	art = CellArt.load(prof, REPO)
	artb = blurred_art(art)
	mmpp = prof.mm_per_px()
	rows, cols = prof.rows, prof.cols
	zone = np.empty((rows, cols), object)
	for l in range(1, rows + 1):
		for c in range(1, cols + 1):
			zone[l - 1, c - 1] = prof.zone_of(l, c)
	has = np.array([[art.has_art(l, c) for c in range(1, cols + 1)] for l in range(1, rows + 1)])
	zmask = {z: (zone == z) & has for z in ("ceu", "montanha", "vale", "relva")}
	rng = np.random.default_rng(SEED)
	placed = [p for p in pr.pieces.values() if p.estado == "colocada" and p.celula]
	# control zones (sky, grass) subsampled to CONTROL_N pieces (cell_scores costs ~0.4 s per render)
	keep = []
	for z in ("ceu", "montanha", "vale", "relva"):
		pz = sorted((p for p in placed if zone[p.celula[0] - 1, p.celula[1] - 1] == z), key=lambda p: p.id)
		if z in ("ceu", "relva") and len(pz) > CONTROL_N:
			pz = [pz[i] for i in sorted(np.random.default_rng(SEED).choice(len(pz), CONTROL_N, replace=False))]
		keep += pz
	placed = keep
	t0 = time.time()
	recs = []
	cache = {}

	def renders(pid, theta):
		key = (pid, None if theta is None else round(theta, 3))
		if key in cache:
			return cache[key]
		sh, rgba = pr.shape(pid), pr.crop_rgba(pid)
		if sh is None or not sh.ok or rgba is None:
			cache[key] = None
			return None
		ths = [snap_theta(sh, theta)[0]] if theta is not None else [body_beta_deg(sh) + 90.0 * m for m in range(4)]
		out = []
		for th in ths:
			r = render_item(rgba, sh, th, art, mmpp)
			out.append(dict(V1=cell_scores(r, art), V2=cell_scores(blur_render(r), artb), V3=mean_scores(r, art)))
		res = {v: np.minimum.reduce([o[v] for o in out]) for v in ("V1", "V2", "V3")}
		cache[key] = res
		return res

	zone_placed = {}
	for p in placed:
		z = zone[p.celula[0] - 1, p.celula[1] - 1]
		zone_placed.setdefault(z, []).append(p)
	for k, p in enumerate(placed):
		cell = tuple(p.celula)
		z = zone[cell[0] - 1, cell[1] - 1]
		if not has[cell[0] - 1, cell[1] - 1]:
			continue
		th = R.initial_theta(pr, p.id)
		if th is None:
			continue
		sc = renders(p.id, th)
		sc4 = renders(p.id, None)
		if sc is None:
			continue
		zm = zmask[z]
		pos = {v: pct_of(sc[v], cell, zm) for v in sc}
		pos4 = {v: pct_of(sc4[v], cell, zm) for v in sc4}
		# N1: same piece, random cells of the zone outside its 3x3
		cand = [(l + 1, c + 1) for l, c in zip(*np.nonzero(zm)) if max(abs(l + 1 - cell[0]), abs(c + 1 - cell[1])) > 1]
		pick = [cand[i] for i in rng.choice(len(cand), min(K_NEG, len(cand)), replace=False)]
		n1 = {v: [pct_of(sc[v], x, zm) for x in pick] for v in sc}
		n1_4 = {v: [pct_of(sc4[v], x, zm) for x in pick] for v in sc4}
		# N2: other placed pieces of the zone at this cell (min over 4 rotations), not the twin, not the 3x3
		tw = tuple(prof.twin(*cell))
		others = [q for q in zone_placed.get(z, []) if q.id != p.id and tuple(q.celula) != tw
				  and max(abs(q.celula[0] - cell[0]), abs(q.celula[1] - cell[1])) > 1]
		oth = [others[i] for i in rng.choice(len(others), min(K_NEG, len(others)), replace=False)] if others else []
		n2 = {v: [] for v in ("V1", "V2", "V3")}
		for q in oth:
			s = renders(q.id, None)
			if s is None:
				continue
			for v in s:
				n2[v].append(pct_of(s[v], cell, zm))
		recs.append(dict(piece=p.id, cell=list(cell), zona=z, scan_id=p.scan_id, row=cell[0],
						 pos=pos, pos4=pos4, n1=n1, n1_4=n1_4, n2=n2))
		if k % 20 == 0:
			print(f"  {k}/{len(placed)} ({time.time() - t0:.0f} s)", flush=True)
	# split S_T / S_V by piece within each zone
	for z in zmask:
		ids = sorted(r["piece"] for r in recs if r["zona"] == z)
		perm = np.random.default_rng(SEED).permutation(len(ids))
		half = set(ids[i] for i in perm[: len(ids) // 2])
		for r in recs:
			if r["zona"] == z:
				r["lado"] = "S_T" if r["piece"] in half else "S_V"
	res = {}
	for z in zmask:
		rz = [r for r in recs if r["zona"] == z]
		out = dict(n=len(rz))
		for v in ("V1", "V2", "V3"):
			ent = {}
			for lado in ("todos", "S_T", "S_V"):
				rr = [r for r in rz if lado == "todos" or r["lado"] == lado]
				pos = np.array([r["pos"][v] for r in rr if np.isfinite(r["pos"][v])])
				pos4 = np.array([r["pos4"][v] for r in rr if np.isfinite(r["pos4"][v])])
				n1 = np.array([x for r in rr for x in r["n1"][v] if np.isfinite(x)])
				n1_4 = np.array([x for r in rr for x in r["n1_4"][v] if np.isfinite(x)])
				n2 = np.array([x for r in rr for x in r["n2"][v] if np.isfinite(x)])
				e = dict(n_pos=int(len(pos)), n_n1=int(len(n1)), n_n2=int(len(n2)), auc_n1=auc(pos, n1), auc_n2=auc(pos, n2),
						 auc_n1_sem_pose=auc(pos4, n1_4), pos_mediana=float(np.median(pos)) if len(pos) else None)
				for q in QS:
					e[f"q{q:.2f}"] = dict(cobertura=wilson(int(np.sum(pos <= q)), len(pos)),
										   falsos_n1=wilson(int(np.sum(n1 <= q)), len(n1)),
										   falsos_n2=wilson(int(np.sum(n2 <= q)), len(n2)),
										   cobertura_sem_pose=wilson(int(np.sum(pos4 <= q)), len(pos4)),
										   falsos_n1_sem_pose=wilson(int(np.sum(n1_4 <= q)), len(n1_4)))
				ent[lado] = e
			out[v] = ent
		# mountain split: rows 15-17 (sky between the peaks) vs the rest
		if z == "montanha":
			for nome, sel in (("filas_15_17", lambda r: r["row"] <= 17), ("filas_18_27", lambda r: r["row"] >= 18)):
				rr = [r for r in rz if sel(r)]
				sub = {}
				for v in ("V1", "V2", "V3"):
					pos = np.array([r["pos"][v] for r in rr if np.isfinite(r["pos"][v])])
					n1 = np.array([x for r in rr for x in r["n1"][v] if np.isfinite(x)])
					n2 = np.array([x for r in rr for x in r["n2"][v] if np.isfinite(x)])
					sub[v] = dict(n_pos=int(len(pos)), auc_n1=auc(pos, n1), auc_n2=auc(pos, n2),
								  **{f"q{q:.2f}": dict(cobertura=wilson(int(np.sum(pos <= q)), len(pos)),
													   falsos_n2=wilson(int(np.sum(n2 <= q)), len(n2))) for q in QS})
				out[nome] = sub
		res[z] = out
	with open(a.out, "w", encoding="utf-8") as f:
		json.dump(dict(semente=SEED, k_neg=K_NEG, qs=QS, sigma_blur=SIGMA_BLUR, segundos=round(time.time() - t0, 1),
					   por_zona=res, registos=recs), f, ensure_ascii=False, indent=1)
	print(json.dumps({z: {v: {k: res[z][v]["todos"][k] for k in ("n_pos", "auc_n1", "auc_n2", "pos_mediana")} for v in ("V1", "V2", "V3")}
					  for z in res}, indent=1))


if __name__ == "__main__":
	main()
