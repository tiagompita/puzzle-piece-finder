"""Ronda 2026-12-01 «defeitos da tarde», ponto D: rotação ambígua com 1 vizinha e cadeias sem fecho.

Só leitura numa cópia (``tools/diagnostico/gui/guarda.py``).

1. Leave-one-out (como ``d1201_loo.py``): cada peça de lote colocada no céu sai do tabuleiro; cada vizinha real sozinha
   (m = 1) faz um molde; custo das 4 rotações de cada candidata (pool atual + a peça). Quando a 1.ª é a peça certa:
   a rotação escolhida está certa se o θ dela (:func:`src.encaixe.fit.theta_for`) fica a < 45° do θ colocado
   (:func:`src.encaixe.fit.placed_theta`; ``--theta P=GRAUS`` corrige poses conhecidas como erradas, ex. P0955 + 180);
   «margem de rotação» = custo da 2.ª melhor rotação da mesma peça / custo da melhor; posição da rotação certa entre as 4.
   Também para m = 2 (todos os pares de vizinhas), para comparar.
2. Log: decisões de buraco com m = 1 (regras de 1 vizinha) cuja única vizinha foi posta por uma regra de 1 vizinha e não
   tinha mais vizinhas colocadas do que aquela com que foi posta (cadeia sem fecho; correção: a 1.ª versão pedia 0, condição vazia): acertos / falhas.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201t_rot.py <cópia> <saída.json> [--theta P0955=180]
"""
import argparse
import collections
import itertools
import json
import math
import sys
import time

import numpy as np

from src.encaixe import fit
from src.projeto.state import Model, Project, apply, read_log, undone_decisions

UMA = ("uma_vizinha", "testar_1a", "testar_1b")
LIMIARES = (1.15, 1.30, 1.50)


def wilson(k, n, z=1.96):
	if n == 0:
		return (None, None)
	p = k / n
	d = 1 + z * z / n
	c = p + z * z / (2 * n)
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
	return (round((c - h) / d, 3), round((c + h) / d, 3))


def angdiff(a, b):
	return abs((a - b + 180.0) % 360.0 - 180.0)


def rot_costs(h, pa, calib, sigma):
	"""(4, P) custo por rotação (o ``J_r`` de :func:`src.encaixe.fit.joint_costs`, com a regra F)."""
	per = [fit.side_costs(hs, pa, calib) for hs in h.sides]
	xs = np.array([(sigma * fit.DIR_IDX[hs.direction]) % 4 for hs in h.sides])
	fmask = fit._f_mask(h, pa, sigma) if calib.f_rule else np.ones((4, len(pa.ids)), bool)
	out = np.full((4, len(pa.ids)), np.inf)
	for r in range(4):
		Jr = np.mean(np.stack([per[k]["cost"][:, (xs[k] + r) % 4] for k in range(len(per))]), 0)
		out[r] = np.where(fmask[r], Jr, np.inf)
	return out


