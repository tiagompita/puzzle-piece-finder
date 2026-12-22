import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import numpy as np, cv2
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, vetor as V
pr = Project.open(PROJ); lat = OV.latest_arestas(pr)
best = []
store = {}
for pid, o in sorted(lat.items()):
    p = pr.pieces.get(pid)
    if p is None or p.scan_id != o.get('scan_id'): continue
    mm = R._scan_mmpp(pr, p.scan_id); a = np.asarray(o['aresta_px'], float).reshape(-1, 2)
    V.JUNTA_RECUO_MM = 0.0; M0 = V.modelo(a, mm); v0 = None if M0 is None else V.desenhar(M0)
    V.JUNTA_RECUO_MM = 0.6; M1 = V.modelo(a, mm); v1 = None if M1 is None else V.desenhar(M1)
    if v0 is None or v1 is None: continue
    J = np.array([L['P'][k] for L in M0['lados'] if L['P'] is not None for k in (0, -1)]) / mm
    for j in J:
        z = np.linalg.norm(a - j, axis=1) * mm < 1.2
        if z.sum() < 8: continue
        d0 = np.array([np.linalg.norm(v0 - q, axis=1).min() for q in a[z]]).max() * mm
        d1 = np.array([np.linalg.norm(v1 - q, axis=1).min() for q in a[z]]).max() * mm
        best.append((d0 - d1, d0, d1, pid, tuple(j)))
    store[pid] = (mm, a, v0, v1, p.scan_id)
best.sort(reverse=True)
print([(round(b[0], 2), round(b[1], 2), round(b[2], 2), b[3]) for b in best[:8]])
tiles = []; used = set()
for g, d0, d1, pid, j in best:
    if pid in used: continue
    used.add(pid)
    mm, a, v0, v1, sid = store[pid]
    rgb = OV.load_scan_rgb(pr, sid); r = int(3.2 / mm); S = 9
    x0, y0 = int(j[0]) - r, int(j[1]) - r
    crop = np.ascontiguousarray(rgb[max(0, y0):y0 + 2 * r, max(0, x0):x0 + 2 * r, ::-1]); x0, y0 = max(0, x0), max(0, y0)
    big = cv2.resize(crop, None, fx=S, fy=S, interpolation=cv2.INTER_LANCZOS4)
    row = []
    for nome, v in (('ANTES', v0), ('DEPOIS', v1)):
        im = big.copy()
        cv2.polylines(im, [np.round(((a - (x0, y0)) + 0.5) * S * 16).astype(np.int32)], True, (255, 255, 255), 1, cv2.LINE_AA, 4)
        cv2.polylines(im, [np.round(((v - (x0, y0)) + 0.5) * S * 16).astype(np.int32)], True, (0, 150, 255), 3, cv2.LINE_AA, 4)
        cv2.rectangle(im, (0, 0), (150, 38), (0, 0, 0), -1); cv2.putText(im, nome, (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
        row.append(im)
    tiles.append(np.hstack([row[0], np.full((row[0].shape[0], 8, 3), 255, np.uint8), row[1]]))
    if len(tiles) == 3: break
h = min(t.shape[0] for t in tiles); w = min(t.shape[1] for t in tiles)
out = np.vstack([np.vstack([t[:h, :w], np.full((8, w, 3), 255, np.uint8)]) for t in tiles])
cv2.imwrite(OUT + '/junta_antes_depois.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 90]); print(out.shape)
