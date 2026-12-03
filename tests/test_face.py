"""Ronda 2026-12-03 «juntas-desenho»: a face das peças para o desenho do tabuleiro (:mod:`src.face`).

Sintéticos: a faixa escura S/O sai; sem papel do lado de fora não há recuo; o contorno derivado é simples (sem laços);
a peça escura usa a largura prudente; a peça com aresta pintada usa a aresta; o centro da face desenhada cai no centro
da célula nas 4 rotações (tolerância fixada antes: 0,02 mm), e sem o deslocamento falha por ≈ ½ da sombra; o
interruptor desligado desenha os mesmos bytes; a chave do fit não vê o bloco ``desenho``.
"""
import json

import cv2
import numpy as np
import pytest

import synth
from src import face as F
from src import render

MMPP = 25.4 / 300.0
PAPER = (78.0, -50.0, 48.0)
LIGHT = (90.0, 0.0, 5.0)
DARK = (25.0, 0.0, 0.0)
BAND_MM = 1.2


def _sheet(rect=(100, 100, 277, 277), band_mm=BAND_MM, face_lab=LIGHT, size=(420, 420)):
	"""A sheet dict like :func:`src.face.read_sheet`: paper, one square piece ``rect`` (px, x0 y0 x1 y1) whose S and W
	bands of ``band_mm`` are dark (the scanner's shadow inside the index silhouette)."""
	H, W = size
	lab = np.zeros((H, W, 3), np.float32) + np.array(PAPER, np.float32)
	x0, y0, x1, y1 = rect
	lab[y0:y1, x0:x1] = face_lab
	b = int(round(band_mm / MMPP))
	lab[y1 - b:y1, x0:x1] = DARK
	lab[y0:y1, x0:x0 + b] = DARK
	D = np.sqrt(((lab - np.array(PAPER, np.float32)) ** 2).sum(-1)).astype(np.float32)
	return {"lab": lab, "D": D, "strip": None, "shape": (H, W), "mmpp": MMPP}


def _rect_contour(rect):
	"""Dense contour (1 px) of the rectangle ``rect`` (px, the last row/column inside)."""
	x0, y0, x1, y1 = rect
	x1, y1 = x1 - 1, y1 - 1
	top = [(x, y0) for x in range(x0, x1)]
	right = [(x1, y) for y in range(y0, y1)]
	bot = [(x, y1) for x in range(x1, x0, -1)]
	left = [(x0, y) for y in range(y1, y0, -1)]
	return np.array(top + right + bot + left, float)


def _face(sheet, c, labels=None, light=None):
	r = F.measure_contour(sheet, c)
	if labels is None:
		labels = np.zeros(sheet["shape"], np.int32)
		cv2.fillPoly(labels, [np.round(c).astype(np.int32)], 1)
	ok = F.outside_ok(c, r["n"], 1, labels, None, MMPP)
	if light is None:
		light = True
	w, meas, med = F.sector_widths(r["phi"], r["off"], r["valid"], light)
	poly = F.derive_contour(c * MMPP, r["n"], F.point_widths(r["phi"], w, ok))
	return poly, w, meas, ok


def _simple(c, n=300):
	c = np.asarray(c, float)
	p = c[np.linspace(0, len(c), n, endpoint=False).astype(int)]
	q = np.roll(p, -1, 0)

	def cross(o, a, b):
		return (a[..., 0] - o[..., 0]) * (b[..., 1] - o[..., 1]) - (a[..., 1] - o[..., 1]) * (b[..., 0] - o[..., 0])
	A, B, C, D = p[:, None], q[:, None], p[None], q[None]
	inter = (cross(A, B, C) * cross(A, B, D) < 0) & (cross(C, D, A) * cross(C, D, B) < 0)
	i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
	adj = (np.abs(i - j) <= 1) | (np.abs(i - j) == n - 1)
	return not bool((inter & ~adj).any())


