"""Ponto 4 da ronda 2026-12-03: pausas de hoje e a regra R4 «pausa pela causa» (critério C4 em
privado/prompts/2026-12-03-registo.md).

Só leitura do log (nada do ranking). Decisões = as de ``fit.rule_counter`` (``hole_confirmed`` / ``hole_rejected``,
origem ``buraco``, rank 1; ``alta`` pela confiança, as outras pela ``regra``), sem as desfeitas, com «lugar certo,
rotação errada» a contar como falha (como hoje).

* **Hoje (V0):** janela das últimas 20 decisões desde o último ``holes_alta_resumed`` da regra; pausa com >= k falhas
  (3; 9 no ``fim_zona``). Episódios: disparo → reativação real. Por episódio: precisão da janela que disparou e das 20
  decisões seguintes da regra depois de reativada; «justa» se esta < 1 − k/20 (tolerância da regra).
* **R4 (a) por lugar:** uma decisão num lugar com >= 2 recusas em pé (qualquer regra e origem) feitas depois da última
  vizinha que o lugar ganhou fica bloqueada. **(b) por regra:** como V0, mas as recusas da janela contam por lugar distinto.
  Simulação: depois de um disparo, as decisões observadas dessa regra ficam bloqueadas até ao ``holes_alta_resumed`` real
  seguinte da regra.

uso: python tools/diagnostico/registo/p4_pausas.py <cópia> <saída.json>
"""
import collections
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.projeto.state import Project  # noqa: E402


def kmax(rule):
	return F.RULE_MAX_FALHAS.get(rule, F.ALTA_MAX_FALHAS)


def binom_tail(n, p, k):
	return sum(math.comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(k, n + 1))


