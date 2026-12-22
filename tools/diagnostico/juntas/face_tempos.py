"""Ronda 2026-12-03 «juntas-desenho», C6: tempo da composição com a regra da face desligada / ligada, 10 pares alternados.

«Detalhe quente»: a região do céu (8,9)–(10,12) a 300 dpi com as peças já prontas (um ``ReadyCache`` por variante,
aquecido antes); «tabuleiro inteiro»: ppc 60, também com as peças prontas. Mediana ligado / desligado.

uso: python tools/diagnostico/juntas/face_tempos.py <cópia> <saída.json> [--n 10]
"""
import argparse
import json
import sys
import time

import numpy as np

from src.desenho import render as R
from src.projeto.state import Project


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("saida")
	ap.add_argument("--n", type=int, default=10)
	a = ap.parse_args(argv)
	pr = Project.open(a.copia)
	pl = R.load_placements(pr)["placements"]
	caches = {False: {}, True: {}}

	def ready(face):
		c = caches[face]

		def f(pid):
			if pid not in c:
				c[pid] = R.piece_ready(pr, pid, face=face)
			return c[pid]
		return f
	ppc300 = float(pr.profile.cell_mm["w"]) * 300 / 25.4
	casos = {"detalhe": (ppc300, (8, 9, 10, 12)), "tabuleiro": (60.0, None)}
	for face in (False, True):                       # aquecer
		for ppc, reg in casos.values():
			R.compose_board(pr, ppc, region=reg, layers=("art", "pieces"), placements=pl, ready=ready(face))
	t = {k: {False: [], True: []} for k in casos}
	for i in range(a.n):
		ordem = (False, True) if i % 2 == 0 else (True, False)
		for nome, (ppc, reg) in casos.items():
			for face in ordem:
				t0 = time.perf_counter()
				R.compose_board(pr, ppc, region=reg, layers=("art", "pieces"), placements=pl, ready=ready(face))
				t[nome][face].append(time.perf_counter() - t0)
	out = {}
	for nome in casos:
		d, l = np.median(t[nome][False]), np.median(t[nome][True])
		out[nome] = {"desligado_s": round(float(d), 3), "ligado_s": round(float(l), 3), "razao": round(float(l / d), 3),
					 "ok": bool(l <= 1.10 * d)}
	json.dump(out, open(a.saida, "w", encoding="utf-8"), indent=1)
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	sys.exit(main())
