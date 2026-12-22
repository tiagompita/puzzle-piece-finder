"""The scanner's shadow taken OUT of the drawing of each piece, and the pieces pushed against their neighbours (2026-12-10).

Tiago's rule (2026-12-06, again 2026-12-10): the dark band between pieces on the board is removed, never painted over
with the colour of the piece. The flatbed scanner lights the pieces from one side, so the silhouette that
:func:`src.leitura.segmentation.segment_scan` keeps carries, on the S side of the scan (and a thin band on the W side), a
near-black band (L* 3–20 out to ≈ 1.0–1.2 mm, measured 2026-12-10 on sky, cloud and grass pieces) plus a thin dark
green fringe of shaded paper. Drawn as part of the piece it is the black line between pieces.

* :func:`shadow_mask` (pure): the pixels of a cleaned crop that are that band. A «core» = pixels near the outline
  (≤ ``CORE_MM`` where the outward normal points S, ≤ ``CORE_W_MM`` where it points W; never on the N / E sides, where
  the scanner casts no shadow), dark (L* below ``CORE_L`` and below ``CORE_FRAC`` × the piece's own interior L*) and
  grey (chroma < ``CORE_C``), opened by 3 × 3 (the dark dots of a printed texture are not a band) and connected to the
  outline. Everything the core cuts off from the face (the core and the shaded paper beyond it) is removed, plus a
  thin transition (≤ ``TRANS_MM`` from the cut, darker than ``TRANS_FRAC`` × interior). Only a piece whose interior
  L* is at least ``LIGHT_MIN`` is cut (on dark grass the band does not show and cutting it opens holes). A piece that would lose more
  than ``1 − MIN_KEEP`` of its area keeps its drawing (a safety, never seen on the 1233 placed pieces of 2026-12-10).
* :func:`offsets`: with the band gone, the faces of two neighbours no longer touch where the silhouettes did. Each
  placed piece is moved (≤ ``MOVE_MAX_MM``, translation only) so that the mean gap to its placed neighbours across
  each shared side goes to zero (Jacobi iterations, half steps, as :func:`src.desenho.render.relax`). A pose set by Tiago is
  never moved; a border piece keeps its flat side on the frame line. Kept in ``render/encosto.json`` per piece, keyed
  by its placement entry, and updated locally (the changed pieces and two rings around them) when the board changes.

Drawing only: never the index, the log, ``render/placements.json``, the fit or the suggestions. A piece with a painted
edge (Tiago's manual outline) is already drawn without the shadow and is not cut (it still moves with its neighbours).
Switch: ``calibration.desenho.sem_sombra`` of ``puzzle.json`` (off when absent: the board is then byte for byte as
before).
"""
import json
import os
import threading
from typing import Optional

import cv2
import numpy as np

__all__ = ["SOMBRA_VERSION", "corte_mm", "corte_extra", "face_by_shift", "suporte", "corte_cor_modo", "corte_cor", "cor_aceite", "COR_VERSION", "COR_MAIS_MM", "COR_FUNDO_MM",
		   "COR_MM", "COR_ESCURO_MAX", "COR_MIN_KEEP", "COR_ZONA_MM", "CORE_L", "CORE_FRAC", "CORE_C", "CORE_MM", "CORE_W_MM", "SEED_MM", "TRANS_MM",
		   "TRANS_FRAC", "MIN_KEEP", "LIGHT_MIN", "ANG_LO", "ANG_HI", "ANG_S_HI", "MOVE_MAX_MM", "ITERS", "RING", "enabled",
		   "draw_token", "shadow_mask", "seam_gap", "relax_offsets", "offsets", "apply", "forget"]

