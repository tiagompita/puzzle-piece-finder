"""Ronda 2026-12-01 «rotação e recorte», ponto 2b: a imagem separa as rotações de uma peça na célula certa?

Para cada peça X das amostras do leave-one-out (``docs/diagnostico/ceu/d1201t/rot_amostras.json``, m = 1, 1.ª certa):
ΔE médio do recorte contra a arte da célula de X (``locate.de_cell``, o teste da gémea) nas 4 rotações θ_k = θ colocado +
k·90°. Por amostra: as 2 melhores rotações da FORMA (a escolhida e a alternativa: a alternativa é a de 180° ou de ±90°
conforme ``dif_alt_graus``); a imagem «decide» quando |ΔE(escolhida) − ΔE(alternativa)| ≥ ``DELTA``; acerta se a de menor
ΔE é a certa. Critérios fixados antes em ``privado/prompts/2026-12-01-rotacao-recorte.md`` (2b).

Só leitura numa cópia. uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1201r_imagem.py <cópia>
<amostras.json> <saída.json>
"""
import json
import math
import os
import sys

import numpy as np

from src.encaixe import fit
from src.imagem.locate import CellArt, de_cell, render_item
from src.projeto.state import Project

DELTA = 1.0
MROT = 1.30
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def wilson(k, n, z=1.96):
	if n == 0:
		return (None, None)
	p = k / n
	d = 1 + z * z / n
	c = p + z * z / (2 * n)
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
	return (round((c - h) / d, 3), round((c + h) / d, 3))


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	rows = [r for r in json.load(open(argv[1], encoding="utf-8")) if r["m"] == 1 and r["top1_certa"]]
	art = CellArt.load(pr.profile, REPO)
	mmpp = 25.4 / 300.0
	de = {}
	for X in sorted({r["X"] for r in rows}):
		th = fit.placed_theta(pr, X)
		rgba, sh = pr.crop_rgba(X), pr.shape(X)
		if th is None or rgba is None or sh is None:
			continue
		l, c = pr.piece(X).celula
		de[X] = [float(de_cell(render_item(rgba, sh, th + 90.0 * k, art, mmpp), l, c, art)["dE"]) for k in range(4)]
	res = []
	for r in rows:
		if r["X"] not in de:
			continue
		v = de[r["X"]]
		# rotação escolhida pela forma: k = 0 se certa; senão k pelo erro (90 / 180 / 270 não se distinguem do sinal: usa
		# o erro em graus e escolhe, entre os k com esse ângulo, o de menor ΔE — conservador a favor da forma errada)
		def ks(ang):
			return {90: (1, 3), 180: (2,)}.get(int(round(ang / 90.0)) * 90, ())
		if r["rot_certa"]:
			k_esc = 0
			ka = ks(r["dif_alt_graus"]) if r["dif_alt_graus"] is not None else ()
			k_alt = min(ka, key=lambda k: v[k]) if ka else None
		else:
			k_esc = min(ks(r["erro_graus"]), key=lambda k: v[k])
			k_alt = 0 if r["pos_rot_certa"] == 2 else None
		if k_alt is None:
			continue
		d_esc, d_alt = v[k_esc], v[k_alt]
		decide = abs(d_esc - d_alt) >= DELTA
		img_certa = (min((k_esc, k_alt), key=lambda k: v[k]) == 0)
		res.append({"X": r["X"], "viz": r["viz"], "margem_rot": r["margem_rot"], "forma_certa": r["rot_certa"],
					"dE_escolhida": round(d_esc, 2), "dE_alternativa": round(d_alt, 2), "decide": decide, "imagem_certa": img_certa,
					"dE_4": [round(x, 2) for x in v]})
	amb = [x for x in res if x["margem_rot"] is not None and x["margem_rot"] < MROT]
	dec = [x for x in amb if x["decide"]]
	img_ok = sum(1 for x in dec if x["imagem_certa"])
	forma_ok = sum(1 for x in dec if x["forma_certa"])
	alld = [x for x in res if x["decide"]]
	out = {"DELTA": DELTA, "MROT": MROT, "n_amostras": len(res),
		   "ambiguas": {"n": len(amb), "decide": len(dec), "imagem_certa": img_ok, "forma_certa": forma_ok,
						"ic_imagem": wilson(img_ok, len(dec)),
						"imagem_certa_sem_limiar": sum(1 for x in amb if x["imagem_certa"])},
		   "todas": {"n": len(res), "decide": len(alld), "imagem_certa": sum(1 for x in alld if x["imagem_certa"]),
					 "forma_certa": sum(1 for x in alld if x["forma_certa"])},
		   "erros_forma": [x for x in res if not x["forma_certa"]],
		   "P0955": [x for x in res if x["X"] == "P0955"]}
	with open(argv[2], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({k: v for k, v in out.items() if k not in ("erros_forma",)}, ensure_ascii=False, indent=1))
	for x in out["erros_forma"]:
		print(x)


if __name__ == "__main__":
	sys.exit(main())
