import sys, os, numpy as np
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
import cantos as K
from src.desenho import render as R
pr = K.pr
cel = {tuple(p.celula): pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None}
rows, vis = [], set()
for (l, c), pid in cel.items():
    tw = pr.profile.twin(l, c)
    if tw is None or tuple(tw) not in cel: continue
    q = cel[tuple(tw)]
    if (q, pid) in vis: continue
    vis.add((pid, q))
    a = K.cordas(pr.contour_px(pid), R._scan_mmpp(pr, pr.piece(pid).scan_id)); b = K.cordas(pr.contour_px(q), R._scan_mmpp(pr, pr.piece(q).scan_id))
    if a is None or b is None: continue
    best = None
    for k in range(4):
        if b[0][k:] + b[0][:k] != a[0]: continue
        bb = b[1][k:] + b[1][:k]
        r = np.mean([abs(x - y) for x, y in zip(a[1], bb)])
        if best is None or r < best[0]: best = (r, bb)
    if best is None:
        rows.append((9.9, pid, q, a[0], b[0], "classes diferentes")); continue
    rows.append((best[0], pid, q, a[0], [round(x, 1) for x in a[1]], [round(x, 1) for x in best[1]]))
rows.sort(key=lambda r: -r[0])
print("pares", len(rows), "classes diferentes:", sum(1 for r in rows if r[0] == 9.9))
for r in rows[:14]: print(r)