SOMBRA_VERSION = "sem-sombra-2"
CORE_L = 28.0          # core: L* below this ...
CORE_FRAC = 0.55       # ... and below this fraction of the piece's interior L* (median, deeper than 2.5 mm)
CORE_C = 22.0          # core: chroma below this (the band is grey-black; the shaded paper is green, the art coloured)
CORE_MM = 1.6          # core: depth from the outline where the outward normal points S (45°–140°, image y down)
CORE_W_MM = 0.6        # core: depth elsewhere in the shadow sectors (W side: the band is thin there)
ANG_LO, ANG_S_HI, ANG_HI = 35.0, 140.0, 235.0   # shadow sectors of the outward normal (0° = E, 90° = S, 180° = W)
SEED_MM = 0.5          # the core must reach this close to the outline
TRANS_MM = 0.30        # transition: within this of the removed part ...
TRANS_FRAC = 0.65      # ... and darker than this fraction of the interior L*
GREEN_MM = 1.2         # green fringe (2026-12-10, -2): within this of the outline, in the shadow sectors ...
GREEN_A = -8.0         # ... a* below this (green) ...
GREEN_DA = 14.0        # ... and this much greener than the piece's interior ...
GREEN_C = 12.0         # ... with some colour (chroma above this); never on a piece green inside (a* < GREEN_INT_A)
GREEN_INT_A = -9.0
GREEN_HUE = 120.0      # hue angle of (a*, b*) at least this (the paper is green, the yellow-green art is not)
GREEN_DARK = 0.62      # the dark rest of the band next to what left: L* below this fraction of the interior, ≤ 0.3 mm away
MIN_KEEP = 0.80        # safety: a piece keeps at least this fraction of its area, else nothing is removed
INTERIOR_MM = 2.5      # interior of a piece for its L*
LIGHT_MIN = 45.0       # only a piece whose interior L* is at least this is cut: on dark grass the band does not show
					   # and the cut opens holes (2026-12-10, the images of docs/diagnostico/sombra_desenho/)
MOVE_MAX_MM = 1.0      # offsets: at most this far from the registered pose
ITERS = 10             # offsets: Jacobi iterations
RING = 2               # offsets: a local update moves the changed pieces and the pieces this many cells around them
COR_VERSION = "cor-1"   # the colour cut on top of the traced cut (2026-12-14, :func:`corte_cor`)
COR_MM = 1.6           # ... black at most this deep from the traced cut, where the outward normal looks at the shadow
COR_ESCURO_MAX = 0.01  # ... only a piece with at most this fraction of such black in its interior (no dark print)
COR_MIN_KEEP = 0.90    # ... and that keeps at least this fraction of the traced face
COR_MAIS_MM = 0.4      # :func:`cor_aceite`: the drawing after the colour cut goes at most this outside the one before
COR_FUNDO_MM = 2.0     # ... and removes nothing deeper than this from the border of the drawing before it
COR_ZONA_MM = 2.0      # mode ``formas``: only within this of the curve of a tab or a blank (:func:`src.desenho.vetor.zona_formas`)
SEAM_HALF = 0.55       # seam_gap: contour points within this fraction of the half side from the side's middle ...
SEAM_BAND_MM = 2.0     # ... and within this of the shared edge
SEAM_STEP = 3          # seam_gap: every this-th contour point


def enabled(project) -> bool:
	"""``calibration.desenho.sem_sombra`` of the profile (False when absent)."""
	cal = getattr(project.profile, "calibration", None) or {}
	d = cal.get("desenho") or {}
	return bool(d.get("sem_sombra", False))


def corte_mm(project):
	"""``calibration.desenho.corte_mm`` (2026-12-10): ``[vx, vy]``, the translation (scan mm, x right, y down) from the
	scanner's shadow to the piece: the cut-out holds the face and its shadow cast as a translated copy, so the face is
	the silhouette AND the silhouette moved by v (:func:`face_by_shift`). None when absent."""
	cal = getattr(project.profile, "calibration", None) or {}
	v = (cal.get("desenho") or {}).get("corte_mm")
	try:
		return (float(v[0]), float(v[1])) if v else None
	except (TypeError, ValueError, IndexError):
		return None


def corte_extra(project) -> tuple:
	"""``calibration.desenho.corte_extra_mm`` (2026-12-11): more translations ``[[vx, vy], ...]`` cut together with
	:func:`corte_mm` (the face is the silhouette AND the silhouette moved by each one). The scanner's shadow is not one
	translation: it falls more straight down the sheet than to the side (Tiago's remark; measured on 561 light pieces,
	band by the outward normal: S 1.6, SW 1.5, W 1.3, SE 0.6, NW 0.4, N / E 0.0 mm), so the diagonal v alone leaves
	shadow on the edges that look down and to the right. ``()`` when absent or without :func:`corte_mm`."""
	if corte_mm(project) is None:
		return ()
	cal = getattr(project.profile, "calibration", None) or {}
	out = []
	for v in (cal.get("desenho") or {}).get("corte_extra_mm") or ():
		try:
			out.append((float(v[0]), float(v[1])))
		except (TypeError, ValueError, IndexError):
			continue
	return tuple(out)


