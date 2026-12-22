"""Abordagem 1 do relatório (2026-12-15): o corte aprendido sem a restrição final à silhueta lida.

Uso: PYTHONPATH=. PPF_SCRATCH=/tmp/scr python tools/diagnostico/relatorio_recorte/exp1.py <cópia do projeto>
Só lê. Base = a segmentação original (para as 7 bases «manual», a 1.ª linha com base de segmentação; a base «gemea»
fica de fora). Validação cruzada agrupada por folha (gémeas no mesmo grupo) e por peça. Variantes:
  hoje        corte traçado (sombra.face_by_shift) + vetor com suporte (o desenho do tabuleiro)
  prod        aprendido & silhueta + vetor (o nível «aprendido» de «Escolher recortes»)
  prod_sv     aprendido & silhueta, sem vetor
  livre_sv    aprendido sem & silhueta, sem vetor
  livre       aprendido sem & silhueta + vetor
  livre8_*    idem com a faixa a 0,8 mm para fora (FORA_MM)
Métricas por peça: distância média simétrica, P95 das distâncias de fronteira, área comida (verdade fora do
desenho), área a mais (desenho fora da verdade), fração da fronteira da verdade a > 0,25 mm do desenho.
"""
import os
import pickle
import sys
from collections import defaultdict

import cv2
import numpy as np

from src.projeto.state import Project
from src.desenho import overrides as OV, recorte_aprendido as RA, render as R, sombra as SB, vetor as V

PROJ = sys.argv[1]
OUT = os.environ.get("PPF_SCRATCH", "/tmp")
pr = Project.open(PROJ)
lines = OV.read_overrides(pr)
v0, ex = SB.corte_mm(pr), SB.corte_extra(pr)


def base_original(pid, o):
	if o.get("auto_origem") == "segmentacao":
		return o["auto_contour_px"]
	seg = [l for l in lines if l.get("piece") == pid and l.get("scan_id") == o.get("scan_id")
		   and l.get("auto_origem") == "segmentacao" and l.get("auto_contour_px")]
	return seg[0]["auto_contour_px"] if seg else None


def prepara(fora_mm):
	RA.FORA_MM = fora_mm
	data = []
	for pid, o in sorted(RA.exemplos(pr), key=lambda t: t[1]["scan_id"]):
		b = base_original(pid, o)
		if b is None:
			continue
		p = pr.pieces[pid]
		mm = R._scan_mmpp(pr, p.scan_id)
		auto = np.asarray(b, float).reshape(-1, 2)
		ar = np.asarray(o["aresta_px"], float).reshape(-1, 2)
		off = np.floor(np.minimum(auto.min(0), ar.min(0))).astype(int) - RA.MARGEM_PX
		fim = np.ceil(np.maximum(auto.max(0), ar.max(0))).astype(int) + RA.MARGEM_PX
		sh = (int(fim[1] - off[1]), int(fim[0] - off[0]))
		sil = np.zeros(sh, np.uint8); cv2.fillPoly(sil, [np.round(auto - off).astype(np.int32)], 1)
		gt = np.zeros(sh, np.uint8); cv2.fillPoly(gt, [np.round(ar - off).astype(np.int32)], 1)
		sil, gt = sil > 0, gt > 0
		rgb = RA._janela(RA._scan(pr, p.scan_id), off, sh)
		fc = SB.face_by_shift(sil, mm, v0, ex)
		f, faixa, ds = RA.sinais(rgb, sil, fc, mm)
		lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
		Lin = float(np.median(lab[..., 0][ds > 3.0])) * 100 / 255
		cel = tuple(p.celula) if p.estado == "colocada" and p.celula else None
		data.append(dict(pid=pid, sid=p.scan_id, mm=mm, sil=sil, gt=gt, fc=fc, sup=SB.suporte(sil, mm, v0, extra=ex),
						 f=f, faixa=faixa, ds=ds, L=Lin, cel=cel, off_px=off, borda=bool(p.n_flat),
						 zona=(pr.profile.zone_of(*cel) if cel else "fora") or "?"))
	return data


def grupos(data, modo):
	pai = {}
	def raiz(x):
		while pai.setdefault(x, x) != x:
			x = pai[x]
		return x
	def une(a, b):
		pai[raiz(a)] = raiz(b)
	cel = {d["cel"]: d["pid"] for d in data if d["cel"]}
	for d in data:
		raiz(d["pid"])
		if modo == "folha":
			une(d["pid"], "S:" + d["sid"])
		if d["cel"]:
			t = cel.get(tuple(pr.profile.twin(*d["cel"])))
			if t:
				une(d["pid"], t)
	g = defaultdict(list)
	for d in data:
		g[raiz(d["pid"])].append(d["pid"])
	ks = sorted(g, key=lambda k: (-len(g[k]), k))
	fold = {}
	carga = [0] * 5
	for k in ks:                                   # grupos grandes primeiro, na parte mais leve
		i = int(np.argmin(carga)); carga[i] += len(g[k])
		for pid in g[k]:
			fold[pid] = i
	return fold


def amostra(d, rng):
	ys, xs = np.nonzero(d["faixa"])
	s = rng.choice(len(ys), min(RA.AMOSTRAS, len(ys)), replace=False)
	return d["f"][ys[s], xs[s]], d["gt"][ys[s], xs[s]].astype(np.int32)


def bd(m):
	e = np.zeros(m.shape, np.uint8)
	cv2.drawContours(e, cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 1)
	return e > 0


