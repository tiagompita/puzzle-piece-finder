"""Ronda 2026-12-01 «rotação e recorte»: nos 8 erros de rotação do leave-one-out (m = 1), em que lado DO SCAN fica o lado
da peça que a forma escolheu e o certo (a sombra do scanner fica nos lados S e O do scan, ``d1201r_sombra.py``).

Só leitura numa cópia. uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201r_lados.py <cópia>
[<amostras.json>]
"""
import json
import sys

import numpy as np

from src.encaixe import fit
from src.imagem.locate import body_center_mm
from src.projeto.state import Project


def scan_dir(sh, j):
	s = sh.sides[j]
	v = 0.5 * (np.asarray(s.p0_mm) + np.asarray(s.p1_mm)) - body_center_mm(sh)
	return ["E", "S", "W", "N"][int(round(np.degrees(np.arctan2(v[1], v[0])) / 90.0)) % 4]


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	amostras = argv[1] if len(argv) > 1 else "docs/diagnostico/ceu/d1201t/rot_amostras.json"
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	dc = {}
	sigma = fit.board_sigma(pr, cache, dc)["sigma"]
	rows = [r for r in json.load(open(amostras, encoding="utf-8")) if r["m"] == 1 and r["top1_certa"] and not r["rot_certa"]]
	for r in rows:
		X = r["X"]
		q = fit.hole_queries(pr, cells=[tuple(r["cell"])], exclude_piece=X, cache=cache, dcache=dc)[0]
		hs = [h for h in q.sides if h.piece_id == r["viz"][0]][0]
		h1 = fit.HoleQuery(cell=q.cell, sides=[hs], zone=q.zone, f_required=q.f_required)
		it = fit.pool_items(pr, pieces=[X], cache=cache)[0]
		per = fit.side_costs(hs, fit.pool_arrays([it]), calib)
		x = (sigma * fit.DIR_IDX[hs.direction]) % 4
		th = fit.placed_theta(pr, X)
		sh = pr.shape(X)
		out = []
		for rr in range(4):
			j = (x + rr) % 4
			if np.isfinite(per["cost"][0, j]):
				t = fit.theta_for(h1, it, rr, sigma)
				ok = abs((t - th + 180) % 360 - 180) < 45
				out.append(("certa" if ok else "errada", j, scan_dir(sh, j), round(float(per["rms"][0, j]), 2), round(float(per["cost"][0, j]), 3)))
		print(X, r["viz"][0], out)


if __name__ == "__main__":
	sys.exit(main())
