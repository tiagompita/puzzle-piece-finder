"""Ronda 2026-12-02 «sombra»: peças comuns às fases F0–F3 (plano ``privado/prompts/2026-12-02-sombra-plano.md``).

Só leitura: o projeto é sempre uma cópia (``tools/diagnostico/gui/guarda.py``); as imagens dos scans só se leem, a partir
do checkout principal (``IMAGENS_ROOT``: os dados ignorados pelo git só existem lá). Nada em ``src/``.

* divisão afinação / validação por folha (§3 do plano, fixada no commit a519045);
* medição da face por ponto (§2.1): perfil Lab ao longo da normal do contorno do índice; a face é o último ponto, vindo
  de dentro, com ΔE ≤ 18 à cor mediana da faixa interior local de 0,5–1,5 mm (relativa à face: primeiro estima-se a face
  com a faixa a 2–3 mm dentro do contorno, depois refaz-se com a faixa a 0,5–1,5 mm dessa face; a faixa relativa ao
  contorno cairia dentro da sombra nos lados S/O); o ponto conta se a faixa for clara (L* ≥ 75) e uniforme (RMS do ΔE
  ≤ 6) e se de +1,0 a +1,5 mm fora do contorno houver papel (distância Lab ponderada ao fundo do ``segment_scan`` ≤ 28);
* ``outside_ok`` (§2.4) por ponto do ``Shape.c`` (1200 pontos, mm, referencial do scan): False quando, ao longo da
  normal para fora até 1,5 mm, há outra peça da folha, a faixa branca ou o bordo da imagem;
* contorno de encaixe derivado (§1): cada ponto recua ``w(φ)·outside_ok + δ`` ao longo da normal para dentro (normais
  suavizadas como :func:`src.encaixe.fit.eroded_sides`), lados alinhados aos do índice por ``corner_dist``.
"""
import json
import math
import os
import pickle
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)
IMAGENS_ROOT = os.environ.get("PPF_IMAGENS_ROOT", "E:/Projects/puzzle_piece_finder")
SCRATCH = os.environ.get("PPF_SCRATCH") or os.path.join(os.environ.get("TEMP", "."), "ppf_sombra")
OUT_DOCS = os.path.join(ROOT, "docs", "diagnostico", "sombra")

from src.encaixe import fit  # noqa: E402
from src.leitura.shape import analyse, corner_dist  # noqa: E402
from src.leitura import segmentation as SEG  # noqa: E402

__all__ = ["AFINACAO", "VALIDACAO", "parte_de", "N_SECT", "medir_contorno", "ler_folha", "normais_px", "normais_mm",
		   "outside_ok", "contorno_derivado", "recuo_no_raio", "lados_derivados", "simples", "wfun_de", "sector_de"]

# §3 do plano (fixado em a519045)
AFINACAO = ("S0005", "S0006", "S0027", "S0030", "S0031", "S0034", "S0035", "S0038", "S0039",
			"S0009", "S0011", "S0013", "S0015", "S0017", "S0019", "S0021", "S0023",
			"S0024", "S0026", "S0001", "S0003")
VALIDACAO = ("S0007", "S0008", "S0028", "S0029", "S0032", "S0033", "S0036", "S0037", "S0040",
			 "S0010", "S0012", "S0014", "S0016", "S0018", "S0020", "S0022",
			 "S0025", "S0002", "S0004")


def parte_de(scan_id: str) -> str:
	if scan_id in AFINACAO:
		return "afinacao"
	if scan_id in VALIDACAO:
		return "validacao"
	return "prospetivo"


# §2.1
DE_FACE = 18.0
L_CLARA = 75.0
DE_UNIF = 6.0
PAPEL_THR = 28.0                 # = threshold de segment_scan
T_IN, T_OUT, T_STEP = -3.0, 1.5, 0.05
BAND0 = (-3.0, -2.0)
BAND1 = (1.5, 0.5)               # faixa = [face - 1,5, face - 0,5]
PAPEL_T = (1.0, 1.5)
N_SECT = 16
OUT_MM = 1.5                     # alcance do outside_ok


def sector_de(phi_deg):
	return (np.round(np.asarray(phi_deg) / (360.0 / N_SECT)).astype(int)) % N_SECT


def normais_px(c, k=7):
	"""Normais para fora de um contorno fechado denso (px; como ``d1201r_sombra.normals``)."""
	c = np.asarray(c, float)
	cs = np.stack([np.convolve(np.r_[c[-k:, i], c[:, i], c[:k, i]], np.ones(2 * k + 1) / (2 * k + 1), "same")[k:-k] for i in range(2)], 1)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
	n = np.stack([t[:, 1], -t[:, 0]], 1)
	if np.mean(np.sum((c - c.mean(0)) * n, 1)) < 0:
		n = -n
	return n


