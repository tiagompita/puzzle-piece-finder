"""Puzzle profile (``puzzle.json``): everything puzzle-specific lives here, not in code.

A profile describes one physical puzzle: grid, nominal cell, die symmetry, scan
background and dpi, the reference artwork, and the per-modality calibration of the
twin search (privado/plano-m10-m12.md §2.2, §11 of privado/estado-e-plano.md).

Cell convention: ``(l, c)`` with ``l`` = row 1..rows counted from the top and ``c`` =
column 1..cols counted from the left. Directions: ``'N'`` = row 1 side, ``'S'`` = row
``rows``, ``'W'`` = column 1, ``'E'`` = column ``cols``.

:meth:`PuzzleProfile.twin` is the ONLY implementation of the die symmetry in the code
base; nothing else may hard-code a twin formula.

Only :meth:`PuzzleProfile.load` / :meth:`PuzzleProfile.save` do I/O.
"""

from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

__all__ = ["COLOURS_FILE", "PuzzleProfile", "SCHEMA_VERSION", "SYMMETRY_TYPES", "ZONE_MAP_FILE", "without_drawing", "without_fit_neutral",
		   "with_face_switch"]

SCHEMA_VERSION = 1
SYMMETRY_TYPES = ("rot180", "none", "translate")
# The per-cell zone map of a profile (2026-12-11): a file next to ``puzzle.json`` written by :mod:`src.imagem.zonas` from the art
# (the sky is what the art shows, not a band of rows). Kept out of ``puzzle.json`` so the fit cache key (its sha1) does not
# change with it: the zones only gate the rules, they are not part of any cost.
ZONE_MAP_FILE = "zonas.json"
# How the scanner sees the colours of the art (2026-12-22): written by :mod:`src.imagem.cores` from the pieces already in their place,
# next to ``puzzle.json`` for the same reason. Read only by the comparison of pictures.
COLOURS_FILE = "cores.json"
_KEY_ORDER = ("id", "name", "schema_version", "grid", "cell_mm", "symmetry", "background_lab", "dpi", "art",
			  "calibration", "image_zones", "modalities")


# ``calibration.desenho`` (2026-12-03): the drawing rule of the board (``{"face": bool}``, :mod:`src.desenho.face`). Display only:
# it must not reach the fit caches keyed by the sha1 of ``puzzle.json`` (``src.encaixe.fit._profile_sha``), so that key is taken
# on the bytes WITHOUT the block. The block is written as one line, first in ``calibration`` (:func:`with_face_switch`),
# so removing it gives back the very bytes of before.
_DESENHO_LINE = re.compile(rb'\n[ \t]*"desenho"[ \t]*:[ \t]*\{[^{}\n]*\},')
_CALIB_OPEN = re.compile(rb'("calibration"[ \t]*:[ \t]*\{)')


_RANK_KEY = re.compile(rb',\s*"(?:rank_(?:q|estado|blur_px)|twin_(?:tmax|dE_max|dE_ok)|loc_(?:margem|certa|razao|rotacao)|molde_t_abs(?:_1)?|rms_(?:max|slope))"\s*:\s*(?:-?[0-9.eE+-]+|"[^"]*"|null)')


# the symmetry exceptions after the first (2026-12-22): they say which cells have no twin, never a strip, a side or a cost
_EXC_KEY = re.compile(rb',\s*\{\s*"cols"\s*:\s*\[[^\]]*\]\s*,\s*"rows"\s*:\s*\[[^{}]*?\]\s*,\s*"texto"\s*:\s*"[^"]*"\s*\}')


