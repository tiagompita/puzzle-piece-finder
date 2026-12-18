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


def _turns(mask, mm):
	"""Signed turns on the observed boundary, measured over 0.3 mm."""
	c = max(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0]
	loop = np.vstack((c, c[:1])) * mm
	d = np.r_[0., np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]
	s = np.arange(0, d[-1], 0.1)
	if len(s) < 20:
		return []
	p = shape._smooth_closed(np.column_stack([np.interp(s, d, x) for x in loop.T]), 3.)
	t = np.roll(p, -1, 0) - np.roll(p, 1, 0)
	ang = np.unwrap(np.arctan2(t[:, 1], t[:, 0]))
	turn = -np.degrees(np.diff(np.r_[ang, ang[0] - 2 * np.pi]))
	start = np.flatnonzero(np.signbit(turn) != np.signbit(np.roll(turn, 1)))
	if not len(start):
		return []
	total = np.add.reduceat(np.roll(turn, -start[0]), start - start[0])
	end = np.r_[start[1:], start[0] + len(p)]
	arcs = []
	for a, b, v in zip(start, end, total):
		if abs(v) < 50:
			continue
		if arcs and v * arcs[-1][2] > 0:
			a, _, prev = arcs.pop()
			v += prev
		arcs.append((a, b, v))
	if len(arcs) > 1 and arcs[0][2] * arcs[-1][2] > 0:
		a, _, v = arcs.pop()
		arcs[0] = (a - len(p), arcs[0][1], v + arcs[0][2])
	return [(v, p[(a + b) // 2 % len(p)] / mm) for a, b, v in arcs]


def _repair(poly, sh, mm, *, contact=False):
	"""Keep the original samples outside isolated sub-tool-width defects."""
	if not sh.ok:
		return poly
	r = max(1, round(.7 / mm))
	off = np.floor(poly.min(0)).astype(int) - 3*r
	q = poly.astype(float) - off
	size = tuple(np.ceil(q.max(0)[::-1]).astype(int) + 2*r)
	k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*r+1, 2*r+1))
	original = sh.cls
	expected = 2 * sh.cls.count('T') + sh.cls.count('B')
	for attempt in range(8):
		mask = cv2.fillPoly(np.zeros(size, np.uint8), [np.rint(q).astype(np.int32)], 1)
		centres = []
		bridged = False
		for op in (cv2.MORPH_CLOSE, cv2.MORPH_OPEN):
			# A lip of the old cavity is not a spur after bridging. Recompute first.
			if bridged:
				break
			diff = cv2.morphologyEx(mask, op, k) ^ mask
			if cv2.countNonZero(diff) * mm**2 < .5:
				continue
			# Discard tiny islands before allocating the full label image.
			cs, _ = cv2.findContours(diff, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
			if not any(w*h*mm**2 >= .5 for x, y, w, h in map(cv2.boundingRect, cs)):
				continue
			_, lab, stats, cen = cv2.connectedComponentsWithStats(diff, connectivity=4)
			for i in np.flatnonzero(stats[1:, 4] * mm**2 >= .5) + 1:
				x, y, w, h = stats[i, :4]
				region = np.uint8(lab[y:y+h, x:x+w] == i)
				ref = mask[y-r:y+h+r, x-r:x+w+r].copy()
				if op == cv2.MORPH_CLOSE:
					ref[r:r+h, r:r+w] |= region
				if cv2.distanceTransform(ref, cv2.DIST_L2, 5)[r:r+h, r:r+w][region > 0].max() * mm >= .4:
					# On a shared boundary a pocket may be the space behind a thin
					# spur. Remove the spur locally instead of filling toward a neighbour.
					if contact and op == cv2.MORPH_CLOSE:
						hole = np.uint8(lab == i)
						near = cv2.dilate(hole, k) > 0
						opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)
						if np.count_nonzero(near & (opened != mask)) * mm**2 >= .5:
							mask[near] = opened[near]
							cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
							if len(cs) == 1:
								return cs[0][:, 0] + off
							return poly
					# Bridge the two lips of an impossible pocket, preserving the corner.
					if op == cv2.MORPH_CLOSE:
						ix = np.flatnonzero((q[:, 0] >= x - 1) & (q[:, 0] <= x + w) & (q[:, 1] >= y - 1) & (q[:, 1] <= y + h))
						if len(ix) > 2:
							seq = np.roll(ix, -np.argmax(np.diff(np.r_[ix, ix[0] + len(q)])) - 1)
							span = (seq[-1] - seq[0]) % len(q)
							if span < len(q)//8:
								path = (seq[0] + np.arange(span + 1)) % len(q)
								q[path] = np.linspace(q[path[0]], q[path[-1]], len(path))
								bridged = True
								continue
					centres.append(cen[i])
		if bridged and not centres:
			continue
		if not centres and attempt:
			sh = shape.analyse(q + off, mm)
			if not sh.ok:
				return poly
			for side in shape._split_sides(sh.c, sh.corners):
				for seg in (side, side[::-1]):
					step = np.linalg.norm(np.diff(seg, axis=0), axis=1).mean()
					m, axis = vetor._reta_robusta(seg[:max(4, int(vetor.OMBRO_INI * len(seg)))], tol=vetor.OMBRO_TOL_MM)
					dist = vetor._dist(seg, m, axis)
					keep = vetor._sem_entalhes(dist, np.ones(len(seg), bool), step)
					if not keep.all():
						pts = seg[~keep]/mm - off
						centres.extend(pts[::max(1, len(pts)//3)])
		if not centres:
			arcs = _turns(mask, mm)
			if len(arcs) <= 2 * expected:
				break
			# Short opposite turns separated by less than a neck indicate a hook.
			pairs = [(np.linalg.norm(a[1] - b[1]), a, b) for a, b in zip(arcs, arcs[1:] + arcs[:1])]
			dist, a, b = min(pairs, key=lambda x: x[0])
			if dist * mm <= 4 * .7:
				centres = [(a[1] + b[1]) / 2]
			else:
				weak = min((arc for arc in arcs if arc[0] < 0), key=lambda arc: abs(arc[0]))
				centres = [weak[1]]
		step = np.linalg.norm(q - np.roll(q, 1, 0), axis=1).mean()
		smooth = shape._smooth_closed(q, min(r / step, len(q)/7))
		w = np.maximum.reduce([np.clip(2 - np.linalg.norm(q - centre, axis=1)/r, 0, 1) for centre in centres])
		q += w[:, None] * (smooth - q)
	if not attempt and not centres and not bridged:
		return poly
	out = poly.astype(float).copy()
	changed = np.any(q != poly - off, axis=1)
	out[changed] = q[changed] + off
	check = shape.analyse(out, mm)
	return out if check.ok and check.cls == original else poly



def _validate(candidate, reasons, mm, *, limit=None):
	"""Return the observed edge unchanged if the geometric prior is contradicted."""
	if candidate is None:
		return None, reasons
	raw, poly = candidate
	sh = shape.analyse(poly, mm)
	if not sh.ok:
		return raw, ["sem_cantos"]
	if shoulder_notches(sh):
		poly, sh, reasons = raw, shape.analyse(raw, mm), ["entalhe"]
	fixed = _repair(poly, sh, mm, contact=limit is not None)
	if limit is not None and fixed is not poly:
		clipped = _clip_contact(fixed, limit)
		if clipped is None:
			return poly, reasons
		check = shape.analyse(clipped, mm)
		if not check.ok or check.cls != sh.cls:
			return poly, reasons
		fixed = clipped
	return fixed, reasons


def _refine(poly, rgb, mm, limit=None, obstacles=None):
	"""Recover coherent print outside the predicted face and trim paper at gaps."""
	if poly is None:
		return None
	scale = _STEP_MM / mm

	def disk(r):
		k = 2 * max(1, round(r * scale)) + 1
		return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))

	body = cv2.fillPoly(np.zeros(rgb.shape[:2], np.uint8), [np.rint(poly).astype(np.int32)], 1)
	l = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
	energy = cv2.absdiff(l, cv2.GaussianBlur(l, (0, 0), scale))
	tex = cv2.blur(energy, disk(2).shape)
	ink = cv2.erode(np.uint8(tex > 3.2), disk(2))
	ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, disk(2))
	ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, disk(2))
	reach = max(1, round(21 * scale))
	left = cv2.dilate(body, np.ones((1, reach+1), np.uint8), anchor=(0, 0))
	dark = cv2.morphologyEx(np.uint8(l < 54), cv2.MORPH_OPEN, disk(3))
	dark = cv2.erode(dark, np.ones((max(2, round(6*scale)), 1), np.uint8), anchor=(0, 0), borderValue=0)
	above = cv2.dilate(body, np.ones((reach+1, 1), np.uint8), anchor=(0, 0))
	right = cv2.dilate(body, np.ones((1, reach+1), np.uint8), anchor=(reach, 0))
	inside = cv2.erode(ink, disk(3))
	strong = cv2.dilate(inside, disk(3))
	gain = ((strong & (above | right | left)) | (dark & left)) & (1 - body)
	n, labels, stats, _ = cv2.connectedComponentsWithStats(gain)
	keep = np.zeros(n, np.uint8)
	for i in range(1, n):
		x, y, w, h, area = stats[i]
		if not 1.0 < area * mm**2 < 38:
			continue
		box = np.s_[max(0,y-1):y+h+1, max(0,x-1):x+w+1]
		part = np.uint8(labels[box] == i)
		if np.sum(cv2.dilate(part, disk(1)) & body[box]) < 4 * scale:
			continue
		depth = cv2.distanceTransform(1-body[box], cv2.DIST_L2, 3)[part > 0].max() * mm
		if depth >= 2.5:
			continue
		mean = cv2.mean(tex[box], mask=part)[0]
		thick = cv2.distanceTransform(part, cv2.DIST_L2, 5).max()*mm
		# A thick patch may be nearly black. A narrow, bright patch
		# must carry strong texture along a vertical edge.
		wide = thick >= .43 and depth > .80 and (mean > 6 or h > w)
		coherent = depth > 1.08 or mean > 11 or area * mm**2 < 2.5 or (mean < 7 and h > w * .6)
		bright = mean > 10 and depth > .45 and cv2.mean(l[box], mask=part)[0] > 120 and h > 1.4 * w
		if (wide and coherent) or bright:
			keep[i] = 1
	filled = body | keep[labels]
	if limit is not None and body.any():
		# A shadow below a corner lacks the sustained texture of its left edge.
		loose = cv2.morphologyEx(np.uint8(tex > 3.15) & left & (1-body), cv2.MORPH_OPEN, disk(2))
		found, patches, boxes, _ = cv2.connectedComponentsWithStats(loose)
		for j in range(1, found):
			x, y, w, h, area = boxes[j]
			if not (1 < area*mm**2 < 3 and h*mm > 1.15 and w*mm > .5):
				continue
			part = np.uint8(patches == j)
			if cv2.mean(l, mask=part)[0] < 35 or cv2.mean(l, mask=part)[0] > 94:
				continue
			support = cv2.dilate(body, np.ones((reach+1, 1), np.uint8), anchor=(0, reach))
			shoulder = body[max(0, y-reach):y].argmax(axis=1)
			if not len(shoulder) or np.ptp(shoulder)*mm > .65 or abs(np.median(shoulder)-x)*mm > .7:
				continue
			if np.sum(part & support) < .7*area or np.any(body[y:y+h, :x]):
				continue
			if cv2.countNonZero(cv2.dilate(part,disk(1)) & body)*mm > .6:
				filled |= part
	# Compare chroma differences relative to local paper, also in shade.
	m = max(1, round(44*scale))
	sample = rgb[::9, ::9][body[::9, ::9] == 0]
	if not len(sample):
		return poly
	bg = np.float32(np.median(sample, axis=0))
	axis = bg - bg.mean()

	def paper(strip):
		v = np.float32(strip)
		proj = cv2.transform(v, np.float32([axis])) / max(1., axis @ axis)
		return np.uint8((proj > .52) & (proj < 1.65))

	trim = np.zeros_like(body)
	if l[::8, -m:].mean(0).max() > 200:
		margin = cv2.dilate(paper(rgb[:, -m:]) & np.uint8(tex[:, -m:] < 4), disk(2))
		# Include the fading white strip beyond the last paper-coloured pixel.
		margin = cv2.morphologyEx(margin, cv2.MORPH_CLOSE, np.ones((max(1, round(5*scale))*2+1, 1), np.uint8))
		trim[:, -m:] = np.maximum.accumulate(margin, axis=1) & np.uint8(tex[:, -m:] < 6)
	if body[0].any():
		trim[:m] = paper(rgb[:m]) & np.uint8(tex[:m] < 8)
	trim &= body
	foot = body[-2*m:]
	gap = paper(rgb[-2*m:]) & np.uint8(tex[-2*m:] < 6)
	if np.any(foot & gap):
		count, parts, sizes, _ = cv2.connectedComponentsWithStats(foot & (1-gap))
		for j in range(1, count):
			x, y, w, h, area = sizes[j]
			if y and .25 < area * mm**2 < 8 and y+h > len(foot)-m:
				island = cv2.dilate(np.uint8(parts == j), disk(12))
				trim[-2*m:] |= island & (gap | np.uint8(parts == j))
	changed = cv2.countNonZero(filled ^ body) > 0 or cv2.countNonZero(trim)*mm**2 > .4
	if changed:
		filled[trim>0] = 0
		pad = disk(7).shape[0]
		filled = cv2.morphologyEx(np.pad(filled, pad), cv2.MORPH_CLOSE, disk(7))[pad:-pad, pad:-pad]
		cs = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
		if not cs or max(map(cv2.contourArea, cs)) < .9 * cv2.countNonZero(body):
			return poly
		c = shape._ccw(shape._resample_closed(max(cs, key=cv2.contourArea)[:, 0], 720))
	else:
		# Contact contours are raster coordinates. Filtering into an integer
		# array would truncate both convolutions before their difference.
		c = np.asarray(poly, dtype=float)
	s = (.41 if changed or limit is not None else .60) / (shape._perimeter(c) * mm / len(c))
	out = 2 * shape._smooth_closed(c, s) - shape._smooth_closed(c, s * 1.414)
	if not changed:
		delta = np.linalg.norm(out - c, axis=1)*mm
		k = max(1, round((3 if limit is not None else 2.4)*s))
		a, b = np.roll(c, k, 0) - c, np.roll(c, -k, 0) - c
		dot = (a*b).sum(1) / (np.linalg.norm(a, axis=1)*np.linalg.norm(b, axis=1)+1e-6)
		delta[dot > -.5] = 0
		# A collapsed interval after pocket repair needs arc-length sampling.
		step = np.linalg.norm(c-np.roll(c,1,0),axis=1)
		compressed = limit is None and np.count_nonzero(step < .6*np.median(step)) > .01*len(c)
		if not compressed and delta.max() < (.13 if limit is not None else .095):
			return poly
		w = np.clip((delta - .095) / .07, 0, 1)
		w = cv2.dilate(w[None], np.ones((1, 9), np.uint8))[0] * np.clip((-dot-.40)*4, 0, 1)
		if limit is not None:
			w = cv2.dilate(np.clip((delta - .07) / .12, 0, 1)[None], np.ones((1, 13), np.uint8))[0]
			t = np.roll(c,-2,0) - np.roll(c,2,0)
			sign = np.sign(cv2.contourArea(np.float32(c), oriented=True))
			w[(t[:,1]*(out-c)[:,0] - t[:,0]*(out-c)[:,1])*sign < 0] = 0
		out = c + w[:, None] * (out - c)
		if compressed:
			uniform = shape._resample_closed(out, len(c))
			k = np.flatnonzero(step < .60*np.median(step))
			d = np.full(len(c), np.inf)
			for i in k:
				np.minimum(d, np.linalg.norm(uniform - c[i], axis=1), out=d)
			w = np.clip(2 - d*mm/1.35, 0, 1)
			smooth = shape._smooth_closed(uniform, s*1.2)
			t = np.roll(uniform,-2,0)-np.roll(uniform,2,0)
			w[(t[:,1]*(smooth-uniform)[:,0]-t[:,0]*(smooth-uniform)[:,1]) < 0] *= .25
			out = uniform + w[:,None]*(smooth-uniform)
	if obstacles is not None or limit is not None:
		# A standalone crop has no ownership map. Preserve its assigned seam.
		allowed = 1 - obstacles if obstacles is not None else limit
		check = cv2.fillPoly(np.zeros_like(body), [np.rint(out).astype(np.int32)], 1)
		if np.any(check & (allowed == 0)):
			clipped = _clip_contact(out, allowed)
			return poly if clipped is None else clipped
	return out


