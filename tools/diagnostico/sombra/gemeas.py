"""Ronda «sombra»: verdades nunca usadas para afinar (C2 gémeas colocadas por pose, C3 mordida, C4 E-sym, quadrados 2×2).

Cada função recebe um «contorno do molde» por peça (mm, referencial do scan): ``hoje`` = erosão isotrópica 0,60 (a
geometria de :func:`src.encaixe.fit.eroded_sides`), ``indice`` = o contorno guardado, ``encaixe`` = :meth:`loo.Lados.contorno`.

* C2: pares gémeos colocados (B na célula ``profile.twin`` de A): ``free_dist`` entre os dois contornos, por diferença de
  pose de scan ``(θ_A − θ_B − 180) mod 360`` arredondada a 90° (0 = a sombra cai nos mesmos lados físicos dos dois).
* C3: pares com uma peça escura (L* mediano < 60): a gémea registada sobre a escura (``shape.register_rigid`` com a
  rotação da gémea do perfil), máscaras a 0,05 mm, ``maskcmp.best_shift`` e ``mask_metrics``: profundidade máxima em
  falta da escura contra a gémea (``missing_depth_mm``).
* C4: E-sym (A1, A2, B2 segmentados de novo com ``segment_scan``, como ``tools/verify/regressao.esym``), ``free_dist``.
"""
import os
import time

import cv2
import numpy as np

from src.encaixe import fit
from src.desenho import maskcmp
from src.leitura.shape import analyse, free_dist, register_rigid
from tools.diagnostico.sombra import comum as C

__all__ = ["pares_gemeos", "contorno_hoje", "c2", "c3", "esym_segmentar", "c4", "pose_bin"]

GRID_MM = 0.05


def contorno_hoje(c_mm, e=0.60):
	"""A geometria exata de :func:`src.encaixe.fit.eroded_sides` (recuo ``e`` ao longo da normal suavizada)."""
	c = np.asarray(c_mm, float)
	cs = fit._smooth_closed(c, fit.ERODE_SMOOTH_SIGMA)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
	nrm = np.stack([t[:, 1], -t[:, 0]], 1)
	a0 = abs(fit._area(c))
	cand = c + e * nrm
	if abs(fit._area(cand)) > a0:
		cand = c - e * nrm
	return cand


def pares_gemeos(pr):
	cel = {tuple(p.celula): pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None}
	out = []
	for lc, a in cel.items():
		t = pr.profile.twin(*lc)
		if t is None or tuple(t) not in cel:
			continue
		b = cel[tuple(t)]
		if a < b:
			out.append((a, b))
	return sorted(out)


def pose_bin(pr, a, b):
	ta, tb = fit.placed_theta(pr, a), fit.placed_theta(pr, b)
	if ta is None or tb is None:
		return None
	return int(round(((ta - tb - 180.0) % 360.0) / 90.0)) % 4 * 90


def c2(pr, pares, contorno, L):
	"""Linhas {a, b, bin, d (free_dist mm), escura (alguma peça L* < 60)}."""
	rows = []
	shp = {}

	def sh(pid):
		if pid not in shp:
			c = contorno(pid)
			shp[pid] = analyse(c, 1.0) if c is not None else None
		return shp[pid]
	for a, b in pares:
		sa, sb = sh(a), sh(b)
		if sa is None or sb is None:
			continue
		bn = pose_bin(pr, a, b)
		if bn is None:
			continue
		rows.append({"a": a, "b": b, "bin": bn, "d": free_dist(sa, sb)[0],
					 "escura": bool((L.get(a, 99) < 60) or (L.get(b, 99) < 60))})
	return rows


def resumo_c2(rows):
	out = {}
	for nome, S in (("todos", rows), ("com_escura", [r for r in rows if r["escura"]])):
		d = {"n": len(S), "mediana": (round(float(np.median([r["d"] for r in S])), 4) if S else None), "bins": {}}
		for bn in (0, 90, 180, 270):
			v = [r["d"] for r in S if r["bin"] == bn]
			d["bins"][str(bn)] = {"n": len(v), "mediana": (round(float(np.median(v)), 4) if v else None)}
		m0 = d["bins"]["0"]
		for bn in ("90", "180", "270"):
			x = d["bins"][bn]
			ok = x["n"] >= 15 and m0["n"] >= 15
			d["bins"][bn]["menos_0"] = round(x["mediana"] - m0["mediana"], 4) if (x["mediana"] is not None and m0["mediana"] is not None) else None
			d["bins"][bn]["decide"] = ok
		out[nome] = d
	return out


def _mask(pts, x0, y0, H, W):
	m = np.zeros((H, W), np.uint8)
	p = np.round((np.asarray(pts) - [x0, y0]) / GRID_MM).astype(np.int32)
	cv2.fillPoly(m, [p], 1)
	return m.astype(bool)


