"""Ondas pequenas no desenho alisado (pedido do Tiago, 2026-12-15 13:27, peça P0535).

Uso: PYTHONPATH=.:tools/diagnostico/relatorio_recorte python tools/diagnostico/relatorio_recorte/ondas.py <cópia>
Só lê. O corte aprendido «+ textura» (tx de ``pescocos.py``) em validação cruzada por folha nos exemplos anteriores a
02:39 e, no fim, treinado nesses e aplicado aos 8 novos; cada máscara passa pelo vetor do desenho (``src/desenho/vetor.py``) com
várias regras de suavidade e mede-se:
  ondas   n.º de troços curtos de curvatura de sinal contrário ao dos vizinhos (uma «bossa» ou «mossa» de < ONDA_MM de
          comprimento que vira > ONDA_GRAUS), por peça; a mesma conta na aresta do Tiago passada pelo mesmo vetor
          (o ideal) diz quantas são reais;
  media, p95, comido, sobra   contra a aresta do Tiago (como no RESULTADOS §7).
Variantes do vetor: SUAVE (peso da regra «curva lisa» da curva do encaixe/buraco) e N_CABECA (pontos de controlo).
"""
import sys
from collections import defaultdict

import cv2
import numpy as np

sys.argv = sys.argv[:2]
import pescocos as P   # noqa: E402
from src.desenho import vetor as V   # noqa: E402

ONDA_MM = 1.2
ONDA_GRAUS = 8.0
K_MORTO = 0.08      # 1/mm: curvatura abaixo disto conta como reta
REGRAS = [("hoje", 0.05, 12), ("suave_0.2", 0.2, 12), ("suave_0.5", 0.5, 12), ("suave_1", 1.0, 12),
		  ("suave_2", 2.0, 12), ("ctrl_9", 0.05, 9), ("ctrl_9_suave_0.5", 0.5, 9)]


def ondas(v, mm):
	"""Troços curtos de curvatura com sinal contrário aos dois vizinhos, no polígono fechado ``v`` (px)."""
	q = v * mm
	seg = np.linalg.norm(np.diff(np.vstack([q, q[:1]]), axis=0), axis=1)
	s = np.r_[0, np.cumsum(seg)][:-1]
	L = s[-1] + seg[-1]
	n = max(int(L / 0.05), 50)
	si = np.linspace(0, L, n, endpoint=False)
	x = np.interp(si, np.r_[s, L], np.r_[q[:, 0], q[0, 0]])
	y = np.interp(si, np.r_[s, L], np.r_[q[:, 1], q[0, 1]])
	ds = L / n
	sig = 0.1 / ds
	r = int(4 * sig)
	g = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2); g /= g.sum()
	sm = lambda a: np.convolve(np.r_[a[-r:], a, a[:r]], g, "valid")
	x, y = sm(x), sm(y)
	th = np.unwrap(np.arctan2(np.gradient(np.r_[y[-1], y, y[0]])[1:-1], np.gradient(np.r_[x[-1], x, x[0]])[1:-1]))
	k = np.gradient(th) / ds
	sg = np.where(np.abs(k) < K_MORTO, 0, np.sign(k)).astype(int)
	nz = np.nonzero(sg)[0]
	if not len(nz):
		return 0
	# troços de sinal constante (o zero junta-se ao troço anterior), em volta fechada
	ini = nz[0]
	sg = np.roll(sg, -ini); k = np.roll(k, -ini)
	runs, cur, a = [], sg[0], 0
	for i in range(1, n):
		if sg[i] != 0 and sg[i] != cur:
			runs.append((cur, a, i)); cur, a = sg[i], i
	runs.append((cur, a, n))
	if len(runs) >= 2 and runs[0][0] == runs[-1][0]:
		c, a0, b0 = runs.pop()
		runs[0] = (c, a0 - n, runs[0][2])
	m = len(runs)
	cnt = 0
	for j, (c, a, b) in enumerate(runs):
		comp = (b - a) * ds
		vira = abs(np.degrees(np.sum(k[np.arange(a, b) % n]) * ds))
		if m >= 3 and comp < ONDA_MM and vira > ONDA_GRAUS and runs[j - 1][0] == -c and runs[(j + 1) % m][0] == -c:
			cnt += 1
	return cnt


def desenho(m, mm):
	cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	return V.poligono(max(cs, key=cv2.contourArea)[:, 0, :].astype(float), mm) if cs else None


def massa(poly, shape):
	big = np.zeros((shape[0] * 4, shape[1] * 4), np.uint8)
	cv2.fillPoly(big, [np.round((poly + 0.5) * 4 - 0.5).astype(np.int32)], 255)
	return cv2.resize(big, (shape[1], shape[0]), interpolation=cv2.INTER_AREA) > 127


