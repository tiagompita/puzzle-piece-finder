"""Validação humana dos recortes (2026-12-10, pedido do Tiago): uma ronda de peças difíceis no Diagnóstico, cada uma
mostrada como o tabuleiro a desenha (o corte traçado, :func:`src.desenho.sombra.face_by_shift`), com a resposta «Bem recortada»
/ «Mal recortada» / «Não sei». Uma peça mal recortada corrige-se no «Corrigir recorte» e o contorno manual do Tiago passa
a ser a verdade de terreno dessa peça (a base para afinar o corte automático).

Ficheiros do projeto (fora do log e do git, como os da validação das juntas):

* ``validacao_recortes/amostra.json``: ``{formato, criado, criterio, pecas: [{pid, dificuldade, motivos}]}``, escrito
  por :func:`gerar_amostra` (as peças colocadas sem contorno manual mais difíceis de recortar: muito detalhe junto ao
  corte e cor parecida com o fundo verde);
* ``validacao_recortes.jsonl``: só acrescentar, ``{formato, t, pid, resposta}`` com ``resposta`` em
  :data:`RESPOSTAS` ou ``null`` (o desfazer); a última linha de cada peça ganha.

Nada aqui toca no log, no índice nem no tabuleiro.
"""
import json
import os
import time
from typing import Optional

import cv2
import numpy as np

__all__ = ["FORMATO", "RESPOSTAS", "N_AMOSTRA", "pasta", "amostra_path", "ficheiro", "ler_amostra", "dificuldade",
		   "gerar_amostra", "respostas", "responder", "estado", "imagem", "imagem_de"]

FORMATO = 1
RESPOSTAS = ("bem", "mal", "nao_sei")
N_AMOSTRA = 50
BAND_MM = 1.5            # dificuldade: a faixa junto ao corte (dentro da face)
FRAC_ZONAS = 0.5         # metade da amostra repartida igualmente pelas zonas da arte do perfil, o resto pela pontuação


def pasta(project) -> str:
	return project.p("validacao_recortes")


def amostra_path(project) -> str:
	return os.path.join(pasta(project), "amostra.json")


def ficheiro(project) -> str:
	return project.p("validacao_recortes.jsonl")


def ler_amostra(project) -> Optional[dict]:
	try:
		with open(amostra_path(project), encoding="utf-8") as f:
			d = json.load(f)
	except (OSError, ValueError):
		return None
	if not isinstance(d, dict) or not isinstance(d.get("pecas"), list):
		return None
	return d


def _face(project, pid: str):
	"""``(rgba, mmpp, face_bool)`` da peça como o tabuleiro a desenha (alfa de :func:`src.desenho.render.piece_ready`), ou None."""
	from src.desenho import render as R
	rd = R.piece_ready(project, pid)
	if rd is None:
		return None
	return rd[0], float(rd[3]), rd[0][..., 3] > 127