def without_fit_neutral(raw: bytes) -> bytes:
	""":func:`without_drawing` and also without the keys of the image test by rank of ``image_zones`` (``rank_q``,
	``rank_estado``, ``rank_blur_px``; ronda 2026-12-06) and of the twin decision (``twin_tmax``, ``twin_dE_max``,
	``twin_dE_ok``), of the localisation by the picture (``loc_margem``, ``loc_certa``, ``loc_razao``, ``loc_rotacao``), of
	the limits of the mould that act on costs already made (``molde_t_abs``, ``molde_t_abs_1``, ``rms_max``, ``rms_slope``)
	and without the symmetry exceptions after the first (2026-12-22): they decide which hole cards are shown, never a strip
	nor an eroded side (what is kept on disk under this key), so changing them keeps the fit caches (pure; the bytes of before when the keys are written as
	``, "rank_q": …`` inside an entry, as :mod:`src.imagem.imagerank` documents)."""
	return _EXC_KEY.sub(b"", _RANK_KEY.sub(b"", without_drawing(raw)))


def without_drawing(raw: bytes) -> bytes:
	"""The bytes of a ``puzzle.json`` without the ``calibration.desenho`` block (pure). Unchanged when there is none.
	A block in another layout than :func:`with_face_switch` writes is removed by re-serialising (sorted keys): the
	result still has no ``desenho``, only the bytes differ from the file's."""
	if b'"desenho"' not in raw:
		return raw
	out = _DESENHO_LINE.sub(b"", raw, count=1)
	try:
		d = json.loads(raw.decode("utf-8"))
		cal = d.get("calibration") or {}
		cal.pop("desenho", None)
		if b'"desenho"' not in out and json.loads(out.decode("utf-8")) == d:
			return out
		return json.dumps(d, ensure_ascii=False, sort_keys=True).encode("utf-8")
	except (ValueError, UnicodeDecodeError, AttributeError):
		return out


def with_face_switch(raw: bytes, on: bool) -> bytes:
	"""The bytes of a ``puzzle.json`` with ``calibration.desenho.face`` set (pure): the block is removed and, when ``on``,
	written again as the first line of ``calibration`` (``"desenho": {"face": true},``). Off = no block (the default)."""
	base = without_drawing(raw)
	if not on:
		return base
	m = _CALIB_OPEN.search(base)
	if m is None:
		raise ValueError("puzzle.json sem bloco calibration")
	out = base[:m.end()] + b'\n    "desenho": {"face": true},' + base[m.end():]
	d = json.loads(out.decode("utf-8"))
	if (d.get("calibration") or {}).get("desenho") != {"face": True} or without_drawing(out) != base:
		raise ValueError("puzzle.json: o bloco desenho não ficou como esperado")
	return out


def _default_calibration() -> dict:
	return {
		"silhueta_silhueta": {"t95": None, "tmax": None},
		"celula_silhueta": {"t95": None, "tmax": None, "offset_mm": 0.0},
		"chord": {"normal_mm": 1.0, "f_adj_mm": 2.0},
		"margin_min": 1.5,
	}


