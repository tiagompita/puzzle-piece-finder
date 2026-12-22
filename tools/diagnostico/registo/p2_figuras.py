"""Ponto 2 da ronda 2026-12-03: figuras das peças postas à mão (contorno guardado, cantos, cordas por lado, e o recorte).

Só leitura. Para cada peça: o contorno do índice em mm com os 4 cantos e a corda de cada lado escrita no meio do lado
(vermelho = lado cuja corda difere > 2 mm da do lado oposto da vizinha nesse lugar, ver ``p2_mao.json``), ao lado do
recorte guardado (``crops/<id>.png``).

uso: python tools/diagnostico/registo/p2_figuras.py <cópia> <pasta de saída> P1029 P1013 ...
"""
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum  # noqa: E402,F401  (põe a raiz no sys.path)
from src.projeto.state import Project  # noqa: E402


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, outdir, pids = argv[0], argv[1], argv[2:]
	os.makedirs(outdir, exist_ok=True)
	pr = Project.open(copia)
	for pid in pids:
		sh = pr.shape(pid)
		c = np.asarray(sh.c, float)
		S = 20.0
		mn = c.min(0) - 3
		W, H = (np.ptp(c, 0) + 6) * S
		img = np.full((int(H) + 1, int(W) + 1, 3), 255, np.uint8)
		P = ((c - mn) * S).astype(np.int32)
		cv2.polylines(img, [P.reshape(-1, 1, 2)], True, (0, 0, 0), 2)
		idx = list(sh.corners)
		for k, i in enumerate(idx):
			cv2.circle(img, tuple(int(v) for v in P[i]), 7, (0, 160, 0), -1)
			j = idx[(k + 1) % len(idx)]
			mid = ((P[i] + P[j]) / 2).astype(int)
			cv2.line(img, tuple(int(v) for v in P[i]), tuple(int(v) for v in P[j]), (200, 200, 200), 1)
			s = sh.sides[k]
			cv2.putText(img, f"{k}:{s.kind} {s.chord_mm:.1f}", tuple(int(v) for v in mid), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
						(0, 0, 200), 2)
		crop = cv2.imread(os.path.join(copia, "crops", f"{pid}.png"), cv2.IMREAD_UNCHANGED)
		if crop is not None:
			if crop.shape[2] == 4:
				a = crop[:, :, 3:4].astype(float) / 255
				crop = (crop[:, :, :3] * a + 255 * (1 - a)).astype(np.uint8)
			h = img.shape[0]
			crop = cv2.resize(crop, (int(crop.shape[1] * h / crop.shape[0]), h))
			img = np.hstack([img, crop])
		cv2.imwrite(os.path.join(outdir, f"p2_{pid}.png"), img)
		print(pid, sh.cls, [round(s.chord_mm, 2) for s in sh.sides])


if __name__ == "__main__":
	main()
