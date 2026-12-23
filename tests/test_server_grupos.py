"""Tests for the loose groups in the server (F4, B2): ``/api/grupos*`` on a synthetic board.

The board (4 x 6 synthetic profile of ``tests/test_query.py``, pieces made by ``tests/synth.py``, kinds top, right,
bottom, left in the board pose):

* A ``TBTB`` placed at (2,3);
* G1 = one piece X ``BBBT``: at (2,4) rot 0 its W side (T) meets A's E side (B), so the neighbour confirms rot 0;
  at rot 90 / 180 it puts a B on A's B: the neighbour disagrees;
* G2 = Y ``BTTT`` at local (0,0) + Z ``TTTB`` at local (0,1): at (3,3) rot 0 Y sits under A (B under T) and Z has
  no neighbour outside the group;
* W ``TBTB`` loose (the «Encaixa» of the concurrency test).

The groups' pieces are scanned at the same angle (a legacy page), so their board pose comes from the section
rotation (``render.initial_theta``). Covers: ``GET /api/grupos`` (likely place only with margin >= ``margin_min``),
«Mostrar» / «Mover» without re-query and without ``board_changed`` (only ``grupos_changed``), criterion 11 byte for
byte after 10 «Mover», «Fixar» = anchor with ``fonte manual``, ``rot_fonte`` decided by the server from the
``rodado`` lines of ``mesa.jsonl`` (C1) and the neighbours' check piece by piece (C2; one criterion with the suspects since B2b), the 2 refusals of C3,
«Tirar o grupo inteiro do lugar» putting the group back in the list (Q10 a inverted 2026-11-29), «Tirar do
tabuleiro» (``oculto``), the PNG of the group, and a
«Encaixa» racing a «Mover» (20 runs).
"""

import os
import re
import threading

import cv2
import numpy as np
import pytest
from PIL import Image

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

import synth  # noqa: E402
from src.encaixe import consistency as C  # noqa: E402
from src.projeto import mesa  # noqa: E402
from src.interface import server as S  # noqa: E402
from src.leitura.shape import analyse  # noqa: E402
from src.projeto.state import Project, replay  # noqa: E402
from test_query import BG, _piece_px  # noqa: E402
from test_shape import MMPP  # noqa: E402

PSI_A, PSI_W, PSI_G = 23.0, 50.0, 12.0


def _board_project(tmp_path, cand1=None, cand2=None, zones=None):
	"""``(project, ids)``; ``cand1`` / ``cand2``: candidate dicts of G1 / G2 (None = no candidate); ``zones``: the
	``image_zones`` of the profile (default none: no zone rows, so no zone filter)."""
	prof = synth.profile(rows=4, cols=6, p90=None)
	if zones:
		prof.image_zones = zones
	pp = tmp_path / "puzzle.json"
	prof.save(str(pp))
	pr = Project.create(str(tmp_path / "proj"), str(pp))
	spec = [("A", "TBTB", PSI_A), ("W", "TBTB", PSI_W), ("X", "BBBT", PSI_G), ("Y", "BTTT", PSI_G), ("Z", "TTTB", PSI_G)]
	pts_all = [_piece_px(synth.body_mm(k, deltas=(0.3 * i, -0.2, 0.1, 0.2 * i)), psi, (400 + 600 * i, 400))
			   for i, (_, k, psi) in enumerate(spec)]
	img = np.full((800, 600 * len(spec) + 200, 3), BG, np.uint8)
	cols = [(200, 40, 40), (40, 60, 200), (210, 170, 30), (60, 200, 200), (170, 60, 190)]
	for pts, col in zip(pts_all, cols):
		cv2.fillPoly(img, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], col)
	scan = tmp_path / "scan.png"
	Image.fromarray(img).save(scan)
	sid = pr.add_scan(str(scan), dpi=300, lote=4)
	os.makedirs(pr.p("crops"), exist_ok=True)
	ids = {}
	for i, ((name, _, _), pts) in enumerate(zip(spec, pts_all)):
		x0, y0 = np.floor(pts.min(0)).astype(int) - 10
		x1, y1 = np.ceil(pts.max(0)).astype(int) + 10
		al = np.zeros(img.shape[:2], np.uint8)
		cv2.fillPoly(al, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], 255)
		rel = f"crops/P{i + 1:04d}.png"
		Image.fromarray(np.ascontiguousarray(np.dstack([img, al])[y0:y1, x0:x1])).save(pr.p(rel))
		ids[name] = pr.add_piece(sid, {"index_in_scan": i, "n_no_lote": i + 1, "shape": analyse(pts, MMPP),
									   "contour": pts, "bbox": [int(x0), int(y0), int(x1 - x0), int(y1 - y0)],
									   "crop_path": rel})
	pr.place(ids["A"], (2, 3), theta_deg=-PSI_A)
	ids["G1"] = pr.register_section(sid, "blocos", {ids["X"]: (0, 0)}, candidates=[cand1] if cand1 else [])
	ids["G2"] = pr.register_section(sid, "blocos", {ids["Y"]: (0, 0), ids["Z"]: (0, 1)}, candidates=[cand2] if cand2 else [])
	pr.save()
	return pr, ids


def _cand(cell0, rot=0, margin=2.0):
	return {"cell0": list(cell0), "rot": rot, "mirror": False, "score": 1.0, "margin": margin}


def _env(tmp_path, **kw):
	from src.encaixe.query import run_query
	pr, ids = _board_project(tmp_path, **kw)
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	return gui, TestClient(S.create_app(gui)), ids


@pytest.fixture
def env(tmp_path):
	return _env(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=1.0))


def _ok_on_disk(path):
	pr = Project.open(path)
	assert pr.check_invariants(disk=True) == []
	rb, _ = replay(pr.log_path, pr.profile)
	assert rb == pr.board
	return pr


def _grupo(cl, gid):
	r = cl.get("/api/grupos")
	assert r.status_code == 200, r.text
	return next(g for g in r.json()["grupos"] if g["id"] == gid)


def _names(gui, seq0):
	return [n for _, n, _ in gui.events_after(seq0)]


