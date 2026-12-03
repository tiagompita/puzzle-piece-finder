"""Face of a scanned piece for DRAWING only: the index silhouette without the scanner's shadow band (2026-12-03).

The silhouette that :func:`src.segmentation.segment_scan` keeps (the index) holds the shadow the flatbed scanner casts
on the S and W sides of each piece (≈ 1.3 / 1.15 mm, ``docs/diagnostico/juntas/JUNTAS.md``); drawn as part of the
piece it is the black line between pieces on the board. This module measures, piece by piece, where the face is
(promoted from ``tools/diagnostico/sombra/comum.py``, ronda 2026-12-02 «sombra») and gives the board drawing:

* a face polygon per piece (crop px) = the index contour moved inward by a width per direction:
  a LIGHT piece (face L* >= ``FACE_L_CLARA``) uses, per 22.5° sector with at least ``FACE_MIN_PTS`` valid points, the
  median measured width minus ``FACE_MARGEM_MM`` (rather a thread of shadow than a bite into the piece); a sector
  without measurement, or a dark piece, uses the prudent width ``FACE_W_PRUD`` (p10 per sector of the per-piece medians
  of the light pieces of every sheet, minus the same margin, fixed in code); where the outside is not paper
  (another piece, the white strip, the scan edge: :func:`outside_ok`) the width is 0;
* the shift ``s`` (scan mm) of the face centre from the silhouette centre, ``s = ½ Σ r_i n_i`` over the 4 sides
  (``r_i`` = median inward distance from the index to the face along the normal, ``n_i`` = inward normal of the
  side's chord): the board draws the scan point ``pivot + s`` at the cell centre (:func:`src.render._job_geom`).

A piece with a painted edge (Tiago's manual outline, :func:`src.overrides.aresta_px`) is already drawn without the
shadow: its face IS the edge (never changed here), and ``s`` comes from the edge against its own index, the same rule.

Derived and for display only: never the index, the log, ``render/placements.json``, the fit or the suggestions. Per
sheet (``outside_ok`` needs the other pieces), stored in ``render/face/<scan>.npz`` keyed by the sheet's content and
``FACE_VERSION``. Switch: ``calibration.desenho.face`` of ``puzzle.json`` (off by default, :func:`enabled`).

CLI: ``python -m src.face --project projects/alpes [--folhas S0001,S0002] [--forcar]`` (pre-compute every sheet).
"""
import argparse
import hashlib
import json
import os
import sys
import threading
import time
from typing import Optional

import cv2
import numpy as np

__all__ = ["FACE_VERSION", "FACE_MARGEM_MM", "FACE_L_CLARA", "FACE_MIN_PTS", "FACE_N_SECT", "FACE_W_PRUD",
		   "FACE_SMOOTH_SIGMA", "FACE_GRID_MM", "OUT_MM", "enabled", "draw_token", "normals", "sector_of",
		   "measure_contour", "outside_ok", "smooth_circ", "width_fn", "sector_widths", "point_widths",
		   "derive_contour", "recess_on_ray", "face_shift", "read_sheet", "sheet_labels", "piece_interior_L",
		   "compute_sheet", "face_path", "sheet_key", "load_sheet", "piece_face", "face_mask", "piece_sig",
		   "forget", "main"]

# ---------------------------------------------------------------- constants (fixed before measuring, 2026-12-03)
FACE_VERSION = "face-1"
FACE_MARGEM_MM = 0.10          # subtracted from every width: a thread of shadow rather than a bite into the piece
FACE_L_CLARA = 75.0            # light piece: interior L* (eroded 2 mm) at least this -> its own measured widths
FACE_MIN_PTS = 8               # a sector of a light piece is measured with at least this many valid points
FACE_N_SECT = 16               # sectors of 22.5°, centres k·22.5° from E (90° = S, image y down)
# prudent width per sector (mm, already minus FACE_MARGEM_MM): p10 of the per-piece sector medians of the light pieces of
# every sheet of projects/alpes (copy of 2026-12-03, log sha1 53d9d1d1…; tools/diagnostico/juntas/face_calibrar.py)
# (602 light pieces of 1492; p10 0.05 0.10 0.525 0.95 1.20 1.30 1.40 1.10 0.80 0.50 0.15 0.00 0.00 0.05 0.05 0.05, clipped at 0)
FACE_W_PRUD = (0.0, 0.0, 0.42, 0.85, 1.1, 1.2, 1.3, 1.0, 0.7, 0.4, 0.05, 0.0, 0.0, 0.0, 0.0, 0.0)
FACE_SMOOTH_SIGMA = 3.0        # smoothing of the per-point width along the contour (samples; the index is ~1 px apart)
FACE_GRID_MM = 0.02            # grid of the derived contour
OUT_MM = 1.5                   # reach of outside_ok

