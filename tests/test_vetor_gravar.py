"""2026-12-11: gravar com «Linha em vetor» (e com o pincel da linha). A aresta gravada é o vetor do servidor para estes
traços e o índice continua a ser o dos traços (com a aresta inteira lá dentro): antes, a linha em vetor era lida como
um retoque de vértices em todo o contorno e o índice era derivado de novo à volta da peça inteira (P0670: cantos
arredondados, uma corda 17,70 -> 19,39 mm)."""

import json
import os

import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from src.desenho import overrides as OV  # noqa: E402
from src.leitura.shape import analyse  # noqa: E402
from src.projeto.state import Project  # noqa: E402
from test_contorno_repor import env  # noqa: E402,F401


def _traco(d):
	"""Um traço «Tirar» de 2 px junto ao canto de baixo à direita do contorno de agora (px do recorte)."""
	D = np.asarray(d["denso"], float) - np.asarray(d["origem"], float)
	c = D.mean(axis=0)
	b = D[int(np.argmax(D[:, 0] + D[:, 1]))]
	u = (c - b) / np.linalg.norm(c - b)
	p = b + u * 1.5
	return {"ferramenta": "pincel", "marca": "fundo", "raio_px": 2.0, "pontos": [p.tolist(), (p + [0.0, -6.0]).tolist()]}


def _perto(a, b) -> float:
	"""a maior distância de um ponto de ``a`` ao ponto mais perto de ``b`` (px)."""
	a, b = np.asarray(a, float), np.asarray(b, float)
	return float(max(np.min(np.linalg.norm(b - q, axis=1)) for q in a))


def _ultimo(path, pid):
	with open(os.path.join(path, OV.OVERRIDES_FILE), encoding="utf-8") as f:
		return [json.loads(x) for x in f if f'"{pid}"' in x][-1]


def test_gravar_em_vetor_guarda_o_indice_dos_tracos(env):  # noqa: F811
	gui, cl, pid = env
	d = cl.get(f"/api/pieces/{pid}/contorno").json()
	corpo = {"tracos": [_traco(d)], "origem": d["origem"], "tamanho": d["tamanho"]}
	r = cl.post(f"/api/pieces/{pid}/contorno/resolver", json=corpo).json()
	assert r["valido"] and r["contour_vetor"] and len(r["contour_vetor"]) > 10
	org = np.asarray(d["origem"], float)
	# 1) a linha de píxeis: a referência do índice dos traços
	g = cl.post(f"/api/pieces/{pid}/contorno", json=dict(corpo, contour=r["contour"], nota=""))
	assert g.status_code == 200, g.text
	ref = np.asarray(_ultimo(gui.path, pid)["contour_px"], float)
	# 2) a mesma edição gravada em vetor
	g = cl.post(f"/api/pieces/{pid}/contorno", json=dict(corpo, contour=r["contour_vetor"], nota="", vetor=True))
	assert g.status_code == 200, g.text
	rec = _ultimo(gui.path, pid)
	ar = np.asarray(rec["aresta_px"], float)
	assert _perto(ar, np.asarray(r["contour_vetor"], float) + org) < 0.02                # a aresta = o vetor do servidor
	idx = np.asarray(rec["contour_px"], float)
	import cv2
	lo = np.floor(np.minimum(ref.min(0), idx.min(0))).astype(int) - 5
	hi = np.ceil(np.maximum(ref.max(0), idx.max(0))).astype(int) + 5
	ma = np.zeros((hi[1] - lo[1], hi[0] - lo[0]), np.uint8)
	mb = ma.copy()
	cv2.fillPoly(ma, [np.round(ref - lo).astype(np.int32)], 1)
	cv2.fillPoly(mb, [np.round(idx - lo).astype(np.int32)], 1)
	assert int(((ma > 0) & (mb == 0)).sum()) < 10          # nada do índice dos traços sai (o caminho antigo tirava 237 px)
	mm = 25.4 / 300
	la, lb = analyse(ref, mm).lens, analyse(idx, mm).lens
	assert max(abs(x - y) for x, y in zip(la, lb)) < 0.3                                 # o índice é o dos traços
	pr = Project.open(gui.path)
	assert pr.piece(pid).flags.get(OV.MANUAL_FLAG)


def test_gravar_em_vetor_com_o_pincel_da_linha(env):  # noqa: F811
	gui, cl, pid = env
	d = cl.get(f"/api/pieces/{pid}/contorno").json()
	r0 = cl.post(f"/api/pieces/{pid}/contorno/resolver", json={"tracos": [], "origem": d["origem"], "tamanho": d["tamanho"]}).json()
	V = np.asarray(r0["contour_vetor"], float)
	p = V[int(np.argmax(V[:, 0]))]
	t = {"ferramenta": "linha", "marca": "peca", "raio_px": 4.0, "pontos": [[p[0] - 3.0, p[1]], [p[0] - 3.0, p[1] + 1.0]]}
	corpo = {"tracos": [t], "origem": d["origem"], "tamanho": d["tamanho"]}
	r = cl.post(f"/api/pieces/{pid}/contorno/resolver", json=corpo).json()
	assert r["contour_vetor"] and r["vetor_erro"] is None
	V1 = np.asarray(r["contour_vetor"], float)
	assert V1[:, 0].max() > V[:, 0].max() + 0.5                                           # empurrada para fora
	assert r["contour"] == r0["contour"]                                                  # a linha de píxeis não muda
	g = cl.post(f"/api/pieces/{pid}/contorno", json=dict(corpo, contour=r["contour_vetor"], nota="", vetor=True))
	assert g.status_code == 200, g.text
	rec = _ultimo(gui.path, pid)
	assert rec["tracos"][0]["ferramenta"] == "linha"
	assert _perto(rec["aresta_px"], V1 + np.asarray(d["origem"], float)) < 0.02