@dataclass
class PuzzleProfile:
	"""Puzzle profile (schema version 1). See the module docstring for the cell convention.

	Fields mirror ``puzzle.json``: ``grid`` = ``{'cols', 'rows'}``, ``cell_mm`` =
	``{'w', 'h'}``, ``symmetry`` = ``{'type': 'rot180'|'none'|'translate', 'cols': N, 'excecoes': [...]}``
	(``cols`` only for ``translate``; optional ``excecoes`` = known cells where the die is not symmetric,
	``[{'cols': [c, ...], 'rows': [[a, b], ...], 'texto': str}]``, read by
	:func:`src.encaixe.consistency.twin_exception`), ``background_lab`` = ``[L, a, b]`` (CIE Lab,
	L in 0..100), ``dpi`` (scan resolution), ``art`` = ``{'file', 'bbox': [x, y, w, h]}``
	(file relative to the repository root, bbox in art-file pixels; optional
	``registration`` = ``{'matrix': [[a, b, tx], [c, d, ty]], 'units': 'board_mm->art_px', ...}``
	written by :mod:`src.imagem.artreg`, see :meth:`art_matrix`), ``calibration``
	(twin-search thresholds per modality, chord tolerances, minimum margin d2/d1),
	``image_zones`` (per-zone image thresholds: ``{zone: {'rows': [a, b], 'dE_p90': float | None,
	'rotulo': str, 'rank_q': float, 'rank_estado': 'a_testar' | 'calibrada', 'rank_blur_px': float}}`` (the last three
	optional: the image test by rank of :mod:`src.imagem.imagerank`, see :meth:`zone_rank`; also optional ``twin_tmax``,
	``twin_dE_max``, ``twin_dE_ok``: the twin decided by shape and image together, see :meth:`zone_twin`; ``loc_margem``, ``loc_certa``, ``loc_razao``, ``loc_rotacao``: the localisation by the picture, :meth:`zone_locate`; ``molde_t_abs``, ``molde_t_abs_1``: :meth:`zone_mould`), rows 1-based inclusive, non-overlapping; entries that are not dicts, e.g. a
	``'nota'`` string, are documentation; see :meth:`zone_of`), ``modalities`` (documentation only).
	"""

	id: str
	name: str = ""
	grid: dict = field(default_factory=lambda: {"cols": 1, "rows": 1})
	cell_mm: dict = field(default_factory=lambda: {"w": 1.0, "h": 1.0})
	symmetry: dict = field(default_factory=lambda: {"type": "none"})
	background_lab: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
	dpi: float = 300.0
	art: dict = field(default_factory=lambda: {"file": None, "bbox": None})
	calibration: dict = field(default_factory=_default_calibration)
	image_zones: dict = field(default_factory=dict)
	modalities: list = field(default_factory=list)
	schema_version: int = SCHEMA_VERSION
	cell_zones: Optional[list] = field(default=None, repr=False, compare=False)
	art_colours: Optional[dict] = field(default=None, repr=False, compare=False)     # COLOURS_FILE, see src/imagem/cores.py

	def __post_init__(self) -> None:
		t = self.symmetry.get("type")
		if t not in SYMMETRY_TYPES:
			raise ValueError(f"unknown symmetry type {t!r} (expected one of {SYMMETRY_TYPES})")
		if t == "translate" and int(self.symmetry.get("cols", 0)) <= 0:
			raise ValueError("symmetry 'translate' needs a positive 'cols'")
		self._check_symmetry_exceptions()
		if int(self.grid["cols"]) <= 0 or int(self.grid["rows"]) <= 0:
			raise ValueError("grid cols/rows must be positive")
		if int(self.schema_version) != SCHEMA_VERSION:
			raise ValueError(f"unsupported schema_version {self.schema_version} (expected {SCHEMA_VERSION})")
		if float(self.dpi) <= 0:
			raise ValueError("dpi must be positive")
		self._check_zones()

	def _check_symmetry_exceptions(self) -> None:
		"""``symmetry.excecoes`` (optional): a list of ``{'cols': [int, ...], 'rows': [[a, b], ...], 'texto': str}``."""
		exc = self.symmetry.get("excecoes")
		if exc is None:
			return
		if not isinstance(exc, list):
			raise ValueError(f"symmetry.excecoes must be a list, got {type(exc).__name__}")
		for i, e in enumerate(exc):
			if not isinstance(e, dict):
				raise ValueError(f"symmetry.excecoes[{i}] must be an object")
			cols, rows = e.get("cols"), e.get("rows")
			if not isinstance(cols, list) or not cols or any(int(c) != c for c in cols):
				raise ValueError(f"symmetry.excecoes[{i}].cols must be a non-empty list of integers, got {cols!r}")
			if (not isinstance(rows, list) or not rows
					or any(not isinstance(r, list) or len(r) != 2 or int(r[0]) != r[0] or int(r[1]) != r[1] or r[0] > r[1]
						   for r in rows)):
				raise ValueError(f"symmetry.excecoes[{i}].rows must be a list of [first, last], got {rows!r}")

	# ------------------------------------------------------------ image zones (row bands or a per-cell map)
	def zones(self) -> dict:
		"""The zone entries of ``image_zones`` (dict values only; a ``'nota'`` string is skipped)."""
		return {k: v for k, v in (self.image_zones or {}).items() if isinstance(v, dict)}

	def _check_zones(self) -> None:
		spans = []
		for k, v in self.zones().items():
			r = v.get("rows")
			if r is None:
				continue
			if len(r) != 2 or int(r[0]) != r[0] or int(r[1]) != r[1]:
				raise ValueError(f"image_zones[{k!r}].rows must be [first, last] (integers), got {r!r}")
			a, b = int(r[0]), int(r[1])
			if not (1 <= a <= b <= self.rows):
				raise ValueError(f"image_zones[{k!r}].rows {r!r} outside the grid rows 1..{self.rows}")
			for k2, a2, b2 in spans:
				if a <= b2 and a2 <= b:
					raise ValueError(f"image_zones {k2!r} and {k!r} overlap (rows {a2}-{b2} / {a}-{b})")
			spans.append((k, a, b))
		for k, v in self.zones().items():
			for name in ("twin_tmax", "twin_dE_max", "twin_dE_ok", "loc_margem", "loc_certa", "loc_razao", "loc_rotacao", "molde_t_abs", "molde_t_abs_1"):
				x = v.get(name)
				if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or float(x) <= 0):
					raise ValueError(f"image_zones[{k!r}].{name} must be a positive number, got {x!r}")
			if v.get("twin_tmax") is not None and v.get("twin_dE_max") is None and v.get("rank_q") is None:
				raise ValueError(f"image_zones[{k!r}].twin_tmax needs an image limit: twin_dE_max or rank_q")
			if (v.get("twin_dE_ok") or 0.0) > (v.get("twin_dE_max") or float("inf")):
				raise ValueError(f"image_zones[{k!r}].twin_dE_ok must not be above twin_dE_max")
			q = v.get("rank_q")
			if q is None:
				continue
			if isinstance(q, bool) or not isinstance(q, (int, float)) or not (0.0 < float(q) < 1.0):
				raise ValueError(f"image_zones[{k!r}].rank_q must be a number in (0, 1), got {q!r}")
			e = v.get("rank_estado", "a_testar")
			if e not in ("a_testar", "calibrada"):
				raise ValueError(f"image_zones[{k!r}].rank_estado must be 'a_testar' or 'calibrada', got {e!r}")
			b = v.get("rank_blur_px")
			if b is not None and (isinstance(b, bool) or not isinstance(b, (int, float)) or float(b) <= 0):
				raise ValueError(f"image_zones[{k!r}].rank_blur_px must be a positive number or null, got {b!r}")

	def set_cell_zones(self, doc: Optional[dict]) -> None:
		"""Install (or with None remove) a per-cell zone map: ``doc = {'codigos': {code: zone key}, 'linhas': [rows
		strings of cols codes]}`` (the format of :data:`ZONE_MAP_FILE`, written by :mod:`src.imagem.zonas`); a code may map to
		None (no zone). Every zone key must be a zone of ``image_zones``. Raises ``ValueError``."""
		if doc is None:
			self.cell_zones = None
			return
		codes, lines = doc.get("codigos"), doc.get("linhas")
		if not isinstance(codes, dict) or not isinstance(lines, list):
			raise ValueError("zone map needs 'codigos' (object) and 'linhas' (list)")
		zones = self.zones()
		for k, z in codes.items():
			if not isinstance(k, str) or len(k) != 1:
				raise ValueError(f"zone map code {k!r} must be one character")
			if z is not None and z not in zones:
				raise ValueError(f"zone map code {k!r} -> {z!r}: not a zone of image_zones {sorted(zones)}")
		if len(lines) != self.rows or any(not isinstance(t, str) or len(t) != self.cols for t in lines):
			raise ValueError(f"zone map must have {self.rows} lines of {self.cols} codes")
		bad = {ch for t in lines for ch in t} - set(codes)
		if bad:
			raise ValueError(f"zone map has unknown codes {sorted(bad)}")
		self.cell_zones = [[codes[ch] for ch in t] for t in lines]

	def zone_of(self, l: int, c: int) -> Optional[str]:
		"""Zone key of cell ``(l, c)``: from the per-cell map when there is one (:meth:`set_cell_zones`, 2026-12-11: the
		zone is what the art shows at that cell), else the first zone of ``image_zones`` whose ``rows`` contain row ``l``
		(None if no zone has ``rows`` or none contains ``l``)."""
		self._check(l, c)
		if self.cell_zones is not None:
			return self.cell_zones[l - 1][c - 1]
		for k, v in self.zones().items():
			r = v.get("rows")
			if r is not None and int(r[0]) <= l <= int(r[1]):
				return k
		return None

	def zone_rank(self, zone: Optional[str]) -> Optional[dict]:
		"""The image test by rank of ``zone`` (:mod:`src.imagem.imagerank`): ``{'q', 'estado', 'blur_px'}`` when the zone has a
		``rank_q`` (``rank_estado`` defaults to ``'a_testar'``), else None (also for None or an unknown zone)."""
		v = self.zones().get(zone) if zone is not None else None
		if v is None or v.get("rank_q") is None:
			return None
		b = v.get("rank_blur_px")
		return {"q": float(v["rank_q"]), "estado": str(v.get("rank_estado", "a_testar")),
				"blur_px": None if b is None else float(b)}

	def zone_twin(self, zone: Optional[str]) -> Optional[dict]:
		"""The twin decision by shape and image together in ``zone`` (:func:`src.encaixe.twin.find_twin`, 2026-12-22): ``{'tmax'
		(mm), 'dE_max', 'dE_ok'}`` when the zone has a ``twin_tmax``, else None. ``dE_max`` None = the image is judged by
		the rank of the zone (``rank_q``); ``dE_ok`` defaults to ``dE_max``."""
		v = self.zones().get(zone) if zone is not None else None
		if v is None or v.get("twin_tmax") is None:
			return None
		m = v.get("twin_dE_max")
		ok = v.get("twin_dE_ok", m)
		return {"tmax": float(v["twin_tmax"]), "dE_max": None if m is None else float(m), "dE_ok": None if ok is None else float(ok)}

	def zone_locate(self, zone: Optional[str]) -> Optional[dict]:
		"""The margins of the localisation by the picture (:mod:`src.imagem.localizar`, 2026-12-22) for a place in ``zone``:
		``{'margem', 'certa', 'razao', 'rotacao'}`` when the zone has a ``loc_margem``, else None (no piece is located there).
		``razao`` (None = off): how much worse than at its best free cell the picture of a piece may be in a cell of this
		zone before it stops being a candidate there (:func:`src.imagem.localizar.misfits`). ``rotacao`` (None = off): in a place
		of this zone the picture says which way round a piece goes, when the next of the 4 rotations is at least this much
		worse (1 = always; :func:`src.imagem.localizar.picture_theta`)."""
		v = self.zones().get(zone) if zone is not None else None
		if v is None or v.get("loc_margem") is None:
			return None
		return {"margem": float(v["loc_margem"]), "certa": float(v.get("loc_certa") or v["loc_margem"]),
				"razao": None if v.get("loc_razao") is None else float(v["loc_razao"]),
				"rotacao": None if v.get("loc_rotacao") is None else float(v["loc_rotacao"])}

	def zone_mould(self, zone: Optional[str]) -> Optional[dict]:
		"""The absolute limits of the hole mould in ``zone`` when they are not the ones of the whole puzzle
		(:func:`src.encaixe.fit.zone_calib`, 2026-12-22): ``{'t_abs', 't_abs_1'}`` (two or more neighbours / one), None when unset."""
		v = self.zones().get(zone) if zone is not None else None
		if v is None or v.get("molde_t_abs") is None or v.get("loc_razao") is None:
			return None
		return {"t_abs": float(v["molde_t_abs"]), "t_abs_1": float(v.get("molde_t_abs_1") or v["molde_t_abs"])}

	def zone_image_decides(self, zone: Optional[str]) -> bool:
		"""The image decides in ``zone`` as in the sky: a calibrated ``dE_p90``, or a rank test in state ``calibrada``."""
		v = self.zones().get(zone) if zone is not None else None
		if v is None:
			return False
		if v.get("dE_p90") is not None:
			return True
		zr = self.zone_rank(zone)
		return zr is not None and zr["estado"] == "calibrada"

	def has_zone_rows(self) -> bool:
		"""True if this profile has zones: a per-cell map (:meth:`set_cell_zones`) or at least one zone of
		``image_zones`` with ``rows`` (row bands)."""
		return self.cell_zones is not None or any(v.get("rows") is not None for v in self.zones().values())

	def zone_label(self, zone: Optional[str]) -> Optional[str]:
		"""Readable name of a zone (its ``rotulo``, else the key); None for None."""
		if zone is None:
			return None
		v = self.zones().get(zone)
		return str(v.get("rotulo") or zone) if v is not None else str(zone)

	# ------------------------------------------------------------ (de)serialisation
	@classmethod
	def from_dict(cls, d: dict) -> "PuzzleProfile":
		"""Build from a ``puzzle.json`` dict (unknown keys are rejected, ``id`` is required)."""
		d = copy.deepcopy(d)
		extra = set(d) - set(_KEY_ORDER)
		if extra:
			raise ValueError(f"unknown profile keys: {sorted(extra)}")
		if "id" not in d:
			raise ValueError("profile needs an 'id'")
		return cls(**d)

	def to_dict(self) -> dict:
		"""Plain JSON-serialisable dict (key order = ``puzzle.json`` order)."""
		return {k: copy.deepcopy(getattr(self, k)) for k in _KEY_ORDER}

	@classmethod
	def load(cls, path: str) -> "PuzzleProfile":
		"""Read a ``puzzle.json`` (UTF-8) and, when they exist next to it, its per-cell zone map :data:`ZONE_MAP_FILE` and
		the colours of its art in the scanner :data:`COLOURS_FILE`."""
		with open(path, encoding="utf-8") as f:
			prof = cls.from_dict(json.load(f))
		zp = os.path.join(os.path.dirname(os.path.abspath(path)), ZONE_MAP_FILE)
		if os.path.exists(zp):
			with open(zp, encoding="utf-8") as f:
				prof.set_cell_zones(json.load(f))
		cp = os.path.join(os.path.dirname(os.path.abspath(path)), COLOURS_FILE)
		if os.path.exists(cp):
			with open(cp, encoding="utf-8") as f:
				prof.art_colours = json.load(f)
		return prof

	def save(self, path: str) -> None:
		"""Write a ``puzzle.json`` (UTF-8, indented, non-ASCII kept)."""
		with open(path, "w", encoding="utf-8", newline="\n") as f:
			json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
			f.write("\n")

	# ------------------------------------------------------------ grid geometry
	@property
	def cols(self) -> int:
		return int(self.grid["cols"])

	@property
	def rows(self) -> int:
		return int(self.grid["rows"])

	def in_grid(self, l: int, c: int) -> bool:
		"""True if ``(l, c)`` is a cell of the grid (1-based)."""
		return 1 <= l <= self.rows and 1 <= c <= self.cols

	def cell_count(self) -> int:
		return self.rows * self.cols

	def flat_directions(self, l: int, c: int) -> set:
		"""Sides of cell ``(l, c)`` on the puzzle border, a subset of ``{'N', 'E', 'S', 'W'}``."""
		self._check(l, c)
		out = set()
		if l == 1:
			out.add("N")
		if l == self.rows:
			out.add("S")
		if c == 1:
			out.add("W")
		if c == self.cols:
			out.add("E")
		return out

	def n_flat_sides(self, l: int, c: int) -> int:
		return len(self.flat_directions(l, c))

	def is_border(self, l: int, c: int) -> bool:
		return self.n_flat_sides(l, c) > 0

	def is_corner(self, l: int, c: int) -> bool:
		return self.n_flat_sides(l, c) >= 2

	def mm_per_px(self) -> float:
		"""Scan scale from the profile dpi (``25.4 / dpi``)."""
		return 25.4 / float(self.dpi)

	# ------------------------------------------------------------ symmetry (the only implementation)
	def twin(self, l: int, c: int) -> Optional[tuple]:
		"""Twin cell of ``(l, c)`` under the die symmetry, or None if there is none.

		``rot180``: ``(rows + 1 - l, cols + 1 - c)``. ``translate`` (N = ``symmetry['cols']``):
		``(l, c + N)`` if inside the grid, else ``(l, c - N)`` (None if neither is). ``none``: None.
		"""
		self._check(l, c)
		t = self.symmetry["type"]
		if t == "rot180":
			return (self.rows + 1 - l, self.cols + 1 - c)
		if t == "translate":
			n = int(self.symmetry["cols"])
			for cc in (c + n, c - n):
				if self.in_grid(l, cc):
					return (l, cc)
			return None
		return None

	def twin_exception(self, l: int, c: int) -> Optional[str]:
		"""Text of the known exception of the die symmetry covering ``(l, c)`` (``symmetry.excecoes``), or None. The cell
		still has a :meth:`twin`, but the two pieces are cut differently: the shape of one says nothing of the other."""
		for e in self.symmetry.get("excecoes") or []:
			if int(c) in [int(v) for v in e.get("cols", [])] and any(int(a) <= int(l) <= int(b) for a, b in e.get("rows", [])):
				return str(e.get("texto") or "exceção da simetria")
		return None

	def art_matrix(self) -> Optional[np.ndarray]:
		"""2x3 affine board mm -> art-file px (continuous: pixel ``i`` covers ``[i, i+1)``), or None.

		Board mm: cell ``(l, c)`` spans ``[(c-1) w, c w] x [(l-1) h, l h]`` (``w, h`` = ``cell_mm``).
		From ``art['registration']['matrix']`` when present (measured by :mod:`src.imagem.artreg`), else
		derived from ``art['bbox'] = [x, y, bw, bh]`` (the bbox spans the whole grid):
		``x = bbox.x + mm_x * bw / (cols * w)``, ``y = bbox.y + mm_y * bh / (rows * h)``.
		None if the profile has neither.
		"""
		art = self.art or {}
		reg = art.get("registration")
		if reg and reg.get("matrix") is not None:
			M = np.asarray(reg["matrix"], np.float64)
			if M.shape != (2, 3):
				raise ValueError(f"art.registration.matrix must be 2x3, got {M.shape}")
			return M
		bb = art.get("bbox")
		if bb is None:
			return None
		x, y, bw, bh = (float(v) for v in bb)
		sx = bw / (self.cols * float(self.cell_mm["w"]))
		sy = bh / (self.rows * float(self.cell_mm["h"]))
		return np.array([[sx, 0.0, x], [0.0, sy, y]])

	def twin_rotation_deg(self) -> float:
		"""Rotation (deg) that maps a piece onto its twin's pose: 180 for ``rot180``, 0 otherwise."""
		return 180.0 if self.symmetry["type"] == "rot180" else 0.0

	def _check(self, l: int, c: int) -> None:
		if not self.in_grid(l, c):
			raise ValueError(f"cell ({l}, {c}) outside the {self.rows}x{self.cols} grid")
