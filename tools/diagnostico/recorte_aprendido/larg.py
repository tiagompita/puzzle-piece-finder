import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import pickle, numpy as np, cv2
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, vetor as V
pr = Project.open(PROJ); lat = OV.latest_arestas(pr)
data = pickle.load(open(OUT + '/auto.pkl', 'rb'))
def sdist(m):
    m = m.astype(np.uint8); return cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
rows = []
for pid, mm, sil, fc, sup, gt, off in data:
    cs = max(cv2.findContours(gt.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0, :].astype(float)
    tg = np.roll(cs, -4, 0) - np.roll(cs, 4, 0); n = np.stack([tg[:, 1], -tg[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    if np.mean(np.sum(n * (cs - cs.mean(0)), 1)) < 0: n = -n
    e = sdist(sil)[cs[:, 1].astype(int), cs[:, 0].astype(int)] * mm
    W = e[n[:, 0] < -0.92]; S = e[n[:, 1] > 0.92]; E = e[n[:, 0] > 0.92]; N = e[n[:, 1] < -0.92]
    p = pr.pieces[pid]; sc = OV.scan_size(pr, p.scan_id)
    cx, cy = (p.bbox[0] + p.bbox[2] / 2) * mm, (p.bbox[1] + p.bbox[3] / 2) * mm
    rows.append((np.median(W), np.median(S), np.median(E), np.median(N), cx, cy, o := 0))
A = np.array(rows)[:, :6]
print('medianas O,S,E,N:', np.round(np.median(A[:, :4], 0), 3), 'dp:', np.round(A[:, :4].std(0), 3))
for k, nm in ((0, 'O'), (1, 'S')):
    for j, c in ((4, 'x'), (5, 'y')):
        r = np.corrcoef(A[:, k], A[:, j])[0, 1]; b = np.polyfit(A[:, j], A[:, k], 1)
        print(nm, c, 'r=%.2f' % r, 'largura = %.3f + %.4f*%s' % (b[1], b[0], c))
X = np.c_[np.ones(len(A)), A[:, 4], A[:, 5]]
for k, nm in ((0, 'O'), (1, 'S')):
    b, res, *_ = np.linalg.lstsq(X, A[:, k], rcond=None); pred = X @ b
    print(nm, 'plano', np.round(b, 4), 'dp resid %.3f (antes %.3f)' % ((A[:, k] - pred).std(), A[:, k].std()))
print('x range', A[:, 4].min(), A[:, 4].max(), 'y', A[:, 5].min(), A[:, 5].max())
np.save(OUT + '/larg.npy', A)
