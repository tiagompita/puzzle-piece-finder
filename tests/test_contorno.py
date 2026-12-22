"""2026-12-10: contorno fino e escuro à volta de cada peça no tabuleiro (:mod:`src.desenho.contorno`, opção B do Tiago).

Desligado = os mesmos bytes e a mesma chave de desenho de antes. Ligado: o contorno fica só dentro das peças (nunca na
arte), com o mesmo cinzento em todas; de longe é mais fino e ténue (B); um remendo dá os mesmos bytes que a composição
inteira; a chave do fit não muda.
"""
import re

import numpy as np
import pytest

from src.desenho import contorno as C
from src.desenho import render


@pytest.fixture
def proj(tmp_path):
	from test_query import _project
	pr, placed, tw, dec = _project(tmp_path)
	pr.place(tw, (3, 4))
	pr.save()
	from src.projeto.state import Project
	return Project.open(pr.path), placed, tw, dec


def _switch(pr, contorno):
	fp = pr.p(pr.meta.get("puzzle", "puzzle.json"))
	with open(fp, "rb") as f:
		raw = f.read()
	from src.projeto.profile import without_drawing
	raw = without_drawing(raw)
	if contorno:
		raw = re.sub(rb'("calibration"[ \t]*:[ \t]*\{)', rb'\1\n    "desenho": {"contorno": ' + contorno + rb'},', raw, count=1)
	with open(fp, "wb") as f:
		f.write(raw)
	from src.projeto.state import Project
	return Project.open(pr.path)


def test_apply_so_dentro_das_pecas_e_mais_fino_de_longe():
	owner = np.zeros((60, 80), np.int32)
	owner[10:50, 10:40] = 1
	owner[10:50, 40:70] = 2
	p = {"largura_mm": C.LARGURA_MM, "opacidade": C.OPACIDADE, "cinzento": C.CINZENTO, "ppc_cheio": C.PPC_CHEIO}
	perto = np.full((60, 80, 3), 200.0, np.float32)
	C.apply(perto, owner, p, ppm=10.0, cell_w_mm=18.5)                  # 185 px por célula: largura inteira
	longe = np.full((60, 80, 3), 200.0, np.float32)
	C.apply(longe, owner, p, ppm=40 / 18.5, cell_w_mm=18.5)            # 40 px por célula: mais fino e ténue
	assert (perto[owner == 0] == 200.0).all() and (longe[owner == 0] == 200.0).all()   # a arte nunca é tocada
	assert perto[30, 40, 0] < 120 and perto[30, 39, 0] < 120          # a junta entre as duas peças, dos dois lados
	assert perto[30, 25, 0] == 200.0                                  # o meio da peça fica
	escuro = lambda a: float((200.0 - a[..., 0]).sum())
	assert 0 < escuro(longe) < 0.25 * escuro(perto)
	assert np.allclose(perto[perto[..., 0] < 199][..., 0], perto[perto[..., 0] < 199][..., 1])   # cinzento: sem cor


def test_desligado_mesmos_bytes_e_chave(proj):
	pr, *_ = proj
	assert C.params(pr) is None and C.draw_token(pr) == ()
	a = render.compose_board(pr, 120, layers=("art", "pieces"))
	pr_off = _switch(pr, rb"false")
	assert render.compose_board(pr_off, 120, layers=("art", "pieces")).tobytes() == a.tobytes()


