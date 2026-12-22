"""Twin search (M10): for a piece, find its die twin among loose pieces; shape first, image mandatory.

Pipeline of :func:`find_twin` (privado/plano-m10-m12.md §2.2, order = increasing cost):

1. same topological class (``Shape.cls``), both shapes ``ok``;
2. chord filter on homologous sides (:func:`src.leitura.shape.chord_pass`, tolerances from
   ``profile.calibration['chord']``);
3. corner-free distance :func:`src.leitura.shape.free_dist` -> d1, d2, margin = d2 / d1 among the
   candidates that pass 1-2;
4. shape decision per modality (``profile.calibration[modality]``): ``aceite`` if
   d1 <= t95 and margin >= ``margin_min``; ``ambigua`` if d1 <= tmax; else ``sem``. A
   single candidate (no d2, margin undefined) is never proposed (product decision
   2026-11-01): ``decision = 'sem'``, ``decision_shape`` keeps what it would have been with
   margin = inf (``aceite`` if d1 <= t95, else ``ambigua``) and ``single_candidate`` keeps
   the row for later review; its image is not tested. With :data:`LONE_PROPOSED` (2026-12-21, Tiago: the lone
   candidate was hidden until a WORSE rival from a new bag gave it a «margin»; P1993 for (38,6)) it is proposed as
   ``ambigua`` (never ``aceite``: no margin), the image is tested like any other proposal and ``candidata_unica`` is
   True; ``single_candidate`` stays None so nothing suppresses it. ``celula_silhueta`` (cut-line cell
   against a loose silhouette) first shrinks each silhouette by ``offset_mm`` along its
   normal (EREAL.md: +0.48 mm isotropic), and never accepts while its t95 is uncalibrated;
5. image, mandatory when the query cell and the art are known: each top candidate is
   rendered in the pose ``query.theta_deg + phi + profile.twin_rotation_deg()`` (phi from
   ``free_dist(query, candidate)``; sign verified in EREAL2.md §3 and in
   ``tests/test_twin_real.py``) against the twin cell ``profile.twin(*query.cell)``. It is a
   colour-consistency test: dE above the zone's p90 demotes ``aceite`` to ``ambigua``, the
   image never promotes, and it may reorder the shortlist only when d1 and d2 are both
   <= t95 (EREAL2.md §8: "only the shape puts #4 in front"). The zone is the caller's
   (``zone=profile.zone_of(*twin_cell)``); a zone without a calibrated p90 means the image
   does not decide, so ``aceite`` becomes ``ambigua`` (the image is mandatory; R7_CRITERIOS
   §4.2). Without ``zone`` the largest p90 of the profile is used (legacy fallback). The
   percentile of the candidate's dE among all crops (``pctl``) is informative only and is
   computed only on request (``pctl=True``, pool <= ``PCTL_MAX_N``): it costs one render
   per loose piece and query and never enters the decision (R7_CRITERIOS §5);
6. readable reasons.

**Shape and image together (2026-12-22, zones with ``twin_tmax`` in the profile, ``profile.zone_twin``).** Measured on the
696 twins already on the board (docs/diagnostico/gemeos/FORMA_E_IMAGEM.md): the chord filter of step 2 threw away 14 % of
the true twins (their free distance is as good as the others': the rounded corner slides along the side, so the side length
moves by more than 1 mm while the outline does not), and only the first candidate was ever compared with the art, so one
wrong first candidate hid the right second one. In those zones the chords no longer filter: every same-class candidate up to
``twin_tmax`` is compared with the art on the twin cell, nearest first; the ones the image contradicts leave
(:func:`image_verdict`) and the decision is taken among the rest: ``aceite`` when d1 <= t95, the image confirms and no other
remaining candidate is within ``margin_min`` x d1 (a lone one counts: the art is the second witness), else ``ambigua``.

Nothing puzzle-specific: the twin cell and the twin rotation come from the profile.
Cost O(N) per query. Pure module (no I/O).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from src.imagem.locate import CellArt, de_cell, render_item, snap_theta, body_beta_deg
from src.leitura.shape import (Shape, chord_pass, chord_pass_many, f_adjacent, free_dist, homologous_k, N_FREE, FREE_SMOOTH_SIGMA,
					   _smooth_closed, _resample_closed)

__all__ = [
	"LONE_PROPOSED", "TwinItem", "find_twin", "same_shape", "shape_distances", "nearest_shapes", "offset_shape", "decide",
	"image_verdict", "RANK_CONTRADICTS", "GATE_TESTS",
	"RESCAN_MM", "MODALITIES", "PCTL_MAX_N", "IMAGE_TOPK", "OFFSET_SMOOTH_SIGMA",
]

RESCAN_MM = 0.27            # free RMS of a re-scan of the same piece (E-sym A1/A2)
MODALITIES = ("silhueta_silhueta", "celula_silhueta")
LONE_PROPOSED = True         # 2026-12-21: a lone candidate is proposed as «ambígua» (see the module docstring)
PCTL_MAX_N = 300            # find_twin(pctl=True): percentile of the candidate's dE among all crops only up to this many candidates
IMAGE_TOPK = 3              # candidates tested against the art
RANK_CONTRADICTS = 0.01      # image rank above which the art contradicts a twin (2026-12-16; the same limit as src.encaixe.query)
GATE_TESTS = 8               # shape and image together: at most this many candidates compared with the art per query
OFFSET_SMOOTH_SIGMA = 3.0   # contour smoothing (samples) for the normals of the isotropic offset (ereal.offset_z)


@dataclass
class TwinItem:
	"""One piece in a twin query.

	id: stable piece id. shape: :class:`src.leitura.shape.Shape` (mm). rgba: crop ``(H, W, 4)``
	uint8 in the scan frame (only translated). theta_deg: rotation that takes the crop to
	its board pose (known for placed pieces; None for loose ones). cell: ``(l, c)`` if
	placed / position known. mm_per_px: scale of ``rgba`` (None: the profile's dpi); the
	sheets of a project do not all have the same resolution. scores: gives the scores of the
	piece over the whole art when they are already made (:func:`src.imagem.imagerank.rank_test`).
	"""

	id: str
	shape: Shape
	rgba: np.ndarray | None = None
	theta_deg: float | None = None
	cell: tuple | None = None
	mm_per_px: float | None = None
	scores: object = None


# ---------------------------------------------------------------- shape helpers (pure)
def _fmt(x: float, nd: int = 2) -> str:
	"""Number with a decimal comma (reports are in Portuguese)."""
	return f"{x:.{nd}f}".replace(".", ",")


def shape_distances(query: Shape, shapes: list):
	"""Free distance (mm) and alignment rotation (deg) of every shape to ``query``, vectorised.

	Same as ``[free_dist(query, s)[0::2] for s in shapes]`` (``phi`` aligns the shape to the
	query). Returns ``(d, phi)`` arrays of length ``len(shapes)``.
	"""
	if not shapes:
		return np.zeros(0), np.zeros(0)
	fa, _, ea = _spectrum(query)[:3]
	sp = [_spectrum(s) for s in shapes]
	corr = np.fft.ifft(np.conj(fa)[None, :] * np.array([x[0] for x in sp]), axis=1)
	m = np.abs(corr)
	k = m.argmax(1)
	ar = np.arange(len(shapes))
	n = len(fa)
	rms2 = (ea + np.array([x[2] for x in sp]) - 2 * m[ar, k]) / n
	return np.sqrt(np.maximum(rms2, 0.0)), np.degrees(-np.angle(corr[ar, k]))


def _spectrum(shape: Shape):
	"""``(F, |F|, energy)`` of the free vector ``shape.z``, computed once per :class:`Shape` object (a shape is never changed
	in place: a new contour makes a new object), kept on the object. ``energy`` = sum of ``|z|^2``."""
	s = shape.__dict__.get("_spec")
	if s is None or s[3] is not shape.z:
		z = np.asarray(shape.z)
		f = np.fft.fft(z)
		s = shape.__dict__["_spec"] = (f, np.abs(f), float(np.sum(np.abs(z) ** 2)), shape.z)
	return s


NEAREST_CHUNK = 48           # nearest_shapes: exact distances computed per step, in increasing order of the lower bound


def nearest_shapes(query: Shape, shapes: list, n: int = 2) -> list:
	"""``[(index, d_mm)]`` of the ``n`` shapes nearest to ``query`` by the free distance, nearest first: exactly the first
	``n`` of ``argsort(shape_distances(query, shapes)[0])`` without the full correlation of every shape.

	The distance can never be below the one between the magnitudes of the two spectra (triangle inequality:
	``max_k |corr_k| <= sum_h |Fa_h| |Fb_h| / N``), one matrix product for the whole pool. The exact distances are computed
	in increasing order of that bound and stop as soon as the bound passes the ``n``-th exact one."""
	if not shapes:
		return []
	fa, ma, ea = _spectrum(query)[:3]
	sp = [_spectrum(s) for s in shapes]
	N = len(fa)
	e = np.array([x[2] for x in sp])
	lb = np.sqrt(np.maximum((ea + e - 2.0 * (np.array([x[1] for x in sp]) @ ma) / N) / N, 0.0)) - 1e-9
	order = np.argsort(lb, kind="stable")
	best = []                                      # [(d, index)] sorted, at most n
	for i in range(0, len(order), NEAREST_CHUNK):
		part = order[i:i + NEAREST_CHUNK]
		if len(best) >= n and lb[part[0]] > best[n - 1][0]:
			break
		m = np.abs(np.fft.ifft(np.conj(fa)[None, :] * np.array([sp[j][0] for j in part]), axis=1)).max(1)
		d = np.sqrt(np.maximum((ea + e[part] - 2.0 * m) / N, 0.0))
		best = sorted(best + [(float(x), int(j)) for x, j in zip(d, part)])[:n]
	return [(j, d) for d, j in best]


def same_shape(a: Shape, b: Shape, *, max_mm: float = RESCAN_MM) -> bool:
	"""True if ``a`` and ``b`` look like two scans of the same piece (same class if both ok, free <= max_mm)."""
	if a.ok and b.ok and a.cls != b.cls:
		return False
	return free_dist(a, b)[0] <= max_mm


def offset_shape(shape: Shape, delta_mm: float) -> Shape:
	"""Copy of ``shape`` with the contour moved ``delta_mm`` along the outward normal (negative = shrink).

	The free vector ``z`` is recomputed from the offset contour (``ereal.offset_z``) and every
	side chord changes by ``2 * delta_mm`` (each corner moves ``delta_mm`` along both sides);
	side profiles, corners and class are kept.
	"""
	c = shape.c
	cs = _smooth_closed(c, OFFSET_SMOOTH_SIGMA)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	nrm = np.c_[t[:, 1], -t[:, 0]] / (np.linalg.norm(t, axis=1)[:, None] + 1e-12)
	if np.mean(np.sum(nrm * (c - c.mean(0)), 1)) < 0:
		nrm = -nrm
	c2 = c + float(delta_mm) * nrm
	z = _resample_closed(_smooth_closed(c2, FREE_SMOOTH_SIGMA), N_FREE)
	z = z - z.mean(0)
	sides = [replace(s, chord_mm=float(s.chord_mm) + 2.0 * float(delta_mm)) for s in shape.sides]
	return replace(shape, c=c2, z=z[:, 0] + 1j * z[:, 1], sides=sides)


def decide(d1, margin, t95, tmax, margin_min) -> str:
	"""Shape decision: ``'aceite'`` / ``'ambigua'`` / ``'sem'`` (``margin`` None = single candidate)."""
	if d1 is None or not np.isfinite(d1) or tmax is None or d1 > tmax:
		return "sem"
	if t95 is not None and margin is not None and d1 <= t95 and margin >= margin_min:
		return "aceite"
	return "ambigua"


# ---------------------------------------------------------------- image helpers
def _image_threshold(profile, zone):
	"""``(p90, zone)``: the dE p90 of ``zone``; ``(None, zone)`` if the zone is given but has no
	calibrated p90 (or is not in ``image_zones``): the image does not decide there. Only with
	``zone=None`` (caller without zones) the largest p90 of the profile is used, ``(None, None)``
	if it has none. Non-dict entries of ``image_zones`` (a ``'nota'``) are ignored."""
	zones = {k: v for k, v in (getattr(profile, "image_zones", None) or {}).items() if isinstance(v, dict)}
	if zone is not None:
		v = zones.get(zone)
		if v is not None and v.get("dE_p90") is not None:
			return float(v["dE_p90"]), zone
		return None, zone
	vals = [(float(v["dE_p90"]), k) for k, v in zones.items() if v.get("dE_p90") is not None]
	return max(vals) if vals else (None, None)


def _zone_label(profile, zone):
	"""Readable zone name (``profile.zone_label`` when the profile has it, else the key)."""
	f = getattr(profile, "zone_label", None)
	return (f(zone) if callable(f) else zone) if zone is not None else None


def _mmpp(item, profile) -> float:
	""":attr:`TwinItem.mm_per_px` of ``item``, else the scale of the profile's dpi."""
	return float(getattr(item, "mm_per_px", None) or profile.mm_per_px())


def _image_test(cand: TwinItem, theta_q, phi, cell, profile, art):
	"""dE of a candidate on ``cell``: predicted pose if ``theta_q`` is known, else the best of 4 body-aligned poses."""
	if theta_q is not None:
		th, _, resid = snap_theta(cand.shape, theta_q + phi + profile.twin_rotation_deg())
		thetas = [th]
	else:
		b = body_beta_deg(cand.shape)
		thetas, resid = [b + 90.0 * m for m in range(4)], None
	best, mmpp = None, _mmpp(cand, profile)
	for th in thetas:
		r = de_cell(render_item(cand.rgba, cand.shape, th, art, mmpp), cell[0], cell[1], art)
		if best is None or r["dE"] < best["dE"]:
			best = dict(r, theta_deg=float(th))
	best["resid_deg"] = resid
	return best


def image_verdict(image: dict | None, gate: dict) -> str | None:
	"""``'confirma'`` / ``'duvida'`` / ``'contradiz'`` of a candidate's ``image`` record (dE and, in a rank zone, ``rank``)
	on the twin cell, by the zone's ``gate`` (``profile.zone_twin``); None when the image could not be tested. A zone with
	``dE_max`` decides by the absolute dE (<= ``dE_ok`` confirms, > ``dE_max`` contradicts), any other one by the rank
	(passes ``rank_q`` confirms, > :data:`RANK_CONTRADICTS` contradicts)."""
	if not image or image.get("dE") is None or not np.isfinite(image["dE"]):
		return None
	if gate.get("dE_max") is not None:
		return "contradiz" if image["dE"] > gate["dE_max"] else ("confirma" if image["dE"] <= gate["dE_ok"] else "duvida")
	rk = image.get("rank")
	if not rk or not np.isfinite(rk.get("pct", float("nan"))):
		return None
	return "confirma" if rk["passa"] else ("contradiz" if rk["pct"] > RANK_CONTRADICTS else "duvida")


def _twin_by_shape_and_image(query: TwinItem, same_cls: list, twin_cell, gate: dict, *, profile, art, zone, t95, margin_min,
							 topk: int, chord: dict, reasons: list) -> dict:
	"""The decision of :func:`find_twin` in a zone with ``twin_tmax`` (module docstring, 2026-12-22)."""
	from src.imagem import imagerank
	zname = _zone_label(profile, zone)
	d, phi = shape_distances(query.shape, [c.shape for c in same_cls])
	near = [int(o) for o in np.argsort(d, kind="stable") if d[o] <= gate["tmax"]]
	reasons.append(f"{len(near)} até {_fmt(gate['tmax'])} mm pela forma, comparadas com a imagem do lugar")
	rows, out, n_test = [], [], 0
	for o in near:
		if len(rows) >= max(topk, 1) or n_test >= GATE_TESTS:
			break
		c = same_cls[o]
		row = dict(id=c.id, d1_mm=float(d[o]), phi_deg=float(phi[o]), chord_ok=chord.get(c.id, True), image=None, twin_cell=twin_cell)
		if rows and row["d1_mm"] >= margin_min * rows[0]["d1_mm"]:
			rows.append(row)                          # far enough by the shape alone: no need to look at the art
			break
		if c.rgba is not None:
			n_test += 1
			im = _image_test(c, query.theta_deg, float(phi[o]), twin_cell, profile, art)
			row["image"] = dict(dE=float(im["dE"]), ncc=float(im["ncc"]), pctl=None, theta_deg=im["theta_deg"],
								off=tuple(int(v) for v in im["off"]), resid_deg=im["resid_deg"], p90=gate.get("dE_max"))
			if gate.get("dE_max") is None:
				rk = imagerank.rank_test(c.rgba, c.shape, im["theta_deg"], twin_cell, profile=profile, art=art,
										 mm_per_px=_mmpp(c, profile), pid=c.id, scores=c.scores)
				if rk is not None:
					row["image"]["rank"] = rk
		row["imagem"] = image_verdict(row["image"], gate)
		(out if row["imagem"] == "contradiz" else rows).append(row)

	def seen(r):
		im = r["image"] or {}
		if "rank" in im:
			return f"fica melhor noutras {_fmt(100 * im['rank']['pct'], 1)} % das células da zona {zname}"
		return f"ΔE {_fmt(im.get('dE', float('nan')), 1)} na zona {zname}"
	base = dict(twin_cell=twin_cell, n_class=len(same_cls), n_pass=len(near), single_candidate=None, contraditas=out)
	if out:
		reasons.append("a imagem contradiz " + "; ".join(f"{r['id']} ({_fmt(r['d1_mm'])} mm, {seen(r)})" for r in out[:3]))
	if not rows:
		reasons.append("sem candidata que passe forma + imagem")
		return dict(base, candidates=[], decision="sem", decision_shape="sem", margin=None, candidata_unica=False)
	d1 = rows[0]["d1_mm"]
	margin = None if len(rows) < 2 else (rows[1]["d1_mm"] / d1 if d1 > 0 else float("inf"))
	alone = margin is None or margin >= margin_min
	ver = rows[0]["imagem"]
	shape_ok = t95 is not None and d1 <= t95
	dec = "aceite" if shape_ok and alone and ver == "confirma" else "ambigua"
	reasons.append(f"forma {_fmt(d1, 3)} mm " + (f"<= t95 {_fmt(t95, 3)}" if shape_ok else f"> t95 {_fmt(t95, 3) if t95 is not None else 'por calibrar'}")
				   + (", nenhuma outra passa forma + imagem" if margin is None else f", margem {_fmt(margin)}"))
	reasons.append({"confirma": "a imagem confirma: ", "duvida": "a imagem não chega para confirmar: "}.get(ver, "imagem por testar: ")
				   + (seen(rows[0]) if ver else "sem recorte ou sem posto"))
	return dict(base, candidates=rows[:topk], decision=dec, decision_shape="aceite" if shape_ok and alone else "ambigua",
				margin=margin, candidata_unica=margin is None)


# ---------------------------------------------------------------- the query
def find_twin(query: TwinItem, candidates: list, *, profile, modality: str = "silhueta_silhueta",
			  art: CellArt | None = None, topk: int = 3, zone: str | None = None, pctl: bool = False,
			  lone: bool | None = None) -> dict:
	"""Find the twin of ``query`` among ``candidates`` (see the module docstring for the pipeline).

	Returns ``{'candidates': [{'id', 'd1_mm', 'phi_deg', 'chord_ok', 'image': {'dE', 'ncc',
	'pctl', 'theta_deg', 'p90'} | None, 'twin_cell'}] (top-k of those passing class + chords,
	best first), 'decision': 'aceite' | 'ambigua' | 'sem', 'decision_shape', 'margin':
	d2/d1 | None, 'twin_cell': (l, c) | None, 'n_class', 'n_pass', 'modality', 'reasons':
	[str], 'single_candidate': {'id', 'd1_mm', 'phi_deg', 'chord_ok', 'image'} | None}`` or
	``{'error': str}``. ``single_candidate`` is set when exactly one candidate passes class +
	chords with d1 <= tmax: the decision is then ``'sem'`` (not proposed, 2026-11-01) and
	``decision_shape`` holds the shape decision without that rule. In a zone with ``twin_tmax`` (module docstring)
	``contraditas`` lists the candidates the image threw out. ``zone`` selects the image
	p90 in ``profile.image_zones``; a zone without a calibrated p90 never gives ``'aceite'``
	(reason «zona … sem p90 calibrado: a imagem não decide»); ``zone=None`` -> the largest p90
	(legacy). ``pctl``: also compute ``image['pctl']`` (percentile of the candidate's dE among
	every crop of the pool, only when the pool has <= ``PCTL_MAX_N`` crops; informative, slow:
	one render per loose piece); otherwise ``image['pctl']`` is None. ``lone``: propose a lone candidate as ``ambigua``
	(default :data:`LONE_PROPOSED`; False = the rule of 2026-11-01, chords and first candidate only, for its measurements).
	"""
	lone = LONE_PROPOSED if lone is None else bool(lone)
	if modality not in MODALITIES:
		return {"error": f"modalidade desconhecida: {modality!r} (use {MODALITIES})"}
	cal_all = getattr(profile, "calibration", None) or {}
	cal = cal_all.get(modality)
	if cal is None:
		return {"error": f"perfil sem calibração para {modality}"}
	if query.shape is None or not query.shape.ok:
		return {"error": f"consulta {query.id}: forma sem 4 cantos"}
	reasons = []
	t95, tmax = cal.get("t95"), cal.get("tmax")
	if tmax is None:
		tmax = (cal_all.get("silhueta_silhueta") or {}).get("tmax")
		if tmax is None:
			return {"error": f"{modality}: tmax por calibrar e sem tmax de silhueta_silhueta"}
		reasons.append(f"{modality}: tmax por calibrar, usado o de silhueta_silhueta ({_fmt(tmax, 3)} mm)")
	if t95 is None:
		reasons.append(f"{modality}: t95 por calibrar, nunca 'aceite'")
	margin_min = float(cal_all.get("margin_min", 1.5))
	ch = cal_all.get("chord") or {}
	normal_mm, f_adj_mm = float(ch.get("normal_mm", 1.0)), float(ch.get("f_adj_mm", 2.0))
	offset = float(cal.get("offset_mm") or 0.0) if modality == "celula_silhueta" else 0.0

	# (1) class, (2) chords
	pool = [c for c in candidates if c.id != query.id]
	n_ok = sum(1 for c in pool if c.shape is not None and c.shape.ok)
	same_cls = [c for c in pool if c.shape is not None and c.shape.ok and c.shape.cls == query.shape.cls]
	shp = {c.id: (offset_shape(c.shape, -offset) if offset else c.shape) for c in same_cls}
	passed, failed_chord = [], []
	for c, (ok, worst, dl) in zip(same_cls, chord_pass_many(query.shape, [shp[c.id] for c in same_cls],
															 normal_mm=normal_mm, f_adj_mm=f_adj_mm)):
		(passed if ok else failed_chord).append((c, worst, dl))
	reasons.append(f"{len(pool)} candidatas; {len(pool) - n_ok} sem 4 cantos; {n_ok - len(same_cls)} de classe diferente "
				   f"(consulta {query.shape.cls}); {len(failed_chord)} falham as cordas; {len(passed)} passam")
	# readable reason for the nearest-by-shape candidates that were filtered out
	ok_pool = [c for c in pool if c.shape is not None and c.shape.ok]
	if ok_pool:
		pass_ids = {c.id for c, _, _ in passed}
		fail_info = {c.id: (w, dl) for c, w, dl in failed_chord}
		for o, d_near in nearest_shapes(query.shape, [c.shape for c in ok_pool]):
			c = ok_pool[o]
			if c.id in pass_ids:
				break
			if c.shape.cls != query.shape.cls:
				reasons.append(f"mais próxima pela forma {c.id} ({_fmt(d_near)} mm): classe diferente: "
							   f"{query.shape.cls} vs {c.shape.cls}")
			else:
				w, dl = fail_info[c.id]
				t = (w + homologous_k(query.shape, shp[c.id])) % 4
				tol = f_adj_mm if (f_adjacent(query.shape.types)[w] or f_adjacent(shp[c.id].types)[t]) else normal_mm
				reasons.append(f"mais próxima pela forma {c.id} ({_fmt(d_near)} mm): corda lado {w}: {_fmt(dl, 1)} mm "
							   f"> {_fmt(tol, 1)}")
	# (3) free distance among those that pass
	twin_cell = profile.twin(*query.cell) if query.cell is not None else None
	gate = profile.zone_twin(zone) if lone and zone is not None and callable(getattr(profile, "zone_twin", None)) else None
	if (gate is not None and same_cls and twin_cell is not None and art is not None and modality == "silhueta_silhueta"
			and art.has_art(*twin_cell)):
		r = _twin_by_shape_and_image(query, same_cls, twin_cell, gate, profile=profile, art=art, zone=zone, t95=t95,
									 margin_min=margin_min, topk=topk, chord={c.id: True for c, _, _ in passed} |
									 {c.id: False for c, _, _ in failed_chord}, reasons=reasons)
		return dict(r, modality=modality, reasons=reasons)
	if not passed:
		reasons.append("sem candidata que passe classe + cordas")
		return dict(candidates=[], decision="sem", decision_shape="sem", margin=None, twin_cell=twin_cell,
					n_class=len(same_cls), n_pass=0, modality=modality, reasons=reasons, single_candidate=None,
					candidata_unica=False)
	cl = [c for c, _, _ in passed]
	d, phi = shape_distances(query.shape, [shp[c.id] for c in cl])
	order = np.argsort(d, kind="stable")
	d1 = float(d[order[0]])
	d2 = float(d[order[1]]) if len(order) > 1 else None
	margin = (d2 / d1 if d1 > 0 else float("inf")) if d2 is not None else None
	# (4) shape decision
	dec = decide(d1, margin, t95, tmax, margin_min)
	single = margin is None and dec != "sem"
	if single:
		# product decision 2026-11-01: a lone candidate is not proposed; decision_shape keeps the
		# decision with margin = inf (the prototype's rule) so the case can be reviewed later
		dec = decide(d1, float("inf"), t95, tmax, margin_min)
		if lone:
			dec = "ambigua"
			reasons.append(f"candidata única {cl[order[0]].id}: d1 {_fmt(d1, 3)} mm, proposta a confirmar (sem margem: "
						   "nenhuma outra peça passa classe + cordas; decisão 2026-12-21)")
		else:
			reasons.append(f"candidata única {cl[order[0]].id}: d1 {_fmt(d1, 3)} mm, não proposta (decisão 2026-11-01)")
	elif dec == "ambigua":
		why = []
		if t95 is None or d1 > t95:
			why.append(f"d1 {_fmt(d1, 3)} > t95 {_fmt(t95, 3) if t95 is not None else 'por calibrar'}")
		if margin is not None and margin < margin_min:
			why.append(f"margem {_fmt(margin)} < {_fmt(margin_min, 1)}")
		reasons.append("forma ambígua: " + "; ".join(why))
	elif dec == "sem":
		reasons.append(f"d1 {_fmt(d1, 3)} mm > tmax {_fmt(tmax, 3)}")
	else:
		reasons.append(f"forma aceite: d1 {_fmt(d1, 3)} mm <= t95 {_fmt(t95, 3)}, margem {_fmt(margin)} >= {_fmt(margin_min, 1)}")
	dec_shape = decide(d1, float("inf"), t95, tmax, margin_min) if single else dec   # the shape decision without the lone rule
	top = [int(o) for o in order[:max(topk, IMAGE_TOPK)]]
	rows = [dict(id=cl[o].id, d1_mm=float(d[o]), phi_deg=float(phi[o]), chord_ok=True, image=None, twin_cell=twin_cell)
			for o in top]

	# (5) image, mandatory when the query cell and the art are known (skipped for a lone candidate: never proposed)
	if single and not lone:
		reasons.append("imagem não testada: candidata única, não proposta")
	elif twin_cell is None:
		reasons.append("imagem não testada: célula da consulta desconhecida" if query.cell is None
					   else "imagem não testada: o perfil não tem gémea para esta célula")
	elif art is None:
		reasons.append("imagem não testada: sem arte")
	elif hasattr(art, "has_art") and not art.has_art(*twin_cell):
		# the art file does not reach this cell (e.g. row 47 of the Alpes): no image evidence, never a bogus dE;
		# the image tie-break is mandatory (project rule, decided 2026-11-02): the shape alone never gives 'aceite'
		reasons.append(f"imagem não testada: sem arte na célula {tuple(twin_cell)} (fora do ficheiro da arte)")
		if dec == "aceite":
			dec = "ambigua"
	else:
		if query.theta_deg is None:
			reasons.append("theta_unknown: orientação da consulta desconhecida, melhor das 4 rotações")
		p90, zname = _image_threshold(profile, zone)
		with_img = [c for c in pool if c.rgba is not None and c.shape is not None] if pctl else []
		dist_all = None
		if pctl and len(with_img) <= PCTL_MAX_N:
			dw, pw = shape_distances(query.shape, [c.shape for c in with_img])
			dist_all = np.array([_image_test(c, query.theta_deg, float(pw[k]), twin_cell, profile, art)["dE"]
								 for k, c in enumerate(with_img)])
		for r, o in zip(rows[:IMAGE_TOPK], top[:IMAGE_TOPK]):
			c = cl[o]
			if c.rgba is None:
				continue
			im = _image_test(c, query.theta_deg, float(phi[o]), twin_cell, profile, art)
			pct = None
			if dist_all is not None and np.isfinite(im["dE"]):
				pct = float(100.0 * np.mean(dist_all[np.isfinite(dist_all)] < im["dE"]))
			r["image"] = dict(dE=float(im["dE"]), ncc=float(im["ncc"]), pctl=pct, theta_deg=im["theta_deg"],
							  off=tuple(int(v) for v in im["off"]), resid_deg=im["resid_deg"], p90=p90)
		img_rows = [r for r in rows[:IMAGE_TOPK] if r["image"] is not None and np.isfinite(r["image"]["dE"])]
		if not img_rows:
			reasons.append("imagem não testada: candidatas sem recorte")
		else:
			# reorder by image only when d1 and d2 are both <= t95 (shape cannot separate them)
			if (t95 is not None and d2 is not None and d1 <= t95 and d2 <= t95):
				short = [r for r in img_rows if r["d1_mm"] <= tmax]
				pick = min(short, key=lambda r: r["image"]["dE"]) if short else None
				if pick is not None and pick is not rows[0]:
					reasons.append(f"imagem reordena: {pick['id']} (ΔE {_fmt(pick['image']['dE'], 1)}) à frente de "
								   f"{rows[0]['id']} (ΔE {_fmt(rows[0]['image']['dE'], 1) if rows[0]['image'] else '-'}), "
								   "d1 e d2 ambos <= t95")
					rows.remove(pick)
					rows.insert(0, pick)
					if dec == "aceite":
						dec = "ambigua"
			im0 = rows[0]["image"]
			if im0 is None or not np.isfinite(im0["dE"]):
				reasons.append(f"imagem da proposta {rows[0]['id']} não testada")
				if dec == "aceite":
					dec = "ambigua"
			elif p90 is None and zone is not None:
				zr = profile.zone_rank(zone) if callable(getattr(profile, "zone_rank", None)) else None
				rk = None
				if zr is not None:
					# image test by rank (ronda 2026-12-06, src/imagem/imagerank.py): the proposal against the other cells of the zone
					from src.imagem import imagerank
					c0 = next((c for c in cl if c.id == rows[0]["id"]), None)
					if c0 is not None:
						rk = imagerank.rank_test(c0.rgba, c0.shape, im0.get("theta_deg"), twin_cell, profile=profile, art=art,
												 mm_per_px=_mmpp(c0, profile), pid=c0.id, scores=c0.scores)
						if rk is not None:
							im0["rank"] = rk
				if rk is not None and rk["passa"] and rk["estado"] == "calibrada":
					reasons.append(f"imagem por posto: melhor aqui do que em {_fmt(100 * (1 - rk['pct']), 0)} % das células da zona "
								   f"{_zone_label(profile, zone)} (limite {_fmt(100 * (1 - rk['q']), 0)} %), zona calibrada")
				elif rk is not None:
					# a zone «a testar» never makes a twin aceite: the answers come from the hole cards (src/encaixe/fit.py REGRA_ZONA)
					txt = (f"passa, mas a zona {_zone_label(profile, zone)} ainda está a ser testada" if rk["passa"]
						   else "a imagem não confirma")
					reasons.append(f"imagem por posto {_fmt(100 * rk['pct'], 0)} % das células da zona "
								   f"(limite {_fmt(100 * rk['q'], 0)} %): {txt}")
					if dec == "aceite":
						dec = "ambigua"
				else:
					# zone known but not calibrated: no image evidence either way; the image is mandatory -> never aceite
					reasons.append(f"zona {_zone_label(profile, zone)} sem p90 calibrado: a imagem não decide "
								   f"(ΔE {_fmt(im0['dE'], 1)})")
					if dec == "aceite":
						dec = "ambigua"
			elif p90 is None:
				reasons.append(f"ΔE {_fmt(im0['dE'], 1)} (perfil sem p90 de zona: não despromove)")
			elif im0["dE"] > p90:
				reasons.append(f"ΔE {_fmt(im0['dE'], 1)} > p90 {_fmt(p90, 0)} ({_zone_label(profile, zname)})")
				if dec == "aceite":
					dec = "ambigua"
			else:
				reasons.append(f"imagem consistente: ΔE {_fmt(im0['dE'], 1)} <= p90 {_fmt(p90, 0)} ({_zone_label(profile, zname)})"
							   + (f", pct {_fmt(im0['pctl'], 1)} %" if im0["pctl"] is not None else ""))
	single_row = None
	if single and not lone:
		r0 = rows[0]
		single_row = dict(id=r0["id"], d1_mm=r0["d1_mm"], phi_deg=r0["phi_deg"], chord_ok=r0["chord_ok"],
						  image=r0["image"])
		dec = "sem"
	return dict(candidates=rows[:topk], decision=dec, decision_shape=dec_shape, margin=margin,
				twin_cell=twin_cell, n_class=len(same_cls), n_pass=len(passed),
				modality=modality, reasons=reasons, single_candidate=single_row, candidata_unica=bool(single))