def simulate(dec, resumes, rule, variant):
	"""dec: [(i, ok, cell)] da regra; resumes: índices dos holes_alta_resumed da regra. Devolve episódios e bloqueadas."""
	k = kmax(rule)
	win, eps, blocked = [], [], []
	paused_since = None
	ri = 0
	for i, ok, cell in dec:
		while ri < len(resumes) and resumes[ri] < i:
			if paused_since is not None:
				eps[-1]["reativada_i"] = resumes[ri]
			paused_since = None
			win = []
			ri += 1
		if paused_since is not None:
			blocked.append((i, ok, cell))
			continue
		win.append((i, ok, cell))
		win = win[-F.ALTA_JANELA:]
		if variant == "V0":
			bad = sum(1 for _i, o, _c in win if not o)
		else:
			bad = len({c for _i, o, c in win if not o})
		if bad >= k:
			paused_since = i
			eps.append({"disparo_i": i, "janela_acertos": sum(1 for x in win if x[1]), "janela_n": len(win),
						"falhas_contadas": bad, "reativada_i": None})
	return eps, blocked


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	pr = Project.open(copia)
	evs = K.load_log(copia)
	gone = K.undone_decisions(evs)
	rot_bad = K.rotation_failures(evs)
	rp = K.replay(evs, pr.profile)
	# neighbour gains per cell
	gains = collections.defaultdict(list)
	for cell, hist in rp["m_hist"].items():
		last = None
		for i, mm in hist:
			if mm is not None and (last is None or mm > last):
				gains[cell].append(i)
			last = mm
	rules = F.SUGGESTION_RULES
	dec = {r: [] for r in rules}
	resumes = {r: [] for r in rules}
	all_rej = collections.defaultdict(list)
	place_block = []
	for i, e in enumerate(evs):
		a = e.get("action")
		if a == "holes_alta_resumed":
			resumes[F._resume_rule(e)].append(i)
			continue
		if a not in ("hole_confirmed", "hole_rejected") or i in gone:
			continue
		cell = tuple(e["cell"]) if e.get("cell") else None
		# R4 (a): standing rejections at this place after its last neighbour gain
		if cell is not None:
			g = [j for j in gains.get(cell, []) if j < i]
			lastg = g[-1] if g else -1
			n_rej = sum(1 for j in all_rej[cell] if j > lastg)
			if n_rej >= 2 and e.get("origin") == "buraco":
				place_block.append({"i": i, "t": e.get("t"), "cell": list(cell), "piece": e.get("piece"),
									"regra": e.get("regra") or e.get("confianca"), "ok": a == "hole_confirmed",
									"recusas_antes": n_rej})
			if a == "hole_rejected":
				all_rej[cell].append(i)
		for r in rules:
			if F._rule_decision(e, r):
				ok = a == "hole_confirmed" and i not in rot_bad
				dec[r].append((i, ok, cell))
	out = {"regras": {}, "R4a_bloqueadas": place_block}
	for r in rules:
		if not dec[r]:
			continue
		e0, b0 = simulate(dec[r], resumes[r], r, "V0")
		e4, b4 = simulate(dec[r], resumes[r], r, "R4")
		k = kmax(r)
		tol = 1 - k / F.ALTA_JANELA
		for ep in e0:
			after = [d for d in dec[r] if ep["reativada_i"] is not None and d[0] > ep["reativada_i"]][:F.ALTA_JANELA]
			ep["depois_n"] = len(after)
			ep["depois_acertos"] = sum(1 for d in after if d[1])
			ep["depois_precisao"] = round(ep["depois_acertos"] / len(after), 3) if after else None
			ep["justa"] = (ep["depois_precisao"] is not None and ep["depois_precisao"] < tol)
			ep["t_disparo"] = evs[ep["disparo_i"]].get("t")
			ep["t_reativada"] = evs[ep["reativada_i"]].get("t") if ep["reativada_i"] is not None else None
			lo = max([x for x in resumes[r] if x < ep["disparo_i"]], default=-1)
			hi = ep["reativada_i"] if ep["reativada_i"] is not None else len(evs)
			ep["r4_tambem"] = any(lo < x["disparo_i"] <= hi for x in e4)
		for ep in e4:
			ep["t_disparo"] = evs[ep["disparo_i"]].get("t")
		n_ok = sum(1 for d in dec[r] if d[1])
		out["regras"][r] = {"decisoes": len(dec[r]), "acertos": n_ok, "precisao": round(n_ok / len(dec[r]), 3), "k": k,
							"tolerancia": tol, "V0": {"episodios": e0, "bloqueadas": [(i, o) for i, o, _c in b0]},
							"R4": {"episodios": e4, "bloqueadas_acertos": sum(1 for _i, o, _c in b4 if o),
								   "bloqueadas_falhas": sum(1 for _i, o, _c in b4 if not o)},
							"P_pausa_janela_com_p_real": round(binom_tail(F.ALTA_JANELA, 1 - n_ok / len(dec[r]), k), 3)}
	pb_ok = sum(1 for x in place_block if x["ok"])
	out["R4a"] = {"n": len(place_block), "acertos": pb_ok, "falhas": len(place_block) - pb_ok,
				  "precisao": round(pb_ok / len(place_block), 3) if place_block else None}
	n0 = sum(len(v["V0"]["episodios"]) for v in out["regras"].values())
	n4 = sum(len(v["R4"]["episodios"]) for v in out["regras"].values())
	justas = [(r, ep["t_disparo"], ep["r4_tambem"]) for r, v in out["regras"].items() for ep in v["V0"]["episodios"] if ep["justa"]]
	out["C4"] = {"i": out["R4a"], "ii": {"pausas_hoje": n0, "pausas_R4": n4, "passa": n4 <= n0},
				 "iii": {"justas": justas, "passa": all(x[2] for x in justas)}}
	out["C4"]["i"]["passa"] = bool(out["R4a"]["n"] >= 5 and out["R4a"]["precisao"] is not None and out["R4a"]["precisao"] <= 1 / 3)
	# after 23:04 (fim_zona resume) - all rules and fim_zona
	t_res = "2026-12-02T23:04:17"
	ires = next(i for i, e in enumerate(evs) if e.get("t", "") >= t_res)
	aft = collections.Counter()
	for r, v in dec.items():
		for i, ok, _c in v:
			if i > ires:
				aft[(r, ok)] += 1
	out["depois_2304"] = {r: {"acertos": aft[(r, True)], "falhas": aft[(r, False)]} for r in rules if aft[(r, True)] + aft[(r, False)]}
	K.write_json(saida, out)
	for r, v in out["regras"].items():
		print(r, "dec", v["decisoes"], "prec", v["precisao"], "k", v["k"], "P(pausa|p real)", v["P_pausa_janela_com_p_real"])
		for ep in v["V0"]["episodios"]:
			print("   V0", ep["t_disparo"], "janela", ep["janela_acertos"], "/", ep["janela_n"], "reativada", ep["t_reativada"],
				  "depois", ep["depois_acertos"], "/", ep["depois_n"], "justa", ep["justa"], "R4 também", ep["r4_tambem"])
		for ep in v["R4"]["episodios"]:
			print("   R4", ep["t_disparo"], "falhas contadas", ep["falhas_contadas"], "/", ep["janela_n"])
		print("   R4 bloqueadas", v["R4"]["bloqueadas_acertos"], "acertos", v["R4"]["bloqueadas_falhas"], "falhas")
	print("R4a", out["R4a"])
	print("C4", out["C4"])
	print("depois 23:04", out["depois_2304"])


if __name__ == "__main__":
	main()