def metricas(m, gt, mm):
	e1, e2 = bd(m), bd(gt)
	d1 = cv2.distanceTransform((~e1).astype(np.uint8), cv2.DIST_L2, 5)
	d2 = cv2.distanceTransform((~e2).astype(np.uint8), cv2.DIST_L2, 5)
	a, b = d2[e1] * mm, d1[e2] * mm
	return dict(media=(a.mean() + b.mean()) / 2, p95=float(np.percentile(np.concatenate([a, b]), 95)),
				comido=float((gt & ~m).sum() * mm * mm), sobra=float((m & ~gt).sum() * mm * mm),
				f025=float((b > 0.25).mean()))


def corre(data, modo, sufixo=""):
	fold = grupos(data, modo)
	res = defaultdict(dict)
	for k in range(5):
		rng = np.random.default_rng(0)
		X, Y = [], []
		for d in data:
			if fold[d["pid"]] != k:
				x, y = amostra(d, rng); X.append(x); Y.append(y)
		rt = RA._treina(np.vstack(X), np.concatenate(Y))
		for d in data:
			if fold[d["pid"]] != k:
				continue
			mm = d["mm"]
			livre = RA.prever(rt, d["f"], d["faixa"], d["ds"])
			presa = livre & d["sil"]
			out = {"prod_sv" + sufixo: presa, "livre_sv" + sufixo: livre}
			for nome, m in list(out.items()):
				vm = V.mascara(m, mm)
				out[nome.replace("_sv", "")] = (vm > 127) if vm is not None else m
			if not sufixo:
				vm = V.mascara(d["fc"], mm, suporte=d["sup"])
				out["hoje"] = (vm > 127) if vm is not None else d["fc"]
				out["hoje_sv"] = d["fc"]
			for nome, m in out.items():
				res[d["pid"]][nome] = metricas(m, d["gt"], mm)
	return res


def resume(data, res, titulo):
	print("\n==", titulo, f"(n = {len(res)})")
	nomes = sorted(next(iter(res.values())).keys())
	print(f"{'variante':12s} {'média':>7s} {'P95':>7s} {'P95 peça':>8s} {'comido':>7s} {'sobra':>7s} {'>0,25':>6s}")
	for n in nomes:
		M = [res[p][n] for p in res]
		print(f"{n:12s} {np.mean([m['media'] for m in M]):7.4f} {np.mean([m['p95'] for m in M]):7.3f} "
			  f"{np.median([m['p95'] for m in M]):8.3f} {np.mean([m['comido'] for m in M]):7.2f} "
			  f"{np.mean([m['sobra'] for m in M]):7.2f} {np.mean([m['f025'] for m in M]):6.3f}")


def por_grupo(data, res, a, b):
	print(f"\n-- {a} contra {b}, por grupo: média  P95  comido  sobra (peças melhores na média)")
	info = {d["pid"]: d for d in data}
	def bloco(nome, pids):
		if not pids:
			return
		g = lambda n, k: np.mean([res[p][n][k] for p in pids])
		mel = sum(res[p][b]["media"] < res[p][a]["media"] for p in pids)
		print(f"  {nome:14s} n={len(pids):3d}  {g(a,'media'):.3f}→{g(b,'media'):.3f}  {g(a,'p95'):.3f}→{g(b,'p95'):.3f}  "
			  f"{g(a,'comido'):.2f}→{g(b,'comido'):.2f}  {g(a,'sobra'):.2f}→{g(b,'sobra'):.2f}  ({mel}/{len(pids)})")
	ps = list(res)
	for z in sorted({info[p]["zona"] for p in ps}):
		bloco("zona " + z, [p for p in ps if info[p]["zona"] == z])
	bloco("borda", [p for p in ps if info[p]["borda"]])
	bloco("interior", [p for p in ps if not info[p]["borda"]])
	for nome, lo, hi in (("escura L<45", 0, 45), ("média", 45, 65), ("clara L≥65", 65, 101)):
		bloco(nome, [p for p in ps if lo <= info[p]["L"] < hi])


if __name__ == "__main__":
	cache = os.path.join(OUT, "rel_exp1.pkl")
	data = prepara(0.4)
	print("exemplos:", len(data))
	gt_fora = [((d["gt"] & ~d["sil"]).sum(), (d["gt"] & (d["ds"] < -0.4)).sum() * d["mm"] ** 2) for d in data]
	print("verdade fora da silhueta a mais de 0,4 mm (fora da faixa): média %.3f mm², peças > 0,05 mm²: %d"
		  % (np.mean([g[1] for g in gt_fora]), sum(g[1] > 0.05 for g in gt_fora)))
	prof = [np.percentile(-d["ds"][d["gt"] & ~d["sil"]], 99) if (d["gt"] & ~d["sil"]).any() else 0 for d in data]
	print("profundidade da verdade fora da silhueta (p99 por peça): mediana %.3f, máx %.3f mm" % (np.median(prof), np.max(prof)))
	r_f = corre(data, "folha")
	resume(data, r_f, "validação agrupada por folha (gémeas juntas)")
	por_grupo(data, r_f, "prod", "livre_sv")
	por_grupo(data, r_f, "hoje", "livre_sv")
	r_p = corre(data, "peca")
	resume(data, r_p, "validação por peça (gémeas juntas)")
	data8 = prepara(0.8)
	r8 = corre(data8, "folha", sufixo="8")
	resume(data8, r8, "faixa 0,8 mm para fora, agrupada por folha")
	pickle.dump(dict(f=r_f, p=r_p, f8=r8, info={d["pid"]: {k: d[k] for k in ("sid", "zona", "borda", "L", "cel")} for d in data}),
				open(cache, "wb"))
