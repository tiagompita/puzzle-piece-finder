"""Ponto 1 da ronda 2026-12-03 «olhar mais longe»: figuras de 5 erros prospetivos.

Para cada caso (``log_n``, lugar X): (1) a arte das 3 × 3 células à volta de X; (2) as vizinhas colocadas NO ESTADO da
previsão (``estado.py``: prefixo do log) mais a top-1 P em X na rotação prevista; (3) o mesmo com a peça que ficou em X
(T, rotação final), ou, numa rejeição sem verdade, P no seu lugar final. Peças desenhadas pelo centro do contorno no
centro da célula (vista aproximada, não o registo do tabuleiro). Texto: regra, m, d1, margem, sinais e a causa
(``erros.json``).

uso: python -m tools.diagnostico.previsoes.figuras  → docs/diagnostico/previsoes/fig/*.png"""
import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from src.encaixe import fit
from src.imagem import locate
from src.desenho import render  # noqa: E402
from tools.diagnostico.previsoes import comum, estado  # noqa: E402

CASOS = [(3882, (14, 56)), (4013, (7, 38)), (4660, (9, 44)), (4645, (11, 22)), (4916, (14, 14))]
PPM = 6.0


def _paste(canvas, rgba, cx, cy):
	h, w = rgba.shape[:2]
	x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
	X0, Y0 = max(0, x0), max(0, y0)
	X1, Y1 = min(canvas.shape[1], x0 + w), min(canvas.shape[0], y0 + h)
	if X1 <= X0 or Y1 <= Y0:
		return
	sub = rgba[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0].astype(np.float32)
	a = sub[..., 3:4] / 255.0
	canvas[Y0:Y1, X0:X1] = (canvas[Y0:Y1, X0:X1] * (1 - a) + sub[..., :3] * a).astype(np.uint8)


def _piece(pr, pid, theta, size):
	sh = pr.shape(pid)
	piv = np.mean(np.asarray(sh.c, float), 0) if sh is not None else None
	return render.piece_rgba_for_display(pr, pid, theta_deg=theta, pivot_mm=piv, size=size, px_per_mm=PPM)


def mosaic(pr_state, pr_final, X, centre, cw, ch):
	"""3 x 3 cells around X: placed neighbours of the state at their pose + ``centre`` = (pid, theta) at X."""
	W, H = int(3 * cw * PPM), int(3 * ch * PPM)
	can = np.full((H, W, 3), 235, np.uint8)
	size = int(1.9 * max(cw, ch) * PPM)
	for dl in (-1, 0, 1):
		for dc in (-1, 0, 1):
			cell = (X[0] + dl, X[1] + dc)
			cx, cy = (dc + 1.5) * cw * PPM, (dl + 1.5) * ch * PPM
			if cell == X:
				continue
			if not pr_state.profile.in_grid(*cell):
				continue
			b = pr_state.board[cell]
			if b["estado"] != "colocada" or not b.get("peca_id"):
				continue
			th = fit.placed_theta(pr_state, b["peca_id"])
			rg = _piece(pr_final, b["peca_id"], th, size) if th is not None else None
			if rg is not None:
				_paste(can, rg, cx, cy)
	if centre is not None:
		pid, th = centre
		rg = _piece(pr_final, pid, th, size)
		if rg is not None:
			_paste(can, rg, 1.5 * cw * PPM, 1.5 * ch * PPM)
	cv2.rectangle(can, (int(cw * PPM), int(ch * PPM)), (int(2 * cw * PPM), int(2 * ch * PPM)), (220, 0, 0), 2)
	return can


