"""Loose groups on the board of the new GUI (F4, B2): pure logic over the project, no file written.

A loose group is a section without a place (:class:`src.projeto.state.Section` with ``anchor.anchored`` false) that is not
made only of re-scans. Its free position on the board lives in ``mesa.jsonl`` (:mod:`src.projeto.mesa`, B1); this module
holds what the server needs around it (``docs/gui/redesenho/F4_PLANO.md`` §1 «Falta» 2–3, §3):

* :func:`footprint`, :func:`effective_position`, :func:`valid`: the ones of :mod:`src.projeto.mesa` (one rule, one place);
* :func:`initial_position` (Q3): where «Mostrar no tabuleiro» puts a group never shown: candidate 1 when its
  margin is >= ``margin_min`` and its position is valid, else the valid position whose footprint centre is nearest
  the centre of the view the browser sends (ties: row, then column of the anchor), at the rotation where the pieces
  lie as in the puzzle (:func:`lying_rotation`, 2026-11-29; rotation 0 when lying does not fit);
* :func:`likely_place` (Q4 b, corrected in B2b): the first stored candidate that is valid now and that the
  neighbours do not contradict, with the margin recomputed among those and >= ``margin_min``; none when a member is
  ``impossivel`` in every rotation at a valid candidate met before it;
* :func:`rotate` (Q5 b): a quarter turn about the centre of the footprint's box; never slides: when the turned group
  does not fit, «Não cabe aqui rodado: move primeiro.»;
* :func:`sobreposto`: the stored position is no longer valid (a «Encaixa» under the shown group): derived on every
  read, never written; the group never jumps by itself;
* :func:`count_loose`: groups and pieces of the visible loose groups (the «N em grupos soltos» of the top);
* :func:`rotation_check` (lesson P0833, correction C2; one criterion since B2b): before «Fixar» writes the anchor,
  each piece that «Fixar» places (not a re-scan ``same_as``, not a piece already placed) is graded with
  :func:`src.encaixe.consistency.grade_at`, the function of the suspects, on the board as it would be (the group's own
  pieces count as neighbours, the ``explicada`` rule applies); only the words confirmam / inconclusivas / discordam
  are this module's; never :func:`src.encaixe.consistency.evaluate` over the board; an invalid position is refused before;
* :func:`verdict`, :func:`confidence` (decisions 1 and 2 of Tiago, C1): the global word of the neighbours and the
  ``confianca`` of the anchor;
* :func:`group_rgba`: the image of the assembled group in its local frame (fixed scale per cell; the board's corner
  poses in the group's own cells, :func:`group_placements`; crops of :func:`src.desenho.render.piece_ready`; the board's piece
  loop, so the seams look as on the board).
"""

from __future__ import annotations

import math
import time
from typing import Optional

import numpy as np

from src.projeto import mesa
from src.projeto.state import section_cell

__all__ = [
	"footprint", "effective_position", "valid", "initial_position", "likely_place", "picture_free", "picture_places", "rotate", "sobreposto",
	"count_loose", "place_calibrated", "auto_positions", "AUTO_ORIGEM", "margin_min", "rotation_check", "verdict", "confidence", "VIZINHAS", "NAO_CABE_RODADO",
	"AVISO_DISCORDAM", "aviso_discordam", "MARGIN_ROUND", "group_theta", "group_frame", "group_placements", "group_rgba", "PNG_MARGIN_CELLS", "PNG_REGRA", "png_rule",
	"lying_rotation", "LYING_TURN", "LYING_MIN_MM",
	"is_tiago", "tiago_member", "loose_member", "group_candidates", "member_anchor", "implied_anchor", "ORIGEM_GRUPO", "IMPLIED_TOL_DEG",
]

ORIGEM_GRUPO = "grupo"         # origin of the anchors / rejections of a group card of the Montar (F4b, track record apart)
IMPLIED_TOL_DEG = 30.0         # implied_anchor: a placed member's pose within this of a whole turn of the group

footprint = mesa.footprint
effective_position = mesa.effective_position

VIZINHAS = ("confirmam", "discordam", "inconclusivas", "sem_vizinhas")
NAO_CABE_RODADO = "Não cabe aqui rodado: move primeiro."
AVISO_DISCORDAM = "As peças ao lado dizem outra rotação."
_PICTURE: dict = {}              # (project, group) -> (state it was made for, group_places)
MARGIN_ROUND = 0.002            # likely_place: a stored candidate set the stored margin if its score ratio is this close
								# (the stored margins and scores are rounded to 3 decimals)
PNG_REGRA = "cantos-1"          # rule of the group image (cache keys and the image URL): poses of the board's corner rule
								# and its piece loop (2026-11-29b); before, the body centre on the cell centre (no tag)
LYING_TURN = 90                 # lying_rotation: the quarter turn that lays a group «on its side» down (clockwise, the
								# «Rodar» to the right; 90 and 270 lie the same way, the shape cannot tell them apart)
LYING_MIN_MM = 0.2              # lying_rotation: the aspect the wrong way round by this much (mean chords) to turn; under
								# it the old rule, rotation 0 (≈ 1 px of the group image at 96 px per cell)
PNG_MARGIN_CELLS = 0.5          # transparent margin of the group image around its cells (the tabs stick out ≈ 0.3)


def png_rule(project) -> str:
	"""The rule tag of a group image for ``project`` (cache keys and the image URL): :data:`PNG_REGRA`, plus the face
	drawing rule when it is on (2026-12-03, :func:`src.desenho.render.draw_params`: the group is drawn as the board)."""
	from src.desenho import render
	dp = render.draw_params(project)
	tag = PNG_REGRA if not dp[1] else f"{PNG_REGRA}+{dp[0]}"
	# 2026-12-10 (src.desenho.sombra): the shadow band out of the group image too
	return tag if len(dp) < 4 else f"{tag}+{dp[3]}"


def margin_min(profile) -> float:
	return float((profile.calibration or {}).get("margin_min", 1.5))


def _pos(pos: dict) -> dict:
	return {"l0": int(pos["l0"]), "c0": int(pos["c0"]), "rot": int(pos.get("rot") or 0) % 360,
			"mirror": bool(pos.get("mirror"))}