def loo(pr, calib, theta_fix):
	cache = fit._Cache(pr, calib)
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache)["sigma"]
	prof = pr.profile
	pool_ids = fit.pool_ids(pr)
	fonte = {c["peca_id"]: c["fonte"] for lc, c in pr.board.iter_cells() if c["estado"] == "colocada"}
	sky = [p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula is not None
		   and fit.uma_zone_ok(prof, p.celula) and fonte.get(p.id) == "log"]
	items = fit.pool_items(pr, pieces=pool_ids + sky, cache=cache)
	pa = fit.pool_arrays(items)
	pos = {pid: i for i, pid in enumerate(pa.ids)}
	pool_idx = np.array([pos[p] for p in pool_ids if p in pos])
	rows = []
	for X in sky:
		if X not in pos:
			continue
		th_true = fit.placed_theta(pr, X)
		if X in theta_fix and th_true is not None:
			th_true = th_true + theta_fix[X]
		if th_true is None:
			continue
		qs = fit.hole_queries(pr, cells=[tuple(pr.piece(X).celula)], exclude_piece=X, cache=cache, dcache=dcache)
		if not qs:
			continue
		q = qs[0]
		for k in (1, 2):
			for sub in itertools.combinations(q.sides, k):
				h = fit.HoleQuery(cell=q.cell, sides=list(sub), zone=q.zone, f_required=q.f_required)
				R = rot_costs(h, pa, calib, sigma)
				J = R.min(0)
				ids = np.append(pool_idx, pos[X])
				v = J[ids]
				fin = np.isfinite(v)
				if not fin.any():
					continue
				order = ids[fin][np.argsort(v[fin], kind="stable")]
				top = int(order[0])
				d1 = float(J[top])
				d2 = float(J[order[1]]) if len(order) > 1 else None
				mg = (d2 / max(d1, fit.MIN_D1)) if d2 is not None else None
				it = pa.items[pos[X]]
				rx = R[:, pos[X]]
				ro = [int(r) for r in np.argsort(rx, kind="stable")]
				thetas = [fit.theta_for(h, it, r, sigma) for r in range(4)]
				diffs = [angdiff(t, th_true) if t is not None else 999 for t in thetas]
				r_true = int(np.argmin(diffs))
				r_best = ro[0]
				jb, ja = float(rx[ro[0]]), float(rx[ro[1]])
				rows.append({"X": X, "cell": list(q.cell), "m": k, "viz": [hs.piece_id for hs in sub],
							 "top1_certa": top == pos[X], "d1": d1, "margem": mg,
							 "J_X": jb, "J_alt": (ja if np.isfinite(ja) else None),
							 "margem_rot": ((ja / max(jb, fit.MIN_D1)) if np.isfinite(ja) and np.isfinite(jb) else None),
							 "rot_certa": r_best == r_true, "pos_rot_certa": ro.index(r_true) + 1,
							 "dif_alt_graus": (angdiff(thetas[ro[0]], thetas[ro[1]]) if thetas[ro[0]] is not None and thetas[ro[1]] is not None else None),
							 "erro_graus": diffs[r_best], "tipos_lado": "".join(s.kind for s in it.sides)})
	return rows, calib


def resumo_rot(rows, calib):
	out = {}
	t_abs, mone, mmin = calib.t_abs, calib.margin_one, calib.margin_min
	for m in (1, 2):
		R = [r for r in rows if r["m"] == m and r["top1_certa"]]
		bad = [r for r in R if not r["rot_certa"]]
		d = {"n_top1_certa": len(R), "rot_errada": len(bad), "ic_rot_errada": wilson(len(bad), len(R)),
			 "errados": [(r["X"], r["cell"], r["viz"], round(r["margem_rot"], 3) if r["margem_rot"] else None, round(r["erro_graus"])) for r in bad]}
		for L in LIMIARES:
			lo = [r for r in R if r["margem_rot"] is None or r["margem_rot"] < L]
			hi = [r for r in R if r["margem_rot"] is not None and r["margem_rot"] >= L]
			d[f"margem_rot<{L}"] = {"n": len(lo), "rot_errada": sum(1 for r in lo if not r["rot_certa"]),
									"certa_entre_2": sum(1 for r in lo if r["pos_rot_certa"] <= 2)}
			d[f"margem_rot>={L}"] = {"n": len(hi), "rot_errada": sum(1 for r in hi if not r["rot_certa"]),
									 "ic": wilson(sum(1 for r in hi if not r["rot_certa"]), len(hi))}
		# só as amostras que teriam cartão de 1 vizinha (uma_vizinha ou testar_1a: d1 <= t_abs, margem >= 1,30)
		if m == 1:
			S = [r for r in R if r["d1"] <= t_abs and r["margem"] is not None and r["margem"] >= 1.30]
			d["com_cartao_1viz"] = {"n": len(S), "rot_errada": sum(1 for r in S if not r["rot_certa"]),
									**{f"margem_rot<{L}": sum(1 for r in S if r["margem_rot"] is None or r["margem_rot"] < L) for L in LIMIARES},
									**{f"errada_e_margem_rot>={L}": sum(1 for r in S if not r["rot_certa"] and r["margem_rot"] is not None and r["margem_rot"] >= L) for L in LIMIARES}}
		out[f"m={m}"] = d
	return out


