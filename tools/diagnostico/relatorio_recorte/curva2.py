"""Abordagem 2 do relatório, 2.ª tentativa (2026-12-15): curva contínua sobre a probabilidade aprendida.

Uso: PYTHONPATH=.:tools/diagnostico/relatorio_recorte PPF_SCRATCH=/tmp/scr python tools/diagnostico/relatorio_recorte/curva2.py <cópia>
Só lê. O que mudou contra o 1.º ensaio (``exp2.py``), que perdia já sem continuidade nenhuma:
- os raios partem da borda da máscara aprendida (não da silhueta lida) e são curtos (±RAIO_MM), por isso não se
  cruzam nos pescoços;
- a posição da fronteira em cada raio é o cruzamento de P = 0,5 a 1/4 de píxel;
- o desenho é exato pelo centro do píxel (o polígono enchido a 8× e lido no centro de cada píxel), a mesma regra da
  máscara por limiar: com lam = 0 a curva tem de dar a máscara aprendida (verificação no início).
Variantes: lam (penalização |Δt| entre pontos vizinhos, em mm por mm de salto), quad (λ·Δt²), e «reta» (nos lados
lisos da própria curva, uma reta robusta quando o desvio é pequeno). Métricas do exp1 + por parte (liso, ombro,
pescoço, cabeça, canto) a sobra e o comido > 0,25 mm, medidos nos pontos do vetor da aresta do Tiago (como onde.py).
"""
import os
import sys
from collections import defaultdict

import cv2
import numpy as np

sys.argv = sys.argv[:2]
import exp1 as E   # noqa: E402
import exp2 as E2  # noqa: E402
from src.desenho import recorte_aprendido as RA, vetor as V   # noqa: E402

RAIO_MM = float(os.environ.get("CURVA_RAIO_MM", "0.5"))
SS = 8


def raios(m, sigma_px=1.5):
	return E2.contorno(m, sigma_px)