def valid(project, gid: str, pos: dict, shown: Optional[dict] = None) -> Optional[dict]:
	"""None when ``gid`` may sit at ``pos`` now, else the refusal of :func:`src.projeto.mesa.check_position`."""
	p = _pos(pos)
	return mesa.check_position(project, gid, p["l0"], p["c0"], p["rot"], p["mirror"], shown)


def _box(cells) -> tuple:
	ls = [c[0] for c in cells]
	cs = [c[1] for c in cells]
	return min(ls), min(cs), max(ls), max(cs)


def _round(x: float) -> int:
	return int(math.floor(x + 0.5))


# ---------------------------------------------------------------- likely place / initial position (Q3, Q4 b)
def _cand_pos(cd: dict) -> dict:
	return {"l0": int(cd["cell0"][0]), "c0": int(cd["cell0"][1]), "rot": int(cd.get("rot") or 0) % 360,
			"mirror": bool(cd.get("mirror"))}


def _cheb(section, a: dict, b: dict) -> float:
	"""Mean Chebyshev distance (cells) between the members' cells at ``a`` and at ``b`` (the distance of
	:func:`src.leitura.legacy.distinct_margin`)."""
	fa, fb = footprint(section, a), footprint(section, b)
	return float(np.mean([max(abs(x[0] - y[0]), abs(x[1] - y[1])) for x, y in zip(fa, fb)])) if fa else 0.0


def _picture_zones(profile) -> bool:
	"""The profile lets the picture place pieces (a zone with ``loc_margem``, :mod:`src.imagem.localizar`)."""
	f = getattr(profile, "zone_locate", None)
	return callable(f) and any(f(z) is not None for z in profile.zones())


def picture_free(project) -> Optional[tuple]:
	"""``(art, free cells)`` for :func:`likely_place` over many groups of one state of the board; None without art or
	without zones of the localisation."""
	from src.imagem.localizar import free_cells, usable_art
	art = usable_art(project)
	return None if art is None else (art, free_cells(project, art, need_art=False))


def picture_places(project, gid: str, pf: Optional[tuple] = None) -> Optional[list]:
	""":func:`src.imagem.localizar.group_places` of the group (only with scores already made), kept per state of the board."""
	import hashlib

	from src.imagem.localizar import group_places, score_maps
	pf = picture_free(project) if pf is None else pf
	if pf is None:
		return None
	art, free = pf
	s = project.sections[gid]
	have = score_maps(project, art).data
	key = (hashlib.sha1(np.packbits(free).tobytes()).digest(), tuple(sorted((p, tuple(rc), have.get(p, (None,))[0], project.piece(p).celula)
		   for p, rc in s.cells_local.items())), tuple(sorted(s.rot_local.items())))
	at = (project.path, gid)
	old = _PICTURE.get(at)
	if old is not None and old[0] == key:
		return old[1]
	r = group_places(project, s, art, free=free)
	_PICTURE[at] = (key, r)
	return r


def likely_place(project, gid: str, shown: Optional[dict] = None, placements: Optional[dict] = None,
				 pf: Optional[tuple] = None) -> Optional[dict]:
	"""The likely place of a loose group (Q4 b; rules of Tiago 2026-11-18, F4 B2b, ``privado/decisoes.md``), or None.

	Where the picture places pieces (2026-12-22, :func:`src.imagem.localizar.group_places`; ``pf``: :func:`picture_free` in hand), it is
	the best place of all the pictures together, when its margin reaches ``loc_certa`` of its zone, it is valid now and no
	mounted neighbour contradicts it; never the second best. ``imagem: True`` in the answer, and no zone filter
	(:func:`place_calibrated` was made for the old candidates: the mean colour of each piece, right in 1 of the 20 loose groups
	where this one is right in 20). Without it (no zone with ``loc_margem``, no art), over the stored candidates (``Section.candidates``, top 3 of the legacy solve, in its order):

	1. a candidate not valid now (:func:`valid`: off the grid, a placed or marked cell, another shown group) is
	   dropped before anything is evaluated;
	2. each valid candidate gets :func:`rotation_check`; a candidate the neighbours contradict (``discordam``) is
	   dropped; when a member is ``impossivel`` in every rotation (``impossiveis``: not ``explicada``) at a valid
	   candidate met before the place (in the solve's order), the group gets no place at all (the image put it where
	   it cannot be); after the place, such a candidate is only dropped from the alternatives;
	3. the first candidate left is the place; the image only breaks the tie among the ones left, through the margin
	   recomputed among them: U = lowest score of a candidate left at a mean Chebyshev distance >= ``DISTINCT_CELLS``
	   of :mod:`src.leitura.legacy` from the place / score of the place. When the place is the solve's candidate 1, the
	   stored margin stands (the solve measured it over all its placements, not only the 3 stored; dropping
	   alternatives can only raise it), unless the alternative that set it is a stored candidate dropped now (its
	   score ratio equals the stored margin within :data:`MARGIN_ROUND`): then U. When the place is a later
	   candidate, U. No U: no margin, no place;
	4. the margin must be >= ``margin_min``.

	Only the 3 stored candidates are seen (the legacy solve keeps no more; they are not in score order, so U alone
	could overstate the margin of candidate 1). ``shown``: :func:`src.projeto.mesa.effective_positions`
	in hand; ``placements``: the server's cache (neighbours' ``k``). Returns ``{cell0, rot, mirror, margin, footprint,
	candidato (1-based), vizinhas}``.
	"""
	from src.leitura.legacy import DISTINCT_CELLS
	s = project.sections.get(gid)
	if s is None:
		return None
	if shown is None:
		shown = mesa.effective_positions(project)
	placements = {} if placements is None else placements
	if _picture_zones(project.profile):
		return _picture_likely(project, gid, shown, placements, pf)
	if not s.candidates:
		return None
	left = []
	for i, cd in enumerate(s.candidates):
		if not cd.get("cell0"):
			continue
		p = _cand_pos(cd)
		if valid(project, gid, p, shown) is not None:
			continue
		chk = rotation_check(project, gid, p, placements, shown=shown, checked=True)
		if chk["impossiveis"] and not left:
			return None
		if chk["vizinhas"] == "discordam":
			continue
		left.append((i, cd, p, chk))
	if not left:
		return None
	i0, best, p0, chk0 = left[0]
	s0 = float(best.get("score") or 0.0)
	kept = {i for i, _, _, _ in left}
	alts = [cd for _, cd, p, _ in left[1:] if _cheb(s, p0, p) >= DISTINCT_CELLS]
	u = (min(float(cd.get("score") or 0.0) for cd in alts) / s0 if s0 > 0 else float("inf")) if alts else None
	m = None
	if i0 == 0 and best.get("margin") is not None:
		# the solve's margin is over all its placements (not only the 3 stored): it stands unless the alternative
		# that set it is a stored candidate dropped now; then the margin among the stored ones left
		mm = float(best["margin"])
		culprit = s0 > 0 and any(j not in kept and _cheb(s, p0, _cand_pos(cd)) >= DISTINCT_CELLS
								 and abs(float(cd.get("score") or 0.0) / s0 - mm) <= MARGIN_ROUND
								 for j, cd in enumerate(s.candidates) if cd.get("cell0"))
		m = u if culprit else mm
	elif i0 > 0:
		m = u
	if m is None or not m >= margin_min(project.profile):
		return None
	return {"cell0": [p0["l0"], p0["c0"]], "rot": p0["rot"], "mirror": p0["mirror"],
			"margin": round(m, 3) if math.isfinite(m) else m, "footprint": [list(c) for c in footprint(s, p0)],
			"candidato": i0 + 1, "vizinhas": chk0["vizinhas"]}


