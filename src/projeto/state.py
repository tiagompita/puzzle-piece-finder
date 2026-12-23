"""Persistent project state (M12 minimum): piece index, board map, append-only log.

A project lives in ``projects/<id>/`` (privado/estado-e-plano.md §10, privado/plano-m10-m12.md §3)::

	project.json          {id, schema_version, created, puzzle, next_ids}
	puzzle.json           copy of the puzzle profile (src/projeto/profile.py)
	log.jsonl             append-only event log; THE source of truth
	board.json            view of the board (== replay(log))
	scans/S0001.json      scan metadata + its pieces (view)
	pieces/S0001.npz      per-scan arrays: contour px, Shape.to_arrays (key prefix ``P0001__``)
	crops/P0001.png       RGBA crop of each piece, in the scan frame (not rotated)
	sections/G0001.json   sections (view); photos/F0001.json photos (map 1/0/-1)
	pairs.json            twin pairs between loose pieces (view)
	fetch.md / fetch.json "go fetch" list written by src.encaixe.query

Every state change is an event ``{t, action, ...}`` appended to the log and applied to
the in-memory model by :func:`apply`, the same function :func:`replay` uses, so
``board == replay(log)`` holds by construction (checked by
:meth:`Project.check_invariants`). Events carry everything replay needs (piece static
metadata, previous cell states for undo), so the JSON views are rebuildable caches.

Cell sources and the doubt policy: a ``ocupada_legado`` cell (full, no silhouette) with
``fonte='foto'`` comes only from the occupancy photo (M14, ~99.6 % per cell) and is *not
confirmed*: it is drawn hatched but counts as empty for every derived query
(:meth:`Board.occupied`: pending twins, holes, neighbours, known positions, missing border).
``fonte='tiago'`` (:meth:`Project.mark_cell_full` / :meth:`Project.mark_cell_empty`, events
``cell_occupied_by_user`` / ``cell_cleared_by_user``) is ground truth from the user: it
counts as occupied (resp. empty) and a later photo never overrides it.

Cell convention: ``(l, c)``, 1-based, row ``l`` from the top. The die symmetry is only
ever obtained from :meth:`src.projeto.profile.PuzzleProfile.twin`. Ids (``S``, ``P``, ``T``,
``G``, ``F`` + 4 digits) are allocated once and never reused.

Model methods of :class:`Project` raise :class:`StateError` on invalid operations
(nothing is logged in that case); the CLIs turn it into a message and exit code 1.
Only :meth:`Project.create`, :meth:`Project.open`, :meth:`Project.save`, the log
append and the npz/crop helpers do I/O.
"""

from __future__ import annotations

import collections
import copy
import datetime as _dt
import hashlib
import json
import os
import shutil
import threading
import time
from dataclasses import dataclass, field, fields
from typing import Optional

import numpy as np

from src.projeto.npz import read_npz
from src.projeto.profile import PuzzleProfile

__all__ = [
	"HOLE_META",
	"SCHEMA_VERSION", "PIECE_STATES", "PAIR_STATES", "SECTION_KINDS", "CELL_STATES", "CELL_SOURCES", "ACTIONS",
	"PHOTO_SOURCE", "USER_SOURCE", "RESEGMENT_FIELDS", "RESCAN_KIND", "RESCAN_FIELDS", "SUSPECT_GRAUS", "POSE_MAX_FRAC",
	"StateError", "Piece", "Pair", "Section", "Photo", "Board", "Model", "apply", "replay", "read_log",
	"Project", "file_sha256", "section_cell", "undone_decisions", "REJECTION_MOTIVES", "ROTATION_STEPS", "rotation_failures",
	"replace_file", "write_atomic", "remove_file", "read_retry", "read_jsonl_cached",
]

SCHEMA_VERSION = 1
REPLACE_RETRIES = 20          # _write_json: attempts of the atomic rename (transient Windows locks by readers/indexers)
REPLACE_WAIT_S = 0.1


def replace_file(tmp: str, fp: str) -> None:
	"""``os.replace(tmp, fp)`` retried on Windows' transient ``PermissionError`` (a reader, indexer or antivirus holds
	``fp`` open without sharing delete: Python's ``open`` and PIL / numpy readers do)."""
	for k in range(REPLACE_RETRIES):
		try:
			os.replace(tmp, fp)
			return
		except PermissionError:
			if k == REPLACE_RETRIES - 1:
				raise
			time.sleep(REPLACE_WAIT_S)


def remove_file(fp: str) -> bool:
	"""Delete a cache file that readers in other threads may hold open (Windows refuses with ``PermissionError``
	while they read): retried like :func:`replace_file`; a missing file is fine. Returns False if it is still there
	(the caller's caches must then tolerate a stale file: they are keyed by mtime / version, DETALHE.md §8)."""
	for k in range(REPLACE_RETRIES):
		try:
			os.remove(fp)
			return True
		except FileNotFoundError:
			return True
		except PermissionError:
			if k == REPLACE_RETRIES - 1:
				return False
			time.sleep(REPLACE_WAIT_S)
	return False


READ_RETRIES = 25            # read_retry: attempts while a file is being swapped by write_atomic (Windows)
READ_WAIT_S = 0.02
CROP_CACHE_BYTES = 128 * 2**20   # Project.crop_rgba: decoded crops kept in memory between queries (LRU)
_SHAPE_SKIP = ("contour_px", "mask")   # per-piece arrays of pieces/<scan>.npz that are not part of the Shape


def read_retry(fn):
	"""``fn()`` retried on ``PermissionError``: on Windows a file that :func:`write_atomic` is replacing is «delete
	pending» for a moment and opening it is refused (seen in the stress test with ``render/placements.json``,
	DETALHE.md §8.2). Up to :data:`READ_RETRIES` × :data:`READ_WAIT_S` (0,5 s), then the error goes up."""
	for k in range(READ_RETRIES):
		try:
			return fn()
		except PermissionError:
			if k == READ_RETRIES - 1:
				raise
			time.sleep(READ_WAIT_S)


_ATOMS = (str, int, float, bool, type(None))


def _copy(v):
	"""``copy.deepcopy`` for the plain data of the log and the JSON views (dicts, lists, tuples and scalars), some six times
	faster: :meth:`Project.save` copies every piece on each write. Anything else goes to ``copy.deepcopy``."""
	t = type(v)
	if t is dict:
		return {k: (x if type(x) in _ATOMS else _copy(x)) for k, x in v.items()}
	if t is list:
		return [x if type(x) in _ATOMS else _copy(x) for x in v]
	if t is tuple:
		return tuple(x if type(x) in _ATOMS else _copy(x) for x in v)
	return v if t in _ATOMS else copy.deepcopy(v)


def write_atomic(fp: str, write) -> None:
	"""Write ``fp`` through a temporary file in the same folder, then :func:`replace_file`: a reader in another
	thread (the board composed outside every lock, DETALHE.md §8) sees the old file or the new one, never half of
	one. ``write(tmp)`` writes the temporary path; it keeps ``fp``'s extension (``np.savez`` and PIL infer the format
	from it) and is unique per process and thread (two threads may write the same file)."""
	import threading
	root, ext = os.path.splitext(fp)
	tmp = f"{root}.{os.getpid()}-{threading.get_ident()}.tmp{ext}"
	os.makedirs(os.path.dirname(fp) or ".", exist_ok=True)
	try:
		write(tmp)
		replace_file(tmp, fp)
	except BaseException:
		try:
			os.remove(tmp)
		except OSError:
			pass
		raise


PIECE_STATES = ("solta", "emparelhada", "posicao_conhecida", "colocada", "em_seccao", "descartada")
PAIR_STATES = ("proposto", "confirmado", "rejeitado")
SECTION_KINDS = ("montado", "blocos", "seccao")
CELL_STATES = ("vazia", "ocupada_legado", "colocada")
CELL_SOURCES = ("log", "foto", "legado_scan", "tiago")
PHOTO_SOURCE = "foto"         # ocupada_legado from the occupancy photo: unconfirmed, counts as empty (doubt policy)
USER_SOURCE = "tiago"         # cell marked full/empty by the user: ground truth, never overridden by a photo
ACTIONS = (
	"scan_added", "piece_added", "placed", "unplaced", "twin_confirmed", "twin_rejected", "hole_confirmed",
	"hole_rejected", "pair_registered", "pair_confirmed", "pair_rejected", "fetch_listed", "section_registered",
	"section_anchored", "section_unanchored", "piece_discarded", "photo_registered", "cell_occupied_by_photo",
	"cell_cleared_by_photo", "position_known", "position_placeable", "same_as", "lote_changed",
	"cell_occupied_by_user", "cell_cleared_by_user", "section_candidates_updated",
	"report", "report_closed", "report_edited", "report_reopened", "report_deleted", "report_restored",
	"piece_resegmented", "suspect_dismissed", "suspect_restored", "pose_set", "pose_cleared", "holes_alta_resumed",
	"rejection_undone", "pair_unrejected", "rejection_noted", "position_cleared", "pair_unconfirmed",
	"same_as_cleared", "piece_undiscarded", "section_dissolved", "group_proposal_declined", "group_proposal_restored",
	"piece_rotated", "piece_rescanned", "scan_removed", "scan_restored", "section_reshaped",
	"scan_measured",
)
REJECTION_MOTIVES = ("forma", "imagem", "nao_sei")   # rejection_noted: «Porquê?» after «Não encaixa» (ESPEC §4.2)
RESEGMENT_FIELDS = ("bbox", "cls", "n_flat", "chords_mm", "area_mm2", "shape_ok", "flags", "mean_lab")  # piece_resegmented
SUSPECT_GRAUS = ("impossivel", "melhor_rotacao", "outro_sitio", "recorte")   # grades of src.encaixe.consistency (suspect_dismissed)
RESCAN_KIND = "substituicao"   # scan kind of a «Digitalizei esta peça de novo» sheet (piece_rescanned, 2026-12-03)
RESCAN_FIELDS = ("scan_id", "index_in_scan", "bbox", "cls", "n_flat", "chords_mm", "area_mm2", "shape_ok", "flags",
				 "mean_lab", "crop_path", "theta_deg", "pose_manual")   # piece_rescanned: antes / depois
ROTATION_STEPS = (90, 180, 270)   # piece_rotated: «Está no lugar certo, mas rodada» (ronda 2026-12-01 tarde, R0038)
POSE_MAX_FRAC = 0.5           # pose_set: |dx| <= POSE_MAX_FRAC * cell width, |dy| <= POSE_MAX_FRAC * cell height
ID_PREFIXES = ("S", "P", "T", "G", "F")
LOOSE_STATES = ("solta", "emparelhada")
_PLACEABLE_FROM = ("solta", "emparelhada", "posicao_conhecida")


class StateError(ValueError):
	"""Invalid operation on the project state (nothing was logged)."""


def _now() -> str:
	return _dt.datetime.now().isoformat(timespec="seconds")


def _cell(v) -> Optional[tuple]:
	return None if v is None else (int(v[0]), int(v[1]))


HOLE_META = ("rank", "custo", "margem", "confianca", "m", "fit_version", "nota",   # hole_confirmed / hole_rejected (M11)
			 "conjunto", "zona", "fonte_viz", "nenhuma",      # + the «Testar encaixes» answers (origin teste, 2026-11-28)
			 "regra",      # the suggestion rule of the hole at decision time (src.encaixe.fit.SUGGESTION_RULES, 2026-11-30)
			 "grupo", "ancora",   # origin grupo (F4b): the group and its anchor «l0,c0,rot» of the refused card
			 "orientacao",   # 2026-12-01 tarde (D): «alternativa» = the user said the 2nd orientation of an ambiguous card
			 "top3",         # 2026-12-03 (C): hole_rejected: the 3 first candidates of the hole (the place pause ends when one is placed elsewhere)
			 "recusa_expirada")   # 2026-12-03 (D): the decision was on the card of an expired rejection
HOLE_ORIGINS = ("buraco", "teste", "grupo")   # teste: «Testar encaixes» (GUI nova); no counter of the suggestions takes it;
                                              # grupo: «Não encaixa» of a group card of the Montar (F4b; piece = a member)
_HOLE_STR = ("confianca", "fit_version", "nota", "conjunto", "zona", "fonte_viz", "regra", "grupo", "ancora", "orientacao")


def _activity_line(ev: dict) -> None:
	"""One ``ppf.evento`` line per event written (type, piece, cell, origin...); silent without :func:`src.projeto.activity.setup`."""
	try:
		from src.projeto import activity
		parts = [ev["action"]]
		for k in ("piece", "pair", "section", "scan"):
			v = ev.get(k)
			if isinstance(v, dict):
				v = v.get("id")
			if v:
				parts.append(str(v))
		if ev.get("cell") is not None:
			parts.append(f"({ev['cell'][0]},{ev['cell'][1]})")
		for k in ("origin", "rank", "confianca", "grau", "motivo", "to", "lote", "fonte"):
			if ev.get(k) not in (None, ""):
				parts.append(f"{'origem' if k == 'origin' else k} {ev[k]}")
		activity.get("evento").info(" ".join(parts))
	except Exception:  # noqa: BLE001 - a log line never fails a write
		pass


def _hole_meta(meta: dict) -> dict:
	"""Only the known fields of a hole proposal (JSON-friendly) for the ``hole_*`` events."""
	out = {}
	for k in HOLE_META:
		if k in meta and meta[k] is not None:
			v = meta[k]
			out[k] = (int(v) if k in ("rank", "m") else bool(v) if k in ("nenhuma", "recusa_expirada")
					  else [str(x) for x in v] if k == "top3"
					  else str(v) if k in _HOLE_STR else float(v))
	return out


def _cell_list(v) -> Optional[list]:
	return None if v is None else [int(v[0]), int(v[1])]


def file_sha256(path: str) -> str:
	"""SHA-256 hex digest of a file."""
	h = hashlib.sha256()
	with open(path, "rb") as f:
		for chunk in iter(lambda: f.read(1 << 20), b""):
			h.update(chunk)
	return h.hexdigest()


# ---------------------------------------------------------------- entities
@dataclass
class Piece:
	"""One scanned piece. ``celula`` = (l, c) when ``colocada`` or ``posicao_conhecida``.

	``theta_deg``: orientation on the board when known. ``flags``: ``touches_frame``,
	``touches_strip``, ``is_cluster``, ``objeto_duplo``. ``chords_mm``: the 4 side chords
	(empty if the shape has no 4 corners). ``bbox``: crop box in scan px (x, y, w, h).
	``shape``: :class:`src.leitura.shape.Shape`, loaded on demand (:meth:`Project.shape`), never
	serialised here. ``pose_manual``: the board pose set by hand (:meth:`Project.set_pose`)
	``{cell, theta_deg, dx_mm, dy_mm, pivot_mm, autor, t, nota}`` (board mm, ``x_board = R(theta)
	(x_scan - pivot) + centre(cell) + (dx, dy)``, theta clockwise on the screen), or None; only on a
	``colocada`` piece, cleared by any new placement / removal / re-segmentation.
	"""

	id: str
	scan_id: str
	index_in_scan: int
	lote: Optional[int] = None
	n_no_lote: Optional[int] = None
	estado: str = "solta"
	celula: Optional[tuple] = None
	theta_deg: Optional[float] = None
	seccao_id: Optional[str] = None
	same_as: Optional[str] = None
	flags: dict = field(default_factory=dict)
	area_mm2: Optional[float] = None
	cls: str = ""
	n_flat: int = 0
	chords_mm: list = field(default_factory=list)
	shape_ok: bool = False
	bbox: Optional[list] = None
	crop_path: Optional[str] = None
	mean_lab: Optional[list] = None
	pose_manual: Optional[dict] = None
	shape: object = field(default=None, repr=False, compare=False)

	def to_dict(self) -> dict:
		"""Serialisable dict (``shape`` left out; ``pose_manual`` only when set, so the ``piece_added``
		events stay readable by a checkout older than the manual pose)."""
		d = {f.name: _copy(getattr(self, f.name)) for f in fields(self) if f.name != "shape"}
		d["celula"] = _cell_list(self.celula)
		if d.get("pose_manual") is None:
			d.pop("pose_manual", None)
		return d

	@classmethod
	def from_dict(cls, d: dict) -> "Piece":
		d = {k: _copy(v) for k, v in d.items() if k != "shape"}
		d["celula"] = _cell(d.get("celula"))
		return cls(**d)

	@property
	def dynamic(self) -> dict:
		"""The part of the piece the log changes (compared by the invariants)."""
		return {"estado": self.estado, "celula": self.celula, "theta_deg": self.theta_deg,
				"seccao_id": self.seccao_id, "same_as": self.same_as, "lote": self.lote, "n_no_lote": self.n_no_lote,
				"pose_manual": self.pose_manual}


