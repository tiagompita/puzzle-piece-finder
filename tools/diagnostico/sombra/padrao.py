"""Padrão da sombra do scanner (2026-12-11, hipótese do Tiago: «a sombra fica sempre em baixo»).

Para cada peça clara de cada folha: o vetor v (mm, x para a direita, y para baixo) que melhor explica a faixa escura
dentro da silhueta como «a peça deslocada» (a face = silhueta E silhueta movida por v, `sombra.face_by_shift`), medido
SÓ pela imagem (píxeis escuros junto à borda), e a largura média da faixa escura por direção da normal (8 setores).
Grava um JSON com uma linha por peça: folha, centro na folha (mm), L* interior, v, larguras.

uso (raiz do repo): python -m tools.diagnostico.sombra.padrao <cópia do projeto> <saida.json>
"""
import json
import sys

import cv2
import numpy as np

from src.projeto.state import Project
from src.desenho import render as R, overrides as OV

DARK_FRAC = 0.60      # escuro = L* abaixo desta fração do L* interior
BAND_MM = 2.5         # só se olha até esta profundidade
GREEN_DA = 12.0       # papel sombreado: a* abaixo do interior por pelo menos isto
LIGHT_MIN = 60.0      # peças claras (a faixa vê-se pelo brilho)
FLAGS = ("contacto", "touches_strip", "touches_frame", "manual_override", "is_cluster", "suspeita_recorte")


def medir(rgba, sil, mmpp):
	a = np.pad(sil.astype(np.uint8), 1)
	d = cv2.distanceTransform(a, cv2.DIST_L2, 5)[1:-1, 1:-1] * mmpp
	lab = cv2.cvtColor(np.ascontiguousarray(rgba[..., :3]).astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
	L = lab[..., 0]
	deep = d > BAND_MM
	if deep.sum() < 200:
		return None
	Lint = float(np.median(L[deep]))
	out = {"Lint": Lint, "a_int": float(np.median(lab[..., 1][deep])), "b_int": float(np.median(lab[..., 2][deep]))}
	# sombra = escuro OU papel sombreado (mais verde do que o interior da peça): «preto misturado com a cor da folha»
	dark = sil & (d <= BAND_MM) & ((L < DARK_FRAC * Lint) | ((lab[..., 1] < out["a_int"] - GREEN_DA) & (L < 0.9 * Lint)))
	out["n_black"] = int((sil & (d <= BAND_MM) & (L < DARK_FRAC * Lint)).sum())
	# larguras por setor da normal para fora (0 = E, 90 = S, 180 = O, 270 = N; y da imagem para baixo)
	gy, gx = np.gradient(cv2.GaussianBlur(d.astype(np.float32), (0, 0), 3))
	ang = np.degrees(np.arctan2(-gy, -gx)) % 360.0
	edge = sil & (d <= 1.5 * mmpp)
	w = []
	for k in range(8):
		lo = (k * 45.0 - 22.5) % 360.0
		s = ((ang - lo) % 360.0) < 45.0
		n_edge = int((edge & s).sum())
		w.append(float((dark & s).sum()) * mmpp / n_edge * 1.5 if n_edge > 20 else None)   # área / comprimento
	out["w8"] = w
	out["Ldark"] = float(np.median(L[dark])) if dark.sum() > 20 else None
	# o v que melhor cobre o escuro: ganho = escuro tirado − não escuro tirado
	best = None
	H, W = sil.shape
	su = sil.astype(np.uint8)
	rng = np.arange(-6, 25)
	for dx in rng:
		for dy in -rng:
			M = np.float32([[1, 0, dx], [0, 1, dy]])
			mv = cv2.warpAffine(su, M, (W, H), flags=cv2.INTER_NEAREST) > 0
			B = sil & ~mv
			g = int((B & dark).sum()) - int((B & ~dark).sum())
			if best is None or g > best[0]:
				best = (g, int(dx), int(dy))
	out["v_mm"] = [best[1] * mmpp, best[2] * mmpp]
	out["ganho"] = best[0]
	out["n_dark"] = int(dark.sum())
	return out


def main():
	pr = Project.open(sys.argv[1])
	man = set(OV.latest_overrides(pr))
	rows = []
	for sid, sc in sorted(pr.model.scans.items()):
		mmpp = R._scan_mmpp(pr, sid)
		for p in pr.model.pieces.values():
			if p.scan_id != sid or p.id in man or any((p.flags or {}).get(f) for f in FLAGS):
				continue
			cnt = pr.contour_px(p.id)
			rgba = pr.crop_rgba(p.id)
			if cnt is None or rgba is None:
				continue
			sil = np.zeros(rgba.shape[:2], np.uint8)
			c = np.asarray(cnt, float).reshape(-1, 2) - np.asarray(p.bbox[:2], float)
			cv2.fillPoly(sil, [np.round(c).astype(np.int32)], 1)
			m = medir(rgba, sil > 0, mmpp)
			if m is None:
				continue
			cx, cy = np.asarray(cnt, float).reshape(-1, 2).mean(0) * mmpp
			m.update(pid=p.id, scan=sid, file=sc.get("file"), kind=sc.get("kind"), lote=p.lote, x_mm=float(cx), y_mm=float(cy),
					 celula=list(p.celula) if p.celula else None)
			rows.append(m)
		print(sid, len(rows), flush=True)
	json.dump(rows, open(sys.argv[2], "w"), indent=0)


if __name__ == "__main__":
	main()
