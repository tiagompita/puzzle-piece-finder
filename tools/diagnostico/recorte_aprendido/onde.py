import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import pickle, numpy as np, cv2, json
from collections import defaultdict
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, vetor as V, sombra as SB
pr = Project.open(PROJ)
lat = OV.latest_arestas(pr)
data = pickle.load(open(OUT + '/auto.pkl', 'rb'))
def sdist(m):
    m = m.astype(np.uint8)
    return cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
SEC = ['E', 'SE', 'S', 'SO', 'O', 'NO', 'N', 'NE']
acc = defaultdict(list)
rows = []
for pid, mm, sil, fc, sup, gt, off in data:
    o = lat[pid]; ar = np.asarray(o['aresta_px'], float).reshape(-1, 2)
    M = V.modelo(ar, mm); r = None if M is None else V.desenhar(M, rotulos=True)
    vm = V.mascara(fc, mm, suporte=sup)
    if r is None or vm is None: continue
    v, el, t = r
    hoje = vm > 127
    sd = {'indice': sdist(sil), 'face': sdist(fc), 'hoje': sdist(hoje)}
    # pontos da fronteira GT (o polígono do vetor da aresta: liso, com normal)
    q = v - off
    tg = np.roll(q, -3, 0) - np.roll(q, 3, 0); n = np.stack([tg[:, 1], -tg[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    if np.mean(np.sum(n * (q - q.mean(0)), 1)) < 0: n = -n
    ang = (np.degrees(np.arctan2(n[:, 1], n[:, 0])) + 22.5) % 360   # y para baixo: 90 = S
    sec = (ang // 45).astype(int)
    qi = np.clip(np.round(q).astype(int), 0, [gt.shape[1] - 1, gt.shape[0] - 1])
    tipo = np.array([M['lados'][e // 4]['tipo'] for e in el])
    k = el % 4
    parte = np.where(k == 0, 'canto', np.where(k == 2, np.where((t < 0.22) | (t > 0.78), 'pescoco', 'cabeca'), np.where(tipo == 'F', 'liso', 'ombro')))
    # claro/escuro
    p = pr.pieces[pid]
    for nome, s in sd.items():
        e = s[qi[:, 1], qi[:, 0]] * mm     # + = sobra (o automático fica por fora da peça); - = come
        for i in range(len(q)):
            pass
        for sc in range(8):
            z = sec == sc
            if z.any(): acc[(nome, 'dir', SEC[sc])].append((e[z].mean(), np.mean(e[z] > 0.25), np.mean(e[z] < -0.25)))
        for pt in ('canto', 'liso', 'ombro', 'pescoco', 'cabeca'):
            z = parte == pt
            if z.any(): acc[(nome, 'parte', pt)].append((e[z].mean(), np.mean(e[z] > 0.25), np.mean(e[z] < -0.25)))
        for tp in ('T', 'B'):
            for pt in ('pescoco', 'cabeca'):
                z = (parte == pt) & (tipo == tp)
                if z.any(): acc[(nome, 'forma', tp + '-' + pt)].append((e[z].mean(), np.mean(e[z] > 0.25), np.mean(e[z] < -0.25)))
        # sombra-facing (S, SO, O) vs resto por parte
        zs = np.isin(sec, [2, 3, 4])
        for pt in ('liso', 'ombro', 'pescoco', 'cabeca'):
            for lab, zz in (('sombra', zs), ('luz', ~zs)):
                z = (parte == pt) & zz
                if z.any(): acc[(nome, 'lado', pt + '/' + lab)].append((e[z].mean(), np.mean(e[z] > 0.25), np.mean(e[z] < -0.25)))
        acc[(nome, 'tudo', '')].append((np.abs(e).mean(), np.mean(e > 0.25), np.mean(e < -0.25)))
for k in sorted(acc):
    a = np.array(acc[k]); print(f"{k[0]:7s} {k[1]:6s} {k[2]:16s} n={len(a):3d} media {a[:,0].mean():+.3f} mm  sobra>0.25: {100*a[:,1].mean():5.1f}%  come>0.25: {100*a[:,2].mean():5.1f}%")
