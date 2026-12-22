"""Re-evaluate the loose-piece memory and write the "go fetch" list (``python -m src.encaixe.query``).

Usage::

	python -m src.encaixe.query [--lote N] [--no-image] [--project projects/alpes]

Order of signals (privado/estado-e-plano.md §0, privado/plano-m10-m12.md §3.2):

0. missing border cells: loose pieces with the right number of flat sides (corner: two
   adjacent F); if the twin cell holds a placed piece with a silhouette, ``find_twin``
   1-against-those candidates, else they are listed as ``candidata`` (only when at most
   ``MAX_MISSING_BORDER`` border cells are missing);
1. pending twins (``Project.pending_twins``): ``find_twin(placed piece, loose pieces)``;
2. pairs among loose pieces: ``find_twin`` loose↔loose for each loose piece without a
   proposal; only a mutual ``aceite`` becomes a pair (``register_pair`` + ``pair_locate``);
   already registered pairs are listed again;
3. every other loose piece whose picture has one clear place among the free cells (:mod:`src.imagem.localizar`, origin
   ``imagem``, 2026-12-22); the shape of the placed twin confirms it or throws it out (``suprimidas``);
4. known positions that became placeable;
5. sections not anchored (their stored top-3; sections made only of ``same_as`` re-scans are skipped);
6. the rest stays in memory (only counted).

Cross-check with the hole mould (R7_CRITERIOS §4.1, :func:`_cross_check`): every final entry
of origin ``gemeo`` / ``borda`` / ``par`` / ``imagem`` whose cell has a mounted neighbour is tested with
:func:`src.encaixe.fit.side_costs` against the neighbours' sides, in the predicted pose (the twin
pose chain; unknown pose -> the best of the 4 rotations, declared). An impossible side (T↔T,
B↔B, F off the border, chord above the cut) or a joint cost above
``calibration.buraco.t_abs`` gives ``encaixe.estado = 'incompativel'`` and demotes ``aceite``
to ``ambigua`` (``decision_antes_encaixe`` keeps the original); the proposal is never
dropped. ``encaixe`` = ``{estado: ok | incompativel | nao_testado, pose, m, J, t_abs, lados,
fit_version, motivo}``. Twin queries pass ``zone=profile.zone_of(*cell)`` (the image p90 of
that zone; a zone without a calibrated p90 never gives ``aceite``). Pairs: the two pictures together
(:func:`src.imagem.localizar.locate_pair`, at every query since 2026-12-22: the place stored in the log came from
a colour distance and was wrong in about half of them), never on a cell X with X or ``twin(X)`` occupied; the
entry of piece A carries X and the entry of piece B carries ``twin(X)``, none when the place is not clear.

A twin query whose only surviving candidate is a lone one (``find_twin`` ->
``single_candidate``, decision ``sem`` since 2026-11-01) is not listed (until 2026-12-21: with
``src.encaixe.twin.LONE_PROPOSED`` it is listed as ``ambigua``, ``candidata_unica``); it is kept for
review in ``fetch.json`` -> ``suprimidas`` and counted in the footer of ``fetch.md``. So is an ``ambigua`` twin / border
proposal whose cell lies in a zone without a calibrated ``dE_p90`` and whose first candidate's image dE on that cell is
above :data:`IMAGE_CONTRADICTS_DE` (:func:`_image_contradiction`, ronda 2026-12-02 «o céu parou»: sky pieces proposed for
valley cells, dE 54–77; the 278 placed true twin pairs in those zones never pass 22.6), and one whose first candidate
fails the zone's image test by rank (:mod:`src.imagem.imagerank`, zone «a testar») with a rank above
:data:`RANK_CONTRADICTS` (ronda 2026-12-16 «peças escuras»: P1848 at 81 % and P1890 at 8 % of the relva cells, both
fetched and rejected by Tiago for the colour; since the art is compared in the colours of the scanner, 2026-12-22, none of
the 400 placed pieces of montanha, vale and relva has a better cell in its zone, so the limit is 1 %).

Every entry with a piece also carries what the GUI / the printed sheet need to fetch it and
put it down (:func:`_enrich`): ``theta_deg`` (board pose of the loose piece, complex
convention of :mod:`src.leitura.shape`, positive = clockwise on screen, wrapped to (-180, 180]) and
``pose_known`` / ``pose_reason``; for a twin proposal the pose is the chain of
``src/encaixe/twin.py`` (``tests/test_twin_real.py`` "orientation chain"): registered board pose of
the placed query piece (:func:`src.desenho.render.registered_theta`; fallback the log
``theta_deg``) + ``phi_deg`` of the candidate + ``profile.twin_rotation_deg()``. Also
``scan_id``, ``crop_path``, ``clean_path`` (``render/clean/P####.png`` when it exists),
``twin_id`` / ``twin_cell`` (the placed piece in ``profile.twin(*cell)``), ``sheet``
(``render/sheets/S####_P####.jpg``: the numbered scan sheet with the piece highlighted,
rewritten only when its numbering changes) and ``ghost`` (the twin's contour as it will
look in the target cell: ``[[x, y], ...]`` in cell units, origin at the target cell centre,
x right / y down, <= ``GHOST_MAX_PTS`` points). Paths are relative to the project folder.

``src.encaixe.twin`` / ``src.imagem.locate`` / ``src.desenho.render`` are imported lazily (other milestone); tests
replace them in ``sys.modules``. :func:`run_query` is the callable entry point (future GUI).
``--lote N`` restricts the loose pieces examined to bag N (step 2 still searches the
partner among all loose pieces: a pair rarely shares a bag).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import glob
import json
import os
import sys
import threading
import time
from typing import Optional

import numpy as np

__all__ = ["ORIGIN_STEP", "CROSS_ORIGINS", "ENC_TAG", "MAX_MISSING_BORDER", "MAX_BORDER_CANDIDATES", "run_query", "write_fetch",
		   "load_fetch", "render_fetch_md", "ghost_contour", "wrap180", "GHOST_MAX_PTS", "mounted_neighbours", "fetch_group", "fit_check",
		   "regras_assinatura", "REGRAS_VERSAO", "main"]

CROSS_ORIGINS = ("gemeo", "borda", "par", "imagem")   # entries checked against the mounted neighbours (_cross_check)
ENC_TAG = "encaixe"                         # reasons written by _cross_check start with this word
ORIGIN_STEP = {"borda": 0, "gemeo": 1, "par": 2, "imagem": 3, "posicao_conhecida": 4, "seccao": 5}
_DECISION_RANK = {"aceite": 0, "colocavel": 0, "ambigua": 1, "proposto": 1, "confirmado": 0, "candidata": 2,
				  "por_ancorar": 2}
MAX_MISSING_BORDER = 8        # step 0 runs only when few border cells are missing (else it lists the whole pool)
MAX_BORDER_CANDIDATES = 12    # listed candidates per missing border cell without a twin silhouette
MODALITY = "silhueta_silhueta"
TOPK = 3
IMAGE_CONTRADICTS_DE = 30.0   # dE above which the image contradicts a twin in a zone without dE_p90 (2x the largest positive p90, R7)
RANK_CONTRADICTS = 0.01       # image rank above which a twin of a zone «a testar» is suppressed (= src.encaixe.twin.RANK_CONTRADICTS; 0.05 until
                              # 2026-12-22, when the art got the colours of the scanner; docs/diagnostico/gemeos/FORMA_E_IMAGEM.md)
MAPS_PER_CLICK = 6            # pieces compared with the whole art inside a click (an incremental run) at most: the rest waits for a full run
REGRAS_VERSAO = 3             # bump when a rule of the list changes without a constant or profile key changing
THUMB = 210                   # px, main image of a tile of fetch_<lote>.jpg (the twin beside it at half size)
TILE_CELLS = 1.8              # cells across THUMB (a piece with its tabs spans <= ~1.6 cells)
GHOST_MAX_PTS = 120           # points of the twin ghost contour in a fetch entry
SHEET_MAX_PX = 1400           # long side of render/sheets/*.jpg
SHEET_QUALITY = 80            # JPEG quality of the sheets (lowered in steps of 10 down to 50 if > SHEET_MAX_BYTES)
SHEET_MAX_BYTES = 250_000
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------- helpers
def _twin_api():
	from src.encaixe.twin import TwinItem, find_twin
	return _lazy_item_cls(TwinItem), find_twin


_LAZY_CLS = {}


def _lazy_item_cls(base):
	"""A :class:`src.encaixe.twin.TwinItem` whose ``rgba`` is read only when something uses it (2026-11-15, P0b A2): the twin
	step built an item with the crop of every loose and placed piece involved (≈ 500 PNG reads per re-query, ≈ 1 s),
	but only the candidates that reach the image test need it. Constructed with ``rgba`` = a callable that returns the
	crop; the value read is kept on the item. Same values as before for every reader."""
	cls = _LAZY_CLS.get(base)
	if cls is None:
		class LazyTwinItem(base):
			@property
			def rgba(self):
				v = self.__dict__.get("_rgba")
				if callable(v):
					v = v()
					self.__dict__["_rgba"] = v
				return v

			@rgba.setter
			def rgba(self, v):
				self.__dict__["_rgba"] = v
		LazyTwinItem.__name__ = base.__name__
		cls = _LAZY_CLS[base] = LazyTwinItem
	return cls


def _cl(v):
	return None if v is None else (int(v[0]), int(v[1]))


_ART_MEMO = {}          # 2026-12-16: {key: CellArt} (the art read once per file / registration, not once per query)
_ART_LOCK = threading.Lock()


def _cached_art(profile):
	""":meth:`src.imagem.locate.CellArt.load` of ``profile`` read once while the art file, its registration and the grid stay
	the same (2026-12-16). Every query read it again (≈ 0,3 s), and the new object made the image caches keyed by it
	(:mod:`src.imagem.imagerank`, ``id(art)``) miss: the twin image test ran its correlations over the whole art again on every
	«Encaixa» (≈ 1 s of the write, measured by the other AI on Windows). Read-only for the callers."""
	from src.imagem.locate import CellArt
	art = profile.art or {}
	fp = os.path.join(REPO, art.get("file") or "")
	try:
		st = os.stat(fp)
		stamp = (st.st_size, st.st_mtime_ns)
	except OSError:
		stamp = None
	key = (fp, stamp, json.dumps(art, sort_keys=True, default=str), profile.rows, profile.cols,
		   json.dumps(profile.cell_mm, sort_keys=True))
	with _ART_LOCK:
		a = _ART_MEMO.get(key)
	if a is None:
		a = CellArt.load(profile, REPO)
		with _ART_LOCK:
			_ART_MEMO.clear()
			_ART_MEMO[key] = a
	return a


class _Ctx:
	"""Per-run caches: TwinItems (shape + crop), art, call counters."""

	def __init__(self, project, use_image: bool):
		self.pr = project
		self.use_image = use_image
		self.items = {}
		self.notes = []
		self.suppressed = []
		self.art = None
		self.TwinItem, self.find_twin = _twin_api()
		self.poses = {}
		self.placements = None
		self.sheet_index = None
		self.sheet_index_dirty = False
		self.sheet_base = None       # (scan id, ingest.sheet_base) of the last sheet drawn: the next one is often of the same scan
		self.fit = None              # lazy hole-mould context of _cross_check (never saved to disk)
		self.write_maps = True       # the picture scores computed here are kept on disk (never by a speculative run)
		self.pair_places = None      # src.imagem.localizar.pair_places of this query (the board does not change during it)
		self.scan_labels = None      # {scan: [(piece, label)]}, for the signature of the numbered sheets
		self.maps = None             # {loose piece: its scores over the whole art} (:meth:`scores_of`)
		self.maps_limit = None       # pieces compared with the art in this run at most (None = all; MAPS_PER_CLICK in a click)
		if use_image:
			try:
				self.art = _cached_art(project.profile)
			except Exception as e:  # noqa: BLE001 - image is optional for the list, reported
				self.notes.append(f"arte indisponível ({type(e).__name__}: {e}); sem desempate pela imagem")

	def item(self, p):
		if p.id not in self.items:
			sh = self.pr.shape(p.id)
			pr, pid = self.pr, p.id
			rgba = (lambda: pr.crop_rgba(pid)) if self.use_image else None
			cell = p.celula if p.estado == "colocada" else None
			theta = p.theta_deg
			if theta is None and p.estado == "colocada":
				# legacy-section pieces have no log theta: the section + anchor rotation (as the board render)
				try:
					from src.desenho import render
					theta = render.initial_theta(self.pr, p.id)
				except Exception:  # noqa: BLE001 - the pose is optional (find_twin then tries the 4 rotations)
					theta = None
			self.items[p.id] = self.TwinItem(id=p.id, shape=sh, rgba=rgba, theta_deg=theta, cell=cell,
											 mm_per_px=self.pr.piece_mm_per_px(p.id), scores=lambda: self.scores_of(pid))
		return self.items[p.id]

	def scores_of(self, pid: str) -> Optional[tuple]:
		"""``(s, rot)`` of a loose piece over the whole art (:class:`src.imagem.localizar.ScoreMaps`), None when it is not made: a
		full query makes the ones of every loose piece at the first use (the step «imagem» needs them all anyway)."""
		if self.maps is None:
			self.maps = {}
			if self.localiza():
				from src.imagem import localizar
				pr = self.pr
				ids = [p.id for p in pr.pieces.values() if p.estado in ("solta", "emparelhada") and pr.shape(p.id) is not None and pr.shape(p.id).ok]
				self.maps = localizar.score_maps(pr, self.art).get(pr, ids, self.art, write=self.write_maps, limit=self.maps_limit)
		return self.maps.get(pid)

	def localiza(self) -> bool:
		"""The pieces of this project can be placed by their picture: there is art and a zone with ``loc_margem``."""
		prof = self.pr.profile
		f = getattr(prof, "zone_locate", None)
		return self.art is not None and callable(f) and any(f(z) for z in prof.zones())


def _zone_kw(pr, cell) -> dict:
	"""``{'zone': key}`` of ``cell`` in the profile (empty when the profile has no row zones)."""
	try:
		z = pr.profile.zone_of(*cell) if cell is not None else None
	except (AttributeError, ValueError):
		z = None
	return {"zone": z} if z is not None else {}


def _usable(pr, p) -> bool:
	return not p.flags.get("objeto_duplo") and pr.shape(p.id) is not None


def _rejected(pr) -> set:
	return {(pid, cell) for pid, cell, _ in pr.model.rejections}


def _corner_ok(cls: str) -> bool:
	return "FF" in (cls + cls[:1])


def _entry(pr, origin: str, piece_id: Optional[str], cell, decision: str, **kw) -> dict:
	p = pr.piece(piece_id) if piece_id else None
	e = {"origin": origin, "piece": piece_id, "lote": p.lote if p else None, "n_no_lote": p.n_no_lote if p else None,
		 "cell": list(cell) if cell else None, "decision": decision, "margin": None, "dE": None, "d1_mm": None,
		 "reasons": [], "query": None, "pair": None, "rank": None, "score": None, "phi_deg": None}
	e.update(kw)
	return e


def _suppressed(pr, origin: str, res: dict, cell, query_id: Optional[str]) -> Optional[dict]:
	"""Review record of a twin query not proposed because it had a lone candidate (None otherwise)."""
	sc = res.get("single_candidate")
	if not sc:
		return None
	p = pr.piece(sc["id"]) if sc["id"] in pr.pieces else None
	reason = next((r for r in res.get("reasons") or [] if r.startswith("candidata única")), "candidata única")
	return {"origin": origin, "query": query_id, "piece": sc["id"], "lote": p.lote if p else None,
			"n_no_lote": p.n_no_lote if p else None, "cell": list(cell) if cell else None, "candidate": dict(sc),
			"d1_mm": sc.get("d1_mm"), "decision_shape": res.get("decision_shape"), "reason": reason,
			"cand_ids": [sc["id"]]}


def _image_contradiction(pr, origin: str, res: dict, cell, query_id: Optional[str]) -> Optional[dict]:
	"""Review record of an ``ambigua`` twin / border proposal the image clearly contradicts (None otherwise): the cell is in
	a zone of the profile without a calibrated ``dE_p90`` (there the image never decides, so a sky piece on a valley cell was
	still «ambígua»), and the first candidate's image dE on that cell (``find_twin``'s 1-against-1 test) is above
	:data:`IMAGE_CONTRADICTS_DE`. Criterion fixed before measuring (privado/prompts/2026-12-02-ceu-parou.md): 0 of the 278
	placed true twin pairs in those zones above it (max 22.6); the 5 rejections of 2026-12-02 02:12-02:13 had 54-77."""
	if res.get("contraditas") and not res.get("candidates") and cell is not None:
		# zone with the twin decided by shape and image together (2026-12-22): every candidate was thrown out by the art
		c0 = res["contraditas"][0]
		p = pr.piece(c0["id"]) if c0["id"] in pr.pieces else None
		img = c0.get("image") or {}
		rk = img.get("rank") or {}
		reason = next((r for r in res.get("reasons") or [] if r.startswith("a imagem contradiz")), "a imagem contradiz")
		return {"origin": origin, "query": query_id, "piece": c0["id"], "lote": p.lote if p else None,
				"n_no_lote": p.n_no_lote if p else None, "cell": list(cell), "candidate": dict(c0), "d1_mm": c0.get("d1_mm"),
				"decision_shape": "ambigua", "reason": reason, "motivo": "imagem_contradiz", "dE": img.get("dE"),
				"posto": None if rk.get("pct") is None else float(rk["pct"]), "cand_ids": [c["id"] for c in res["contraditas"]]}
	if res.get("decision") != "ambigua" or cell is None:
		return None
	cands = res.get("candidates") or []
	if not cands:
		return None
	if "contraditas" in res:
		return None                   # the candidates left were already compared with the art, one by one
	c0 = cands[0]
	img = c0.get("image") or {}
	rk = img.get("rank") or {}
	if rk.get("pct") is not None and not rk.get("passa", True) and float(rk["pct"]) > RANK_CONTRADICTS:
		p = pr.piece(c0["id"]) if c0["id"] in pr.pieces else None
		reason = (f"a imagem contradiz: esta peça fica melhor noutras {100 * float(rk['pct']):.1f} % das células da zona "
				  f"(limite para suprimir {100 * RANK_CONTRADICTS:.1f} %; para passar {100 * float(rk.get('q') or 0):.1f} %)").replace(".", ",")
		return {"origin": origin, "query": query_id, "piece": c0["id"], "lote": p.lote if p else None,
				"n_no_lote": p.n_no_lote if p else None, "cell": list(cell), "candidate": dict(c0), "d1_mm": c0.get("d1_mm"),
				"decision_shape": res.get("decision_shape"), "reason": reason, "motivo": "imagem_contradiz",
				"dE": img.get("dE"), "posto": float(rk["pct"]), "cand_ids": _cand_ids(res)}
	de = img.get("dE")
	if de is None or not np.isfinite(de) or de <= IMAGE_CONTRADICTS_DE:
		return None
	prof = pr.profile
	try:
		z = prof.zone_of(*cell)
	except (AttributeError, ValueError, TypeError):
		return None
	zones = prof.zones() if hasattr(prof, "zones") else {}
	if z is None or (zones.get(z) or {}).get("dE_p90") is not None:
		return None
	p = pr.piece(c0["id"]) if c0["id"] in pr.pieces else None
	label = prof.zone_label(z) if hasattr(prof, "zone_label") else z
	reason = (f"a imagem contradiz: ΔE {float(de):.1f} > {IMAGE_CONTRADICTS_DE:.0f} na célula {tuple(cell)} "
			  f"(zona {label} sem p90: a imagem não confirma, mas aqui a cor é claramente outra)").replace(".", ",", 1)
	return {"origin": origin, "query": query_id, "piece": c0["id"], "lote": p.lote if p else None,
			"n_no_lote": p.n_no_lote if p else None, "cell": list(cell), "candidate": dict(c0), "d1_mm": c0.get("d1_mm"),
			"decision_shape": res.get("decision_shape"), "reason": reason, "motivo": "imagem_contradiz", "dE": float(de),
			"cand_ids": _cand_ids(res)}


def _cand_ids(res: dict) -> list:
	"""Ids of the top candidates of a twin query: the result changes if one of them leaves the pool."""
	return [c["id"] for c in res.get("candidates") or [] if c.get("id")]


def _from_candidate(pr, origin: str, res: dict, cell, query_id: Optional[str]) -> Optional[dict]:
	cands = res.get("candidates") or []
	if not cands or res.get("decision") not in ("aceite", "ambigua"):
		return None
	c0 = cands[0]
	img = c0.get("image") or {}
	# twin decided by shape and image together (2026-12-22): what the image said and whether anything else passed
	extra = ({"imagem": c0.get("imagem"), "posto": (img.get("rank") or {}).get("pct"), "candidata_unica": bool(res.get("candidata_unica"))}
			 if "contraditas" in res else {})
	return _entry(pr, origin, c0["id"], cell, res["decision"], margin=res.get("margin"), dE=img.get("dE"),
				  d1_mm=c0.get("d1_mm"), reasons=list(res.get("reasons") or []), query=query_id, rank=1,
				  score=c0.get("d1_mm"), phi_deg=None if c0.get("phi_deg") is None else float(c0["phi_deg"]),
				  cand_ids=_cand_ids(res), **extra)


def _list_order(e: dict) -> tuple:
	"""Order of the list: origin, decision, larger margin first (an ``aceite`` with nothing else to compare is the best
	of its kind, any other entry without a margin the last), piece."""
	m = e.get("margem_imagem") if e.get("origin") == "imagem" else e.get("margin")
	if not isinstance(m, (int, float)):
		m = float("inf") if e.get("decision") == "aceite" and e.get("candidata_unica") else 0.0
	return (ORIGIN_STEP.get(e["origin"], 9), _DECISION_RANK.get(e["decision"], 5), -m, e.get("piece") or "")


# ---------------------------------------------------------------- steps
def _step_border(ctx, loose, only_cells, proposed, rej) -> list:
	pr = ctx.pr
	missing = pr.missing_border_cells()
	if only_cells is not None:
		missing = [m for m in missing if m in only_cells]
	elif len(missing) > MAX_MISSING_BORDER:
		ctx.notes.append(f"passo 0 ignorado: {len(missing)} células de borda vazias (> {MAX_MISSING_BORDER})")
		return []
	out = []
	for m in missing:
		nf = pr.profile.n_flat_sides(*m)
		cands = [p for p in loose if _usable(pr, p) and p.n_flat == nf and (p.id, m) not in rej
				 and p.id not in proposed and (nf < 2 or _corner_ok(p.cls))]
		if not cands:
			continue
		tw = pr.profile.twin(*m)
		occ = pr.board[tw] if tw else None
		q = pr.piece(occ["peca_id"]) if occ and occ["estado"] == "colocada" else None
		if q is not None and pr.shape(q.id) is not None:
			res = ctx.find_twin(ctx.item(q), [ctx.item(p) for p in cands], profile=pr.profile, modality=MODALITY,
								art=ctx.art, topk=TOPK, **_zone_kw(pr, m))
			if "error" in res:
				ctx.notes.append(f"find_twin borda {m}: {res['error']}")
				continue
			s_ = _suppressed(pr, "borda", res, m, q.id)
			if s_:
				ctx.suppressed.append(s_)
			x_ = _image_contradiction(pr, "borda", res, m, q.id)
			if x_:
				ctx.suppressed.append(x_)
				continue
			e = _from_candidate(pr, "borda", res, m, q.id)
			if e:
				out.append(e)
				proposed.add(e["piece"])
		else:
			why = f"{nf} lado(s) F; gémea {tw} sem silhueta no índice"
			for p in cands[:MAX_BORDER_CANDIDATES]:
				out.append(_entry(pr, "borda", p.id, m, "candidata", reasons=[why]))
			if len(cands) > MAX_BORDER_CANDIDATES:
				ctx.notes.append(f"borda {m}: {len(cands)} candidatas, listadas {MAX_BORDER_CANDIDATES}")
	return out


def _twin_key(e: dict) -> tuple:
	"""Order between two placed pieces that want the same loose piece as twin: ``aceite`` first, then the smaller free
	distance, then the ids (so the list does not depend on the order of the queries)."""
	d = e.get("d1_mm")
	return (_DECISION_RANK.get(e.get("decision"), 5), float("inf") if d is None else float(d), str(e.get("query")))


def _step_twins(ctx, loose, only_cells, only_pieces, proposed, rej, prior: Optional[list] = None) -> list:
	"""Twins of the placed pieces among the loose ones, each loose piece proposed to one place only.

	2026-12-22: which place gets a piece that suits two is decided by the evidence (:func:`_twin_key`), not by the order of
	the queries: the first query used to keep the piece even when another place fitted it better (5 pieces of the real list,
	P2506 at 0,40 mm from one twin and 0,18 mm from the other). The place that loses it asks again without that piece, until
	nothing is disputed (stable assignment, the same whatever the order). ``prior``: entries kept from the previous list in
	an incremental run; one that loses its piece leaves the list and its place asks again too."""
	pr = ctx.pr
	pending = pr.pending_twins()
	todo = [(q, tw) for q, tw in pending
			if (only_cells is None and only_pieces is None) or (only_cells and tw in only_cells)
			or (only_pieces and q.id in only_pieces)]
	by_query = {q.id: (q, tw) for q, tw in pending}
	pool = [p for p in loose if _usable(pr, p)]
	no = {}                                       # {twin cell: pieces that may not go there}
	for pid, cell in rej:
		no.setdefault(tuple(cell), set()).add(pid)
	held = {e["piece"]: e for e in prior or [] if e.get("origin") == "gemeo" and e.get("query") in by_query
			and e.get("piece") in proposed}       # {loose piece: the entry that has it}
	fixed = set(proposed) - set(held)             # pieces of the other steps: never taken from them
	lost = {}                                     # {query: pieces a better place kept}
	todo = todo[::-1]
	while todo:
		q, tw = todo.pop()
		if pr.shape(q.id) is None:
			continue
		out = no.get(tw, ())
		mine = lost.get(q.id, ())
		cands = [p for p in pool if p.id not in fixed and p.id not in out and p.id not in mine]
		if not cands:
			continue
		res = ctx.find_twin(ctx.item(q), [ctx.item(p) for p in cands], profile=pr.profile, modality=MODALITY,
							art=ctx.art, topk=TOPK, **_zone_kw(pr, tw))
		if "error" in res:
			ctx.notes.append(f"find_twin {q.id}: {res['error']}")
			continue
		s_ = _suppressed(pr, "gemeo", res, tw, q.id)
		if s_:
			ctx.suppressed.append(s_)
		x_ = _image_contradiction(pr, "gemeo", res, tw, q.id)
		if x_:
			ctx.suppressed.append(x_)
			continue
		e = _from_candidate(pr, "gemeo", res, tw, q.id)
		if not e:
			continue
		h = held.get(e["piece"])
		if h is None or _twin_key(e) < _twin_key(h):
			held[e["piece"]] = e
			loser = h
		else:
			loser = e
		if loser is not None:
			lost.setdefault(loser["query"], set()).add(e["piece"])
			todo.append(by_query[loser["query"]])
	if prior is not None:
		kept = {id(e) for e in held.values()}
		prior[:] = [e for e in prior if e.get("origin") != "gemeo" or e.get("query") not in by_query
					or e.get("piece") not in proposed or id(e) in kept]
	old = {id(e) for e in prior or []}
	out = [e for e in held.values() if id(e) not in old]
	proposed.update(held)
	order = {q.id: i for i, (q, _) in enumerate(pending)}
	return sorted(out, key=lambda e: order[e["query"]])


def _cell_free_for_pair(pr, cell) -> bool:
	"""A pair may go to ``cell`` (piece A) and ``twin(cell)`` (piece B) only if both exist and are not occupied."""
	tw = pr.profile.twin(*cell) if pr.profile.in_grid(*cell) else None
	return tw is not None and not pr.board.occupied(tuple(cell)) and not pr.board.occupied(tw)


def _pair_place(ctx, a: str, b: str, phi_deg=None) -> Optional[dict]:
	""":func:`src.imagem.localizar.locate_pair` of two loose twins; None without art or when it cannot be compared now.
	``phi_deg``: how the contour of B turns onto the one of A (None: measured here, the log keeps the distance only)."""
	if ctx.art is None:
		return None
	try:
		from src.imagem import localizar
		if phi_deg is None:
			from src.encaixe.twin import shape_distances
			phi_deg = shape_distances(ctx.pr.shape(a), [ctx.pr.shape(b)])[1][0]
		if ctx.pair_places is None:
			ctx.pair_places = localizar.pair_places(ctx.pr, ctx.art)
		return localizar.locate_pair(ctx.pr, a, b, float(phi_deg), ctx.art, topk=TOPK, write=ctx.write_maps, limit=ctx.maps_limit,
									 places=ctx.pair_places)
	except Exception as ex:  # noqa: BLE001 - the pair is still listed, without a place, and the note says why
		ctx.notes.append(f"par {a}+{b}: lugar não calculado ({type(ex).__name__}: {ex})")
		return None


def _pair_entries(ctx, t, lote) -> list:
	"""One entry per piece of pair ``t``: A (``t.a``) goes to the cell X where the two pictures fit best together (X and
	``twin(X)`` free) and B (``t.b``) to ``twin(X)``, with their poses. Without a clear place (margin under ``loc_margem`` of
	the zone, or two rotations that contradict the shapes) the cell is None and the reason says so: a pair in the wrong
	place sends the user to fetch two pieces for nothing. In a project without art (or without ``loc_margem``), the first cell stored with the pair that is still free."""
	pr = ctx.pr
	prof = pr.profile
	out = []
	img = t.image or {}
	loc = _pair_place(ctx, t.a, t.b)
	cell, m, busy, stored = None, None, [], [_cl(c["cell"]) for c in (t.cells or []) if c.get("cell")]
	if loc is not None:
		x = tuple(loc["cells"][0]["cell"])
		lim = prof.zone_locate(prof.zone_of(*x)) or {}
		m = loc["margem"]
		clear = bool(lim) and m >= lim["margem"] and loc["coerente"]
		cell = x if clear else None
		how = ((f"as duas imagens juntas só batem com este sítio (margem {_fc(m)})" if clear else
				"a imagem não diz um lugar claro para o par" if loc["coerente"] else "as rotações pela imagem e pela forma não batem certo"))
	else:
		free = [x for x in stored if _cell_free_for_pair(pr, x)]
		busy = [x for x in stored if x not in free]
		cell = free[0] if (free and not ctx.localiza()) else None
		how = f"células {[list(x) for x in stored]}" if stored else None
	for a, b in ((t.a, t.b), (t.b, t.a)):
		if lote is not None and pr.piece(a).lote != lote and pr.piece(b).lote != lote:
			continue
		mine = cell if (cell is None or a == t.a) else prof.twin(*cell)
		why = [f"par com {b}"]
		if how:
			why.append(how)
		if busy:
			why.append(f"células já ocupadas (ou com a gémea ocupada), excluídas: {[list(x) for x in busy]}")
		if cell is None:
			why.append("sem célula livre compatível" + ("" if (stored or loc is not None) else " (ou consulta sem imagem)"))
		extra = {} if (loc is None or cell is None) else {"margem_imagem": m, "theta_img": loc["theta_a" if a == t.a else "theta_b"]}
		out.append(_entry(pr, "par", a, mine, t.estado, margin=t.margin, dE=img.get("dE"), d1_mm=t.d1_mm, query=b,
						  pair=t.id, score=t.d1_mm, reasons=why, **extra))
	return out


def _step_pairs(ctx, loose, only_pieces, proposed, lote) -> list:
	pr = ctx.pr
	in_pair = {x for t in pr.pairs.values() if t.estado != "rejeitado" for x in (t.a, t.b)}
	rej_pairs = {frozenset((t.a, t.b)) for t in pr.pairs.values() if t.estado == "rejeitado"}
	pool = [p for p in pr.loose_pieces() if _usable(pr, p) and p.id not in in_pair]
	pool_ids = {p.id for p in pool}
	queries = [p for p in loose if p.id in pool_ids and p.id not in proposed and (only_pieces is None or p.id in only_pieces)]
	res = {}

	def run(p):
		if p.id not in res:
			others = [q for q in pool if q.id != p.id and q.id not in proposed]
			res[p.id] = ctx.find_twin(ctx.item(p), [ctx.item(q) for q in others], profile=pr.profile,
									  modality=MODALITY, art=ctx.art, topk=TOPK) if others else {"decision": "sem"}
		return res[p.id]

	out = []
	done = set()
	for a in queries:
		if a.id in done:
			continue
		ra = run(a)
		if "error" in ra:
			ctx.notes.append(f"find_twin {a.id}: {ra['error']}")
			continue
		if ra.get("decision") != "aceite" or not ra.get("candidates"):
			continue
		bid = ra["candidates"][0]["id"]
		if bid in done or frozenset((a.id, bid)) in rej_pairs:
			continue
		rb = run(pr.piece(bid))
		if rb.get("decision") != "aceite" or not rb.get("candidates") or rb["candidates"][0]["id"] != a.id:
			continue
		c0 = ra["candidates"][0]
		loc = _pair_place(ctx, a.id, bid, c0.get("phi_deg"))
		cells = list(loc["cells"]) if loc is not None else []
		tid = pr.register_pair(a.id, bid, d1=c0.get("d1_mm"), margin=ra.get("margin"), image=c0.get("image"),
							   cells=cells)
		done.update((a.id, bid))
		proposed.update((a.id, bid))
	for t in sorted(pr.pairs.values(), key=lambda t: t.id):
		if t.estado != "rejeitado" and all(pr.piece(x).estado == "emparelhada" for x in (t.a, t.b)):
			out += _pair_entries(ctx, t, lote)
	return out


def _step_image(ctx, loose, entries, rej) -> list:
	"""The loose pieces without a proposal whose picture has one clear place (:func:`src.imagem.localizar.locate_pieces`): one entry
	of origin ``imagem`` each, ``aceite`` when the margin is large or the shape of the placed twin confirms, else ``ambigua``.
	Always worked out whole (the scores are kept, so it costs a fraction of a second): a cell that was taken or freed changes
	the margins of the others. A place the twin's shape contradicts goes to ``suprimidas``."""
	pr = ctx.pr
	if not ctx.localiza():
		return []
	from src.imagem import localizar
	busy = {e["piece"] for e in entries if e.get("piece")}
	taken = {_cl(e["cell"]) for e in entries if e.get("cell") and e.get("piece")}
	pids = [p.id for p in loose if _usable(pr, p) and p.id not in busy and p.estado == "solta"]
	places, refused = localizar.locate_pieces(pr, pids, ctx.art, rejected=rej, taken=taken, write=ctx.write_maps, limit=ctx.maps_limit)
	out = []
	for r in places:
		why = [f"a imagem só bate com este sítio (margem {_fc(r['margem'])} para o 2.º melhor lugar livre)" if np.isfinite(r["margem"])
			   else "a imagem só bate com este sítio"]
		if r["forma"] == "confirma":
			why.append(f"a forma confirma: é o corte da gémea já montada ({r['twin']}, {_fc(r['d1_mm'])} mm)")
		elif r["forma"] == "duvida":
			why.append(f"a forma não desmente, mas não é igual à da gémea já montada ({r['twin']}, {_fc(r['d1_mm'])} mm)")
		out.append(_entry(pr, "imagem", r["piece"], r["cell"], "aceite" if r["certa"] else "ambigua", d1_mm=r["d1_mm"],
						  phi_deg=r["phi_deg"], score=r["score"], rank=1, margem_imagem=float(min(r["margem"], 99.0)), forma=r["forma"],
						  theta_img=r["theta_deg"], reasons=why))
	for r in refused:
		p = pr.piece(r["piece"])
		ctx.suppressed.append({"origin": "imagem", "query": r["twin"], "piece": p.id, "lote": p.lote, "n_no_lote": p.n_no_lote,
							   "cell": list(r["cell"]), "d1_mm": r["d1_mm"], "decision_shape": "contradiz", "motivo": "forma_contradiz",
							   "reason": f"a imagem aponta para este sítio, mas a forma não é a da gémea já montada ({r['twin']}"
										 + (f", {_fc(r['d1_mm'])} mm)" if r["d1_mm"] is not None else ", outros lados)"), "cand_ids": [p.id]})
	return out


