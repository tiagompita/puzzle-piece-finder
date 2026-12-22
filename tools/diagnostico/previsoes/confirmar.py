"""Ponto 0 da ronda 2026-12-03 «olhar mais longe»: refazer o relatório do registo de previsões (``src.encaixe.previsoes.report``)
sobre a cópia congelada (``comum.py``) e guardar as amostras rotuladas.

Saída: ``docs/diagnostico/previsoes/confirmar.json`` (contagens, por regra/origem, sinais com IC) e
``confirmar_amostras.json`` (todas as amostras rotuladas, os dois modos).

uso (raiz do worktree): python -m tools.diagnostico.previsoes.confirmar"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from src.projeto import mesa
from src.encaixe import previsoes as PV  # noqa: E402
from src.projeto.state import Project  # noqa: E402
from tools.diagnostico.previsoes import comum  # noqa: E402


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	t0 = time.time()
	pr = Project.open(comum.COPIA)
	sigs = [s.hex() for s in mesa.last_anchor_index(pr)["sigs"]]
	st = {}
	tl = PV.timeline(pr)
	lab = PV.label(PV.read_states(PV.prev_path(pr), st), tl, sigs)
	rep = PV.report(lab)
	rep["leitura"] = st
	rep["snapshot"] = comum.snapshot()
	rep["segundos"] = round(time.time() - t0, 1)
	comum.write_json("confirmar.json", rep)
	comum.write_json("confirmar_amostras.json", lab)
	print(rep["contagens"], st)
	for modo, sec in rep["modos"].items():
		print(modo, "n", sec["n"], "erros", sec["erros"], "pop", sec["n_populacao"])
		print("  por regra", {k: (v["n"], v["erros"]) for k, v in sec["por_regra"].items()})
		print("  por origem", {k: (v["n"], v["erros"]) for k, v in sec["por_origem"].items()})
		for c in sec["sinais"]:
			print("  ", c["sinal"], c["estado"], "n", c["n"], "erros", c["erros"], "auc", c.get("auc"), "margem",
				  c.get("auc_margem"), "dif", c.get("dif"), "ic", c.get("ic95_dif"))


if __name__ == "__main__":
	main()
