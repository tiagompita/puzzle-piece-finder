"""Ronda «sombra», F2: afinação (§4 do plano) SÓ nas folhas de afinação, para os variantes V1 (todas as peças) e V2 (só
peças com L* mediano ≥ 70; as outras com os lados de hoje). Peças com contorno manual fora da afinação (Tiago).

1. ``δ`` ∈ {0,0; 0,1; …; 0,6}: máx. (1.ª certa m ≥ 2) + (1.ª certa m = 1) − 2 × (rotações erradas, m = 1 e m ≥ 2) no
   leave-one-out de afinação com ``RMS_SCALE`` 1,1; empate → o menor ``δ``.
2. ``RMS_SCALE`` = mediana do RMS do perfil das adjacências verdadeiras (lado da vizinha contra o lado de X na rotação
   certa, m = 1) com o ``δ`` escolhido.
3. ``t_abs``: quantil q ∈ {0,90; 0,95; 0,99} do J da peça certa nos buracos de afinação (o buraco real: todas as
   vizinhas), escolhido pela precisão a π = 10 % (π·ok / (π·cob + (1 − π)·falsas), proposta = d1 ≤ t_abs) com cobertura
   ≥ 30 % (M11_CRITERIOS §4); nenhum cumpre → o de maior precisão.
Grava ``docs/diagnostico/sombra/afinacao.json`` com o sha256 dos parâmetros (congelados antes de abrir a validação).

uso: python -m tools.diagnostico.sombra.afinacao <cópia>
"""
import dataclasses
import glob
import hashlib
import json
import os
import sys
import time

import numpy as np

from src.encaixe import fit
from src.projeto.state import Project
from tools.diagnostico.sombra import comum as C
from tools.diagnostico.sombra import loo as LOO
from tools.diagnostico.sombra import modelo as MOD

DELTAS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6)
QS = (0.90, 0.95, 0.99)
PI = 0.10
COV_MIN = 0.30


def medidas():
	out = {}
	for fp in sorted(glob.glob(os.path.join(C.SCRATCH, "sombra", "medida", "S*.pkl"))):
		out.update(C.ler_pickle(fp)["pecas"])
	return out


def score(res):
	a, b = res["m>=2"], res["m=1"]
	return a["top1"] + b["top1"] - 2 * (a["rot_errada"] + b["rot_errada"])


def buracos(rows):
	"""O buraco real de cada X: a linha com todas as vizinhas (``full``), ou a de m = 1 quando só há uma."""
	return [r for r in rows if r["kind"] == "full" or (r["kind"] == "m1" and r["m_real"] == 1)]


