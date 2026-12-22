"""Ponto 2 da ronda 2026-12-03 «olhar mais longe»: propagação limitada (critério C2 em
``docs/diagnostico/previsoes/LOOKAHEAD.md``, commitado antes desta medição).

Para cada amostra da população do ponto 4 refaz o estado ``log_n`` (``estado.py``) e calcula:

* **mP** (margem depois de preencher à volta, sem hipótese em H) e
* **ΔT** (custo total da propagação com P em H menos com a 2.ª em H, sinal = T(P2) − T(P)),

com a propagação gulosa (até N passos, células a Chebyshev ≤ 2 de H com ≥ 2 lados, a de maior margem, margem ≥ X e
d1 ≤ t_abs). Parâmetros primários X = 1,5, N = 4; a grelha X × N é só informação. Mede também o tempo por estado em
40 estados espaçados (todos os buracos com d1 ≤ t_abs, ctx quente).

Saída: ``docs/diagnostico/previsoes/propagar.json`` (+ ``propagar_amostras.json``).
uso: python -m tools.diagnostico.previsoes.propagar [--rapido]"""
import collections
import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from src.encaixe import fit, previsoes as PV  # noqa: E402
from tools.diagnostico.previsoes import comum, estado  # noqa: E402

R_CHEB = 2
X0, N0 = 1.5, 4
GRELHA = [(x, n) for x in (1.3, 1.5, 2.0) for n in (2, 4, 8)]
N_TEMPO = 40
BOOT, SEED = 2000, 20261201
MP_MIN = 1e-3
MP_UNICA = 1e3


class MemWorld(PV.LookWorld):
	"""O tabuleiro do estado mais peças postas em memória ``mem`` {cell: (pid, rot)} (rot na convenção de
	``joint_costs``: o lado de Q virado para a direção d é ``ctx.cand_side(rot, d)``)."""

	def __init__(self, ctx, mem=None):
		super().__init__(ctx)
		self.mem = dict(mem or {})

	def empty(self, cell):
		return cell not in self.mem and super().empty(cell)

	def placed_sides(self, cell):
		out = super().placed_sides(cell)
		for e in fit.DIRS:
			nb = (cell[0] + fit.STEP[e][0], cell[1] + fit.STEP[e][1])
			if nb in self.mem:
				q, rq = self.mem[nb]
				out.append((q, self.ctx.cand_side(rq, fit.OPP[e]), e))
		return out

	def mem_sides(self, cell):
		return sum(1 for e in fit.DIRS if (cell[0] + fit.STEP[e][0], cell[1] + fit.STEP[e][1]) in self.mem)


def _near(prof, H):
	out = []
	for dl in range(-R_CHEB, R_CHEB + 1):
		for dc in range(-R_CHEB, R_CHEB + 1):
			c = (H[0] + dl, H[1] + dc)
			if c != H and prof.in_grid(*c):
				out.append(c)
	return out


class Estado:
	"""Pool e recusas de um estado, índices no ctx."""

	def __init__(self, W, sp, st):
		self.W, self.sp, self.st = W, sp, st
		self.ctx = W.bind(sp)
		self.t_abs = st["t_abs"]
		self.rej = collections.defaultdict(set)
		for pid, c, _o in sp.model.rejections:
			if c is not None:
				self.rej[tuple(c)].add(pid)
		self.pool = {p for p in st["pool"] if p in self.ctx.pos}

	def idx(self, cell, used):
		ex = used | self.rej.get(tuple(cell), set())
		return np.array(sorted(self.ctx.pos[p] for p in self.pool if p not in ex), int)

	def propagar(self, world, H, used, X, N):
		"""Gulosa: devolve [(cell, pid, d1, margem)] postas em memória (``world.mem`` e ``used`` atualizados)."""
		ctx, prof = self.ctx, self.sp.profile
		feitas = []
		for _ in range(N):
			best = None
			for c in _near(prof, H):
				if not world.empty(c):
					continue
				sides = world.placed_sides(c)
				if len(sides) < 2:
					continue
				J, rot = ctx.joint(sides, world.f_req(c))
				d1, _d2, mg, order = PV._best(J, self.idx(c, used))
				if d1 is None or mg is None:
					continue
				if best is None or mg > best[0]:
					best = (mg, d1, c, int(order[0]), int(rot[order[0]]))
			if best is None or best[0] < X or best[1] > self.t_abs:
				break
			mg, d1, c, q, rq = best
			pid = ctx.pa.ids[q]
			world.mem[c] = (pid, rq)
			used.add(pid)
			feitas.append((c, pid, d1, mg))
		return feitas

	def mP(self, H, P, X, N):
		world = MemWorld(self.ctx)
		used = set()
		feitas = self.propagar(world, H, used, X, N)
		ganhou = sum(1 for c, *_ in feitas if abs(c[0] - H[0]) + abs(c[1] - H[1]) == 1)
		if P in used or P not in self.ctx.pos:
			return MP_MIN, ganhou, len(feitas), True
		J, _ = self.ctx.joint(world.placed_sides(H), world.f_req(H))
		jp = float(J[self.ctx.pos[P]])
		if not np.isfinite(jp):
			return MP_MIN, ganhou, len(feitas), False
		ix = self.idx(H, used | {P})
		v = J[ix]
		v = v[np.isfinite(v)]
		if not len(v):
			return MP_UNICA, ganhou, len(feitas), False
		return float(v.min()) / max(jp, fit.MIN_D1), ganhou, len(feitas), False

	def T(self, H, Z, rotZ, JZ, X, N):
		world = MemWorld(self.ctx, {H: (Z, int(rotZ))})
		used = {Z}
		feitas = self.propagar(world, H, used, X, N)
		tot = float(JZ) + sum(d1 for _c, _p, d1, _m in feitas)
		cap = 2.0 * self.t_abs
		for c in _near(self.sp.profile, H):
			if not world.empty(c):
				continue
			sides = world.placed_sides(c)
			if len(sides) < 2 or world.mem_sides(c) == 0:
				continue
			J, _ = self.ctx.joint(sides, world.f_req(c))
			d1 = PV._best(J, self.idx(c, used))[0]
			tot += cap if d1 is None else min(d1, cap)
		return tot, len(feitas)

	def dT(self, H, h, X, N):
		top = h.get("top") or []
		if len(top) < 2 or top[0]["J"] is None or top[1]["J"] is None:
			return None
		tP, _ = self.T(H, top[0]["id"], top[0]["rot"], top[0]["J"], X, N)
		t2, _ = self.T(H, top[1]["id"], top[1]["rot"], top[1]["J"], X, N)
		return t2 - tP


