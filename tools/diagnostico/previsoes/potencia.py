"""Ponto 3 da ronda 2026-12-03 «olhar mais longe»: quantos erros prospetivos faltam para decidir a combinação margem +
ciclo (critério do ponto 4, ``src.encaixe.previsoes.criterion``). Método fixado antes em ``LOOKAHEAD.md`` (ponto 3).

1. o critério com 20 sementes (20261201 … +19);
2. bootstrap por lugar (só informação);
3. potência por simulação: k × n estados reamostrados com reposição da população prospetiva de hoje (efeito verdadeiro
   = observado), 200 conjuntos por k, critério com 500 réplicas;
4. aproximação normal (EP ∝ 1/√erros) para o efeito observado e para metade dele.

Saída: ``docs/diagnostico/previsoes/potencia.json``. uso: python -m tools.diagnostico.previsoes.potencia"""
import collections
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from src.encaixe import previsoes as PV  # noqa: E402
from tools.diagnostico.previsoes import comum, estado, propagar  # noqa: E402

KS = (1.0, 1.5, 2.0, 3.0, 4.0)
N_SIM = 200
BOOT_SIM = 500


def _phi(x):
	return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	t0 = time.time()
	W = estado.Mundo()
	pop = W.populacao()
	out = {}
	# 1. seeds
	seeds = []
	for s in range(PV.SEED, PV.SEED + 20):
		c = PV.criterion(pop, "comb", seed=s)
		seeds.append({"semente": s, "ic95": c["ic95_dif"], "estado": c["estado"]})
	base = PV.criterion(pop, "comb")
	out["base"] = {k: base.get(k) for k in ("n", "erros", "auc", "auc_margem", "dif", "ic95_dif", "estado")}
	out["sementes"] = {"lista": seeds, "limite_inferior_pos": sum(1 for x in seeds if x["ic95"][0] > 0),
					   "limite_inferior_min": min(x["ic95"][0] for x in seeds), "limite_inferior_max": max(x["ic95"][0] for x in seeds)}
	for sig in ("dL", "dL2", "C"):
		c = PV.criterion(pop, sig)
		out.setdefault("outros", {})[sig] = {k: c.get(k) for k in ("n", "erros", "auc", "auc_margem", "dif", "ic95_dif", "estado")}
	# 2. by place
	out["por_lugar"] = propagar.compara(pop, "comb_dL", "margem", group="cell")
	out["por_lugar_dL"] = propagar.compara(pop, "dL", "margem", group="cell")
	# rows of the criterion for the combination
	R = [r for r in pop if r.get("dL") is not None and r.get("margem") is not None and r["margem"] > 0]
	g = collections.defaultdict(list)
	for r in R:
		g[r["log_n"]].append(r)
	keys = list(g)
	n_err = sum(1 for r in R if not r["certo"])
	out["dados"] = {"linhas": len(R), "estados": len(keys), "erros": n_err,
					"erros_por_regra": dict(collections.Counter((r.get("regra") or "sem") for r in R if not r["certo"])),
					"erros_por_origem": dict(collections.Counter(r["origem"] for r in R if not r["certo"])),
					"lugares_com_erro": len({tuple(r["cell"]) for r in R if not r["certo"]})}
	# 4. normal approximation from the base CI
	se = (base["ic95_dif"][1] - base["ic95_dif"][0]) / (2 * 1.96)
	norm = {"ep_hoje": se}
	for nome, delta in (("efeito_observado", base["dif"]), ("metade", base["dif"] / 2)):
		kk = ((1.96 + 0.8416) * se / delta) ** 2
		norm[nome] = {"efeito": delta, "k_para_80": kk, "erros_para_80": kk * n_err,
					  "potencia_por_k": {str(k): _phi(delta / (se / math.sqrt(k)) - 1.96) for k in KS}}
	out["normal"] = norm
	# 3. simulation
	rng = np.random.default_rng(PV.SEED + 1000)
	sim = {}
	for k in KS:
		m = int(round(k * len(keys)))
		ok, errs, lows = 0, [], []
		for j in range(N_SIM):
			pick = rng.integers(0, len(keys), m)
			rows = []
			for q, kk in enumerate(pick):
				for r in g[keys[kk]]:
					rows.append(dict(r, log_n=(q, r["log_n"])))   # each drawn state is a new state
			c = PV.criterion(rows, "comb", boot=BOOT_SIM, seed=PV.SEED + j)
			errs.append(c["erros"])
			lo = (c.get("ic95_dif") or [None])[0]
			lows.append(lo)
			ok += int(lo is not None and lo > 0 and c.get("dif", 0) > 0)
		sim[str(k)] = {"estados": m, "erros_mediana": float(np.median(errs)), "potencia": ok / N_SIM,
					   "limite_inferior_mediana": float(np.median([x for x in lows if x is not None]))}
		print("k", k, sim[str(k)], f"{time.time() - t0:.0f} s", flush=True)
	out["simulacao"] = sim
	out["segundos"] = round(time.time() - t0, 1)
	comum.write_json("potencia.json", out)
	print(out["base"], out["sementes"]["limite_inferior_pos"], out["sementes"]["limite_inferior_min"],
		  out["sementes"]["limite_inferior_max"])
	print("por lugar", {k: out["por_lugar"].get(k) for k in ("n", "erros", "dif", "ic95")})
	print("normal", norm)
	print(out["dados"])


if __name__ == "__main__":
	main()
