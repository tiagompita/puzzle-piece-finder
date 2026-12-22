"""2026-12-10: a sombra do scanner sai do desenho das peças (nunca pintada) e as peças encostam às vizinhas (:mod:`src.desenho.sombra`).

Sintéticos: a faixa preta do lado S sai e a do lado N (onde o scanner não faz sombra) fica; uma peça escura não é
cortada; os pontos escuros de uma textura não são faixa; duas peças afastadas por uma fresta encostam e uma pose do
Tiago não se mexe. No projeto: desligado = os mesmos bytes de antes e a mesma chave de desenho; ligado, a peça perde a
faixa, não há sangria (nada pintado) e as deslocações ficam guardadas e voltam iguais; a chave do fit não muda.
"""
import re

import cv2
import numpy as np
import pytest

from src.desenho import render
from src.desenho import sombra as S

MMPP = 25.4 / 300.0


def _piece(L_face=80.0, band_s_mm=1.0, band_n_mm=0.0, size=240, pad=20, dots=False):
	"""RGBA crop of a square piece (scan orientation): a light face, a black band on the S side (and optionally on N)."""
	import cv2
	H = W = size + 2 * pad
	lab = np.zeros((H, W, 3), np.float32) + np.array([L_face, -5.0, -20.0], np.float32)
	if dots:
		rng = np.random.default_rng(0)
		m = rng.random((H, W)) < 0.04
		lab[m] = (15.0, 0.0, 0.0)
	b = int(round(band_s_mm / MMPP))
	lab[pad + size - b:pad + size, pad:pad + size] = (8.0, -3.0, 3.0)
	if band_n_mm:
		bn = int(round(band_n_mm / MMPP))
		lab[pad:pad + bn, pad:pad + size] = (8.0, -3.0, 3.0)
	rgb = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), 0, 1) * 255).round().astype(np.uint8)
	a = np.zeros((H, W), np.uint8)
	a[pad:pad + size, pad:pad + size] = 255
	return np.dstack([rgb, a]), pad, size, b


