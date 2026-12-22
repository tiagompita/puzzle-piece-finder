import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import sys, json, pickle, numpy as np, cv2
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, vetor as V, sombra as SB
pr = Project.open(PROJ)
lat = OV.latest_arestas(pr)
v0 = SB.corte_mm(pr); ex = SB.corte_extra(pr)
data = []
for pid, o in sorted(lat.items()):
    p = pr.pieces.get(pid)
    if p is None or p.scan_id != o.get('scan_id') or not o.get('auto_contour_px'): continue
    mm = R._scan_mmpp(pr, p.scan_id)
    auto = np.asarray(o['auto_contour_px'], float).reshape(-1, 2); ar = np.asarray(o['aresta_px'], float).reshape(-1, 2)
    off = np.maximum(np.floor(np.minimum(auto.min(0), ar.min(0))).astype(int) - 30, 0); x1, y1 = np.ceil(np.maximum(auto.max(0), ar.max(0))).astype(int) + 30
    sh = (int(y1 - off[1]), int(x1 - off[0]))
    sil = np.zeros(sh, np.uint8); cv2.fillPoly(sil, [np.round(auto - off).astype(np.int32)], 1)
    gt = np.zeros(sh, np.uint8); cv2.fillPoly(gt, [np.round(ar - off).astype(np.int32)], 1)
    fc = SB.face_by_shift(sil > 0, mm, v0, ex); sup = SB.suporte(sil > 0, mm, v0, extra=ex)
    data.append((pid, mm, sil > 0, fc, sup, gt > 0, off))
pickle.dump(data, open(OUT + '/auto.pkl', 'wb'))
print(len(data))
def bd(m):
    return cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
def dist(m, gt, mm):
    # distância média simétrica entre fronteiras (mm) + áreas a mais / a menos (mm2)
    e1 = np.zeros(m.shape, np.uint8); cv2.drawContours(e1, bd(m), -1, 1)
    e2 = np.zeros(m.shape, np.uint8); cv2.drawContours(e2, bd(gt), -1, 1)
    d1 = cv2.distanceTransform(1 - e1, cv2.DIST_L2, 5); d2 = cv2.distanceTransform(1 - e2, cv2.DIST_L2, 5)
    return (d2[e1 > 0].mean() + d1[e2 > 0].mean()) / 2 * mm, (m & ~gt).sum() * mm * mm, (gt & ~m).sum() * mm * mm
def run():
    E = []; f = 0
    for pid, mm, sil, fc, sup, gt, off in data:
        vm = V.mascara(fc, mm, suporte=sup)
        if vm is None: f += 1; continue
        E.append(dist(vm > 127, gt, mm))
    E = np.array(E); return len(E), f, np.round(E.mean(0), 4)
for rec, n in ((0.0, 12), (0.6, 12), (0.6, 16), (0.3, 16), (0.9, 16)):
    V.JUNTA_RECUO_MM, V.N_CABECA = rec, n
    print(rec, n, run(), flush=True)
