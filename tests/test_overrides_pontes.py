"""2026-12-11: ``overrides._bridges`` / ``index_contour_from(shadow_v_mm=)``: o índice de um contorno manual que atravessa
um buraco (papel que a derivação do editor juntou: P0074, P0388 liam um lado liso numa peça do meio) perde essa ponte;
a aresta pintada e a sombra dela (a aresta deslocada por −v) ficam."""
import numpy as np
import cv2

from src.desenho import overrides as OV

MM = 25.4 / 300


def _poly(m):
	cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	return max(cs, key=cv2.contourArea)[:, 0, :].astype(float).tolist()


def test_ponte_sobre_o_buraco_sai_e_a_aresta_fica():
	H = W = 320
	aresta = np.zeros((H, W), np.uint8)
	aresta[60:260, 60:260] = 1
	aresta[60:120, 142:178] = 0                         # o buraco (blank) em cima, 3 mm de largura
	indice = aresta.copy()
	sh = cv2.warpAffine(aresta, np.float32([[1, 0, -1.0 / MM], [0, 1, 1.0 / MM]]), (W, H), flags=cv2.INTER_NEAREST)
	indice |= sh                                          # a sombra (halo) que o índice leva
	ponte = indice.copy()
	ponte[60:95, 142:178] = 1                             # a derivação fechou a boca do buraco (≈ 9 mm²)
	ov = {"contour_px": _poly(ponte), "aresta_px": _poly(aresta)}
	sem, info0 = OV.index_contour_from(ov, None, MM)
	assert info0["pontes_mm2"] == 0.0
	com, info = OV.index_contour_from(ov, None, MM, (1.0, -1.0))
	assert info["pontes_mm2"] > 3.0, info
	m = np.zeros((H, W), np.uint8)
	cv2.fillPoly(m, [np.round(np.asarray(com)).astype(np.int32)], 1)
	assert m[70, 160] == 0                                # a boca do buraco voltou a ser fundo
	assert (aresta.astype(bool) & ~m.astype(bool)).sum() <= 0.002 * aresta.sum()   # a aresta fica inteira
	# um índice sem ponte não muda (o mesmo objeto)
	ov2 = {"contour_px": _poly(indice), "aresta_px": _poly(aresta)}
	r, i2 = OV.index_contour_from(ov2, None, MM, (1.0, -1.0))
	assert i2["pontes_mm2"] == 0.0
