"""Ronda 2026-11-30 (diagnóstico do céu): mapas do céu (filas 1-14) com cada lugar vazio colorido pelo motivo.

Lê o ``funil.json`` de ``d1130_funil.py``; desenha a arte por baixo (lugares com peça: arte nítida; vazios: cor do
motivo por cima da arte esbatida). Um mapa do estado de hoje e um por variante simulada.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1130_mapas.py <cópia> <funil.json> <pasta de saída>
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.imagem import locate
from src.projeto.state import Project

FILAS = 14
CEL = 26
COR = {
	"mostrado": ((40, 170, 60), "sugestão no Montar"),
	"cheio_sim": ((60, 200, 90), "encheu na simulação"),
	"sem_vizinha": ((70, 70, 80), "sem peça montada ao lado"),
	"uma_vizinha": ((240, 140, 30), "só 1 peça ao lado"),
	"margem_baixa": ((240, 210, 40), "2+ ao lado, mas candidatas parecidas"),
	"custo_alto": ((150, 60, 170), "nenhuma candidata encaixa bem"),
	"afetacao": ((50, 110, 220), "a melhor peça foi para outro lugar"),
	"pausa": ((220, 40, 40), "sugestões em pausa"),
	"grupo": ((40, 200, 220), "tapado por um grupo solto"),
	"sem_regra": ((240, 210, 40), "2+ ao lado, mas candidatas parecidas"),
	"outro": ((230, 60, 200), "outro"),
}


def _font(n):
	for f in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
		if os.path.exists(f):
			return ImageFont.truetype(f, n)
	return ImageFont.load_default()


def art_strip(pr):
	prof = pr.profile
	rgb = locate.load_art_rectified(prof, ".")
	H, W = rgb.shape[:2]
	ch = H / prof.rows
	top = rgb[: int(round(ch * FILAS))]
	img = Image.fromarray(top).resize((prof.cols * CEL, FILAS * CEL), Image.LANCZOS)
	return np.asarray(img).astype(np.float32)


def desenhar(art, mapa, titulo, linhas, path, cols=64):
	"""mapa: {(l, c): motivo} só dos vazios; o resto é arte nítida."""
	base = art.copy()
	for (l, c), mot in mapa.items():
		if l > FILAS:
			continue
		y0, x0 = (l - 1) * CEL, (c - 1) * CEL
		col = np.array(COR.get(mot, COR["outro"])[0], np.float32)
		a = 0.80 if mot != "cheio_sim" else 0.45
		base[y0:y0 + CEL, x0:x0 + CEL] = (1 - a) * base[y0:y0 + CEL, x0:x0 + CEL] * 0.6 + a * col
	img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
	d = ImageDraw.Draw(img)
	for (l, c), mot in mapa.items():
		if mot == "cheio_sim" and l <= FILAS:
			y0, x0 = (l - 1) * CEL, (c - 1) * CEL
			d.rectangle([x0 + 2, y0 + 2, x0 + CEL - 3, y0 + CEL - 3], outline=(20, 120, 40), width=2)
	for i in range(FILAS + 1):
		d.line([(0, i * CEL), (cols * CEL, i * CEL)], fill=(255, 255, 255), width=1)
	for j in range(cols + 1):
		d.line([(j * CEL, 0), (j * CEL, FILAS * CEL)], fill=(255, 255, 255), width=1)
	f_t, f_l, f_n = _font(22), _font(16), _font(11)
	usados = [m for m in COR if m in set(mapa.values())]
	pad_top = 62 + 22 * len(linhas)
	pad_bot = 30 + 24 * ((len(usados) + 2) // 3)
	W = img.width + 40
	out = Image.new("RGB", (W, img.height + pad_top + pad_bot), (255, 255, 255))
	out.paste(img, (30, pad_top))
	d = ImageDraw.Draw(out)
	d.text((30, 8), titulo, fill=(0, 0, 0), font=f_t)
	for i, t in enumerate(linhas):
		d.text((30, 38 + 22 * i), t, fill=(40, 40, 40), font=f_l)
	for i in range(FILAS):
		d.text((4, pad_top + i * CEL + 6), str(i + 1), fill=(0, 0, 0), font=f_n)
	for j in range(0, cols, 4):
		d.text((30 + j * CEL + 4, pad_top - 14), str(j + 1), fill=(0, 0, 0), font=f_n)
	y = pad_top + img.height + 12
	for k, m in enumerate(usados):
		x = 30 + (k % 3) * (W // 3)
		yy = y + 24 * (k // 3)
		d.rectangle([x, yy, x + 18, yy + 18], fill=COR[m][0], outline=(0, 0, 0))
		n = sum(1 for v in mapa.values() if v == m)
		d.text((x + 26, yy), f"{COR[m][1]} ({n})", fill=(0, 0, 0), font=f_l)
	xl = 30 + (len(usados) % 3) * (W // 3)
	yl = y + 24 * (len(usados) // 3)
	d.text((xl, yl), "arte nítida = lugar com peça", fill=(0, 0, 0), font=f_l)
	out.save(path, quality=92)


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	F = json.load(open(argv[1], encoding="utf-8"))
	outd = argv[2]
	os.makedirs(outd, exist_ok=True)
	art = art_strip(pr)
	cols = pr.profile.cols
	hoje = {tuple(map(int, k.split(","))): v["motivo"] for k, v in F["lugares"].items()}
	n_col = F["n_ceu"] - F["n_vazias_ceu"]
	desenhar(art, hoje, "Céu hoje: porque é que cada lugar vazio não tem sugestão",
			 [f"{n_col} de {F['n_ceu']} lugares do céu com peça; {F['n_vazias_ceu']} vazios, coloridos pelo primeiro motivo que os bloqueia."],
			 os.path.join(outd, "mapa_hoje.jpg"), cols)
	for var, s in F["simulacao"].items():
		mp = {tuple(map(int, k.split(","))): v for k, v in s["mapa"].items()}
		desenhar(art, mp, f"Simulação {var}: {s['txt']}",
				 [f"Aceitando todas as sugestões como certas, ronda a ronda: +{s['cheios_ceu']} lugares no céu em {s['n_rondas']} rondas"
				  f" (+{s['cheios_total']} no tabuleiro todo).", "Verde com moldura = lugar que a simulação encheu; o resto é onde parou e porquê."],
				 os.path.join(outd, f"mapa_{var}.jpg"), cols)
	print("mapas em", outd)


if __name__ == "__main__":
	main()
