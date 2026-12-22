import sys, os, importlib.util, random, time, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB, vetor as V8
spec = importlib.util.spec_from_file_location("v7", os.path.join(os.path.dirname(__file__), "vetor_v7.py")); V7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(V7)
pr = Project.open("projects/alpes")
man = set(k for k, v in OV.latest_overrides(pr).items() if v.get("metodo") != OV.REPOSICAO)
pl = sorted(pid for pid, p in pr.pieces.items() if p.estado in ("colocada", "em_seccao", "solta") and pid not in man)
random.seed(3); smp = random.sample(pl, 400)
f7, f8, t7, t8, dif = [], [], 0.0, 0.0, []
for pid in smp:
    c = pr.contour_px(pid)
    if c is None: continue
    mm = R._scan_mmpp(pr, pr.piece(pid).scan_id); c = np.asarray(c, float).reshape(-1, 2)
    off = np.floor(c.min(0)).astype(int) - 30; shp = tuple((np.ceil(c.max(0)).astype(int) + 30 - off)[::-1])
    sil = np.zeros(shp, np.uint8); cv2.fillPoly(sil, [np.round(c - off).astype(np.int32)], 1)
    face = SB.face_by_shift(sil > 0, mm, (1.0, -1.0))
    cf = max(cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0, :].astype(float)
    a = time.perf_counter(); p7 = V7.poligono(cf, mm, (1.0, -1.0)); t7 += time.perf_counter() - a
    a = time.perf_counter(); sup = SB.suporte(sil > 0, mm, (1.0, -1.0)); p8 = V8.poligono(cf, mm, sup); t8 += time.perf_counter() - a
    if p7 is None: f7.append(pid)
    if p8 is None: f8.append(pid)
    if p7 is not None and p8 is not None:
        m7 = np.zeros(shp, np.uint8); cv2.fillPoly(m7, [np.round(p7).astype(np.int32)], 1)
        m8 = np.zeros(shp, np.uint8); cv2.fillPoly(m8, [np.round(p8).astype(np.int32)], 1)
        dif.append(((m7 ^ m8).sum() * mm * mm, pid))
dif.sort(reverse=True)
print("n", len(smp), "v7 sem vetor", len(f7), f7[:8], "| v8 sem vetor", len(f8), f8[:8])
print("tempo médio v7 %.0f ms  v8 %.0f ms" % (1000 * t7 / len(smp), 1000 * t8 / len(smp)))
print("diferença de área v7/v8 (mm2): mediana %.2f p90 %.2f max %s" % (np.median([d for d, _ in dif]), np.percentile([d for d, _ in dif], 90), dif[:4]))
