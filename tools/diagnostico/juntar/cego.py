"""Medição às cegas de «crescer e juntar grupos soltos» (src/encaixe/juntar.py, ronda 2026-12-17).

Peças colocadas fingem-se soltas e em grupos soltos: numa zona escolhe-se uma região ligada de R células colocadas,
tira-se uma amostra de n peças ao acaso; parte delas forma grupos falsos (componentes ligadas da amostra no tabuleiro,
2 a 6 peças, com a disposição e rotação verdadeiras), o resto fica solto. O monte real de hoje (soltas + membros dos
grupos soltos, :func:`src.encaixe.fit.pool_ids`) entra também, e as soltas reais podem ser sugeridas (contam como erradas).
Corre :func:`src.encaixe.juntar.propostas` com os custos do produto e compara com o tabuleiro: uma sugestão é certa quando
todas as suas ligações o são (as duas peças em células vizinhas com esses lados virados um para o outro).
Possíveis = soltas da amostra que tocam num grupo falso + pares de grupos falsos que se tocam.

Só leitura sobre uma CÓPIA do projeto. uso: python tools/diagnostico/juntar/cego.py <copia> [--n 100] [--reps 3]
[--semente 17] [--regiao 300] [--json saida.json]
"""
import argparse, collections, io, json, os, random, sys, time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools", "diagnostico", "soltas"))
from src.encaixe import fit as F  # noqa: E402
from src.encaixe import juntar as JU  # noqa: E402
from src.encaixe import soltas as SO  # noqa: E402
from src.projeto.state import Project  # noqa: E402
from cego import ZONAS, certa, regiao, verdade  # noqa: E402


def grupos_falsos(amostra, cell_of, at, rng, frac=0.5):
	"""Grupos ligados de 2–6 peças da amostra (BFS a partir de sementes ao acaso) até ``frac`` da amostra."""
	livre, out = set(amostra), []
	ordem = list(amostra)
	rng.shuffle(ordem)
	alvo = int(len(amostra) * frac)
	usados = 0
	for s in ordem:
		if usados >= alvo or s not in livre:
			continue
		k = rng.randint(2, 6)
		g, q = [s], [s]
		livre.discard(s)
		while q and len(g) < k:
			x = q.pop(0)
			l, c = cell_of[x]
			viz = [at.get((l + a, c + b)) for a, b in F.STEP.values()]
			rng.shuffle(viz)
			for o in viz:
				if o in livre and len(g) < k:
					livre.discard(o)
					g.append(o)
					q.append(o)
		if len(g) >= 2:
			out.append(g)
			usados += len(g)
		else:
			livre.add(s)
	return out, sorted(livre)


