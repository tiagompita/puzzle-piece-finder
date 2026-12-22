"""Ronda 2026-12-03 «juntas-desenho»: imagens de prova, desligado | ligado, à mesma escala (300 dpi, × ``--escala``).

Zonas: topo do céu (legado, filas 3–5, colunas 3–6), nuvens do «Encaixa» (filas 8–10, colunas 9–12), um bloco de relva
escura (a janela 4 × 4 das filas 41–47 com mais peças colocadas), as juntas k = 0/1/2 (a junta do céu entre soltas com o
preto desligado mais perto da mediana de cada k), uma peça com contorno manual, uma peça em contacto na folha e uma peça
com pose manual (a célula ± 1). Mais ``escuras.jpg``: ≥ 12 peças escuras colocadas (relva/vale) no recorte do scan com o
contorno do índice (magenta) e a face (ciano), para o C3(c).

uso (raiz do repo): python tools/diagnostico/juntas/face_prova.py <cópia> <dados.json> <render.json> <pasta> [--escala 0.75]
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from analise import grupo  # noqa: E402
from src.desenho import face as F  # noqa: E402
from src.desenho import overrides as OV  # noqa: E402
from src.desenho import render as R  # noqa: E402
from src.projeto.state import Project  # noqa: E402

DPI = 300.0


def compose(pr, reg, face, cache):
	w = float(pr.profile.cell_mm["w"])
	ppc = w * DPI / 25.4

	def ready(pid):
		k = (pid, face)
		if k not in cache:
			cache[k] = R.piece_ready(pr, pid, face=face)
		return cache[k]
	return R.compose_board(pr, ppc, region=reg, layers=("art", "pieces"), ready=ready)


def label(img, txt):
	out = img.copy()
	cv2.rectangle(out, (0, 0), (min(out.shape[1], 12 + 11 * len(txt)), 26), (0, 0, 0), -1)
	cv2.putText(out, txt, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
	return out


def pair(pr, reg, cache, escala, titulo):
	a = compose(pr, reg, False, cache)
	b = compose(pr, reg, True, cache)
	sep = np.full((a.shape[0], 8, 3), 255, np.uint8)
	img = np.hstack([label(a, f"{titulo} | desligado"), sep, label(b, f"{titulo} | ligado")])
	if escala != 1.0:
		img = cv2.resize(img, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
	return img


def around(pr, cell, r=1):
	l, c = cell
	return (max(1, l - r), max(1, c - r), min(pr.profile.rows, l + r), min(pr.profile.cols, c + r))


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("dados")
	ap.add_argument("render")
	ap.add_argument("pasta")
	ap.add_argument("--escala", type=float, default=0.75)
	a = ap.parse_args(argv)
	pr = Project.open(a.copia)
	os.makedirs(a.pasta, exist_ok=True)
	cache = {}
	placed = {pid: tuple(p.celula) for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula}
	escolhas = {}

	def save(name, img):
		fp = os.path.join(a.pasta, name)
		cv2.imwrite(fp, img, [cv2.IMWRITE_JPEG_QUALITY, 88])
		print(fp, img.shape)

	save("topo_ceu.jpg", pair(pr, (3, 3, 5, 6), cache, a.escala, "topo do ceu (legado)"))
	save("nuvens_encaixa.jpg", pair(pr, (8, 9, 10, 12), cache, a.escala, "nuvens do Encaixa"))
	best = None
	for l0 in range(41, 45):
		for c0 in range(1, 62):
			n = sum(1 for cel in placed.values() if l0 <= cel[0] < l0 + 4 and c0 <= cel[1] < c0 + 4)
			if best is None or n > best[0]:
				best = (n, l0, c0)
	_, l0, c0 = best
	escolhas["relva"] = [l0, c0, l0 + 3, c0 + 3]
	save("relva.jpg", pair(pr, (l0, c0, l0 + 3, c0 + 3), cache, a.escala, f"relva {l0},{c0}"))
	# juntas k = 0/1/2
	d = json.load(open(a.dados, encoding="utf-8"))
	S = {(s["a"], s["b"]): s for s in d["juntas"]}
	med = {}
	for m in json.load(open(a.render, encoding="utf-8"))["medidas"]:
		if m["variante"] == "gui":
			med[(m["a"], m["b"])] = m["preto"]
	rows = []
	for k in (0, 1, 2):
		ks = [x for x in med if x in S and all(c[0] <= 14 for c in S[x]["cells"]) and grupo(S[x]) == "soltas" and S[x]["k"] == k]
		if not ks:
			continue
		mm = float(np.median([med[x] for x in ks]))
		x = min(ks, key=lambda q: abs(med[q] - mm))
		escolhas[f"k{k}"] = {"junta": list(x), "celulas": S[x]["cells"], "preto_desligado": med[x]}
		(la, ca), (lb, cb) = S[x]["cells"]
		reg = (min(la, lb), min(ca, cb), max(la, lb), max(ca, cb))
		rows.append(pair(pr, reg, cache, a.escala, f"k={k}"))
	if rows:
		W = max(r.shape[1] for r in rows)
		rows = [np.pad(r, ((0, 6), (0, W - r.shape[1]), (0, 0)), constant_values=255) for r in rows]
		save("k012.jpg", np.vstack(rows))
	# peça com contorno manual / em contacto / pose manual (colocadas)
	ar = OV.latest_arestas(pr)
	man = [pid for pid in sorted(ar) if pid in placed]
	if man:
		escolhas["manual"] = man[0]
		save("contorno_manual.jpg", pair(pr, around(pr, placed[man[0]]), cache, a.escala, f"contorno manual {man[0]}"))
	cont = []
	for sid in sorted(pr.model.scans):
		sc = json.load(open(pr.p("scans", sid + ".json"), encoding="utf-8"))
		cont += [p["id"] for p in sc["pieces"] if (p.get("flags") or {}).get("contacto") and p["id"] in placed]
	if cont:
		escolhas["contacto"] = cont[0]
		save("contacto.jpg", pair(pr, around(pr, placed[cont[0]]), cache, a.escala, f"contacto {cont[0]}"))
	# fronteira (2026-12-03 «juntas-posicao»: a sangria cobre a silhueta): uma peça do céu com um lugar vazio a S e a O
	occ = set(placed.values())
	fr = [pid for pid, (l, c) in sorted(placed.items(), key=lambda t: t[1])
		  if l <= 14 and (l + 1, c) not in occ and (l, c - 1) not in occ and l + 1 <= 14 and c > 1]
	if fr:
		escolhas["fronteira"] = fr[0]
		save("fronteira.jpg", pair(pr, around(pr, placed[fr[0]]), cache, a.escala, f"fronteira {fr[0]}"))
	pm = [pid for pid in sorted(placed) if pr.piece(pid).pose_manual]
	if pm:
		escolhas["pose_manual"] = pm[0]
		save("pose_manual.jpg", pair(pr, around(pr, placed[pm[0]]), cache, a.escala, f"pose manual {pm[0]}"))
	# escuras (C3 c): ≥ 12 peças escuras colocadas na relva / vale, contorno do índice (magenta) e face (ciano)
	esc = []
	for pid, cel in sorted(placed.items(), key=lambda t: t[1]):
		if pr.profile.zone_of(*cel) not in ("relva", "vale") or pid in ar:
			continue
		e = F.piece_face(pr, pid)
		if e is not None and not e["light"] and e.get("poly") is not None:
			esc.append((pid, e))
	rng = np.random.default_rng(3)
	pick = [esc[i] for i in sorted(rng.choice(len(esc), size=min(16, len(esc)), replace=False))]
	escolhas["escuras"] = [p for p, _ in pick]
	tiles = []
	for pid, e in pick:
		rgba = pr.crop_rgba(pid)
		p = pr.piece(pid)
		sc = json.load(open(pr.p("scans", p.scan_id + ".json"), encoding="utf-8"))
		fp = sc["file"] if os.path.isabs(sc["file"]) else os.path.join(ROOT, sc["file"])
		img = cv2.imread(fp, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
		x0, y0, w, h = p.bbox
		crop = img[y0:y0 + h, x0:x0 + w].copy()
		s = 2
		crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
		c = (np.asarray(pr.contour_px(pid), float).reshape(-1, 2) - [x0, y0]) * s
		cv2.polylines(crop, [np.round(c * 4).astype(np.int32)], True, (255, 0, 255), 1, cv2.LINE_AA, shift=2)
		cv2.polylines(crop, [np.round(np.asarray(e["poly"], float) * s * 4).astype(np.int32)], True, (255, 255, 0), 1,
					  cv2.LINE_AA, shift=2)
		crop = label(crop, pid)
		tiles.append(crop)
	if tiles:
		T = max(max(t.shape[:2]) for t in tiles)
		tiles = [np.pad(t, ((0, T - t.shape[0]), (0, T - t.shape[1]), (0, 0)), constant_values=255) for t in tiles]
		rows = [np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]
		W = max(r.shape[1] for r in rows)
		rows = [np.pad(r, ((0, 0), (0, W - r.shape[1]), (0, 0)), constant_values=255) for r in rows]
		save("escuras.jpg", np.vstack(rows))
	with open(os.path.join(a.pasta, "escolhas.json"), "w", encoding="utf-8") as f:
		json.dump(escolhas, f, ensure_ascii=False, indent=1)
	print(json.dumps(escolhas, ensure_ascii=False))


if __name__ == "__main__":
	sys.exit(main())
