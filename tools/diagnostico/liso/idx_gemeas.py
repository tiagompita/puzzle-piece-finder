"""Índice de um contorno manual: o de hoje (aresta + halo) vs o do modelo da sombra (aresta ∪ aresta − v) vs o automático,
contra a gémea colocada (cordas pela melhor correspondência cíclica, nos dois sentidos)."""
import sys, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R
from src.leitura.shape import analyse
pr = Project.open("projects/alpes")
lat = {k: v for k, v in OV.latest_overrides(pr).items() if v.get("metodo") != OV.REPOSICAO and v.get("aresta_px")}
cel = {tuple(p.celula): pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None}
def cordas(c, mm):
    sh = analyse(np.asarray(c, float).reshape(-1, 2), mm)
    return None if not sh.ok else [float(x) for x in sh.lens]
def melhor(a, b):
    best = 9e9
    for bb in (b, b[::-1]):
        for k in range(4):
            r = bb[k:] + bb[:k]; best = min(best, max(abs(x - y) for x, y in zip(a, r)))
    return best
def sombra_idx(ar, mm, v=(1.0, -1.0)):
    ar = np.asarray(ar, float).reshape(-1, 2); off = np.floor(ar.min(0)).astype(int) - 40
    shp = tuple((np.ceil(ar.max(0)).astype(int) + 40 - off)[::-1]); ss = 4
    m = np.zeros((shp[0] * ss, shp[1] * ss), np.uint8)
    cv2.fillPoly(m, [np.round(((ar - off + 0.5) * ss - 0.5) * 8).astype(np.int32)], 1, cv2.LINE_8, 3)
    M = np.float32([[1, 0, -v[0] / mm * ss], [0, 1, -v[1] / mm * ss]])
    sh = cv2.warpAffine(m * 255, M, (m.shape[1], m.shape[0]), flags=cv2.INTER_LINEAR) > 127
    u = (m > 0) | sh
    c = max(cv2.findContours(u.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0, :].astype(float)
    return (c + 0.5) / ss - 0.5 + off
rows = []
for pid, o in sorted(lat.items()):
    p = pr.piece(pid)
    if p.estado != "colocada" or p.celula is None: continue
    tw = pr.profile.twin(*p.celula)
    if tw is None or tuple(tw) not in cel: continue
    q = cel[tuple(tw)]
    if q in lat: continue
    mm = R._scan_mmpp(pr, p.scan_id); mq = R._scan_mmpp(pr, pr.piece(q).scan_id)
    ct = cordas(pr.contour_px(q), mq)
    hoje, auto = cordas(pr.contour_px(pid), mm), cordas(o["auto_contour_px"], mm) if o.get("auto_contour_px") else None
    som = cordas(sombra_idx(o["aresta_px"], mm), mm)
    if ct is None or hoje is None or som is None: continue
    rows.append((pid, q, melhor(hoje, ct), melhor(som, ct), melhor(auto, ct) if auto else np.nan))
r = np.array([x[2:] for x in rows], float)
print("pares (peça manual, gémea automática):", len(rows))
for i, nome in enumerate(("índice de hoje", "aresta ∪ aresta−v", "automático")):
    col = r[:, i]; col = col[np.isfinite(col)]
    print("%-20s max|Δcorda| mediana %.2f  p90 %.2f  >0.5 mm: %d de %d" % (nome, np.median(col), np.percentile(col, 90), (col > 0.5).sum(), len(col)))
for x in sorted(rows, key=lambda x: -x[2])[:8]: print(x[0], x[1], "hoje %.2f sombra %.2f auto %.2f" % x[2:])
