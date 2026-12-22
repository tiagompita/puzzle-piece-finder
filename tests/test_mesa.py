"""Tests for :mod:`src.projeto.mesa` (F4, B1): the free position of the loose groups in ``projects/<id>/mesa.jsonl``.

Synthetic: a 8 x 6 rot180 profile written to ``tmp_path`` (same helpers as ``tests/test_state.py``). Covers writing and
reading (the last valid line of each group wins), the tolerant read (broken / incomplete lines, unknown or anchored
groups, invalid positions are skipped and counted, never an error), the ``log_n`` rule (move -> anchor -> unanchor
leaves the group where it was anchored; a line written after the unanchor counts again), the validation on write
(outside the grid, over a placed piece, over a cell the user marked full, over another shown group; «full in the
photo» passes) and that writing never touches the log, the board, nor the two ingredients of ``render_version()``.
"""

import json
import os
import threading

import numpy as np
import pytest

from src.projeto import mesa
from src.projeto.profile import PuzzleProfile
from src.leitura.shape import analyse
from src.projeto.state import Photo, Project

MMPP = 25.4 / 300
_RECT = analyse(np.array([[0, 0], [220, 0], [220, 210], [0, 210]]), MMPP)


# ---------------------------------------------------------------- fixtures / helpers
def _profile_path(tmp_path, cols=8, rows=6):
	pp = tmp_path / "puzzle.json"
	PuzzleProfile(id="t", grid={"cols": cols, "rows": rows}, symmetry={"type": "rot180"}).save(str(pp))
	return str(pp)


@pytest.fixture
def proj(tmp_path):
	return Project.create(str(tmp_path / "proj"), _profile_path(tmp_path))


def _add(pr, n, lote=1):
	sid = pr.add_scan(None, dpi=300, lote=lote)
	return [pr.add_piece(sid, {"index_in_scan": i, "n_no_lote": i + 1, "shape": _RECT}) for i in range(n)]


def _photo(pr, full=()):
	m = [[0] * pr.profile.cols for _ in range(pr.profile.rows)]
	for l, c in full:
		m[l - 1][c - 1] = 1
	return Photo(id=None, file="foto.jpg", map=m)


@pytest.fixture
def groups(proj):
	"""Two loose groups: G1 = L of 3 pieces {(0,0), (0,1), (1,0)}, G2 = 1 piece; plus one loose piece X."""
	a, b, c, d, x = _add(proj, 5)
	g1 = proj.register_section(None, "blocos", {a: (0, 0), b: (0, 1), c: (1, 0)})
	g2 = proj.register_section(None, "blocos", {d: (0, 0)})
	return proj, g1, g2, x


def _w(pr, gid, l0, c0, rot=0, **kw):
	return mesa.write_position(pr, gid, l0, c0, rot, wlock=None, **kw)


def _raw(pr, text):
	with open(mesa.mesa_path(pr), "a", encoding="utf-8", newline="\n") as f:
		f.write(text)


# ---------------------------------------------------------------- write + read
def test_write_and_read_last_line_wins(groups):
	pr, g1, g2, _ = groups
	assert not os.path.exists(mesa.mesa_path(pr))
	pos, aviso = mesa.read_positions(pr)
	assert pos == {} and aviso == {}
	r = _w(pr, g1, 2, 2)
	assert "error" not in r
	assert r["gid"] == g1 and (r["l0"], r["c0"], r["rot"]) == (2, 2, 0) and r["log_n"] == len(pr.events())
	assert _w(pr, g1, 3, 4, 90).get("error") is None
	assert _w(pr, g2, 5, 7).get("error") is None
	pos, aviso = mesa.read_positions(pr)
	assert set(pos) == {g1, g2}
	assert (pos[g1]["l0"], pos[g1]["c0"], pos[g1]["rot"]) == (3, 4, 90)
	assert (pos[g2]["l0"], pos[g2]["c0"]) == (5, 7)
	assert aviso == {}
	eff = mesa.effective_position(pr, g1)
	assert (eff["l0"], eff["c0"], eff["rot"], eff["origem"]) == (3, 4, 90, "mesa")
	with open(mesa.mesa_path(pr), encoding="utf-8") as f:
		lines = [json.loads(s) for s in f]
	assert len(lines) == 3 and set(lines[0]) == {"gid", "l0", "c0", "rot", "t", "log_n", "log_sig"}   # B2: + log_sig


