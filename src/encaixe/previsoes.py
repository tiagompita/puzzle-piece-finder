"""Registo de previsões (ronda 2026-12-01, avaliação prospetiva; critérios em
``privado/prompts/2026-12-01-registo-previsoes.md``).

In every new state of the board the server writes, in the background, what the hole ranking predicts for each hole
(top-3 with cost, rotation, margin, rule / level) plus the look-ahead signals of the rank-1 candidate (cycle closure
ΔL, chain C, depth-2 ΔL2: the computation of ``tools/diagnostico/ceu/d1201_lookahead.py``, moved here), BEFORE the
answer is known, to ``projects/<id>/previsoes.jsonl`` (append only, outside the log, never read by the suggestion
engine). Later, the labeller derives from the log which cell got which piece (any way: a card, by hand, a twin, a
group) and labels the prediction that was current at that moment; the report compares each signal with the margin
on the same predictions. Nothing here changes a suggestion: a signal that passes the fixed criterion is only shown
as «pronto para decidir».

Layers: look-ahead (pure over a project + fit cache), :func:`predict` (one state), :class:`Registo` (full / delta
lines, append), :func:`read_states` (tolerant fold), :func:`timeline` (fills / rejections / truth from the log),
:func:`label` and :func:`report` (pure). No line of the log is ever written here."""
from __future__ import annotations

import hashlib
import json
import math
import os
import time
from typing import Optional

import numpy as np

from src.encaixe import fit
from src.leitura.shape import f_adjacent

__all__ = ["PREV_FILE", "FORMATO", "TOP_K", "BEAM", "MIN_ERROS", "BOOT", "SEED", "INFO_ACTIONS", "LookCtx", "LookWorld",
		   "lookahead", "code_version", "predict", "Registo", "append_line", "read_states", "timeline", "label",
		   "report", "auc", "pct_rank", "criterion", "prev_path", "SIGNALS"]

PREV_FILE = "previsoes.jsonl"
FORMATO = 1
TOP_K = 3                 # candidates kept per hole
BEAM = 3                  # depth-2 beam (as the ronda-12 evaluation)
CHEIO_CADA = 50           # a full line every this many delta lines (bounds what a broken delta can lose)
ND = 4                    # decimals kept for the floats of a line (the delta compares the rounded values)
MIN_ERROS = 20            # criterion: errors needed before a signal is judged
BOOT = 2000               # bootstrap replicas (paired by state)
SEED = 20261201
ASSENTE_EVENTOS = 3       # a fill is definitive after this many state-changing events ...
ASSENTE_MIN = 30.0        # ... or this many minutes of log
ROT_TOL_DEG = 45.0
SIGNALS = ("dL", "C", "dL2", "comb")
SIGNAL_LABELS = {"dL": "fecho de ciclo (ΔL)", "C": "cadeia (C)", "dL2": "profundidade 2 (ΔL2)",
				 "comb": "combinação (margem + ciclo)"}
# events that do not change what the ranking sees (board, pool, rejections, shapes): informative only
INFO_ACTIONS = frozenset({
	"hole_confirmed", "twin_confirmed", "fetch_listed", "position_placeable", "report", "report_closed", "report_edited",
	"report_reopened", "report_deleted", "report_restored", "holes_alta_resumed", "rejection_noted", "suspect_dismissed",
	"suspect_restored", "section_candidates_updated", "group_proposal_declined", "group_proposal_restored"})
_REJ = ("hole_rejected", "twin_rejected")
_ORIGEM = {"buraco": "buraco", "gemeo": "gemea", "gemea": "gemea", "teste": "teste", "imagem": "imagem", "manual": "mao", "mao": "mao",
		   "por_mao": "mao"}


def prev_path(project) -> str:
	return project.p(PREV_FILE)