# ---------------------------------------------------------------- GET
def test_get_lists_loose_groups_with_likely_place_only_with_margin(env):
	gui, cl, ids = env
	d = cl.get("/api/grupos").json()
	assert [g["id"] for g in d["grupos"]] == [ids["G1"], ids["G2"]]
	assert d["n_grupos"] == 2 and d["n_pecas"] == 3
	g1, g2 = d["grupos"]
	assert g1["n"] == 1 and g2["n"] == 2
	# F4b (a): G1 has a served likely place, so it is shown by itself there (derived, origem «provavel»)
	assert g1["mostrado"] is True and g1["automatico"] is True and g1["posicao"]["origem"] == "provavel"
	assert g1["footprint"] == [[2, 4]] and g1["sobreposto"] is None
	assert g2["mostrado"] is False and g2["automatico"] is False and g2["posicao"] is None and g2["footprint"] is None
	assert not os.path.exists(mesa.mesa_path(gui.pr))                     # nothing written by showing it
	assert g1["lugar_provavel"]["cell0"] == [2, 4] and g1["lugar_provavel"]["footprint"] == [[2, 4]]
	assert g2["lugar_provavel"] is None                            # margin 1.0 < margin_min 1.5
	assert [p["id"] for p in g2["pecas"]] == sorted([ids["Y"], ids["Z"]])
	assert all(p["lote"] == 4 and p["n_no_lote"] for p in g2["pecas"])
	assert g2["imagem"]["url"].startswith(f"/api/grupos/{ids['G2']}.png")


def _mk(p):
	p.mkdir()
	return p


def test_likely_place_only_in_calibrated_zones(tmp_path):
	"""Decision 1 of Tiago (B4): with image zones in the profile, the likely place is served only where every cell of
	its footprint lies in a zone with a calibrated ``dE_p90``; elsewhere ``lugar_provavel`` is None."""
	zones = {"alto": {"rows": [1, 2], "dE_p90": 15.0}, "baixo": {"rows": [3, 4], "dE_p90": None}}
	gui, cl, ids = _env(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=2.0), zones=zones)
	assert _grupo(cl, ids["G1"])["lugar_provavel"]["cell0"] == [2, 4]          # row 2: zone «alto», calibrated
	assert _grupo(cl, ids["G2"])["lugar_provavel"] is None                      # rows 3-4: zone «baixo», no p90
	# the same candidates in a profile with no zone rows (the other tests): not filtered
	gui2, cl2, ids2 = _env(_mk(tmp_path / "sem"), cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=2.0))
	assert _grupo(cl2, ids2["G1"])["lugar_provavel"] is not None


def test_mostrar_uses_the_candidate_only_in_calibrated_zones(tmp_path):
	"""Decision of Tiago 2026-11-18 (correction 1b of B4): «Mostrar no tabuleiro» applies the same zone filter as the
	likely place: a candidate in a zone without ``dE_p90`` is not the initial position (the valid position nearest the
	view is); a candidate in a calibrated zone is."""
	from src.encaixe import grupos as GR
	zones = {"alto": {"rows": [1, 2], "dE_p90": 15.0}, "baixo": {"rows": [3, 4], "dE_p90": None}}
	gui, cl, ids = _env(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=2.0), zones=zones)
	p1 = GR.initial_position(gui.pr, ids["G1"], centro=(1.0, 1.0))
	assert (p1["l0"], p1["c0"], p1["origem"]) == (2, 4, "candidato")
	p2 = GR.initial_position(gui.pr, ids["G2"], centro=(1.0, 1.0))
	assert p2["origem"] == "perto_da_vista" and (p2["l0"], p2["c0"]) == (1, 1)
	r = cl.post(f"/api/grupos/{ids['G2']}/mostrar", json={"centro": [1.0, 1.0]})
	assert r.status_code == 200, r.text
	assert r.json()["grupo"]["posicao"]["l0"] == 1 and r.json()["grupo"]["posicao"]["c0"] == 1
	# the same candidate with no zone rows: it is the initial position
	gui2, cl2, ids2 = _env(_mk(tmp_path / "sem"), cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=2.0))
	p = GR.initial_position(gui2.pr, ids2["G2"], centro=(1.0, 1.0))
	assert (p["l0"], p["c0"], p["origem"]) == (3, 3, "candidato")


# ---------------------------------------------------------------- mostrar / mover: no re-query, no board_changed
def test_mostrar_and_mover_no_requery_no_board_changed(env, monkeypatch):
	gui, cl, ids = env
	import src.encaixe.query as Q
	calls = []
	monkeypatch.setattr(Q, "run_query", lambda *a, **k: calls.append(1) or [])
	seq0 = gui.seq
	r = cl.post(f"/api/grupos/{ids['G1']}/mostrar", json={"centro": [3.0, 3.0]})
	assert r.status_code == 200, r.text
	g = r.json()["grupo"]
	assert g["mostrado"] and g["posicao"]["l0"] == 2 and g["posicao"]["c0"] == 4 and g["posicao"]["origem"] == "provavel"
	assert not os.path.exists(mesa.mesa_path(gui.pr)) and "grupos_changed" not in _names(gui, seq0)    # F4b (a): already shown, nothing written
	r = cl.post(f"/api/grupos/{ids['G1']}/mover", json={"l0": 4, "c0": 6, "rot": 0})
	assert r.status_code == 200, r.text
	assert r.json()["grupo"]["footprint"] == [[4, 6]] and r.json()["grupo"]["posicao"]["origem"] == "mesa"
	names = _names(gui, seq0)
	assert names.count("grupos_changed") == 1
	assert "board_changed" not in names and "fetch_changed" not in names
	assert calls == []
	# an invalid move goes back with a phrase; nothing written
	n0 = sum(1 for _ in open(mesa.mesa_path(gui.pr), encoding="utf-8"))
	r = cl.post(f"/api/grupos/{ids['G1']}/mover", json={"l0": 2, "c0": 3, "rot": 0})
	assert r.status_code == 409 and r.json()["motivo"] == "colocada" and "já tem uma peça" in r.json()["error"]
	r = cl.post(f"/api/grupos/{ids['G1']}/mover", json={"l0": 5, "c0": 1, "rot": 0})
	assert r.status_code == 409 and r.json()["motivo"] == "fora_da_grelha"
	assert sum(1 for _ in open(mesa.mesa_path(gui.pr), encoding="utf-8")) == n0
	# a second «Mostrar» of a shown group writes nothing and answers where it is
	r = cl.post(f"/api/grupos/{ids['G1']}/mostrar", json={})
	assert r.status_code == 200 and r.json()["grupo"]["posicao"]["c0"] == 6
	assert sum(1 for _ in open(mesa.mesa_path(gui.pr), encoding="utf-8")) == n0


def test_mover_rodar_and_refusal_rotated(env):
	gui, cl, ids = env
	assert cl.post(f"/api/grupos/{ids['G2']}/mostrar", json={"centro": [4.0, 5.5]}).status_code == 200
	r = cl.post(f"/api/grupos/{ids['G2']}/mover", json={"l0": 4, "c0": 5, "rot": 0})
	assert r.status_code == 200, r.text
	# turning the 1 x 2 bar on the bottom row leaves the board: no sliding
	r = cl.post(f"/api/grupos/{ids['G2']}/mover", json={"rodar": 90})
	assert r.status_code == 409 and r.json()["error"] == "Não cabe aqui rodado: move primeiro."
	r = cl.post(f"/api/grupos/{ids['G2']}/mover", json={"l0": 3, "c0": 5, "rot": 0})
	assert r.status_code == 200
	r = cl.post(f"/api/grupos/{ids['G2']}/mover", json={"rodar": 90})
	assert r.status_code == 200, r.text
	g = r.json()["grupo"]
	assert g["posicao"]["rot"] == 90 and g["rodado"] is True
	assert sorted(map(tuple, g["footprint"])) in ([(3, 5), (4, 5)], [(3, 6), (4, 6)], [(2, 5), (3, 5)], [(2, 6), (3, 6)])