def test_footprint_rot_and_mirror(groups):
	pr, g1, _, _ = groups
	s = pr.sections[g1]
	assert sorted(mesa.footprint(s, {"l0": 2, "c0": 2, "rot": 0})) == [(2, 2), (2, 3), (3, 2)]
	# 90° clockwise: (0,1) -> (1,0), (1,0) -> (0,-1)  (state.section_cell)
	assert sorted(mesa.footprint(s, {"l0": 2, "c0": 2, "rot": 90})) == [(2, 1), (2, 2), (3, 2)]
	assert sorted(mesa.footprint(s, {"l0": 2, "c0": 2, "rot": 0, "mirror": True})) == [(2, 1), (2, 2), (3, 2)]


# ---------------------------------------------------------------- tolerant read
def test_tolerant_read_skips_and_counts(groups):
	pr, g1, g2, _ = groups
	_w(pr, g1, 2, 2)
	_w(pr, g2, 5, 7)
	n = len(pr.events())
	_raw(pr, "{isto não é json\n")                                                           # broken line
	_raw(pr, json.dumps({"gid": "G9999", "l0": 1, "c0": 1, "rot": 0, "t": "x", "log_n": n}) + "\n")   # unknown group
	_raw(pr, json.dumps({"gid": g1, "l0": 6, "c0": 8, "rot": 0, "t": "x", "log_n": n}) + "\n")       # outside the grid
	_raw(pr, json.dumps({"gid": g1, "l0": 2, "c0": 2, "rot": 45, "t": "x", "log_n": n}) + "\n")      # rot not ×90
	_raw(pr, json.dumps({"gid": g1, "l0": "2", "c0": 2, "rot": 0, "t": "x", "log_n": n}) + "\n")     # wrong type
	_raw(pr, json.dumps([1, 2, 3]) + "\n")                                                    # not an object
	_raw(pr, '{"gid": "' + g1 + '", "l0": 4, "c0"')                                            # incomplete last line
	pos, aviso = mesa.read_positions(pr)
	assert (pos[g1]["l0"], pos[g1]["c0"]) == (2, 2) and (pos[g2]["l0"], pos[g2]["c0"]) == (5, 7)
	assert aviso == {"linha_partida": 2, "grupo_desconhecido": 1, "posicao_invalida": 3, "linha_incompleta": 1}


def test_tolerant_read_anchored_group_and_append_after_incomplete(groups):
	pr, g1, g2, _ = groups
	_w(pr, g1, 2, 2)
	_w(pr, g2, 5, 7)
	pr.anchor_section(g2, 1, 1)
	pos, aviso = mesa.read_positions(pr)
	assert set(pos) == {g1} and aviso == {"grupo_fixado": 1}
	assert mesa.effective_position(pr, g2) is None                     # anchored: on the board, not on the table
	# a write after an incomplete last line (a crash mid-append) starts on a line of its own
	_raw(pr, '{"gid": "' + g1 + '", "l0"')
	assert _w(pr, g1, 4, 4).get("error") is None
	pos, aviso = mesa.read_positions(pr)
	assert (pos[g1]["l0"], pos[g1]["c0"]) == (4, 4)
	assert aviso == {"grupo_fixado": 1, "linha_partida": 1}


def test_read_tolerates_missing_and_empty_file(groups):
	pr, g1, _, _ = groups
	open(mesa.mesa_path(pr), "w").close()
	assert mesa.read_positions(pr) == ({}, {})
	assert mesa.effective_position(pr, g1) is None


# ---------------------------------------------------------------- log_n
def test_log_n_show_move_anchor_unanchor(groups):
	pr, g1, _, _ = groups
	_w(pr, g1, 1, 1)                     # «Mostrar»
	_w(pr, g1, 2, 5)                     # «Mover»
	pr.anchor_section(g1, 4, 3, rot=90)  # «Fixar» somewhere else (as the server will: at the effective position)
	pr.unanchor_section(g1)              # «Tirar o grupo inteiro do lugar»
	n_log = len(pr.events())
	assert mesa.effective_position(pr, g1) is None        # 2026-11-29 (Q10 a inverted): back in the list
	pos, aviso = mesa.read_positions(pr)
	assert g1 not in pos and aviso == {"anterior_a_fixacao": 2}
	assert len(pr.events()) == n_log      # no extra write
	with open(mesa.mesa_path(pr), encoding="utf-8") as f:
		assert len(f.readlines()) == 2
	# a line written AFTER the unanchor counts again
	r = _w(pr, g1, 5, 6)
	assert r["log_n"] == n_log
	eff = mesa.effective_position(pr, g1)
	assert (eff["l0"], eff["c0"], eff["rot"], eff["origem"]) == (5, 6, 0, "mesa")


