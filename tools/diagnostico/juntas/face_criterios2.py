"""Ronda 2026-12-03 «juntas-posicao»: C2 (limite novo) e C3(c) das duas tabelas prudentes, lidos como fixado em
``privado/prompts/2026-12-03-juntas-posicao.md``. C1 e C4 continuam a sair de ``face_criterios.py`` (igual à ronda anterior);
o «ok» do C2 que esse guião imprime é o limite antigo (1 %) e não conta nesta ronda.

C2: todas as juntas medidas, ligado vs desligado (mesma cópia, mesmo código): (i) mediana ligada = 0; (ii) fração com
buraco > 0,01 ligada ≤ desligada; (iii) p99 ligado ≤ p99 desligado; (iv) máximo ligado ≤ máximo desligado; (v) (ii)–(iv)
também só no céu (as duas células nas filas 1–14).

uso (raiz do repo): python tools/diagnostico/juntas/face_criterios2.py <dados.json> <render.json> <calibração.json> <saída.json>
"""
import collections
import json
import sys

import numpy as np

sys.path.insert(0, ".")
from src.desenho import face as F  # noqa: E402


def st(v):
	a = np.array(v, float)
	return {"n": int(len(a)), "mediana": round(float(np.median(a)), 4), "p99": round(float(np.percentile(a, 99)), 4),
			"max": round(float(a.max()), 4), "frac_acima_001": round(float(np.mean(a > 0.01)), 4)}


def c2_block(off, on):
	a, b = st(off), st(on)
	ok = {"ii_frac": b["frac_acima_001"] <= a["frac_acima_001"], "iii_p99": b["p99"] <= a["p99"], "iv_max": b["max"] <= a["max"]}
	return {"desligado": a, "ligado": b, "ok": ok}


def main(argv=None):
	argv = argv or sys.argv[1:]
	dados, rend, calib, saida = argv
	d = json.load(open(dados, encoding="utf-8"))
	S = {(s["a"], s["b"]): s for s in d["juntas"]}
	M = collections.defaultdict(dict)
	for m in json.load(open(rend, encoding="utf-8"))["medidas"]:
		M[m["variante"]][(m["a"], m["b"])] = m
	off, on = M["gui"], M["face"]
	keys = sorted(set(off) & set(on))
	ceu = [k for k in keys if all(1 <= c[0] <= 14 for c in S[k]["cells"])]
	todas = c2_block([off[k]["buraco"] for k in keys], [on[k]["buraco"] for k in keys])
	so_ceu = c2_block([off[k]["buraco"] for k in ceu], [on[k]["buraco"] for k in ceu])
	i_ok = todas["ligado"]["mediana"] == 0
	ok = bool(i_ok and all(todas["ok"].values()) and all(so_ceu["ok"].values()))
	piores = sorted(((on[k]["buraco"], off[k]["buraco"], list(k), S[k]["cells"], S[k]["k"]) for k in keys), reverse=True)[:15]
	pior_dif = sorted(((on[k]["buraco"] - off[k]["buraco"], list(k), S[k]["cells"]) for k in keys), reverse=True)[:10]
	cal = json.load(open(calib, encoding="utf-8"))
	p10, p10e = cal["reto"]["p10"], cal["enc"]["p10"]
	c3c = {"w_prud": list(F.FACE_W_PRUD), "w_prud_enc": list(F.FACE_W_PRUD_ENC), "p10_reto": p10, "p10_enc": p10e,
		   "ok_reto": all(w <= max(0.0, p - F.FACE_MARGEM_MM) + 1e-9 for w, p in zip(F.FACE_W_PRUD, p10)),
		   "ok_enc": all(w <= max(0.0, p - F.FACE_MARGEM_MM) + 1e-9 for w, p in zip(F.FACE_W_PRUD_ENC, p10e)),
		   "sectores_p10_abaixo_da_margem": [i for i, p in enumerate(p10) if p < F.FACE_MARGEM_MM]}
	out = {"C2": {"todas": todas, "ceu": so_ceu, "i_mediana_zero": i_ok, "ok": ok, "piores": piores,
				  "maiores_pioras": pior_dif},
		   "C3c": c3c}
	with open(saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({"C2": {k: v for k, v in out["C2"].items() if k not in ("piores", "maiores_pioras")}, "C3c": c3c},
					 indent=1, ensure_ascii=False))


if __name__ == "__main__":
	sys.exit(main())