def cadeias(pr):
	"""Decisões de buraco m = 1 (regras de 1 vizinha) em cadeia sem fecho, do log."""
	evs = pr.events()
	gone = undone_decisions(evs)
	m = Model(pr.profile)
	how = {}          # piece -> regra/origem com que foi posta
	last_hole = {}
	rows = []
	for i, e in enumerate(evs):
		a = e["action"]
		if a in ("hole_confirmed", "hole_rejected") and e.get("origin") == "buraco" and e.get("m") == 1 and i not in gone:
			cell = tuple(e["cell"])
			nb = []
			for dl, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
				q = (cell[0] + dl, cell[1] + dc)
				if pr.profile.in_grid(*q) and m.board[q]["estado"] == "colocada":
					nb.append((q, m.board[q]["peca_id"]))
			if len(nb) == 1:
				q, pid = nb[0]
				n2 = 0
				for dl, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
					r = (q[0] + dl, q[1] + dc)
					if r != cell and pr.profile.in_grid(*r) and m.board[r]["estado"] == "colocada":
						n2 += 1
				rows.append({"i": i, "t": e.get("t"), "piece": e["piece"], "cell": list(cell), "acao": a, "regra": e.get("regra"),
							 "confianca": e.get("confianca"), "viz": pid, "viz_posta_por": how.get(pid), "viz_outras": n2,
							 "cadeia_sem_fecho": (how.get(pid) in UMA and n2 <= 1)})
		if a == "hole_confirmed":
			last_hole[e["piece"]] = e.get("regra") or ("alta" if e.get("confianca") == "alta" else e.get("origin"))
		if a == "placed":
			how[e["piece"]] = last_hole.pop(e["piece"], None) if e.get("origin") == "buraco" else e.get("origin")
		apply(m, e)
	ch = [r for r in rows if r["cadeia_sem_fecho"]]
	return {"decisoes_m1": len(rows), "cadeia_sem_fecho": len(ch),
			"cadeia_ok": sum(1 for r in ch if r["acao"] == "hole_confirmed"),
			"cadeia_falhas": sum(1 for r in ch if r["acao"] == "hole_rejected"),
			"linhas_cadeia": ch,
			"fora_cadeia": {"n": len(rows) - len(ch), "ok": sum(1 for r in rows if not r["cadeia_sem_fecho"] and r["acao"] == "hole_confirmed")}}


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("saida")
	ap.add_argument("--theta", action="append", default=[], help="P=GRAUS: soma GRAUS ao θ colocado (pose sabida errada)")
	a = ap.parse_args(argv)
	t0 = time.time()
	fix = {}
	for s in a.theta:
		k, v = s.split("=")
		fix[k] = float(v)
	pr = Project.open(a.copia)
	calib = fit.calibration(pr)
	rows, _ = loo(pr, calib, fix)
	out = {"theta_corrigido": fix, "calib": calib.to_dict(), "rot": resumo_rot(rows, calib), "cadeias": cadeias(pr),
		   "segundos": round(time.time() - t0, 1)}
	with open(a.saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	with open(a.saida.replace(".json", "_amostras.json"), "w", encoding="utf-8") as f:
		json.dump(rows, f, ensure_ascii=False, default=str)
	print(json.dumps({k: v for k, v in out["rot"].items()}, ensure_ascii=False, indent=1, default=str)[:6000])
	c = out["cadeias"]
	print("cadeias:", {k: v for k, v in c.items() if k != "linhas_cadeia"})
	for r in c["linhas_cadeia"]:
		print("  ", r)
	print("segundos", out["segundos"])


if __name__ == "__main__":
	sys.exit(main())