def extract(rgb, sil, bg, mm, shifts, models, *, contact=False):
	"""Return (face polygon in window pixels, review reasons). No colour is filled in."""
	face, why = _validate(*_raw_face(rgb, sil, bg, mm, shifts, models, contact=contact), mm, limit=sil if contact else None)
	return _refine(face, rgb, mm, sil if contact else None), why


def extract_sheet(pieces, rgb, bg, mm, shifts, models, *, lab=None):
	"""Attach candidate faces to automatic detections, never touching the index masks."""
	from concurrent.futures import ThreadPoolExecutor

	pad = int(np.ceil(3 / mm))

	# Use the other detections as obstacles. A contact elsewhere on the
	# perimeter must not prevent recovery at an exposed edge.
	occupied = np.zeros(rgb.shape[:2], np.uint8)
	for piece in pieces:
		cv2.fillPoly(occupied, [np.int32(piece["contour"]).reshape(-1, 2)], 1)

	def predict(p):
		if p["is_cluster"]:
			return None, ["grupo"], (0, 0), None, None
		contact = bool(p.get("contacto"))
		c = np.int32(p["contour"] if contact else p.get("face_seed", p["contour"])).reshape(-1, 2)
		x, y, w, h = cv2.boundingRect(c)
		x0, y0 = max(0, x - pad), max(0, y - pad)
		window = rgb[y0:y + h + pad, x0:x + w + pad]
		sil = cv2.fillPoly(np.zeros(window.shape[:2], np.uint8), [c - (x0, y0)], 1)
		colours = None if lab is None else np.uint8(lab[y0:y + h + pad, x0:x + w + pad])
		return (*_raw_face(window, sil, bg, mm, shifts, models, contact=contact, lab=colours), (x0, y0), sil, window)

	# Only read the forests in workers. Keep decisions and writes on the caller.
	with ThreadPoolExecutor(max_workers=4) as pool:
		for p, (raw, reasons, off, sil, window) in zip(pieces, pool.map(predict, pieces)):
			limit = sil if p.get("contacto") else None
			face, why = _validate(raw, reasons, mm, limit=limit)
			if face is not None:
				x, y = off
				h, w = sil.shape
				obstacles = occupied[y:y+h, x:x+w] & (1 - sil)
				face = _refine(face, window, mm, limit, obstacles)
			if (p.get("contacto") or {}).get("confianca") == "baixa":
				why.append("contacto")
			p["face_contour"] = None if face is None else face + off
			p["face_review"] = why
