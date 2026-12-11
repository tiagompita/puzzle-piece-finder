"""O recorte de uma peça como vetor (2026-12-11, pedido do Tiago: «a peça real não é uma junção de quadradinhos»).

A partir de um contorno (píxeis): os 4 cantos de :func:`src.shape.analyse` ficam fixos; um lado liso (F) é a reta de canto
a canto; um lado com encaixe ou buraco (T/B) tem os «ombros» retos (a reta pelos primeiros e últimos ``OMBRO_FRAC`` do
lado, prolongada enquanto os pontos ficam a menos de ``OMBRO_TOL_MM`` dela) e a cabeça como uma curva suave (gaussiana
de ``CABECA_SIG_MM`` ao longo do arco). Medido contra as 37 arestas pintadas pelo Tiago: 0,148 mm da linha dele, o corte
traçado 0,144 (as arestas dele também são pintadas a pincel); os lados lisos ficam retos e os degraus de píxel saem
(``docs/decisoes.md`` 2026-12-11, ``tools/diagnostico/liso/vetor.py``).

Puro: nunca o índice nem o log. Usado no desenho do tabuleiro (``calibration.desenho.vetor``) e na linha do editor.
"""
from typing import Optional

import cv2
import numpy as np

__all__ = ["VETOR_VERSION", "OMBRO_FRAC", "OMBRO_TOL_MM", "CABECA_SIG_MM", "ligado", "draw_token", "poligono", "mascara"]

VETOR_VERSION = "vetor-1"
OMBRO_FRAC = 0.22
OMBRO_TOL_MM = 0.18
CABECA_SIG_MM = 0.30


def ligado(project) -> bool:
	"""``calibration.desenho.vetor`` do perfil (False quando ausente)."""
	cal = getattr(project.profile, "calibration", None) or {}
	return bool((cal.get("desenho") or {}).get("vetor", False))


def draw_token(project) -> tuple:
	return (VETOR_VERSION,) if ligado(project) else ()


def _gauss_aberto(x: np.ndarray, s: float) -> np.ndarray:
	if s <= 0 or len(x) < 5:
		return x
	r = int(3 * s) + 1
	k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
	k /= k.sum()
	xp = np.concatenate([np.repeat(x[:1], r, 0), x, np.repeat(x[-1:], r, 0)])
	return np.stack([np.convolve(xp[:, j], k, "valid") for j in range(x.shape[1])], 1)


def _reta(P: np.ndarray):
	m = P.mean(0)
	_, _, vt = np.linalg.svd(P - m)
	return m, vt[0]


def _corrida(P: np.ndarray, m, d, tol: float) -> int:
	n = (P - m) @ np.array([-d[1], d[0]])
	i = 0
	while i < len(P) and abs(n[i]) < tol:
		i += 1
	return i


def _lado(s: np.ndarray, tipo: str, passo: float) -> np.ndarray:
	if tipo == "F":
		t = np.linspace(0, 1, max(2, len(s)))[:, None]
		return s[0] + t * (s[-1] - s[0])
	L = len(s)
	if L < 8:
		return s
	a = max(3, int(OMBRO_FRAC * L))
	out = s.copy()
	m, d = _reta(s[:a])
	k0 = min(max(2, _corrida(s, m, d, OMBRO_TOL_MM)), L // 2)
	out[:k0] = m + np.outer((s[:k0] - m) @ d, d)
	m, d = _reta(s[-a:])
	k1 = min(max(2, _corrida(s[::-1], m, d, OMBRO_TOL_MM)), L // 2)
	out[L - k1:] = m + np.outer((s[L - k1:] - m) @ d, d)
	out[k0 - 1:L - k1 + 1] = _gauss_aberto(out[k0 - 1:L - k1 + 1], CABECA_SIG_MM / passo)
	out[0], out[-1] = s[0], s[-1]
	return out


def poligono(contorno_px, mm_per_px: float) -> Optional[np.ndarray]:
	"""O contorno em vetor (píxeis, denso, fechado), ou None quando :func:`src.shape.analyse` não encontra 4 cantos."""
	from src.shape import analyse
	c0 = np.asarray(contorno_px, float).reshape(-1, 2)
	if len(c0) < 20:
		return None
	sh = analyse(c0, mm_per_px)
	if not sh.ok or len(sh.corners) != 4:
		return None
	c, idx = sh.c, [int(i) for i in sh.corners]
	passo = float(np.mean(np.linalg.norm(np.diff(c, axis=0), axis=1)))
	partes = []
	for j in range(4):
		i0, i1 = idx[j], idx[(j + 1) % 4]
		seg = c[i0:i1 + 1] if i1 > i0 else np.vstack([c[i0:], c[:i1 + 1]])
		partes.append(_lado(seg, sh.sides[j].kind, passo)[:-1])
	v = np.vstack(partes) / float(mm_per_px)
	# um polígono que se cruza (forma estranha, cantos mal encontrados) não é um recorte: fica a linha normal
	from src.overrides import is_simple
	return v if is_simple(v, touch=False) else None


def mascara(alpha_bool: np.ndarray, mm_per_px: float, ss: int = 4) -> Optional[np.ndarray]:
	"""Alfa (uint8, anti-aliasing por ``ss`` × sobreamostragem) da peça em vetor a partir da sua máscara, ou None."""
	cs, _ = cv2.findContours(np.asarray(alpha_bool, np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
	v = poligono(c, mm_per_px)
	if v is None:
		return None
	H, W = alpha_bool.shape
	big = np.zeros((H * ss, W * ss), np.uint8)
	cv2.fillPoly(big, [np.round((v + 0.5) * ss - 0.5).astype(np.int32)], 255)
	return cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)
