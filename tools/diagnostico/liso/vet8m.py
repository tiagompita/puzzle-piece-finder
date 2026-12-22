"""vetor-7 (sem borda vista) vs vetor-8 (com sombra.suporte) contra as arestas do Tiago: erro com sinal por classe."""
import sys, os, importlib.util, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder"); sys.path.insert(0, os.path.dirname(__file__))
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, sombra as SB, vetor as V8
import vies as VI
spec = importlib.util.spec_from_file_location("v7", os.path.join(os.path.dirname(__file__), "vetor_v7.py")); V7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(V7)
pr = VI.pr
out = {}
for pid, o in sorted(VI.lat.items()):
    p = pr.piece(pid); mm = R._scan_mmpp(pr, p.scan_id)
    cnt = np.asarray(o["auto_contour_px"], float).reshape(-1, 2); ar = np.asarray(o["aresta_px"], float).reshape(-1, 2)
    off = np.floor(np.minimum(cnt.min(0), ar.min(0))).astype(int) - 40
    shp = tuple((np.ceil(np.maximum(cnt.max(0), ar.max(0))).astype(int) + 40 - off)[::-1])
    sil = np.zeros(shp, np.uint8); cv2.fillPoly(sil, [np.round(cnt - off).astype(np.int32)], 1)
    face = SB.face_by_shift(sil > 0, mm, (1.0, -1.0))
    cf = max(cv2.findContours(face.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0, :].astype(float)
    sup = SB.suporte(sil > 0, mm, (1.0, -1.0))
    cands = {"face": cf, "v7": V7.poligono(cf, mm, (1.0, -1.0)), "v8": V8.poligono(cf, mm, sup)}
    t = ar - off; n = VI.normais(t); cv = VI.curv(t); d = n @ VI.sdir
    for nome, poly in cands.items():
        if poly is None:
            out.setdefault((nome, "falhou"), []).append(pid); continue
        m = np.zeros(shp, np.uint8); cv2.fillPoly(m, [np.round(poly * 8).astype(np.int32)], 1, cv2.LINE_8, 3)
        din = cv2.distanceTransform(m, cv2.DIST_L2, 5); dout = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
        sdf = np.where(m > 0, -din, dout)
        xi = np.clip(np.round(t).astype(int), 0, [shp[1] - 1, shp[0] - 1])
        err = -sdf[xi[:, 1], xi[:, 0]] * mm
        out.setdefault((nome, "todos"), []).append(err)
        for cl, sel in (("conc_luz", (cv < -0.5) & (d < -0.3)), ("conc_paral", (cv < -0.5) & (np.abs(d) <= 0.3)), ("conc_sombra", (cv < -0.5) & (d > 0.3)), ("convexo", cv > 0.5)):
            out.setdefault((nome, cl), []).append(err[sel])
        out.setdefault((nome, "porpeca"), []).append(np.abs(err).mean())
for nome in ("face", "v7", "v8"):
    if (nome, "falhou") in out: print(nome, "falhou:", out[(nome, "falhou")])
    for cl in ("todos", "conc_luz", "conc_paral", "conc_sombra", "convexo"):
        e = np.concatenate(out[(nome, cl)])
        print("%-4s %-11s |e| %.3f  media %+.3f  p90|e| %.3f" % (nome, cl, np.abs(e).mean(), e.mean(), np.percentile(np.abs(e), 90)))
pp7, pp8 = np.array(out[("v7", "porpeca")]), np.array(out[("v8", "porpeca")])
print("por peça v8 melhor em", int((pp8 < pp7 - 0.005).sum()), "pior em", int((pp8 > pp7 + 0.005).sum()), "de", len(pp8))
