"""Formas impossíveis num recorte: a régua da ronda «ajustes da face sem sombra» (2026-12-18).

Regra do Tiago: um lado de uma peça é reto, um buraco ou um encaixe, e nada mais. Um recorte que come um bocadinho da
peça (ou deixa um bico) cria formas que o cortante não faz. Este guião conta-as, sem saber onde está a verdade:

  estreitos   cavidades e espigões mais estreitos do que o cortante: o que um fecho / uma abertura com um disco de
              `DISCO_MM` de raio muda, em manchas com área ≥ `AREA_MM2` e fundura ≥ `FUNDO_MM`.
  curvas      troços côncavos a mais: ao longo do contorno alisado (`SIGMA_MM`), os troços em que a curva vira para
              dentro pelo menos `VIRA_GRAUS` deviam ser 2 por encaixe (os dois pescoços) e 1 por buraco; cada troço a
              mais é uma curva que muda de sentido onde não devia (um gancho, um entalhe).

Os limiares foram escolhidos nos 133 recortes pintados à mão pelo Tiago (a verdade de terreno): com eles os recortes
manuais dão 0 estreitos e 1 curva a mais em 133 peças. Nenhuma das medidas vê um troço inteiro deslocado (uma borda
que come 1 mm ao longo de 10 mm é lisa): isso só as arestas pintadas e os pares verde / laranja mostram.

uso (raiz do repo, PYTHONPATH=.):
  python -m tools.diagnostico.extracao.face_formas [--json saída.json] <pasta> [<pasta> ...]

Cada pasta tem ficheiros .pkl no formato do `segmentar.py` / `face_verificar.py final` (peças com `contour`) ou no da
cache das arestas pintadas (`<PPF_SCRATCH>/face_cache` de `face_verificar.py folhas`: mede a máscara `gt`).
Só lê; não escreve nada além do JSON pedido.
"""
import glob
import json
import os
import pickle
import sys

import cv2
import numpy as np

from src.leitura import shape

__all__ = ["estreitos", "curvas", "medir", "main"]

MM = 25.4 / 300
DISCO_MM = 0.7
AREA_MM2 = 0.5
FUNDO_MM = 0.4
SIGMA_MM = 0.3
PASSO_MM = 0.1
VIRA_GRAUS = 50.0


def estreitos(mask, mm=MM):
	"""Cavidades (`cav`) e espigões (`esp`) estreitos da máscara: lista de `(tipo, área mm², fundura mm, (x, y))`."""
	r = int(round(DISCO_MM / mm))
	k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
	m = np.pad((np.asarray(mask) > 0).astype(np.uint8), 3 * r)
	out = []
	for tipo, ref in (("cav", cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)), ("esp", m)):
		dif = (ref & ~m & 1) if tipo == "cav" else (m & ~cv2.morphologyEx(m, cv2.MORPH_OPEN, k) & 1)
		n, lab, st, cen = cv2.connectedComponentsWithStats(dif, connectivity=4)
		dt = cv2.distanceTransform(ref, cv2.DIST_L2, 5)
		for i in range(1, n):
			area = st[i, cv2.CC_STAT_AREA] * mm * mm
			fundo = float(dt[lab == i].max()) * mm
			if area >= AREA_MM2 and fundo >= FUNDO_MM:
				out.append((tipo, round(float(area), 2), round(fundo, 2), (float(cen[i][0]) - 3 * r, float(cen[i][1]) - 3 * r)))
	return out


