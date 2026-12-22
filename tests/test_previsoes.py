"""Registo de previsões (ronda 2026-12-01, ``privado/prompts/2026-12-01-registo-previsoes.md``): gravar as previsões de
cada estado ANTES de saber a resposta, rotular depois pelo log, critério do ponto 4.

Projeto sintético de ``test_server_alta``: (2,3) é um buraco ``alta`` com a peça A; C (2,2) e B (2,4) colocadas."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.encaixe import fit
from src.projeto import mesa  # noqa: E402
from src.encaixe import previsoes as PV  # noqa: E402
from src.interface import server as S  # noqa: E402
from src.encaixe.especular import SpecProject, cache_view  # noqa: E402
from src.projeto.state import Project, _replay_model  # noqa: E402
from test_server_alta import _alta_project  # noqa: E402


# ---------------------------------------------------------------- helpers
def _state(log_n, holes, pool=("A", "D"), modo="prospetivo", t_abs=3.0, sig=None):
	return {"modo": modo, "log_n": log_n, "log_sig": sig, "codigo": "x", "t_abs": t_abs, "pool": set(pool),
			"buracos": {tuple(h["cell"]): h for h in holes}}


def _hole(cell, top, theta=0.0, d1=1.0, margem=2.0, regra="alta", la=None):
	return {"cell": list(cell), "m": 2, "zona": "céu", "regra": regra, "conf": "alta", "d1": d1, "d2": d1 * margem,
			"margem": margem, "atrib": top, "cadeia": None, "la": la,
			"top": [{"id": top, "J": d1, "rot": 0, "theta": theta, "mrot": None, "amb": False}]}


def _tl(fills=(), rejs=(), changes=(), final=None, n=100):
	return {"fills": [dict(f, cell=tuple(f["cell"]), desfeito=f.get("desfeito", False)) for f in fills],
			"rejs": [dict(r, cell=tuple(r["cell"]), desfeita=r.get("desfeita", False)) for r in rejs],
			"changes": sorted(changes), "final": final or {}, "n": n}


def _fin(piece, theta=0.0, definitivo=True):
	return {"piece": piece, "theta": theta, "i_fill": 10, "definitivo": definitivo}


# ---------------------------------------------------------------- labeller (pure)
def test_fill_is_labelled_by_the_current_state_before_it():
	tl = _tl(fills=[{"i": 10, "cell": (2, 3), "piece": "A", "origem": "buraco"}], changes=[10, 20],
			 final={(2, 3): _fin("A")})
	lab = PV.label([_state(10, [_hole((2, 3), "A")])], tl)
	(s,) = lab["amostras"]
	assert s["certo"] is True and s["rot_certa"] is True and s["origem"] == "buraco" and s["log_n"] == 10


def test_a_state_from_after_the_decision_is_never_used():
	"""(c) in the labeller: a line with log_n > i (made after the decision) never labels it."""
	tl = _tl(fills=[{"i": 10, "cell": (2, 3), "piece": "A", "origem": "buraco"}], changes=[10], final={(2, 3): _fin("A")})
	lab = PV.label([_state(11, [_hole((2, 3), "A")])], tl)
	assert lab["amostras"] == [] and lab["contagens"]["sem_previsao_atual"] == 1


def test_a_stale_state_is_not_the_current_prediction():
	"""A state-changing event between the line and the decision: the line is not what was on screen."""
	tl = _tl(fills=[{"i": 10, "cell": (2, 3), "piece": "A", "origem": "mao"}], changes=[7, 10], final={(2, 3): _fin("A")})
	lab = PV.label([_state(5, [_hole((2, 3), "A")])], tl)
	assert lab["amostras"] == [] and lab["contagens"]["sem_previsao_atual"] == 1
	lab = PV.label([_state(5, [_hole((2, 3), "A")]), _state(8, [_hole((2, 3), "D")])], tl)
	(s,) = lab["amostras"]
	assert s["log_n"] == 8 and s["certo"] is False and s["origem"] == "mao"


def test_rotation_corrected_afterwards_labels_the_rotation_wrong():
	"""piece_rotated (R0038): the truth is the final rotation; the place stays right."""
	tl = _tl(fills=[{"i": 10, "cell": (2, 3), "piece": "A", "origem": "buraco"}], changes=[10, 30],
			 final={(2, 3): _fin("A", theta=180.0)})
	(s,) = PV.label([_state(10, [_hole((2, 3), "A", theta=2.0)])], tl)["amostras"]
	assert s["certo"] is True and s["rot_certa"] is False


def test_undone_fill_and_undone_rejection_are_not_decisions():
	tl = _tl(fills=[{"i": 10, "cell": (2, 3), "piece": "A", "origem": "buraco", "desfeito": True}],
			 rejs=[{"i": 12, "cell": (2, 3), "piece": "D", "desfeita": True}], changes=[10, 11, 12, 13])
	lab = PV.label([_state(10, [_hole((2, 3), "A")]), _state(12, [_hole((2, 3), "D")])], tl)
	assert lab["amostras"] == [] and lab["contagens"]["decisoes"] == 0


def test_removed_fill_is_labelled_by_the_final_occupant():
	"""«Tirar do lugar» (plain unplaced) then another piece: both decisions are labelled with the final occupant."""
	tl = _tl(fills=[{"i": 10, "cell": (2, 3), "piece": "D", "origem": "buraco"},
					{"i": 20, "cell": (2, 3), "piece": "A", "origem": "mao"}], changes=[10, 15, 20],
			 final={(2, 3): _fin("A")})
	lab = PV.label([_state(10, [_hole((2, 3), "D")]), _state(20, [_hole((2, 3), "A")])], tl)
	got = {s["log_n"]: s["certo"] for s in lab["amostras"]}
	assert got == {10: False, 20: True}


def test_rejection_of_the_top1_is_an_error_even_if_the_cell_stays_empty():
	tl = _tl(rejs=[{"i": 10, "cell": (2, 3), "piece": "D"}], changes=[10])
	(s,) = PV.label([_state(10, [_hole((2, 3), "D")])], tl)["amostras"]
	assert s["certo"] is False and s["origem"] == "rejeicao" and s["verdade"] is None
	lab = PV.label([_state(10, [_hole((2, 3), "A")])], tl)     # rejected piece was not the top-1: unknown
	assert lab["amostras"] == [] and lab["contagens"]["verdade_desconhecida"] == 1


def test_provisional_fill_and_rewritten_log_are_left_out():
	tl = _tl(fills=[{"i": 10, "cell": (2, 3), "piece": "A", "origem": "buraco"}], changes=[10],
			 final={(2, 3): _fin("A", definitivo=False)})
	lab = PV.label([_state(10, [_hole((2, 3), "A")])], tl)
	assert lab["amostras"] == [] and lab["contagens"]["provisorias"] == 1
	tl["final"][(2, 3)]["definitivo"] = True
	sigs = ["s%d" % i for i in range(100)]
	lab = PV.label([_state(10, [_hole((2, 3), "A")], sig="outra")], tl, sigs)
	assert lab["amostras"] == [] and lab["contagens"]["log_reescrito"] == 1
	lab = PV.label([_state(10, [_hole((2, 3), "A")], sig="s9")], tl, sigs)
	assert len(lab["amostras"]) == 1


# ---------------------------------------------------------------- file: full / delta, tolerant reading
def test_full_and_delta_lines_fold_back_to_the_states(tmp_path):
	fp = str(tmp_path / PV.PREV_FILE)
	reg = PV.Registo(fp)
	calib = fit.FitCalibration()
	states = [
		{"pool": ["A", "D", "E"], "buracos": [_hole((2, 3), "A"), _hole((1, 1), "E")]},
		{"pool": ["A", "D"], "buracos": [_hole((2, 3), "A"), _hole((1, 2), "D")]},
		{"pool": ["A", "D"], "buracos": [_hole((2, 3), "D", margem=1.2), _hole((1, 2), "D")]},
	]
	for k, b in enumerate(states):
		line = reg.make(b, log_n=10 + k, log_sig=f"s{k}", calib=calib)
		reg.write(line)
	kinds = [json.loads(x)["tipo"] for x in open(fp, encoding="utf-8")]
	assert kinds == ["cheio", "delta", "delta"]
	got = [(st["log_n"], dict(st["buracos"]), set(st["pool"])) for st in PV.read_states(fp)]
	for (n, b, pool), want in zip(got, states):
		assert b == {tuple(h["cell"]): h for h in want["buracos"]} and pool == set(want["pool"])


def test_broken_line_and_delta_without_base_are_skipped(tmp_path):
	fp = str(tmp_path / PV.PREV_FILE)
	reg = PV.Registo(fp)
	calib = fit.FitCalibration()
	reg.write(reg.make({"pool": ["A"], "buracos": [_hole((2, 3), "A")]}, log_n=1, log_sig="a", calib=calib))
	with open(fp, "a", encoding="utf-8") as f:
		f.write('{"formato": 1, "tipo": "del')         # a crash mid-append
	lost = reg.make({"pool": ["A"], "buracos": [_hole((2, 3), "D")]}, log_n=2, log_sig="b", calib=calib)
	lost["base_n"] = 99                                  # its base is not the last folded state
	reg.write(lost)
	reg.write(reg.make({"pool": ["A"], "buracos": [_hole((2, 3), "E")]}, log_n=3, log_sig="c", calib=calib))
	reg2 = PV.Registo(fp)                                # a new writer (server restart) starts with a full line
	reg2.write(reg2.make({"pool": ["A"], "buracos": [_hole((2, 3), "F")]}, log_n=4, log_sig="d", calib=calib))
	st = {}
	got = [(s["log_n"], s["buracos"][(2, 3)]["top"][0]["id"]) for s in PV.read_states(fp, st)]
	assert got == [(1, "A"), (4, "F")]
	assert st["partidas"] == 1 and st["sem_base"] == 2     # the broken piece was closed by append_line: its own line


# ---------------------------------------------------------------- criterion of point 4
def _rows(n, n_err, sig_good, seed=0):
	rng = np.random.default_rng(seed)
	out = []
	for k in range(n):
		certo = k >= n_err
		dL = (-1.0 if certo else 1.0) + rng.normal(0, 0.1) if sig_good else rng.normal(0, 1)
		out.append({"certo": certo, "margem": float(rng.uniform(1.1, 3.0)), "dL": dL, "C": None, "dL2": None,
					"log_n": k})
	return out


def test_criterion_states():
	assert PV.criterion(_rows(60, 10, True), "dL", boot=200)["estado"] == "a_juntar"
	c = PV.criterion(_rows(80, 25, True), "dL", boot=200)
	assert c["estado"] == "pronto" and c["ic95_dif"][0] > 0 and c["erros"] == 25
	assert PV.criterion(_rows(80, 25, False), "dL", boot=200)["estado"] == "nao_passa"
	assert PV.criterion(_rows(80, 25, True), "C", boot=200)["n"] == 0


def test_report_never_turns_anything_on_and_retro_is_information_only():
	rows = [dict(r, modo="retrospetivo", d1=1.0, t_abs=3.0, regra="alta", origem="buraco", na_pool=True, rot_certa=None)
			for r in _rows(80, 25, True)]
	rep = PV.report({"amostras": rows, "contagens": {}}, boot=100)
	assert all(c["estado"] == "so_informacao" for c in rep["modos"]["retrospetivo"]["sinais"])
	assert all(v == "a_juntar" for v in rep["estado"].values())


# ---------------------------------------------------------------- the server records, never from the future
def _with_t_abs(pr, t_abs=50.0):
	"""A calibrated ``t_abs`` in the project's profile copy: the look-ahead runs only where d1 <= t_abs."""
	fp = pr.p("puzzle.json")
	with open(fp, encoding="utf-8") as f:
		d = json.load(f)
	d.setdefault("calibration", {}).setdefault(fit.CALIB_KEY, {})["t_abs"] = t_abs
	with open(fp, "w", encoding="utf-8") as f:
		json.dump(d, f)