def test_s_band_out_n_band_kept():
	rgba, pad, size, b = _piece(band_s_mm=1.0, band_n_mm=1.0)
	m = S.shadow_mask(rgba, MMPP)
	rows = m[:, pad + size // 2]
	s_removed = rows[pad + size - b:pad + size].mean()
	n_removed = rows[pad:pad + b].mean()
	assert s_removed > 0.95, s_removed
	assert n_removed == 0.0                                # the scanner casts no shadow to the N
	assert not m[pad + 3 * b:pad + size - 2 * b, pad + 3 * b:pad + size - 3 * b].any()   # the face is never cut


def test_dark_piece_is_not_cut():
	rgba, *_ = _piece(L_face=30.0, band_s_mm=1.0)
	assert not S.shadow_mask(rgba, MMPP).any()


def test_texture_dots_are_not_a_band():
	rgba, pad, size, b = _piece(band_s_mm=0.0, dots=True)
	m = S.shadow_mask(rgba, MMPP)
	assert m.sum() < 0.002 * (size * size), m.sum()


def _square(x0, y0, w, h):
	t = np.linspace(0, 1, 60, endpoint=False)
	top = np.c_[x0 + t * w, np.full(60, y0)]
	right = np.c_[np.full(60, x0 + w), y0 + t * h]
	bot = np.c_[x0 + w - t * w, np.full(60, y0 + h)]
	left = np.c_[np.full(60, x0), y0 + h - t * h]
	return np.vstack([top, right, bot, left])


def test_relax_closes_a_gap_and_keeps_tiago_pose():
	cw, ch = 18.5, 17.9
	# two cells side by side, (1,1) and (1,2); each face 0.4 mm short of its cell on the shared side
	base = {"A": _square(0.0, 0.0, cw - 0.4, ch), "B": _square(cw + 0.4, 0.0, cw - 0.4, ch)}
	cells = {"A": (1, 1), "B": (1, 2)}

	def outline(pid, o):
		return base[pid] + np.asarray(o, float)
	g0 = S.seam_gap(outline("A", (0, 0)), outline("B", (0, 0)), (1, 1), "E", cw, ch)
	assert abs(g0 - 0.8) < 0.02
	off = S.relax_offsets(cells, outline, {"A", "B"}, {}, cw, ch, iters=20)
	g1 = S.seam_gap(outline("A", off["A"]), outline("B", off["B"]), (1, 1), "E", cw, ch)
	assert abs(g1) < 0.05, g1
	assert off["A"][0] > 0 and off["B"][0] < 0                      # each moves towards the other
	off2 = S.relax_offsets(cells, outline, {"A", "B"}, {}, cw, ch, fixed={"A"}, iters=20)
	assert off2["A"] == (0.0, 0.0)                                  # a pose set by Tiago never moves
	g2 = S.seam_gap(outline("A", off2["A"]), outline("B", off2["B"]), (1, 1), "E", cw, ch)
	assert abs(g2) < 0.05, g2


# ---------------------------------------------------------------- project level
@pytest.fixture
def proj(tmp_path):
	from test_query import _project
	pr, placed, tw, dec = _project(tmp_path)
	pr.place(tw, (3, 4))
	pr.save()
	from src.projeto.state import Project
	S.forget()
	return Project.open(pr.path), placed, tw, dec


def _switch(pr, on):
	fp = pr.p(pr.meta.get("puzzle", "puzzle.json"))
	with open(fp, "rb") as f:
		raw = f.read()
	from src.projeto.profile import without_drawing
	raw = without_drawing(raw)
	if on:
		raw = re.sub(rb'("calibration"[ \t]*:[ \t]*\{)', rb'\1\n    "desenho": {"sem_sombra": true},', raw, count=1)
	with open(fp, "wb") as f:
		f.write(raw)
	from src.projeto.state import Project
	S.forget()
	return Project.open(pr.path)


def test_off_by_default_draws_the_same_bytes(proj):
	pr, placed, tw, dec = proj
	assert not S.enabled(pr)
	from src.desenho import face as F
	assert render.draw_params(pr) == (F.FACE_VERSION, False)       # the key of before
	a = render.compose_board(pr, 120, layers=("art", "pieces"))
	b = render.compose_board(pr, 120, layers=("art", "pieces"),
							 ready=lambda pid: render.piece_ready(pr, pid, sem_sombra=False))
	assert a.tobytes() == b.tobytes()
	assert S.offsets(pr, render.load_placements(pr)["placements"]) == {}


def test_on_cuts_without_painting_and_keeps_offsets(proj):
	pr, placed, tw, dec = proj
	from src.encaixe import fit
	sha = fit._profile_sha(pr)
	a = render.compose_board(pr, 120, layers=("art", "pieces"))
	pr2 = _switch(pr, True)
	assert S.enabled(pr2) and render.draw_params(pr2)[2:] == ("sem_sombra", S.SOMBRA_VERSION)
	assert fit._profile_sha(pr2) == sha                               # the fit never sees the drawing rule
	rd = render.piece_ready(pr2, placed)
	assert rd[1] is None                                              # no bleed: nothing is painted
	c = render.compose_board(pr2, 120, layers=("art", "pieces"))
	assert c.shape == a.shape
	pls = render.load_placements(pr2)["placements"]
	o1 = S.offsets(pr2, pls)
	assert set(o1) == set(pls)
	assert all(np.hypot(*o) <= S.MOVE_MAX_MM + 1e-9 for o in o1.values())
	S.forget()
	o2 = S.offsets(pr2, pls)                                          # read back from render/encosto.json
	assert all(np.allclose(o1[k], o2[k], atol=1e-3) for k in o1)
	pr3 = _switch(pr2, False)
	assert render.compose_board(pr3, 120, layers=("art", "pieces")).tobytes() == a.tobytes()


def test_face_by_shift_tira_a_sombra_trasladada():
	"""Uma silhueta = face ∪ (face − v) (a sombra é a peça deslocada): a face volta inteira, a faixa da sombra sai."""
	import cv2
	mm = MMPP
	v = (1.0, -1.0)
	H = W = 300
	face = np.zeros((H, W), np.uint8)
	cv2.circle(face, (150, 150), 80, 1, -1)
	sh = np.float32([[1, 0, -v[0] / mm], [0, 1, -v[1] / mm]])
	shadow = cv2.warpAffine(face, sh, (W, H), flags=cv2.INTER_NEAREST)
	sil = (face | shadow) > 0
	got = S.face_by_shift(sil, mm, v)
	f = face > 0
	assert (got & ~f).sum() < 0.01 * f.sum()                  # quase nada fora da face
	assert (f & ~got).sum() < 0.01 * f.sum()                  # a face fica inteira
	assert (sil & ~f).sum() > 0.05 * f.sum()                   # havia mesmo uma faixa de sombra


def test_corte_mm_entra_na_chave_do_desenho(proj):
	pr, placed, *_ = proj
	pr2 = _switch(pr, True)
	assert S.corte_mm(pr2) is None
	fp = pr2.p(pr2.meta.get("puzzle", "puzzle.json"))
	with open(fp, "rb") as f:
		raw = f.read()
	raw = raw.replace(b'"sem_sombra": true', b'"sem_sombra": true, "corte_mm": [1.0, -1.0]')
	with open(fp, "wb") as f:
		f.write(raw)
	from src.projeto.state import Project
	pr3 = Project.open(pr2.path)
	assert S.corte_mm(pr3) == (1.0, -1.0)
	assert render.draw_params(pr3)[-3:] == ("corte", 1.0, -1.0)
	rd = render.piece_ready(pr3, placed)
	assert rd[5] is not None and np.allclose(rd[5], (0.5, -0.5))     # a face, não a silhueta, vai ao centro da célula


def test_corte_extra_tira_tambem_a_sombra_mais_a_direito_para_baixo(proj):
	"""2026-12-11: a sombra cai mais para baixo do que para o lado; um 2.º deslocamento corta-se junto com o 1.º, entra
	na chave do desenho e sem ele o corte é o de antes, bit a bit."""
	mm = 25.4 / 300
	sil = np.zeros((200, 200), bool)
	sil[50:150, 50:150] = True
	v, ex = (1.0, -1.0), ((0.4, -0.9),)
	a = S.face_by_shift(sil, mm, v)
	b = S.face_by_shift(sil, mm, v, ex)
	assert np.array_equal(a, S.face_by_shift(sil, mm, v, ()))
	assert not (b & ~a).any()                                   # nunca acrescenta
	assert np.array_equal(a, b)                                 # num quadrado direito o 1.º já tira tudo o que o 2.º tira
	# uma aresta virada a sudeste (normal para baixo e para a direita): o 1.º deslocamento corre ao longo dela e não
	# lhe tira nada, o 2.º tira uma faixa
	tri = np.zeros((300, 300), np.uint8)
	cv2.fillPoly(tri, [np.array([[50, 50], [250, 50], [50, 250]], np.int32)], 1)
	tri = tri > 0
	a, b = S.face_by_shift(tri, mm, v), S.face_by_shift(tri, mm, v, ex)
	faixa = a & ~b
	ys, xs = np.nonzero(faixa)
	assert faixa.sum() > 200 and np.all(xs + ys > 280)           # só junto à hipotenusa
	sa, sb = S.suporte(tri, mm, v), S.suporte(tri, mm, v, extra=ex)
	assert sa.shape == sb.shape and not np.array_equal(sa, sb)
	pr = _switch(proj[0], True)
	cal = pr.profile.calibration.setdefault("desenho", {})
	cal.update(sem_sombra=True, corte_mm=[1.0, -1.0])
	cal.pop("corte_extra_mm", None)
	t0 = S.draw_token(pr)
	assert S.corte_extra(pr) == ()
	cal["corte_extra_mm"] = [[0.4, -0.9]]
	assert S.corte_extra(pr) == ((0.4, -0.9),)
	assert S.draw_token(pr) != t0 and S.draw_token(pr)[:len(t0)] == t0
	cal.pop("corte_mm")
	assert S.corte_extra(pr) == ()                              # sem o 1.º não há 2.º


def _peca_com_preto(L_face=85.0, textura=False):
	"""Um quadrado claro com um bloco quase preto de 0,8 mm colado por dentro à borda de baixo (o que o corte traçado
	deixa num pescoço virado para a sombra): ``(rgb, face, bloco)``."""
	H = W = 300
	lab = np.zeros((H, W, 3), np.float32) + np.array([L_face, -5.0, -20.0], np.float32)
	if textura:
		rng = np.random.default_rng(1)
		lab[cv2.dilate((rng.random((H, W)) < 0.02).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] = (12.0, 0.0, 0.0)
	face = np.zeros((H, W), bool)
	face[30:270, 30:270] = True
	bloco = np.zeros((H, W), bool)
	bloco[270 - int(round(0.8 / MMPP)):270, 100:200] = True
	lab[bloco] = (8.0, -3.0, 3.0)
	rgb = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), 0, 1) * 255).round().astype(np.uint8)
	return rgb, face, bloco


