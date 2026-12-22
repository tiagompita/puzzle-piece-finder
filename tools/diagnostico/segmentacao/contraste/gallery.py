"""Página autocontida do ensaio com provas por posição e por etapa."""
import base64
import json

import cv2
import numpy as np
from prep import D, MM
from src.desenho import maskcmp, sombra
from src.leitura import segmentation as sg
from src.projeto.state import Project

CASES = {2: [51, 52, 54, 56, 57, 58, 64, 65, 69, 71, 73, 75, 76, *range(78, 84), 88, 91, 94, 100, 111, 115, 116],
		 5: [100, *range(105, 112), 124]}
ORANGE = {2: [112], 5: [104, 105, 117]}


def photo(a, caption):
	buf = cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 94])[1]
	src = base64.b64encode(buf).decode()
	return f'<figure><img loading="lazy" alt="{caption}" src="data:image/jpeg;base64,{src}"><figcaption>{caption}</figcaption></figure>'


def ctr(b):
	return np.array(b[:2]) + .5 * np.array(b[2:])


def selected(key, ps):
	n = int(key[1])
	base = 50 if n == 2 else 75
	if key[-1] == "2":
		base += 54 if n == 2 else 57
	if key[0] == "l":
		return [(k, k - base - 1, "laranja", None) for k in ORANGE[n]]
	sid = "S0051" if n == 2 else "S0053"
	data = json.loads((D / "alpes/scans" / (sid + ".json")).read_text(encoding="utf-8"))
	pts = [ctr(cv2.boundingRect(np.int32(p["c"]))) for p in ps]
	orig = np.load(D / "alpes/pieces" / (sid + ".npz"))
	items = []
	for p in data["pieces"]:
		k = p["n_no_lote"]
		if k in CASES[n]:
			i = int(np.argmin(np.linalg.norm(pts - ctr(p["bbox"]), axis=1)))
			items.append((k, i, "original", orig[p["id"] + "__contour_px"].reshape(-1, 2)))
	assert len({i for _, i, _, _ in items}) == len(CASES[n])
	if n == 2:
		items = [(k, k - base - 1, "nova leitura", None) for k in (54, 71, 77)] + items
	return items