def _picture_likely(project, gid: str, shown: dict, placements: dict, pf: Optional[tuple]) -> Optional[dict]:
	"""The place of :func:`likely_place` by the picture."""
	cands = picture_places(project, gid, pf)
	if not cands:
		return None
	s, best = project.sections[gid], cands[0]
	p = _cand_pos(best)
	fp = footprint(s, p)
	lims = [project.profile.zone_locate(project.profile.zone_of(int(l), int(c))) for l, c in fp]
	if any(z is None or best["margin"] < z["certa"] for z in lims) or valid(project, gid, p, shown) is not None:
		return None
	chk = rotation_check(project, gid, p, placements, shown=shown, checked=True)
	if chk["impossiveis"] or chk["vizinhas"] == "discordam":
		return None
	return {"cell0": [p["l0"], p["c0"]], "rot": p["rot"], "mirror": p["mirror"], "margin": best["margin"],
			"footprint": [list(c) for c in fp], "candidato": 1, "vizinhas": chk["vizinhas"], "imagem": True}


AUTO_ORIGEM = "provavel"


def auto_positions(project, shown: dict, placements: Optional[dict] = None, hidden=None) -> tuple:
	"""F4b (a), decision of Tiago 2026-11-24: the loose groups that have no position of their own (``shown``: the
	``mesa.jsonl`` / fixation ones, :func:`src.projeto.mesa.effective_positions`) but have a served likely place
	(:func:`likely_place` valid now, margin >= ``margin_min``, :func:`place_calibrated`) are shown at that place, with
	its rotation. Derived on every call, NEVER written (only «Mover», «Rodar» and «Fixar» write). Groups are taken in
	id order and each one is validated against ``shown`` plus the ones already taken, so two never overlap.
	Returns ``(auto, lps)``: ``auto`` = {gid: {l0, c0, rot, mirror, rodado: False, origem: "provavel"}} and ``lps`` =
	{gid: the served likely place or None} for every loose group evaluated (those not in ``shown``). ``hidden``: the
	groups taken off the board by «Tirar do tabuleiro» (:func:`src.projeto.mesa.read_hidden`, read when None; 2026-11-29): they
	are never shown by themselves (their likely place is still evaluated and returned in ``lps``)."""
	if hidden is None:
		hidden = mesa.read_hidden(project)
	acc = dict(shown)
	auto, lps = {}, {}
	pf = picture_free(project)
	for gid in sorted(project.sections):
		if gid in shown or not mesa.is_loose(project, gid):
			continue
		lp = likely_place(project, gid, acc, placements, pf)
		if lp is not None and not lp.get("imagem") and not place_calibrated(project.profile, lp["footprint"]):
			lp = None
		lps[gid] = lp
		if lp is None or gid in hidden:
			continue
		p = {"l0": lp["cell0"][0], "c0": lp["cell0"][1], "rot": lp["rot"], "mirror": lp["mirror"]}
		if valid(project, gid, p, acc) is not None:
			continue
		pos = dict(p, rodado=False, origem=AUTO_ORIGEM)
		acc[gid] = pos
		auto[gid] = pos
	return auto, lps


def place_calibrated(profile, footprint) -> bool:
	"""True when the likely place may be served (decision 1 of Tiago, F4 B4): every cell of ``footprint`` lies in an
	``image_zones`` zone with a calibrated ``dE_p90`` (``profile.zone_of``); a profile with no zone rows has no zones to
	calibrate, so nothing is filtered. A filter on what is served, not on the shape or the rotation."""
	if not profile.has_zone_rows():
		return True
	zones = profile.zones()
	for l, c in footprint:
		z = profile.zone_of(int(l), int(c))
		if z is None or zones[z].get("dE_p90") is None:
			return False
	return True


def _blocked(project, gid: str, shown: dict) -> set:
	"""Cells a group may not take (the rule of :func:`src.projeto.mesa.check_position`): placed pieces, cells occupied for
	the engine (marked full by the user), other shown groups."""
	board = project.board
	out = set()
	for cell, c in board.iter_cells():
		if c["estado"] == "colocada" or board.occupied(cell):
			out.add(tuple(cell))
	for other, opos in shown.items():
		if other != gid and other in project.sections:
			out.update(footprint(project.sections[other], opos))
	return out


