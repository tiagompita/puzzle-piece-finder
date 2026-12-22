"""Prova de equivalência: o motor do debugger, com os valores por omissão, contra uma pasta do `face_verificar final`.

Compara, peça a peça, nas folhas da pasta: o contorno da face ponto a ponto, os motivos de revisão, a classe da forma
e o contorno do índice. Serve para mostrar que pôr os parâmetros numa configuração não mudou nenhum recorte, e que a
pré-visualização do debugger coincide com a execução direta (`segment_scan(face_models=…)`).

uso (raiz do repo, PYTHONPATH=.):
  python -m tools.diagnostico.extracao.face_debugger.equivalencia <dados> <trabalho> <pasta face de referência>

A pasta de referência tem os .pkl escritos pelo `face_verificar final` nesta máquina (ficheiros locais de confiança).
"""
import glob
import os
import pickle
import sys

import numpy as np

from src.leitura import shape

from .motor import Conjunto, Motor, item_id

__all__ = ["comparar", "main"]


def comparar(dados, trabalho, referencia):
	"""Devolve `(peças comparadas, lista de diferenças)`."""
	conj = Conjunto(dados, trabalho)
	motor = Motor(conj, cache_pecas=8)
	n, dif = 0, []
	for f in sorted(glob.glob(os.path.join(referencia, "*.pkl"))):
		chave = os.path.basename(f)[:-4]
		if chave not in conj.folhas:
			continue
		with open(f, "rb") as fh:
			ref = pickle.load(fh)
		folha = conj.folha(chave)
		if sorted(folha["por_n"]) != sorted(p["n"] for p in ref["pieces"]):
			dif.append((chave, None, "numeração diferente"))
			continue
		for p in ref["pieces"]:
			n += 1
			meu = folha["pecas"][folha["por_n"][p["n"]]]
			if not np.array_equal(meu["contour"], np.asarray(p["indice"]).reshape(-1, 2)):
				dif.append((chave, p["n"], "índice diferente"))
			r = motor.calcular(item_id("f", chave, p["n"]))
			sem = bool(p["flags"]["sem_face"])
			if sem != (r["face"] is None):
				dif.append((chave, p["n"], "face presente num e ausente no outro"))
				continue
			if list(p["flags"]["review"] or []) != r["motivos"]:
				dif.append((chave, p["n"], f"motivos {p['flags']['review']} != {r['motivos']}"))
			if sem:
				continue
			a, b = np.asarray(p["contour"], float).reshape(-1, 2), r["face"]
			if a.shape != b.shape or not np.array_equal(a, b):
				d = float(np.abs(a - b).max()) if a.shape == b.shape else float("nan")
				dif.append((chave, p["n"], f"contorno diferente (máx. {d} px, {len(a)} e {len(b)} pontos)"))
			s = shape.analyse(b, folha["mm"])
			if (bool(s.ok), getattr(s, "cls", None)) != (p["ok"], p["cls"]):
				dif.append((chave, p["n"], "classe diferente"))
		print(chave, len(ref["pieces"]), "peças; diferenças até aqui:", len(dif), flush=True)
	return n, dif


def main(argv):
	if len(argv) != 3:
		print(__doc__)
		return 2
	n, dif = comparar(*argv)
	print(f"{n} peças comparadas, {len(dif)} diferenças")
	for d in dif[:60]:
		print("  ", *d)
	return 1 if dif else 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