def test_ligado_desenha_remendo_igual_e_fit_igual(proj):
	pr, placed, tw, dec = proj
	from src.encaixe import fit
	sha = fit._profile_sha(pr)
	a = render.compose_board(pr, 150, layers=("art", "pieces"))
	pr2 = _switch(pr, rb"true")
	assert C.params(pr2)["largura_mm"] == C.LARGURA_MM
	assert render.draw_params(pr2)[-5:] == (C.CONTORNO_VERSION, C.LARGURA_MM, C.OPACIDADE, C.CINZENTO, C.PPC_CHEIO)
	assert fit._profile_sha(pr2) == sha
	b = render.compose_board(pr2, 150, layers=("art", "pieces"))
	assert b.shape == a.shape and (b != a).any()
	# um remendo depois de mover uma peça = a composição inteira, byte a byte
	pls = {pid: render.register_piece(pr2, pid, art=None, image=False) for pid in (placed, tw)}
	parts = render.compose_board(pr2, 150, layers=("art", "pieces"), placements=dict(pls), return_parts=True)
	e = dict(pls[tw]); e["dx_mm"] = e["dx_mm"] + 0.5; pls[tw] = e
	whole = render.compose_board(pr2, 150, layers=("art", "pieces"), placements=pls)
	pat = render.compose_patch(pr2, 150, None, base_art=parts["art"], old_img=parts["img"], old_boxes=parts["boxes"],
							   changed=[tw], placements=pls, max_frac=1.0)
	assert pat["modo"] == "remendo" and pat["img"].tobytes() == whole.tobytes()
	pr3 = _switch(pr2, rb'{"largura_mm": 0.5}')
	assert C.params(pr3)["largura_mm"] == 0.5 and C.params(pr3)["opacidade"] == C.OPACIDADE


def test_interruptor_do_servidor(proj):
	"""``/api/board.jpg?contorno=0``: o tabuleiro inteiro e o detalhe sem o contorno; com ``contorno=1`` (omissão) com ele."""
	pytest.importorskip("fastapi")
	from fastapi.testclient import TestClient
	from src.interface import server as SV
	import cv2
	pr, *_ = proj
	pr2 = _switch(pr, rb"true")
	gui = SV.Gui(pr2.path, prepare=False, use_image=False, log=None)
	cl = TestClient(SV.create_app(gui))
	dec = lambda r: cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR).astype(int)
	for q in ("ppc=60", "ppc=30", "ppc=150&region=1,1,4,6"):
		com, sem, omis = (dec(cl.get(f"/api/board.jpg?{q}{x}")) for x in ("&contorno=1", "&contorno=0", ""))
		assert np.abs(com - omis).max() == 0
		assert np.abs(com - sem).max() > (10 if q == "ppc=30" else 40), q   # o contorno escuro só num deles (ténue de longe)
	gui2 = SV.Gui(_switch(pr2, None).path, prepare=False, use_image=False, log=None)
	cl2 = TestClient(SV.create_app(gui2))
	assert cl2.get("/api/board.jpg?ppc=150&region=1,1,4,6&contorno=0").content == \
		cl2.get("/api/board.jpg?ppc=150&region=1,1,4,6&contorno=1").content   # perfil sem contorno: iguais


def test_liso_tira_o_serrilhado_e_guarda_a_forma():
	"""O contorno alisado de um quadrado serrilhado: o perímetro desce para perto do do quadrado e a área quase não muda."""
	import cv2
	rng = np.random.default_rng(1)
	H = W = 260
	a = np.zeros((H, W), np.uint8)
	a[30:230, 30:230] = 255
	for y in range(30, 230, 3):                                  # dentes de 1-2 px ao longo do lado esquerdo e do de baixo
		d = int(rng.integers(0, 3))
		a[y:y + 3, 30:30 + d] = 0
		a[227:230, y:y + 3] = 0 if d == 2 else 255
	rgba = np.dstack([np.full((H, W, 3), 120, np.uint8), a])
	per = lambda m: sum(cv2.arcLength(c, True) for c in cv2.findContours((m > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0])
	out = C.smooth_alpha(rgba, 25.4 / 300, C.LISO_MM, lambda x: x.copy())
	assert per(out[..., 3]) < per(a)
	assert abs(int((out[..., 3] > 127).sum()) - int((a > 127).sum())) < 0.01 * (a > 127).sum()
	assert (out[..., :3] == rgba[..., :3]).all()


def test_liso_desligado_e_ligado(proj):
	pr, *_ = proj
	assert C.liso_mm(pr) == 0.0 and C.draw_token(pr) == ()
	a = render.compose_board(pr, 150, layers=("art", "pieces"))
	pr2 = _switch(pr, rb'false, "liso": true')
	assert C.liso_mm(pr2) == C.LISO_MM and C.draw_token(pr2) == (C.LISO_VERSION, C.LISO_MM)
	b = render.compose_board(pr2, 150, layers=("art", "pieces"))
	assert b.shape == a.shape and (b != a).any()
	assert render.compose_board(_switch(pr2, rb"false"), 150, layers=("art", "pieces")).tobytes() == a.tobytes()
