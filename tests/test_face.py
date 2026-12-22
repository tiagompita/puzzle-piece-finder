"""Ronda 2026-12-03 «juntas-desenho»: a face das peças para o desenho do tabuleiro (:mod:`src.desenho.face`).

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
from src.desenho import face as F
from src.desenho import render

MMPP = 25.4 / 300.0
PAPER = (78.0, -50.0, 48.0)
LIGHT = (90.0, 0.0, 5.0)
DARK = (25.0, 0.0, 0.0)
BAND_MM = 1.2


def _sheet(rect=(100, 100, 277, 277), band_mm=BAND_MM, face_lab=LIGHT, size=(420, 420)):
	"""A sheet dict like :func:`src.desenho.face.read_sheet`: paper, one square piece ``rect`` (px, x0 y0 x1 y1) whose S and W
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
	"""C3(c): both prudent tables of face-2 at most the light pieces' p10 minus the margin (calibration 2026-12-03,
	``face_calibrar2.py``), the encaixe table never above the straight one."""
	p10 = [0.05, 0.05, 0.35, 0.815, 1.15, 1.2, 1.45, 1.1, 0.7, 0.35, 0.1, 0.0, 0.0, 0.05, 0.1, 0.05]
	p10_enc = [0.05, 0.05, 0.4, 0.9, 1.2, 1.35, 1.4, 1.1, 0.75, 0.4, 0.1, 0.0, 0.0, 0.05, 0.05, 0.05]
	for w, p in zip(F.FACE_W_PRUD, p10):
		assert w <= max(0.0, p - F.FACE_MARGEM_MM) + 1e-9
	for w, we, p in zip(F.FACE_W_PRUD, F.FACE_W_PRUD_ENC, p10_enc):
		assert we <= max(0.0, p - F.FACE_MARGEM_MM) + 1e-9 and we <= w + 1e-9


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
	from src.projeto.state import Project
	F.forget()
	return Project.open(pr.path), placed, tw, dec


def _switch(pr, on):
	from src.projeto.profile import with_face_switch
	fp = pr.p(pr.meta.get("puzzle", "puzzle.json"))
	with open(fp, "rb") as f:
		raw = f.read()
	with open(fp, "wb") as f:
		f.write(with_face_switch(raw, on))
	from src.projeto.state import Project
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
	from src.encaixe import fit
	pr, placed, tw, dec = proj
	before = fit._profile_sha(pr)
	pr2 = _switch(pr, True)
	assert fit._profile_sha(pr2) == before
	from src.interface import server as S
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
	from src.desenho import overrides as OV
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


# ---------------------------------------------------------------- face-2 (ronda 2026-12-03 «juntas-posicao»)
def _circle(cx, cy, r, n=90):
	a = np.linspace(0, 2 * np.pi, n, endpoint=False)
	return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)


