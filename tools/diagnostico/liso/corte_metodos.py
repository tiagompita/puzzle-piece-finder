"""Traçar o corte: métodos contra os recortes manuais do Tiago (aresta pintada = verdade)."""
import sys, os, numpy as np, cv2, json
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB, contorno as C
out = sys.argv[1]
pr = Project.open("projects/alpes")
lat = {k: v for k, v in OV.latest_overrides(pr).items() if v.get("metodo") != OV.REPOSICAO and v.get("aresta_px") and v.get("auto_contour_px")}
def fill(poly, shape, off):
    m = np.zeros(shape, np.uint8); cv2.fillPoly(m, [np.round(np.asarray(poly, float).reshape(-1, 2) - off).astype(np.int32)], 1); return m > 0
def bdist(a, b, mm):
    """distâncias (mm) da fronteira de a à fronteira de b"""
    ea = a ^ cv2.erode(a.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    eb = b ^ cv2.erode(b.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    dt = cv2.distanceTransform((~eb).astype(np.uint8), cv2.DIST_L2, 5) * mm
    return dt[ea]
def smooth_mask(m, mm, sig=0.25):
    rgba = np.zeros(m.shape + (4,), np.uint8); rgba[..., 3] = m * 255
    o = C.smooth_alpha(rgba, mm, sig, lambda x: x.copy()); return o[..., 3] > 127
def largest(m):
    n, lb, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4)
    if n <= 1: return m
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); r = lb == k
    # fechar buracos
    ff = r.astype(np.uint8).copy(); h, w = ff.shape; msk = np.zeros((h+2, w+2), np.uint8)
    inv = (~r).astype(np.uint8); cv2.floodFill(inv, msk, (0, 0), 0); return r | (inv > 0)
def m_grabcut(bgr, idx, mm, fg_mm=1.8, iters=3, cut=None):
    d = cv2.distanceTransform(idx.astype(np.uint8), cv2.DIST_L2, 5) * mm
    mask = np.full(idx.shape, cv2.GC_BGD, np.uint8)
    mask[idx] = cv2.GC_PR_FGD
    mask[d > fg_mm] = cv2.GC_FGD
    out_near = cv2.dilate(idx.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ~idx
    mask[out_near] = cv2.GC_PR_BGD
    if cut is not None:
        mask[cut] = cv2.GC_BGD
    bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.setRNGSeed(0)
    cv2.grabCut(bgr, mask, None, bg, fg, iters, cv2.GC_INIT_WITH_MASK)
    m = (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    return smooth_mask(largest(m), mm)
res = []
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    rgb = OV.load_scan_rgb(pr, p.scan_id)
    mm = R._scan_mmpp(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    x0, y0 = np.floor(auto.min(0)).astype(int) - 30; x1, y1 = np.ceil(auto.max(0)).astype(int) + 30
    x0, y0 = max(0, x0), max(0, y0)
    bgr = np.ascontiguousarray(rgb[y0:y1, x0:x1, ::-1]); sh = bgr.shape[:2]; off = np.array([x0, y0])
    idx = fill(auto, sh, off)
    gt = fill(o["aresta_px"], sh, off)
    rgba = np.dstack([bgr[..., ::-1], idx.astype(np.uint8) * 255])
    cut = SB.shadow_mask(rgba, mm)
    hoje = smooth_mask(idx & ~cut, mm)
    gc = m_grabcut(bgr, idx, mm)
    gs = m_grabcut(bgr, idx, mm, cut=cut)
    row = {"pid": pid}
    for k, m in (("indice", idx), ("hoje", hoje), ("grabcut", gc), ("gc_sombra", gs)):
        dd = bdist(m, gt, mm)
        row[k] = (round(float(np.mean(dd)), 3), round(float(np.percentile(dd, 95)), 3), round(float((m & gt).sum() / (m | gt).sum()), 4))
    res.append(row)
    print(json.dumps(row))
    vis = bgr.copy()
    for m, col in ((gt, (0, 255, 255)), (hoje, (255, 0, 255)), (gs, (255, 255, 0))):
        cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(vis, cs, -1, col, 1)
    cv2.imwrite(os.path.join(out, f"del_{pid}.png"), cv2.resize(vis, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))
res = [r for r in res if r["pid"] != "P0395"]
for k in ("indice", "hoje", "grabcut", "gc_sombra"):
    print(k, "media", round(np.mean([r[k][0] for r in res]), 3), "p95", round(np.mean([r[k][1] for r in res]), 3), "IoU", round(np.mean([r[k][2] for r in res]), 4))
