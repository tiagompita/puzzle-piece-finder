"""Ronda 2026-12-01 «nível a testar»: o que cada faixa dá hoje numa cópia, e a prova de que «alta» / «1 vizinha» não mudam.

Só leitura numa cópia (``tools/diagnostico/gui/guarda.py``). Corre :func:`src.encaixe.fit.rank_all` três vezes na mesma cópia:

* «antes»: o nível «a testar» desligado (``testar_off`` = todas as faixas: o comportamento de ``5853fdd``);
* «por omissão»: as faixas que o leave-one-out ligou;
* «todas»: as cinco faixas ligadas (só para contar o que cada faixa daria).

Compara as sugestões ``alta`` e ``uma_vizinha`` (buraco, peça) entre as três; conta por faixa os buracos com a regra e as
sugestões mostradas (1.ª coerente com a afetação); conta os lugares com a frase «provavelmente ainda não foi digitalizada»
por zona e m. No fim, o Montar do servidor sobre a cópia (``Gui.montar_json``): cartões por tipo e decisão.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201_faixas.py <cópia> <saída.json>
"""
import collections
import dataclasses
import json
import os
import sys
import tempfile
import time

from src.encaixe import fit as F
from src.projeto.state import Project


def shown(holes, rules):
	return {r: sorted((tuple(s["hole"]["cell"]), s["candidate"]["id"]) for s in F.suggestions(holes, r)) for r in rules}


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	base = F.calibration(pr)
	cache = F._Cache(pr, base)
	runs = {"antes": dataclasses.replace(base, testar_off=F.TESTAR_RULES), "omissao": base,
			"todas": dataclasses.replace(base, testar_off=())}
	res, out = {}, {"calib": base.to_dict(), "runs": {}}
	for name, cal in runs.items():
		cache.calib = cal
		r = F.rank_all(pr, calib=cal, cache=cache)
		res[name] = r
		holes = r["holes"]
		sug = shown(holes, F.SUGGESTION_RULES)
		by = collections.Counter(h.get("sugestao") for h in holes if "error" not in h)
		out["runs"][name] = {"n_buracos": r["n_holes"], "n_pool": r["n_pool"],
							 "com_regra": {k: by.get(k, 0) for k in F.SUGGESTION_RULES},
							 "mostradas": {k: len(v) for k, v in sug.items()}, "sugestoes": {k: v for k, v in sug.items() if v}}
		print(name, out["runs"][name]["com_regra"], out["runs"][name]["mostradas"], f"({time.time() - t0:.0f} s)", flush=True)
	a = out["runs"]
	same = {k: a["antes"]["sugestoes"].get(k, []) == a[x]["sugestoes"].get(k, []) for x in ("omissao", "todas") for k in ("alta", "uma_vizinha")}
	out["alta_uma_iguais"] = {f"{k}": all(a["antes"]["sugestoes"].get(k, []) == a[x]["sugestoes"].get(k, []) for x in ("omissao", "todas"))
							  for k in ("alta", "uma_vizinha")}
	print("alta / uma_vizinha iguais:", out["alta_uma_iguais"], same)
	# ausente provável, por zona e m (a frase é por zona com dE_p90)
	aus = collections.Counter()
	for h in res["omissao"]["holes"]:
		if h.get("ausente_provavel"):
			aus[(F.zone_of(h["cell"], pr.profile), h["m"])] += 1
	out["ausente_provavel"] = {f"{z} m={m}": n for (z, m), n in sorted(aus.items())}
	print("ausente_provavel:", out["ausente_provavel"])
	# as sugestões «a testar» de hoje com os números do buraco (para a folha de contacto)
	rows = []
	for h in res["todas"]["holes"]:
		if h.get("sugestao") in F.TESTAR_RULES and h.get("candidates"):
			c0 = h["candidates"][0]
			rows.append({"cell": list(h["cell"]), "regra": h["sugestao"], "m": h["m"], "d1": round(h["d1"], 3), "margem": round(h["margin"], 3),
						 "c0": c0["id"], "lote": c0.get("lote"), "n": c0.get("n_no_lote"), "rot": c0["rot"], "theta": c0.get("theta_deg"),
						 "atribuida": h.get("assigned"), "mostrada": h.get("assigned") in (None, c0["id"])})
	out["testar_hoje"] = rows
	# o Montar do servidor (cartões por tipo / decisão)
	from src.interface import server as S
	tmp = tempfile.mkdtemp(prefix="ppf_faixas_")
	gui = S.Gui(argv[0], prepare=False, use_image=True, uploads=os.path.join(tmp, "up"), log=None, queue=False)
	try:
		gui.holes_json(wait=True)
		m = gui.montar_json()
		out["montar"] = {"total": m["total"], "n_testar": m.get("n_testar"), "em_pausa_testar": m.get("em_pausa_testar"),
						 "por_decisao": dict(collections.Counter(f"{it['tipo']}:{it.get('decision')}" for it in m["itens"])),
						 "testar": [{"piece": it["piece"], "cell": it["cell"], "decision": it["decision"], "lote": it["lote"], "n": it["n_no_lote"]}
									for it in m["itens"] if it.get("a_testar")]}
		print("montar:", out["montar"]["por_decisao"])
	finally:
		gui.stop() if hasattr(gui, "stop") else None
	out["segundos"] = round(time.time() - t0, 1)
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
	main()