# ================================================================ look-ahead (from d1201_lookahead.py, unchanged maths)
class LookCtx:
	"""Side costs (``fit.side_costs``, memoised per piece and side) and the joint combination of ``fit.joint_costs``
	over the pool ``items``; verified against ``fit.joint_costs`` (``tools/diagnostico/ceu/d1201_lookahead.py``)."""

	def __init__(self, pr, calib, cache, items, sigma: Optional[int] = None):
		self.pr, self.calib, self.cache = pr, calib, cache
		self.pa = fit.pool_arrays(items)
		self.pos = {pid: i for i, pid in enumerate(self.pa.ids)}
		self.sigma = fit.board_sigma(pr, cache, {})["sigma"] if sigma is None else sigma
		self.memo = {}
		self.fm = {}
		self.dirs = {}

	def side(self, pid, i):
		sds = self.cache.eroded(pid)
		fa = f_adjacent([s.kind for s in sds])
		return fit.HoleSide(piece_id=pid, direction="N", side=sds[i], f_adj=bool(fa[i]), strip=self.cache.strip(pid)[i])

	def cost(self, pid, i, several=False):
		"""(P, 4) cost of side i of piece pid against every pool side (fit.side_costs)."""
		k = (pid, i, several and self.calib.rms_max is not None)
		if k not in self.memo:
			self.memo[k] = fit.side_costs(self.side(pid, i), self.pa, self.calib, k[2])["cost"]
		return self.memo[k]

	def fmask(self, f_req):
		if f_req not in self.fm:
			h = fit.HoleQuery(cell=(0, 0), sides=[], f_required=f_req)
			self.fm[f_req] = fit._f_mask(h, self.pa, self.sigma) if self.calib.f_rule else np.ones((4, len(self.pa.ids)), bool)
		return self.fm[f_req]

	def joint(self, sides, f_req):
		"""``sides`` = [(pid, side_idx, direction)]: (J, rot) over the whole array (as fit.joint_costs); memoised in
		``self.jmemo`` (the caller clears it when the board changes: :func:`predict` does per state)."""
		key = (tuple(sides), f_req)
		jm = getattr(self, "jmemo", None)
		if jm is not None and key in jm:
			return jm[key]
		out = self._joint(sides, f_req)
		if jm is not None:
			jm[key] = out
		return out

	def _joint(self, sides, f_req):
		xs = [(self.sigma * fit.DIR_IDX[d]) % 4 for _p, _i, d in sides]
		C = [self.cost(p, i, len(sides) > 1) for p, i, _d in sides]
		P = len(self.pa.ids)
		best, arg = np.full(P, np.inf), np.zeros(P, int)
		fm = self.fmask(f_req)
		for r in range(4):
			Jr = np.mean(np.stack([C[k][:, (xs[k] + r) % 4] for k in range(len(C))]), 0)
			Jr = np.where(fm[r], Jr, np.inf)
			upd = Jr < best
			best, arg = np.where(upd, Jr, best), np.where(upd, r, arg)
		return best, arg

	def board_side(self, pid, d_from_piece):
		"""Side index of a placed piece facing direction ``d_from_piece`` (board_dirs of its placed pose)."""
		if pid not in self.dirs:
			sh = self.cache.shape(pid)
			th = fit.placed_theta(self.pr, pid)
			self.dirs[pid] = fit.board_dirs(sh, th) if (sh is not None and sh.ok and th is not None) else None
		dr = self.dirs[pid]
		return None if dr is None else dr[d_from_piece]

	def cand_side(self, rot, d):
		"""Side index of a candidate in rotation ``rot`` facing direction ``d`` (the convention of joint_costs)."""
		return (self.sigma * fit.DIR_IDX[d] + rot) % 4


def _best(J, idx):
	v = J[idx]
	fin = np.isfinite(v)
	if not fin.any():
		return None, None, None, []
	order = idx[fin][np.argsort(v[fin], kind="stable")]
	d1 = float(J[order[0]])
	d2 = float(J[order[1]]) if len(order) > 1 else None
	return d1, d2, (d2 / max(d1, fit.MIN_D1) if d2 is not None else None), order


class LookWorld:
	"""The board with some placed pieces removed (``removed``): occupancy and the placed sides of a cell."""

	def __init__(self, ctx, removed=()):
		self.ctx, self.removed = ctx, set(removed)
		self.pr = ctx.pr

	def empty(self, cell):
		prof = self.pr.profile
		if not prof.in_grid(*cell):
			return False
		b = self.pr.board[cell]
		if b["estado"] == "colocada":
			return b.get("peca_id") in self.removed
		if b["estado"] == "ocupada_legado" and b.get("fonte") != "foto":
			return False
		return True

	def placed_sides(self, cell):
		"""[(pid, side_idx, direction-from-cell)] of the placed neighbours with pose and shape (as fit.hole_queries)."""
		out = []
		for d in fit.DIRS:
			nb = (cell[0] + fit.STEP[d][0], cell[1] + fit.STEP[d][1])
			if not self.pr.profile.in_grid(*nb):
				continue
			bn = self.pr.board[nb]
			pid = bn.get("peca_id")
			if bn["estado"] != "colocada" or not pid or pid in self.removed:
				continue
			i = self.ctx.board_side(pid, fit.OPP[d])
			if i is None or self.ctx.cache.eroded(pid) is None:
				continue
			out.append((pid, i, d))
		return out

	def f_req(self, cell):
		return tuple(sorted(self.pr.profile.flat_directions(*cell)))