def test_log_n_rule_is_per_group(groups):
	pr, g1, g2, _ = groups
	_w(pr, g1, 1, 1)
	_w(pr, g2, 5, 7)
	pr.anchor_section(g2, 6, 8)
	pr.unanchor_section(g2)
	assert (mesa.effective_position(pr, g1)["l0"], mesa.effective_position(pr, g1)["origem"]) == (1, "mesa")
	assert mesa.effective_position(pr, g2) is None


def test_never_anchored_without_line_not_shown(groups):
	pr, g1, g2, _ = groups
	assert mesa.effective_position(pr, g1) is None
	assert mesa.effective_positions(pr) == {}
	_w(pr, g2, 5, 7)
	assert set(mesa.effective_positions(pr)) == {g2}


def test_last_anchor_index(groups):
	pr, g1, g2, _ = groups
	idx = mesa.last_anchor_index(pr)
	assert idx["n"] == len(pr.events()) and idx["last"] == {}
	pr.anchor_section(g1, 2, 2, rot=180)
	ka = max(i for i, e in enumerate(pr.events()) if e["action"] == "section_anchored")
	pr.unanchor_section(g1)
	idx = mesa.last_anchor_index(pr)
	assert idx["n"] == len(pr.events())
	last = idx["last"][g1]
	assert last["idx"] == len(pr.events()) - 1 and last["action"] == "section_unanchored"
	assert last["anchor"]["l0"] == 2 and last["anchor"]["rot"] == 180 and last["anchor_idx"] == ka
	assert g2 not in idx["last"]


def test_last_anchor_index_follows_appends_and_rebuilds(groups):
	pr, g1, _, _ = groups
	a = mesa.last_anchor_index(pr)
	pr.anchor_section(g1, 2, 2)
	b = mesa.last_anchor_index(pr)                       # incremental: only the new bytes are read
	assert b["n"] == len(pr.events()) and b["last"][g1]["action"] == "section_anchored"
	assert a["n"] < b["n"]
	# the log rewritten shorter (a rebuild): the cache notices and starts over
	with open(pr.log_path, encoding="utf-8") as f:
		lines = f.readlines()
	with open(pr.log_path, "w", encoding="utf-8", newline="\n") as f:
		f.writelines(lines[:a["n"]])
	c = mesa.last_anchor_index(pr)
	assert c["n"] == a["n"] and c["last"] == {}


# ---------------------------------------------------------------- validation on write
def test_write_validation(groups):
	pr, g1, g2, x = groups
	pr.place(x, (3, 3))
	pr.mark_cell_full((5, 5))
	pr.register_photo(_photo(pr, full=[(1, 7), (1, 8), (2, 7)]))
	assert pr.board[(1, 7)]["fonte"] == "foto"
	before = os.path.getsize(mesa.mesa_path(pr)) if os.path.exists(mesa.mesa_path(pr)) else 0

	def motivo(r):
		assert "error" in r and isinstance(r["error"], str) and r["error"]
		return r["motivo"]

	assert motivo(_w(pr, g1, 6, 1)) == "fora_da_grelha"          # (7,1) outside a 6-row grid
	assert motivo(_w(pr, g1, 1, 8)) == "fora_da_grelha"          # (1,9)
	assert motivo(_w(pr, g1, 0, 3)) == "fora_da_grelha"
	assert motivo(_w(pr, g1, 2, 3)) == "colocada"                # (3,3) holds X
	assert motivo(_w(pr, g1, 4, 5)) == "marcada"                 # (5,5) marked full by Tiago
	assert motivo(_w(pr, g1, 1, 1, 45)) == "rot_invalida"
	assert motivo(_w(pr, "G9999", 1, 1)) == "grupo_desconhecido"
	after = os.path.getsize(mesa.mesa_path(pr)) if os.path.exists(mesa.mesa_path(pr)) else 0
	assert after == before                                       # a refusal writes nothing
	# «full in the photo» does not block
	assert _w(pr, g1, 1, 7).get("error") is None
	# over another shown group
	assert _w(pr, g2, 2, 8).get("error") is None
	assert motivo(_w(pr, g2, 1, 7)) == "outro_grupo"
	assert motivo(_w(pr, g2, 2, 7)) == "outro_grupo"
	# shown= (the effective positions the caller already has) gives the same answer
	assert motivo(_w(pr, g2, 2, 7, shown=mesa.effective_positions(pr))) == "outro_grupo"
	# the group's own old position never blocks it
	assert _w(pr, g1, 4, 1).get("error") is None
	assert _w(pr, g1, 4, 2).get("error") is None                 # overlaps its own previous footprint: fine
	# an anchored group is refused
	pr.anchor_section(g2, 6, 8)
	assert motivo(_w(pr, g2, 6, 1)) == "grupo_fixado"
	pos, aviso = mesa.read_positions(pr)
	assert set(pos) == {g1} and (pos[g1]["l0"], pos[g1]["c0"]) == (4, 2)


