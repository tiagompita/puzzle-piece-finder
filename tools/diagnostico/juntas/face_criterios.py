"""Ronda 2026-12-03 «juntas-desenho»: critérios C1, C2 e C4 (leitura fixada em ``privado/prompts/2026-12-03-juntas-desenho.md``)
a partir de ``juntas.py dados`` e ``juntas.py render --variantes gui,face`` (gui = desligado, face = ligado).

uso (raiz do repo): python tools/diagnostico/juntas/face_criterios.py <cópia> <dados.json> <render.json> <saída.json>
"""
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from analise import grupo  # noqa: E402

LIM_MED = 0.054


def st(v):
	a = np.array(v, float)
	if not len(a):
		return None
	return {"n": int(len(a)), "mediana": round(float(np.median(a)), 4), "p90": round(float(np.percentile(a, 90)), 4),
			"p99": round(float(np.percentile(a, 99)), 4), "max": round(float(a.max()), 4)}


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, dados, rend, saida = argv
	d = json.load(open(dados, encoding="utf-8"))
	S = {(s["a"], s["b"]): s for s in d["juntas"]}
	M = collections.defaultdict(dict)
	for m in json.load(open(rend, encoding="utf-8"))["medidas"]:
		M[m["variante"]][(m["a"], m["b"])] = m
	off, on = M["gui"], M["face"]
	keys = sorted(set(off) & set(on))

	def ceu(s, r0=1, r1=14):
		return all(r0 <= c[0] <= r1 for c in s["cells"])

	def zona(s):
		return "ceu" if ceu(s) else s["zona"]

	out = {"n_juntas": len(keys)}
	# C1 (a)(b)
	c1 = {}
	ok_a = ok_b = True
	for g, k in (("soltas", 0), ("soltas", 1), ("soltas", 2), ("legado_mesma_secao", 1)):
		ks = [key for key in keys if ceu(S[key]) and grupo(S[key]) == g and S[key]["k"] == k]
		a, b = st([off[x]["preto"] for x in ks]), st([on[x]["preto"] for x in ks])
		row = {"desligado": a, "ligado": b}
		if b is not None:
			row["a_ok"] = bool(b["mediana"] <= LIM_MED)
			row["b_ok"] = bool(b["p90"] <= a["p90"])
			ok_a &= row["a_ok"]
			ok_b &= row["b_ok"]
		c1[f"ceu|{g}|k{k}"] = row
	# C1 (c)
	grp = collections.defaultdict(list)
	for key in keys:
		s = S[key]
		grp[f"{zona(s)}|{grupo(s)}|k{s['k']}"].append(key)
	piores = []
	ok_c = True
	tab_c = {}
	for gk, ks in sorted(grp.items()):
		a, b = st([off[x]["preto"] for x in ks]), st([on[x]["preto"] for x in ks])
		tab_c[gk] = {"n": a["n"], "desligado": a["mediana"], "ligado": b["mediana"], "p90_desl": a["p90"], "p90_lig": b["p90"]}
		if a["n"] >= 20 and b["mediana"] > a["mediana"] + 0.01:
			ok_c = False
			piores.append(gk)
	c1["c_tabela"] = tab_c
	c1["c_piores"] = piores
	# C1 (d) nuvens do «Encaixa»
	from src.desenho import face as F
	from src.projeto.state import Project
	pr = Project.open(copia)
	nuv = {}
	ok_d = True
	pecas = set()
	for k in (0, 1, 2):
		ks = [key for key in keys if ceu(S[key], 7, 12) and grupo(S[key]) == "soltas" and S[key]["k"] == k]
		for x in ks:
			pecas.update(x)
		a, b = st([off[x]["preto"] for x in ks]), st([on[x]["preto"] for x in ks])
		row = {"desligado": a, "ligado": b}
		if b is not None:
			row["a_ok"] = bool(b["mediana"] <= LIM_MED)
			row["b_ok"] = bool(b["p90"] <= a["p90"])
			ok_d &= row["a_ok"] and row["b_ok"]
		nuv[f"k{k}"] = row
	claras = prud = 0
	sect_med = sect_tot = 0
	for pid in pecas:
		e = F.piece_face(pr, pid)
		if e is None:
			continue
		if e["light"]:
			claras += 1
		else:
			prud += 1
	nuv["pecas"] = {"n": len(pecas), "claras_largura_medida": claras, "largura_prudente": prud,
					"maioria_prudente": bool(prud > claras)}
	c1["nuvens"] = nuv
	c1["ok"] = {"a": ok_a, "b": ok_b, "c": ok_c, "d_nuvens": ok_d}
	out["C1"] = c1
	# C2
	h = [on[x]["buraco"] for x in keys]
	c2 = st(h)
	c2["frac_acima_001"] = round(float(np.mean(np.array(h) > 0.01)), 4)
	c2["desligado"] = st([off[x]["buraco"] for x in keys])
	c2["ok"] = bool(c2["mediana"] == 0 and c2["p99"] <= 0.01 and c2["max"] <= 0.05 and c2["frac_acima_001"] <= 0.01)
	c2["piores"] = sorted(((on[x]["buraco"], list(x), S[x]["cells"], zona(S[x]), grupo(S[x]), S[x]["k"]) for x in keys),
						  reverse=True)[:15]
	out["C2"] = c2
	# C4
	ks = [key for key in keys if ceu(S[key]) and grupo(S[key]) == "legado_mesma_secao" and S[key]["k"] == 1]
	a, b = st([off[x]["preto"] for x in ks]), st([on[x]["preto"] for x in ks])
	ks_all = [key for key in keys if grupo(S[key]) == "legado_mesma_secao"]
	out["C4"] = {"ceu_legado_k1": {"desligado": a, "ligado": b}, "ok": bool(b["mediana"] <= a["mediana"]),
				 "todas_zonas_legado": {"desligado": st([off[x]["preto"] for x in ks_all]),
										"ligado": st([on[x]["preto"] for x in ks_all])}}
	with open(saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	resumo = {"C1": {k: v for k, v in c1.items() if k not in ("c_tabela",)}, "C2": {k: v for k, v in c2.items() if k != "piores"},
			  "C4": out["C4"]}
	print(json.dumps(resumo, indent=1, ensure_ascii=False))


if __name__ == "__main__":
	sys.exit(main())