def test_mover_requires_a_shown_group(env):
	gui, cl, ids = env
	r = cl.post(f"/api/grupos/{ids['G2']}/mover", json={"l0": 4, "c0": 6, "rot": 0})
	assert r.status_code == 409 and r.json()["motivo"] == "nao_mostrado"
	assert cl.post("/api/grupos/G9999/mover", json={"l0": 1, "c0": 1, "rot": 0}).status_code == 404


# ---------------------------------------------------------------- criterion 11: byte for byte after 10 «Mover»
def test_criterion_11_ten_moves_change_no_byte(env):
	gui, cl, ids = env
	pl = gui.pr.p("render", "placements.json")
	cl.get("/api/board.jpg?ppc=60")                                 # the raster and the placements exist
	cl.post(f"/api/grupos/{ids['G2']}/mostrar", json={"centro": [4.0, 2.0]})

	def snap():
		with open(gui.pr.log_path, "rb") as f:
			log = f.read()
		with open(pl, "rb") if os.path.exists(pl) else open(os.devnull, "rb") as f:
			plb = f.read()
		return (log, gui.render_version(), cl.get("/api/board.jpg?ppc=60").content,
				cl.get("/api/board.jpg?ppc=100&region=1,1,4,6").content,
				cl.get("/api/board.jpg?ppc=120&region=2,2,3,4").content, plb)
	before = snap()
	moves = [(4, 1, 0), (4, 2, 0), (3, 1, 0), (4, 4, 0), (3, 4, 0), (3, 5, 0), (4, 5, 0), (4, 4, 0), (4, 1, 0), (3, 1, 0)]
	for l0, c0, rot in moves:
		r = cl.post(f"/api/grupos/{ids['G2']}/mover", json={"l0": l0, "c0": c0, "rot": rot})
		assert r.status_code == 200, (l0, c0, r.text)
	after = snap()
	for k, (a, b) in enumerate(zip(before, after)):
		assert a == b, f"item {k} mudou"


# ---------------------------------------------------------------- fixar: rot_fonte (C1) x vizinhas (C2)
SCEN = {
	# name: (candidate of G1, «Rodar» deltas before «Fixar», rot_fonte, vizinhas, confianca)
	"sem_rodar_confirmam": (_cand((2, 4), 0), [], "programa", "confirmam", "confirmado"),
	"sem_rodar_discordam": (_cand((2, 4), 90), [], "programa", "discordam", "a_confirmar"),
	"sem_rodar_sem_vizinhas": (_cand((4, 1), 0), [], "programa", "sem_vizinhas", "a_confirmar"),
	"rodar_confirmam": (_cand((2, 4), 90), [-90], "tiago", "confirmam", "confirmado"),
	"rodar_discordam": (_cand((2, 4), 0), [90], "tiago", "discordam", "a_confirmar"),
	"rodar_sem_vizinhas": (_cand((4, 1), 0), [90], "tiago", "sem_vizinhas", "confirmado"),
}


def _no_board_wide_evaluate(monkeypatch):
	"""C2: ``consistency.evaluate`` never runs inside the check of «Fixar» (the background suspects pass that follows
	every write still may)."""
	from src.encaixe import grupos as GR
	inside, seen = threading.local(), []
	orig_check, orig_eval = GR.rotation_check, C.evaluate

	def check(*a, **k):
		inside.on = True
		try:
			return orig_check(*a, **k)
		finally:
			inside.on = False

	def evaluate(*a, **k):
		if getattr(inside, "on", False):
			seen.append(1)
			raise AssertionError("consistency.evaluate dentro da verificação do «Fixar»")
		return orig_eval(*a, **k)
	monkeypatch.setattr(GR, "rotation_check", check)
	monkeypatch.setattr(C, "evaluate", evaluate)
	return seen


@pytest.mark.parametrize("name", list(SCEN))
def test_fixar_rot_fonte_and_neighbours(tmp_path, name, monkeypatch):
	cand, turns, rot_fonte, vizinhas, confianca = SCEN[name]
	gui, cl, ids = _env(tmp_path, cand1=cand)
	g1, x = ids["G1"], ids["X"]
	assert cl.post(f"/api/grupos/{g1}/mostrar", json={}).status_code == 200
	# to the candidate's position (B2b: a candidate the neighbours contradict is no likely place, so «Mostrar» may
	# put the group elsewhere; a «Mover» that carries a rotation is not «Rodar»)
	r = cl.post(f"/api/grupos/{g1}/mover", json={"l0": cand["cell0"][0], "c0": cand["cell0"][1], "rot": cand["rot"]})
	assert r.status_code == 200, r.text
	for t in turns:
		r = cl.post(f"/api/grupos/{g1}/mover", json={"rodar": t})
		assert r.status_code == 200, r.text
	_no_board_wide_evaluate(monkeypatch)
	seq0 = gui.seq
	r = cl.post(f"/api/grupos/{g1}/fixar", json={"rodado": False if turns else True})   # the browser has no say (C1)
	assert r.status_code == 200, r.text
	d = r.json()
	assert d["ok"] and d["rot_fonte"] == rot_fonte and d["vizinhas"] == vizinhas and d["confianca"] == confianca
	assert d["verificacao_s"] >= 0
	assert ("aviso" in d and "outra rotação" in d["aviso"]) == (vizinhas == "discordam")
	if vizinhas == "discordam":                                   # B2b: the warning names the piece, not the group
		assert d["aviso"].startswith(f"Saco 4 · nº {Project.open(gui.path).piece(x).n_no_lote}: ")
	if vizinhas == "sem_vizinhas":
		assert d["vizinhas_pecas"] == {x: "sem_vizinhas"}
	else:
		assert d["vizinhas_pecas"] == {x: vizinhas}
	names = _names(gui, seq0)
	assert "grupos_changed" in names and "board_changed" in names
	pr = _ok_on_disk(gui.path)
	ev = [e for e in pr.events() if e["action"] == "section_anchored"][-1]
	a = ev["anchor"]
	assert a["fonte"] == "manual" and a["rot_fonte"] == rot_fonte and a["vizinhas"] == vizinhas
	assert a["confianca"] == confianca
	eff_cell = tuple(cand["cell0"])
	assert pr.piece(x).estado == "colocada" and tuple(pr.piece(x).celula) == eff_cell
	assert all(g["id"] != g1 for g in cl.get("/api/grupos").json()["grupos"])


