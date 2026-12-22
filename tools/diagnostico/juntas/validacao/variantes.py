"""Ronda 2026-12-03 «juntas-validacao»: as três versões do desenho de uma peça, num sítio só.

* ``ready_hoje``: ``render.piece_ready(face=False)``, o desenho de hoje;
* ``ready_A`` (recorte): ``render.piece_ready(face=True)`` (face-2 de ``src/desenho/face.py``, tal como está); o
  ``compose_board`` coloca-a com ``render.draw_pose`` (7.º campo do tuplo);
* ``ready_B`` (pintar): o tuplo de hoje com a silhueta, a pose e ``s = None`` intactos; só o RGB dos píxeis
  ``alfa > 0 ∧ ¬face`` muda para a cor da face: ``_fill_transparent(alfa ∧ face, BAND_MM / mmpp)`` (o mesmo do bleed da
  face, ``render.py`` ``piece_ready``), depois um desfoque gaussiano de σ = ``SIGMA_B_MM`` só dentro dessa faixa, e o
  ``ext`` refeito com ``_bleed_rgba`` (o alfa do ``ext`` fica o de hoje). Peças com aresta pintada (contorno manual) e
  peças sem face: iguais a hoje.

Fixado antes de gerar imagens (``privado/prompts/2026-12-03-juntas-validacao.md``); nada disto entra em ``src/``.

Também aqui: ``classe(L, a)`` (verde / clara / escura, a regra da amostra, calculável para ligar por tipo um dia) e
``compose(pr, reg, versao, cache, escala)`` (o padrão de ``face_prova.compose``).
"""
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)
from src.desenho import face as F  # noqa: E402
from src.desenho import render as R  # noqa: E402

__all__ = ["SIGMA_B_MM", "A_VERDE", "L_CLARA", "DPI", "ESCALA", "classe", "ready_hoje", "ready_A", "ready_B",
		   "ready_of", "compose", "face_lines", "region3"]

SIGMA_B_MM = 0.15       # desfoque da faixa pintada em B (fixado antes, sem afinação)
A_VERDE = -6.0          # verde: a* da face erodida 2 mm ≤ isto
L_CLARA = F.FACE_L_CLARA  # clara: L* ≥ 75 (o ``light`` de src/desenho/face.py)
DPI = 300.0
ESCALA = 2.0            # composições a 300 dpi × 2


def classe(L: float, a: float) -> str:
	"""``clara`` (L* ≥ 75, o ``light`` de src/desenho/face.py), senão ``verde`` (a* ≤ −6), senão ``escura``; mediana Lab da face
	erodida 2 mm. O plano tinha a ordem verde -> clara; com ela 333 peças do céu (ciano claro, a* ≤ −6, L* 84–97) e metade
	das nuvens caíam em «verdes», contra o próprio plano («claras (inclui as nuvens)»). Ordem trocada antes de gerar
	imagens (privado/decisoes.md 2026-12-03)."""
	if L is not None and np.isfinite(L) and L >= L_CLARA:
		return "clara"
	if a is not None and np.isfinite(a) and a <= A_VERDE:
		return "verde"
	return "escura"


def ready_hoje(pr, pid):
	return R.piece_ready(pr, pid, face=False)


def ready_A(pr, pid):
	return R.piece_ready(pr, pid, face=True)


def _hoje_rb(pr, pid):
	"""``(rgba, rb, mmpp)`` do desenho de hoje: o recorte que se desenha e o que dá o ``ext`` (o código de
	``render.piece_ready`` sem a face, copiado para refazer o ``ext`` com as cores de B)."""
	rgba = R._clean_or_crop(pr, pid)
	if rgba is None:
		return None
	p = pr.piece(pid)
	mmpp = R._scan_mmpp(pr, p.scan_id)
	rb = rgba
	if R.BOARD_SHADOW and not R.has_aresta(pr, pid):
		sh, pk = R._display_masks(pr, pid, rgba)
		if (sh | pk).any():
			dropped = np.array(rgba, np.uint8, copy=True)
			dropped[..., 3][sh | pk] = 0
			rb = R._fill_transparent(dropped, R.BAND_MM / mmpp)
			rb[..., 3] = np.where(pk, 0, rgba[..., 3])
			rgba = dropped
	return rgba, rb, mmpp


