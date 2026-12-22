"""Ronda 2026-12-01 «nível a testar», ponto A(1): buracos do céu com >= 3 vizinhas sem cartão, e porquê.

Só leitura numa cópia de ``projects/<id>`` (``tools/diagnostico/gui/guarda.py``). Para cada momento do log desde
``--desde`` (o estado antes da 1.ª decisão de buraco e depois de cada decisão ``hole_confirmed`` / ``hole_rejected``),
refaz o modelo a partir do prefixo do log (sem escrever nada no log da cópia) e corre :func:`src.encaixe.fit.rank_all` (o ranking
do servidor, afetação por camadas). Um buraco tem cartão quando a regra ``alta`` ou ``uma_vizinha`` o mostra
(:func:`src.encaixe.fit.suggestions`, fora de pausa pelo contador do prefixo). Para cada buraco do céu com m >= 3 sem cartão:

* motivo: ``sem_finita`` (nenhuma candidata com custo finito), ``d1>t_abs`` (peça provavelmente ausente), ``sem_2a``
  (uma só candidata finita: margem indefinida), ``margem`` (d1 <= t_abs, margem < margin_min), ``afetacao`` (a 1.ª foi
  para outro buraco), ``pausa``;
* anotações: ``grupo`` (a 1.ª é peça de um grupo montado pelo Tiago), ``viz_fora`` (o tabuleiro tem mais vizinhas
  ocupadas do que o molde: possível defeito), ``verdade`` = a peça que acabou nesse lugar no fim do log, se está no pool
  nesse momento, o seu rank, se estava rejeitada nesse lugar.

No estado final corre também o Montar do servidor (``Gui.montar_json``) para confirmar que o cartão do ranking é o que o
Tiago vê (cartões de gémea / grupo incluídos).

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201_sem_cartao.py <cópia> <saída.json> [--desde ISO]
"""
import argparse
import collections
import json
import os
import sys
import time

from src.encaixe import fit as F
from src.encaixe import grupos as GR
from src.projeto.state import Project, _replay_model, read_log

CEU = "ceu"


def project_at(base: Project, events: list) -> Project:
	"""O projeto no fim do prefixo ``events`` (modelo refeito em memória; mesma pasta, nada escrito)."""
	m = _replay_model(events, base.profile)
	return Project(base.path, dict(base.meta), base.profile, m)


def occ_neighbours(pr, cell) -> int:
	l, c = cell
	n = 0
	for dl, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
		q = (l + dl, c + dc)
		if pr.profile.in_grid(*q) and pr.board[q]["estado"] == "colocada":
			n += 1
	return n


def motive(h, shown_rule, paused, calib):
	if h.get("d1") is None:
		return "sem_finita"
	if calib.t_abs is not None and h["d1"] > calib.t_abs:
		return "d1>t_abs"
	if h.get("d2") is None:
		return "sem_2a"
	c0 = h["candidates"][0]
	if h.get("assigned") not in (None, c0["id"]):
		return "afetacao"
	if shown_rule is not None and paused.get(shown_rule):
		return "pausa"
	if h.get("margin") is not None and h["margin"] < calib.margin_min:
		return "margem"
	return "outro"