def test_fixar_after_reload_keeps_rot_fonte_tiago(tmp_path):
	"""C1: «Rodar» → a new Gui on the same project (a page reload, a request with no state) → «Fixar»: tiago."""
	gui, cl, ids = _env(tmp_path, cand1=_cand((2, 4), 90))
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g1}/mover", json={"l0": 2, "c0": 4, "rot": 90}).status_code == 200
	assert cl.post(f"/api/grupos/{g1}/mover", json={"rodar": -90}).status_code == 200
	gui.stop()
	gui2 = S.Gui(gui.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	cl2 = TestClient(S.create_app(gui2))
	assert _grupo(cl2, g1)["rodado"] is True
	d = cl2.post(f"/api/grupos/{g1}/fixar", json={}).json()
	assert d["rot_fonte"] == "tiago" and d["confianca"] == "confirmado"


def test_fixar_grades_every_piece_it_places(tmp_path, monkeypatch):
	"""B2b (decision 1 of Tiago): G2 at (3,3): Y has A above it (outside the group) and Z beside it; Z has only Y
	(inside). Both are graded by ``consistency.grade_at`` (the group's own pieces are neighbours); Z cannot confirm the
	place (no neighbour outside the group)."""
	gui, cl, ids = _env(tmp_path, cand2=_cand((3, 3), 0))
	cl.post(f"/api/grupos/{ids['G2']}/mostrar", json={})
	from src.encaixe import grupos as GR
	checked, inside = [], threading.local()
	orig, orig_check = C.grade_at, GR.rotation_check

	def spy(project, pid, *a, **k):
		if getattr(inside, "on", False):                             # not the suspects pass that follows the write
			checked.append(pid)
		return orig(project, pid, *a, **k)

	def check(*a, **k):
		inside.on = True
		try:
			return orig_check(*a, **k)
		finally:
			inside.on = False
	monkeypatch.setattr(C, "grade_at", spy)
	monkeypatch.setattr(GR, "rotation_check", check)
	d = cl.post(f"/api/grupos/{ids['G2']}/fixar", json={}).json()
	assert sorted(set(checked)) == sorted([ids["Y"], ids["Z"]])        # F4b: G2 is shown by itself, so its likely place is graded once more (the derived pass)
	assert d["vizinhas_pecas"] == {ids["Y"]: "confirmam", ids["Z"]: "sem_vizinhas"}
	assert d["vizinhas"] == "confirmam" and d["rot_fonte"] == "programa" and d["confianca"] == "confirmado"
	assert d["nao_avaliadas"] == {}


# ---------------------------------------------------------------- C3: refusals
def test_fixar_refuses_a_group_not_shown(env):
	gui, cl, ids = env
	n0 = len(gui.pr.events())
	r = cl.post(f"/api/grupos/{ids['G2']}/fixar", json={})
	assert r.status_code == 409 and r.json()["motivo"] == "nao_mostrado" and r.json()["error"]
	assert len(Project.open(gui.path).events()) == n0


def test_fixar_refuses_a_group_sobreposto(env):
	gui, cl, ids = env
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})                     # candidate (2,4): shown by itself (derived)
	assert cl.post(f"/api/grupos/{g1}/mover", json={"l0": 2, "c0": 4, "rot": 0}).status_code == 200   # its own position now
	r = cl.post("/api/confirm", json={"acao": "place", "piece": ids["W"], "cell": [2, 4], "theta_deg": -PSI_W,
									  "origin": "manual"})
	assert r.status_code == 200, r.text
	g = _grupo(cl, g1)
	assert g["sobreposto"]["motivo"] == "colocada" and g["sobreposto"]["celula"] == [2, 4]
	n0 = len(Project.open(gui.path).events())
	r = cl.post(f"/api/grupos/{g1}/fixar", json={})
	assert r.status_code == 409 and r.json()["motivo"] == "sobreposto" and r.json()["error"]
	assert len(Project.open(gui.path).events()) == n0


# ---------------------------------------------------------------- soltar (Q10 a inverted, 2026-11-29)
def test_soltar_puts_the_group_back_in_the_list(env):
	"""2026-11-29: «Tirar o grupo inteiro do lugar» takes the group off the board, back to the list (G2: no likely
	place, so nothing shows it by itself)."""
	gui, cl, ids = env
	g2 = ids["G2"]
	cl.post(f"/api/grupos/{g2}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g2}/mover", json={"l0": 4, "c0": 4, "rot": 0}).status_code == 200
	assert cl.post(f"/api/grupos/{g2}/fixar", json={}).status_code == 200
	seq0 = gui.seq
	r = cl.post("/api/confirm", json={"acao": "unanchor", "section": g2})
	assert r.status_code == 200, r.text
	assert "grupos_changed" in _names(gui, seq0)
	g = _grupo(cl, g2)
	assert not g["mostrado"] and g["posicao"] is None and g["footprint"] is None
	assert g["rodado"] is False
	_ok_on_disk(gui.path)


def test_soltar_a_group_with_a_likely_place_does_not_bring_it_back_by_itself(env):
	"""G1 has a served likely place (F4b a shows it there by itself); after Fixar + «Tirar o grupo inteiro do lugar» it
	stays in the list (the server writes an ``oculto`` line right after the unanchor)."""
	gui, cl, ids = env
	g1 = ids["G1"]
	assert _grupo(cl, g1)["automatico"] is True
	assert cl.post(f"/api/grupos/{g1}/fixar", json={}).status_code == 200
	assert cl.post("/api/confirm", json={"acao": "unanchor", "section": g1}).status_code == 200
	g = _grupo(cl, g1)
	assert not g["mostrado"] and g["lugar_provavel"] is not None
	assert mesa.read_hidden(gui.pr) == {g1}
	# the undo (anchor desfaz) anchors it again; the hidden line becomes stale
	assert cl.post("/api/confirm", json={"acao": "anchor", "section": g1, "cell": [2, 4], "rot": 0, "desfaz": True}).status_code == 200
	assert mesa.read_hidden(gui.pr) == set()
	_ok_on_disk(gui.path)