def lookahead(ctx, world, H, P, rotP, pool_idx):
	"""Signals of P at H (rotation rotP): {'dL', 'C', 'dL2', 'n_loop', 'n_chain', 'n_loop2'} (definitions in
	``privado/prompts/2026-12-01-encaixe-rapido-lookahead.md``, B)."""
	ipP = ctx.pos[P]
	poolN = pool_idx[pool_idx != ipP]
	loops, chains, d2terms = [], [], []
	for d in fit.DIRS:
		N = (H[0] + fit.STEP[d][0], H[1] + fit.STEP[d][1])
		if not world.empty(N) or N == H:
			continue
		others = world.placed_sides(N)
		pside = (P, ctx.cand_side(rotP, d), fit.OPP[d])
		fN = world.f_req(N)
		Jw, rw = ctx.joint(others + [pside], fN)
		d1w, _d2w, _mw, ordw = _best(Jw, poolN)
		if d1w is None:
			continue
		dLN = None
		if others:
			Jo, _ro = ctx.joint(others, fN)
			d1o = _best(Jo, poolN)[0]
			if d1o is not None:
				dLN = d1w - d1o
				loops.append(dLN)
		else:
			chains.append(d1w)
		terms = []
		for q in ordw[:BEAM]:
			Q = ctx.pa.ids[q]
			rq = int(rw[q])
			poolM = poolN[poolN != q]
			vals = []
			for e in fit.DIRS:
				M = (N[0] + fit.STEP[e][0], N[1] + fit.STEP[e][1])
				if M == H or not world.empty(M):
					continue
				oM = world.placed_sides(M)
				if not oM:
					continue
				fM = world.f_req(M)
				Jm, _ = ctx.joint(oM + [(Q, ctx.cand_side(rq, e), fit.OPP[e])], fM)
				Jmo, _ = ctx.joint(oM, fM)
				a, b = _best(Jm, poolM)[0], _best(Jmo, poolM)[0]
				if a is not None and b is not None:
					vals.append(a - b)
			if vals:
				terms.append(float(np.mean(vals)))
		if terms:
			d2terms.append((dLN if dLN is not None else 0.0) + min(terms))
	return {"dL": float(np.mean(loops)) if loops else None, "C": float(np.mean(chains)) if chains else None,
			"dL2": float(np.mean(d2terms)) if d2terms else None, "n_loop": len(loops), "n_chain": len(chains),
			"n_loop2": len(d2terms)}


# ================================================================ one state
_CODE = {}


def code_version() -> str:
	"""``fit.FIT_VERSION`` + the sha1 (10 hex) of ``src/encaixe/fit.py`` and this file: a prediction says which code made it."""
	if "v" not in _CODE:
		h = hashlib.sha1()
		here = os.path.dirname(os.path.abspath(__file__))
		for name in ("fit.py", "previsoes.py"):
			with open(os.path.join(here, name), "rb") as f:
				h.update(f.read().replace(b"\r\n", b"\n"))
		_CODE["v"] = f"{fit.FIT_VERSION}/{h.hexdigest()[:10]}"
	return _CODE["v"]


def _r(x):
	if x is None:
		return None
	x = float(x)
	return round(x, ND) if math.isfinite(x) else None


def _hole_brief(h: dict) -> dict:
	"""A hole of ``fit.rank_all()['holes']`` (rank_hole dict) or of the server's ``/api/holes`` rows -> the fields kept."""
	if "candidatas" in h:      # server row (Gui._hole_row)
		cands = [{"id": c["piece"], "J": c["J"], "rot": c["rot"], "theta": c.get("theta_deg"), "mrot": c.get("margem_rot"),
				  "amb": bool(c.get("rot_ambigua"))} for c in h.get("candidatas") or []]
		return {"cell": [int(h["cell"][0]), int(h["cell"][1])], "m": int(h["m"]), "zona": h.get("zona"),
				"regra": h.get("sugestao"), "conf": h.get("confianca"), "d1": _r(h.get("d1")), "d2": _r(h.get("d2")),
				"margem": _r(h.get("margem")), "atrib": h.get("atribuida"), "cadeia": h.get("cadeia_sem_fecho"),
				"top": [dict(c, J=_r(c["J"]), theta=_r(c["theta"]), mrot=_r(c["mrot"])) for c in cands[:TOP_K]]}
	cands = [{"id": c["id"], "J": _r(c["J"]), "rot": int(c["rot"]), "theta": _r(c.get("theta_deg")),
			  "mrot": _r(c.get("margem_rot")), "amb": bool(c.get("rot_ambigua"))} for c in h.get("candidates") or []]
	return {"cell": [int(h["cell"][0]), int(h["cell"][1])], "m": int(h["m"]), "zona": h.get("zone"),
			"regra": h.get("sugestao"), "conf": h.get("confidence"), "d1": _r(h.get("d1")), "d2": _r(h.get("d2")),
			"margem": _r(h.get("margin")), "atrib": h.get("assigned"), "cadeia": h.get("cadeia_sem_fecho"),
			"top": cands[:TOP_K]}


