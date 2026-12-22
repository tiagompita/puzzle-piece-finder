"""src/imagem/cores.py: the art in the colours of the scanner, measured from pieces whose place is known (synthetic)."""
from __future__ import annotations

import json
import types

import numpy as np
import pytest

from src.imagem import cores as K
from src.imagem import localizar as LZ
from src.imagem.locate import CellArt, body_beta_deg, match_render, match_scores_many
from src.projeto.profile import COLOURS_FILE, PuzzleProfile

ROWS, COLS, CELL = 12, 16, 25


def _profile(zones=("a", "b")):
	"""Two zones, one on top of the other."""
	at = lambda l, c: zones[0] if l <= ROWS // 2 else zones[1]
	return types.SimpleNamespace(rows=ROWS, cols=COLS, zone_of=at, art_colours=None)


def _art():
	"""Smooth patches of colour with fine texture: no two cells alike."""
	import cv2
	rng = np.random.default_rng(4)
	low = cv2.resize(rng.uniform(60, 190, (ROWS, COLS, 3)).astype(np.float32), (COLS * CELL, ROWS * CELL), interpolation=cv2.INTER_CUBIC)
	hi = cv2.GaussianBlur(rng.normal(0, 60, low.shape).astype(np.float32), (0, 0), 1.2)
	return CellArt.from_rgb(np.clip(low + hi, 0, 255).astype(np.uint8), ROWS, COLS, pitch_mm=(18.0, 18.0))


def _scan(lab, zone):
	"""What the scanner makes of the art: another, smooth change of colour per zone."""
	L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
	if zone == "a":
		return np.stack([0.8 * L + 14, 0.7 * a - 6, 0.8 * b + 5], -1)
	return np.stack([0.9 * L - 4, 0.8 * a + 5, 0.7 * b - 9], -1)


def _render(art, prof, l, c, noise=1.0):
	rng = np.random.default_rng(1000 * l + c)
	w = art.cell_crop(l, c)
	m = np.zeros(w.shape[:2], bool)
	m[8:-8, 8:-8] = True
	lab = np.nan_to_num(_scan(w, prof.zone_of(l, c)))
	return {"mask": m & np.isfinite(w[..., 0]), "lab": lab + rng.normal(0, noise, lab.shape)}


@pytest.fixture(scope="module")
def world():
	prof, art = _profile(), _art()
	anc = [(f"P{l}_{c}", (l, c), 0.0) for l in range(1, ROWS + 1) for c in range(1, COLS + 1) if (l + c) % 2]
	rend = [_render(art, prof, l, c) for _, (l, c), _ in anc]
	doc = K.fit(types.SimpleNamespace(profile=prof), art, anc, rend)
	return prof, art, anc, doc


def test_as_cores_do_scanner_aprendem_se_por_zona(world):
	prof, art, anc, doc = world
	assert doc["n"] == {"a": 48, "b": 48} and set(doc["cores"]) == {"*", "a", "b"}
	prof.art_colours = json.loads(json.dumps(doc))
	cal = K.as_scanned(prof, art)
	for l, c in ((2, 3), (5, 9), (8, 4), (11, 14)):                      # some of these cells were not in the fit
		want, w = _scan(art.cell_crop(l, c), prof.zone_of(l, c)), cal.cell_crop(l, c)
		in_ = (slice(12, -12), slice(12, -12))
		before = np.abs(art.cell_crop(l, c)[in_] - want[in_]).mean()
		assert np.abs(w[in_] - want[in_]).mean() < 0.35 * before
	assert np.array_equal(cal.cell_lab_mean, art.cell_lab_mean, equal_nan=True) and cal.cell_px == art.cell_px


def test_a_casa_certa_ganha_com_as_cores_do_scanner(world):
	prof, art, anc, doc = world
	prof.art_colours = doc
	cal = K.as_scanned(prof, art)
	hit = {"arte": 0, "scanner": 0}
	cells = [(l, c) for l in range(1, ROWS + 1) for c in range(1, COLS + 1) if (l + c) % 2 == 0]
	for l, c in cells:                                                    # the drawing is lost in the grain of the print
		r = _render(art, prof, l, c, noise=160.0)
		for k, a in (("arte", art), ("scanner", cal)):
			s = match_scores_many([r], a)[0]
			hit[k] += np.unravel_index(s.argmin(), s.shape) == (l - 1, c - 1)
	assert hit["scanner"] >= 0.25 * len(cells) and hit["scanner"] >= 1.3 * hit["arte"], hit


def test_uma_zona_com_poucas_pecas_usa_o_ajuste_do_tabuleiro_todo():
	prof, art = _profile(), _art()
	anc = [(f"P{l}_{c}", (l, c), 0.0) for l in range(1, 8) for c in range(1, COLS + 1)]       # 96 in "a", 16 in "b"
	doc = K.fit(types.SimpleNamespace(profile=prof), art, anc, [_render(art, prof, l, c) for _, (l, c), _ in anc])
	assert set(doc["cores"]) == {"*", "a"} and set(doc["desvios"]) == {"*", "a"} and doc["n"]["b"] == 16
	prof.art_colours = doc
	assert np.isfinite(K.as_scanned(prof, art).lab).all()


def test_poucas_pecas_e_erro():
	prof, art = _profile(), _art()
	anc = [(f"P{c}", (3, c), 0.0) for c in range(1, 10)]
	with pytest.raises(ValueError, match="9 peças"):
		K.fit(types.SimpleNamespace(profile=prof), art, anc, [_render(art, prof, l, c) for _, (l, c), _ in anc])


def test_sem_ficheiro_a_arte_e_a_mesma_e_com_ficheiro_a_chave_muda(world):
	prof, art, _, doc = world
	prof.art_colours = None
	assert K.as_scanned(prof, art) is art and K.as_scanned(prof, None) is None
	k0 = LZ.art_key(prof, art)
	prof.art_colours = doc
	cal = K.as_scanned(prof, art)
	assert K.as_scanned(prof, art) is cal and K.as_scanned(prof, cal) is cal        # made once
	assert LZ.art_key(prof, art) == LZ.art_key(prof, cal) != k0


def test_o_perfil_le_o_ficheiro_ao_lado(tmp_path):
	import os
	src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "projects", "alpes", "puzzle.json")
	(tmp_path / "puzzle.json").write_bytes(open(src, "rb").read())
	assert PuzzleProfile.load(str(tmp_path / "puzzle.json")).art_colours is None
	(tmp_path / COLOURS_FILE).write_text('{"versao": 1}', encoding="utf-8")
	p = PuzzleProfile.load(str(tmp_path / "puzzle.json"))
	assert p.art_colours == {"versao": 1} and "art_colours" not in p.to_dict()
