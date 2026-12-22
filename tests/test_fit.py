"""Synthetic tests for :mod:`src.encaixe.fit` (hole mould as a ranking; fast).

Pieces come from the generator of ``tests/test_shape.py`` (``make_piece``, nominal 18.5 mm square with
round knobs / sockets). A hole is built from the free sides of 2–3 synthetic neighbours: the true
piece has the complementary kinds (T facing B) and the complementary knob offsets; decoys have the
right kinds but other offsets. No image strips (``strips`` None): the dE term is NaN, so the E5 side
cost would be infinite — these tests use ``FitCalibration`` with strips absent and check the pure
shape path through ``side_costs`` with the image term disabled by giving every side the same strip.
"""

import numpy as np
import pytest

from src.encaixe import fit as F
from src.leitura.shape import analyse, transform_contour
from test_shape import MMPP, make_piece

# board-pose kinds (top, right, bottom, left) of the true piece and the complementary neighbours
TRUE_KINDS = "TBTB"
OPP_KIND = {"T": "B", "B": "T", "F": "F"}
FLAT = np.zeros((F.N_STRIP, 3), np.float32)      # a constant strip: dE = 0 everywhere (image neutral)


def _shape(kinds, deltas=(0, 0, 0, 0), radii=(3, 3, 3, 3), rot_deg=0.0, noise=0.0, seed=0):
	pts = make_piece(kinds, deltas=deltas, radii=radii, noise=noise, rng=np.random.default_rng(seed)) * MMPP
	pts = transform_contour(pts, rot_deg, center=pts.mean(0))
	return analyse(pts / MMPP, MMPP)


def _side_facing(shape, direction):
	"""Side of ``shape`` (board pose) whose outward normal points to ``direction``."""
	dr = F.board_dirs(shape, 0.0)
	assert dr is not None
	return dr[direction]


def _item(pid, shape, strips=True):
	st = np.repeat(FLAT[None], 4, 0) if strips else None
	return F.FitItem(id=pid, shape=shape, sides=list(shape.sides), strips=st)


def _hole(neigh_dirs, true_deltas=(0.8, -0.5, 0.6, -0.9), radii=(3, 3, 3, 3), f_required=()):
	"""Neighbours on ``neigh_dirs`` complementary to the true piece; returns (HoleQuery, true Shape)."""
	true = _shape(TRUE_KINDS, deltas=true_deltas, radii=radii)
	sides = []
	for d in neigh_dirs:
		# the neighbour's side facing the hole has the complementary kind and the same knob offset (mirrored)
		j_true = _side_facing(true, d)
		k_true = true.sides[j_true].kind
		kinds = ["T", "B", "T", "B"]
		kinds_n = list(kinds)
		i_face = {"N": 2, "S": 0, "E": 3, "W": 1}[d]       # the neighbour's side that faces the hole, in board pose
		kinds_n[i_face] = OPP_KIND[k_true]
		deltas_n = [0.0, 0.0, 0.0, 0.0]
		deltas_n[i_face] = -true_deltas[{"N": 0, "E": 1, "S": 2, "W": 3}[d]]
		nb = _shape("".join(kinds_n), deltas=tuple(deltas_n), radii=radii)
		j = _side_facing(nb, F.OPP[d])
		fa = F.f_adjacent([s.kind for s in nb.sides])[j]
		sides.append(F.HoleSide(piece_id=f"N{d}", direction=d, side=nb.sides[j], f_adj=fa, strip=FLAT.copy(), scan_id="S1"))
	return F.HoleQuery(cell=(3, 3), sides=sides, zone="céu", f_required=tuple(f_required)), true


def _decoys(n, seed=1):
	rng = np.random.default_rng(seed)
	out = []
	for k in range(n):
		s = _shape(TRUE_KINDS, deltas=tuple(rng.uniform(-2.0, 2.0, 4)), radii=tuple(rng.uniform(2.4, 3.6, 4)), rot_deg=float(rng.uniform(0, 360)))
		if s.ok:
			out.append(_item(f"D{k}", s))
	return out


CAL = F.FitCalibration(erosion_mm=0.0, chord_cut=1.0, t_abs=None, margin_min=1.5, f_rule=False)


