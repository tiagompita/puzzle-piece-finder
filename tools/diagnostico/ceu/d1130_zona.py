"""Ronda 2026-11-30 (diagnóstico do céu), passo 0: de que zona é cada peça? (só leitura, numa cópia).

Dois classificadores, declarados e validados nas colocadas (zona conhecida pela célula):

1. **imagem** («consistência de imagem contra as células»): para cada peça, :func:`src.imagem.locate.cell_scores` (RMS dE do
   recorte contra a janela de cada célula da arte, mínimo em +-jit px) nas 4 rotações alinhadas ao corpo
   (``body_beta + 90 g``); ``S_z`` = mínimo nas células da zona z. Zona = argmin. Margem céu = ``S_outra / S_ceu``.
2. **cor** (kNN k = 7 sobre o Lab médio, ``Piece.mean_lab``), treinado nas colocadas (leave-one-out para validar);
   o mesmo de ``r1128_pi.py`` §4.

Grava ``<saída>.json`` com, por peça: estado, lote, ``S`` por zona, zona pela imagem e pela cor.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1130_zona.py <cópia> <saída.json> [--workers 4]
"""
import collections
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np

ZONAS = ("ceu", "montanha", "vale", "relva")
_G = {}


def _init(path):
	from src.imagem import locate
	from src.projeto.state import Project
	pr = Project.open(path)
	_G["pr"] = pr
	_G["art"] = locate.CellArt.load(pr.profile, ".")
	prof = pr.profile
	zmap = np.full((prof.rows, prof.cols), "", dtype=object)
	for l in range(1, prof.rows + 1):
		for c in range(1, prof.cols + 1):
			zmap[l - 1, c - 1] = prof.zone_of(l, c) or ""
	_G["zmap"] = zmap


def _score(pid):
	from src.imagem import locate
	pr, art, zmap = _G["pr"], _G["art"], _G["zmap"]
	try:
		sh = pr.shape(pid)
		rgba = pr.crop_rgba(pid)
		if sh is None or rgba is None:
			return pid, None
		b = locate.body_beta_deg(sh)
		best = None
		for g in range(4):
			m = locate.cell_scores(locate.render_item(rgba, sh, b + 90.0 * g, art, pr.profile.mm_per_px()), art)
			best = m if best is None else np.minimum(best, m)
		out = {}
		for z in ZONAS:
			v = best[zmap == z]
			v = v[np.isfinite(v)]
			out[z] = float(v.min()) if len(v) else None
		i = int(np.argmin(np.where(np.isfinite(best), best, np.inf)))
		out["arg"] = [i // best.shape[1] + 1, i % best.shape[1] + 1]
		return pid, out
	except Exception as e:      # noqa: BLE001 - uma peça má não pára a medição
		return pid, {"erro": repr(e)}


def knn_zones(rows, k=7):
	"""rows: [(pid, lab, zona_conhecida|None)]. Devolve {pid: zona} (LOO nas conhecidas)."""
	tr = [(p, np.asarray(l, float), z) for p, l, z in rows if z is not None and l is not None]
	TX = np.array([t[1] for t in tr])
	TY = [t[2] for t in tr]
	idx = {t[0]: i for i, t in enumerate(tr)}
	out = {}
	for p, l, _z in rows:
		if l is None:
			continue
		d = np.linalg.norm(TX - np.asarray(l, float), axis=1)
		if p in idx:
			d[idx[p]] = np.inf
		nn = np.argsort(d)[:k]
		out[p] = collections.Counter(TY[i] for i in nn).most_common(1)[0][0]
	return out


def main(argv=None):
	argv = argv or sys.argv[1:]
	path, outp = argv[0], argv[1]
	workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
	from src.projeto.state import Project
	pr = Project.open(path)
	prof = pr.profile
	pids = [p.id for p in pr.pieces.values() if p.estado in ("colocada", "solta", "emparelhada", "em_seccao", "posicao_conhecida")]
	t0 = time.time()
	with mp.Pool(workers, initializer=_init, initargs=(path,)) as pool:
		res = dict(pool.imap_unordered(_score, pids, chunksize=8))
	rows = []
	for pid in pids:
		p = pr.piece(pid)
		zk = prof.zone_of(*p.celula) if (p.estado == "colocada" and p.celula is not None) else None
		rows.append((pid, p.mean_lab, zk))
	kz = knn_zones(rows)
	out = {}
	for pid in pids:
		p = pr.piece(pid)
		s = res.get(pid) or {}
		zi = None
		if s and "erro" not in s and any(s.get(z) is not None for z in ZONAS):
			zi = min((z for z in ZONAS if s.get(z) is not None), key=lambda z: s[z])
		out[pid] = {"estado": p.estado, "lote": p.lote, "same_as": p.same_as, "seccao": p.seccao_id,
					"celula": list(p.celula) if p.celula else None,
					"zona_real": (prof.zone_of(*p.celula) if (p.estado == "colocada" and p.celula) else None),
					"S": {z: s.get(z) for z in ZONAS} if s else None, "arg": s.get("arg") if s else None,
					"erro": s.get("erro") if s else "sem resultado",
					"zona_img": zi, "zona_cor": kz.get(pid)}
	with open(outp, "w", encoding="utf-8") as f:
		json.dump({"segundos": round(time.time() - t0, 1), "pecas": out}, f, ensure_ascii=False)
	print(f"{len(out)} peças em {time.time() - t0:.0f} s")


if __name__ == "__main__":
	sys.path.insert(0, os.getcwd())
	main()