# measurement of the face (ronda «sombra» §2.1, tools/diagnostico/sombra/comum.py)
DE_FACE = 18.0
DE_UNIF = 6.0
PAPEL_THR = 28.0               # = threshold of segment_scan
T_IN, T_OUT, T_STEP = -3.0, 1.5, 0.05
BAND0 = (-3.0, -2.0)
BAND1 = (1.5, 0.5)
PAPEL_T = (1.0, 1.5)
INTERIOR_MM = 2.0              # interior of a piece for its L*


# ---------------------------------------------------------------- switch
def enabled(project) -> bool:
	"""``calibration.desenho.face`` of the profile (False when absent)."""
	cal = getattr(project.profile, "calibration", None) or {}
	d = cal.get("desenho") or {}
	return bool(d.get("face", False))


def draw_token(project) -> tuple:
	"""The drawing rule for cache keys: ``(FACE_VERSION, switch)`` (``render.draw_params``)."""
	return (FACE_VERSION, enabled(project))


# ---------------------------------------------------------------- pure geometry
def normals(c, k: int = 7) -> np.ndarray:
	"""Outward unit normals of a closed contour (moving average of ``2k+1`` points before the tangent)."""
	c = np.asarray(c, float).reshape(-1, 2)
	k = int(max(1, min(k, (len(c) - 1) // 2)))
	cs = np.stack([np.convolve(np.r_[c[-k:, i], c[:, i], c[:k, i]], np.ones(2 * k + 1) / (2 * k + 1), "same")[k:-k]
				   for i in range(2)], 1)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
	n = np.stack([t[:, 1], -t[:, 0]], 1)
	if np.mean(np.sum((c - c.mean(0)) * n, 1)) < 0:
		n = -n
	return n


def sector_of(phi_deg) -> np.ndarray:
	"""Sector (0..15) of a direction in degrees (0 = E, 90 = S)."""
	return (np.round(np.asarray(phi_deg, float) / (360.0 / FACE_N_SECT)).astype(int)) % FACE_N_SECT


def _first_from(bad, start):
	n, T = bad.shape
	idx = np.arange(T)[None]
	b2 = bad & (idx >= start[:, None])
	any_ = b2.any(1)
	return np.where(any_, b2.argmax(1), T)


def measure_contour(sheet: dict, c_px) -> dict:
	"""Where the face is along the outward normal of each point of ``c_px`` (index contour, scan px): ``phi`` (deg),
	``off`` (contour − face, mm; NaN where not measured), ``valid`` (light uniform interior band, paper outside),
	``n`` (outward normals). ``sheet`` from :func:`read_sheet`."""
	lab, D, mmpp = sheet["lab"], sheet["D"], sheet["mmpp"]
	c = np.asarray(c_px, float).reshape(-1, 2)
	n = normals(c)
	ts = np.arange(T_IN, T_OUT + 1e-9, T_STEP)
	X = (c[:, None, 0] + n[:, None, 0] * ts[None] / mmpp).astype(np.float32)
	Y = (c[:, None, 1] + n[:, None, 1] * ts[None] / mmpp).astype(np.float32)
	S = cv2.remap(lab, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
	Dd = cv2.remap(D, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=999.0)
	T = len(ts)
	i_b0 = (ts >= BAND0[0] - 1e-9) & (ts <= BAND0[1] + 1e-9)
	ref0 = np.median(S[:, i_b0], 1)
	ok0 = np.linalg.norm(S - ref0[:, None], axis=-1) <= DE_FACE
	s0 = np.full(len(c), int(np.argmin(np.abs(ts - BAND0[1]))))
	f0 = _first_from(~ok0, s0) - 1
	val = (f0 >= s0) & (f0 < T - 1) & ok0[np.arange(len(c)), s0]
	face0 = ts[np.clip(f0, 0, T - 1)]
	lo, hi = face0 - BAND1[0], face0 - BAND1[1]
	m1 = (ts[None] >= lo[:, None] - 1e-9) & (ts[None] <= hi[:, None] + 1e-9)
	Sb = np.where(m1[..., None], S, np.nan)
	with np.errstate(all="ignore"):
		ref1 = np.nanmedian(Sb, 1)
		de_b = np.linalg.norm(Sb - ref1[:, None], axis=-1)
		spread = np.sqrt(np.nanmean(de_b ** 2, 1))
	ref1 = np.where(np.isfinite(ref1), ref1, 0)
	ok1 = np.linalg.norm(S - ref1[:, None], axis=-1) <= DE_FACE
	s1 = np.clip(np.searchsorted(ts, face0 - 1.0), 0, T - 1)
	f1 = _first_from(~ok1, s1) - 1
	face1 = ts[np.clip(f1, 0, T - 1)]
	clara = ref1[:, 0] >= FACE_L_CLARA
	unif = spread <= DE_UNIF
	i_p = (ts >= PAPEL_T[0] - 1e-9) & (ts <= PAPEL_T[1] + 1e-9)
	papel = (Dd[:, i_p] <= PAPEL_THR).all(1)
	achou = (f1 >= s1) & (f1 < T - 1)
	valid = val & achou & clara & unif & papel
	phi = np.degrees(np.arctan2(n[:, 1], n[:, 0])) % 360.0
	off = np.where(valid, -face1, np.nan)
	return {"phi": phi, "off": off, "valid": valid, "n": n}


def outside_ok(c_px, n_out, own_label: int, labels: np.ndarray, strip: Optional[np.ndarray], mmpp: float) -> np.ndarray:
	"""True where, up to ``OUT_MM`` along the outward normal, there is only paper (no other piece of the sheet, no white
	strip, not past the scan edge). ``c_px`` scan px; ``labels`` the sheet's pieces (0 = paper)."""
	c = np.asarray(c_px, float).reshape(-1, 2)
	return _outside(c, n_out, own_label, labels, strip, np.ones(len(c), bool), mmpp)


def _outside(c, n_out, own_label, labels, strip, ok, mmpp: float = 25.4 / 300.0):
	H, W = labels.shape[:2]
	for t in np.arange(0.3, OUT_MM + 1e-9, 0.3):
		p = c + n_out * (t / mmpp)
		xi, yi = np.round(p[:, 0]).astype(int), np.round(p[:, 1]).astype(int)
		inside = (xi >= 0) & (yi >= 0) & (xi < W) & (yi < H)
		ok &= inside
		xi, yi = np.clip(xi, 0, W - 1), np.clip(yi, 0, H - 1)
		lb = labels[yi, xi]
		ok &= (lb == 0) | (lb == own_label)
		if strip is not None:
			ok &= ~strip[yi, xi]
	return ok


def smooth_circ(v, sigma: float) -> np.ndarray:
	"""Gaussian smoothing of a circular sequence (``sigma`` in samples; 0 = unchanged)."""
	v = np.asarray(v, float)
	if sigma <= 0 or len(v) < 3:
		return v
	k = int(min(3 * sigma + 1, (len(v) - 1) // 2))
	x = np.arange(-k, k + 1)
	g = np.exp(-0.5 * (x / sigma) ** 2)
	g /= g.sum()
	return np.convolve(np.r_[v[-k:], v, v[:k]], g, "same")[k:-k]


def width_fn(curve):
	"""Circular linear interpolation of ``FACE_N_SECT`` values (centres at k·22.5°), mm, clipped at 0."""
	cv = np.clip(np.asarray(curve, float), 0.0, None)

	def f(phi):
		x = (np.asarray(phi, float) % 360.0) / (360.0 / FACE_N_SECT)
		i0 = np.floor(x).astype(int) % FACE_N_SECT
		a = x - np.floor(x)
		return cv[i0] * (1 - a) + cv[(i0 + 1) % FACE_N_SECT] * a
	return f


def sector_widths(phi, off, valid, light: bool, w_prud=None) -> tuple:
	"""``(widths (16,), measured (16,) bool, medians (16,))``: per sector, a light piece's median measured width minus
	``FACE_MARGEM_MM`` when the sector has at least ``FACE_MIN_PTS`` valid points, else the prudent width (already
	minus the margin); a dark piece the prudent width everywhere. ``medians`` (NaN where not measured) are the raw
	medians (the calibration of ``FACE_W_PRUD``)."""
	w_prud = np.asarray(FACE_W_PRUD if w_prud is None else w_prud, float)
	sec = sector_of(phi)
	med = np.full(FACE_N_SECT, np.nan)
	for s in range(FACE_N_SECT):
		m = valid & (sec == s)
		if int(m.sum()) >= FACE_MIN_PTS:
			med[s] = float(np.median(np.asarray(off, float)[m]))
	measured = np.isfinite(med) & bool(light)
	w = np.where(measured, np.clip(med - FACE_MARGEM_MM, 0.0, None), w_prud)
	return np.clip(w, 0.0, None), measured, med


def point_widths(phi, widths, ok_out) -> np.ndarray:
	"""Width per contour point: the sector curve interpolated at ``phi``, 0 where ``ok_out`` is False."""
	return width_fn(widths)(phi) * np.asarray(ok_out, float)


def derive_contour(c_mm, n_out, w_point, sigma: float = FACE_SMOOTH_SIGMA, grid: float = FACE_GRID_MM):
	"""The contour moved inward by ``w_point`` (mm, smoothed along the contour) without loops: the region of the
	silhouette MINUS the region swept by the recesses (the quadrilateral between two consecutive points and the tips of
	their recesses), on a ``grid`` mm grid; the outer contour of the largest component (mm, same frame), or None.
	On a smooth stretch it is the recess along the normal; at a convex corner tighter than the recess the loop stays in
	the swept region (ronda «sombra» decision 2 of the implementer)."""
	c = np.asarray(c_mm, float).reshape(-1, 2)
	n_out = np.asarray(n_out, float)
	d = np.clip(smooth_circ(np.asarray(w_point, float), sigma), 0.0, None)
	if not (d > 0).any():
		return c.copy()
	tip = c - n_out * d[:, None]
	o = c.min(0) - 1.0
	W, H = (np.ceil((c.max(0) + 1.0 - o) / grid).astype(int) + 1)
	sh = 4
	q = np.round((c - o) / grid * (1 << sh)).astype(np.int32)
	qt = np.round((tip - o) / grid * (1 << sh)).astype(np.int32)
	M = np.zeros((H, W), np.uint8)
	cv2.fillPoly(M, [q], 1, cv2.LINE_8, shift=sh)
	R = np.zeros((H, W), np.uint8)
	n = len(c)
	k = np.r_[np.arange(1, n), 0]
	on = (d > 0) | (d[k] > 0)
	quads = [np.array([q[i], q[k[i]], qt[k[i]], qt[i]], np.int32) for i in np.nonzero(on)[0]]
	if quads:
		cv2.fillPoly(R, quads, 1, cv2.LINE_8, shift=sh)
	E = (M > 0) & (R == 0)
	cs, _ = cv2.findContours(E.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	cc = max(cs, key=cv2.contourArea)
	cc = cv2.approxPolyDP(cc, 0.5, True).reshape(-1, 2).astype(float)
	return cc * grid + o


def recess_on_ray(poly_mm, pts_mm, n_out, t_max: float = 3.0, step: float = 0.02) -> np.ndarray:
	"""Distance (mm) along ``-n_out`` from each of ``pts_mm`` until inside the region of ``poly_mm``; NaN if not
	within ``t_max``."""
	c = np.asarray(poly_mm, float).reshape(-1, 2)
	P0 = np.asarray(pts_mm, float).reshape(-1, 2)
	g = FACE_GRID_MM
	o = np.minimum(c.min(0), P0.min(0)) - 1.0
	W, H = (np.ceil((np.maximum(c.max(0), P0.max(0)) + 1.0 - o) / g).astype(int) + 1)
	M = np.zeros((H, W), np.uint8)
	cv2.fillPoly(M, [np.round((c - o) / g * 16).astype(np.int32)], 1, cv2.LINE_8, shift=4)
	ts = np.arange(0.0, t_max + 1e-9, step)
	P = P0[:, None] - np.asarray(n_out, float)[:, None] * ts[None, :, None]
	xi = np.clip(np.round((P[..., 0] - o[0]) / g).astype(int), 0, W - 1)
	yi = np.clip(np.round((P[..., 1] - o[1]) / g).astype(int), 0, H - 1)
	ins = M[yi, xi] > 0
	k = ins.argmax(1)
	return np.where(ins.any(1), ts[k], np.nan)


def face_shift(c_mm, corners, face_mm) -> np.ndarray:
	"""``s`` (mm, the contour's frame): the face centre minus the silhouette centre, ``½ Σ_i r_i n_i`` over the 4 sides
	between ``corners`` (indices into ``c_mm``): ``r_i`` = median of :func:`recess_on_ray` of the side's points into
	``face_mm``, ``n_i`` = unit normal of the side's chord pointing into the piece. Zero without 4 corners or face."""
	c = np.asarray(c_mm, float).reshape(-1, 2)
	cor = [int(i) for i in (corners if corners is not None else [])]
	if len(cor) != 4 or face_mm is None or len(face_mm) < 3:
		return np.zeros(2)
	n = normals(c)
	r = recess_on_ray(face_mm, c, n)
	ctr = c[cor].mean(0)
	s = np.zeros(2)
	N = len(c)
	for j in range(4):
		a, b = cor[j], cor[(j + 1) % 4]
		idx = np.arange(a, b + 1) if b > a else np.r_[np.arange(a, N), np.arange(0, b + 1)]
		rv = r[idx]
		rv = rv[np.isfinite(rv)]
		if not len(rv):
			continue
		v = c[b] - c[a]
		nn = np.array([-v[1], v[0]]) / max(np.linalg.norm(v), 1e-9)
		if np.dot(ctr - (c[a] + c[b]) / 2.0, nn) < 0:
			nn = -nn
		s += 0.5 * float(np.median(rv)) * nn
	return s


# ---------------------------------------------------------------- one sheet (I/O)
def _repo() -> str:
	return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_sheet(sc: dict) -> dict:
	"""Image of a sheet (``scans/<id>.json`` dict): Lab float (L 0..100), distance to the background on the
	``segment_scan`` scale, the white strip mask, ``mmpp``."""
	from src import segmentation as SEG
	fp = sc["file"] if os.path.isabs(sc["file"]) else os.path.join(_repo(), sc["file"])
	bgr = cv2.imread(fp, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
	if bgr is None:
		raise FileNotFoundError(fp)
	mmpp = float((sc.get("meta") or {}).get("mm_per_px") or 25.4 / float(sc["dpi"]))
	lab = cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
	lab8 = cv2.cvtColor(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), cv2.COLOR_RGB2LAB).astype(np.float32)
	bg = SEG._rim_background(lab8, mmpp)
	wts = np.asarray(SEG._SCAN_LAB_WEIGHTS, np.float32)
	D = np.sqrt((((lab8 - np.asarray(bg, np.float32)) ** 2) * wts).sum(-1)).astype(np.float32)
	open_px = SEG._odd_kernel(0.42, mmpp)
	close_px = SEG._odd_kernel(0.76, mmpp)
	thr = SEG._scan_open_mask(lab8, bg, PAPEL_THR, open_px)
	thr = cv2.morphologyEx(thr, cv2.MORPH_CLOSE, np.ones((close_px, close_px), np.uint8))
	strip, _ = SEG._frame_strip_mask(lab8, thr)
	return {"lab": lab, "D": D, "strip": (strip > 0) if strip is not None else None, "shape": bgr.shape[:2],
			"mmpp": mmpp}


def sheet_labels(project, sc: dict, shape_hw) -> tuple:
	"""``(labels, {pid: (label, contour_px)})`` of every piece listed in the sheet (index contours)."""
	H, W = shape_hw
	labels = np.zeros((H, W), np.int32)
	conts = {}
	for k, p in enumerate(sc["pieces"]):
		try:
			c = project.contour_px(p["id"])
		except KeyError:
			c = None
		if c is None:
			continue
		c = np.asarray(c, float).reshape(-1, 2)
		conts[p["id"]] = (k + 1, c)
		cv2.fillPoly(labels, [np.round(c).astype(np.int32)], k + 1)
	return labels, conts


def piece_interior_L(sheet: dict, c_px) -> float:
	"""Median L* of the piece interior (the filled contour eroded ``INTERIOR_MM``); NaN if too small."""
	c = np.asarray(c_px, float).reshape(-1, 2)
	x0, y0 = np.floor(c.min(0)).astype(int) - 2
	x1, y1 = np.ceil(c.max(0)).astype(int) + 3
	H, W = sheet["shape"]
	x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
	m = np.zeros((y1 - y0, x1 - x0), np.uint8)
	cv2.fillPoly(m, [np.round(c - [x0, y0]).astype(np.int32)], 1)
	r = int(INTERIOR_MM / sheet["mmpp"])
	inner = cv2.erode(m, np.ones((2 * r + 1, 2 * r + 1), np.uint8))
	if inner.sum() < 50:
		return float("nan")
	return float(np.median(sheet["lab"][y0:y1, x0:x1, 0][inner > 0]))


def compute_sheet(project, sid: str, *, w_prud=None, with_measure: bool = False) -> dict:
	"""Face of every piece of sheet ``sid``: ``{pid: {poly (crop px float32), s (scan mm), widths, measured, medians,
	light, L, manual, n_valid}}`` (+ ``measure`` raw arrays with ``with_measure``). A piece with a painted edge has
	``poly`` = its edge and ``manual`` True (``auto`` = the face computed from its index as if it were not manual)."""
	from src import overrides as OV
	with open(project.p("scans", f"{sid}.json"), encoding="utf-8") as f:
		sc = json.load(f)
	sheet = read_sheet(sc)
	mmpp = sheet["mmpp"]
	labels, conts = sheet_labels(project, sc, sheet["shape"])
	arestas = OV.latest_arestas(project)
	out = {}
	for p in sc["pieces"]:
		pid = p["id"]
		if pid not in conts or not p.get("bbox"):
			continue
		lab_i, c = conts[pid]
		origin = np.asarray(p["bbox"][:2], float)
		L = piece_interior_L(sheet, c)
		light = bool(np.isfinite(L) and L >= FACE_L_CLARA)
		r = measure_contour(sheet, c)
		ok_out = _outside(c, r["n"], lab_i, labels, sheet["strip"], np.ones(len(c), bool), mmpp)
		w, measured, med = sector_widths(r["phi"], r["off"], r["valid"], light, w_prud)
		wp = point_widths(r["phi"], w, ok_out)
		poly_mm = derive_contour(c * mmpp, r["n"], wp)
		e = {"widths": w.astype(np.float32), "measured": measured, "medians": med.astype(np.float32), "light": light,
			 "L": float(L), "manual": False, "n_valid": int(r["valid"].sum()), "ok_out_frac": float(ok_out.mean())}
		if with_measure:
			e["measure"] = {"phi": r["phi"].astype(np.float32), "off": r["off"].astype(np.float32), "valid": r["valid"],
							"ok_out": ok_out, "c_px": c.astype(np.float32)}
		ar = OV.aresta_px(project, pid) if pid in arestas else None
		if ar is not None:
			e["auto_poly"] = None if poly_mm is None else (poly_mm / mmpp - origin).astype(np.float32)
			poly_mm = np.asarray(ar, float).reshape(-1, 2) * mmpp
			e["manual"] = True
		sh = project.shape(pid)
		s = np.zeros(2)
		if sh is not None and getattr(sh, "ok", False) and poly_mm is not None:
			s = face_shift(sh.c, sh.corners, poly_mm)
		e["s"] = s.astype(np.float64)
		e["poly"] = None if poly_mm is None else (poly_mm / mmpp - origin).astype(np.float32)
		out[pid] = e
	return out


# ---------------------------------------------------------------- storage (render/face/<scan>.npz)
_MEMO: dict = {}               # (abs project dir, sid) -> (stat key, content key, {pid: entry})
_LOCKS: dict = {}
_LOCKS_LOCK = threading.Lock()


def face_path(project, sid: str) -> str:
	return project.p("render", "face", f"{sid}.npz")


def _stat_key(project, sid: str) -> tuple:
	from src import overrides as OV
	out = []
	for fp in (project.p("scans", f"{sid}.json"), project.p("pieces", f"{sid}.npz"), OV.overrides_path(project)):
		try:
			st = os.stat(fp)
			out.append((st.st_size, st.st_mtime_ns))
		except OSError:
			out.append(None)
	return tuple(out)


def sheet_key(project, sid: str) -> str:
	"""Content key of the face of a sheet: ``FACE_VERSION``, the prudent widths, the sheet's ``scans`` json and
	``pieces`` npz bytes, and the painted edges of its pieces."""
	from src import overrides as OV
	h = hashlib.sha1()
	h.update(repr((FACE_VERSION, tuple(FACE_W_PRUD), FACE_MARGEM_MM, FACE_L_CLARA, FACE_MIN_PTS)).encode())
	for fp in (project.p("scans", f"{sid}.json"), project.p("pieces", f"{sid}.npz")):
		try:
			with open(fp, "rb") as f:
				h.update(f.read())
		except OSError:
			h.update(b"-")
	ar = OV.latest_arestas(project)
	pids = sorted(q.id for q in list(project.model.pieces.values()) if q.scan_id == sid and q.id in ar)
	for pid in pids:
		h.update(pid.encode())
		h.update(json.dumps(ar[pid].get("aresta_px")).encode())
	return h.hexdigest()


def _lock(key) -> threading.Lock:
	with _LOCKS_LOCK:
		lk = _LOCKS.get(key)
		if lk is None:
			lk = _LOCKS[key] = threading.Lock()
		return lk


def _save(project, sid: str, key: str, faces: dict) -> None:
	from src.state import write_atomic
	arrs = {"_key": np.array(key)}
	for pid, e in faces.items():
		arrs[f"{pid}__s"] = np.asarray(e["s"], np.float64)
		arrs[f"{pid}__widths"] = np.asarray(e["widths"], np.float32)
		arrs[f"{pid}__info"] = np.array([float(e["light"]), float(e["manual"]), e["L"], e["n_valid"]], np.float64)
		if e.get("poly") is not None:
			arrs[f"{pid}__poly"] = np.asarray(e["poly"], np.float32)
	fp = face_path(project, sid)
	os.makedirs(os.path.dirname(fp), exist_ok=True)
	write_atomic(fp, lambda tmp: np.savez_compressed(tmp, **arrs))


def _read(project, sid: str) -> Optional[tuple]:
	from src.state import read_retry
	fp = face_path(project, sid)
	if not os.path.exists(fp):
		return None

	def rd():
		with np.load(fp, allow_pickle=False) as z:
			return {k: z[k] for k in z.files}
	try:
		z = read_retry(rd)
	except (OSError, ValueError):
		return None
	key = str(z.get("_key", ""))
	faces = {}
	for k, v in z.items():
		pid, _, name = k.partition("__")
		if not name:
			continue
		faces.setdefault(pid, {})[name] = v
	out = {}
	for pid, d in faces.items():
		info = d.get("info", np.zeros(4))
		out[pid] = {"s": d.get("s", np.zeros(2)), "widths": d.get("widths"), "poly": d.get("poly"),
					"light": bool(info[0]), "manual": bool(info[1]), "L": float(info[2]), "n_valid": int(info[3])}
	return key, out


def load_sheet(project, sid: str, *, force: bool = False, compute: bool = True) -> Optional[dict]:
	"""``{pid: entry}`` of a sheet: from memory, from ``render/face/<sid>.npz`` when its key is the sheet's content
	key, else computed now and stored (one computation per sheet at a time). None when not stored and ``compute`` is
	False."""
	mk = (os.path.abspath(project.path), sid)
	sk = _stat_key(project, sid)
	m = _MEMO.get(mk)
	if m is not None and m[0] == sk and not force:
		return m[2]
	with _lock(mk):
		m = _MEMO.get(mk)
		if m is not None and m[0] == sk and not force:
			return m[2]
		key = sheet_key(project, sid)
		got = None if force else _read(project, sid)
		if got is not None and got[0] == key:
			faces = got[1]
		elif not compute:
			return None
		else:
			faces = compute_sheet(project, sid)
			_save(project, sid, key, faces)
			faces = _read(project, sid)[1]
		_MEMO[mk] = (sk, key, faces)
		return faces


def forget(project=None) -> None:
	"""Drop the in-memory faces (all, or of one project)."""
	if project is None:
		_MEMO.clear()
		return
	root = os.path.abspath(project.path)
	for k in [k for k in _MEMO if k[0] == root]:
		_MEMO.pop(k, None)


def piece_face(project, pid: str, *, compute: bool = True) -> Optional[dict]:
	"""The face entry of ``pid`` (:func:`load_sheet` of its sheet), or None."""
	p = project.piece(pid)
	if not p.scan_id:
		return None
	faces = load_sheet(project, p.scan_id, compute=compute)
	return None if faces is None else faces.get(pid)


def piece_sig(project, pid: str) -> Optional[str]:
	"""Cache key of ``pid``'s face (the content key of its sheet as last loaded), or None when not loaded."""
	p = project.piece(pid)
	if not p.scan_id:
		return None
	root = os.path.abspath(project.path)
	m = _MEMO.get((root, p.scan_id))
	if m is None or m[0] != _stat_key(project, p.scan_id):
		load_sheet(project, p.scan_id)
		m = _MEMO.get((root, p.scan_id))
	return None if m is None else m[1]


def face_mask(entry: dict, shape_hw) -> Optional[np.ndarray]:
	"""Bool mask (crop px) of the face polygon of ``entry``, or None."""
	poly = None if entry is None else entry.get("poly")
	if poly is None or len(poly) < 3:
		return None
	H, W = shape_hw
	m = np.zeros((H, W), np.uint8)
	cv2.fillPoly(m, [np.round(np.asarray(poly, float) * 16).astype(np.int32)], 1, cv2.LINE_8, shift=4)
	return m > 0


# ---------------------------------------------------------------- CLI
def main(argv=None) -> int:
	from src.state import Project
	ap = argparse.ArgumentParser(description="Face das peças para o desenho do tabuleiro (pré-cálculo por folha).")
	ap.add_argument("--project", required=True)
	ap.add_argument("--folhas", default="")
	ap.add_argument("--forcar", action="store_true", help="recalcula mesmo com a chave igual")
	a = ap.parse_args(argv)
	pr = Project.open(a.project)
	sids = a.folhas.split(",") if a.folhas else sorted(pr.model.scans)
	t_all = time.time()
	worst = 0.0
	for sid in sids:
		t0 = time.time()
		faces = load_sheet(pr, sid, force=a.forcar)
		dt = time.time() - t0
		worst = max(worst, dt)
		n_light = sum(1 for e in faces.values() if e["light"])
		print(f"{sid}: {len(faces)} peças ({n_light} claras) {dt:.1f} s", flush=True)
	print(f"total {time.time() - t_all:.1f} s; pior folha {worst:.1f} s")
	return 0


if __name__ == "__main__":
	sys.exit(main())
