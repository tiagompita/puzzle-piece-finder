"""Image test by rank, per zone (ronda 2026-12-06, ``docs/diagnostico/imagem/ZONAS_CRITERIOS.md``).

An absolute dE threshold does not carry from the sky to the textured zones (ronda 7, R7_RESULTADOS §2 H3: with 50, 84 %
of random mountain cells pass). This test asks instead *how well the piece matches the target cell compared with the
other cells of the same zone*:

	pct(P, theta, X) = fraction of the cells Y of X's zone (with art, outside the 3x3 around X) whose score s(Y) <= s(X)

where ``s`` is :func:`src.locate.cell_scores` (RMS dE of the rendered piece against each cell window, best of +/- JIT px;
with ``blur_px`` both the piece and the art are blurred first). The test passes when ``pct <= q`` of the zone. Under the
null («P does not belong to X») ``pct`` is about uniform, so the rate of false passes is about ``q`` by construction in
every zone; ground truth is only needed for the coverage (how many right pieces pass).

Zones carry it in the profile: ``image_zones[z] = {..., 'rank_q': float, 'rank_estado': 'a_testar' | 'calibrada',
'rank_blur_px': float | None}`` (:meth:`src.profile.PuzzleProfile.zone_rank`). ``a_testar``: the cards it lets through are
always «a confirmar» under their own rule (:data:`src.fit.REGRA_ZONA`), whose answers calibrate the zone; ``calibrada``:
the zone behaves as one with a ``dE_p90`` (twins can be ``aceite``, the hole rules of the sky apply).
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from typing import Optional

import cv2
import numpy as np

from src.locate import CellArt, body_beta_deg, cell_scores, render_item

__all__ = ["ESTADOS", "rank_pct", "zone_mask", "rank_test", "blurred", "clear_cache", "CACHE_MAX"]

ESTADOS = ("a_testar", "calibrada")
CACHE_MAX = 4096

_MASKS: dict = {}
_BLUR: dict = {}
_CACHE: "OrderedDict" = OrderedDict()


def clear_cache() -> None:
	"""Forget the cached zone masks, blurred arts and test results."""
	_MASKS.clear()
	_BLUR.clear()
	_CACHE.clear()


def zone_mask(profile, art: CellArt, zone: str) -> np.ndarray:
	"""``(rows, cols)`` bool: the cells of ``zone`` (``profile.zone_of``) that have art."""
	key = (id(profile), id(art), zone)
	m = _MASKS.get(key)
	if m is None:
		m = np.zeros((art.rows, art.cols), bool)
		for l in range(1, art.rows + 1):
			for c in range(1, art.cols + 1):
				m[l - 1, c - 1] = profile.zone_of(l, c) == zone and art.has_art(l, c)
		_MASKS[key] = m
	return m


def rank_pct(scores: np.ndarray, cell, mask: np.ndarray) -> tuple:
	"""``(pct, n)``: fraction of the cells of ``mask`` outside the 3x3 around ``cell`` (1-based) whose score is <= the score
	of ``cell``, and how many cells were compared. ``(nan, n)`` if the cell's score is not finite or nothing is compared."""
	l, c = int(cell[0]) - 1, int(cell[1]) - 1
	m = np.asarray(mask, bool).copy()
	m[max(0, l - 1):l + 2, max(0, c - 1):c + 2] = False
	v = scores[m]
	v = v[np.isfinite(v)]
	s0 = scores[l, c]
	if not np.isfinite(s0) or len(v) == 0:
		return float("nan"), int(len(v))
	return float(np.mean(v <= s0)), int(len(v))