def normais_mm(c):
	"""Normais para fora do ``Shape.c`` com a suavização de :func:`src.encaixe.fit.eroded_sides`."""
	c = np.asarray(c, float)
	cs = fit._smooth_closed(c, fit.ERODE_SMOOTH_SIGMA)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
	n = np.stack([t[:, 1], -t[:, 0]], 1)
	if np.mean(np.sum((c - c.mean(0)) * n, 1)) < 0:
		n = -n
	return n


def ler_folha(sc: dict) -> dict:
	"""Imagem de uma folha: Lab float (L 0..100), mapa de distância ao fundo (escala do ``segment_scan``), faixa branca."""
	fp = sc["file"] if os.path.isabs(sc["file"]) else os.path.join(IMAGENS_ROOT, sc["file"])
	bgr = cv2.imread(fp, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
	if bgr is None:
		raise FileNotFoundError(fp)
	mmpp = 25.4 / float(sc["dpi"])
	lab = cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
	lab8 = cv2.cvtColor(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), cv2.COLOR_RGB2LAB).astype(np.float32)
	bg = SEG._rim_background(lab8, mmpp)
	wts = np.asarray(SEG._SCAN_LAB_WEIGHTS, np.float32)
	D = np.sqrt((((lab8 - np.asarray(bg, np.float32)) ** 2) * wts).sum(-1)).astype(np.float32)
	open_px = SEG._odd_kernel(0.42, mmpp)
	close_px = SEG._odd_kernel(0.76, mmpp)
	thr = SEG._scan_open_mask(lab8, bg, PAPEL_THR, open_px)
	thr = cv2.morphologyEx(thr, cv2.MORPH_CLOSE, np.ones((close_px, close_px), np.uint8))
	strip, _ = SEG._frame_strip_mask(lab8, thr)
	return {"lab": lab, "D": D, "strip": (strip > 0) if strip is not None else None, "shape": bgr.shape[:2], "mmpp": mmpp,
			"bg": [float(x) for x in bg], "bgr": bgr}


def _first_from(bad, start):
	"""Índice do primeiro ``bad`` em cada linha a partir de ``start`` (len se nenhum)."""
	n, T = bad.shape
	idx = np.arange(T)[None]
	b2 = bad & (idx >= start[:, None])
	any_ = b2.any(1)
	return np.where(any_, b2.argmax(1), T)


