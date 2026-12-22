"""Cantos por cruzamento de retas vs cantos atuais: estabilidade das cordas (manual vs auto; gémeas)."""
import sys, numpy as np, json, itertools
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, vetor as V
from src.leitura.shape import analyse
pr = Project.open("projects/alpes")

def cordas(contorno, mm):
    sh = analyse(np.asarray(contorno, float).reshape(-1, 2), mm)
    if not sh.ok: return None
    c, idx = sh.c, [int(i) for i in sh.corners]
    passo = float(np.mean(np.linalg.norm(np.diff(c, axis=0), axis=1)))
    segs = [c[idx[j]:idx[(j+1)%4]+1] if idx[(j+1)%4] > idx[j] else np.vstack([c[idx[j]:], c[:idx[(j+1)%4]+1]]) for j in range(4)]
    ini, fim = [], []
    for s, sd in zip(segs, sh.sides):
        if sd.kind == "F":
            m, d = V._reta_robusta(s); ini.append((m, d)); fim.append((m, d))
        else:
            m, d, _ = V._ombro(s, passo); ini.append((m, d)); m, d, _ = V._ombro(s[::-1], passo); fim.append((m, d))
    Q = []
    for j in range(4):
        q = segs[j][0]; x = V._cruzamento(*fim[(j-1)%4], *ini[j])
        Q.append(x if x is not None and np.linalg.norm(x - q) < V.CANTO_MAX_MM else q)
    Q = np.array(Q)
    novo = [float(np.linalg.norm(Q[(j+1)%4] - Q[j])) for j in range(4)]
    return [sd.kind for sd in sh.sides], [float(x) for x in sh.lens], novo

# M1: manual vs auto
lat = {k: v for k, v in OV.latest_overrides(pr).items() if v.get("metodo") != OV.REPOSICAO and v.get("aresta_px") and v.get("auto_contour_px")}
d_at, d_nv = [], []
for pid, o in sorted(lat.items()):
    mm = R._scan_mmpp(pr, pr.piece(pid).scan_id)
    a = cordas(o["auto_contour_px"], mm); b = cordas(pr.contour_px(pid), mm)
    if a is None or b is None or "".join(a[0]) != "".join(b[0]): continue
    d_at.append(max(abs(x - y) for x, y in zip(a[1], b[1]))); d_nv.append(max(abs(x - y) for x, y in zip(a[2], b[2])))
d_at, d_nv = np.array(d_at), np.array(d_nv)
print("M1 manual vs auto (max corda por peça, n=%d): atual mediana %.2f p90 %.2f >0.3: %d | retas mediana %.2f p90 %.2f >0.3: %d" % (
    len(d_at), np.median(d_at), np.percentile(d_at, 90), (d_at > 0.3).sum(), np.median(d_nv), np.percentile(d_nv, 90), (d_nv > 0.3).sum()))
# M2: gémeas colocadas (o mesmo corte): diferença de cordas pela melhor rotação cíclica com o mesmo padrão de tipos
cel = {tuple(p.celula): pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None}
cache = {}
def cd(pid):
    if pid not in cache:
        c = pr.contour_px(pid); mm = R._scan_mmpp(pr, pr.piece(pid).scan_id)
        cache[pid] = None if c is None else cordas(c, mm)
    return cache[pid]
t_at, t_nv, vis = [], [], set()
for (l, c), pid in cel.items():
    tw = pr.profile.twin(l, c)
    if tw is None or tuple(tw) not in cel: continue
    q = cel[tuple(tw)]
    if (q, pid) in vis: continue
    vis.add((pid, q))
    a, b = cd(pid), cd(q)
    if a is None or b is None: continue
    best = None
    for k in range(4):
        tb = b[0][k:] + b[0][:k]
        if tb != a[0]: continue
        ra = np.mean([abs(x - y) for x, y in zip(a[1], b[1][k:] + b[1][:k])]); rn = np.mean([abs(x - y) for x, y in zip(a[2], b[2][k:] + b[2][:k])])
        if best is None or ra < best[0]: best = (ra, rn)
    if best: t_at.append(best[0]); t_nv.append(best[1])
t_at, t_nv = np.array(t_at), np.array(t_nv)
print("M2 gémeas (média |Δcorda| por par, n=%d): atual mediana %.3f p90 %.3f | retas mediana %.3f p90 %.3f" % (
    len(t_at), np.median(t_at), np.percentile(t_at, 90), np.median(t_nv), np.percentile(t_nv, 90)))
