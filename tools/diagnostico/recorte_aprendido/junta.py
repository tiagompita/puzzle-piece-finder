import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import sys, json, numpy as np, cv2
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, vetor as V
pr = Project.open(PROJ)
lat = OV.latest_arestas(pr)
data = []
for pid, o in sorted(lat.items()):
    p = pr.pieces.get(pid)
    if p is None or p.scan_id != o.get('scan_id'): continue
    data.append((pid, R._scan_mmpp(pr, p.scan_id), np.asarray(o['aresta_px'], float).reshape(-1, 2)))
print(len(data), 'arestas')
def nearest(a, v):
    out = np.empty(len(a))
    for i in range(0, len(a), 500):
        out[i:i+500] = np.sqrt(((a[i:i+500, None, :] - v[None, :, :]) ** 2).sum(2)).min(1)
    return out
def run():
    allm, jm, jp, fail, turn = [], [], [], 0, []
    for pid, mm, a in data:
        M = V.modelo(a, mm)
        r = None if M is None else V.desenhar(M, rotulos=True)
        if r is None: fail += 1; continue
        v, el, t = r
        d = nearest(a, v) * mm
        J = np.array([P[k] for L in M['lados'] if L['P'] is not None for P in [L['P']] for k in (0, -1)]) / mm
        if len(J) == 0: continue
        dj = np.sqrt(((a[:, None, :] - J[None]) ** 2).sum(2)).min(1) * mm
        z = dj < 1.5
        allm.append(d.mean()); jm.append(d[z].mean()); jp.append(np.percentile(d[z], 95))
        # dobra máxima do polígono em 0,3 mm perto das junções
        k = 6
        tg = v[np.r_[k:len(v), 0:k]] - v
        ang = np.degrees(np.arctan2(tg[:, 1], tg[:, 0]))
        da = np.abs((np.roll(ang, -k) - ang + 180) % 360 - 180)
        vj = np.sqrt(((v[:, None, :] - J[None]) ** 2).sum(2)).min(1) * mm < 1.0
        turn.append(da[vj].max())
    return dict(n=len(allm), falha=fail, tudo=round(float(np.mean(allm)), 4), junta=round(float(np.mean(jm)), 4), junta_p95=round(float(np.mean(jp)), 4), dobra=round(float(np.mean(turn)), 1))
for rec in (0.0, 0.3, 0.6, 0.9, 1.2):
    for n in (12, 16):
        V.JUNTA_RECUO_MM, V.N_CABECA = rec, n
        print(rec, n, run(), flush=True)
