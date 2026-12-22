"""Tests for :mod:`src.encaixe.grupos` (F4, B2): the pure logic of the loose groups on the board.

Synthetic: the 8 x 6 rot180 profile and the groups of ``tests/test_mesa.py`` (G1 = L of 3 pieces
{(0,0), (0,1), (1,0)}, G2 = 1 piece, X = a loose piece). Covers the effective position (delegated to
:mod:`src.projeto.mesa`), the initial position of «Mostrar no tabuleiro» (Q3: candidate 1 with margin >= ``margin_min``
and free, else the valid position nearest the centre of the view), the validation, «Rodar» (Q5 b: no sliding,
«Não cabe aqui rodado: move primeiro»), ``sobreposto`` (derived, never written), the count of the pieces in loose
groups, the likely place (Q4 b), the confidence rule (decisions 1 and 2 of Tiago) and determinism.
"""

import os

import numpy as np
import pytest

from src.encaixe import grupos as GR
from src.projeto import mesa
from src.leitura.shape import analyse
from test_mesa import MMPP, _add, _photo, _w, groups, proj  # noqa: F401 - fixtures


def _cand(cell0, rot=0, margin=2.0, mirror=False):
	return {"cell0": list(cell0), "rot": rot, "mirror": mirror, "score": 1.0, "margin": margin}


@pytest.fixture
def cgroups(proj):
	"""G1 (L of 3) with candidate 1 at (2,2) rot 0 margin 2.0; G2 (1 piece) with candidate 1 at (4,4) margin 1.0
	(below margin_min 1.5); G3 (2 pieces in a row) without candidates; X loose."""
	a, b, c, d, e, f, x = _add(proj, 7)
	g1 = proj.register_section(None, "blocos", {a: (0, 0), b: (0, 1), c: (1, 0)}, candidates=[_cand((2, 2))])
	g2 = proj.register_section(None, "blocos", {d: (0, 0)}, candidates=[_cand((4, 4), margin=1.0)])
	g3 = proj.register_section(None, "blocos", {e: (0, 0), f: (0, 1)})
	return proj, g1, g2, g3, x


# ---------------------------------------------------------------- re-exports / validation
def test_footprint_and_effective_position_are_mesas(groups):
	pr, g1, g2, _ = groups
	assert GR.footprint is mesa.footprint
	assert GR.effective_position(pr, g1) is None
	_w(pr, g1, 2, 2, 90)
	assert GR.effective_position(pr, g1) == mesa.effective_position(pr, g1)


def test_valid_matches_check_position(groups):
	pr, g1, g2, x = groups
	pr.place(x, (3, 3))
	for pos in ({"l0": 2, "c0": 2, "rot": 0}, {"l0": 2, "c0": 3, "rot": 0}, {"l0": 6, "c0": 1, "rot": 0},
				{"l0": 2, "c0": 2, "rot": 90}, {"l0": 1, "c0": 1, "rot": 180}):
		assert GR.valid(pr, g1, pos) == mesa.check_position(pr, g1, pos["l0"], pos["c0"], pos["rot"])


# ---------------------------------------------------------------- initial position (Q3)
def test_initial_position_candidate_with_margin(cgroups):
	pr, g1, g2, g3, x = cgroups
	p = GR.initial_position(pr, g1, centro=(5.0, 7.0))
	assert (p["l0"], p["c0"], p["rot"], p["origem"]) == (2, 2, 0, "candidato")


def test_initial_position_candidate_below_margin_goes_near_the_view(cgroups):
	pr, g1, g2, g3, x = cgroups
	p = GR.initial_position(pr, g2, centro=(5.0, 7.0))
	assert (p["l0"], p["c0"], p["rot"], p["origem"]) == (5, 7, 0, "perto_da_vista")


def test_initial_position_candidate_taken_goes_near_the_view(cgroups):
	pr, g1, g2, g3, x = cgroups
	pr.place(x, (2, 3))                                           # under the candidate's footprint
	p = GR.initial_position(pr, g1, centro=(2.0, 3.0))
	assert p["origem"] == "perto_da_vista"
	assert GR.valid(pr, g1, p) is None
	assert (2, 3) not in GR.footprint(pr.sections[g1], p)


