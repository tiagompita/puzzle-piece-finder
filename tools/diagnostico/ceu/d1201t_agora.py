"""Ronda 2026-12-01 «defeitos da tarde»: o ranking de hoje (código novo) numa cópia: cartões por regra, cartões de
rotação ambígua (R1), buracos tirados pela cadeia sem fecho (R2), faixa ``testar_3`` (E) e buracos m >= 3 com d1 <= t_abs
ainda sem cartão (e porquê).

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201t_agora.py <cópia> <saída.json>
"""
import collections
import json
import sys

from src.encaixe import fit as F
from src.projeto.state import Project


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	calib = F.calibration(pr)
	res = F.rank_all(pr, calib=calib, top=3)
	paused = {r: F.rule_counter(pr, r)["em_pausa"] for r in F.SUGGESTION_RULES}
	cards = {}
	for r in F.SUGGESTION_RULES:
		if r in calib.testar_off or paused[r]:
			continue
		for s in F.suggestions(res["holes"], r):
			cards[tuple(s["hole"]["cell"])] = (r, s["candidate"]["id"], bool(s["candidate"].get("rot_ambigua")))
	por_regra = collections.Counter(v[0] for v in cards.values())
	amb = [{"cell": list(c), "regra": v[0], "piece": v[1]} for c, v in cards.items() if v[2]]
	cadeia = [{"cell": list(h["cell"]), "x": h["cadeia_sem_fecho"], "c0": h["candidates"][0]["id"]} for h in res["holes"] if h.get("cadeia_sem_fecho")]
	m3 = []
	for h in res["holes"]:
		if "error" in h or h["m"] < 3 or h.get("d1") is None or h["d1"] > calib.t_abs:
			continue
		c = tuple(h["cell"])
		m3.append({"cell": list(c), "m": h["m"], "zona": h.get("zone"), "d1": round(h["d1"], 3),
				   "margem": (round(h["margin"], 3) if h.get("margin") else None), "confianca": h["confidence"], "sugestao": h.get("sugestao"),
				   "c0": h["candidates"][0]["id"], "atribuida": h.get("assigned"), "cartao": (list(cards[c]) if c in cards else None)})
	sem = [x for x in m3 if x["cartao"] is None]
	motivo = collections.Counter(("zona" if x["sugestao"] is None and x["confianca"] != "alta" else
								  "afetacao" if x["atribuida"] not in (None, x["c0"]) else "pausa/outro") for x in sem)
	out = {"cartoes_por_regra": dict(por_regra), "cartoes": [[list(c)] + list(v) for c, v in sorted(cards.items())], "pausa": paused, "rot_ambigua": amb, "cadeia_sem_fecho": cadeia,
		   "m3_d1_ok": len(m3), "m3_sem_cartao": sem, "m3_sem_cartao_motivo": dict(motivo)}
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	print(json.dumps({k: v for k, v in out.items() if k != "m3_sem_cartao"}, ensure_ascii=False, default=str))
	for x in sem:
		print("  sem cartão", x)


if __name__ == "__main__":
	main()