# ---------------------------------------------------------------- «Tirar do tabuleiro» (2026-11-29)
def test_tirar_takes_a_shown_group_off_and_repor_puts_it_back(env):
	gui, cl, ids = env
	g2 = ids["G2"]
	cl.post(f"/api/grupos/{g2}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g2}/mover", json={"l0": 3, "c0": 5, "rot": 0}).status_code == 200
	assert cl.post(f"/api/grupos/{g2}/mover", json={"rodar": 90}).status_code == 200
	cur = _grupo(cl, g2)["posicao"]
	n0 = len(Project.open(gui.path).events())
	seq0 = gui.seq
	r = cl.post(f"/api/grupos/{g2}/tirar", json={})
	assert r.status_code == 200, r.text
	d = r.json()
	assert d["linha"]["oculto"] is True and d["grupo"]["mostrado"] is False
	assert d["anterior"] == {"l0": cur["l0"], "c0": cur["c0"], "rot": cur["rot"], "mirror": False, "rodado": True}
	assert _names(gui, seq0) == ["grupos_changed"]
	assert len(Project.open(gui.path).events()) == n0                   # the log is not touched
	assert not _grupo(cl, g2)["mostrado"]
	# a 2nd «Tirar» is refused; a plain «Mover» too
	assert cl.post(f"/api/grupos/{g2}/tirar", json={}).json()["motivo"] == "nao_mostrado"
	assert cl.post(f"/api/grupos/{g2}/mover", json={"l0": 4, "c0": 4, "rot": 0}).json()["motivo"] == "nao_mostrado"
	# the undo: «Mover» with repor
	a = d["anterior"]
	u = cl.post(f"/api/grupos/{g2}/mover", json=dict(a, repor=True))
	assert u.status_code == 200, u.text
	g = _grupo(cl, g2)
	assert g["mostrado"] and g["rodado"] is True and g["posicao"]["rot"] == cur["rot"]
	assert (g["posicao"]["l0"], g["posicao"]["c0"]) == (cur["l0"], cur["c0"])
	_ok_on_disk(gui.path)


def test_tirar_an_auto_shown_group_does_not_bring_it_back(env):
	"""G1 is shown by itself at its likely place (F4b a); «Tirar do tabuleiro» hides it for good (until shown again)."""
	gui, cl, ids = env
	g1 = ids["G1"]
	assert _grupo(cl, g1)["automatico"] is True
	r = cl.post(f"/api/grupos/{g1}/tirar", json={})
	assert r.status_code == 200, r.text
	g = _grupo(cl, g1)
	assert not g["mostrado"] and g["lugar_provavel"] is not None         # the likely place is still served
	m = cl.post(f"/api/grupos/{g1}/mostrar", json={})                     # «Pré-visualizar» again shows it
	assert m.status_code == 200 and m.json()["grupo"]["mostrado"]


def test_tirar_refuses_an_anchored_group(env):
	gui, cl, ids = env
	g2 = ids["G2"]
	cl.post(f"/api/grupos/{g2}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g2}/mover", json={"l0": 4, "c0": 4, "rot": 0}).status_code == 200
	assert cl.post(f"/api/grupos/{g2}/fixar", json={}).status_code == 200
	r = cl.post(f"/api/grupos/{g2}/tirar", json={})
	assert r.status_code == 409 and r.json()["motivo"] == "grupo_fixado"
	assert cl.post("/api/grupos/G9999/tirar", json={}).status_code == 404


# ---------------------------------------------------------------- PNG
def test_group_png(env):
	gui, cl, ids = env
	r = cl.get(f"/api/grupos/{ids['G2']}.png?rot=0")
	assert r.status_code == 200 and r.headers["content-type"] == "image/png"
	im = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_UNCHANGED)
	assert im.ndim == 3 and im.shape[2] == 4
	info = _grupo(cl, ids["G2"])["imagem"]
	ppc, m = info["ppc"], info["margem"]
	prof = gui.pr.profile
	w = (2 + 2 * m) * ppc
	h = (1 + 2 * m) * ppc * prof.cell_mm["h"] / prof.cell_mm["w"]
	assert abs(im.shape[1] - w) <= 1 and abs(im.shape[0] - h) <= 1
	a = im[..., 3] > 127
	assert 0.25 < a.mean() < 0.9                                       # two pieces, transparent around them
	# both cells are covered (the two pieces, side by side)
	cx = [int((m + 0.5) * ppc), int((m + 1.5) * ppc)]
	cy = int((m + 0.5) * ppc * prof.cell_mm["h"] / prof.cell_mm["w"])
	assert a[cy, cx[0]] and a[cy, cx[1]]
	r90 = cl.get(f"/api/grupos/{ids['G2']}.png?rot=90")
	im90 = cv2.imdecode(np.frombuffer(r90.content, np.uint8), cv2.IMREAD_UNCHANGED)
	assert im90.shape[0] > im90.shape[1]                               # turned: one column, two rows
	assert cl.get(f"/api/grupos/{ids['G2']}.png?rot=0").content == r.content
	assert cl.get(f"/api/grupos/{ids['G2']}.png?rot=45").status_code == 400
	assert cl.get("/api/grupos/G9999.png").status_code == 404


# ---------------------------------------------------------------- montar
def test_montar_counts_pieces_in_loose_groups(env):
	gui, cl, ids = env
	m = cl.get("/api/montar").json()
	assert m["fora_da_fila"]["grupos_soltos"] == {"grupos": 2, "pecas": 3}


# ---------------------------------------------------------------- concurrency
def test_encaixa_racing_mover_never_leaves_a_group_over_a_placed_piece_unmarked(env):
	gui, cl, ids = env
	g1, w = ids["G1"], ids["W"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g1}/mover", json={"l0": 1, "c0": 1, "rot": 0}).status_code == 200
	outcomes = set()
	for run in range(20):
		res = {}
		go = threading.Barrier(2)

		def place():
			go.wait()
			res["place"] = cl.post("/api/confirm", json={"acao": "place", "piece": w, "cell": [4, 6],
														 "theta_deg": -PSI_W, "origin": "manual"})

		def move():
			go.wait()
			res["move"] = cl.post(f"/api/grupos/{g1}/mover", json={"l0": 4, "c0": 6, "rot": 0})
		ts = [threading.Thread(target=place), threading.Thread(target=move)]
		for t in ts:
			t.start()
		for t in ts:
			t.join(60)
		assert res["place"].status_code == 200, res["place"].text
		g = _grupo(cl, g1)
		pr = Project.open(gui.path)
		over = [c for c in g["footprint"] if pr.board[tuple(c)]["estado"] == "colocada"]
		if over:
			assert g["sobreposto"] and g["sobreposto"]["motivo"] == "colocada"
		if res["move"].status_code == 200:
			# the move was validated before the placement: its line predates the «place» event
			line = res["move"].json()["linha"]
			k = max(i for i, e in enumerate(pr.events()) if e["action"] == "placed" and e["piece"] == w)
			assert line["log_n"] <= k
			outcomes.add("mover_primeiro")
		else:
			assert res["move"].status_code == 409 and res["move"].json()["motivo"] == "colocada"
			outcomes.add("encaixa_primeiro")
		# reset: W loose again, G1 back to (1,1)
		assert cl.post("/api/confirm", json={"acao": "unplace", "piece": w}).status_code == 200
		assert cl.post(f"/api/grupos/{g1}/mover", json={"l0": 1, "c0": 1, "rot": 0}).status_code == 200
	_ok_on_disk(gui.path)
	assert outcomes