def centro(poly, shape):
	"""Máscara dos píxeis cujo centro cai dentro do polígono (px, coordenadas de centro de píxel)."""
	H, W = shape
	big = np.zeros((H * SS, W * SS), np.uint8)
	cv2.fillPoly(big, [np.round((poly + 0.5) * SS * 16).astype(np.int32)], 1, lineType=cv2.LINE_8, shift=4)
	return big[SS // 2::SS, SS // 2::SS] > 0


def custo(P, pts, nrm, mm):
	ts = np.arange(-RAIO_MM, RAIO_MM + 1e-9, 0.25 * mm)
	X = (pts[:, None, 0] + nrm[:, None, 0] * ts[None] / mm).astype(np.float32)
	Y = (pts[:, None, 1] + nrm[:, None, 1] * ts[None] / mm).astype(np.float32)
	S = cv2.remap(P, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
	n = len(pts)
	w = np.abs(S - 0.5)
	cin = np.concatenate([np.zeros((n, 1)), np.cumsum(np.where(S < 0.5, w, 0), 1)], 1)
	cout = np.concatenate([np.cumsum(np.where(S > 0.5, w, 0)[:, ::-1], 1)[:, ::-1], np.zeros((n, 1))], 1)
	# fronteira entre a amostra j-1 e j (j = 0..m): o ponto do meio
	U = cin + cout
	tb = np.concatenate([[ts[0] - 0.125 * mm], (ts[:-1] + ts[1:]) / 2, [ts[-1] + 0.125 * mm]])
	return U * 0.25, tb          # custo em «píxeis mal etiquetados»


def dp(U, lam_idx, quad=False):
	n, m = U.shape
	idx = np.arange(m)
	d = np.abs(idx[:, None] - idx[None, :]).astype(float)
	D = lam_idx * (d * d if quad else d)
	k = n // 4
	Ue = np.vstack([U[-k:], U, U[:k]])
	C = Ue[0].copy(); B = np.zeros(Ue.shape, np.int32)
	for i in range(1, len(Ue)):
		T = C[:, None] + D
		B[i] = np.argmin(T, 0)
		C = T[B[i], idx] + Ue[i]
	t = np.zeros(len(Ue), np.int32); t[-1] = int(np.argmin(C))
	for i in range(len(Ue) - 1, 0, -1):
		t[i - 1] = B[i, t[i]]
	return t[k:k + n]


def curva(P, m0, mm, lam, quad=False):
	pts, nrm = raios(m0)
	U, tb = custo(P, pts, nrm, mm)
	step_mm = 0.25 * mm
	t = dp(U, lam * step_mm / mm if not quad else lam * (step_mm / mm) ** 2, quad) if lam > 0 else np.argmin(U, 1)
	poly = pts + nrm * (tb[t] / mm)[:, None]
	return centro(poly, m0.shape)


def partes(gt_aresta, off, mm):
	"""Pontos do vetor da aresta do Tiago com a parte de cada um (como tools/diagnostico/recorte_aprendido/onde.py)."""
	M = V.modelo(gt_aresta, mm)
	r = None if M is None else V.desenhar(M, rotulos=True)
	if r is None:
		return None
	v, el, t = r
	tipo = np.array([M["lados"][e // 4]["tipo"] for e in el])
	k = el % 4
	parte = np.where(k == 0, "canto", np.where(k == 2, np.where((t < 0.22) | (t > 0.78), "pescoco", "cabeca"),
											   np.where(tipo == "F", "liso", "ombro")))
	return v - off, parte


def por_parte(m, q, parte, mm):
	s = RA._sdist(m) * mm
	qi = np.clip(np.round(q).astype(int), 0, [m.shape[1] - 1, m.shape[0] - 1])
	e = s[qi[:, 1], qi[:, 0]]           # > 0: o desenho passa por fora da aresta (sobra); < 0: come
	out = {}
	for p in ("liso", "ombro", "pescoco", "cabeca", "canto"):
		z = parte == p
		if z.any():
			out[p] = (float(np.mean(e[z] > 0.25)), float(np.mean(e[z] < -0.25)))
	return out


if __name__ == "__main__":
	data = E.prepara(0.4)
	lines = dict(RA.exemplos(E.pr))
	fold = E.grupos(data, "folha")
	VARS = [("curva_lam0", 0.0, False)] + [(f"curva_l1_{l}", l, False) for l in (0.05, 0.2, 0.5, 1.0)] + \
		   [(f"curva_q_{l}", l, True) for l in (0.5, 2.0, 8.0)]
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
			mm = d["mm"]; P = E2.prob(rt, d)
			m0 = RA.prever(rt, d["f"], d["faixa"], d["ds"])
			out = {"livre_sv": m0, "prod": None}
			vm = V.mascara(m0 & d["sil"], mm)
			out["prod"] = (vm > 127) if vm is not None else (m0 & d["sil"])
			for nome, lam, quad in VARS:
				try:
					out[nome] = curva(P, m0, mm, lam, quad)
				except Exception as ex:      # noqa: BLE001
					print("falhou", d["pid"], nome, ex); out[nome] = m0
			res[d["pid"]] = {n: E.metricas(m, d["gt"], mm) for n, m in out.items()}
			ar = np.asarray(lines[d["pid"]]["aresta_px"], float).reshape(-1, 2)
			pa = partes(ar, d["off_px"], mm)
			if pa is not None:
				for n, m in out.items():
					for p, v in por_parte(m, *pa, mm).items():
						pp[n][p].append(v)
		print("parte", k, flush=True)
	E.resume(data, res, f"curva contínua, 2.ª tentativa (raio ±{RAIO_MM} mm, validação agrupada por folha)")
	print("\npor parte: sobra > 0,25 / come > 0,25 (fração da aresta)")
	ps = ("liso", "ombro", "pescoco", "cabeca", "canto")
	print(f"{'variante':14s} " + " ".join(f"{p:>14s}" for p in ps))
	for n in pp:
		print(f"{n:14s} " + " ".join(f"{100*np.mean([a for a, _ in pp[n][p]]):5.1f}/{100*np.mean([b for _, b in pp[n][p]]):5.1f}%  " for p in ps))
	melhor = min((n for n in res[data[0]["pid"]] if n.startswith("curva_") and n != "curva_lam0"),
				 key=lambda n: np.mean([res[p][n]["media"] for p in res]))
	E.por_grupo(data, res, "livre_sv", melhor)
