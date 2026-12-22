"""Prova visual da pose por peça dos grupos propostos (F4b, ronda 2026-12-01): a imagem de cada proposta e as juntas.

Corre sobre uma CÓPIA do projeto (só leitura; a cópia passa por ``tools/diagnostico/gui/guarda.py``). Para cada
proposta de ``grupos_propostos.json`` desenha o grupo como «Tenho assim» o registaria (:func:`src.encaixe.propostas.secao_hipotetica`,
:func:`src.encaixe.grupos.group_rgba` com a pose de cada peça tirada de ``rot_local``, :func:`src.desenho.render.section_theta`) e mede
cada junta entre peças vizinhas como ``tools/diagnostico/gui/grupos_juntas.py``:

* ``folga_cantos_mm``: média, nos 2 pares de cantos que deviam coincidir, da distância normal à junta entre os cantos
  de A e de B depois da pose (positivo = afastados); ``folga_cantos_max_mm`` = o maior |.|;
* ``junta_mm``: a folga da junta do tabuleiro (:func:`src.desenho.render.seam_gaps`) com as mesmas poses.

Uma rotação errada de uma peça (um quarto de volta) dá folgas da ordem de metade de uma célula (≈ 9 mm) e uma silhueta
que não fecha; por isso o critério (fixado antes de medir): todas as juntas com ``|folga_cantos_max_mm|`` ≤ 1,5 mm.

Escreve ``<saida>/propostas_juntas.json`` e ``<saida>/folha.png`` (folha de contacto: cada proposta sobre branco, com
o id e saco · nº de cada peça). Uso: ``python tools/diagnostico/grupos_soltos/propostas_juntas.py <cópia> <saida>``."""
import argparse
import json
import os
import sys

import numpy as np

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, REPO)
LIMITE_MM = 1.5


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("proj")
	ap.add_argument("saida")
	ap.add_argument("--ppc", type=float, default=96.0)
	a = ap.parse_args(argv)
	import cv2
	from src.encaixe import grupos as GR
	from src.encaixe import propostas as PR
	from src.desenho import render
	from src.projeto.state import Project

	pr = Project.open(a.proj)
	prof = pr.profile
	props = PR.ler(pr)
	os.makedirs(a.saida, exist_ok=True)
	rows, tiles = [], []
	for prop in props["propostas"]:
		sec = PR.secao_hipotetica(prop)
		pls = GR.group_placements(pr, prop["id"], 0, section=sec)
		gaps = {(g["a"], g["b"]): g for g in render.seam_gaps(pr, pls)}
		bycell = {tuple(e["cell"]): pid for pid, e in pls.items()}
		for (l, c), pa in sorted(bycell.items()):
			for dl, dc, kind in ((0, 1, "W|E"), (1, 0, "N|S")):
				pb = bycell.get((l + dl, c + dc))
				if pb is None:
					continue
				ca = render._apply(render.placement_matrix(pls[pa], prof), pr.shape(pa).c[pr.shape(pa).corners])
				cb = render._apply(render.placement_matrix(pls[pb], prof), pr.shape(pb).c[pr.shape(pb).corners])
				ax, ay = (0, 1) if kind == "W|E" else (1, 0)
				a2 = ca[np.argsort(ca[:, ax])[-2:]]
				b2 = cb[np.argsort(cb[:, ax])[:2]]
				a2, b2 = a2[np.argsort(a2[:, ay])], b2[np.argsort(b2[:, ay])]
				dn = b2[:, ax] - a2[:, ax]
				g = gaps.get((pa, pb)) or gaps.get((pb, pa))
				rows.append({"proposta": prop["id"], "a": pa, "b": pb, "junta": kind,
							 "folga_cantos_mm": round(float(dn.mean()), 3), "folga_cantos_max_mm": round(float(np.abs(dn).max()), 3),
							 "junta_mm": None if g is None else round(float(g["gap_mm"]), 3)})
		img = GR.group_rgba(pr, prop["id"], 0, a.ppc, section=sec)
		al = img[..., 3:4].astype(np.float32) / 255.0
		over = (img[..., :3].astype(np.float32) * al + 255 * (1 - al)).astype(np.uint8)[..., ::-1].copy()
		fr = GR.group_frame(prof, sec, 0, a.ppc)
		r0, q0 = fr["origem_local"]
		ppm, m = fr["ppm"], fr["margem"]
		for pc in prop["pecas"]:
			dr, dc = fr["celulas"][pc["peca"]]
			x = int(((dc - q0) + m + 0.08) * float(prof.cell_mm["w"]) * ppm)
			y = int(((dr - r0) + m + 0.55) * float(prof.cell_mm["h"]) * ppm)
			cv2.putText(over, f"{pc['saco']}.{pc['n_no_saco']}", (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3)
			cv2.putText(over, f"{pc['saco']}.{pc['n_no_saco']}", (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
		cv2.putText(over, prop["id"], (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 200), 2)
		tiles.append(over)
	W = max(t.shape[1] for t in tiles)
	cols = 4
	lines = []
	for i in range(0, len(tiles), cols):
		row = tiles[i:i + cols]
		H = max(t.shape[0] for t in row)
		canvas = np.full((H + 8, (W + 8) * cols, 3), 235, np.uint8)
		for j, t in enumerate(row):
			canvas[4:4 + t.shape[0], 4 + j * (W + 8):4 + j * (W + 8) + t.shape[1]] = t
		lines.append(canvas)
	sheet = np.vstack(lines)
	cv2.imwrite(os.path.join(a.saida, "folha.png"), sheet)
	fx = [abs(r["folga_cantos_max_mm"]) for r in rows]
	out = {"n_propostas": len(props["propostas"]), "n_juntas": len(rows), "limite_mm": LIMITE_MM,
		   "folga_cantos_abs_max_mm": {"mediana": round(float(np.median(fx)), 3), "p95": round(float(np.percentile(fx, 95)), 3),
									   "max": round(float(max(fx)), 3)},
		   "junta_abs_mm": {"mediana": round(float(np.median([abs(r["junta_mm"]) for r in rows if r["junta_mm"] is not None])), 3),
							"max": round(float(max(abs(r["junta_mm"]) for r in rows if r["junta_mm"] is not None)), 3)},
		   "acima_do_limite": [r for r in rows if abs(r["folga_cantos_max_mm"]) > LIMITE_MM], "juntas": rows}
	with open(os.path.join(a.saida, "propostas_juntas.json"), "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({k: v for k, v in out.items() if k != "juntas"}, ensure_ascii=False, indent=1))
	return 0 if not out["acima_do_limite"] else 1


if __name__ == "__main__":
	sys.exit(main())
