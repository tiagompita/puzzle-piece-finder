"""Ronda 2026-12-01 «rotação e recorte» (``privado/prompts/2026-12-01-rotacao-recorte.md``), ponto 2: P0955 em (9,58).

Hipótese do Tiago: os lados de P0955 que, rodada 180°, ficam encostados a P1135 (8,58) são fisicamente diferentes dos do
lado oposto, mas no contorno digital parecem iguais. Só leitura numa cópia.

1. Custo do molde de (9,58) só com P1135 (m = 1), nas 4 rotações de P0955: rms do perfil (mm), dE da tira, penalidade de
   corda, custo; com os lados erodidos do ranking e com os lados crus de ``shape.analyse``.
2. Perfis dos 4 lados de P0955 e do lado S de P1135, em mm, no referencial do buraco; diferença entre os lados opostos
   (N contra S e E contra W de P0955 na pose certa) contra a repetibilidade (re-scan 0,27 mm).
3. Imagens: recorte de P0955 e de P1135 com o contorno, perfis sobrepostos.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201r_p0955.py <cópia> <pasta de saída>
"""
import json
import os
import sys

import cv2
import numpy as np

from src.encaixe import fit
from src.leitura import shape as S
from src.projeto.state import Project

X, V = "P0955", "P1135"


def prof_mm(side):
	"""Perfil do lado em mm (x ao longo da corda, y para fora)."""
	p = np.asarray(side.profile, float) * float(side.chord_mm)
	return p


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, out = argv[0], argv[1]
	os.makedirs(out, exist_ok=True)
	pr = Project.open(copia)
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache)["sigma"]
	cell = tuple(pr.piece(X).celula)
	q = fit.hole_queries(pr, cells=[cell], exclude_piece=X, cache=cache, dcache=dcache)[0]
	hs = [h for h in q.sides if h.piece_id == V][0]
	h1 = fit.HoleQuery(cell=q.cell, sides=[hs], zone=q.zone, f_required=q.f_required)
	items = fit.pool_items(pr, pieces=[X], cache=cache)
	pa = fit.pool_arrays(items)
	per = fit.side_costs(hs, pa, calib)
	x = (sigma * fit.DIR_IDX[hs.direction]) % 4
	th_now = fit.placed_theta(pr, X)
	rows = []
	for r in range(4):
		j = (x + r) % 4
		th = fit.theta_for(h1, items[0], r, sigma)
		rows.append({"rot": r, "lado_X": j, "tipo": pa.kind[0, j], "theta": th,
					 "certa": th is not None and abs((th - th_now + 180) % 360 - 180) < 45,
					 "rms_mm": float(per["rms"][0, j]), "dL_mm": float(per["dl"][0, j]), "dE": float(per["dE"][0, j]),
					 "pen": float(per["pen"][0, j]), "custo": float(per["cost"][0, j])})
	# lados crus (sem erosão)
	shX, shV = pr.shape(X), pr.shape(V)
	jV = [k for k in range(4) if hs.side is not None][0]
	# lado de P1135 virado para o buraco: o do HoleSide (erodido); o cru homólogo = o de menor distância de corda/perfil
	cand = [k for k in range(4) if shV.sides[k].kind == hs.side.kind]
	jV = min(cand, key=lambda k: abs(shV.sides[k].chord_mm - hs.side.chord_mm) + float(np.abs(np.asarray(shV.sides[k].profile) - np.asarray(hs.side.profile)).mean()))
	for rw in rows:
		sx = shX.sides[rw["lado_X"]]
		rms, dl = S.side_complement(shV.sides[jV], sx)
		rw["rms_cru_mm"], rw["dL_cru_mm"] = float(rms), float(dl)
	# diferença entre lados opostos de P0955 (mesmo tipo): perfil direto (a rotação de 180° leva o lado j ao j+2 com a mesma
	# convenção ccw), RMS em mm na corda média
	opp = {}
	for a in range(2):
		sa, sb = shX.sides[a], shX.sides[a + 2]
		d = float(np.sqrt(np.mean(np.sum((np.asarray(sa.profile) - np.asarray(sb.profile)) ** 2, -1))) * (sa.chord_mm + sb.chord_mm) / 2)
		pa_, pb_ = prof_mm(sa), prof_mm(sb)
		opp[f"{a}-{a + 2}"] = {"tipos": sa.kind + sb.kind, "cordas": [round(sa.chord_mm, 3), round(sb.chord_mm, 3)],
							   "rms_perfil_mm": round(d, 3), "max_mm": round(float(np.max(np.linalg.norm(pa_ - pb_, axis=1))), 3),
							   "altura_mm": [round(float(pa_[:, 1].max() if sa.kind == "T" else -pa_[:, 1].min()), 3),
											 round(float(pb_[:, 1].max() if sb.kind == "T" else -pb_[:, 1].min()), 3)]}
	res = {"cell": cell, "theta_colocado": th_now, "sigma": sigma, "lado_V": jV, "lado_V_tipo": shV.sides[jV].kind,
		   "lado_V_corda": shV.sides[jV].chord_mm, "rotacoes": rows, "opostos_X": opp,
		   "classe_X": shX.cls, "cordas_X": [round(s.chord_mm, 3) for s in shX.sides], "tipos_X": "".join(s.kind for s in shX.sides),
		   "classe_V": shV.cls, "flags_X": pr.piece(X).flags if hasattr(pr.piece(X), "flags") else None,
		   "flags_V": pr.piece(V).flags if hasattr(pr.piece(V), "flags") else None}
	# figura dos perfis: lado de V negado/invertido (o que X tem de ter) e os dois lados candidatos de X
	W, H, sc = 760, 300, 32.0
	img = np.full((H, W, 3), 255, np.uint8)
	ref = S._neg_inv(np.asarray(shV.sides[jV].profile))
	cols = {True: (0, 150, 0), False: (0, 0, 220)}

	def draw(prof, chord, col, th=2):
		p = np.asarray(prof) * chord
		pts = np.stack([60 + p[:, 0] * sc, H * 0.8 - p[:, 1] * sc], 1).astype(np.int32)
		cv2.polylines(img, [pts], False, col, th, cv2.LINE_AA)

	draw(ref, shV.sides[jV].chord_mm, (0, 0, 0), 3)
	for rw in rows:
		if np.isfinite(rw["custo"]):
			draw(shX.sides[rw["lado_X"]].profile, shX.sides[rw["lado_X"]].chord_mm, cols[rw["certa"]])
	cv2.putText(img, "preto: o que P1135 pede; verde: lado de P0955 na rotacao certa; vermelho: na errada", (10, 20),
				cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
	for k in range(0, 21, 5):
		xx = int(60 + k * sc)
		cv2.line(img, (xx, H - 20), (xx, H - 14), (0, 0, 0), 1)
		cv2.putText(img, f"{k} mm", (xx - 10, H - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1)
	cv2.imwrite(os.path.join(out, "p0955_perfis.png"), img)
	with open(os.path.join(out, "p0955.json"), "w", encoding="utf-8") as f:
		json.dump(res, f, ensure_ascii=False, indent=1, default=str)
	print(json.dumps(res, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
	sys.exit(main())
