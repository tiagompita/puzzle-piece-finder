"""Ronda 2026-11-28: páginas de imagens para o Tiago identificar peças (só leitura, numa cópia).

Dois modos, ambos sobre o ``rank.pkl`` de ``r1128_rank.py``:

* ``montanha L C R``: as células vazias a <= R (Chebyshev) de (L, C), cada uma com a arte da célula e das vizinhas,
  as vizinhas montadas, as 3 melhores candidatas em grande e as 7 seguintes em pequeno, e o motivo de nenhuma chegar a
  sugestão.
* ``pi N SEMENTE``: N buracos do céu com 1 vizinha, sorteados com SEMENTE estratificando pela margem, cada um com as 3
  candidatas (para o Tiago ver na mesa se alguma encaixa e assim medir pi).

Cada candidata é desenhada na pose prevista no tabuleiro (``theta_deg`` do ranking), com saco e nº (os da GUI).

uso (raiz do repo, PYTHONPATH=.):
  python tools/diagnostico/ceu/r1128_pagina.py <cópia> <rank.pkl> <pasta de saída> montanha 15 59 2
  python tools/diagnostico/ceu/r1128_pagina.py <cópia> <rank.pkl> <pasta de saída> pi 15 1128
"""
import html
import json
import os
import pickle
import random
import sys

import cv2
import numpy as np

from src.encaixe import fit
from src.desenho import render
from src.imagem.locate import load_art_rectified
from src.projeto.state import Project

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DIRS = {"N": (-1, 0), "S": (1, 0), "W": (0, -1), "E": (0, 1)}


class Ctx:
	def __init__(self, proj, rank):
		self.pr = Project.open(proj)
		self.R = pickle.load(open(rank, "rb"))
		self.H = {tuple(h["cell"]): h for h in self.R["holes"] if "cell" in h}
		self.art = load_art_rectified(self.pr.profile, REPO, fill=(255, 255, 255))
		rows, cols = self.pr.profile.rows, self.pr.profile.cols
		self.cw, self.ch = self.art.shape[1] / cols, self.art.shape[0] / rows
		self.alta = {tuple(a["hole"]["cell"]) for a in self.R["alta"]}

	def art_crop(self, cell, rad=1, px=56):
		l, c = cell
		x0, y0 = (c - 1 - rad) * self.cw, (l - 1 - rad) * self.ch
		x1, y1 = (c + rad) * self.cw, (l + rad) * self.ch
		H, W = self.art.shape[:2]
		xa, ya, xb, yb = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
		im = np.full((int(y1 - y0) + 1, int(x1 - x0) + 1, 3), 255, np.uint8)
		im[ya - int(y0):ya - int(y0) + (yb - ya), xa - int(x0):xa - int(x0) + (xb - xa)] = self.art[ya:yb, xa:xb]
		k = (2 * rad + 1) * px / im.shape[1]
		im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
		# células já com peça: escurecidas; a célula do buraco: contorno vermelho
		for dl in range(-rad, rad + 1):
			for dc in range(-rad, rad + 1):
				q = (l + dl, c + dc)
				xa_, ya_ = int((dc + rad) * px), int((dl + rad) * px * self.ch / self.cw)
				xb_, yb_ = int((dc + rad + 1) * px), int((dl + rad + 1) * px * self.ch / self.cw)
				if not self.pr.profile.in_grid(*q):
					continue
				if self.pr.board[q]["estado"] == "colocada" and q != tuple(cell):
					cv2.rectangle(im, (xa_, ya_), (xb_ - 1, yb_ - 1), (40, 160, 40), 1)
				if q == tuple(cell):
					cv2.rectangle(im, (xa_, ya_), (xb_ - 1, yb_ - 1), (220, 30, 30), 2)
		return im

	def piece(self, pid, theta=None, size=150):
		try:
			rgba = render.piece_rgba_for_display(self.pr, pid, theta_deg=theta, size=size, px_per_mm=size / 32.0)
		except Exception:   # noqa: BLE001 - uma imagem em falta não pára a página
			rgba = None
		if rgba is None:
			return np.full((size, size, 3), 200, np.uint8)
		a = rgba[..., 3:4].astype(np.float32) / 255.0
		bg = np.full(rgba.shape[:2] + (3,), 235, np.float32)
		return (rgba[..., :3] * a + bg * (1 - a)).astype(np.uint8)

	def label(self, pid):
		p = self.pr.piece(pid)
		if p.lote is not None:
			return f"saco {p.lote} · nº {p.n_no_lote}"
		return f"legado {p.scan_id} · nº {p.n_no_lote}"

	def motivo(self, h):
		cal = self.R["calib"]
		t_abs, mmin = cal.get("t_abs"), cal.get("margin_min")
		out = []
		if h.get("d1") is None:
			return ["nenhuma peça passa os filtros de forma"]
		if t_abs is not None and h["d1"] > t_abs:
			out.append(f"a melhor encaixa mal (custo {h['d1']:.2f} acima do limite {t_abs:.2f})")
		if h.get("margin") is not None and h["margin"] < mmin:
			out.append(f"a 1.ª não se destaca da 2.ª (margem {h['margin']:.2f} < {mmin})")
		if h["m"] == 1:
			out.append("só 1 vizinha montada: a regra nunca dá «alta»")
		elif h["confidence"] == "media":
			out.append("2+ vizinhas mas margem baixa: fica «média» (só na página Buracos da interface antiga)")
		asg = self.R["assigned"].get(tuple(h["cell"]))
		if h["candidates"] and asg and asg != h["candidates"][0]["id"]:
			out.append(f"a afetação conjunta dá {asg} a esta célula (a 1.ª vai para outra)")
		if h["confidence"] == "alta" and tuple(h["cell"]) in self.alta:
			out.append("É sugestão «alta» na «Vai buscar»")
		elif h["confidence"] == "media" and h["m"] == 1:
			out.append("«média» com 1 vizinha: não aparece na GUI nova")
		return out or ["—"]