def test_corte_cor_tira_o_preto_que_o_corte_tracado_deixa():
	"""2026-12-14: numa peça clara e lisa o bloco quase preto colado à borda virada para a sombra sai (nunca pintado:
	sai da face), a borda nova vem marcada como vista e o resto da face fica inteiro; só na zona dada."""
	rgb, face, bloco = _peca_com_preto()
	f2, edge = S.corte_cor(rgb, face, MMPP)
	assert not (f2 & ~face).any()                                # nunca acrescenta
	assert (f2 & bloco).sum() < 0.05 * bloco.sum()               # o preto saiu
	assert (face & ~f2 & ~bloco).sum() < 0.6 * bloco.sum()       # e pouco mais do que ele (a transição fina)
	assert edge is not None and edge.any() and not (edge & ~f2).any()
	zona = np.zeros(face.shape, bool)
	zona[:, :150] = True
	f3, _ = S.corte_cor(rgb, face, MMPP, zona)
	assert not (face & ~f3 & ~zona).any()                        # fora da zona nada é cortado
	assert (f3 & bloco & zona).sum() < 0.1 * (bloco & zona).sum()


def test_corte_cor_nao_corta_pecas_escuras_nem_com_impressao_escura():
	"""A cor não distingue a sombra da impressão escura: uma peça escura, ou clara com preto no interior (relva,
	rocha), fica com o corte traçado."""
	for kw in ({"L_face": 30.0}, {"textura": True}):
		rgb, face, _ = _peca_com_preto(**kw)
		f2, edge = S.corte_cor(rgb, face, MMPP)
		assert edge is None and np.array_equal(f2, face), kw