def test_unanchored_group_goes_back_to_the_list(groups):
	"""2026-11-29 (Q10 a inverted): a group anchored and then unanchored has no position (back in the list), so it
	blocks nobody."""
	pr, g1, g2, _ = groups
	pr.anchor_section(g2, 3, 3)
	pr.unanchor_section(g2)
	assert mesa.effective_position(pr, g2) is None
	assert _w(pr, g1, 2, 3).get("error") is None                 # (3,3) is free


def test_invisible_group_is_unknown(proj):
	a, b = _add(proj, 2)
	g = proj.register_section(None, "blocos", {a: (0, 0)})
	proj.mark_same_as(a, b)
	assert _w(proj, g, 1, 1)["motivo"] == "grupo_desconhecido"


def test_write_requires_the_write_lock(groups):
	pr, g1, _, _ = groups
	lk = threading.RLock()
	r = mesa.write_position(pr, g1, 1, 1, 0, wlock=lk)
	assert r["motivo"] == "sem_bloqueio"
	assert not os.path.exists(mesa.mesa_path(pr))
	with lk:
		assert mesa.write_position(pr, g1, 1, 1, 0, wlock=lk).get("error") is None
	with pytest.raises(TypeError):
		mesa.write_position(pr, g1, 1, 1, 0)                     # wlock is a required keyword


def test_write_lock_held_by_another_thread_is_refused(groups):
	pr, g1, _, _ = groups
	lk = threading.RLock()
	got, done = threading.Event(), threading.Event()

	def hold():
		with lk:
			got.set()
			done.wait(5)
	t = threading.Thread(target=hold)
	t.start()
	got.wait(5)
	try:
		assert mesa.write_position(pr, g1, 1, 1, 0, wlock=lk)["motivo"] == "sem_bloqueio"
	finally:
		done.set()
		t.join()


# ---------------------------------------------------------------- nothing touches the log
def test_writes_never_touch_log_board_or_render_version(groups):
	pr, g1, g2, x = groups
	pr.place(x, (6, 1))
	pl = pr.p("render", "placements.json")
	os.makedirs(os.path.dirname(pl), exist_ok=True)
	with open(pl, "w", encoding="utf-8") as f:
		f.write("{}\n")
	with open(pr.log_path, "rb") as f:
		log0 = f.read()
	board0 = pr.board.to_dict()
	st0 = os.stat(pl)
	with open(pl, "rb") as f:
		pl0 = f.read()
	moves = [(g1, 1, 1, 0), (g1, 2, 2, 90), (g2, 5, 7, 0), (g1, 3, 3, 180), (g2, 5, 6, 0),
			 (g1, 3, 4, 270), (g1, 2, 4, 0), (g2, 4, 8, 0), (g1, 1, 2, 0), (g1, 2, 2, 0)]
	for gid, l0, c0, rot in moves:
		assert _w(pr, gid, l0, c0, rot).get("error") is None, (gid, l0, c0, rot)
	with open(pr.log_path, "rb") as f:
		assert f.read() == log0
	assert os.path.getsize(pr.log_path) == len(log0)            # Gui.version() = log size
	assert pr.board.to_dict() == board0
	assert Project.open(pr.path).board.to_dict() == board0
	st1 = os.stat(pl)
	assert st1.st_mtime_ns == st0.st_mtime_ns                   # Gui._pl_mtime()
	with open(pl, "rb") as f:
		assert f.read() == pl0
	with open(mesa.mesa_path(pr), encoding="utf-8") as f:
		assert len(f.readlines()) == len(moves)