def test_initial_position_nearest_is_valid_and_deterministic(cgroups):
	pr, g1, g2, g3, x = cgroups
	pr.place(x, (3, 4))
	_w(pr, g2, 3, 5)
	ps = [GR.initial_position(pr, g3, centro=(3.2, 4.4)) for _ in range(3)]
	assert ps[0] == ps[1] == ps[2]
	p = ps[0]
	assert GR.valid(pr, g3, p) is None
	cells = GR.footprint(pr.sections[g3], p)
	# brute force: no valid position has its footprint centre nearer the view centre
	def d(pos):
		fp = GR.footprint(pr.sections[g3], pos)
		cl = sum(c[0] for c in fp) / len(fp)
		cc = sum(c[1] for c in fp) / len(fp)
		return (cl - 3.2) ** 2 + (cc - 4.4) ** 2
	best = min(d({"l0": l, "c0": c, "rot": 0}) for l in range(1, 7) for c in range(1, 9)
			   if GR.valid(pr, g3, {"l0": l, "c0": c, "rot": 0}) is None)
	assert d(p) == pytest.approx(best)
	assert all(pr.board[c]["estado"] != "colocada" for c in cells)


def test_initial_position_default_centre_and_no_room(cgroups):
	pr, g1, g2, g3, x = cgroups
	p = GR.initial_position(pr, g3)                               # the board centre (3.5, 4.5)
	assert p is not None and GR.valid(pr, g3, p) is None
	# fill every cell but one: a 2-piece group has no room
	for l in range(1, 7):
		for c in range(1, 9):
			if (l, c) != (6, 8):
				pr.mark_cell_full((l, c))
	assert GR.initial_position(pr, g3, centro=(1.0, 1.0)) is None
	q = GR.initial_position(pr, g2, centro=(1.0, 1.0))
	assert (q["l0"], q["c0"]) == (6, 8)


def test_initial_position_already_shown_is_the_effective_one(cgroups):
	pr, g1, g2, g3, x = cgroups
	_w(pr, g3, 5, 2, 90)
	p = GR.initial_position(pr, g3, centro=(1.0, 1.0))
	assert (p["l0"], p["c0"], p["rot"], p["origem"]) == (5, 2, 90, "mesa")


# ---------------------------------------------------------------- initial rotation: lying as in the puzzle (2026-11-29)
_TALL = analyse(np.array([[0, 0], [210, 0], [210, 220], [0, 220]]), MMPP)     # 17.8 x 18.6 mm: «on its side» at rot 0


@pytest.fixture
def wide(tmp_path):
	"""The cgroups layout in a profile whose cell is wider than tall (18.5 x 17.9 mm, like the real one): G3 (2 pieces
	in a row, _RECT, wider than tall) and a loose piece X."""
	from src.projeto.profile import PuzzleProfile
	from src.projeto.state import Project
	pp = tmp_path / "puzzle.json"
	PuzzleProfile(id="t", grid={"cols": 8, "rows": 6}, cell_mm={"w": 18.5, "h": 17.9},
				  symmetry={"type": "rot180"}).save(str(pp))
	pr = Project.create(str(tmp_path / "proj"), str(pp))
	e, f, x = _add(pr, 3)
	g3 = pr.register_section(None, "blocos", {e: (0, 0), f: (0, 1)})
	return pr, g3, x


def _tall_group(pr, cells=((0, 0), (0, 1)), candidates=None):
	sid = pr.add_scan(None, dpi=300, lote=1)
	ps = [pr.add_piece(sid, {"index_in_scan": i, "n_no_lote": i + 1, "shape": _TALL}) for i in range(len(cells))]
	return pr.register_section(None, "blocos", dict(zip(ps, cells)), candidates=candidates)