def _mid_recess(c_px, poly):
	"""Recess (mm) of ``poly`` from the middle of each side of the square contour ``c_px``."""
	cmin, cmax = (c_px * MMPP).min(0), (c_px * MMPP).max(0)
	mid = (cmin + cmax) / 2
	pts = {"N": ([mid[0], cmin[1]], [0, -1]), "S": ([mid[0], cmax[1]], [0, 1]),
		   "W": ([cmin[0], mid[1]], [-1, 0]), "E": ([cmax[0], mid[1]], [1, 0])}
	return {k: float(F.recess_on_ray(poly, [p], [n])[0]) for k, (p, n) in pts.items()}


def test_shadow_band_on_s_and_w_leaves_the_face():
	rect = (100, 100, 277, 277)
	sh = _sheet(rect)
	c = _rect_contour(rect)
	poly, w, meas, ok = _face(sh, c)
	assert ok.all()
	assert meas[4] and meas[8]                              # S and W sectors measured on a light piece
	assert abs(w[4] - (BAND_MM - F.FACE_MARGEM_MM)) <= 0.1 and abs(w[8] - (BAND_MM - F.FACE_MARGEM_MM)) <= 0.1
	assert w[0] <= 0.1 and w[12] <= 0.1                     # E and N: nothing to take
	exp = BAND_MM - F.FACE_MARGEM_MM
	r = _mid_recess(c, poly)
	assert abs(r["S"] - exp) <= 0.12 and abs(r["W"] - exp) <= 0.12     # S and W moved in by the band − margin
	assert r["N"] <= 0.12 and r["E"] <= 0.12                            # N and E stay
	assert _simple(poly)


def test_no_recess_where_the_outside_is_not_paper():
	rect = (100, 100, 277, 277)
	sh = _sheet(rect)
	c = _rect_contour(rect)
	labels = np.zeros(sh["shape"], np.int32)
	cv2.fillPoly(labels, [np.round(c).astype(np.int32)], 1)
	labels[277:300, 90:290] = 2                              # another piece just below the S side (contact)
	poly, w, meas, ok = _face(sh, c, labels=labels)
	assert not ok.all() and ok.any()
	r = _mid_recess(c, poly)
	assert r["S"] <= 0.12                                    # S side kept: no paper outside, no recess
	assert r["W"] > 0.9                                      # W side still recessed


def test_derived_contour_has_no_loops_at_tight_corners():
	# a piece with a narrow tab on the S side and a recess larger than the tab's corner radius
	ang = np.linspace(0, 2 * np.pi, 900, endpoint=False)
	body = np.stack([10 * np.cos(ang), 10 * np.sin(ang)], 1)
	body[:, 1] = np.where(np.abs(body[:, 0]) < 1.0, body[:, 1] + 3.0 * (body[:, 1] > 0), body[:, 1])
	n = F.normals(body / MMPP)
	w = np.full(len(body), 1.4)
	poly = F.derive_contour(body, n, w)
	assert poly is not None and len(poly) > 10
	assert _simple(poly)


def test_dark_piece_uses_the_prudent_width():
	sh = _sheet(face_lab=(40.0, 10.0, 30.0))
	c = _rect_contour((100, 100, 277, 277))
	r = F.measure_contour(sh, c)
	w, meas, med = F.sector_widths(r["phi"], r["off"], r["valid"], False)
	assert not meas.any()
	assert np.allclose(w, np.asarray(F.FACE_W_PRUD))
	# a light piece without valid points falls back to it too
	w2, meas2, _ = F.sector_widths(r["phi"], r["off"], np.zeros(len(c), bool), True)
	assert not meas2.any() and np.allclose(w2, np.asarray(F.FACE_W_PRUD))


