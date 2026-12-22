"""Imagens lado a lado das três versões do corte aprendido nas peças que o modelo não viu (2026-12-15 tarde).

Uso: PYTHONPATH=.:tools/diagnostico/relatorio_recorte python tools/diagnostico/relatorio_recorte/pescocos_img.py <cópia> <saída.jpg> [simples]
(``vetor``: como ``simples`` mas cada versão alisada pelo vetor do desenho, src/desenho/vetor.py; ``simples``: sem cores, a peça recortada sobre cinzento, o recorte do Tiago primeiro e as 3 versões a seguir.)
Só lê. Treina (semente 0) as variantes base, tx e tx+pesc de ``pescocos.py`` nos exemplos anteriores a 02:39 e
desenha os recortes manuais feitos depois (o teste honesto: nenhuma destas peças entrou no treino). Por peça, uma
linha: o scan | atual | + textura | + pescoços e textura. Em cada versão: vermelho = cor da peça que o desenho corta
(comida), azul = sombra ou fundo que o desenho deixa ficar (a mais), linha branca = a aresta pintada pelo Tiago,
amarela nos pescoços. Por baixo, os números da peça: comido e a mais em mm², sombra nos pescoços em %.
É a máscara aprendida sem o vetor (como nas medições do RESULTADOS §7).
"""
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SAIDA = sys.argv[2]
MODO = sys.argv[3] if len(sys.argv) > 3 else ""
SIMPLES = MODO in ("simples", "vetor")
VETOR = MODO == "vetor"
sys.argv = sys.argv[:2]
import pescocos as P   # noqa: E402
from src.desenho import recorte_aprendido as RA, vetor as V   # noqa: E402

ESC = 6          # ampliação das janelas
JAN_MM = 4.0     # lado da janela à volta de um pescoço
MINI = 0.9       # escala da miniatura da peça
FONTE = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
VERSOES = [("base", "atual"), ("tx", "+ textura"), ("tx+pesc", "+ pescoços e textura")]


def mascara(rt, d, var):
	b = d["faixa"]
	x = d["x27"] if var.startswith("tx") else d["x19"]
	f = np.zeros((*b.shape, x.shape[1]), np.float32); f[b] = x
	return RA.prever(rt, f, b, d["ds"]) > 0


