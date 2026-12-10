"""A thin dark outline around every piece drawn on the board (2026-12-10, Tiago's choice «B»).

Drawing only: one grey for every piece, along the border of the pixels each piece wins on the board (the frontier
between two neighbours and between a piece and the art). Its width is fixed on the piece (``LARGURA_MM``) and, below
``PPC_CHEIO`` px per cell, it gets thinner and fainter in proportion, so a zoomed-out board is not a grey grid.

Switch and values: ``calibration.desenho.contorno`` of ``puzzle.json`` (``true`` = the defaults below, or
``{largura_mm, opacidade, cinzento, ppc_cheio}``); absent or ``false`` = no outline, the board byte for byte as before.
Never the index, the log, the fit or the suggestions.
"""
from typing import Optional

import cv2
import numpy as np

__all__ = ["CONTORNO_VERSION", "LARGURA_MM", "OPACIDADE", "CINZENTO", "PPC_CHEIO", "LISO_MM", "LISO_VERSION", "params",
		   "draw_token", "pad_px", "apply", "liso_mm", "smooth_alpha"]

CONTORNO_VERSION = "contorno-1"
LARGURA_MM = 0.35       # width of the line on the piece, at PPC_CHEIO px per cell and above
OPACIDADE = 0.8         # its opacity there
CINZENTO = 45           # its grey (0-255, the same for every piece)
PPC_CHEIO = 100.0       # below this many px per cell, width and opacity go down in proportion (option B)
LISO_MM = 0.25          # the silhouette drawn: Gaussian smoothing along the outline (sigma, mm of arc)
LISO_VERSION = "liso-1"


def params(project) -> Optional[dict]:
	"""The outline values of the profile, or None when it is off."""
	cal = getattr(project.profile, "calibration", None) or {}
	c = (cal.get("desenho") or {}).get("contorno")
	if not c:
		return None
	d = {"largura_mm": LARGURA_MM, "opacidade": OPACIDADE, "cinzento": CINZENTO, "ppc_cheio": PPC_CHEIO}
	if isinstance(c, dict):
		d.update({k: float(v) for k, v in c.items() if k in d})
	return d


def liso_mm(project) -> float:
	"""``calibration.desenho.liso`` (2026-12-10): ``true`` = :data:`LISO_MM`, a number = that sigma (mm); 0 = off."""
	cal = getattr(project.profile, "calibration", None) or {}
	v = (cal.get("desenho") or {}).get("liso")
	if v is True:
		return LISO_MM
	try:
		return max(0.0, float(v or 0.0))
	except (TypeError, ValueError):
		return 0.0


def draw_token(project) -> tuple:
	"""The part of the drawing rule for cache keys: ``()`` when both are off, else the versions and the values."""
	p = params(project)
	t = () if p is None else (CONTORNO_VERSION, p["largura_mm"], p["opacidade"], p["cinzento"], p["ppc_cheio"])
	sg = liso_mm(project)
	return t + ((LISO_VERSION, sg) if sg > 0 else ())


def _smooth_closed(x: np.ndarray, s: float) -> np.ndarray:
	"""Circular Gaussian filter (sigma ``s`` samples) of a closed sequence."""
	r = int(3 * s) + 1
	k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
	k /= k.sum()
	xp = np.concatenate([x[-r:], x, x[:r]]) if len(x) > r else np.resize(x, len(x) + 2 * r)
	return np.convolve(xp, k, mode="valid")


def smooth_alpha(rgba: np.ndarray, mmpp: float, sig_mm: float, fill_colour, ss: int = 4) -> np.ndarray:
	"""Copy of a piece crop whose alpha is its silhouette with the outline smoothed (sigma ``sig_mm`` of arc, the
	small bumps of the cut-out gone, the knobs kept; corners round by ≈ 0.8 sigma), anti-aliased (``ss`` × supersampling).
	``fill_colour(rgba)``: the crop with a colour under alpha 0 (a pixel the smoothing adds must not show the paper).
	Drawing only."""
	a = rgba[..., 3] > 127
	if not a.any() or sig_mm <= 0:
		return rgba
	cs, _ = cv2.findContours(a.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	H, W = a.shape
	big = np.zeros((H * ss, W * ss), np.uint8)
	s = sig_mm / mmpp
	for c in cs:
		c = c[:, 0, :].astype(float)
		if len(c) < 20:
			cv2.fillPoly(big, [np.round((c + 0.5) * ss - 0.5).astype(np.int32)], 255)
			continue
		cc = np.stack([_smooth_closed(c[:, 0], s), _smooth_closed(c[:, 1], s)], 1)
		cv2.fillPoly(big, [np.round((cc + 0.5) * ss - 0.5).astype(np.int32)], 255)
	out = fill_colour(rgba)
	out[..., 3] = cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)
	return out


def _scaled(p: dict, ppm: float, cell_w_mm: float) -> tuple:
	"""``(width_px, opacity)`` at ``ppm`` px per mm (option B: proportional below ``ppc_cheio``)."""
	f = min(1.0, ppm * cell_w_mm / p["ppc_cheio"])
	return p["largura_mm"] * f * ppm, p["opacidade"] * f


def pad_px(p: Optional[dict], ppm: float, cell_w_mm: float) -> int:
	"""How far (px) the outline of a pixel depends on the owners around it: a patch grows its zone by this much."""
	if p is None:
		return 0
	w, _ = _scaled(p, ppm, cell_w_mm)
	return int(np.ceil(w / 2.0)) + 2


def apply(acc: np.ndarray, owner: np.ndarray, p: Optional[dict], ppm: float, cell_w_mm: float) -> None:
	"""In place on ``acc`` (float32 BGR): the outline where ``owner`` (int, 0 = no piece, else the piece drawn there)
	changes, inside each piece. A line thinner than 1 px is drawn 1 px wide with its opacity × its width."""
	if p is None or owner.size == 0:
		return
	w, op = _scaled(p, ppm, cell_w_mm)
	if w <= 0 or op <= 0:
		return
	edge = np.zeros(owner.shape, bool)
	d = owner[:, 1:] != owner[:, :-1]
	edge[:, 1:] |= d
	edge[:, :-1] |= d
	d = owner[1:, :] != owner[:-1, :]
	edge[1:, :] |= d
	edge[:-1, :] |= d
	inside = owner > 0
	edge &= inside
	if not edge.any():
		return
	if w >= 1.0:
		dist = cv2.distanceTransform((~edge).astype(np.uint8), cv2.DIST_L2, 3)
		cov = np.clip(w / 2.0 + 0.5 - dist, 0.0, 1.0) * inside
	else:
		cov = edge.astype(np.float32) * w
	cov = (cov * op).astype(np.float32)[..., None]
	acc *= (1.0 - cov)
	acc += float(p["cinzento"]) * cov