def blurred(art: CellArt, sigma: float) -> CellArt:
	"""``art`` with its Lab raster blurred by a Gaussian of ``sigma`` art px (cached per art and sigma)."""
	key = (id(art), round(float(sigma), 3))
	b = _BLUR.get(key)
	if b is None:
		lab = np.stack([cv2.GaussianBlur(art.lab[..., k].astype(np.float32), (0, 0), float(sigma)) for k in range(3)], -1)
		b = CellArt(lab=lab, cell_px=art.cell_px, cell_lab_mean=art.cell_lab_mean, pitch_mm=art.pitch_mm,
					l_shift=art.l_shift, rgb=art.rgb, valid=art.valid)
		_BLUR[key] = b
	return b


def _blur_render(rnd: dict, sigma: float) -> dict:
	"""Blur a rendered piece inside its mask (normalised convolution: the background never bleeds in)."""
	m = rnd["mask"].astype(np.float32)
	lab = rnd["lab"].astype(np.float32)
	num = np.stack([cv2.GaussianBlur(lab[..., k] * m, (0, 0), float(sigma)) for k in range(3)], -1)
	den = cv2.GaussianBlur(m, (0, 0), float(sigma))[..., None]
	out = dict(rnd)
	out["lab"] = np.where(den > 1e-3, num / np.maximum(den, 1e-3), lab).astype(np.float64)
	return out


def _key(pid, rgba, shape, theta, cell, art, blur):
	h = hashlib.sha1(np.ascontiguousarray(np.asarray(shape.c, np.float32)).tobytes())
	h.update(np.ascontiguousarray(np.asarray(rgba)[::4, ::4]).tobytes())
	return (pid, h.hexdigest()[:16], None if theta is None else round(float(theta), 2), tuple(int(v) for v in cell), id(art),
			None if blur is None else round(float(blur), 3))


def rank_test(rgba, shape, theta_deg: Optional[float], cell, *, profile, art: CellArt, mm_per_px: float,
			  pid: Optional[str] = None) -> Optional[dict]:
	"""The rank test of a piece (crop ``rgba`` + ``shape``) at ``cell`` in pose ``theta_deg`` (None: the best of the 4
	body-aligned poses, the same min at every cell). None when the cell's zone has no ``rank_q`` (or the profile no zones),
	else ``{'zona', 'q', 'estado', 'pct', 'n', 'passa', 'blur_px'}`` (``passa`` False with ``pct`` nan when the piece or
	the cell cannot be scored). Results are cached per (piece, contour, pose, cell, art, blur) when ``pid`` is given."""
	if profile is None or art is None or not getattr(profile, "has_zone_rows", None) or not profile.has_zone_rows():
		return None
	try:
		z = profile.zone_of(int(cell[0]), int(cell[1]))
	except (ValueError, TypeError):
		return None
	zr = profile.zone_rank(z) if z is not None else None
	if zr is None:
		return None
	q, estado, blur = zr["q"], zr["estado"], zr.get("blur_px")
	out = {"zona": z, "q": q, "estado": estado, "pct": float("nan"), "n": 0, "passa": False, "blur_px": blur}
	if rgba is None or shape is None or not art.has_art(int(cell[0]), int(cell[1])):
		return out
	key = _key(pid, rgba, shape, theta_deg, cell, art, blur) if pid is not None else None
	if key is not None and key in _CACHE:
		_CACHE.move_to_end(key)
		pct, n = _CACHE[key]
	else:
		thetas = [float(theta_deg)] if theta_deg is not None else [body_beta_deg(shape) + 90.0 * k for k in range(4)]
		a = blurred(art, blur) if blur else art
		sc = None
		for th in thetas:
			r = render_item(rgba, shape, th, art, mm_per_px)
			if blur:
				r = _blur_render(r, blur)
			s = cell_scores(r, a)
			sc = s if sc is None else np.minimum(sc, s)
		pct, n = rank_pct(sc, cell, zone_mask(profile, art, z))
		if key is not None:
			_CACHE[key] = (pct, n)
			while len(_CACHE) > CACHE_MAX:
				_CACHE.popitem(last=False)
	out.update(pct=pct, n=n, passa=bool(np.isfinite(pct) and pct <= q))
	return out