def face_by_shift(sil: np.ndarray, mmpp: float, v_mm, extra=()) -> np.ndarray:
	"""The true cut of a piece from its silhouette (bool, scan orientation): ``sil`` AND ``sil`` moved by ``v_mm`` (the
	shadow band on the far side of the light goes in one piece, the other sides stay). Measured 2026-12-10 against
	Tiago's 12 painted edges: the best v of every piece is (0.9–1.2, −0.9 to −1.2) mm, with v = (1.0, −1.0) the
	boundary is 0.15 mm from his line on average (p95 0.50) against 0.53 mm for the silhouette and 0.36 mm for
	:func:`shadow_mask`, grass included. ``extra`` (:func:`corte_extra`): more translations, all cut (2026-12-11:
	with (0.4, −0.9) added the boundary is 0.136 mm from his line against 0.149, closer on 38 of 39 painted edges)."""
	sil = np.asarray(sil, bool)
	face = sil
	for v in (tuple(v_mm),) + tuple(extra or ()):
		M = np.float32([[1, 0, v[0] / mmpp], [0, 1, v[1] / mmpp]])
		moved = cv2.warpAffine(sil.astype(np.uint8) * 255, M, (sil.shape[1], sil.shape[0]), flags=cv2.INTER_LINEAR) > 127
		face = face & moved
	return face