def _trocos(mask, mm):
	"""Troços de curvatura de sinal constante do contorno alisado, com viragem total ≥ `VIRA_GRAUS` (convexo > 0)."""
	cs, _ = cv2.findContours((np.asarray(mask) > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	c = max(cs, key=cv2.contourArea).reshape(-1, 2).astype(float) * mm
	cc = np.vstack([c, c[:1]])
	d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cc, axis=0), axis=1))]
	s = np.arange(0, d[-1], PASSO_MM)
	p = np.c_[np.interp(s, d, cc[:, 0]), np.interp(s, d, cc[:, 1])]
	k = int(round(3 * SIGMA_MM / PASSO_MM))
	g = np.exp(-0.5 * (np.arange(-k, k + 1) * PASSO_MM / SIGMA_MM) ** 2)
	g /= g.sum()
	p = np.c_[[np.convolve(np.r_[v[-k:], v, v[:k]], g, "valid") for v in (p[:, 0], p[:, 1])]].T
	t = np.roll(p, -1, 0) - np.roll(p, 1, 0)
	ang = np.unwrap(np.arctan2(t[:, 1], t[:, 0]))
	vira = np.degrees(np.diff(np.r_[ang, ang[0] + np.sign(ang[-1] - ang[0]) * 2 * np.pi]))
	if vira.sum() < 0:
		vira = -vira
	sinal = np.sign(vira)
	ini = int(np.argmax(sinal != np.roll(sinal, 1)))
	vira, sinal, p = np.roll(vira, -ini), np.roll(sinal, -ini), np.roll(p, -ini, 0)
	partes = np.split(np.arange(len(vira)), np.flatnonzero(np.diff(sinal) != 0) + 1)
	fortes = [(float(vira[i].sum()), p[i[len(i) // 2]] / mm) for i in partes if abs(vira[i].sum()) >= VIRA_GRAUS]
	juntos = []
	for v, xy in fortes:
		if juntos and np.sign(juntos[-1][0]) == np.sign(v):
			juntos[-1] = (juntos[-1][0] + v, juntos[-1][1])
		else:
			juntos.append((v, xy))
	if len(juntos) > 1 and np.sign(juntos[0][0]) == np.sign(juntos[-1][0]):
		juntos = juntos[1:-1] + [(juntos[0][0] + juntos[-1][0], juntos[-1][1])]
	return juntos


def curvas(mask, mm=MM):
	"""Troços côncavos a mais do que a classe da peça pede: `(a mais, classe, [graus de cada troço côncavo])`,
	ou `None` se a forma não tem 4 cantos."""
	cs, _ = cv2.findContours((np.asarray(mask) > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	s = shape.analyse(max(cs, key=cv2.contourArea), mm)
	if not s.ok:
		return None
	conc = [round(v) for v, _ in _trocos(mask, mm) if v < 0]
	return len(conc) - (2 * s.cls.count("T") + s.cls.count("B")), s.cls, conc


def _pecas(pasta):
	for f in sorted(glob.glob(os.path.join(pasta, "*.pkl"))):
		with open(f, "rb") as fh:
			d = pickle.load(fh)
		nome = os.path.basename(f)[:-4]
		if isinstance(d, list):  # cache das arestas pintadas
			for r in d:
				yield r["pid"], r["gt"], MM
			continue
		for p in d["pieces"]:
			if (p.get("flags") or {}).get("sem_face"):
				continue
			c = np.int32(np.rint(np.asarray(p["contour"], float))).reshape(-1, 2)
			x, y, w, h = cv2.boundingRect(c)
			yield f"{nome}#{p['n']}", cv2.fillPoly(np.zeros((h + 2, w + 2), np.uint8), [c - [x - 1, y - 1]], 1), d.get("mm_per_px") or MM


def medir(pasta):
	"""Mede todas as peças de uma pasta: `{peças, sem_forma, estreitos: {peça: [...]}, curvas: {peça: (...)}}`."""
	res = {"pecas": 0, "sem_forma": [], "estreitos": {}, "curvas": {}}
	for pid, mask, mm in _pecas(pasta):
		res["pecas"] += 1
		e = estreitos(mask, mm)
		if e:
			res["estreitos"][pid] = [(t, a, f) for t, a, f, _ in e]
		c = curvas(mask, mm)
		if c is None:
			res["sem_forma"].append(pid)
		elif c[0] > 0:
			res["curvas"][pid] = c
	return res


def main(argv):
	saida = None
	if argv[:1] == ["--json"]:
		saida, argv = argv[1], argv[2:]
	if not argv:
		print(__doc__)
		return 2
	tudo = {}
	for pasta in argv:
		r = tudo[pasta] = medir(pasta)
		cav = sum(t == "cav" for v in r["estreitos"].values() for t, _, _ in v)
		esp = sum(t == "esp" for v in r["estreitos"].values() for t, _, _ in v)
		print(f"{pasta}: peças {r['pecas']} | sem 4 cantos {len(r['sem_forma'])} | estreitos: {cav} cavidades + {esp} espigões em "
			  f"{len(r['estreitos'])} peças | curvas a mais: {sum(v[0] for v in r['curvas'].values())} em {len(r['curvas'])} peças")
		for pid, v in sorted(r["estreitos"].items()):
			print("   estreito", pid, v)
		for pid, v in sorted(r["curvas"].items()):
			print("   curva   ", pid, v)
	if saida:
		with open(saida, "w", encoding="utf-8") as f:
			json.dump(tudo, f, indent=1, ensure_ascii=False)
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
