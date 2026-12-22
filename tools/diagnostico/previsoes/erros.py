"""Ponto 1 da ronda 2026-12-03 «olhar mais longe»: cada erro prospetivo do registo de previsões, o que os sinais diziam e
porque falhou.

Só leitura (cópia congelada, ``comum.py``). Para cada amostra prospetiva da população do critério (definitiva,
d1 <= t_abs) recalcula o custo conjunto no lugar X no estado ``log_n`` (``estado.py``) e verifica que a top-1 e o d1
batem com os gravados. Para cada ERRO (top-1 P != verdade T) junta: regra, origem, m, d1, margem, sinais (ΔL, C, ΔL2,
combinação) e a sua ordem percentual na população (baixa = o sinal desconfiava), o lugar final de P (era buraco no
estado? P era a 1.ª lá?), a posição e o custo de T em X.

Causa principal (prioridade fixada aqui, antes de ver a tabela):
 1. ``T_fora_da_pool``      a peça certa não estava na pool (não digitalizada, grupo do legado, noutro estado);
 2. ``T_recusada_aqui``     a peça certa estava recusada nesse lugar (a recusa não expira);
 3. ``T_mal_lida``          a peça certa tinha custo infinito ou > t_abs em X (corte duro das cordas, contorno);
 4. ``P_sem_buraco``        o lugar final de P não era buraco no estado (sem vizinhas), ou P ainda por pôr;
 5. ``P_filas_15_17``       o lugar final de P era buraco, nas filas 15–17 (fora do «fim do céu»);
 6. ``P_afetacao``          o lugar final de P era buraco e P era lá a 1.ª (a afetação mandou-a para X);
 7. ``quase_empate``        margem < 1,15 ou T em 2.º;
 8. ``outro``.
Os erros de rotação (lugar certo, rotação errada) contam-se à parte. Rejeição sem verdade final (X ainda vazio): só as
causas do lado de P (4–6) ou ``quase_empate``/``outro``.

Saída: ``docs/diagnostico/previsoes/erros.json``. uso: python -m tools.diagnostico.previsoes.erros"""
import collections
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from src.encaixe import previsoes as PV  # noqa: E402
from tools.diagnostico.previsoes import comum, estado  # noqa: E402

QUASE = 1.15


