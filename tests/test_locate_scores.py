"""Acelerações de 2026-12-22 que têm de dar o mesmo resultado: ``cell_scores_many`` contra as correlações na arte toda,
``chord_pass_many`` contra ``chord_pass`` e a folha numerada desenhada sobre uma base partilhada."""
import cv2
import numpy as np
import pytest

import synth
from src.imagem.locate import JIT, MIN_OVERLAP, cell_scores, cell_scores_many, render_item
from src.leitura.shape import chord_pass, chord_pass_many

ROWS, COLS = 6, 8


def _scores_filter2d(render, art, jit=JIT):
	"""The implementation before 2026-12-22, kept here as the reference (six correlations over the whole art)."""
	P = art._padded()
	M = render["mask"].astype(np.float64)
	S = render["lab"]
	fk = dict(ddepth=-1, anchor=(0, 0), borderType=cv2.BORDER_CONSTANT)
	t1 = cv2.filter2D(P["V"], kernel=M * (S ** 2).sum(-1), **fk)
	t2 = sum(cv2.filter2D(P["AV"][ch], kernel=M * S[..., ch], **fk) for ch in range(3))
	t3 = cv2.filter2D(P["A2V"], kernel=M, **fk)
	den = cv2.filter2D(P["V"], kernel=M, **fk)
	sc = np.sqrt(np.maximum(t1 - 2 * t2 + t3, 0) / np.maximum(den, 1e-9))
	sc[den < MIN_OVERLAP * M.sum()] = np.inf
	mn = sc.copy()
	for dy in range(-jit, jit + 1):
		for dx in range(-jit, jit + 1):
			if dx or dy:
				mn = np.minimum(mn, np.roll(sc, (-dy, -dx), (0, 1)))
	Lg, Cg = np.mgrid[1:art.rows + 1, 1:art.cols + 1]
	x0, y0 = art.cell_tl(Lg, Cg, (M.shape[1], M.shape[0]))
	return mn[y0, x0]


@pytest.fixture(scope="module")
def world():
	rng = np.random.default_rng(11)
	rgb = synth.art_rgb(ROWS, COLS, seed=3)
	rgb = np.clip(rgb.astype(int) + rng.integers(-25, 26, rgb.shape), 0, 255).astype(np.uint8)      # texture: no ties
	art = synth.make_art(rgb, ROWS, COLS)
	rs = []
	for k, (kinds, cell) in enumerate((("TBTB", (3, 4)), ("FTBT", (1, 5)), ("TTFF", (6, 8)), ("BBTT", (2, 2)))):
		p, r = synth.scan_piece(rgb, synth.body_mm(kinds, deltas=(0.8, -0.5, 0.4, 0.3)), cell, psi=20.0 * k)
		rs.append(render_item(r, synth.shape_of(p), -20.0 * k, art, 25.4 / 300))
	return art, rs


def test_igual_as_correlacoes_na_arte_toda(world):
	art, rs = world
	got = cell_scores_many(rs, art)
	for r, g in zip(rs, got):
		old = _scores_filter2d(r, art)
		assert np.array_equal(np.isinf(g), np.isinf(old))
		f = np.isfinite(old)
		assert f.any() and np.abs(g[f] - old[f]).max() < 1e-6
		assert np.array_equal(cell_scores(r, art), g)


def test_so_as_celulas_pedidas(world):
	art, rs = world
	cells = np.zeros((ROWS, COLS), bool)
	cells[[0, 2, 5], [0, 3, 7]] = True
	full, part = cell_scores_many(rs, art), cell_scores_many(rs, art, cells=cells)
	assert np.isinf(part[:, ~cells]).all() and np.array_equal(part[:, cells], full[:, cells])
	assert np.isinf(cell_scores_many(rs, art, cells=np.zeros_like(cells))).all()


def test_recorte_vazio_da_infinito(world):
	art, rs = world
	vazio = {"mask": np.zeros_like(rs[0]["mask"]), "lab": rs[0]["lab"]}
	out = cell_scores_many([vazio, rs[0]], art)
	assert np.isinf(out[0]).all() and np.array_equal(out[1], cell_scores(rs[0], art))


def test_chord_pass_many_igual_um_a_um():
	rng = np.random.default_rng(6)
	S = []
	for kinds in ("TBTB", "TBFT", "FFTB", "TTTT", "BTFB"):
		for _ in range(8):
			L = synth.L0
			q = [tuple(np.array(p) + rng.normal(0, 0.6, 2)) for p in ((0, 0), (L, 0), (L, L), (0, L))]      # mm
			S.append(synth.shape_of(synth.make_piece(kinds, corners=q, deltas=tuple(rng.uniform(-2, 2, 4)))))
	assert sum(s.ok for s in S) > 30
	seen = set()
	for a in S:
		for t in ({}, {"normal_mm": 0.4, "f_adj_mm": 0.8}):
			for b, m in zip(S, chord_pass_many(a, S, **t) if t else chord_pass_many(a, S, normal_mm=1.0, f_adj_mm=2.0)):
				o = chord_pass(a, b, **(t or {"normal_mm": 1.0, "f_adj_mm": 2.0}))
				seen.add(o[0])
				assert m[0] == o[0] and m[1] == o[1] and (m[2] == o[2] or abs(m[2] - o[2]) < 1e-9)
	assert seen == {True, False}