def main(argv=None):
	sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)
	ap = argparse.ArgumentParser()
	ap.add_argument("projeto")
	ap.add_argument("--n", type=int, default=100)
	ap.add_argument("--reps", type=int, default=3)
	ap.add_argument("--semente", type=int, default=17)
	ap.add_argument("--regiao", type=int, default=300)
	ap.add_argument("--cortes", default="0.8")
	ap.add_argument("--margens", default="1.1")
	ap.add_argument("--json")
	a = ap.parse_args(argv)
	t0 = time.time()
	pr = Project.open(a.projeto)
	calib = F.calibration(pr)
	cache = F._Cache(pr, calib)
	cell_of, dirs, at = verdade(pr, cache)
	zona = {pid: F.zone_of(c, pr.profile) for pid, c in cell_of.items()}
	real = F.pool_ids(pr)
	real_soltas = {p for p in real if pr.pieces[p].estado in SO.LOOSE and not pr.pieces[p].same_as}
	rng = random.Random(a.semente)
	grid = [(float(c), float(m)) for c in a.cortes.split(",") for m in a.margens.split(",")]
	res = collections.defaultdict(list)
	erros, todas = [], []
	for zn, zs in ZONAS.items():
		cand = [p for p in cell_of if zona[p] in zs]
		if len(cand) < 40:
			continue
		for rep in range(a.reps):
			reg = cand if len(cand) < a.regiao // 2 else regiao(cell_of[rng.choice(cand)], a.regiao, zs, at, zona)
			amostra = rng.sample(reg, min(a.n, len(reg)))
			gs, livres = grupos_falsos(amostra, cell_of, at, rng)
			lays = {f"F{k:02d}": {p: (cell_of[p][0], cell_of[p][1], dirs[p]["N"]) for p in g} for k, g in enumerate(gs)}
			membro = {p: g for g, l in lays.items() for p in l}
			items = F.pool_items(pr, pieces=sorted(set(amostra) | set(real)), cache=cache)
			ids = [it.id for it in items]
			meta, M = SO.custos(items, calib)
			# possíveis: soltas da amostra que tocam num grupo; pares de grupos que se tocam
			pos_s, pos_g = 0, set()
			sl = set(livres)
			for p in livres:
				l, c = cell_of[p]
				if any(membro.get(at.get((l + x, c + y))) for x, y in F.STEP.values()):
					pos_s += 1
			for p, g in membro.items():
				l, c = cell_of[p]
				for x, y in F.STEP.values():
					o = membro.get(at.get((l + x, c + y)))
					if o and o != g:
						pos_g.add(tuple(sorted((g, o))))
			for (cut, mg) in grid:
				ps = JU.propostas(pr, ids, meta, M, items=items, layouts=lays, elegiveis=set(livres) | real_soltas,
								  custo_max=cut, margem_min=mg)
				ok = [all(certa(t, cell_of, dirs, at) for t in (JU.parse_id(p["id"]) or [])) for p in ps]
				for p, o in zip(ps, ok):
					todas.append({"zona": zn, "rep": rep, "corte": cut, "margem_min": mg, "tipo": p["tipo"], "conectora": bool(p["soltas"]) and p["tipo"] == "juntar",
								  "ok": bool(o), "custo": p["custo"], "margem": p["margem"], "fortes": p["fortes"], "contactos": p["contactos"],
								  "real": any(s in real_soltas for s in p["soltas"]), "n_links": len(p["ligacoes"])})
					if not o:
						erros.append({"zona": zn, "tipo": p["tipo"], "id": p["id"], "custo": p["custo"], "fortes": p["fortes"],
									  "real": any(s in real_soltas for s in p["soltas"])})
				r = dict(pos_s=pos_s, pos_g=len(pos_g), n_grupos=len(gs), livres=len(livres),
						 cres=sum(1 for p in ps if p["tipo"] == "crescer"), cres_ok=sum(1 for p, o in zip(ps, ok) if o and p["tipo"] == "crescer"),
						 jun=sum(1 for p in ps if p["tipo"] == "juntar"), jun_ok=sum(1 for p, o in zip(ps, ok) if o and p["tipo"] == "juntar"),
						 con=sum(1 for p in ps if p["tipo"] == "juntar" and p["soltas"]),
						 con_ok=sum(1 for p, o in zip(ps, ok) if o and p["tipo"] == "juntar" and p["soltas"]),
						 forte=sum(1 for p in ps if p["fortes"] >= 2), forte_ok=sum(1 for p, o in zip(ps, ok) if o and p["fortes"] >= 2))
				res[(zn, cut, mg)].append(r)
				print(f"{zn} rep{rep} c≤{cut} m≥{mg}: grupos {len(gs)}, soltas {len(livres)}, possíveis {pos_s} soltas + {len(pos_g)} pares de grupos | "
					  f"crescer {r['cres_ok']}/{r['cres']} certas, juntar {r['jun_ok']}/{r['jun']} (conectoras {r['con_ok']}/{r['con']}), "
					  f"≥2 contactos fortes {r['forte_ok']}/{r['forte']} ({time.time() - t0:.0f} s)")
	print("\nsoma por zona: crescer certas/total | juntar certas/total | possíveis (soltas que tocam num grupo, pares de grupos)")
	out = {}
	for k, rs in res.items():
		s = {f: sum(r[f] for r in rs) for f in rs[0]}
		out["|".join(map(str, k))] = s
		print(f"{k}: crescer {s['cres_ok']}/{s['cres']} | juntar {s['jun_ok']}/{s['jun']} (conectoras {s['con_ok']}/{s['con']}) | "
			  f"≥2 fortes {s['forte_ok']}/{s['forte']} | possíveis {s['pos_s']} + {s['pos_g']}")
	if a.json:
		with open(a.json, "w", encoding="utf-8") as f:
			json.dump({"semente": a.semente, "n": a.n, "resultados": out, "erros": erros, "todas": todas}, f, ensure_ascii=False, indent=1)
	print(f"fim ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
	main()
