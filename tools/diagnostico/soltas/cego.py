"""Medição às cegas das propostas de grupos entre peças soltas (src/encaixe/soltas.py, ronda 2026-12-15).

Peças colocadas fingem-se soltas: numa zona escolhe-se uma região ligada de R células colocadas (a «zona do saco»),
tira-se uma amostra de n peças ao acaso (o «saco digitalizado») e junta-se o monte real de hoje (soltas + membros de
grupos soltos, :func:`src.encaixe.fit.pool_ids`) como peças que não encaixam em nenhuma da amostra. Corre o caminho do produto
(:func:`src.encaixe.soltas.custos`, :func:`src.encaixe.soltas.ligacoes`, :func:`src.encaixe.soltas.agrupar`) com a forma das sugestões
(:func:`src.encaixe.fit.calibration`: o corte aprendido com modelo, senão o índice; ``--indice`` força o índice) e compara com
o tabuleiro: uma ligação é certa quando as duas peças estão em células vizinhas com esses lados virados um para o outro;
uma proposta é certa quando todas as suas ligações o são.

Só leitura: corre sobre uma CÓPIA do projeto (as caches de tiras e lados podem ser escritas em ``render/fit``). Peças com
contorno manual ficam de fora (o corte aprendido foi treinado com elas).

uso: python tools/diagnostico/soltas/cego.py <projeto-copia> [--ns 50,100,200] [--reps 3] [--semente 11]
     [--regiao 300] [--cortes 0.6,0.8,1.0] [--margens 1.0,1.1,1.2] [--indice] [--sem-contactos] [--json saida.json]
"""
import argparse
import collections
import io
import json
import os
import random
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, REPO)
from src.encaixe import fit as F  # noqa: E402
from src.desenho import overrides as OV  # noqa: E402
from src.encaixe import soltas as SO  # noqa: E402
from src.projeto.state import Project  # noqa: E402

ZONAS = {"céu": ("céu",), "montanha+vale": ("montanha/floresta", "vale/aldeia"), "relva": ("relva",)}


def verdade(pr, cache):
	"""``(cell_of, dirs, at)`` das colocadas com forma, pose e 4 lados (sem contorno manual nem repetidas)."""
	cell_of, dirs = {}, {}
	for p in pr.pieces.values():
		if p.estado != "colocada" or p.celula is None or p.same_as or OV.is_manual(p):
			continue
		sh = cache.shape(p.id)
		if sh is None or not sh.ok:
			continue
		d = F.board_dirs(sh, F.placed_theta(pr, p.id))
		if d is None:
			continue
		cell_of[p.id] = tuple(p.celula)
		dirs[p.id] = d
	return cell_of, dirs, {c: k for k, c in cell_of.items()}


def certa(link, cell_of, dirs, at) -> bool:
	a, i, b, j = link
	if a not in cell_of or b not in cell_of:
		return False
	d = {v: k for k, v in dirs[a].items()}[i]
	l, c = cell_of[a]
	o = at.get((l + F.STEP[d][0], c + F.STEP[d][1]))
	return o == b and dirs[b][F.DIRS[(F.DIRS.index(d) + 2) % 4]] == j


def regiao(seed, R, zs, at, zona):
	seen, s, q = [seed], {seed}, [seed]
	while q and len(seen) < R:
		l, c = q.pop(0)
		for a, b in F.STEP.values():
			n = (l + a, c + b)
			if n in at and n not in s and zona[at[n]] in zs:
				s.add(n)
				seen.append(n)
				q.append(n)
	return [at[x] for x in seen]


def pares_verdadeiros(amostra, cell_of, at) -> int:
	s = set(amostra)
	n = 0
	for pid in amostra:
		l, c = cell_of[pid]
		for d in ("E", "S"):
			o = at.get((l + F.STEP[d][0], c + F.STEP[d][1]))
			n += o in s
	return n


