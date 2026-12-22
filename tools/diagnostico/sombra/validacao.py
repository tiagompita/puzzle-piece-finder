"""[NÃO corrido em 2026-12-02: a paragem P2 da afinação não deixou abrir a validação; fica para uma tentativa com o conjunto prospetivo.]

Ronda «sombra», F3: validação, UMA vez, com os parâmetros congelados em ``afinacao.json`` (critérios C1–C6, C8, C9
fixados em a519045; C7 e C10 por ``ligado.py``). «Antes» = método atual (erosão 0,60, ``RMS_SCALE`` 1,1, ``t_abs`` do
perfil); V1 / V2 = contorno de encaixe com os parâmetros da F2. Peças com contorno manual numa linha própria.

uso: python -m tools.diagnostico.sombra.validacao <cópia> <projeto real (só leitura, para o C8 dos contornos manuais)>
"""
import dataclasses
import glob
import hashlib
import json
import math
import os
import sys
import time

import cv2
import numpy as np

from src.encaixe import fit
from src.projeto.state import Project
from tools.diagnostico.sombra import comum as C
from tools.diagnostico.sombra import figuras as FIG
from tools.diagnostico.sombra import gemeas as G
from tools.diagnostico.sombra import loo as LOO
from tools.diagnostico.sombra import modelo as MOD

VAR = ("V1", "V2")


# ----------------------------------------------------------------------------- C8
def hashes(root):
	pats = ["overrides.jsonl", "log.jsonl", os.path.join("render", "placements.json"), os.path.join("pieces", "*.npz"),
			os.path.join("scans", "*.json"), os.path.join("render", "clean", "*")]
	out = {}
	for p in pats:
		for fp in sorted(glob.glob(os.path.join(root, p))):
			if os.path.isfile(fp):
				out[os.path.relpath(fp, root).replace("\\", "/")] = hashlib.sha256(open(fp, "rb").read()).hexdigest()
	return out


def manual_contornos_iguais(copia, real, manual, pr):
	dif = {}
	for pid in sorted(manual):
		sid = pr.piece(pid).scan_id
		a = np.load(os.path.join(copia, "pieces", sid + ".npz"))[f"{pid}__contour_px"]
		b = np.load(os.path.join(real, "pieces", sid + ".npz"))[f"{pid}__contour_px"]
		dif[pid] = int(np.abs(a.astype(float) - b.astype(float)).sum()) if a.shape == b.shape else -1
	return dif


# ----------------------------------------------------------------------------- C5 / C6
def chave(r):
	return (r["X"], r["kind"], tuple(r["viz"]))


def mcnemar_p(g, l):
	n = g + l
	if n == 0:
		return 1.0
	return float(sum(math.comb(n, k) for k in range(g, n + 1)) / 2 ** n)