def test_prudent_width_never_above_the_light_p10_minus_margin():
	p10 = [0.05, 0.1, 0.525, 0.95, 1.2, 1.3, 1.4, 1.1, 0.8, 0.5, 0.15, 0.0, 0.0, 0.05, 0.05, 0.05]
	for w, p in zip(F.FACE_W_PRUD, p10):
		assert w <= max(0.0, p - F.FACE_MARGEM_MM) + 1e-9


def _square_with_band(side_mm=16.0, band=BAND_MM, n_side=400):
	"""Silhouette square (mm, scan frame) with corners, and its face (the square minus ``band`` at S and W)."""
	t = np.linspace(0, 1, n_side, endpoint=False)
	a, b = 10.0, 10.0 + side_mm
	top = np.stack([a + t * side_mm, np.full_like(t, a)], 1)
	right = np.stack([np.full_like(t, b), a + t * side_mm], 1)
	bot = np.stack([b - t * side_mm, np.full_like(t, b)], 1)
	left = np.stack([np.full_like(t, a), b - t * side_mm], 1)
	c = np.vstack([top, right, bot, left])
	corners = [0, n_side, 2 * n_side, 3 * n_side]
	face = np.array([[a + band, a], [b, a], [b, b - band], [a + band, b - band]], float)
	return c, corners, face


def test_face_shift_is_half_the_band_towards_the_lit_sides():
	c, cor, face = _square_with_band()
	s = F.face_shift(c, cor, face)
	assert abs(s[0] - BAND_MM / 2) <= 0.02 and abs(s[1] + BAND_MM / 2) <= 0.02


@pytest.mark.parametrize("theta", [0.0, 90.0, 180.0, 270.0])
def test_face_centre_lands_on_the_cell_centre_in_the_four_rotations(theta):
	"""Tolerance fixed before (plan of 2026-12-03): 0.02 mm. Without ``s`` the error is ≈ ½ band per axis."""
	prof = synth.profile(rows=3, cols=3)
	c, cor, face = _square_with_band()
	mmpp = 0.02                                              # a fine crop: the centroid error is the method's
	origin = np.array([8.0, 8.0]) / mmpp
	Hc = Wc = int(round(20.0 / mmpp))
	m = np.zeros((Hc, Wc), np.uint8)
	cv2.fillPoly(m, [np.round((face / mmpp - origin) * 16).astype(np.int32)], 255, cv2.LINE_8, shift=4)
	rgba = np.dstack([np.full((Hc, Wc, 3), 200, np.uint8), m])
	pivot = c[cor].mean(0)                                   # the corner centre of the silhouette
	pl = {"theta_deg": theta, "pivot_mm": pivot.tolist(), "cell": [2, 2], "dx_mm": 0.0, "dy_mm": 0.0}
	s = F.face_shift(c, cor, face)
	ppm = 50.0
	ctr = render.cell_centre_mm(prof, 2, 2)
	ox, oy = (ctr[0] - 15.0) * ppm, (ctr[1] - 15.0) * ppm
	W = H = int(30.0 * ppm)

	def centre(sv):
		rd = (rgba, None, 0, mmpp, origin, sv)
		g = render._job_geom(prof, pl, rd, "pieces", ppm, ox, oy, W, H)
		A = g[2]
		out = cv2.warpAffine(m, A, (W, H), flags=cv2.INTER_LINEAR)
		ys, xs = np.nonzero(out)
		wts = out[ys, xs].astype(float)
		px = np.array([(xs * wts).sum(), (ys * wts).sum()]) / wts.sum()
		return np.array([(px[0] + 0.5 + ox) / ppm, (px[1] + 0.5 + oy) / ppm])
	err = np.linalg.norm(centre(s) - ctr)
	assert err <= 0.02, err
	err0 = np.linalg.norm(centre(None) - ctr)
	assert abs(err0 - BAND_MM / 2 * np.sqrt(2)) <= 0.05        # the shadow pushes the face off by ½ band per axis