def test_side_orientation_unanimous_and_offender():
	ok = {"A": {"N": 0, "E": 1, "S": 2, "W": 3}, "B": {"N": 2, "E": 3, "S": 0, "W": 1}}
	r = F.side_orientation(ok)
	assert r == {"sigma": 1, "n": 2}
	bad = dict(ok, C={"N": 1, "E": 0, "S": 3, "W": 2})
	assert "error" in F.side_orientation(bad) and "C" in F.side_orientation(bad)["error"]
	assert F.side_orientation({"A": {"N": 1, "E": 0, "S": 3, "W": 2}})["sigma"] == -1
	assert "error" in F.side_orientation({})


def test_true_piece_top1_with_two_and_three_neighbours():
	for dirs in (("N", "E"), ("N", "E", "S")):
		hole, true = _hole(dirs)
		pool = _decoys(25) + [F.FitItem(id="T", shape=_shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9), rot_deg=47.0),
										 sides=None, strips=np.repeat(FLAT[None], 4, 0))]
		pool[-1].sides = list(pool[-1].shape.sides)
		res = F.rank_hole(hole, pool, calib=CAL, sigma=1)
		assert "error" not in res, res
		assert res["candidates"][0]["id"] == "T", (dirs, res["candidates"][:2], res["reasons"])
		assert res["m"] == len(dirs) and res["n_finite"] >= 2
		assert res["confidence"] == "alta", res["reasons"]
		# the pose recovered from the neighbours undoes the 47 deg scan rotation (mod 90 for the symmetric body)
		th = res["candidates"][0]["theta_deg"]
		assert th is not None and abs(((-47.0 - th) + 45) % 90 - 45) < 3.0, th


def test_single_neighbour_is_never_alta():
	hole, _ = _hole(("N",))
	pool = _decoys(25) + [_item("T", _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9)))]
	res = F.rank_hole(hole, pool, calib=CAL, sigma=1)
	assert res["m"] == 1 and res["confidence"] in ("media", "sem")
	assert any("só uma vizinha" in s for s in res["reasons"])
	assert F.confidence(1, 1.0, 3.0, CAL) == "media" and F.confidence(2, 1.0, 3.0, CAL) == "alta"
	assert F.confidence(2, 1.0, 1.2, CAL) == "media" and F.confidence(1, 1.0, 1.2, CAL) == "sem"
	assert F.confidence(2, None, None, CAL) == "sem" and F.confidence(2, 1.0, None, CAL) == "sem"
	assert F.confidence(2, 2.0, 4.0, F.FitCalibration(t_abs=1.5)) == "sem"


def test_soft_chord_filter_recovers_a_side_that_the_hard_filter_kills():
	hole, _ = _hole(("N", "E", "S"))
	# the true piece, but its top side read 1.4 mm longer than the neighbour's (|dL| > 1.0 tolerance): a trapezoid
	pts = make_piece(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9), corners=[(0, 0), (18.5 + 1.4, 0), (18.5, 18.5), (0, 18.5)]) * MMPP
	stretched = analyse(pts / MMPP, MMPP)
	assert stretched.ok
	item = _item("T", stretched)
	pool = _decoys(25) + [item]
	hard = F.rank_hole(hole, pool, calib=CAL, sigma=1)
	soft = F.rank_hole(hole, pool, calib=F.FitCalibration(chord_cut=3.0, f_rule=False), sigma=1)
	ids_hard = [e["id"] for e in hard["ranking"]]
	assert "T" not in ids_hard, "with the hard filter the stretched true piece must be infinite"
	assert soft["candidates"][0]["id"] == "T", (soft["candidates"][:2], soft["reasons"])
	pen = [s["pen"] for s in soft["candidates"][0]["per_side"]]
	assert max(pen) > 0 and max(pen) == pytest.approx(F.SOFT_SLOPE_PER_MM * (1.4 - 1.0), abs=0.25)


def test_f_rule_requires_flat_sides_where_the_cell_is_border():
	hole, true = _hole(("E", "S"), f_required=("N",))
	border = _shape("FBTB", deltas=(0.0, -0.5, 0.6, -0.9))      # F on top, the other three complementary
	pool = _decoys(10) + [_item("T", _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9))), _item("B", border)]
	strict = F.rank_hole(hole, pool, calib=F.FitCalibration(f_rule=True), sigma=1)
	loose = F.rank_hole(hole, pool, calib=CAL, sigma=1)
	assert strict["candidates"][0]["id"] == "B", strict["reasons"]
	assert all(e["id"] != "T" for e in strict["ranking"])            # an interior piece can never fill a border cell
	assert loose["candidates"][0]["id"] == "T"
	# an interior hole rejects a piece with an F side
	interior, _ = _hole(("E", "S"))
	r = F.rank_hole(interior, pool, calib=F.FitCalibration(f_rule=True), sigma=1)
	assert all(e["id"] != "B" for e in r["ranking"])