@dataclass
class Pair:
	"""Twin pair proposed between two loose pieces (``cells`` = joint top-3 of pair_locate)."""

	id: str
	a: str
	b: str
	d1_mm: Optional[float] = None
	margin: Optional[float] = None
	image: Optional[dict] = None
	cells: list = field(default_factory=list)
	estado: str = "proposto"

	def to_dict(self) -> dict:
		return {f.name: _copy(getattr(self, f.name)) for f in fields(self)}

	@classmethod
	def from_dict(cls, d: dict) -> "Pair":
		return cls(**_copy(d))


_SECTION_OPTIONAL = ("rot_local", "proposta", "fonte", "juntas")   # left out of Section.to_dict when empty (legacy dicts unchanged)


def _default_anchor() -> dict:
	return {"anchored": False, "l0": None, "c0": None, "rot": 0, "mirror": False, "fonte": None,
			"confianca": None, "margin": None}


@dataclass
class Section:
	"""Assembled group with local cell coordinates ``cells_local`` {piece_id: (r, c)}.

	``anchor``: {anchored, l0, c0, rot, mirror, fonte, confianca, margin}; see
	:func:`section_cell` for the local→board mapping. ``candidates``: top-3 of
	``locate_group`` (``cell0``, ``rot``, ``mirror``, ``score``, ``margin``).

	A group the user assembled among loose pieces (F4b, 2026-12-01) also carries ``rot_local`` {piece_id: 0..3} (side
	k of the piece faces the local direction ``DIRS[(k - rot) % 4]``, N E S W, the convention of
	``docs/diagnostico/grupos_soltos/quadrados_17.json`` and of :func:`src.encaixe.fit.theta_for` with sigma +1), ``proposta``
	(the id in ``grupos_propostos.json``) and ``fonte`` (``"tiago"``). The legacy sections have none of the three and
	their dict is the same as before (:meth:`to_dict` leaves out the empty ones).
	"""

	id: str
	scan_id: Optional[str]
	kind: str = "seccao"
	cells_local: dict = field(default_factory=dict)
	anchor: dict = field(default_factory=_default_anchor)
	candidates: list = field(default_factory=list)
	notes: str = ""
	rot_local: dict = field(default_factory=dict)
	proposta: Optional[str] = None
	fonte: Optional[str] = None
	juntas: list = field(default_factory=list)      # 2026-12-17: ids das sugestões «crescer / juntar» aceites (src/encaixe/juntar.py)

	def to_dict(self) -> dict:
		d = {f.name: _copy(getattr(self, f.name)) for f in fields(self)}
		d["cells_local"] = {k: _cell_list(v) for k, v in self.cells_local.items()}
		for k in _SECTION_OPTIONAL:
			if not d.get(k):
				d.pop(k, None)
		return d

	@classmethod
	def from_dict(cls, d: dict) -> "Section":
		d = _copy(d)
		d["cells_local"] = {k: _cell(v) for k, v in d.get("cells_local", {}).items()}
		a = _default_anchor()
		a.update(d.get("anchor") or {})
		d["anchor"] = a
		return cls(**d)


@dataclass
class Photo:
	"""Board photo (M14): ``map`` rows x cols of 1 (full) / 0 (empty) / -1 (uncertain)."""

	id: Optional[str]
	file: Optional[str]
	sha256: Optional[str] = None
	date: Optional[str] = None
	map: list = field(default_factory=list)
	homography: Optional[list] = None
	residual: Optional[dict] = None

	def to_dict(self) -> dict:
		return {f.name: _copy(getattr(self, f.name)) for f in fields(self)}

	@classmethod
	def from_dict(cls, d: dict) -> "Photo":
		return cls(**_copy(d))

	def value(self, l: int, c: int) -> int:
		return int(self.map[l - 1][c - 1])


def _empty_cell() -> dict:
	return {"estado": "vazia", "peca_id": None, "fonte": None, "foto_id": None}


class Board:
	"""Board map: ``rows`` x ``cols`` cells ``{estado, peca_id, fonte, foto_id}``.

	Index with ``board[(l, c)]`` (1-based); the returned dict is the live cell.
	"""

	def __init__(self, rows: int, cols: int, cells: Optional[list] = None):
		self.rows, self.cols = int(rows), int(cols)
		self.cells = cells if cells is not None else [[_empty_cell() for _ in range(self.cols)] for _ in range(self.rows)]

	@classmethod
	def empty(cls, profile: PuzzleProfile) -> "Board":
		return cls(profile.rows, profile.cols)

	def __getitem__(self, lc) -> dict:
		l, c = lc
		if not (1 <= l <= self.rows and 1 <= c <= self.cols):
			raise StateError(f"célula ({l}, {c}) fora da grelha {self.rows}x{self.cols}")
		return self.cells[l - 1][c - 1]

	def set(self, lc, value: dict) -> None:
		cell = self[lc]
		cell.clear()
		cell.update(_empty_cell())
		cell.update(_copy(value))

	def occupied(self, lc) -> bool:
		"""Occupied for the derived queries: ``colocada``, or ``ocupada_legado`` confirmed (not only
		from the photo). A photo-only cell (``fonte='foto'``) counts as empty (doubt policy)."""
		cell = self[lc]
		return cell["estado"] == "colocada" or (cell["estado"] == "ocupada_legado" and cell["fonte"] != PHOTO_SOURCE)

	def unconfirmed(self, lc) -> bool:
		"""Full in the occupancy photo only (``ocupada_legado`` / ``fonte='foto'``): drawn, not trusted."""
		cell = self[lc]
		return cell["estado"] == "ocupada_legado" and cell["fonte"] == PHOTO_SOURCE

	def iter_cells(self):
		"""Yield ``((l, c), cell)`` row by row."""
		for i in range(self.rows):
			for j in range(self.cols):
				yield (i + 1, j + 1), self.cells[i][j]

	def neighbours(self, lc) -> list:
		l, c = lc
		return [(a, b) for a, b in ((l - 1, c), (l + 1, c), (l, c - 1), (l, c + 1))
				if 1 <= a <= self.rows and 1 <= b <= self.cols]

	def n_occupied_neighbours(self, lc) -> int:
		return sum(self.occupied(n) for n in self.neighbours(lc))

	def to_dict(self) -> dict:
		return {"rows": self.rows, "cols": self.cols, "cells": _copy(self.cells)}

	@classmethod
	def from_dict(cls, d: dict) -> "Board":
		return cls(d["rows"], d["cols"], _copy(d["cells"]))

	def __eq__(self, other) -> bool:
		return isinstance(other, Board) and (self.rows, self.cols, self.cells) == (other.rows, other.cols, other.cells)

	def counts(self) -> dict:
		out = {}
		for _, cell in self.iter_cells():
			k = cell["estado"] if cell["estado"] == "vazia" else f"{cell['estado']}/{cell['fonte']}"
			out[k] = out.get(k, 0) + 1
		return out


def section_cell(anchor: dict, rc) -> tuple:
	"""Board cell of local cell ``rc = (r, c)`` under ``anchor``.

	Local (0, 0) maps to ``(l0, c0)``. ``mirror`` negates the local column first; then the
	offset is rotated by ``rot`` degrees clockwise on the board (r down, c right):
	90° maps (dr, dc) to (dc, -dr).
	"""
	dr, dc = int(rc[0]), int(rc[1])
	if anchor.get("mirror"):
		dc = -dc
	k = (int(round(float(anchor.get("rot") or 0) / 90.0)) % 4)
	for _ in range(k):
		dr, dc = dc, -dr
	return (int(anchor["l0"]) + dr, int(anchor["c0"]) + dc)


# ---------------------------------------------------------------- model + event application
class Model:
	"""In-memory state rebuilt from the log (board, pieces, pairs, sections, photos, scans)."""

	def __init__(self, profile: PuzzleProfile):
		self.profile = profile
		self.board = Board.empty(profile)
		self.scans: dict = {}
		self.pieces: dict = {}
		self.pairs: dict = {}
		self.sections: dict = {}
		self.photos: dict = {}            # id -> meta {id, file, sha256, date}
		self.rejections: set = set()       # (piece_id, (l, c) | None, origin)
		self.propostas_recusadas: dict = {}   # proposal id -> [piece ids] («Não tenho / desmanchei», F4b)
		self.falsos_alarmes: dict = {}     # (piece_id, grau) -> {assinatura, cell, nota, t} (suspect_dismissed)
		self.max_ids = {p: 0 for p in ID_PREFIXES}
		self.away: dict = {}               # scan id -> {index_in_scan: piece id} of pieces rescanned to another sheet

	def _seen(self, ident: str) -> None:
		if ident and ident[0] in self.max_ids and ident[1:].isdigit():
			self.max_ids[ident[0]] = max(self.max_ids[ident[0]], int(ident[1:]))

	def pieces_state(self) -> dict:
		return {pid: p.dynamic for pid, p in self.pieces.items()}


def _piece(m: Model, pid: str) -> Piece:
	if pid not in m.pieces:
		raise StateError(f"peça desconhecida {pid}")
	return m.pieces[pid]


def _active_pair(m: Model, pid: str, exclude: Optional[str] = None) -> bool:
	return any(p.estado != "rejeitado" and pid in (p.a, p.b) and p.id != exclude for p in m.pairs.values())


def apply(m: Model, ev: dict) -> None:
	"""Apply one log event to the model (used both live and by :func:`replay`)."""
	a = ev["action"]
	if a == "scan_added":
		m.scans[ev["scan"]["id"]] = _copy(ev["scan"])
		m._seen(ev["scan"]["id"])
	elif a == "piece_added":
		p = Piece.from_dict(ev["piece"])
		if p.id in m.pieces:
			raise StateError(f"id de peça repetido {p.id}")
		m.pieces[p.id] = p
		m._seen(p.id)
	elif a == "placed":
		p = _piece(m, ev["piece"])
		cell = _cell(ev["cell"])
		p.estado, p.celula = "colocada", cell
		p.pose_manual = None     # a new placement: any manual pose belonged to the previous one
		if ev.get("theta_deg") is not None:
			p.theta_deg = float(ev["theta_deg"])
		m.board.set(cell, {"estado": "colocada", "peca_id": p.id, "fonte": ev.get("fonte", "log"), "foto_id": None})
	elif a == "unplaced":
		p = _piece(m, ev["piece"])
		m.board.set(_cell(ev["cell"]), ev["restore"])
		p.estado, p.celula = ev.get("to", "solta"), None
		p.theta_deg = None      # the pose belonged to that placement
		p.pose_manual = None
	elif a == "position_known":
		p = _piece(m, ev["piece"])
		p.estado, p.celula = "posicao_conhecida", _cell(ev["cell"])
		if ev.get("theta_deg") is not None:
			p.theta_deg = float(ev["theta_deg"])
	elif a == "position_cleared":
		p = _piece(m, ev["piece"])
		p.estado, p.celula = ev.get("to", "solta"), None
		p.theta_deg = None      # the pose belonged to that kept-aside position
	elif a == "pair_registered":
		pr = Pair.from_dict(ev["pair"])
		m.pairs[pr.id] = pr
		m._seen(pr.id)
		for pid in (pr.a, pr.b):
			if _piece(m, pid).estado == "solta":
				m.pieces[pid].estado = "emparelhada"
	elif a == "pair_confirmed":
		m.pairs[ev["pair"]].estado = "confirmado"
	elif a == "pair_unconfirmed":
		m.pairs[ev["pair"]].estado = "proposto"
	elif a == "pair_rejected":
		pr = m.pairs[ev["pair"]]
		pr.estado = "rejeitado"
		for pid in (pr.a, pr.b):
			if m.pieces[pid].estado == "emparelhada" and not _active_pair(m, pid):
				m.pieces[pid].estado = "solta"
	elif a in ("twin_rejected", "hole_rejected"):
		m.rejections.add((ev["piece"], _cell(ev.get("cell")), ev.get("origin")))
	elif a == "rejection_undone":
		m.rejections.discard((ev["piece"], _cell(ev.get("cell")), ev.get("origin")))
	elif a == "pair_unrejected":
		pr = m.pairs[ev["pair"]]
		pr.estado = "proposto"
		for pid in (pr.a, pr.b):
			if m.pieces[pid].estado == "solta":
				m.pieces[pid].estado = "emparelhada"
	elif a == "section_registered":
		s = Section.from_dict(ev["section"])
		m.sections[s.id] = s
		m._seen(s.id)
		for pid in s.cells_local:
			p = _piece(m, pid)
			p.seccao_id = s.id
			if p.estado != "colocada":    # F4b: a piece already placed joins the group and keeps its state and cell
				p.estado = "em_seccao"
	elif a == "section_anchored":
		s = m.sections[ev["section"]]
		s.anchor = dict(_default_anchor(), **ev["anchor"])
		for pl in ev["placements"]:
			p = m.pieces[pl["piece"]]
			p.estado, p.celula = "colocada", _cell(pl["cell"])
			p.pose_manual = None
			m.board.set(p.celula, {"estado": "colocada", "peca_id": p.id, "fonte": "legado_scan", "foto_id": None})
	elif a == "section_unanchored":
		s = m.sections[ev["section"]]
		s.anchor = _default_anchor()
		for pl in ev["placements"]:
			p = m.pieces[pl["piece"]]
			m.board.set(_cell(pl["cell"]), pl["restore"])
			p.estado, p.celula = "em_seccao", None
			p.pose_manual = None
	elif a == "section_dissolved":
		# the undo of «Tenho assim» / «Está diferente» (F4b, 2026-12-01): the members get back the state of before
		for pid, to in (ev.get("pecas") or {}).items():
			p = _piece(m, pid)
			p.seccao_id = None
			if to:
				p.estado = to
		m.sections.pop(ev["section"], None)
	elif a == "section_reshaped":
		# 2026-12-17 (src/encaixe/juntar.py): a loose group grew by loose pieces and/or absorbed other loose groups (or the undo of
		# that): the group becomes ``depois``, the groups ``removidas`` go, the ``repostas`` come back, pieces as ``pecas``
		for gid in ev.get("removidas") or ():
			m.sections.pop(gid, None)
		for d in ev.get("repostas") or ():
			s = Section.from_dict(d)
			m.sections[s.id] = s
		s = Section.from_dict(ev["depois"])
		m.sections[s.id] = s
		for pid, v in (ev.get("pecas") or {}).items():
			p = _piece(m, pid)
			p.estado = v["estado"]
			p.seccao_id = v.get("seccao_id")
	elif a == "group_proposal_declined":
		m.propostas_recusadas[ev["proposta"]] = list(ev.get("pecas") or [])
	elif a == "group_proposal_restored":
		m.propostas_recusadas.pop(ev["proposta"], None)
	elif a == "piece_discarded":
		p = _piece(m, ev["piece"])
		p.estado, p.celula = "descartada", None
		p.pose_manual = None
		for key in [k for k in m.falsos_alarmes if k[0] == p.id]:
			del m.falsos_alarmes[key]
	elif a == "piece_undiscarded":
		# the «Desfazer» of «Descartar» (F3, 2026-11-29): the state, cell and false alarms the discard took away
		p = _piece(m, ev["piece"])
		p.estado = ev["to"]
		p.celula = _cell(ev["cell"]) if ev.get("cell") else None
		for fa in ev.get("falsos_alarmes") or []:
			m.falsos_alarmes[(p.id, fa["grau"])] = {k: fa.get(k) for k in ("assinatura", "cell", "nota", "t")}
	elif a == "scan_removed":
		# «Apagar esta importação» (2026-12-15): the sheet's pieces were discarded just before (``piece_discarded``,
		# reason ``importacao_apagada``); the sheet no longer counts as imported (its sha256 can be imported again)
		sc = m.scans.get(ev["scan"])
		if sc is not None:
			sc["removida"] = True
	elif a == "scan_restored":
		sc = m.scans.get(ev["scan"])
		if sc is not None:
			sc.pop("removida", None)
	elif a == "scan_measured":
		# what the import wrote about the sheet (paper colour, scale, counts), measured again (2026-12-23)
		sc = m.scans.get(ev["scan"])
		if sc is not None:
			sc["meta"] = {**(sc.get("meta") or {}), **_copy(ev["meta"])}
	elif a == "suspect_dismissed":
		_piece(m, ev["piece"])
		m.falsos_alarmes[(ev["piece"], ev["grau"])] = {"assinatura": ev["assinatura"], "cell": _cell_list(ev.get("cell")),
													   "nota": ev.get("nota") or "", "t": ev.get("t")}
	elif a == "suspect_restored":
		m.falsos_alarmes.pop((ev["piece"], ev["grau"]), None)
	elif a == "photo_registered":
		m.photos[ev["photo"]["id"]] = _copy(ev["photo"])
		m._seen(ev["photo"]["id"])
	elif a == "cell_occupied_by_photo":
		m.board.set(_cell(ev["cell"]), {"estado": "ocupada_legado", "peca_id": None, "fonte": "foto",
										"foto_id": ev["photo"]})
	elif a == "cell_cleared_by_photo":
		m.board.set(_cell(ev["cell"]), {"estado": "vazia", "peca_id": None, "fonte": "foto", "foto_id": ev["photo"]})
	elif a == "cell_occupied_by_user":
		m.board.set(_cell(ev["cell"]), {"estado": "ocupada_legado", "peca_id": None, "fonte": USER_SOURCE, "foto_id": None})
	elif a == "cell_cleared_by_user":
		m.board.set(_cell(ev["cell"]), {"estado": "vazia", "peca_id": None, "fonte": USER_SOURCE, "foto_id": None})
	elif a == "section_candidates_updated":
		s = m.sections[ev["section"]]
		s.candidates = _copy(ev["candidates"])
		if ev.get("notes") is not None:
			s.notes = ev["notes"]
	elif a == "same_as":
		_piece(m, ev["piece"]).same_as = ev["other"]
	elif a == "same_as_cleared":
		_piece(m, ev["piece"]).same_as = None
	elif a == "piece_resegmented":
		p = _piece(m, ev["piece"])
		for k in RESEGMENT_FIELDS:
			if k in ev:
				setattr(p, k, _copy(ev[k]))
		if ev.get("index_in_scan") is not None:
			p.index_in_scan = int(ev["index_in_scan"])       # always the current one until «Ler de novo esta folha» (2026-12-22)
		p.pose_manual = None     # the pivot and the contour changed: the manual pose no longer applies
	elif a == "pose_set":
		p = _piece(m, ev["piece"])
		p.pose_manual = {"cell": _cell_list(ev["cell"]), "theta_deg": float(ev["theta_deg"]), "dx_mm": float(ev["dx_mm"]),
						 "dy_mm": float(ev["dy_mm"]), "pivot_mm": [float(v) for v in ev["pivot_mm"]],
						 "autor": ev.get("autor") or "manual", "t": ev.get("t"), "nota": ev.get("nota") or ""}
	elif a == "pose_cleared":
		_piece(m, ev["piece"]).pose_manual = None
	elif a == "piece_rescanned":
		# «Digitalizei esta peça de novo» (2026-12-03): the piece's silhouette, crop and scan come from another sheet;
		# id, bag, number, state and cell stay. The undo is another piece_rescanned (``desfaz``) whose ``depois`` is the
		# first one's ``antes``. ``away`` keeps the slot each piece left (the rebuild of a sheet still counts it).
		p = _piece(m, ev["piece"])
		an, de = ev["antes"], ev["depois"]
		for k in RESCAN_FIELDS:
			if k in de:
				setattr(p, k, _copy(de[k]))
		m.away.setdefault(an["scan_id"], {})[int(an["index_in_scan"])] = p.id
		m.away.get(de["scan_id"], {}).pop(int(de["index_in_scan"]), None)
	elif a == "piece_rotated":
		# «Está no lugar certo, mas rodada» (R0038): the same placement with another board pose; the undo is another
		# piece_rotated with ``desfaz`` that puts back ``theta_deg`` (None = the section pose) and the manual pose
		p = _piece(m, ev["piece"])
		p.theta_deg = None if ev.get("theta_deg") is None else float(ev["theta_deg"])
		p.pose_manual = _copy(ev.get("pose_manual"))
	elif a == "lote_changed":
		lote = ev.get("lote")
		sids = set(ev["scan_ids"])
		for sid in sids:
			if sid not in m.scans:
				raise StateError(f"scan desconhecido {sid}")
			m.scans[sid]["lote"] = lote
		nums = ev.get("pieces") or {}
		for p in m.pieces.values():
			if p.scan_id in sids:
				p.lote = lote
				if p.id in nums:
					p.n_no_lote = None if nums[p.id] is None else int(nums[p.id])
	elif a in ("twin_confirmed", "hole_confirmed", "fetch_listed", "position_placeable", "report", "report_closed",
			"report_edited", "report_reopened", "report_deleted", "report_restored", "holes_alta_resumed",
			"rejection_noted"):
		pass  # informative events (metrics / notifications); no state change
	else:
		raise StateError(f"ação desconhecida no log: {a!r}")