def dificuldade(project, pid: str) -> Optional[dict]:
	"""``{score, detalhe, verde}`` de uma peça: ``detalhe`` = gradiente médio de L* na faixa de ``BAND_MM`` junto ao corte
	(muito detalhe = a fronteira confunde-se com a arte); ``verde`` = fração dessa faixa com cor do papel verde (a arte
	parece-se com o fundo). ``score`` = ``detalhe / 20 + verde * 2`` (dois termos de grandeza parecida no projeto)."""
	f = _face(project, pid)
	if f is None:
		return None
	rgba, mm, a = f
	if a.sum() < 100:
		return None
	d = cv2.distanceTransform(a.astype(np.uint8), cv2.DIST_L2, 5) * mm
	band = a & (d <= BAND_MM)
	if band.sum() < 50:
		return None
	lab = cv2.cvtColor(np.ascontiguousarray(rgba[..., :3]).astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
	L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
	gx = cv2.Sobel(L, cv2.CV_32F, 1, 0, ksize=3)
	gy = cv2.Sobel(L, cv2.CV_32F, 0, 1, ksize=3)
	g = np.hypot(gx, gy)
	hue = np.degrees(np.arctan2(B, A)) % 360.0
	verde = float(((A < -8) & (hue >= 110) & (hue <= 200))[band].mean())
	detalhe = float(g[band].mean())
	return {"score": round(detalhe / 20.0 + verde * 2.0, 4), "detalhe": round(detalhe, 2), "verde": round(verde, 3)}


def gerar_amostra(project, n: int = N_AMOSTRA, progress=None) -> dict:
	"""Escolhe as ``n`` peças colocadas mais difíceis (sem contorno manual: essas já são verdade) e grava a amostra."""
	from src.desenho import render as R
	cand = sorted(pid for pid, p in project.pieces.items() if p.estado == "colocada" and not R.has_aresta(project, pid))
	notas = []
	for i, pid in enumerate(cand):
		r = dificuldade(project, pid)
		if r is not None:
			notas.append((r["score"], pid, r))
		if progress and i % 100 == 0:
			progress(i, len(cand))
	notas.sort(key=lambda x: -x[0])
	# as mais difíceis de cada zona da arte do perfil (só pela pontuação seriam quase todas da mesma zona): metade da
	# amostra repartida igualmente pelas zonas, o resto pela pontuação geral
	escolha, usados = [], set()
	zonas = [z for z, v in project.profile.zones().items() if isinstance(v, dict) and v.get("rows")] \
		if project.profile.has_zone_rows() else []
	if zonas:
		q = int(n * FRAC_ZONAS) // len(zonas)
		zona = {pid: project.profile.zone_of(*project.piece(pid).celula) for _, pid, _ in notas}
		for z in zonas:
			for t in [t for t in notas if zona[t[1]] == z][:q]:
				escolha.append(t)
				usados.add(t[1])
	for t in notas:
		if len(escolha) >= n:
			break
		if t[1] not in usados:
			escolha.append(t)
			usados.add(t[1])
	escolha.sort(key=lambda x: -x[0])
	pecas = []
	for score, pid, r in escolha[:n]:
		mot = []
		if r["verde"] >= 0.15:
			mot.append("cor parecida com o fundo")
		if r["detalhe"] >= 20:
			mot.append("muito detalhe junto ao corte")
		pecas.append({"pid": pid, "dificuldade": score, "detalhe": r["detalhe"], "verde": r["verde"], "motivos": mot})
	d = {"formato": FORMATO, "criado": time.strftime("%Y-%m-%dT%H:%M:%S"),
		 "criterio": f"as {n} mais difíceis de {len(notas)} colocadas sem contorno manual (detalhe/20 + verde*2, faixa {BAND_MM} mm), metade repartida pelas zonas {FRAC_ZONAS}",
		 "pecas": pecas}
	os.makedirs(pasta(project), exist_ok=True)
	from src.projeto.state import write_atomic

	def w(tmp):
		with open(tmp, "w", encoding="utf-8") as f:
			json.dump(d, f, ensure_ascii=False, indent=1)
	write_atomic(amostra_path(project), w)
	return d


def respostas(project) -> dict:
	"""``{pid: resposta}`` em vigor (a última linha ganha; ``null`` apaga); linhas partidas saltadas."""
	out = {}
	try:
		with open(ficheiro(project), "rb") as f:
			data = f.read()
	except OSError:
		return out
	for raw in data.split(b"\n"):
		if not raw.strip():
			continue
		try:
			d = json.loads(raw)
		except ValueError:
			continue
		if not isinstance(d, dict) or d.get("formato") != FORMATO or not isinstance(d.get("pid"), str):
			continue
		r = d.get("resposta")
		if r in RESPOSTAS:
			out[d["pid"]] = r
		elif r is None:
			out.pop(d["pid"], None)
	return out


def responder(project, pid: str, resposta) -> dict:
	"""Grava a resposta de ``pid`` (da amostra); devolve ``{pid, resposta, anterior}``. O chamador serializa as escritas."""
	am = ler_amostra(project)
	if am is None or pid not in {x["pid"] for x in am["pecas"]}:
		raise ValueError("peça fora da amostra de recortes")
	if resposta is not None and resposta not in RESPOSTAS:
		raise ValueError(f"resposta deve ser uma de {RESPOSTAS}")
	anterior = respostas(project).get(pid)
	from src.interface.validacao import _append_line
	_append_line(ficheiro(project), {"formato": FORMATO, "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": pid,
									  "resposta": resposta})
	return {"pid": pid, "resposta": resposta, "anterior": anterior}


def estado(project) -> dict:
	"""``GET /api/validacao_recortes``: a amostra com a resposta e o saco · nº de cada peça, se já tem contorno manual, e
	o progresso. Sem amostra: ``{amostra: False}``."""
	from src.desenho import render as R
	am = ler_amostra(project)
	if am is None:
		return {"amostra": False}
	st = respostas(project)
	itens = []
	for x in am["pecas"]:
		pid = x["pid"]
		p = project.pieces.get(pid)
		itens.append({"pid": pid, "lote": None if p is None else p.lote, "n_no_lote": None if p is None else p.n_no_lote,
					  "celula": None if p is None or p.celula is None else list(p.celula), "motivos": x.get("motivos") or [],
					  "resposta": st.get(pid), "manual": bool(p is not None and R.has_aresta(project, pid))})
	feitas = sum(1 for it in itens if it["resposta"] is not None)
	falta = next((it["pid"] for it in itens if it["resposta"] is None), None)
	return {"amostra": True, "criado": am.get("criado"), "itens": itens,
			"progresso": {"n": len(itens), "feitas": feitas, "mal": sum(1 for it in itens if it["resposta"] == "mal"),
						  "corrigidas": sum(1 for it in itens if it["resposta"] == "mal" and it["manual"]),
						  "primeira_sem_resposta": falta, "acabou": bool(itens) and falta is None}}


def imagem(project, pid: str, alvo_px: int = 520) -> bytes:
	"""JPEG: à esquerda o scan com o corte (laranja) por cima, à direita a peça como fica no tabuleiro sobre cinzento."""
	f = _face(project, pid)
	if f is None:
		raise ValueError(f"{pid}: sem imagem")
	return imagem_de(project, pid, f[0], alvo_px=alvo_px)


def imagem_de(project, pid: str, rgba: np.ndarray, alvo_px: int = 520, fundo=(70, 70, 70)) -> bytes:
	"""JPEG de um desenho ``rgba`` da peça (o recorte do scan com outro alfa): à esquerda o scan com a linha do corte
	(laranja), à direita a peça recortada sobre ``fundo`` (RGB). Usado também pela votação (:mod:`src.interface.recortes_voto`)."""
	from src.desenho import overrides as OV
	a = rgba[..., 3] > 127
	p = project.piece(pid)
	x0, y0 = int(p.bbox[0]), int(p.bbox[1])
	h, w = a.shape
	rgb = OV.load_scan_rgb(project, p.scan_id)
	m = 25
	X0, Y0 = max(0, x0 - m), max(0, y0 - m)
	X1, Y1 = min(rgb.shape[1], x0 + w + m), min(rgb.shape[0], y0 + h + m)
	scan = np.ascontiguousarray(rgb[Y0:Y1, X0:X1, ::-1])
	# 2026-12-14: tudo ampliado primeiro (scan, cor e alfa, com interpolação suave) e a linha desenhada já no tamanho
	# final: antes a linha e o alfa eram ampliados depois de desenhados e ficavam aos quadradinhos
	s = alvo_px / max(scan.shape[:2])
	itp = cv2.INTER_AREA if s < 1 else cv2.INTER_LANCZOS4
	f2 = lambda im: cv2.resize(im, None, fx=s, fy=s, interpolation=itp)
	bgr = tuple(int(v) for v in fundo[::-1])
	pad = lambda im, val: cv2.copyMakeBorder(im, y0 - Y0, Y1 - y0 - h, x0 - X0, X1 - x0 - w, cv2.BORDER_CONSTANT, value=val)
	from src.desenho.render import _fill_transparent
	cheio = _fill_transparent(rgba, 4.0)                 # a cor da peça por baixo da borda (sem franja de papel)
	al = f2(pad(np.ascontiguousarray(rgba[..., 3]), 0)).astype(np.float32)[..., None] / 255.0
	cor = f2(pad(np.ascontiguousarray(cheio[..., :3][..., ::-1]), bgr)).astype(np.float32)
	tab = (cor * al + np.array(bgr, np.float32) * (1 - al)).astype(np.uint8)
	big = f2(scan)
	cs, _ = cv2.findContours((al[..., 0] > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	cv2.drawContours(big, cs, -1, (0, 160, 255), max(1, int(round(s / 2))), cv2.LINE_AA)
	out = np.hstack([big, np.full((big.shape[0], 10, 3), 255, np.uint8), tab])
	ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 88])
	return buf.tobytes()
