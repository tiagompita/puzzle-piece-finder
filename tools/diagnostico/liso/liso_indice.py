"""A/B: o índice (forma) alisado vs guardado, numa cópia do projeto. E-sym, quadrados 2x2, molde LOO, estabilidade."""
import sys, os, json, time, tempfile
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
import numpy as np
from tools.diagnostico.gui import guarda
from tools.verify import golden as GD, regressao as RG
from src.leitura import shape as SH
from src.desenho import render as R, overrides as OV, contorno as C
from src.projeto.state import Project
SIGMAS = [float(x) for x in sys.argv[1:]] or [0.0, 0.15, 0.25]
tmp = tempfile.mkdtemp(prefix="liso_idx_")
dst = os.path.join(tmp, "alpes")
guarda.copytree("projects/alpes", dst)
man = GD.ler()
def smooth(c, mmpp, sig):
    c = np.asarray(c, float).reshape(-1, 2)
    if sig <= 0 or len(c) < 20: return c
    s = sig / mmpp
    return np.stack([C._smooth_closed(c[:, 0], s), C._smooth_closed(c[:, 1], s)], 1)
orig_analyse = SH.analyse
out = {}
for sig in ["guardado"] + SIGMAS:
    t0 = time.time()
    pr = Project.open(dst)
    manual = set(OV.latest_overrides(pr)) if hasattr(OV, "latest_overrides") else set()
    if sig != "guardado":
        cache = {}
        orig_shape = pr.shape
        def shp(pid, _pr=pr, _sig=sig, _orig=orig_shape):
            if pid in cache: return cache[pid]
            if pid in manual: v = _orig(pid)
            else:
                c = _pr.contour_px(pid)
                if c is None: v = _orig(pid)
                else:
                    mm = R._scan_mmpp(_pr, _pr.piece(pid).scan_id)
                    v = orig_analyse(smooth(c, mm, _sig), mm)
            cache[pid] = v; return v
        pr.shape = shp
        RG_an = lambda c, m, _s=sig: orig_analyse(smooth(c, m, _s), m)
        SH.analyse = RG_an
    else:
        SH.analyse = orig_analyse
    es = RG.esym()
    SH.analyse = orig_analyse
    from src.encaixe import fit
    fc = fit._Cache(pr, fit.calibration(pr))
    qd = RG.quadrados(pr, man, fc)
    lo = RG.molde_loo(pr, man, fc)
    # estabilidade: classe e cordas das peças colocadas do golden
    est = None
    if sig != "guardado":
        dif_cls, dc = 0, []
        for pid in sorted(man["pecas"]):
            a = orig_shape(pid); b = pr.shape(pid)
            if a is None or b is None or not a.ok or not b.ok: continue
            dif_cls += a.cls != b.cls
            dc.append(float(np.max(np.abs(np.asarray(a.lens) - np.asarray(b.lens)))))
        est = {"classe_mudou": dif_cls, "cordas_max_mm_p95": round(float(np.percentile(dc, 95)), 3) if dc else None, "n": len(dc)}
    out[str(sig)] = {"esym": {k: es.get(k) for k in ("twin_mediana_mm", "top1")}, "quadrados": f"{qd['ligacoes_ok']}/{qd['ligacoes']}",
                     "molde": {"n": lo["n"], "top1": lo["top1"], "alta": lo["alta"], "alta_errada": lo["alta_errada"]},
                     "estabilidade": est, "s": round(time.time() - t0, 1)}
    print(sig, json.dumps(out[str(sig)], ensure_ascii=False), flush=True)
guarda.rmtree(tmp)