_CONFIRM_DECISIONS = ("twin_confirmed", "hole_confirmed")
_REJECT_DECISIONS = ("twin_rejected", "hole_rejected")


def rotation_failures(events: list) -> dict:
	"""«Lugar certo, rotação errada» (ronda 2026-12-01 tarde, C): ``{index of a confirmation: n}`` for the
	``hole_confirmed`` / ``twin_confirmed`` whose placement (same piece and cell, until the next ``unplaced``) got a
	``piece_rotated`` that is still standing (not taken back by a later ``piece_rotated`` with ``desfaz``); ``n`` = the
	standing rotations (>= 1). The confirmation still counts as a hit of the PLACE; this says the rotation was wrong."""
	conf: dict = {}     # (piece, cell) -> [index] of the confirmations of the current placement
	rots: dict = {}     # (piece, cell) -> standing rotations
	out: dict = {}
	for i, ev in enumerate(events):
		a = ev.get("action")
		key = (ev.get("piece"), _cell(ev.get("cell")) if ev.get("cell") is not None else None)
		if a in _CONFIRM_DECISIONS:
			conf.setdefault(key, []).append(i)
		elif a == "unplaced":
			for k in conf.pop(key, []):
				if rots.get(key):
					out[k] = rots[key]
			rots.pop(key, None)
		elif a == "piece_rotated":
			rots[key] = max(0, rots.get(key, 0) + (-1 if ev.get("desfaz") else 1))
	for key, ks in conf.items():
		if rots.get(key):
			for k in ks:
				out[k] = rots[key]
	return out


def undone_decisions(events: list) -> set:
	"""Indices (in ``events``) of the physical decisions that were undone afterwards: they count neither as a hit
	nor as a miss (ESPEC §8.1). A ``twin_confirmed`` / ``hole_confirmed`` of (piece, cell) is undone by a later
	``unplaced`` with ``desfaz: true`` of that piece and cell (the user's «desfazer» of «Encaixa»; a plain
	``unplaced`` is neutral and closes the placement); a ``twin_rejected`` / ``hole_rejected`` by a later
	``rejection_undone`` with the same (piece, cell, origin); a ``pair_rejected`` by a later ``pair_unrejected``; a
	``pair_confirmed`` by a later ``pair_unconfirmed`` with ``desfaz: true`` (the «desfazer» of «Encaixa» of a pair piece,
	F2; without ``desfaz`` it came from «Tirar do lugar», neutral like a plain ``unplaced``); a ``section_anchored`` of
	origin ``grupo`` (the «Encaixa» of a group card, F4b) by a later ``section_unanchored`` with ``desfaz: true``."""
	out = set()
	conf: dict = {}     # (piece, cell) -> [index] of the confirmations of the current placement
	rej: dict = {}      # (piece, cell, origin) -> [index] still standing
	prej: dict = {}     # pair -> [index]
	pconf: dict = {}    # pair -> [index] of its confirmations
	gconf: dict = {}    # section -> [index] of its anchors of origin «grupo» (F4b: a group card of the Montar)
	for i, ev in enumerate(events):
		a = ev.get("action")
		if a == "section_anchored" and (ev.get("anchor") or {}).get("origem") == "grupo":
			gconf.setdefault(ev.get("section"), []).append(i)
		elif a == "section_unanchored":
			ks = gconf.pop(ev.get("section"), [])
			if ev.get("desfaz"):
				out.update(ks)
		elif a in _CONFIRM_DECISIONS:
			conf.setdefault((ev.get("piece"), _cell(ev.get("cell"))), []).append(i)
		elif a == "unplaced":
			ks = conf.pop((ev.get("piece"), _cell(ev.get("cell"))), [])
			if ev.get("desfaz"):
				out.update(ks)
		elif a in _REJECT_DECISIONS:
			rej.setdefault((ev.get("piece"), _cell(ev.get("cell")), ev.get("origin")), []).append(i)
		elif a == "rejection_undone":
			ks = rej.get((ev.get("piece"), _cell(ev.get("cell")), ev.get("origin")))
			if ks:
				out.add(ks.pop())
		elif a == "pair_rejected":
			prej.setdefault(ev.get("pair"), []).append(i)
		elif a == "pair_unrejected":
			ks = prej.get(ev.get("pair"))
			if ks:
				out.add(ks.pop())
		elif a == "pair_confirmed":
			pconf.setdefault(ev.get("pair"), []).append(i)
		elif a == "pair_unconfirmed":
			ks = pconf.get(ev.get("pair"))
			if ks:
				k = ks.pop()
				if ev.get("desfaz"):
					out.add(k)
	return out


def read_log(log_path: str) -> list:
	"""All events of a ``log.jsonl`` (empty list if the file does not exist)."""
	if not os.path.exists(log_path):
		return []
	with open(log_path, encoding="utf-8") as f:
		return [json.loads(line) for line in f if line.strip()]


_JSONL_CACHE = {}
_JSONL_LOCK = threading.Lock()
_JSONL_CHECK = 64             # bytes before the cached offset compared on every incremental read


def read_jsonl_cached(path: str, tolerant_tail: bool = False) -> list:
	"""The records of an append-only JSONL file (``log.jsonl``, ``overrides.jsonl``), parsed once per process
	(2026-12-15, performance audit: the GUI decoded the same files up to nine times in one request).

	The parsed records stay in memory, keyed by the absolute path; a call checks ``os.stat`` and parses only the
	bytes appended since the last call (the last :data:`_JSONL_CHECK` bytes before that offset must be unchanged and
	the file the same inode, otherwise the whole file is parsed again: a rewrite or a truncation). A final line
	without its newline (still being appended by another thread) is returned when it parses but never cached;
	when it does not parse it is skipped with ``tolerant_tail`` and raises otherwise (the behaviour of the plain
	readers). Returns a NEW list whose records are SHARED with the cache and with every other caller: read-only."""
	ap = os.path.abspath(path)
	try:
		st = os.stat(ap)
	except OSError:
		with _JSONL_LOCK:
			_JSONL_CACHE.pop(ap, None)
		return []
	key = (st.st_ino, st.st_size, st.st_mtime_ns)
	with _JSONL_LOCK:
		c = _JSONL_CACHE.get(ap)
	if c is not None and c["key"] == key:
		if c["bad"] and not tolerant_tail:
			raise ValueError(f"{path}: a última linha está incompleta")
		return c["recs"] + c["tail"]
	start, recs = 0, []
	with open(ap, "rb") as f:
		if c is not None and c["key"][0] == st.st_ino and st.st_size > c["off"] > 0:
			n = len(c["check"])
			f.seek(c["off"] - n)
			if f.read(n) == c["check"]:
				start, recs = c["off"], list(c["recs"])
		f.seek(start)
		data = f.read()
	cut = data.rfind(b"\n") + 1
	for line in data[:cut].split(b"\n"):
		line = line.strip()
		if line:
			recs.append(json.loads(line.decode("utf-8")))
	tail, bad = [], False
	rest = data[cut:].strip()
	if rest:
		try:
			tail = [json.loads(rest.decode("utf-8"))]
		except ValueError:
			bad = True
	off = start + cut
	with open(ap, "rb") as f:
		f.seek(max(0, off - _JSONL_CHECK))
		check = f.read(off - max(0, off - _JSONL_CHECK))
	with _JSONL_LOCK:
		_JSONL_CACHE[ap] = {"key": key, "off": off, "check": check, "recs": recs, "tail": tail, "bad": bad}
	if bad and not tolerant_tail:
		raise ValueError(f"{path}: a última linha está incompleta")
	return recs + tail


def _replay_model(events: list, profile: PuzzleProfile) -> Model:
	m = Model(profile)
	for ev in events:
		apply(m, ev)
	return m


def replay(log_path: str, profile: PuzzleProfile):
	"""Rebuild ``(Board, pieces_state)`` from a log; ``pieces_state`` = {id: dynamic dict}."""
	m = _replay_model(read_log(log_path), profile)
	return m.board, m.pieces_state()