def test_eroded_sides_shrinks_chords_and_keeps_index_order():
	s = _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9))
	e = F.eroded_sides(s, 0.48)
	assert e is not None and len(e) == 4
	for a, b in zip(s.sides, e):
		assert a.kind == b.kind
		assert a.chord_mm - b.chord_mm == pytest.approx(2 * 0.48, abs=0.25)
	assert F.eroded_sides(s, 0.0) == list(s.sides)


def test_assign_gives_each_piece_one_hole():
	h1, _ = _hole(("N", "E"))
	h2, _ = _hole(("N", "E"), true_deltas=(0.8, -0.5, 0.6, -0.9))      # the same mould twice: the same piece wins both
	h2.cell = (5, 5)
	pool = _decoys(15) + [_item("T", _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9))), _item("U", _shape(TRUE_KINDS, deltas=(0.9, -0.4, 0.5, -1.0)))]
	r1 = F.rank_hole(h1, pool, calib=CAL, sigma=1)
	r2 = F.rank_hole(h2, pool, calib=CAL, sigma=1)
	assert r1["candidates"][0]["id"] == "T" and r2["candidates"][0]["id"] == "T"
	out = F.assign([r1, r2])
	assert set(out.values()) == {"T", "U"} and len(out) == 2
	loser = r1 if r1["assigned"] != "T" else r2
	winner = r2 if loser is r1 else r1
	assert loser["candidates"][0]["melhor_para"] == tuple(winner["cell"])
	assert winner["candidates"][0]["melhor_para"] is None


def test_rank_hole_errors_and_exclusions():
	hole, _ = _hole(("N", "E"))
	assert "error" in F.rank_hole(F.HoleQuery(cell=(1, 1), sides=[]), _decoys(3), calib=CAL)
	assert "error" in F.rank_hole(hole, [], calib=CAL)
	assert "error" in F.rank_hole(hole, _decoys(3), calib=CAL, sigma=2)
	pool = _decoys(10) + [_item("T", _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9)))]
	r = F.rank_hole(hole, pool, calib=CAL, sigma=1, exclude=("T",))
	assert all(e["id"] != "T" for e in r["ranking"]) and "excluídas" in r["reasons"][0]


def test_wilson_and_zone():
	lo, hi = F.wilson(18, 20)
	assert 0.69 < lo < 0.71 and 0.96 < hi < 0.98
	assert all(x != x for x in F.wilson(0, 0))      # nan, nan
	assert F.zone_of((3, 10)) == "céu" and F.zone_of((45, 2)) == "relva" and F.zone_of(None) == "sem posição"


def test_uma_vizinha_rule_and_calibration_from_profile():
	"""Regra (a) do céu (2026-11-30): 1 vizinha, margem >= ``margin_one`` e custo <= ``t_abs``; ``alta`` não muda.
	(Com o nível «a testar» desligado: as margens abaixo caem numa faixa, ver ``test_testar_bands``.)"""
	cal = F.FitCalibration(t_abs=2.5, margin_one=1.5, testar_off=F.TESTAR_RULES)
	assert F.suggestion_rule(2, 1.0, 3.0, cal) == F.REGRA_ALTA
	assert F.suggestion_rule(1, 1.0, 1.5, cal) == F.REGRA_UMA_VIZINHA
	assert F.suggestion_rule(1, 1.0, 1.49, cal) is None                      # margem abaixo
	assert F.suggestion_rule(1, 2.6, 9.0, cal) is None                       # custo acima de t_abs
	assert F.suggestion_rule(1, 1.0, None, cal) is None and F.suggestion_rule(1, None, None, cal) is None
	assert F.suggestion_rule(2, 1.0, 1.2, cal) is None                       # 2+ vizinhas com margem baixa: nunca
	assert F.suggestion_rule(1, 1.0, 3.0, F.FitCalibration(t_abs=2.5)) is None   # margin_one None = regra desligada
	assert F.suggestion_rule(1, 1.0, 3.0, F.FitCalibration(t_abs=None, margin_one=1.5)) is None   # sem t_abs calibrado: nunca
	assert F.suggestion_rule(1, 1.0, 1.8, F.FitCalibration(t_abs=2.5, margin_one=2.0, testar_off=F.TESTAR_RULES)) is None

	class P:
		def __init__(self, cal):
			self.calibration = cal
	c = F.FitCalibration.from_profile(P({"margin_min": 1.7, "buraco": {"t_abs": 2.0}}))
	assert c.margin_one == 1.7 and c.margin_min == 1.7                       # por omissão a margem do «alta»
	assert F.FitCalibration.from_profile(P({"buraco": {"t_abs": 2.0, "margem_uma_vizinha": 2.2}})).margin_one == 2.2
	assert F.FitCalibration.from_profile(P({"buraco": {"t_abs": 2.0, "uma_vizinha": False}})).margin_one is None
	assert F.FitCalibration.from_profile(P({})).margin_one == 1.5
	assert "margin_one" in c.to_dict()


