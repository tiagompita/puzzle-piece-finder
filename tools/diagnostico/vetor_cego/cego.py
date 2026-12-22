"""Teste às cegas do encaixe (2026-12-11, pedido do Tiago): o puzzle «desmontado» e o contorno em vetor contra o atual.

Cada peça colocada é tirada à vez do tabuleiro (o lugar fica um buraco com as vizinhas que tem) e o molde do buraco
(`src.encaixe.fit.rank_hole`, o mesmo das sugestões) procura-a num pool com TODAS as peças colocadas, sem saber onde cada uma
está. Duas contagens:

* ligações (m = 1): cada vizinha sozinha (uma ligação já montada): a peça certa (ou a gémea, o mesmo corte) é a 1.ª?
* lugar inteiro: todas as vizinhas juntas, como no tabuleiro.

Formas de cada peça (2026-12-15: + `aprendido`, o corte aprendido com os recortes manuais, quando há modelo): `indice` (o contorno de hoje, com a sombra do scanner), `face` (o corte traçado sem a sombra,
`sombra.face_by_shift`), `vetor` (o desenho em vetor por cima da face, `src.desenho.vetor`). Uma peça com aresta pintada pelo
Tiago usa a aresta nas duas últimas. A erosão do molde (calibrada para o índice: 0,60 mm) varre-se por forma numa
amostra de afinação e o resultado final mede-se nas peças restantes. Nada é escrito no projeto.

uso (raiz do repo): python -m tools.diagnostico.vetor_cego.cego <cópia do projeto> <saida.json> [--afinar 300]
"""
import argparse
import json
import sys
import time

import cv2
import numpy as np

from src.encaixe import fit
from src.desenho import overrides as OV, recorte_aprendido as APR, render as R, sombra as SB, vetor as VT
from src.leitura.shape import analyse
from src.projeto.state import Project

EROSOES = {"indice": (0.4, 0.6, 0.8), "face": (0.0, 0.2, 0.4, 0.6), "vetor": (0.0, 0.2, 0.4, 0.6),
		   "aprendido": (0.0, 0.2, 0.4, 0.6)}


class Formas:
	"""A «cache» que o molde usa (duck typing de `fit._Cache`), com a forma de cada peça dada por ``forma(pid)``."""

	def __init__(self, pr, forma, erosao, rgba, tiras=None):
		self.pr, self.forma, self.erosao, self.rgba = pr, forma, float(erosao), rgba
		self.pause = None
		self._sh, self._er, self._st = {}, {}, ({} if tiras is None else tiras)

	def shape(self, pid):
		if pid not in self._sh:
			self._sh[pid] = self.forma(pid)
		return self._sh[pid]

	def eroded(self, pid):
		if pid not in self._er:
			sh = self.shape(pid)
			self._er[pid] = fit.eroded_sides(sh, self.erosao) if (sh is not None and sh.ok) else None
		return self._er[pid]

	def strip(self, pid):
		if pid not in self._st:
			sh, rgba = self.shape(pid), self.rgba(pid)
			p = self.pr.piece(pid)
			if sh is None or not sh.ok or rgba is None:
				self._st[pid] = np.full((4, fit.N_STRIP, 3), np.nan, np.float32)
			else:
				self._st[pid] = fit.side_strips(rgba, sh, R._scan_mmpp(self.pr, p.scan_id), np.asarray(p.bbox[:2], float))
		return self._st[pid]


