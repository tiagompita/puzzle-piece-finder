"""Os CARTÕES do molde do buraco com o corte aprendido contra o de hoje (2026-12-15, decisão do Tiago «sugestões primeiro»).

`cego.py` mede a ordem das candidatas; isto mede o que decide os cartões (d1, margem, `t_abs`), pelo caminho do produto
(`fit.calibration`, `fit._Cache`, `fit.rank_hole`). Cada peça colocada X sai do tabuleiro; perguntas: o lugar com todas
as vizinhas, cada vizinha sozinha (m = 1) e um par de vizinhas (m = 2). Para cada pergunta guarda-se o ranking com X no
pool (presente) e sem X nem a gémea (ausente: qualquer cartão é falso). As regras aplicam-se depois (`resumo`), para
qualquer `t_abs`. Nada é escrito no projeto (a cache do molde não se grava).

uso (raiz do repo, PYTHONPATH=.):
  python -m tools.diagnostico.vetor_cego.cartoes medir <cópia do projeto> <saida.json> --modo indice|aprendido [--erosao E]
  python -m tools.diagnostico.vetor_cego.cartoes resumo <indice.json> <aprendido.json> [--t-abs T] [--saida s.json]
"""
import argparse
import json
import sys
import time
from dataclasses import replace

import numpy as np

from src.encaixe import fit
from src.projeto.state import Project

__all__ = ["medir", "regra", "resumo", "main"]


def medir(pr, modo: str, erosao=None) -> dict:
	b = pr.profile.calibration.setdefault(fit.CALIB_KEY, {})
	if modo == "aprendido":
		b["aprendido"] = {"erosion_mm": 0.0 if erosao is None else float(erosao)}
	else:
		b.pop("aprendido", None)
	calib = fit.calibration(pr)
	if (modo == "aprendido") != bool(calib.forma):
		raise SystemExit("modo aprendido sem modelo treinado (ou o contrário)")
	if erosao is not None and modo != "aprendido":
		calib = replace(calib, erosion_mm=float(erosao))
	calib_livre = replace(calib, t_abs=None)
	cache = fit._Cache(pr, calib)
	t0 = time.time()
	colocadas = sorted(pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None)
	cel = {tuple(pr.piece(pid).celula): pid for pid in colocadas}
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache).get("sigma", 1)
	pa = fit.pool_arrays(fit.pool_items(pr, pieces=colocadas, cache=cache))
	print(f"pool {len(pa.ids)} peças  {time.time() - t0:.0f} s", flush=True)
	rows = []
	for n, pid in enumerate(colocadas):
		lc = tuple(int(x) for x in pr.piece(pid).celula)
		hq = fit.hole_queries(pr, cells=[lc], min_neighbours=1, cache=cache, dcache=dcache, exclude_piece=pid)
		if not hq:
			continue
		h = hq[0]
		tc = pr.profile.twin(*lc)
		certos = {pid} | ({cel[tuple(tc)]} if tc is not None and tuple(tc) in cel else set())
		zok = bool(fit.uma_zone_ok(pr.profile, lc))
		perguntas = [("lugar", h)]
		perguntas += [("uma", fit.HoleQuery(cell=h.cell, sides=[s], zone=h.zone, f_required=h.f_required)) for s in h.sides]
		if len(h.sides) >= 3:
			perguntas.append(("par", fit.HoleQuery(cell=h.cell, sides=list(h.sides[:2]), zone=h.zone, f_required=h.f_required)))
		for tipo, q in perguntas:
			r = fit.rank_hole(q, pa, calib=calib_livre, sigma=sigma, top=1)
			if "error" in r:
				continue
			rk = r["ranking"]
			pres = [(e["id"], e["J"]) for e in rk[:2]]
			aus = [(e["id"], e["J"]) for e in rk if e["id"] not in certos][:2]
			jt = next((e["J"] for e in rk if e["id"] == pid), None)
			rows.append({"X": pid, "tipo": tipo, "m": q.m, "zona": h.zone, "zok": zok, "J_certa": jt,
						 "p_id": pres[0][0] if pres else None, "p_ok": bool(pres and pres[0][0] in certos),
						 "p_d1": pres[0][1] if pres else None, "p_d2": pres[1][1] if len(pres) > 1 else None,
						 "a_d1": aus[0][1] if aus else None, "a_d2": aus[1][1] if len(aus) > 1 else None})
		if n % 200 == 0:
			print(f"{n}/{len(colocadas)}  {time.time() - t0:.0f} s", flush=True)
	return {"modo": modo, "calib": calib.to_dict(), "n_colocadas": len(colocadas), "n_pool": len(pa.ids), "rows": rows}