def mounted_neighbours(pr, cell) -> int:
	"""Orthogonal (4-)neighbours of ``cell`` inside the grid that Tiago really assembled: ``colocada``
	(border pieces included), or ``ocupada_legado`` whose source is ``tiago`` (``foto`` occupancy is a
	doubt and does not count). Diagonals never count; a side on the frame (outside the grid) is not a
	neighbour."""
	n = 0
	for nb in pr.board.neighbours(tuple(cell)):
		c = pr.board[nb]
		if c["estado"] == "colocada" or (c["estado"] == "ocupada_legado" and c.get("fonte") == "tiago"):
			n += 1
	return n


def fetch_group(pr, entry: dict) -> Optional[str]:
	"""``coloca_agora`` iff the entry's cell has >= 1 :func:`mounted_neighbours` (a placed orthogonal
	neighbour to verify the fit), else ``guarda_posicao`` (keep it in a small bag with its cell); None
	for entries without a cell. No exception by origin (Tiago's rule): a ``posicao_conhecida`` /
	``colocavel`` entry without a mounted neighbour is kept aside too."""
	if not entry.get("cell"):
		return None
	return "coloca_agora" if mounted_neighbours(pr, entry["cell"]) >= 1 else "guarda_posicao"


def _step_known(pr, lote) -> list:
	return [_entry(pr, "posicao_conhecida", p.id, cell, "colocavel", reasons=["vizinha ocupada"])
			for p, cell in pr.placeable_known_positions() if lote is None or p.lote == lote]


