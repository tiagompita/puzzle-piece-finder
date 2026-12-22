"""Ronda «sombra», paragem P2 (§5 do plano): C5(a–c) na AFINAÇÃO, emparelhado, hoje (F0) contra cada variante com os
parâmetros finais da F2 (``loo_f2_V*_final.pkl``; também com ``RMS_SCALE`` 1,1 e o ``δ`` escolhido). Se nem V1 nem V2
cumprirem C5(a–c), não se abre a validação.

uso: python -m tools.diagnostico.sombra.p2 <cópia>   (acrescenta o bloco ``P2`` a docs/diagnostico/sombra/afinacao.json)
"""
import dataclasses
import json
import os
import sys

from src.encaixe import fit
from src.projeto.state import Project
from tools.diagnostico.sombra import comum as C
from tools.diagnostico.sombra import validacao as V


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	cal = fit.calibration(pr)
	fp = os.path.join(C.OUT_DOCS, "afinacao.json")
	af = json.load(open(fp, encoding="utf-8"))
	manual = {pid for pid in af["variantes"]["V1"]["quedas_C9"]["pecas"]} & set()
	from tools.diagnostico.sombra import modelo as MOD
	F = MOD.carregar()
	manual = {pid for fo in F.values() for pid, d in fo["pecas"].items() if d["flags"]["manual_override"]}
	hoje = [r for r in C.ler_pickle(os.path.join(C.SCRATCH, "sombra", "loo_f0_hoje_afinacao.pkl")) if r["X"] not in manual]
	out = {}
	for v in ("V1", "V2"):
		p = af["parametros_congelados"][v]
		for nome, f in (("final", f"loo_f2_{v}_final.pkl"), ("rms_1.1", f"loo_f2_{v}_d{p['delta_mm']}.pkl")):
			rows = [r for r in C.ler_pickle(os.path.join(C.SCRATCH, "sombra", f)) if r["X"] not in manual]
			r = V.c5_c6(hoje, rows, cal, dataclasses.replace(cal, t_abs=float(p["t_abs"])))
			out[f"{v} {nome}"] = {"C5": r["C5"], "C6": r["C6"], "por_m": {m: {k: x[k] for k in ("n", "top1_antes", "top1_depois", "perdas", "ganhos", "rot_errada_antes", "rot_errada_depois", "alta_errada_nova")} for m, x in r["por_m"].items()},
								  "zonas_falha": {k: z for k, z in r["por_zona"].items() if not z["ok"]}}
	abre = any(out[f"{v} final"]["C5"]["a"] and out[f"{v} final"]["C5"]["b"] and out[f"{v} final"]["C5"]["c"] for v in ("V1", "V2"))
	af["P2"] = {"linhas": out, "abre_validacao": abre}
	C.guardar_json(fp, af)
	print(json.dumps(af["P2"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
	sys.exit(main())