def pct_scores(pop):
	"""Ordem percentual (0–1, alto = o sinal confia) de cada amostra da população, por sinal, onde definido."""
	out = {}
	for sig in ("margem", "dL", "C", "dL2", "comb"):
		need = "dL" if sig == "comb" else sig
		R = [r for r in pop if r.get(need) is not None and r.get("margem") is not None and r["margem"] > 0]
		if not R:
			continue
		if sig == "margem":
			s = np.log([r["margem"] for r in R])
		else:
			s = PV._score(R, sig)
		p = PV.pct_rank(s)
		for r, v in zip(R, p):
			out.setdefault(id(r), {})[sig] = float(v)
	return out


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	t0 = time.time()
	W = estado.Mundo()
	pop = W.populacao()
	pcts = pct_scores(pop)
	by_n = collections.defaultdict(list)
	for r in pop:
		by_n[r["log_n"]].append(r)
	final_cell = {pid: (tuple(p.celula) if p.celula is not None and p.estado == "colocada" else None)
				  for pid, p in W.pr.pieces.items()}
	ver = {"n": 0, "top1_igual": 0, "d1_igual": 0, "diferentes": []}
	erros, rot_erradas = [], []
	for n, sp in W.estados(by_n):
		st = W.states[n]
		for r in by_n[n]:
			cell = tuple(r["cell"])
			J, rot, idx, world, sides = estado.custo_em(W, sp, st, cell)
			ctx = W.ctx()
			fin = idx[np.isfinite(J[idx])]
			order = fin[np.argsort(J[fin], kind="stable")]
			top = ctx.pa.ids[order[0]] if len(order) else None
			d1 = float(J[order[0]]) if len(order) else None
			ver["n"] += 1
			ver["top1_igual"] += int(top == r["top1"])
			ok_d1 = d1 is not None and r["d1"] is not None and abs(d1 - r["d1"]) < 1e-3
			ver["d1_igual"] += int(ok_d1)
			if top != r["top1"] or not ok_d1:
				ver["diferentes"].append({"log_n": n, "cell": list(cell), "gravada": [r["top1"], r["d1"]], "agora": [top, d1]})
			if r["certo"]:
				if r.get("rot_certa") is False:
					rot_erradas.append({"log_n": n, "cell": list(cell), "peca": r["top1"], "regra": r["regra"], "m": r["m"],
										"margem": r["margem"]})
				continue
			P, T = r["top1"], r.get("verdade")
			h = st["buracos"].get(cell) or {}
			rec = {"log_n": n, "t": st["t"], "i": r["i"], "cell": list(cell), "origem": r["origem"], "regra": r["regra"],
				   "m": r["m"], "zona": r["zona"], "d1": r["d1"], "margem": r["margem"], "P": P, "T": T,
				   "top3": [c["id"] for c in h.get("top") or []], "dL": r.get("dL"), "C": r.get("C"), "dL2": r.get("dL2"),
				   "pct": pcts.get(id(r), {}), "n_lados": len(sides)}
			rec["T_na_pool"] = (T in st["pool"]) if T else None
			rej = estado.rejeitadas(sp, cell)
			rec["T_recusada_aqui"] = bool(T and T in rej)
			if T and T in ctx.pos:
				jt = float(J[ctx.pos[T]])
				rec["J_T"] = jt if np.isfinite(jt) else None
				rec["T_rank"] = (int(np.sum(J[idx] < jt)) + 1) if np.isfinite(jt) and ctx.pos[T] in set(idx.tolist()) else None
			else:
				rec["J_T"], rec["T_rank"] = None, None
			if T:
				tp = sp.pieces.get(T)
				rec["T_estado_no_momento"] = getattr(tp, "estado", None)
			yP = final_cell.get(P)
			rec["P_lugar_final"] = list(yP) if yP else None
			hP = st["buracos"].get(yP) if yP else None
			rec["P_lugar_era_buraco"] = hP is not None if yP else None
			rec["P_1a_no_seu_lugar"] = bool(hP and hP.get("top") and hP["top"][0]["id"] == P)
			rec["P_rank_no_seu_lugar"] = next((k + 1 for k, c in enumerate((hP or {}).get("top") or []) if c["id"] == P), None)
			rec["P_lugar_m"] = hP.get("m") if hP else None
			rec["P_lugar_dist"] = (abs(yP[0] - cell[0]) + abs(yP[1] - cell[1])) if yP else None
			# primary cause (fixed priority, see the docstring)
			if T and not rec["T_na_pool"]:
				c = "T_fora_da_pool"
			elif T and rec["T_recusada_aqui"]:
				c = "T_recusada_aqui"
			elif T and (rec["J_T"] is None or rec["J_T"] > st["t_abs"]):
				c = "T_mal_lida"
			elif yP is None or not rec["P_lugar_era_buraco"]:
				c = "P_sem_buraco"
			elif 15 <= yP[0] <= 17:
				c = "P_filas_15_17"
			elif rec["P_1a_no_seu_lugar"]:
				c = "P_afetacao"
			elif (r["margem"] is not None and r["margem"] < QUASE) or rec["T_rank"] == 2:
				c = "quase_empate"
			else:
				c = "outro"
			rec["causa"] = c
			rec["flags"] = {"P_filas_15_17": bool(yP and 15 <= yP[0] <= 17), "X_filas_15_17": 15 <= cell[0] <= 17,
							"quase_empate": bool(r["margem"] is not None and r["margem"] < QUASE),
							"P_por_por": yP is None, "rejeicao": r["origem"] == "rejeicao"}
			erros.append(rec)
	tab = collections.Counter(e["causa"] for e in erros)
	por_regra = collections.defaultdict(collections.Counter)
	for e in erros:
		por_regra[e["regra"] or "sem"][e["causa"]] += 1
	lugares = collections.Counter(tuple(e["cell"]) for e in erros)
	out = {"verificacao": dict(ver, diferentes=ver["diferentes"][:30], n_diferentes=len(ver["diferentes"])),
		   "n_populacao": len(pop), "n_erros": len(erros), "causas": dict(tab),
		   "causas_por_regra": {k: dict(v) for k, v in por_regra.items()},
		   "lugares_repetidos": {f"{k[0]},{k[1]}": v for k, v in lugares.items() if v > 1},
		   "rotacao_errada": rot_erradas, "erros": erros, "segundos": round(time.time() - t0, 1)}
	comum.write_json("erros.json", out)
	print("verificação", ver["n"], ver["top1_igual"], ver["d1_igual"], "dif", len(ver["diferentes"]))
	print("erros", len(erros), dict(tab))
	print("por regra", {k: dict(v) for k, v in por_regra.items()})
	print("rotação errada", len(rot_erradas))
	print("lugares repetidos", out["lugares_repetidos"])
	print("s", out["segundos"])


if __name__ == "__main__":
	main()
