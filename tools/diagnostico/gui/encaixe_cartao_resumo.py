"""Resumo de ``encaixe_cartao.py`` (ronda 2026-12-01, ponto A): fração de cliques com o cartão seguinte visível ≤ 1 s,
mediana / p90 / máximo por versão, decomposição (medianas) e diferença por par (bootstrap das medianas por par).

Uso: ``python tools/diagnostico/gui/encaixe_cartao_resumo.py <entrada.json> [<saída.json>]``."""
import json
import sys

import numpy as np


def q(v, p):
	v = [x for x in v if x is not None]
	return round(float(np.percentile(v, p)), 3) if v else None


def main():
	d = json.load(open(sys.argv[1], encoding="utf-8"))
	cols = ("visivel_s", "post_s", "post_segundos_srv", "consulta_s", "ranking_sse_s", "ranking_segundos", "suspeitas_sse_s",
			"montar_fim_s", "montar_dur_s", "desenho_s")
	out = {"espera_s": d.get("espera_s"), "versoes": {}, "pares": []}
	by = {}
	for r in d["corridas"]:
		by.setdefault(r["versao_codigo"], []).append(r)
	for v, runs in by.items():
		cl = [c for r in runs for c in r["cliques"]]
		vis = [c["visivel_s"] for c in cl if c.get("visivel_s") is not None]
		o = {"corridas": len(runs), "cliques": len(cl), "le_1s": sum(1 for x in vis if x <= 1.0),
			 "frac_le_1s": round(sum(1 for x in vis if x <= 1.0) / len(vis), 3) if vis else None,
			 "cartao_antes_do_post": sum(1 for c in cl if c.get("cartao_antes_do_post")),
			 "ranking_especulativo": sum(1 for c in cl if c.get("ranking_especulativo"))}
		for k in cols:
			o[k] = {"mediana": q([c.get(k) for c in cl], 50), "p90": q([c.get(k) for c in cl], 90),
					"max": q([c.get(k) for c in cl], 100)}
		out["versoes"][v] = o
	pares = {}
	for r in d["corridas"]:
		pares.setdefault(r["par"], {})[r["versao_codigo"]] = r
	rng = np.random.default_rng(1)
	diffs = []
	for i, p in sorted(pares.items()):
		if "antes" in p and "depois" in p:
			a = np.median([c["visivel_s"] for c in p["antes"]["cliques"] if c.get("visivel_s") is not None])
			b = np.median([c["visivel_s"] for c in p["depois"]["cliques"] if c.get("visivel_s") is not None])
			diffs.append(b - a)
			out["pares"].append({"par": i, "antes_mediana": round(float(a), 3), "depois_mediana": round(float(b), 3)})
	if diffs:
		bs = [np.median(rng.choice(diffs, len(diffs))) for _ in range(10000)]
		out["dif_mediana_pares"] = round(float(np.median(diffs)), 3)
		out["ic95"] = [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
	s = json.dumps(out, ensure_ascii=False, indent=1)
	if len(sys.argv) > 2:
		open(sys.argv[2], "w", encoding="utf-8").write(s)
	print(s)


if __name__ == "__main__":
	main()