def _shape_gen(project) -> tuple:
	g = getattr(project, "_shape_gen", None)
	if g is None:
		return (None, 0, 0)
	return (id(g), len(g), sum(g.values()))


def predict(project, holes: list, *, cache, calib=None, sigma: Optional[int] = None, pause=None, look: bool = True,
			ctx_store: Optional[dict] = None) -> dict:
	"""The body of one state line: ``{'pool': [ids], 'buracos': [hole records], 'n_look': int, 'ctx_reusado': bool}``.
	``holes``: the ranking of THIS state of ``project`` (rank_hole dicts or server rows). The look-ahead runs for the
	rank-1 candidate of each hole with d1 <= ``t_abs`` (the population of the criterion; elsewhere ``la`` is None), on
	the same pool as the ranking (``fit.pool_items``), in the rotation shown (after the image order of an ambiguous
	rotation). ``pause()``: called before each hole (it may raise to abort). ``ctx_store``: a dict kept by the caller
	between states; the side costs of the previous state are reused while every pool piece is in it, the sigma is the
	same and no shape changed (costs are per candidate, so a superset pool gives the same numbers: the pool is a mask).
	Pure over the project: reads, never writes."""
	calib = calib or fit.calibration(project)
	recs = sorted((_hole_brief(h) for h in holes if "error" not in h), key=lambda r: tuple(r["cell"]))
	items = fit.pool_items(project, cache=cache)
	pool = [it.id for it in items]
	n_look, reused = 0, False
	if look and items:
		ctx = None
		gen = _shape_gen(project)
		if ctx_store is not None:
			old = ctx_store.get("ctx")
			sg = sigma if sigma is not None else fit.board_sigma(project, cache, {})["sigma"]
			if old is not None and ctx_store.get("gen") == gen and old.sigma == sg and all(p in old.pos for p in pool):
				ctx, reused = old, True
				ctx.pr, ctx.cache, ctx.dirs = project, cache, {}
			sigma = sg
		if ctx is None:
			ctx = LookCtx(project, calib, cache, items, sigma=sigma)
			if ctx_store is not None:
				ctx_store["ctx"], ctx_store["gen"] = ctx, gen
		ctx.jmemo = {}           # joint costs of this state (keyed by the sides: same sides, same numbers)
		world = LookWorld(ctx)
		idx = np.array(sorted(ctx.pos[p] for p in pool), int)
		for r in recs:
			if pause is not None:
				pause()
			r["la"] = None
			if not r["top"] or r["d1"] is None or calib.t_abs is None or r["d1"] > calib.t_abs:
				continue
			P = r["top"][0]["id"]
			if P not in ctx.pos:
				continue
			sig = lookahead(ctx, world, tuple(r["cell"]), P, int(r["top"][0]["rot"]), idx)
			r["la"] = {k: (_r(v) if k in ("dL", "C", "dL2") else int(v)) for k, v in sig.items()}
			n_look += 1
	else:
		for r in recs:
			r["la"] = None
	return {"pool": pool, "buracos": recs, "n_look": n_look, "ctx_reusado": reused}


# ================================================================ the file
def append_line(fp: str, rec: dict) -> int:
	"""Append one JSON line (flushed, fsync'ed); a previous incomplete last line (a crash mid-append) is closed with a
	newline first so the new one stays readable (the pattern of ``mesa.jsonl``). Returns the bytes written."""
	from src.projeto.state import read_retry
	lead = ""
	if os.path.exists(fp) and os.path.getsize(fp) > 0:
		def last_byte():
			with open(fp, "rb") as f:
				f.seek(-1, os.SEEK_END)
				return f.read(1)
		if read_retry(last_byte) != b"\n":
			lead = "\n"
	txt = lead + json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"
	with open(fp, "a", encoding="utf-8", newline="\n") as f:
		f.write(txt)
		f.flush()
		os.fsync(f.fileno())
	return len(txt.encode("utf-8"))


