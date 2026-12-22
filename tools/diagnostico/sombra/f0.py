"""Ronda «sombra», F0: inventário e «antes» (método atual: erosão isotrópica 0,60, ``RMS_SCALE`` 1,1, ``t_abs`` do perfil).

* inventário por folha e parte (afinação / validação): peças, colocadas (X do leave-one-out) por zona, peças claras
  (L* mediano ≥ 75 / ≥ 70 / < 60, de ``medir.py``), contactos, faixa/bordo, contornos manuais em vigor e a convenção;
* leave-one-out do molde SÓ nas X de afinação (o da validação só se abre na F3), resumo por zona e m;
* ``RMS_SCALE`` pela definição (mediana do RMS do perfil das adjacências verdadeiras) com os lados de hoje, na afinação.

uso: python -m tools.diagnostico.sombra.f0 <cópia>   (grava docs/diagnostico/sombra/f0.json; linhas do LOO no scratch)
"""
import collections
import glob
import json
import os
import sys
import time

import numpy as np

from src.encaixe import fit
from src.desenho import overrides
from src.projeto.state import Project
from tools.diagnostico.sombra import comum as C
from tools.diagnostico.sombra import loo as LOO


def inventario(pr):
	med = {}
	for fp in sorted(glob.glob(os.path.join(C.SCRATCH, "sombra", "medida", "S*.pkl"))):
		r = C.ler_pickle(fp)
		for pid, d in r["pecas"].items():
			med[pid] = d
	ov = overrides.latest_overrides(pr)
	conv = {pid: (o.get("convencao") or "sem") for pid, o in ov.items()}
	prof = pr.profile
	por = collections.OrderedDict()
	for fp in sorted(glob.glob(pr.p("scans", "*.json"))):
		sc = json.load(open(fp, encoding="utf-8"))
		sid = sc["id"]
		ps = sc["pieces"]
		col = [p for p in ps if p.get("estado") == "colocada" and p.get("celula")]
		Ls = [med[p["id"]]["L_med"] for p in ps if p["id"] in med and np.isfinite(med[p["id"]]["L_med"])]
		por[sid] = {"kind": sc["kind"], "lote": sc.get("lote"), "parte": C.parte_de(sid), "pecas": len(ps),
					"colocadas": len(col),
					"colocadas_por_zona": dict(collections.Counter(prof.zone_of(*p["celula"]) for p in col)),
					"claras_L75": sum(L >= 75 for L in Ls), "claras_L70": sum(L >= 70 for L in Ls), "escuras_L60": sum(L < 60 for L in Ls),
					"com_pontos_validos": sum(1 for p in ps if p["id"] in med and med[p["id"]]["valid"].sum() >= 50),
					"contacto": sum(bool(p["flags"].get("contacto")) for p in ps),
					"faixa_ou_bordo": sum(bool(p["flags"].get("touches_strip") or p["flags"].get("touches_frame")) for p in ps),
					"manual": [p["id"] for p in ps if p["flags"].get("manual_override")]}
	tot = {}
	for parte in ("afinacao", "validacao"):
		S = [v for v in por.values() if v["parte"] == parte]
		tot[parte] = {k: sum(v[k] for v in S) for k in ("pecas", "colocadas", "claras_L75", "claras_L70", "escuras_L60", "com_pontos_validos", "contacto", "faixa_ou_bordo")}
		z = collections.Counter()
		for v in S:
			z.update(v["colocadas_por_zona"])
		tot[parte]["colocadas_por_zona"] = dict(z)
		tot[parte]["folhas"] = len(S)
	man = {pid: {"convencao": conv.get(pid), "scan": pr.piece(pid).scan_id, "parte": C.parte_de(pr.piece(pid).scan_id),
				 "estado": pr.piece(pid).estado, "L_med": (round(float(med[pid]["L_med"]), 1) if pid in med else None)}
		   for pid in sorted(ov)}
	return {"folhas": por, "totais": tot, "manuais_em_vigor": man, "n_overrides_registos": sum(1 for _ in open(pr.p("overrides.jsonl"), encoding="utf-8"))}


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	inv = inventario(pr)
	calib = fit.calibration(pr)
	xs = LOO.pecas_colocadas(pr, ("afinacao",))
	lados = LOO.Lados(pr)
	t1 = time.time()
	rows = LOO.run(pr, lados, xs, progresso=True)
	t_loo = time.time() - t1
	C.gravar_pickle(os.path.join(C.SCRATCH, "sombra", "loo_f0_hoje_afinacao.pkl"), rows)
	manual = {pid for pid, o in inv["manuais_em_vigor"].items()}
	zonas = sorted({r["zone"] for r in rows})
	res = {"todas": LOO.resumo(rows, calib), "sem_manual": LOO.resumo(rows, calib, lambda r: r["X"] not in manual)}
	for z in zonas:
		res[f"zona={z}"] = LOO.resumo(rows, calib, lambda r, z=z: r["zone"] == z)
	rms = [r["rms_true"] for r in rows if r["kind"] == "m1" and r["X"] not in manual and np.isfinite(r.get("rms_true", np.nan))]
	out = {"inventario": inv, "calib_atual": calib.to_dict(), "RMS_SCALE_atual": fit.RMS_SCALE,
		   "loo_afinacao_antes": res, "n_X_afinacao": len(xs), "n_linhas": len(rows),
		   "RMS_SCALE_definicao_hoje_afinacao": {"mediana": round(float(np.median(rms)), 4), "n": len(rms)},
		   "segundos": {"loo": round(t_loo, 1), "total": round(time.time() - t0, 1)}}
	C.guardar_json(os.path.join(C.OUT_DOCS, "f0.json"), out)
	print(json.dumps(inv["totais"], ensure_ascii=False, indent=1))
	print("manuais", inv["manuais_em_vigor"])
	print(json.dumps(res["todas"], ensure_ascii=False))
	for z in zonas:
		print(z, json.dumps(res[f"zona={z}"], ensure_ascii=False))
	print("RMS def", out["RMS_SCALE_definicao_hoje_afinacao"], "s", out["segundos"])


if __name__ == "__main__":
	sys.exit(main())