def regra(row: dict, calib, pre: str):
	"""A regra que mostraria um cartão nesta pergunta (cenário ``pre`` = 'p' presente / 'a' ausente), como o produto:
	``alta`` em qualquer zona, as outras só onde a imagem decide (``zok``)."""
	r = fit.suggestion_rule(row["m"], row[pre + "_d1"], row[pre + "_d2"], calib)
	if r is not None and r != fit.REGRA_ALTA and not row["zok"]:
		return None
	return r


def _calib_de(d: dict, t_abs=None):
	c = d["calib"]
	return fit.FitCalibration(erosion_mm=c["erosion_mm"], chord_cut=c["chord_cut"], t_abs=(c["t_abs"] if t_abs is None else t_abs),
							  margin_min=c["margin_min"], margin_one=c["margin_one"], calibrated=True,
							  testar_cuts=tuple(c["testar_cuts"]), testar_off=tuple(c["testar_off"]))


def _quadro(d: dict, calib) -> dict:
	out = {}
	for row in d["rows"]:
		rp, ra = regra(row, calib, "p"), regra(row, calib, "a")
		for nome, r, ok in (("presente", rp, row["p_ok"]), ("ausente", ra, False)):
			if r is None:
				continue
			k = out.setdefault(r, {"presente": [0, 0], "ausente": 0})
			if nome == "presente":
				k["presente"][0] += 1
				k["presente"][1] += int(ok)
			else:
				k["ausente"] += 1
	n = len(d["rows"])
	tot = {"perguntas": n, "cartoes_presente": sum(v["presente"][0] for v in out.values()),
		   "certos_presente": sum(v["presente"][1] for v in out.values()), "falsos_ausente": sum(v["ausente"] for v in out.values())}
	return {"regras": out, "total": tot}


def resumo(ind: dict, apr: dict, t_abs=None) -> dict:
	"""Quadro por regra das duas formas. O ``t_abs`` do aprendido: o dado, senão o que deixa passar a mesma fração das
	peças certas (perguntas «lugar») que o ``t_abs`` de hoje deixa na forma de hoje (mesma cobertura)."""
	ci = _calib_de(ind)
	ji = np.array([r["J_certa"] for r in ind["rows"] if r["tipo"] == "lugar" and r["J_certa"] is not None])
	ja = np.array([r["J_certa"] for r in apr["rows"] if r["tipo"] == "lugar" and r["J_certa"] is not None])
	cob = float((ji <= ci.t_abs).mean())
	t_eq = float(np.quantile(ja, cob))
	ca = _calib_de(apr, t_eq if t_abs is None else float(t_abs))
	return {"t_abs_indice": ci.t_abs, "cobertura_indice": round(cob, 4), "t_abs_aprendido_mesma_cobertura": round(t_eq, 4),
			"t_abs_aprendido_usado": ca.t_abs, "J_certa_mediana": {"indice": float(np.median(ji)), "aprendido": float(np.median(ja))},
			"indice": _quadro(ind, ci), "aprendido": _quadro(apr, ca)}


def main(argv=None) -> int:
	ap = argparse.ArgumentParser()
	sub = ap.add_subparsers(dest="cmd", required=True)
	m = sub.add_parser("medir")
	m.add_argument("projeto")
	m.add_argument("saida")
	m.add_argument("--modo", choices=("indice", "aprendido"), required=True)
	m.add_argument("--erosao", type=float, default=None)
	r = sub.add_parser("resumo")
	r.add_argument("indice")
	r.add_argument("aprendido")
	r.add_argument("--t-abs", type=float, default=None)
	r.add_argument("--saida", default=None)
	a = ap.parse_args(argv)
	if a.cmd == "medir":
		out = medir(Project.open(a.projeto), a.modo, a.erosao)
		json.dump(out, open(a.saida, "w"))
		return 0
	out = resumo(json.load(open(a.indice)), json.load(open(a.aprendido)), a.t_abs)
	print(json.dumps(out, indent=1, ensure_ascii=False))
	if a.saida:
		json.dump(out, open(a.saida, "w"), indent=1, ensure_ascii=False)
	return 0


if __name__ == "__main__":
	sys.exit(main())