def componentes(amostra, cell_of, at) -> list:
	"""Tamanhos dos grupos ligados que a amostra forma no tabuleiro (o que se podia montar com estas peças)."""
	s, vistos, out = set(amostra), set(), []
	for pid in amostra:
		if pid in vistos:
			continue
		q, k = [pid], 0
		vistos.add(pid)
		while q:
			x = q.pop()
			k += 1
			l, c = cell_of[x]
			for a, b in F.STEP.values():
				o = at.get((l + a, c + b))
				if o in s and o not in vistos:
					vistos.add(o)
					q.append(o)
		out.append(k)
	return out


def main(argv=None):
	sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)
	ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	ap.add_argument("projeto")
	ap.add_argument("--ns", default="50,100,200")
	ap.add_argument("--reps", type=int, default=3)
	ap.add_argument("--semente", type=int, default=11)
	ap.add_argument("--regiao", type=int, default=300)
	ap.add_argument("--cortes", default="0.6,0.8,1.0")
	ap.add_argument("--margens", default="1.0,1.1,1.2")
	ap.add_argument("--indice", action="store_true")
	ap.add_argument("--min-pecas", type=int, default=4)
	ap.add_argument("--sem-contactos", action="store_true", help="como antes de 2026-12-16: não testa os contactos que nenhuma ligação cobre")
	ap.add_argument("--sem-lisos", action="store_true", help="como antes de 2026-12-16 (2.ª correção): não testa se o grupo cabe no tabuleiro pelos lados lisos")
	ap.add_argument("--json")
	a = ap.parse_args(argv)
	t0 = time.time()
	pr = Project.open(a.projeto)
	calib = F.FitCalibration.from_profile(pr.profile) if a.indice else F.calibration(pr)
	cache = F._Cache(pr, calib)
	print("forma:", calib.forma or "indice", "| erosão", calib.erosion_mm)
	cell_of, dirs, at = verdade(pr, cache)
	zona = {pid: F.zone_of(c, pr.profile) for pid, c in cell_of.items()}
	print("colocadas utilizáveis", len(cell_of), dict(collections.Counter(zona.values())), f"({time.time() - t0:.0f} s)")
	real = [x for x in F.pool_ids(pr)]
	ns = [int(x) for x in a.ns.split(",")]
	grid = [(float(c), float(m)) for c in a.cortes.split(",") for m in a.margens.split(",")]
	rng = random.Random(a.semente)
	res = collections.defaultdict(lambda: collections.defaultdict(list))
	for zn, zs in ZONAS.items():
		cand = [pid for pid in cell_of if zona[pid] in zs]
		if len(cand) < 40:
			print(zn, ": poucas colocadas", len(cand))
			continue
		for rep in range(a.reps):
			reg = cand if len(cand) < a.regiao // 2 else regiao(cell_of[rng.choice(cand)], a.regiao, zs, at, zona)
			for n in ns:
				amostra = rng.sample(reg, min(n, len(reg)))
				items = F.pool_items(pr, pieces=sorted(set(amostra) | set(real)), cache=cache)
				ids = [it.id for it in items]
				meta, M = SO.custos(items, calib)
				contacto = None if a.sem_contactos else SO.contacto_de(ids, meta, M)
				lisos = None if a.sem_lisos else {it.id: {k for k, sd in enumerate(it.sides) if sd.kind == "F"} for it in items}
				T = pares_verdadeiros(amostra, cell_of, at)
				comp = componentes(amostra, cell_of, at)
				K = a.min_pecas
				T4 = sum(1 for x in comp if x >= K)
				P4 = sum(x for x in comp if x >= K)
				for (cut, mg) in grid:
					ls = SO.ligacoes(ids, meta, M, elegiveis=set(amostra), custo_max=cut, margem_min=mg)
					gs = SO.agrupar(ls, contacto=contacto, lisos=lisos)
					ok_l = sum(certa((x["a"], x["i"], x["b"], x["j"]), cell_of, dirs, at) for x in ls)
					props = [[(x["a"], x["i"], x["b"], x["j"]) for x in g] for g in gs]
					ok_p = [all(certa(t, cell_of, dirs, at) for t in p) for p in props]
					pecas = [len({t[0] for t in p} | {t[2] for t in p}) for p in props]
					res[(zn, n)][(cut, mg)].append(dict(R=len(reg), T=T, lig=len(ls), lig_ok=ok_l, prop=len(props),
														 prop_ok=sum(ok_p), pecas=sum(pecas),
														 pecas_ok=sum(k for k, o in zip(pecas, ok_p) if o),
														 maior=max(pecas) if pecas else 0, T4=T4, P4=P4,
														 prop4=sum(1 for k in pecas if k >= K),
														 prop4_ok=sum(1 for k, o in zip(pecas, ok_p) if o and k >= K),
														 pecas4_ok=sum(k for k, o in zip(pecas, ok_p) if o and k >= K),
														 perdidas_ok=sum(1 for k, o in zip(pecas, ok_p) if o and k < K)))
				r = res[(zn, n)][(SO.CUSTO_MAX, SO.MARGEM_MIN)][-1] if (SO.CUSTO_MAX, SO.MARGEM_MIN) in res[(zn, n)] else None
				print(f"{zn} n={len(amostra)} R={len(reg)} pares verdadeiros {T}"
					  + (f" | regra do produto: {r['lig_ok']}/{r['lig']} ligações certas, {r['prop_ok']}/{r['prop']} propostas certas" if r else "")
					  + f" ({time.time() - t0:.0f} s)")
	out = {}
	print("\nmédia por corrida: zona n | corte margem | pares verdadeiros | ligações certas/total | propostas certas/total | peças em propostas certas/total | maior proposta")
	for (zn, n), g in res.items():
		for (cut, mg), rs in g.items():
			k = len(rs)
			s = {f: sum(r[f] for r in rs) / k for f in ("R", "T", "lig", "lig_ok", "prop", "prop_ok", "pecas", "pecas_ok",
																   "T4", "P4", "prop4", "prop4_ok", "pecas4_ok", "perdidas_ok")}
			s["maior"] = max(r["maior"] for r in rs)
			s["corridas"] = k
			s["precisao_lig"] = (s["lig_ok"] / s["lig"]) if s["lig"] else None
			s["precisao_prop"] = (s["prop_ok"] / s["prop"]) if s["prop"] else None
			out[f"{zn}|{n}|{cut}|{mg}"] = s
			marca = "  <- produto" if (cut, mg) == (SO.CUSTO_MAX, SO.MARGEM_MIN) else ""
			pl = f"{s['precisao_lig']:.0%}" if s["lig"] else "-"
			pp = f"{s['precisao_prop']:.0%}" if s["prop"] else "-"
			print(f"{zn:13} n{n:<4}| c≤{cut} m≥{mg} | {s['T']:5.1f} | {s['lig_ok']:5.1f}/{s['lig']:5.1f} ({pl}) | "
				  f"{s['prop_ok']:5.1f}/{s['prop']:5.1f} ({pp}) | {s['pecas_ok']:5.1f}/{s['pecas']:5.1f} | {s['maior']}{marca}")
			print(f"{'':13}       {a.min_pecas}+ peças: grupos possíveis {s['T4']:5.1f} ({s['P4']:5.1f} peças) | propostas "
				  f"{s['prop4_ok']:4.1f} certas / {s['prop4']:4.1f} ({s['pecas4_ok']:5.1f} peças) | certas escondidas (< {a.min_pecas}) "
				  f"{s['perdidas_ok']:4.1f}")
	if a.json:
		with open(a.json, "w", encoding="utf-8") as f:
			json.dump({"forma": calib.forma or "indice", "semente": a.semente, "resultados": out}, f, ensure_ascii=False, indent=1)
	print(f"fim ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
	main()
