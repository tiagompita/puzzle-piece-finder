"""Ronda 2026-12-01 «rotação e recorte», 2c: protótipo da erosão do molde dependente da direção no scan (NÃO ligada).

O contorno do índice inclui a sombra nos lados do scan virados a S e O (``d1201r_sombra.py``: peças claras, mediana do
desvio contorno − face N 0,10 / E 0,15 / S 1,25 / O 1,02 mm). O molde erode 0,60 mm em todas as direções: come a face
nos lados N/E e deixa sombra nos S/O. Aqui a erosão de cada ponto do contorno é ``A0 + AY·n_y + AX·n_x`` (normal para fora
no referencial do scan, y para baixo), ajustada às quatro medianas, e corre-se o leave-one-out de ``d1201t_rot.py``
(céu, m = 1 e m = 2) com a erosão isotrópica e com esta: 1.ª certa, rotação errada, ambíguas.

Só leitura numa cópia (as chaves dos lados mudam com ``FIT_VERSION``: a cache de lados da cópia ganha entradas novas).
uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201r_aniso.py <cópia> <saída.json>
"""
import json
import sys
import time

import numpy as np

from src.encaixe import fit
from src.leitura.shape import analyse, corner_dist
from src.projeto.state import Project
from tools.diagnostico.ceu import d1201t_rot as R

MED = {"N": 0.10, "E": 0.15, "S": 1.25, "W": 1.02}
A0 = sum(MED.values()) / 4.0
AY = (MED["S"] - MED["N"]) / 2.0
AX = (MED["E"] - MED["W"]) / 2.0


def eroded_sides_aniso(shape, d_mm):
	"""Como :func:`src.encaixe.fit.eroded_sides`, com a erosão por ponto ``A0 + AY·n_y + AX·n_x`` (ignora ``d_mm``)."""
	c = np.asarray(shape.c, float)
	cs = fit._smooth_closed(c, fit.ERODE_SMOOTH_SIGMA)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
	nrm = np.stack([t[:, 1], -t[:, 0]], 1)
	if np.mean(np.sum((c - c.mean(0)) * nrm, 1)) > 0:
		nrm = -nrm                                   # nrm passa a apontar para dentro
	out = -nrm
	d = np.clip(A0 + AY * out[:, 1] + AX * out[:, 0], 0.0, None)
	cand = c + d[:, None] * nrm
	sh2 = analyse(cand, 1.0)
	if not sh2.ok:
		return None
	k = corner_dist(shape, sh2)[1]
	return [sh2.sides[(i + k) % 4] for i in range(4)]


def summary(rows):
	out = {}
	for m in (1, 2):
		S = [r for r in rows if r["m"] == m]
		T = [r for r in S if r["top1_certa"]]
		amb = [r for r in T if r["margem_rot"] is not None and r["margem_rot"] < fit.MROT_AMBIGUA]
		out[f"m={m}"] = {"amostras": len(S), "top1_certa": len(T), "rot_errada": sum(not r["rot_certa"] for r in T),
						 "rot_errada_fora_ambiguas": sum(not r["rot_certa"] for r in T if r not in amb), "ambiguas": len(amb),
						 "erros": sorted({r["X"] for r in T if not r["rot_certa"]})}
	return out


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	calib = fit.calibration(pr)
	t0 = time.time()
	iso, _ = R.loo(pr, calib, {})
	t1 = time.time()
	orig_v, orig_e = fit.FIT_VERSION, fit.eroded_sides
	fit.FIT_VERSION = str(orig_v) + "+aniso-proto"
	fit.eroded_sides = eroded_sides_aniso
	try:
		pr2 = Project.open(argv[0])
		ani, _ = R.loo(pr2, calib, {})
	finally:
		fit.FIT_VERSION, fit.eroded_sides = orig_v, orig_e
	p0955 = {"iso": [r for r in iso if r["X"] == "P0955" and r["m"] == 1],
			 "aniso": [r for r in ani if r["X"] == "P0955" and r["m"] == 1]}
	out = {"modelo": {"MED": MED, "A0": A0, "AY": AY, "AX": AX}, "isotropica_0_60": summary(iso), "anisotropica": summary(ani),
		   "P0955": p0955, "segundos": [round(t1 - t0, 1), round(time.time() - t1, 1)]}
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	print(json.dumps({k: v for k, v in out.items() if k != "P0955"}, ensure_ascii=False, indent=1))
	for k, v in p0955.items():
		for r in v:
			print(k, {x: r[x] for x in ("top1_certa", "rot_certa", "J_X", "J_alt", "margem_rot", "d1", "margem")})


if __name__ == "__main__":
	sys.exit(main())