def _step_sections(pr) -> list:
	"""The groups without a place, each with its top 3: the ones of the picture on the board of now
	(:func:`src.encaixe.grupos.picture_places`, 2026-12-22), else the ones stored when the group was registered."""
	from src.encaixe import grupos
	out, pf = [], grupos.picture_free(pr)
	for s in sorted(pr.sections.values(), key=lambda s: s.id):
		if s.anchor.get("anchored"):
			continue
		if s.cells_local and all(pr.piece(pid).same_as for pid in s.cells_local):
			continue  # re-scan of pieces already in the project (page scanned twice): nothing to anchor
		cands = (grupos.picture_places(pr, s.id, pf) if pf is not None else None) or s.candidates[:3]
		cell = _cl(cands[0].get("cell0")) if cands and cands[0].get("cell0") else None
		out.append(_entry(pr, "seccao", None, cell, "por_ancorar", section=s.id, candidates=cands,
						  margin=cands[0].get("margin") if cands else None,
						  reasons=[f"{len(s.cells_local)} peças; top-3 {[(c.get('cell0'), c.get('rot')) for c in cands]}"]))
	return out


# ---------------------------------------------------------------- pose, ghost, sheet of an entry
def wrap180(a: float) -> float:
	"""Angle in degrees wrapped to (-180, 180]."""
	w = float(a) % 360.0
	return w - 360.0 if w > 180.0 else w


