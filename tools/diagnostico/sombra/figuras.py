"""Ronda «sombra»: imagens de prova — contorno do índice a magenta, contorno de encaixe a ciano, face medida a vermelho.

Categorias fixas (F1): 6 claras do céu, 6 escuras da relva, 3 contactos, 2 junto à faixa/bordo, 2 do legado; e listas
explícitas (``--pecas``) para as piores de cada critério (F3). Uma montagem JPEG por categoria em
``docs/diagnostico/sombra/figs/``.

uso: python -m tools.diagnostico.sombra.figuras <cópia> [--delta 0.0] [--pecas P1,P2 --nome piores_c1]
"""
import argparse
import glob
import json
import os
import sys

import cv2
import numpy as np

from src.projeto.state import Project
from tools.diagnostico.sombra import comum as C
from tools.diagnostico.sombra import loo as LOO
from tools.diagnostico.sombra import modelo as MOD

ESC = 3
TILE = 420
ZOOM_MM = 6.0
ZOOM_ESC = 10


def _med():
	out = {}
	for fp in sorted(glob.glob(os.path.join(C.SCRATCH, "sombra", "medida", "S*.pkl"))):
		for pid, d in C.ler_pickle(fp)["pecas"].items():
			out[pid] = d
	return out


def tile(pr, pid, med, lados, img_cache, legenda=""):
	p = pr.piece(pid)
	sc = json.load(open(pr.p("scans", p.scan_id + ".json"), encoding="utf-8"))
	if p.scan_id not in img_cache:
		img_cache.clear()
		fp = os.path.join(C.IMAGENS_ROOT, sc["file"])
		img_cache[p.scan_id] = cv2.imread(fp, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
	im = img_cache[p.scan_id]
	mmpp = 25.4 / float(sc["dpi"])
	c = np.asarray(pr.contour_px(pid), float).reshape(-1, 2)
	pad = 1.5 / mmpp
	x0, y0 = np.floor(c.min(0) - pad).astype(int)
	x1, y1 = np.ceil(c.max(0) + pad).astype(int)
	x0, y0 = max(x0, 0), max(y0, 0)
	crop = im[y0:y1, x0:x1]
	big = cv2.resize(crop, None, fx=ESC, fy=ESC, interpolation=cv2.INTER_CUBIC)

	def pl(pts, col):
		q = np.round((np.asarray(pts) / 1.0 - [x0, y0]) * ESC * 16).astype(np.int32)
		cv2.polylines(big, [q], True, col, 2, cv2.LINE_AA, shift=4)
	pl(c, (255, 0, 255))
	enc = lados.contorno(pid)
	if enc is not None:
		pl(enc / mmpp, (255, 255, 0))
	d = med.get(pid)
	f = np.zeros((0, 2))
	if d is not None and d["valid"].any():
		v = np.where(d["valid"])[0][::3]
		ph = np.radians(d["phi"][v].astype(float))
		nn = np.stack([np.cos(ph), np.sin(ph)], 1)
		f = d["xy"][v] - nn * (d["off"][v].astype(float) / mmpp)[:, None]
		if True:
			for x, y in f:
				cv2.circle(big, (int(round((x - x0) * ESC)), int(round((y - y0) * ESC))), 1, (0, 0, 255), -1)
	h, w = big.shape[:2]
	# zoom: janela de ZOOM_MM à volta do ponto do contorno mais a SO (máx. y − x), à escala ZOOM_ESC
	k = int(np.argmax(c[:, 1] - c[:, 0]))
	zc = c[k]
	hz = ZOOM_MM / mmpp / 2
	zx0, zy0 = int(max(zc[0] - hz, 0)), int(max(zc[1] - hz, 0))
	zx1, zy1 = int(zc[0] + hz), int(zc[1] + hz)
	zb = cv2.resize(im[zy0:zy1, zx0:zx1], None, fx=ZOOM_ESC, fy=ZOOM_ESC, interpolation=cv2.INTER_CUBIC)

	def plz(pts, col, th=2):
		q = np.round((np.asarray(pts) - [zx0, zy0]) * ZOOM_ESC * 16).astype(np.int32)
		cv2.polylines(zb, [q], True, col, th, cv2.LINE_AA, shift=4)
	plz(c, (255, 0, 255))
	if enc is not None:
		plz(enc / mmpp, (255, 255, 0))
	if d is not None and d["valid"].any():
		for x, y in f:
			if zx0 <= x < zx1 and zy0 <= y < zy1:
				cv2.circle(zb, (int(round((x - zx0) * ZOOM_ESC)), int(round((y - zy0) * ZOOM_ESC))), 3, (0, 0, 255), -1)
	zb = cv2.resize(zb, (TILE, TILE), interpolation=cv2.INTER_AREA)
	s = TILE / max(h, w)
	t = cv2.resize(big, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
	canvas = np.full((TILE + 22, 2 * TILE + 6, 3), 255, np.uint8)
	canvas[:t.shape[0], :t.shape[1]] = t
	canvas[:TILE, TILE + 6:] = zb
	L = d["L_med"] if d is not None else float("nan")
	cv2.putText(canvas, f"{pid} {p.scan_id} L{L:.0f} {legenda}", (4, TILE + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
	return canvas


def montagem(tiles, cols=2):
	rows = [np.hstack(tiles[i:i + cols] + [np.full_like(tiles[0], 255)] * (cols - len(tiles[i:i + cols]))) for i in range(0, len(tiles), cols)]
	return np.vstack(rows)


def escolher(pr, med):
	prof = pr.profile
	col = {pid: p for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None}

	def ok(pid):
		d = med.get(pid)
		return d is not None and not d["flags"]["manual_override"]

	def pick(lst, n):
		lst = sorted(lst)
		if len(lst) <= n:
			return lst
		return [lst[int(i)] for i in np.linspace(0, len(lst) - 1, n)]
	claras = [pid for pid, p in col.items() if ok(pid) and prof.zone_of(*p.celula) == "ceu" and med[pid]["L_med"] >= 85
			  and not med[pid]["flags"]["contacto"] and med[pid]["kind"] == "soltas"]
	escuras = [pid for pid, p in col.items() if ok(pid) and prof.zone_of(*p.celula) == "relva" and med[pid]["L_med"] < 45
			   and not med[pid]["flags"]["contacto"]]
	cont = [pid for pid in med if ok(pid) and med[pid]["flags"]["contacto"] and med[pid]["L_med"] >= 75]
	faixa = [pid for pid in med if ok(pid) and (med[pid]["flags"]["touches_strip"] or med[pid]["flags"]["touches_frame"])]
	leg = [pid for pid in med if ok(pid) and med[pid]["kind"] == "montado" and med[pid]["valid"].sum() > 200]
	return {"claras_ceu": pick(claras, 6), "escuras_relva": pick(escuras, 6), "contactos": pick(cont, 3),
			"faixa_bordo": pick(faixa, 2), "legado": pick(leg, 2)}


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("--delta", type=float, default=0.0)
	ap.add_argument("--pecas", default="")
	ap.add_argument("--nome", default="")
	ap.add_argument("--so-claras", action="store_true")
	a = ap.parse_args(argv)
	pr = Project.open(a.copia)
	med = _med()
	mod = json.load(open(os.path.join(C.OUT_DOCS, "modelo.json"), encoding="utf-8"))["modelo"]
	lados = LOO.Lados(pr, med, MOD.modelo_fn(mod), delta=a.delta, modo="encaixe", so_claras=a.so_claras)
	sel = {a.nome or "pecas": a.pecas.split(",")} if a.pecas else escolher(pr, med)
	out = os.path.join(C.OUT_DOCS, "figs")
	os.makedirs(out, exist_ok=True)
	cache = {}
	for cat, ids in sel.items():
		ts = [tile(pr, pid, med, lados, cache) for pid in ids]
		if not ts:
			continue
		fp = os.path.join(out, f"{cat}.jpg")
		cv2.imwrite(fp, montagem(ts), [cv2.IMWRITE_JPEG_QUALITY, 88])
		print(cat, ids, fp)


if __name__ == "__main__":
	sys.exit(main())
