import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.desenho import overrides as OV, render as R, sombra as SB, contorno as C
from gt25 import fill, signed_by_side, lat, pr
import importlib.util
bg = np.asarray(pr.profile.background_lab, float)
print("fundo Lab", bg)
def bites(msk, gt, mm, min_mm2=0.3):
    out = []
    for a, b in ((gt, msk), (msk, gt)):
        d = cv2.morphologyEx((a & ~b).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        n, lb, st, _ = cv2.connectedComponentsWithStats(d, connectivity=8)
        out.append(int(sum(1 for i in range(1, n) if st[i, cv2.CC_STAT_AREA] * mm * mm >= min_mm2)))
    return out
data = []
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    mm = R._scan_mmpp(pr, p.scan_id); rgb = OV.load_scan_rgb(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.maximum(np.floor(auto.min(0)).astype(int) - 40, 0); x1, y1 = np.ceil(auto.max(0)).astype(int) + 40
    crop = rgb[off[1]:y1, off[0]:x1]; sh = crop.shape[:2]
    idx = fill(auto, sh, off); gt = fill(o["aresta_px"], sh, off)
    face = SB.face_by_shift(idx, mm, (1.0, -1.0))
    lab = cv2.cvtColor(crop.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    dE = np.linalg.norm(lab - bg[None, None, :], axis=2)
    data.append((pid, mm, crop, face, gt, dE))
def run(T, band):
    E, Bc, Ba = [], 0, 0
    for pid, mm, crop, face, gt, dE in data:
        if T is None: m = face
        else:
            d = cv2.distanceTransform(face.astype(np.uint8), cv2.DIST_L2, 5) * mm
            rem = face & (d <= band) & (dE < T)
            # só o que toca o exterior
            n, lb = cv2.connectedComponents(rem.astype(np.uint8), connectivity=8)
            keep = np.zeros(n, bool); keep[np.unique(lb[rem & (d <= 1.5 * mm)])] = True; keep[0] = False
            m = face & ~keep[lb]
            m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        m = C.smooth_alpha(np.dstack([crop, m.astype(np.uint8) * 255]), mm, 0.25, lambda x: x.copy())[..., 3] > 127
        s, _ = signed_by_side(m, gt, mm); E.append(np.abs(s).mean())
        b = bites(m, gt, mm); Bc += b[0]; Ba += b[1]
    return np.mean(E), Bc, Ba
print("so face:", run(None, 0))
for T in (10, 15, 20, 25, 30):
    for band in (0.3, 0.5):
        print("T", T, "faixa", band, run(T, band))