def lying_rotation(project, gid: str, cache: Optional[dict] = None) -> dict:
	"""The rotation (0 or :data:`LYING_TURN`) at which the pieces of ``gid`` lie as in the puzzle, with the aspect of
	the profile's cell (decision of Tiago 2026-11-29: here the cell is wider than tall, so the pieces wider than tall;
	a group shown «on its side» opens its W|E seams and overlaps its N|S ones). Measured shape only: each piece with
	a shape and 4 sides at its board pose at rotation 0 (:func:`group_theta`); a side whose chord points within 45° of
	the board's horizontal is «horizontal» (N/S), else «vertical» (E/W). ``largura_mm`` / ``altura_mm`` = mean chord of
	the horizontal / vertical sides over the group; ``rot`` = :data:`LYING_TURN` when the group at rotation 0 has the
	cell's aspect the wrong way round by at least :data:`LYING_MIN_MM` (``altura_mm - largura_mm`` >= it for a wide
	cell, the opposite for a tall one), else 0 (no shape, a square cell or a difference under the threshold keep the
	old rule, rotation 0). Returns ``{rot, largura_mm, altura_mm, n_pecas}``."""
	prof = project.profile
	s = project.sections[gid]
	cache = cache if cache is not None else {}
	hs, vs, n = [], [], 0
	for pid in s.cells_local:
		sh = project.shape(pid)
		if sh is None or not getattr(sh, "ok", True) or len(sh.sides) != 4:
			continue
		th = group_theta(project, pid, 0, cache)
		n += 1
		for sd in sh.sides:
			a = math.radians(float(sd.direction_deg) + float(th))
			(hs if abs(math.cos(a)) >= abs(math.sin(a)) else vs).append(float(sd.chord_mm))
	w = float(np.mean(hs)) if hs else None
	h = float(np.mean(vs)) if vs else None
	sign = float(np.sign(float(prof.cell_mm["w"]) - float(prof.cell_mm["h"])))     # +1: the cell is wider than tall
	rot = LYING_TURN if (sign and w is not None and h is not None and sign * (h - w) >= LYING_MIN_MM) else 0
	return {"rot": rot, "largura_mm": None if w is None else round(w, 3),
			"altura_mm": None if h is None else round(h, 3), "n_pecas": n}


def _nearest(project, gid: str, rot: int, centro, shown: dict) -> Optional[tuple]:
	"""The valid anchor at ``rot`` whose footprint centre is nearest ``centro``: ``(d², l0, c0)`` (ties: row, then
	column), None when the group fits nowhere at ``rot``."""
	prof = project.profile
	s = project.sections[gid]
	cl, cc = float(centro[0]), float(centro[1])
	local = footprint(s, {"l0": 0, "c0": 0, "rot": rot})
	r0, q0, r1, q1 = _box(local)
	ml = sum(c[0] for c in local) / len(local)
	mc = sum(c[1] for c in local) / len(local)
	blocked = _blocked(project, gid, shown)
	best = None
	for l0 in range(1 - r0, prof.rows - r1 + 1):
		for c0 in range(1 - q0, prof.cols - q1 + 1):
			if any((l0 + dl, c0 + dc) in blocked for dl, dc in local):
				continue
			key = ((l0 + ml - cl) ** 2 + (c0 + mc - cc) ** 2, l0, c0)
			if best is None or key < best:
				best = key
	return best


def initial_position(project, gid: str, centro=None, shown: Optional[dict] = None) -> Optional[dict]:
	"""Where «Mostrar no tabuleiro» puts ``gid`` (Q3): its effective position if it has one (``origem`` of
	:func:`src.projeto.mesa.effective_position`); else the likely place (:func:`likely_place`) when it is valid and
	:func:`place_calibrated` (the same zone filter as the served likely place, decision of Tiago 2026-11-18;
	``origem: "candidato"``); else the valid position whose footprint centre is nearest ``centro`` = (row, column)
	of the centre of the view, in cells (default the board centre; ties: anchor row, then column;
	``origem: "perto_da_vista"``) at the rotation of :func:`lying_rotation` (2026-11-29: the pieces lying wider than
	tall), falling back to rotation 0 (the old rule) when the group fits nowhere at that rotation; None when the
	group fits nowhere. The rotation chosen here is the program's: the caller writes ``rodado: false``."""
	s = project.sections.get(gid)
	if s is None or not mesa.is_loose(project, gid):
		return None
	if shown is None:
		shown = mesa.effective_positions(project)
	if gid in shown:
		return dict(shown[gid])
	lp = likely_place(project, gid, shown)
	if lp is not None and (lp.get("imagem") or place_calibrated(project.profile, lp["footprint"])):
		p = {"l0": lp["cell0"][0], "c0": lp["cell0"][1], "rot": lp["rot"], "mirror": lp["mirror"]}
		if valid(project, gid, p, shown) is None:
			return dict(p, origem="candidato")
	prof = project.profile
	if centro is None:
		centro = ((prof.rows + 1) / 2.0, (prof.cols + 1) / 2.0)
	rot = lying_rotation(project, gid)["rot"]
	best = _nearest(project, gid, rot, centro, shown)
	if best is None and rot != 0:
		rot = 0
		best = _nearest(project, gid, 0, centro, shown)
	if best is None:
		return None
	return {"l0": best[1], "c0": best[2], "rot": rot, "mirror": False, "origem": "perto_da_vista"}


# ---------------------------------------------------------------- «Rodar» (Q5 b) / sobreposto
def rotate(project, gid: str, pos: dict, delta: int = 90, shown: Optional[dict] = None) -> dict:
	"""``pos`` turned by ``delta`` degrees (multiple of 90, clockwise) about the centre of its footprint's box (rounded
	to whole cells, half up): ``{l0, c0, rot, mirror}``, or the refusal ``{'error': NAO_CABE_RODADO, 'motivo',
	'celula'}`` when the turned group does not fit there (never slid elsewhere)."""
	s = project.sections[gid]
	p = _pos(pos)
	if int(delta) % 90:
		return {"error": "Rodar: só de 90 em 90 graus.", "motivo": "rot_invalida"}
	new_rot = (p["rot"] + int(delta)) % 360
	b = _box(footprint(s, p))
	z = _box(footprint(s, {"l0": 0, "c0": 0, "rot": new_rot, "mirror": p["mirror"]}))
	out = {"l0": _round((b[0] + b[2]) / 2.0 - (z[0] + z[2]) / 2.0),
		   "c0": _round((b[1] + b[3]) / 2.0 - (z[1] + z[3]) / 2.0), "rot": new_rot, "mirror": p["mirror"]}
	bad = valid(project, gid, out, shown)
	if bad:
		return dict(bad, error=NAO_CABE_RODADO)
	return out


