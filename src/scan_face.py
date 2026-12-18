"""Experimental scan face, separate from the calibrated, shadow-inclusive index.

Two regressors share the profile normal to the edge. One also sees chroma
magnitude. Neither sees the paper's hue. Training samples and predictions
use unmodified scan pixels. This module has no access to the project/index.
"""
import cv2
import numpy as np

from . import shape, sombra, vetor

__all__ = ["samples", "train", "extract", "extract_sheet", "shoulder_notches"]

_STEP_MM = 25.4 / 300  # physical spacing of the training profiles


def _distance(mask):
	"""Signed distance in pixels, positive inside."""
	m = np.uint8(mask)
	return cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)


def _features(rgb, sil, bg, mm, shifts, stride, *, lab=None, inference=False):
	"""Sample only the uncertain band, on a grid aligned to the window origin."""
	face = sombra.face_by_shift(sil, mm, shifts[0], shifts[1:])
	ds, df = _distance(sil) * mm, _distance(face) * mm
	# Keep the entire training distribution. During inference, pixels away
	# from the edge retain the physical shadow estimate without a tree walk.
	inner = .80 if inference else 1.35
	band = (df > -.85) & (df < inner) & (ds > -.55)
	iy, ix = np.nonzero(band[::stride, ::stride])
	if not len(iy):
		return df, (iy, ix), ()
	y, x = iy * stride, ix * stride
	if lab is None:
		lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
	l = lab[..., 0].astype(np.float32)
	ratio = _STEP_MM / mm
	k = 2 * max(1, round(2 * ratio)) + 1
	sd = cv2.sqrt(cv2.max(cv2.blur(l * l, (k, k)) - cv2.blur(l, (k, k)) ** 2, 0))
	gy, gx = np.gradient(cv2.GaussianBlur(df, (0, 0), 2.6 * ratio))
	n = np.column_stack((-gx[y, x], -gy[y, x]))
	n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-6
	offsets = np.array([-9, -5, -2, 0, 2, 5, 9]) * ratio
	pos = np.float32(np.column_stack((x, y))[:, None, :] + offsets[None, :, None] * n[:, None, :])

	def sample(a):
		# remap uses signed 16-bit coordinates internally.
		return np.concatenate([cv2.remap(a, p, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
							   for p in np.array_split(pos, 1 + len(pos) // 30000)]).astype(np.float32)

	cols = sample(cv2.GaussianBlur(lab, (k, k), 0.9 * ratio))
	dist = np.linalg.norm((cols - np.asarray(bg, float)) * [0.707, 1, 1], axis=2)
	lum = cols[..., 0]
	chroma = np.linalg.norm(cols[..., 1:] - 128, axis=2)
	base = np.column_stack((n, ds[y, x], df[y, x], lum / max(float(bg[0]), 1), np.minimum(dist, 55)))
	tail = np.column_stack((sample(sd), np.diff(lum), np.diff(dist), np.linalg.norm(np.diff(cols, axis=1), axis=2)))
	return df, (iy, ix), (np.float32(np.column_stack((base, tail))), np.float32(np.column_stack((base, chroma, tail))))


def samples(rgb, sil, gt, bg, mm, shifts, rng):
	"""Training rows of one automatic silhouette against its painted edge."""
	_, ix, features = _features(rgb, sil, bg, mm, shifts, 1)
	y = gt[ix]
	sel = rng.choice(len(y), min(len(y), 1200), replace=False)
	return tuple(f[sel] for f in features), np.float32(y[sel])


def train(examples):
	"""Train on complete pieces. Split by piece before calling for validation."""
	rows = list(examples)
	y = np.concatenate([v for _, v in rows])
	models = []
	for i in range(2):
		cv2.setRNGSeed(0)
		rt = cv2.ml.RTrees_create()
		rt.setMaxDepth(15)
		rt.setMinSampleCount(24)
		rt.setActiveVarCount(7)
		rt.setRegressionAccuracy(0)
		rt.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, 18, 0))
		rt.train(np.vstack([x[i] for x, _ in rows]), cv2.ml.ROW_SAMPLE, y)
		models.append(rt)
	return tuple(models)


def shoulder_notches(sh):
	"""Locate short excursions using the same physical definition as the vector editor."""
	if not sh.ok:
		return []
	out = []
	for j, side in enumerate(shape._split_sides(sh.c, sh.corners)):
		step = np.linalg.norm(np.diff(side, axis=0), axis=1).mean()
		for s in (side, side[::-1]):
			m, d, _ = vetor._ombro(s, step)
			dist = vetor._dist(s, m, d)
			keep = vetor._sem_entalhes(dist, np.ones(len(s), bool), step)
			for a, b in np.flatnonzero(np.diff(np.r_[True, keep, True])).reshape(-1, 2):
				# A corner rounding is not a departure from a straight shoulder.
				if a and dist[:a].min() < vetor.OMBRO_TOL_MM:
					out.append((j, s[a:b]))
	return out


def _printed_patch(rgb, sil, mm, *, lab=None):
	"""Extend a seed over contiguous halftone, even at the mean paper colour.

	High-pass energy distinguishes fine printing from smooth illumination.
	Erode away the response to a single edge. Bound both the area of each
	patch and its reach, so a separate textured object cannot become a lobe.
	"""
	ratio = _STEP_MM / mm
	small = 2 * max(1, round(2 * ratio)) + 1
	large = 2 * max(1, round(3 * ratio)) + 1
	k = np.ones((large, large), np.uint8)
	if lab is None:
		lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
	lum = lab[..., 0].astype(np.float32)
	residual = cv2.absdiff(lum, cv2.GaussianBlur(lum, (small, small), ratio))
	core = cv2.erode(np.uint8(cv2.blur(residual, k.shape) > 2.65), np.ones((small, small), np.uint8))
	texture = cv2.morphologyEx(core, cv2.MORPH_CLOSE, k)
	body = np.uint8(sil > 0)
	gain = cv2.morphologyEx(texture & (1 - body), cv2.MORPH_OPEN, k)
	if cv2.countNonZero(gain) * mm**2 < 1.5:
		return sil
	n, labels, stats, _ = cv2.connectedComponentsWithStats(gain)
	near = cv2.dilate(body, k)
	dist = cv2.distanceTransform(1 - body, cv2.DIST_L2, 5)
	keep = np.zeros(n, np.uint8)
	for j in range(1, n):
		if not 1.5 < stats[j, cv2.CC_STAT_AREA] * mm**2 < 20:
			continue
		add = labels == j
		if np.count_nonzero(near[add]) * mm**2 > 0.06 and dist[add].max() * mm < 2.8:
			keep[j] = 1
	return cv2.morphologyEx(body | keep[labels], cv2.MORPH_CLOSE, k) if keep.any() else sil


def _protect_edge(poly, lab, mm, shift):
	"""Limit inward errors at rounded tips and ambiguous ink/shadow transitions.

	All lengths below are counts of the physical training step, not scan
	pixels. The two curvature scales separate a rounded vertex from a
	flattened section of a larger lobe. The photometric terms are measured
	on normals to the observed edge, before resampling or changing any colour.
	"""
	scale = _STEP_MM / mm
	step = shape._perimeter(poly) / len(poly)
	if step <= 0:
		return poly
	smooth = shape._smooth_closed(poly, 4)
	t = np.roll(smooth, -4, 0) - np.roll(smooth, 4, 0)
	n = np.column_stack((t[:, 1], -t[:, 0]))
	n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-6

	def bend(radius):
		k = max(1, round(radius * scale / step))
		chord = (np.roll(poly, -k, 0) + np.roll(poly, k, 0)) * .5
		return np.sum((poly - chord) * n, axis=1) / scale

	lum = lab[..., 0].astype(np.float32)
	k = 2 * max(1, round(2 * scale)) + 1
	blur = cv2.blur(lum, (k, k))
	sd = cv2.sqrt(cv2.max(cv2.blur(lum * lum, (k, k)) - blur * blur, 0))
	offsets = np.arange(-5, 6) * scale
	pos = np.float32(poly[:, None, :] + n[:, None, :] * offsets[None, :, None])
	k = 2 * max(1, round(scale)) + 1
	l = cv2.remap(cv2.GaussianBlur(lum, (k, k), .9 * scale), pos, None, cv2.INTER_LINEAR,
				  borderMode=cv2.BORDER_REPLICATE)
	texture = cv2.remap(sd, pos[:, 6:9], None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

	def ramp(x):
		return np.clip(x, 0, 1)

	# The profile gives the translation from shadow to face.
	south = -np.sign(shift[1]) * n[:, 1]
	west = -np.sign(shift[0]) * n[:, 0]
	down = ramp((south - .7) * 4)
	corner = 2.1 * ramp((bend(18) - 7.5) / 3)
	# An uninterrupted band of dark ink needs more support than an abrupt
	# transition from light print to black. Never extend through a light gap.
	ink = 3.6 * down * ramp((15 - l[:, 3:10].mean(1)) / 9) * ramp((38 - l[:, :5].mean(1)) / 26)
	rim = 1.485 * down * ramp((14 - l[:, 6:].mean(1)) / 9) * ramp((l[:, :4].mean(1) - 135) / 45)
	tip = 4.1 * ramp((bend(32) - 8) / 5) * ramp((south - .5) * 3)
	tip *= ramp((46 - l[:, 6:9].mean(1)) / 22) * ramp((texture.mean(1) - 8) / 12)
	flat = 1.7 * ramp((18 - np.ptp(l[:, 2:10], axis=1)) / 12) * ramp((west - .85) * 8)
	# Correct the small outward bias of the raster interpolation. Smooth the
	# local displacement along the edge, never the RGB scan.
	offset = np.maximum.reduce([corner, ink, rim, tip, flat]) - .15
	return poly + shape._smooth_closed(offset[:, None] * n, 1.55) * scale


def _clip_contact(poly, sil):
	"""Clip the *filled* face, including spans between vertices, to the assigned side."""
	mask = cv2.fillPoly(np.zeros(sil.shape, np.uint8), [np.rint(poly).astype(np.int32)], 1)
	mask[sil == 0] = 0
	cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if len(cs) != 1 or len(cs[0]) < 3:
		return None
	return cs[0][:, 0]


def _raw_face(rgb, sil, bg, mm, shifts, models, *, contact=False, lab=None):
	"""Compute the raster boundary. Each worker owns its own window."""
	if not shifts or len(models) != 2:
		raise ValueError("A face exige os deslocamentos da sombra e os dois modelos.")
	if lab is None:
		lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
	if not contact:
		sil = _printed_patch(rgb, sil, mm, lab=lab)
	stride = max(1, round(2 * _STEP_MM / mm))
	df, ix, inputs = _features(rgb, sil, bg, mm, shifts, stride, lab=lab, inference=True)
	prob = (df[::stride, ::stride] > 0).astype(np.float32)
	if not len(ix[0]):
		return None, ["sem_borda"]
	u, v = [r.predict(x)[1].ravel() for r, x in zip(models, inputs)]
	prob[ix] = 0.55 * u + 0.45 * v
	mat = np.float32([[stride, 0, 0], [0, stride, 0]])
	dense = cv2.warpAffine(prob, mat, (df.shape[1], df.shape[0]))
	face = cv2.GaussianBlur(dense, (0, 0), _STEP_MM / mm) > 0.43
	if contact:
		# Do not grow across a seam assigned during contact separation.
		face &= sil > 0
	cs, _ = cv2.findContours(np.uint8(face), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs or cv2.contourArea(max(cs, key=cv2.contourArea)) < 0.75 * np.count_nonzero(sil):
		return None, ["face_incompleta"]
	raw = max(cs, key=cv2.contourArea)[:, 0]
	c = shape._ccw(shape._resample_closed(raw, 720))
	poly = _protect_edge(shape._smooth_closed(c, 1.65), lab, mm, shifts[0])
	if contact:
		poly = _clip_contact(poly, sil)
		if poly is None:
			return None, ["contacto_incompleto"]
	return (raw, poly), []


def _validate(candidate, reasons, mm):
	"""Return the observed edge unchanged if the geometric prior is contradicted."""
	if candidate is None:
		return None, reasons
	raw, poly = candidate
	sh = shape.analyse(poly, mm)
	if not sh.ok:
		return raw, ["sem_cantos"]
	if shoulder_notches(sh):
		# A second lobe could be damage. Keep the observation for review.
		return raw, ["entalhe"]
	return poly, []


def extract(rgb, sil, bg, mm, shifts, models, *, contact=False):
	"""Return (face polygon in window pixels, review reasons). No colour is filled in."""
	return _validate(*_raw_face(rgb, sil, bg, mm, shifts, models, contact=contact), mm)


def extract_sheet(pieces, rgb, bg, mm, shifts, models, *, lab=None):
	"""Attach candidate faces to automatic detections, never touching the index masks."""
	from concurrent.futures import ThreadPoolExecutor

	pad = int(np.ceil(3 / mm))

	def predict(p):
		if p["is_cluster"]:
			return None, ["grupo"], (0, 0)
		contact = bool(p.get("contacto"))
		c = np.int32(p["contour"] if contact else p.get("face_seed", p["contour"])).reshape(-1, 2)
		x, y, w, h = cv2.boundingRect(c)
		x0, y0 = max(0, x - pad), max(0, y - pad)
		window = rgb[y0:y + h + pad, x0:x + w + pad]
		sil = cv2.fillPoly(np.zeros(window.shape[:2], np.uint8), [c - (x0, y0)], 1)
		colours = None if lab is None else np.uint8(lab[y0:y + h + pad, x0:x + w + pad])
		return (*_raw_face(window, sil, bg, mm, shifts, models, contact=contact, lab=colours), (x0, y0))

	# Only read the forests in workers. Keep decisions and writes on the caller.
	with ThreadPoolExecutor(max_workers=4) as pool:
		for p, (raw, reasons, off) in zip(pieces, pool.map(predict, pieces)):
			face, why = _validate(raw, reasons, mm)
			if (p.get("contacto") or {}).get("confianca") == "baixa":
				why.append("contacto")
			p["face_contour"] = None if face is None else face + off
			p["face_review"] = why