def formas(pr):
	"""``{nome: forma(pid)}`` das três formas, com memória."""
	arestas = OV.latest_arestas(pr)
	v, ex = SB.corte_mm(pr) or (1.0, -1.0), SB.corte_extra(pr)
	memo = {"face": {}, "vetor": {}, "aprendido": {}}
	sem_modelo = set()

	def _mask(pid):
		p = pr.piece(pid)
		mm = R._scan_mmpp(pr, p.scan_id)
		c = np.asarray(pr.contour_px(pid), float).reshape(-1, 2)
		off = np.floor(c.min(0)) - 30
		shp = tuple((np.ceil(c.max(0)) - off + 30).astype(int)[::-1])
		sil = np.zeros(shp, np.uint8)
		cv2.fillPoly(sil, [np.round(c - off).astype(np.int32)], 1)
		return sil > 0, off, mm

	def _contorno(m, off):
		cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
		return (max(cs, key=cv2.contourArea)[:, 0, :].astype(float) + off) if cs else None

	def face(pid):
		if pid not in memo["face"]:
			sil, off, mm = _mask(pid)
			if pid in arestas:
				c = np.asarray(arestas[pid]["aresta_px"], float).reshape(-1, 2)
			else:
				c = _contorno(SB.face_by_shift(sil, mm, v, ex), off)
			memo["face"][pid] = analyse(c, mm) if c is not None and len(c) >= 10 else None
		return memo["face"][pid]

	def vetor(pid):
		if pid not in memo["vetor"]:
			sil, off, mm = _mask(pid)
			if pid in arestas:
				memo["vetor"][pid] = face(pid)                    # o que o Tiago desenhou fica como ele desenhou
			else:
				f = SB.face_by_shift(sil, mm, v, ex)
				cf = _contorno(f, np.zeros(2))
				pol = VT.poligono(cf, mm, SB.suporte(sil, mm, v, extra=ex)) if cf is not None else None
				c = (pol + off) if pol is not None else (cf + off if cf is not None else None)
				memo["vetor"][pid] = analyse(c, mm) if c is not None and len(c) >= 10 else None
		return memo["vetor"][pid]

	def aprendido(pid):
		"""2026-12-15: o corte aprendido com os recortes manuais (`src.desenho.recorte_aprendido`), só quando há modelo; a
		peça com aresta pintada usa a aresta, e onde o modelo não dá máscara fica a face (contadas em ``sem_modelo``)."""
		if pid not in memo["aprendido"]:
			if pid in arestas:
				memo["aprendido"][pid] = face(pid)
			else:
				p = pr.piece(pid)
				mm = R._scan_mmpp(pr, p.scan_id)
				x0, y0, w, h = (int(v) for v in p.bbox[:4])
				c = np.asarray(pr.contour_px(pid), float).reshape(-1, 2)
				sil = np.zeros((h, w), np.uint8)
				cv2.fillPoly(sil, [np.round(c - (x0, y0)).astype(np.int32)], 1)
				m = APR.mascara_de(pr, pid, sil > 0, mm)
				if m is None:
					sem_modelo.add(pid)
					memo["aprendido"][pid] = face(pid)
				else:
					cc = _contorno(m, np.array([x0, y0], float))
					memo["aprendido"][pid] = analyse(cc, mm) if cc is not None and len(cc) >= 10 else None
		return memo["aprendido"][pid]

	fs = {"indice": pr.shape, "face": face, "vetor": vetor}
	if APR.pronto(pr):
		fs["aprendido"] = aprendido
		fs["aprendido"].sem_modelo = sem_modelo
	return fs