def test_only_rodar_marks_rodado(env):
	"""C1: a «Mover» that carries another rotation (e.g. to the likely place) is not a «Rodar»."""
	gui, cl, ids = env
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	r = cl.post(f"/api/grupos/{g1}/mover", json={"l0": 4, "c0": 6, "rot": 180})
	assert r.status_code == 200 and r.json()["grupo"]["posicao"]["rot"] == 180
	assert r.json()["grupo"]["rodado"] is False and "rodado" not in r.json()["linha"]
	r = cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90})
	assert r.json()["grupo"]["rodado"] is True and r.json()["linha"]["rodado"] is True


def test_mostrar_lying_rotation_is_the_programs_not_tiagos(env, monkeypatch):
	"""2026-11-29 (decision of Tiago «roda logo para ficar deitado»): «Pré-visualizar» of a group with no likely place
	writes the lying rotation of :func:`src.encaixe.grupos.lying_rotation` (forced to 90 here: the synthetic cell is square),
	at the valid position nearest the view, with ``rodado`` false (the program's rotation, not Tiago's): «Fixar» then
	writes ``rot_fonte: programa``, never ``tiago``."""
	from src.encaixe import grupos as GR
	gui, cl, ids = env
	g2 = ids["G2"]
	monkeypatch.setattr(GR, "lying_rotation",
						lambda pr, gid, cache=None: {"rot": 90, "largura_mm": 17.0, "altura_mm": 18.5, "n_pecas": 2})
	r = cl.post(f"/api/grupos/{g2}/mostrar", json={"centro": [1.0, 1.0]})
	assert r.status_code == 200, r.text
	g, linha = r.json()["grupo"], r.json()["linha"]
	assert g["posicao"]["rot"] == 90 and g["posicao"]["origem"] == "mesa" and g["rodado"] is False
	assert linha["rot"] == 90 and "rodado" not in linha
	assert sorted(g["footprint"]) == [[1, 1], [2, 1]]                          # the row of 2 stands as a column
	r = cl.post(f"/api/grupos/{g2}/fixar", json={})
	assert r.status_code == 200, r.text
	assert r.json()["rot_fonte"] == "programa" and gui.pr.sections[g2].anchor.get("rot_fonte") == "programa"
	_ok_on_disk(gui.path)


# ---------------------------------------------------------------- C1 (orientador, F4 B4): «rodado» is the state of the last line
def _undo(cl, gid, r):
	"""The undo of a «Mover» / «Rodar» as the GUI sends it: a «Mover» back to ``anterior`` with its ``rodado``."""
	a = r.json()["anterior"]
	return cl.post(f"/api/grupos/{gid}/mover", json={"l0": a["l0"], "c0": a["c0"], "rot": a["rot"], "rodado": a["rodado"]})


def test_rodar_then_undo_then_fixar_is_programa(tmp_path):
	gui, cl, ids = _env(tmp_path, cand1=_cand((2, 4)))
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	r = cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90})
	assert r.status_code == 200 and r.json()["grupo"]["rodado"] is True
	assert r.json()["anterior"] == {"l0": 2, "c0": 4, "rot": 0, "mirror": False, "rodado": False}
	u = _undo(cl, g1, r)
	assert u.status_code == 200, u.text
	assert u.json()["grupo"]["rodado"] is False and u.json()["grupo"]["posicao"]["rot"] == 0
	d = cl.post(f"/api/grupos/{g1}/fixar", json={}).json()
	assert d["rot_fonte"] == "programa"


def test_rodar_then_mover_then_fixar_is_tiago(tmp_path):
	gui, cl, ids = _env(tmp_path, cand1=_cand((2, 4)))
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90}).status_code == 200
	r = cl.post(f"/api/grupos/{g1}/mover", json={"l0": 1, "c0": 5, "rot": 90})
	assert r.status_code == 200, r.text
	assert r.json()["linha"]["rodado"] is True and r.json()["grupo"]["rodado"] is True     # «Mover» copies it
	d = cl.post(f"/api/grupos/{g1}/fixar", json={}).json()
	assert d["rot_fonte"] == "tiago"


def test_undo_of_a_second_rodar_keeps_tiago(tmp_path):
	gui, cl, ids = _env(tmp_path, cand1=_cand((2, 4)))
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90}).status_code == 200
	r = cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90})
	assert r.json()["anterior"]["rodado"] is True and r.json()["anterior"]["rot"] == 90
	assert _undo(cl, g1, r).json()["grupo"]["rodado"] is True
	assert cl.post(f"/api/grupos/{g1}/fixar", json={}).json()["rot_fonte"] == "tiago"


def test_mover_rodado_explicit_and_invalid(env):
	"""«Levar para o lugar provável» sends ``rodado: false`` (the rotation is the solve's); a non-bool is a 400."""
	gui, cl, ids = env
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90}).status_code == 200
	r = cl.post(f"/api/grupos/{g1}/mover", json={"l0": 2, "c0": 4, "rot": 0, "rodado": "nao"})
	assert r.status_code == 400 and r.json()["motivo"] == "pedido_invalido"
	r = cl.post(f"/api/grupos/{g1}/mover", json={"l0": 2, "c0": 4, "rot": 0, "rodado": False})
	assert r.status_code == 200 and r.json()["grupo"]["rodado"] is False and "rodado" not in r.json()["linha"]
	r = cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90, "rodado": False})   # «Rodar» is always rodado
	assert r.json()["grupo"]["rodado"] is True


# ---------------------------------------------------------------- desfazer o soltar e o fixar (M3, M4; decisões do Tiago 2026-11-19)
META_KEYS = ("confianca", "rot_fonte", "vizinhas", "vizinhas_pecas")


def _fixar_discordante(cl, g1):
	"""G1 at (2,4) rot 90 without «Rodar»: the neighbour disagrees → programa / discordam / a_confirmar."""
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g1}/mover", json={"l0": 2, "c0": 4, "rot": 90}).status_code == 200
	d = cl.post(f"/api/grupos/{g1}/fixar", json={}).json()
	assert (d["rot_fonte"], d["vizinhas"], d["confianca"]) == ("programa", "discordam", "a_confirmar"), d
	return d


def _anchor(gui, gid):
	return dict(Project.open(gui.path).sections[gid].anchor)


