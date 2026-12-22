"""Ponto 5 da ronda 2026-12-03: regra R5 «recusa que expira» (critério C5 em privado/prompts/2026-12-03-registo.md).

Só leitura numa CÓPIA. Log inteiro. Para cada ``hole_rejected`` não desfeito (peça P, lugar H, m0 vizinhas nesse
momento), depois de cada evento em que H (ainda vazio) passa a ter m > m0 e mais vizinhas do que no ponto anterior, e
enquanto P está no pool: ranking de H com as outras rejeições de H excluídas (P volta a entrar); R5 dispara quando P é a
1.ª e ``suggestion_rule`` dá ``alta`` ou ``uma_vizinha`` (esta só numa zona com ``dE_p90``, como no servidor). No máximo
uma vez por (P, H). Acerto = P é a peça colocada em H no fim do log; incómodo = H acabou com outra peça; sem verdade = H
vazio no fim.

uso: python tools/diagnostico/registo/p5_expira.py <cópia> <saída.json>
"""
import collections
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.projeto.state import Model, Project, apply  # noqa: E402


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	t0 = time.time()
	base = Project.open(copia)
	evs = K.load_log(copia)
	calib = F.calibration(base)
	cache = F._Cache(base, calib)
	gone = K.undone_decisions(evs)
	rp = K.replay(evs, base.profile)
	truth = {tuple(p.celula): pid for pid, p in base.pieces.items() if p.estado == "colocada" and p.celula is not None}
	rejs = []
	for i, e in enumerate(evs):
		if e.get("action") != "hole_rejected" or i in gone or e.get("cell") is None:
			continue
		H = tuple(e["cell"])
		hist = rp["m_hist"].get(H, [])
		m0 = None
		for j, mm in hist:
			if j <= i:
				m0 = mm
		if m0 is None:
			continue
		pts, last = [], m0
		for j, mm in hist:
			if j <= i:
				continue
			if mm is None:
				break
			if mm > m0 and mm > last:
				pts.append(j)
			last = mm
		rejs.append({"i": i, "t": e.get("t"), "piece": e["piece"], "cell": H, "origin": e.get("origin"), "regra": e.get("regra"),
					 "m0": m0, "pontos": pts})
	todo = collections.defaultdict(list)
	for k, r in enumerate(rejs):
		for j in r["pontos"]:
			todo[j + 1].append(k)
	fired = {}
	m = Model(base.profile)
	jj = 0
	for n in sorted(todo):
		while jj < n:
			apply(m, evs[jj])
			jj += 1
		ks = [k for k in todo[n] if k not in fired]
		if not ks:
			continue
		pr = Project(base.path, dict(base.meta), base.profile, m)
		pr.events = lambda evs=evs, n=n: evs[:n]
		cache.rebind(pr)
		pool = set(F.pool_ids(pr))
		ks = [k for k in ks if rejs[k]["piece"] in pool]
		if not ks:
			continue
		sg = F.board_sigma(pr, cache, {})["sigma"]
		pa = F.pool_arrays(F.pool_items(pr, cache=cache))
		rej_at = F._rejected_for(pr)
		for k in ks:
			r = rejs[k]
			hq = F.hole_queries(pr, cells=[r["cell"]], cache=cache)
			if not hq:
				continue
			ex = set(rej_at.get(r["cell"], ())) - {r["piece"]}
			res = F.rank_hole(hq[0], pa, calib=calib, sigma=sg, top=3, exclude=ex)
			if "error" in res or not res["candidates"] or res["candidates"][0]["id"] != r["piece"]:
				continue
			rg = res["sugestao"]
			if rg == F.REGRA_UMA_VIZINHA and not F.uma_zone_ok(base.profile, r["cell"]):
				rg = None
			if rg not in (F.REGRA_ALTA, F.REGRA_UMA_VIZINHA):
				continue
			tr = truth.get(r["cell"])
			fired[k] = {"n": n, "t": evs[n - 1].get("t"), "m": hq[0].m, "d1": res["d1"], "margem": res["margin"], "regra": rg,
						"verdade": tr, "resultado": ("sem_verdade" if tr is None else ("acerto" if tr == r["piece"] else "incomodo"))}
		print(f"n={n} {evs[n - 1].get('t')}: avaliadas {len(ks)}, disparos {len(fired)} ({time.time() - t0:.0f} s)", flush=True)
	rows = []
	for k, r in enumerate(rejs):
		f = fired.get(k)
		tr = truth.get(r["cell"])
		rows.append({**{x: (list(v) if isinstance(v, tuple) else v) for x, v in r.items() if x != "pontos"},
					 "n_pontos": len(r["pontos"]), "disparo": f, "verdade": tr, "peca_acabou_aqui": tr == r["piece"]})
	c = collections.Counter(f["resultado"] for f in fired.values())
	out = {"n_recusas": len(rejs), "com_pontos": sum(1 for r in rejs if r["pontos"]), "disparos": len(fired),
		   "resultado": dict(c), "recusadas_que_acabaram_no_lugar": sum(1 for r in rows if r["peca_acabou_aqui"]),
		   "apanhadas_destas": sum(1 for r in rows if r["peca_acabou_aqui"] and r["disparo"]), "linhas": rows,
		   "segundos": round(time.time() - t0)}
	K.write_json(saida, out)
	print({k: v for k, v in out.items() if k != "linhas"})
	for r in rows:
		if r["disparo"] or r["peca_acabou_aqui"]:
			print(r["t"], r["piece"], r["cell"], r["regra"], "m0", r["m0"], "->", r["disparo"], "acabou aqui" if r["peca_acabou_aqui"] else "")


if __name__ == "__main__":
	main()
