"""Espaços transparentes entre as peças da imagem de um grupo solto (ronda 2026-11-29b), antes e depois.

Corre sobre uma CÓPIA do projeto (as cópias passam por ``guarda.py``; este guião não escreve no projeto) e com o
``src`` de ``--repo`` (por omissão este checkout; um ``git worktree`` do código antigo dá o «antes»). Para cada junta
entre duas peças vizinhas de um grupo solto (``mesa.is_loose``), na rotação ``--rot`` (0 por omissão; ``cand`` = a do
1.º candidato guardado do grupo) e a ``--ppc`` px por célula:

* ``folga_cantos_mm``: média, nos 2 pares de cantos que deviam coincidir, da distância normal à junta entre os
  cantos da silhueta de A e de B depois da pose da imagem (positivo = afastados), como na ronda 2026-11-29;
  ``folga_cantos_max_mm`` = o maior |.| dos dois pares;
* ``junta_mm``: a folga da junta do tabuleiro (:func:`src.desenho.render.seam_gaps`, linha de corte estimada) com as mesmas
  poses, nas células locais do grupo;
* ``transparente_mm``: na imagem servida (``grupos.group_rgba``), a maior faixa transparente que atravessa a junta a
  12 % e 88 % do lado (perto dos dois cantos, janela de ±3 mm; o método da ronda 2026-11-29), com «transparente» =
  alfa < 128 (``transparente0_mm``: alfa = 0, o critério da ronda anterior); ``varrimento_mm`` = a maior faixa fechada
  (com peça dos dois lados) em todas as linhas de 8 % a 92 % do lado.

Poses: com ``grupos.group_placements`` (código novo) as dele; sem ela (código antigo) as que o ``group_rgba`` antigo
usava (``group_theta``, centro do corpo no centro da célula). ``--png-dir``: grava a imagem de ``--grupos`` (RGBA e
sobre magenta, para ver as faixas) com o sufixo ``--sufixo``.

Achado (2026-11-29b): a célula não é quadrada (18,5 × 17,9 mm); numa rotação «de lado» (as peças mais altas do que
largas, p. ex. G0072 e G0080 a 0°, cujos candidatos dizem 90°/270°) as juntas W|E abrem e as N|S sobrepõem-se, com
qualquer regra de pose: por isso medir também com ``--rot cand``. ``--rot inicial`` (2026-11-29c): a rotação que
``grupos.initial_position`` dá a um grupo nunca mostrado (a «deitada» de ``grupos.lying_rotation``, sem lugar provável).

Uso: ``python tools/diagnostico/gui/grupos_juntas.py <cópia do projeto> <saída.json> [--repo R] [--png-dir D
--grupos G0072,G0080 --sufixo antes]``."""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def _stats(xs):
	xs = [float(x) for x in xs if x is not None]
	if not xs:
		return None
	return {"n": len(xs), "mediana": round(float(np.median(xs)), 3), "p95": round(float(np.percentile(xs, 95)), 3),
			"max": round(float(np.max(xs)), 3), "media": round(float(np.mean(xs)), 3)}