class Registo:
	"""Writer of state lines. The first line of a writer (server start, backfill) is ``cheio`` (every hole and the
	pool); the next ones are ``delta`` against the previous line of the same writer (``base_n`` / ``base_sig``): the
	holes that changed or appeared, the cells that stopped being holes (``removidos``) and the pool difference; one
	``cheio`` every :data:`CHEIO_CADA` lines, and whenever ``codigo`` / ``modo`` changes."""

	def __init__(self, fp: str, modo: str = "prospetivo", delta: bool = True):
		self.fp, self.modo, self.delta = fp, modo, delta
		self._last = None        # (log_n, log_sig, {cell: rec}, set(pool), codigo)
		self._since = 0
		self.lock = __import__("threading").Lock()

	def make(self, body: dict, *, log_n: int, log_sig: Optional[str], calib, segundos: Optional[float] = None,
			 extra: Optional[dict] = None) -> dict:
		cur = {tuple(r["cell"]): r for r in body["buracos"]}
		pool = set(body["pool"])
		code = code_version()
		head = {"formato": FORMATO, "modo": self.modo, "log_n": int(log_n), "log_sig": log_sig, "codigo": code,
				"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "t_abs": calib.t_abs, "margin_min": calib.margin_min,
				"margin_one": calib.margin_one, "n_buracos": len(cur), "n_pool": len(pool), "n_look": body.get("n_look", 0),
				"segundos": (None if segundos is None else round(float(segundos), 2))}
		if extra:
			head.update(extra)
		last = self._last
		full = (not self.delta or last is None or last[4] != code or self._since >= CHEIO_CADA)
		if full:
			line = dict(head, tipo="cheio", pool=sorted(pool), buracos=[cur[k] for k in sorted(cur)])
			self._since = 0
		else:
			_n, _s, prev, ppool, _c = last
			changed = [cur[k] for k in sorted(cur) if prev.get(k) != cur[k]]
			gone = [list(k) for k in sorted(prev) if k not in cur]
			line = dict(head, tipo="delta", base_n=last[0], base_sig=last[1], pool_mais=sorted(pool - ppool),
						pool_menos=sorted(ppool - pool), buracos=changed, removidos=gone)
			self._since += 1
		self._last = (int(log_n), log_sig, cur, pool, code)
		return line

	def write(self, line: dict) -> int:
		with self.lock:
			return append_line(self.fp, line)


def _iter_lines(fp: str, stats: dict):
	if not os.path.exists(fp):
		return
	with open(fp, "rb") as f:
		data = f.read()
	for raw in data.split(b"\n"):
		if not raw.strip():
			continue
		try:
			d = json.loads(raw)
		except ValueError:
			stats["partidas"] = stats.get("partidas", 0) + 1
			continue
		if not isinstance(d, dict) or d.get("formato") != FORMATO or "log_n" not in d:
			stats["invalidas"] = stats.get("invalidas", 0) + 1
			continue
		yield d


def read_states(fp: str, stats: Optional[dict] = None):
	"""Fold the lines of ``fp`` per ``modo`` (each writer's deltas follow its previous line): yields
	``{'modo', 'log_n', 'log_sig', 'codigo', 't_abs', 'pool': set, 'buracos': {cell: rec}, ...}`` per line, the dicts
	shared with the fold (copy what you keep). Tolerant: a broken line is skipped (``stats['partidas']``), a delta whose
	base is not the last folded state of its mode (``stats['sem_base']``) is skipped with every following delta of that
	mode until the next ``cheio``."""
	stats = stats if stats is not None else {}
	cur = {}
	for d in _iter_lines(fp, stats):
		modo = d.get("modo") or "prospetivo"
		if d.get("tipo") == "cheio":
			st = {"buracos": {tuple(r["cell"]): r for r in d.get("buracos", [])}, "pool": set(d.get("pool", []))}
		elif d.get("tipo") == "delta":
			prev = cur.get(modo)
			if prev is None or prev["log_n"] != d.get("base_n") or prev["log_sig"] != d.get("base_sig"):
				stats["sem_base"] = stats.get("sem_base", 0) + 1
				cur[modo] = None
				continue
			b = dict(prev["buracos"])
			for c in d.get("removidos", []):
				b.pop(tuple(c), None)
			for r in d.get("buracos", []):
				b[tuple(r["cell"])] = r
			st = {"buracos": b, "pool": (prev["pool"] - set(d.get("pool_menos", []))) | set(d.get("pool_mais", []))}
		else:
			stats["invalidas"] = stats.get("invalidas", 0) + 1
			continue
		for k in ("modo", "log_n", "log_sig", "codigo", "t_abs", "margin_min", "margin_one", "t", "segundos"):
			st[k] = d.get(k)
		st["modo"] = modo
		cur[modo] = st
		stats["linhas"] = stats.get("linhas", 0) + 1
		yield st


# ================================================================ truth from the log
def _placed_map(board) -> dict:
	return {(i + 1, j + 1): c.get("peca_id") for i, row in enumerate(board.cells) for j, c in enumerate(row)
			if c.get("estado") == "colocada" and c.get("peca_id")}