def test_testar_bands():
	"""Nível «a testar» (2026-12-01): faixas fixadas antes de medir; só abaixo de ``alta`` / ``uma_vizinha``, d1 <= t_abs."""
	cal = F.FitCalibration(t_abs=2.5, margin_one=1.5, testar_off=())
	assert cal.testar_cuts == (1.30, 1.15)
	# por omissão só as faixas com precisão >= 0,70 no leave-one-out de 2026-12-01 ficam ligadas
	assert set(F.FitCalibration().testar_off) == {"testar_2b", "testar_2c", "testar_1b"}
	dflt = F.FitCalibration(t_abs=2.5, margin_one=1.5)
	assert F.suggestion_rule(2, 1.0, 1.4, dflt) == "testar_2a" and F.suggestion_rule(1, 1.0, 1.4, dflt) == "testar_1a"
	assert F.suggestion_rule(2, 1.0, 1.2, dflt) is None and F.suggestion_rule(1, 1.0, 1.2, dflt) is None
	band = F.testar_band
	assert band(2, 1.0, 1.49, cal) == "testar_2a" and band(3, 1.0, 1.30, cal) == "testar_2a"
	assert band(2, 1.0, 1.29, cal) == "testar_2b" and band(2, 1.0, 1.15, cal) == "testar_2b"
	# 2026-12-01 tarde (E): com >= 3 vizinhas e margem abaixo de 1,30 a faixa é testar_3 (ligada: regra do Tiago)
	assert band(3, 1.0, 1.29, cal) == "testar_3" and band(4, 1.0, 1.15, cal) == "testar_3" and band(3, 1.0, 1.0, cal) == "testar_3"
	assert F.suggestion_rule(3, 1.0, 1.2, dflt) == "testar_3" and F.suggestion_rule(3, 2.6, 2.7, dflt) is None
	assert band(2, 1.0, 1.14, cal) == "testar_2c" and band(2, 1.0, 1.0, cal) == "testar_2c"
	assert band(1, 1.0, 1.49, cal) == "testar_1a" and band(1, 1.0, 1.29, cal) == "testar_1b"
	assert band(1, 1.0, 1.14, cal) is None                                   # 1 vizinha abaixo do corte baixo: nenhuma
	assert band(2, 1.0, 1.5, cal) is None and band(1, 1.0, 1.5, cal) is None    # já mostradas por alta / uma_vizinha
	assert band(2, 2.6, 2.7, cal) is None and band(2, 1.0, None, cal) is None and band(2, None, None, cal) is None
	assert band(2, 1.0, 1.2, F.FitCalibration(margin_one=1.5)) is None       # sem t_abs calibrado: nunca
	assert band(1, 1.0, 1.4, F.FitCalibration(t_abs=2.5)) is None            # margin_one None: m = 1 nunca
	# suggestion_rule: alta / uma_vizinha primeiro, faixas desligadas = None
	assert F.suggestion_rule(2, 1.0, 1.4, cal) == "testar_2a" and F.suggestion_rule(1, 1.0, 1.2, cal) == "testar_1b"
	off = F.FitCalibration(t_abs=2.5, margin_one=1.5, testar_off=("testar_2c",))
	assert F.suggestion_rule(2, 1.0, 1.1, off) is None and F.suggestion_rule(2, 1.0, 1.2, off) == "testar_2b"

	class P:
		def __init__(self, cal):
			self.calibration = cal
	c = F.FitCalibration.from_profile(P({"buraco": {"t_abs": 2.0, "testar": {"cortes": [1.4, 1.2], "desligadas": ["testar_1b"]}}}))
	assert c.testar_cuts == (1.4, 1.2) and c.testar_off == ("testar_1b",)
	assert F.FitCalibration.from_profile(P({"buraco": {"t_abs": 2.0, "testar": False}})).testar_off == F.TESTAR_RULES
	assert F.FitCalibration.from_profile(P({"buraco": {"t_abs": 2.0}})).testar_off == F.FitCalibration().testar_off