def art_crop(art, prof, X, cw, ch):
	Hh, Ww = art.shape[:2]
	px, py = Ww / prof.cols, Hh / prof.rows
	x0, x1 = int((X[1] - 2) * px), int((X[1] + 1) * px)
	y0, y1 = int((X[0] - 2) * py), int((X[0] + 1) * py)
	pad = np.full((int(3 * py) + 2, int(3 * px) + 2, 3), 235, np.uint8)
	sx0, sy0 = max(0, x0), max(0, y0)
	sub = art[sy0:min(Hh, y1), sx0:min(Ww, x1)]
	pad[sy0 - y0:sy0 - y0 + sub.shape[0], sx0 - x0:sx0 - x0 + sub.shape[1]] = sub
	out = cv2.resize(pad, (int(3 * cw * PPM), int(3 * ch * PPM)), interpolation=cv2.INTER_AREA)
	cv2.rectangle(out, (int(cw * PPM), int(ch * PPM)), (int(2 * cw * PPM), int(2 * ch * PPM)), (220, 0, 0), 2)
	return out


def main():
	sys.stdout.reconfigure(encoding="utf-8")
	import matplotlib
	matplotlib.use("Agg")
	import matplotlib.pyplot as plt
	W = estado.Mundo()
	prof = W.pr.profile
	cw, ch = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	art = locate.load_art_rectified(prof, ROOT, fill=(235, 235, 235))
	with open(os.path.join(comum.OUT, "erros.json"), encoding="utf-8") as f:
		E = {(e["log_n"], tuple(e["cell"])): e for e in json.load(f)["erros"]}
	tl_final = {cell: v for cell, v in __import__("src.encaixe.previsoes", fromlist=["x"]).timeline(W.pr)["final"].items()}
	outd = os.path.join(comum.OUT, "fig")
	os.makedirs(outd, exist_ok=True)
	for n, sp in W.estados([c[0] for c in CASOS]):
		for (cn, X) in CASOS:
			if cn != n:
				continue
			e = E[(n, X)]
			h = W.states[n]["buracos"][X]
			P, thP = h["top"][0]["id"], h["top"][0]["theta"]
			fig, ax = plt.subplots(1, 3, figsize=(13, 5))
			ax[0].imshow(art_crop(art, prof, X, cw, ch))
			ax[0].set_title(f"arte à volta de {X}")
			ax[1].imshow(mosaic(sp, W.pr, X, (P, thP), cw, ch))
			ax[1].set_title(f"previsto: {P} (rot {thP:.0f}°)")
			T = e.get("T")
			if T:
				fin = tl_final.get(X) or {}
				ax[2].imshow(mosaic(sp, W.pr, X, (T, fin.get("theta")), cw, ch))
				ax[2].set_title(f"ficou: {T}" + (f" (rot {fin['theta']:.0f}°)" if fin.get("theta") is not None else ""))
			else:
				y = e.get("P_lugar_final")
				if y:
					yt = tuple(y)
					ax[2].imshow(mosaic(W.pr, W.pr, yt, None, cw, ch))
					ax[2].set_title(f"{P} acabou em {yt} (fim do log)")
			for a in ax:
				a.axis("off")
			pc = e.get("pct", {})
			fmt = lambda k: f"{pc[k]:.2f}" if k in pc else "—"  # noqa: E731
			fig.suptitle(f"log_n {n} · {e['t'][11:16]} · {X} · {e['regra'] or 'sem regra'} · m {e['m']} · d1 {e['d1']:.2f} · "
						 f"margem {e['margem']:.2f} · origem {e['origem']} · causa {e['causa']}\n"
						 f"ordem percentual (baixa = desconfia): margem {fmt('margem')} · ΔL {fmt('dL')} · C {fmt('C')} · "
						 f"ΔL2 {fmt('dL2')} · combinação {fmt('comb')} · T em X: posição {e.get('T_rank')}, custo "
						 f"{'∞' if e.get('J_T') is None else format(e['J_T'], '.2f')}", fontsize=9)
			fp = os.path.join(outd, f"erro_{n}_{X[0]}_{X[1]}.png")
			fig.tight_layout()
			fig.savefig(fp, dpi=90)
			plt.close(fig)
			print(fp)


if __name__ == "__main__":
	main()
