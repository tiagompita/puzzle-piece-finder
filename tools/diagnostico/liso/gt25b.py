import sys, os, numpy as np, cv2, json
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB, contorno as C
from gt25 import fill, signed_by_side, lat, pr
out = sys.argv[1] if len(sys.argv) > 1 else None
bg = pr.profile.background_lab
res = {"face": [], "desenho": []}
agg = {m: {k: [] for k in "NESW"} for m in res}
vis_rows = []
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    mm = R._scan_mmpp(pr, p.scan_id)
    rgb = OV.load_scan_rgb(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.floor(auto.min(0)).astype(int) - 40; x1, y1 = np.ceil(auto.max(0)).astype(int) + 40
    off = np.maximum(off, 0)
    crop = rgb[off[1]:y1, off[0]:x1]; sh = crop.shape[:2]
    idx = fill(auto, sh, off); gt = fill(o["aresta_px"], sh, off)
    face = SB.face_by_shift(idx, mm, (1.0, -1.0))
    rgba = np.dstack([crop, idx.astype(np.uint8) * 255])
    cl, _ = R._clean(rgba, bg, mm)
    dsp = (cl[..., 3] > 127) & face
    dsp = C.smooth_alpha(np.dstack([crop, dsp.astype(np.uint8)*255]), mm, 0.25, lambda x: x.copy())[..., 3] > 127
    for m, msk in (("face", face), ("desenho", dsp)):
        s, side = signed_by_side(msk, gt, mm)
        res[m].append(float(np.abs(s).mean()))
        for k in "NESW": agg[m][k].append(s[side == k])
    if out and len(vis_rows) < 6 and o.get("t","") >= "2026-12-10T20:50":
        v = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
        for msk, col in ((gt, (0, 255, 255)), (dsp, (255, 0, 255))):
            cs, _ = cv2.findContours(msk.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); cv2.drawContours(v, cs, -1, col, 1)
        vis_rows.append((pid, cv2.resize(v, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)))
for m in res:
    print(m, "erro medio %.3f" % np.mean(res[m]))
    for k in "NESW":
        v = np.concatenate(agg[m][k]); print("   ", k, "mediana %+.3f p10 %+.3f p90 %+.3f" % (np.median(v), np.percentile(v, 10), np.percentile(v, 90)))
if out:
    for pid, im in vis_rows: cv2.imwrite(os.path.join(out, f"gt25_{pid}.png"), im)

def bites(msk, gt, mm, min_mm2=0.3):
    """mordidas: componentes de (tua linha AND NOT automático) com mais de min_mm2, e o que sai a mais"""
    out = []
    for a, b in ((gt, msk), (msk, gt)):
        d = (a & ~b).astype(np.uint8)
        d = cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        n, lb, st, _ = cv2.connectedComponentsWithStats(d, connectivity=8)
        out.append(int(sum(1 for i in range(1, n) if st[i, cv2.CC_STAT_AREA] * mm * mm >= min_mm2)))
    return out
tot = {"face": [0, 0], "desenho": [0, 0]}
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    mm = R._scan_mmpp(pr, p.scan_id); rgb = OV.load_scan_rgb(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.maximum(np.floor(auto.min(0)).astype(int) - 40, 0); x1, y1 = np.ceil(auto.max(0)).astype(int) + 40
    crop = rgb[off[1]:y1, off[0]:x1]; sh = crop.shape[:2]
    idx = fill(auto, sh, off); gt = fill(o["aresta_px"], sh, off)
    face = SB.face_by_shift(idx, mm, (1.0, -1.0))
    cl, _ = R._clean(np.dstack([crop, idx.astype(np.uint8) * 255]), bg, mm)
    dsp = (cl[..., 3] > 127) & face
    for m, msk in (("face", C.smooth_alpha(np.dstack([crop, face.astype(np.uint8)*255]), mm, 0.25, lambda x: x.copy())[..., 3] > 127),
                   ("desenho", C.smooth_alpha(np.dstack([crop, dsp.astype(np.uint8)*255]), mm, 0.25, lambda x: x.copy())[..., 3] > 127)):
        b = bites(msk, gt, mm); tot[m][0] += b[0]; tot[m][1] += b[1]
print("mordidas >0,3 mm2 (comido | a mais) em", len(lat), "pecas:", tot)
