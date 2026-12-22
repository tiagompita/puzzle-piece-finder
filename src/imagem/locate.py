"""Image side of the twin search: a piece crop against the reference artwork, cell by cell.

Promotion of the E-real-2 prototype (``tools/diagnostico/gemeos/ereal2.py``: ``load_art``,
``cell_tl``, ``render``, ``de_cell``, ``cell_scores``, ``joint_locate``, ``body_center``,
``body_beta``, ``snap``). The algorithm is unchanged; what was hard-coded there (grid,
artwork bbox, twin formula) now comes from :class:`src.projeto.profile.PuzzleProfile`.

What the image is for (docs/diagnostico/gemeos/EREAL2.md §3, §4): a **colour-consistency
test**, not an identity. On uniform sky the right cell is first only 3/20 times; the
image never promotes a shape decision. A pair of loose twins (one textured, one sky)
localises to a band of rows and +/- 1 column (:func:`pair_locate`).

Conventions:
	* cells ``(l, c)`` are 1-based (row from the top, column from the left), as in the profile;
	* rotations follow the complex convention of :mod:`src.leitura.shape` (``z * exp(1j * theta)``
	  with ``z = x + iy``, y down): a positive angle turns **clockwise on screen**;
	* ``theta_deg`` of a piece is the rotation that takes its scan crop to its pose on the board;
	* piece crops are RGBA ``uint8`` in the scan frame (only translated, never rotated);
	  alpha > 0 is the piece;
	* scan Lab is compared to art Lab after subtracting a uniform L* shift (``l_shift``,
	  scanner ~ art + 4.8 L*, docs/diagnostico/gemeos/SECCAO.md §C); a*/b* are not corrected.

Pure module except :func:`load_art_rectified_masked` / :func:`load_art_rectified` /
:meth:`CellArt.load` (read the artwork file).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

__all__ = [
	"CellArt", "rectify_art", "rectified_size", "load_art_rectified", "load_art_rectified_masked", "piece_render", "render_item", "de_cell", "cell_scores", "cell_scores_many", "match_measures", "match_scores_many", "match_render",
	"piece_mean_lab", "locate_group",
	"pair_locate", "body_center_mm", "body_beta_deg", "snap_theta", "wrap_deg", "rotate_dir",
	"CANVAS", "CANVAS_CELLS", "JIT", "ERODE_PX", "L_SHIFT", "MASK_FULL", "MIN_OVERLAP", "MIN_CELL_ART", "MATCH_SD", "MATCH_COLOUR", "MATCH_COLOUR_MAX", "MATCH_GAIN", "MATCH_ERODE", "PRIOR_WEIGHT",
	"REFINE_TOP", "DIRS",
]

# ---------------------------------------------------------------- constants (E-real-2, EREAL2.md §3)
CANVAS = (43, 41)           # (W, H) art px of a crop window for the Alpes art (25 x 23.7 px cells): cell + ~0.36 cell of rim
CANVAS_CELLS = (43 / 25.0, 41 / (1115 / 47.0))   # the same window in cells, for other art resolutions
JIT = 2                     # +/- art px of jitter of the art window
ERODE_PX = 1                # piece mask eroded by 1 art px (~0.76 mm): removes the shadow/background rim
L_SHIFT = 4.8               # L*scan ~ L*art + 4.8 (subtracted from the scan)
MASK_FULL = 0.99            # an art px belongs to the mask if >= 99 % of it is piece
MIN_OVERLAP = 0.6           # a window position counts if >= 60 % of the mask falls inside the art
MIN_CELL_ART = 0.5          # a cell has art if >= 50 % of its px fall inside the art file (else cell_lab_mean NaN)
PRIOR_WEIGHT = 2.0          # locate_group: dE units added per unit fraction of items on cells against the occupancy prior
REFINE_TOP = 20             # locate_group: placements re-scored with the full crops (de_cell)
DIRS = ("N", "E", "S", "W")  # clockwise order; a +90 deg (clockwise) rotation maps N->E->S->W->N


# ---------------------------------------------------------------- small geometry helpers (pure)
def wrap_deg(a):
	"""Angle(s) wrapped to [-180, 180)."""
	return (np.asarray(a, float) + 180.0) % 360.0 - 180.0


def rotate_dir(d: str, rot_deg: int, mirror: bool = False) -> str:
	"""Direction ``d`` in a local frame after an optional E<->W mirror and a clockwise rotation (multiple of 90)."""
	if mirror and d in ("E", "W"):
		d = "W" if d == "E" else "E"
	return DIRS[(DIRS.index(d) + int(round(rot_deg / 90.0))) % 4]


def _rot_rc(r, c, rot_deg: int, mirror: bool = False):
	"""Local (row, col) offset after an optional column mirror and a clockwise rotation (multiple of 90)."""
	r = np.asarray(r)
	c = -np.asarray(c) if mirror else np.asarray(c)
	for _ in range(int(round(rot_deg / 90.0)) % 4):
		r, c = c, -r     # clockwise on screen: N (-1, 0) -> E (0, +1)
	return r, c


def body_center_mm(shape) -> np.ndarray:
	"""Centre of the body of a :class:`src.leitura.shape.Shape` (mean of its 4 corners; area centroid if not ok), mm."""
	if shape.ok and len(shape.corners) == 4:
		return shape.c[shape.corners].mean(0)
	return np.asarray(shape.centroid_mm, float)


def body_beta_deg(shape) -> float:
	"""Rotation (deg, complex convention) that aligns the body sides with the axes, in (-45, 45].

	From the polygon of the 4 corners (prototype ``ereal2.body_beta``); from
	``shape.body_angle_deg`` if the shape is not ok.
	"""
	if shape.ok and len(shape.corners) == 4:
		P = shape.c[shape.corners]
		v = np.roll(P, -1, 0) - P
		a = np.angle(np.sum(np.exp(4j * np.arctan2(v[:, 1], v[:, 0])))) / 4
		return float(-np.degrees(a))
	b = -float(shape.body_angle_deg) % 90.0
	return b - 90.0 if b > 45.0 else b


def snap_theta(shape, theta_deg: float):
	"""Nearest body-aligned rotation to ``theta_deg``: ``(beta + 90 m, m, residual_deg)``, ``m`` in 0..3."""
	b = body_beta_deg(shape)
	m = int(np.round((theta_deg - b) / 90.0)) % 4
	return float(b + 90.0 * m), m, float(wrap_deg(theta_deg - (b + 90.0 * m)))


def _finite_median(a, axis=None):
	"""Median over the finite values (NaN / inf = no art evidence); inf where there is none."""
	b = np.asarray(a, float)
	ok = np.isfinite(b)
	if axis is None:
		return float(np.median(b[ok])) if ok.any() else float("inf")
	srt = np.sort(np.where(ok, b, np.inf), axis=axis)
	n = ok.sum(axis=axis)
	lo = np.take_along_axis(srt, np.expand_dims(np.maximum((n - 1) // 2, 0), axis), axis).squeeze(axis)
	hi = np.take_along_axis(srt, np.expand_dims(np.maximum(n // 2, 0), axis), axis).squeeze(axis)
	return np.where(n > 0, 0.5 * (lo + hi), np.inf)


def _lab(rgb_u8: np.ndarray) -> np.ndarray:
	"""Float Lab (L* 0..100) of an RGB uint8 image."""
	return cv2.cvtColor(np.ascontiguousarray(rgb_u8).astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)


# ---------------------------------------------------------------- art -> cell grid (the single board -> art transform)
def rectified_size(matrix, rows: int, cols: int, cell_mm) -> tuple:
	"""Raster size ``(W, H)`` that keeps the art's native resolution along each grid axis.

	``W = cols * w * |column x of the matrix|`` (art px per board mm along x), same for ``H``;
	for a bbox-derived matrix this is exactly ``(bbox.w, bbox.h)``.
	"""
	M = np.asarray(matrix, np.float64)
	W = int(round(cols * float(cell_mm[0]) * float(np.hypot(M[0, 0], M[1, 0]))))
	H = int(round(rows * float(cell_mm[1]) * float(np.hypot(M[0, 1], M[1, 1]))))
	return max(W, 1), max(H, 1)


def rectify_art(art_rgb: np.ndarray, matrix, rows: int, cols: int, cell_mm, size=None, content_bbox=None, *,
				return_valid: bool = False):
	"""Art image -> raster that covers exactly ``rows x cols`` cells (pure).

	``matrix`` = 2x3 affine board mm -> art px (continuous, pixel ``i`` covers ``[i, i+1)``);
	``cell_mm`` = ``(w, h)``; ``size`` = output ``(W, H)`` (default :func:`rectified_size`).
	Raster pixel ``(u, v)`` samples the art at ``matrix @ ((u + 0.5) kx, (v + 0.5) ky, 1) - 0.5``
	with ``kx = cols w / W``, ``ky = rows h / H`` (bilinear; outside the art: replicated edge).
	A matrix that is an integer translation of a pure per-axis scale whose output size equals
	the scaled grid (the ``bbox`` case) reproduces the plain bbox crop exactly.
	``content_bbox`` = ``[x, y, w, h]`` region of the file that holds the art (the rest is a
	margin): the file is cropped to it first, so grid cells the art does not reach get the
	replicated edge of the art, never the margin colour. ``return_valid``: also return the
	``(H, W)`` bool mask of raster px that fall inside the art (False = no art there: the
	replicated colour is filler, never evidence).
	"""
	M = np.asarray(matrix, np.float64)
	if content_bbox is not None:
		x, y, w, h = (int(v) for v in content_bbox)
		art_rgb = art_rgb[y:y + h, x:x + w]
		M = M.copy()
		M[:, 2] -= (x, y)
	W, H = size if size is not None else rectified_size(M, rows, cols, cell_mm)
	kx, ky = cols * float(cell_mm[0]) / W, rows * float(cell_mm[1]) / H
	# raster index -> board mm: mm = (idx + 0.5) * k ; art index = M @ mm - 0.5
	S = np.array([[kx, 0.0, 0.5 * kx], [0.0, ky, 0.5 * ky], [0.0, 0.0, 1.0]])
	A = M @ S
	A[:, 2] -= 0.5
	if np.allclose(A[:, :2], np.eye(2), atol=1e-9) and np.allclose(A[:, 2], np.round(A[:, 2]), atol=1e-6):
		x0, y0 = int(round(A[0, 2])), int(round(A[1, 2]))
		h, w = art_rgb.shape[:2]
		if 0 <= x0 and 0 <= y0 and x0 + W <= w and y0 + H <= h:
			out = np.ascontiguousarray(art_rgb[y0:y0 + H, x0:x0 + W])
			return (out, np.ones((int(H), int(W)), bool)) if return_valid else out
	out = cv2.warpAffine(np.ascontiguousarray(art_rgb), A, (int(W), int(H)), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
						 borderMode=cv2.BORDER_REPLICATE)
	if not return_valid:
		return out
	ones = np.ones(art_rgb.shape[:2], np.float32)
	v = cv2.warpAffine(ones, A, (int(W), int(H)), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
					   borderMode=cv2.BORDER_CONSTANT, borderValue=0)
	return out, v >= 0.5


def load_art_rectified_masked(profile, repo_root) -> tuple:
	"""``(rgb, valid)``: the art of ``profile`` rectified to the cell grid and the mask of raster px that have art.

	The single entry point for "the art under the board" (:meth:`CellArt.load`,
	:func:`load_art_rectified`, :func:`src.desenho.render._art_rgb`): :func:`rectify_art` with
	``profile.art_matrix()``, the file first cropped to ``art['bbox']`` (its art content,
	without the white margin). Grid px beyond the art (row 47 of the Alpes: the digital file
	stops ~1 row short of the print, docs/diagnostico/arte/ARTREG.md) are ``valid = False``
	(their colour is the replicated edge, filler only). Raises ``ValueError`` / ``FileNotFoundError``.
	"""
	art = profile.art or {}
	if not art.get("file"):
		raise ValueError("profile has no art file")
	path = Path(repo_root) / art["file"]
	if not path.exists():
		raise FileNotFoundError(str(path))
	im = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
	if im is None:
		raise ValueError(f"cannot decode {path}")
	rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
	M = profile.art_matrix()
	cell = (float(profile.cell_mm["w"]), float(profile.cell_mm["h"]))
	if M is None:
		M = np.array([[rgb.shape[1] / (profile.cols * cell[0]), 0.0, 0.0], [0.0, rgb.shape[0] / (profile.rows * cell[1]), 0.0]])
	bb = art.get("bbox")
	if bb is not None:     # the bbox = the art content of the file (prior of the registration and the crop margin)
		x, y, w, h = (int(v) for v in bb)
		if x < 0 or y < 0 or x + w > rgb.shape[1] or y + h > rgb.shape[0]:
			raise ValueError(f"art bbox {bb} outside the {rgb.shape[1]}x{rgb.shape[0]} image")
	return rectify_art(rgb, M, profile.rows, profile.cols, cell, content_bbox=bb, return_valid=True)


def load_art_rectified(profile, repo_root, *, fill=None) -> np.ndarray:
	"""RGB uint8 art rectified to the cell grid (:func:`load_art_rectified_masked`); px without art are
	painted ``fill`` (RGB) if given, else keep the replicated edge of the art."""
	rgb, valid = load_art_rectified_masked(profile, repo_root)
	if fill is not None and not valid.all():
		rgb = rgb.copy()
		rgb[~valid] = np.asarray(fill, np.uint8)
	return rgb


# ---------------------------------------------------------------- the artwork
@dataclass
class CellArt:
	"""Reference artwork rectified to the puzzle grid (profile ``art_matrix``), in Lab, with the cell grid.

	lab: ``(H, W, 3)`` float32 Lab. cell_px: ``(w, h)`` art px per cell (``W / cols``,
	``H / rows``). cell_lab_mean: ``(rows, cols, 3)`` mean Lab per cell. pitch_mm: physical
	``(w, h)`` mm per cell used to bring scan crops to the art scale (default: the profile's
	``cell_mm``). l_shift: L* subtracted from scan crops. rgb: the art crop (uint8, for figures).
	valid: ``(H, W)`` bool, px that have art (None = all). Px without art stay finite in ``lab``
	(replicated filler, so whole-raster filters never see NaN) but are NaN in the padded art used
	by :meth:`cell_crop`, :func:`de_cell` and :func:`cell_scores` (they never count); a cell with
	less than ``MIN_CELL_ART`` of its px valid has ``cell_lab_mean`` NaN (:meth:`has_art` False).
	spread: ``(zone, mu, P)`` for :func:`match_scores_many`: ``zone`` ``(rows, cols)`` int indexes ``mu`` ``(n, 9)`` and
	``P`` ``(n, 9, 9)``, the usual colour difference and the inverse of its covariance (None = :data:`MATCH_SD`).
	"""

	lab: np.ndarray
	cell_px: tuple
	cell_lab_mean: np.ndarray
	pitch_mm: tuple = (1.0, 1.0)
	l_shift: float = L_SHIFT
	rgb: np.ndarray | None = None
	valid: np.ndarray | None = None
	spread: tuple | None = None
	_pad: dict = field(default=None, init=False, repr=False)

	@classmethod
	def from_rgb(cls, rgb: np.ndarray, rows: int, cols: int, *, pitch_mm=(1.0, 1.0), l_shift: float = L_SHIFT,
				 valid=None) -> "CellArt":
		"""Build from an RGB uint8 art crop that covers exactly ``rows x cols`` cells (``valid``: px with art, None = all)."""
		rgb = np.ascontiguousarray(rgb[..., :3]).astype(np.uint8)
		lab = _lab(rgb)
		H, W = lab.shape[:2]
		if valid is not None:
			valid = np.asarray(valid, bool)
			if valid.shape != (H, W):
				raise ValueError(f"valid mask {valid.shape} != art {(H, W)}")
			if valid.all():
				valid = None
		cw, ch = W / float(cols), H / float(rows)
		mean = np.zeros((rows, cols, 3), np.float64)
		for i in range(rows):
			y0, y1 = int(round(i * ch)), max(int(round((i + 1) * ch)), int(round(i * ch)) + 1)
			for j in range(cols):
				x0, x1 = int(round(j * cw)), max(int(round((j + 1) * cw)), int(round(j * cw)) + 1)
				px = lab[y0:y1, x0:x1].reshape(-1, 3)
				if valid is None:
					mean[i, j] = px.mean(0)
					continue
				v = valid[y0:y1, x0:x1].reshape(-1)
				mean[i, j] = px[v].mean(0) if v.mean() >= MIN_CELL_ART else np.nan
		return cls(lab=lab, cell_px=(cw, ch), cell_lab_mean=mean, pitch_mm=(float(pitch_mm[0]), float(pitch_mm[1])),
				   l_shift=float(l_shift), rgb=rgb, valid=valid)

	@classmethod
	def load(cls, profile, repo_root, *, pitch_mm=None, l_shift: float = L_SHIFT) -> "CellArt":
		"""Read ``profile.art['file']`` (relative to ``repo_root``) rectified to the cell grid.

		The art is mapped to a raster that covers exactly ``rows x cols`` cells through
		:meth:`src.projeto.profile.PuzzleProfile.art_matrix` (the measured ``art.registration`` if the
		profile has one, else the ``bbox``; see :func:`load_art_rectified`), so every consumer
		of the cell grid uses the same board -> art transform. EXIF orientation is ignored.
		``pitch_mm`` defaults to ``(profile.cell_mm['w'], profile.cell_mm['h'])``.
		Raises ``FileNotFoundError`` / ``ValueError`` (loader, not a pipeline step).
		"""
		rgb, valid = load_art_rectified_masked(profile, repo_root)
		if pitch_mm is None:
			pitch_mm = (float(profile.cell_mm["w"]), float(profile.cell_mm["h"]))
		return cls.from_rgb(rgb, profile.rows, profile.cols, pitch_mm=pitch_mm, l_shift=l_shift, valid=valid)

	@property
	def rows(self) -> int:
		return int(self.cell_lab_mean.shape[0])

	@property
	def cols(self) -> int:
		return int(self.cell_lab_mean.shape[1])

	@property
	def canvas(self) -> tuple:
		"""Crop window ``(W, H)`` for this art: ``CANVAS_CELLS`` cells (equals ``CANVAS`` for the Alpes art)."""
		return (int(round(self.cell_px[0] * CANVAS_CELLS[0])), int(round(self.cell_px[1] * CANVAS_CELLS[1])))

	def scan_scale(self, mm_per_px: float) -> tuple:
		"""Art px per scan px ``(fx, fy)`` for a scan of ``mm_per_px``."""
		return (self.cell_px[0] * mm_per_px / self.pitch_mm[0], self.cell_px[1] * mm_per_px / self.pitch_mm[1])

	def _padded(self) -> dict:
		if self._pad is None:
			W, H = self.canvas
			pad = int(max(W, H) + 2 * JIT + 4)
			h, w = self.lab.shape[:2]
			labp = np.full((h + 2 * pad, w + 2 * pad, 3), np.nan)
			labp[pad:pad + h, pad:pad + w] = self.lab
			if self.valid is not None:
				labp[pad:pad + h, pad:pad + w][~self.valid] = np.nan     # no art there: never evidence
			V = (~np.isnan(labp[..., 0])).astype(np.float64)
			A0 = np.nan_to_num(labp)
			C = A0[V > 0].mean(0) if V.any() else np.zeros(3)
			self._pad = dict(pad=pad, labp=labp, V=V, AV=[A0[..., ch] * V for ch in range(3)], A2V=(A0 ** 2).sum(-1) * V,
							 Vsum=cv2.integral(V.astype(np.uint8)), Cmean=C,
							 AC=[((A0[..., ch] - C[ch]) * V).astype(np.float32) for ch in range(3)])
		return self._pad

	def has_art(self, l: int, c: int) -> bool:
		"""True if cell ``(l, c)`` has art (>= ``MIN_CELL_ART`` of its px inside the art file)."""
		return bool(np.isfinite(self.cell_lab_mean[int(l) - 1, int(c) - 1]).all())

	def cell_tl(self, l, c, canvas=None):
		"""Top-left corner (padded-art px) of the window ``canvas`` centred on cell ``(l, c)`` (arrays allowed)."""
		W, H = canvas or self.canvas
		pad = self._padded()["pad"]
		return (np.round((np.asarray(c) - 0.5) * self.cell_px[0] - W / 2).astype(int) + pad,
				np.round((np.asarray(l) - 0.5) * self.cell_px[1] - H / 2).astype(int) + pad)

	def cell_crop(self, l: int, c: int, canvas=None) -> np.ndarray:
		"""Lab ``(H, W, 3)`` window centred on cell ``(l, c)``; NaN outside the art."""
		W, H = canvas or self.canvas
		x0, y0 = self.cell_tl(l, c, (W, H))
		return self._padded()["labp"][y0:y0 + H, x0:x0 + W].copy()

	def cell_crop_rgb(self, l: int, c: int, canvas=None, off=(0, 0)) -> np.ndarray:
		"""RGB uint8 window centred on cell ``(l, c)`` shifted by ``off`` (white outside the art); for figures."""
		W, H = canvas or self.canvas
		pad = self._padded()["pad"]
		h, w = self.rgb.shape[:2]
		big = np.full((h + 2 * pad, w + 2 * pad, 3), 255, np.uint8)
		big[pad:pad + h, pad:pad + w] = self.rgb
		x0, y0 = self.cell_tl(l, c, (W, H))
		return big[y0 + off[1]:y0 + off[1] + H, x0 + off[0]:x0 + off[0] + W].copy()


# ---------------------------------------------------------------- piece crops
def _alpha_centroid(alpha: np.ndarray) -> np.ndarray:
	m = cv2.moments((alpha > 0).astype(np.uint8), binaryImage=True)
	if m["m00"] <= 0:
		return np.array([alpha.shape[1] / 2.0, alpha.shape[0] / 2.0])
	return np.array([m["m10"] / m["m00"], m["m01"] / m["m00"]])


def piece_render(rgba: np.ndarray, theta_deg: float, canvas=CANVAS, *, scale=(1.0, 1.0), center_px=None,
				 l_shift: float = L_SHIFT, erode_px: int = ERODE_PX, mirror: bool = False) -> dict:
	"""Piece crop turned to its board pose and reduced to the art scale (prototype ``ereal2.render``).

	The crop is rotated by ``theta_deg`` (complex convention, clockwise on screen) about
	``center_px`` (crop px; default: the alpha centroid — pass the body centre for real
	pieces, see :func:`render_item`), placed at the centre of a ``canvas`` window and
	resampled by ``scale`` = art px per scan px. ``mirror`` flips x before rotating.
	Returns ``{'lab': (H, W, 3) Lab with L* - l_shift, 'mask': (H, W) bool (strict
	interior, eroded erode_px), 'rgb': (H, W, 3) uint8, 'theta_deg'}``.
	"""
	rgba = np.asarray(rgba)
	rgb = np.ascontiguousarray(rgba[..., :3]).astype(np.uint8)
	alpha = rgba[..., 3] if rgba.shape[-1] == 4 else np.full(rgba.shape[:2], 255, np.uint8)
	cb = _alpha_centroid(alpha) if center_px is None else np.asarray(center_px, float).reshape(2)
	W, H = int(canvas[0]), int(canvas[1])
	fx, fy = float(scale[0]), float(scale[1])
	Wc, Hc = max(1, int(round(W / fx))), max(1, int(round(H / fy)))
	t = np.radians(theta_deg)
	R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
	if mirror:
		R = R @ np.diag([-1.0, 1.0])
	off = np.array([Wc / 2.0, Hc / 2.0]) - R @ cb
	A = np.c_[R, off]
	big = cv2.warpAffine(rgb, A, (Wc, Hc), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
	mk = cv2.warpAffine((alpha > 0).astype(np.float32), A, (Wc, Hc), flags=cv2.INTER_LINEAR,
						borderMode=cv2.BORDER_CONSTANT, borderValue=0) >= 0.5
	sm = cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)
	msk = cv2.resize(mk.astype(np.float32), (W, H), interpolation=cv2.INTER_AREA) > MASK_FULL
	if erode_px:
		k = 2 * int(erode_px) + 1
		msk = cv2.erode(msk.astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)
	lab = _lab(sm).astype(np.float64)
	lab[..., 0] -= l_shift
	return dict(lab=lab, mask=msk, rgb=sm, theta_deg=float(theta_deg))


def render_item(rgba: np.ndarray, shape, theta_deg: float, art: CellArt, mm_per_px: float, *, mirror: bool = False,
				erode_px: int = ERODE_PX) -> dict:
	""":func:`piece_render` of a scanned piece at the art scale, rotated about its body centre.

	The body centre (mean of the 4 corners of ``shape``) is mapped into the crop by the
	offset between the shape's area centroid and the alpha centroid, so the crop frame and
	the contour frame need not be the same (only a translation apart). ``shape`` may be None
	(rotation about the alpha centroid).
	"""
	alpha = rgba[..., 3] if rgba.shape[-1] == 4 else np.full(rgba.shape[:2], 255, np.uint8)
	ctr = _alpha_centroid(alpha)
	if shape is not None:
		ctr = ctr + (body_center_mm(shape) - np.asarray(shape.centroid_mm, float)) / float(mm_per_px)
	return piece_render(rgba, theta_deg, art.canvas, scale=art.scan_scale(mm_per_px), center_px=ctr,
						l_shift=art.l_shift, mirror=mirror, erode_px=erode_px)


def de_cell(render: dict, l: int, c: int, art: CellArt, jit: int = JIT) -> dict:
	"""Mean dE (Lab) between a rendered crop and the window of cell ``(l, c)``, minimum over +/- ``jit`` px.

	NCC of L* at the same offset. Art px outside the art do not count (needs >= ``MIN_OVERLAP``
	of the mask inside). ``{'dE': float, 'ncc': float, 'off': (dx, dy)}``; dE = inf if no
	position qualifies or the mask is empty.
	"""
	m = render["mask"]
	S = render["lab"][m]
	H, W = m.shape
	out = dict(dE=float("inf"), ncc=float("nan"), off=(0, 0))
	if len(S) == 0:
		return out
	labp = art._padded()["labp"]
	x0, y0 = art.cell_tl(l, c, (W, H))
	for dy in range(-jit, jit + 1):
		for dx in range(-jit, jit + 1):
			win = labp[y0 + dy:y0 + dy + H, x0 + dx:x0 + dx + W][m]
			ok = ~np.isnan(win[:, 0])
			if ok.sum() < MIN_OVERLAP * len(S):
				continue
			de = float(np.sqrt(((S[ok] - win[ok]) ** 2).sum(1)).mean())
			if de < out["dE"]:
				a, b = S[ok, 0] - S[ok, 0].mean(), win[ok, 0] - win[ok, 0].mean()
				ncc = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9))
				out = dict(dE=de, ncc=ncc, off=(dx, dy))
	return out


# match_scores_many: how much the colours of a piece may differ from the art at its own cell, for an art that was not
# calibrated (src/imagem/cores.py gives the measured spread per zone): standard deviations of the 9 measures of match_measures.
MATCH_SD = (12.0, 14.0, 14.0) + (15.0, 10.0, 10.0) * 2
MATCH_COLOUR = 0.004         # weight of that squared distance (9 when the colours are as expected) against 1 - correlation ...
MATCH_COLOUR_MAX = 1.0       # ... which can never count for more than this (a stained or badly cut piece still has a drawing)
MATCH_GAIN = 5.0             # the score is exp(gain x misfit), so a ratio of two scores is a difference of misfits
MATCH_ERODE = 2              # art px left out along the cut: the rim, its shadow and the paper are not the picture
SCORE_BLOCK = 256            # cell_scores_many: cells whose art windows are held in memory at once


def cell_scores_many(renders: list, art: CellArt, jit: int = JIT, cells: np.ndarray | None = None) -> np.ndarray:
	"""RMS dE of several rendered crops (same canvas) at every cell, each the minimum over +/- ``jit`` px ->
	``(len(renders), rows, cols)``; inf where a position is invalid (< ``MIN_OVERLAP`` of the mask on art), where the
	mask is empty and at the cells left out.

	``cells``: optional ``(rows, cols)`` bool, the only cells wanted (the test by rank needs one zone, a pair the free
	cells). 2026-12-22: the score is expanded, ``sum M |S - A|^2 = sum M|S|^2 - 2 sum M S.A + sum M|A|^2``, and only
	the ``(2 jit + 1)^2`` positions of each wanted cell are evaluated, one matrix product of the art windows by the
	shifted kernels. Before, six correlations ran over the whole art (every px, wanted or not) for each crop: two
	thirds of the twin step. Same values to the rounding of float64 (``tests/test_locate_scores.py``)."""
	out = np.full((len(renders), art.rows, art.cols), np.inf)
	live = [i for i, r in enumerate(renders) if r["mask"].any()]
	sel = np.ones((art.rows, art.cols), bool) if cells is None else np.asarray(cells, bool)
	Ls, Cs = np.nonzero(sel)
	if not live or not len(Ls):
		return out
	H, W = renders[live[0]]["mask"].shape
	union = np.any([renders[i]["mask"] for i in live], axis=0)
	ys, xs = np.nonzero(union.any(1))[0], np.nonzero(union.any(0))[0]
	win = (slice(ys[0], ys[-1] + 1), slice(xs[0], xs[-1] + 1))      # the part of the canvas some mask uses
	h, w = ys[-1] + 1 - ys[0], xs[-1] + 1 - xs[0]
	n = 2 * jit + 1
	ph, pw = h + 2 * jit, w + 2 * jit
	K = np.zeros((4, ph, pw, len(live), n * n))                     # L, a, b of the art and |A|^2
	Kv = np.zeros((ph, pw, len(live), n * n))                       # M|S|^2, for the windows partly outside the art
	t1, n_mask = np.zeros(len(live)), np.zeros(len(live))
	for q, i in enumerate(live):
		M = renders[i]["mask"][win].astype(np.float64)
		S = renders[i]["lab"][win]
		m2 = M * (S ** 2).sum(-1)
		t1[q], n_mask[q] = m2.sum(), M.sum()
		k4 = np.concatenate([np.moveaxis(-2.0 * M[..., None] * S, -1, 0), M[None]])
		for j in range(n * n):
			dy, dx = divmod(j, n)
			K[:, dy:dy + h, dx:dx + w, q, j] = k4
			Kv[dy:dy + h, dx:dx + w, q, j] = m2
	K = K.reshape(4 * ph * pw, -1)
	P = art._padded()
	x0, y0 = art.cell_tl(Ls + 1, Cs + 1, (W, H))
	x0, y0 = x0 + xs[0] - jit, y0 + ys[0] - jit
	view = np.lib.stride_tricks.sliding_window_view
	A = [view(a, (ph, pw)) for a in (*P["AV"], P["A2V"])]
	V = view(P["V"], (ph, pw))
	vi = P["Vsum"]
	full = vi[y0 + ph, x0 + pw] - vi[y0, x0 + pw] - vi[y0 + ph, x0] + vi[y0, x0] == ph * pw
	res = np.empty((len(Ls), len(live)))
	for i in range(0, len(Ls), SCORE_BLOCK):
		yy, xx, f = y0[i:i + SCORE_BLOCK], x0[i:i + SCORE_BLOCK], full[i:i + SCORE_BLOCK]
		B = np.empty((len(yy), 4, ph * pw))
		for ch in range(4):
			B[:, ch] = A[ch][yy, xx].reshape(len(yy), -1)
		num = (B.reshape(len(yy), -1) @ K).reshape(len(yy), len(live), -1)
		den = np.broadcast_to(n_mask[None, :, None], num.shape)
		if f.all():
			num += t1[None, :, None]
		else:
			num[f] += t1[None, :, None]
			v = V[yy[~f], xx[~f]].reshape(int((~f).sum()), -1)
			num[~f] += (v @ Kv.reshape(ph * pw, -1)).reshape(len(v), len(live), -1)
			den = den.copy()
			den[~f] = (v @ K[3 * ph * pw:]).reshape(len(v), len(live), -1)
		sc = np.sqrt(np.maximum(num, 0) / np.maximum(den, 1e-9))
		sc[den < MIN_OVERLAP * n_mask[None, :, None]] = np.inf
		res[i:i + SCORE_BLOCK] = sc.min(-1)
	for q, i in enumerate(live):
		out[i, Ls, Cs] = res[:, q]
	return out


def cell_scores(render: dict, art: CellArt, jit: int = JIT, cells: np.ndarray | None = None) -> np.ndarray:
	"""RMS dE of the crop at every cell, minimum over +/- ``jit`` px -> ``(rows, cols)`` (inf where invalid).

	Used to localise, while the 1-against-1 test uses the mean dE of :func:`de_cell`. ``cells``: only these cells
	(see :func:`cell_scores_many`), the others stay inf.
	"""
	return cell_scores_many([render], art, jit, cells)[0]


def match_measures(renders: list, art: CellArt, jit: int = JIT, cells: np.ndarray | None = None) -> tuple:
	"""How the picture of several rendered crops (same canvas) compares with the art at every cell: ``(r, D)``.

	``r`` ``(len(renders), rows, cols)``: the correlation of the crop and the art inside the mask (the three Lab channels
	together, each around its own mean), at the shift within +/- ``jit`` px where it is highest; NaN where less than
	``MIN_OVERLAP`` of the mask is on the art, with an empty mask and at the cells left out of ``cells``. ``D`` ``(..., 9)``:
	crop minus art of the mean Lab colour (3), of its slope across the window (3) and down it (3), in Lab units per
	window. The correlation says that the drawing is the same whatever the colours; ``D`` says how the colours differ."""
	R = np.full((len(renders), art.rows, art.cols), np.nan)
	D = np.full((len(renders), art.rows, art.cols, 9), np.nan)
	live = [i for i, r in enumerate(renders) if r["mask"].any()]
	sel = np.ones((art.rows, art.cols), bool) if cells is None else np.asarray(cells, bool)
	Ls, Cs = np.nonzero(sel)
	if not live or not len(Ls):
		return R, D
	H, W = renders[live[0]]["mask"].shape
	union = np.any([renders[i]["mask"] for i in live], axis=0)
	ys, xs = np.nonzero(union.any(1))[0], np.nonzero(union.any(0))[0]
	win = (slice(ys[0], ys[-1] + 1), slice(xs[0], xs[-1] + 1))
	h, w = ys[-1] + 1 - ys[0], xs[-1] + 1 - xs[0]
	n, nl = 2 * jit + 1, len(live)
	ph, pw = h + 2 * jit, w + 2 * jit
	# single precision is enough to rank cells, with every channel taken around the mean of the art (no large sums cancel)
	Km = np.zeros((ph, pw, nl, n * n), np.float32)                  # M
	Ks = np.zeros((4, ph, pw, nl, n * n), np.float32)               # M S (3 channels), M |S|^2
	Kx = np.zeros((4, ph, pw, nl), np.float32)                      # M x, M y, M x^2, M y^2 (unshifted: the slopes)
	Kxs = np.zeros((6, ph, pw, nl), np.float32)                     # M x S, M y S
	n_mask = np.zeros(nl, np.float32)
	P = art._padded()
	C = P["Cmean"]
	mid = (slice(jit, jit + h), slice(jit, jit + w))
	gy, gx = np.meshgrid((np.arange(ys[0], ys[-1] + 1) + 0.5) / H - 0.5, (np.arange(xs[0], xs[-1] + 1) + 0.5) / W - 0.5,
						 indexing="ij")
	for q, i in enumerate(live):
		M = renders[i]["mask"][win].astype(np.float32)
		S = (renders[i]["lab"][win] - C).astype(np.float32)
		n_mask[q] = M.sum()
		k4 = np.concatenate([np.moveaxis(M[..., None] * S, -1, 0), (M * (S ** 2).sum(-1))[None]])
		for t, g in enumerate((gx, gy)):
			Kx[(t,) + mid + (q,)] = M * g
			Kx[(2 + t,) + mid + (q,)] = M * g * g
			for ch in range(3):
				Kxs[(3 * t + ch,) + mid + (q,)] = k4[ch] * g
		for j in range(n * n):
			dy, dx = divmod(j, n)
			Km[dy:dy + h, dx:dx + w, q, j] = M
			Ks[:, dy:dy + h, dx:dx + w, q, j] = k4
	Km = Km.reshape(ph * pw, -1)
	Ks = Ks.reshape(4, ph * pw, -1)
	Ksc = Ks[:3].reshape(3 * ph * pw, -1)
	Kx, Kxs = Kx.reshape(4, ph * pw, nl), Kxs.reshape(6, ph * pw, nl)
	s_full, x_full, xs_full = Ks.sum(1), Kx.sum(1), Kxs.sum(1)       # the sums of a window wholly on the art
	x0, y0 = art.cell_tl(Ls + 1, Cs + 1, (W, H))
	x0, y0 = x0 + xs[0] - jit, y0 + ys[0] - jit
	view = np.lib.stride_tricks.sliding_window_view
	A = [view(a, (ph, pw)) for a in P["AC"]]
	V = view(P["V"], (ph, pw))
	vi = P["Vsum"]
	full = vi[y0 + ph, x0 + pw] - vi[y0, x0 + pw] - vi[y0 + ph, x0] + vi[y0, x0] == ph * pw
	nm = np.repeat(n_mask, n * n)
	for i in range(0, len(Ls), SCORE_BLOCK):
		yy, xx, f = y0[i:i + SCORE_BLOCK], x0[i:i + SCORE_BLOCK], full[i:i + SCORE_BLOCK]
		m = len(yy)
		B = np.empty((m, 3, ph * pw), np.float32)
		for ch in range(3):
			B[:, ch] = A[ch][yy, xx].reshape(m, -1)
		den = np.broadcast_to(nm, (m, len(nm)))
		sS = np.broadcast_to(s_full[:, None], (4, m, len(nm)))
		sx = np.broadcast_to(x_full[:, None], (4, m, nl))
		sxs = np.broadcast_to(xs_full[:, None], (6, m, nl))
		if not f.all():
			v = V[yy[~f], xx[~f]].reshape(int((~f).sum()), -1).astype(np.float32)
			den, sS, sx, sxs = den.copy(), sS.copy(), sx.copy(), sxs.copy()
			den[~f] = v @ Km
			for ch in range(4):
				sS[ch][~f] = v @ Ks[ch]
				sx[ch][~f] = v @ Kx[ch]
			for ch in range(6):
				sxs[ch][~f] = v @ Kxs[ch]
		N = np.maximum(den, 1e-6)
		sA = np.stack([B[:, ch] @ Km for ch in range(3)])
		mA, mS = sA / N, sS[:3] / N
		vA = ((B ** 2).sum(1) @ Km) / N - (mA ** 2).sum(0)
		vS = sS[3] / N - (mS ** 2).sum(0)
		cov = (B.reshape(m, -1) @ Ksc) / N - (mA * mS).sum(0)
		r = cov / np.sqrt(np.maximum(vA, 1e-3) * np.maximum(vS, 1e-3))
		r[den < MIN_OVERLAP * nm] = -np.inf
		r = r.reshape(m, nl, -1)
		o = r.argmax(-1)[..., None]
		top = np.take_along_axis(r, o, -1)[..., 0]
		d = np.empty((m, nl, 9))
		for ch in range(3):
			d[..., ch] = np.take_along_axis((mS[ch] - mA[ch]).reshape(m, nl, -1), o, -1)[..., 0]
		# slope of crop - art along x and y: sum w x d - mean x sum w d, over the spread of x; unshifted (2 px change nothing)
		c0 = np.arange(nl) * n * n + jit * n + jit
		w0 = N[:, c0]
		for t in range(2):
			mx = sx[t] / w0
			sxx = np.maximum(sx[2 + t] - mx * sx[t], 1e-6)
			for ch in range(3):
				d[..., 3 + 3 * t + ch] = (sxs[3 * t + ch] - B[:, ch] @ Kx[t] - mx * (sS[ch][:, c0] - sA[ch][:, c0])) / sxx
		bad = ~np.isfinite(top)
		top = np.where(bad, np.nan, top)
		d[bad] = np.nan
		for q, k in enumerate(live):
			R[k, Ls[i:i + SCORE_BLOCK], Cs[i:i + SCORE_BLOCK]] = top[:, q]
			D[k, Ls[i:i + SCORE_BLOCK], Cs[i:i + SCORE_BLOCK]] = d[:, q]
	return R, D


def match_scores_many(renders: list, art: CellArt, jit: int = JIT, cells: np.ndarray | None = None) -> np.ndarray:
	"""How badly the picture of several rendered crops (same canvas, :func:`match_render`) matches the art at every cell ->
	``(len(renders), rows, cols)``; 1 = the same picture, bigger = worse; inf where it cannot be compared and at the cells
	left out of ``cells``.

	``exp(MATCH_GAIN x misfit)``, ``misfit = (1 - r) + MATCH_COLOUR x d2``, bounded (:func:`match_measures`): ``r`` is the *drawing*,
	``d2`` how unusual the difference of colours is (squared Mahalanobis distance of the 9 colour measures to what pieces
	show at their own cell: ``art.spread``, measured per zone by :mod:`src.imagem.cores`; without it, :data:`MATCH_SD`). The colours
	have to be compared after the art was brought to the colours of the scanner (:func:`src.imagem.cores.as_scanned`): the print
	is greener and less saturated than the file. Measured on the 400 placed pieces out of the sky against every free
	cell (2026-12-22, docs/diagnostico/imagem/LOCALIZAR.md)."""
	r, D = match_measures(renders, art, jit, cells)
	out = np.full(r.shape, np.inf)
	ok = np.isfinite(r)
	if not ok.any():
		return out
	if art.spread is None:
		d2 = ((D / np.asarray(MATCH_SD)) ** 2).sum(-1)
	else:
		z, mu, P = art.spread
		y = D - mu[z]
		d2 = np.einsum("...i,...ij,...j->...", y, P[z], y, optimize=True)
	c = MATCH_COLOUR * d2[ok]
	out[ok] = np.exp(MATCH_GAIN * (np.clip(1.0 - r[ok], 0.0, 1.2) + c / (1.0 + c / MATCH_COLOUR_MAX)))      # < 6e4: fits a float16
	return out


def match_render(rgba: np.ndarray, shape, theta_deg: float, art: CellArt, mm_per_px: float) -> dict:
	""":func:`render_item` for :func:`match_scores_many`: without the outer ``MATCH_ERODE`` art px of the piece."""
	return render_item(rgba, shape, theta_deg, art, mm_per_px, erode_px=MATCH_ERODE)


def piece_mean_lab(rgba: np.ndarray, erode_px: int = 1) -> np.ndarray:
	"""Mean Lab (raw scan, no L* shift) of the piece interior, mask eroded by ``erode_px`` scan px."""
	rgba = np.asarray(rgba)
	m = (rgba[..., 3] > 0).astype(np.uint8) if rgba.shape[-1] == 4 else np.ones(rgba.shape[:2], np.uint8)
	if erode_px:
		k = 2 * int(erode_px) + 1
		e = cv2.erode(m, np.ones((k, k), np.uint8))
		m = e if e.any() else m
	lab = _lab(rgba[..., :3].astype(np.uint8))
	return lab[m > 0].reshape(-1, 3).mean(0).astype(np.float64)


# ---------------------------------------------------------------- a group of pieces with known relative cells
def _flat_code(dirs) -> int:
	return sum(1 << DIRS.index(d) for d in dirs)


def locate_group(items, profile, art: CellArt, *, constraints=None, prior=None, topk: int = 5, mirror: bool = False,
				 refine: bool = True, prior_expect: int = 1, mm_per_px: float | None = None) -> list:
	"""Place a group of pieces with known relative cells (an assembled block) on the grid by colour.

	items: dicts ``{'mean_lab': (3,) raw scan Lab, 'rc': (r, c) local cell (r down, c right),
	'rgba': optional crop, 'theta_deg': optional rotation of the crop to the group's local
	frame, 'shape': optional Shape (body centre for the crop), 'n_flat': optional int,
	'flat_dirs': optional set of local directions of its F sides, 'mm_per_px': optional scale of
	the crop (default ``mm_per_px``, default the profile's dpi)}``.

	Every placement = global rotation ``rot`` in {0, 90, 180, 270} (clockwise, local frame
	-> board) x cell ``cell0`` of local ``(0, 0)`` (x the E<->W mirror if ``mirror``).
	Hard rules: every item inside the grid; an item with ``flat_dirs`` goes to a cell whose
	border directions are exactly its rotated F directions; an item with only ``n_flat``
	goes to a cell with that many border sides (``constraints={'use_flat': False}``
	disables both; ``constraints['allowed']``: ``(rows, cols)`` bool, cells an item may
	use). Score = median over items of dE(mean_lab - l_shift, cell mean) + ``PRIOR_WEIGHT``
	x fraction of items on cells where ``prior`` (occupancy map ``(rows, cols)`` in
	{1, 0, -1}) is ``1 - prior_expect`` (``prior_expect=1``: the group is an assembled
	section and should sit on occupied cells; ``0``: loose pieces, on empty cells; -1 =
	unknown costs nothing). With ``refine``, the best ``REFINE_TOP`` placements are
	re-scored with :func:`de_cell` of the items that carry ``rgba`` (median over items).

	Returns up to ``topk`` dicts ``{'cell0', 'rot', 'mirror', 'score', 'margin', 'cells':
	{idx: (l, c)}}`` sorted by score (mirror placements lose ties); ``margin`` =
	score of the next placement / score (inf if score is 0). ``[]`` if nothing fits.
	"""
	if not items:
		return []
	cons = dict(constraints or {})
	use_flat = bool(cons.get("use_flat", True))
	allowed = cons.get("allowed")
	rows, cols = profile.rows, profile.cols
	Lg, Cg = np.mgrid[1:rows + 1, 1:cols + 1]
	fcode = np.zeros((rows, cols), np.int64)
	nfl = np.zeros((rows, cols), np.int64)
	for l in range(1, rows + 1):
		for c in range(1, cols + 1):
			fd = profile.flat_directions(l, c)
			fcode[l - 1, c - 1] = _flat_code(fd)
			nfl[l - 1, c - 1] = len(fd)
	shift = np.array([art.l_shift, 0.0, 0.0])
	E = [np.linalg.norm(art.cell_lab_mean - (np.asarray(it["mean_lab"], float) - shift)[None, None, :], axis=-1)
		 for it in items]
	rc = np.array([it["rc"] for it in items], int)
	cands = []
	for mir in ((False, True) if mirror else (False,)):
		for rot in (0, 90, 180, 270):
			dr, dc = _rot_rc(rc[:, 0], rc[:, 1], rot, mir)
			L = Lg[None] + dr[:, None, None]
			C = Cg[None] + dc[:, None, None]
			valid = np.all((L >= 1) & (L <= rows) & (C >= 1) & (C <= cols), axis=0)
			Li, Ci = np.clip(L, 1, rows) - 1, np.clip(C, 1, cols) - 1
			per = np.stack([E[i][Li[i], Ci[i]] for i in range(len(items))])
			for i, it in enumerate(items):
				if use_flat and it.get("flat_dirs") is not None:
					req = _flat_code(rotate_dir(d, rot, mir) for d in it["flat_dirs"])
					valid &= fcode[Li[i], Ci[i]] == req
				elif use_flat and it.get("n_flat") is not None:
					valid &= nfl[Li[i], Ci[i]] == int(it["n_flat"])
				if allowed is not None:
					valid &= np.asarray(allowed, bool)[Li[i], Ci[i]]
			score = _finite_median(per, axis=0)     # members on cells without art do not count
			if prior is not None:
				pr = np.asarray(prior)
				bad = np.mean(np.stack([pr[Li[i], Ci[i]] == (1 - prior_expect) for i in range(len(items))]), axis=0)
				score = score + PRIOR_WEIGHT * bad
			for o in np.flatnonzero(valid.ravel()):
				cands.append((float(score.flat[o]), mir, rot, int(Lg.flat[o]), int(Cg.flat[o])))
	if not cands:
		return []
	cands.sort(key=lambda t: (t[0], t[1]))

	def cells_of(mir, rot, l0, c0):
		dr, dc = _rot_rc(rc[:, 0], rc[:, 1], rot, mir)
		return {i: (int(l0 + dr[i]), int(c0 + dc[i])) for i in range(len(items))}

	with_img = [i for i, it in enumerate(items) if it.get("rgba") is not None]
	if refine and with_img:
		top = cands[:max(REFINE_TOP, topk + 1)]
		mmpp = float(mm_per_px if mm_per_px is not None else profile.mm_per_px())
		ref, cache = [], {}
		for s0, mir, rot, l0, c0 in top:
			cells = cells_of(mir, rot, l0, c0)
			vals = []
			for i, it in enumerate(items):
				if i not in with_img:
					vals.append(float(E[i][cells[i][0] - 1, cells[i][1] - 1]))
					continue
				key = (i, rot, mir)
				if key not in cache:
					cache[key] = render_item(it["rgba"], it.get("shape"), float(it.get("theta_deg") or 0.0) + rot, art,
											 float(it.get("mm_per_px") or mmpp),
											 mirror=mir)
				vals.append(de_cell(cache[key], cells[i][0], cells[i][1], art)["dE"])
			sc = float(_finite_median(np.asarray(vals, float)))
			if prior is not None:
				pr = np.asarray(prior)
				sc += PRIOR_WEIGHT * float(np.mean([pr[cells[i][0] - 1, cells[i][1] - 1] == (1 - prior_expect) for i in cells]))
			ref.append((sc, mir, rot, l0, c0))
		ref.sort(key=lambda t: (t[0], t[1]))
		cands = ref
	out = []
	for k, (sc, mir, rot, l0, c0) in enumerate(cands[:topk]):
		nxt = cands[k + 1][0] if k + 1 < len(cands) else np.inf
		out.append(dict(cell0=(l0, c0), rot=int(rot), mirror=bool(mir), score=float(sc),
						margin=float(nxt / sc) if sc > 0 else float("inf"), cells=cells_of(mir, rot, l0, c0)))
	return out


# ---------------------------------------------------------------- a pair of loose twins
def _twin_index(profile):
	"""Arrays (rows, cols) of the twin cell (0-based row, col) of every cell; -1 where there is none."""
	Lt = np.full((profile.rows, profile.cols), -1, np.int64)
	Ct = np.full((profile.rows, profile.cols), -1, np.int64)
	for l in range(1, profile.rows + 1):
		for c in range(1, profile.cols + 1):
			t = profile.twin(l, c)
			if t is not None:
				Lt[l - 1, c - 1], Ct[l - 1, c - 1] = t[0] - 1, t[1] - 1
	return Lt, Ct


def _flat_count(profile) -> np.ndarray:
	"""``(rows, cols)`` int: border sides of every cell (``profile.n_flat_sides``)."""
	return np.array([[profile.n_flat_sides(l, c) for c in range(1, profile.cols + 1)] for l in range(1, profile.rows + 1)])


def pair_locate(a: dict, b: dict, profile, art: CellArt, *, topk: int = 3, allowed=None) -> dict:
	"""Joint localisation of two loose twins by the image (prototype ``ereal2.joint_locate``).

	a, b: ``{'rgba', 'shape' (optional, body centre and axis snapping), 'theta_deg' (board
	pose of A; None -> 4 global rotations), 'phi_deg' (from ``free_dist(A, B)``, aligns B to
	A; read from ``b`` or else ``a``), 'n_flat' (optional, else from the shape), 'mm_per_px'
	(scale of the crop, default the profile's dpi)}``. For each
	global rotation, A is rendered at cell X and B (rotation ``theta_A + phi +
	profile.twin_rotation_deg()``) at ``profile.twin(X)``; score(X) = RMS dE(A, X) + RMS
	dE(B, twin(X)), minimum over rotations. Cells are restricted to those with a twin and,
	if A's number of F sides is known, with that many border sides. Only A's ``theta_deg``
	matters (B's pose is derived from it and ``phi``; ``b['theta_deg']`` is ignored).
	``allowed``: optional ``(rows, cols)`` bool array; cells where it is False are never
	proposed (e.g. X or ``twin(X)`` already occupied) and are not counted in ``n_cells_tested``.

	``{'cells': [{'cell', 'score', 'rank', 'rot_deg'}] (top-k, rank 1-based),
	'n_cells_tested', 'score_map': (rows, cols) array}`` or ``{'error': str}``.
	"""
	for name, p in (("a", a), ("b", b)):
		if p.get("rgba") is None:
			return {"error": f"pair_locate: piece {name} has no rgba crop"}
	phi = b.get("phi_deg", a.get("phi_deg"))
	if phi is None:
		return {"error": "pair_locate: phi_deg missing (free_dist of the pair)"}
	ma, mb = (float(p.get("mm_per_px") or profile.mm_per_px()) for p in (a, b))
	sa, sb = a.get("shape"), b.get("shape")

	def snapped(shape, th):
		return snap_theta(shape, th)[0] if shape is not None else float(th)

	if a.get("theta_deg") is not None:
		thetas = [snapped(sa, float(a["theta_deg"]))]
	else:
		base = body_beta_deg(sa) if sa is not None else 0.0
		thetas = [base + 90.0 * g for g in range(4)]
	Lt, Ct = _twin_index(profile)
	has_twin = Lt >= 0
	nF = a.get("n_flat", sa.n_flat if (sa is not None and sa.ok) else None)
	comp = has_twin.copy()
	if allowed is not None:
		al = np.asarray(allowed, bool)
		if al.shape != comp.shape:
			return {"error": f"pair_locate: allowed must be {comp.shape}, got {al.shape}"}
		comp &= al
	if nF is not None:
		comp &= _flat_count(profile) == int(nF)
	# only the cells A may take (and their twins, for B) are scored
	comp_b = np.zeros_like(comp)
	comp_b[Lt[comp], Ct[comp]] = True
	ra = [render_item(a["rgba"], sa, ta, art, ma) for ta in thetas]
	rb = [render_item(b["rgba"], sb, snapped(sb, ta + float(phi) + profile.twin_rotation_deg()), art, mb) for ta in thetas]
	sb_map = cell_scores_many(rb, art, cells=comp_b)
	tot = np.where(has_twin, cell_scores_many(ra, art, cells=comp) + sb_map[:, np.maximum(Lt, 0), np.maximum(Ct, 0)], np.inf)
	best = tot.min(0)
	gbest = tot.argmin(0)
	bc = np.where(comp, best, np.inf)
	order = np.argsort(bc, axis=None)
	cells = []
	for r, o in enumerate(order[:topk], 1):
		if not np.isfinite(bc.flat[o]):
			break
		l, c = divmod(int(o), profile.cols)
		cells.append(dict(cell=(l + 1, c + 1), score=float(bc.flat[o]), rank=r,
						  rot_deg=float(thetas[int(gbest.flat[o])])))
	return dict(cells=cells, n_cells_tested=int(comp.sum()), score_map=bc)
