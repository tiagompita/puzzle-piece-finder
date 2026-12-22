"""Ponto 2 da ronda 2026-12-03 (medição das regras R2a e R2c; critérios C2a / C2c em privado/prompts/2026-12-03-registo.md).

Só leitura numa CÓPIA do projeto. O modelo é refeito evento a evento (uma passagem) e, em cada estado do registo de
previsões escolhido, usado tal como está (``Project`` à volta do modelo vivo; ``events()`` = o prefixo).

* **R2a «resgate das cordas»** (todos os estados do registo de previsões desde 2026-12-02 01:36): buracos com m >= 3 numa
  zona com ``dE_p90`` cujo registo diz d1 > ``t_abs`` ou sem candidata; ``rank_hole`` desse buraco com ``chord_cut =
  None`` e as rejeições do lugar excluídas; proposta se d1 <= ``t_abs`` e margem >= 1,30.
* **R2c «grupos do legado como peças soltas»** (1 de cada 5 estados do período + os estados antes das fixações à mão):
  ``fit.rank_all`` com o pool de hoje e com o pool + membros ``em_seccao`` dos grupos do legado por fixar; cartão =
  regra, afetação = 1.ª, regra fora de pausa. Propostas novas de membros do legado; cartões certos de outras peças que
  deixam de existir.

Verdade de um lugar = a peça colocada lá no fim do log.

uso: python tools/diagnostico/registo/p2_regras.py <cópia> <saída.json> [--so R2a|R2c]
"""
import collections
import dataclasses
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.projeto.state import Model, Project, apply  # noqa: E402

PREV_T0 = "2026-12-02T01:36"
MARGEM_R2A = 1.30


def legacy_members(pr) -> list:
	out = set()
	for _gid, s in pr.sections.items():
		if s.fonte == "tiago" or s.anchor.get("anchored"):
			continue
		for pid in s.cells_local:
			p = pr.piece(pid)
			if p.estado == "em_seccao" and not p.same_as:
				out.add(pid)
	return sorted(out)