def _pose(ctx, pid: str) -> Optional[dict]:
	"""Board pose of a placed piece ``{theta_deg, pivot_mm, dx_mm, dy_mm, source}`` (None if unknown).

	Same source as :func:`src.desenho.render.registered_theta` (the ``render/placements.json`` entry
	when its key still matches, else a corner registration without the image), plus the
	translation needed by the ghost; fallback: the log ``theta_deg`` about the body centre.
	"""
	if pid in ctx.poses:
		return ctx.poses[pid]
	pr = ctx.pr
	p = pr.piece(pid)
	out = None
	try:
		from src.desenho import render
		if p.estado == "colocada" and p.celula is not None:
			if ctx.placements is None:
				ctx.placements = render.load_placements(pr)["placements"]
			e = ctx.placements.get(pid)
			if e is None or e.get("key") != render._entry_key(pr, pid):
				e = render.register_piece(pr, pid, art=None, image=False)
				how = "registo (cantos, sem imagem)"
			else:
				how = "registo"
			if "error" not in e:
				out = {"theta_deg": float(e["theta_deg"]), "pivot_mm": [float(v) for v in e["pivot_mm"]],
					   "dx_mm": float(e.get("dx_mm") or 0.0), "dy_mm": float(e.get("dy_mm") or 0.0), "source": how}
	except Exception as ex:  # noqa: BLE001 - render is optional for the list; fall back to the log, reported
		ctx.notes.append(f"registo de {pid} indisponível ({type(ex).__name__}: {ex})")
	if out is None and p.theta_deg is not None:
		sh = pr.shape(pid)
		piv = _body_center(sh)
		out = {"theta_deg": float(p.theta_deg), "pivot_mm": None if piv is None else [float(v) for v in piv],
			   "dx_mm": 0.0, "dy_mm": 0.0, "source": "log"}
	ctx.poses[pid] = out
	return out


def _body_center(sh):
	"""Body centre (mean of the 4 corners) of a Shape, else its contour mean; None without a shape."""
	if sh is None:
		return None
	if getattr(sh, "ok", False) and len(getattr(sh, "corners", [])) == 4:
		return np.asarray(sh.c, float)[np.asarray(sh.corners, int)].mean(0)
	return np.asarray(sh.c, float).mean(0)


def ghost_contour(shape, pose: dict, profile, max_pts: int = GHOST_MAX_PTS, rot_deg: Optional[float] = None) -> Optional[list]:
	"""Contour of a placed piece moved to its twin cell, in cell units about that cell's centre.

	Board pose of the placed piece: ``R(theta) (c - pivot) + d`` about its own cell centre;
	the twin cell sees it turned by ``profile.twin_rotation_deg()`` about the centre, so the
	ghost is ``R(rot) (R(theta) (c - pivot) + d)``, divided by ``cell_mm`` (x by w, y by h).
	Returns ``[[x, y], ...]`` (<= ``max_pts`` points, 4 decimals) or None. ``rot_deg`` replaces the twin rotation
	(``0``: the piece's own outline in its own cell, the «por confirmar» drawing of the new GUI, F1d).
	"""
	from src.leitura.shape import transform_contour
	if shape is None or pose is None:
		return None
	c = np.asarray(shape.c, float).reshape(-1, 2)
	if len(c) < 3:
		return None
	piv = np.asarray(pose["pivot_mm"], float) if pose.get("pivot_mm") is not None else _body_center(shape)
	rot = float(profile.twin_rotation_deg()) if rot_deg is None else float(rot_deg)
	g = transform_contour(c - piv, float(pose["theta_deg"]) + rot, center=(0.0, 0.0))
	d = transform_contour(np.array([[pose.get("dx_mm") or 0.0, pose.get("dy_mm") or 0.0]]), rot, center=(0.0, 0.0))
	g = g + d
	idx = np.unique(np.linspace(0, len(g), min(max_pts, len(g)), endpoint=False).astype(int))
	g = g[idx] / np.array([float(profile.cell_mm["w"]), float(profile.cell_mm["h"])])
	return [[round(float(x), 4), round(float(y), 4)] for x, y in g]


def _scan_labels(pr) -> dict:
	"""``{scan: [(piece, printed label)]}`` of every sheet, in one pass over the pieces."""
	from src.leitura.ingest import piece_label
	out = {}
	for p in pr.pieces.values():
		out.setdefault(p.scan_id, []).append((p.id, piece_label(p)))
	return out


def _sheet_signature(pr, scan_id: str, pid: str, labels: Optional[dict] = None) -> str:
	labs = sorted((_scan_labels(pr) if labels is None else labels).get(scan_id, []))
	return json.dumps([pid, SHEET_MAX_PX, labs], separators=(",", ":"))


def _sheet(ctx, pid: str, write: bool) -> Optional[str]:
	"""``render/sheets/<scan>_<pid>.jpg`` (project-relative): the numbered sheet of the piece's scan with
	the piece highlighted; written only when missing or when the scan's numbering changed."""
	pr = ctx.pr
	p = pr.piece(pid)
	rel = f"render/sheets/{p.scan_id}_{pid}.jpg"
	fp = pr.p(*rel.split("/"))
	if ctx.sheet_index is None:
		ix = pr.p("render", "sheets", "index.json")
		ctx.sheet_index = {}
		if os.path.exists(ix):
			try:
				with open(ix, encoding="utf-8") as f:
					ctx.sheet_index = json.load(f)
			except (OSError, ValueError):
				ctx.sheet_index = {}
	if ctx.scan_labels is None:
		ctx.scan_labels = _scan_labels(pr)
	sig = _sheet_signature(pr, p.scan_id, pid, ctx.scan_labels)
	if os.path.exists(fp) and ctx.sheet_index.get(rel) == sig:
		return rel
	if not write:
		return rel if os.path.exists(fp) else None
	import cv2
	from src.leitura.ingest import sheet_base, sheet_overlay
	try:
		if ctx.sheet_base is None or ctx.sheet_base[0] != p.scan_id:
			ctx.sheet_base = (p.scan_id, sheet_base(pr, p.scan_id, max_px=SHEET_MAX_PX))
		img = sheet_overlay(pr, p.scan_id, highlight=pid, base=ctx.sheet_base[1])
	except (ValueError, OSError) as ex:
		ctx.notes.append(f"folha de {pid} ({p.scan_id}) não gerada: {ex}")
		return None
	q = SHEET_QUALITY
	while True:
		ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
		if not ok or len(buf) <= SHEET_MAX_BYTES or q <= 50:
			break
		q -= 10
	if not ok:
		ctx.notes.append(f"folha de {pid}: falha a codificar")
		return None
	os.makedirs(os.path.dirname(fp), exist_ok=True)
	buf.tofile(fp)
	ctx.sheet_index[rel] = sig
	ctx.sheet_index_dirty = True
	return rel


