"""The art in the colours of the scanner (2026-12-22, ``docs/diagnostico/imagem/LOCALIZAR.md``).

The file of the art and the printed puzzle under the scanner do not have the same colours: the print is lighter in the
dark forest, greener and less saturated in the meadows. That difference is as large as the one between two cells of
the same meadow, so comparing raw colours says little about where a piece goes. It is a smooth function of the colour (and
a little of the place), and the pieces already in their place show it: this module measures it.

* :func:`anchors`: the pieces whose place is known: the placed ones, and the loose ones whose picture has a clear place that
  the shape of the placed twin does not contradict (they cover the zones where little is assembled yet).
* :func:`fit`: per zone, the scanner's Lab as a quadratic of the art's Lab plus a quadratic of the place on the board
  (robust least squares, pulled to the fit of the whole board), then how the 9 colour measures of
  :func:`src.imagem.locate.match_measures` still spread at the right cell.
* :func:`as_scanned`: the art with those colours and that spread, what :mod:`src.imagem.localizar` and :mod:`src.imagem.imagerank` compare
  with. Without the file it is the art itself.
* ``python -m src.imagem.cores --project projects/<id> [--medir]``: writes ``projects/<id>/cores.json``. Not automatic: every score kept
  on disk depends on it, and with some hundreds of pieces one more changes nothing. Worth repeating after changing the
  scanner or its settings, or when a zone that had few pieces has many.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import cv2
import numpy as np

from src.imagem.locate import CellArt, body_beta_deg, match_measures, match_render, wrap_deg
from src.projeto.profile import COLOURS_FILE

__all__ = ["MIN_ANCHORS", "VERSAO", "anchors", "renders", "fit", "apply_colours", "as_scanned", "write", "main"]

VERSAO = 1
MIN_ANCHORS = 40             # a zone with fewer pieces takes the fit of the whole board
RIDGE = 0.3                  # pull of the coefficients to zero (whole board) or to those of the whole board (zone), in pieces
SHRINK = 0.10                # share of the diagonal in the covariance of the measures
CLIP_PCT = (2.0, 98.0)       # the measures beyond these percentiles (a few badly cut pieces) do not widen it
BLEND_CELLS = 0.35           # the colours of two zones fade into each other over about this many cells

_CENTRE = np.array([60.0, 0.0, 10.0], np.float32)
_SCALE = np.array([25.0, 15.0, 25.0], np.float32)


def _basis(lab: np.ndarray, at: np.ndarray) -> np.ndarray:
	"""``(n, 15)``: the terms of the fit for Lab colours ``(n, 3)`` at board positions ``(n, 2)`` (down and across, -0.5..0.5)."""
	x = (np.asarray(lab, np.float32) - _CENTRE) / _SCALE
	L, a, b = x.T
	v, u = np.asarray(at, np.float32).T
	return np.stack([np.ones(len(x), np.float32), L, a, b, L * L, a * a, b * b, L * a, L * b, a * b, v, u, v * v, u * u, v * u], 1)


def _solve(X: np.ndarray, d: np.ndarray, prior: np.ndarray) -> np.ndarray:
	"""Robust (Huber) ridge regression of ``d`` on ``X`` pulled to ``prior``."""
	X, w = X.astype(np.float64), np.ones(len(X))
	for _ in range(8):
		G = (X * w[:, None]).T
		W = prior + np.linalg.solve(G @ X + RIDGE * np.eye(X.shape[1]), G @ (d - X @ prior))
		e = np.linalg.norm(d - X @ W, axis=1)
		w = np.minimum(1.0, 1.5 * np.median(e) / np.maximum(e, 1e-6))
	return W


def anchors(project, art) -> list:
	"""``[(piece, (l, c), theta_deg)]`` of the pieces whose place is known (module docstring); needs a cell with art and a zone."""
	from src.imagem import localizar
	from src.desenho.render import initial_theta, registered_theta
	prof, out = project.profile, []
	wrong = {r["piece"] for r in localizar.misplaced(project, art)}
	for pid in sorted(project.pieces):
		p = project.pieces[pid]
		if p.estado != "colocada" or not p.celula or pid in wrong or not art.has_art(*p.celula) or prof.zone_of(*p.celula) is None:
			continue
		sh = project.shape(pid)
		if sh is None or not sh.ok:
			continue
		th = initial_theta(project, pid)
		th = th if th is not None else registered_theta(project, pid)
		if th is not None:
			out.append((pid, tuple(int(v) for v in p.celula), float(th)))
	loose = [pid for pid in sorted(project.pieces) if project.pieces[pid].estado in ("solta", "emparelhada")]
	places, _ = localizar.locate_pieces(project, loose, art)
	return out + [(r["piece"], tuple(r["cell"]), float(r["theta_deg"])) for r in places if r["certa"]]


def _threads() -> ThreadPoolExecutor:
	return ThreadPoolExecutor(max(1, min(8, os.cpu_count() or 1)))


def renders(project, art: CellArt, anc: list) -> list:
	"""Each piece of ``anc`` as the comparison sees it (:func:`src.imagem.locate.match_render`), at the body-aligned rotation nearest
	its own; None without a picture. They do not depend on the colours of the art."""
	def one(a):
		rgba, sh = project.crop_rgba(a[0]), project.shape(a[0])
		if rgba is None:
			return None
		b = body_beta_deg(sh)
		k = int(round(float(wrap_deg(a[2] - b)) / 90.0)) % 4
		return match_render(rgba, sh, b + 90.0 * k, art, project.piece_mm_per_px(a[0]))
	with _threads() as ex:
		return list(ex.map(one, anc))


def _samples(art: CellArt, anc: list, rend: list) -> list:
	"""``[(index, cell, mean Lab of the piece, mean Lab of the art under it)]`` of the pieces with enough art under them."""
	out = []
	for i, (a, r) in enumerate(zip(anc, rend)):
		if r is None:
			continue
		w = art.cell_crop(*a[1])
		m = r["mask"] & np.isfinite(w[..., 0])
		if m.sum() > 50:
			out.append((i, a[1], r["lab"][m].mean(0), w[m].mean(0)))
	return out


def _at(cells, profile) -> np.ndarray:
	c = np.asarray(cells, np.float32).reshape(-1, 2)
	return (c - 0.5) / np.array([profile.rows, profile.cols], np.float32) - 0.5


def _colour_fit(profile, got: list) -> dict:
	"""``{zone or '*': (15, 3) coefficients}`` of scanner - art; '*' = the whole board."""
	z = np.array([profile.zone_of(*g[1]) for g in got], object)
	X = _basis(np.array([g[3] for g in got]), _at([g[1] for g in got], profile))
	d = np.array([g[2] - g[3] for g in got], np.float64)
	out = {"*": _solve(X, d, np.zeros((X.shape[1], 3)))}
	for k in sorted(set(z)):
		if (z == k).sum() >= MIN_ANCHORS:
			out[k] = _solve(X[z == k], d[z == k], out["*"])
	return out


def apply_colours(profile, art: CellArt, coef: dict, spread: Optional[tuple] = None) -> CellArt:
	""":class:`CellArt` with the raster of ``art`` in the colours of ``coef`` (:func:`_colour_fit`), blended between zones."""
	H, W = art.lab.shape[:2]
	zones = [None] + [k for k in coef if k != "*"]
	idx = {k: i for i, k in enumerate(zones)}
	zc = np.array([[idx.get(profile.zone_of(l, c), 0) for c in range(1, profile.cols + 1)] for l in range(1, profile.rows + 1)], np.int32)
	yy, xx = np.arange(H), np.arange(W)
	of = zc[np.minimum((yy + 0.5) / art.cell_px[1], profile.rows - 1).astype(int)][:, np.minimum((xx + 0.5) / art.cell_px[0], profile.cols - 1).astype(int)]
	lab = art.lab.reshape(-1, 3).astype(np.float32)
	at = np.stack(np.meshgrid((yy + 0.5) / H - 0.5, (xx + 0.5) / W - 0.5, indexing="ij"), -1).reshape(-1, 2).astype(np.float32)
	X, out = _basis(lab, at), np.zeros_like(lab)
	for i, k in enumerate(zones):
		w = (of == i).astype(np.float32)
		if not w.any():
			continue
		w = cv2.GaussianBlur(w, (0, 0), BLEND_CELLS * min(art.cell_px), borderType=cv2.BORDER_REPLICATE).reshape(-1)
		q = w > 1e-3
		out[q] += w[q, None] * (lab[q] + X[q] @ coef[k if k is not None else "*"].astype(np.float32))
	return CellArt(lab=out.reshape(H, W, 3), cell_px=art.cell_px, cell_lab_mean=art.cell_lab_mean, pitch_mm=art.pitch_mm,
				   l_shift=art.l_shift, rgb=art.rgb, valid=art.valid, spread=spread)


def _spread(profile, zone_of_row: np.ndarray, D: np.ndarray) -> dict:
	"""``{zone or '*': (median, inverse covariance)}`` of the 9 measures ``D`` of pieces at their own cell."""
	out = {}
	for k in ["*"] + sorted({v for v in zone_of_row if v is not None}):
		A = D if k == "*" else D[zone_of_row == k]
		if k != "*" and len(A) < MIN_ANCHORS:
			continue
		mu = np.median(A, 0)
		A = np.clip(A - mu, *np.percentile(A - mu, CLIP_PCT, axis=0))
		S = np.cov(A.T)
		S = (1 - SHRINK) * S + SHRINK * np.diag(np.diag(S))
		out[k] = (mu, np.linalg.inv(S))
	return out


def fit(project, art: CellArt, anc: list, rend: Optional[list] = None) -> dict:
	"""The document of :data:`src.projeto.profile.COLOURS_FILE` from the pieces ``anc`` (:func:`anchors`; ``rend``: their
	:func:`renders`, when they are already made)."""
	prof = project.profile
	rend = renders(project, art, anc) if rend is None else rend
	got = _samples(art, anc, rend)
	if len(got) < MIN_ANCHORS:
		raise ValueError(f"só {len(got)} peças com lugar conhecido: são precisas {MIN_ANCHORS}")
	coef = _colour_fit(prof, got)
	cal = apply_colours(prof, art, coef)
	cal._padded()

	def one(g):
		l, c = g[1]
		only = np.zeros((prof.rows, prof.cols), bool)
		only[l - 1, c - 1] = True
		return match_measures([rend[g[0]]], cal, cells=only)[1][0, l - 1, c - 1]
	with _threads() as ex:
		D = np.stack(list(ex.map(one, got)))
	ok = np.isfinite(D).all(1)
	z = np.array([prof.zone_of(*g[1]) for g in got], object)
	sp = _spread(prof, z[ok], D[ok])
	r = lambda a, n: np.round(np.asarray(a, float), n).tolist()
	return {"versao": VERSAO, "feito_em": datetime.date.today().isoformat(), "n": {str(k): int((z[ok] == k).sum()) for k in sorted(set(z))},
			"cores": {k: r(v, 5) for k, v in coef.items()},
			"desvios": {k: {"media": r(m, 4), "inv_cov": r(P, 7)} for k, (m, P) in sp.items()}}


def as_scanned(profile, art: Optional[CellArt]) -> Optional[CellArt]:
	"""``art`` in the colours of the scanner (made once per art object), or ``art`` itself when the profile has none."""
	doc = getattr(profile, "art_colours", None)
	if art is None or not doc:
		return art
	if getattr(art, "spread", None) is not None:
		return art
	have = getattr(art, "_scanned", None)
	if have is not None and have[0] is doc:
		return have[1]
	names = list(doc["desvios"])
	idx = {k: i for i, k in enumerate(names)}
	zone = np.array([[idx.get(profile.zone_of(l, c), idx["*"]) for c in range(1, profile.cols + 1)] for l in range(1, profile.rows + 1)])
	spread = (zone, np.array([doc["desvios"][k]["media"] for k in names]), np.array([doc["desvios"][k]["inv_cov"] for k in names]))
	out = apply_colours(profile, art, {k: np.asarray(v, float) for k, v in doc["cores"].items()}, spread)
	art._scanned = (doc, out)
	return out


def write(path: str, doc: dict) -> None:
	"""Write ``doc`` with one row of numbers per line."""
	txt = json.dumps(doc, ensure_ascii=False, indent=1)
	txt = re.sub(r"\[\s+([-\d.e]+(?:,\s+[-\d.e]+)*)\s+\]", lambda m: "[" + re.sub(r"\s+", " ", m.group(1)) + "]", txt)
	with open(path, "w", encoding="utf-8", newline="\n") as f:
		f.write(txt + "\n")


def main(argv=None) -> int:
	"""``python -m src.imagem.cores``: measure the colours and write :data:`src.projeto.profile.COLOURS_FILE` (``--medir``: only print)."""
	from src.imagem import localizar
	from src.desenho.render import REPO
	from src.projeto.state import Project, write_atomic
	ap = argparse.ArgumentParser(description="Mede as cores da arte no scanner a partir das peças com lugar conhecido.")
	ap.add_argument("--project", required=True)
	ap.add_argument("--medir", action="store_true", help="só mede e mostra; não escreve")
	a = ap.parse_args(argv)
	pr = Project.open(a.project)
	art = CellArt.load(pr.profile, REPO)
	anc = anchors(pr, art)
	doc = fit(pr, art, anc)
	print(f"{len(anc)} peças com lugar conhecido: " + ", ".join(f"{k} {n}" for k, n in doc["n"].items()))
	if a.medir:
		return 0
	path = os.path.join(pr.path, COLOURS_FILE)
	write_atomic(path, lambda tmp: write(tmp, doc))
	localizar.clear_cache()
	print(f"escrito {path}")
	return 0


if __name__ == "__main__":
	sys.exit(main())
