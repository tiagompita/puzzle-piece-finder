import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import pickle, numpy as np, cv2
from src.desenho import sombra as SB
data = pickle.load(open(OUT + '/auto.pkl', 'rb')); A = np.load(OUT + '/larg.npy')
def bd(m): return cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
def dist(m, gt, mm):
    e1 = np.zeros(m.shape, np.uint8); cv2.drawContours(e1, bd(m), -1, 1)
    e2 = np.zeros(m.shape, np.uint8); cv2.drawContours(e2, bd(gt), -1, 1)
    d1 = cv2.distanceTransform(1 - e1, cv2.DIST_L2, 5); d2 = cv2.distanceTransform(1 - e2, cv2.DIST_L2, 5)
    return (d2[e1 > 0].mean() + d1[e2 > 0].mean()) / 2 * mm, (m & ~gt).sum() * mm * mm, (gt & ~m).sum() * mm * mm
def ev(fn):
    E = [dist(SB.face_by_shift(sil, mm, *fn(i)), gt, mm) for i, (pid, mm, sil, fc, sup, gt, off) in enumerate(data)]
    return np.round(np.mean(E, 0), 4)
print('hoje (1,-1)+(0.4,-0.9)', ev(lambda i: ((1.0, -1.0), ((0.4, -0.9),))))
print('(1.0,-1.1) so', ev(lambda i: ((1.0, -1.1), ())))
print('(0.9,-1.0)+(0.3,-1.0)', ev(lambda i: ((0.9, -1.0), ((0.3, -1.0),))))
print('oraculo por peca (O_i,-S_i)', ev(lambda i: ((float(A[i, 0]), -float(A[i, 1])), ())))
print('oraculo + extra', ev(lambda i: ((float(A[i, 0]), -float(A[i, 1])), ((0.4 * A[i, 0], -0.9 * A[i, 1]),))))
print('oraculo -0.085', ev(lambda i: ((float(A[i, 0]) - 0.085, -float(A[i, 1]) + 0.085), ())))
