"""Where on the board a piece belongs, from its picture alone (2026-12-22, ``docs/diagnostico/imagem/LOCALIZAR.md``).

The picture of the piece is compared with every cell of the art in the 4 rotations (:func:`src.imagem.locate.match_scores_many`:
correlation of the drawing, not a colour distance), and the piece gets a place when the best free cell is clearly better
than the second (``margem`` = 2nd score / 1st score, at least ``loc_margem`` of the zone of that cell in the profile).
Measured on the placed pieces with the colours of the art learned without them (:mod:`src.imagem.cores`, five parts): the 400 of the
mountain, the valley and the grass have their own cell first, against every cell of the board; the only 2 with a better place elsewhere
were pieces really in the wrong place (:func:`misplaced`).

What the picture says is checked against the shape before it is proposed (:func:`locate_pieces`): when the twin cell has a
placed piece, the free distance to it must not contradict (``D_CONTRADIZ``), and the mounted neighbours are checked by the
hole mould like any other proposal (``src.encaixe.query._cross_check``). The other way round, the picture keeps out of a hole the
pieces that clearly belong elsewhere (:func:`misfits`, read by :func:`src.encaixe.fit.rank_all`).

The scores of a piece over the art never change, only which cells are free does: they are made once for the whole art and
kept on disk (``render/localizar.npz``, a cache) and in memory per project, so a click costs nothing and an import only
pays for its own pieces (0.3 s each, in :data:`WORKERS` threads)."""

from __future__ import annotations

import hashlib
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import numpy as np

__all__ = ["CACHE_FILE", "D_CONFIRMA", "D_CONTRADIZ", "FORA_MARGEM", "FORA_RAZAO", "VERSAO", "ScoreMaps", "art_key", "free_cells",
		   "locate_pieces", "locate_pair", "pair_places", "group_places", "misfits", "misplaced", "usable_art", "picture_theta", "piece_scores", "rotations", "score_maps", "clear_cache"]

VERSAO = 2                       # of the scores on disk: raise it when match_scores_many or the rendering change
CACHE_FILE = ("render", "localizar.npz")
D_CONFIRMA = 0.70                # mm: free distance to the placed twin that confirms the place (the limit of the twins)
D_CONTRADIZ = 1.25               # mm: above it (or with other sides) the shape contradicts the picture
FORA_MARGEM = 2.0                # misplaced: margin of the other place ...
FORA_RAZAO = 3.0                 # ... and how much worse the picture is where the piece lies
ROTACAO_ERRADA = 1.0             # group_places: log score a piece pays where its picture is the right way up in another rotation
LOTE = 12                        # pieces compared with the art per lot (what a click may have to wait for) ...
GRAVA_S = 30.0                   # ... and how often they are written to disk while there are more to make
WORKERS = max(1, min(8, (os.cpu_count() or 2) - 1))

_STORES: dict = {}
_KEYS: dict = {}                 # (project, piece) -> (its Shape, the rest of its signature, _piece_key)
_THETA: dict = {}                # (crop, contour, scale, cell, art) -> picture_theta: one piece at one cell
_LOCK = threading.Lock()


def clear_cache() -> None:
	"""Forget the scores kept in memory (the file on disk stays)."""
	with _LOCK:
		_STORES.clear()
		_THETA.clear()


# ---------------------------------------------------------------- scores
def piece_scores(rgba, shape, art, mm_per_px: float) -> tuple:
	"""``(scores, rot)`` of a piece over the art: the best score of the 4 body-aligned rotations at every cell (float32
	``(rows, cols)``, inf where it cannot be compared) and which rotation gave it (uint8; the pose is
	``body_beta_deg(shape) + 90 * rot``)."""
	from src.imagem.locate import body_beta_deg, match_render, match_scores_many
	b = body_beta_deg(shape)
	sc = match_scores_many([match_render(rgba, shape, b + 90.0 * k, art, mm_per_px) for k in range(4)], art)
	return sc.min(0).astype(np.float32), sc.argmin(0).astype(np.uint8)