def test_desfazer_soltar_repoe_a_meta_da_ancora(env):
	"""M3: «Tirar o grupo inteiro do lugar» → «Desfazer» (``anchor`` + ``desfaz: true``, same cell / rot / mirror)
	gives back the anchor's confianca / rot_fonte / vizinhas / vizinhas_pecas, never the ``confirmado`` default."""
	gui, cl, ids = env
	g1 = ids["G1"]
	_fixar_discordante(cl, g1)
	antes = _anchor(gui, g1)
	assert cl.post("/api/confirm", json={"acao": "unanchor", "section": g1}).status_code == 200
	r = cl.post("/api/confirm", json={"acao": "anchor", "section": g1, "cell": [antes["l0"], antes["c0"]],
									  "rot": antes["rot"], "mirror": antes["mirror"], "desfaz": True})
	assert r.status_code == 200, r.text
	depois = _anchor(gui, g1)
	assert depois["anchored"] and {k: depois.get(k) for k in META_KEYS} == {k: antes[k] for k in META_KEYS}
	assert depois["confianca"] == "a_confirmar" and depois["rot_fonte"] == "programa" and depois["vizinhas"] == "discordam"
	_ok_on_disk(gui.path)


@pytest.mark.parametrize("muda", ["celula", "rot", "sem_desfaz"])
def test_anchor_desfaz_noutro_lugar_nao_repoe_a_meta(env, muda):
	"""M3: the meta comes back only for the same cell, rot and mirror, and only with ``desfaz: true``."""
	gui, cl, ids = env
	g1 = ids["G1"]
	_fixar_discordante(cl, g1)
	antes = _anchor(gui, g1)
	assert cl.post("/api/confirm", json={"acao": "unanchor", "section": g1}).status_code == 200
	body = {"acao": "anchor", "section": g1, "cell": [antes["l0"], antes["c0"]], "rot": antes["rot"],
			"mirror": antes["mirror"], "desfaz": True}
	if muda == "celula":
		body["cell"] = [antes["l0"] + 1, antes["c0"]]
	elif muda == "rot":
		body["rot"] = (antes["rot"] + 90) % 360
	else:
		del body["desfaz"]
	r = cl.post("/api/confirm", json=body)
	assert r.status_code == 200, r.text
	depois = _anchor(gui, g1)
	assert depois["anchored"] and depois["confianca"] == "confirmado"
	assert all(k not in depois for k in ("rot_fonte", "vizinhas", "vizinhas_pecas")), depois


def test_desfazer_fixar_com_rodar_volta_a_dar_tiago(env):
	"""M4 (exception to C1): Rodar → Fixar (tiago) → the GUI's undo (``unanchor`` + a «Mover» to the same place with
	``rodado: true``) → Fixar gives ``tiago`` / ``confirmado`` again; the group is loose in between, same place and rot."""
	gui, cl, ids = env
	g1 = ids["G1"]
	cl.post(f"/api/grupos/{g1}/mostrar", json={})
	assert cl.post(f"/api/grupos/{g1}/mover", json={"l0": 4, "c0": 6, "rot": 0}).status_code == 200   # no neighbour
	assert cl.post(f"/api/grupos/{g1}/mover", json={"rodar": 90}).status_code == 200
	d = cl.post(f"/api/grupos/{g1}/fixar", json={}).json()
	assert d["rot_fonte"] == "tiago" and d["confianca"] == "confirmado" and d["vizinhas"] == "sem_vizinhas"
	p = d["posicao"]
	assert cl.post("/api/confirm", json={"acao": "unanchor", "section": g1}).status_code == 200
	r = cl.post(f"/api/grupos/{g1}/mover", json={"l0": p["l0"], "c0": p["c0"], "rot": p["rot"], "rodado": True, "repor": True})
	assert r.status_code == 200, r.text
	g = _grupo(cl, g1)
	assert g["rodado"] is True and (g["posicao"]["l0"], g["posicao"]["c0"], g["posicao"]["rot"]) == (p["l0"], p["c0"], p["rot"])
	d2 = cl.post(f"/api/grupos/{g1}/fixar", json={}).json()
	assert d2["rot_fonte"] == "tiago" and d2["confianca"] == "confirmado"
	_ok_on_disk(gui.path)


def test_group_png_rule_in_url_and_cache_key(env, monkeypatch):
	"""2026-11-29b: the image of a group follows the board's corner poses and loop; its rule (``grupos.PNG_REGRA``)
	is in the image URL (the browser keeps a PNG of the old rule an hour) and in the server's LRU key (a new rule never
	serves an old PNG); the PNG still changes after a contour correction (``piece_asset_sig`` in the key)."""
	from src.encaixe import grupos as GR
	gui, cl, ids = env
	url = _grupo(cl, ids["G2"])["imagem"]["url"]
	assert re.fullmatch(rf"/api/grupos/{ids['G2']}\.png\?rot=0&r={re.escape(GR.PNG_REGRA)}&a=[0-9a-f]{{10}}", url), url
	r = cl.get(url)
	assert r.status_code == 200
	n = len(gui._grupo_pngs)
	assert cl.get(url).content == r.content and len(gui._grupo_pngs) == n      # cached
	monkeypatch.setattr(GR, "PNG_REGRA", GR.PNG_REGRA + "-outra")
	assert cl.get(url).status_code == 200
	assert len(gui._grupo_pngs) == n + 1                                         # another rule = another key
	assert "-outra&a=" in _grupo(cl, ids["G2"])["imagem"]["url"]