def paint_band(rgba: np.ndarray, face: np.ndarray, mmpp: float, sigma_mm: float = SIGMA_B_MM) -> np.ndarray:
	"""Cópia de ``rgba`` em que os píxeis ``alfa > 0 ∧ ¬face`` recebem a cor da face (vizinho mais perto mais fundo do
	que ``BAND_MM``), desfocada com σ = ``sigma_mm`` e aplicada só nessa faixa. O alfa não muda. Puro."""
	vis = rgba[..., 3] > 0
	band = vis & ~face
	out = np.array(rgba, np.uint8, copy=True)
	if not band.any() or not (vis & face).any():
		return out
	fa = np.array(rgba, np.uint8, copy=True)
	fa[..., 3] = np.where(face, fa[..., 3], 0).astype(np.uint8)
	fill = R._fill_transparent(fa, R.BAND_MM / mmpp)[..., :3].astype(np.float32)
	s = float(sigma_mm) / float(mmpp)
	blur = cv2.GaussianBlur(fill, (0, 0), sigmaX=s, sigmaY=s, borderType=cv2.BORDER_REPLICATE)
	out[..., :3][band] = np.clip(blur[band] + 0.5, 0, 255).astype(np.uint8)
	return out


def ready_B(pr, pid):
	"""O tuplo de hoje com o RGB da faixa ``alfa ∧ ¬face`` pintado com a cor da face (``paint_band``); a silhueta (alfa
	do recorte e do ``ext``), a pose e ``s`` ficam iguais aos de hoje."""
	hoje = ready_hoje(pr, pid)
	if hoje is None or R.has_aresta(pr, pid):
		return hoje
	e = F.piece_face(pr, pid)
	m = F.face_mask(e, hoje[0].shape[:2]) if e is not None else None
	if m is None:
		return hoje
	got = _hoje_rb(pr, pid)
	if got is None:
		return hoje
	rgba, rb, mmpp = got
	assert np.array_equal(rgba, hoje[0]), pid
	rgbaB = paint_band(rgba, m, mmpp)
	# o ext: a mesma extensão de hoje (alfa de rb), a cor de B; onde rb tem alfa e o recorte não (a orla de sombra que o
	# desenho deita fora), a cor funda de B, como hoje
	rbB = R._fill_transparent(rgbaB, R.BAND_MM / mmpp)
	rbB[..., 3] = rb[..., 3]
	ext, pad = None, 0
	if hoje[1] is not None:
		ext, pad = R._bleed_rgba(rbB, hoje[2], R.BAND_MM / mmpp)
		assert np.array_equal(ext[..., 3], hoje[1][..., 3]), pid
	return (rgbaB, ext, pad) + tuple(hoje[3:])


_FN = {"hoje": ready_hoje, "A": ready_A, "B": ready_B}


def ready_of(pr, versao: str, cache: dict):
	fn = _FN[versao]

	def ready(pid):
		k = (pid, versao)
		if k not in cache:
			cache[k] = fn(pr, pid)
		return cache[k]
	return ready


def _frame(pr, escala):
	w = float(pr.profile.cell_mm["w"])
	return w * DPI / 25.4 * float(escala)


def region3(pr, cell):
	"""A janela 3 × 3 à volta da célula (cortada à grelha)."""
	l, c = cell
	return (max(1, l - 1), max(1, c - 1), min(pr.profile.rows, l + 1), min(pr.profile.cols, c + 1))


def compose(pr, reg, versao: str, cache: dict, escala: float = ESCALA):
	"""``compose_board(region=reg, layers=("art","pieces"), ready=…)`` da versão (BGR uint8)."""
	return R.compose_board(pr, _frame(pr, escala), region=reg, layers=("art", "pieces"), ready=ready_of(pr, versao, cache))


def face_lines(pr, reg, img: np.ndarray, cache: dict, escala: float = ESCALA, color=(255, 255, 0)) -> np.ndarray:
	"""``img`` (a composição A) com a linha da face de cada peça desenhada (fio de 1 px, BGR ``color`` = ciano), pela
	mesma transformação com que o ``compose_board`` desenha a peça em A (``render._job_geom``, passagem ``pieces``)."""
	prof = pr.profile
	reg2, ppm, ox, oy, W, H = R._frame(prof, _frame(pr, escala), reg)
	placements = R.load_placements(pr)["placements"] or {}
	jobs = R._piece_jobs(pr, reg2, placements, None, ready_of(pr, "A", cache), True, True, R.BOARD_SHADOW, R.BLEED_MM)
	out = img.copy()
	for pid, pl, rd in jobs:
		e = F.piece_face(pr, pid)
		poly = None if e is None else e.get("poly")
		if poly is None or len(poly) < 3:
			continue
		g = R._job_geom(prof, pl, rd, "pieces", ppm, ox, oy, W, H)
		if g is None:
			continue
		A = g[2]
		P = np.asarray(poly, float).reshape(-1, 2)                # índice de píxel do recorte (o de fillPoly)
		Q = P @ A[:, :2].T + A[:, 2]                              # A: índice do recorte -> índice da saída
		cv2.polylines(out, [np.round(Q * 4).astype(np.int32)], True, color, 1, cv2.LINE_AA, shift=2)
	return out
