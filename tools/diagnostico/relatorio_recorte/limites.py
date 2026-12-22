"""Abordagens 3 e 4 do relatório (2026-12-15): o limite físico antes de qualquer transferência de contorno.

Uso: PYTHONPATH=. python tools/diagnostico/relatorio_recorte/limites.py <cópia do projeto>
Só lê. Usa só recortes manuais do Tiago (a verdade de terreno) dos dois lados:
  gémeas   pares de gémeas colocadas em que as duas têm recorte manual: a aresta da gémea rodada 180° e registada
           (cantos + ICP, shape.register_rigid) contra a da peça; distância de ponto a curva (média, P95).
  vizinhas pares de peças adjacentes colocadas com recorte manual nas duas: o lado de B virado para A, alinhado
           (a) só pelos 2 cantos do lado (Kabsch; o meio do lado não entra no alinhamento) e (b) por ICP no próprio
           lado (limite otimista); distância do lado de B ao lado de A (média, P95).
Os dois alinhamentos por ICP medem uma cota inferior (o alinhamento minimiza o que se mede).
"""
import sys

import numpy as np

from src.projeto.state import Project
from src.desenho import recorte_aprendido as RA, render as R
from src.leitura import shape as SH
from src.desenho.render import kabsch_2d, _R
from src.leitura.shape import _nearest

pr = Project.open(sys.argv[1])
exs = dict(RA.exemplos(pr))
mm_of = {pid: R._scan_mmpp(pr, pr.pieces[pid].scan_id) for pid in exs}
cel = {tuple(p.celula): pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula}
man_cel = {pid: tuple(pr.pieces[pid].celula) for pid in exs if pr.pieces[pid].estado == "colocada" and pr.pieces[pid].celula}


def aresta_mm(pid):
	return np.asarray(exs[pid]["aresta_px"], float).reshape(-1, 2) * mm_of[pid]


def dens(p, step=0.02):
	p = np.asarray(p, float)
	seg = np.hypot(*np.diff(p, axis=0).T)
	s = np.concatenate([[0], np.cumsum(seg)])
	u = np.arange(0, s[-1], step)
	return np.stack([np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])], 1)


def pt_curva(a, b):
	"""distância de cada ponto de a à polilinha densa b."""
	from scipy.spatial import cKDTree  # noqa
	return cKDTree(dens(b)).query(a)[0]


def stats(d):
	return float(np.mean(d)), float(np.percentile(d, 95))


try:
	import scipy  # noqa
except ImportError:
	def pt_curva(a, b):  # noqa: F811
		bb = dens(b)
		out = np.empty(len(a))
		for i in range(0, len(a), 256):
			out[i:i + 256] = np.sqrt(((a[i:i + 256, None] - bb[None]) ** 2).sum(-1)).min(1)
		return out

# ---------------- gémeas
G = []
for pid, c in man_cel.items():
	t = cel.get(tuple(pr.profile.twin(*c)))
	if t and t in exs and pid < t:
		a, b = aresta_mm(pid), aresta_mm(t)
		r = SH.register_rigid(b, a, rotation_deg=pr.profile.twin_rotation_deg())
		if not r.get("ok"):
			continue
		d = np.concatenate([pt_curva(dens(r["points_mm"], 0.1), np.vstack([a, a[:1]])),
							pt_curva(dens(np.vstack([a, a[:1]]), 0.1), np.vstack([r["points_mm"], r["points_mm"][:1]]))])
		G.append((pid, t, *stats(d)))
print(f"gémeas com recorte manual nas duas: {len(G)}")
for g in G:
	print(f"  {g[0]}–{g[1]}: média {g[2]:.3f}  P95 {g[3]:.3f} mm")
if G:
	print(f"  mediana das médias {np.median([g[2] for g in G]):.3f}, mediana dos P95 {np.median([g[3] for g in G]):.3f} mm")


# ---------------- vizinhas
def lados(pid):
	s = SH.analyse(aresta_mm(pid), 1.0)
	if not s.ok:
		return None
	c, k = s.c, list(s.corners)
	out = []
	for i in range(4):
		i0, i1 = k[i], k[(i + 1) % 4]
		seg = c[i0:i1 + 1] if i1 > i0 else np.vstack([c[i0:], c[:i1 + 1]])
		out.append((s.sides[i].kind, seg))
	return out


V = []
for pid, (l, c) in man_cel.items():
	for dl, dc in ((0, 1), (1, 0)):
		q = cel.get((l + dl, c + dc))
		if not q or q not in exs:
			continue
		LA, LB = lados(pid), lados(q)
		if LA is None or LB is None:
			continue
		best = None
		for ka, sa in LA:
			for kb, sb in LB:
				if {ka, kb} != {"T", "B"}:
					continue
				sbr = sb[::-1]
				th, tv, _ = kabsch_2d(np.array([sbr[0], sbr[-1]]), np.array([sa[0], sa[-1]]))
				bb = sbr @ _R(th).T + tv
				d = pt_curva(dens(bb, 0.1)[5:-5], sa)
				if best is None or d.mean() < best[0].mean():
					best = (d, bb, sa)
		if best is None:
			continue
		d, bb, sa = best
		# ICP no próprio lado (cota inferior)
		for _ in range(10):
			dd = dens(sa, 0.05)
			th, tv, _ = kabsch_2d(bb, dd[_nearest(bb, dd)])
			bb = bb @ _R(th).T + tv
		d2 = pt_curva(dens(bb, 0.1)[5:-5], sa)
		V.append((pid, q, *stats(d), *stats(d2)))
print(f"\npares de vizinhas com recorte manual nas duas: {len(V)}")
if V:
	a = np.array([v[2:] for v in V])
	print("  alinhados pelos 2 cantos: mediana da média %.3f, mediana do P95 %.3f mm" % (np.median(a[:, 0]), np.median(a[:, 1])))
	print("  alinhados por ICP no lado: mediana da média %.3f, mediana do P95 %.3f mm" % (np.median(a[:, 2]), np.median(a[:, 3])))
	print("  pares com média (ICP) < 0,12 mm: %d de %d" % ((a[:, 2] < 0.12).sum(), len(a)))
