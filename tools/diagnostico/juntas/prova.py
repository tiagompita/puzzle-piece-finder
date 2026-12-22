"""Imagens de prova da ronda 2026-12-02 C2 (juntas pretas). Numa CÓPIA do projeto.

* ``zonas.jpg``: a 300 dpi, uma zona da secção do topo do céu (legado) e uma zona de peças postas pelo «Encaixa», em cima
  como a GUI desenha hoje e em baixo com a translação corrigida pela sombra (simulação, ``juntas.corrected``).
* ``k012.jpg``: juntas do céu entre peças soltas, as 3 de maior fração de preto de cada k (0, 1, 2), 4 × 2,6 mm à volta da
  aresta, hoje | corrigida.

uso (raiz do worktree, PYTHONPATH=.): python tools/diagnostico/juntas/prova.py <cópia> <dados.json> <render.json> <pasta>
"""
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import juntas as J  # noqa: E402

from src.desenho import render as R  # noqa: E402
from src.projeto.state import Project  # noqa: E402


def _label(img, txt):
	out = img.copy()
	cv2.rectangle(out, (0, 0), (min(out.shape[1], 12 + 11 * len(txt)), 26), (255, 255, 255), -1)
	cv2.putText(out, txt, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1, cv2.LINE_AA)
	return out


def main(argv=None):
	copia, dados, rend, pasta = (argv or sys.argv[1:])[:4]
	os.makedirs(pasta, exist_ok=True)
	pr = Project.open(copia)
	prof = pr.profile
	w, h = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	ppc = w * J.DPI / 25.4
	pl = R.load_placements(pr)["placements"] or {}
	plc = J.corrected(pl)
	cache = {}

	def ready(pid):
		if pid not in cache:
			cache[pid] = R.piece_ready(pr, pid)
		return cache[pid]

	def comp(reg, p):
		return R.compose_board(pr, ppc, region=reg, placements=p, ready=ready, layers=("art", "pieces"))

	zl, ze = (3, 3, 5, 6), (8, 9, 10, 12)
	a, b, c, d = comp(zl, pl), comp(ze, pl), comp(zl, plc), comp(ze, plc)
	hh, ww = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
	sep = np.full((hh, 16, 3), 255, np.uint8)
	top = np.hstack([_label(a[:hh, :ww], "legado (topo do ceu), hoje"), sep, _label(b[:hh, :ww], "Encaixa, hoje")])
	bot = np.hstack([_label(c[:hh, :ww], "legado, translacao corrigida"), sep, _label(d[:hh, :ww], "Encaixa, translacao corrigida")])
	img = np.vstack([top, np.full((16, top.shape[1], 3), 255, np.uint8), bot])
	img = cv2.resize(img, None, fx=0.75, fy=0.75, interpolation=cv2.INTER_AREA)
	cv2.imwrite(os.path.join(pasta, "zonas.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 88])

	dd = json.load(open(dados, encoding="utf-8"))
	med = {(m["a"], m["b"]): m for m in json.load(open(rend, encoding="utf-8"))["medidas"] if m["variante"] == "gui"}
	solto = {"encaixa", "gemea", "teste", "mao", "gt"}
	rows = []
	for k in (0, 1, 2):
		js = [s for s in dd["juntas"] if s["k"] == k and s["cells"][0][0] <= 14 and s["cells"][1][0] <= 14
			  and set(s["origem"]) <= solto and (s["a"], s["b"]) in med]
		js.sort(key=lambda s: -med[(s["a"], s["b"])]["preto"])
		pick = js[len(js) // 2 - 1:len(js) // 2 + 2] if js else []      # 3 juntas à volta da mediana
		tiles = []
		for s in pick:
			(la, ca), (lb, cb) = s["cells"]
			reg = (min(la, lb), min(ca, cb), max(la, lb), max(ca, cb))
			t1, t2 = comp(reg, pl), comp(reg, plc)
			if s["dir"] == "E":
				x = int(round(w * ppc / w))
				cut = (slice(int(0.1 * t1.shape[0]), int(0.9 * t1.shape[0])), slice(x - 60, x + 60))
				t1, t2 = t1[cut], t2[cut]
				t1, t2 = np.rot90(t1).copy(), np.rot90(t2).copy()
			else:
				y = int(round(h * ppc / w))
				cut = (slice(y - 60, y + 60), slice(int(0.1 * t1.shape[1]), int(0.9 * t1.shape[1])))
				t1, t2 = t1[cut], t2[cut]
			m = med[(s["a"], s["b"])]
			t1 = _label(cv2.resize(t1, (300, 120)), f"k={k} {s['a']}-{s['b']} preto {m['preto']:.2f}")
			t2 = _label(cv2.resize(t2, (300, 120)), "corrigida")
			tiles.append(np.hstack([t1, np.full((120, 6, 3), 255, np.uint8), t2]))
		if tiles:
			rows.append(np.vstack([np.vstack([t, np.full((6, t.shape[1], 3), 255, np.uint8)]) for t in tiles]))
	if rows:
		cv2.imwrite(os.path.join(pasta, "k012.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 90])
	print("ok", pasta)


if __name__ == "__main__":
	sys.exit(main())