def janelas(d, ms, n=2):
	"""As n janelas (x0, y0, lado) à volta dos pescoços onde as versões mais diferem entre si."""
	if d["pa"] is None:
		return []
	pts, tags = d["pa"]
	pe = np.round(pts[tags == "pescoco"]).astype(int)
	lado = int(round(JAN_MM / d["mm"]))
	dif = (ms[0] ^ ms[-1]) | (ms[0] ^ ms[1]) | (d["gt"] ^ ms[-1])
	H, W = dif.shape
	cand = []
	for x, y in pe[::3]:
		x0 = int(np.clip(x - lado // 2, 0, W - lado)); y0 = int(np.clip(y - lado // 2, 0, H - lado))
		cand.append((int(dif[y0:y0 + lado, x0:x0 + lado].sum()), x0, y0))
	out = []
	for sc, x0, y0 in sorted(cand, reverse=True):
		if all(abs(x0 - a) > lado * 0.8 or abs(y0 - b) > lado * 0.8 for a, b, _ in out):
			out.append((x0, y0, lado))
		if len(out) == n:
			break
	return out


def poligono(m, mm):
	"""O contorno em vetor (como o programa o desenha: retas, cantos, curvas) da máscara ``m``, ou None."""
	cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	return V.poligono(max(cs, key=cv2.contourArea)[:, 0, :].astype(float), mm) if cs else None


def painel_vetor(rgb, poly, jan):
	"""Uma janela ampliada com a peça cortada pelo polígono ``poly`` desenhado à escala da janela (suave)."""
	x0, y0, lado = jan
	S, k = lado * ESC, 4
	img = cv2.resize(rgb[y0:y0 + lado, x0:x0 + lado], (S, S), interpolation=cv2.INTER_CUBIC).astype(np.float32)
	big = np.zeros((S * k, S * k), np.uint8)
	cv2.fillPoly(big, [np.round(((poly - [x0, y0] + 0.5) * ESC - 0.5) * k).astype(np.int32)], 255)
	a = cv2.resize(big, (S, S), interpolation=cv2.INTER_AREA)[..., None] / 255.0
	return (img * a + 128 * (1 - a)).astype(np.uint8)


def painel(rgb, gt, m, pa, jan):
	"""Uma janela ampliada: fora do desenho fica cinzento; vermelho = cor cortada, azul = sombra/fundo que fica."""
	x0, y0, lado = jan
	sl = (slice(y0, y0 + lado), slice(x0, x0 + lado))
	S = lado * ESC
	img = cv2.resize(rgb[sl], (S, S), interpolation=cv2.INTER_CUBIC).astype(np.float32)
	up = lambda a: cv2.resize(a[sl].astype(np.uint8), (S, S), interpolation=cv2.INTER_NEAREST) > 0
	if SIMPLES:
		if m is not None:
			img[~up(m)] = (128, 128, 128)
		return img.astype(np.uint8)
	if m is not None:
		dentro, g = up(m), up(gt)
		img[~dentro & ~g] = 0.25 * img[~dentro & ~g] + 0.75 * 170
		come, mais = g & ~dentro, dentro & ~g
		img[come] = 0.45 * img[come] + 0.55 * np.array([235, 20, 20])
		img[mais] = 0.45 * img[mais] + 0.55 * np.array([20, 120, 255])
	img = img.astype(np.uint8)
	if pa is not None:
		q = np.round((pa[0] - [x0, y0] + 0.5) * ESC - 0.5).astype(np.int32)
		cv2.polylines(img, [q], True, (255, 230, 0), 1, cv2.LINE_AA)
	return img


def main():
	D = P.prepara()
	P.D = D
	velhos = [d for d in D if not d["novo"]]
	novos = sorted([d for d in D if d["novo"]], key=lambda d: (d["zona"] != "relva", d["pid"]))
	modelos = {}
	for var, _ in VERSOES:
		rng = np.random.default_rng(0)
		X, Y = zip(*(P.amostra(d, var, rng) for d in velhos))
		modelos[var] = P.treina(np.vstack(X), np.concatenate(Y), 0)
	pr = P.E.pr
	fnt = ImageFont.truetype(FONTE, 22)
	fntp = ImageFont.truetype(FONTE, 18)
	linhas = []
	for d in novos:
		rgb = RA._janela(RA._scan(pr, d["sid"]), d["off_px"], d["gt"].shape)
		cel = pr.pieces[d["pid"]].celula
		ms, rs = [], []
		for var, _ in VERSOES:
			ms.append(mascara(modelos[var], d, var)); rs.append(P.avalia(modelos[var], d, var))
		js = janelas(d, ms)
		h, w = d["gt"].shape
		mini = cv2.resize(rgb, (int(w * MINI), int(h * MINI)), interpolation=cv2.INTER_AREA)
		for k, (x0, y0, lado) in enumerate(js):
			p0, p1 = (int(x0 * MINI), int(y0 * MINI)), (int((x0 + lado) * MINI), int((y0 + lado) * MINI))
			cv2.rectangle(mini, p0, p1, (255, 255, 255), 2); cv2.putText(mini, str(k + 1), (p0[0] + 3, p0[1] + 18),
																	  cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
		cols = [(mini, f"{d['pid']} · {d['zona']}" + (f" · ({cel[0]},{cel[1]})" if cel else ""))]
		for k, j in enumerate(js):
			if VETOR:
				cols.append((painel_vetor(rgb, d["pa"][0], j), f"{k + 1}: o teu recorte (ideal)"))
			elif SIMPLES:
				cols.append((painel(rgb, d["gt"], d["gt"], d["pa"], j), f"{k + 1}: o teu recorte (ideal)"))
			else:
				cols.append((painel(rgb, d["gt"], None, d["pa"], j), f"janela {k + 1}: scan"))
			for (var, nome), m in zip(VERSOES, ms):
				pv = poligono(m, d["mm"]) if VETOR else None
				if VETOR and pv is None:
					print("sem vetor:", d["pid"], nome)
				cols.append((painel_vetor(rgb, pv, j) if pv is not None else painel(rgb, d["gt"], m, d["pa"], j), (f"{k + 1}: {nome}" if SIMPLES else f"janela {k + 1}: {nome}")))
		num = "   ".join(f"{nome}: comido {r['comido']:.2f} mm², a mais {r['sobra']:.2f} mm², sombra nos pescoços "
						   f"{100 * r['pesc_sobra']:.0f} %" for (_, nome), r in zip(VERSOES, rs))
		H = max(c.shape[0] for c, _ in cols)
		row = Image.new("RGB", (sum(c.shape[1] + 8 for c, _ in cols), H + 60), (40, 40, 40))
		x = 0
		for c, t in cols:
			row.paste(Image.fromarray(c), (x, 28)); ImageDraw.Draw(row).text((x + 2, 4), t, fill=(240, 240, 240), font=fntp)
			x += c.shape[1] + 8
		if not VETOR:   # os números são da máscara em bruto, não do desenho alisado
			ImageDraw.Draw(row).text((4, H + 34), num, fill=(255, 230, 120), font=fntp)
		linhas.append(row)
	leg = ("Como o programa desenha (alisado em retas e curvas). O 1.º quadrado é o teu recorte (o ideal); "
		   "compara as 3 versões com ele.") if VETOR else ("Sem cores: cada quadrado é a peça recortada sobre fundo cinzento. O 1.º é o teu recorte (o ideal); "
		   "compara as 3 versões com ele: sombra escura agarrada = sobra, peça mais pequena = cor cortada.") if SIMPLES else ("Peças que o modelo não viu (recortes feitos por ti depois das 02:39). Vermelho = cor da peça cortada. "
		   "Azul = sombra/fundo que fica. Cinzento = o que o desenho tira. Amarelo = a tua aresta.")
	W = max(r.width for r in linhas)
	out = Image.new("RGB", (W, 50 + sum(r.height + 14 for r in linhas)), (25, 25, 25))
	ImageDraw.Draw(out).text((8, 12), leg, fill=(255, 255, 255), font=fnt)
	y = 50
	for r in linhas:
		out.paste(r, (0, y)); y += r.height + 14
	out.save(SAIDA, quality=90)
	print("gravado", SAIDA, out.size)


if __name__ == "__main__":
	main()