def art_key(profile, art) -> str:
	"""Signature of everything the scores depend on besides the piece: the art as it is compared (raster, colours, cell size)
	and :data:`VERSAO`."""
	from src.imagem.cores import as_scanned
	art = as_scanned(profile, art)
	h = getattr(art, "_loc_key", None)
	if h is None:
		s = hashlib.sha1(np.ascontiguousarray(art.lab[::7, ::7]).tobytes())
		s.update(repr((VERSAO, art.lab.shape, tuple(art.cell_px), tuple(art.canvas), float(art.l_shift), profile.rows,
					   profile.cols)).encode())
		for v in art.spread or ():
			s.update(np.ascontiguousarray(v).tobytes())
		h = s.hexdigest()[:16]
		try:
			art._loc_key = h
		except AttributeError:         # a frozen art object: computed again next time
			pass
	return h


def _piece_key(project, pid: str) -> str:
	"""Signature of the picture and the frame of a piece: its crop file, its contour and the scale of its sheet."""
	p = project.piece(pid)
	try:
		st = os.stat(project.p(p.crop_path)) if p.crop_path else None
	except OSError:
		st = None
	sh = project.shape(pid)
	rest = repr((None if st is None else (st.st_size, st.st_mtime_ns), round(project.piece_mm_per_px(pid), 6)))
	at = (os.path.abspath(project.path), pid)
	m = _KEYS.get(at)
	if m is not None and m[0] is sh and m[1] == rest:
		return m[2]
	h = hashlib.sha1(np.ascontiguousarray(np.asarray(sh.c, np.float32)).tobytes())
	h.update(rest.encode())
	k = h.hexdigest()[:16]
	with _LOCK:
		_KEYS[at] = (sh, rest, k)
	return k