@pytest.fixture
def env(tmp_path):
	pr, ids = _alta_project(tmp_path)
	_with_t_abs(pr)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=False,
				previsoes=True)
	yield gui, pr, ids
	gui.stop()


def _lines(pr):
	fp = PV.prev_path(pr)
	if not os.path.exists(fp):
		return []
	return [json.loads(x) for x in open(fp, encoding="utf-8") if x.strip()]


def _recompute(gui, line):
	"""The line's predictions recomputed from the replay of ``events[:log_n]`` only."""
	evs = gui.pr.events()[:line["log_n"]]
	sp = SpecProject(gui.pr, events=evs)
	sp.model = _replay_model(evs, gui.pr.profile)
	base = gui._fit_cache()
	cache = cache_view(base, sp)
	rk = fit.rank_all(sp, calib=base.calib, cache=cache)
	return PV.predict(sp, rk["holes"], cache=cache, calib=base.calib)


def test_server_records_each_state_and_never_uses_the_future(env):
	"""(c): every line carries the log size and signature of its state; recomputed from the replay of exactly those
	events it is the same, also after later writes (so nothing after log_n entered it)."""
	gui, pr, ids = env
	gui.holes_json(wait=True)
	assert gui.prev_wait(60)
	(l0,) = _lines(pr)
	n0 = len(gui.pr.events())
	assert l0["tipo"] == "cheio" and l0["modo"] == "prospetivo" and l0["log_n"] == n0
	assert l0["log_sig"] == mesa.log_sig(mesa.last_anchor_index(gui.pr), n0) and l0["codigo"] == PV.code_version()
	h = next(b for b in l0["buracos"] if b["cell"] == [2, 3])
	assert h["top"][0]["id"] == ids["A"] and h["regra"] == "alta"
	assert l0["t_abs"] == 50.0 and l0["n_look"] >= 1 and h["la"] is not None and h["la"]["n_chain"] >= 1
	w = gui.hole_action(2, 3, {"piece": ids["A"]}, confirm_it=True)
	assert "error" not in w, w
	gui.holes_json(wait=True)
	assert gui.prev_wait(60)
	lines = _lines(pr)
	assert len(lines) == 2 and lines[1]["log_n"] == len(gui.pr.events()) > n0
	assert lines[1]["tipo"] == "delta" and lines[1]["base_n"] == n0
	again = _recompute(gui, l0)                     # after the write: the first line is still what events[:n0] give
	assert again["buracos"] == l0["buracos"] and again["pool"] == l0["pool"]
	# the fill is labelled with the line before it (A in (2,3), right)
	rep = gui.previsoes_json()
	assert rep["contagens"]["decisoes"] >= 1