def medir(pr, cache, pool_ids, alvos, cel):
	"""LOO dos ``alvos`` com o pool ``pool_ids``: ``{lig_n, lig_ok, lug_n, lug_ok, por_m, falhas}``."""
	calib = fit.calibration(pr)
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache).get("sigma", 1)
	pa = fit.pool_arrays(fit.pool_items(pr, pieces=pool_ids, cache=cache))
	out = {"lig_n": 0, "lig_ok": 0, "lug_n": 0, "lug_ok": 0, "por_m": {}, "lig_ids": {}, "lug_ids": {}, "n_pool": len(pa.ids),
		   "lig_rot_n": 0, "lig_rot_ok": 0, "lug_rot_n": 0, "lug_rot_ok": 0, "lig_rot": {}, "lug_rot": {}}
	for pid in alvos:
		lc = tuple(int(x) for x in pr.piece(pid).celula)
		hq = fit.hole_queries(pr, cells=[lc], min_neighbours=1, cache=cache, dcache=dcache, exclude_piece=pid)
		if not hq:
			continue
		h = hq[0]
		tc = pr.profile.twin(*lc)
		certos = {pid} | ({cel[tuple(tc)]} if tc is not None and tuple(tc) in cel else set())

		real = fit.placed_theta(pr, pid)

		def top(q, onde, chave):
			"""Id da 1.ª candidata; quando é a própria peça, conta também se a rotação proposta é a do tabuleiro."""
			r = fit.rank_hole(q, pa, calib=calib, sigma=sigma, top=1)
			if "error" in r or not r["candidates"]:
				return None
			c = r["candidates"][0]
			if c["id"] == pid and real is not None and c.get("theta_deg") is not None:
				d = abs((float(c["theta_deg"]) - float(real) + 180.0) % 360.0 - 180.0)
				out[onde + "_rot_n"] += 1
				out[onde + "_rot_ok"] += d < 45.0
				out[onde + "_rot"][chave] = bool(d < 45.0)
			return c["id"]
		ok = top(h, "lug", pid) in certos
		out["lug_n"] += 1
		out["lug_ok"] += ok
		out["lug_ids"][pid] = bool(ok)
		k = out["por_m"].setdefault(str(h.m), [0, 0])
		k[0] += 1
		k[1] += ok
		for s in h.sides:
			q = fit.HoleQuery(cell=h.cell, sides=[s], zone=h.zone, f_required=h.f_required)
			o = top(q, "lig", f"{pid}|{s.piece_id}") in certos
			out["lig_n"] += 1
			out["lig_ok"] += o
			out["lig_ids"][f"{pid}|{s.piece_id}"] = bool(o)
	return out


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("projeto")
	ap.add_argument("saida")
	ap.add_argument("--afinar", type=int, default=300)
	ap.add_argument("--validar", type=int, default=0, help="limite de peças na validação (0 = todas)")
	ap.add_argument("--so", default=None, help="só estas formas, separadas por vírgulas")
	a = ap.parse_args(argv)
	pr = Project.open(a.projeto)
	t0 = time.time()
	fs = formas(pr)
	nomes = [n for n in fs if a.so is None or n in a.so.split(",")]
	colocadas = sorted(pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None)
	cel = {tuple(pr.piece(pid).celula): pid for pid in colocadas}
	rgbas = {}

	def rgba(pid):
		if pid not in rgbas:
			rgbas[pid] = R.piece_rgba_for_display(pr, pid)
		return rgbas[pid]
	# o pool é o mesmo nas três formas: as peças com forma válida em todas
	ok = []
	for i, pid in enumerate(colocadas):
		if all((fs[n](pid) is not None and fs[n](pid).ok) for n in fs):
			ok.append(pid)
		if i % 200 == 0:
			print(f"formas {i}/{len(colocadas)} {time.time() - t0:.0f} s", flush=True)
	rng = np.random.default_rng(20261211)
	perm = [ok[i] for i in rng.permutation(len(ok))]
	afin, val = perm[:a.afinar], perm[a.afinar:]
	val = val[:a.validar] if a.validar else val
	res = {"n_colocadas": len(colocadas), "n_pool": len(ok), "n_afinar": len(afin), "n_validar": len(val),
		   "corte_mm": SB.corte_mm(pr), "corte_extra": SB.corte_extra(pr), "formas": {},
		   "aprendido": None if "aprendido" not in fs else {"modelo": APR.ident(pr), "sem_modelo": len(fs["aprendido"].sem_modelo),
															"com_aresta": sum(1 for x in ok if R.has_aresta(pr, x))}}
	for n in nomes:
		tiras = {}
		sweep = {}
		for e in EROSOES[n]:
			c = Formas(pr, fs[n], e, rgba, tiras)
			m = medir(pr, c, ok, afin, cel)
			sweep[str(e)] = {k: m[k] for k in ("lig_n", "lig_ok", "lug_n", "lug_ok", "por_m")}
			print(f"{n} erosão {e}: ligações {m['lig_ok']}/{m['lig_n']}  lugar {m['lug_ok']}/{m['lug_n']}  {time.time() - t0:.0f} s", flush=True)
		best = max(sweep, key=lambda k: (sweep[k]["lig_ok"] + sweep[k]["lug_ok"], -abs(float(k) - 0.6)))
		c = Formas(pr, fs[n], float(best), rgba, tiras)
		m = medir(pr, c, ok, val, cel)
		print(f"{n} VALIDAÇÃO erosão {best}: ligações {m['lig_ok']}/{m['lig_n']}  lugar {m['lug_ok']}/{m['lug_n']}  {m['por_m']}  "
			  f"rotação certa: ligações {m['lig_rot_ok']}/{m['lig_rot_n']}  lugar {m['lug_rot_ok']}/{m['lug_rot_n']}  {time.time() - t0:.0f} s", flush=True)
		res["formas"][n] = {"afinacao": sweep, "erosao": float(best), "validacao": m}
		json.dump(res, open(a.saida, "w"), indent=1)
	return 0


if __name__ == "__main__":
	sys.exit(main())
