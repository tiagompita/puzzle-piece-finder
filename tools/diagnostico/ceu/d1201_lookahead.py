"""Ronda 2026-12-01 «Encaixa» mais rápido e pensar à frente, ponto B: o lookahead separa top-1 certo de errado melhor do
que a margem? Critérios fixados antes no ficheiro da ronda (``privado/prompts/2026-12-01-encaixe-rapido-lookahead.md``).

Só leitura (abre o projeto, não escreve). Duas fontes de amostras:

1. **Leave-one-out duplo do céu**: cada par de peças colocadas vizinhas (X, Y) com X no céu (zona com ``dE_p90``);
   X e Y saem do tabuleiro; o buraco H = célula de X fica com as vizinhas colocadas de X exceto Y (m >= 1). Pool = soltas
   de hoje + X + Y («Y presente») ou + X («Y ausente»). Top-1 P em H (custo conjunto de hoje), com a sua rotação.
   Rótulo P == X. Só d1 <= ``t_abs``.
2. **Decisões reais do log** (``hole_confirmed`` / ``hole_rejected`` origem ``buraco``, rank 1, regra alta / uma_vizinha /
   testar_*, sem as desfeitas): o estado do log antes da decisão, P = a peça da decisão na rotação do ranking.

Sinais para P posta em H (lado de P virado para cada célula vazia N vizinha de H; melhor solta Q, pool sem P):
(i) fecho de ciclo ΔL = média sobre as N com >= 2 lados (P + colocadas) de d1_N(com P) − d1_N(sem P);
(ii) cadeia C = média sobre as N só com P de d1_N;
(i2) profundidade 2, feixe 3: para cada N, as 3 melhores Q; para cada Q, as células M vizinhas de N (M != H, vazias)
     com >= 2 lados (Q + colocadas): ΔL_M(Q) = d1_M(com Q) − d1_M(sem Q), pool sem P e Q; ΔL2 = média sobre as N com
     alguma M de [ΔL_N(P) (0 se N só tem P) + min_Q média_M ΔL_M(Q)];
combinação: média das ordens percentuais de log(margem) e de −ΔL (sem pesos).

Os custos por lado são os de ``fit.side_costs`` (memorizados por peça e lado), a combinação e as rotações as de
``fit.joint_costs`` (verificado contra ele em ``--verificar``).

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201_lookahead.py <projeto> <saída.json>
"""
import json
import math
import sys
import time

import numpy as np

from src.encaixe import fit
from src.encaixe.especular import SpecProject, cache_view
from src.encaixe.previsoes import LookCtx, LookWorld, _best, auc, lookahead, pct_rank
from src.projeto.state import Project, _replay_model, undone_decisions

BOOT = 2000
SEED = 20261201
RULES = ("alta", "uma_vizinha") + tuple(fit.TESTAR_RULES)


# ---------------------------------------------------------------- costs, world, look-ahead, AUC
# moved to src/encaixe/previsoes.py (ronda registo de previsões, 2026-12-01): the same code, shared with the prediction log
Ctx = LookCtx
World = LookWorld
best = _best


def prec_at(scores, labels, cov):
	k = max(1, int(round(cov * len(scores))))
	o = np.argsort(-np.asarray(scores, float), kind="mergesort")[:k]
	return float(np.mean(np.asarray(labels, bool)[o])), k


def compare(rows, sig, thr_cov, rng):
	"""AUC of signal ``sig`` vs the margin on the rows where it is defined, bootstrap by X, precision at coverages."""
	R = [r for r in rows if r.get(sig) is not None and r["margem"] is not None]
	if not R:
		return {"n": 0}
	y = np.array([r["certo"] for r in R])
	lm = np.log(np.array([r["margem"] for r in R]))
	if sig == "comb":
		s = np.array([r["comb"] for r in R])
	else:
		s = -np.array([r[sig] for r in R], float)
	out = {"n": len(R), "n_errados": int((~y).sum()), "n_pecas": len({r["X"] for r in R})}
	a_s, a_m = auc(s, y), auc(lm, y)
	out["auc"], out["auc_margem"] = a_s, a_m
	if a_s is not None and a_m is not None:
		groups = {}
		for i, r in enumerate(R):
			groups.setdefault(r["X"], []).append(i)
		keys = list(groups)
		diffs = []
		for _ in range(BOOT):
			pick = rng.integers(0, len(keys), len(keys))
			ix = np.concatenate([groups[keys[k]] for k in pick])
			a1, a0 = auc(s[ix], y[ix]), auc(lm[ix], y[ix])
			if a1 is not None and a0 is not None:
				diffs.append(a1 - a0)
		if diffs:
			out["dif"] = round(a_s - a_m, 4)
			out["ic95_dif"] = [round(float(np.percentile(diffs, 2.5)), 4), round(float(np.percentile(diffs, 97.5)), 4)]
	cov_rule = float(np.mean([r["margem"] >= thr_cov(r["m"]) for r in R]))
	out["cobertura_regra"] = round(cov_rule, 3)
	for name, cov in (("regra", cov_rule), ("50", 0.5), ("80", 0.8)):
		if cov <= 0:
			continue
		ps, k = prec_at(s, y, cov)
		pm, _ = prec_at(lm, y, cov)
		out[f"prec_{name}"] = {"k": k, "sinal": round(ps, 4), "margem": round(pm, 4)}
	return out