def _save_sheet_index(ctx) -> None:
	if getattr(ctx, "sheet_index_dirty", False):
		with open(ctx.pr.p("render", "sheets", "index.json"), "w", encoding="utf-8", newline="\n") as f:
			json.dump(ctx.sheet_index, f, ensure_ascii=False, indent=0, sort_keys=True)


def _enrich(ctx, e: dict, write: bool) -> dict:
	"""Add the pose / image / sheet / ghost fields to entry ``e`` (in place; see the module docstring)."""
	pr = ctx.pr
	prof = pr.profile
	pid = e.get("piece")
	p = pr.piece(pid) if pid and pid in pr.pieces else None
	cell = _cl(e.get("cell"))
	tw_cell = prof.twin(*cell) if cell is not None else None
	twin_id = None
	if e.get("origin") in ("gemeo", "borda") and e.get("query") and e["query"] in pr.pieces:
		twin_id = e["query"]
	elif tw_cell is not None:
		occ = pr.board[tw_cell]
		if occ.get("estado") == "colocada" and occ.get("peca_id"):
			twin_id = occ["peca_id"]
	tp = pr.piece(twin_id) if twin_id else None
	if tp is not None and tp.celula is not None:
		tw_cell = tuple(tp.celula)
	e.update(scan_id=p.scan_id if p else None, crop_path=p.crop_path if p else None, clean_path=None,
			 twin_id=twin_id, twin_cell=list(tw_cell) if tw_cell else None, sheet=None, ghost=None)
	if p is not None and os.path.exists(pr.p("render", "clean", f"{pid}.png")):
		e["clean_path"] = f"render/clean/{pid}.png"
	# pose of the loose piece on the board
	theta, why = None, None
	tpose = _pose(ctx, twin_id) if tp is not None and tp.estado == "colocada" else None
	if p is None:
		why = "sem peça"
	elif e.get("origin") in ("gemeo", "borda") and e.get("query"):
		if e.get("phi_deg") is None:
			why = "pose desconhecida: phi da candidata em falta"
		elif tpose is None:
			why = f"pose desconhecida: {twin_id} sem registo nem theta no log"
		else:
			theta = tpose["theta_deg"] + float(e["phi_deg"]) + float(prof.twin_rotation_deg())
			why = f"theta {twin_id} ({tpose['source']}) + phi + rotação do gémeo"
	elif e.get("theta_img") is not None:
		theta, why = float(e["theta_img"]), "pela imagem"
		if e.get("origin") == "imagem" and e.get("phi_deg") is not None and tpose is not None:
			# the shape of the placed twin gives the same pose finer (the picture only knows the 4 quarter turns)
			fine = tpose["theta_deg"] + float(e["phi_deg"]) + float(prof.twin_rotation_deg())
			if abs(wrap180(fine - theta)) < 45.0:
				theta, why = fine, f"theta {twin_id} ({tpose['source']}) + phi + rotação do gémeo"
	elif p.theta_deg is not None:
		theta, why = float(p.theta_deg), "theta do log"
	elif e.get("origin") == "par":
		why = "pose desconhecida: par entre soltas (célula por confirmar)"
	else:
		why = "pose desconhecida"
	e.pop("theta_img", None)
	e["theta_deg"] = None if theta is None else round(wrap180(theta), 2)
	e["pose_known"] = theta is not None
	e["pose_reason"] = why
	if p is not None:
		e["sheet"] = _sheet(ctx, pid, write)
	if tp is not None and tpose is not None and cell is not None:
		e["ghost"] = ghost_contour(pr.shape(twin_id), tpose, prof)
	return e


# ---------------------------------------------------------------- cross-check with the hole mould (R7_CRITERIOS §4.1)
def _fc(x, nd: int = 2) -> str:
	"""Number with a decimal comma for the reasons; ``∞`` / ``—`` for inf / None."""
	if x is None:
		return "—"
	if not np.isfinite(x):
		return "∞"
	return f"{x:.{nd}f}".replace(".", ",")


def _fit_ctx(ctx) -> dict:
	"""Per-run hole-mould context: ``fit`` module, calibration, a strip cache (a view of the one the server keeps in
	memory, ``project.fit_cache``, else read from disk; never saved), the board-direction cache and the side-map orientation (computed on first use)."""
	if ctx.fit is None:
		from src.encaixe import fit
		from src.encaixe.especular import cache_view
		calib, c = fit.calibration(ctx.pr), getattr(ctx.pr, "fit_cache", None)
		c = cache_view(c, ctx.pr) if c is not None and c.calib == calib else fit._Cache(ctx.pr, calib)
		ctx.fit = {"F": fit, "calib": calib, "cache": c, "dcache": {}, "sigma": None}
	return ctx.fit


def _eval_mapping(F, calib, hole, kinds, per, cd: dict) -> dict:
	"""Cost of the candidate whose side ``cd[d]`` faces board direction ``d``: per-side records, the
	impossible sides (kind, chord above the cut, F rule of the cell), the sides without a valid image strip,
	and ``J`` = mean side cost (inf if a side is impossible or has no strip)."""
	lados, imposs, sem_tira = [], [], []
	for k, hs in enumerate(hole.sides):
		j = int(cd[hs.direction])
		c = per[k]
		comp, hard = bool(c["comp"][0, j]), bool(c["hard"][0, j])
		dE, cost = float(c["dE"][0, j]), float(c["cost"][0, j])
		rec = {"dir": hs.direction, "vizinha": hs.piece_id, "tipo_vizinha": hs.side.kind, "lado": j, "tipo": str(kinds[j]),
			   "comp": comp, "hard": hard, "rms": float(c["rms"][0, j]), "dl": float(c["dl"][0, j]),
			   "dE": dE if np.isfinite(dE) else None, "custo": cost if np.isfinite(cost) else None}
		lados.append(rec)
		if not comp or hard:
			imposs.append(rec)
		elif not np.isfinite(dE):
			sem_tira.append(rec)
	f_bad = []
	if calib.f_rule:
		req = set(hole.f_required)
		f_bad = [d for d in F.DIRS if (str(kinds[int(cd[d])]) == "F") != (d in req)]
	costs = [r["custo"] for r in lados]
	J = float(np.mean(costs)) if (costs and all(x is not None for x in costs) and not f_bad) else float("inf")
	return {"lados": lados, "imposs": imposs, "sem_tira": sem_tira, "f_bad": f_bad, "J": J}


def _side_txt(pr, rec) -> str:
	p = pr.pieces.get(rec["vizinha"])
	where = f"({p.celula[0]},{p.celula[1]}) " if p is not None and p.celula else ""
	return f"{where}{rec['vizinha']}"


def _picture_places(pr, cell) -> bool:
	"""The picture of a piece says where it goes and which way round in the zone of ``cell`` (``loc_rotacao``): there the
	colours of the art change so much across a cut that the seam alone does not refuse a place."""
	f = getattr(pr.profile, "zone_locate", None)
	return callable(f) and (f(pr.profile.zone_of(*cell)) or {}).get("rotacao") is not None


def _rms_limit() -> float:
	from src.encaixe.soltas import RMS_CONTRADIZ      # above it the shape of a seam says the two pieces are not neighbours (VIZINHAS.md)
	return RMS_CONTRADIZ


def fit_check(ctx, pid: str, cell: tuple, theta, marked_ok: bool = False) -> dict:
	"""``encaixe`` of piece ``pid`` in the empty ``cell`` against its mounted neighbours (see :func:`_cross_check`).
	``marked_ok``: also a cell the user marked full without a scanned piece (``fit.hole_queries(include_marked=)``;
	the «verificar» of the GUI nova, F2)."""
	pr = ctx.pr
	fc = _fit_ctx(ctx)
	F, calib, cache, dcache = fc["F"], fc["calib"], fc["cache"], fc["dcache"]
	base = {"estado": "nao_testado", "fit_version": F.FIT_VERSION, "t_abs": calib.t_abs}
	holes = F.hole_queries(pr, cells=[tuple(cell)], cache=cache, dcache=dcache, include_marked=marked_ok)
	if not holes or not holes[0].sides:
		return dict(base, motivo="vizinhas montadas sem forma ou pose no índice")
	hole = holes[0]
	calib = F.zone_calib(pr.profile, calib, cell, hole.m)
	base["t_abs"] = calib.t_abs
	items = F.pool_items(pr, pieces=[pid], cache=cache)
	if not items:
		return dict(base, motivo="candidata sem forma de 4 cantos")
	it = items[0]
	if it.strips is None or not np.isfinite(it.strips).any():
		return dict(base, motivo="candidata sem tira de imagem")
	pa = F.pool_arrays([it])
	per = [F.side_costs(hs, pa, calib, hole.m > 1) for hs in hole.sides]
	kinds = pa.kind[0]
	cd = F.board_dirs(it.shape, theta) if theta is not None else None
	if cd is not None:
		pose, ev = "prevista", _eval_mapping(F, calib, hole, kinds, per, cd)
	else:
		if fc["sigma"] is None:
			fc["sigma"] = F.board_sigma(pr, cache, dcache)
		sg = fc["sigma"]
		if "error" in sg:
			return dict(base, motivo=f"pose desconhecida e orientação do mapa de lados indisponível ({sg['error']})")
		sigma = int(sg["sigma"])
		evs = [_eval_mapping(F, calib, hole, kinds, per, {d: (sigma * F.DIR_IDX[d] + r) % 4 for d in F.DIRS})
			   for r in range(4)]
		# best rotation: possible before impossible, with strips before without, then the cost
		pose, ev = "min4", min(evs, key=lambda x: (bool(x["imposs"] or x["f_bad"]), bool(x["sem_tira"]), x["J"]))
	out = dict(base, pose=pose, m=hole.m, J=(ev["J"] if np.isfinite(ev["J"]) else None), lados=ev["lados"])
	pose_txt = "pose prevista" if pose == "prevista" else "melhor das 4 rotações: pose desconhecida"
	if ev["imposs"] or ev["f_bad"]:
		bits = []
		for r in ev["imposs"]:
			if not r["comp"]:
				bits.append(f"lado {r['dir']} com {_side_txt(pr, r)}: {r['tipo']}↔{r['tipo_vizinha']}, impossível")
			else:
				bits.append(f"lado {r['dir']} com {_side_txt(pr, r)}: corda Δ {_fc(r['dl'], 1)} mm acima do corte, impossível")
		for d in ev["f_bad"]:
			bits.append(f"lado {d}: " + ("falta o lado F da borda" if d in hole.f_required else "lado F fora da borda"))
		out.update(estado="incompativel", motivo="; ".join(bits))
		out["razao"] = f"encaixe incompatível ({pose_txt}): " + "; ".join(bits)
		return out
	if ev["sem_tira"]:
		out.update(motivo="sem tira de imagem válida no lado " + ", ".join(r["dir"] for r in ev["sem_tira"]))
		out["razao"] = f"encaixe não testado: {out['motivo']}"
		return out
	J = ev["J"]
	worst = max(ev["lados"], key=lambda r: r["custo"])
	if calib.t_abs is not None and J > calib.t_abs:
		dE_txt = f" (ΔE da tira {_fc(worst['dE'], 1)})" if worst["dE"] is not None else ""
		if hole.m == 1:
			txt = (f"encaixe incompatível com a vizinha {_side_txt(pr, worst)}: custo {_fc(J)} > T_abs {_fc(calib.t_abs)}"
				   f"{dE_txt} ({pose_txt})")
		else:
			txt = (f"encaixe incompatível com {hole.m} vizinhas: custo {_fc(J)} > T_abs {_fc(calib.t_abs)}; pior lado "
				   f"{worst['dir']} com {_side_txt(pr, worst)}: custo {_fc(worst['custo'])}{dE_txt} ({pose_txt})")
		if cd is not None and _picture_places(pr, cell) and all(r["rms"] <= _rms_limit() for r in ev["lados"]):
			out.update(estado="duvida", motivo=f"forma encaixa, cor da junta diferente (custo {_fc(J)} > {_fc(calib.t_abs)})",
					   razao=f"encaixe: a forma encaixa ({_fc(max(r['rms'] for r in ev['lados']))} mm no pior lado), a cor muda na junta "
							 f"(custo {_fc(J)} > {_fc(calib.t_abs)}; não chega para recusar nesta zona) ({pose_txt})")
			return out
		out.update(estado="incompativel", motivo=f"custo {_fc(J)} > T_abs {_fc(calib.t_abs)}", razao=txt)
		return out
	lim = f" <= {_fc(calib.t_abs)}" if calib.t_abs is not None else " (sem limiar absoluto calibrado)"
	out.update(estado="ok", motivo=None,
			   razao=f"encaixe com {hole.m} vizinha{'s' if hole.m != 1 else ''}: custo {_fc(J)}{lim} ({pose_txt})")
	return out