def test_lying_rotation_wide_pieces_stay_and_tall_pieces_turn(wide):
	pr, g3, x = wide
	lr = GR.lying_rotation(pr, g3)                                # _RECT: 18.6 wide x 17.8 tall
	assert lr["rot"] == 0 and lr["largura_mm"] > lr["altura_mm"] and lr["n_pecas"] == 2
	gt = _tall_group(pr)
	lt = GR.lying_rotation(pr, gt)
	assert lt["rot"] == GR.LYING_TURN == 90 and lt["altura_mm"] - lt["largura_mm"] >= GR.LYING_MIN_MM


def test_lying_rotation_square_cell_keeps_rot0(cgroups):
	"""A profile with a square cell has no lying side: the old rule (rot 0), even for tall pieces."""
	pr, g1, g2, g3, x = cgroups
	gt = _tall_group(pr)
	assert GR.lying_rotation(pr, gt)["rot"] == 0
	assert GR.initial_position(pr, gt, centro=(3.0, 4.0))["rot"] == 0


def test_initial_position_turns_a_group_on_its_side_to_lie(wide):
	"""A group of pieces taller than wide at rot 0 and with no likely place comes out lying (rot 90), at the valid
	position nearest the view; the same layout with wide pieces keeps rot 0."""
	pr, g3, x = wide
	gt = _tall_group(pr)
	p = GR.initial_position(pr, gt, centro=(3.0, 4.0))
	assert p["rot"] == 90 and p["origem"] == "perto_da_vista" and "rodado" not in p
	assert GR.valid(pr, gt, p) is None
	fp = GR.footprint(pr.sections[gt], p)
	assert len({c[1] for c in fp}) == 1 and len({c[0] for c in fp}) == 2        # the row of 2 now stands as a column
	assert GR.initial_position(pr, gt, centro=(3.0, 4.0)) == p                  # deterministic
	assert GR.initial_position(pr, g3, centro=(3.0, 4.0))["rot"] == 0


def test_initial_position_lying_does_not_fit_falls_back_to_rot0(wide):
	"""When the lying rotation fits nowhere on the board, the old rule (rot 0) is used."""
	pr, g3, x = wide
	gt = _tall_group(pr)
	for l in range(1, 7):
		for c in range(1, 9):
			if (l, c) not in ((6, 7), (6, 8)):                         # only a horizontal pair is left
				pr.mark_cell_full((l, c))
	p = GR.initial_position(pr, gt, centro=(1.0, 1.0))
	assert (p["l0"], p["c0"], p["rot"], p["origem"]) == (6, 7, 0, "perto_da_vista")


def test_initial_position_likely_place_keeps_its_rotation(wide):
	"""The likely place is not touched: a tall group with a candidate of margin >= margin_min goes there at the
	candidate's rotation (0 here), not at the lying one."""
	pr, g3, x = wide
	gt = _tall_group(pr, candidates=[_cand((2, 2))])
	p = GR.initial_position(pr, gt, centro=(5.0, 7.0))
	assert (p["l0"], p["c0"], p["rot"], p["origem"]) == (2, 2, 0, "candidato")


# ---------------------------------------------------------------- likely place (Q4 b)
def test_likely_place_only_with_margin(cgroups):
	pr, g1, g2, g3, x = cgroups
	lp = GR.likely_place(pr, g1)
	assert lp["cell0"] == [2, 2] and lp["rot"] == 0 and lp["margin"] == 2.0
	assert sorted(map(tuple, lp["footprint"])) == [(2, 2), (2, 3), (3, 2)]
	assert GR.likely_place(pr, g2) is None
	assert GR.likely_place(pr, g3) is None


# ---------------------------------------------------------------- «Rodar» (Q5 b)
def test_rotate_keeps_the_group_in_place(groups):
	pr, g1, g2, _ = groups
	s = pr.sections[g1]
	pos = {"l0": 3, "c0": 4, "rot": 0}
	r = GR.rotate(pr, g1, pos, 90)
	assert "error" not in r and r["rot"] == 90
	before, after = GR.footprint(s, pos), GR.footprint(s, r)
	bb = lambda fp: (min(c[0] for c in fp), min(c[1] for c in fp), max(c[0] for c in fp), max(c[1] for c in fp))  # noqa: E731
	assert bb(before) == bb(after) == (3, 4, 4, 5)               # the 2 x 2 box of the L stays where it was
	# four quarter turns come back to the start
	p = dict(pos)
	for _ in range(4):
		p = GR.rotate(pr, g1, p, 90)
	assert (p["l0"], p["c0"], p["rot"]) == (3, 4, 0)
	q = GR.rotate(pr, g1, pos, -90)
	assert q["rot"] == 270 and bb(GR.footprint(s, q)) == (3, 4, 4, 5)