def timeline(project, events: Optional[list] = None, theta_of=None) -> dict:
	"""Replay ``events`` once and derive (``privado/prompts/2026-12-01-registo-previsoes.md`` §3):
	``fills`` [{i, cell, piece, origem, desfeito}] (a cell becoming ``colocada`` with a piece at event i; ``desfeito``
	when a later ``unplaced`` / ``section_unanchored`` with ``desfaz`` took it back), ``rejs`` [{i, cell, piece,
	desfeita}], ``changes`` (sorted indices of the state-changing events: not in :data:`INFO_ACTIONS`), ``final``
	{cell: {piece, theta, i_fill, definitivo}} (the occupant at the end, its board rotation and whether the placement
	settled: >= :data:`ASSENTE_EVENTOS` later state-changing events or >= :data:`ASSENTE_MIN` minutes of log).
	``events``: default ``project.events()`` (then the rotation is :func:`src.desenho.render.initial_theta` on ``project``, which
	is the end state); ``theta_of(pid, model)``: the rotation of a final occupant (tests)."""
	from src.projeto.state import Model, apply, undone_decisions
	if events is None:
		events = project.events()
	if theta_of is None:
		from src.desenho.render import initial_theta

		def theta_of(pid, _m):
			return initial_theta(project, pid)
	m = Model(project.profile)
	prev = {}
	fills, changes = [], []
	open_fill = {}       # (piece, cell) -> index in fills of the standing fill
	for i, ev in enumerate(events):
		apply(m, ev)
		a = ev.get("action")
		if a in INFO_ACTIONS:
			continue
		changes.append(i)
		cur = _placed_map(m.board)
		if cur == prev:
			continue
		if a == "placed":
			org = _ORIGEM.get(ev.get("origin"), ev.get("origin") or "outra")
		elif a == "section_anchored":
			org = "grupo"
		else:
			org = a
		for cell, pid in cur.items():
			if prev.get(cell) != pid:
				open_fill[(pid, cell)] = len(fills)
				fills.append({"i": i, "cell": cell, "piece": pid, "origem": org, "desfeito": False})
		for cell, pid in prev.items():
			if cur.get(cell) != pid:
				k = open_fill.pop((pid, cell), None)
				if k is not None and ev.get("desfaz") and a in ("unplaced", "section_unanchored"):
					fills[k]["desfeito"] = True
		prev = cur
	gone = undone_decisions(events)
	rejs = [{"i": i, "cell": tuple(ev["cell"]), "piece": ev.get("piece"), "desfeita": i in gone}
			for i, ev in enumerate(events) if ev.get("action") in _REJ and ev.get("cell") is not None]

	t_end = _ts(events[-1].get("t")) if events else None
	final = {}
	for cell, pid in prev.items():
		k = open_fill.get((pid, cell))
		i_f = fills[k]["i"] if k is not None else None
		after = (len(changes) - _bisect_right(changes, i_f)) if i_f is not None else None
		t_f = _ts(events[i_f].get("t")) if i_f is not None else None
		mins = (t_end - t_f) / 60.0 if (t_end is not None and t_f is not None) else None
		try:
			th = theta_of(pid, m)
		except Exception:  # noqa: BLE001 - no pose: the rotation is not labelled
			th = None
		final[cell] = {"piece": pid, "theta": th, "i_fill": i_f,
					   "definitivo": bool(i_f is not None and ((after or 0) >= ASSENTE_EVENTOS or (mins or 0) >= ASSENTE_MIN))}
	return {"fills": fills, "rejs": rejs, "changes": changes, "final": final, "n": len(events)}


def _bisect_right(a, x):
	import bisect
	return bisect.bisect_right(a, x)


def _ts(t):
	if not t:
		return None
	try:
		import datetime as _dt
		return _dt.datetime.fromisoformat(str(t)[:19]).timestamp()
	except ValueError:
		return None


# ================================================================ labelling (pure)
def _angdiff(a, b):
	return abs((float(a) - float(b) + 180.0) % 360.0 - 180.0)


