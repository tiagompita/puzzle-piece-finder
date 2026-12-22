"""Ponto 2 da ronda 2026-12-03 (diagnóstico): o que o Tiago pôs sem cartão, e porque o programa não o propôs.

Só leitura numa CÓPIA do projeto (o ranking escreve caches em ``render/fit``). Casos: os ``placed`` de origem ``manual``
e os ``section_anchored`` sem ``origem: grupo`` (fixados pelo Tiago no painel do grupo) do período; os ``section_anchored``
de ``origem: grupo`` (cartão de grupo do Montar) são listados à parte, porque foram propostos.

Peça: no estado imediatamente antes do ``placed`` (prefixo do log refeito em memória), o ranking completo do lugar SEM
excluir rejeitadas (``rank_hole`` com o pool do servidor): posição, custo J, d1, margem da peça certa (J/d1), custo por
lado (rms, dl, dE, penalização), a regra que o lugar tinha, se a peça estava rejeitada lá, e as posições da peça certa
ao longo do registo de previsões. Grupo: fonte, candidatos guardados (top 3 do solve do legado) contra a âncora que o
Tiago fixou, ``grupos.likely_place`` no estado antes (sem outros grupos mostrados) e se os membros estão no pool.

uso: python tools/diagnostico/registo/p2_mao.py <cópia> <saída.json>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.encaixe import grupos as GR  # noqa: E402
from src.projeto.state import Project, _replay_model  # noqa: E402


def project_at(base, events):
	m = _replay_model(events, base.profile)
	pr = Project(base.path, dict(base.meta), base.profile, m)
	pr.events = lambda evs=events: list(evs)
	return pr


def piece_case(base, evs, i, cache, calib, sts):
	e = evs[i]
	pid, cell = e["piece"], tuple(e["cell"])
	pr = project_at(base, evs[:i])
	cache.rebind(pr)
	sg = F.board_sigma(pr, cache, {})
	holes = F.hole_queries(pr, cells=[cell], cache=cache)
	items = F.pool_items(pr, cache=cache)
	pa = F.pool_arrays(items)
	h = holes[0]
	r_full = F.rank_hole(h, pa, calib=calib, sigma=sg["sigma"], top=len(pa.ids), exclude=())
	rej = F._rejected_for(pr).get(cell, set())
	r_srv = F.rank_hole(h, pa, calib=calib, sigma=sg["sigma"], top=3, exclude=rej)
	rk = next((c for c in r_full["candidates"] if c["id"] == pid), None)
	in_pool = pid in pa.ids
	best = r_full["candidates"][0] if r_full["candidates"] else None
	hist = []
	for st in sts:
		if st["log_n"] > i:
			break
		hh = st["buracos"].get(cell)
		if hh is None:
			continue
		ids = [c["id"] for c in hh["top"]]
		hist.append((st["log_n"], hh["m"], ids.index(pid) + 1 if pid in ids else None, hh.get("regra"), hh.get("margem")))
	z = pr.profile.zone_of(*cell)
	return {
		"tipo": "peca", "i": i, "t": e["t"], "piece": pid, "cell": list(cell), "zona": K.region(pr.profile, cell), "m": h.m,
		"vizinhas": [(s.direction, s.piece_id) for s in h.sides], "n_pool": len(pa.ids), "no_pool": in_pool,
		"rejeitada_aqui": pid in rej, "rejeitadas_aqui": sorted(rej),
		"rank": (rk["rank"] if rk else None), "J": (rk["J"] if rk else None), "d1": r_full["d1"],
		"margem_peca": (rk["J"] / r_full["d1"] if (rk and r_full["d1"]) else None),
		"por_lado": (rk["per_side"] if rk else None), "rot": (rk["rot"] if rk else None),
		"theta_ranking": (rk["theta_deg"] if rk else None), "theta_tiago": e.get("theta_deg"),
		"melhor": ({k: best[k] for k in ("id", "J", "rot")} | {"por_lado": best["per_side"]} if best else None),
		"servidor": {"d1": r_srv["d1"], "margem": r_srv["margin"], "sugestao": r_srv["sugestao"], "conf": r_srv["confidence"],
					 "top": [c["id"] for c in r_srv["candidates"]]},
		"t_abs": calib.t_abs, "zona_dE": (pr.profile.zones().get(z) or {}).get("dE_p90"),
		"historico": hist,
	}


def group_case(base, evs, i, cache):
	e = evs[i]
	gid = e["section"]
	an = e.get("anchor") or {}
	pr = project_at(base, evs[:i])
	s = pr.sections.get(gid)
	pool = set(F.pool_ids(pr))
	members = sorted(s.cells_local) if s else []
	try:
		lp = GR.likely_place(pr, gid, shown={}, placements={})
	except Exception as ex:  # noqa: BLE001
		lp = {"erro": repr(ex)}
	cands = [{k: cd.get(k) for k in ("cell0", "rot", "mirror", "score", "margin")} for cd in (s.candidates if s else [])]
	final = {"l0": an.get("l0"), "c0": an.get("c0"), "rot": an.get("rot")}
	match = [k + 1 for k, cd in enumerate(cands) if cd.get("cell0") and list(cd["cell0"]) == [final["l0"], final["c0"]]
			 and int(cd.get("rot") or 0) == int(final["rot"] or 0)]
	return {"tipo": "grupo", "i": i, "t": e["t"], "grupo": gid, "fonte": (s.fonte if s else None), "kind": (s.kind if s else None),
			"scan": (s.scan_id if s else None), "n": len(members), "membros": members,
			"membros_no_pool": [p for p in members if p in pool], "origem": an.get("origem"), "rot_fonte": an.get("rot_fonte"),
			"ancora": final, "candidatos": cands, "ancora_e_candidato": match, "lugar_provavel": lp,
			"celulas": [list(c["cell"]) for c in e.get("placements", [])],
			"pecas_celulas": [(c["piece"], c["cell"]) for c in e.get("placements", [])]}


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	base = Project.open(copia)
	evs = K.load_log(copia)
	calib = F.calibration(base)
	cache = F._Cache(base, calib)
	sts = K.states(copia)
	i0 = next(i for i, e in enumerate(evs) if e.get("t", "") >= K.PERIODO_T0)
	out = {"pecas": [], "grupos_mao": [], "grupos_cartao": []}
	for i in range(i0, len(evs)):
		e = evs[i]
		if e.get("action") == "placed" and e.get("origin") == "manual":
			c = piece_case(base, evs, i, cache, calib, sts)
			out["pecas"].append(c)
			print(c["piece"], c["cell"], "m", c["m"], "rank", c["rank"], "J", c["J"] and round(c["J"], 3), "d1",
				  c["d1"] and round(c["d1"], 3), "margem_peca", c["margem_peca"] and round(c["margem_peca"], 3), "t_abs", c["t_abs"],
				  "srv", c["servidor"], "rej", c["rejeitada_aqui"])
			for s in (c["por_lado"] or []):
				print("    ", s)
			print("   melhor", c["melhor"]["id"], round(c["melhor"]["J"], 3), [round(s["cost"], 2) for s in c["melhor"]["por_lado"]])
		elif e.get("action") == "section_anchored":
			g = group_case(base, evs, i, cache)
			(out["grupos_cartao"] if g["origem"] == "grupo" else out["grupos_mao"]).append(g)
			print(g["grupo"], g["fonte"], g["kind"], g["n"], "origem", g["origem"], "ancora", g["ancora"], "cand", g["candidatos"],
				  "match", g["ancora_e_candidato"], "lp", g["lugar_provavel"], "no_pool", len(g["membros_no_pool"]))
	K.write_json(saida, out)


if __name__ == "__main__":
	main()