def test_absent_hint():
	"""A(3): «provavelmente ainda não foi digitalizada» só com t_abs calibrado, m >= AUSENTE_MIN_M e zona que decide."""
	cal = F.FitCalibration(t_abs=2.5)
	m = F.AUSENTE_MIN_M
	assert F.absent_hint(m, 2.6, cal) and F.absent_hint(m, None, cal) and F.absent_hint(m + 1, float("inf"), cal)
	assert not F.absent_hint(m, 2.4, cal)
	assert not F.absent_hint(m - 1, 2.6, cal)
	assert not F.absent_hint(m, 2.6, cal, zone_ok=False)
	assert not F.absent_hint(m, 2.6, F.FitCalibration())
	# 2026-12-22: onde a imagem filtra as candidatas, só conta não sobrar nenhuma
	assert F.absent_hint(m, None, cal, zone_ok=False, picture=True) and F.absent_hint(m, float("inf"), F.FitCalibration(), False, True)
	assert not F.absent_hint(m, 2.6, cal, zone_ok=False, picture=True) and not F.absent_hint(m - 1, None, cal, False, True)


def test_rank_hole_carries_the_suggestion_rule():
	hole, _ = _hole(("N",))
	pool = _decoys(25) + [_item("T", _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9)))]
	on = F.FitCalibration(**{**CAL.__dict__, "margin_one": 1.5, "t_abs": 1e9})
	res = F.rank_hole(hole, pool, calib=on, sigma=1)
	assert res["sugestao"] == F.suggestion_rule(res["m"], res["d1"], res["d2"], on)
	assert (res["sugestao"] == F.REGRA_UMA_VIZINHA) == (res["confidence"] == "media")   # a mesma regra do «media» de 1 vizinha
	assert res["sugestao"] != F.REGRA_ALTA                                   # 1 vizinha nunca é «alta»
	off = F.FitCalibration(**{**CAL.__dict__, "margin_one": None})
	assert F.rank_hole(hole, pool, calib=off, sigma=1)["sugestao"] is None


def test_uma_vizinha_only_in_zones_where_the_image_decides():
	class P:
		def __init__(self, zones):
			self.z = zones
		def has_zone_rows(self):
			return bool(self.z)
		def zones(self):
			return self.z
		def zone_of(self, l, c):
			return next((k for k, v in self.z.items() if v["rows"][0] <= l <= v["rows"][1]), None)
	p = P({"ceu": {"rows": [1, 14], "dE_p90": 50}, "relva": {"rows": [41, 47]}})
	assert F.uma_zone_ok(p, (5, 37)) and not F.uma_zone_ok(p, (42, 17)) and not F.uma_zone_ok(p, (20, 3))
	assert F.uma_zone_ok(P({}), (42, 17)) and F.uma_zone_ok(None, (1, 1))


# ------------------------------------------------------------ 2026-12-22: the same numbers, faster
def _textured(pool, seed=3):
	"""Give each candidate strips with colour, some of them with missing points."""
	rng = np.random.default_rng(seed)
	for it in pool:
		it.strips = rng.uniform(20, 80, (4, F.N_STRIP, 3)).astype(np.float32)
		it.strips[rng.random((4, F.N_STRIP)) < 0.2] = np.nan
	return pool


def test_side_cost_is_the_cost_of_side_costs():
	hole, _ = _hole(("N", "E", "S", "W"))
	pool = _textured(_decoys(25))
	pool[3].strips = None                                                     # a candidate without a picture
	pa = F.pool_arrays(pool)
	some = 0
	for cal in (CAL, F.FitCalibration(erosion_mm=0.0, chord_cut=None), F.FitCalibration(erosion_mm=0.0, chord_cut=2.0)):
		for hs in hole.sides:
			a, b = F.side_costs(hs, pa, cal)["cost"], F.side_cost(hs, pa, cal)
			assert np.array_equal(np.isfinite(a), np.isfinite(b))
			fin = np.isfinite(a)
			some += int(fin.sum())
			assert np.allclose(a[fin], b[fin], rtol=0, atol=1e-5)
	assert some > 20
	hole.sides[0].strip = None                                                  # nothing to compare the picture with
	assert not np.isfinite(F.side_cost(hole.sides[0], pa, CAL)).any() and not np.isfinite(F.side_costs(hole.sides[0], pa, CAL)["cost"]).any()