class ScoreMaps:
	"""The scores of the pieces of a project over its art, in memory and in ``render/localizar.npz``."""

	def __init__(self, path: Optional[str], key: str, shape: tuple):
		self.path, self.key, self.grid = path, key, tuple(shape)
		self.data: dict = {}           # piece id -> (piece key, scores float16, rot uint8)
		self.lock = threading.Lock()   # of ``data``
		self.work = threading.Lock()   # one lot of new scores at a time (:meth:`_many`)
		self._read()

	def _read(self) -> None:
		if not self.path or not os.path.exists(self.path):
			return
		from src.projeto.state import read_retry

		def rd():
			with np.load(self.path, allow_pickle=False) as z:
				if str(z["key"]) != self.key or z["scores"].shape[1:] != self.grid:
					return None
				return [str(v) for v in z["ids"]], [str(v) for v in z["keys"]], z["scores"], z["rot"]
		try:
			r = read_retry(rd)
		except Exception:  # noqa: BLE001 - a cache: unreadable = empty
			r = None
		if r is not None:
			for i, pid in enumerate(r[0]):
				self.data[pid] = (r[1][i], r[2][i], r[3][i])

	def save(self) -> None:
		"""Write the file (a cache: any error only means computing again next time)."""
		if not self.path or not self.data:
			return
		from src.projeto.state import write_atomic
		with self.lock:
			ids = sorted(self.data)
			arr = dict(key=np.array(self.key), ids=np.array(ids), keys=np.array([self.data[i][0] for i in ids]),
					   scores=np.stack([self.data[i][1] for i in ids]), rot=np.stack([self.data[i][2] for i in ids]))
		try:
			write_atomic(self.path, lambda tmp: np.savez(tmp, **arr))
		except OSError:
			pass

	def _have(self, pid: str, k: str) -> Optional[tuple]:
		with self.lock:
			e = self.data.get(pid)
		return e if e is not None and e[0] == k else None

	def _keep(self, res, out: dict) -> None:
		new = {pid: e for pid, e in res if e is not None}      # the threads finish here: never with ``lock`` in hand
		out.update(new)
		with self.lock:
			self.data.update(new)

	def _many(self, todo: list, one, out: dict, write: bool, pause=None) -> None:
		"""Make the scores of ``todo`` in lots of :data:`LOTE` pieces, one lot at a time in the whole program: at the first
		start the list and the ranking of the holes both ask for the same pieces, and each takes from the other what it has
		just made instead of making it again. Written to disk every :data:`GRAVA_S` seconds, so closing the program loses
		little. ``pause()`` runs between two lots, with nothing in hand: until 2026-12-22 it ran inside the threads, so a click
		that needed a score waited for a lot that was waiting for the click (30 s per piece at the first start)."""
		from src.projeto import activity
		n, N, tick, t_save, made = 0, len(todo), activity.Throttle(every_n=10 ** 9, every_s=10.0), time.time(), 0
		with ThreadPoolExecutor(WORKERS) as ex:
			while todo:
				if pause is not None:
					pause()
				with self.work:
					lot = []
					while todo and len(lot) < LOTE:
						pid, k = todo.pop(0)
						e = self._have(pid, k)
						if e is None:
							lot.append((pid, k))
						else:
							out[pid] = e
					if lot:
						self._keep(ex.map(one, lot), out)
						made += len(lot)
				n = N - len(todo)
				if N > LOTE and n < N and tick(n, N):
					activity.get("progresso").info(f"peças comparadas com a imagem do puzzle: {n}/{N} ({tick.elapsed:.0f} s)")
				if write and lot and (not todo or time.time() - t_save >= GRAVA_S):
					self.save()
					t_save, made = time.time(), 0
		if write and made:
			self.save()

	def get(self, project, pids, art, *, pause=None, write: bool = True, limit: Optional[int] = None) -> dict:
		"""``{piece: (scores float32, rot)}``; only what is missing is computed (in :data:`WORKERS` threads; ``pause()``
		before each lot lets the GUI go first). ``limit``: with more than this many pieces to compute, none is and they
		are left out (a click never waits for the first run over the whole pool; the background pass makes them)."""
		out, todo = {}, []
		for pid in pids:
			k = _piece_key(project, pid)
			e = self._have(pid, k)
			if e is not None:
				out[pid] = e
			else:
				todo.append((pid, k))
		if todo and (limit is None or len(todo) <= limit):
			from src.imagem.cores import as_scanned
			art = as_scanned(project.profile, art)
			art._padded()                  # made once here: the threads only read it

			def one(t):
				pid, k = t
				rgba = project.crop_rgba(pid)
				if rgba is None:
					return pid, None
				s, r = piece_scores(rgba, project.shape(pid), art, project.piece_mm_per_px(pid))
				return pid, (k, s.astype(np.float16), r)
			if WORKERS > 1 and len(todo) > 2:
				self._many(todo, one, out, write, pause)
			else:
				if pause is not None:
					pause()
				self._keep([one(t) for t in todo], out)
				if write:
					self.save()
		return {pid: (e[1].astype(np.float32), e[2]) for pid, e in out.items()}


def score_maps(project, art) -> ScoreMaps:
	"""The :class:`ScoreMaps` of ``project`` (one per folder, shared by its speculative copies)."""
	path = project.p(*CACHE_FILE)
	k = (os.path.abspath(path), art_key(project.profile, art))
	with _LOCK:
		m = _STORES.get(k)
		if m is None:
			for old in [x for x in _STORES if x[0] == k[0]]:
				del _STORES[old]
			m = _STORES[k] = ScoreMaps(path, k[1], (project.profile.rows, project.profile.cols))
	return m


