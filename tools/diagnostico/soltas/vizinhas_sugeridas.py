"""Sugestões de lugar vizinhas (fetch.json) contra vizinhas verdadeiras: custo dos lados virados um para o outro, decomposto
em forma (rms) e cor (dE). Ronda 2026-12-15 noite (docs/diagnostico/soltas/CEGO.md). Só leitura; correr numa CÓPIA.

uso: python tools/diagnostico/soltas/vizinhas_sugeridas.py <projeto-copia>
"""
import os, sys, json, random, collections, numpy as np
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.encaixe import fit as F, soltas as SO
from src.leitura.shape import f_adjacent
from src.projeto.state import Project
import cego
pr = Project.open(sys.argv[1]); calib = F.calibration(pr); cache = F._Cache(pr, calib)
def comp(a, i, b, j):
	it = F.pool_items(pr, pieces=[a, b], cache=cache); ia = [x.id for x in it].index(a); ib = 1 - ia
	A = it[ia]; fa = f_adjacent([s.kind for s in A.sides])
	hs = F.HoleSide(piece_id=a, direction="N", side=A.sides[i], f_adj=bool(fa[i]), strip=None if A.strips is None else A.strips[i])
	r = F.side_costs(hs, F.pool_arrays([it[ib]]), calib)
	return float(r["rms"][0, j]), float(r["dE"][0, j]), float(r["pen"][0, j]), float(r["cost"][0, j])
ent = json.load(open(os.path.join(sys.argv[1], "fetch.json"), encoding="utf-8"))["entries"]
lp = SO.pares_previstos(pr, ent, cache=cache, calib=calib)   # todas as juntas, qualquer veredito
S = np.array([comp(x["a"], x["i"], x["b"], x["j"]) for x in lp])
print("sugeridas vizinhas: rms p50", np.round(np.percentile(S[:,0],[25,50,75]),2), "dE", np.round(np.nanpercentile(S[:,1],[25,50,75]),1), "pen", np.round(np.percentile(S[:,2],[50,90]),2))
cell_of, dirs, at = cego.verdade(pr, cache)
zona = {p: F.zone_of(c, pr.profile) for p, c in cell_of.items()}
print(collections.Counter(zona.values()))
rng = random.Random(1); T = collections.defaultdict(list)
for p, (l, c) in cell_of.items():
	for d, o in (("E", "W"), ("S", "N")):
		q = at.get((l + F.STEP[d][0], c + F.STEP[d][1]))
		if q is None: continue
		z = zona[p]
		if z == "céu" and rng.random() > 0.1: continue
		T[z].append(comp(p, dirs[p][d], q, dirs[q][o]))
for z, v in T.items():
	v = np.array(v); print(z, len(v), "rms", np.round(np.percentile(v[:,0],[25,50,75]),2), "dE", np.round(np.nanpercentile(v[:,1],[25,50,75]),1), "cost p50/p90", np.round(np.percentile(v[:,3],[50,90]),2))
# zonas das células sugeridas
print(collections.Counter(F.zone_of(tuple(e["cell"]), pr.profile) for e in ent if e.get("cell")))