def test_cost_memo_gives_the_same_costs_while_the_pool_changes():
	"""O que muda entre dois cliques: uma peça sai, outra entra, uma é lida de novo e um lado do buraco ganha outra tira."""
	hole, _ = _hole(("N", "E"))
	pool = _textured(_decoys(20))
	extra = _textured(_decoys(6, seed=9), seed=4)
	for k, it in enumerate(extra):
		it.id = f"E{k}"
	memo = F.CostMemo()

	def check(items):
		plain, kept = F.pool_arrays(items), F.pool_arrays(items)
		memo.attach(kept)
		for hs in hole.sides:
			a, b = F.side_costs(hs, plain, CAL), F.side_costs(hs, kept, CAL)
			for k in ("rms", "dE", "cost"):
				assert np.allclose(a[k], b[k], rtol=0, atol=1e-6, equal_nan=True), k
		return kept
	check(pool)
	n = memo.n
	first = check(pool[1:] + extra[:2])
	assert memo.n == n + 2                                                      # only the new pieces were measured
	again = F.FitItem(id=pool[5].id, shape=pool[5].shape, sides=list(pool[7].sides), strips=pool[7].strips)
	check(pool[:5] + [again] + pool[6:])
	assert memo.n == n + 3
	hole.sides[0].strip = FLAT + 5.0
	check(pool)
	memo._reset()                                                               # emptied by another ranking: still right
	a, b = F.side_costs(hole.sides[0], F.pool_arrays(first.items), CAL), F.side_costs(hole.sides[0], first, CAL)
	assert np.allclose(a["cost"], b["cost"], atol=1e-6, equal_nan=True)


def test_nearest_index_is_the_one_of_every_pair():
	rng = np.random.default_rng(0)
	for n, m, w in ((400, 90, 60.0), (900, 300, 400.0), (5, 3, 8.0), (300, 1, 100.0)):
		P = np.floor(rng.uniform(-10, w, (n, 2))).astype(np.float32)
		Q = rng.uniform(0, w, (m, 2)).astype(np.float32)
		full = np.argmin(((P[:, None] - Q[None]) ** 2).sum(-1), 1)
		assert np.array_equal(F._nearest_index(P, Q), full)


def test_rank_hole_leaves_out_the_pieces_whose_picture_is_of_another_place():
	hole, _ = _hole(("N",))
	true = _item("T", _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9)))
	pool = _decoys(8) + [true]
	base = F.rank_hole(hole, pool, calib=CAL)
	rivals = [e["id"] for e in base["ranking"] if e["id"] != "T"]
	assert rivals and base["ranking"][0]["id"] == "T"
	r = F.rank_hole(hole, pool, calib=CAL, exclude_image=rivals[:1])
	assert rivals[0] not in [e["id"] for e in r["ranking"]] and r["margin"] >= base["margin"]
	assert "imagem é claramente de outro sítio" in r["reasons"][0]
	alone = F.rank_hole(hole, pool, calib=CAL, exclude_image=rivals)             # nobody left to compare with
	assert [e["id"] for e in alone["ranking"]] == ["T"] and alone["margin"] >= F.ALONE_MARGIN / 2
	assert any("sem rival" in x for x in alone["reasons"])
	none = F.rank_hole(hole, pool, calib=CAL, exclude=rivals)                    # refused by the user: no margin comes from it
	assert none["margin"] is None


def test_rank_hole_takes_the_rotation_of_the_picture():
	hole, _ = _hole(("N",))
	pool = [_item("T", _shape(TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9)))] + _decoys(3)
	free = F.rank_hole(hole, pool, calib=F.FitCalibration(erosion_mm=0.0, chord_cut=3.0))
	c = next(x for x in free["ranking"] if x["id"] == "T")
	other = (int(c["rot"]) + 2) % 4                                             # the other blank/tab of the same kind
	rots = np.full(len(pool), -1)
	rots[0] = other
	r = F.rank_hole(hole, pool, calib=F.FitCalibration(erosion_mm=0.0, chord_cut=3.0), rot_image=rots, top=5)
	t = next(x for x in r["candidates"] if x["id"] == "T")
	assert t["rot"] == other and t["J"] > c["J"] and t["margem_rot"] is None and not t["rot_ambigua"]


