"""Ronda 2026-11-30 (diagnóstico do céu), além dos passos: com 1 vizinha, o que limita a margem das peças de lotes,
a forma ou a imagem? (só leitura, numa cópia; responde à proposta 3 de PI_ALTO.md §5).

Leave-one-out nas colocadas do céu (como ``r1128_pi.py``): cada vizinha sozinha (m = 1), pool = soltas + a peça.
O custo de :func:`src.encaixe.fit.side_costs` é ``rms / RMS_SCALE + dE / DE_SCALE + pen``; aqui separa-se em
«forma» (``rms / RMS_SCALE + pen``), «imagem» (``dE / DE_SCALE``) e «as duas» (o custo do programa), com o mesmo filtro
(tipo, corda, F) e o mínimo nas 4 rotações para cada termo. Por estrato da peça (``log`` = digitalizada em lote /
``legado_scan``) e por «mesma folha» (a vizinha e a peça no mesmo scan): top-1 e P(margem >= margin_min).

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1130_termos.py <cópia> <saída.json>
"""
import collections
import json
import sys

import numpy as np

from src.encaixe import fit
from src.projeto.state import Project


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	prof = pr.profile
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	sigma = fit.board_sigma(pr, cache, {})["sigma"]
	loose = [p.id for p in pr.loose_pieces()]
	sky = [p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula is not None and prof.zone_of(*p.celula) == "ceu"]
	fonte = {c["peca_id"]: c["fonte"] for _lc, c in pr.board.iter_cells() if c["estado"] == "colocada"}
	items = fit.pool_items(pr, pieces=loose + sky, cache=cache)
	pa = fit.pool_arrays(items)
	pos = {p: i for i, p in enumerate(pa.ids)}
	li = np.array([pos[p] for p in loose if p in pos])
	rows = []
	for X in sky:
		if X not in pos:
			continue
		qs = fit.hole_queries(pr, cells=[tuple(pr.piece(X).celula)], exclude_piece=X, cache=cache)
		if not qs:
			continue
		for s in qs[0].sides:
			h = fit.HoleQuery(cell=qs[0].cell, sides=[s], zone=qs[0].zone, f_required=qs[0].f_required)
			c = fit.side_costs(s, pa, calib)
			x = (sigma * fit.DIR_IDX[s.direction]) % 4
			fm = fit._f_mask(h, pa, sigma)
			ok = c["comp"] & ~c["hard"]
			terms = {"forma": c["rms"] / fit.RMS_SCALE + c["pen"], "imagem": c["dE"] / fit.DE_SCALE, "as_duas": c["cost"]}
			fila = pr.piece(X).celula[0]
			r = {"X": X, "fx": fonte.get(X), "mesma_folha": pr.piece(X).scan_id == s.scan_id,
				 "faixa": "1-3" if fila <= 3 else ("4-5" if fila <= 5 else "6-14")}
			for name, T in terms.items():
				best = np.full(len(pa.ids), np.inf)
				for rot in range(4):
					j = (x + rot) % 4
					v = np.where(ok[:, j] & fm[rot] & np.isfinite(T[:, j]), T[:, j], np.inf)
					best = np.minimum(best, v)
				ids = np.append(li, pos[X])
				v = best[ids]
				fin = np.isfinite(v)
				order = ids[fin][np.argsort(v[fin], kind="stable")]
				if len(order) < 2:
					r[name] = None
					continue
				d1, d2 = float(best[order[0]]), float(best[order[1]])
				rk = int(np.where(order == pos[X])[0][0]) + 1 if pos[X] in order else None
				r[name] = {"rank": rk, "margem": d2 / max(d1, fit.MIN_D1)}
			rows.append(r)
	out = {}
	grupos = [(f"X={k} mesma_folha={mf}", (lambda r, k=k, mf=mf: r["fx"] == k and (mf is None or r["mesma_folha"] == mf)))
			  for k in ("log", "legado_scan") for mf in (True, False, None)]
	grupos += [(f"X={k} filas {fx}", (lambda r, k=k, fx=fx: r["fx"] == k and r["faixa"] == fx))
		   for k in ("log", "legado_scan") for fx in ("1-3", "4-5", "6-14")]
	for nome, f in grupos:
		sel = [r for r in rows if f(r)]
		if not sel:
			continue
		d = {"n": len(sel)}
		for name in ("forma", "imagem", "as_duas"):
			v = [r[name] for r in sel if r[name] is not None]
			d[name] = {"top1": round(np.mean([t["rank"] == 1 for t in v]), 3),
					   "top3": round(np.mean([t["rank"] is not None and t["rank"] <= 3 for t in v]), 3),
					   "P_margem_ok": round(np.mean([t["margem"] >= calib.margin_min for t in v]), 3),
						   "margem_mediana": round(float(np.median([t["margem"] for t in v])), 3)}
			out[nome] = d
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	for k, v in out.items():
		print(k, v)


if __name__ == "__main__":
	main()