def mordida(c_escura, c_gemea, rot_deg):
	"""Profundidade máxima (mm) da gémea fora da escura depois de registar e de ``best_shift``."""
	rr = register_rigid(c_gemea, c_escura, rotation_deg=rot_deg)
	if not rr.get("ok", True) and rr.get("points_mm") is None:
		return None
	g = np.asarray(rr["points_mm"], float)
	e = np.asarray(c_escura, float)
	allp = np.vstack([g, e])
	x0, y0 = allp.min(0) - 1.0
	W, H = (np.ceil((allp.max(0) + 1.0 - [x0, y0]) / GRID_MM).astype(int))
	mg, me = _mask(g, x0, y0, H, W), _mask(e, x0, y0, H, W)
	dx, dy, _ = maskcmp.best_shift(mg, me, radius=3)
	me = np.roll(np.roll(me, dy, 0), dx, 1)
	m = maskcmp.mask_metrics(mg, me, GRID_MM)
	return {"missing_depth_mm": m["missing_depth_mm"], "missing_mm2": m["missing_mm2"], "rms_reg": rr.get("rms_mm")}


def c3(pr, pares, contorno, L):
	rot = pr.profile.twin_rotation_deg()
	rows = []
	for a, b in pares:
		for esc, gem in ((a, b), (b, a)):
			if not (L.get(esc, 99) < 60):
				continue
			ce, cg = contorno(esc), contorno(gem)
			if ce is None or cg is None:
				continue
			r = mordida(ce, cg, rot)
			if r is not None:
				rows.append({"escura": esc, "gemea": gem, **r})
	return rows


# --------------------------------------------------------------------------- E-sym
ESYM = {"A1": "images/pieces/coluna5-24_300dpi_folhaA.jpg",
		"A2": "images/pieces/colunas5-24_300dpi_rot180_folhaA.jpg",
		"B2": "images/pieces/coluna5-24_folhaB_300dpi_rot180.jpg"}


def esym_segmentar():
	"""``segment_scan`` dos 3 scans (cache em pickle no scratch): contornos (px) na ordem da grelha, ``outside_ok`` e
	normais do ``Shape.c`` de cada peça, L* mediano."""
	fp = os.path.join(C.SCRATCH, "sombra", "esym_seg.pkl")
	if os.path.exists(fp):
		return C.ler_pickle(fp)
	from PIL import Image
	from src.leitura.segmentation import segment_scan
	from tools.verify.regressao import _ordem_grelha
	out = {}
	for n, rel in ESYM.items():
		path = os.path.join(C.IMAGENS_ROOT, rel)
		with Image.open(path) as im:
			im.load()
			res = segment_scan(im)
		ps = [res["pieces"][i] for i in _ordem_grelha([p["bbox"] for p in res["pieces"]])]
		fo = C.ler_folha({"file": path, "dpi": 300})
		H, W = fo["shape"]
		labels = np.zeros((H, W), np.int32)
		conts = []
		for k, p in enumerate(ps):
			c = np.asarray(p["contour"], float).reshape(-1, 2)
			conts.append(c)
			cv2.fillPoly(labels, [np.round(c).astype(np.int32)], k + 1)
		er = np.ones((int(2.0 / fo["mmpp"]) * 2 + 1,) * 2, np.uint8)
		pecas = []
		for k, c in enumerate(conts):
			sh = analyse(c, fo["mmpp"])
			cm = np.asarray(sh.c, float)
			nm = C.normais_mm(cm)
			m = np.zeros((H, W), np.uint8)
			cv2.fillPoly(m, [np.round(c).astype(np.int32)], 1)
			inner = cv2.erode(m, er)
			pecas.append({"c_px": c, "c_mm": cm, "phi_c": (np.degrees(np.arctan2(nm[:, 1], nm[:, 0])) % 360.0),
						  "ok_c": C.outside_ok(cm, nm, fo["mmpp"], k + 1, labels, fo["strip"], (H, W)),
						  "L_med": float(np.median(fo["lab"][..., 0][inner > 0]))})
		out[n] = pecas
	C.gravar_pickle(fp, out)
	return out


def _esym_gemea(i):
	f, k = divmod(i, 5)
	return 5 * f + (4 - k)


def c4(seg, contorno):
	"""``contorno(peca_dict, nome_scan) -> mm``; mediana gémea A1/B2 e A2/B2, top-1 nas 3 direções."""
	Z = {n: [analyse(contorno(p, n), 1.0) for p in ps] for n, ps in seg.items()}
	M = {(a, b): np.array([[free_dist(x, y)[0] for y in Z[b]] for x in Z[a]]) for a, b in [("A1", "B2"), ("A2", "B2")]}
	T = np.array([_esym_gemea(i) for i in range(20)])
	ar = np.arange(20)
	return {"twin_mediana_A2B2": round(float(np.median(M[("A2", "B2")][ar, T])), 4),
			"twin_mediana_A1B2": round(float(np.median(M[("A1", "B2")][ar, T])), 4),
			"top1": {"A1->B2": int(np.sum(M[("A1", "B2")].argmin(1) == T)), "A2->B2": int(np.sum(M[("A2", "B2")].argmin(1) == T)),
					 "B2->A2": int(np.sum(M[("A2", "B2")].argmin(0) == T))}}
