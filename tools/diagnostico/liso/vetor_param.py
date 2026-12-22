import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.desenho import overrides as OV, render as R, sombra as SB, vetor as V
from gt25 import fill, signed_by_side, lat, pr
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
    cf = max(cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0, :].astype(float)
    data.append((pid, mm, gt, cf, sh))
def run(suave, onda, raio):
    V.SUAVE_SIG_MM, V.ONDA_MM, V.CANTO_R_MM = suave, onda, raio
    E = []
    for pid, mm, gt, cf, sh in data:
        v = V.poligono(cf, mm)
        if v is None: continue
        m = np.zeros(sh, np.uint8); cv2.fillPoly(m, [np.round(v * 8).astype(np.int32)], 1, cv2.LINE_8, 3)
        s, _ = signed_by_side(m > 0, gt, mm); E.append(np.abs(s).mean())
    return round(float(np.mean(E)), 4), len(E)
if __name__ == "__main__": print("x")
for suave in ([] if __name__ != "__main__" else []):
    for onda in (0.15,):
        for raio in (0.0, 0.3, 0.5, 0.8):
            print(suave, onda, raio, run(suave, onda, raio))