def label(states, tl: dict, sigs: Optional[list] = None) -> dict:
	"""Label the predictions (§3 of the round file). ``states``: an iterable of folded states (:func:`read_states`),
	``tl``: :func:`timeline` of the CURRENT log, ``sigs``: the sha1 hex of every log line (a state whose ``log_sig``
	does not match the line ``log_n − 1`` of today's log is skipped: rewritten log). Returns ``{'amostras': [...],
	'contagens': {...}}``. A decision at event i uses the latest state with ``log_n <= i`` that is current at i (no
	state-changing event in [log_n, i)): never a state from after the decision."""
	import bisect
	changes = tl["changes"]
	decisions = []
	for f in tl["fills"]:
		if not f["desfeito"]:
			decisions.append({"i": f["i"], "cell": tuple(f["cell"]), "piece": f["piece"], "origem": f["origem"], "tipo": "fill"})
	for r in tl["rejs"]:
		if not r["desfeita"]:
			decisions.append({"i": r["i"], "cell": tuple(r["cell"]), "piece": r["piece"], "origem": "rejeicao", "tipo": "rej"})
	decisions.sort(key=lambda d: (d["i"], d["tipo"]))
	cnt = {"decisoes": len(decisions), "sem_previsao_atual": 0, "verdade_desconhecida": 0, "provisorias": 0,
		   "log_reescrito": 0, "nao_era_buraco": 0, "repetidas": 0}
	best = {}       # (modo, decision index in `decisions`) -> state snapshot of the hole (latest current state wins)
	dec_i = [d["i"] for d in decisions]
	for st in states:
		n = st["log_n"]
		if sigs is not None and n > 0 and (n > len(sigs) or sigs[n - 1] != st.get("log_sig")):
			cnt["log_reescrito"] += 1
			continue
		k = bisect.bisect_left(changes, n)
		nxt = changes[k] if k < len(changes) else tl["n"]         # first state-changing event at or after n
		lo, hi = bisect.bisect_left(dec_i, n), bisect.bisect_right(dec_i, nxt)
		for j in range(lo, hi):
			d = decisions[j]
			h = st["buracos"].get(d["cell"])
			best[(st["modo"], j)] = (st, None if h is None else json.loads(json.dumps(h)))
	out, seen = [], set()
	for j, d in enumerate(decisions):
		for modo in ("prospetivo", "retrospetivo"):
			got = best.get((modo, j))
			if got is None:
				if modo == "prospetivo":
					cnt["sem_previsao_atual"] += 1
				continue
			st, h = got
			if h is None:
				cnt["nao_era_buraco"] += 1
				continue
			key = (modo, st["log_n"], d["cell"])
			fin = tl["final"].get(d["cell"])
			truth = fin["piece"] if fin is not None else None
			top = h["top"][0]["id"] if h.get("top") else None
			if truth is None:
				if d["tipo"] == "rej" and top == d["piece"]:
					certo = False
				else:
					cnt["verdade_desconhecida"] += 1
					continue
			else:
				if not fin["definitivo"]:
					cnt["provisorias"] += 1
					continue
				certo = (top == truth)
			if key in seen:
				cnt["repetidas"] += 1
				continue
			seen.add(key)
			rot = None
			if certo and fin is not None and fin.get("theta") is not None and h["top"][0].get("theta") is not None:
				rot = _angdiff(h["top"][0]["theta"], fin["theta"]) < ROT_TOL_DEG
			la = h.get("la") or {}
			out.append({"modo": modo, "log_n": st["log_n"], "i": d["i"], "cell": list(d["cell"]), "origem": d["origem"],
						"verdade": truth, "top1": top, "certo": certo, "rot_certa": rot, "regra": h.get("regra"),
						"conf": h.get("conf"), "m": h.get("m"), "zona": h.get("zona"), "d1": h.get("d1"),
						"margem": h.get("margem"), "t_abs": st.get("t_abs"), "na_pool": (truth in st["pool"]) if truth else None,
						"dL": la.get("dL"), "C": la.get("C"), "dL2": la.get("dL2"), "codigo": st.get("codigo")})
	return {"amostras": out, "contagens": cnt}


# ================================================================ statistics and report (pure)
def auc(scores, labels):
	"""P(score of a correct > score of a wrong), ties 1/2 (higher score = more likely correct); None without both.
	Mann-Whitney with average ranks over ties (vectorised: the bootstrap calls it thousands of times)."""
	s = np.asarray(scores, float)
	y = np.asarray(labels, bool)
	npos, nneg = int(y.sum()), int((~y).sum())
	if npos == 0 or nneg == 0:
		return None
	_u, inv, counts = np.unique(s, return_inverse=True, return_counts=True)
	avg = np.cumsum(counts) - (counts - 1) / 2.0           # 1-based average rank of each distinct value
	rp = avg[inv.ravel()][y].sum()
	return float((rp - npos * (npos + 1) / 2.0) / (npos * nneg))


def pct_rank(x):
	x = np.asarray(x, float)
	o = np.argsort(np.argsort(x, kind="mergesort"), kind="mergesort")
	return (o + 0.5) / len(x)


def _score(rows, sig):
	"""Higher = more likely correct: −ΔL, −C, −ΔL2, the combination (mean percentile rank of log margin and −ΔL)."""
	if sig == "comb":
		a = pct_rank(np.log([r["margem"] for r in rows]))
		b = pct_rank(-np.array([r["dL"] for r in rows], float))
		return (a + b) / 2.0
	return -np.array([r[sig] for r in rows], float)


