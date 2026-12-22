"""Há encaixes (T) ou buracos (B) repetidos entre peças diferentes? Distância de perfil entre lados do mesmo tipo."""
import sys, numpy as np
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
pr = Project.open("projects/alpes")
cel = {}
sides = []      # (pid, i, kind, chord, profile)
for pid, p in pr.pieces.items():
    if p.estado != "colocada" or p.celula is None: continue
    sh = pr.shape(pid)
    if sh is None or not sh.ok: continue
    cel[tuple(p.celula)] = pid
    for i, s in enumerate(sh.sides):
        if s.kind in ("T", "B"):
            sides.append((pid, i, s.kind, float(s.chord_mm), np.asarray(s.profile, float)))
def d(a, b):
    # mesmo tipo: perfil comparado diretamente e invertido (o lado pode ser percorrido ao contrário)
    pa, pb = a[4], b[4]
    if pa.shape != pb.shape: return np.inf
    s = (a[3] + b[3]) / 2
    d1 = np.sqrt(np.mean(np.sum((pa - pb) ** 2, -1)))
    pr_ = pb[::-1].copy(); pr_[:, 0] = 1 - pr_[:, 0] if pr_.shape[1] == 2 else pr_[:, 0]
    d2 = np.sqrt(np.mean(np.sum((pa - pr_) ** 2, -1)))
    return min(d1, d2) * s
twin_d, near_d = [], []
by_pid = {}
for s in sides: by_pid.setdefault(s[0], []).append(s)
for kind in ("T", "B"):
    S_ = [s for s in sides if s[2] == kind]
    P = np.stack([s[4] for s in S_]); ch = np.array([s[3] for s in S_]); pid = [s[0] for s in S_]
    for j, a in enumerate(S_):
        l, c = pr.piece(a[0]).celula
        tw = pr.profile.twin(l, c); tp = cel.get(tuple(tw)) if tw else None
        dd = np.array([d(a, b) if b[0] != a[0] else np.inf for b in S_])
        if tp is not None:
            tdist = min([d(a, b) for b in by_pid.get(tp, []) if b[2] == kind] or [np.inf])
            if np.isfinite(tdist): twin_d.append(tdist)
            mask = np.array([b[0] != tp for b in S_])
            near_d.append(float(dd[mask].min()))
twin_d, near_d = np.array(twin_d), np.array(near_d)
print("lados com gémea colocada:", len(near_d))
print("mesmo corte (gémea): mediana %.3f mm, p90 %.3f" % (np.median(twin_d), np.percentile(twin_d, 90)))
print("lado mais parecido de OUTRA peça (não gémea): mediana %.3f mm, p10 %.3f, min %.3f" % (np.median(near_d), np.percentile(near_d, 10), near_d.min()))
print("fração com um 'sósia' mais perto do que a mediana da gémea: %.3f" % (near_d < np.median(twin_d)).mean())
