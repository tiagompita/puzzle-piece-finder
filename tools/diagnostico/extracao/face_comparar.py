"""Confere dois resultados de face_verificar final e os tempos emparelhados.

Uso: python -m tools.diagnostico.extracao.face_comparar base antes depois tempos.json
São pastas de trabalho locais de confiança com os .pkl de segmentar e dos dois
face_verificar. O JSON tem, por nome de folha, [tempos_antes, tempos_depois].
Não carrega o projeto, não treina nem altera a régua.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

from . import face_formas

__all__ = ["comparar"]


def _pecas(path):
	with path.open("rb") as f:
		rows = pickle.load(f)["pieces"]
	pieces = {row["n"]: row for row in rows}
	if len(pieces) != len(rows):
		raise ValueError(f"Numeração repetida em {path}")
	return pieces


def comparar(base, antes, depois, tempos):
	"""Compara por folha e posição, sem reordenar pontos ou alinhar contornos."""
	times = json.loads(tempos.read_text(encoding="utf-8-sig"))
	sheets = {p.stem for p in antes.glob("*.pkl")}
	if not sheets or sheets != set(times) or sheets != {p.stem for p in depois.glob("*.pkl")}:
		raise ValueError("As folhas das duas versões e dos tempos têm de coincidir.")
	old, new = face_formas.medir(str(antes)), face_formas.medir(str(depois))
	flags = set(old["estreitos"]) | set(old["curvas"])
	report = dict(pecas=0, indice_alterado=[], faces_alteradas=[], fora_da_lista=[], variacao_pct={})
	for name in sorted(sheets):
		ref, a, b = [_pecas(root / (name + ".pkl")) for root in (base, antes, depois)]
		if ref.keys() != a.keys() or ref.keys() != b.keys():
			raise ValueError(f"Deteções diferentes em {name}")
		for n in ref:
			key = f"{name}#{n}"
			report["pecas"] += 1
			c = np.asarray(ref[n]["contour"]).reshape(-1, 2)
			if not all(np.array_equal(c, row[n]["indice"]) for row in (a, b)):
				report["indice_alterado"].append(key)
			if not np.array_equal(a[n]["contour"], b[n]["contour"]):
				report["faces_alteradas"].append(key)
				if key not in flags:
					report["fora_da_lista"].append(key)
		t = np.asarray(times[name], float)
		if t.shape != (2, 3) or not np.isfinite(t).all() or t.min() <= 0:
			raise ValueError(f"São necessárias três medições positivas por versão em {name}")
		old_s, new_s = np.median(t, axis=1)
		report["variacao_pct"][name] = float(100 * (new_s / old_s - 1))
	return dict(resumo=report, antes=old, depois=new)


if __name__ == "__main__":
	if len(sys.argv) != 5:
		sys.exit(__doc__)
	resultado = comparar(*map(Path, sys.argv[1:]))
	print(json.dumps(resultado, indent=2, ensure_ascii=False))
	sys.exit(int(bool(resultado["resumo"]["indice_alterado"])))