def _run_len(line: np.ndarray, enclosed: bool) -> int:
	"""Longest run of True in ``line``; ``enclosed``: only runs with False on both sides."""
	best = cur = 0
	start = 0
	for i, v in enumerate(line):
		if v:
			if cur == 0:
				start = i
			cur += 1
		else:
			if cur and (not enclosed or start > 0):
				best = max(best, cur)
			cur = 0
	if cur and not enclosed:
		best = max(best, cur)
	return best


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("proj")
	ap.add_argument("out")
	ap.add_argument("--repo", default=ROOT)
	ap.add_argument("--ppc", type=float, default=240.0)
	ap.add_argument("--png-dir")
	ap.add_argument("--grupos", default="")
	ap.add_argument("--sufixo", default="")
	ap.add_argument("--rot", default="0", help="0 | 90 | 180 | 270 | cand (a rotação do 1.º candidato guardado, 0 sem) | "
					"inicial (a de grupos.initial_position para um grupo nunca mostrado, 2026-11-29c)")
	a = ap.parse_args()
	sys.path.insert(0, os.path.abspath(a.repo))
	import cv2
	from src.projeto.state import Project
	from src.encaixe import grupos as GR
	from src.projeto import mesa as ME
	from src.desenho import render
	from src.imagem.locate import body_center_mm

	pr = Project.open(a.proj)
	prof = pr.profile
	w_mm, h_mm = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	new = hasattr(GR, "group_placements")
	PPC = float(a.ppc)
	keep = {g for g in a.grupos.split(",") if g}
	shown = ME.effective_positions(pr) if a.rot == "inicial" else {}
	rows = []
	for gid in sorted(pr.sections):
		if not ME.is_loose(pr, gid):
			continue
		s = pr.sections[gid]
		if len(s.cells_local) < 2 and gid not in keep:
			continue
		if a.rot == "cand":
			rot = int((s.candidates or [{}])[0].get("rot") or 0)
		elif a.rot == "inicial":
			ip = GR.initial_position(pr, gid, None, {k: v for k, v in shown.items() if k != gid})
			rot = 0 if ip is None else int(ip["rot"])
		else:
			rot = int(a.rot)
		fr = GR.group_frame(prof, s, rot, PPC)
		r0, q0 = fr["origem_local"]
		m, ppm = fr["margem"], fr["ppm"]
		if new:
			pls = GR.group_placements(pr, gid, rot)
		else:
			pls = {}
			for pid, (dr, dc) in fr["celulas"].items():
				sh = pr.shape(pid)
				if sh is None:
					continue
				pls[pid] = {"cell": [dr - r0 + 1, dc - q0 + 1], "theta_deg": GR.group_theta(pr, pid, rot),
							"pivot_mm": [float(v) for v in body_center_mm(sh)], "dx_mm": 0.0, "dy_mm": 0.0}
		img = GR.group_rgba(pr, gid, rot, PPC)
		if a.png_dir and gid in keep:
			os.makedirs(a.png_dir, exist_ok=True)
			suf = f"_{a.sufixo}" if a.sufixo else ""
			cv2.imwrite(os.path.join(a.png_dir, f"{gid}{suf}.png"), img[..., [2, 1, 0, 3]])
			al = img[..., 3:4].astype(np.float32) / 255.0
			mag = np.array([255, 0, 255], np.float32)
			over = img[..., :3].astype(np.float32) * al + mag * (1 - al)
			cv2.imwrite(os.path.join(a.png_dir, f"{gid}{suf}_magenta.png"),
						np.clip(over + 0.5, 0, 255).astype(np.uint8)[..., ::-1])
		gaps = {(g["a"], g["b"]): g for g in render.seam_gaps(pr, pls)}
		bycell = {tuple(e["cell"]): pid for pid, e in pls.items() if pr.shape(pid) is not None and pr.shape(pid).ok}
		alpha = img[..., 3]
		for (l, c), pa in sorted(bycell.items()):
			for dl, dc, kind in ((0, 1, "W|E"), (1, 0, "N|S")):
				pb = bycell.get((l + dl, c + dc))
				if pb is None:
					continue
				ca = render._apply(render.placement_matrix(pls[pa], prof), pr.shape(pa).c[pr.shape(pa).corners])
				cb = render._apply(render.placement_matrix(pls[pb], prof), pr.shape(pb).c[pr.shape(pb).corners])
				ax, ay = (0, 1) if kind == "W|E" else (1, 0)          # normal axis, along axis
				a2 = ca[np.argsort(ca[:, ax])[-2:]]
				b2 = cb[np.argsort(cb[:, ax])[:2]]
				a2, b2 = a2[np.argsort(a2[:, ay])], b2[np.argsort(b2[:, ay])]
				dn = b2[:, ax] - a2[:, ax]
				# the seam in image px: local cell (l, c) spans [(m + c - 1) w, (m + c) w] x [(m + l - 1) h, (m + l) h]
				if kind == "W|E":
					xs, ylo, yhi = (m + c) * w_mm, (m + l - 1) * h_mm, (m + l) * h_mm
				else:
					xs, ylo, yhi = (m + l) * h_mm, (m + c - 1) * w_mm, (m + c) * w_mm
				half = int(round(3.0 * ppm))

				def line(t, thr):
					u = ylo + t * (yhi - ylo)
					j, i0 = int(round(u * ppm)), int(round(xs * ppm))
					seg = alpha[j, i0 - half:i0 + half] if kind == "W|E" else alpha[i0 - half:i0 + half, j]
					return seg < thr if thr > 0 else seg == 0
				tr = [_run_len(line(t, 128), False) / ppm for t in (0.12, 0.88)]
				tr0 = [_run_len(line(t, 0), False) / ppm for t in (0.12, 0.88)]
				n_px = int((yhi - ylo) * ppm)
				sweep = [_run_len(line(t, 128), True) / ppm for t in np.linspace(0.08, 0.92, max(2, int(0.84 * n_px)))]
				g = gaps.get((pa, pb)) or gaps.get((pb, pa))
				man = [p for p in (pa, pb) if (getattr(pr.piece(p), "flags", None) or {}).get("manual_override")]
				rows.append({"gid": gid, "rot": rot, "a": pa, "b": pb, "junta": kind,
							 "folga_cantos_mm": round(float(dn.mean()), 3), "folga_cantos_max_mm": round(float(np.abs(dn).max()), 3),
							 "junta_mm": None if g is None else round(float(g["gap_mm"]), 3),
							 "transparente_mm": [round(x, 3) for x in tr], "transparente0_mm": [round(x, 3) for x in tr0],
							 "varrimento_mm": round(float(max(sweep)), 3),
							 "linhas_com_faixa": round(float(np.mean([x > 0 for x in sweep])), 3), "manual": man})
	fx = [r["folga_cantos_mm"] for r in rows]
	tx = [max(r["transparente_mm"]) for r in rows]
	out = {"codigo": "novo" if new else "antigo", "repo": os.path.abspath(a.repo), "ppc": PPC, "rot": a.rot, "n_juntas": len(rows),
		   "transparente_mm": _stats(tx), "transparente0_mm": _stats([max(r["transparente0_mm"]) for r in rows]),
		   "varrimento_mm": _stats([r["varrimento_mm"] for r in rows]),
		   "linhas_com_faixa": _stats([r["linhas_com_faixa"] for r in rows]),
		   "folga_cantos_mm": _stats(fx), "folga_cantos_abs_max_mm": _stats([r["folga_cantos_max_mm"] for r in rows]),
		   "junta_abs_mm": _stats([abs(r["junta_mm"]) for r in rows if r["junta_mm"] is not None]),
		   "corr_folga_transp": (round(float(np.corrcoef(fx, [np.mean(r["transparente_mm"]) for r in rows])[0, 1]), 3)
								 if len(rows) > 2 else None),
		   "juntas": rows}
	with open(a.out, "w", encoding="utf-8") as fh:
		json.dump(out, fh, indent=1, ensure_ascii=False)
	print(json.dumps({k: v for k, v in out.items() if k != "juntas"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
	main()
