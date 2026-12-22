"""Ronda 2026-12-01 «rotação e recorte»: figuras de prova (``docs/diagnostico/ceu/d1201t/rotacao/``).

``<P>_scan.jpg``: recorte do scan (3x, reduzido a 2x) com o contorno do índice (amarelo), o contorno de ``shape`` (magenta),
os cantos (vermelho) e o tipo/corda de cada lado. ``<P>_borda.jpg``: contorno do índice (magenta) contra a borda da face
da peça (vermelho; o critério de ``d1201r_sombra.py``). Só leitura numa cópia.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201r_figuras.py <cópia> <pasta> P0955 P1135
"""
import json
import os
import sys

import cv2
import numpy as np

from src.projeto.state import Project
from tools.diagnostico.ceu import d1201r_sombra as M


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	out = argv[1]
	os.makedirs(out, exist_ok=True)
	for pid in argv[2:]:
		p = pr.piece(pid)
		sc = json.load(open(pr.p("scans", p.scan_id + ".json"), encoding="utf-8"))
		im = cv2.imread(sc["file"], cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
		lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
		mmpp = 25.4 / sc["dpi"]
		cp = np.asarray(pr.contour_px(pid), float).reshape(-1, 2)
		sh = pr.shape(pid)
		x0, y0 = np.maximum(cp.min(0).astype(int) - 40, 0)
		x1, y1 = cp.max(0).astype(int) + 40
		k = 3
		base = cv2.resize(im[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)

		def P(a):
			return ((np.asarray(a, float) - [x0, y0]) * k).astype(np.int32)
		# 1. contorno, cantos, lados
		big = base.copy()
		cv2.polylines(big, [P(cp)], True, (0, 255, 255), 1, cv2.LINE_AA)
		c = np.asarray(sh.c) / mmpp
		off = cp.mean(0) - c.mean(0)
		c = c + off
		cv2.polylines(big, [P(c)], True, (255, 0, 255), 1, cv2.LINE_AA)
		ctr = c.mean(0)
		for j, s in enumerate(sh.sides):
			p0 = np.asarray(s.p0_mm) / mmpp + off
			p1 = np.asarray(s.p1_mm) / mmpp + off
			cv2.circle(big, tuple(int(v) for v in P(p0)), 7, (0, 0, 255), -1)
			m = ctr + ((p0 + p1) / 2 - ctr) * 0.55
			t = f"{j}{s.kind} {s.chord_mm:.2f}"
			for col, th in (((255, 255, 255), 3), ((0, 0, 0), 1)):
				cv2.putText(big, t, tuple(int(v) for v in P(m) - [40, 0]), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, th)
		# 2. borda da face
		n = M.normals(cp)
		mask = np.zeros(lab.shape[:2], np.uint8)
		cv2.fillPoly(mask, [cp.astype(np.int32)], 1)
		inner = cv2.erode(mask, np.ones((int(2 / mmpp) * 2 + 1,) * 2, np.uint8))
		ref = np.median(lab[inner > 0], 0)
		ts = np.arange(-M.IN_MM, M.OUT_MM + 1e-9, M.STEP_MM) / mmpp
		X = (cp[:, None, 0] + n[:, None, 0] * ts[None]).astype(np.float32)
		Y = (cp[:, None, 1] + n[:, None, 1] * ts[None]).astype(np.float32)
		de = np.linalg.norm(cv2.remap(lab, X, Y, cv2.INTER_LINEAR) - ref, axis=-1)
		fb = np.where(de > M.DE_PECA, np.arange(len(ts))[None], len(ts)).min(1)
		e = cp + n * ts[np.maximum(fb - 1, 0)][:, None]
		bd = base.copy()
		cv2.polylines(bd, [P(cp)], True, (255, 0, 255), 1, cv2.LINE_AA)
		cv2.polylines(bd, [P(e)], True, (0, 0, 255), 1, cv2.LINE_AA)
		for name, img in (("scan", big), ("borda", bd)):
			img = cv2.resize(img, None, fx=0.66, fy=0.66, interpolation=cv2.INTER_AREA)
			cv2.imwrite(os.path.join(out, f"{pid}_{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__":
	sys.exit(main())