def test_group_png_url_only_changes_with_the_image(env):
	"""2026-12-22: the address of a group image is the same after a write that does not touch the group (before, it carried
	the board version: every piece placed made every window download every group image again) and another one after a
	new crop of one of its pieces."""
	gui, cl, ids = env
	url = lambda: _grupo(cl, ids["G2"])["imagem"]["url"]  # noqa: E731
	u0, v0 = url(), gui.version()
	assert cl.post("/api/confirm", json={"acao": "cell_full", "cell": [1, 1]}).json().get("ok")
	assert gui.version() != v0 and url() == u0
	p = gui.pr.piece(sorted(gui.pr.sections[ids["G2"]].cells_local)[0])
	fp = gui.pr.p(p.crop_path)
	st = os.stat(fp)
	os.utime(fp, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
	assert url() != u0


def test_group_png_seam_has_no_transparent_stripe(env):
	"""The served image of the 2-piece group G2 has no transparent stripe across the seam between its two cells
	(the board's bleed pass under the pieces, 2026-11-29b)."""
	gui, cl, ids = env
	info = _grupo(cl, ids["G2"])["imagem"]
	im = cv2.imdecode(np.frombuffer(cl.get(info["url"]).content, np.uint8), cv2.IMREAD_UNCHANGED)
	ppc, m = info["ppc"], info["margem"]
	prof = gui.pr.profile
	ppm = ppc / prof.cell_mm["w"]
	xs, half = int(round((m + 1) * ppc)), int(round(3.0 * ppm))
	h = prof.cell_mm["h"] * ppm
	worst = 0
	for y in range(int(round((m + 0.08) * h)), int(round((m + 0.92) * h))):
		run = 0
		for v in im[y, xs - half:xs + half, 3] < 128:
			run = run + 1 if v else 0
			worst = max(worst, run)
	assert worst / ppm < 0.1


def test_pecas_de_um_grupo_antigo_entram_no_ranking_e_dao_o_lugar_do_grupo(tmp_path):
	"""2026-12-11: as peças de um grupo solto do legado (sem ``rot_local``) entram no ranking dos lugares como peças
	sozinhas, e um lugar ganho por uma delas dá a âncora do grupo: a rotação do grupo cuja pose para a peça é a da
	rotação do encaixe, e o (l0, c0) que põe a peça nesse lugar."""
	from src.encaixe import fit as F
	from src.encaixe import grupos as GR
	from src.imagem.locate import wrap_deg
	from src.desenho.render import layout_theta
	pr, ids = _board_project(tmp_path)
	assert set(F.pool_ids(pr)) == {ids["W"], ids["X"], ids["Y"], ids["Z"]}
	assert GR.loose_member(pr, ids["Y"]) == ids["G2"] and GR.tiago_member(pr, ids["Y"]) is None
	assert GR.loose_member(pr, ids["W"]) is None and GR.loose_member(pr, ids["A"]) is None
	s = pr.sections[ids["G2"]]
	vistos = set()
	for pid in (ids["Y"], ids["Z"]):
		for rot in range(4):
			a = GR.member_anchor(pr, ids["G2"], pid, (2, 2), rot)
			assert a is not None and a["rot"] % 90 == 0 and a["mirror"] is False
			d = abs(float(wrap_deg(GR.group_theta(pr, pid, a["rot"]) - layout_theta(pr.shape(pid), rot))))
			assert d <= 45.0
			fp = dict(zip(sorted(s.cells_local), GR.footprint(s, a)))
			assert tuple(fp[pid]) == (2, 2)
			vistos.add((pid, a["rot"]))
	assert len(vistos) == 8                                  # cada rotação do encaixe dá uma rotação diferente do grupo
	pr.anchor_section(ids["G2"], 3, 1, 0, fonte="manual")
	assert set(F.pool_ids(pr)) == {ids["W"], ids["X"]} and GR.loose_member(pr, ids["Y"]) is None


def test_the_comparison_of_the_placed_pieces_runs_once_and_renews_the_suspects(env, monkeypatch):
	"""``comparar-postas``: só as peças já postas, uma vez por arranque; as Suspeitas voltam a ser vistas se houve novas."""
	from types import SimpleNamespace
	from src.imagem import localizar
	gui, cl, ids = env
	asked, renewed = [], []
	store = SimpleNamespace(data={})

	def get(pr, pids, art, limit=None, pause=None):
		asked.append((list(pids), pause))
		store.data.update({p: 1 for p in pids})
		return {}
	store.get = get
	monkeypatch.setattr(localizar, "usable_art", lambda pr: object())
	monkeypatch.setattr(localizar, "score_maps", lambda pr, art: store)
	monkeypatch.setattr(gui, "_suspeitas_bg", lambda *a, **k: renewed.append(1))
	gui._suspeitas = ("velha", None)
	gui._compare_placed()
	gui._placed_thread.join(20)
	assert asked == [([ids["A"]], gui.yield_to_gui)] and renewed == [1] and gui._suspeitas is None
	gui._compare_placed()                                                        # once per run
	gui._placed_thread.join(20)
	assert len(asked) == 1


def test_no_comparison_without_an_art_to_compare_with(env, monkeypatch):
	from src.imagem import localizar
	gui, cl, ids = env
	monkeypatch.setattr(localizar, "usable_art", lambda pr: None)
	monkeypatch.setattr(localizar, "score_maps", lambda *a: pytest.fail("nothing to compare"))
	gui._compare_placed()
	gui._placed_thread.join(20)
	assert not gui._placed_thread.is_alive()


def test_group_card_by_the_picture(env, monkeypatch):
	"""O lugar que a imagem dá a um grupo solto com vizinha montada é um cartão do Montar; um ranking novo (que faz as
	comparações) refaz a lista dos cartões, sem escrita no log."""
	from src.encaixe import grupos as GR
	gui, cl, ids = env
	g = ids["G1"]
	cards = lambda: [c for c in gui.grupo_cards()["cartoes"] if c["gid"] == g]  # noqa: E731
	gui.pr.profile.image_zones = {"z": {"rows": [1, 4], "dE_p90": None, "loc_margem": 1.1, "loc_certa": 1.2}}
	got = []
	monkeypatch.setattr(GR, "picture_places", lambda pr, gid, pf=None: got if gid == g else [])
	assert cards() == []
	got.append(_cand((2, 4), margin=9.0))
	assert cards() == []                                                         # same log, same ranking: the kept list
	gui._holes = (("outro",), None)
	c = cards()
	assert len(c) == 1 and (c[0]["anchor"]["l0"], c[0]["anchor"]["c0"]) == (2, 4), c


def test_effective_entry_is_the_pose_of_the_board(env):
	from src.desenho import render
	gui, cl, ids = env
	assert gui._effective_entry(ids["A"]) == render.effective_pose(gui.pr, ids["A"], gui.placements())


def test_a_piece_placed_without_a_pose_takes_the_rotation_of_its_picture(tmp_path, monkeypatch):
	"""Sem rotação no log, os cantos escolhiam às vezes a errada (P1620, P1648); onde a imagem decide é ela, e a entrada
	guardada do desenho deixa de valer quando a imagem passa a decidir."""
	from src.imagem import localizar
	from src.desenho import render
	pr, ids = _board_project(tmp_path)
	pr.place(ids["W"], (3, 4))
	assert pr.piece(ids["W"]).theta_deg is None
	k0 = render._entry_key(pr, ids["W"])
	monkeypatch.setattr(localizar, "picture_theta", lambda project, pid, cell, art: 37.0)
	assert render.initial_theta(pr, ids["W"]) is None and render._entry_key(pr, ids["W"]) == k0     # no zone where it decides
	pr.profile.image_zones = {"z": {"rows": [1, 4], "dE_p90": None, "loc_margem": 1.1, "loc_rotacao": 1.05}}
	assert render.initial_theta(pr, ids["W"]) == 37.0
	assert render._entry_key(pr, ids["W"]) == k0 + [["pela imagem", 37.0]]
	assert render.initial_theta(pr, ids["A"]) == -PSI_A                          # a pose of the log is always the one
	assert ["pela imagem", 37.0] not in render._entry_key(pr, ids["A"])