# ---------------------------------------------------------------- project
class Project:
	"""A project folder: profile + log-backed model + JSON views (see the module docstring)."""

	def __init__(self, path: str, meta: dict, profile: PuzzleProfile, model: Model):
		self.path = os.path.abspath(path)
		self.meta = meta
		self.profile = profile
		self.model = model
		self.photo_maps: dict = {}        # photo id -> Photo (with map), loaded from photos/
		self._pending_arrays: dict = {}   # scan_id -> {key: array}
		self._shape_cache: dict = {}
		self._shape_gen: dict = {}        # piece id -> times its shape was forgotten (:meth:`forget_shape`)
		self._json_written: dict = {}     # rel path -> (compact JSON, (size, mtime_ns)) last written by _write_json
		self.fit_cache = None             # the src.encaixe.fit._Cache of the running server, for its queries (Gui._fit_cache)
		self._crop_cache = collections.OrderedDict()   # crop path -> ((size, mtime_ns), rgba): crop_rgba, LRU by bytes
		self._crop_bytes = 0
		self._crop_lock = threading.Lock()

	# ------------------------------------------------------------ files
	@property
	def log_path(self) -> str:
		return os.path.join(self.path, "log.jsonl")

	def p(self, *parts) -> str:
		return os.path.join(self.path, *parts)

	@classmethod
	def create(cls, path: str, profile_path: str, project_id: Optional[str] = None) -> "Project":
		"""New project in ``path`` (must not hold a ``project.json``); copies the profile."""
		path = os.path.abspath(path)
		if os.path.exists(os.path.join(path, "project.json")):
			raise StateError(f"já existe um projeto em {path}")
		profile = PuzzleProfile.load(profile_path)
		os.makedirs(path, exist_ok=True)
		dst = os.path.join(path, "puzzle.json")
		if not (os.path.exists(dst) and os.path.samefile(profile_path, dst)):
			shutil.copyfile(profile_path, dst)
		for sub in ("scans", "pieces", "crops", "sections", "photos", "overlays"):
			os.makedirs(os.path.join(path, sub), exist_ok=True)
		meta = {"id": project_id or os.path.basename(path.rstrip("/\\")), "schema_version": SCHEMA_VERSION,
				"created": _now(), "puzzle": "puzzle.json", "next_ids": {k: 1 for k in ID_PREFIXES}}
		pr = cls(path, meta, profile, Model(profile))
		open(pr.log_path, "a", encoding="utf-8").close()
		pr.save()
		return pr

	@classmethod
	def open(cls, path: str) -> "Project":
		"""Open an existing project: profile + replay of ``log.jsonl`` + photo maps."""
		path = os.path.abspath(path)
		mp = os.path.join(path, "project.json")
		if not os.path.exists(mp):
			raise StateError(f"não há project.json em {path}")
		with open(mp, encoding="utf-8") as f:
			meta = json.load(f)
		if int(meta.get("schema_version", 0)) != SCHEMA_VERSION:
			raise StateError(f"schema_version {meta.get('schema_version')} não suportada")
		profile = PuzzleProfile.load(os.path.join(path, meta.get("puzzle", "puzzle.json")))
		model = _replay_model(read_log(os.path.join(path, "log.jsonl")), profile)
		pr = cls(path, meta, profile, model)
		for k, v in model.max_ids.items():
			pr.meta["next_ids"][k] = max(int(pr.meta["next_ids"].get(k, 1)), v + 1)
		for fid in model.photos:
			fp = pr.p("photos", f"{fid}.json")
			if os.path.exists(fp):
				with open(fp, encoding="utf-8") as f:
					pr.photo_maps[fid] = Photo.from_dict(json.load(f))
		return pr

	@classmethod
	def open_or_create(cls, path: str, profile_path: str) -> "Project":
		if os.path.exists(os.path.join(path, "project.json")):
			return cls.open(path)
		return cls.create(path, profile_path)

	def _write_json(self, rel: str, obj) -> None:
		"""Write a JSON view (indent 1) atomically, skipping it when the content is the one this object last wrote and
		the file on disk is still that one (same size and mtime): :meth:`save` rewrote ~144 files per write, almost all
		unchanged (≈ 0,6 s of the «Encaixa» POST; 2026-11-15, P0b A1). The comparison uses the compact C-encoder JSON
		of ``obj``: the same structure gives the same indented file, so the bytes on disk are as before."""
		fp = self.p(rel)
		fprint = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), check_circular=False)
		prev = self._json_written.get(rel)
		if prev is not None and prev[0] == fprint:
			try:
				st = os.stat(fp)
				if (st.st_size, st.st_mtime_ns) == prev[1]:
					return
			except OSError:
				pass

		def write(tmp):
			with open(tmp, "w", encoding="utf-8", newline="\n") as f:
				json.dump(obj, f, ensure_ascii=False, indent=1)
				f.write("\n")
		write_atomic(fp, write)
		try:
			st = os.stat(fp)
			self._json_written[rel] = (fprint, (st.st_size, st.st_mtime_ns))
		except OSError:
			self._json_written.pop(rel, None)

	def save(self) -> None:
		"""Write the JSON views and pending per-scan arrays (the log is already on disk)."""
		self._write_json("project.json", self.meta)
		self._write_json("board.json", self.model.board.to_dict())
		by_scan = {}
		for p in self.model.pieces.values():
			by_scan.setdefault(p.scan_id, []).append(p)
		for sid, scan in self.model.scans.items():
			pcs = [p.to_dict() for p in by_scan.get(sid, [])]
			self._write_json(os.path.join("scans", f"{sid}.json"), dict(scan, pieces=pcs))
		for gid, s in self.model.sections.items():
			self._write_json(os.path.join("sections", f"{gid}.json"), s.to_dict())
		self._write_json("pairs.json", {pid: pr.to_dict() for pid, pr in self.model.pairs.items()})
		for fid, ph in self.photo_maps.items():
			self._write_json(os.path.join("photos", f"{fid}.json"), ph.to_dict())
		for sid, arrs in list(self._pending_arrays.items()):
			fp = self.p("pieces", f"{sid}.npz")
			os.makedirs(os.path.dirname(fp), exist_ok=True)
			old = {}
			if os.path.exists(fp):
				with np.load(fp, allow_pickle=False) as z:
					old = {k: z[k] for k in z.files}
			old.update(arrs)
			write_atomic(fp, lambda tmp: np.savez_compressed(tmp, **old))
			del self._pending_arrays[sid]

	# ------------------------------------------------------------ ids + log
	def _new_id(self, prefix: str) -> str:
		n = int(self.meta["next_ids"].get(prefix, 1))
		self.meta["next_ids"][prefix] = n + 1
		return f"{prefix}{n:04d}"

	def _emit(self, action: str, **data) -> dict:
		if action not in ACTIONS:
			raise StateError(f"ação desconhecida {action!r}")
		ev = {"t": _now(), "action": action, **data}
		ev = json.loads(json.dumps(ev, ensure_ascii=False))  # normalise (tuples -> lists), as replay sees it
		apply(self.model, ev)
		with open(self.log_path, "a", encoding="utf-8", newline="\n") as f:
			f.write(json.dumps(ev, ensure_ascii=False) + "\n")
		_activity_line(ev)
		return ev

	def log_event(self, action: str, **data) -> dict:
		"""Append an informative event (e.g. ``twin_confirmed``); state events use the operations."""
		return self._emit(action, **data)

	def events(self) -> list:
		"""Every event of the log, in order (:func:`read_jsonl_cached`: parsed once, then only what was appended;
		the dicts are shared, read-only)."""
		return read_jsonl_cached(self.log_path)

	# ------------------------------------------------------------ accessors
	@property
	def board(self) -> Board:
		return self.model.board

	@property
	def pieces(self) -> dict:
		return self.model.pieces

	@property
	def pairs(self) -> dict:
		return self.model.pairs

	@property
	def sections(self) -> dict:
		return self.model.sections

	@property
	def falsos_alarmes(self) -> dict:
		"""Suspects marked as false alarms: ``{(piece_id, grau): {assinatura, cell, nota, t}}`` (live dict of the
		model; :meth:`dismiss_suspect` / :meth:`restore_suspect` change it, :func:`src.encaixe.consistency.evaluate` reads it)."""
		return self.model.falsos_alarmes

	def piece(self, pid: str) -> Piece:
		return _piece(self.model, pid)

	def _check_cell(self, cell) -> tuple:
		cell = _cell(cell)
		if not self.profile.in_grid(*cell):
			raise StateError(f"célula {cell} fora da grelha {self.profile.rows}x{self.profile.cols}")
		return cell

	def shape(self, pid: str):
		"""The piece's :class:`src.leitura.shape.Shape` (from ``pieces/<scan>.npz``), or None."""
		if pid in self._shape_cache:
			return self._shape_cache[pid]
		from src.leitura.shape import Shape
		gen = self._shape_gen.get(pid, 0)
		p = self.piece(pid)
		arrs = self._pending_arrays.get(p.scan_id)
		pre = f"{pid}__"
		if arrs and any(k.startswith(pre) for k in arrs):
			d = {k[len(pre):]: v for k, v in arrs.items() if k.startswith(pre)}
			sh = Shape.from_arrays({k: v for k, v in d.items() if k not in _SHAPE_SKIP}) if "c" in d else None
			if self._shape_gen.get(pid, 0) == gen:      # not forgotten while we read (a re-segmentation in another thread)
				self._shape_cache[pid] = sh
			return sh
		fp = self.p("pieces", f"{p.scan_id}.npz")
		if not os.path.exists(fp):
			if self._shape_gen.get(pid, 0) == gen:
				self._shape_cache[pid] = None
			return None
		# the whole sheet in one pass (2026-11-15, part 1a of the performance phase): opening the zip per piece cost
		# ≈ 4 ms × 1223 pieces at the first hole ranking; per sheet the same shapes in ≈ 1/3 of the time. The
		# generations are read BEFORE opening the file: a piece forgotten meanwhile (re-segmented in another thread)
		# is not stored back, the same rule as before for the one piece asked.
		gens = {q.id: self._shape_gen.get(q.id, 0) for q in list(self.model.pieces.values()) if q.scan_id == p.scan_id}
		gens[pid] = gen

		def rd():
			def mine(k):
				q, _, name = k.partition("__")
				return bool(name) and name not in _SHAPE_SKIP and q in gens
			out = {}
			for k, v in read_npz(fp, mine).items():
				q, _, name = k.partition("__")
				out.setdefault(q, {})[name] = v
			return out
		sheet = read_retry(rd)
		pend = arrs or {}
		sh = None
		for q, d in sheet.items():
			if q != pid and (q in self._shape_cache or any(k.startswith(f"{q}__") for k in pend)):
				continue                                  # already cached / newer arrays waiting to be saved
			s = Shape.from_arrays(d) if "c" in d else None
			if q == pid:
				sh = s
			if self._shape_gen.get(q, 0) == gens[q]:
				self._shape_cache[q] = s
		if pid not in sheet and self._shape_gen.get(pid, 0) == gen:
			self._shape_cache[pid] = None
		return sh

	def forget_shape(self, pid: str) -> None:
		"""Drop the cached shape of ``pid`` (its arrays changed on disk). A :meth:`shape` that was reading the old
		arrays in another thread meanwhile does not store them back (the generation moved on)."""
		self._shape_gen[pid] = self._shape_gen.get(pid, 0) + 1
		self._shape_cache.pop(pid, None)

	def contour_px(self, pid: str):
		p = self.piece(pid)
		key = f"{pid}__contour_px"
		arrs = self._pending_arrays.get(p.scan_id) or {}
		if key in arrs:
			return arrs[key]
		fp = self.p("pieces", f"{p.scan_id}.npz")
		if os.path.exists(fp):
			return read_retry(lambda: read_npz(fp, lambda k: k == key).get(key))
		return None

	def contours_px(self, scan_id: str) -> dict:
		"""``{piece id: contour_px}`` of every piece of ``scan_id`` in one read of ``pieces/<scan>.npz`` (the same arrays
		as :meth:`contour_px`, which opens the file again for each piece)."""
		out, suf = {}, "__contour_px"
		fp = self.p("pieces", f"{scan_id}.npz")
		if os.path.exists(fp):
			out = read_retry(lambda: {k[:-len(suf)]: v for k, v in read_npz(fp, lambda k: k.endswith(suf)).items()})
		out.update({k[:-len(suf)]: v for k, v in (self._pending_arrays.get(scan_id) or {}).items() if k.endswith(suf)})
		return out

	def scan_mm_per_px(self, sid: str) -> float:
		"""mm per px of a scan: the scale measured when it was read (``meta.mm_per_px``), else its own dpi, else the
		profile's. A project mixes resolutions (300 and 600 dpi), so nothing that looks at a crop may take the scale of
		the profile (2026-12-22: the image tests did, and never recognised a piece of the 600 dpi sheets)."""
		s = self.model.scans.get(sid) or {}
		v = (s.get("meta") or {}).get("mm_per_px")
		return float(v) if v else 25.4 / float(s.get("dpi") or self.profile.dpi)

	def piece_mm_per_px(self, pid: str) -> float:
		"""mm per px of the crop and the contour of a piece (:meth:`scan_mm_per_px` of its scan)."""
		return self.scan_mm_per_px(self.piece(pid).scan_id)

	def crop_rgba(self, pid: str):
		"""RGBA crop as ``(h, w, 4)`` uint8 array, or None."""
		p = self.piece(pid)
		if not p.crop_path:
			return None
		fp = self.p(p.crop_path)
		try:
			st = os.stat(fp)
		except OSError:
			return None
		key = (st.st_size, st.st_mtime_ns)
		# decoded crops kept between queries (2026-11-15, P0b A2: each re-query re-read ~500 PNGs, ≈ 1 s), keyed by
		# the file's size and mtime (a corrected or re-segmented crop is a new file); a copy is returned
		with self._crop_lock:
			e = self._crop_cache.get(fp)
			if e is not None and e[0] == key:
				self._crop_cache.move_to_end(fp)
				return e[1].copy()
		from PIL import Image

		def rd():
			with Image.open(fp) as im:
				return np.asarray(im.convert("RGBA")).copy()
		a = read_retry(rd)
		if a is not None and a.nbytes <= CROP_CACHE_BYTES:
			with self._crop_lock:
				old = self._crop_cache.pop(fp, None)
				if old is not None:
					self._crop_bytes -= old[1].nbytes
				self._crop_cache[fp] = (key, a.copy())
				self._crop_bytes += a.nbytes
				while self._crop_bytes > CROP_CACHE_BYTES and self._crop_cache:
					_, (_, v) = self._crop_cache.popitem(last=False)
					self._crop_bytes -= v.nbytes
		return a

	def last_photo(self) -> Optional[Photo]:
		if not self.model.photos:
			return None
		fid = max(self.model.photos)
		return self.photo_maps.get(fid)

	# ------------------------------------------------------------ operations
	def add_scan(self, path: Optional[str], dpi: float = 300, lote: Optional[int] = None, kind: str = "soltas",
				 meta: Optional[dict] = None, unique: bool = False) -> str:
		"""Register a scan (``lote`` = numbered bag); returns the scan id.

		``unique``: a file whose sha256 is already registered (:meth:`scan_by_sha256`) raises :class:`StateError`
		and logs nothing (the idempotent import of :func:`src.leitura.ingest.commit_sheet`; the default keeps the old
		behaviour for the legacy tools and the tests that add the same file twice)."""
		rel, sha = path, None
		if path and os.path.exists(path):
			sha = file_sha256(path)
			if unique:
				old = self.scan_by_sha256(sha)
				if old is not None:
					raise StateError(f"folha já importada como {old} (lote {self.model.scans[old].get('lote')})")
		sid = self._new_id("S")
		if path and os.path.exists(path):
			repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
			ap = os.path.abspath(path)
			rel = os.path.relpath(ap, repo).replace("\\", "/") if ap.lower().startswith(repo.lower()) else ap
		scan = {"id": sid, "file": rel, "sha256": sha, "dpi": float(dpi), "lote": lote, "kind": kind,
				"date": _now(), "meta": meta or {}}
		self._emit("scan_added", scan=scan)
		return sid

	def measure_scan(self, scan_id: str, meta: dict, **info) -> Optional[dict]:
		"""Correct what ``scan.meta`` says of a sheet: the keys of ``meta`` replace the stored ones (event ``scan_measured``
		with ``antes`` = the values replaced); None, and nothing logged, when they already say the same. 2026-12-23: the
		paper colour of a sheet read again with «Ler de novo» stayed the one of the first, bad reading. A new action: an old
		checkout no longer reads a log that has it (same price as ``scan_removed``)."""
		sc = self.model.scans.get(scan_id)
		if sc is None:
			raise StateError(f"folha desconhecida {scan_id}")
		old = sc.get("meta") or {}
		meta = json.loads(json.dumps(meta, ensure_ascii=False))
		if all(k in old and old[k] == v for k, v in meta.items()):
			return None
		return self._emit("scan_measured", scan=scan_id, meta=meta, antes={k: old[k] for k in meta if k in old}, **info)

	def scan_by_sha256(self, sha: Optional[str]) -> Optional[str]:
		"""Id of the first registered scan whose file has this sha256 (None if none / ``sha`` empty). A sheet removed by
		:meth:`remove_scans` does not count (the same file can be imported again)."""
		if not sha:
			return None
		for sid, scan in sorted(self.model.scans.items()):
			if scan.get("sha256") == sha and not scan.get("removida"):
				return sid
		return None

	def add_piece(self, scan_id: str, piece_dict: dict) -> str:
		"""Add a loose piece of ``scan_id``; returns the piece id.

		``piece_dict``: ``Piece`` fields (``index_in_scan`` required; ``lote`` defaults to
		the scan's) plus optional arrays ``shape`` (Shape), ``contour`` (px), ``mask``
		(uint8) kept in ``pieces/<scan>.npz``.
		"""
		if scan_id not in self.model.scans:
			raise StateError(f"scan desconhecido {scan_id}")
		pid = self._new_id("P")
		d = {k: v for k, v in piece_dict.items() if k not in ("shape", "contour", "mask")}
		d.setdefault("lote", self.model.scans[scan_id].get("lote"))
		shape = piece_dict.get("shape")
		if shape is not None:
			d.setdefault("cls", shape.cls)
			d.setdefault("n_flat", int(shape.n_flat))
			d.setdefault("chords_mm", [round(x, 3) for x in shape.lens])
			d.setdefault("area_mm2", round(float(shape.area_mm2), 2))
			d.setdefault("shape_ok", bool(shape.ok))
		d.update(id=pid, scan_id=scan_id, estado="solta", celula=None, seccao_id=None, same_as=None)
		piece = Piece.from_dict(d)
		arrs = self._pending_arrays.setdefault(scan_id, {})
		if shape is not None:
			for k, v in shape.to_arrays().items():
				arrs[f"{pid}__{k}"] = v
			self._shape_cache[pid] = shape
		if piece_dict.get("contour") is not None:
			arrs[f"{pid}__contour_px"] = np.asarray(piece_dict["contour"]).reshape(-1, 2).astype(np.int32)
		if piece_dict.get("mask") is not None:
			arrs[f"{pid}__mask"] = np.asarray(piece_dict["mask"], np.uint8)
		self._emit("piece_added", piece=piece.to_dict())
		return pid

	def set_lote(self, scan_ids, lote: Optional[int], *, renumber: bool = True, numbers: Optional[dict] = None) -> dict:
		"""Move whole scans (sheets) to bag ``lote``; logs ``lote_changed`` and returns the event.

		With ``renumber`` the pieces get continuous numbers in the target bag: scans in the
		given order, within each scan by the current ``n_no_lote`` (the ingest reading order,
		ties / missing by ``index_in_scan``), starting after the largest number already used in
		the target bag by scans not in ``scan_ids`` (same rule as :func:`src.leitura.ingest.ingest_scan`).
		``lote=None`` numbers each scan from 1. Scans left behind keep their numbers (stable).
		Without ``renumber`` the numbers are kept and a clash in the target bag is an error.
		``numbers`` ``{piece_id: n}`` (every piece of the scans, 2026-11-30): these exact numbers instead (the undo of
		a renumbering puts back the numbers of before, which a renumbering does not give in general); a missing
		piece, a repeated number or a clash in the target bag is an error. Same ``lote_changed`` event.
		"""
		sids, lote, nums = self.lote_plan(scan_ids, lote, renumber=renumber, numbers=numbers)
		return self._emit("lote_changed", scan_ids=sids, lote=lote, pieces=nums)

	def lote_plan(self, scan_ids, lote: Optional[int], *, renumber: bool = True, numbers: Optional[dict] = None):
		"""What :meth:`set_lote` would do, without logging: ``(scan_ids, lote, {piece_id: new n})`` (or ``StateError``).
		The GUI shows it before «Mudar de saco» is confirmed (2026-11-30)."""
		sids = [str(s) for s in scan_ids]
		if not sids:
			raise StateError("set_lote: nenhum scan indicado")
		if len(set(sids)) != len(sids):
			raise StateError(f"set_lote: scans repetidos {sids}")
		for sid in sids:
			if sid not in self.model.scans:
				raise StateError(f"scan desconhecido {sid}")
		lote = None if lote is None else int(lote)
		inf = float("inf")
		# a «Digitalizei esta peça de novo» sheet (piece_rescanned) goes with the sheet its piece came from, and the
		# piece keeps its place in that sheet's numbering
		subs = [s for s, sc in sorted(self.model.scans.items()) if s not in sids and sc.get("kind") == RESCAN_KIND
				and (sc.get("meta") or {}).get("folha_original") in sids]

		def home(p):
			sc = self.model.scans.get(p.scan_id) or {}
			return (sc.get("meta") or {}).get("folha_original") if sc.get("kind") == RESCAN_KIND else p.scan_id
		allsids = set(sids) | set(subs)
		by_scan = {sid: sorted((p for p in self.pieces.values() if p.scan_id in allsids and home(p) == sid),
							   key=lambda q: (q.n_no_lote if q.n_no_lote is not None else inf, q.index_in_scan, q.id))
				   for sid in sids}
		nums = {}
		if numbers is not None:
			mine_ids = [q.id for sid in sids for q in by_scan[sid]]
			miss = [pid for pid in mine_ids if pid not in numbers]
			extra = [pid for pid in numbers if pid not in set(mine_ids)]
			if miss or extra:
				raise StateError(f"set_lote com números: faltam {miss} / a mais {extra}")
			nums = {pid: int(numbers[pid]) for pid in mine_ids}
			vals = list(nums.values())
			used = set()
			if lote is not None:
				used = {q.n_no_lote for q in self.pieces.values()
						if q.lote == lote and q.scan_id not in allsids and not self.scan_removed(q.scan_id) and q.n_no_lote is not None}
			clash = sorted((used & set(vals)) | {n for n in vals if vals.count(n) > 1})
			if clash or any(n < 1 for n in vals):
				raise StateError(f"set_lote com números: números {clash or vals} inválidos ou repetidos no lote {lote}")
		elif renumber:
			n0 = 0
			if lote is not None:
				n0 = max([q.n_no_lote or 0 for q in self.pieces.values() if q.lote == lote and q.scan_id not in allsids and not self.scan_removed(q.scan_id)]
						 or [0])
			for sid in sids:
				if lote is None:
					n0 = 0
				for q in by_scan[sid]:
					n0 += 1
					nums[q.id] = n0
		else:
			nums = {q.id: q.n_no_lote for sid in sids for q in by_scan[sid]}
			if lote is not None:
				used = {q.n_no_lote for q in self.pieces.values()
						if q.lote == lote and q.scan_id not in allsids and not self.scan_removed(q.scan_id) and q.n_no_lote is not None}
				mine = [n for n in nums.values() if n is not None]
				clash = sorted((used & set(mine)) | {n for n in mine if mine.count(n) > 1})
				if clash:
					raise StateError(f"set_lote sem renumerar: números {clash} repetidos no lote {lote}")
		return sids + subs, lote, nums

	def place(self, piece_id: str, cell, *, origin: str = "manual", rank=None, score=None, fonte: str = "log",
			  theta_deg: Optional[float] = None, reposicao: bool = False) -> dict:
		"""Place a piece in ``cell`` (vazia or ocupada_legado; never over another piece). ``reposicao``: the «desfazer»
		of «Tirar do lugar» (GUI nova, F2) puts the piece back; the event carries ``reposicao: true`` (informative:
		no counter takes a ``placed`` as a decision)."""
		p = self.piece(piece_id)
		cell = self._check_cell(cell)
		if p.estado not in _PLACEABLE_FROM:
			raise StateError(f"{piece_id} está '{p.estado}': não pode ser colocada")
		if fonte not in CELL_SOURCES:
			raise StateError(f"fonte inválida {fonte!r}")
		cur = self.board[cell]
		if cur["estado"] == "colocada":
			raise StateError(f"célula {cell} já tem a peça {cur['peca_id']}")
		before = self._placeable_set()
		extra = {"reposicao": True} if reposicao else {}
		ev = self._emit("placed", piece=piece_id, cell=cell, origin=origin, rank=rank, score=score, fonte=fonte,
						theta_deg=theta_deg, prev=_copy(cur), from_state=p.estado, **extra)
		self._emit_placeable(before)
		return ev

	def unplace(self, piece_id: str, *, desfaz: bool = False) -> dict:
		"""Undo a placement: the piece goes back to the loose pool (``emparelhada`` if it has an
		active pair, else ``solta``) and the cell gets back its previous state (e.g.
		``ocupada_legado``). ``desfaz``: the user's «desfazer» right after «Encaixa» (the event carries
		``desfaz: true`` and the confirmation of that placement stops counting, :func:`undone_decisions`)."""
		p = self.piece(piece_id)
		if p.estado != "colocada":
			raise StateError(f"{piece_id} não está colocada")
		to = "emparelhada" if _active_pair(self.model, piece_id) else "solta"
		g = self.sections.get(p.seccao_id) if p.seccao_id else None
		if g is not None and g.fonte == "tiago" and not g.anchor.get("anchored"):
			to = "em_seccao"        # F4b: a member of a loose group the user assembled goes back to the group
		prev = _empty_cell()
		for ev in reversed(self.events()):
			if ev["action"] == "placed" and ev["piece"] == piece_id:
				prev = ev.get("prev") or prev
				break
		extra = {"desfaz": True} if desfaz else {}
		return self._emit("unplaced", piece=piece_id, cell=p.celula, restore=prev, to=to, **extra)

	def set_position_known(self, piece_id: str, cell, origin: str = "manual", theta_deg: Optional[float] = None) -> dict:
		"""The piece's cell is known but it is kept aside until a neighbour is assembled."""
		p = self.piece(piece_id)
		cell = self._check_cell(cell)
		if p.estado not in LOOSE_STATES + ("posicao_conhecida",):
			raise StateError(f"{piece_id} está '{p.estado}'")
		if self.board[cell]["estado"] == "colocada":
			raise StateError(f"célula {cell} já tem a peça {self.board[cell]['peca_id']}")
		other = [q.id for q in self.pieces.values() if q.estado == "posicao_conhecida" and q.celula == cell and q.id != piece_id]
		if other:
			raise StateError(f"célula {cell} já é a posição conhecida de {other[0]}")
		return self._emit("position_known", piece=piece_id, cell=cell, origin=origin, theta_deg=theta_deg)

	def clear_position_known(self, piece_id: str, *, desfaz: bool = False) -> dict:
		"""Undo :meth:`set_position_known`: the piece goes back to the loose pool (``emparelhada`` if it has an active
		pair, else ``solta``) and loses its cell. ``desfaz``: the user's «desfazer» right after «Guardei à parte» (GUI
		nova, F1c). Same log-compatibility note as :meth:`set_pose` (a new action)."""
		p = self.piece(piece_id)
		if p.estado != "posicao_conhecida" or p.celula is None:
			raise StateError(f"{piece_id} está '{p.estado}': não está guardada à parte")
		to = "emparelhada" if _active_pair(self.model, piece_id) else "solta"
		extra = {"desfaz": True} if desfaz else {}
		return self._emit("position_cleared", piece=piece_id, cell=p.celula, to=to, **extra)

	# ------------------------------------------------------------ hole mould (M11): ranking confirmed / refused physically
	def hole_confirm(self, piece_id: str, cell, *, meta: Optional[dict] = None, theta_deg: Optional[float] = None,
					 place_origin: str = "buraco", origin: str = "buraco") -> dict:
		"""The user placed ``piece_id`` in the hole ``cell`` from the «candidatas para este buraco» list: log
		``hole_confirmed`` (origin ``buraco`` + ``meta``: rank, custo, margem, confianca, m, fit_version; the
		ground truth of :func:`src.encaixe.fit.report`) and then :meth:`place` with ``origin=place_origin`` (``buraco``;
		``gemeo`` when the same piece / cell was also the accepted twin proposal: one card, both records).
		``origin`` ``teste``: an answer of «Testar encaixes» (2026-11-28): same events, origin ``teste``; the ``alta``
		counter, :func:`src.encaixe.fit.report` and :func:`src.interface.montar.track_record` only take origin ``buraco``."""
		if origin not in HOLE_ORIGINS:
			raise StateError(f"origem inválida {origin!r}")
		meta = dict(meta or {})
		p = self.piece(piece_id)
		cell = self._check_cell(cell)
		if p.estado not in _PLACEABLE_FROM:
			raise StateError(f"{piece_id} está '{p.estado}': não pode ser colocada")
		if self.board[cell]["estado"] == "colocada":
			raise StateError(f"célula {cell} já tem a peça {self.board[cell]['peca_id']}")
		ev = self._emit("hole_confirmed", piece=piece_id, cell=cell, origin=origin, **_hole_meta(meta))
		self.place(piece_id, cell, origin=place_origin, rank=meta.get("rank"), score=meta.get("custo"), theta_deg=theta_deg)
		return ev

	def resume_alta(self, *, autor: str = "tiago", nota: str = "", regra: Optional[str] = None) -> dict:
		"""Log ``holes_alta_resumed`` (informative): the user re-enables the ``alta`` hole suggestions in «Vai buscar»
		after the pause rule of :func:`src.encaixe.fit.alta_counter` fired; the decision window restarts here
		(M11_CRITERIOS §8). Same log-compatibility note as :meth:`set_pose`. ``regra`` (2026-11-30): another suggestion
		rule (``uma_vizinha``, :func:`src.encaixe.fit.rule_counter`) restarts only its own window; None / ``alta`` = as before
		(no ``regra`` key written)."""
		extra = {"regra": str(regra)} if regra not in (None, "alta") else {}
		return self._emit("holes_alta_resumed", autor=str(autor or "tiago"), nota=str(nota or ""), **extra)

	def hole_reject(self, piece_id: str, cell, *, meta: Optional[dict] = None, origin: str = "buraco") -> dict:
		"""The user says ``piece_id`` does not fit the hole ``cell``: log ``hole_rejected`` (origin ``buraco`` + meta);
		the pair ``(piece, cell)`` joins ``rejections`` and is never ranked again for that cell (only that cell).
		``origin`` ``teste``: an answer of «Testar encaixes» (see :meth:`hole_confirm`)."""
		if origin not in HOLE_ORIGINS:
			raise StateError(f"origem inválida {origin!r}")
		p = self.piece(piece_id)
		cell = self._check_cell(cell)
		if p.estado not in _PLACEABLE_FROM and not (origin == "grupo" and p.estado in ("em_seccao", "colocada")):
			raise StateError(f"{piece_id} está '{p.estado}': não é candidata")
		return self._emit("hole_rejected", piece=piece_id, cell=cell, origin=origin, **_hole_meta(dict(meta or {})))

	def undo_rejection(self, piece_id: str, cell, origin: str, *, ref_t: Optional[str] = None) -> dict:
		"""Undo a ``twin_rejected`` / ``hole_rejected`` (ESPEC §5.1): log ``rejection_undone`` (state event: the
		triple leaves ``rejections``, the proposal can come back; the decision stops counting,
		:func:`undone_decisions`). Same log-compatibility note as :meth:`set_pose`."""
		self.piece(piece_id)
		key = (piece_id, None if cell is None else self._check_cell(cell), origin)
		if key not in self.model.rejections:
			raise StateError(f"{piece_id} não tem rejeição ativa para {key[1]} ({origin})")
		return self._emit("rejection_undone", piece=piece_id, cell=key[1], origin=origin, ref_t=ref_t)

	def unreject_pair(self, pair_id: str, *, ref_t: Optional[str] = None) -> dict:
		"""Undo a ``pair_rejected``: the pair is ``proposto`` again (loose pieces back to ``emparelhada``)."""
		if pair_id not in self.pairs:
			raise StateError(f"par desconhecido {pair_id}")
		pr = self.pairs[pair_id]
		if pr.estado != "rejeitado":
			raise StateError(f"par {pair_id} não está rejeitado ({pr.estado})")
		for pid in (pr.a, pr.b):
			if self.piece(pid).estado not in LOOSE_STATES:
				raise StateError(f"{pid} já não está solta ({self.piece(pid).estado}): o par não volta")
		return self._emit("pair_unrejected", pair=pair_id, ref_t=ref_t)

	def note_rejection(self, piece_id: str, motivo: str, *, cell=None, origin: Optional[str] = None,
					   pair: Optional[str] = None, ref_t: Optional[str] = None) -> dict:
		"""The answer to «Porquê?» after «Não encaixa» (ESPEC §4.2, §8.1): informative ``rejection_noted`` linked to
		the rejection (``piece`` + ``cell`` + ``origin``, or ``pair``; ``ref_t`` = its time). It never blocks and
		changes no state."""
		self.piece(piece_id)
		if motivo not in REJECTION_MOTIVES:
			raise StateError(f"motivo inválido {motivo!r} (um de {', '.join(REJECTION_MOTIVES)})")
		c = None if cell is None else self._check_cell(cell)
		return self._emit("rejection_noted", piece=piece_id, cell=c, origin=origin, pair=pair, motivo=motivo, ref_t=ref_t)

	def register_pair(self, a: str, b: str, d1=None, margin=None, image=None, cells=None) -> str:
		"""Register a proposed twin pair between two loose pieces; returns the pair id."""
		if a == b:
			raise StateError("um par precisa de duas peças diferentes")
		for pid in (a, b):
			if self.piece(pid).estado not in LOOSE_STATES:
				raise StateError(f"{pid} não está solta")
		for pr in self.pairs.values():
			if {pr.a, pr.b} == {a, b} and pr.estado != "rejeitado":
				raise StateError(f"par {a}/{b} já registado ({pr.id})")
		tid = self._new_id("T")
		pr = Pair(id=tid, a=a, b=b, d1_mm=d1, margin=margin, image=image, cells=list(cells or []))
		self._emit("pair_registered", pair=pr.to_dict())
		return tid

	def confirm_pair(self, pair_id: str) -> dict:
		if pair_id not in self.pairs:
			raise StateError(f"par desconhecido {pair_id}")
		return self._emit("pair_confirmed", pair=pair_id)

	def unconfirm_pair(self, pair_id: str, *, ref_t: Optional[str] = None, desfaz: bool = False) -> dict:
		"""Undo the ``pair_confirmed`` (at ``ref_t``) that a placement made: the pair is ``proposto`` again (GUI nova
		F2, decision c of 2026-11-14). ``desfaz``: from the «desfazer» of «Encaixa» (that confirmation stops counting,
		:func:`undone_decisions`); without it, from «Tirar do lugar» (neutral). Same log-compatibility note as
		:meth:`set_pose` (a new action)."""
		if pair_id not in self.pairs:
			raise StateError(f"par desconhecido {pair_id}")
		if self.pairs[pair_id].estado != "confirmado":
			raise StateError(f"par {pair_id} não está confirmado ({self.pairs[pair_id].estado})")
		extra = {"desfaz": True} if desfaz else {}
		return self._emit("pair_unconfirmed", pair=pair_id, ref_t=ref_t, **extra)

	def reject_pair(self, pair_id: str) -> dict:
		if pair_id not in self.pairs:
			raise StateError(f"par desconhecido {pair_id}")
		return self._emit("pair_rejected", pair=pair_id)

	def register_section(self, scan_id: Optional[str], kind: str, cells_local: dict, candidates=None,
						 notes: str = "", *, rot_local: Optional[dict] = None, proposta: Optional[str] = None,
						 fonte: Optional[str] = None, aceitar_colocadas: bool = False) -> str:
		"""Register a section; its pieces go to ``em_seccao``. Returns the section id.

		F4b (groups the user assembled among loose pieces, 2026-12-01): ``rot_local`` {pid: 0..3} for every member,
		``proposta`` and ``fonte`` (see :class:`Section`); ``aceitar_colocadas``: a member already ``colocada`` joins the
		group and keeps its state and cell (it was placed by hand before the group was confirmed). A piece in another
		section is refused."""
		if kind not in SECTION_KINDS:
			raise StateError(f"tipo de secção inválido {kind!r}")
		ok_states = LOOSE_STATES + (("colocada",) if aceitar_colocadas else ())
		for pid in cells_local:
			q = self.piece(pid)
			if q.estado not in ok_states:
				raise StateError(f"{pid} está '{q.estado}': não pode entrar numa secção")
			if q.seccao_id is not None and q.seccao_id in self.sections:
				raise StateError(f"{pid} já está no grupo {q.seccao_id}")
		if len({tuple(v) for v in cells_local.values()}) != len(cells_local):
			raise StateError("duas peças com a mesma célula local")
		rl = {}
		if rot_local is not None:
			if set(rot_local) != set(cells_local):
				raise StateError("rot_local tem de dar a rotação de cada peça do grupo (e só dessas)")
			for pid, r in rot_local.items():
				if isinstance(r, bool) or not isinstance(r, int) or not 0 <= r <= 3:
					raise StateError(f"{pid}: rotação local {r!r} (0 a 3)")
			rl = {k: int(v) for k, v in rot_local.items()}
		gid = self._new_id("G")
		s = Section(id=gid, scan_id=scan_id, kind=kind, cells_local={k: _cell(v) for k, v in cells_local.items()},
					candidates=list(candidates or []), notes=notes, rot_local=rl, proposta=proposta, fonte=fonte)
		self._emit("section_registered", section=s.to_dict())
		return gid

	def dissolve_section(self, section_id: str, *, desfaz: bool = True) -> dict:
		"""Undo the registration of a loose group (F4b: the «desfazer» of «Tenho assim» / «Está diferente»; event
		``section_dissolved``). Refused for an anchored section (take it off the board first). The members get back
		the state of a loose piece (``emparelhada`` with an active pair, else ``solta``); a member that is ``colocada``
		keeps its state and cell. New action: a checkout older than 2026-12-01 cannot read a log with it."""
		s = self.sections.get(section_id)
		if s is None:
			raise StateError(f"secção desconhecida {section_id}")
		if s.anchor.get("anchored"):
			raise StateError(f"{section_id} tem lugar no tabuleiro: tira-o do lugar primeiro")
		pecas = {}
		for pid in sorted(s.cells_local):
			q = self.piece(pid)
			if q.estado == "em_seccao":
				pecas[pid] = "emparelhada" if _active_pair(self.model, pid) else "solta"
			else:
				pecas[pid] = None
		extra = {"desfaz": True} if desfaz else {}
		return self._emit("section_dissolved", section=section_id, proposta=s.proposta, pecas=pecas, **extra)

	def reshape_section(self, section_id: str, cells_local: dict, rot_local: dict, *, absorver=(), proposta: str = "",
						nota: str = "") -> dict:
		"""A loose group grows (2026-12-17, :mod:`src.encaixe.juntar`): ``cells_local`` / ``rot_local`` = the whole group after
		(the members of now, those of the groups in ``absorver`` and loose pieces that join, every one with its cell and
		rotation in this group's frame). The groups in ``absorver`` stop existing; the loose pieces go to ``em_seccao``;
		``proposta`` (the ``X-…`` id) is added to the group's ``juntas``; a legacy group gets ``rot_local`` and ``fonte
		tiago`` (the user assembled it now). Event ``section_reshaped``; undo: :meth:`unreshape_section`. New action: a
		checkout older than 2026-12-17 cannot read a log with it."""
		s = self.sections.get(section_id)
		if s is None:
			raise StateError(f"grupo desconhecido {section_id}")
		absorver = [g for g in dict.fromkeys(absorver or ()) if g != section_id]
		ss = [s] + [self.sections.get(g) for g in absorver]
		if any(x is None for x in ss):
			raise StateError("grupo desconhecido em " + ", ".join(absorver))
		if any(x.anchor.get("anchored") for x in ss):
			raise StateError("um destes grupos tem lugar no tabuleiro: tira-o do lugar primeiro")
		velhas = {pid for x in ss for pid in x.cells_local}
		if not velhas <= set(cells_local):
			raise StateError("o grupo novo tem de ter todas as peças dos grupos que junta")
		if set(rot_local) != set(cells_local):
			raise StateError("rot_local tem de dar a rotação de cada peça do grupo (e só dessas)")
		if len({tuple(map(int, v)) for v in cells_local.values()}) != len(cells_local):
			raise StateError("duas peças com a mesma célula local")
		for pid, r in rot_local.items():
			if isinstance(r, bool) or not isinstance(r, int) or not 0 <= r <= 3:
				raise StateError(f"{pid}: rotação local {r!r} (0 a 3)")
		pecas, antes_pecas = {}, {}
		for pid in sorted(cells_local):
			q = self.piece(pid)
			if pid in velhas:
				if q.estado != "em_seccao":
					raise StateError(f"{pid} está '{q.estado}': só grupos com todas as peças soltas na mesa")
				if q.seccao_id != section_id:
					antes_pecas[pid] = {"estado": q.estado, "seccao_id": q.seccao_id}
					pecas[pid] = {"estado": "em_seccao", "seccao_id": section_id}
				continue
			if q.estado not in LOOSE_STATES or q.same_as:
				raise StateError(f"{pid} está '{q.estado}': não pode entrar no grupo")
			if q.seccao_id is not None and q.seccao_id in self.sections:
				raise StateError(f"{pid} já está no grupo {q.seccao_id}")
			antes_pecas[pid] = {"estado": q.estado, "seccao_id": q.seccao_id}
			pecas[pid] = {"estado": "em_seccao", "seccao_id": section_id}
		depois = Section.from_dict(s.to_dict())
		depois.cells_local = {k: _cell(v) for k, v in cells_local.items()}
		depois.rot_local = {k: int(v) for k, v in rot_local.items()}
		if proposta:
			depois.juntas = list(depois.juntas) + [str(proposta)]
		depois.fonte = "tiago"
		if nota:
			depois.notes = (depois.notes + "; " if depois.notes else "") + nota
		return self._emit("section_reshaped", section=section_id, antes=s.to_dict(), depois=depois.to_dict(),
						  removidas=list(absorver), absorvidas=[self.sections[g].to_dict() for g in absorver], repostas=[],
						  pecas=pecas, pecas_antes=antes_pecas, proposta=proposta or None)

	def _reshape_stack(self, section_id: str) -> list:
		"""The ``section_reshaped`` events of ``section_id`` still in force (forward ones not undone), oldest first."""
		st = []
		for ev in self.events():
			if ev.get("action") != "section_reshaped" or ev.get("section") != section_id:
				continue
			if ev.get("desfaz"):
				if st:
					st.pop()
			else:
				st.append(ev)
		return st

	def unreshape_section(self, section_id: str) -> dict:
		"""Undo the last :meth:`reshape_section` of ``section_id`` still in force (event ``section_reshaped`` with
		``desfaz: true``): the group gets back its cells and rotations, the absorbed groups come back as they were (same
		ids), the pieces that joined get back their state. Refused when the group changed since (another answer after)."""
		st = self._reshape_stack(section_id)
		if not st:
			raise StateError(f"{section_id}: nada para desfazer")
		ev = st[-1]
		s = self.sections.get(section_id)
		if s is None or s.anchor.get("anchored"):
			raise StateError(f"{section_id} tem lugar no tabuleiro: tira-o do lugar primeiro")
		if s.cells_local != Section.from_dict(ev["depois"]).cells_local:
			raise StateError(f"{section_id} mudou depois disto: desfaz primeiro o que veio depois")
		for d in ev.get("absorvidas") or ():
			if d["id"] in self.sections:
				raise StateError(f"o grupo {d['id']} já existe outra vez")
		for pid in ev.get("pecas_antes") or {}:
			q = self.piece(pid)
			if q.estado != "em_seccao" or q.seccao_id != section_id:
				raise StateError(f"{pid} já não está neste grupo")
		antes = dict(ev["antes"])
		return self._emit("section_reshaped", section=section_id, antes=s.to_dict(), depois=antes, removidas=[],
						  absorvidas=[], repostas=list(ev.get("absorvidas") or []), pecas=dict(ev.get("pecas_antes") or {}),
						  pecas_antes={}, proposta=ev.get("proposta"), desfaz=True)

	def decline_proposal(self, proposta: str, pecas: list, nota: str = "") -> dict:
		"""«Não tenho / desmanchei» of a proposed group (F4b; event ``group_proposal_declined``, informative for the
		pieces: they stay as they are)."""
		if not proposta:
			raise StateError("proposta sem id")
		for pid in pecas:
			self.piece(pid)
		return self._emit("group_proposal_declined", proposta=str(proposta), pecas=list(pecas), nota=nota)

	def restore_proposal(self, proposta: str) -> dict:
		"""The undo of :meth:`decline_proposal` (event ``group_proposal_restored``)."""
		if proposta not in self.model.propostas_recusadas:
			raise StateError(f"a proposta {proposta} não está recusada")
		return self._emit("group_proposal_restored", proposta=str(proposta), desfaz=True)

	def anchor_section(self, section_id: str, l0: int, c0: int, rot: int = 0, mirror: bool = False,
					   fonte: str = "manual", confianca=None, margin=None, extra: Optional[dict] = None) -> dict:
		"""Give board coordinates to a section; places its pieces (``fonte='legado_scan'``).

		Cells already ``colocada`` by another piece are conflicts: reported in the
		returned event (``conflicts``), never overwritten (that piece stays ``em_seccao``).
		``extra``: more keys of the anchor dict (F4 B2: ``rot_fonte``, ``vizinhas``, ``vizinhas_pecas``); the keys
		above always win.
		"""
		if section_id not in self.sections:
			raise StateError(f"secção desconhecida {section_id}")
		s = self.sections[section_id]
		if s.anchor.get("anchored"):
			raise StateError(f"{section_id} já tem lugar («É aqui» feito): desfaz primeiro")
		if int(rot) % 90:
			raise StateError("rot tem de ser múltiplo de 90")
		anchor = {"anchored": True, "l0": int(l0), "c0": int(c0), "rot": int(rot) % 360, "mirror": bool(mirror),
				  "fonte": fonte, "confianca": confianca, "margin": margin}
		anchor = dict({k: v for k, v in (extra or {}).items() if k not in anchor}, **anchor)
		placements, conflicts = [], []
		for pid, rc in sorted(s.cells_local.items()):
			cell = section_cell(anchor, rc)
			if not self.profile.in_grid(*cell):
				raise StateError(f"{pid}: célula {cell} fora da grelha com este «É aqui»")
			if self.pieces[pid].estado != "em_seccao":
				continue
			cur = self.board[cell]
			if cur["estado"] == "colocada":
				conflicts.append({"piece": pid, "cell": list(cell), "occupant": cur["peca_id"]})
				continue
			placements.append({"piece": pid, "cell": list(cell), "restore": _copy(cur)})
		before = self._placeable_set()
		ev = self._emit("section_anchored", section=section_id, anchor=anchor, placements=placements, conflicts=conflicts)
		self._emit_placeable(before)
		return ev

	def unanchor_section(self, section_id: str, *, desfaz: bool = False) -> dict:
		"""Undo :meth:`anchor_section` (cells get back their previous state). ``desfaz``: the user's «desfazer» right
		after a «Fixar» / «Encaixa» of a group (the event carries ``desfaz: true``; an anchor of origin ``grupo`` stops
		counting, :func:`undone_decisions`)."""
		if section_id not in self.sections:
			raise StateError(f"secção desconhecida {section_id}")
		if not self.sections[section_id].anchor.get("anchored"):
			raise StateError(f"{section_id} ainda não tem lugar («É aqui» por fazer)")
		last = None
		for ev in reversed(self.events()):
			if ev["action"] == "section_anchored" and ev["section"] == section_id:
				last = ev
				break
		placements = []
		for pl in (last or {}).get("placements", []):
			p = self.pieces[pl["piece"]]
			if p.estado == "colocada" and p.celula == _cell(pl["cell"]):
				placements.append(pl)
		extra = {"desfaz": True} if desfaz else {}
		return self._emit("section_unanchored", section=section_id, placements=placements, **extra)

	def register_photo(self, photo: Photo) -> list:
		"""Register a board photo and reconcile the board with it; returns warnings (str).

		Full in the photo and ``vazia`` → ``ocupada_legado``; empty in the photo and
		``ocupada_legado`` → ``vazia``; ``colocada`` but empty in the photo → warning only;
		uncertain (-1) → nothing. A cell the user marked (``fonte='tiago'``) is never changed
		by a photo (a disagreement is a warning). A ``posicao_conhecida`` whose cell gains an occupied
		neighbour → ``position_placeable`` event.
		"""
		R, C = self.profile.rows, self.profile.cols
		if len(photo.map) != R or any(len(r) != C for r in photo.map):
			raise StateError(f"mapa da foto não é {R}x{C}")
		fid = self._new_id("F")
		photo = Photo.from_dict(dict(photo.to_dict(), id=fid))
		if photo.date is None:
			photo.date = _now()
		self.photo_maps[fid] = photo
		self._write_json(os.path.join("photos", f"{fid}.json"), photo.to_dict())
		before = self._placeable_set()
		warnings = []
		changes = []
		for (l, c), cell in self.board.iter_cells():
			v = photo.value(l, c)
			if cell["fonte"] == USER_SOURCE and cell["estado"] != "colocada":
				if v in (0, 1) and (v == 1) != (cell["estado"] == "ocupada_legado"):
					warnings.append(f"({l},{c}) {'cheia' if v == 1 else 'vazia'} na foto {fid} mas marcada "
									f"{'cheia' if cell['estado'] == 'ocupada_legado' else 'vazia'} pelo utilizador (prevalece)")
				continue
			if v == 1 and cell["estado"] == "vazia":
				changes.append(("cell_occupied_by_photo", (l, c)))
				kn = [q.id for q in self.pieces.values() if q.estado == "posicao_conhecida" and q.celula == (l, c)]
				if kn:
					warnings.append(f"({l},{c}) cheia na foto mas é a posição conhecida de {kn[0]}")
			elif v == 0 and cell["estado"] == "ocupada_legado":
				changes.append(("cell_cleared_by_photo", (l, c)))
			elif v == 0 and cell["estado"] == "colocada":
				warnings.append(f"({l},{c}) colocada no log ({cell['peca_id']}) mas vazia na foto {fid}")
		self._emit("photo_registered", photo={"id": fid, "file": photo.file, "sha256": photo.sha256,
											  "date": photo.date}, n_changes=len(changes), warnings=warnings)
		for action, cell in changes:
			self._emit(action, cell=cell, photo=fid)
		self._emit_placeable(before)
		return warnings

	def mark_cell_full(self, cell) -> dict:
		"""The user says ``cell`` is assembled (no silhouette yet): ``ocupada_legado`` / ``fonte='tiago'``.

		Ground truth: blocks twin proposals for the cell, counts as an occupied neighbour, is a
		hint for anchoring legacy sections (:func:`src.leitura.legacy.solve_project_sections`). Idempotent
		(``{'action': 'noop'}`` when already marked); a ``colocada`` cell is an error.
		"""
		cell = self._check_cell(cell)
		cur = self.board[cell]
		if cur["estado"] == "colocada":
			raise StateError(f"célula {cell} já tem a peça {cur['peca_id']}")
		if cur["estado"] == "ocupada_legado" and cur["fonte"] == USER_SOURCE:
			return {"action": "noop", "cell": list(cell)}
		before = self._placeable_set()
		ev = self._emit("cell_occupied_by_user", cell=cell, prev=_copy(cur))
		self._emit_placeable(before)
		return ev

	def mark_cell_empty(self, cell) -> dict:
		"""The user says ``cell`` is empty: ``vazia`` / ``fonte='tiago'`` (a later photo does not refill it).

		A ``colocada`` cell is an error (unplace / unanchor first). Idempotent."""
		cell = self._check_cell(cell)
		cur = self.board[cell]
		if cur["estado"] == "colocada":
			raise StateError(f"célula {cell} tem a peça {cur['peca_id']} colocada (retira-a primeiro)")
		if cur["estado"] == "vazia" and cur["fonte"] == USER_SOURCE:
			return {"action": "noop", "cell": list(cell)}
		return self._emit("cell_cleared_by_user", cell=cell, prev=_copy(cur))

	def hint_cells(self) -> list:
		"""Cells the user marked full that still have no piece (``ocupada_legado`` / ``fonte='tiago'``)."""
		return [lc for lc, cell in self.board.iter_cells()
				if cell["estado"] == "ocupada_legado" and cell["fonte"] == USER_SOURCE]

	def update_section_candidates(self, section_id: str, candidates: list, notes: Optional[str] = None) -> dict:
		"""Replace the stored top placements of an unanchored section (re-solve with new evidence)."""
		if section_id not in self.sections:
			raise StateError(f"secção desconhecida {section_id}")
		return self._emit("section_candidates_updated", section=section_id, candidates=list(candidates), notes=notes)

	def resegment_piece(self, piece_id: str, *, motivo: str, nota: Optional[str] = None, **static) -> dict:
		"""Log ``piece_resegmented``: new static fields (:data:`RESEGMENT_FIELDS`) of a piece whose
		silhouette was re-segmented from the same scan (:func:`src.desenho.render.rebuild_assets`) or replaced
		by a manual contour (``motivo="manual"``, ``nota`` = the user's note, informative only). The
		caller writes the new arrays in ``pieces/<scan>.npz`` and the crop; the JSON views follow on
		:meth:`save`. ``index_in_scan`` in ``static``: the place of the piece in the new reading of the sheet
		(:mod:`src.leitura.reler`; the event always carries it, before 2026-12-22 it was always the current one)."""
		p = self.piece(piece_id)
		idx = int(static.pop("index_in_scan", p.index_in_scan))
		bad = sorted(set(static) - set(RESEGMENT_FIELDS))
		if bad:
			raise StateError(f"campos não estáticos em piece_resegmented: {bad}")
		self.forget_shape(piece_id)
		extra = {"nota": str(nota)} if nota else {}
		if p.pose_manual is not None:
			extra["pose_manual_limpa"] = True     # informative: apply clears the manual pose anyway
		return self._emit("piece_resegmented", piece=piece_id, scan_id=p.scan_id, index_in_scan=idx,
						  motivo=motivo, **extra, **static)

	def rescan_piece(self, piece_id: str, antes: dict, depois: dict, *, desfaz: bool = False, **info) -> dict:
		"""Log ``piece_rescanned`` («Digitalizei esta peça de novo», 2026-12-03): the static fields of
		:data:`RESCAN_FIELDS` of ``piece_id`` go from ``antes`` (must be the current ones for ``scan_id`` and
		``index_in_scan``) to ``depois`` (the new sheet ``depois["scan_id"]``, which must be a registered scan of the
		piece's bag); id, bag, number, state and cell are kept. The caller (:mod:`src.leitura.rescan`) writes the arrays and the
		crop first. ``desfaz``: the undo (the same action, ``depois`` = the ``antes`` of the one undone). ``info``: extra
		informative keys (``rot_deg``, ``avisos``, ``scan_novo`` …). Same log-compatibility note as :meth:`set_pose` (a
		new action: an old checkout no longer reads a log that has it)."""
		p = self.piece(piece_id)
		for d, nome in ((antes, "antes"), (depois, "depois")):
			bad = sorted(set(d) - set(RESCAN_FIELDS))
			if bad or "scan_id" not in d or "index_in_scan" not in d:
				raise StateError(f"piece_rescanned: {nome} inválido ({bad or 'falta scan_id/index_in_scan'})")
		if (antes["scan_id"], int(antes["index_in_scan"])) != (p.scan_id, int(p.index_in_scan)):
			raise StateError(f"{piece_id}: antes {antes['scan_id']}#{antes['index_in_scan']} não é a folha atual "
							 f"{p.scan_id}#{p.index_in_scan}")
		sc = self.model.scans.get(depois["scan_id"])
		if sc is None:
			raise StateError(f"scan desconhecido {depois['scan_id']}")
		if sc.get("lote") != p.lote:
			raise StateError(f"{depois['scan_id']} é do saco {sc.get('lote')}, a peça é do saco {p.lote}")
		if depois["scan_id"] == p.scan_id:
			raise StateError(f"{piece_id} já está na folha {p.scan_id}")
		if depois.get("pose_manual") is not None and (p.estado != "colocada" or _cell(depois["pose_manual"].get("cell")) != p.celula):
			raise StateError(f"{piece_id}: pose manual de outra célula")
		self.forget_shape(piece_id)
		extra = {"desfaz": True} if desfaz else {}
		return self._emit("piece_rescanned", piece=piece_id, scan_novo=depois["scan_id"],
						  index_in_scan=int(depois["index_in_scan"]), antes=_copy(antes), depois=_copy(depois),
						  **info, **extra)

	def set_pose(self, piece_id: str, theta_deg: float, dx_mm: float, dy_mm: float, *, nota: str = "",
				 antes: Optional[dict] = None, pivot_mm=None) -> dict:
		"""Log ``pose_set``: the board pose of a ``colocada`` piece set by hand (``Piece.pose_manual``), in its
		current cell: ``x_board = R(theta) (x_scan - pivot) + centre(cell) + (dx, dy)`` (board mm, y down, theta
		clockwise on the screen, normalised to (-180, 180]). ``pivot_mm``: default the body centre of the
		current shape (:func:`src.imagem.locate.body_center_mm`, the pivot of :func:`src.desenho.render.register_piece`).
		``|dx| <= POSE_MAX_FRAC * w``, ``|dy| <= POSE_MAX_FRAC * h`` (nominal cell). ``antes``: the effective pose
		it replaces ``{theta_deg, dx_mm, dy_mm, method, manual}`` (informative, for undo / audit).

		Compatibility: the log is shared between machines; a checkout older than ``pose_set`` / ``pose_cleared``
		cannot replay a log that holds them (``ação desconhecida``), the price already paid by
		``piece_resegmented`` and ``suspect_dismissed``."""
		p = self.piece(piece_id)
		if p.estado != "colocada" or p.celula is None:
			raise StateError(f"{piece_id} não está colocada (está '{p.estado}')")
		try:
			th, dx, dy = float(theta_deg), float(dx_mm), float(dy_mm)
		except (TypeError, ValueError):
			raise StateError("theta_deg, dx_mm e dy_mm têm de ser números") from None
		if not all(np.isfinite([th, dx, dy])):
			raise StateError("theta_deg, dx_mm e dy_mm têm de ser finitos")
		w, h = float(self.profile.cell_mm["w"]), float(self.profile.cell_mm["h"])
		if abs(dx) > POSE_MAX_FRAC * w + 1e-9 or abs(dy) > POSE_MAX_FRAC * h + 1e-9:
			raise StateError(f"deslocamento ({dx:.2f}, {dy:.2f}) mm fora dos limites "
							 f"(±{POSE_MAX_FRAC * w:.2f} × ±{POSE_MAX_FRAC * h:.2f} mm)")
		th = th % 360.0
		if th > 180.0:
			th -= 360.0
		if pivot_mm is None:
			sh = self.shape(piece_id)
			if sh is None:
				raise StateError(f"{piece_id} sem forma: não há pivô para a pose")
			from src.imagem.locate import body_center_mm
			pivot_mm = body_center_mm(sh)
		piv = [float(pivot_mm[0]), float(pivot_mm[1])]
		return self._emit("pose_set", piece=piece_id, cell=p.celula, theta_deg=th, dx_mm=dx, dy_mm=dy, pivot_mm=piv,
						  antes=antes, nota=str(nota or ""), autor="manual")

	def rotate_placed(self, piece_id: str, graus: int, *, theta_base: Optional[float] = None, motivo: str = "rotacao_errada",
					  nota: str = "") -> dict:
		"""Log ``piece_rotated``: a placed piece is in the right cell with the wrong rotation (R0038, decision of Tiago
		2026-12-01: he does not take it out, the program corrects itself). The same placement gets the board pose
		``theta + graus`` (``graus`` in :data:`ROTATION_STEPS`; ``theta`` = the log pose, else ``theta_base``: the pose
		the board uses for a section piece, given by the caller); the manual pose (relative to the old pose) is dropped
		and kept in the event for the undo (:meth:`unrotate_placed`). The event carries ``antes`` (the old log pose, None
		for a section piece), ``ref_t`` (the ``placed`` it corrects) and ``regra`` / ``origem`` of that placement: the
		counters see «lugar certo, rotação errada» (:func:`rotation_failures`).

		Compatibility: a checkout older than this action cannot replay a log that holds it (``ação desconhecida``), the
		price already paid by ``piece_resegmented`` and ``pose_set``."""
		p = self.piece(piece_id)
		if p.estado != "colocada" or p.celula is None:
			raise StateError(f"{piece_id} não está colocada (está '{p.estado}')")
		try:
			g = int(graus) % 360
		except (TypeError, ValueError):
			raise StateError(f"rotação inválida {graus!r}") from None
		if g not in ROTATION_STEPS:
			raise StateError(f"rotação {graus!r}: só 90, 180 ou 270 graus")
		base = p.theta_deg if p.theta_deg is not None else theta_base
		if base is None:
			raise StateError(f"{piece_id} sem pose no tabuleiro: não há nada a rodar")
		th = (float(base) + g) % 360.0
		if th > 180.0:
			th -= 360.0
		evs = self.events()
		k = next((i for i in range(len(evs) - 1, -1, -1) if evs[i]["action"] == "placed" and evs[i]["piece"] == piece_id), None)
		ref = evs[k] if k is not None else None
		regra = None
		for j in range((k or 0) - 1, max((k or 0) - 4, -1), -1):      # the decision is written right before its ``placed``
			ev = evs[j]
			if k is not None and ev["action"] in _CONFIRM_DECISIONS and ev.get("piece") == piece_id:
				regra = ev.get("regra") or ("alta" if ev.get("confianca") == "alta" else ev.get("origin"))
				break
		return self._emit("piece_rotated", piece=piece_id, cell=p.celula, theta_deg=th, antes=p.theta_deg, graus=g,
						  theta_base=(None if p.theta_deg is not None else float(base)), pose_manual=None,
						  pose_manual_antes=_copy(p.pose_manual), ref_t=(ref.get("t") if ref else None),
						  origem=(ref.get("origin") if ref else None), regra=regra, motivo=str(motivo or ""), nota=str(nota or ""))

	def unrotate_placed(self, piece_id: str) -> dict:
		"""Undo the last standing :meth:`rotate_placed` of this placement: ``piece_rotated`` with ``desfaz: true``, the old
		log pose and manual pose back. Error if there is none."""
		p = self.piece(piece_id)
		if p.estado != "colocada" or p.celula is None:
			raise StateError(f"{piece_id} não está colocada (está '{p.estado}')")
		stack = []
		for ev in self.events():
			if ev["action"] == "placed" and ev["piece"] == piece_id:
				stack = []
			elif ev["action"] == "piece_rotated" and ev["piece"] == piece_id:
				if ev.get("desfaz"):
					if stack:
						stack.pop()
				else:
					stack.append(ev)
		if not stack:
			raise StateError(f"{piece_id}: nenhuma rotação para desfazer")
		r = stack[-1]
		return self._emit("piece_rotated", piece=piece_id, cell=p.celula, theta_deg=r.get("antes"), antes=p.theta_deg,
						  graus=(-int(r.get("graus") or 0)) % 360, pose_manual=_copy(r.get("pose_manual_antes")),
						  pose_manual_antes=_copy(p.pose_manual), ref_t=r.get("t"), origem=r.get("origem"),
						  regra=r.get("regra"), motivo="desfazer", desfaz=True)

	def clear_pose(self, piece_id: str, *, antes: Optional[dict] = None) -> dict:
		"""Log ``pose_cleared``: back to the automatic pose (:func:`src.desenho.render.register_piece`). Error if the piece
		has no manual pose. ``antes`` = the manual pose dropped ``{theta_deg, dx_mm, dy_mm}`` (default: the
		stored one). Same log-compatibility note as :meth:`set_pose`."""
		p = self.piece(piece_id)
		if p.pose_manual is None:
			raise StateError(f"{piece_id} não tem pose manual")
		if antes is None:
			antes = {k: p.pose_manual[k] for k in ("theta_deg", "dx_mm", "dy_mm")}
		return self._emit("pose_cleared", piece=piece_id, cell=p.celula, antes=antes)

	def dismiss_suspect(self, piece_id: str, grau: str, assinatura: str, *, cell, nota: str = "") -> dict:
		"""Log ``suspect_dismissed``: the user says the suspect ``(piece_id, grau)`` of :mod:`src.encaixe.consistency` is a
		false alarm. ``assinatura`` (:func:`src.encaixe.consistency.suspect_signature` of the current item) ties the
		dismissal to the data it was seen with: the suspect stays hidden only while the signature matches
		(same cell, 90° class, contour, neighbours, twin). A new dismissal of the same pair replaces the old one.

		Compatibility: the log is shared between machines; a checkout older than this action cannot replay a
		log that holds it (``ação desconhecida``), the same price already paid by ``piece_resegmented``."""
		p = self.piece(piece_id)
		if grau not in SUSPECT_GRAUS:
			raise StateError(f"grau desconhecido {grau!r} (um de {', '.join(SUSPECT_GRAUS)})")
		if not isinstance(assinatura, str) or not assinatura:
			raise StateError("falta a assinatura da suspeita")
		cell = self._check_cell(cell)
		if p.estado == "descartada":
			raise StateError(f"{piece_id} está descartada")
		return self._emit("suspect_dismissed", piece=piece_id, cell=cell, grau=grau, assinatura=assinatura,
						  nota=str(nota or ""), autor="manual")

	def restore_suspect(self, piece_id: str, grau: str) -> dict:
		"""Log ``suspect_restored``: undo :meth:`dismiss_suspect` (the suspect is reported again). Error if
		``(piece_id, grau)`` is not marked as a false alarm. Same log-compatibility note as there."""
		self.piece(piece_id)
		if (piece_id, grau) not in self.model.falsos_alarmes:
			raise StateError(f"{piece_id} não tem falso alarme registado como {grau}")
		return self._emit("suspect_restored", piece=piece_id, grau=grau)

	def discard(self, piece_id: str, reason: str = "") -> dict:
		p = self.piece(piece_id)
		if p.estado in ("colocada", "descartada"):
			raise StateError(f"{piece_id} está '{p.estado}' (unplace primeiro)")
		if p.estado == "em_seccao":
			raise StateError(f"{piece_id} está numa secção")
		return self._emit("piece_discarded", piece=piece_id, reason=reason)

	def undiscard(self, piece_id: str, *, desfaz: bool = True) -> dict:
		"""Undo :meth:`discard` (event ``piece_undiscarded``, F3 2026-11-29): the piece gets back the state it had right
		before its last ``piece_discarded`` (``solta`` / ``emparelhada`` / ``posicao_conhecida`` with its cell) and the
		false alarms the discard dropped, so ``replay`` gives the model of before the discard. What changed since is
		respected: ``emparelhada`` without an active pair now is ``solta``; a kept-aside cell taken by a placed piece (or
		by another kept-aside piece) is not given back (``solta`` / ``emparelhada``). Same log-compatibility note as
		:meth:`set_pose` (a new action: an old checkout no longer reads a log that has it)."""
		p = self.piece(piece_id)
		if p.estado != "descartada":
			raise StateError(f"{piece_id} está '{p.estado}': não está descartada")
		evs = self.events()
		idx = max((i for i, ev in enumerate(evs) if ev.get("action") == "piece_discarded" and ev.get("piece") == piece_id),
				  default=None)
		if idx is None:
			raise StateError(f"{piece_id}: não há descarte no log")
		before = _replay_model(evs[:idx], self.profile)
		q = before.pieces[piece_id]
		fas = [dict(v, grau=k[1]) for k, v in sorted(before.falsos_alarmes.items()) if k[0] == piece_id]
		extra = {"desfaz": True} if desfaz else {}
		return self._emit("piece_undiscarded", **self._undiscard_target(piece_id, q.estado, q.celula), falsos_alarmes=fas,
						  discard_t=evs[idx].get("t"), **extra)

	def _undiscard_target(self, piece_id: str, to: str, cell) -> dict:
		"""``{piece, to, cell}`` of an undiscard: the state before the discard, with what changed since respected (a
		kept-aside cell now taken is not given back; ``emparelhada`` only with an active pair)."""
		if to == "posicao_conhecida" and cell is not None:
			taken = self.board[cell]["estado"] == "colocada" or any(
				o.id != piece_id and o.estado == "posicao_conhecida" and o.celula == cell for o in self.pieces.values())
			if taken:
				to, cell = "solta", None
		if to in ("emparelhada", "solta"):
			to = "emparelhada" if _active_pair(self.model, piece_id) else "solta"
			cell = None
		return {"piece": piece_id, "to": to, "cell": cell}

	REMOVE_REASON = "importacao_apagada"

	def scan_removed(self, scan_id) -> bool:
		"""The sheet was deleted by «Apagar esta importação» (:meth:`remove_scans`): its pieces no longer hold their
		numbers in the bag (2026-12-16: a new import of the bag starts again at nº 1)."""
		return bool((self.model.scans.get(scan_id) or {}).get("removida"))

	def remove_plan(self, scan_ids) -> dict:
		"""What :meth:`remove_scans` would do, without writing: ``{scans, pieces (to discard), ja_descartadas, bloqueadas:
		[{piece, estado, lote, n_no_lote}], ja_removidas}``. Raises :class:`StateError` for an unknown sheet."""
		sids = [str(x) for x in scan_ids]
		for sid in sids:
			if sid not in self.model.scans:
				raise StateError(f"folha desconhecida {sid}")
		pcs = sorted((p for p in self.model.pieces.values() if p.scan_id in set(sids)), key=lambda q: (q.lote or 0, q.n_no_lote or 0, q.id))
		return {"scans": sids,
				"pieces": [p.id for p in pcs if p.estado not in ("descartada", "colocada", "em_seccao")],
				"ja_descartadas": [p.id for p in pcs if p.estado == "descartada"],
				"bloqueadas": [{"piece": p.id, "estado": p.estado, "lote": p.lote, "n_no_lote": p.n_no_lote}
							   for p in pcs if p.estado in ("colocada", "em_seccao")],
				"ja_removidas": [sid for sid in sids if self.model.scans[sid].get("removida")]}

	def remove_scans(self, scan_ids) -> dict:
		"""«Apagar esta importação» (2026-12-15): every piece of the sheets that is not already discarded is discarded
		(``piece_discarded``, reason :attr:`REMOVE_REASON`, with ``scan``), then one ``scan_removed {scan, pieces}`` per
		sheet: the sheet no longer counts as imported (:meth:`scan_by_sha256`), so the same file can be imported again.
		Nothing is deleted from disk and :meth:`restore_scans` undoes it. Refused, with nothing written, when a piece is
		placed on the board or in a group, or a sheet is already removed. Returns ``{scans, pieces}``. A new action: an old
		checkout no longer reads a log that has it (same price as ``piece_rescanned``)."""
		plan = self.remove_plan(scan_ids)
		if plan["ja_removidas"]:
			raise StateError(f"folha já apagada: {', '.join(plan['ja_removidas'])}")
		if plan["bloqueadas"]:
			b = plan["bloqueadas"]
			raise StateError(f"{len(b)} peça{'s' if len(b) != 1 else ''} desta importação "
							 f"{'estão' if len(b) != 1 else 'está'} no tabuleiro ou num grupo: tira-as primeiro")
		by_scan = {sid: [] for sid in plan["scans"]}
		for pid in plan["pieces"]:
			by_scan[self.model.pieces[pid].scan_id].append(pid)
		for sid in plan["scans"]:
			# the state each piece had (what :meth:`restore_scans` gives back without replaying the log per piece)
			antes = {}
			for pid in by_scan[sid]:
				q = self.model.pieces[pid]
				antes[pid] = {"estado": q.estado, "cell": list(q.celula) if q.celula else None,
							  "falsos_alarmes": [dict(v, grau=k[1]) for k, v in sorted(self.model.falsos_alarmes.items())
												 if k[0] == pid]}
			for pid in by_scan[sid]:
				self._emit("piece_discarded", piece=pid, reason=self.REMOVE_REASON, scan=sid)
			self._emit("scan_removed", scan=sid, pieces=by_scan[sid], antes=antes)
		return {"scans": plan["scans"], "pieces": plan["pieces"]}

	def restore_scans(self, scan_ids) -> dict:
		"""Undo :meth:`remove_scans`: ``scan_restored`` per sheet, then each piece its last ``scan_removed`` discarded
		gets back its state (:meth:`undiscard`, ``desfaz``). Refused when the same file was imported again since (that
		new import must be removed first) or a sheet is not removed. Returns ``{scans, pieces}``."""
		sids = [str(x) for x in scan_ids]
		evs = self.events()
		todo = []
		for sid in sids:
			sc = self.model.scans.get(sid)
			if sc is None:
				raise StateError(f"folha desconhecida {sid}")
			if not sc.get("removida"):
				raise StateError(f"a folha {sid} não está apagada")
			other = self.scan_by_sha256(sc.get("sha256"))
			if other is not None and other != sid:
				raise StateError(f"esta folha voltou a ser importada ({other}, saco {self.model.scans[other].get('lote')}): "
								 "apaga essa importação primeiro")
			last = next((e for e in reversed(evs) if e.get("action") == "scan_removed" and e.get("scan") == sid), None)
			last = last or {}
			todo.append((sid, last.get("antes") or {}, [pid for pid in last.get("pieces") or []
														if pid in self.model.pieces and self.model.pieces[pid].estado == "descartada"]))
		out = []
		for sid, antes, pids in todo:
			self._emit("scan_restored", scan=sid, pieces=pids, desfaz=True)
			for pid in pids:
				a = antes.get(pid)
				if a is None:
					self.undiscard(pid)
				else:
					to, cell = a.get("estado") or "solta", _cell(a["cell"]) if a.get("cell") else None
					self._emit("piece_undiscarded", **self._undiscard_target(pid, to, cell), falsos_alarmes=a.get("falsos_alarmes") or [],
							   desfaz=True, scan=sid)
				out.append(pid)
		# a deleted import freed its numbers; when another sheet of the bag took them meanwhile, the restored sheet is
		# numbered after the bag's last number (same rule as an import)
		ren = []
		for sid, _a, _p in todo:
			lote = self.model.scans[sid].get("lote")
			if lote is None:
				continue
			mine = {q.n_no_lote for q in self.pieces.values() if q.scan_id == sid and q.n_no_lote is not None}
			used = {q.n_no_lote for q in self.pieces.values() if q.lote == lote and q.scan_id != sid
					and not self.scan_removed(q.scan_id) and q.n_no_lote is not None}
			if mine & used:
				self.set_lote([sid], lote, renumber=True)
				ren.append(sid)
		return {"scans": sids, "pieces": out, "renumeradas": ren}

	def mark_same_as(self, piece_id: str, other_id: str, *, motivo: str = "") -> dict:
		"""``piece_id`` is a re-scan of ``other_id`` (it leaves the loose pool; a section piece is not placed by its
		anchor). Idempotent (``{'action': 'noop'}`` when already a re-scan of ``other_id``); a re-scan of another
		piece is refused (:meth:`unmark_same_as` first). ``motivo``: free note stored in the event (only when given)."""
		p = self.piece(piece_id)
		self.piece(other_id)
		if piece_id == other_id:
			raise StateError("same_as precisa de duas peças diferentes")
		if p.same_as == other_id:
			return {"action": "noop", "piece": piece_id, "other": other_id}
		if p.same_as:
			raise StateError(f"{piece_id} já é um segundo scan de {p.same_as}: desfaz primeiro")
		extra = {"motivo": motivo} if motivo else {}
		return self._emit("same_as", piece=piece_id, other=other_id, **extra)

	def unmark_same_as(self, piece_id: str, *, motivo: str = "") -> dict:
		"""Undo :meth:`mark_same_as` (event ``same_as_cleared``, 2026-11-28): the piece is no longer a re-scan; a loose
		one is back in the pool. Nothing else changes (state, cell, section). Refused when it is not a re-scan."""
		p = self.piece(piece_id)
		if not p.same_as:
			raise StateError(f"{piece_id} não está marcada como segundo scan de outra peça")
		extra = {"motivo": motivo} if motivo else {}
		return self._emit("same_as_cleared", piece=piece_id, other=p.same_as, **extra)

	def fetch_listed(self, entries: list) -> dict:
		"""Log a "go fetch" list (compact: order, piece, cell, origin, decision, pair; since ronda 7 also the
		cross-check state ``encaixe`` (its ``estado``) and ``decision_antes_encaixe`` when present, so the effect
		of the rule can be measured from the log)."""
		keep = ("ordem", "piece", "cell", "origin", "decision", "pair", "decision_antes_encaixe")
		out = []
		for e in entries:
			row = {k: e.get(k) for k in keep if k in e}
			enc = e.get("encaixe")
			if isinstance(enc, dict) and enc.get("estado"):
				row["encaixe"] = enc["estado"]
			out.append(row)
		return self._emit("fetch_listed", entries=out)

	# ------------------------------------------------------------ derived (in memory)
	def _claimed_cells(self) -> set:
		return {p.celula for p in self.pieces.values() if p.estado == "posicao_conhecida" and p.celula}

	def pending_twins(self) -> list:
		"""[(placed Piece, twin cell)] with the twin cell not occupied (:meth:`Board.occupied`: empty or
		full in the photo only) and not already a known position. Cells where the die is not symmetric
		(:meth:`src.projeto.profile.PuzzleProfile.twin_exception`) ask nothing: the piece of the twin cell has another cut."""
		claimed = self._claimed_cells()
		out = []
		for p in sorted(self.pieces.values(), key=lambda q: q.id):
			if p.estado != "colocada" or p.celula is None:
				continue
			tw = self.profile.twin(*p.celula)
			if tw is None or tw in claimed or self.board.occupied(tw) or self.profile.twin_exception(*p.celula):
				continue
			out.append((p, tw))
		return out

	def holes(self) -> list:
		"""Not-occupied cells (:meth:`Board.occupied`) with >= 2 occupied 4-neighbours."""
		return [lc for lc, cell in self.board.iter_cells()
				if not self.board.occupied(lc) and self.board.n_occupied_neighbours(lc) >= 2]

	def _placeable_set(self) -> set:
		return {(p.id, p.celula) for p, _ in self.placeable_known_positions()}

	def placeable_known_positions(self) -> list:
		"""[(Piece, cell)] for ``posicao_conhecida`` pieces whose empty cell has an occupied neighbour."""
		out = []
		for p in sorted(self.pieces.values(), key=lambda q: q.id):
			if p.estado == "posicao_conhecida" and p.celula and not self.board.occupied(p.celula) \
					and self.board.n_occupied_neighbours(p.celula) >= 1:
				out.append((p, p.celula))
		return out

	def _emit_placeable(self, before: set) -> None:
		for p, cell in self.placeable_known_positions():
			if (p.id, cell) not in before:
				self._emit("position_placeable", piece=p.id, cell=cell)

	def missing_border_cells(self) -> list:
		"""Not-occupied border cells (flat sides from the profile; photo-only cells count as empty)."""
		return [lc for lc, cell in self.board.iter_cells()
				if not self.board.occupied(lc) and self.profile.is_border(*lc)]

	def loose_pieces(self, lote: Optional[int] = None) -> list:
		"""Pieces in the loose pool (``solta``/``emparelhada``, not a re-scan), optionally of one bag."""
		return [p for p in sorted(self.pieces.values(), key=lambda q: q.id)
				if p.estado in LOOSE_STATES and not p.same_as and (lote is None or p.lote == lote)]

	def stats(self) -> dict:
		"""Counts by piece state and by cell state/source, plus ``p_twin_placed``."""
		by_state = {s: 0 for s in PIECE_STATES}
		for p in self.pieces.values():
			by_state[p.estado] = by_state.get(p.estado, 0) + 1
		n_occ = sum(1 for lc, _ in self.board.iter_cells() if self.board.occupied(lc))
		n_foto = sum(1 for lc, _ in self.board.iter_cells() if self.board.unconfirmed(lc))
		n_todo = self.profile.cell_count() - n_occ
		pend = len(self.pending_twins())
		return {
			"pecas": len(self.pieces), "por_estado": by_state, "celulas": self.board.counts(),
			"celulas_ocupadas": n_occ, "celulas_so_foto": n_foto, "celulas_pista": len(self.hint_cells()),
			"n_por_colocar": n_todo, "gemeas_pendentes": pend,
			"p_twin_placed": (pend / n_todo) if n_todo else 0.0,
			"p_twin_placed_formula": f"len(pending_twins) / n_por_colocar = {pend} / {n_todo}",
			"pares": {s: sum(1 for t in self.pairs.values() if t.estado == s) for s in PAIR_STATES},
			"buracos": len(self.holes()), "borda_em_falta": len(self.missing_border_cells()),
			"seccoes_por_ancorar": sum(1 for s in self.sections.values() if not s.anchor.get("anchored")),
		}

	# ------------------------------------------------------------ invariants
	def check_invariants(self, disk: bool = False, events: Optional[list] = None) -> list:
		"""List of violated invariants (empty = all hold).

		board == replay(log); pieces' dynamic state == replay; false alarms == replay; a cell holds <= 1 piece; a
		``colocada`` piece has exactly one cell and that cell points back to it; ids unique;
		``n_no_lote`` unique within a bag; a piece's ``lote`` is its scan's ``lote``.
		With ``disk=True`` also ``board.json`` == replay (call after :meth:`save`).
		``events``: replay these instead of ``log.jsonl`` (the in-memory events of a speculative project,
		:class:`src.encaixe.especular.SpecProject`).
		"""
		errs = []
		try:
			# the parsed log is shared with every reader (``apply`` never changes a record): only the new lines are decoded
			rm = _replay_model(read_jsonl_cached(self.log_path) if events is None else events, self.profile)
		except Exception as e:  # noqa: BLE001 - a corrupt log is itself a violation
			return [f"replay falhou: {e}"]
		rb = rm.board
		if rb != self.board:
			errs.append("board != replay(log)")
		if rm.pieces_state() != self.model.pieces_state():
			errs.append("estado das peças != replay(log)")
		if rm.falsos_alarmes != self.model.falsos_alarmes:
			errs.append("falsos alarmes != replay(log)")
		if rm.propostas_recusadas != self.model.propostas_recusadas:
			errs.append("propostas recusadas != replay(log)")
		for pid, q in rm.pieces.items():
			p = self.model.pieces.get(pid)
			if p is not None and (p.scan_id, p.index_in_scan) != (q.scan_id, q.index_in_scan):
				errs.append(f"{pid}: folha {p.scan_id}#{p.index_in_scan} != replay(log) {q.scan_id}#{q.index_in_scan}")
		owner = {}
		for gid, sec in self.sections.items():
			for pid in sec.cells_local:
				if pid in owner:
					errs.append(f"{pid} em dois grupos {owner[pid]} e {gid}")
				owner[pid] = gid
			if sec.rot_local and set(sec.rot_local) != set(sec.cells_local):
				errs.append(f"{gid}: rot_local não cobre as mesmas peças que cells_local")
		for p in self.pieces.values():
			if p.estado == "em_seccao" and owner.get(p.id) != p.seccao_id:
				errs.append(f"{p.id} em_seccao do grupo {p.seccao_id} mas não está nas células desse grupo")
		if disk:
			fp = self.p("board.json")
			if os.path.exists(fp):
				with open(fp, encoding="utf-8") as f:
					if Board.from_dict(json.load(f)) != rb:
						errs.append("board.json != replay(log)")
		seen = {}
		for lc, cell in self.board.iter_cells():
			if cell["estado"] == "colocada":
				pid = cell["peca_id"]
				if pid in seen:
					errs.append(f"{pid} em duas células {seen[pid]} e {lc}")
				seen[pid] = lc
				p = self.pieces.get(pid)
				if p is None or p.estado != "colocada" or p.celula != lc:
					errs.append(f"célula {lc} aponta para {pid} que não está lá colocada")
			elif cell["peca_id"] is not None:
				errs.append(f"célula {lc} '{cell['estado']}' com peca_id {cell['peca_id']}")
			if cell["estado"] == "ocupada_legado" and cell["fonte"] not in (PHOTO_SOURCE, USER_SOURCE):
				errs.append(f"célula {lc} ocupada_legado com fonte {cell['fonte']!r} (só foto | tiago)")
		for p in self.pieces.values():
			if p.estado == "colocada" and seen.get(p.id) != p.celula:
				errs.append(f"{p.id} colocada sem célula consistente ({p.celula})")
			if p.same_as is not None and (p.same_as == p.id or p.same_as not in self.pieces):
				errs.append(f"{p.id}: same_as {p.same_as!r} não é outra peça do projeto")
			if p.pose_manual is not None:
				if p.estado != "colocada":
					errs.append(f"{p.id} com pose manual e estado '{p.estado}'")
				elif _cell(p.pose_manual.get("cell")) != p.celula:
					errs.append(f"{p.id}: pose manual da célula {p.pose_manual.get('cell')} != {p.celula}")
		ids = [ev["piece"]["id"] for ev in self.events() if ev["action"] == "piece_added"]
		if len(ids) != len(set(ids)):
			errs.append("ids de peça repetidos no log")
		num = {}
		for p in sorted(self.pieces.values(), key=lambda q: q.id):
			scan = self.model.scans.get(p.scan_id)
			if scan is None:
				errs.append(f"{p.id}: scan {p.scan_id} desconhecido")
			elif p.lote != scan.get("lote"):
				errs.append(f"{p.id}: lote {p.lote} != lote {scan.get('lote')} do scan {p.scan_id}")
			if p.lote is not None and not (scan or {}).get("removida"):     # a deleted import frees its numbers
				k = (p.lote, p.n_no_lote)
				if k in num:
					errs.append(f"lote {p.lote} nº {p.n_no_lote} repetido ({num[k]}, {p.id})")
				num[k] = p.id
		return errs