# ---------------------------------------------------------------- B2: log_sig (decision 3 of Tiago) and «Rodar» (C1)
import hashlib  # noqa: E402


def _last_log_line_sha1(pr):
	with open(pr.log_path, "rb") as f:
		lines = [s.rstrip(b"\r") for s in f.read().split(b"\n") if s.strip()]
	return hashlib.sha1(lines[-1]).hexdigest()


def _rewrite_log(pr, extra: int = 0):
	"""A rebuild of the log: every event written again with another ``t`` of the same length (same size), plus
	``extra`` informative events at the end (a bigger log)."""
	with open(pr.log_path, encoding="utf-8") as f:
		evs = [json.loads(s) for s in f if s.strip()]
	with open(pr.log_path, "w", encoding="utf-8", newline="\n") as f:
		for ev in evs:
			ev["t"] = "1999-01-01T00:00:00"[:len(ev["t"])]
			f.write(json.dumps(ev, ensure_ascii=False) + "\n")
	for _ in range(extra):
		pr.log_event("report", report="R9999")


def test_log_sig_is_the_sha1_of_the_last_log_line(groups):
	pr, g1, _, _ = groups
	r = _w(pr, g1, 2, 2)
	assert r["log_sig"] == _last_log_line_sha1(pr)
	with open(mesa.mesa_path(pr), encoding="utf-8") as f:
		line = json.loads(f.readline())
	assert line["log_sig"] == r["log_sig"] and line["log_n"] == len(pr.events())
	assert "rodado" not in line                                   # only a «Rodar» writes it


@pytest.mark.parametrize("extra", [0, 3])
def test_rewritten_log_invalidates_old_lines(groups, extra):
	pr, g1, g2, _ = groups
	_w(pr, g1, 2, 2)
	_w(pr, g2, 5, 7)
	size0 = os.path.getsize(pr.log_path)
	assert set(mesa.read_positions(pr)[0]) == {g1, g2}           # the index is warm (cached)
	_rewrite_log(pr, extra)
	assert (os.path.getsize(pr.log_path) == size0) == (extra == 0)
	pr2 = Project.open(pr.path)
	pos, aviso = mesa.read_positions(pr2)
	assert pos == {} and aviso == {"log_reescrito": 2}
	assert mesa.effective_position(pr2, g1) is None
	# a line written after the rebuild counts again
	assert _w(pr2, g1, 3, 3).get("error") is None
	assert set(mesa.read_positions(pr2)[0]) == {g1}


def test_line_without_log_sig_is_invalid(groups):
	pr, g1, _, _ = groups
	n = len(pr.events())
	_raw(pr, json.dumps({"gid": g1, "l0": 2, "c0": 2, "rot": 0, "t": "x", "log_n": n}) + "\n")
	pos, aviso = mesa.read_positions(pr)
	assert pos == {} and aviso == {"sem_log_sig": 1}
	assert "log_reescrito" in mesa.MOTIVOS_LEITURA and "sem_log_sig" in mesa.MOTIVOS_LEITURA


