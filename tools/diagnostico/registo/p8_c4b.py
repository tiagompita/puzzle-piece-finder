"""Ronda 2026-12-03 «regras + redigitalizar»: critério C4b (R4 com «pool mudou», a pausa por lugar que o código liga),
fixado em privado/prompts/2026-12-03-regras-redigitalizar.md antes desta medição.

Só leitura numa CÓPIA. Usa as funções do produto (``fit.rejection_history`` / ``fit.place_pause`` /
``fit.previsoes_top3``) sobre cada prefixo do log. Decisões = ``hole_confirmed`` / ``hole_rejected`` de origem ``buraco``
não desfeitas (as do ``p4_pausas.py``, R4a); bloqueada = o lugar estava em pausa no prefixo ``events[:i]``.

* R4 (sem «pool mudou»): a mesma função sem as saídas (sem ``piece_added``, sem colocações, sem top3) — tem de dar as 13
  bloqueadas do ``p4_pausas.json`` (validação da definição de «última vizinha nova»);
* R4b (com «pool mudou»): a do produto;
* (iii) pausas de regra: a simulação V0 do ``p4`` sem as decisões bloqueadas por R4b e sem pausa no ``fim_zona`` /
  ``testar_3``.

uso: python tools/diagnostico/registo/p8_c4b.py <cópia> <saída.json>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
import p4_pausas as P4  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.projeto.state import Project  # noqa: E402

OFF = ("fim_zona", "testar_3")


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	pr = Project.open(copia)
	evs = K.load_log(copia)
	gone = K.undone_decisions(evs)
	rot_bad = K.rotation_failures(evs)
	top3_of = F.previsoes_top3(pr)
	rows = []
	for i, e in enumerate(evs):
		if e.get("action") not in ("hole_confirmed", "hole_rejected") or i in gone or e.get("origin") != "buraco" or not e.get("cell"):
			continue
		cell = tuple(e["cell"])
		hist = F.rejection_history(evs[:i])
		pb = F.place_pause(hist, cell, top3_of)
		bare = dict(hist, added=[], placed={}, rej={c: [dict(r, top3=None) for r in v] for c, v in hist["rej"].items()})
		p0 = F.place_pause(bare, cell)
		rows.append({"i": i, "t": e.get("t"), "cell": list(cell), "piece": e.get("piece"), "regra": e.get("regra") or e.get("confianca"),
					 "ok": e["action"] == "hole_confirmed", "R4": p0 is not None, "R4b": pb is not None,
					 "recusas": (pb or p0 or {}).get("recusas")})
	r4 = [x for x in rows if x["R4"]]
	r4b = [x for x in rows if x["R4b"]]
	ok4 = [x for x in r4 if x["ok"]]
	ok4b_of_r4 = [x for x in ok4 if x["R4b"]]
	prec_b = (sum(1 for x in r4b if x["ok"]) / len(r4b)) if r4b else None
	# (iii): V0 sobre a sequência sem as decisões bloqueadas por R4b; fim_zona e testar_3 sem pausa
	blocked = {x["i"] for x in r4b}
	dec = {r: [] for r in F.SUGGESTION_RULES}
	resumes = {r: [] for r in F.SUGGESTION_RULES}
	for i, e in enumerate(evs):
		if e.get("action") == "holes_alta_resumed":
			resumes[F._resume_rule(e)].append(i)
			continue
		if e.get("action") not in ("hole_confirmed", "hole_rejected") or i in gone or i in blocked:
			continue
		for r in F.SUGGESTION_RULES:
			if F._rule_decision(e, r):
				dec[r].append((i, e["action"] == "hole_confirmed" and i not in rot_bad, tuple(e["cell"]) if e.get("cell") else None))
	pausas = {}
	for r in F.SUGGESTION_RULES:
		if not dec[r] or r in OFF:
			continue
		eps, _b = P4.simulate(dec[r], resumes[r], r, "V0")
		if eps:
			pausas[r] = [{"disparo_i": ep["disparo_i"], "t": evs[ep["disparo_i"]].get("t")} for ep in eps]
	n_pausas = sum(len(v) for v in pausas.values())
	out = {
		"R4": {"n": len(r4), "acertos": len(ok4), "bloqueadas": [x for x in r4]},
		"R4b": {"n": len(r4b), "acertos": sum(1 for x in r4b if x["ok"]), "precisao": (round(prec_b, 3) if prec_b is not None else None),
				"bloqueadas": r4b},
		"C4b": {"i": {"n": len(r4b), "precisao": prec_b, "passa": bool(len(r4b) >= 5 and prec_b is not None and prec_b <= 1 / 3)},
				"ii": {"certas_R4": len(ok4), "certas_R4_que_R4b_bloqueia": len(ok4b_of_r4), "passa": len(ok4b_of_r4) <= 2},
				"iii": {"pausas_de_regra": n_pausas, "por_regra": pausas, "hoje": 3, "passa": n_pausas <= 3}},
	}
	K.write_json(saida, out)
	print("R4 (sem pool):", len(r4), "bloqueadas,", len(ok4), "certas")
	for x in r4:
		print("   ", x["t"], x["cell"], x["piece"], x["regra"], "certa" if x["ok"] else "errada", "| R4b", "bloqueia" if x["R4b"] else "liberta")
	print("R4b:", len(r4b), "bloqueadas,", out["R4b"]["acertos"], "certas, precisão", out["R4b"]["precisao"])
	for x in r4b:
		if not x["R4"]:
			print("    só R4b:", x["t"], x["cell"], x["piece"], x["regra"], x["ok"])
	print("C4b", out["C4b"])


if __name__ == "__main__":
	main()
