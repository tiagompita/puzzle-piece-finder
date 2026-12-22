"""Ronda 2026-11-30 «céu, regra (a)»: o que o código novo mostra hoje, antes/depois das duas correções.

Só leitura numa cópia de ``projects/<id>`` (feita por ``tools/diagnostico/gui/guarda.py``). Corre :func:`src.encaixe.fit.rank_all`
(o ranking do servidor, afetação conjunta ligada) duas vezes na mesma cópia:

* «antes»: o comportamento de ``f82018a`` emulado (afetação só por ``J``, sem camadas; pose do molde só de
  :func:`src.desenho.render.initial_theta`; nenhuma regra ``uma_vizinha``);
* «depois»: o código desta ronda (afetação por camadas, :func:`src.encaixe.fit.placed_theta`, regra ``uma_vizinha``).

Critérios fixados antes de medir (``privado/prompts/2026-11-30-ceu-regra-a.md``): C1 as duas «alta» (3,51) → P1471 e
(6,15) → P1342 voltam; C2 15–19 lugares do céu com sugestão «1 vizinha»; C3 (6,60) passa a buraco com P0099 e (5,59) a 2
vizinhas.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1130r_regra_a.py <cópia> <saída.json>
"""
import json
import sys
import time

from src.encaixe import fit as F
from src.desenho import render
from src.projeto.state import Project

CEU_ROWS = (1, 14)


def _old_assign(results):
	"""``fit.assign`` de f82018a: ganancioso por J (desempate: mais vizinhas), sem camadas."""
	pairs = []
	for h, r in enumerate(results):
		if "error" in r:
			continue
		for e in r.get("ranking", []):
			pairs.append((round(float(e["J"]), 6), -int(r.get("m", 0)), h, e["id"]))
	pairs.sort()
	hole_of, piece_of = {}, {}
	for _J, _m, h, pid in pairs:
		if h in hole_of or pid in piece_of:
			continue
		hole_of[h], piece_of[pid] = pid, h
	out = {}
	for h, r in enumerate(results):
		if "error" in r:
			continue
		r["assigned"] = hole_of.get(h)
		if r["assigned"] is not None:
			out[tuple(r["cell"])] = r["assigned"]
		for c in r.get("candidates", []):
			other = piece_of.get(c["id"])
			c["melhor_para"] = (None if other is None or other == h else tuple(results[other]["cell"]))
	return out


def _resumo(res, pr):
	holes = res["holes"]
	ceu = lambda c: CEU_ROWS[0] <= int(c[0]) <= CEU_ROWS[1]
	alta = F.suggestions(holes, F.REGRA_ALTA)
	uma = F.suggestions(holes, F.REGRA_UMA_VIZINHA) if any(h.get("sugestao") for h in holes) else []
	byc = {tuple(h["cell"]): h for h in holes}

	def cell(c):
		h = byc.get(c)
		if h is None:
			return {"buraco": False}
		return {"buraco": True, "m": h["m"], "vizinhas": [s["piece"] for s in h.get("sides", [])], "confianca": h["confidence"],
				"sugestao": h.get("sugestao"), "d1": h.get("d1"), "margem": h.get("margin"),
				"top1": (h["candidates"][0]["id"] if h.get("candidates") else None), "atribuida": h.get("assigned")}
	n_uma_raw = sum(1 for h in holes if h.get("sugestao") == F.REGRA_UMA_VIZINHA)
	return {
		"n_buracos": len(holes), "n_soltas": res["n_pool"],
		"por_confianca": {k: sum(1 for h in holes if h["confidence"] == k) for k in F.CONFIDENCES},
		"m1_media_ceu": sum(1 for h in holes if h["m"] == 1 and h["confidence"] == "media" and ceu(h["cell"])),
		"alta_mostradas": [{"cell": list(s["hole"]["cell"]), "piece": s["candidate"]["id"]} for s in alta],
		"uma_regra_total": n_uma_raw,
		"uma_mostradas_total": len(uma),
		"uma_mostradas_ceu": sum(1 for s in uma if ceu(s["hole"]["cell"])),
		"uma_mostradas": [{"cell": list(s["hole"]["cell"]), "piece": s["candidate"]["id"], "margem": round(s["hole"]["margin"], 3),
						   "d1": round(s["hole"]["d1"], 3)} for s in uma],
		"uma_conflito": [list(h["cell"]) for h in holes if h.get("sugestao") == F.REGRA_UMA_VIZINHA
						 and h.get("assigned") not in (None, h["candidates"][0]["id"])],
		"celulas": {f"{c[0]},{c[1]}": cell(c) for c in ((3, 51), (6, 15), (7, 20), (7, 18), (6, 60), (5, 59), (5, 60))},
	}


def main(argv=None):
	argv = argv or sys.argv[1:]
	path, outp = argv[0], argv[1]
	pr = Project.open(path)
	cache = F._Cache(pr, F.calibration(pr))
	out = {"calib": cache.calib.to_dict(), "p0099": {"theta_log": pr.piece("P0099").theta_deg,
													  "initial_theta": render.initial_theta(pr, "P0099"),
													  "placed_theta": F.placed_theta(pr, "P0099")}}
	# antes
	new_assign, new_placed, new_cal = F.assign, F.placed_theta, cache.calib.margin_one
	F.assign = _old_assign
	F.placed_theta = lambda project, pid, rc=None: render.initial_theta(project, pid, rc)
	cache.calib.margin_one = None
	t0 = time.time()
	try:
		res = F.rank_all(pr, calib=cache.calib, cache=cache)
	finally:
		F.assign, F.placed_theta = new_assign, new_placed
		cache.calib.margin_one = new_cal
	out["antes"] = dict(_resumo(res, pr), segundos=round(time.time() - t0, 1))
	t0 = time.time()
	res = F.rank_all(pr, calib=cache.calib, cache=cache)
	out["depois"] = dict(_resumo(res, pr), segundos=round(time.time() - t0, 1))
	json.dump(out, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
	for k in ("antes", "depois"):
		r = out[k]
		print(k, {x: r[x] for x in ("n_buracos", "por_confianca", "m1_media_ceu", "alta_mostradas", "uma_regra_total",
									"uma_mostradas_total", "uma_mostradas_ceu", "uma_conflito")})
		for c, v in r["celulas"].items():
			print("   ", c, v)
	print("P0099", out["p0099"])


if __name__ == "__main__":
	main()