def _save(img, path):
	cv2.imwrite(path, cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])


CSS = """body{font-family:system-ui,sans-serif;margin:16px;background:#fafafa;color:#222}
.h{border:1px solid #ccc;background:#fff;margin:14px 0;padding:10px;border-radius:6px}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-start}
.c{text-align:center;font-size:13px}.c img{border:1px solid #ddd;background:#eee}
.small img{width:80px}.mot{color:#a33;font-size:13px}h2{margin:4px 0;font-size:17px}
.box{display:inline-block;width:14px;height:14px;border:1px solid #999;vertical-align:middle;margin-right:4px}"""


def hole_block(ctx, h, out_dir, n_big=3, n_small=7, tag=""):
	cell = tuple(h["cell"])
	key = f"{tag}{cell[0]:02d}_{cell[1]:02d}"
	_save(ctx.art_crop(cell), os.path.join(out_dir, f"{key}_arte.jpg"))
	parts = [f'<div class="h"><h2>Lugar linha {cell[0]} · coluna {cell[1]}</h2>']
	parts.append('<div class="row"><div class="c"><img src="' + f"{key}_arte.jpg" + '"><br>arte (vermelho = o lugar; verde = já tem peça)</div>')
	for sd in h["sides"]:
		pid = sd["piece"]
		_save(ctx.piece(pid, render.initial_theta(ctx.pr, pid), 110), os.path.join(out_dir, f"{key}_viz_{pid}.jpg"))
		parts.append(f'<div class="c"><img src="{key}_viz_{pid}.jpg"><br>vizinha {html.escape(sd["direction"])}: {pid}<br>{html.escape(ctx.label(pid))}</div>')
	parts.append("</div>")
	parts.append('<p class="mot">' + "<br>".join(html.escape(x) for x in ctx.motivo(h)) + "</p>")
	parts.append('<div class="row">')
	ranking = h.get("ranking") or []
	cands = {c["id"]: c for c in h["candidates"]}
	for k, rr in enumerate(ranking[:n_big + n_small]):
		pid = rr["id"]
		th = cands.get(pid, {}).get("theta_deg")
		big = k < n_big
		_save(ctx.piece(pid, th, 170 if big else 100), os.path.join(out_dir, f"{key}_c{k + 1}_{pid}.jpg"))
		cls = "c" if big else "c small"
		parts.append(f'<div class="{cls}"><img src="{key}_c{k + 1}_{pid}.jpg"><br><b>{k + 1}.</b> {html.escape(ctx.label(pid))}<br>{pid} · custo {rr["J"]:.2f}'
					 + ('<br><span class="box"></span>encaixa' if big else "") + "</div>")
	parts.append("</div></div>")
	return "\n".join(parts), {"cell": list(cell), "m": h["m"], "d1": h.get("d1"), "margin": h.get("margin"),
							  "confidence": h["confidence"], "zone": h.get("zone"), "motivo": ctx.motivo(h),
							  "top": [{"rank": k + 1, "id": r["id"], "J": r["J"], "saco": ctx.pr.piece(r["id"]).lote,
									   "n": ctx.pr.piece(r["id"]).n_no_lote} for k, r in enumerate(ranking[:10])]}


