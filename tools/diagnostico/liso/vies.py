"""Erro com sinal da face automática (índice ∩ índice + v) contra as arestas do Tiago, por orientação do lado."""
import sys, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB
pr = Project.open("projects/alpes")
lat = {k: v for k, v in OV.latest_overrides(pr).items() if v.get("metodo") != OV.REPOSICAO and v.get("aresta_px") and v.get("auto_contour_px")}
sdir = np.array([-1.0, 1.0]) / np.sqrt(2)
def normais(c, k=6):
    t = np.roll(c, -k, 0) - np.roll(c, k, 0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    n = np.c_[t[:, 1], -t[:, 0]]
    # para fora: a normal aponta para fora do polígono (orientação pela área com sinal)
    area = 0.5 * np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])
    return n if area > 0 else -n
def curv(c, k=10):
    a = c - np.roll(c, k, 0); b = np.roll(c, -k, 0) - c
    area = 0.5 * np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])
    cr = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    return cr * np.sign(area)   # > 0 convexo
res = {}
for pid, o in sorted(lat.items()):
    p = pr.piece(pid); mm = R._scan_mmpp(pr, p.scan_id)
    cnt = np.asarray(o["auto_contour_px"], float).reshape(-1, 2); ar = np.asarray(o["aresta_px"], float).reshape(-1, 2)
    off = np.floor(np.minimum(cnt.min(0), ar.min(0))).astype(int) - 40
    shp = tuple((np.ceil(np.maximum(cnt.max(0), ar.max(0))).astype(int) + 40 - off)[::-1])
    sil = np.zeros(shp, np.uint8); cv2.fillPoly(sil, [np.round(cnt - off).astype(np.int32)], 1)
    face = SB.face_by_shift(sil > 0, mm, (1.0, -1.0)).astype(np.uint8)
    din = cv2.distanceTransform(face, cv2.DIST_L2, 5); dout = cv2.distanceTransform(1 - face, cv2.DIST_L2, 5)
    sdf = np.where(face > 0, -din, dout)   # < 0 dentro da face
    t = ar - off
    n = normais(t); cv = curv(t)
    xi = np.clip(np.round(t).astype(int), 0, [shp[1] - 1, shp[0] - 1])
    err = -sdf[xi[:, 1], xi[:, 0]] * mm   # > 0: a face passa por fora da aresta (apanha papel/sombra)
    d = n @ sdir
    for nome, sel in (("luz", d < -0.3), ("paralelo", np.abs(d) <= 0.3), ("sombra", d > 0.3)):
        for cn, cs in (("convexo", cv > 0.5), ("concavo", cv < -0.5)):
            res.setdefault((nome, cn), []).append(err[sel & cs])
    res.setdefault(("pecas",), []).append((pid, float(np.mean(np.abs(err)))))
for k in sorted(k for k in res if len(k) == 2):
    e = np.concatenate(res[k])
    print("%-9s %-8s n=%6d  media %+.3f  mediana %+.3f  p10 %+.3f  p90 %+.3f  |e| %.3f" % (k[0], k[1], len(e), e.mean(), np.median(e), np.percentile(e, 10), np.percentile(e, 90), np.abs(e).mean()))
