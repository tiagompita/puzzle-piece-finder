"""Ronda 2026-12-03 «juntas-validacao», passo 5: as imagens que o Tiago compara, por peça da amostra.

Por peça: ``hoje.jpg``, ``A.jpg``, ``A_linha.jpg`` (A com a linha da face de cada peça, fio de 1 px ciano) e ``B.jpg``,
todas com a mesma janela 3 × 3 à volta da célula e a mesma escala (300 dpi × 2; ``variantes.compose``). Corre na cópia do
projeto (com as faces calculadas: ``python -m src.desenho.face --project <cópia>``); escreve ``<pasta>/img/<pid>/`` e copia o
``amostra.json`` para ``<pasta>``.

uso: python tools/diagnostico/juntas/validacao/imagens.py <cópia> <amostra.json> <pasta>
"""
import argparse
import json
import os
import shutil
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import variantes as V  # noqa: E402
from src.projeto.state import Project  # noqa: E402

VARIANTES = ("hoje", "A", "A_linha", "B")
JPEG_Q = 90


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("amostra")
	ap.add_argument("pasta")
	a = ap.parse_args(argv)
	pr = Project.open(a.copia)
	with open(a.amostra, encoding="utf-8") as f:
		am = json.load(f)
	os.makedirs(os.path.join(a.pasta, "img"), exist_ok=True)
	cache = {}
	info = {}
	t0 = time.time()
	for pid, pc in sorted(am["pecas"].items()):
		p = pr.piece(pid)
		assert p.estado == "colocada" and list(p.celula) == list(pc["celula"]), (pid, p.estado, p.celula)
		reg = V.region3(pr, tuple(pc["celula"]))
		imgs = {v: V.compose(pr, reg, v, cache) for v in ("hoje", "A", "B")}
		imgs["A_linha"] = V.face_lines(pr, reg, imgs["A"], cache)
		d = os.path.join(a.pasta, "img", pid)
		os.makedirs(d, exist_ok=True)
		for v in VARIANTES:
			cv2.imwrite(os.path.join(d, f"{v}.jpg"), imgs[v], [cv2.IMWRITE_JPEG_QUALITY, JPEG_Q])
		dif = {v: float(np.mean(np.any(imgs[v] != imgs["hoje"], axis=2))) for v in ("A", "B")}
		info[pid] = {"regiao": list(reg), "tamanho": list(imgs["hoje"].shape[1::-1]), "frac_dif_hoje": dif}
		print(pid, reg, imgs["hoje"].shape, {k: round(x, 4) for k, x in dif.items()}, f"{time.time() - t0:.0f} s", flush=True)
	shutil.copyfile(a.amostra, os.path.join(a.pasta, "amostra.json"))
	with open(os.path.join(a.pasta, "imagens.json"), "w", encoding="utf-8", newline="\n") as f:
		json.dump({"criado": time.strftime("%Y-%m-%dT%H:%M:%S"), "escala": V.ESCALA, "dpi": V.DPI, "jpeg_q": JPEG_Q,
				   "sigma_b_mm": V.SIGMA_B_MM, "pecas": info}, f, ensure_ascii=False, indent=1)
	print("feito", len(info), f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
	sys.exit(main())
