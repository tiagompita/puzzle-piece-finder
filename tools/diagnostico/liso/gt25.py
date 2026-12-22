import sys, os, numpy as np, cv2, json
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB
pr = Project.open("projects/alpes")
lat = {k: v for k, v in OV.latest_overrides(pr).items() if v.get("metodo") != OV.REPOSICAO and v.get("aresta_px") and v.get("auto_contour_px") and k != "P0395"}
def fill(poly, sh, off):
    m = np.zeros(sh, np.uint8); cv2.fillPoly(m, [np.round(np.asarray(poly, float).reshape(-1, 2) - off).astype(np.int32)], 1); return m > 0
def signed_by_side(face, gt, mm):
    """para cada ponto da fronteira do GT: distância assinada à fronteira de face (+ = face sai para fora do GT)"""
    cs, _ = cv2.findContours(gt.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
    ef = face ^ cv2.erode(face.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    dt = cv2.distanceTransform((~ef).astype(np.uint8), cv2.DIST_L2, 5) * mm
    # normal para fora do GT
    n = len(c); k = 4
    t = np.roll(c, -k, 0) - np.roll(c, k, 0)
    nrm = np.stack([t[:, 1], -t[:, 0]], 1); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    # orientação: findContours dá sentido; testar o sinal com um ponto
    p = c[0] + nrm[0] * 3
    if gt[int(np.clip(p[1], 0, gt.shape[0]-1)), int(np.clip(p[0], 0, gt.shape[1]-1))]:
        nrm = -nrm
    xi, yi = np.clip(c[:, 0].astype(int), 0, gt.shape[1]-1), np.clip(c[:, 1].astype(int), 0, gt.shape[0]-1)
    d = dt[yi, xi]
    inside = face[yi, xi]           # ponto do GT dentro da face => face sai para fora (+)
    s = np.where(inside, d, -d)
    ang = np.degrees(np.arctan2(nrm[:, 1], nrm[:, 0])) % 360   # 0=E, 90=S(y para baixo), 180=W, 270=N
    side = np.select([(ang >= 315) | (ang < 45), ang < 135, ang < 225], ["E", "S", "W"], "N")
    return s, side
rows = []
agg = {k: [] for k in "NESW"}
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.scan_id != o.get("scan_id"): continue
    mm = R._scan_mmpp(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.floor(auto.min(0)).astype(int) - 40; sh = tuple((np.ceil(auto.max(0)).astype(int) + 40 - off)[::-1])
    idx = fill(auto, sh, off); gt = fill(o["aresta_px"], sh, off)
    face = SB.face_by_shift(idx, mm, (1.0, -1.0))
    s, side = signed_by_side(face, gt, mm)
    r = {"pid": pid, "novo": o.get("t", "") >= "2026-12-10T20:50", "media_abs": round(float(np.abs(s).mean()), 3)}
    for k in "NESW":
        v = s[side == k]
        r[k] = round(float(np.median(v)), 3) if v.size else None
        agg[k].append(v)
    r["comido_mm2"] = round(float((gt & ~face).sum() * mm * mm), 1); r["a_mais_mm2"] = round(float((face & ~gt).sum() * mm * mm), 1)
    rows.append(r)
    print(json.dumps(r))
print("lado: mediana assinada (+ = o automático sai para fora da tua linha, - = come)")
for k in "NESW":
    v = np.concatenate(agg[k]); print(k, "mediana %.3f  p10 %.3f  p90 %.3f" % (np.median(v), np.percentile(v, 10), np.percentile(v, 90)))
print("erro medio abs", round(np.mean([r["media_abs"] for r in rows]), 3), "novos", round(np.mean([r["media_abs"] for r in rows if r["novo"]]), 3))
