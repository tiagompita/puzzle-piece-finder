"""Tabelas e critérios C1–C4 da ronda 2026-12-02 C2 (juntas pretas) a partir de ``juntas.py dados`` e ``juntas.py render``.

uso: python tools/diagnostico/juntas/analise.py <dados.json> <saída.json> <render.json> [<render2.json> ...]
"""
import collections
import json
import sys

import numpy as np

SOLTO = {"encaixa", "gemea", "teste", "mao", "gt", "posicao_conhecida"}


def spearman(x, y):
	rx = np.argsort(np.argsort(x)).astype(float)
	ry = np.argsort(np.argsort(y)).astype(float)
	return float(np.corrcoef(rx, ry)[0, 1])


def grupo(s):
	o = s["origem"]
	if s["mesma_secao"] and o[0].startswith("legado"):
		return "legado_mesma_secao"
	if all(x in SOLTO for x in o):
		return "soltas"
	if any(x.startswith("legado") for x in o):
		return "legado_x_outra"
	return "outras"


def resumo(v, key):
	a = np.array([m[key] for m in v], float)
	if not len(a):
		return None
	return {"n": int(len(a)), "mediana": round(float(np.median(a)), 4), "p90": round(float(np.percentile(a, 90)), 4),
			"media": round(float(a.mean()), 4)}


def main(argv=None):
	argv = argv or sys.argv[1:]
	dados, saida, rends = argv[0], argv[1], argv[2:]
	d = json.load(open(dados, encoding="utf-8"))
	S = {(s["a"], s["b"]): s for s in d["juntas"]}
	M = collections.defaultdict(dict)
	for f in rends:
		for m in json.load(open(f, encoding="utf-8"))["medidas"]:
			M[m["variante"]][(m["a"], m["b"])] = m
	out = {"variantes": {}}
	for var, mm in M.items():
		tab = {}
		for key, m in mm.items():
			s = S[key]
			z = "ceu" if s["cells"][0][0] <= 14 and s["cells"][1][0] <= 14 else s["zona"]
			for g in (grupo(s), "todas"):
				for kk in (f"k{s['k']}", "k*"):
					tab.setdefault(f"{z}|{g}|{kk}", []).append({**m, **s})
			# por origem (par ordenado de origens)
			tab.setdefault(f"{z}|orig:{'+'.join(sorted(s['origem']))}|k{s['k']}", []).append({**m, **s})
		out["variantes"][var] = {k: {"preto": resumo(v, "preto"), "buraco": resumo(v, "buraco"),
									 "escuro_desenhado": resumo(v, "escuro_desenhado"),
									 "largura_preta_mm": resumo(v, "largura_preta_mm"), "gap_mm": resumo(v, "gap_mm"),
									 "face_gap_mm": resumo(v, "face_gap_mm")} for k, v in sorted(tab.items())}
	g = out["variantes"].get("gui", {})

	def med(var, key, f="preto"):
		r = out["variantes"].get(var, {}).get(key)
		return None if r is None or r[f] is None else r[f]["mediana"]

	crit = {}
	k0, k1, k2 = (med("gui", f"ceu|soltas|k{k}") for k in (0, 1, 2))
	crit["C1"] = {"k0": k0, "k1": k1, "k2": k2,
				  "ok": None if None in (k0, k1, k2) else bool(k2 >= 3 * k1 and k2 >= 0.15 and k0 <= k1)}
	sec = [m for key, m in M["gui"].items() if S[key]["mesma_secao"] and S[key]["origem"][0].startswith("legado")]
	frac_k1 = float(np.mean([S[(m["a"], m["b"])]["k"] == 1 for m in sec])) if sec else None
	# condicionado a k = 1: legado (mesma secção) vs soltas vs legado x outra
	byo = {gname: med("gui", f"ceu|{gname}|k1") for gname in ("legado_mesma_secao", "soltas", "legado_x_outra", "outras")}
	vals = [v for v in byo.values() if v is not None]
	crit["C2"] = {"frac_k1_legado_mesma_secao": frac_k1, "k1_por_grupo": byo,
				  "amplitude_k1": None if not vals else round(max(vals) - min(vals), 4),
				  "ok": None if frac_k1 is None or not vals else bool(frac_k1 >= 0.8 and max(vals) - min(vals) <= 0.05)}
	ceu = [(S[key]["face_gap_mm"], m["preto"]) for key, m in M["gui"].items()
		   if S[key]["cells"][0][0] <= 14 and S[key]["cells"][1][0] <= 14]
	rho = spearman(np.array([a for a, _ in ceu]), np.array([b for _, b in ceu])) if ceu else None
	crit["C3"] = {"spearman_face_gap_preto_ceu": rho, "n": len(ceu), "ok": None if rho is None else bool(rho >= 0.5)}
	if "semsombra" in M or "banda07" in M:
		h2 = {}
		for var in ("semsombra", "banda07"):
			v = med(var, "ceu|soltas|k2")
			h2[var] = {"k2": v, "queda": None if v is None or not k2 else round(1 - v / k2, 3)}
		h2["ok_causa_principal"] = any((x["queda"] or 0) >= 0.5 for x in h2.values() if isinstance(x, dict))
		crit["H2"] = h2
	if "corrigida" in M:
		c = {k: med("corrigida", f"ceu|soltas|k{k}") for k in (0, 1, 2)}
		leg_hoje, leg_cor = med("gui", "ceu|legado_mesma_secao|k1"), med("corrigida", "ceu|legado_mesma_secao|k1")
		crit["C4"] = {"corrigida": c, "hoje": {"k0": k0, "k1": k1, "k2": k2}, "legado_hoje": leg_hoje, "legado_corrigida": leg_cor,
					  "ok": None if None in list(c.values()) + [k2, leg_hoje, leg_cor] else bool(
						  c[2] <= 0.5 * k2 and max(c.values()) <= leg_hoje + 0.05 and abs(leg_cor - leg_hoje) <= 0.02)}
	out["criterios"] = crit
	json.dump(out, open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
	print(json.dumps(crit, indent=1, ensure_ascii=False))
	for var in M:
		print(f"\n== {var}")
		for key, r in out["variantes"][var].items():
			if r["preto"] and "|orig:" not in key and r["preto"]["n"] >= 5:
				print(f"{key:40s} n={r['preto']['n']:4d} preto {r['preto']['mediana']:.3f} (p90 {r['preto']['p90']:.3f}) "
					  f"buraco {r['buraco']['mediana']:.3f} esc.desenh {r['escuro_desenhado']['mediana']:.3f} "
					  f"larg {r['largura_preta_mm']['mediana']:.2f} mm gap {r['gap_mm']['mediana']:+.2f} face {r['face_gap_mm']['mediana']:+.2f}")


if __name__ == "__main__":
	sys.exit(main())