# ---------------------------------------------------------------- statistics
def pct(x):
	return PV.pct_rank(np.asarray(x, float))


def score(rows, s):
	"""Maior = mais provável certo."""
	if s == "margem":
		return np.log([r["margem"] for r in rows])
	if s == "dL":
		return -np.array([r["dL"] for r in rows], float)
	if s == "mP":
		return np.log([r["mP"] for r in rows])
	if s == "dT":
		return np.array([r["dT"] for r in rows], float)
	if s.startswith("comb_"):
		return (pct(np.log([r["margem"] for r in rows])) + pct(score(rows, s[5:]))) / 2.0
	raise KeyError(s)


def compara(rows, a, b, group="log_n", seed=SEED, boot=BOOT):
	"""AUC(a) − AUC(b) nas linhas com ambos definidos, IC do bootstrap pareado por ``group``."""
	need = {x for s in (a, b) for x in ([s[5:], "margem"] if s.startswith("comb_") else [s])}
	R = [r for r in rows if all(r.get(k) is not None for k in need) and r["margem"] > 0]
	y = np.array([bool(r["certo"]) for r in R])
	out = {"a": a, "b": b, "n": len(R), "erros": int((~y).sum())}
	if not R or y.all() or (~y).all():
		return out
	sa, sb = score(R, a), score(R, b)
	A, B = PV.auc(sa, y), PV.auc(sb, y)
	out.update(auc_a=A, auc_b=B, dif=A - B)
	groups = collections.defaultdict(list)
	for k, r in enumerate(R):
		groups[tuple(r[group]) if isinstance(r[group], list) else r[group]].append(k)
	keys = list(groups)
	rng = np.random.default_rng(seed)
	diffs = []
	comb = a.startswith("comb_") or b.startswith("comb_")
	for _ in range(boot):
		ix = np.concatenate([groups[keys[q]] for q in rng.integers(0, len(keys), len(keys))])
		if comb:
			sub = [R[q] for q in ix]
			xa, xb = score(sub, a), score(sub, b)
		else:
			xa, xb = sa[ix], sb[ix]
		a1, b1 = PV.auc(xa, y[ix]), PV.auc(xb, y[ix])
		if a1 is not None and b1 is not None:
			diffs.append(a1 - b1)
	out["ic95"] = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]
	out["passa"] = bool(out["dif"] > 0 and out["ic95"][0] > 0)
	return out


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	rapido = "--rapido" in sys.argv
	t0 = time.time()
	W = estado.Mundo()
	pop = W.populacao()
	if rapido:
		pop = pop[::10]
	by_n = collections.defaultdict(list)
	for r in pop:
		by_n[r["log_n"]].append(r)
	all_n = sorted(W.states)
	tempo_ns = [all_n[int(round(k * (len(all_n) - 1) / (N_TEMPO - 1)))] for k in range(N_TEMPO)] if not rapido else all_n[::90]
	need = sorted(set(by_n) | set(tempo_ns))
	rows, tempos = [], []
	aquecido = False
	for n, sp in W.estados(need):
		st = W.states[n]
		E = Estado(W, sp, st)
		if n in tempo_ns:
			holes = [(tuple(c), h) for c, h in st["buracos"].items()
					 if h.get("top") and h.get("d1") is not None and h["d1"] <= st["t_abs"]]
			if not aquecido:           # warm the side-cost memo once (the server's ctx is reused between states)
				for H, h in holes:
					E.mP(H, h["top"][0]["id"], X0, N0)
					E.dT(H, h, X0, N0)
				aquecido = True
				E = Estado(W, sp, st)
			ta = time.perf_counter()
			for H, h in holes:
				E.mP(H, h["top"][0]["id"], X0, N0)
			tb = time.perf_counter()
			for H, h in holes:
				E.dT(H, h, X0, N0)
			tc = time.perf_counter()
			tempos.append({"log_n": n, "buracos": len(holes), "mP_s": tb - ta, "dT_s": tc - tb})
			E = Estado(W, sp, st)
		for r in by_n.get(n, []):
			H = tuple(r["cell"])
			h = st["buracos"][H]
			o = dict(r)
			for (x, nn) in GRELHA:
				m, ganhou, nf, usada = E.mP(H, r["top1"], x, nn)
				d = E.dT(H, h, x, nn)
				tag = f"{x}_{nn}"
				o[f"mP_{tag}"], o[f"dT_{tag}"] = m, d
				if (x, nn) == (X0, N0):
					o["mP"], o["dT"] = m, d
					o["mP_ganhou_lados"], o["mP_postas"], o["mP_P_usada"] = ganhou, nf, usada
			rows.append(o)
		print(f"estado {n}: {len(by_n.get(n, []))} amostras, {time.time() - t0:.0f} s", flush=True)
	# ---- criterion C2
	crit = {}
	for S in ("mP", "dT"):
		c = {"a_sinal": compara(rows, S, "margem"), "a_comb": compara(rows, f"comb_{S}", "margem"),
			 "b": compara(rows, f"comb_{S}", "comb_dL"), "ref_dL": compara(rows, "dL", "margem"),
			 "ref_comb_dL": compara(rows, "comb_dL", "margem")}
		ms = np.array([t[f"{S}_s"] for t in tempos])
		c["c"] = {"mediana_s": float(np.median(ms)), "p90_s": float(np.percentile(ms, 90)), "max_s": float(ms.max()),
				  "passa": bool(np.median(ms) <= 0.5 and np.percentile(ms, 90) <= 1.0)}
		a_ok = c["a_sinal"].get("passa") or c["a_comb"].get("passa")
		c["vale_a_pena"] = bool(a_ok and c["b"].get("passa") and c["c"]["passa"])
		crit[S] = c
	# ---- information only
	info = {"grelha": {}, "fim_zona": {}, "por_lugar": {}}
	for (x, nn) in GRELHA:
		tag = f"{x}_{nn}"
		for S in ("mP", "dT"):
			for r in rows:
				r["_s"] = r[f"{S}_{tag}"]
			sub = [dict(r, **{S: r["_s"]}) for r in rows]
			info["grelha"][f"{S} X={x} N={nn}"] = {"sinal": compara(sub, S, "margem", boot=500),
												   "comb_vs_comb_dL": compara(sub, f"comb_{S}", "comb_dL", boot=500)}
	for r in rows:
		r.pop("_s", None)
	fz = [r for r in rows if r.get("regra") == "fim_zona"]
	for S in ("mP", "dT", "dL"):
		info["fim_zona"][S] = compara(fz, S, "margem")
		info["por_lugar"][S] = compara(rows, S, "margem", group="cell")
	info["por_lugar"]["comb_dL"] = compara(rows, "comb_dL", "margem", group="cell")
	for S in ("mP", "dT"):
		info["por_lugar"][f"comb_{S}"] = compara(rows, f"comb_{S}", "margem", group="cell")
	cov = {"mP_ganhou_lados": sum(1 for r in rows if r.get("mP_ganhou_lados")),
		   "mP_alguma_posta": sum(1 for r in rows if r.get("mP_postas")),
		   "mP_P_usada_noutro_lugar": sum(1 for r in rows if r.get("mP_P_usada")),
		   "dT_definido": sum(1 for r in rows if r.get("dT") is not None), "n": len(rows)}
	erros = [{k: r.get(k) for k in ("log_n", "cell", "regra", "m", "margem", "top1", "verdade", "dL", "mP", "dT",
									"mP_ganhou_lados", "mP_postas", "mP_P_usada")} for r in rows if not r["certo"]]
	out = {"parametros": {"R_cheb": R_CHEB, "X": X0, "N": N0, "grelha": GRELHA}, "cobertura": cov, "criterio": crit,
		   "tempo": {"estados": tempos}, "informacao": info, "erros": erros, "rapido": rapido,
		   "segundos": round(time.time() - t0, 1)}
	comum.write_json("propagar.json" if not rapido else "propagar_rapido.json", out)
	if not rapido:
		comum.write_json("propagar_amostras.json", rows)
	print(json.dumps(cov))
	for S, c in crit.items():
		print(S, "vale_a_pena", c["vale_a_pena"])
		for k in ("a_sinal", "a_comb", "b", "ref_dL", "ref_comb_dL"):
			v = c[k]
			print("  ", k, v.get("n"), v.get("erros"), "dif", None if v.get("dif") is None else round(v["dif"], 4), "ic",
				  [round(x, 4) for x in v.get("ic95", [])], v.get("passa"))
		print("   tempo", c["c"])
	print("s", out["segundos"])


if __name__ == "__main__":
	main()