def page(title, intro, blocks, path):
	with open(path, "w", encoding="utf-8") as f:
		f.write(f"<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title><style>{CSS}</style>")
		f.write(f"<h1>{html.escape(title)}</h1><p>{intro}</p>")
		f.write("\n".join(blocks))


def mode_montanha(ctx, out_dir, l, c, rad):
	sel = [h for cell, h in sorted(ctx.H.items()) if max(abs(cell[0] - l), abs(cell[1] - c)) <= rad]
	blocks, js = [], []
	for h in sel:
		b, j = hole_block(ctx, h, out_dir, tag="m_")
		blocks.append(b)
		js.append(j)
	intro = (f"Os lugares vazios à volta da linha {l} · coluna {c} que têm pelo menos uma peça montada ao lado. "
			 "Para cada um: a arte, as peças montadas ao lado, e as 10 peças digitalizadas que o programa acha que encaixam "
			 "melhor (as 3 primeiras em grande, rodadas como ficariam no tabuleiro). A linha a vermelho diz porque é que "
			 "nenhuma chega a sugestão. Se reconheceres a peça certa, anota o saco e o nº (ou «não está aqui»).")
	page(f"Montanha à volta de ({l},{c})", intro, blocks, os.path.join(out_dir, "index.html"))
	json.dump(js, open(os.path.join(out_dir, "dados.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
	return js


def mode_pi(ctx, out_dir, n, seed):
	sky = [h for cell, h in sorted(ctx.H.items()) if ctx.pr.profile.zone_of(*cell) == "ceu" and h["m"] == 1 and h.get("d1") is not None]
	sky.sort(key=lambda h: (h.get("margin") or 0.0))
	rnd = random.Random(seed)
	k = min(n, len(sky))
	# estratificado: divide por margem em k faixas iguais e tira uma de cada
	sel = []
	for i in range(k):
		a, b = i * len(sky) // k, (i + 1) * len(sky) // k
		sel.append(sky[rnd.randrange(a, max(a + 1, b))])
	blocks, js = [], []
	for h in sel:
		b, j = hole_block(ctx, h, out_dir, n_big=3, n_small=0, tag="p_")
		blocks.append(b)
		js.append(j)
	intro = (f"{k} lugares do céu com só uma peça montada ao lado, escolhidos ao acaso (semente {seed}) entre os {len(sky)} que há, "
			 "do mais duvidoso ao mais seguro. Para cada lugar, vai buscar as 3 peças (saco e nº) e experimenta-as na mesa. "
			 "Marca qual encaixa (1, 2, 3) ou «nenhuma». Isto mede quantas vezes a peça certa já está digitalizada.")
	page("Medir: a peça certa já está digitalizada?", intro, blocks, os.path.join(out_dir, "index.html"))
	json.dump({"seed": seed, "n_ceu_m1": len(sky), "buracos": js}, open(os.path.join(out_dir, "dados.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
	return js


def main(argv=None):
	argv = argv or sys.argv[1:]
	ctx = Ctx(argv[0], argv[1])
	out = argv[2]
	os.makedirs(out, exist_ok=True)
	if argv[3] == "montanha":
		js = mode_montanha(ctx, out, int(argv[4]), int(argv[5]), int(argv[6]))
	else:
		js = mode_pi(ctx, out, int(argv[4]), int(argv[5]))
	for j in js:
		print(j["cell"], j["m"], j["confidence"], j["d1"] and round(j["d1"], 2), j["margin"] and round(j["margin"], 2), "|", "; ".join(j["motivo"]))


if __name__ == "__main__":
	main()