def main():
	D = P.prepara()
	P.D = D
	velhos = [d for d in D if not d["novo"]]
	fold = P.E.grupos(velhos, "folha")
	mascaras = {}
	for kf in range(5):
		rng = np.random.default_rng(0)
		X, Y = zip(*(P.amostra(d, "tx", rng) for d in velhos if fold[d["pid"]] != kf))
		rt = P.treina(np.vstack(X), np.concatenate(Y), 0)
		for d in velhos:
			if fold[d["pid"]] == kf:
				b = d["faixa"]; f = np.zeros((*b.shape, 27), np.float32); f[b] = d["x27"]
				mascaras[d["pid"]] = P.RA.prever(rt, f, b, d["ds"]) > 0
	rng = np.random.default_rng(0)
	X, Y = zip(*(P.amostra(d, "tx", rng) for d in velhos))
	rt = P.treina(np.vstack(X), np.concatenate(Y), 0)
	for d in D:
		if d["novo"]:
			b = d["faixa"]; f = np.zeros((*b.shape, 27), np.float32); f[b] = d["x27"]
			mascaras[d["pid"]] = P.RA.prever(rt, f, b, d["ds"]) > 0
	ideal = {}
	for d in D:
		ideal[d["pid"]] = ondas(d["pa"][0], d["mm"]) if d["pa"] is not None else np.nan
	print(f"peças: {len(D)}; ondas na tua aresta (ideal) pelo vetor de hoje: total {np.nansum(list(ideal.values())):.0f}, "
		  f"peças com ≥ 1: {sum(1 for v in ideal.values() if v >= 1)}", flush=True)
	res = defaultdict(dict)
	s0, n0 = V.SUAVE, V.N_CABECA
	for nome, su, nc in REGRAS:
		V.SUAVE, V.N_CABECA = su, nc
		for d in D:
			poly = desenho(mascaras[d["pid"]], d["mm"])
			if poly is None:
				res[nome][d["pid"]] = None
				continue
			r = P.E.metricas(massa(poly, d["gt"].shape), d["gt"], d["mm"])
			r["ondas"] = ondas(poly, d["mm"])
			res[nome][d["pid"]] = r
	V.SUAVE, V.N_CABECA = s0, n0
	for conj, filt in (("todas", lambda d: True), ("relva", lambda d: d["zona"] == "relva"), ("8 novas", lambda d: d["novo"])):
		pids = [d["pid"] for d in D if filt(d) and all(res[n][d["pid"]] is not None for n, _, _ in REGRAS)]
		print(f"\n== {conj} (n = {len(pids)}; ideal: {np.nansum([ideal[p] for p in pids]):.0f} ondas)")
		print(f"{'regra':18s} {'ondas':>6s} {'peças≥1':>8s} {'media':>8s} {'p95':>8s} {'comido':>8s} {'sobra':>8s}")
		for nome, _, _ in REGRAS:
			R = [res[nome][p] for p in pids]
			print(f"{nome:18s} {sum(r['ondas'] for r in R):6d} {sum(r['ondas'] > 0 for r in R):8d} "
				  + " ".join(f"{np.mean([r[k] for r in R]):8.4f}" for k in ("media", "p95", "comido", "sobra")))
	# regra local: o desenho de hoje, e só numa peça com onda a 1.ª regra (da lista) que a tira
	loc = {}
	for d in D:
		p = d["pid"]
		r = res["hoje"][p]
		if r is not None and r["ondas"] > 0:
			for nome, _, _ in REGRAS[1:]:
				if res[nome][p] is not None and res[nome][p]["ondas"] == 0:
					r = dict(res[nome][p], regra=nome); break
		loc[p] = r
	for conj, filt in (("todas", lambda d: True), ("relva", lambda d: d["zona"] == "relva")):
		pids = [d["pid"] for d in D if filt(d) and loc[d["pid"]] is not None and res["hoje"][d["pid"]] is not None]
		mud = [p for p in pids if "regra" in loc[p]]
		print(f"\nlocal · {conj}: ondas {sum(loc[p]['ondas'] for p in pids)}, peças mudadas {len(mud)} "
			  f"{[(p, loc[p]['regra']) for p in mud]}")
		for k in ("media", "p95", "comido", "sobra"):
			print(f"  {k}: hoje {np.mean([res['hoje'][p][k] for p in pids]):.4f} → local {np.mean([loc[p][k] for p in pids]):.4f}"
				  f"; nas mudadas {np.mean([res['hoje'][p][k] for p in mud]) if mud else np.nan:.4f} → "
				  f"{np.mean([loc[p][k] for p in mud]) if mud else np.nan:.4f}")
	print("\nP0535 ondas por regra:", {n: (res[n]["P0535"] or {}).get("ondas") for n, _, _ in REGRAS},
		  "ideal", ideal.get("P0535"))
	sem = {n: sum(1 for p in res[n] if res[n][p] is None) for n, _, _ in REGRAS}
	print("sem desenho (vetor falhou):", sem)


if __name__ == "__main__":
	main()
