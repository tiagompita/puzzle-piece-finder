"""Abordagem 5 do relatório (2026-12-15): duas digitalizações da mesma peça (orientações diferentes na folha).

Uso: PYTHONPATH=.:tools/diagnostico/relatorio_recorte python tools/diagnostico/relatorio_recorte/exp5.py <cópia>
Só lê. Pares = peça com recorte manual (A, a verdade) e a mesma peça digitalizada noutra folha (B, ``same_as``),
sem recorte manual em B. Modelo do corte aprendido treinado sem as peças dos pares (nem as gémeas). Para cada par:
a probabilidade de B registada no referencial de A (rígido, da face aprendida de B para a de A, cantos + ICP) e
combinada com a de A (média; e interseção das máscaras). Contra a aresta do Tiago em A.
"""
import sys

import cv2
import numpy as np

sys.argv = sys.argv[:2]
import exp1 as E   # noqa: E402
import exp2 as E2  # noqa: E402
from src.desenho import recorte_aprendido as RA, render as R, sombra as SB
from src.leitura import shape as SH   # noqa: E402
from src.desenho.render import _R   # noqa: E402

pr = E.pr


def janela_de(pid, cnt):
	p = pr.pieces[pid]
	mm = R._scan_mmpp(pr, p.scan_id)
	c = np.asarray(cnt, float).reshape(-1, 2)
	off = np.floor(c.min(0)).astype(int) - RA.MARGEM_PX
	fim = np.ceil(c.max(0)).astype(int) + RA.MARGEM_PX
	sh = (int(fim[1] - off[1]), int(fim[0] - off[0]))
	sil = np.zeros(sh, np.uint8); cv2.fillPoly(sil, [np.round(c - off).astype(np.int32)], 1)
	sil = sil > 0
	rgb = RA._janela(RA._scan(pr, p.scan_id), off, sh)
	f, faixa, ds = RA.sinais(rgb, sil, SB.face_by_shift(sil, mm, E.v0, E.ex), mm)
	return dict(pid=pid, mm=mm, sil=sil, f=f, faixa=faixa, ds=ds, off=off)


def cont_mm(m, mm):
	c = max(cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)
	return c[:, 0, :].astype(float) * mm


if __name__ == "__main__":
	data = E.prepara(0.4)
	info = {d["pid"]: d for d in data}
	pares = []
	for pid, p in pr.pieces.items():
		a = p.same_as
		if not a:
			continue
		for A, B in ((a, pid), (pid, a)):
			if A in info and B not in info and pr.pieces[B].scan_id != pr.pieces[A].scan_id and pr.contour_px(B) is not None:
				pares.append((A, B))
	pares = sorted(set(pares))
	print("pares (A com recorte manual, B outra digitalização):", len(pares))
	fora = {A for A, _ in pares}
	cel = {d["cel"]: d["pid"] for d in data if d["cel"]}
	for A in list(fora):
		if info[A]["cel"]:
			t = cel.get(tuple(pr.profile.twin(*info[A]["cel"])))
			if t:
				fora.add(t)
	rng = np.random.default_rng(0)
	X, Y = [], []
	for d in data:
		if d["pid"] not in fora:
			x, y = E.amostra(d, rng); X.append(x); Y.append(y)
	rt = RA._treina(np.vstack(X), np.concatenate(Y))
	print("treino:", len(X), "peças")
	res = []
	for A, B in pares:
		dA = info[A]; mm = dA["mm"]
		dB = janela_de(B, pr.contour_px(B))
		PA, PB = E2.prob(rt, dA), E2.prob(rt, dB)
		mA = RA.prever(rt, dA["f"], dA["faixa"], dA["ds"])
		mB = RA.prever(rt, dB["f"], dB["faixa"], dB["ds"])
		r = SH.register_rigid(cont_mm(mB, dB["mm"]), cont_mm(mA, mm))
		if not r.get("ok"):
			print("  registo falhou", A, B); continue
		# transformação em px: x_A = R(th)·(x_B·mmB - c) + c + t, com c = centro do contorno de B em mm
		th, t = r["theta_deg"], np.asarray(r["t_mm"], float)
		src = cont_mm(mB, dB["mm"]); c0 = src.mean(0)
		Rm = _R(th)
		# x_A_px = (Rm @ (x_B_px*mmB - c0) + c0 + t) / mmA
		M = np.zeros((2, 3))
		M[:, :2] = Rm * dB["mm"] / mm
		M[:, 2] = (-Rm @ c0 + c0 + t) / mm
		# verifica a convenção pela distância dos contornos transformados
		chk = (np.c_[src / dB["mm"], np.ones(len(src))] @ M.T) * mm
		err = np.abs(chk - np.asarray(r["points_mm"])).max()
		H, W = dA["sil"].shape
		PBw = cv2.warpAffine(PB, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
		mBw = cv2.warpAffine(mB.astype(np.uint8), M, (W, H), flags=cv2.INTER_NEAREST) > 0
		media = cv2.GaussianBlur(((PA + PBw) / 2).astype(np.float32), (0, 0), 0.5) > 0.5
		n, lb, st, _ = cv2.connectedComponentsWithStats(media.astype(np.uint8))
		if n > 1:
			media = lb == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
		out = {"so_A": mA, "so_B_registada": mBw, "media_prob": media, "intersecao": mA & mBw}
		m = {k: E.metricas(v, dA["gt"], mm) for k, v in out.items()}
		res.append(m)
		print(f"  {A}←{B}: rot {((th + 180) % 360) - 180:6.1f}°  rms {r['rms_mm']:.3f}  conv {err:.3f}  "
			  + "  ".join(f"{k} {v['media']:.3f}/{v['p95']:.3f}" for k, v in m.items()))
	for k in res[0]:
		M = [r[k] for r in res]
		print(f"{k:16s} média {np.mean([x['media'] for x in M]):.4f}  P95 {np.mean([x['p95'] for x in M]):.3f}  "
			  f"comido {np.mean([x['comido'] for x in M]):.2f}  sobra {np.mean([x['sobra'] for x in M]):.2f}  "
			  f">0,25 {np.mean([x['f025'] for x in M]):.3f}  melhor que só A: "
			  f"{sum(r[k]['media'] < r['so_A']['media'] for r in res)}/{len(res)}")