def test_rodado_is_the_state_of_the_last_line(groups):
	"""C1 (orientador, F4 B4): ``rodado`` is the state carried by each line; the LAST counting line decides.
	``rodado=True`` = a «Rodar»; ``None`` (default) = a «Mover»: copies the group's current state; ``False`` = explicit
	(the undo of a «Rodar», «Levar para o lugar provável»)."""
	pr, g1, g2, _ = groups
	_w(pr, g1, 2, 2)
	assert mesa.read_positions(pr)[0][g1]["rodado"] is False
	r = _w(pr, g1, 2, 2, 90, rodado=True)
	assert r["rodado"] is True
	r = _w(pr, g1, 3, 3, 90)                                       # a plain move copies «rodado» into its line
	assert r["rodado"] is True
	pos = mesa.read_positions(pr)[0]
	assert pos[g1]["rodado"] is True and (pos[g1]["l0"], pos[g1]["rot"]) == (3, 90)
	assert mesa.effective_position(pr, g1)["rodado"] is True
	r = _w(pr, g1, 3, 3, 0, rodado=False)                          # explicit: the undo of the «Rodar»
	assert "rodado" not in r
	assert mesa.effective_position(pr, g1)["rodado"] is False      # an earlier «Rodar» line no longer counts
	r = _w(pr, g1, 4, 4, 0)                                        # copies False
	assert "rodado" not in r and mesa.effective_position(pr, g1)["rodado"] is False
	_w(pr, g1, 4, 4, 90, rodado=True)
	# anchor + unanchor: the «Rodar» before it does not count any more
	pr.anchor_section(g1, 3, 3, rot=90)
	pr.unanchor_section(g1)
	assert mesa.effective_position(pr, g1) is None
	_w(pr, g1, 3, 3, 90)
	assert mesa.effective_position(pr, g1)["rodado"] is False
	_w(pr, g2, 5, 7)
	assert mesa.effective_position(pr, g2)["rodado"] is False


def test_rodado_old_lines_and_bad_values(groups):
	"""A hand-written line with ``rodado`` not ``true`` counts as not turned; a refused write writes nothing."""
	pr, g1, _, _ = groups
	_w(pr, g1, 2, 2, 90, rodado=True)
	n, sig = len(pr.events()), _last_log_line_sha1(pr)
	_raw(pr, json.dumps({"gid": g1, "l0": 2, "c0": 2, "rot": 90, "t": "x", "log_n": n, "log_sig": sig,
						 "rodado": "sim"}) + "\n")
	assert mesa.effective_position(pr, g1)["rodado"] is False
	assert "error" in _w(pr, g1, 99, 99, 0, rodado=True)
	assert mesa.effective_position(pr, g1)["rodado"] is False

# ---------------------------------------------------------------- «Tirar do tabuleiro» (oculto, 2026-11-29)
def test_hidden_line_takes_the_group_off_and_a_later_line_brings_it_back(groups):
	pr, g1, g2, _ = groups
	_w(pr, g1, 2, 2, 90, rodado=True)
	_w(pr, g2, 5, 7)
	r = mesa.write_hidden(pr, g1, wlock=None)
	assert r["oculto"] is True and set(r) == {"gid", "oculto", "t", "log_n", "log_sig"}
	pos, aviso = mesa.read_positions(pr)
	assert set(pos) == {g2} and aviso == {}
	assert mesa.read_hidden(pr) == {g1}
	assert mesa.effective_position(pr, g1) is None
	assert _w(pr, g2, 2, 2).get("error") is None                 # its old cells no longer block
	# a later position line (the undo, or «Pré-visualizar» again) wins
	_w(pr, g1, 4, 4, 90, rodado=True)
	assert mesa.read_hidden(pr) == set()
	eff = mesa.effective_position(pr, g1)
	assert (eff["l0"], eff["c0"], eff["rot"], eff["rodado"]) == (4, 4, 90, True)


def test_write_hidden_refusals(groups):
	pr, g1, g2, _ = groups
	assert mesa.write_hidden(pr, g1, wlock=None)["motivo"] == "nao_mostrado"
	assert mesa.write_hidden(pr, "G9999", wlock=None)["motivo"] == "grupo_desconhecido"
	pr.anchor_section(g2, 1, 1)
	assert mesa.write_hidden(pr, g2, wlock=None)["motivo"] == "grupo_fixado"
	assert mesa.write_hidden(pr, g1, wlock=threading.Lock())["motivo"] == "sem_bloqueio"
	assert not os.path.exists(mesa.mesa_path(pr))


def test_hidden_line_before_an_anchor_is_stale(groups):
	pr, g1, _, _ = groups
	_w(pr, g1, 2, 2)
	mesa.write_hidden(pr, g1, wlock=None)
	pr.anchor_section(g1, 3, 3)
	pr.unanchor_section(g1)
	assert mesa.read_hidden(pr) == set()
	assert mesa.read_positions(pr) == ({}, {"anterior_a_fixacao": 2})
