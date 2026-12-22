"""O mesmo que cantos.py, mas sobre a FACE (o índice sem a sombra do scanner: índice ∩ índice deslocado por v)."""
import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB
import cantos as K
pr = K.pr
def face_contour(cnt, mm):
    cnt = np.asarray(cnt, float).reshape(-1, 2)
    off = np.floor(cnt.min(0)).astype(int) - 30; sh = tuple((np.ceil(cnt.max(0)).astype(int) + 30 - off)[::-1])
    m = np.zeros(sh, np.uint8); cv2.fillPoly(m, [np.round(cnt - off).astype(np.int32)], 1)
    f = SB.face_by_shift(m > 0, mm, (1.0, -1.0))
    c = max(cv2.findContours(f.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0, :].astype(float)
    return c + off
# M1 na face: a aresta do Tiago (a face verdadeira) vs a face do automático
d_at, d_nv = [], []
for pid, o in sorted(K.lat.items()):
    mm = R._scan_mmpp(pr, pr.piece(pid).scan_id)
    a = K.cordas(face_contour(o["auto_contour_px"], mm), mm); b = K.cordas(o["aresta_px"], mm)
    if a is None or b is None or "".join(a[0]) != "".join(b[0]): continue
    d_at.append(max(abs(x - y) for x, y in zip(a[1], b[1]))); d_nv.append(max(abs(x - y) for x, y in zip(a[2], b[2])))
d_at, d_nv = np.array(d_at), np.array(d_nv)
print("M1f aresta vs face do auto (n=%d): atual mediana %.2f p90 %.2f >0.3: %d | retas mediana %.2f p90 %.2f >0.3: %d" % (
    len(d_at), np.median(d_at), np.percentile(d_at, 90), (d_at > 0.3).sum(), np.median(d_nv), np.percentile(d_nv, 90), (d_nv > 0.3).sum()))
cel = {tuple(p.celula): pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None}
cache = {}
def cd(pid):
    if pid not in cache:
        c = pr.contour_px(pid); mm = R._scan_mmpp(pr, pr.piece(pid).scan_id)
        cache[pid] = None if c is None else K.cordas(face_contour(c, mm), mm)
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
        if b[0][k:] + b[0][:k] != a[0]: continue
        ra = np.mean([abs(x - y) for x, y in zip(a[1], b[1][k:] + b[1][:k])]); rn = np.mean([abs(x - y) for x, y in zip(a[2], b[2][k:] + b[2][:k])])
        if best is None or ra < best[0]: best = (ra, rn)
    if best: t_at.append(best[0]); t_nv.append(best[1])
t_at, t_nv = np.array(t_at), np.array(t_nv)
print("M2f gemeas na face (n=%d): atual mediana %.3f p90 %.3f | retas mediana %.3f p90 %.3f" % (
    len(t_at), np.median(t_at), np.percentile(t_at, 90), np.median(t_nv), np.percentile(t_nv, 90)))