def c5_c6(antes, depois, cal_a, cal_d):
	A = {chave(r): r for r in antes}
	D = {chave(r): r for r in depois}
	ks = sorted(set(A) & set(D))
	out = {"n_pares": len(ks), "so_antes": len(set(A) - set(D)), "so_depois": len(set(D) - set(A)), "por_m": {}, "por_zona": {}}
	ok_a = True
	for mk, kind in (("m=1", "m1"), ("m>=2", "full")):
		K = [k for k in ks if k[1] == kind]
		loss = sum(A[k]["top1"] and not D[k]["top1"] for k in K)
		gain = sum(D[k]["top1"] and not A[k]["top1"] for k in K)
		rot_a = sum(A[k]["top1"] and not A[k]["rot_ok"] for k in K)
		rot_d = sum(D[k]["top1"] and not D[k]["rot_ok"] for k in K)
		alta_nova = [k[0] for k in K if LOO.regras(D[k], cal_d) == "alta" and not D[k]["top1"]
					 and not (LOO.regras(A[k], cal_a) == "alta" and not A[k]["top1"])]
		sa = {"certas": 0, "erradas": 0}
		sd = {"certas": 0, "erradas": 0}
		for k in K:
			if LOO.regras(A[k], cal_a) is not None:
				sa["certas" if A[k]["top1"] else "erradas"] += 1
			if LOO.regras(D[k], cal_d) is not None:
				sd["certas" if D[k]["top1"] else "erradas"] += 1
		out["por_m"][mk] = {"n": len(K), "top1_antes": sum(A[k]["top1"] for k in K), "top1_depois": sum(D[k]["top1"] for k in K),
							"perdas": loss, "ganhos": gain, "rot_errada_antes": rot_a, "rot_errada_depois": rot_d,
							"alta_errada_nova": alta_nova, "mostradas_antes": sa, "mostradas_depois": sd,
							"a": loss - gain <= 0, "b": rot_d <= rot_a, "c": len(alta_nova) == 0}
		zs = sorted({A[k]["zone"] for k in K})
		for z in zs:
			Kz = [k for k in K if A[k]["zone"] == z]
			lz = sum(A[k]["top1"] and not D[k]["top1"] for k in Kz)
			gz = sum(D[k]["top1"] and not A[k]["top1"] for k in Kz)
			ok = (len(Kz) < 30) or (lz - gz <= max(2, 0.02 * len(Kz)))
			out["por_zona"][f"{mk} {z}"] = {"n": len(Kz), "perdas": lz, "ganhos": gz, "ok": ok}
			ok_a &= ok
		ok_a &= loss - gain <= 0
	tm = out["por_m"]
	sa = {k: tm["m=1"]["mostradas_antes"][k] + tm["m>=2"]["mostradas_antes"][k] for k in ("certas", "erradas")}
	sd = {k: tm["m=1"]["mostradas_depois"][k] + tm["m>=2"]["mostradas_depois"][k] for k in ("certas", "erradas")}
	d_ok = sd["erradas"] <= sa["erradas"] and sd["certas"] >= 0.95 * sa["certas"]
	out["C5"] = {"a": bool(ok_a), "b": tm["m=1"]["b"] and tm["m>=2"]["b"], "c": tm["m=1"]["c"] and tm["m>=2"]["c"], "d": bool(d_ok),
				 "mostradas_antes": sa, "mostradas_depois": sd}
	out["C5"]["passa"] = all(out["C5"][x] for x in "abcd")
	ra, rd = tm["m=1"]["rot_errada_antes"], tm["m=1"]["rot_errada_depois"]
	ci = ra >= 3 and rd <= 0.7 * ra
	g = tm["m=1"]["ganhos"] + tm["m>=2"]["ganhos"]
	l = tm["m=1"]["perdas"] + tm["m>=2"]["perdas"]
	n = tm["m=1"]["n"] + tm["m>=2"]["n"]
	p = mcnemar_p(g, l)
	cii = (g - l) >= 0.01 * n and p < 0.05
	out["C6"] = {"i": {"rot_errada_m1_antes": ra, "depois": rd, "conta": ra >= 3, "passa": bool(ci)},
				 "ii": {"ganhos": g, "perdas": l, "n": n, "limiar": round(0.01 * n, 2), "p_mcnemar": round(p, 5), "passa": bool(cii)},
				 "passa": bool(ci or cii)}
	return out


