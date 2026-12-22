"""Abordagem 2, 2.ª tentativa, passo 2 (2026-12-15): geometria só onde ela ajuda.

Uso: PYTHONPATH=.:tools/diagnostico/relatorio_recorte python tools/diagnostico/relatorio_recorte/curva3.py <cópia>
Só lê. A continuidade sozinha não muda a máscara aprendida (``curva2.py``). Aqui o vetor (src.desenho.vetor: retas, arcos,
curvas) ajusta-se à máscara aprendida sem a restrição à silhueta, e o desenho final mistura: nas zonas do vetor
indicadas (retas dos lados lisos, ombros, cantos) o desenho do vetor; no resto a máscara aprendida.
Variantes: «liso» (só lados lisos), «liso+ombro», «liso+ombro+canto», «vetor» (tudo vetor).
"""
import sys
from collections import defaultdict

import cv2
import numpy as np

sys.argv = sys.argv[:2]
import exp1 as E   # noqa: E402
import curva2 as C  # noqa: E402
from src.desenho import recorte_aprendido as RA, vetor as V   # noqa: E402

LARG_MM = 0.6


def misto(m0, mm, quais):
	c = max(cv2.findContours(m0.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0, :]
	M = V.modelo(c.astype(float), mm)
	r = None if M is None else V.desenhar(M, rotulos=True)
	if r is None:
		return None
	v, el, t = r
	vm = C.centro(np.asarray(v, float), m0.shape)
	tipo = np.array([M["lados"][e // 4]["tipo"] for e in el])
	k = el % 4
	parte = np.where(k == 0, "canto", np.where(k == 2, "curva", np.where(tipo == "F", "liso", "ombro")))
	out = {}
	for nome, ps in quais.items():
		if ps is None:
			out[nome] = vm
			continue
		reg = np.zeros(m0.shape, np.uint8)
		sel = np.isin(parte, ps)
		w = max(1, int(round(LARG_MM / mm)))
		for i in np.nonzero(sel)[0]:
			j = (i + 1) % len(v)
			if sel[j]:
				cv2.line(reg, tuple(np.round(v[i]).astype(int)), tuple(np.round(v[j]).astype(int)), 1, w)
		reg = reg > 0
		out[nome] = np.where(reg, vm, m0)
	return out


if __name__ == "__main__":
	data = E.prepara(0.4)
	lines = dict(RA.exemplos(E.pr))
	fold = E.grupos(data, "folha")
	QUAIS = {"liso": ["liso"], "liso+ombro": ["liso", "ombro"], "liso+ombro+canto": ["liso", "ombro", "canto"],
			 "vetor_livre": None}
	res, pp = {}, defaultdict(lambda: defaultdict(list))
	for k in range(5):
		rng = np.random.default_rng(0)
		X, Y = [], []
		for d in data:
			if fold[d["pid"]] != k:
				x, y = E.amostra(d, rng); X.append(x); Y.append(y)
		rt = RA._treina(np.vstack(X), np.concatenate(Y))
		for d in data:
			if fold[d["pid"]] != k:
				continue
			mm = d["mm"]
			m0 = RA.prever(rt, d["f"], d["faixa"], d["ds"])
			vm = V.mascara(m0 & d["sil"], mm)
			out = {"livre_sv": m0, "prod": (vm > 127) if vm is not None else (m0 & d["sil"])}
			mx = misto(m0, mm, QUAIS)
			for n in QUAIS:
				out[n] = m0 if mx is None else mx[n]
			out["liso_so_borda"] = out["liso"] if d["borda"] else m0      # só peças de borda pelo índice
			res[d["pid"]] = {n: E.metricas(m, d["gt"], mm) for n, m in out.items()}
			ar = np.asarray(lines[d["pid"]]["aresta_px"], float).reshape(-1, 2)
			pa = C.partes(ar, d["off_px"], mm)
			if pa is not None:
				for n, m in out.items():
					for p, v in C.por_parte(m, *pa, mm).items():
						pp[n][p].append(v)
		print("parte", k, flush=True)
	E.resume(data, res, "geometria só onde ajuda (validação agrupada por folha)")
	print("\npor parte: sobra > 0,25 / come > 0,25 (fração da aresta)")
	ps = ("liso", "ombro", "pescoco", "cabeca", "canto")
	print(f"{'variante':18s} " + " ".join(f"{p:>14s}" for p in ps))
	for n in pp:
		print(f"{n:18s} " + " ".join(f"{100*np.mean([a for a, _ in pp[n][p]]):5.1f}/{100*np.mean([b for _, b in pp[n][p]]):5.1f}%  " for p in ps))
	for n in ("liso", "liso_so_borda", "liso+ombro"):
		E.por_grupo(data, res, "livre_sv", n)