def sobreposto(project, gid: str, pos: Optional[dict], shown: Optional[dict] = None) -> Optional[dict]:
	"""None when the stored position ``pos`` is still valid, else why not (the refusal of
	:func:`src.projeto.mesa.check_position`: ``{error, motivo, celula}``). Derived, never written."""
	if pos is None:
		return None
	return valid(project, gid, pos, shown)


def count_loose(project) -> dict:
	"""``{grupos, pecas}`` of the visible loose groups (shown or not)."""
	n_g = n_p = 0
	for gid, s in project.sections.items():
		if mesa.is_loose(project, gid):
			n_g += 1
			n_p += len(s.cells_local)
	return {"grupos": n_g, "pecas": n_p}


# ---------------------------------------------------------------- the rotation before «Fixar» (C2, decisions 1–2)
def group_theta(project, pid: str, rot: int, cache: Optional[dict] = None, section=None) -> Optional[float]:
	"""Board pose (deg) of the section piece ``pid`` under an anchor of rotation ``rot``: the rule of
	:func:`src.desenho.render.initial_theta` for an anchored section (:func:`src.desenho.render.section_theta`: page rotation + body
	angle + ``rot`` for the legacy; the piece's rotation in the group for a group with ``rot_local``, F4b), for a group
	that is not anchored (yet)."""
	from src.desenho.render import section_theta
	return section_theta(project, pid, rot, cache, section=section)


def _piece_word(g: dict, outside: bool) -> str:
	"""The word of one graded piece (:func:`src.encaixe.consistency.grade_at`): ``discordam`` = a suspect grade
	(``impossivel`` / ``melhor_rotacao``, not ``explicada``); ``confirmam`` = no failing side, F sides right and every
	other assignment fails, with at least one neighbour outside the group (the group's own pieces cannot confirm
	where the group sits); ``sem_vizinhas`` = only neighbours of the group and nothing against; else ``inconclusivas``."""
	if g["grau"] is not None and not g["explicada"]:
		return "discordam"
	if not outside:
		return "sem_vizinhas"
	res, k0 = g["res"], g["k0"]
	cur = res[k0]
	if cur["n_fail"] == 0 and cur["f_ok"] and all(res[k]["n_fail"] > 0 or not res[k]["f_ok"] for k in range(4) if k != k0):
		return "confirmam"
	return "inconclusivas"


def rotation_check(project, gid: str, pos: dict, placements: Optional[dict] = None, shown: Optional[dict] = None,
				   checked: bool = False) -> dict:
	"""The neighbours' word on the rotation of ``gid`` at ``pos``, before it is anchored (correction C2; one
	criterion with the suspects since B2b, decision 1 of Tiago 2026-11-18).

	An invalid position (:func:`valid`) is refused before anything is evaluated: the refusal ``{error, motivo,
	celula}`` (``checked``: the caller has just validated it). Then the board as «Fixar» would leave it
	(:meth:`src.projeto.state.Project.anchor_section`): the placed pieces plus the members it places, i.e. ``em_seccao``,
	not a re-scan (``same_as``) and on a cell no piece holds; the others are not evaluated (``nao_avaliadas``:
	``re_scan`` / ``ja_colocada`` / ``celula_ocupada``). Each member it places that has a mounted orthogonal neighbour
	(of the group or not) is graded by :func:`src.encaixe.consistency.grade_at` at its future cell and pose (cyclic assignment
	of :func:`src.desenho.render.corner_register` with :func:`group_theta`; the placed neighbours with their own ``k``,
	``placements`` = the server's cache); the word per piece is :func:`_piece_word`; a member without 4 corners or
	without a corner registration there is ``inconclusivas``, one without any neighbour ``sem_vizinhas``.

	Returns ``{vizinhas: verdict, pecas: {pid: word}, rot_alt_deg: {pid: deg}, impossiveis: [pid] (impossivel in every
	rotation, not explicada), nao_avaliadas: {pid: motivo}, segundos}``."""
	from src.encaixe import consistency as C
	from src.desenho import render
	from src.leitura.legacy import _STEP
	t0 = time.perf_counter()
	if not checked:
		bad = valid(project, gid, pos, shown)
		if bad is not None:
			return dict(bad, segundos=round(time.perf_counter() - t0, 4))
	s = project.sections[gid]
	p = _pos(pos)
	placements = {} if placements is None else placements
	mounted = {tuple(q.celula): qid for qid, q in project.pieces.items() if q.estado == "colocada" and q.celula is not None}
	new, skipped = {}, {}
	for pid, rc in sorted(s.cells_local.items()):
		q = project.piece(pid)
		cell = tuple(section_cell(p, rc))
		if q.same_as:
			skipped[pid] = "re_scan"
		elif q.estado != "em_seccao":
			skipped[pid] = "ja_colocada"
		elif cell in mounted:
			skipped[pid] = "celula_ocupada"
		else:
			new[pid] = cell
	mounted.update({cell: pid for pid, cell in new.items()})
	cache, kmap, theta_cache, memo = {}, {}, {}, {}

	def k_of(q):
		if q not in kmap:
			sh = project.shape(q)
			if sh is None or not sh.ok or len(sh.corners) != 4:
				kmap[q] = None
			elif q in new:
				cr = render.corner_register(sh, project.profile, new[q], group_theta(project, q, p["rot"], theta_cache))
				kmap[q] = int(cr["k"]) if cr.get("ok") else None
			else:
				kmap[q] = C._k_of(project, q, placements, cache)
		return kmap[q]

	pecas, alt, imposs = {}, {}, []
	for pid in sorted(new):
		cell = new[pid]
		nbs = [mounted[(cell[0] + dl, cell[1] + dc)] for dl, dc in _STEP.values() if (cell[0] + dl, cell[1] + dc) in mounted]
		if not nbs:
			pecas[pid] = "sem_vizinhas"
			continue
		k0 = k_of(pid)
		if k0 is None:
			pecas[pid] = "inconclusivas"
			continue
		g = C.grade_at(project, pid, cell, k0, mounted, k_of, memo)
		if g["res"][k0]["n"] == 0:
			pecas[pid] = "inconclusivas"
			continue
		pecas[pid] = _piece_word(g, any(q not in new for q in nbs))
		if pecas[pid] == "discordam":
			if g["k_alt"] is not None:
				alt[pid] = C._rot_deg(g["k_alt"], k0)
			elif g["grau"] == "impossivel":
				imposs.append(pid)
	return {"vizinhas": verdict(pecas), "pecas": pecas, "rot_alt_deg": alt, "impossiveis": imposs,
			"nao_avaliadas": skipped, "segundos": round(time.perf_counter() - t0, 4)}