# ----------------------------------------------------------------------------- C1
def c1(F, lados, partes=("validacao",), manual=None, so_manual=False):
	ph, rs, por_folha, pior = [], [], {}, []
	for s, fo in F.items():
		if fo["parte"] not in partes:
			continue
		fph, frs, n_cl = [], [], 0
		for d in fo["pecas"].values():
			is_m = d["id"] in (manual or set())
			if is_m != so_manual or not d["valid"].any() or not (d["L_med"] >= 75):
				continue
			r = MOD.residuo(d, lados.contorno(d["id"], delta=0.0))
			if r is None or not len(r[0]):
				continue
			n_cl += 1
			fph.append(r[0])
			frs.append(r[1])
			pior.append((float(np.mean(r[1] < -0.30)), d["id"]))
		if fph:
			a, b = np.concatenate(fph), np.concatenate(frs)
			ph.append(a)
			rs.append(b)
			pd = MOD.por_direcao(a, b)
			por_folha[s] = {"pecas_claras": n_cl, "S-N": round(pd["S"]["mediana"] - pd["N"]["mediana"], 3) if pd["S"]["n"] and pd["N"]["n"] else None,
							"W-E": round(pd["W"]["mediana"] - pd["E"]["mediana"], 3) if pd["W"]["n"] and pd["E"]["n"] else None}
	if not ph:
		return None
	ph, rs = np.concatenate(ph), np.concatenate(rs)
	pd = MOD.por_direcao(ph, rs)
	asim = {"S-N": round(pd["S"]["mediana"] - pd["N"]["mediana"], 3), "W-E": round(pd["W"]["mediana"] - pd["E"]["mediana"], 3)}
	folha_ok = all(abs(v[k]) <= 0.35 for v in por_folha.values() if v["pecas_claras"] >= 5 for k in ("S-N", "W-E") if v[k] is not None)
	come = {k: {"mediana": v["mediana"], "frac_lt_-0.30": v["frac_lt_-0.30"], "ok": v["mediana"] >= -0.15 and v["frac_lt_-0.30"] <= 0.05}
			for k, v in pd.items()}
	return {"por_direcao": pd, "assimetria": asim, "assim_ok": abs(asim["S-N"]) <= 0.20 and abs(asim["W-E"]) <= 0.20,
			"por_folha": por_folha, "folhas_ok": folha_ok, "nao_come": come, "nao_come_ok": all(v["ok"] for v in come.values()),
			"piores": [p for _, p in sorted(pior, reverse=True)[:4]],
			"passa": bool(abs(asim["S-N"]) <= 0.20 and abs(asim["W-E"]) <= 0.20 and folha_ok and all(v["ok"] for v in come.values()))}


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, real = argv[0], argv[1]
	t0 = time.time()
	h0 = hashes(copia)
	af = json.load(open(os.path.join(C.OUT_DOCS, "afinacao.json"), encoding="utf-8"))
	P = af["parametros_congelados"]
	assert hashlib.sha256(json.dumps(P, sort_keys=True).encode()).hexdigest() == af["parametros_sha256"], "parâmetros mudaram"
	mod = json.load(open(os.path.join(C.OUT_DOCS, "modelo.json"), encoding="utf-8"))
	assert hashlib.sha256(json.dumps(mod["modelo"], sort_keys=True).encode()).hexdigest() == P["modelo_sha256"]
	fn = MOD.modelo_fn(mod["modelo"])
	F = MOD.carregar()
	med = {pid: d for fo in F.values() for pid, d in fo["pecas"].items()}
	manual = {pid for pid, d in med.items() if d["flags"]["manual_override"]}
	pr = Project.open(copia)
	calib = fit.calibration(pr)
	cal = {"antes": calib, **{v: dataclasses.replace(calib, t_abs=float(P[v]["t_abs"])) for v in VAR}}
	lados = {"antes": LOO.Lados(pr)}
	for v in VAR:
		lados[v] = LOO.Lados(pr, med, fn, delta=P[v]["delta_mm"], modo="encaixe", so_claras=bool(P[v]["so_claras_L"]))
	out = {"parametros": P, "parametros_sha256": af["parametros_sha256"], "criterios": {}}
	# ---------------- molde (C5, C6)
	xs = LOO.pecas_colocadas(pr, ("validacao",))
	rows = {"antes": LOO.run(pr, lados["antes"], xs, progresso=True)}
	for v in VAR:
		rows[v] = LOO.run(pr, lados[v], xs, rms_scale=P[v]["RMS_SCALE"], progresso=True)
	C.gravar_pickle(os.path.join(C.SCRATCH, "sombra", "loo_f3_validacao.pkl"), rows)
	nm = {k: [r for r in rs if r["X"] not in manual] for k, rs in rows.items()}
	sm = {k: [r for r in rs if r["X"] in manual] for k, rs in rows.items()}
	out["n_X_validacao"] = len(xs)
	out["resumo_molde"] = {k: LOO.resumo(nm[k], cal[k]) for k in rows}
	out["resumo_molde_por_zona"] = {k: {z: LOO.resumo(nm[k], cal[k], lambda r, z=z: r["zone"] == z) for z in sorted({r["zone"] for r in nm[k]})} for k in rows}
	out["linha_manual_molde"] = {k: LOO.resumo(sm[k], cal[k]) for k in rows}
	for v in VAR:
		out["criterios"].setdefault(v, {})["C5_C6"] = c5_c6(nm["antes"], nm[v], cal["antes"], cal[v])
		out["criterios"][v]["C5_C6_manual"] = c5_c6(sm["antes"], sm[v], cal["antes"], cal[v])
	print("molde", json.dumps({v: {"C5": out["criterios"][v]["C5_C6"]["C5"], "C6": out["criterios"][v]["C5_C6"]["C6"]} for v in VAR}), flush=True)
	# ---------------- C1
	for v in VAR:
		out["criterios"][v]["C1"] = c1(F, lados[v], manual=manual)
		out["criterios"][v]["C1_manual"] = c1(F, lados[v], manual=manual, so_manual=True)
	out["C1_antes_indice"] = MOD.por_direcao(*[np.concatenate(x) for x in zip(*[(d["phi"][d["valid"]], d["off"][d["valid"]]) for fo in F.values()
										 if fo["parte"] == "validacao" for d in fo["pecas"].values() if d["id"] not in manual and d["L_med"] >= 75 and d["valid"].any()])])
	print("C1", json.dumps({v: {k: out["criterios"][v]["C1"][k] for k in ("assimetria", "assim_ok", "folhas_ok", "nao_come_ok", "passa")} for v in VAR}), flush=True)
	# ---------------- C2, C3
	L = {pid: d["L_med"] for pid, d in med.items()}
	pares = G.pares_gemeos(pr)

	def cont_de(k):
		def f(pid):
			sh = pr.shape(pid)
			if sh is None or not sh.ok:
				return None
			if k != "antes":
				c = lados[k].contorno(pid)
				if c is not None:
					return c
			return G.contorno_hoje(sh.c)
		return f
	c2r = {k: G.c2(pr, pares, cont_de(k), L) for k in ("antes",) + VAR}
	c2r["indice"] = G.c2(pr, pares, lambda pid: np.asarray(pr.shape(pid).c) if pr.shape(pid) is not None else None, L)
	out["C2_resumo"] = {k: G.resumo_c2(v) for k, v in c2r.items()}
	c3r = {k: G.c3(pr, pares, cont_de(k), L) for k in ("antes",) + VAR}
	for v in VAR:
		ra, rv = out["C2_resumo"]["antes"], out["C2_resumo"][v]
		ok = True
		for sub in ("todos", "com_escura"):
			for bn in ("90", "180", "270"):
				b = rv[sub]["bins"][bn]
				if b["decide"] and b["menos_0"] is not None and b["menos_0"] > 0.05:
					ok = False
			if rv[sub]["mediana"] is not None and ra[sub]["mediana"] is not None and rv[sub]["mediana"] > ra[sub]["mediana"]:
				ok = False
		out["criterios"][v]["C2"] = {"passa": ok}
		A3 = {(r["escura"], r["gemea"]): r["missing_depth_mm"] for r in c3r["antes"]}
		V3 = {(r["escura"], r["gemea"]): r["missing_depth_mm"] for r in c3r[v]}
		ks = sorted(set(A3) & set(V3))
		pa = float(np.percentile([A3[k] for k in ks], 95)) if ks else None
		pv = float(np.percentile([V3[k] for k in ks], 95)) if ks else None
		sobe = sorted([(round(V3[k] - A3[k], 3), k[0], k[1]) for k in ks if V3[k] - A3[k] > 0.50], reverse=True)
		out["criterios"][v]["C3"] = {"n_pares": len(ks), "p95_antes": pa, "p95_depois": pv, "p95_ok": (pv is not None and pv <= pa + 0.10),
									 "aumentos_gt_0_50": sobe, "maiores_aumentos": sorted([(round(V3[k] - A3[k], 3), k[0], k[1]) for k in ks], reverse=True)[:6],
									 "passa_numerico": bool(pv is not None and pv <= pa + 0.10)}
	print("C2/C3", json.dumps({k: v for k, v in out["C2_resumo"].items()}), json.dumps({v: out["criterios"][v]["C3"] for v in VAR}), flush=True)
	# ---------------- C4
	seg = G.esym_segmentar()

	def esym_cont(k):
		def f(p, n):
			c = np.asarray(p["c_mm"], float)
			if k == "indice":
				return c
			if k == "antes":
				return G.contorno_hoje(c)
			if P[k]["so_claras_L"] and not (p["L_med"] >= LOO.L_CLARA_V2):
				return G.contorno_hoje(c)
			wf = fn("S0001")
			return C.contorno_derivado(c, C.normais_mm(c), wf(p["phi_c"]) * p["ok_c"], P[k]["delta_mm"])
		return f
	c4r = {k: G.c4(seg, esym_cont(k)) for k in ("indice", "antes") + VAR}
	out["C4_resumo"] = c4r
	da = c4r["antes"]
	op = "A1B2" if da["twin_mediana_A1B2"] > da["twin_mediana_A2B2"] else "A2B2"
	me = "A2B2" if op == "A1B2" else "A1B2"
	dif_a = da[f"twin_mediana_{op}"] - da[f"twin_mediana_{me}"]
	for v in VAR:
		r = c4r[v]
		dif_v = r[f"twin_mediana_{op}"] - r[f"twin_mediana_{me}"]
		out["criterios"][v]["C4"] = {"pose_oposta": op, "mediana_A2B2": r["twin_mediana_A2B2"], "top1": r["top1"],
									 "dif_oposta_menos_mesma_antes": round(dif_a, 4), "dif_depois": round(dif_v, 4),
									 "passa": bool(r["twin_mediana_A2B2"] <= 0.383 and all(x == 20 for x in r["top1"].values()) and dif_v <= dif_a / 2)}
	print("C4", json.dumps(c4r), flush=True)
	# ---------------- C9 (todas as peças com forma)
	todos = [pid for pid in pr.pieces if pr.shape(pid) is not None and pr.shape(pid).ok]
	for v in VAR:
		Lx = LOO.Lados(pr, med, fn, delta=P[v]["delta_mm"], modo="encaixe", so_claras=bool(P[v]["so_claras_L"]))
		for pid in todos:
			Lx(pid)
		tent = len(Lx.usa) + len(Lx.quedas)
		out["criterios"][v]["C9"] = {"tentadas": tent, "ok": len(Lx.usa), "quedas": Lx.quedas,
									 "frac_ok": round(len(Lx.usa) / tent, 4) if tent else None,
									 "passa": bool(tent and len(Lx.usa) / tent >= 0.995)}
	# ---------------- C8
	h1 = hashes(copia)
	dif = sorted(k for k in set(h0) | set(h1) if h0.get(k) != h1.get(k))
	man_px = manual_contornos_iguais(copia, real, manual, pr)
	out["C8"] = {"n_ficheiros": len(h0), "diferentes": dif, "manual_px_mudados": man_px,
				 "passa": not dif and all(x == 0 for x in man_px.values()),
				 "sha256_conjunto_antes": hashlib.sha256(json.dumps(h0, sort_keys=True).encode()).hexdigest(),
				 "sha256_conjunto_depois": hashlib.sha256(json.dumps(h1, sort_keys=True).encode()).hexdigest()}
	# ---------------- imagens das piores (V1)
	cache = {}
	piores = {"piores_C1": out["criterios"]["V1"]["C1"]["piores"][:2],
			  "piores_C3": [x[1] for x in out["criterios"]["V1"]["C3"]["maiores_aumentos"][:2]],
			  "piores_C5": [k for k in sorted({r["X"] for r in nm["antes"]}) if any(
				  a["top1"] and not d["top1"] for a, d in zip(sorted(nm["antes"], key=chave), sorted(nm["V1"], key=chave)) if a["X"] == k)][:2]}
	figs = os.path.join(C.OUT_DOCS, "figs")
	for cat, ids in piores.items():
		ts = [FIG.tile(pr, pid, med, lados["V1"], cache, legenda="V1") for pid in ids if pid]
		if ts:
			cv2.imwrite(os.path.join(figs, f"{cat}.jpg"), FIG.montagem(ts), [cv2.IMWRITE_JPEG_QUALITY, 88])
	out["imagens_piores"] = piores
	out["segundos"] = round(time.time() - t0, 1)
	C.guardar_json(os.path.join(C.OUT_DOCS, "validacao.json"), out)
	print("C8", out["C8"]["passa"], "C9", {v: out["criterios"][v]["C9"]["frac_ok"] for v in VAR}, "s", out["segundos"])


if __name__ == "__main__":
	sys.exit(main())