def test_a_write_during_the_lookahead_drops_the_line(env):
	gui, pr, ids = env
	gui.holes_json(wait=True)
	assert gui.prev_wait(60)
	n_lines = len(_lines(pr))
	key = gui._holes[0]
	rows = gui._holes[1]["buracos"]
	real_yield = gui.yield_to_gui

	def write_in_between():
		gui.wlock.seq += 2                         # a write started and ended under the computation
		gui.yield_to_gui = real_yield
	gui.yield_to_gui = write_in_between
	d0 = gui.prev_stats["descartadas"]
	assert gui._prev_record(key, rows) is None
	assert gui.prev_stats["descartadas"] == d0 + 1 and len(_lines(pr)) == n_lines


def test_api_previsoes_and_status(env, tmp_path):
	gui, pr, ids = env
	c = TestClient(S.create_app(gui))
	gui.holes_json(wait=True)
	assert gui.prev_wait(60)
	r = c.get("/api/previsoes").json()
	assert r["ligado"] is True and r["ficheiro"]["linhas"] == 1
	assert set(r["estado"]) == set(PV.SIGNALS) and all(v == "a_juntar" for v in r["estado"].values())
	assert c.get("/api/status").json()["previsoes"]["gravadas"] == 1


def test_timeline_rotation_undo_and_desfaz(tmp_path):
	"""The truth from the log: piece_rotated changes the final rotation, its undo puts it back; an ``unplaced`` with
	``desfaz`` takes the fill back."""
	pr, ids = _alta_project(tmp_path)
	A, D = ids["A"], ids["D"]
	pr.hole_confirm(A, (2, 3), meta={"rank": 1}, theta_deg=10.0)
	pr.save()
	tl = PV.timeline(pr)
	assert tl["final"][(2, 3)]["piece"] == A and abs(tl["final"][(2, 3)]["theta"] - 10.0) < 1e-9
	pr.rotate_placed(A, 180)
	tl = PV.timeline(Project.open(pr.path))
	assert abs(PV._angdiff(tl["final"][(2, 3)]["theta"], 190.0)) < 1e-6
	pr.unrotate_placed(A)
	tl = PV.timeline(Project.open(pr.path))
	assert abs(tl["final"][(2, 3)]["theta"] - 10.0) < 1e-9
	pr.unplace(A, desfaz=True)
	pr.place(D, (2, 3), origin="manual", theta_deg=0.0)
	pr.save()
	tl = PV.timeline(Project.open(pr.path))
	fills = [f for f in tl["fills"] if f["cell"] == (2, 3)]
	assert [(f["piece"], f["desfeito"], f["origem"]) for f in fills] == [(A, True, "buraco"), (D, False, "mao")]
	assert tl["final"][(2, 3)]["piece"] == D