def aviso_discordam(project, pecas: dict) -> Optional[str]:
	"""The warning of «Fixar» when the neighbours disagree, naming the pieces (saco · nº), not the group:
	``'Saco 4 · nº 3: as peças ao lado dizem outra rotação.'``; None when no piece disagrees."""
	who = []
	for pid in sorted(pid for pid, w in pecas.items() if w == "discordam"):
		q = project.piece(pid)
		who.append(f"saco {q.lote} · nº {q.n_no_lote}" if q.lote is not None else f"peça {pid}")
	if not who:
		return None
	txt = ", ".join(who)
	return f"{txt[0].upper()}{txt[1:]}: {AVISO_DISCORDAM[0].lower()}{AVISO_DISCORDAM[1:]}"


def verdict(pecas: dict) -> str:
	"""Global word from the per-piece words: ``discordam`` if any piece disagrees, else ``confirmam`` if any
	confirms, else ``inconclusivas`` if any was checked, else ``sem_vizinhas``."""
	v = set(pecas.values())
	for w in ("discordam", "confirmam", "inconclusivas"):
		if w in v:
			return w
	return "sem_vizinhas"


def confidence(rot_fonte: str, vizinhas: str) -> str:
	"""``confianca`` of the anchor (decision 2 of Tiago): ``confirmado`` needs the rotation confirmed (``rot_fonte``
	``tiago`` or neighbours that confirm) and no neighbour that disagrees; else ``a_confirmar`` (any group size)."""
	if vizinhas == "discordam":
		return "a_confirmar"
	return "confirmado" if rot_fonte == "tiago" or vizinhas == "confirmam" else "a_confirmar"


# ---------------------------------------------------------------- image of the group
def group_frame(profile, section, rot: int, ppc: float) -> dict:
	"""Frame of :func:`group_rgba`: the local cells at ``rot`` with a hypothetical anchor at (0, 0) (``celulas``
	{pid: (dr, dc)}), their box ``origem_local`` (dr, dc of the top-left cell) and size ``celulas_n`` (rows, cols),
	the margin in cells, ``ppm`` (px per mm) and the output size ``W``, ``H``."""
	a = {"l0": 0, "c0": 0, "rot": int(rot) % 360, "mirror": False}
	cells = {pid: section_cell(a, rc) for pid, rc in section.cells_local.items()}
	r0, q0, r1, q1 = _box(cells.values())
	w_mm, h_mm = float(profile.cell_mm["w"]), float(profile.cell_mm["h"])
	ppm = float(ppc) / w_mm
	m = PNG_MARGIN_CELLS
	return {"celulas": cells, "origem_local": (r0, q0), "celulas_n": (r1 - r0 + 1, q1 - q0 + 1), "margem": m,
			"ppm": ppm, "W": int(round((q1 - q0 + 1 + 2 * m) * w_mm * ppm)),
			"H": int(round((r1 - r0 + 1 + 2 * m) * h_mm * ppm))}


def group_placements(project, gid: str, rot: int, cache: Optional[dict] = None, section=None) -> dict:
	"""``{pid: placement entry}`` of the group ``gid`` at ``rot`` in the frame of :func:`group_frame`: the cell of each
	piece is its local cell at ``rot`` counted from the top-left cell of the box = (1, 1) (board mm of that frame = the
	group image's mm minus the margin), and its pose is the board's (2026-11-29b): :func:`src.desenho.render.register_at`
	(corners / F lines, rule «cantos») from :func:`group_theta`, i.e. the pose the board would give the piece if the
	group were anchored there at ``rot``. A piece with a manual pose (only an anchored group: a manual pose belongs to
	the piece's current cell) keeps it, turned by ``rot`` minus the anchor's rotation. Pieces without a shape are
	left out. ``section``: a section not registered (a proposal, F4b), drawn the same way."""
	from src.desenho import render
	s = section if section is not None else project.sections[gid]
	a = {"l0": 0, "c0": 0, "rot": int(rot) % 360, "mirror": False}
	cells = {pid: section_cell(a, rc) for pid, rc in s.cells_local.items()}
	r0, q0, _, _ = _box(cells.values())
	cache = cache if cache is not None else {}
	out = {}
	for pid, (dr, dc) in cells.items():
		cell = (dr - r0 + 1, dc - q0 + 1)
		pm = render.manual_pose(project, pid) if section is None else None
		if pm is not None:
			d = float(rot) - float(s.anchor.get("rot") or 0)
			R = render._R(d)
			dd = R @ np.array([float(pm["dx_mm"]), float(pm["dy_mm"])])
			out[pid] = {"cell": list(cell), "theta_deg": float(pm["theta_deg"]) + d, "dx_mm": float(dd[0]),
						"dy_mm": float(dd[1]), "pivot_mm": [float(v) for v in pm["pivot_mm"]], "method": "manual",
						"manual": True}
			continue
		if project.shape(pid) is None:
			continue
		e = render.register_at(project, pid, cell, group_theta(project, pid, rot, cache, section=section))
		if "error" not in e:
			out[pid] = e
	return out


