"""[NÃO corrido em 2026-12-02: a paragem P2 da afinação não deixou abrir a validação; fica para uma tentativa com o conjunto prospetivo.]

Ronda «sombra», F3 (C7, C10): o contorno de encaixe «ligado» por substituição em memória (nada em ``src/``).

``ligar(variante)`` troca, só neste processo: ``fit._Cache.eroded`` (os lados do molde passam a vir de
:class:`loo.Lados` com os parâmetros congelados em ``afinacao.json``), ``fit.RMS_SCALE`` e o ``t_abs`` devolvido por
``fit.calibration``. É o que a F5 faria em código, sem tocar em nenhum ficheiro do projeto.

* ``python -m tools.diagnostico.sombra.ligado verify V1 -- <args do tools.verify>``: o verify completo com o molde
  ligado (C7). Corre sobre a cópia que o próprio verify faz.
* ``python -m tools.diagnostico.sombra.ligado tempo <cópia> {antes|V1|V2} {frio|quente}``: ``rank_all`` cronometrado
  (C10); ``frio`` = lados recalculados (sem ``render/fit/sides.npz`` em memória nem, para ``antes``, no disco).
"""
import dataclasses
import glob
import json
import os
import sys
import time

from src.encaixe import fit
from tools.diagnostico.sombra import comum as C
from tools.diagnostico.sombra import loo as LOO
from tools.diagnostico.sombra import modelo as MOD

__all__ = ["ligar", "parametros"]


def parametros(variante):
	af = json.load(open(os.path.join(C.OUT_DOCS, "afinacao.json"), encoding="utf-8"))
	return af["parametros_congelados"][variante]


def ligar(variante):
	p = parametros(variante)
	mod = json.load(open(os.path.join(C.OUT_DOCS, "modelo.json"), encoding="utf-8"))["modelo"]
	fn = MOD.modelo_fn(mod)
	med = {}
	for fp in sorted(glob.glob(os.path.join(C.SCRATCH, "sombra", "medida", "S*.pkl"))):
		med.update(C.ler_pickle(fp)["pecas"])
	fit.RMS_SCALE = float(p["RMS_SCALE"])
	orig = fit.calibration
	fit.calibration = lambda project: dataclasses.replace(orig(project), t_abs=float(p["t_abs"]))
	reg = {}

	def eroded(self, pid):
		k = os.path.abspath(self.pr.path)
		L = reg.get(k)
		if L is None:
			L = reg[k] = LOO.Lados(self.pr, med, fn, delta=p["delta_mm"], modo="encaixe", so_claras=bool(p["so_claras_L"]))
		return L(pid)
	fit._Cache.eroded = eroded
	return reg


def _tempo(copia, variante, modo):
	from src.projeto.state import Project
	if variante != "antes":
		ligar(variante)
	elif modo == "frio":
		fp = os.path.join(copia, "render", "fit", "sides.npz")
		if os.path.exists(fp):
			os.remove(fp)              # só na cópia (scratch)
	pr = Project.open(copia)
	t0 = time.time()
	r1 = fit.rank_all(pr)
	t1 = time.time() - t0
	t0 = time.time()
	r2 = fit.rank_all(pr)
	t2 = time.time() - t0
	return {"variante": variante, "modo": modo, "primeiro_s": round(t1, 2), "segundo_s": round(t2, 2),
			"n_holes": r1.get("n_holes"), "n_pool": r1.get("n_pool")}


def main(argv=None):
	argv = list(argv or sys.argv[1:])
	if argv[0] == "verify":
		ligar(argv[1])
		from tools.verify.__main__ import main as vmain
		rest = argv[3:] if len(argv) > 2 and argv[2] == "--" else argv[2:]
		return vmain(rest)
	if argv[0] == "tempo":
		r = _tempo(argv[1], argv[2], argv[3])
		print(json.dumps(r))
		return 0
	raise SystemExit("uso: verify V1 -- <args> | tempo <cópia> <variante> <frio|quente>")


if __name__ == "__main__":
	sys.exit(main())