def medir_contorno(folha: dict, c_px) -> dict:
	"""Medição §2.1 em cada ponto de ``c_px`` (contorno do índice, px do scan). Devolve ``phi`` (graus, normal para
	fora, 0 = E, 90 = S), ``off`` (contorno − face, mm; NaN onde não mede), ``valid`` e o porquê das quedas."""
	lab, D, mmpp = folha["lab"], folha["D"], folha["mmpp"]
	c = np.asarray(c_px, float).reshape(-1, 2)
	n = normais_px(c)
	ts = np.arange(T_IN, T_OUT + 1e-9, T_STEP)
	X = (c[:, None, 0] + n[:, None, 0] * ts[None] / mmpp).astype(np.float32)
	Y = (c[:, None, 1] + n[:, None, 1] * ts[None] / mmpp).astype(np.float32)
	S = cv2.remap(lab, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
	Dd = cv2.remap(D, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=999.0)
	T = len(ts)
	i_b0 = (ts >= BAND0[0] - 1e-9) & (ts <= BAND0[1] + 1e-9)
	ref0 = np.median(S[:, i_b0], 1)
	ok0 = np.linalg.norm(S - ref0[:, None], axis=-1) <= DE_FACE
	s0 = np.full(len(c), int(np.argmin(np.abs(ts - BAND0[1]))))
	f0 = _first_from(~ok0, s0) - 1
	val = (f0 >= s0) & (f0 < T - 1) & ok0[np.arange(len(c)), s0]
	face0 = ts[np.clip(f0, 0, T - 1)]
	lo, hi = face0 - BAND1[0], face0 - BAND1[1]
	m1 = (ts[None] >= lo[:, None] - 1e-9) & (ts[None] <= hi[:, None] + 1e-9)
	Sb = np.where(m1[..., None], S, np.nan)
	with np.errstate(all="ignore"):
		ref1 = np.nanmedian(Sb, 1)
		de_b = np.linalg.norm(Sb - ref1[:, None], axis=-1)
		spread = np.sqrt(np.nanmean(de_b ** 2, 1))
	ref1 = np.where(np.isfinite(ref1), ref1, 0)
	ok1 = np.linalg.norm(S - ref1[:, None], axis=-1) <= DE_FACE
	s1 = np.clip(np.searchsorted(ts, face0 - 1.0), 0, T - 1)
	f1 = _first_from(~ok1, s1) - 1
	face1 = ts[np.clip(f1, 0, T - 1)]
	clara = ref1[:, 0] >= L_CLARA
	unif = spread <= DE_UNIF
	i_p = (ts >= PAPEL_T[0] - 1e-9) & (ts <= PAPEL_T[1] + 1e-9)
	papel = (Dd[:, i_p] <= PAPEL_THR).all(1)
	achou = (f1 >= s1) & (f1 < T - 1)
	valid = val & achou & clara & unif & papel
	phi = np.degrees(np.arctan2(n[:, 1], n[:, 0])) % 360.0
	off = np.where(valid, -face1, np.nan)
	return {"phi": phi.astype(np.float32), "off": off.astype(np.float32), "valid": valid, "xy": c.astype(np.float32),
			"n": n.astype(np.float32), "face_t": face1.astype(np.float32),
			"quedas": {"sem_face0": int((~val).sum()), "escura": int((val & ~clara).sum()), "nao_uniforme": int((val & clara & ~unif).sum()),
					   "sem_papel": int((val & clara & unif & ~papel).sum()), "sem_face1": int((val & clara & unif & papel & ~achou).sum())}}


def outside_ok(c_mm, n_out, mmpp, own_label, labels, strip, shape_hw):
	"""§2.4: True onde, até ``OUT_MM`` ao longo da normal para fora, só há papel (nem outra peça, nem faixa, nem bordo)."""
	c = np.asarray(c_mm, float) / mmpp
	H, W = shape_hw
	ok = np.ones(len(c), bool)
	for t in np.arange(0.3, OUT_MM + 1e-9, 0.3):
		p = c + n_out * (t / mmpp)
		xi, yi = np.round(p[:, 0]).astype(int), np.round(p[:, 1]).astype(int)
		inside = (xi >= 0) & (yi >= 0) & (xi < W) & (yi < H)
		ok &= inside
		xi, yi = np.clip(xi, 0, W - 1), np.clip(yi, 0, H - 1)
		lb = labels[yi, xi]
		ok &= (lb == 0) | (lb == own_label)
		if strip is not None:
			ok &= ~strip[yi, xi]
	return ok


def _smooth_circ(v, sigma):
	if sigma <= 0:
		return v
	k = int(3 * sigma) + 1
	x = np.arange(-k, k + 1)
	g = np.exp(-0.5 * (x / sigma) ** 2)
	g /= g.sum()
	return np.convolve(np.r_[v[-k:], v, v[:k]], g, "same")[k:-k]


def wfun_de(curva):
	"""Interpolação circular linear de uma curva de ``N_SECT`` valores (centros a k·22,5°), mm, ≥ 0."""
	cv = np.clip(np.asarray(curva, float), 0.0, None)

	def f(phi):
		x = (np.asarray(phi, float) % 360.0) / (360.0 / N_SECT)
		i0 = np.floor(x).astype(int) % N_SECT
		a = x - np.floor(x)
		return cv[i0] * (1 - a) + cv[(i0 + 1) % N_SECT] * a
	return f


GRID_DERIV_MM = 0.02


def contorno_derivado(c_mm, n_out, w_ponto, delta, sigma=fit.ERODE_SMOOTH_SIGMA):
	"""Recua cada ponto ``w_ponto + delta`` mm ao longo da normal para dentro (desvio suavizado ao longo do contorno).

	Implementação (decisão de engenharia da F1, 2026-12-02, depois de ver as imagens): o recuo ponto a ponto ao longo da
	normal (o de :func:`src.encaixe.fit.eroded_sides`) dava laços nos cantos convexos mais apertados do que o recuo (≈ 1,3–1,6 mm
	nos cantos S/O) e o contorno deixava de ser simples. Aqui a região derivada = silhueta MENOS a região varrida pelos
	recuos (cada quadrilátero entre dois pontos consecutivos do contorno e as pontas dos seus recuos), numa grelha de
	0,02 mm, e o contorno exterior dessa região: num troço liso é exatamente o recuo ao longo da normal, num canto convexo
	o laço fica dentro da região varrida (canto vivo, sem laço). Uma 1.ª versão com discos de raio ``d_i`` recuava a mais
	onde ``d`` varia (efeito de máximo entre pontos vizinhos: −0,11 mm de mediana no lado O na afinação) e foi trocada."""
	c = np.asarray(c_mm, float)
	n_out = np.asarray(n_out, float)
	d = np.clip(_smooth_circ(np.asarray(w_ponto, float), sigma) + float(delta), 0.0, None)
	tip = c - n_out * d[:, None]
	g = GRID_DERIV_MM
	o = c.min(0) - 1.0
	W, H = (np.ceil((c.max(0) + 1.0 - o) / g).astype(int) + 1)
	sh = 4
	q = np.round((c - o) / g * (1 << sh)).astype(np.int32)
	qt = np.round((tip - o) / g * (1 << sh)).astype(np.int32)
	M = np.zeros((H, W), np.uint8)
	cv2.fillPoly(M, [q], 1, cv2.LINE_8, shift=sh)
	R = np.zeros((H, W), np.uint8)
	n = len(c)
	for i in range(n):
		k = (i + 1) % n
		if d[i] <= 0 and d[k] <= 0:
			continue
		quad = np.array([q[i], q[k], qt[k], qt[i]], np.int32)
		cv2.fillPoly(R, [quad], 1, cv2.LINE_8, shift=sh)
	E = (M > 0) & (R == 0)
	cs, _ = cv2.findContours(E.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	cc = max(cs, key=cv2.contourArea).reshape(-1, 2).astype(float)
	return cc * g + o


def recuo_no_raio(c_der_mm, pts_mm, n_out, t_max=3.0, step=0.02):
	"""Distância (mm), ao longo de ``-n_out`` a partir de cada ponto de ``pts_mm``, até entrar na região do contorno
	``c_der_mm`` (o contorno de encaixe no mesmo raio da medição da face). NaN se não entrar até ``t_max``."""
	c = np.asarray(c_der_mm, float)
	g = GRID_DERIV_MM
	o = np.minimum(c.min(0), np.asarray(pts_mm).min(0)) - 1.0
	W, H = (np.ceil((np.maximum(c.max(0), np.asarray(pts_mm).max(0)) + 1.0 - o) / g).astype(int) + 1)
	M = np.zeros((H, W), np.uint8)
	cv2.fillPoly(M, [np.round((c - o) / g * 16).astype(np.int32)], 1, cv2.LINE_8, shift=4)
	ts = np.arange(0.0, t_max + 1e-9, step)
	P = np.asarray(pts_mm, float)[:, None] - np.asarray(n_out, float)[:, None] * ts[None, :, None]
	xi = np.clip(np.round((P[..., 0] - o[0]) / g).astype(int), 0, W - 1)
	yi = np.clip(np.round((P[..., 1] - o[1]) / g).astype(int), 0, H - 1)
	ins = M[yi, xi] > 0
	k = ins.argmax(1)
	return np.where(ins.any(1), ts[k], np.nan)


def simples(c, n=300):
	"""Polígono fechado sem auto-interseções (reamostrado a ``n`` pontos; segmentos não adjacentes)."""
	c = np.asarray(c, float)
	idx = np.linspace(0, len(c), n, endpoint=False).astype(int)
	p = c[idx]
	q = np.roll(p, -1, 0)
	A, B = p[:, None], q[:, None]
	Cc, Dd = p[None], q[None]

	def cross(o, a, b):
		return (a[..., 0] - o[..., 0]) * (b[..., 1] - o[..., 1]) - (a[..., 1] - o[..., 1]) * (b[..., 0] - o[..., 0])
	d1, d2 = cross(A, B, Cc), cross(A, B, Dd)
	d3, d4 = cross(Cc, Dd, A), cross(Cc, Dd, B)
	inter = (d1 * d2 < 0) & (d3 * d4 < 0)
	i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
	adj = (np.abs(i - j) <= 1) | (np.abs(i - j) == n - 1)
	return not bool((inter & ~adj).any())


def lados_derivados(shape, cand):
	"""Lados do contorno ``cand`` (mm) alinhados aos de ``shape`` (como :func:`src.encaixe.fit.eroded_sides`); com o motivo da
	queda (None = ok)."""
	if cand is None:
		return None, "vazio"
	sh2 = analyse(cand, 1.0)
	if not sh2.ok:
		return None, "sem_4_cantos"
	k = corner_dist(shape, sh2)[1]
	sides = [sh2.sides[(i + k) % 4] for i in range(4)]
	if [s.kind for s in sides] != [s.kind for s in shape.sides]:
		return None, "classe_mudou"
	if not simples(cand):
		return None, "nao_simples"
	return sides, None


def guardar_json(fp, obj):
	os.makedirs(os.path.dirname(fp), exist_ok=True)
	with open(fp, "w", encoding="utf-8", newline="\n") as f:
		json.dump(obj, f, ensure_ascii=False, indent=1, default=_def)
		f.write("\n")


def _def(o):
	if isinstance(o, (np.integer,)):
		return int(o)
	if isinstance(o, (np.floating,)):
		return None if not math.isfinite(float(o)) else float(o)
	if isinstance(o, np.ndarray):
		return o.tolist()
	if isinstance(o, (np.bool_,)):
		return bool(o)
	return str(o)


def ler_pickle(fp):
	with open(fp, "rb") as f:
		return pickle.load(f)


def gravar_pickle(fp, obj):
	os.makedirs(os.path.dirname(fp), exist_ok=True)
	with open(fp, "wb") as f:
		pickle.dump(obj, f, protocol=4)