_fit_check = fit_check          # the old private name (used by _cross_check)


def _cross_check(ctx, e: dict) -> dict:
	"""Check entry ``e`` (origin in :data:`CROSS_ORIGINS`, with piece and cell) against the mounted neighbours
	of its cell with the hole mould (:mod:`src.encaixe.fit`, R7_CRITERIOS §4.1) and write ``e['encaixe']``.

	No mounted neighbour -> ``nao_testado`` (``sem vizinha montada``). Otherwise the candidate's sides face
	the neighbours in the predicted pose ``e['theta_deg']`` (:func:`src.encaixe.fit.board_dirs`; unknown pose or no
	1-to-1 side map -> the best of the 4 rotations, ``pose: 'min4'``), each side costed with
	:func:`src.encaixe.fit.side_costs` (eroded sides, image strips, calibration ``buraco``). ``incompativel`` if a
	side is impossible (T↔T / B↔B / F, chord above the cut), the cell's F rule fails, or the joint cost
	``J`` (mean over the neighbours) is above ``t_abs``, except where the picture places the pieces
	(:func:`_picture_places`) and every side has the right shape (rms <= ``soltas.RMS_CONTRADIZ``): that is ``duvida`` and
	changes nothing (2026-12-22: ``t_abs`` refuses one in three of the right pieces there; 9 of the 10 twins it
	doubted had the shape of the twin and the picture of the place). ``incompativel``: ``aceite`` -> ``ambigua`` and
	``decision_antes_encaixe = 'aceite'``. A readable reason starting with :data:`ENC_TAG` is appended; a
	previous cross-check of the same entry (kept from an older list) is undone first. Never removes the
	entry. Returns ``e['encaixe']``."""
	pr = ctx.pr
	if e.get("decision_antes_encaixe"):
		e["decision"] = e["decision_antes_encaixe"]
	e.pop("decision_antes_encaixe", None)
	e["reasons"] = [r for r in (e.get("reasons") or []) if not str(r).startswith(ENC_TAG)]
	pid, cell = e.get("piece"), _cl(e.get("cell"))
	try:
		if mounted_neighbours(pr, cell) == 0:
			enc = {"estado": "nao_testado", "motivo": "sem vizinha montada"}
		elif pr.board.occupied(cell):
			enc = {"estado": "nao_testado", "motivo": "célula ocupada"}
		else:
			enc = _fit_check(ctx, pid, cell, e.get("theta_deg"))
	except Exception as ex:  # noqa: BLE001 - the list must still be written; the entry says why
		enc = {"estado": "nao_testado", "motivo": f"erro no encaixe ({type(ex).__name__}: {ex})"}
		ctx.notes.append(f"encaixe de {pid} em {cell}: {enc['motivo']}")
	razao = enc.pop("razao", None)
	if enc["estado"] == "incompativel" and e.get("decision") == "aceite":
		e["decision_antes_encaixe"] = "aceite"
		e["decision"] = "ambigua"
	if razao:
		e["reasons"].append(razao)
	e["encaixe"] = enc
	return enc


# ---------------------------------------------------------------- main entry point
def _valid_prior(pr, e, only_cells, only_pieces, rej) -> bool:
	if ORIGIN_STEP.get(e["origin"], 9) >= 3:
		return False  # the steps after the pairs are always recomputed
	pid, cell = e.get("piece"), _cl(e.get("cell"))
	if pid is None or pid not in pr.pieces or pr.piece(pid).estado not in ("solta", "emparelhada"):
		return False
	if e["origin"] == "par":
		t = pr.pairs.get(e.get("pair"))
		return t is not None and t.estado != "rejeitado"
	if cell is not None and (pr.board.occupied(cell) or (pid, cell) in rej):
		return False
	if pid in only_pieces or (e.get("query") in only_pieces) or (cell is not None and cell in only_cells):
		return False
	return True


def _valid_prior_suppressed(pr, s, only_cells, only_pieces, rej) -> bool:
	"""A previous ``suprimidas`` record still stands if nothing it depends on was re-queried or changed."""
	pid, cell = s.get("piece"), _cl(s.get("cell"))
	if s.get("origin") == "imagem":
		return False                  # worked out again at every run
	if pid is None or pid not in pr.pieces or pr.piece(pid).estado not in ("solta", "emparelhada"):
		return False
	if cell is not None and (pr.board.occupied(cell) or (pid, cell) in rej or cell in only_cells):
		return False
	return pid not in only_pieces and s.get("query") not in only_pieces


def run_query(project, *, lote: Optional[int] = None, use_image: bool = True, only_cells=None, only_pieces=None,
			  write: bool = True, log: bool = True) -> list:
	"""Run the signal steps and (``write``) rewrite ``fetch.md``/``fetch.json``/``fetch_<lote>.jpg``.

	Full run when ``only_cells`` and ``only_pieces`` are None. Incremental run (after a
	confirmation): only the pending twins / border cells in ``only_cells`` and the loose
	pieces in ``only_pieces`` are re-queried; the previous list's still-valid entries are
	kept. Returns the ordered entries (dicts with ``ordem``, ``origin``, ``piece``, ``lote``,
	``n_no_lote``, ``cell``, ``decision``, ``margin``, ``dE``, ``reasons`` ...).
	"""
	pr = project
	spec = bool(getattr(pr, "spec", False))     # a speculative project (src.encaixe.especular): never writes, keeps the list in memory
	if spec:
		write = False
	incremental = only_cells is not None or only_pieces is not None
	regras = regras_assinatura(pr)
	if incremental:
		antigas = load_fetch(pr).get("regras")
		if antigas != regras:
			if getattr(pr, "rules_full", True):
				incremental, only_cells, only_pieces = False, None, None      # list made with other rules: redo it whole
			else:
				# the server (2026-12-16): a click never waits for the whole list (237 s inside a «Guardar» of the
				# recorte); the list keeps the old signature, so the server's background pass still redoes it whole
				regras = antigas or "desatualizadas"
	oc = {tuple(c) for c in only_cells} if only_cells is not None else None
	op = set(only_pieces) if only_pieces is not None else None
	ctx = _Ctx(pr, use_image)
	ctx.write_maps = bool(write)
	ctx.maps_limit = MAPS_PER_CLICK if incremental else None
	draw = write and bool(getattr(pr, "fetch_sheets", True))      # the server never shows the files of the printed list
	rej = _rejected(pr)
	loose = pr.loose_pieces(lote)
	proposed = set()
	entries = []
	t_all = time.perf_counter()
	steps = {}                   # activity line: seconds per step

	def lap(name, t0):
		steps[name] = steps.get(name, 0.0) + time.perf_counter() - t0
		return time.perf_counter()

	t = time.perf_counter()
	if incremental:
		prev = load_fetch(pr)
		prior = prev.get("entries", [])
		# a twin / border result whose candidates are no longer all in the loose pool (one was placed,
		# kept aside, discarded...) is stale: its margin / lone-candidate status changed. Its cell is
		# re-queried, like the changed cells (records without ``cand_ids``, older lists, never are).
		pool = {p.id for p in pr.loose_pieces()}
		stale = {_cl(r["cell"]) for r in prior + list(prev.get("suprimidas") or [])
				 if r.get("cell") and r.get("origin") in ("gemeo", "borda")
				 and any(x not in pool for x in r.get("cand_ids") or [])}
		if stale:
			oc = (oc or set()) | stale
		entries = [e for e in prior if _valid_prior(pr, e, oc or set(), op or set(), rej)
				   and (lote is None or e.get("lote") == lote)]
		proposed = {e["piece"] for e in entries if e["decision"] in ("aceite", "ambigua")}
		ctx.suppressed = [s for s in prev.get("suprimidas", [])
						  if _valid_prior_suppressed(pr, s, oc or set(), op or set(), rej)
						  and (lote is None or s.get("lote") == lote)]
	t = lap("anterior", t)
	entries += _step_border(ctx, loose, oc if incremental else None, proposed, rej) if (not incremental or oc) else []
	t = lap("borda", t)
	entries += _step_twins(ctx, loose, oc, op, proposed, rej, prior=entries)
	t = lap("gémeas", t)
	if not incremental or op:
		entries = [e for e in entries if e["origin"] != "par"]
		entries += _step_pairs(ctx, loose, op if incremental else None, proposed, lote)
	else:
		entries = [e for e in entries if e["origin"] != "par"]
		entries += [x for tp in sorted(pr.pairs.values(), key=lambda tp: tp.id)
					if tp.estado != "rejeitado" and all(pr.piece(i).estado == "emparelhada" for i in (tp.a, tp.b))
					for x in _pair_entries(ctx, tp, lote)]
	t = lap("pares", t)
	entries += _step_image(ctx, loose, entries, rej)
	t = lap("imagem", t)
	entries += _step_known(pr, lote)
	entries += _step_sections(pr)
	t = lap("conhecidas+secções", t)
	seen, uniq = set(), []
	for e in entries:
		k = (e["origin"], e.get("piece"), tuple(e["cell"]) if e.get("cell") else None, e.get("section"))
		if k not in seen:
			seen.add(k)
			uniq.append(e)
	uniq.sort(key=_list_order)
	# the sheets first, scan by scan (each scan is read and reduced once); _enrich then finds them already written
	for _, pid in sorted({(pr.piece(e["piece"]).scan_id or "", e["piece"]) for e in uniq if e.get("piece") in pr.pieces}):
		try:
			_sheet(ctx, pid, draw)
		except Exception:  # noqa: BLE001 - tried again (and reported) by _enrich
			pass
	ctx.sheet_base = None
	for i, e in enumerate(uniq, 1):
		e["ordem"] = i
		try:
			_enrich(ctx, e, draw)
		except Exception as ex:  # noqa: BLE001 - the list must still be written; the entry keeps pose_known False
			e.setdefault("theta_deg", None)
			e["pose_known"], e["pose_reason"] = False, f"erro ao calcular a pose ({type(ex).__name__}: {ex})"
			ctx.notes.append(f"entrada {i}: {e['pose_reason']}")
	t = lap("enriquecer+folhas", t)
	# cross-check with the mounted neighbours (always recomputed: the neighbours change), then re-sort by the final decision
	for e in uniq:
		if e.get("origin") in CROSS_ORIGINS and e.get("piece") and e.get("cell"):
			_cross_check(ctx, e)
	uniq.sort(key=_list_order)
	for i, e in enumerate(uniq, 1):
		e["ordem"] = i
	t = lap("encaixe", t)
	if write:
		_save_sheet_index(ctx)
	listed = {e["piece"] for e in uniq if e.get("piece")}
	rest = [p.id for p in loose if p.id not in listed]
	seen_s, suppressed = set(), []
	for s in ctx.suppressed:
		k = (s.get("origin"), s.get("query"), s.get("piece"), tuple(s["cell"]) if s.get("cell") else None)
		if k not in seen_s and s.get("piece") not in listed:
			seen_s.add(k)
			suppressed.append(s)
	t = lap("enriquecer+folhas", t)
	if write:
		write_fetch(pr, uniq, rest, ctx.notes, suppressed, regras=regras)
		try:
			# 2026-12-21: o que a lista mostra e esconde, para «porque é que esta peça só apareceu agora?» (src/encaixe/historico.py)
			from src.encaixe import historico
			historico.registar_lista(pr, uniq, suppressed, completa=not incremental)
		except Exception:  # noqa: BLE001 - the history never fails the query
			pass
	if spec:
		# what write_fetch would put in fetch.json, as the server reads it back (JSON round trip, no time stamp)
		pr.spec_fetch = json.loads(json.dumps({"entries": uniq, "rest": rest, "notes": ctx.notes, "suprimidas": suppressed,
												"regras": regras},
											  ensure_ascii=False, default=float))
	if log:
		pr.fetch_listed(uniq)
	pr.save()
	lap("escrever", t)
	if spec:
		return uniq
	try:
		from src.projeto import activity
		n_prop = sum(1 for e in uniq if e.get("piece"))
		activity.get("consulta").info(
			f"consulta {'incremental' if incremental else 'completa'}: {len(pr.pieces)} peças, {len(loose)} soltas"
			+ (f", {len(oc or ())} células, {len(op or ())} peças pedidas" if incremental else "")
			+ f" → {n_prop} propostas ({len(suppressed)} suprimidas) em {time.perf_counter() - t_all:.1f} s; passos: "
			+ ", ".join(f"{k} {v:.1f}" for k, v in steps.items() if v >= 0.05))
	except Exception:  # noqa: BLE001 - a log line never fails the query
		pass
	return uniq


