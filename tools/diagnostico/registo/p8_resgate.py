"""Ronda 2026-12-03 «regras + redigitalizar»: confirmação de que A (``fit._chord_rescue``, o código que se liga) é a R2a
medida por ``p2_regras.py`` (critério em privado/prompts/2026-12-03-regras-redigitalizar.md).

Só leitura numa CÓPIA. Os mesmos estados do registo de previsões que o ``p2_regras.py --so R2a`` (desde 2026-12-02 01:36),
o mesmo modelo refeito evento a evento; em cada estado, os buracos do registo com m >= 3 numa zona com ``dE_p90`` (sem
filtrar por d1: a condição «sem regra por d1 > t_abs ou nenhuma finita» é a do produto) passam por ``rank_hole`` normal e
por ``fit._chord_rescue`` (com as rejeições do lugar excluídas). Compara as propostas distintas (lugar, peça) e o d1 /
margem da 1.ª ocorrência com ``docs/diagnostico/registo/p2_regras.json``.

uso: python tools/diagnostico/registo/p8_resgate.py <cópia> <p2_regras.json> <saída.json>
"""
import collections
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
import p2_regras as P2  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.projeto.state import Model, Project, apply  # noqa: E402


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, ref_fp, saida = argv[0], argv[1], argv[2]
	t0 = time.time()
	base = Project.open(copia)
	evs = K.load_log(copia)
	calib = F.calibration(base)
	calib.resgate_cordas = True
	cache = F._Cache(base, calib)
	sts = [s for s in K.states(copia) if s["t"] >= P2.PREV_T0]
	truth = {tuple(p.celula): pid for pid, p in base.pieces.items() if p.estado == "colocada" and p.celula is not None}
	zones_de = {z for z, v in base.profile.zones().items() if v.get("dE_p90") is not None}
	m = Model(base.profile)
	j = 0
	got = collections.OrderedDict()
	for st in sts:
		n = st["log_n"]
		while j < n:
			apply(m, evs[j])
			j += 1
		cells = [c for c, h in st["buracos"].items() if h["m"] >= 3 and K.zone(base.profile, c) in zones_de]
		if not cells:
			continue
		pr = Project(base.path, dict(base.meta), base.profile, m)
		pr.events = lambda evs=evs, n=n: evs[:n]
		cache.rebind(pr)
		sg = F.board_sigma(pr, cache, {})["sigma"]
		hq = F.hole_queries(pr, cells=cells, cache=cache)
		pa = F.pool_arrays(F.pool_items(pr, cache=cache))
		rej = F._rejected_for(pr)
		for h in hq:
			ex = rej.get(tuple(h.cell), ())
			r = F.rank_hole(h, pa, calib=calib, sigma=sg, top=3, exclude=ex)
			if "error" in r:
				continue
			r3 = F._chord_rescue(r, h, pa, calib, sg, 3, ex, F.uma_zone_ok(base.profile, h.cell))
			if r3 is r or r3.get("sugestao") != F.REGRA_RESGATE:
				continue
			key = (tuple(h.cell), r3["candidates"][0]["id"])
			if key not in got:
				tr = truth.get(tuple(h.cell))
				got[key] = {"cell": list(h.cell), "piece": key[1], "log_n": n, "t": evs[n - 1]["t"], "m": h.m, "d1": r3["d1"],
							"margem": r3["margin"], "verdade": tr, "acerto": (None if tr is None else tr == key[1])}
	with open(ref_fp, encoding="utf-8") as f:
		ref = {(tuple(x["cell"]), x["piece"]): x for x in json.load(f)["R2a"]["propostas"]}
	iguais = set(got) == set(ref)
	diffs = []
	for k in sorted(set(got) | set(ref)):
		a, b = got.get(k), ref.get(k)
		if a is None or b is None:
			diffs.append({"chave": [list(k[0]), k[1]], "so_em": "produto" if b is None else "p2"})
			continue
		for f_ in ("log_n", "m"):
			if a[f_] != b[f_]:
				diffs.append({"chave": [list(k[0]), k[1]], "campo": f_, "produto": a[f_], "p2": b[f_]})
		for f_ in ("d1", "margem"):
			if round(a[f_], 6) != round(b[f_], 6):
				diffs.append({"chave": [list(k[0]), k[1]], "campo": f_, "produto": a[f_], "p2": b[f_]})
	out = {"estados": len(sts), "propostas": list(got.values()), "iguais_ao_p2": iguais and not diffs, "diferencas": diffs,
		   "segundos": round(time.time() - t0)}
	K.write_json(saida, out)
	print("estados", len(sts), "propostas", [(x["cell"], x["piece"], x["t"], round(x["d1"], 3), round(x["margem"], 3), x["acerto"]) for x in got.values()])
	print("IGUAIS ao p2_regras.json" if out["iguais_ao_p2"] else f"DIFERENTES: {diffs}")


if __name__ == "__main__":
	main()