def criterion(rows: list, sig: str, boot: int = BOOT, seed: int = SEED) -> dict:
	"""Criterion of point 4 for one signal on ``rows`` (already the population: prospective, definitive, d1 <= t_abs):
	rows with the signal and the margin defined; ``estado`` = ``a_juntar`` (errors < :data:`MIN_ERROS`), ``pronto``
	(AUC − AUC margin > 0 and the lower 95 % bound of the state-paired bootstrap > 0) or ``nao_passa``."""
	need = "dL" if sig == "comb" else sig
	R = [r for r in rows if r.get(need) is not None and r.get("margem") is not None and r["margem"] > 0]
	y = np.array([bool(r["certo"]) for r in R], bool)
	n_err = int((~y).sum()) if len(R) else 0
	out = {"sinal": sig, "rotulo": SIGNAL_LABELS[sig], "n": len(R), "erros": n_err, "min_erros": MIN_ERROS}
	if not R:
		out.update(estado="a_juntar", auc=None, auc_margem=None)
		return out
	s = _score(R, sig)
	lm = np.log([r["margem"] for r in R])
	a_s, a_m = auc(s, y), auc(lm, y)
	out["auc"], out["auc_margem"] = a_s, a_m
	if a_s is not None and a_m is not None:
		out["dif"] = a_s - a_m
		groups = {}
		for k, r in enumerate(R):
			groups.setdefault(r["log_n"], []).append(k)
		keys = list(groups)
		rng = np.random.default_rng(seed)
		diffs, drop = [], 0
		for _ in range(boot):
			pick = rng.integers(0, len(keys), len(keys))
			ix = np.concatenate([groups[keys[q]] for q in pick])
			if sig == "comb":
				sub = [R[q] for q in ix]
				s_b = _score(sub, sig)
			else:
				s_b = s[ix]
			a1, a0 = auc(s_b, y[ix]), auc(lm[ix], y[ix])
			if a1 is None or a0 is None:
				drop += 1
				continue
			diffs.append(a1 - a0)
		if diffs:
			out["ic95_dif"] = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]
		out["replicas_descartadas"] = drop
	if n_err < MIN_ERROS:
		out["estado"] = "a_juntar"
	elif out.get("dif") is not None and out["dif"] > 0 and out.get("ic95_dif") and out["ic95_dif"][0] > 0:
		out["estado"] = "pronto"
	else:
		out["estado"] = "nao_passa"
	return out


def _tab(rows, key):
	out = {}
	for r in rows:
		k = r.get(key) if r.get(key) is not None else "sem"
		t = out.setdefault(str(k), {"n": 0, "certas": 0, "erros": 0, "fora_da_pool": 0, "rot_n": 0, "rot_erradas": 0})
		t["n"] += 1
		t["certas" if r["certo"] else "erros"] += 1
		if r.get("na_pool") is False:
			t["fora_da_pool"] += 1
		if r.get("rot_certa") is not None:
			t["rot_n"] += 1
			t["rot_erradas"] += int(not r["rot_certa"])
	for t in out.values():
		t["precisao"] = (t["certas"] / t["n"]) if t["n"] else None
	return out


def report(lab: dict, boot: int = BOOT) -> dict:
	"""The report of :func:`label`: per mode, tables by rule and by origin, and per signal the AUC against the margin
	on the same predictions; the criterion (point 4) only on the prospective population."""
	out = {"contagens": lab["contagens"], "modos": {}, "vies": (
		"As células fáceis rotulam-se primeiro: as que ficam vazias são as difíceis ou as de peças ainda não "
		"digitalizadas, por isso a precisão de hoje é otimista para o que falta.")}
	for modo in ("prospetivo", "retrospetivo"):
		rows = [r for r in lab["amostras"] if r["modo"] == modo]
		pop = [r for r in rows if r.get("d1") is not None and r.get("t_abs") is not None and r["d1"] <= r["t_abs"]]
		sec = {"n": len(rows), "erros": sum(1 for r in rows if not r["certo"]), "n_populacao": len(pop),
			   "por_regra": _tab(rows, "regra"), "por_origem": _tab(rows, "origem"),
			   "sinais": [criterion(pop, s, boot=boot) for s in SIGNALS]}
		if modo != "prospetivo":
			for c in sec["sinais"]:
				c["estado"] = "so_informacao"
		out["modos"][modo] = sec
	pro = out["modos"]["prospetivo"]["sinais"]
	out["estado"] = {c["sinal"]: c["estado"] for c in pro}
	return out