# ---------------------------------------------------------------- places
def free_cells(project, art, need_art: bool = True) -> np.ndarray:
	"""``(rows, cols)`` bool: cells a piece may go to: in a zone of the localisation (``loc_margem``), with art (unless
	``need_art`` is False), not occupied and not promised to a piece kept aside with a known place."""
	prof = project.profile
	out = np.zeros((prof.rows, prof.cols), bool)
	taken = {p.celula for p in project.pieces.values() if p.estado == "posicao_conhecida" and p.celula}
	for (l, c), _ in project.board.iter_cells():
		out[l - 1, c - 1] = (not project.board.occupied((l, c)) and (l, c) not in taken and (not need_art or art.has_art(l, c))
							 and prof.zone_locate(prof.zone_of(l, c)) is not None)
	return out


def _best(s: np.ndarray, ok: np.ndarray) -> Optional[tuple]:
	"""``(flat index, score, margin)`` of the best cell of ``ok``: the margin is against the second best of them."""
	v = np.where(ok & np.isfinite(s), s, np.inf).ravel()
	o = int(v.argmin())
	s1 = float(v[o])
	if not np.isfinite(s1):
		return None
	v[o] = np.inf
	s2 = float(v.min())
	return o, s1, (s2 / max(s1, 1e-6) if np.isfinite(s2) else float("inf"))


def _flat_counts(profile) -> np.ndarray:
	return np.array([[profile.n_flat_sides(l, c) for c in range(1, profile.cols + 1)] for l in range(1, profile.rows + 1)])


def _shape_check(project, pid: str, cell) -> dict:
	"""``{'forma': 'confirma' | 'duvida' | 'contradiz' | None, 'd1_mm', 'phi_deg', 'twin'}`` of a piece at ``cell`` against
	the piece placed in the twin cell (``forma`` None: no such piece, or the die is not symmetric there)."""
	from src.encaixe.twin import shape_distances
	prof = project.profile
	out = {"forma": None, "d1_mm": None, "phi_deg": None, "twin": None}
	tw = prof.twin(*cell)
	if tw is None or prof.twin_exception(*cell) or project.board[tw].get("estado") != "colocada":
		return out
	q = project.board[tw].get("peca_id")
	a, b = (project.shape(q) if q else None), project.shape(pid)
	if a is None or b is None or not a.ok or not b.ok:
		return out
	out["twin"] = q
	if a.cls != b.cls:
		out["forma"] = "contradiz"
		return out
	d, phi = shape_distances(a, [b])
	d, phi = float(d[0]), float(phi[0])
	out.update(d1_mm=d, phi_deg=phi, forma="confirma" if d <= D_CONFIRMA else ("contradiz" if d > D_CONTRADIZ else "duvida"))
	return out


