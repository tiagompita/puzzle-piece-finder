"""Abordagem 2 do relatório (2026-12-15): a fronteira como uma curva contínua escolhida sobre a probabilidade.

Uso: PYTHONPATH=. PPF_SCRATCH=/tmp/scr python tools/diagnostico/relatorio_recorte/exp2.py <cópia do projeto>
Só lê. Mesma validação cruzada agrupada por folha do exp1 (probabilidade do corte aprendido, sem a restrição à
silhueta). Para cada ponto da borda da silhueta lida (1 px de passo) uma linha na normal de -1,2 a +0,5 mm; o custo de
pôr a fronteira em ``t`` é o nº de amostras mal etiquetadas pela probabilidade (dentro com P < 0,5, fora com P > 0,5,
pesadas por |P - 0,5|); programação dinâmica com penalização lam·|Δt| entre pontos vizinhos (ciclo fechado pela
sequência repetida). Resultado contra a aresta do Tiago com as métricas do exp1.
"""
import os
import sys

import cv2
import numpy as np

sys.argv = sys.argv[:2]
import exp1 as E   # noqa: E402  (mesma pasta; PYTHONPATH=.:tools/diagnostico/relatorio_recorte)
from src.desenho import recorte_aprendido as RA, vetor as V   # noqa: E402

T0, T1 = -1.2, 0.5          # mm ao longo da normal (positivo = para fora)


def prob(rt, d):
	ys, xs = np.nonzero(d["faixa"])
	P = np.where(d["ds"] >= RA.DENTRO_MM, 1.0, 0.0).astype(np.float32)
	P[ys, xs] = rt.predict(d["f"][ys, xs])[1].ravel()
	return cv2.GaussianBlur(P, (0, 0), RA.SIGMA_PX)


def contorno(sil, sigma_px=4.0):
	c = max(cv2.findContours(sil.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)
	c = c[:, 0, :].astype(np.float64)
	# reamostra a 1 px
	seg = np.hypot(*np.diff(np.vstack([c, c[:1]]), axis=0).T)
	s = np.concatenate([[0], np.cumsum(seg)])
	u = np.arange(0, s[-1], 1.0)
	cc = np.vstack([c, c[:1]])
	pts = np.stack([np.interp(u, s, cc[:, 0]), np.interp(u, s, cc[:, 1])], 1)
	k = int(3 * sigma_px)
	ext = np.vstack([pts[-k:], pts, pts[:k]])
	g = cv2.getGaussianKernel(2 * k + 1, sigma_px).ravel()
	sm = np.stack([np.convolve(ext[:, j], g, "valid") for j in range(2)], 1)
	tg = np.gradient(np.vstack([sm[-1:], sm, sm[:1]]), axis=0)[1:-1]
	tg /= np.linalg.norm(tg, axis=1, keepdims=True) + 1e-9
	nrm = np.stack([tg[:, 1], -tg[:, 0]], 1)
	# orienta a normal para fora: o ponto deslocado tem de cair fora da silhueta na maioria
	q = np.round(pts + 3 * nrm).astype(int)
	q[:, 0] = q[:, 0].clip(0, sil.shape[1] - 1); q[:, 1] = q[:, 1].clip(0, sil.shape[0] - 1)
	if sil[q[:, 1], q[:, 0]].mean() > 0.5:
		nrm = -nrm
	return pts, nrm


def dp(U, lam):
	"""U (n, m) custo unário; caminho que minimiza ΣU + lam·Σ|Δt| (Δt em índices)."""
	n, m = U.shape
	idx = np.arange(m)
	D = np.abs(idx[:, None] - idx[None, :]) * lam
	C = U[0].copy(); B = np.zeros((n, m), np.int32)
	for i in range(1, n):
		T = C[:, None] + D
		B[i] = np.argmin(T, 0)
		C = T[B[i], idx] + U[i]
	t = np.zeros(n, np.int32); t[-1] = int(np.argmin(C))
	for i in range(n - 1, 0, -1):
		t[i - 1] = B[i, t[i]]
	return t


def curva(P, sil, mm, lam, desvio_px=0.0):
	pts, nrm = contorno(sil)
	n = len(pts)
	ts = np.arange(T0, T1 + 1e-9, 0.5 * mm)                       # passo de meio píxel
	X = (pts[:, None, 0] + nrm[:, None, 0] * ts[None] / mm).astype(np.float32)
	Y = (pts[:, None, 1] + nrm[:, None, 1] * ts[None] / mm).astype(np.float32)
	S = cv2.remap(P, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)   # (n, m)
	w = np.abs(S - 0.5)
	errin = np.where(S < 0.5, w, 0)       # a amostra j fica dentro se a fronteira está em t >= j
	errout = np.where(S > 0.5, w, 0)
	cin = np.concatenate([np.zeros((n, 1)), np.cumsum(errin, 1)], 1)       # custo das amostras < t
	cout = np.concatenate([np.cumsum(errout[:, ::-1], 1)[:, ::-1], np.zeros((n, 1))], 1)
	U = (cin + cout)[:, 1:]               # fronteira logo depois da amostra t
	k = n // 4
	Ue = np.vstack([U[-k:], U, U[:k]])
	t = dp(Ue, lam)[k:k + n]
	tt = ts[t] / mm + desvio_px
	poly = np.stack([pts[:, 0] + nrm[:, 0] * tt, pts[:, 1] + nrm[:, 1] * tt], 1)
	m = np.zeros(sil.shape, np.uint8)
	cv2.fillPoly(m, [np.round(poly * 8).astype(np.int32)], 1, shift=3)
	return m > 0


if __name__ == "__main__":
	data = E.prepara(0.4)
	fold = E.grupos(data, "folha")
	LAM = tuple(float(x) for x in os.environ.get('EXP2_LAM', '0.1,1,4').split(','))
	DESV = tuple(float(x) for x in os.environ.get('EXP2_DESV', '0,-0.5,-1').split(','))
	res = {}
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
			mm = d["mm"]; P = prob(rt, d)
			out = {"livre_sv": RA.prever(rt, d["f"], d["faixa"], d["ds"])}
			for lam in LAM:
				for dv in DESV:
					out[f"curva_{lam}_{dv}"] = curva(P, d["sil"], mm, lam, dv)
			res[d["pid"]] = {n: E.metricas(m, d["gt"], mm) for n, m in out.items()}
		print("parte", k, flush=True)
	E.resume(data, res, "curva contínua (validação agrupada por folha)")
	melhor = min((n for n in res[data[0]["pid"]] if n.startswith("curva_") and "+" not in n),
				 key=lambda n: np.mean([res[p][n]["media"] for p in res]))
	E.por_grupo(data, res, "livre_sv", melhor)
	pior = sorted(res, key=lambda p: res[p][melhor]["p95"] - res[p]["livre_sv"]["p95"])[-8:]
	print("piores no P95:", [(p, round(res[p]["livre_sv"]["p95"], 3), round(res[p][melhor]["p95"], 3)) for p in pior])