def passes(prim, aus):
	if not prim.get("n") or prim.get("auc") is None or "ic95_dif" not in prim:
		return False, "sem dados (sem errados ou sem sinal)"
	a = prim["dif"] >= 0.03 and prim["ic95_dif"][0] > 0
	b = ("prec_regra" in prim) and prim["prec_regra"]["sinal"] >= prim["prec_regra"]["margem"]
	c = aus.get("auc") is None or aus["auc"] >= 0.5
	why = []
	if not a:
		why.append(f"(a) AUC − margem {prim['dif']:+.3f}, IC [{prim['ic95_dif'][0]:+.3f}, {prim['ic95_dif'][1]:+.3f}]")
	if not b:
		why.append("(b) precisão à cobertura da regra abaixo da margem")
	if not c:
		why.append(f"(c) AUC com Y ausente {aus.get('auc')}")
	return (a and b and c), "; ".join(why) or "passa"


# ---------------------------------------------------------------- samples
def loo_samples(pr, ctx, pool0, sky, fonte):
	t_abs = ctx.calib.t_abs
	out = []
	for X in sky:
		if X not in ctx.pos:
			continue
		H = tuple(pr.piece(X).celula)
		for d in fit.DIRS:
			nb = (H[0] + fit.STEP[d][0], H[1] + fit.STEP[d][1])
			if not pr.profile.in_grid(*nb):
				continue
			b = pr.board[nb]
			Y = b.get("peca_id")
			if b["estado"] != "colocada" or not Y or Y not in ctx.pos:
				continue
			world = World(ctx, removed=(X, Y))
			sides = world.placed_sides(H)
			if not sides:
				continue
			J, rot = ctx.joint(sides, world.f_req(H))
			for estrato, extra in (("Y_presente", (X, Y)), ("Y_ausente", (X,))):
				idx = np.array(sorted({ctx.pos[p] for p in pool0 if p in ctx.pos} | {ctx.pos[p] for p in extra}))
				d1, d2, mg, order = best(J, idx)
				if d1 is None or d1 > t_abs:
					continue
				P = ctx.pa.ids[order[0]]
				sig = lookahead(ctx, world, H, P, int(rot[order[0]]), idx)
				out.append(dict(sig, X=X, Y=Y, P=P, certo=(P == X), m=len(sides), d1=d1, d2=d2, margem=mg,
								fonte=fonte.get(X), estrato=estrato))
	return out


def log_samples(pr, base_cache, calib, events):
	"""Real decisions: state before each one, the decided piece P in its ranking rotation."""
	gone = undone_decisions(events)
	out = []
	for i, e in enumerate(events):
		if i in gone or e.get("action") not in ("hole_confirmed", "hole_rejected") or e.get("origin") != "buraco":
			continue
		if e.get("rank") is None or int(e["rank"]) != 1:
			continue
		regra = "alta" if e.get("confianca") == "alta" else e.get("regra")
		if regra not in RULES:
			continue
		sp = SpecProject(pr, events=events[:i])
		sp.model = _replay_model(events[:i], pr.profile)
		cache = cache_view(base_cache, sp)
		ids = fit.pool_ids(sp)
		P = e["piece"]
		if P not in ids:
			ids = sorted(set(ids) | {P})
		items = fit.pool_items(sp, pieces=ids, cache=cache)
		ctx = Ctx(sp, calib, cache, items)
		if P not in ctx.pos:
			continue
		H = tuple(e["cell"])
		world = World(ctx)
		sides = world.placed_sides(H)
		if not sides:
			continue
		J, rot = ctx.joint(sides, world.f_req(H))
		idx = np.arange(len(ctx.pa.ids))
		d1, d2, mg, order = best(J, idx)
		sig = lookahead(ctx, world, H, P, int(rot[ctx.pos[P]]), idx)
		out.append(dict(sig, X=P, P=P, regra=regra, certo=(e["action"] == "hole_confirmed"), m=len(sides),
						d1=float(J[ctx.pos[P]]), margem=e.get("margem"), d1_top=d1, top_e_P=bool(order[0] == ctx.pos[P]) if len(order) else None,
						t=e.get("t"), cell=list(H)))
	return out


