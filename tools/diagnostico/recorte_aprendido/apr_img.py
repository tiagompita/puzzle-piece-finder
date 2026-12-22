import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import pickle, numpy as np, cv2
from src.projeto.state import Project
from src.desenho import overrides as OV
pr = Project.open(PROJ)
data = {d[0]: d for d in pickle.load(open(OUT + '/auto.pkl', 'rb'))}
out = pickle.load(open(OUT + '/aprende_out.pkl', 'rb'))
def bd(m): return cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
def dist(m, gt, mm):
    e1 = np.zeros(m.shape, np.uint8); cv2.drawContours(e1, bd(m), -1, 1)
    e2 = np.zeros(m.shape, np.uint8); cv2.drawContours(e2, bd(gt), -1, 1)
    d1 = cv2.distanceTransform(1 - e1, cv2.DIST_L2, 5); d2 = cv2.distanceTransform(1 - e2, cv2.DIST_L2, 5)
    return (d2[e1 > 0].mean() + d1[e2 > 0].mean()) / 2 * mm
g = sorted(((dist(h, data[p][5], data[p][1]) - dist(mv, data[p][5], data[p][1]), p) for p, (h, m, mv) in out.items()))
pick = [g[-3][1], g[len(g) // 2][1], g[len(g) // 4][1], g[0][1]]
print([(round(x, 3), p) for x, p in (g[-3], g[len(g) // 2], g[len(g) // 4], g[0])])
rows = []; S = 3
for pid in pick:
    _, mm, sil, fc, sup, gt, off = data[pid]; h, m, mv = out[pid]
    H, W = sil.shape; p = pr.pieces[pid]
    rgb = OV.load_scan_rgb(pr, p.scan_id)[off[1]:off[1] + H, off[0]:off[0] + W, ::-1]
    big = cv2.resize(np.ascontiguousarray(rgb), None, fx=S, fy=S, interpolation=cv2.INTER_LANCZOS4)
    tiles = []
    for nome, mk in (('HOJE', h), ('APRENDIDO', mv), ('O TEU RECORTE', gt)):
        a = cv2.GaussianBlur(cv2.resize(mk.astype(np.float32), None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC), (0, 0), 1.2)[..., None].clip(0, 1)
        im = (big * a + np.array((200, 70, 200), np.float32) * (1 - a)).astype(np.uint8)
        cv2.rectangle(im, (0, 0), (300, 40), (0, 0, 0), -1); cv2.putText(im, nome, (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (255, 255, 255), 2, cv2.LINE_AA)
        tiles.append(im); tiles.append(np.full((im.shape[0], 8, 3), 255, np.uint8))
    rows.append(np.hstack(tiles[:-1]))
w = min(r.shape[1] for r in rows)
img = np.vstack([np.vstack([cv2.resize(r, (w, int(r.shape[0] * w / r.shape[1]))), np.full((8, w, 3), 255, np.uint8)]) for r in rows])
cv2.imwrite(OUT + '/aprendido.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 88]); print(img.shape)