# ---------------------------------------------------------------- project level
@pytest.fixture
def proj(tmp_path):
	from test_query import _project
	pr, placed, tw, dec = _project(tmp_path)
	pr.place(tw, (3, 4))
	pr.save()
	from src.state import Project
	F.forget()
	return Project.open(pr.path), placed, tw, dec


def _switch(pr, on):
	from src.profile import with_face_switch
	fp = pr.p(pr.meta.get("puzzle", "puzzle.json"))
	with open(fp, "rb") as f:
		raw = f.read()
	with open(fp, "wb") as f:
		f.write(with_face_switch(raw, on))
	from src.state import Project
	return Project.open(pr.path)


def test_switch_off_by_default_and_off_draws_the_same_bytes(proj):
	pr, placed, tw, dec = proj
	assert not F.enabled(pr)
	assert render.draw_params(pr) == (F.FACE_VERSION, False)
	a = render.compose_board(pr, 120, layers=("art", "pieces"))
	rd = render.piece_ready(pr, placed)
	assert len(rd) == 6 and rd[5] is None
	b = render.compose_board(pr, 120, layers=("art", "pieces"), ready=lambda pid: render.piece_ready(pr, pid, face=False))
	assert a.tobytes() == b.tobytes()
	pr2 = _switch(pr, True)
	assert F.enabled(pr2) and render.draw_params(pr2) == (F.FACE_VERSION, True)
	c = render.compose_board(pr2, 120, layers=("art", "pieces"))
	assert c.tobytes() != a.tobytes()
	rd2 = render.piece_ready(pr2, placed)
	assert rd2[5] is not None and (rd2[0][..., 3] > 0).sum() < (rd[0][..., 3] > 0).sum()   # the face is smaller
	pr3 = _switch(pr2, False)
	assert render.compose_board(pr3, 120, layers=("art", "pieces")).tobytes() == a.tobytes()


def test_fit_key_does_not_see_the_drawing_block(proj):
	from src import fit
	pr, placed, tw, dec = proj
	before = fit._profile_sha(pr)
	pr2 = _switch(pr, True)
	assert fit._profile_sha(pr2) == before
	from src import server as S
	assert S.ReadyCache.key(pr, placed) != S.ReadyCache.key(pr2, placed)   # the drawing cache does


def test_faces_are_stored_per_sheet_and_reloaded(proj):
	pr, placed, tw, dec = proj
	sid = pr.piece(placed).scan_id
	faces = F.load_sheet(pr, sid)
	assert set(faces) >= {placed, tw, dec}
	fp = F.face_path(pr, sid)
	import os
	assert os.path.exists(fp)
	F.forget()
	again = F.load_sheet(pr, sid, compute=False)
	assert again is not None and np.allclose(again[placed]["s"], faces[placed]["s"])
	assert np.allclose(again[placed]["poly"], faces[placed]["poly"])
	e = faces[placed]
	assert not e["light"] and np.allclose(e["widths"], F.FACE_W_PRUD)        # coloured synthetic pieces are dark


def test_painted_edge_is_the_face(proj, monkeypatch):
	from src import overrides as OV
	pr, placed, tw, dec = proj
	c = np.asarray(pr.contour_px(placed), float).reshape(-1, 2)
	ctr = c.mean(0)
	edge = ctr + (c - ctr) * 0.95                                  # the painted edge: a little inside the index
	monkeypatch.setattr(OV, "latest_arestas", lambda project: {placed: {"aresta_px": edge.tolist(), "t": "x"}})
	F.forget()
	sid = pr.piece(placed).scan_id
	faces = F.compute_sheet(pr, sid)
	e = faces[placed]
	assert e["manual"] and e["auto_poly"] is not None
	origin = np.asarray(pr.piece(placed).bbox[:2], float)
	assert np.allclose(e["poly"], edge - origin, atol=1e-3)        # never changed
	assert np.linalg.norm(e["s"]) < 0.2                            # a uniform edge: almost no shift