def test_rotate_does_not_slide(groups):
	pr, g1, g2, x = groups
	pr.place(x, (4, 5))                                           # the cell the L would take when turned
	pos = {"l0": 3, "c0": 4, "rot": 0}
	assert GR.valid(pr, g1, pos) is None
	r = GR.rotate(pr, g1, pos, 90)
	assert r["error"] == "Não cabe aqui rodado: move primeiro." and r["motivo"] == "colocada"
	# a 3 x 1 bar at the edge: turning it leaves the board
	a, b, c = _add(pr, 3)
	g = pr.register_section(None, "blocos", {a: (0, 0), b: (0, 1), c: (0, 2)})
	r = GR.rotate(pr, g, {"l0": 1, "c0": 3, "rot": 0}, 90)
	assert r["error"] == "Não cabe aqui rodado: move primeiro." and r["motivo"] == "fora_da_grelha"


# ---------------------------------------------------------------- sobreposto
def test_sobreposto_is_derived(groups):
	pr, g1, g2, x = groups
	_w(pr, g1, 2, 2)
	pos = GR.effective_position(pr, g1)
	assert GR.sobreposto(pr, g1, pos) is None
	pr.place(x, (2, 3))                                           # a «Encaixa» under the shown group
	s = GR.sobreposto(pr, g1, GR.effective_position(pr, g1))
	assert s["motivo"] == "colocada" and s["celula"] == [2, 3] and s["error"]
	pr.unplace(x)
	pr.mark_cell_full((3, 2))
	assert GR.sobreposto(pr, g1, GR.effective_position(pr, g1))["motivo"] == "marcada"
	# never written: the mesa line is unchanged
	with open(mesa.mesa_path(pr), encoding="utf-8") as f:
		assert len(f.readlines()) == 1


# ---------------------------------------------------------------- count
def test_count_loose(proj):
	a, b, c, d, e, f = _add(proj, 6)
	g1 = proj.register_section(None, "blocos", {a: (0, 0), b: (0, 1), c: (1, 0)})
	g2 = proj.register_section(None, "blocos", {d: (0, 0)})
	g3 = proj.register_section(None, "blocos", {e: (0, 0)})
	proj.mark_same_as(e, f)                                       # only re-scans: not visible
	assert GR.count_loose(proj) == {"grupos": 2, "pecas": 4}
	proj.anchor_section(g2, 1, 1)
	assert GR.count_loose(proj) == {"grupos": 1, "pecas": 3}
	proj.unanchor_section(g2)
	assert GR.count_loose(proj) == {"grupos": 2, "pecas": 4}
	assert g3 in proj.sections


# ---------------------------------------------------------------- confidence (decisions 1 and 2 of Tiago, C1)
@pytest.mark.parametrize("rot_fonte,vizinhas,esperado", [
	("tiago", "confirmam", "confirmado"),
	("tiago", "sem_vizinhas", "confirmado"),
	("tiago", "inconclusivas", "confirmado"),
	("tiago", "discordam", "a_confirmar"),
	("programa", "confirmam", "confirmado"),
	("programa", "sem_vizinhas", "a_confirmar"),
	("programa", "inconclusivas", "a_confirmar"),
	("programa", "discordam", "a_confirmar"),
])
def test_confidence_rule(rot_fonte, vizinhas, esperado):
	assert GR.confidence(rot_fonte, vizinhas) == esperado


