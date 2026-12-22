"""Visualização de erros em duas previsões de validação, no referencial da folha."""
import base64
import io
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from prep import D, MM
from src.desenho import maskcmp

CYAN = (85, 245, 255)
CORAL = (255, 91, 87)
GOLD = (255, 219, 66)
TEXT = "#142f35"


def number(value):
	return f"{value:.3f}".replace(".", ",")


def font(size, bold=False):
	name = "segoeuib.ttf" if bold else "segoeui.ttf"
	try:
		return ImageFont.truetype(name, size)
	except OSError:
		return ImageFont.load_default(size)


def figure(img, legend):
	buffer = io.BytesIO()
	img.save(buffer, "PNG")
	src = base64.b64encode(buffer.getvalue()).decode()
	return f'<figure><img alt="{legend}" src="data:image/png;base64,{src}"><figcaption>{legend}</figcaption></figure>'


def maximum(gt, mask):
	"""Deepest point in the missing region. Same directed distance as maskcmp."""
	dist = cv2.distanceTransform(np.uint8(~mask), cv2.DIST_L2, 5) * gt
	y, x = np.unravel_index(dist.argmax(), dist.shape)
	return int(x), int(y)


def zoom(im, box, gt, mask, colour):
	"""Display the very same window at the same scale, with no geometric alignment."""
	img = Image.fromarray(im).crop(box).resize((576, 336), Image.Resampling.BICUBIC)
	a = np.array(img)
	for m, col, width in [(mask, colour, 4), (gt, CYAN, 2)]:
		contours = cv2.findContours(np.uint8(m), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
		for c in contours:
			p = np.int32((c - box[:2]) * 6 + 3)
			cv2.polylines(a, [p], True, col, width, cv2.LINE_AA)
	return Image.fromarray(a)


def cut(im, mask):
	return Image.fromarray(np.where(mask[..., None], im, np.uint8([23, 35, 40])))


def render(out=D, old_dir=None):
	"""Use the first run's global polygons so that the masks cannot drift between crops."""
	old_dir = Path(old_dir or D / "v1")
	before = json.loads((old_dir / "results.json").read_text())
	after = json.loads((D / "results.json").read_text())
	assert before.keys() == after.keys()
	ids = sorted(pid for pid, row in before.items() if row["face"]["missing_depth_mm"] > .5)
	assert len(ids) == 7
	summary = Image.new("RGB", (1100, 174 + len(ids) * 204), "#f4f3ee")
	draw = ImageDraw.Draw(summary)
	draw.text((26, 13), "As sete mordidas", font=font(36, True), fill=TEXT)
	draw.text((28, 67), "A linha azul-clara é a aresta pintada. Os dois recortes mostram a mesma zona do scan.",
			  font=font(19), fill=TEXT)
	for x, text in [(27, "Peça"), (230, "Antes"), (538, "Depois"), (849, "Máximo na peça")]:
		draw.text((x, 118), text, font=font(20, True), fill=TEXT)
	sections = []
	for row, pid in enumerate(ids):
		with np.load(D / (pid + ".new.npz")) as z:
			gt, im, off = z["gt"], z["img"], z["off"]
		ms = [maskcmp.fill_contour(np.load(base / (pid + ".face.npy")) - off, gt.shape) for base in (old_dir, D)]
		metrics = [maskcmp.mask_metrics(gt, m, MM) for m in ms]
		depths = [x["missing_depth_mm"] for x in metrics]
		for depth, run in zip(depths, [before, after]):
			assert abs(depth - run[pid]["face"]["missing_depth_mm"]) < 1e-6
		x, y = maximum(gt, ms[0])
		xx, yy = maximum(gt, ms[1])
		box = (x - 48, y - 28, x + 48, y + 28)
		images = [zoom(im, box, gt, m, col) for m, col in zip(ms, [CORAL, GOLD])]
		photo = Image.fromarray(im)
		mark = photo.copy()
		pen = ImageDraw.Draw(mark)
		pen.rectangle(box, outline="black", width=6)
		pen.rectangle(box, outline="#fff6bb", width=3)
		thumb = mark.copy()
		thumb.thumbnail((136, 142), Image.Resampling.LANCZOS)
		top = 158 + row * 204
		draw.rounded_rectangle((14, top, 1086, top + 193), radius=10, fill="white")
		draw.text((32, top + 4), pid, font=font(20, True), fill=TEXT)
		summary.paste(thumb, (32, top + 38))
		for pos, img in zip([230, 538], images):
			summary.paste(img.resize((288, 168), Image.Resampling.LANCZOS), (pos, top + 12))
		draw.text((850, top + 46), number(depths[0]) + " mm", font=font(25), fill="#a23538")
		draw.text((850, top + 90), "→ " + number(depths[1]) + " mm", font=font(25, True), fill="#11645a")
		parts = [f'<article id="{pid}"><h2>{pid} <span>{number(depths[0])} → {number(depths[1])} mm</span></h2>',
				 '<div class="pair">', figure(images[0], "Antes · contorno a vermelho"),
				 figure(images[1], "Depois · contorno a amarelo"), '</div>']
		parts.append(f'<p>Máximo anterior em ({x + off[0]}, {y + off[1]}) px na folha. '
					 f'O máximo atual fica em ({xx + off[0]}, {yy + off[1]}) px. '
					 f'Área em falta de {number(metrics[0]["missing_mm2"])} para {number(metrics[1]["missing_mm2"])} mm². '
					 f'Área a mais de {number(metrics[0]["excess_mm2"])} para {number(metrics[1]["excess_mm2"])} mm².</p>')
		parts.append('<div class="three">' + figure(mark, "Scan e localização da ampliação")
					 + figure(cut(im, ms[0]), "Recorte anterior") + figure(cut(im, ms[1]), "Recorte atual") + '</div>')
		if pid == "P0844":
			parts.append('<p><b>Também há excesso.</b> A zona cinzenta à direita do encaixe está fora da aresta pintada. '
						 'A profundidade máxima a mais passou de '
						 + number(metrics[0]["excess_depth_mm"]) + ' para ' + number(metrics[1]["excess_depth_mm"])
						 + ' mm. O critério das mordidas só mede o que falta.</p>')
		b = (xx - 48, yy - 28, xx + 48, yy + 28)
		parts.append('<details><summary>Conferir a zona do máximo atual</summary><div class="pair">'
					 + figure(zoom(im, b, gt, ms[0], CORAL), "Antes") + figure(zoom(im, b, gt, ms[1], GOLD), "Depois")
					 + "</div></details></article>")
		sections.append("".join(parts))
		print(pid, *[number(x) for x in depths], "mm")
	summary.save(out / "sete.png")
	head = """<!doctype html><html lang="pt-PT"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>As sete mordidas · Antes e depois</title><style>
body{background:#f4f3ee;color:#142f35;font:17px/1.5 system-ui;max-width:1220px;margin:auto;padding:2vw}h1{font-size:clamp(36px,5vw,62px);letter-spacing:-.05em;line-height:1.04;margin:.4em 0}
header p{max-width:86ch}nav{display:flex;flex-wrap:wrap;gap:8px}a{border:1px solid #337573;color:#165750;border-radius:20px;text-decoration:none;padding:6px 12px}
article{background:white;border-radius:14px;padding:2vw;margin:22px 0;break-inside:avoid}h2{display:flex;flex-wrap:wrap;gap:1em;font-size:26px;margin:0 0 .6em}span,summary{color:#11645a}summary{cursor:pointer;font-weight:bold;margin:14px 0}
.pair,.three{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.three{grid-template-columns:repeat(3,minmax(0,1fr))}
figure{margin:0}img{width:100%;display:block}figcaption{font-size:15px;margin-top:3px}
@media(max-width:610px){.pair,.three{grid-template-columns:1fr}article{padding:14px}h2{font-size:20px;gap:12px}body{font-size:16px}}
</style><header><b>ALPES / VALIDAÇÃO NO VERDE</b><h1>As sete mordidas</h1>
<p>O azul-claro marca a aresta pintada. O vermelho mostra a previsão anterior e o amarelo a atual. As duas ampliações usam o ponto onde faltava mais imagem antes da correção.</p>
<p>Os valores são os máximos na peça inteira. O pior ponto pode ter mudado de sítio. Em cada peça podes abrir a zona do máximo atual. Nenhuma destas sete pinturas entrou no treino da sua própria previsão. As regras do recorte foram afinadas com base nos erros observados.</p></header>"""
	nav = "<nav>" + "".join(f'<a href="#{p}">{p}</a>' for p in ids) + "</nav>"
	(out / "sete.html").write_text(head + nav + "".join(sections) + "</html>", encoding="utf-8")


if __name__ == "__main__":
	render()

