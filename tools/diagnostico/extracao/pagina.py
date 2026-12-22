"""Página de imagens antes/depois da extração (critério 8 da ronda 2026-12-18).

Uso::

	python -m tools.diagnostico.extracao.pagina [--hoje <pasta>] <antes> <depois> <saida.html> <folha.jpg>:<n>[,<n>…][:<soma>[:<nome>]] …

``<antes>`` e ``<depois>`` são pastas de variantes do ``segmentar.py`` (um pickle por folha). Para cada peça pedida
(o ``n`` é o da variante ``<depois>``; a peça da variante ``<antes>`` é a que está no mesmo sítio da folha) a página
mostra três imagens do mesmo recorte da folha: a folha, o contorno de antes e o de depois, com a área ganha a
magenta e a perdida a amarelo, e por baixo a área de cada um e a diferença. O ``rótulo`` soma-se ao ``n`` para dar
o número que o Tiago vê na folha numerada (ex. ``50``). Com ``--hoje`` (outra pasta de variante, por exemplo os
contornos que estão no índice do projeto) há uma quarta imagem, «no programa hoje», para as folhas que lá estiverem.
As imagens vão embutidas no HTML (um ficheiro só).
"""
import base64
import html
import os
import sys

import cv2
import numpy as np

from tools.diagnostico.extracao.medir import carregar, peca_em

__all__ = ["cartao", "pagina", "main"]

ESCALA = 2
MARGEM = 16


def _jpg(img: np.ndarray) -> str:
	ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])
	return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _desenho(crop: np.ndarray, c: np.ndarray | None, x0: int, y0: int, outro: np.ndarray | None = None) -> np.ndarray:
	"""O recorte ampliado com o contorno ``c`` (ciano); com ``outro`` (o contorno de antes), a área ganha a magenta
	e a perdida a amarelo."""
	t = crop.copy()
	if c is not None and outro is not None:
		ma = np.zeros(crop.shape[:2], np.uint8)
		mb = np.zeros(crop.shape[:2], np.uint8)
		cv2.fillPoly(ma, [(outro - [x0, y0]).astype(np.int32)], 1)
		cv2.fillPoly(mb, [(c - [x0, y0]).astype(np.int32)], 1)
		for m, cor in (((mb == 1) & (ma == 0), (255, 0, 255)), ((ma == 1) & (mb == 0), (0, 255, 255))):
			t[m] = (0.5 * t[m] + 0.5 * np.array(cor)).astype(np.uint8)
	t = cv2.resize(t, None, fx=ESCALA, fy=ESCALA, interpolation=cv2.INTER_CUBIC)
	if c is not None:
		cv2.polylines(t, [((c - [x0, y0] + 0.5) * ESCALA).astype(np.int32).reshape(-1, 1, 2)], True, (255, 255, 0), 1, cv2.LINE_AA)
	return t


def cartao(img: np.ndarray, antes: dict, depois: dict, n: int, rotulo: str, hoje: dict | None = None) -> str:
	"""HTML de uma peça (``n`` da variante ``depois``); ``hoje`` = a mesma folha noutra variante (imagem a mais)."""
	p = next((q for q in depois["pieces"] if q["n"] == n), None)
	if p is None:
		return f"<div class='c'><h3>{html.escape(rotulo)}</h3><p>sem peça n.º {n} em «depois»</p></div>"
	cb = np.asarray(p["contour"]).reshape(-1, 2)
	o = peca_em(antes, cb)
	ca = None if o is None else np.asarray(o["contour"]).reshape(-1, 2)
	oh = None if hoje is None else peca_em(hoje, cb)
	ch = None if oh is None else np.asarray(oh["contour"]).reshape(-1, 2)
	pts = np.vstack([c for c in (cb, ca, ch) if c is not None])
	x, y, w, h = cv2.boundingRect(pts.astype(np.int32))
	H, W = img.shape[:2]
	x0, y0, x1, y1 = max(0, x - MARGEM), max(0, y - MARGEM), min(W, x + w + MARGEM), min(H, y + h + MARGEM)
	crop = img[y0:y1, x0:x1]
	mm2 = float(depois["mm_per_px"]) ** 2
	ab = cv2.contourArea(cb.astype(np.float32)) * mm2
	aa = None if ca is None else cv2.contourArea(ca.astype(np.float32)) * mm2
	igual = ca is not None and ca.shape == cb.shape and np.array_equal(ca, cb)
	nota = "igual, ponto a ponto" if igual else ("peça nova (antes não existia)" if aa is None else f"{ab - aa:+.1f} mm²")
	imgs = [("folha", cv2.resize(crop, None, fx=ESCALA, fy=ESCALA, interpolation=cv2.INTER_CUBIC)),
			("código de antes" + ("" if aa is None else f" · {aa:.0f} mm²"), _desenho(crop, ca, x0, y0)),
			(f"agora · {ab:.0f} mm²", _desenho(crop, cb, x0, y0, ca))]
	if hoje is not None:
		ah = None if ch is None else cv2.contourArea(ch.astype(np.float32)) * mm2
		imgs.insert(1, ("no programa hoje" + (" · não existe" if ah is None else f" · {ah:.0f} mm²"), _desenho(crop, ch, x0, y0)))
	fig = "".join(f"<figure><img src='{_jpg(i)}'><figcaption>{html.escape(t)}</figcaption></figure>" for t, i in imgs)
	return f"<div class='c{'' if igual else ' m'}'><h3>{html.escape(rotulo)} <small>{html.escape(nota)}</small></h3><div class='f'>{fig}</div></div>"