def suporte(sil: np.ndarray, mmpp: float, v_mm, k_mm: float = 0.5, tol: float = 0.3, extra=()) -> Optional[np.ndarray]:
	"""Distance (px, float32, the frame of ``sil``) to the border actually SEEN in the scan (2026-12-11, the marks of
	Tiago on P0048/P0670): the silhouette's edge where it faces the light (or runs along the shadow) and, where it faces
	the shadow, that edge moved back by ``v_mm`` (the shadow is the piece cast aside). :func:`face_by_shift` is only an
	upper bound: in a pocket of the cut whose opening faces across the shadow (the neck of a tab), the body's edge moved
	by v lands inside the shadow and a block of shadow stays in the face; no point of such a block is near a seen
	border, so a fit that weights points by this distance (:func:`src.desenho.vetor.poligono`) leaves it out. With ``extra``
	(:func:`corte_extra`) each point of the edge goes with the translation that cuts deepest there. None without a
	silhouette."""
	sil = np.asarray(sil, bool)
	cs, _ = cv2.findContours(sil.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
	if len(c) < 10:
		return None
	k = max(2, int(round(k_mm / mmpp)))
	t = np.roll(c, -k, 0) - np.roll(c, k, 0)
	n = np.stack([t[:, 1], -t[:, 0]], 1)
	n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
	H, W = sil.shape
	probe = np.round(c + 2.0 * n).astype(int)
	ok = (probe[:, 0] >= 0) & (probe[:, 0] < W) & (probe[:, 1] >= 0) & (probe[:, 1] < H)
	inside = np.zeros(len(c), bool)
	inside[ok] = sil[probe[ok, 1], probe[ok, 0]]
	if inside.mean() > 0.5:                       # the normal must point out of the silhouette
		n = -n
	vs = np.asarray([tuple(v_mm)] + [tuple(e) for e in (extra or ())], float)
	deep = -(n @ vs.T)                                        # mm each translation cuts at each point
	i = np.argmax(deep, axis=1)
	v = vs[i]
	d = deep[np.arange(len(c)), i] / (np.linalg.norm(v, axis=1) + 1e-12)
	pts = np.vstack([c[d <= tol], (c + v / float(mmpp))[d >= -tol]])
	q = np.round(pts).astype(int)
	q = q[(q[:, 0] >= 0) & (q[:, 0] < W) & (q[:, 1] >= 0) & (q[:, 1] < H)]
	img = np.full((H, W), 255, np.uint8)
	img[q[:, 1], q[:, 0]] = 0
	return cv2.distanceTransform(img, cv2.DIST_L2, 5)


def corte_cor_modo(project) -> Optional[str]:
	"""``calibration.desenho.corte_cor`` (2026-12-14): ``"formas"`` (the colour cut only around the curves of the tabs
	and blanks) or ``"tudo"`` (the whole outline); None when absent, unknown or without :func:`corte_mm`."""
	if corte_mm(project) is None:
		return None
	cal = getattr(project.profile, "calibration", None) or {}
	m = (cal.get("desenho") or {}).get("corte_cor")
	return m if m in ("formas", "tudo") else None


def corte_cor(rgb: np.ndarray, face: np.ndarray, mmpp: float, zona: Optional[np.ndarray] = None) -> tuple:
	"""The black that :func:`face_by_shift` leaves in the face, cut by its colour (2026-12-14, Tiago: «um recorte mais
	agressivo nas curvas dos encaixes e dos buracos viradas para a sombra: apanha preto que não faz parte da peça»).
	The traced cut is an upper bound: in the neck of a tab or the mouth of a blank that looks at the shadow, the body's
	edge moved by v lands inside the shadow and a near-black block stays. ``(face2, edge)``: the face without it and the
	pixels of ``face2`` on the new border (the border SEEN by colour: :func:`suporte` should count them), or
	``(face, None)`` when nothing is cut.

	Cut: pixels at most ``COR_MM`` from the border of ``face`` where the outward normal points into the shadow sectors
	(``ANG_LO``–``ANG_HI``), near-black and grey (L* below ``CORE_L`` and ``CORE_FRAC`` × the L* of the piece just
	inside, 1.5–3 mm deep; chroma below ``CORE_C``), opened 3 × 3, connected to the border, plus everything they cut off
	and a thin transition (the rule of :func:`shadow_mask`). ``zona`` (bool): only there. Colour cannot tell the shadow
	from dark print, so only a piece that is light inside (``LIGHT_MIN``) and has no such black in its interior (at most
	``COR_ESCURO_MAX``) is cut: sky and cloud; grass, rock and trees keep the traced cut (measured on Tiago's painted
	edges: without this gate the cut eats 3.3 mm² of piece for 1.3 mm² of shadow per piece)."""
	a = np.asarray(face, bool)
	d = _depth_mm(a, mmpp)
	deep = a & (d > INTERIOR_MM)
	if deep.sum() < 100:
		return a, None
	lab = cv2.cvtColor(np.ascontiguousarray(rgb[..., :3]).astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
	L = lab[..., 0]
	C = np.hypot(lab[..., 1], lab[..., 2])
	Lint = float(np.median(L[deep]))
	if Lint < LIGHT_MIN:
		return a, None
	if float(((L < min(CORE_L, CORE_FRAC * Lint)) & (C < CORE_C))[deep].mean()) > COR_ESCURO_MAX:
		return a, None
	ring = a & (d > 1.5) & (d <= 3.0)
	if ring.sum() < 50:
		return a, None
	Lm = cv2.medianBlur(L, 5)
	_, lbl = cv2.distanceTransformWithLabels((~ring).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
	ys, xs = np.nonzero(ring)
	ref = np.zeros(int(lbl.max()) + 1, np.float32)
	ref[lbl[ys, xs]] = Lm[ys, xs]
	Lref = ref[lbl]                                              # the piece's own L* just inside, the nearest such pixel
	gy, gx = np.gradient(cv2.GaussianBlur(d.astype(np.float32), (0, 0), 3))
	ang = np.degrees(np.arctan2(-gy, -gx)) % 360.0               # outward normal
	core = (a & (ang >= ANG_LO) & (ang <= ANG_HI) & (d <= COR_MM) & (Lref >= LIGHT_MIN)
			& (L < np.minimum(CORE_L, CORE_FRAC * Lref)) & (C < CORE_C))
	if zona is not None:
		core &= np.asarray(zona, bool)
	core = cv2.morphologyEx(core.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
	n, lb = cv2.connectedComponents(core.astype(np.uint8), connectivity=8)
	keep = np.zeros(n, bool)
	keep[np.unique(lb[core & (d <= SEED_MM)])] = True
	keep[0] = False
	core = keep[lb]
	if not core.any():
		return a, None
	n, lr, st, _ = cv2.connectedComponentsWithStats((a & ~core).astype(np.uint8), connectivity=4)
	if n < 2:
		return a, None
	f2 = lr == (1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])))
	cut = a & ~f2
	near = cv2.distanceTransform((~cut).astype(np.uint8), cv2.DIST_L2, 5) * float(mmpp) <= TRANS_MM
	tr = f2 & near & (L < TRANS_FRAC * Lref) & (Lref >= LIGHT_MIN)
	if zona is not None:
		tr &= np.asarray(zona, bool)
	f2 = f2 & ~tr
	if f2.sum() < COR_MIN_KEEP * a.sum():
		return a, None
	edge = f2 & (cv2.dilate((a & ~f2).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
	return f2, (edge if edge.any() else None)


def cor_aceite(antes: np.ndarray, depois: np.ndarray, mmpp: float) -> bool:
	"""Whether the drawing ``depois`` (bool, after :func:`corte_cor`) may replace ``antes`` (the same piece without the
	colour cut): nothing of it is more than ``COR_MAIS_MM`` outside ``antes`` and it takes nothing deeper than
	``COR_FUNDO_MM`` from the border of ``antes`` (a colour cut only removes a thin band; anything else is a vector
	that went wrong)."""
	antes, depois = np.asarray(antes, bool), np.asarray(depois, bool)
	mais = depois & ~antes
	if mais.any() and float(_depth_mm(~antes, mmpp)[mais].max()) > COR_MAIS_MM:
		return False
	fora = antes & ~depois
	return (not fora.any()) or float(_depth_mm(antes, mmpp)[fora].max()) <= COR_FUNDO_MM


APRENDIDO_DESENHO = 2        # 2026-12-16: the learned face cut from the crop's alpha, not the cleaned one (render.piece_ready)


def draw_token(project) -> tuple:
	"""The part of the drawing rule for cache keys: ``()`` when off (keys as before), else ``("sem_sombra", version)``
	(plus the translation of :func:`corte_mm` when it is set)."""
	if not enabled(project):
		return ()
	v = corte_mm(project)
	ex = corte_extra(project)
	cor = corte_cor_modo(project)
	# 2026-12-15: the learned cut on the board (calibration.desenho.aprendido): the model in use is part of the rule
	# (no model = the key of before: the drawing is the traced cut)
	from src.desenho import recorte_aprendido as APR
	mid = APR.ident(project) if APR.ligado(project) else ""
	return (("sem_sombra", SOMBRA_VERSION) + (("corte", v[0], v[1]) if v else ()) + ((("extra",) + ex) if ex else ())
			+ (("cor", cor, COR_VERSION) if cor else ()) + (("aprendido", mid, APRENDIDO_DESENHO) if mid else ()))


# ---------------------------------------------------------------- the band (pure)
def _depth_mm(alpha: np.ndarray, mmpp: float) -> np.ndarray:
	a = np.pad(alpha.astype(np.uint8), 1)
	return cv2.distanceTransform(a, cv2.DIST_L2, 5)[1:-1, 1:-1] * float(mmpp)


def shadow_mask(rgba: np.ndarray, mmpp: float) -> np.ndarray:
	"""Bool mask (crop px) of the scanner's shadow band of a cleaned crop (``rgba`` uint8, alpha > 0 = piece)."""
	rgba = np.asarray(rgba)
	a = rgba[..., 3] > 0
	none = np.zeros(a.shape, bool)
	if not a.any():
		return none
	d = _depth_mm(a, mmpp)
	lab = cv2.cvtColor(np.ascontiguousarray(rgba[..., :3]).astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
	L = lab[..., 0]
	C = np.hypot(lab[..., 1], lab[..., 2])
	deep = d > INTERIOR_MM
	Lint = float(np.median(L[deep])) if deep.sum() > 100 else float(np.median(L[a]))
	if Lint < LIGHT_MIN:
		return none
	thr = min(CORE_L, CORE_FRAC * Lint)
	gy, gx = np.gradient(cv2.GaussianBlur(d.astype(np.float32), (0, 0), 3))
	ang = np.degrees(np.arctan2(-gy, -gx)) % 360.0             # outward normal
	dmax = np.where((ang >= 45.0) & (ang <= ANG_S_HI), CORE_MM, CORE_W_MM)
	core = a & (ang >= ANG_LO) & (ang <= ANG_HI) & (d <= dmax) & (L < thr) & (C < CORE_C)
	core = cv2.morphologyEx(core.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
	cut = np.zeros(a.shape, bool)
	if core.any():
		n, lab_c = cv2.connectedComponents(core.astype(np.uint8), connectivity=8)
		seed = a & (d <= SEED_MM)
		keep = np.zeros(n, bool)
		keep[np.unique(lab_c[seed & core])] = True
		keep[0] = False
		core = keep[lab_c]
	if core.any():
		rest = (a & ~core).astype(np.uint8)
		_, lab_r = cv2.connectedComponents(rest, connectivity=4)
		yx = np.unravel_index(int(np.argmax(np.where(rest > 0, d, -1.0))), d.shape)
		face = lab_r == lab_r[yx]
		cut = a & ~face
		near = cv2.distanceTransform((~cut).astype(np.uint8), cv2.DIST_L2, 5) * float(mmpp) <= TRANS_MM
		cut = cut | (face & near & (L < TRANS_FRAC * Lint))
	# 2026-12-10 (-2): the green of the shaded paper left on the S / W sides (Tiago: «verde visível» on 8/65, 7/68,
	# 4/69), and the dark rest of the band next to it; only pieces that are not green inside
	A = lab[..., 1]
	a_int = float(np.median(A[deep])) if deep.sum() > 100 else float(np.median(A[a]))
	if a_int >= GREEN_INT_A:
		sect = (ang >= ANG_LO) & (ang <= ANG_HI)
		edge = a & (d <= 0.25)
		# the colour to compare with is the piece's own just inside (1.5–3 mm deep, the nearest such pixel): a green
		# part of the art at the edge has green art behind it and stays
		ring = a & (d > 1.5) & (d <= 3.0)
		if ring.sum() > 50:
			_, lbl = cv2.distanceTransformWithLabels((~ring).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
			ys, xs = np.nonzero(ring)
			ref = np.zeros(int(lbl.max()) + 1, np.float32)
			ref[lbl[ys, xs]] = A[ys, xs]
			a_ref = ref[lbl]
		else:
			a_ref = np.full(A.shape, a_int, np.float32)
		hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360.0        # the paper's green, not yellow-green art
		g = (a & ~cut & sect & (d <= GREEN_MM) & (A < GREEN_A) & (A < a_ref - GREEN_DA) & (C > GREEN_C)
			 & (hue >= GREEN_HUE) & (hue <= 200.0))
		n, lb = cv2.connectedComponents(g.astype(np.uint8), connectivity=8)
		keep = np.zeros(n, bool)
		keep[np.unique(lb[edge & g])] = True
		keep[0] = False
		g = keep[lb]
		for _ in range(3):
			gone = cut | g | ~a
			near = cv2.distanceTransform((~gone).astype(np.uint8), cv2.DIST_L2, 5) * float(mmpp) <= TRANS_MM
			add = a & ~gone & near & sect & (d <= GREEN_MM) & (L < GREEN_DARK * Lint)
			add = cv2.morphologyEx(add.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0   # not texture dots
			if not add.any():
				break
			g = g | add
		g = cv2.morphologyEx(g.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
		both = g | cut
		n, lb = cv2.connectedComponents(both.astype(np.uint8), connectivity=8)
		keep = np.zeros(n, bool)
		keep[np.unique(lb[both & edge])] = True
		keep[0] = False
		cut = cut | (g & keep[lb])
	if not cut.any():
		return none
	if (a & ~cut).sum() < MIN_KEEP * a.sum():
		return none
	return cut


# ---------------------------------------------------------------- pushing the pieces together
def seam_gap(pa: np.ndarray, pb: np.ndarray, cell, side: str, cell_w: float, cell_h: float) -> Optional[float]:
	"""Signed gap (mm, > 0 = apart) across the side ``side`` (``E`` | ``S``) of ``cell`` between the drawn outlines
	``pa`` (the piece in ``cell``) and ``pb`` (its neighbour), both board mm: the mean of the two medians of the
	distances of each one's facing points to the other's outline (outside = +). None without enough facing points."""
	if side == "E":
		mid = np.array([cell[1] * cell_w, (cell[0] - 0.5) * cell_h])
		ed, n, half = np.array([0.0, 1.0]), np.array([1.0, 0.0]), cell_h / 2
	else:
		mid = np.array([(cell[1] - 0.5) * cell_w, cell[0] * cell_h])
		ed, n, half = np.array([1.0, 0.0]), np.array([0.0, 1.0]), cell_w / 2

	def facing(p):
		t, u = (p - mid) @ ed, (p - mid) @ n
		return p[(np.abs(t) < SEAM_HALF * half) & (np.abs(u) < SEAM_BAND_MM)][::SEAM_STEP]

	def signed(q, poly):
		c = poly.reshape(-1, 1, 2).astype(np.float32)
		dist = np.sqrt(((q[:, None, :] - poly[None, ::2, :]) ** 2).sum(-1)).min(1)
		inside = np.array([cv2.pointPolygonTest(c, (float(x), float(y)), False) > 0 for x, y in q])
		return np.where(inside, -dist, dist)

	qa, qb = facing(pa), facing(pb)
	if len(qa) < 3 or len(qb) < 3:
		return None
	return 0.5 * (float(np.median(signed(qa, pb))) + float(np.median(signed(qb, pa))))


def relax_offsets(cells: dict, outline, moving: set, start: dict, cell_w: float, cell_h: float, *, fixed=(),
				  f_normal=None, iters: int = ITERS, max_mm: float = MOVE_MAX_MM) -> dict:
	"""Pure Jacobi relaxation. ``cells`` {pid: (l, c)} of every piece that counts; ``outline(pid, (ox, oy))`` the drawn
	outline (board mm) of ``pid`` moved by the offset (None = no outline); ``moving`` the pieces that may move;
	``start`` {pid: (ox, oy)} the offsets to start from (others 0); ``fixed`` pieces never moved (Tiago's poses);
	``f_normal(pid, v)`` drops the components of a step that would take a flat border side off the frame. Returns
	{pid: (ox, oy)} for every piece of ``cells``."""
	off = {k: np.asarray(start.get(k, (0.0, 0.0)), float) for k in cells}
	by = {tuple(v): k for k, v in cells.items()}
	pairs = []
	for cell, a in by.items():
		for side, (dl, dc) in (("E", (0, 1)), ("S", (1, 0))):
			b = by.get((cell[0] + dl, cell[1] + dc))
			if b is not None and (a in moving or b in moving):
				pairs.append((a, b, cell, side))
	movers = [k for k in moving if k in cells and k not in fixed]
	for _ in range(int(iters)):
		push = {k: [] for k in movers}
		memo = {}

		def ol(k):
			if k not in memo:
				memo[k] = outline(k, tuple(off[k]))
			return memo[k]
		for a, b, cell, side in pairs:
			pa, pb = ol(a), ol(b)
			if pa is None or pb is None:
				continue
			g = seam_gap(pa, pb, cell, side, cell_w, cell_h)
			if g is None:
				continue
			u = np.array([1.0, 0.0]) if side == "E" else np.array([0.0, 1.0])
			if a in push:
				push[a].append(0.5 * g * u)
			if b in push:
				push[b].append(-0.5 * g * u)
		for k, v in push.items():
			if not v:
				continue
			step = 0.5 * np.mean(v, axis=0)
			if f_normal is not None:
				step = f_normal(k, step)
			cur = off[k] + step
			nn = float(np.linalg.norm(cur))
			if nn > max_mm:
				cur = cur * (max_mm / nn)
			off[k] = cur
	return {k: (float(v[0]), float(v[1])) for k, v in off.items()}


_LOCK = threading.Lock()
_MEMO: dict = {}          # abs project path -> (keys, offsets)
_OUTLINES: dict = {}      # (abs path, pid, entry key) -> outline in scan mm


def forget(project=None) -> None:
	"""Drop the in-memory offsets and outlines (all, or of ``project``)."""
	with _LOCK:
		if project is None:
			_MEMO.clear()
			_OUTLINES.clear()
			return
		root = os.path.abspath(project.path)
		_MEMO.pop(root, None)
		for k in [k for k in _OUTLINES if k[0] == root]:
			_OUTLINES.pop(k, None)


def _entry_key(pl: dict) -> str:
	return repr((tuple(pl.get("cell") or ()), round(float(pl.get("theta_deg") or 0.0), 6),
				 tuple(round(float(x), 6) for x in (pl.get("pivot_mm") or ())), round(float(pl.get("dx_mm") or 0.0), 6),
				 round(float(pl.get("dy_mm") or 0.0), 6), bool(pl.get("manual")), repr(pl.get("key"))))


def _path(project) -> str:
	return project.p("render", "encosto.json")


def _version(project) -> str:
	"""What the stored moves depend on beyond each placement entry (2026-12-10): this module's version and the whole
	drawing rule (the cut, the smoothing, the face), so a new rule is never drawn with the moves of the old one."""
	from src.desenho import render
	return repr((SOMBRA_VERSION, tuple(render.draw_params(project))))


def _load(project) -> dict:
	try:
		with open(_path(project), encoding="utf-8") as f:
			d = json.load(f)
		if d.get("version") == _version(project):
			return d.get("pieces") or {}
	except (OSError, ValueError):
		pass
	return {}


def _save(project, pieces: dict) -> None:
	from src.projeto.state import write_atomic
	fp = _path(project)
	os.makedirs(os.path.dirname(fp), exist_ok=True)

	def w(tmp):
		with open(tmp, "w", encoding="utf-8") as f:
			json.dump({"version": _version(project), "pieces": pieces}, f, separators=(",", ":"))
	write_atomic(fp, w)


def _scan_outline(project, pid: str, ready) -> Optional[tuple]:
	"""``(outline, s, geo)`` of ``pid``: the outer contour (scan mm) of the alpha of ``ready(pid)`` (the crop without
	the band) and the face fields of the ready value (:func:`src.desenho.render.draw_pose`), or None."""
	rd = ready(pid)
	if rd is None:
		return None
	a = (np.asarray(rd[0])[..., 3] > 127).astype(np.uint8)
	cs, _ = cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	c = max(cs, key=cv2.contourArea).reshape(-1, 2).astype(float)
	s = rd[5] if len(rd) > 5 else None
	geo = rd[6] if len(rd) > 6 else None
	return (c + np.asarray(rd[4], float)) * float(rd[3]), s, geo


def offsets(project, placements: dict, ready=None) -> dict:
	"""{pid: (ox, oy)} board mm added to the pose of every placed piece of ``placements`` (only when the switch is on;
	{} when off). ``ready(pid)`` gives the drawn crop (:func:`src.desenho.render.piece_ready`); default the render's own.
	Up to date with ``placements``: pieces whose entry is new or changed, or that lost or gained a neighbour, and the
	pieces ``RING`` cells around them are relaxed again (the others keep their stored offset)."""
	if not enabled(project) or not placements:
		return {}
	from src.desenho import render as R
	if ready is None:
		def ready(pid):
			return R.piece_ready(project, pid)
	prof = project.profile
	cw, ch = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	root = os.path.abspath(project.path)
	ents = {pid: e for pid, e in placements.items() if e and e.get("cell") is not None}
	keys = {pid: _entry_key(e) for pid, e in ents.items()}
	ver = _version(project)
	with _LOCK:
		m = _MEMO.get(root)
		if m is not None and m[0] == keys and (len(m) < 3 or m[2] == ver):
			return m[1]
		stored = _load(project)
		cells = {pid: tuple(int(x) for x in e["cell"]) for pid, e in ents.items()}
		by = {c: pid for pid, c in cells.items()}
		changed = set()
		for pid in ents:
			s = stored.get(pid)
			if s is None or s.get("k") != keys[pid]:
				changed.add(pid)
		gone_cells = [tuple(s.get("cell") or ()) for pid, s in stored.items() if pid not in ents and s.get("cell")]
		centres = [cells[p] for p in changed] + [c for c in gone_cells if len(c) == 2]
		moving = set()
		for (l, c) in centres:
			for dl in range(-RING, RING + 1):
				for dc in range(-RING, RING + 1):
					q = by.get((l + dl, c + dc))
					if q is not None:
						moving.add(q)
		start = {pid: tuple(stored[pid].get("o") or (0.0, 0.0)) for pid in ents if pid in stored and pid not in changed}
		result = dict(start)
		if moving:
			fixed = {pid for pid, e in ents.items() if e.get("method") == "manual" or e.get("manual")}

			def outline(pid, o):
				k = (root, pid, keys[pid], ver)
				if k not in _OUTLINES:
					_OUTLINES[k] = _scan_outline(project, pid, ready)
				got = _OUTLINES[k]
				if got is None:
					return None
				sc, s, geo = got
				e = ents[pid]
				th, piv = R.draw_pose(prof, e, s, geo)
				A = R.pose_matrix(th, piv, R.cell_centre_mm(prof, *e["cell"]),
								  (float(e["dx_mm"]) + o[0], float(e["dy_mm"]) + o[1]))
				return R._apply(A, sc)

			def f_normal(pid, v):
				return R._drop_f_normal(v, ents[pid].get("f_offset"))
			# the pieces that count: the moving ones and their neighbours
			near = set(moving)
			for pid in moving:
				l, c = cells[pid]
				for dl, dc in ((0, 1), (1, 0), (0, -1), (-1, 0)):
					q = by.get((l + dl, c + dc))
					if q is not None:
						near.add(q)
			res = relax_offsets({p: cells[p] for p in near}, outline, moving, start, cw, ch, fixed=fixed,
								f_normal=f_normal)
			for p in moving:
				result[p] = res[p]
		result = {pid: tuple(result.get(pid, (0.0, 0.0))) for pid in ents}
		if moving or set(stored) != set(ents):
			try:
				_save(project, {pid: {"k": keys[pid], "cell": list(cells[pid]), "o": [round(v, 4) for v in result[pid]]}
								for pid in ents})
			except OSError:
				pass
		# outlines of pieces no longer placed (or with another entry) are dropped
		live = {(root, pid, keys[pid], ver) for pid in ents}
		for k in [k for k in _OUTLINES if k[0] == root and k not in live]:
			_OUTLINES.pop(k, None)
		_MEMO[root] = (keys, result, ver)
		return result


def apply(pl: dict, o) -> dict:
	"""A copy of the placement entry ``pl`` moved by the offset ``o`` (board mm); ``pl`` itself when ``o`` is 0."""
	if not o or (abs(o[0]) < 1e-9 and abs(o[1]) < 1e-9):
		return pl
	q = dict(pl)
	q["dx_mm"] = float(pl["dx_mm"]) + float(o[0])
	q["dy_mm"] = float(pl["dy_mm"]) + float(o[1])
	return q