def group_rgba(project, gid: str, rot: int, ppc: float, ready=None, section=None) -> np.ndarray:
	"""The assembled group as straight RGBA uint8 (RGB order) in its local frame (:func:`group_frame`), transparent
	around the pieces, drawn as the board draws (2026-11-29b): the poses of :func:`group_placements` (the board's
	corner rule in the group's own cells), the crops ``ready(pid)`` (:func:`src.desenho.render.piece_ready`, e.g. the server's
	cache: the cleaned crop, the shadow rim dropped, the bleed) and the piece loop of :func:`src.desenho.render.compose_board`
	(bleed pass, then the pieces with depth priority, in cell order) over a transparent base. ``section``: a section
	not registered (a proposal before the user confirms it, F4b)."""
	from src.desenho import render
	s = section if section is not None else project.sections[gid]
	prof = project.profile
	fr = group_frame(prof, s, rot, ppc)
	ppm, W, H, m = fr["ppm"], fr["W"], fr["H"], fr["margem"]
	w_mm, h_mm = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	pls = group_placements(project, gid, rot, section=section)
	jobs = []
	for pid in sorted(pls, key=lambda q: (tuple(pls[q]["cell"]), q)):
		rd = ready(pid) if ready is not None else render.piece_ready(project, pid)
		if rd is not None:
			jobs.append((pid, pls[pid], rd))
	passes = ("bleed", "pieces") if jobs and all(rd[1] is not None for _, _, rd in jobs) else ("pieces",)
	acc = np.zeros((H, W, 3), np.float32)              # BGR, premultiplied (from black)
	alpha = np.zeros((H, W), np.float32)
	zbuf = np.full((H, W), -np.inf, np.float32)
	render._draw_jobs(acc, zbuf, jobs, prof, ppm, -m * w_mm * ppm, -m * h_mm * ppm, W, H, passes, True, alpha=alpha)
	a = alpha[..., None]
	rgb = acc[..., ::-1] / np.maximum(a, 1e-6)
	out = np.dstack([np.clip(rgb + 0.5, 0, 255), np.clip(a * 255 + 0.5, 0, 255)]).astype(np.uint8)
	out[..., :3][out[..., 3] == 0] = 0
	return out


DESTAQUE_RGB = (0, 220, 255)        # ciano: o âmbar da GUI não se vê nas peças amarelas (2026-12-21)
DESTAQUE_COR = 0.6                  # quanto da cor do destaque cobre a peça no lugar dela


def group_highlight_rgba(project, gid: str, rot: int, ppc: float, novas, so: bool = False, ready=None,
						 section=None) -> np.ndarray:
	"""The image of «this piece goes HERE in the group» (2026-12-21): the group of :func:`group_rgba` without ``novas``
	and, in their place, their own silhouette tinted :data:`DESTAQUE_RGB` with a solid outline and a dark rim. ``so=True``: only the
	``novas``, as they go in (same turn and scale), cropped to them."""
	import cv2
	from src.desenho import render
	novas = set(novas)

	def draw(dentro):
		def rd(pid):
			if (pid in novas) != dentro:
				return None
			return ready(pid) if ready is not None else render.piece_ready(project, pid)
		return group_rgba(project, gid, rot, ppc, ready=rd, section=section)
	pecas = draw(True)
	forma = pecas[..., 3] > 127
	if so:
		ys, xs = np.nonzero(pecas[..., 3])
		return pecas if not len(ys) else pecas[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
	out = draw(False)
	cor = np.array(DESTAQUE_RGB, np.float32)
	out[forma, :3] = np.clip(pecas[forma, :3] * (1 - DESTAQUE_COR) + cor * DESTAQUE_COR + 0.5, 0, 255).astype(np.uint8)
	out[forma, 3] = 255
	esp = max(2, int(round(ppc / 24)))
	k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * esp + 1, 2 * esp + 1))
	m = forma.astype(np.uint8)
	fora = cv2.dilate(m, k)
	rebordo = (cv2.dilate(fora, k) > 0) & (fora == 0)          # escuro, para se ver também no céu claro
	out[rebordo] = (8, 10, 14, 255)
	linha = (fora > 0) & (cv2.erode(m, k) == 0)
	out[linha, :3] = DESTAQUE_RGB
	out[linha, 3] = 255
	return out


# ---------------------------------------------------------------- groups the user assembled among loose pieces (F4b)
def is_tiago(project, gid) -> bool:
	"""``gid`` is a group the user confirmed among loose pieces (``fonte == 'tiago'`` with ``rot_local``)."""
	s = project.sections.get(gid) if isinstance(gid, str) else None
	return bool(s is not None and s.fonte == "tiago" and s.rot_local)


def tiago_member(project, pid: str) -> Optional[str]:
	"""The loose (not anchored) user group ``pid`` belongs to, or None."""
	p = project.pieces.get(pid)
	if p is None or not p.seccao_id or not is_tiago(project, p.seccao_id):
		return None
	return p.seccao_id if mesa.is_loose(project, p.seccao_id) else None


def _turn(dr: int, dc: int, q: int) -> tuple:
	for _ in range(q % 4):
		dr, dc = dc, -dr
	return dr, dc


def member_anchor(project, gid: str, pid: str, cell, rot: int) -> Optional[dict]:
	"""The anchor that puts member ``pid`` on ``cell`` with the fit rotation ``rot`` (side k faces ``DIRS[(k - rot) %
	4]``, :func:`src.encaixe.fit.theta_for` with sigma +1): group turn ``q = rot_local[pid] - rot`` quarter turns, ``(l0, c0)`` =
	``cell`` minus the member's local cell turned by ``q``. ``{l0, c0, rot (deg), mirror: False}``.

	A group without ``rot_local`` (2026-12-11: a legacy group of one sheet, its pieces also in the hole ranking): the
	quarter turn whose pose for the piece (:func:`group_theta`) is nearest the pose of the fit rotation
	(:func:`src.desenho.render.layout_theta`), within :data:`IMPLIED_TOL_DEG`, and the ``(l0, c0)`` that puts the piece on
	``cell`` at that turn; None without a shape or outside the tolerance."""
	s = project.sections[gid]
	if s.rot_local and pid in s.rot_local:
		q = (int(s.rot_local[pid]) - int(rot)) % 4
		dr, dc = _turn(int(s.cells_local[pid][0]), int(s.cells_local[pid][1]), q)
		return {"l0": int(cell[0]) - dr, "c0": int(cell[1]) - dc, "rot": 90 * q, "mirror": False}
	from src.imagem.locate import wrap_deg
	from src.desenho.render import layout_theta
	th = layout_theta(project.shape(pid), int(rot))
	if th is None:
		return None
	d = {q: abs(float(wrap_deg(group_theta(project, pid, 90 * q) - th))) for q in range(4)}
	q = min(d, key=lambda k: (d[k], k))
	if d[q] > IMPLIED_TOL_DEG:
		return None
	dr, dc = _turn(int(s.cells_local[pid][0]), int(s.cells_local[pid][1]), q)
	return {"l0": int(cell[0]) - dr, "c0": int(cell[1]) - dc, "rot": 90 * q, "mirror": False}


