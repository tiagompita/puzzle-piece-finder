import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import pickle, numpy as np, cv2, sys
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, vetor as V
pr = Project.open(PROJ)
data = pickle.load(open(OUT + '/auto.pkl', 'rb'))
def sdist(m):
    m = m.astype(np.uint8); return cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
def bd(m): return cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
def dist(m, gt, mm):
    e1 = np.zeros(m.shape, np.uint8); cv2.drawContours(e1, bd(m), -1, 1)
    e2 = np.zeros(m.shape, np.uint8); cv2.drawContours(e2, bd(gt), -1, 1)
    d1 = cv2.distanceTransform(1 - e1, cv2.DIST_L2, 5); d2 = cv2.distanceTransform(1 - e2, cv2.DIST_L2, 5)
    return (d2[e1 > 0].mean() + d1[e2 > 0].mean()) / 2 * mm, (m & ~gt).sum() * mm * mm, (gt & ~m).sum() * mm * mm
scans = {}
F = []
for pid, mm, sil, fc, sup, gt, off in data:
    p = pr.pieces[pid]
    if p.scan_id not in scans: scans[p.scan_id] = OV.load_scan_rgb(pr, p.scan_id)
    H, W = sil.shape
    rgb = scans[p.scan_id][off[1]:off[1] + H, off[0]:off[0] + W]
    if rgb.shape[:2] != (H, W):
        rgb = cv2.copyMakeBorder(rgb, 0, H - rgb.shape[0], 0, W - rgb.shape[1], cv2.BORDER_REPLICATE)
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
    ds = sdist(sil) * mm; df = sdist(fc) * mm
    inter = ds > 3.0
    ref = np.median(lab[inter], 0) if inter.sum() > 50 else np.median(lab[sil], 0)
    gy, gx = np.gradient(cv2.GaussianBlur(ds, (0, 0), 2)); nrm = np.hypot(gx, gy) + 1e-6
    nx, ny = -gx / nrm, -gy / nrm          # normal para fora
    Lb = cv2.GaussianBlur(lab[..., 0], (0, 0), 1.0)
    gLy, gLx = np.gradient(Lb)
    dL_n = gLx * nx + gLy * ny            # variação de L* para fora
    # L* e croma 0,4 e 0,8 mm para dentro (ao longo da normal)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    def dentro(k):
        s = k / mm
        return cv2.remap(lab, xx - (nx * s).astype(np.float32), yy - (ny * s).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    l4, l8 = dentro(0.4), dentro(0.8)
    lo = cv2.remap(lab, xx + (nx * 0.4 / mm).astype(np.float32), yy + (ny * 0.4 / mm).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    feats = np.stack([ds, df, nx, ny, lab[..., 0], lab[..., 1], lab[..., 2], chroma, lab[..., 0] - ref[0], lab[..., 1] - ref[1], lab[..., 2] - ref[2],
                      dL_n, np.hypot(gLx, gLy), l4[..., 0] - lab[..., 0], l8[..., 0] - lab[..., 0], lo[..., 0] - lab[..., 0], lo[..., 1], np.hypot(l4[..., 1], l4[..., 2]) - chroma, np.full((H, W), ref[0])], -1).astype(np.float32)
    band = (ds > -0.4) & (ds < 2.6)
    F.append((pid, mm, feats, band, gt, ds, fc, sup, sil))
print('feats ok', len(F), flush=True)
rng = np.random.default_rng(0)
K = 5; idx = rng.permutation(len(F)); folds = [idx[i::K] for i in range(K)]
res_h, res_m, res_mv = [], [], []
out = {}
for f in range(K):
    te = set(folds[f].tolist())
    X, Y = [], []
    for i, (pid, mm, feats, band, gt, ds, fc, sup, sil) in enumerate(F):
        if i in te: continue
        ys, xs = np.nonzero(band); s = rng.choice(len(ys), min(1200, len(ys)), replace=False)
        X.append(feats[ys[s], xs[s]]); Y.append(gt[ys[s], xs[s]].astype(np.int32))
    X = np.vstack(X); Y = np.concatenate(Y)
    rt = cv2.ml.RTrees_create(); rt.setMaxDepth(10); rt.setMinSampleCount(20); rt.setActiveVarCount(5)
    rt.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, 25, 0)); rt.setRegressionAccuracy(0)
    rt.train(X, cv2.ml.ROW_SAMPLE, Y.astype(np.float32))      # regressão = probabilidade
    for i in folds[f]:
        pid, mm, feats, band, gt, ds, fc, sup, sil = F[i]
        ys, xs = np.nonzero(band)
        pr_ = rt.predict(feats[ys, xs])[1].ravel()
        P = np.where(ds >= 2.6, 1.0, 0.0).astype(np.float32); P[ys, xs] = pr_
        P = cv2.GaussianBlur(P, (0, 0), 1.0)
        m = P > 0.5
        n, lb, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
        if n > 1: m = lb == (1 + np.argmax(st[1:, cv2.CC_STAT_AREA]))
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
        vm = V.mascara(fc, mm, suporte=sup); hoje = (vm > 127) if vm is not None else fc
        vm2 = V.mascara(m, mm); mv = (vm2 > 127) if vm2 is not None else m
        res_h.append(dist(hoje, gt, mm)); res_m.append(dist(m, gt, mm)); res_mv.append(dist(mv, gt, mm))
        out[pid] = (hoje, m, mv)
    print('fold', f, np.round(np.mean(res_h, 0), 3), np.round(np.mean(res_m, 0), 3), np.round(np.mean(res_mv, 0), 3), flush=True)
pickle.dump(out, open(OUT + '/aprende_out.pkl', 'wb'))
a, b, c = np.array(res_h), np.array(res_m), np.array(res_mv)
print('HOJE     dist %.3f mm  sobra %.2f  come %.2f mm2' % tuple(a.mean(0)))
print('APRENDIDO dist %.3f mm  sobra %.2f  come %.2f mm2' % tuple(b.mean(0)))
print('APR+VETOR dist %.3f mm  sobra %.2f  come %.2f mm2' % tuple(c.mean(0)))
print('pecas melhores (apr+vetor < hoje):', int((c[:, 0] < a[:, 0]).sum()), 'de', len(a))
