"""Ronda 2026-12-01 «defeitos da tarde», ponto E: replay de todos os buracos do céu (qualquer m) desde ``--desde``.

Só leitura numa cópia (``tools/diagnostico/gui/guarda.py``). Mesmo replay de ``d1201_sem_cartao.py`` (modelo refeito do
prefixo do log, :func:`src.encaixe.fit.rank_all` com a afetação por camadas, cartão = :func:`src.encaixe.fit.suggestions` da regra fora
de pausa), mas guarda TODOS os buracos do céu com m >= 1, para:

* (5,33): rank, d1, margem, faixa e camada de P1115 em cada momento com >= 3 vizinhas, e o motivo de não haver cartão;
* a frase «provavelmente ainda não foi digitalizada» (``ausente_provavel`` = :func:`src.encaixe.fit.absent_hint`): quantas vezes
  aparece num buraco cuja peça certa (a que lá está no fim do log) estava no pool nesse momento;
* m >= 3 com d1 <= t_abs e margem baixa: quantos ficaram preenchidos e se a peça que lá ficou era a 1.ª (precisão
  empírica de uma faixa ``testar_3``), e quantos ficariam sem cartão pela afetação.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201t_replay.py <cópia> <saída.json> [--desde ISO]
"""
import argparse
import collections
import json
import sys
import time

from src.encaixe import fit as F
from src.projeto.state import Project, _replay_model, read_log

CEU = "ceu"


def project_at(base: Project, events: list) -> Project:
	m = _replay_model(events, base.profile)
	return Project(base.path, dict(base.meta), base.profile, m)


def occ_neighbours(pr, cell) -> int:
	n = 0
	for dl, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
		q = (cell[0] + dl, cell[1] + dc)
		if pr.profile.in_grid(*q) and pr.board[q]["estado"] == "colocada":
			n += 1
	return n


def moment(pr, evs, final, cache, calib):
	res = F.rank_all(pr, calib=calib, cache=cache, top=2000)
	if "error" in res:
		return {"error": res["error"]}
	paused = {r: F.rule_counter(pr, r, events=evs)["em_pausa"] for r in F.SUGGESTION_RULES}
	shown = {}
	for r in F.SUGGESTION_RULES:
		if paused[r]:
			continue
		for s in F.suggestions(res["holes"], r):
			shown[tuple(s["hole"]["cell"])] = (r, s["candidate"]["id"])
	pool = set(F.pool_ids(pr))
	rows = []
	for h in res["holes"]:
		if "error" in h or pr.profile.zone_of(*h["cell"]) != CEU:
			continue
		cell = tuple(h["cell"])
		truth = final.get(cell)
		cands = h.get("candidates") or []
		tr = next((c for c in cands if c["id"] == truth), None) if truth else None
		c0 = cands[0] if cands else None
		rows.append({
			"cell": list(cell), "m": h["m"], "viz_ocupadas": occ_neighbours(pr, cell), "d1": h.get("d1"), "d2": h.get("d2"),
			"margem": h.get("margin"), "confianca": h["confidence"], "sugestao": h.get("sugestao"),
			"faixa": F.testar_band(h["m"], h.get("d1"), h.get("d2"), calib),
			"ausente_provavel": bool(h.get("ausente_provavel")), "c0": (c0["id"] if c0 else None),
			"atribuida": h.get("assigned"), "cartao": (list(shown[cell]) if cell in shown else None),
			"verdade": truth, "verdade_no_pool": (truth in pool if truth else None),
			"verdade_rank": (tr["rank"] if tr else None), "verdade_J": (tr["J"] if tr else None),
			"verdade_melhor_para": (list(tr["melhor_para"]) if tr and tr.get("melhor_para") else None),
			"c0_melhor_para": (list(c0["melhor_para"]) if c0 and c0.get("melhor_para") else None)})
	return {"pausa": paused, "n_pool": res["n_pool"], "linhas": rows}


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("saida")
	ap.add_argument("--desde", default="2026-11-30T20")
	a = ap.parse_args(argv)
	t0 = time.time()
	base = Project.open(a.copia)
	evs = read_log(base.log_path)
	calib = F.calibration(base)
	final = {tuple(p.celula): pid for pid, p in base.pieces.items() if p.estado == "colocada" and p.celula is not None}
	i0 = next(i for i, e in enumerate(evs) if e.get("t", "") >= a.desde)
	cuts = [i0] + [i + 1 for i in range(i0, len(evs)) if evs[i]["action"] in ("hole_confirmed", "hole_rejected", "placed")]
	cuts = sorted(set(cuts + [len(evs)]))
	cache = F._Cache(base, calib)
	out = {"desde": a.desde, "i0": i0, "n_eventos": len(evs), "calib": calib.to_dict(), "momentos": []}
	for k, n in enumerate(cuts):
		pr = project_at(base, evs[:n])
		cache.rebind(pr)
		mo = moment(pr, evs[:n], final, cache, calib)
		mo.update({"n": n, "t": evs[n - 1].get("t"),
				   "ultimo": {x: evs[n - 1].get(x) for x in ("action", "piece", "cell", "regra", "origin")}})
		out["momentos"].append(mo)
		h533 = next((r for r in mo.get("linhas", []) if tuple(r["cell"]) == (5, 33)), None)
		print(f"[{k + 1}/{len(cuts)}] n={n} {mo.get('t')} (5,33): "
			  + (f"m={h533['m']} c0={h533['c0']} P1115 rank={h533['verdade_rank']} d1={h533['d1']} mg={h533['margem']}"
				 f" cartao={h533['cartao']}" if h533 else "-") + f" ({time.time() - t0:.0f} s)", flush=True)
	out["segundos"] = round(time.time() - t0, 1)
	with open(a.saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
	sys.exit(main())