def _lone_proposed() -> bool:
	""":data:`src.encaixe.twin.LONE_PROPOSED` (part of the list's rules: switching it redoes the list whole)."""
	from src.encaixe import twin
	return bool(twin.LONE_PROPOSED)


def regras_assinatura(project) -> str:
	"""Signature of the rules that decide the list (2.ª ronda da outra IA, 2026-12-16): the image zones and the
	calibration of the profile (without the drawing), the suppression thresholds and :data:`REGRAS_VERSAO`. Stored in
	``fetch.json`` (``regras``); an incremental run over a list made with other rules runs in full, otherwise the
	entries kept from the old list keep the old decision (P1848/P1890: the relva image test was switched on and the
	two twins the image contradicts stayed listed until the next full run)."""
	import hashlib
	prof = project.profile
	cal = {k: v for k, v in (getattr(prof, "calibration", None) or {}).items() if k != "desenho"}
	src = {"v": REGRAS_VERSAO, "zonas": getattr(prof, "image_zones", None) or {}, "cal": cal,
		   "dE": IMAGE_CONTRADICTS_DE, "posto": RANK_CONTRADICTS, "unica": _lone_proposed()}
	return hashlib.sha1(json.dumps(src, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------- output
def load_fetch(project) -> dict:
	fp = project.p("fetch.json")
	if not os.path.exists(fp):
		return {"entries": []}
	from src.projeto.state import read_retry

	def rd():
		with open(fp, encoding="utf-8") as f:
			return json.load(f)
	return read_retry(rd)         # swapped by write_fetch while the GUI reads it (DETALHE.md §8.2)


def _pose_txt(e) -> str:
	return f"{e['theta_deg']:.0f}°" if e.get("pose_known") and e.get("theta_deg") is not None else "?"


def _enc_txt(e) -> str:
	"""Cell of the «encaixe» column of fetch.md: ``ok 1,05`` / ``incomp. 4,56`` (``incomp. lado`` when a side is
	impossible) / ``—``."""
	enc = e.get("encaixe") or {}
	J = enc.get("J")
	if enc.get("estado") == "ok":
		return f"ok {_fc(J)}" if J is not None else "ok"
	if enc.get("estado") == "duvida":
		return f"dúvida {_fc(J)}"
	if enc.get("estado") == "incompativel":
		return f"incomp. {_fc(J)}" if J is not None else "incomp. lado"
	return "—"


def _fmt(v, nd=2):
	if v is None:
		return "—"
	if isinstance(v, float):
		return f"{v:.{nd}f}"
	return str(v)


def render_fetch_md(project, entries: list, rest: list, notes: list, suppressed: Optional[list] = None) -> str:
	"""Markdown of the "go fetch" list (table + stats with the p_twin_placed formula)."""
	st = project.stats()
	L = [f"# Lista «ir buscar» — {_dt.datetime.now().isoformat(timespec='seconds')}", "",
		 f"Projeto `{project.meta['id']}`; {st['pecas']} peças; por estado {st['por_estado']}; tabuleiro "
		 f"{st['celulas_ocupadas']} ocupadas / {project.profile.cell_count()}.",
		 f"p_twin_placed = {st['p_twin_placed']:.3f} ({st['p_twin_placed_formula']}).", "",
		 "| ordem | lote | nº no lote | id | célula | pose | origem | decisão | margem | ΔE | razões | encaixe |",
		 "|---:|---:|---:|---|---|---:|---|---|---:|---:|---|---|"]
	for e in entries:
		pid = e.get("piece") or e.get("section") or "—"
		cell = f"({e['cell'][0]},{e['cell'][1]})" if e.get("cell") else "—"
		why = "; ".join(str(r) for r in (e.get("reasons") or [])).replace("|", "/")
		L.append(f"| {e['ordem']} | {_fmt(e.get('lote'))} | {_fmt(e.get('n_no_lote'))} | {pid} | {cell} | "
				 f"{_pose_txt(e) if e.get('piece') else '—'} | {e['origin']} | {e['decision']} | {_fmt(e.get('margin'))} | "
				 f"{_fmt(e.get('dE'), 1)} | {why} | {_enc_txt(e)} |")
	L += ["", "pose = rotação (graus, positiva no sentido dos ponteiros do relógio) que leva a peça, tal como está "
		  "na folha do scan, à sua posição no tabuleiro; «?» = desconhecida (ver pose_reason em fetch.json)."]
	L += ["", "encaixe = custo conjunto contra as vizinhas montadas (molde do buraco, pose prevista ou melhor das 4 "
		  "rotações): «ok» <= T_abs, «dúvida» = a forma encaixa e a cor da junta não (não muda a decisão), «incomp.» = lado impossível ou custo > T_abs (a decisão desce para ambígua); "
		  "«—» = não testado (sem vizinha montada)."]
	L += ["", f"Ficam na memória: {len(rest)} soltas sem proposta."]
	for n in notes:
		L.append(f"- nota: {n}")
	if suppressed:
		n_img = sum(1 for x in suppressed if x.get("motivo") == "imagem_contradiz")
		L.append(f"- nota: {len(suppressed)} propostas suprimidas ({len(suppressed) - n_img} por candidata única, {n_img} porque a imagem "
				 "contradiz; ver fetch.json → suprimidas)")
	return "\n".join(L) + "\n"


_FONTS = {}


def _font(size: int):
	"""TrueType font (Arial / DejaVu Sans) at ``size`` px, else PIL's default font."""
	if size not in _FONTS:
		from PIL import ImageFont
		f = None
		for name in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
			try:
				f = ImageFont.truetype(name, size)
				break
			except OSError:
				continue
		if f is None:
			try:
				f = ImageFont.load_default(size=size)
			except TypeError:
				f = ImageFont.load_default()
		_FONTS[size] = f
	return _FONTS[size]


_TEXTLEN: dict = {}


def _textlen(draw, text: str, size: int) -> float:
	"""``draw.textlength`` of ``text`` in :func:`_font` ``size``, memoised (2026-11-15, P0b A3: the fetch sheets
	measured the same labels at every size on every write, ≈ 0,5 s). Same value as the call it replaces."""
	k = (text, size)
	v = _TEXTLEN.get(k)
	if v is None:
		if len(_TEXTLEN) > 50_000:
			_TEXTLEN.clear()
		v = _TEXTLEN[k] = draw.textlength(text, font=_font(size))
	return v


def _fit_text(draw, xy, text: str, width: int, size: int, fill) -> None:
	"""Draw ``text`` at ``xy`` with the largest font <= ``size`` that fits in ``width`` px (ellipsis below 10 px)."""
	s = size
	while s > 10 and _textlen(draw, text, s) > width:
		s -= 1
	t = text
	while len(t) > 3 and _textlen(draw, t, s) > width:
		t = t[:-2] + "…"
	draw.text(xy, t, font=_font(s), fill=fill)


def _piece_image(project, pid: str, theta_deg: float, pivot_mm, size: int, px_per_mm: float):
	"""The cleaned crop of ``pid`` turned by ``theta_deg`` about ``pivot_mm`` (scan mm), pivot at the
	centre of a ``size`` x ``size`` canvas: ``(rgb->bgr float, alpha float 0..1)`` or None.
	Same pipeline as the GUI cards and the Mesa (:func:`src.desenho.render.piece_rgba_for_display`:
	premultiplied resampling, so no paper green in the rim)."""
	from src.desenho import render
	out = render.piece_rgba_for_display(project, pid, theta_deg=float(theta_deg), pivot_mm=pivot_mm, size=int(size),
										px_per_mm=float(px_per_mm))
	if out is None:
		return None
	return out[..., 2::-1].astype(float), out[..., 3:4].astype(float) / 255.0


def _paste(sheet: np.ndarray, x0: int, y0: int, im) -> None:
	if im is None:
		return
	bgr, al = im
	h, w = al.shape[:2]
	roi = sheet[y0:y0 + h, x0:x0 + w].astype(float)
	sheet[y0:y0 + h, x0:x0 + w] = (al * bgr + (1.0 - al) * roi).astype(np.uint8)


def _fetch_sheet(project, lote, rows: list) -> np.ndarray:
	"""Sheet of the pieces to fetch from bag ``lote`` (BGR).

	Each tile: the piece (cleaned crop) turned to its board pose (``theta_deg``; a small red
	triangle marks the top of the board, the twin ghost is a thin cyan line), the placed twin
	at half size as it sits on the board, and two label lines ("ordem. lote L · nº N → (l,c)"
	and origin / decision / pose). Without a known pose the crop is shown as scanned and the
	label says "pose ?".
	"""
	import cv2
	from PIL import Image, ImageDraw
	prof = project.profile
	cw, ch = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	s = THUMB / (TILE_CELLS * max(cw, ch))          # px per mm of the main image
	half = THUMB // 2
	tw_w, lab_h, pad, head = THUMB + half + 16, 50, 6, 72
	n = len(rows)
	cols = min(5, max(1, n))
	nr = (n + cols - 1) // cols
	tile_h = THUMB + lab_h + 2 * pad
	W, H = cols * tw_w, head + nr * tile_h
	sheet = np.full((H, W, 3), 255, np.uint8)
	texts = []
	for k, e in enumerate(rows):
		r, c = divmod(k, cols)
		x0, y0 = c * tw_w, head + r * tile_h
		cv2.rectangle(sheet, (x0 + 2, y0 + 2), (x0 + tw_w - 3, y0 + tile_h - 3), (215, 215, 215), 1)
		known = bool(e.get("pose_known")) and e.get("theta_deg") is not None
		pid = e["piece"]
		try:
			im = _piece_image(project, pid, e["theta_deg"] if known else 0.0, _body_center(project.shape(pid)), THUMB, s)
		except Exception:  # noqa: BLE001 - a broken crop must not drop the sheet
			im = None
		_paste(sheet, x0 + pad, y0 + pad, im)
		if known:
			g = e.get("ghost")
			if g:
				P = np.asarray(g, float) * np.array([cw, ch]) * s + np.array([x0 + pad, y0 + pad]) + THUMB / 2.0
				cv2.polylines(sheet, [np.round(P * 4).astype(np.int32).reshape(-1, 1, 2)], True, (200, 160, 0), 1,
							  cv2.LINE_AA, shift=2)
			tx = x0 + pad + THUMB // 2
			cv2.fillPoly(sheet, [np.array([[tx, y0 + pad], [tx - 7, y0 + pad + 11], [tx + 7, y0 + pad + 11]], np.int32)],
						 (0, 0, 200), cv2.LINE_AA)
		tid = e.get("twin_id")
		if tid and tid in project.pieces:
			tim = None
			try:
				tp = project.piece(tid)
				tz = None
				if tp.estado == "colocada":
					from src.desenho import render
					tz = render.registered_theta(project, tid)
				tz = tz if tz is not None else tp.theta_deg
				tim = _piece_image(project, tid, tz if tz is not None else 0.0, _body_center(project.shape(tid)), half,
								   s / 2.0)
			except Exception:  # noqa: BLE001
				tim = None
			xt = x0 + pad + THUMB + 4
			_paste(sheet, xt, y0 + pad + 20, tim)
			texts.append(((xt, y0 + pad), "gémea colocada", half + 4, 13, (90, 90, 90)))
			tc = e.get("twin_cell")
			texts.append(((xt, y0 + pad + 24 + half), f"{tid}" + (f" ({tc[0]},{tc[1]})" if tc else ""), half + 4, 13,
						  (90, 90, 90)))
		cell = f"({e['cell'][0]},{e['cell'][1]})" if e.get("cell") else "?"
		t1 = f"{e['ordem']}. lote {_fmt(e.get('lote'))} · nº {_fmt(e.get('n_no_lote'))} → {cell}"
		t2 = f"{e['origin']} {e['decision']} · pose {_pose_txt(e)} · {pid}"
		ly = y0 + pad + THUMB + 2
		texts.append(((x0 + pad, ly), t1, tw_w - 2 * pad, 19, (0, 0, 0)))
		texts.append(((x0 + pad, ly + 24), t2, tw_w - 2 * pad, 15,
					  (0, 120, 0) if e["decision"] in ("aceite", "colocavel") else (170, 90, 0)))
	pil = Image.fromarray(np.ascontiguousarray(sheet[..., ::-1]))
	d = ImageDraw.Draw(pil)
	_fit_text(d, (10, 6), f"lote {lote}: {n} peças a ir buscar", W - 20, 24, (0, 0, 0))
	help_ = ("peça rodada como fica no tabuleiro (triângulo vermelho = topo do tabuleiro; contorno ciano = gémea "
			 "rodada para a célula); à direita, a gémea colocada como está no tabuleiro")
	if _textlen(d, help_, 13) <= W - 20:
		_fit_text(d, (10, 40), help_, W - 20, 13, (80, 80, 80))
	else:
		cut = help_.index("; à direita")
		_fit_text(d, (10, 36), help_[:cut + 1], W - 20, 13, (80, 80, 80))
		_fit_text(d, (10, 52), help_[cut + 2:], W - 20, 13, (80, 80, 80))
	for xy, t, w, size, col in texts:
		_fit_text(d, xy, t, w, size, col)
	return np.ascontiguousarray(np.asarray(pil)[..., ::-1])


_SHEET_SIG: dict = {}   # abs path of fetch_<lote>.jpg -> signature of what drew it (this process)


def _sheet_sig(project, lote, rows: list) -> str:
	"""Signature of everything :func:`_fetch_sheet` draws for ``lote`` (2026-11-15, P0b A3: only the sheet of a bag that
	changed is redrawn): the rows, and per piece and placed twin the crop (``render.piece_asset_sig``), the state and
	pose in the log and the registered placement of the twin."""
	import hashlib
	try:
		from src.desenho import render
		pl = render.load_placements(project).get("placements") or {}
	except Exception:  # noqa: BLE001 - no renderer (stubbed in tests): no signature, the sheet is always redrawn
		return None
	parts = [lote, rows]
	for e in rows:
		for pid in (e.get("piece"), e.get("twin_id")):
			if pid and pid in project.pieces:
				p = project.piece(pid)
				parts.append([pid, repr(render.piece_asset_sig(project, pid)), p.estado, p.celula, p.theta_deg,
							  p.pose_manual, pl.get(pid)])
	return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def write_fetch(project, entries: list, rest: list, notes: list, suppressed: Optional[list] = None,
				regras: Optional[str] = None) -> None:
	"""Write ``fetch.md``, ``fetch.json`` and one ``fetch_<lote>.jpg`` per bag with entries.

	``suppressed``: twin queries not proposed because of a lone candidate (``fetch.json`` ->
	``suprimidas``, records ``{origin, query, piece, lote, n_no_lote, cell, candidate, d1_mm,
	decision_shape, reason}``); they get no tile in the sheets. ``regras``: :func:`regras_assinatura` (default: the
	project's now).
	"""
	import cv2
	regras = regras or regras_assinatura(project)
	suppressed = list(suppressed or [])
	from src.projeto.state import remove_file, write_atomic
	md = render_fetch_md(project, entries, rest, notes, suppressed)

	def w_md(tmp):
		with open(tmp, "w", encoding="utf-8", newline="\n") as f:
			f.write(md)

	def w_json(tmp):
		# one record per line: the indented form went through the slow Python encoder (0,8 s of every «Encaixa»)
		def one(v):
			return json.dumps(v, ensure_ascii=False, default=float)
		d = {"t": _dt.datetime.now().isoformat(timespec="seconds"), "entries": entries, "rest": rest, "notes": notes,
			 "suprimidas": suppressed, "regras": regras}
		with open(tmp, "w", encoding="utf-8", newline="\n") as f:
			f.write("{\n" + ",\n".join(f"{one(k)}: " + ("[\n" + ",\n".join(map(one, v)) + "\n]" if isinstance(v, list) and v
														else one(v)) for k, v in d.items()) + "\n}\n")
	# the GUI reads fetch.json outside the write lock (``/api/montar``, ``/api/fetch``): never half a file (DETALHE.md §8)
	write_atomic(project.p("fetch.md"), w_md)
	write_atomic(project.p("fetch.json"), w_json)
	if not getattr(project, "fetch_sheets", True):
		return                            # the server (2026-12-16): no screen reads the sheets, drawn by the CLI only
	by_lote = {}
	for e in entries:
		if e.get("piece"):
			by_lote.setdefault(e.get("lote"), []).append(e)
	keep = {os.path.abspath(project.p(f"fetch_{lote}.jpg")) for lote in by_lote}
	for old in glob.glob(project.p("fetch_*.jpg")):
		if os.path.abspath(old) not in keep:
			remove_file(old)
			_SHEET_SIG.pop(os.path.abspath(old), None)
	for lote, rows in by_lote.items():
		fp = os.path.abspath(project.p(f"fetch_{lote}.jpg"))
		sig = _sheet_sig(project, lote, rows)
		if sig is not None and _SHEET_SIG.get(fp) == sig and os.path.exists(fp):
			continue                      # the same inputs drew this file: the same bytes (P0b A3)
		sheet = _fetch_sheet(project, lote, rows)
		cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(fp)
		_SHEET_SIG[fp] = sig


def print_summary(project, entries: list) -> None:
	for e in entries:
		cell = f"({e['cell'][0]},{e['cell'][1]})" if e.get("cell") else "—"
		who = e.get("piece") or e.get("section")
		pose = _pose_txt(e) if e.get("piece") else "—"
		print(f"{e['ordem']:>3}. lote {_fmt(e.get('lote'))} #{_fmt(e.get('n_no_lote'))} {who} → {cell} pose {pose} "
			  f"[{e['origin']}, {e['decision']}, margem {_fmt(e.get('margin'))}, ΔE {_fmt(e.get('dE'), 1)}]")
	st = project.stats()
	print(f"estados: {st['por_estado']}; pares {st['pares']}; buracos {st['buracos']}; borda em falta "
		  f"{st['borda_em_falta']}")
	print(f"p_twin_placed = {st['p_twin_placed']:.3f}  ({st['p_twin_placed_formula']})")
	print(f"lista: {project.p('fetch.md')}")


def main(argv=None) -> int:
	from src.leitura.ingest import add_project_args, open_project
	ap = argparse.ArgumentParser(prog="python -m src.encaixe.query", description="Reavalia a memória e escreve a lista «ir buscar».")
	ap.add_argument("--lote", type=int, default=None)
	ap.add_argument("--no-image", action="store_true", help="sem desempate pela imagem (nem pair_locate)")
	add_project_args(ap)
	args = ap.parse_args(argv)
	from src.projeto import activity
	activity.setup(console=True)
	try:
		pr = open_project(args)
		entries = run_query(pr, lote=args.lote, use_image=not args.no_image)
	except ImportError as e:
		print(f"erro: {e} (src/encaixe/twin.py / src/imagem/locate.py ainda não disponíveis?)")
		return 1
	except ValueError as e:
		print(f"erro: {e}")
		return 1
	print_summary(pr, entries)
	bad = pr.check_invariants(disk=True)
	if bad:
		print("INVARIANTES VIOLADAS: " + "; ".join(bad))
		return 1
	return 0


if __name__ == "__main__":
	sys.exit(main())
