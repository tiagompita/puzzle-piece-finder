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

__all__ = ["CONTORNO_VERSION", "LARGURA_MM", "OPACIDADE", "CINZENTO", "PPC_CHEIO", "params", "draw_token", "pad_px",
		   "apply"]

CONTORNO_VERSION = "contorno-1"
LARGURA_MM = 0.35       # width of the line on the piece, at PPC_CHEIO px per cell and above
OPACIDADE = 0.8         # its opacity there
CINZENTO = 45           # its grey (0-255, the same for every piece)
PPC_CHEIO = 100.0       # below this many px per cell, width and opacity go down in proportion (option B)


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


def draw_token(project) -> tuple:
	"""The part of the drawing rule for cache keys: ``()`` when off, else the version and the values."""
	p = params(project)
	if p is None:
		return ()
	return (CONTORNO_VERSION, p["largura_mm"], p["opacidade"], p["cinzento"], p["ppc_cheio"])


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
