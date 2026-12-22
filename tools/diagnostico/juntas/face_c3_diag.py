"""Ronda 2026-12-03 «juntas-posicao»: diagnóstico do C3(a) DEPOIS de falhar (não decide nada; as 37 arestas são «vistas»).

Por ponto da fronteira da face automática das peças com aresta pintada: a entrada na aresta (como ``face_c3.entrada``), o
nível de largura do ponto do índice mais perto (1 medido, 2 sector, 3 prudente), se está num encaixe, peça clara/escura.
Também a distância da aresta pintada ao índice nos pontos (quanto o Tiago tirou), para comparar com a largura usada.

uso (raiz do repo): python tools/diagnostico/juntas/face_c3_diag.py <cópia> <saída.json>
"""
import json
import sys

import cv2
import numpy as np

sys.path.insert(0, ".")
from face_c3 import densify, entrada  # noqa: E402
from src.desenho import face as F  # noqa: E402
from src.desenho import overrides as OV  # noqa: E402
from src.desenho import render as R  # noqa: E402
from src.projeto.state import Project  # noqa: E402


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	ar = OV.latest_arestas(pr)
	rows = []
	por_sheet = {}
	for pid in sorted(ar):
		if pid not in pr.pieces:
			continue
		p = pr.piece(pid)
		if p.scan_id not in por_sheet:
			por_sheet[p.scan_id] = F.compute_sheet(pr, p.scan_id, with_measure=True)
		e = por_sheet[p.scan_id].get(pid)
		if e is None or e.get("auto_poly") is None:
			continue
		mmpp = R._scan_mmpp(pr, p.scan_id)
		origin = np.asarray(p.bbox[:2], float)
		auto = np.asarray(e["auto_poly"], float) + origin
		pts = densify(auto, 0.02 / mmpp)
		v = entrada(auto, OV.aresta_px(pr, pid), mmpp)
		m = e["measure"]
		c = np.asarray(m["c_px"], float)
		near = np.array([int(np.argmin(np.sum((c - q) ** 2, 1))) for q in pts[:: max(1, len(pts) // 4000)]])
		vv = v[:: max(1, len(pts) // 4000)]
		# quanto a aresta pintada fica para dentro do índice, nesse ponto do índice (mm, ao longo da normal)
		edge = np.asarray(OV.aresta_px(pr, pid), float).reshape(-1, 2) * mmpp
		rec = F.recess_on_ray(edge, c[near] * mmpp, m["phi"][near, None] * 0 + np.stack(
			[np.cos(np.radians(m["phi"][near])), np.sin(np.radians(m["phi"][near]))], 1))
		rows.append({"pid": pid, "clara": bool(e["light"]), "ent": vv.tolist(), "nivel": m["level"][near].tolist(),
					 "enc": m["enc"][near].astype(int).tolist(), "w": m["w_point"][near].tolist(),
					 "aresta_rec": np.nan_to_num(rec, nan=-1).tolist(), "valid": m["valid"][near].astype(int).tolist(),
					 "off": np.nan_to_num(m["off"][near], nan=-1).tolist()})
	ent = np.concatenate([r["ent"] for r in rows])
	niv = np.concatenate([r["nivel"] for r in rows])
	enc = np.concatenate([r["enc"] for r in rows]).astype(bool)
	cl = np.concatenate([[r["clara"]] * len(r["ent"]) for r in rows]).astype(bool)
	w = np.concatenate([r["w"] for r in rows])
	rec = np.concatenate([r["aresta_rec"] for r in rows])
	out = {"n": int(len(ent))}
	for name, sel in (("todos", np.ones(len(ent), bool)), ("claras", cl), ("escuras", ~cl), ("encaixe", enc),
					  ("reto", ~enc), ("nivel1", niv == 1), ("nivel2", niv == 2), ("nivel3", niv == 3)):
		if sel.any():
			out[name] = {"n": int(sel.sum()), "p95": round(float(np.percentile(ent[sel], 95)), 3),
						 "frac_015": round(float(np.mean(ent[sel] > 0.15)), 3)}
	ok = (rec >= 0) & (w > 0)
	out["largura_usada_menos_aresta"] = {"n": int(ok.sum()), "mediana": round(float(np.median(w[ok] - rec[ok])), 3),
										 "p90": round(float(np.percentile(w[ok] - rec[ok], 90)), 3)}
	okv = ok & (np.concatenate([r["valid"] for r in rows]) > 0)
	off = np.concatenate([r["off"] for r in rows])
	if okv.any():
		out["medido_menos_aresta"] = {"n": int(okv.sum()), "mediana": round(float(np.median(off[okv] - rec[okv])), 3),
									  "p90": round(float(np.percentile(off[okv] - rec[okv], 90)), 3)}
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
	sys.exit(main())