def _zone_profile(**zone):
	class P:
		def zone_of(self, l, c):
			return "vale"

		def zones(self):
			return {"vale": zone}
	from src.projeto.profile import PuzzleProfile
	P.zone_mould, P.zone_locate = PuzzleProfile.zone_mould, PuzzleProfile.zone_locate
	return P()


def test_zone_calib_uses_the_limits_of_the_zone():
	cal = F.FitCalibration(t_abs=1.8, forma=True)
	p = _zone_profile(molde_t_abs=2.6, molde_t_abs_1=2.2, loc_razao=1.5, loc_margem=1.1)
	assert F.zone_calib(p, cal, (30, 5), 2).t_abs == 2.6 and F.zone_calib(p, cal, (30, 5), 1).t_abs == 2.2
	assert F.zone_calib(p, F.FitCalibration(t_abs=1.8), (30, 5), 2).t_abs == 1.8      # not the learned cut: the costs are others
	assert F.zone_calib(_zone_profile(molde_t_abs=2.6), cal, (30, 5), 2).t_abs == 1.8  # the picture does not filter there
	assert F.zone_calib(p, F.FitCalibration(t_abs=None, forma=True), (30, 5), 2).t_abs is None


def test_answers_from_before_the_picture_do_not_pause_a_rule():
	class Pr:
		def __init__(self, prof):
			self.profile = prof
			self.calibration = {}
	evs = [{"action": "hole_rejected", "origin": "buraco", "confianca": "alta", "rank": 1, "piece": f"P{k}", "cell": [30, k], "t": t}
		   for t, ks in (("2026-12-20T10:00:00", range(1, 9)), (F.PAUSE_SINCE + "T10:00:00", range(9, 11))) for k in ks]
	com = Pr(_zone_profile(loc_razao=1.5, loc_margem=1.1))
	sem = Pr(_zone_profile())
	a = F.rule_counter(com, F.REGRA_ALTA, evs, F.FitCalibration())
	b = F.rule_counter(sem, F.REGRA_ALTA, evs, F.FitCalibration())
	assert a["falhas"] == b["falhas"] == 10                                      # the totals are the same
	assert b["em_pausa"] and b["janela"]["falhas"] == 10
	assert not a["em_pausa"] and a["janela"]["falhas"] == 2


def test_shape_excess_only_weighs_a_bad_side_of_a_hole_with_several_neighbours():
	"""Um lado que não encaixa já não se esconde atrás dos outros; com uma vizinha, e nos lados bons, nada muda."""
	hole, right = _hole(("N", "E", "S", "W"))
	pool = _textured(_decoys(20)) + [_item("T", right)]
	pa = F.pool_arrays(pool)
	cal = F.FitCalibration(erosion_mm=0.0, chord_cut=None, rms_max=0.7, rms_slope=5.0)
	for hs in hole.sides:
		plain, one, many = F.side_costs(hs, pa, F.FitCalibration(erosion_mm=0.0, chord_cut=None)), F.side_costs(hs, pa, cal), F.side_costs(hs, pa, cal, True)
		assert np.array_equal(plain["cost"], one["cost"])
		bad = np.isfinite(plain["cost"]) & (plain["rms"] > 0.7)
		assert np.allclose((many["cost"] - plain["cost"])[bad], 5.0 * (plain["rms"][bad] - 0.7))
		assert np.array_equal(many["cost"][~bad], plain["cost"][~bad])
	a, b = F.joint_costs(hole, pa, F.FitCalibration(erosion_mm=0.0, chord_cut=None))[0], F.joint_costs(hole, pa, cal)[0]
	assert np.isclose(a[-1], b[-1]) and (b >= a - 1e-9).all() and (b > a + 1e-6).any()     # the right piece pays nothing
	one = F.HoleQuery(cell=hole.cell, sides=hole.sides[:1], f_required=hole.f_required)
	assert np.array_equal(F.joint_costs(one, pa, F.FitCalibration(erosion_mm=0.0, chord_cut=None))[0], F.joint_costs(one, pa, cal)[0])
	assert "rms_max" not in CAL.to_dict() and cal.to_dict()["rms_slope"] == 5.0
