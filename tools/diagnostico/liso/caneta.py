"""Caneta de curvatura: pontos certos na borda do corte traçado, unidos por uma curva suave (Catmull-Rom fechada)."""
import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.desenho import overrides as OV, render as R, sombra as SB, contorno as C
from gt25 import fill, signed_by_side, lat, pr
out = sys.argv[1]
STEP_MM, CONF = 0.8, float(sys.argv[2]) if len(sys.argv) > 2 else 25.0
def catmull(P, n=12):
    P = np.asarray(P, float); m = len(P); o = []
    for i in range(m):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % m], P[(i + 2) % m]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            o.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(o)
def caneta(crop, face, mm):
    cs, _ = cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
    c = np.stack([C._smooth_closed(c[:, 0], 0.15 / mm), C._smooth_closed(c[:, 1], 0.15 / mm)], 1)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    k = np.searchsorted(L, np.arange(0, L[-1], STEP_MM / mm)); k = k[k < len(c)]
    lab = cv2.cvtColor(crop.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    t = np.roll(c, -3, 0) - np.roll(c, 3, 0); nrm = np.stack([t[:, 1], -t[:, 0]], 1); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    p = c[0] + nrm[0] * 4
    if face[int(np.clip(p[1], 0, face.shape[0]-1)), int(np.clip(p[0], 0, face.shape[1]-1))]: nrm = -nrm   # para fora
    pts, conf = [], []
    for i in k:
        a = c[i] - nrm[i] * 0.5 / mm; b = c[i] + nrm[i] * 0.5 / mm
        ia = lab[int(np.clip(a[1], 0, lab.shape[0]-1)), int(np.clip(a[0], 0, lab.shape[1]-1))]
        ib = lab[int(np.clip(b[1], 0, lab.shape[0]-1)), int(np.clip(b[0], 0, lab.shape[1]-1))]
        conf.append(np.linalg.norm(ia - ib)); pts.append(c[i])
    pts, conf = np.array(pts), np.array(conf)
    ok = conf >= CONF
    if ok.sum() < 12: ok[:] = True
    curva = catmull(pts[ok])
    m = np.zeros(face.shape, np.uint8); cv2.fillPoly(m, [np.round(curva).astype(np.int32)], 1)
    return m > 0, pts, ok, curva
E = {"corte": [], "caneta": []}; vis = []
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    mm = R._scan_mmpp(pr, p.scan_id); rgb = OV.load_scan_rgb(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.maximum(np.floor(auto.min(0)).astype(int) - 40, 0); x1, y1 = np.ceil(auto.max(0)).astype(int) + 40
    crop = rgb[off[1]:y1, off[0]:x1]; sh = crop.shape[:2]
    idx = fill(auto, sh, off); gt = fill(o["aresta_px"], sh, off)
    face = SB.face_by_shift(idx, mm, (1.0, -1.0))
    cm, pts, ok, curva = caneta(crop, face, mm)
    for k, msk in (("corte", face), ("caneta", cm)):
        s, _ = signed_by_side(msk, gt, mm); E[k].append(np.abs(s).mean())
    if pid in ("P0080", "P0347"):
        v = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR); sc = 3
        v = cv2.resize(v, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
        cg, _ = cv2.findContours(gt.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(v, [c * sc for c in cg], -1, (0, 255, 255), 1, cv2.LINE_AA)
        cv2.polylines(v, [np.round(curva * sc).astype(np.int32)], True, (255, 255, 0), 1, cv2.LINE_AA)
        for q, g in zip(pts, ok):
            cv2.circle(v, tuple(np.round(q * sc).astype(int)), 3, (0, 200, 0) if g else (0, 0, 255), -1, cv2.LINE_AA)
        vis.append(v)
print("erro medio vs a tua linha: corte %.3f mm, caneta %.3f mm (n=%d)" % (np.mean(E["corte"]), np.mean(E["caneta"]), len(E["corte"])))
H = max(x.shape[0] for x in vis)
cv2.imwrite(os.path.join(out, "caneta.jpg"), np.hstack([np.pad(x, ((0, H - x.shape[0]), (0, 12), (0, 0)), constant_values=255) for x in vis]), [cv2.IMWRITE_JPEG_QUALITY, 90])