def loose_member(project, pid: str) -> Optional[str]:
	"""The loose (not anchored, visible) group ``pid`` belongs to as a piece still ``em_seccao``, or None (2026-12-11:
	any loose group, also the legacy ones; :func:`tiago_member` only the ones the user confirmed among loose pieces)."""
	p = project.pieces.get(pid)
	if p is None or p.estado != "em_seccao" or not p.seccao_id or p.seccao_id not in project.sections:
		return None
	return p.seccao_id if mesa.is_loose(project, p.seccao_id) else None


def implied_anchor(project, gid: str) -> Optional[dict]:
	"""The anchor the members placed by hand imply (F4b, point 4: pieces placed before the group was confirmed), or
	None when no member is placed. Each placed member votes for the whole turn of the group whose pose for it
	(:func:`group_theta`) is nearest its board pose (:func:`src.encaixe.fit.placed_theta`), within :data:`IMPLIED_TOL_DEG`, and
	for the cell that puts it on its own cell. One vote for all: ``{l0, c0, rot, mirror, pecas}``; votes that disagree
	(or a member without a pose / out of tolerance): ``{error, desacordo: pid, pecas}``."""
	from src.encaixe.fit import placed_theta
	from src.imagem.locate import wrap_deg
	s = project.sections.get(gid)
	if s is None or not s.rot_local:
		return None
	placed = sorted(pid for pid in s.cells_local if project.piece(pid).estado == "colocada"
					and project.piece(pid).celula is not None)
	if not placed:
		return None
	votes = {}
	for pid in placed:
		th = placed_theta(project, pid)
		if th is None:
			return {"error": f"{pid} está colocada sem pose: não dá o lugar do grupo.", "desacordo": pid, "pecas": placed}
		d = {q: abs(float(wrap_deg(group_theta(project, pid, 90 * q, section=s) - th))) for q in range(4)}
		q = min(d, key=lambda k: (d[k], k))
		if d[q] > IMPLIED_TOL_DEG:
			return {"error": f"{pid} está colocada numa rotação que não é a do grupo.", "desacordo": pid, "pecas": placed}
		dr, dc = _turn(int(s.cells_local[pid][0]), int(s.cells_local[pid][1]), q)
		cell = project.piece(pid).celula
		votes[pid] = (int(cell[0]) - dr, int(cell[1]) - dc, 90 * q)
	first = votes[placed[0]]
	for pid in placed[1:]:
		if votes[pid] != first:
			return {"error": f"{pid} e {placed[0]} estão colocadas em lugares que não são do mesmo grupo.",
					"desacordo": pid, "pecas": placed}
	return {"l0": first[0], "c0": first[1], "rot": first[2], "mirror": False, "pecas": placed}


def group_candidates(project, gid: str, art=None, prior=None, n: int = 3) -> list:
	"""Stored candidates (``Section.candidates``, the legacy format: ``cell0``, ``rot``, ``mirror``, ``score``,
	``margin``) of a user group, by colour: :func:`src.imagem.locate.locate_group` with each member's crop turned to the
	group's frame (:func:`group_theta` at 0), the F sides in the group's directions, no mirror, the loose-pieces prior
	(``prior_expect = 0``), and every cell allowed except those of placed pieces that are not members on their own cell.
	``margin`` = :func:`src.leitura.legacy.distinct_margin` of the placements (the same for the ``n`` kept, as the legacy). [] when
	the art or a member's colour is missing.

	Where the picture places pieces and has already been compared with the art (2026-12-22), they are the ones of
	:func:`picture_places` instead: right in the 66 fixed groups with art, and made in milliseconds."""
	pic = picture_places(project, gid) if art is None and prior is None else None
	if pic is not None:
		return pic[:n]
	from src.leitura.legacy import _project_art, _project_prior, distinct_margin
	from src.imagem.locate import locate_group
	from src.desenho.render import DIRS
	s = project.sections[gid]
	prof = project.profile
	art = _project_art(project, art)
	if art is None:
		return []
	if prior is None:
		prior = _project_prior(project)
	items = []
	for pid, rc in sorted(s.cells_local.items()):
		q = project.piece(pid)
		if q.mean_lab is None:
			return []
		sh = project.shape(pid)
		it = {"mean_lab": q.mean_lab, "rc": (int(rc[0]), int(rc[1])), "rgba": project.crop_rgba(pid),
			  "mm_per_px": project.piece_mm_per_px(pid),
			  "theta_deg": group_theta(project, pid, 0, section=s), "shape": sh}
		if sh is not None and sh.ok and len(sh.sides) == 4 and pid in s.rot_local:
			it["flat_dirs"] = {DIRS[(k - int(s.rot_local[pid])) % 4] for k, sd in enumerate(sh.sides) if sd.kind == "F"}
		items.append(it)
	am = np.ones((prof.rows, prof.cols), bool)
	for (l, c), cell in project.board.iter_cells():
		if cell["estado"] == "colocada" and cell["peca_id"] not in s.cells_local:
			am[l - 1, c - 1] = False
	res = locate_group(items, prof, art, constraints={"allowed": am}, prior=prior, topk=5, mirror=False, refine=True,
					   prior_expect=0)
	if not res:
		return []
	mg, _ = distinct_margin(res)
	out = []
	for r in res:
		if not np.isfinite(r["score"]):
			continue
		out.append({"cell0": [int(r["cell0"][0]), int(r["cell0"][1])], "rot": int(r["rot"]), "mirror": False,
					"score": round(float(r["score"]), 3), "margin": None if not np.isfinite(mg) else round(float(mg), 3)})
		if len(out) == n:
			break
	return out
