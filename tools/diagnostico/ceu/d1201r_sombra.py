"""Ronda 2026-12-01 «rotação e recorte», ponto 2: quanto do contorno guardado fica fora da peça, por direção do scan.

Para cada peça (por omissão: as colocadas de lotes no céu, peças claras onde a borda real se vê bem) e cada ponto do
contorno do índice (``contour_px``, referencial do scan): amostra o Lab do scan ao longo da normal, de -1,5 mm (dentro)
a +1,0 mm (fora); a «borda real» é o último ponto, vindo de dentro, com ΔE ≤ ``DE_PECA`` à cor mediana da peça (a sombra
é escura e o papel é verde: ambos falham). Desvio = posição do contorno − borda real (> 0: o contorno inclui algo fora da
peça). Resumo por direção da normal NO SCAN (N, E, S, W; y para baixo): mediana e p90 por peça e no conjunto.

Só leitura numa cópia. uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201r_sombra.py <cópia> <saída.json>
[--pecas P0955,P1135]
"""
import argparse
import json
import sys

import cv2
import numpy as np

from src.encaixe import fit
from src.projeto.state import Project

DE_PECA = 18.0
IN_MM, OUT_MM, STEP_MM = 1.5, 1.0, 0.05
DIRS = ("N", "E", "S", "W")


def normals(c):
	"""Normais para fora (contorno fechado, px), suavizadas."""
	k = 7
	cs = np.stack([np.convolve(np.r_[c[-k:, i], c[:, i], c[:k, i]], np.ones(2 * k + 1) / (2 * k + 1), "same")[k:-k] for i in range(2)], 1)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
	n = np.stack([t[:, 1], -t[:, 0]], 1)
	area = 0.5 * np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])
	# com y para baixo, área > 0 = sentido horário no ecrã; escolhe o sinal que aponta para fora do centróide em média
	if np.mean(np.sum((c - c.mean(0)) * n, 1)) < 0:
		n = -n
	return n


def dir_of(n):
	a = np.degrees(np.arctan2(n[:, 1], n[:, 0]))          # 0 = E, 90 = S (y para baixo)
	idx = np.round(a / 90.0).astype(int) % 4                # 0 E, 1 S, 2 W, 3 N
	return np.array(["E", "S", "W", "N"])[idx]


def piece_offsets(pr, pid, lab_cache):
	p = pr.piece(pid)
	sc = json.load(open(pr.p("scans", p.scan_id + ".json"), encoding="utf-8"))
	if sc["file"] not in lab_cache:
		lab_cache.clear()
		im = cv2.imread(sc["file"], cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
		lab_cache[sc["file"]] = cv2.cvtColor(im.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
	lab = lab_cache[sc["file"]]
	mmpp = 25.4 / float(sc["dpi"])
	c = np.asarray(pr.contour_px(pid), float).reshape(-1, 2)
	n = normals(c)
	mask = np.zeros(lab.shape[:2], np.uint8)
	cv2.fillPoly(mask, [c.astype(np.int32)], 1)
	inner = cv2.erode(mask, np.ones((int(2.0 / mmpp) * 2 + 1,) * 2, np.uint8))
	if inner.sum() < 100:
		return None
	ref = np.median(lab[inner > 0], 0)
	ts = np.arange(-IN_MM, OUT_MM + 1e-9, STEP_MM) / mmpp
	X = (c[:, None, 0] + n[:, None, 0] * ts[None]).astype(np.float32)
	Y = (c[:, None, 1] + n[:, None, 1] * ts[None]).astype(np.float32)
	samp = cv2.remap(lab, X, Y, cv2.INTER_LINEAR)
	de = np.linalg.norm(samp - ref[None, None], axis=-1)
	ok = de <= DE_PECA
	# último ponto «peça» numa sequência contínua desde o interior
	first_bad = np.where(~ok, np.arange(len(ts))[None], len(ts)).min(1)
	valid = ok[:, 0] & (first_bad > 0)
	edge = ts[np.maximum(first_bad - 1, 0)]
	off_mm = -edge * mmpp                                    # contorno (t = 0) menos borda real
	d = dir_of(n)
	return {"ref_L": float(ref[0]), "off": off_mm[valid], "dir": d[valid]}


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("saida")
	ap.add_argument("--pecas", default="")
	a = ap.parse_args(argv)
	pr = Project.open(a.copia)
	prof = pr.profile
	if a.pecas:
		ids = a.pecas.split(",")
	else:
		fonte = {c["peca_id"]: c["fonte"] for lc, c in pr.board.iter_cells() if c["estado"] == "colocada"}
		ids = sorted(p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula is not None
					 and fit.uma_zone_ok(prof, p.celula) and fonte.get(p.id) == "log")
	cache = {}
	per = {}
	allo = {d: [] for d in DIRS}
	by_scan = sorted(ids, key=lambda i: pr.piece(i).scan_id)
	for pid in by_scan:
		r = piece_offsets(pr, pid, cache)
		if r is None:
			continue
		row = {"L": round(r["ref_L"], 1)}
		for d in DIRS:
			v = r["off"][r["dir"] == d]
			if len(v) >= 10:
				row[d] = round(float(np.median(v)), 3)
				allo[d].append(float(np.median(v)))
		per[pid] = row
	summ = {d: {"n_pecas": len(v), "mediana": round(float(np.median(v)), 3), "p10": round(float(np.percentile(v, 10)), 3),
				"p90": round(float(np.percentile(v, 90)), 3)} for d, v in allo.items() if v}
	out = {"DE_PECA": DE_PECA, "resumo_por_direcao_no_scan": summ, "pecas": per}
	with open(a.saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps(summ, indent=1))
	for k in list(per)[:5]:
		print(k, per[k])


if __name__ == "__main__":
	sys.exit(main())
