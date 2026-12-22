"""Ronda «sombra», F0: «antes» nas verdades nunca usadas para afinar — gémeas colocadas por pose (C2), mordida das
escuras (C3), E-sym (C4) e quadrados 2×2 — com o contorno de hoje (erosão 0,60) e com o do índice (referência).

uso: python -m tools.diagnostico.sombra.f0_verdades <cópia>   (grava docs/diagnostico/sombra/f0_verdades.json)
"""
import json
import os
import sys
import time

import numpy as np

from src.encaixe import fit
from src.projeto.state import Project
from tools.diagnostico.sombra import comum as C
from tools.diagnostico.sombra import gemeas as G
from tools.diagnostico.sombra import loo as LOO
from tools.diagnostico.sombra import modelo as MOD
from tools.verify import regressao as RG


def quadrados(pr, lados):
	man = json.load(open(os.path.join(C.ROOT, "tests", "golden", "manifesto.json"), encoding="utf-8"))
	cache = fit._Cache(pr, fit.calibration(pr))
	cache.eroded = lados
	r = RG.quadrados(pr, man, cache)
	return {k: r[k] for k in ("ligacoes_ok", "ligacoes", "quadrados_ok", "quadrados", "falhas")}


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	F = MOD.carregar()
	L = {pid: d["L_med"] for fo in F.values() for pid, d in fo["pecas"].items()}
	pares = G.pares_gemeos(pr)

	def hoje(pid):
		sh = pr.shape(pid)
		return G.contorno_hoje(sh.c) if sh is not None and sh.ok else None

	def indice(pid):
		sh = pr.shape(pid)
		return np.asarray(sh.c, float) if sh is not None and sh.ok else None
	c2 = {"hoje": G.resumo_c2(G.c2(pr, pares, hoje, L)), "indice": G.resumo_c2(G.c2(pr, pares, indice, L))}
	c3 = G.c3(pr, pares, hoje, L)
	seg = G.esym_segmentar()
	c4 = {"indice": G.c4(seg, lambda p, n: np.asarray(p["c_mm"], float)), "hoje": G.c4(seg, lambda p, n: G.contorno_hoje(p["c_mm"]))}
	q = quadrados(pr, LOO.Lados(pr))
	out = {"n_pares_gemeos": len(pares), "C2": c2,
		   "C3": {"n": len(c3), "p95_missing_depth_mm": (round(float(np.percentile([r["missing_depth_mm"] for r in c3], 95)), 4) if c3 else None),
				  "mediana": (round(float(np.median([r["missing_depth_mm"] for r in c3])), 4) if c3 else None)},
		   "C4": c4, "quadrados": q, "segundos": round(time.time() - t0, 1)}
	C.guardar_json(os.path.join(C.OUT_DOCS, "f0_verdades.json"), out)
	print(json.dumps(out, ensure_ascii=False, indent=1)[:5000])


if __name__ == "__main__":
	sys.exit(main())