def main(argv=None):
	argv = argv or sys.argv[1:]
	sys.stdout.reconfigure(encoding="utf-8")
	t0 = time.time()
	pr = Project.open(argv[0])
	prof = pr.profile
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	mmin, mone = calib.margin_min, calib.margin_one
	thr = lambda m: mmin if m >= 2 else mone  # noqa: E731
	pool0 = fit.pool_ids(pr)
	placed = [p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula is not None]
	sky = [pid for pid in placed if fit.uma_zone_ok(prof, pr.piece(pid).celula)]
	fonte = {c["peca_id"]: c["fonte"] for lc, c in pr.board.iter_cells() if c["estado"] == "colocada"}
	items = fit.pool_items(pr, pieces=sorted(set(pool0) | set(placed)), cache=cache)
	ctx = Ctx(pr, calib, cache, items)
	# sanity: our joint == fit.joint_costs on a few real holes
	chk = []
	for q in fit.hole_queries(pr, cache=cache)[:20]:
		Jf, rf, _p, _x = fit.joint_costs(q, ctx.pa, calib, ctx.sigma)
		Jo, ro = ctx.joint([(s.piece_id, ctx.board_side(s.piece_id, fit.OPP[s.direction]), s.direction) for s in q.sides], q.f_required)
		fin = np.isfinite(Jf)
		chk.append(bool(np.array_equal(fin, np.isfinite(Jo)) and np.allclose(Jf[fin], Jo[fin]) and np.array_equal(rf[fin], ro[fin])))
	rows = loo_samples(pr, ctx, pool0, sky, fonte)
	t_loo = time.time() - t0
	events = pr.events()
	lrows = log_samples(pr, cache, calib, events)
	rng = np.random.default_rng(SEED)
	out = {"verificacao_joint": {"n": len(chk), "iguais": sum(chk)}, "segundos_loo": round(t_loo, 1),
		   "n_amostras": len(rows), "calib": {"t_abs": calib.t_abs, "margin_min": mmin, "margin_one": mone}, "loo": {}, "log": {}}
	for fx in ("log", "todas"):
		for est in ("Y_presente", "Y_ausente"):
			R = [r for r in rows if r["estrato"] == est and (fx == "todas" or r["fonte"] == fx)]
			if not R:
				continue
			lm = np.log([r["margem"] if r["margem"] is not None else 1e9 for r in R])
			defined = [r for r in R if r["dL"] is not None and r["margem"] is not None]
			if defined:
				pr_m = pct_rank(np.log([r["margem"] for r in defined]))
				pr_l = pct_rank(-np.array([r["dL"] for r in defined]))
				for r, a, b in zip(defined, pr_m, pr_l):
					r["comb"] = float((a + b) / 2.0)
			key = f"X={fx} {est}"
			out["loo"][key] = {"n": len(R), "n_errados": sum(1 for r in R if not r["certo"]),
							   "auc_margem_todas": auc(lm, [r["certo"] for r in R])}
			for sig in ("dL", "C", "dL2", "comb"):
				out["loo"][key][sig] = compare(R, sig, thr, rng)
				low = [r for r in R if r["margem"] is not None and r["margem"] < thr(r["m"])]
				out["loo"][key][sig + " margem<regra"] = compare(low, sig, thr, rng)
			for r in R:
				r.pop("comb", None)
	dec = {}
	for fx in ("log", "todas"):
		for sig in ("dL", "C", "dL2", "comb"):
			prim = out["loo"].get(f"X={fx} Y_presente", {}).get(sig, {})
			aus = out["loo"].get(f"X={fx} Y_ausente", {}).get(sig, {})
			ok, why = passes(prim, aus)
			dec[f"X={fx} {sig}"] = {"passa": ok, "porque": why}
	out["decisao"] = dec
	# real decisions
	for regra in RULES + ("todas",):
		R = [r for r in lrows if regra == "todas" or r["regra"] == regra]
		if not R:
			continue
		n_rej = sum(1 for r in R if not r["certo"])
		d = {"n": len(R), "rejeitadas": n_rej,
			 "com_ciclo": sum(1 for r in R if r["dL"] is not None), "com_cadeia": sum(1 for r in R if r["C"] is not None)}
		if n_rej >= 5:
			for sig in ("dL", "C", "dL2"):
				d[sig] = compare(R, sig, thr, rng)
		else:
			d["avaliavel"] = False
		d["rejeitadas_sinais"] = [{k: r.get(k) for k in ("P", "cell", "regra", "margem", "dL", "C", "dL2", "n_loop", "n_chain")}
								  for r in R if not r["certo"]]
		out["log"][regra] = d
	out["segundos"] = round(time.time() - t0, 1)
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=float)
	with open(argv[1].replace(".json", "_amostras.json"), "w", encoding="utf-8") as f:
		json.dump({"loo": rows, "log": lrows}, f, ensure_ascii=False, default=float)
	print(json.dumps(out["verificacao_joint"]), out["segundos"])
	for k, v in out["decisao"].items():
		print(k, v)


if __name__ == "__main__":
	main()
