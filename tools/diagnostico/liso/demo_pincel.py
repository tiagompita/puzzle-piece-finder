"""Demonstração do pincel da linha na P0670 (47/1): traços que empurram a linha até à aresta do Tiago nas zonas que ele
marcou (amarelo: para dentro no pescoço de baixo; laranja: para fora no pescoço de cima)."""
import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB, vetor as V
out = sys.argv[1]
pr = Project.open("projects/alpes"); pid = "P0670"
p = pr.piece(pid); mm = R._scan_mmpp(pr, p.scan_id); rgb = OV.load_scan_rgb(pr, p.scan_id)
o = OV.latest_overrides(pr)[pid]
cnt = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
off = np.maximum(np.floor(cnt.min(0)).astype(int) - 30, 0); x1, y1 = np.ceil(cnt.max(0)).astype(int) + 30
crop = np.ascontiguousarray(rgb[off[1]:y1, off[0]:x1, ::-1]); shp = crop.shape[:2]
m = np.zeros(shp, np.uint8); cv2.fillPoly(m, [np.round(cnt - off).astype(np.int32)], 1)
face = SB.face_by_shift(m > 0, mm, (1.0, -1.0))
cf = max(cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0, :].astype(float)
v0 = V.poligono(cf, mm)
ar = np.asarray(o["aresta_px"], float).reshape(-1, 2) - off
k = 6; t = np.roll(ar, -k, 0) - np.roll(ar, k, 0); n = np.c_[t[:, 1], -t[:, 0]]; n /= np.linalg.norm(n, axis=1, keepdims=True)
probe = np.round(ar + 3 * n).astype(int); pm = np.zeros(shp, np.uint8); cv2.fillPoly(pm, [np.round(ar).astype(np.int32)], 1)
if pm[probe[:, 1].clip(0, shp[0] - 1), probe[:, 0].clip(0, shp[1] - 1)].mean() > 0.5: n = -n
r = 5.0
def zona(x0, x1_, y0, y1_):
    return (ar[:, 0] >= x0) & (ar[:, 0] <= x1_) & (ar[:, 1] >= y0) & (ar[:, 1] <= y1_)
cima, baixo = zona(260, 300, 160, 184), zona(255, 300, 205, 240)
tr = [{"ferramenta": "linha", "marca": "peca", "raio_px": r, "pontos": (ar[cima] - n[cima] * r).tolist()},
      {"ferramenta": "linha", "marca": "fundo", "raio_px": r, "pontos": (ar[baixo] + n[baixo] * r).tolist()}]
v1 = V.empurrar(cf, tr, shp, mm)
print("v0", v0 is not None, "v1", v1 is not None)
sc = 5
img = cv2.resize(crop, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
a = img.copy(); b = img.copy()
for im, v, txt in ((a, v0, "automatico"), (b, v1, "com 2 tracos do pincel da linha")):
    cv2.polylines(im, [np.round((ar + 0.5) * sc * 8).astype(np.int32)], True, (0, 255, 255), 1, cv2.LINE_AA, 3)
    cv2.polylines(im, [np.round((v + 0.5) * sc * 8).astype(np.int32)], True, (255, 0, 255), 2, cv2.LINE_AA, 3)
for tt in tr:
    for q in tt["pontos"]:
        cv2.circle(b, (int((q[0] + 0.5) * sc), int((q[1] + 0.5) * sc)), int(r * sc), (200, 64, 255), 1, cv2.LINE_AA)
crop_z = lambda im: im[380:1250, 1150:1700]
row = np.hstack([crop_z(a), np.full((870, 10, 3), 255, np.uint8), crop_z(b)])
cv2.imwrite(os.path.join(out, "pincel_P0670.jpg"), row, [cv2.IMWRITE_JPEG_QUALITY, 90])
# erro contra a aresta do Tiago nas duas zonas
def err(v, sel):
    mm_ = np.zeros(shp, np.uint8); cv2.fillPoly(mm_, [np.round(v * 8).astype(np.int32)], 1, cv2.LINE_8, 3)
    din = cv2.distanceTransform(mm_, cv2.DIST_L2, 5); dout = cv2.distanceTransform(1 - mm_, cv2.DIST_L2, 5)
    sdf = np.where(mm_ > 0, -din, dout); q = np.round(ar[sel]).astype(int)
    return np.abs(sdf[q[:, 1], q[:, 0]]).mean() * mm
print("erro médio (mm) cima: %.3f -> %.3f ; baixo: %.3f -> %.3f" % (err(v0, cima), err(v1, cima), err(v0, baixo), err(v1, baixo)))
outros = ~(zona(240, 320, 140, 200) | zona(235, 320, 190, 260))
print("resto da peça: %.3f -> %.3f" % (err(v0, outros), err(v1, outros)))