def sheet(key, shifts):
	im = cv2.imread(str(D / (key + ".jpg")))
	j, new, raw = [json.loads((D / (key + ext)).read_text()) for ext in (".json", ".face.json", ".raw.json")]
	lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
	colour = sg._scan_open_mask(lab, j["bg"], 28, 5)
	texture = sg._scan_texture_gain(colour, lab, MM, j["bg"], 28)
	thr = cv2.imread(str(D / (key + ".thr.png")), 0)
	out = []
	for num, i, label, old in selected(key, j["pieces"]):
		p, q = j["pieces"][i], new["pieces"][i]
		coarse, c, idx, fc = [np.array(x).reshape(-1, 2) for x in (raw[str(p["idx"])], p["c"], q["c"], q["face"])]
		x, y, w, h = cv2.boundingRect(np.int32(idx))
		mid = np.int32([x+w//2, y+h//2])
		size = max(406, w+34, h+34)
		origin = mid - size//2
		def crop(a):
			u, v = np.maximum(0, origin)
			r, b = np.minimum(origin + size, im.shape[1::-1])
			t = np.zeros((size, size) + a.shape[2:], a.dtype)
			t[v-origin[1]:b-origin[1], u-origin[0]:r-origin[0]] = a[v:b, u:r]
			return t
		pic = crop(im)
		def points(poly):
			return np.int32(np.rint(poly - origin))
		def fill(poly):
			return cv2.fillPoly(np.zeros(pic.shape[:2], np.uint8), [points(poly)], 1).astype(bool)
		def line(poly, col, a=pic):
			return cv2.polylines(a.copy(), [points(poly)], True, col, 2, cv2.LINE_AA)
		def cut(poly):
			return np.where(fill(poly)[..., None], pic, np.uint8([37, 32, 27]))
		body, final, initial = fill(coarse), fill(idx), fill(c)
		band = cv2.distanceTransform(np.uint8(~body), cv2.DIST_L2, 5)*MM <= 1.5
		col, tx, threshold = (crop(m) > 0 for m in (colour, texture, thr))
		recovered = final & ~initial
		shifted = sombra.face_by_shift(final, MM, shifts[0], shifts[1:])
		debug = (pic * .28).astype(np.uint8)
		debug[band] = pic[band]
		debug[band & ~body] = np.uint8(.45 * pic[band & ~body] + .55 * np.array([255, 190, 40]))
		tt = np.full_like(pic, 25)
		tt[col] = [190, 190, 190]
		tt[tx] = [239, 97, 230]
		tt[~threshold & col] = [47, 64, 200]
		sh = pic.copy()
		sh[final & ~shifted] = [0, 174, 255]
		arrow = " · ".join(q["review"])
		note = f' · rever {arrow}' if arrow else ""
		area = lambda a: a.sum()*MM**2
		delta = area(final)-area(initial)
		where = f'{key[0]}{key[1]}-{key[-1]}-{num}-{i}'
		title = f'{"Verde" if key[0]=="v" else "Laranja"} · saco {key[1]} · {num}'
		before = line(c, (57, 65, 250))
		printout = photo(before, "Antes · índice") + photo(line(idx, (248, 226, 4)), "Depois · índice")
		printout += photo(line(fc, (20, 245, 255)), "Face experimental") + photo(cut(fc), "Recorte sem pintura")
		thumb = cv2.resize(cut(coarse), (round(size*j["scale"]),)*2, interpolation=cv2.INTER_AREA)
		steps = photo(thumb, f'1 · deteção a {j["scale"]:.0%}') + photo(debug, "2 · banda em azul")
		steps += photo(tt, "3 · limiar e textura") + photo(sh, "4 · sombra prevista")
		if old is not None:
			steps += photo(line(old, (214, 126, 238)), "Importação guardada")
		steps += photo(pic, "Scan original") + photo(cut(c), "Antes · corte do índice") + photo(cut(idx), "Depois · corte do índice")
		beyond = area(fill(fc) & ~band)
		under = area(fill(fc) & ~col & ~tx)
		if delta < -.01:
			msg = "O índice seguia a faixa branca da margem. A revisão de contacto continua assinalada."
		elif area(recovered & ~band) > 1:
			msg = "O detetor perdeu uma zona que o limiar ainda via. A banda impedia a recuperação."
		elif beyond > 1:
			msg = "Há imagem candidata fora da banda. O índice conservador não recupera toda a zona."
		elif under > 1:
			msg = "Parte da face não passa o limiar de cor nem o filtro de textura do índice. Conferir os ombros e a impressão."
		elif area(tx & final) > 1:
			msg = "O limiar de cor falha em parte da impressão. A textura recupera uma mancha dentro da peça."
		else:
			msg = "Não há perda extensa demonstrada na banda. Comparar a sombra prevista com a fotografia."
		measure = (f'{msg} A face passa {beyond:.2f} mm² além da banda. '
				   f'Ficam {under:.2f} mm² da face fora do limiar de cor e da textura. '
				   f'A textura acrescenta {area(tx & final):.2f} mm² dentro do índice. '
				   f'O deslocamento prevê {area(final & ~shifted):.2f} mm² de sombra. '
				   f'Dos {area(recovered):.2f} mm² ganhos no índice, {area(recovered & ~band):.2f} ficam fora da banda.')
		out.append(f'<article data-key="{key[:2]}" id="{where}"><h2>{title} <small>{label}{note}</small></h2>'
				   f'<p>Folha {key[-1]} · centro da caixa ({mid[0]}, {mid[1]}) px · variação do índice {delta:+.2f} mm²</p>'
				   f'<section>{printout}</section><details><summary>Ver etapas e medidas</summary><p>{measure}</p>'
				   f'<section>{steps}</section></details></article>')
		if (key, i) in [("v2_p1", 3), ("v2_p1", 20), ("l5_p1", 29), ("v5_p1", 35)]:
			cv2.imwrite(str(D / f"case-{key}-{i}.jpg"), np.hstack([before, line(idx,(248,226,4)),line(fc,(20,245,255)),cut(fc)]), [1,97])
	return out


def failures():
	"""Recortes centrados no ponto em falta mais fundo de cada falha de validação."""
	rows = []
	for pid, record in sorted(json.loads((D / "results.json").read_text()).items()):
		if record["face"]["missing_depth_mm"] <= .5:
			continue
		with np.load(D / (pid + ".new.npz")) as z:
			im = z["img"][:, :, ::-1].copy()
			gt = z["gt"]
			p = np.int32(np.rint(np.load(D / (pid + ".face.npy")) - z["off"]))
		m = maskcmp.fill_contour(p, gt.shape)
		d = cv2.distanceTransform(np.uint8(~m), cv2.DIST_L2, 5) * gt
		y, x = np.unravel_index(d.argmax(), gt.shape)
		overlay = cv2.polylines(im.copy(), [p], True, (255, 0, 255), 1)
		cv2.drawContours(overlay, cv2.findContours(np.uint8(gt), 0, 1)[0], -1, (255, 255, 0), 1)
		def zoom(a):
			padded = cv2.copyMakeBorder(a, 55, 55, 55, 55, cv2.BORDER_CONSTANT)
			return cv2.resize(padded[y:y+110, x:x+110], (220, 220))
		u = zoom(im)
		cv2.putText(u, pid, (8, 22), 0, .57, (20, 20, 255), 2)
		rows.append(np.hstack([u, zoom(overlay)]))
	if not rows:
		return ""
	n = len(rows)
	if n % 2:
		rows.append(np.zeros_like(rows[0]))
	img = np.vstack([np.hstack(rows[i:i+2]) for i in range(0, len(rows), 2)])
	cv2.imwrite(str(D / "worst.png"), img)
	return (f"<details><summary>Ver as {n} mordidas acima de 0,5 mm na validação verde</summary>"
			+ photo(img, "A azul-claro, a aresta pintada. A magenta, a face experimental. Cada imagem centra o ponto mais fundo.")
			+ "</details>")


def main():
	pr = Project.open(str(D / "alpes"))
	shifts = (sombra.corte_mm(pr), *sombra.corte_extra(pr))
	cards = []
	for key in ("v2_p1", "l5_p1", "l2_p2", "v5_p1"):
		cards.extend(sheet(key, shifts))
	header = """<!doctype html><html lang="pt"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Peças dos sacos 2 e 5 · Ensaio de extração</title><style>
body{background:#f4f3ec;color:#162531;font:16px/1.5 system-ui;margin:auto;max-width:1460px;padding:2vw}h1{font-size:clamp(28px,4vw,60px);letter-spacing:-.05em;line-height:1.04}header p{max-width:88ch}
article{background:white;padding:1.4vw;margin:22px 0;border-radius:12px}h2{font-size:23px;margin:0}small{color:#58616b;font-size:15px;font-weight:450}p{margin:.4em 0 1em}section{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}figure{margin:0}img{width:100%;display:block}figcaption{font-size:14px;padding:.5em 0}
summary,button{cursor:pointer;font-weight:600}summary{color:#165c67;padding:10px 0}nav{background:#f4f3ec;position:sticky;top:0;padding:10px 0}button{padding:9px 14px;border:1px solid #799a9b;border-radius:20px;margin:3px;color:#14434d;background:white}button.active{background:#14434d;color:white}details p{max-width:95ch}
@media(max-width:850px){section{grid-template-columns:repeat(2,1fr)}article{padding:12px}}@media print{nav{display:none}article{break-inside:avoid}}
</style><header><b>ALPES / ENSAIO DE EXTRAÇÃO / 18 DE DEZEMBRO</b><h1>Onde acaba a peça?</h1>
<p>O vermelho marca o índice de partida e o azul o índice corrigido. Ambos incluem a sombra. O amarelo mostra a face experimental. O último recorte usa exclusivamente os píxeis do scan.</p>
<p>Os três primeiros casos usam os números da nova leitura. A seguir vêm os números da importação original, associados pela posição, e os quatro casos laranja. Algumas imagens repetem-se para mostrar as duas numerações.</p>
<p>Em cada peça, abra as etapas. O cinzento mostra o limiar de cor, o violeta a textura acrescentada e o vermelho o que o limiar final retirou. A sombra prevista vem dos deslocamentos do perfil. As áreas comparam máscaras e não medem a exatidão da peça.</p></header>
<nav><button class="active" data-filter="">Todas</button><button data-filter="v2">Verde 2</button><button data-filter="v5">Verde 5</button><button data-filter="l2">Laranja 2</button><button data-filter="l5">Laranja 5</button><button id="steps">Abrir ou fechar etapas</button></nav>"""
	script = """<script>document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{
	document.querySelectorAll('[data-filter]').forEach(c=>c.classList.toggle('active',c===b));
	document.querySelectorAll('article').forEach(e=>e.hidden=!!b.dataset.filter&&e.dataset.key!==b.dataset.filter);
	window.scrollTo(0,0)});document.getElementById('steps').onclick=()=>{let a=[...document.querySelectorAll('article:not([hidden]) details')];let o=a.some(x=>!x.open);a.forEach(x=>x.open=o)}</script></html>"""
	assert len(cards) == 42
	(D / "galeria.html").write_text(header + failures() + "".join(cards) + script, encoding="utf-8")
	print(len(cards), "comparações")


if __name__ == "__main__":
	main()
