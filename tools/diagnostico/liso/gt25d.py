import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.desenho import overrides as OV, render as R, sombra as SB, contorno as C
from gt25 import fill, signed_by_side, lat, pr
from gt25c import bites
out = sys.argv[1]
bg = pr.profile.background_lab
lin = lambda crop, m, mm: C.smooth_alpha(np.dstack([crop, m.astype(np.uint8) * 255]), mm, 0.25, lambda x: x.copy())[..., 3] > 127
R1 = {"hoje (desenho)": [[], 0, 0], "so o corte v(1,-1)": [[], 0, 0], "so o corte v(1,-1.08)": [[], 0, 0]}
vis = []
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    mm = R._scan_mmpp(pr, p.scan_id); rgb = OV.load_scan_rgb(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.maximum(np.floor(auto.min(0)).astype(int) - 40, 0); x1, y1 = np.ceil(auto.max(0)).astype(int) + 40
    crop = rgb[off[1]:y1, off[0]:x1]; sh = crop.shape[:2]
    idx = fill(auto, sh, off); gt = fill(o["aresta_px"], sh, off)
    f1 = SB.face_by_shift(idx, mm, (1.0, -1.0)); f2 = SB.face_by_shift(idx, mm, (1.0, -1.08))
    cl, _ = R._clean(np.dstack([crop, idx.astype(np.uint8) * 255]), bg, mm)
    ms = {"hoje (desenho)": lin(crop, (cl[..., 3] > 127) & f1, mm), "so o corte v(1,-1)": lin(crop, f1, mm), "so o corte v(1,-1.08)": lin(crop, f2, mm)}
    for k, m in ms.items():
        s, _ = signed_by_side(m, gt, mm); R1[k][0].append(np.abs(s).mean())
        b = bites(m, gt, mm); R1[k][1] += b[0]; R1[k][2] += b[1]
    if o.get("t", "") >= "2026-12-10T20:50" and len(vis) < 4:
        v = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
        a = v.copy(); b = v.copy()
        for img, m in ((a, ms["hoje (desenho)"]), (b, ms["so o corte v(1,-1.08)"])):
            for msk, col in ((gt, (0, 255, 255)), (m, (255, 0, 255))):
                cs, _ = cv2.findContours(msk.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); cv2.drawContours(img, cs, -1, col, 1)
        f = lambda im: cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
        vis.append(np.hstack([f(a), np.full((a.shape[0]*2, 10, 3), 255, np.uint8), f(b)]))
for k, (e, bc, ba) in R1.items():
    print(f"{k}: erro medio {np.mean(e):.3f} mm, mordidas (comido) {bc}, (a mais) {ba}")
W = max(x.shape[1] for x in vis)
cv2.imwrite(os.path.join(out, "gt25_antes_depois.jpg"), np.vstack([np.hstack([x, np.full((x.shape[0], W-x.shape[1], 3), 255, np.uint8)]) for x in vis]), [cv2.IMWRITE_JPEG_QUALITY, 88])
