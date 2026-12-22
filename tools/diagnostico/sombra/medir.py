"""Ronda «sombra», F1 (e inventário da F0): medição da face por ponto em TODAS as folhas da cópia (§2.1, §2.4 do plano).

Para cada peça: pontos do contorno do índice com ``phi``/``off``/``valid`` (``comum.medir_contorno``), L* mediano do
interior (erosão 2 mm), e no ``Shape.c`` (1200 pontos, mm) a normal para fora, ``phi`` e ``outside_ok``; mais o mapa
ponto do índice → ponto do ``Shape.c`` mais próximo (para ler o contorno de encaixe no mesmo raio da medição).
Grava um pickle por folha em ``<scratch>/sombra/medida/`` (não vai para o repositório: é grande e regenerável).

uso (raiz do repo): python -m tools.diagnostico.sombra.medir <cópia> [--folhas S0005,S0006]
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

from tools.diagnostico.sombra import comum as C
from src.projeto.state import Project

FLAGS = ("contacto", "touches_strip", "touches_frame", "manual_override", "is_cluster", "suspeita_recorte")


def _nearest(a, b, chunk=400):
	out = np.empty(len(a), int)
	for i in range(0, len(a), chunk):
		d = ((a[i:i + chunk, None] - b[None]) ** 2).sum(-1)
		out[i:i + chunk] = d.argmin(1)
	return out


def medir_folha(pr, sid):
	sc = json.load(open(pr.p("scans", sid + ".json"), encoding="utf-8"))
	t0 = time.time()
	fo = C.ler_folha(sc)
	H, W = fo["shape"]
	mmpp = fo["mmpp"]
	labels = np.zeros((H, W), np.int32)
	conts = {}
	for k, p in enumerate(sc["pieces"]):
		c = pr.contour_px(p["id"])
		if c is None:
			continue
		c = np.asarray(c, float).reshape(-1, 2)
		conts[p["id"]] = (k + 1, c)
		cv2.fillPoly(labels, [np.round(c).astype(np.int32)], k + 1)
	er = np.ones((int(2.0 / mmpp) * 2 + 1,) * 2, np.uint8)
	pecas = {}
	for p in sc["pieces"]:
		pid = p["id"]
		if pid not in conts:
			continue
		lab_i, c = conts[pid]
		m = np.zeros((H, W), np.uint8)
		cv2.fillPoly(m, [np.round(c).astype(np.int32)], 1)
		inner = cv2.erode(m, er)
		Lmed = float(np.median(fo["lab"][..., 0][inner > 0])) if inner.sum() > 50 else float("nan")
		r = C.medir_contorno(fo, c)
		sh = pr.shape(pid)
		d = {"id": pid, "scan": sid, "kind": sc["kind"], "parte": C.parte_de(sid), "estado": p.get("estado"),
			 "L_med": Lmed, "flags": {f: bool(p["flags"].get(f)) for f in FLAGS}, "mmpp": mmpp,
			 "phi": r["phi"], "off": r["off"], "valid": r["valid"], "xy": r["xy"], "quedas": r["quedas"],
			 "shape_ok": bool(sh is not None and sh.ok)}
		if sh is not None:
			cm = np.asarray(sh.c, float)
			nm = C.normais_mm(cm)
			d["phi_c"] = (np.degrees(np.arctan2(nm[:, 1], nm[:, 0])) % 360.0).astype(np.float32)
			d["ok_c"] = C.outside_ok(cm, nm, mmpp, lab_i, labels, fo["strip"], (H, W))
			d["map_c"] = _nearest(c * mmpp, cm).astype(np.int16)
		pecas[pid] = d
	return {"scan": sid, "kind": sc["kind"], "lote": sc.get("lote"), "dpi": sc["dpi"], "parte": C.parte_de(sid),
			"shape_hw": [H, W], "bg": fo["bg"], "tem_faixa": fo["strip"] is not None, "pecas": pecas,
			"segundos": round(time.time() - t0, 2)}


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("--folhas", default="")
	a = ap.parse_args(argv)
	pr = Project.open(a.copia)
	sids = a.folhas.split(",") if a.folhas else sorted(f[:-5] for f in os.listdir(pr.p("scans")) if f.endswith(".json"))
	out_dir = os.path.join(C.SCRATCH, "sombra", "medida")
	tot = time.time()
	for sid in sids:
		r = medir_folha(pr, sid)
		C.gravar_pickle(os.path.join(out_dir, sid + ".pkl"), r)
		nv = sum(int(d["valid"].sum()) for d in r["pecas"].values())
		print(sid, r["kind"], r["parte"], "peças", len(r["pecas"]), "pontos válidos", nv, "s", r["segundos"], flush=True)
	print("total s", round(time.time() - tot, 1))


if __name__ == "__main__":
	sys.exit(main())