def t_abs_regra(rows):
	H = buracos(rows)
	jt = np.array([r["J_X"] for r in H if r["J_X"] is not None and np.isfinite(r["J_X"])])
	tab = {}
	best = None
	for q in QS:
		t = float(np.quantile(jt, q))
		n = len(H)
		cov = sum(r["d1"] is not None and r["d1"] <= t for r in H) / n
		ok = sum(r["top1"] and r["d1"] <= t for r in H) / n
		fp = sum(r["a_d1"] is not None and r["a_d1"] <= t for r in H) / n
		den = PI * cov + (1 - PI) * fp
		prec = PI * ok / den if den > 0 else 0.0
		tab[str(q)] = {"t_abs": round(t, 4), "cobertura": round(cov, 4), "ok": round(ok, 4), "falsas": round(fp, 4),
					   "precisao_pi10": round(prec, 4)}
		if cov >= COV_MIN and (best is None or prec > tab[str(best)]["precisao_pi10"]):
			best = q
	sem_cob = best is None
	if sem_cob:
		best = max(QS, key=lambda q: tab[str(q)]["precisao_pi10"])
	return {"n_buracos": len(H), "n_J_finito": int(len(jt)), "tabela": tab, "q": best, "t_abs": tab[str(best)]["t_abs"],
			"sem_cobertura": sem_cob}


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	calib = fit.calibration(pr)
	med = medidas()
	mod = json.load(open(os.path.join(C.OUT_DOCS, "modelo.json"), encoding="utf-8"))
	fn = MOD.modelo_fn(mod["modelo"])
	xs = LOO.pecas_colocadas(pr, ("afinacao",))
	manual = {pid for pid, d in med.items() if d["flags"]["manual_override"]}
	nm = lambda r: r["X"] not in manual  # noqa: E731
	out = {"modelo_sha256": hashlib.sha256(json.dumps(mod["modelo"], sort_keys=True).encode()).hexdigest(),
		   "n_X_afinacao": len(xs), "n_X_manual_fora": len([x for x in xs if x in manual]), "variantes": {}}
	# referência: hoje, com a regra do t_abs (o t_abs do perfil é o do M11; aqui só para ler a escala)
	ref = C.ler_pickle(os.path.join(C.SCRATCH, "sombra", "loo_f0_hoje_afinacao.pkl"))
	ref_nm = [r for r in ref if nm(r)]
	out["hoje"] = {"resumo": LOO.resumo(ref_nm, calib), "score": score(LOO.resumo(ref_nm, calib)),
				   "RMS_definicao": round(float(np.median([r["rms_true"] for r in ref_nm if r["kind"] == "m1"])), 4),
				   "t_abs_pela_regra": t_abs_regra(ref_nm), "t_abs_perfil": calib.t_abs}
	print("hoje score", out["hoje"]["score"], out["hoje"]["resumo"], flush=True)
	for nome, so_claras in (("V1", False), ("V2", True)):
		grade = {}
		for dl in DELTAS:
			t1 = time.time()
			lados = LOO.Lados(pr, med, fn, delta=dl, modo="encaixe", so_claras=so_claras)
			rows = LOO.run(pr, lados, xs)
			C.gravar_pickle(os.path.join(C.SCRATCH, "sombra", f"loo_f2_{nome}_d{dl}.pkl"), rows)
			res = LOO.resumo([r for r in rows if nm(r)], calib)
			grade[str(dl)] = {"score": score(res), "resumo": res, "quedas": len(lados.quedas), "usa_encaixe": len(lados.usa),
							  "segundos": round(time.time() - t1, 1)}
			print(nome, "delta", dl, "score", score(res), res["m=1"]["top1"], res["m=1"]["rot_errada"], res["m>=2"]["top1"],
				  res["m>=2"]["rot_errada"], "quedas", len(lados.quedas), round(time.time() - t1, 1), "s", flush=True)
		best = max(DELTAS, key=lambda d: (grade[str(d)]["score"], -d))
		rows = [r for r in C.ler_pickle(os.path.join(C.SCRATCH, "sombra", f"loo_f2_{nome}_d{best}.pkl")) if nm(r)]
		rms = float(np.median([r["rms_true"] for r in rows if r["kind"] == "m1" and np.isfinite(r.get("rms_true", np.nan))]))
		# com o RMS_SCALE novo: o ranking pode mudar (peso forma/imagem) -> leave-one-out outra vez para o t_abs
		lados = LOO.Lados(pr, med, fn, delta=best, modo="encaixe", so_claras=so_claras)
		rows2 = LOO.run(pr, lados, xs, rms_scale=rms)
		C.gravar_pickle(os.path.join(C.SCRATCH, "sombra", f"loo_f2_{nome}_final.pkl"), rows2)
		rows2 = [r for r in rows2 if nm(r)]
		ta = t_abs_regra(rows2)
		out["variantes"][nome] = {"so_claras_L": (LOO.L_CLARA_V2 if so_claras else None), "grade_delta": grade,
								  "delta_mm": best, "RMS_SCALE": round(rms, 4), "t_abs": ta["t_abs"], "t_abs_regra": ta,
								  "resumo_final_afinacao": LOO.resumo(rows2, dataclasses.replace(calib, t_abs=ta["t_abs"])),
								  "quedas_C9": {"n": len(lados.quedas), "pecas": lados.quedas}}
		print(nome, "delta", best, "RMS", round(rms, 4), "t_abs", ta, flush=True)
	# diagnóstico (não decide nada, só afinação): o efeito de mudar só o RMS_SCALE, com os lados de hoje
	rd = out["hoje"]["RMS_definicao"]
	rows_h = [r for r in LOO.run(pr, LOO.Lados(pr), xs, rms_scale=rd) if nm(r)]
	out["diagnostico_hoje_com_RMS_definicao"] = {"RMS_SCALE": rd, "resumo": LOO.resumo(rows_h, calib), "score": score(LOO.resumo(rows_h, calib))}
	print("hoje com RMS", rd, out["diagnostico_hoje_com_RMS_definicao"]["score"], flush=True)
	params = {k: {kk: v[kk] for kk in ("so_claras_L", "delta_mm", "RMS_SCALE", "t_abs")} for k, v in out["variantes"].items()}
	params["modelo_sha256"] = out["modelo_sha256"]
	out["parametros_congelados"] = params
	out["parametros_sha256"] = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
	out["segundos"] = round(time.time() - t0, 1)
	C.guardar_json(os.path.join(C.OUT_DOCS, "afinacao.json"), out)
	print(json.dumps(params, indent=1), out["parametros_sha256"])


if __name__ == "__main__":
	sys.exit(main())