def locate_pieces(project, pids, art, *, rejected=(), taken=(), pause=None, write: bool = True, limit: Optional[int] = None) -> tuple:
	"""``(places, refused)``: the place of each piece of ``pids`` that the picture decides.

	``places``: ``[{'piece', 'cell', 'theta_deg', 'score', 'margem', 'certa', 'forma', 'd1_mm', 'phi_deg', 'twin'}]``, one per
	cell (two pieces for the same cell: the better score stays); ``certa``: the margin reaches ``loc_certa`` of the zone or
	the shape of the placed twin confirms. ``refused``: the same records whose shape contradicts the place, for the list of
	what was left out. ``rejected``: ``{(piece, cell)}`` answered «não» by the user, left out of the search; ``taken``:
	cells other proposals already have (a piece whose best place is one of them has no place, never its second best).
	Pieces with another number of flat sides than the cell never go there."""
	from src.imagem.locate import body_beta_deg, wrap_deg
	prof = project.profile
	free = free_cells(project, art)
	taken = {(int(l), int(c)) for l, c in taken}
	pids = [p for p in pids if project.shape(p) is not None and project.shape(p).ok]
	if not pids or not free.any():
		return [], []
	maps = score_maps(project, art).get(project, pids, art, pause=pause, write=write, limit=limit)
	nf = _flat_counts(prof)
	no = {}
	for pid, cell in rejected:
		no.setdefault(pid, []).append(cell)
	best = {}
	for pid in sorted(maps):
		s, rot = maps[pid]
		sh = project.shape(pid)
		ok = free & (nf == int(sh.n_flat))
		for l, c in no.get(pid, ()):
			ok[int(l) - 1, int(c) - 1] = False
		b = _best(s, ok)
		if b is None:
			continue
		o, s1, m = b
		cell = (o // prof.cols + 1, o % prof.cols + 1)
		lim = prof.zone_locate(prof.zone_of(*cell))
		if m < lim["margem"] or cell in taken:
			continue
		r = {"piece": pid, "cell": cell, "score": s1, "margem": m, "certa": m >= lim["certa"],
			 "theta_deg": float(wrap_deg(body_beta_deg(sh) + 90.0 * int(rot.flat[o])))}
		if cell not in best or s1 < best[cell]["score"]:
			best[cell] = r
	places, refused = [], []
	for r in sorted(best.values(), key=lambda r: r["piece"]):
		r.update(_shape_check(project, r["piece"], r["cell"]))
		if r["forma"] == "confirma":
			r["certa"] = True
		(refused if r["forma"] == "contradiz" else places).append(r)
	return places, refused


def pair_places(project, art) -> tuple:
	"""``(ok, tl, tc, flat)`` for :func:`locate_pair`, the same for every pair of one state of the board: ``ok`` bool, X and
	its twin cell both free and cut alike; ``tl, tc`` the twin cell of X (0-based); ``flat`` the flat sides of X."""
	from src.imagem.locate import _twin_index
	prof = project.profile
	free = free_cells(project, art)
	Lt, Ct = _twin_index(prof)
	tl, tc = np.maximum(Lt, 0), np.maximum(Ct, 0)
	ok = (Lt >= 0) & free & free[tl, tc]
	for l, c in zip(*np.nonzero(ok)):
		if prof.twin_exception(l + 1, c + 1):
			ok[l, c] = False
	return ok, tl, tc, _flat_counts(prof)


def locate_pair(project, a: str, b: str, phi_deg: float, art, *, topk: int = 3, pause=None, write: bool = True,
				limit: Optional[int] = None, places: Optional[tuple] = None) -> Optional[dict]:
	"""The place of two loose twins together: A at X and B at the twin cell of X, both free, by the two pictures together
	(the product of the scores: their misfits add up).

	``{'cells': [{'cell', 'score', 'rank'}] (of A), 'margem', 'theta_a', 'theta_b', 'coerente'}`` or None when nothing can be
	compared; ``coerente``: the two rotations found apart agree with the way one shape fits over the other (``phi_deg``).
	``places``: :func:`pair_places` of this state of the board, made once for many pairs."""
	from src.imagem.locate import body_beta_deg, wrap_deg
	prof = project.profile
	maps = score_maps(project, art).get(project, [a, b], art, pause=pause, write=write, limit=limit)
	if a not in maps or b not in maps:
		return None
	(sa, ra), (sb, rb) = maps[a], maps[b]
	ok, tl, tc, flat = pair_places(project, art) if places is None else places
	ok = ok & (flat == int(project.shape(a).n_flat))
	tot = np.where(ok, sa * sb[tl, tc], np.inf)
	tot[~np.isfinite(tot)] = np.inf
	b0 = _best(tot, ok)
	if b0 is None:
		return None
	o, _, m = b0
	l, c = divmod(o, prof.cols)
	tha = float(wrap_deg(body_beta_deg(project.shape(a)) + 90.0 * int(ra[l, c])))
	thb = float(wrap_deg(body_beta_deg(project.shape(b)) + 90.0 * int(rb[tl[l, c], tc[l, c]])))
	want = tha + float(phi_deg) + float(prof.twin_rotation_deg())
	cells = [{"cell": [int(i) // prof.cols + 1, int(i) % prof.cols + 1], "score": float(tot.flat[i]), "rank": k}
			 for k, i in enumerate(np.argsort(tot, axis=None, kind="stable")[:topk], 1) if np.isfinite(tot.flat[i])]
	return {"cells": cells, "margem": m, "theta_a": tha, "theta_b": thb, "coerente": bool(abs(float(wrap_deg(thb - want))) < 45.0)}


def group_places(project, section, art, *, topk: int = 3, free: Optional[np.ndarray] = None, pause=None, write: bool = True,
				 limit: Optional[int] = 0) -> Optional[list]:
	"""Where a group of joined pieces goes, by all their pictures together: ``[{'cell0', 'rot', 'mirror', 'score', 'margin'}]`` (the
	form of ``Section.candidates``), best first, over the free cells and the 4 rotations of the group.

	A placement costs the mean misfit of its pieces (a piece that its picture turns another way round there pays
	``ROTACAO_ERRADA`` more; one over a cell without art says nothing, and at least half must have art); every piece
	needs a free cell (or the one it already lies on) with as many flat sides. ``score`` is the geometric mean of the scores and
	``margin`` how much the whole evidence, added up over the pieces, prefers this place to the next one (at most 99).
	Measured on the 66 groups already fixed on the board with art under them: 66 right (2026-12-22). ``[]``: it fits nowhere;
	None: a zone or art is missing, or scores of its pieces that ``limit`` does not let it make now. ``free``:
	:func:`free_cells` with ``need_art=False``, made once for many groups."""
	from src.imagem.locate import _rot_rc, body_beta_deg, wrap_deg
	from src.desenho.render import section_theta
	prof = project.profile
	if art is None or not any(prof.zone_locate(z) for z in prof.zones()):
		return None
	pids = sorted(section.cells_local)
	seen = [p for p in pids if project.piece(p).crop_path and project.shape(p) is not None and project.shape(p).ok]
	maps = score_maps(project, art).get(project, seen, art, pause=pause, write=write, limit=limit) if seen else {}
	if not seen or len(maps) < len(seen):
		return None
	free = free_cells(project, art, need_art=False) if free is None else free
	nf = _flat_counts(prof)
	R, C = prof.rows, prof.cols
	n, tot = len(pids), []
	for q in range(4):
		bad, cost, cnt = np.zeros((R, C), bool), np.zeros((R, C)), np.zeros((R, C))
		for p in pids:
			dr, dc = (int(v) for v in _rot_rc(*section.cells_local[p], 90 * q))
			ok = free.copy()
			at = project.piece(p).celula
			if at is not None and project.piece(p).estado == "colocada":
				ok[at[0] - 1, at[1] - 1] = True
			v = None
			if p in maps:
				ok &= nf == int(project.shape(p).n_flat)
				k = int(round(float(wrap_deg(section_theta(project, p, 90 * q, section=section) - body_beta_deg(project.shape(p)))) / 90.0)) % 4
				s, rot = maps[p]
				v = np.where(np.isfinite(s), np.log(np.maximum(s, 1e-6)) + np.where(rot == k, 0.0, ROTACAO_ERRADA), np.nan)
			to = (slice(max(0, -dr), min(R, R - dr)), slice(max(0, -dc), min(C, C - dc)))         # cells of (0, 0) ...
			fr = (slice(max(0, dr), min(R, R + dr)), slice(max(0, dc), min(C, C + dc)))           # ... and of this piece
			b = np.ones((R, C), bool)
			b[to] = ~ok[fr]
			bad |= b
			if v is not None:
				w = np.full((R, C), np.nan)
				w[to] = v[fr]
				f = np.isfinite(w)
				cost[f] += w[f]
				cnt += f
		tot.append(np.where(bad | (2 * cnt < n), np.inf, cost / np.maximum(cnt, 1)))
	T = np.stack(tot)
	order = np.argsort(T, axis=None, kind="stable")[:topk + 1]
	order = [int(o) for o in order if np.isfinite(T.flat[o])]
	out = []
	for i, o in enumerate(order[:topk]):
		nxt = T.flat[order[i + 1]] if i + 1 < len(order) else np.inf
		q, l, c = np.unravel_index(o, T.shape)
		out.append({"cell0": [int(l) + 1, int(c) + 1], "rot": 90 * int(q), "mirror": False, "score": round(float(np.exp(T.flat[o])), 3),
					"margin": round(float(np.exp(min(n * (nxt - T.flat[o]), np.log(99.0)))), 3)})
	return out


def misfits(project, pids, cells, art, *, pause=None, write: bool = True, limit: Optional[int] = None) -> dict:
	"""``{cell: {pieces}}``: the pieces of ``pids`` whose picture says they do not go to each empty cell of ``cells``: it is
	more than ``loc_razao`` (of the zone of the cell) times worse there than at the best free place of that piece. Every piece
	belongs somewhere free, so a piece that looks clearly better elsewhere is out, however well its sides fit. ``{}`` when no
	zone of the cells has the limit; a piece or a cell without a score (no crop, no art, or left out by ``limit``) is never out."""
	prof = project.profile
	lims = {}
	for cell in cells:
		z = prof.zone_locate(prof.zone_of(*cell))
		if z is not None and z["razao"] is not None:
			lims[tuple(int(v) for v in cell)] = z["razao"]
	pids = [p for p in pids if project.shape(p) is not None and project.shape(p).ok]
	if not lims or not pids:
		return {}
	free = free_cells(project, art)
	maps = score_maps(project, art).get(project, pids, art, pause=pause, write=write, limit=limit)
	ids = sorted(maps)
	if not ids:
		return {}
	S = np.stack([maps[p][0] for p in ids])
	S[~np.isfinite(S)] = np.inf
	nf, mine = _flat_counts(prof), np.array([int(project.shape(p).n_flat) for p in ids])
	best = np.full(len(ids), np.inf)
	for n in np.unique(mine):
		best[mine == n] = np.where((free & (nf == n))[None], S[mine == n], np.inf).min((1, 2))
	out = {}
	for (l, c), lim in lims.items():
		s = S[:, l - 1, c - 1]
		bad = np.isfinite(s) & (s > lim * best)
		if bad.any():
			out[(l, c)] = {ids[k] for k in np.flatnonzero(bad)}
	return out


def rotations(project, pids, cells, art, *, pause=None, write: bool = True, limit: Optional[int] = None) -> dict:
	"""``{cell: k}``: which way round the picture puts each piece of ``pids`` at each cell (int array in the order of
	``pids``: the pose is ``body_beta_deg(shape) + 90 * k``, -1 = not known), for the cells of the zones with
	``loc_rotacao``: right in the 400 placed pieces measured there (2 more were turned on the board, not in the picture;
	2026-12-22), so a side that only fits the other way round does not count."""
	prof = project.profile
	todo = [tuple(int(v) for v in c) for c in cells if (prof.zone_locate(prof.zone_of(*c)) or {}).get("rotacao") is not None]
	if not todo:
		return {}
	maps = score_maps(project, art).get(project, [p for p in pids if project.shape(p) is not None and project.shape(p).ok], art,
										pause=pause, write=write, limit=limit)
	if not maps:
		return {}
	K = np.full((len(pids), prof.rows, prof.cols), -1, np.int8)
	for i, p in enumerate(pids):
		if p in maps:
			K[i] = np.where(np.isfinite(maps[p][0]), maps[p][1].astype(np.int8), -1)
	return {(l, c): K[:, l - 1, c - 1].astype(int) for l, c in todo}


def picture_theta(project, pid: str, cell, art) -> Optional[float]:
	"""The board rotation of ``pid`` at ``cell`` that the picture gives (degrees), or None: a zone without ``loc_rotacao``,
	no art or picture there, or the next rotation less than ``loc_rotacao`` times worse. One cell (some 20 ms, kept in
	memory): for a piece placed without a known rotation, whose corners fit almost as well turned by a quarter."""
	from src.imagem.cores import as_scanned
	from src.imagem.locate import body_beta_deg, match_render, match_scores_many, wrap_deg
	prof = project.profile
	l, c = (int(v) for v in cell)
	lim = (prof.zone_locate(prof.zone_of(l, c)) or {}).get("rotacao")
	sh = project.shape(pid)
	if lim is None or art is None or sh is None or not sh.ok or not art.has_art(l, c):
		return None
	art = as_scanned(prof, art)
	k = (os.path.abspath(project.path), pid, _piece_key(project, pid), l, c, art_key(prof, art), lim)
	if k in _THETA:
		return _THETA[k]
	rgba, th = project.crop_rgba(pid), None
	if rgba is not None:
		b, only = body_beta_deg(sh), np.zeros((prof.rows, prof.cols), bool)
		only[l - 1, c - 1] = True
		s = match_scores_many([match_render(rgba, sh, b + 90.0 * r, art, project.piece_mm_per_px(pid)) for r in range(4)], art,
							  cells=only)[:, l - 1, c - 1]
		o = np.argsort(s, kind="stable")
		if np.isfinite(s[o[0]]) and s[o[1]] >= lim * s[o[0]]:
			th = float(wrap_deg(b + 90.0 * int(o[0])))
	with _LOCK:
		_THETA[k] = th
	return th


def usable_art(project):
	"""The art when the profile lets the picture place pieces (a zone with ``loc_margem``) and its file is here, else None."""
	from src.encaixe.query import _cached_art
	f = getattr(project.profile, "zone_locate", None)
	if not callable(f) or not any(f(z) for z in project.profile.zones()):
		return None
	try:
		return _cached_art(project.profile)
	except (OSError, ValueError):
		return None


def misplaced(project, art, pids=None) -> list:
	"""Placed pieces whose picture clearly belongs to another cell: ``[{'piece', 'cell', 'outra', 'margem', 'razao', 'forma'}]``.

	The whole art is searched (the other place may be taken by another piece in the wrong place too): the best cell has a
	margin >= :data:`FORA_MARGEM` and the picture is :data:`FORA_RAZAO` times worse where the piece lies. The twins have the last
	word: a piece with the shape of the twin of where it lies, or without the one of the other place, is not one (P0822, sky);
	``forma``: ``confirma`` when it has the shape of the other place. ``pids``: only these. Nothing is computed: only the pieces
	already compared with the art are looked at (every piece is while it is loose)."""
	prof = project.profile
	allc = np.array([[art.has_art(l, c) for c in range(1, prof.cols + 1)] for l in range(1, prof.rows + 1)])
	placed = [p for p in sorted(project.pieces) if project.pieces[p].estado == "colocada" and project.pieces[p].celula
			  and (pids is None or p in pids) and project.shape(p) is not None and project.shape(p).ok]
	out = []
	for pid, (s, _) in score_maps(project, art).get(project, placed, art, write=False, limit=0).items():
		l, c = project.pieces[pid].celula
		b = _best(s, allc & (_flat_counts(prof) == int(project.shape(pid).n_flat)))
		if b is None or not allc[l - 1, c - 1]:
			continue
		o, s1, m = b
		other = (o // prof.cols + 1, o % prof.cols + 1)
		ratio = float(s[l - 1, c - 1]) / max(s1, 1e-6)
		if other == (l, c) or m < FORA_MARGEM or ratio < FORA_RAZAO:
			continue
		there = _shape_check(project, pid, other)["forma"]
		if there != "contradiz" and _shape_check(project, pid, (l, c))["forma"] != "confirma":
			out.append({"piece": pid, "cell": [l, c], "outra": list(other), "margem": round(m, 3), "razao": round(ratio, 3),
						"forma": there})
	return sorted(out, key=lambda r: -r["razao"])
