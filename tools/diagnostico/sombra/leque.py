"""O segundo deslocamento da sombra («mais para baixo do que para o lado», 2026-12-11) contra as arestas pintadas pelo
Tiago: distância média (mm) da fronteira do corte, e do vetor desenhado por cima dele, à linha dele, com e sem o
deslocamento a mais. Só peças com aresta e contorno automático guardado (P0395 fora: linha real).

uso (raiz do repo): python -m tools.diagnostico.sombra.leque <cópia do projeto> [vx vy]
"""
import sys

import cv2
import numpy as np

from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB, vetor as VT


def fill(poly, shape, off):
	m = np.zeros(shape, np.uint8)
	cv2.fillPoly(m, [np.round(np.asarray(poly, float).reshape(-1, 2) - off).astype(np.int32)], 1)
	return m > 0


def bdist(a, b, mm):
	k = np.ones((3, 3), np.uint8)
	ea = a ^ cv2.erode(a.astype(np.uint8), k).astype(bool)
	eb = b ^ cv2.erode(b.astype(np.uint8), k).astype(bool)
	return (cv2.distanceTransform((~eb).astype(np.uint8), cv2.DIST_L2, 5) * mm)[ea]


def main():
	pr = Project.open(sys.argv[1])
	extra = [(float(sys.argv[2]), float(sys.argv[3]))] if len(sys.argv) > 3 else list(SB.corte_extra(pr)) or [(0.4, -0.9)]
	v = SB.corte_mm(pr) or (1.0, -1.0)
	lat = {k: o for k, o in OV.latest_overrides(pr).items() if o.get("metodo") != OV.REPOSICAO and o.get("aresta_px")
		   and o.get("auto_contour_px") and k != "P0395"}
	out = {"corte": [], "corte+": [], "vetor": [], "vetor+": []}
	for pid, o in sorted(lat.items()):
		mm = R._scan_mmpp(pr, pr.piece(pid).scan_id)
		auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
		off = np.floor(auto.min(0)).astype(int) - 40
		sh = tuple((np.ceil(auto.max(0)).astype(int) + 40 - off)[::-1])
		idx, gt = fill(auto, sh, off), fill(o["aresta_px"], sh, off)
		for nome, ex in (("", ()), ("+", extra)):
			f = SB.face_by_shift(idx, mm, v, ex)
			out["corte" + nome].append(float(bdist(f, gt, mm).mean()))
			vm = VT.mascara(f, mm, suporte=SB.suporte(idx, mm, v, extra=ex))
			out["vetor" + nome].append(float(bdist((vm > 127) if vm is not None else f, gt, mm).mean()))
	print("v", v, "extra", extra, "n", len(lat))
	for a in ("corte", "vetor"):
		x, y = np.array(out[a]), np.array(out[a + "+"])
		print(f"{a}: {x.mean():.3f} -> {y.mean():.3f} mm; melhor em {int((y < x - 0.003).sum())}, pior em {int((y > x + 0.003).sum())}")


if __name__ == "__main__":
	main()