def test_global_verdict():
	assert GR.verdict({}) == "sem_vizinhas"
	assert GR.verdict({"P1": "sem_vizinhas", "P2": "sem_vizinhas"}) == "sem_vizinhas"
	assert GR.verdict({"P1": "sem_vizinhas", "P2": "confirmam"}) == "confirmam"
	assert GR.verdict({"P1": "inconclusivas", "P2": "sem_vizinhas"}) == "inconclusivas"
	assert GR.verdict({"P1": "confirmam", "P2": "inconclusivas"}) == "confirmam"
	assert GR.verdict({"P1": "confirmam", "P2": "discordam"}) == "discordam"


def test_nothing_is_written_by_the_pure_functions(cgroups):
	pr, g1, g2, g3, x = cgroups
	with open(pr.log_path, "rb") as f:
		log0 = f.read()
	GR.initial_position(pr, g1)
	GR.rotate(pr, g1, {"l0": 2, "c0": 2, "rot": 0}, 90)
	GR.sobreposto(pr, g1, {"l0": 2, "c0": 2, "rot": 0})
	GR.count_loose(pr)
	GR.likely_place(pr, g1)
	with open(pr.log_path, "rb") as f:
		assert f.read() == log0
	assert not os.path.exists(mesa.mesa_path(pr))


# ---------------------------------------------------------------- image of the group (2026-11-29b: the board's poses and loop)
def _img_project(tmp_path, scale=1.0, psis=(12.0, -31.0)):
	"""A loose group of two synthetic pieces side by side (Y ``BTTT`` at local (0,0), Z ``TTTB`` at (0,1): Y's E tab in
	Z's W blank), scanned at different angles ``psis`` and with different side deltas (misaligned in the scan),
	the body scaled by ``scale`` about its centre (< 1: a hairline gap at the seam, like a die cell a bit
	smaller than the nominal one). Crops on disk, so :func:`src.desenho.render.piece_ready` works. ``(project, gid, ids)``."""
	import cv2
	import numpy as np
	from PIL import Image

	import synth
	from src.leitura.shape import analyse
	from src.projeto.state import Project
	from test_query import BG, _piece_px
	from test_shape import MMPP
	prof = synth.profile(rows=4, cols=6, p90=None)
	pp = tmp_path / "puzzle.json"
	prof.save(str(pp))
	pr = Project.create(str(tmp_path / "proj"), str(pp))
	spec = [("Y", "BTTT", psis[0], (0.3, -0.2, 0.1, 0.0)), ("Z", "TTTB", psis[1], (-0.2, 0.1, 0.3, 0.2))]
	pts_all = [_piece_px(synth.body_mm(k, deltas=d) * scale, psi, (400 + 600 * i, 400))
			   for i, (_, k, psi, d) in enumerate(spec)]
	img = np.full((800, 600 * len(spec) + 200, 3), BG, np.uint8)
	for pts, col in zip(pts_all, [(200, 40, 40), (40, 60, 200)]):
		cv2.fillPoly(img, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], col)
	scan = tmp_path / "scan.png"
	Image.fromarray(img).save(scan)
	sid = pr.add_scan(str(scan), dpi=300, lote=1)
	os.makedirs(pr.p("crops"), exist_ok=True)
	ids = {}
	for i, ((name, _, _, _), pts) in enumerate(zip(spec, pts_all)):
		x0, y0 = np.floor(pts.min(0)).astype(int) - 10
		x1, y1 = np.ceil(pts.max(0)).astype(int) + 10
		al = np.zeros(img.shape[:2], np.uint8)
		cv2.fillPoly(al, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], 255)
		rel = f"crops/P{i + 1:04d}.png"
		Image.fromarray(np.ascontiguousarray(np.dstack([img, al])[y0:y1, x0:x1])).save(pr.p(rel))
		ids[name] = pr.add_piece(sid, {"index_in_scan": i, "n_no_lote": i + 1, "shape": analyse(pts, MMPP),
									   "contour": pts, "bbox": [int(x0), int(y0), int(x1 - x0), int(y1 - y0)],
									   "crop_path": rel})
	gid = pr.register_section(sid, "blocos", {ids["Y"]: (0, 0), ids["Z"]: (0, 1)})
	pr.save()
	return pr, gid, ids