def cards(res, pt, n, members=None):
	"""{cell: piece} dos cartões possíveis de um ``rank_all``."""
	out = {}
	for h in res.get("holes", []):
		if "error" in h or not h.get("candidates"):
			continue
		rg = h.get("sugestao")
		c0 = h["candidates"][0]["id"]
		if rg is None or h.get("assigned") not in (None, c0) or K.paused_at(pt, rg, n):
			continue
		out[tuple(h["cell"])] = c0
	return out


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	so = argv[argv.index("--so") + 1] if "--so" in argv else None
	t0 = time.time()
	base = Project.open(copia)
	evs = K.load_log(copia)
	calib = F.calibration(base)
	calib_nc = dataclasses.replace(calib, chord_cut=None)
	cache = F._Cache(base, calib)
	pt = K.pause_timeline(evs)
	sts = K.states(copia)
	truth = {tuple(p.celula): pid for pid, p in base.pieces.items() if p.estado == "colocada" and p.celula is not None}
	i0 = next(i for i, e in enumerate(evs) if e.get("t", "") >= K.PERIODO_T0)
	manual = {(e["piece"], tuple(e["cell"])): i for i, e in enumerate(evs) if e.get("action") == "placed" and e.get("origin") == "manual" and i >= i0}
	anchors = {e["section"]: i for i, e in enumerate(evs) if e.get("action") == "section_anchored" and i >= i0
			   and (e.get("anchor") or {}).get("origem") != "grupo"}
	zones_de = {z for z, v in base.profile.zones().items() if v.get("dE_p90") is not None}
	# which states
	want_a = [s for s in sts if s["t"] >= PREV_T0] if so in (None, "R2a") else []
	per = [s for s in sts if s["log_n"] >= i0]
	want_c = set()
	if so in (None, "R2c"):
		want_c = {s["log_n"] for k, s in enumerate(per) if k % 5 == 0}
		for _g, i in anchors.items():
			st = K.state_at(sts, i)
			if st:
				want_c.add(st["log_n"])
	want_a_n = {s["log_n"]: s for s in want_a}
	todo = sorted(set(want_a_n) | want_c)
	m = Model(base.profile)
	j = 0
	r2a = collections.OrderedDict()
	r2c_new = collections.OrderedDict()
	r2c_lost = collections.OrderedDict()
	r2c_states = []
	for n in todo:
		while j < n:
			apply(m, evs[j])
			j += 1
		pr = Project(base.path, dict(base.meta), base.profile, m)
		pr.events = lambda evs=evs, n=n: evs[:n]
		cache.rebind(pr)
		st = want_a_n.get(n)
		if st is not None:
			cells = [c for c, h in st["buracos"].items() if h["m"] >= 3 and K.zone(base.profile, c) in zones_de
					 and (h.get("d1") is None or (calib.t_abs is not None and h["d1"] > calib.t_abs)) and not h.get("regra")]
			if cells:
				sg = F.board_sigma(pr, cache, {})["sigma"]
				hq = F.hole_queries(pr, cells=cells, cache=cache)
				pa = F.pool_arrays(F.pool_items(pr, cache=cache))
				rej = F._rejected_for(pr)
				for h in hq:
					r = F.rank_hole(h, pa, calib=calib_nc, sigma=sg, top=3, exclude=rej.get(tuple(h.cell), ()))
					if "error" in r or r["d1"] is None:
						continue
					ok = r["d1"] <= calib.t_abs and r["margin"] is not None and r["margin"] >= MARGEM_R2A
					key = (tuple(h.cell), r["candidates"][0]["id"])
					if ok and key not in r2a:
						tr = truth.get(tuple(h.cell))
						r2a[key] = {"cell": list(h.cell), "piece": key[1], "log_n": n, "t": evs[n - 1]["t"], "m": h.m,
									"d1": r["d1"], "margem": r["margin"], "verdade": tr,
									"acerto": (None if tr is None else tr == key[1]),
									"antes_da_mao": (manual.get((key[1], key[0])) is not None and n <= manual[(key[1], key[0])])}
		if n in want_c:
			res0 = F.rank_all(pr, calib=calib, cache=cache)
			c0 = cards(res0, pt, n) if "error" not in res0 else {}
			mem = legacy_members(pr)
			orig = F.pool_ids
			try:
				F.pool_ids = lambda project, lote=None, _o=orig, _m=mem: sorted(set(_o(project, lote)) | set(_m))
				res1 = F.rank_all(pr, calib=calib, cache=cache)
			finally:
				F.pool_ids = orig
			c1 = cards(res1, pt, n) if "error" not in res1 else {}
			mset = set(mem)
			nnew = 0
			for cell, pid in c1.items():
				if pid in mset:
					nnew += 1
					key = (cell, pid)
					if key not in r2c_new:
						tr = truth.get(cell)
						r2c_new[key] = {"cell": list(cell), "piece": pid, "log_n": n, "t": evs[n - 1]["t"], "verdade": tr,
										"acerto": (None if tr is None else tr == pid)}
			for cell, pid in c0.items():
				if c1.get(cell) != pid:
					key = (cell, pid)
					if key not in r2c_lost:
						tr = truth.get(cell)
						r2c_lost[key] = {"cell": list(cell), "piece": pid, "log_n": n, "por": c1.get(cell), "verdade": tr,
										 "era_certo": (None if tr is None else tr == pid)}
			r2c_states.append({"log_n": n, "t": evs[n - 1]["t"], "n_membros": len(mem), "cartoes_hoje": len(c0),
							   "cartoes_r2c": len(c1), "membros_com_cartao": nnew})
			print(f"R2c n={n} {evs[n - 1]['t']}: membros {len(mem)}, cartões {len(c0)} -> {len(c1)}, de membros {nnew} "
				  f"({time.time() - t0:.0f} s)", flush=True)

	def prec(d, key="acerto"):
		v = [x[key] for x in d.values() if x[key] is not None]
		return {"n": len(d), "com_verdade": len(v), "acertos": sum(v), "precisao": (round(sum(v) / len(v), 3) if v else None)}
	out = {"R2a": {"propostas": list(r2a.values()), "resumo": prec(r2a),
				   "apanha_mao": [x for x in r2a.values() if x["antes_da_mao"]]},
		   "R2c": {"estados": r2c_states, "propostas": list(r2c_new.values()), "resumo": prec(r2c_new),
				   "perdidos": list(r2c_lost.values()),
				   "perdidos_certos": sum(1 for x in r2c_lost.values() if x["era_certo"]),
				   "apanha_grupos": [x for x in r2c_new.values() if x["acerto"]]},
		   "segundos": round(time.time() - t0)}
	K.write_json(saida, out)
	print("R2a", out["R2a"]["resumo"], "apanha", [(x["piece"], x["cell"]) for x in out["R2a"]["apanha_mao"]])
	for x in r2a.values():
		print("   ", x["cell"], x["piece"], x["t"], "m", x["m"], round(x["d1"], 3), round(x["margem"], 3), x["verdade"], x["acerto"])
	print("R2c", out["R2c"]["resumo"], "perdidos certos", out["R2c"]["perdidos_certos"], "de", len(r2c_lost))
	for x in r2c_new.values():
		print("   ", x["cell"], x["piece"], x["t"], x["verdade"], x["acerto"])


if __name__ == "__main__":
	main()