def _piece_masks(phi_k: int, mmpp: float, shadow_mm: float = BAND_MM, size_mm: float = 30.0):
	"""A synthetic piece (face frame: a 18.2 mm body, a tab on E, a blank on N) turned by ``phi_k`` x 90° in the scan,
	rasterised at ``mmpp``; the silhouette = the face plus the scanner's shadow ``shadow_mm`` towards scan S and W
	(Minkowski sum with the square [-w, 0] x [0, w]). Returns ``(face mask, silhouette mask, true body corners (scan mm,
	TL TR BR BL of the face frame), true silhouette body corners (scan mm), rotation of the face in the scan (deg))``."""
	n = int(round(size_mm / mmpp))
	half = 9.1
	body = np.array([[-half, -half], [half, -half], [half, half], [-half, half]])
	R = render._R(90.0 * phi_k)
	ctr = np.array([size_mm / 2, size_mm / 2])

	def to_scan(P):
		return np.asarray(P, float) @ R.T + ctr

	def fill(m, P, v):
		cv2.fillPoly(m, [np.round(to_scan(P) / mmpp * 16).astype(np.int32)], v, cv2.LINE_8, shift=4)
	face = np.zeros((n, n), np.uint8)
	fill(face, body, 1)
	fill(face, _circle(half + 2.0, 0.0, 2.2), 1)
	fill(face, [[half - 0.5, -1.2], [half + 1.0, -1.2], [half + 1.0, 1.2], [half - 0.5, 1.2]], 1)
	fill(face, _circle(0.0, -half + 3.0, 2.0), 0)
	fill(face, [[-1.1, -half - 0.5], [1.1, -half - 0.5], [1.1, -half + 1.5], [-1.1, -half + 1.5]], 0)
	w = int(round(shadow_mm / mmpp))
	sil = face.copy()
	for dx in range(0, w + 1):
		sh = np.zeros_like(face)
		sh[:, : n - dx] = face[:, dx:]
		for dy in range(0, w + 1, max(1, w // 12)):
			sil |= np.roll(sh, dy, 0)
		sil |= np.roll(sh, w, 0)
	tc = to_scan(body)
	# the silhouette's body corners: the face's moved by the shadow where it falls (scan W = -x, S = +y)
	sc = tc.copy()
	for i in range(4):
		if tc[i, 0] <= ctr[0]:
			sc[i, 0] -= shadow_mm
		if tc[i, 1] >= ctr[1]:
			sc[i, 1] += shadow_mm
	return face, sil, tc, sc, 90.0 * phi_k


def _outer(mask, mmpp):
	"""Outer contour (mm), in the orientation of :class:`src.leitura.shape.Shape` (positive shoelace in image coordinates)."""
	cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	c = max(cs, key=cv2.contourArea).reshape(-1, 2).astype(float) * mmpp
	x, y = c[:, 0], c[:, 1]
	if np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:
		c = c[::-1]
	return c


@pytest.mark.parametrize("phi_k", [0, 1, 2, 3])
def test_c7_face_position_in_the_four_rotations(phi_k):
	"""C7 (fixed before measuring): the face corners' centroid on the cell centre <= 0.02 mm, the drawing rotation within
	0.05° of the true one, the gaps to opposite cell lines equal within 0.04 mm; without the face rule the centroid is
	off by >= 0.4 mm."""
	mmpp = 0.02
	prof = synth.profile(rows=3, cols=3)
	face, sil, tc, sc, phi = _piece_masks(phi_k, mmpp)
	c = _outer(sil, mmpp)
	corners = [int(np.argmin(np.linalg.norm(c - q, axis=1))) for q in sc]
	assert np.linalg.norm(c[corners] - sc, axis=1).max() <= 0.03
	fpoly = _outer(face, mmpp)
	P4, F4 = F.face_corners(c, corners, fpoly)
	# the stored placement: the silhouette corners Kabsch'ed onto the cell (assignment k of the true rotation)
	T0 = render.cell_corners_mm(prof, 2, 2)
	theta_true = -phi
	best = None
	for k in range(4):
		th, t, rms = render.kabsch_2d(P4, np.roll(T0, -k, axis=0))
		d = abs(float(render.wrap_deg(th - theta_true)))
		if best is None or d < best[0]:
			best = (d, k, th)
	_, k, th = best
	pl = {"theta_deg": th, "pivot_mm": P4.mean(0).tolist(), "cell": [2, 2], "dx_mm": 0.0, "dy_mm": 0.0,
		  "rotation": "corners", "method": "corners", "corner": {"k": k}}
	s = F4.mean(0) - P4.mean(0)
	thd, piv = render.draw_pose(prof, pl, s, (P4, F4))
	ctr = render.cell_centre_mm(prof, 2, 2)

	def board(theta, pivot, pts):
		return (np.asarray(pts, float) - np.asarray(pivot, float)) @ render._R(theta).T + ctr
	B = board(thd, piv, tc)                                   # the TRUE face body corners on the board
	assert np.linalg.norm(B.mean(0) - ctr) <= 0.02
	assert abs(float(render.wrap_deg(thd - theta_true))) <= 0.05
	x0, y0 = T0.min(0)
	x1, y1 = T0.max(0)
	assert abs((B[:, 0].min() - x0) - (x1 - B[:, 0].max())) <= 0.04
	assert abs((B[:, 1].min() - y0) - (y1 - B[:, 1].max())) <= 0.04
	B0 = board(*render.draw_pose(prof, pl), tc)              # silhouette rule (switch off)
	assert np.linalg.norm(B0.mean(0) - ctr) >= 0.4


def _sheet_from_masks(face, sil, mmpp):
	H, W = face.shape
	lab = np.zeros((H, W, 3), np.float32) + np.array(PAPER, np.float32)
	lab[sil > 0] = DARK
	lab[face > 0] = LIGHT
	D = np.sqrt(((lab - np.array(PAPER, np.float32)) ** 2).sum(-1)).astype(np.float32)
	return {"lab": lab, "D": D, "strip": None, "shape": (H, W), "mmpp": mmpp}


def _narrow_blank_piece(mmpp=MMPP, wide=BAND_MM, narrow=0.5):
	"""A light piece in the scan (no rotation) with the blank on E: shadow ``wide`` on the straight S / W sides, only
	``narrow`` inside the blank (its N wall faces S). Returns ``(sheet, index contour px, face mask, quad mm, pocket box
	mm)``."""
	n = int(round(36.0 / mmpp))
	ctr = np.array([18.0, 18.0])
	half = 9.1

	def fill(m, P, v):
		cv2.fillPoly(m, [np.round((np.asarray(P, float) + ctr) / mmpp * 16).astype(np.int32)], v, cv2.LINE_8, shift=4)
	face = np.zeros((n, n), np.uint8)
	fill(face, [[-half, -half], [half, -half], [half, half], [-half, half]], 1)
	box = np.array([[half - 4.0, -2.5], [half + 0.5, -2.5], [half + 0.5, 2.5], [half - 4.0, 2.5]])
	fill(face, box, 0)                                        # the blank: a pocket 4 mm deep, 5 mm tall, open to E

	def dil(m, wmm):
		w = int(round(wmm / mmpp))
		k = np.zeros((2 * w + 1, 2 * w + 1), np.uint8)
		k[0:w + 1, w:2 * w + 1] = 1                          # the output gets the face from up to w px N and E: shadow S and W
		return cv2.dilate(m, k)
	inbox = np.zeros_like(face)
	fill(inbox, box + [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]], 1)
	sil = np.where(inbox > 0, dil(face, narrow), dil(face, wide))
	sil = np.maximum(sil, face)
	sheet = _sheet_from_masks(face, sil, mmpp)
	cs, _ = cv2.findContours(sil.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	c = max(cs, key=cv2.contourArea).reshape(-1, 2).astype(float)
	quad = np.array([[-half - wide, -half], [half, -half], [half, half + wide], [-half - wide, half + wide]]) + ctr
	return sheet, c, face, quad, box + ctr


def _densify(poly, step):
	p = np.asarray(poly, float).reshape(-1, 2)
	q = np.roll(p, -1, 0)
	out = []
	for a, b in zip(p, q):
		k = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
		t = np.arange(k)[:, None] / k
		out.append(a + (b - a) * t)
	return np.vstack(out)


def _signed_to_face(pts_mm, face, mmpp):
	"""Signed distance (mm) of each point to the boundary of ``face``: > 0 inside, < 0 outside."""
	cs, _ = cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	cnt = max(cs, key=cv2.contourArea).astype(np.float32)
	return np.array([cv2.pointPolygonTest(cnt, (float(x / mmpp), float(y / mmpp)), True) for x, y in pts_mm]) * mmpp


def test_c8_width_point_by_point_in_the_blank():
	"""C8 (fixed before measuring): the derived face never enters the true face by more than 0.05 mm anywhere (blank
	included) and stays within FACE_MARGEM_MM + 0.15 mm of it outside the blank; the sector rule bites >= 0.3 mm in the
	same blank."""
	sheet, c, face, quad, box = _narrow_blank_piece()
	labels = np.zeros(sheet["shape"], np.int32)
	cv2.fillPoly(labels, [np.round(c).astype(np.int32)], 1)
	q = F.piece_face_poly(sheet, c, 1, labels, True, quad)
	assert q["enc"].any() and (q["level"] == 1).any()
	pts = _densify(q["poly_mm"], 0.02)
	d = _signed_to_face(pts, face, MMPP)
	assert d.max() <= 0.05, d.max()
	lo, hi = box.min(0) - 0.5, box.max(0) + 0.5
	out_blank = ~((pts[:, 0] >= lo[0]) & (pts[:, 0] <= hi[0]) & (pts[:, 1] >= lo[1]) & (pts[:, 1] <= hi[1]))
	assert (-d[out_blank]).max() <= F.FACE_MARGEM_MM + 0.15, (-d[out_blank]).max()
	# the sector rule of face-1 on the same piece
	r = q["r"]
	w, meas, med = F.sector_widths(r["phi"], r["off"], r["valid"], True)
	old = F.derive_contour(c * MMPP, r["n"], F.point_widths(r["phi"], w, q["ok_out"]))
	d_old = _signed_to_face(_densify(old, 0.02), face, MMPP)
	assert d_old.max() >= 0.3, d_old.max()


def test_local_widths_never_above_the_own_measurement():
	phi = np.full(40, 90.0)
	off = np.r_[np.full(20, 1.2), np.full(20, 0.5)]
	valid = np.ones(40, bool)
	arc = np.arange(40) * 0.085
	w, lvl = F.local_widths(phi, off, valid, True, np.zeros(40, bool), np.full(16, 1.1), np.ones(16, bool), arc)
	assert (lvl == 1).all()
	assert (w <= off - F.FACE_MARGEM_MM + 1e-9).all()
	# a dark piece: the prudent width, inside the encaixes the encaixe table
	w2, lvl2 = F.local_widths(phi, off, valid, False, np.r_[np.zeros(20, bool), np.ones(20, bool)], np.zeros(16),
							  np.zeros(16, bool), arc)
	assert (lvl2 == 3).all()
	assert np.allclose(w2[:20], F.width_fn(F.FACE_W_PRUD)(phi[:20]))
	assert np.allclose(w2[20:], F.width_fn(F.FACE_W_PRUD_ENC)(phi[20:]))


def test_encaixe_mask_marks_tabs_and_blanks():
	quad = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], float)
	pts = np.array([[5, 0.2], [5, -2.0], [5, 2.0], [9.5, 5.0], [12.5, 5.0]], float)
	assert F.encaixe_mask(pts, quad).tolist() == [False, True, True, False, True]
	assert not F.encaixe_mask(pts, None).any()


def test_draw_pose_off_is_the_entry_and_manual_keeps_its_rotation():
	prof = synth.profile(rows=3, cols=3)
	pl = {"theta_deg": 3.0, "pivot_mm": [1.0, 2.0], "cell": [2, 2], "dx_mm": 0.3, "dy_mm": -0.2, "rotation": "manual",
		  "method": "manual", "manual": True, "corner": {"k": 1}}
	assert render.draw_pose(prof, pl) == (3.0, [1.0, 2.0])
	P4 = np.array([[0, 0], [18.5, 0.0], [18.5, 18.5], [0, 18.5]], float)
	F4 = P4 + [[1.0, 0], [0, 0], [0, -1.0], [1.0, -1.0]]
	th, piv = render.draw_pose(prof, pl, F4.mean(0) - P4.mean(0), (P4, F4))
	assert th == 3.0 and np.allclose(piv, np.array([1.0, 2.0]) + F4.mean(0) - P4.mean(0))
