import sys, os, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R
from delinear_lib import fill, bdist
pr = Project.open("projects/alpes")
lat = {k: v for k, v in OV.latest_overrides(pr).items() if v.get("metodo") != OV.REPOSICAO and v.get("aresta_px") and v.get("auto_contour_px") and k != "P0395"}
for pid, o in sorted(lat.items()):
    p = pr.piece(pid); mm = R._scan_mmpp(pr, p.scan_id)
    auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
    off = np.floor(auto.min(0)).astype(int) - 40; sh = tuple((np.ceil(auto.max(0)).astype(int) + 40 - off)[::-1])
    idx = fill(auto, sh, off); gt = fill(o["aresta_px"], sh, off)
    best = None
    for dx in np.arange(-16, 17, 1):
        for dy in np.arange(-16, 17, 1):
            M = np.float32([[1, 0, dx], [0, 1, dy]])
            s = cv2.warpAffine(idx.astype(np.uint8), M, sh[::-1], flags=cv2.INTER_NEAREST) > 0
            m = idx & s
            e = float(np.mean(bdist(m, gt, mm)))
            if best is None or e < best[0]: best = (e, dx, dy)
    print(pid, p.scan_id, "melhor v px", best[1], best[2], "mm %.2f %.2f" % (best[1]*mm, best[2]*mm), "erro %.3f" % best[0], "indice %.3f" % float(np.mean(bdist(idx, gt, mm))))
