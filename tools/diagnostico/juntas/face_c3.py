"""Ronda 2026-12-03 «juntas-desenho»: critério C3 («não come a face») e contagens claras/prudentes.

(a) peças com aresta pintada em vigor: a face automática (calculada a partir do índice como se não fossem manuais,
    ``auto_poly`` de :func:`src.desenho.face.compute_sheet`) contra a aresta; «entrada na face» de um ponto da fronteira da face
    automática = distância à fronteira da aresta quando o ponto está DENTRO da aresta, 0 fora. p95 de todos os pontos
    ≤ 0,15 mm e máximo por peça ≤ 0,30 mm.
(b) peças claras colocadas no céu (filas 1–14), sem aresta: na faixa retirada (alfa do recorte ∧ ¬ face), fração de
    píxeis «de face» (ΔE76 ≤ 10 à mediana Lab dos píxeis da face a ≥ 2 mm da fronteira da face, e L* ≥ L*ref − 8).
    Mediana das peças ≤ 3 %, p95 ≤ 10 %.
(c) números de ``FACE_W_PRUD`` contra o p10 das claras (``face_calibracao.json``) e a lista das peças escuras para a
    prova visual (``face_prova.py``).

uso (raiz do repo): python tools/diagnostico/juntas/face_c3.py <cópia> <saída.json>
"""
import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from src.desenho import face as F  # noqa: E402
from src.desenho import overrides as OV  # noqa: E402
from src.desenho import render as R  # noqa: E402
from src.projeto.state import Project  # noqa: E402


def densify(poly, step):
	p = np.asarray(poly, float).reshape(-1, 2)
	q = np.roll(p, -1, 0)
	out = []
	for a, b in zip(p, q):
		n = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
		t = np.arange(n)[:, None] / n
		out.append(a + (b - a) * t)
	return np.vstack(out)


def entrada(auto_poly_px, aresta_px, mmpp):
	"""Por ponto da fronteira de ``auto_poly_px`` (px), a distância (mm) à fronteira da aresta quando está dentro dela."""
	pts = densify(auto_poly_px, 0.02 / mmpp)
	cnt = np.asarray(aresta_px, np.float32).reshape(-1, 1, 2)
	d = np.array([cv2.pointPolygonTest(cnt, (float(x), float(y)), True) for x, y in pts])
	return np.clip(d, 0, None) * mmpp


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	ar = OV.latest_arestas(pr)
	# (a)
	ent_all, por_peca = [], {}
	for pid in sorted(ar):
		if pid not in pr.pieces:
			continue
		p = pr.piece(pid)
		faces = F.compute_sheet(pr, p.scan_id)
		e = faces.get(pid)
		if e is None or e.get("auto_poly") is None:
			por_peca[pid] = {"erro": "sem face automática"}
			continue
		mmpp = R._scan_mmpp(pr, p.scan_id)
		origin = np.asarray(p.bbox[:2], float)
		v = entrada(np.asarray(e["auto_poly"], float) + origin, OV.aresta_px(pr, pid), mmpp)
		ent_all.append(v)
		por_peca[pid] = {"max_mm": round(float(v.max()), 3), "p95_mm": round(float(np.percentile(v, 95)), 3),
						 "estado": p.estado, "clara": bool(e["light"]), "L": round(e["L"], 1)}
	allv = np.concatenate(ent_all) if ent_all else np.zeros(0)
	maxes = [d["max_mm"] for d in por_peca.values() if "max_mm" in d]
	c3a = {"n_pecas": len(maxes), "n_pontos": int(len(allv)), "p95_mm": round(float(np.percentile(allv, 95)), 3) if len(allv) else None,
		   "max_por_peca_max_mm": max(maxes) if maxes else None, "por_peca": por_peca}
	c3a["ok"] = bool(c3a["p95_mm"] is not None and c3a["p95_mm"] <= 0.15 and c3a["max_por_peca_max_mm"] <= 0.30)
	# (b)
	fr = {}
	for pid, p in pr.pieces.items():
		if p.estado != "colocada" or p.celula is None or p.celula[0] > 14 or pid in ar:
			continue
		e = F.piece_face(pr, pid)
		if e is None or not e["light"]:
			continue
		rgba = pr.crop_rgba(pid)
		m = F.face_mask(e, rgba.shape[:2])
		if rgba is None or m is None:
			continue
		al = rgba[..., 3] > 0
		band = al & ~m
		if band.sum() == 0:
			fr[pid] = 0.0
			continue
		mmpp = R._scan_mmpp(pr, p.scan_id)
		lab = cv2.cvtColor(rgba[..., :3].astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)
		fa = (m & al).astype(np.uint8)
		dep = cv2.distanceTransform(fa, cv2.DIST_L2, 5) * mmpp
		deep = dep >= 2.0
		if deep.sum() < 50:
			continue
		ref = np.median(lab[deep], 0)
		de = np.linalg.norm(lab - ref, axis=-1)
		facel = (de <= 10.0) & (lab[..., 0] >= ref[0] - 8.0)
		fr[pid] = float((facel & band).sum() / band.sum())
	v = np.array(list(fr.values()))
	c3b = {"n_pecas": int(len(v)), "mediana": round(float(np.median(v)), 4), "p95": round(float(np.percentile(v, 95)), 4),
		   "piores": sorted(fr.items(), key=lambda t: -t[1])[:10]}
	c3b["ok"] = bool(c3b["mediana"] <= 0.03 and c3b["p95"] <= 0.10)
	# (c)
	cal = json.load(open(os.path.join(ROOT, "docs", "diagnostico", "juntas", "face_calibracao.json"), encoding="utf-8"))
	p10 = cal["p10"]
	c3c = {"w_prud": list(F.FACE_W_PRUD), "p10_claras": p10,
		   "w_le_p10_menos_margem": [bool(w <= p - F.FACE_MARGEM_MM + 1e-9) for w, p in zip(F.FACE_W_PRUD, p10)],
		   "sectores_com_p10_abaixo_da_margem": [i for i, p in enumerate(p10) if p < F.FACE_MARGEM_MM]}
	out = {"C3a": c3a, "C3b": c3b, "C3c": c3c}
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({"C3a": {k: v for k, v in c3a.items() if k != "por_peca"}, "C3b": c3b, "C3c": c3c}, indent=1,
					 ensure_ascii=False))


if __name__ == "__main__":
	sys.exit(main())