def pagina(antes: str, depois: str, pedidos: list, titulo: str = "Extração: antes e depois", hoje: str | None = None) -> str:
	"""HTML da página. ``pedidos`` = ``[(caminho da folha, [n], soma do rótulo, nome do grupo)]``."""
	blocos = []
	for caminho, ns, soma, nome in pedidos:
		chave = os.path.splitext(os.path.basename(caminho))[0]
		a, d = carregar(antes, chave), carregar(depois, chave)
		img = cv2.imread(caminho)
		if a is None or d is None or img is None:
			blocos.append(f"<h2>{html.escape(nome)}</h2><p>folha em falta</p>")
			continue
		h = None if hoje is None else carregar(hoje, chave)
		cs = "".join(cartao(img, a, d, n, f"n.º {n + soma}" if soma else f"n.º {n}", h) for n in ns)
		blocos.append(f"<h2>{html.escape(nome)}</h2>{cs}")
	css = ("body{font:15px system-ui,sans-serif;margin:16px;background:#f4f4f2;color:#222}h1{font-size:20px}"
		"h2{font-size:17px;margin:28px 0 8px;border-bottom:1px solid #bbb}h3{font-size:15px;margin:0 0 6px}"
		"small{font-weight:400;color:#666}.c{background:#fff;border:1px solid #ddd;border-radius:6px;padding:10px;"
		"margin:10px 0}.c.m{border-left:5px solid #c0c}.f{display:flex;gap:8px;flex-wrap:wrap}"
		"figure{margin:0;flex:1 1 0;min-width:150px;max-width:420px}img{width:100%;height:auto;display:block}"
		"figcaption{font-size:13px;color:#555}"
		"p.l{max-width:70em}")
	leg = ("<p class='l'>Cada peça: a folha, o contorno com o código de antes e o de agora (linha azul-clara). Em "
		"«agora», magenta = área que a peça ganhou em relação ao código de antes, amarelo = área que perdeu. Barra "
		"magenta à esquerda = a peça mudou. «No programa hoje» (quando existe) = o contorno que está guardado no "
		"projeto, da importação que lá está.</p>")
	return f"<!DOCTYPE html><html lang='pt'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{html.escape(titulo)}</title><style>{css}</style><h1>{html.escape(titulo)}</h1>{leg}{''.join(blocos)}</html>"


def main(argv=None) -> int:
	argv = list(sys.argv[1:] if argv is None else argv)
	hoje = None
	if argv[:1] == ["--hoje"]:
		hoje, argv = argv[1], argv[2:]
	if len(argv) < 4:
		print(__doc__)
		return 2
	antes, depois, saida = argv[:3]
	pedidos = []
	for it in argv[3:]:
		partes = it.split(":")
		caminho, ns = partes[0], [int(v) for v in partes[1].split(",")]
		soma = int(partes[2]) if len(partes) > 2 and partes[2] else 0
		nome = partes[3] if len(partes) > 3 else os.path.basename(caminho)
		pedidos.append((caminho, ns, soma, nome))
	with open(saida, "w", encoding="utf-8") as f:
		f.write(pagina(antes, depois, pedidos, hoje=hoje))
	print(saida)
	return 0


if __name__ == "__main__":
	sys.exit(main())