def moment(pr, evs, final_cell_piece, final_when, cache, calib, rej_all):
	"""Os buracos do céu com m >= 3 no estado ``pr`` (= prefixo ``evs``): com e sem cartão."""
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
	rej = collections.defaultdict(set)
	for pid, cell, _o in pr.model.rejections:
		if cell is not None:
			rej[tuple(cell)].add(pid)
	pool = set(F.pool_ids(pr))
	rows = []
	for h in res["holes"]:
		if "error" in h or pr.profile.zone_of(*h["cell"]) != CEU:
			continue
		cell = tuple(h["cell"])
		nocc = occ_neighbours(pr, cell)
		if max(h["m"], nocc) < 3:
			continue
		rule = F.suggestion_rule(h["m"], h.get("d1"), h.get("d2"), calib)
		truth = final_cell_piece.get(cell)
		t_rank = None
		if truth is not None:
			t_rank = next((c["rank"] for c in h["candidates"] if c["id"] == truth), None)
		c0 = h["candidates"][0] if h["candidates"] else None
		row = {"cell": list(cell), "m": h["m"], "viz_ocupadas": nocc, "viz_fora": nocc > h["m"],
			   "d1": h.get("d1"), "d2": h.get("d2"), "margem": h.get("margin"), "confianca": h["confidence"],
			   "sugestao": h.get("sugestao"), "regra_sem_zona": rule, "c0": (c0["id"] if c0 else None),
			   "c0_grupo": (GR.tiago_member(pr, c0["id"]) if c0 else None), "atribuida": h.get("assigned"),
			   "cartao": (list(shown[cell]) if cell in shown else None),
			   "verdade": truth, "verdade_quando": final_when.get(cell), "verdade_no_pool": (truth in pool if truth else None),
			   "verdade_rank": t_rank, "verdade_rejeitada_aqui": (truth in rej.get(cell, ()) if truth else None),
			   "n_rejeitadas_aqui": len(rej.get(cell, ()))}
		if cell not in shown:
			row["motivo"] = motive(h, rule, paused, calib)
		rows.append(row)
	return {"pausa": paused, "n_buracos": res["n_holes"], "n_pool": res["n_pool"], "linhas": rows}


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("saida")
	ap.add_argument("--desde", default="2026-11-30T20")
	ap.add_argument("--sem-replay", action="store_true")
	a = ap.parse_args(argv)
	t0 = time.time()
	base = Project.open(a.copia)
	evs = read_log(base.log_path)
	calib = F.calibration(base)
	final = {}
	when = {}
	for pid, p in base.pieces.items():
		if p.estado == "colocada" and p.celula is not None:
			final[tuple(p.celula)] = pid
	for i, e in enumerate(evs):
		if e.get("action") == "placed" and e.get("cell"):
			when[tuple(e["cell"])] = i
	i0 = next(i for i, e in enumerate(evs) if e.get("t", "") >= a.desde)
	cuts = [i0] + [i + 1 for i in range(i0, len(evs)) if evs[i]["action"] in ("hole_confirmed", "hole_rejected")]
	if a.sem_replay:
		cuts = [len(evs)]
	elif cuts[-1] != len(evs):
		cuts.append(len(evs))
	cache = F._Cache(base, calib)
	out = {"desde": a.desde, "i0": i0, "n_eventos": len(evs), "calib": calib.to_dict(), "momentos": []}
	for k, n in enumerate(cuts):
		pr = project_at(base, evs[:n])
		cache.rebind(pr)
		mo = moment(pr, evs[:n], final, when, cache, calib, None)
		mo.update({"n": n, "t": evs[n - 1].get("t"), "ultimo": {x: evs[n - 1].get(x) for x in ("action", "piece", "cell", "regra")}})
		out["momentos"].append(mo)
		sc = [r for r in mo.get("linhas", []) if r["cartao"] is None]
		print(f"[{k + 1}/{len(cuts)}] n={n} {mo.get('t')}: céu m>=3 {len(mo.get('linhas', []))}, sem cartão {len(sc)} "
			  + ", ".join(f"{tuple(r['cell'])}:{r['motivo']}" for r in sc) + f"  ({time.time() - t0:.0f} s)", flush=True)
	# resumo por (buraco, motivo) ao longo dos momentos
	agg = collections.defaultdict(lambda: collections.Counter())
	for mo in out["momentos"]:
		for r in mo.get("linhas", []):
			if r["cartao"] is None:
				agg[tuple(r["cell"])][r["motivo"]] += 1
	out["resumo"] = {f"{c[0]},{c[1]}": dict(v) for c, v in sorted(agg.items())}
	tot = collections.Counter()
	for mo in out["momentos"]:
		for r in mo.get("linhas", []):
			if r["cartao"] is None:
				tot[r["motivo"]] += 1
	out["motivos_total"] = dict(tot)
	out["segundos"] = round(time.time() - t0, 1)
	with open(a.saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	print("motivos (buraco x momento):", dict(tot))


if __name__ == "__main__":
	sys.exit(main())