def test_cor_aceite_so_um_desenho_que_tira_uma_faixa_fina():
	a = np.zeros((200, 200), bool)
	a[40:160, 40:160] = True
	b = a.copy()
	b[150:160, 60:120] = False                                   # 0,85 mm tirados à borda: aceite
	assert S.cor_aceite(a, b, MMPP)
	c = a.copy()
	c[120:160, 60:120] = False                                   # 3,4 mm para dentro: recusado
	assert not S.cor_aceite(a, c, MMPP)
	d = a.copy()
	d[160:170, 60:120] = True                                    # 0,85 mm para fora: recusado
	assert not S.cor_aceite(a, d, MMPP)


def test_corte_cor_entra_na_chave_do_desenho_e_sem_ele_fica_como_antes(proj):
	pr, placed, *_ = proj
	pr2 = _switch(pr, True)
	fp = pr2.p(pr2.meta.get("puzzle", "puzzle.json"))
	with open(fp, "rb") as f:
		raw = f.read()
	with open(fp, "wb") as f:
		f.write(raw.replace(b'"sem_sombra": true', b'"sem_sombra": true, "corte_mm": [1.0, -1.0]'))
	from src.projeto.state import Project
	pr3 = Project.open(pr2.path)
	assert S.corte_cor_modo(pr3) is None
	antes = render.draw_params(pr3)
	rd0 = render.piece_ready(pr3, placed)
	with open(fp, "wb") as f:
		f.write(raw.replace(b'"sem_sombra": true', b'"sem_sombra": true, "corte_mm": [1.0, -1.0], "corte_cor": "formas"'))
	pr4 = Project.open(pr2.path)
	assert S.corte_cor_modo(pr4) == "formas"
	assert render.draw_params(pr4) == antes + ("cor", "formas", S.COR_VERSION)
	rd1 = render.piece_ready(pr4, placed)
	a0, a1 = rd0[0][..., 3] > 127, rd1[0][..., 3] > 127
	assert S.cor_aceite(a0, a1, rd0[3])                          # com o corte pela cor o desenho nunca cresce
