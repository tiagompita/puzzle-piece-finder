"""Modelo vetorial do recorte: cantos fixos, lado liso = reta, ombros retos, cabeça do encaixe/buraco = curva suave."""
import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.desenho import overrides as OV, render as R, sombra as SB, contorno as C
from src.leitura.shape import analyse
from gt25 import fill, signed_by_side, lat, pr
out = sys.argv[1]
SH_TOL, HEAD_SIG = 0.18, 0.30     # mm
def gsm(x, s):
    if s <= 0 or len(x) < 5: return x
    r = int(3 * s) + 1; k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum()
    xp = np.concatenate([np.repeat(x[:1], r, 0), x, np.repeat(x[-1:], r, 0)])
    return np.stack([np.convolve(xp[:, j], k, "valid") for j in range(x.shape[1])], 1)
def line_fit(P):
    m = P.mean(0); u, s, vt = np.linalg.svd(P - m); d = vt[0]; return m, d
def proj(P, m, d): return m + np.outer((P - m) @ d, d)
def run_len(P, m, d, tol):
    n = (P - m) @ np.array([-d[1], d[0]]); i = 0
    while i < len(P) and abs(n[i]) < tol: i += 1
    return i
def model_side(s, kind, step):
    """s: pontos (mm) do canto ao canto seguinte."""
    if kind == "F":
        t = np.linspace(0, 1, max(2, len(s)))[:, None]; return s[0] + t * (s[-1] - s[0])
    L = len(s); a = max(3, int(0.22 * L))
    out = s.copy()
    # ombro do início: reta por canto + pontos iniciais, enquanto colados a ela
    m, d = line_fit(s[:a]); k0 = max(2, run_len(s, m, d, SH_TOL))
    out[:k0] = proj(s[:k0], m, d)
    m, d = line_fit(s[-a:]); k1 = max(2, run_len(s[::-1], m, d, SH_TOL))
    out[L - k1:] = proj(s[L - k1:], m, d)
    head = out[k0 - 1:L - k1 + 1]
    out[k0 - 1:L - k1 + 1] = gsm(head, HEAD_SIG / step)
    out[0], out[-1] = s[0], s[-1]
    return out
def vetor(face, mm):
    cs, _ = cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cpx = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
    sh = analyse(cpx, mm)
    if not sh.ok: return None
    c, idx = sh.c, list(sh.corners); step = float(np.mean(np.linalg.norm(np.diff(c, axis=0), axis=1)))
    poly = []
    for j in range(4):
        i0, i1 = idx[j], idx[(j + 1) % 4]
        seg = c[i0:i1 + 1] if i1 > i0 else np.vstack([c[i0:], c[:i1 + 1]])
        poly.append(model_side(seg, sh.sides[j].kind, step)[:-1])
    return np.vstack(poly) / mm, sh
E = {"corte": [], "vetor": []}; vis = []
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    mm = R._scan_mmpp(pr, p.scan_id); rgb = OV.load_scan_rgb(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.maximum(np.floor(auto.min(0)).astype(int) - 40, 0); x1, y1 = np.ceil(auto.max(0)).astype(int) + 40
    crop = rgb[off[1]:y1, off[0]:x1]; shp = crop.shape[:2]
    idx = fill(auto, shp, off); gt = fill(o["aresta_px"], shp, off)
    face = SB.face_by_shift(idx, mm, (1.0, -1.0))
    r = vetor(face, mm)
    if r is None: continue
    vp, sh = r
    vm = np.zeros(shp, np.uint8)
    cv2.fillPoly(vm, [np.round(vp * 8).astype(np.int32)], 1, cv2.LINE_8, 3)
    vm = vm > 0
    for k, msk in (("corte", face), ("vetor", vm)):
        s, _ = signed_by_side(msk, gt, mm); E[k].append(np.abs(s).mean())
    if pid in ("P0080", "P0347", "P0610", "P0528", "P0074"):
        sc = 3; v = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
        cg, _ = cv2.findContours(gt.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(v, [c * sc for c in cg], -1, (0, 255, 255), 1, cv2.LINE_AA)
        cf, _ = cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(v, [c * sc for c in cf], -1, (255, 0, 255), 1, cv2.LINE_AA)
        cv2.polylines(v, [np.round(vp * sc * 8).astype(np.int32)], True, (255, 255, 0), 1, cv2.LINE_AA, 3)
        for q in sh.c[sh.corners] / mm:
            cv2.circle(v, tuple(np.round(q * sc).astype(int)), 5, (0, 0, 255), 2, cv2.LINE_AA)
        bar = np.full((34, v.shape[1], 3), 255, np.uint8); cv2.putText(bar, f"{pid} {sh.cls}", (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        vis.append(np.vstack([bar, v]))
print("erro medio vs a tua linha: corte %.3f mm, vetor %.3f mm (n=%d)" % (np.mean(E["corte"]), np.mean(E["vetor"]), len(E["vetor"])))
W = max(x.shape[1] for x in vis)
for i in range(0, len(vis), 2):
    row = vis[i:i + 2]; H = max(x.shape[0] for x in row)
    cv2.imwrite(os.path.join(out, f"vetor_{i//2}.jpg"), np.hstack([np.pad(x, ((0, H - x.shape[0]), (0, 12), (0, 0)), constant_values=255) for x in row]), [cv2.IMWRITE_JPEG_QUALITY, 90])