def _seam_transparent_mm(rgba, gid, pr, rot=0, ppc=96.0):
	"""Widest transparent run (alpha < 128) across the seam between the group's two cells, over the lines from 8 % to
	92 % of the side, within ±3 mm of the seam (mm)."""
	import numpy as np
	fr = GR.group_frame(pr.profile, pr.sections[gid], rot, ppc)
	m, ppm = fr["margem"], fr["ppm"]
	w, h = float(pr.profile.cell_mm["w"]), float(pr.profile.cell_mm["h"])
	xs, half = int(round((m + 1) * w * ppm)), int(round(3.0 * ppm))
	best = 0
	for y in range(int(round((m + 0.08) * h * ppm)), int(round((m + 0.92) * h * ppm))):
		line = rgba[y, xs - half:xs + half, 3] < 128
		run = 0
		for v in line:
			run = run + 1 if v else 0
			best = max(best, run)
	return best / ppm


def test_group_image_has_no_transparent_seam_in_a_misaligned_group(tmp_path):
	"""The image of a loose group draws as the board does: the bleed pass under the pieces fills a hairline gap at a
	seam. Without it (the image before 2026-11-29b: the cleaned crops «over», nothing under them) the seam of a
	misaligned group with a small gap shows a transparent stripe; with it the stripe is gone."""
	from src.desenho import render
	pr, gid, ids = _img_project(tmp_path, scale=(18.5 - 0.4) / 18.5)
	new = GR.group_rgba(pr, gid, 0, 96.0)
	old_style = GR.group_rgba(pr, gid, 0, 96.0, ready=lambda pid: render.piece_ready(pr, pid, bleed_mm=0.0))
	before, after = _seam_transparent_mm(old_style, gid, pr), _seam_transparent_mm(new, gid, pr)
	assert before >= 0.3                       # the gap is there without the board's loop
	assert after < 0.1 and after < before      # ... and filled with it
	# both pieces are in the image, transparent around them
	a = new[..., 3] > 127
	assert 0.25 < a.mean() < 0.9


def test_group_poses_are_the_boards_corner_poses(tmp_path):
	""":func:`src.encaixe.grupos.group_placements` = the pose :func:`src.desenho.render.register_piece` gives each piece once the group
	is anchored at that rotation (same theta, same offset from the cell centre, same pivot), in every rotation."""
	import numpy as np
	from src.desenho import render
	pr, gid, ids = _img_project(tmp_path)
	for rot in (0, 90, 180, 270):
		loc = GR.group_placements(pr, gid, rot)
		l0, c0 = (2, 2) if rot in (0, 180) else (2, 3)
		pr.anchor_section(gid, l0, c0, rot=rot)
		for pid in ids.values():
			b = render.register_piece(pr, pid, art=None, image=False)
			assert "error" not in b
			e = loc[pid]
			assert e["theta_deg"] == pytest.approx(b["theta_deg"], abs=1e-9)
			assert (e["dx_mm"], e["dy_mm"]) == pytest.approx((b["dx_mm"], b["dy_mm"]), abs=1e-9)
			assert np.allclose(e["pivot_mm"], b["pivot_mm"])
			assert e.get("rotation") == b.get("rotation") == "corners"
		pr.unanchor_section(gid)


def test_group_placements_frame_matches_group_frame(groups):
	"""The cells of :func:`src.encaixe.grupos.group_placements` are the local cells of :func:`src.encaixe.grupos.group_frame` counted
	from the top-left of the box = (1, 1) (the image's frame minus the margin), in every rotation."""
	pr, g1, _, _ = groups
	for rot in (0, 90, 180, 270):
		fr = GR.group_frame(pr.profile, pr.sections[g1], rot, 96.0)
		r0, q0 = fr["origem_local"]
		pls = GR.group_placements(pr, g1, rot)
		assert {pid: tuple(e["cell"]) for pid, e in pls.items()} == {
			pid: (dr - r0 + 1, dc - q0 + 1) for pid, (dr, dc) in fr["celulas"].items()}
