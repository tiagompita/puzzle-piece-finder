"""Corte aprendido com os recortes manuais do Tiago (2026-12-14, decisão do Tiago: só como opção em «Escolher
recortes»; nada no tabuleiro o usa enquanto ``calibration.desenho.aprendido`` não estiver no perfil).

Cada recorte manual com aresta pintada (:func:`src.desenho.overrides.latest_arestas`) dá um exemplo: a silhueta automática da
altura (``auto_contour_px``) e a aresta que o Tiago deixou (``aresta_px``). Numa faixa à volta da borda da silhueta
(de :data:`FORA_MM` para fora a :data:`DENTRO_MM` para dentro) cada píxel do scan leva a etiqueta «é peça» / «não é»
e um vetor de sinais (distância à borda, direção da normal, cor, cor contra o interior da peça, variação da
luminosidade ao longo da normal, ...). Uma floresta aleatória (``cv2.ml.RTrees``, sem dependência nova) aprende a
probabilidade; numa peça nova a máscara é probabilidade > 0,5, alisada, a maior componente, dentro da silhueta lida.

Medido em validação cruzada por peça nos 100 recortes de 2026-12-14 (``tools/diagnostico/recorte_aprendido``):
distância média à aresta do Tiago 0,140 → 0,083 mm. Viés: são peças que ele escolheu corrigir.

O modelo treina-se uma vez (``projects/<id>/render/recorte_aprendido.yml`` + ``.json``) e só volta a treinar-se a
pedido (``python -m src.desenho.recorte_aprendido --project P --treinar``): os desenhos votados não mudam a meio da ronda.
As peças com recorte manual nunca são desenhadas por aqui (o contorno manual é a verdade de terreno).
"""
import json
import os
import threading
import time
from collections import OrderedDict
from typing import Optional

import cv2
import numpy as np

from src.projeto.npz import read_npz

__all__ = ["papel_do_perfil", "VERSAO", "MIN_EXEMPLOS", "FORA_MM", "DENTRO_MM", "ligado", "exemplos", "pode", "modelo_path", "meta",
		   "pronto", "ident", "treinar", "treinar_em_fundo", "a_treinar", "sinais", "prever", "mascara_de", "mascara_desenho",
		   "forma",
		   "formas_path", "shapes_path", "guardar_formas", "forget"]

VERSAO = "aprendido-2"       # 2: a regra de mostrar a orla já não corta antes do corte aprendido (2026-12-15)
MIN_EXEMPLOS = 20        # com menos recortes manuais do que isto não se treina
FORA_MM = 0.4            # a faixa: até aqui para fora da borda da silhueta lida ...
DENTRO_MM = 2.6          # ... e até aqui para dentro (mais fundo é sempre peça)
MARGEM_PX = 30           # janela do scan à volta da peça
AMOSTRAS = 1200          # píxeis da faixa por exemplo no treino
ARVORES = 25
FUNDURA = 10
MIN_FOLHA = 20
VARS_ATIVAS = 5
SIGMA_PX = 1.0           # alisamento da probabilidade
SCANS_N = 2              # folhas em memória
GUARDAR_CADA = 150       # contornos novos do desenho entre duas gravações da cache em disco

_lock = threading.Lock()
_scans: "OrderedDict[tuple, np.ndarray]" = OrderedDict()
_modelos: dict = {}      # caminho -> (mtime_ns, modelo)
_metas: dict = {}        # caminho da ficha -> ((tamanho, mtime_ns), ficha)
_treinos: dict = {}      # caminho -> Thread
_falhas: set = set()     # caminhos cujo treino falhou nesta execução (não se repete sozinho)


def ligado(project) -> bool:
	"""``calibration.desenho.aprendido`` do perfil: o desenho do tabuleiro usa o corte aprendido (2026-12-15, decisão
	do Tiago; só tem efeito com o modelo treinado) e as vistas de «Escolher recortes» ligam-no no seu nível."""
	cal = getattr(project.profile, "calibration", None) or {}
	return bool((cal.get("desenho") or {}).get("aprendido"))


def exemplos(project) -> list:
	"""``[(pid, linha)]``: os recortes manuais com aresta pintada, feitos sobre a folha em que a peça vive, com a
	silhueta automática da altura."""
	from src.desenho import overrides as OV
	out = []
	for pid, o in sorted(OV.latest_arestas(project).items()):
		p = project.pieces.get(pid)
		if p is None or p.scan_id != o.get("scan_id") or not o.get("auto_contour_px") or not o.get("aresta_px"):
			continue
		out.append((pid, o))
	return out


def pode(project) -> bool:
	return len(exemplos(project)) >= MIN_EXEMPLOS


def modelo_path(project) -> str:
	return os.path.join(project.p("render"), "recorte_aprendido.yml")


def meta(project) -> Optional[dict]:
	"""A ficha do modelo (None sem ela). Memorizada pelo tamanho e data do ficheiro: entra em chaves de cache que se
	pedem por peça (:func:`ident`)."""
	fp = os.path.abspath(modelo_path(project)[:-4] + ".json")
	try:
		st = os.stat(fp)
	except OSError:
		return None
	sig = (st.st_size, st.st_mtime_ns)
	with _lock:
		c = _metas.get(fp)
		if c is not None and c[0] == sig:
			return c[1]
	try:
		with open(fp, encoding="utf-8") as f:
			d = json.load(f)
	except (OSError, ValueError):
		return None
	d = d if isinstance(d, dict) else None
	with _lock:
		_metas[fp] = (sig, d)
	return d


def pronto(project) -> bool:
	m = meta(project)
	return bool(m and m.get("versao") == VERSAO and os.path.exists(modelo_path(project)))


def ident(project) -> str:
	"""Identidade do modelo em uso (para chaves de cache): vazio sem modelo."""
	m = meta(project) if pronto(project) else None
	return "" if m is None else f"{m.get('versao')}:{m.get('n')}:{m.get('criado')}"


def forget() -> None:
	with _lock:
		_scans.clear()
		_modelos.clear()
		_metas.clear()
		_formas.clear()


def _scan(project, sid: str) -> np.ndarray:
	from src.desenho import overrides as OV
	k = (os.path.abspath(project.path), sid)
	with _lock:
		if k in _scans:
			_scans.move_to_end(k)
			return _scans[k]
	rgb = OV.load_scan_rgb(project, sid)
	with _lock:
		_scans[k] = rgb
		while len(_scans) > SCANS_N:
			_scans.popitem(last=False)
	return rgb


def _janela(rgb: np.ndarray, off, shape) -> np.ndarray:
	"""O recorte ``shape`` do scan com o canto em ``off`` (x, y); o que cai fora da folha repete a borda."""
	H, W = shape
	x0, y0 = int(off[0]), int(off[1])
	w = rgb[max(y0, 0):max(y0 + H, 0), max(x0, 0):max(x0 + W, 0)]
	t, l = max(-y0, 0), max(-x0, 0)
	b, r = H - t - w.shape[0], W - l - w.shape[1]
	if t or l or b or r:
		w = cv2.copyMakeBorder(w, t, max(b, 0), l, max(r, 0), cv2.BORDER_REPLICATE)
	return w


def _sdist(m: np.ndarray) -> np.ndarray:
	m = m.astype(np.uint8)
	return cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)


def sinais(rgb: np.ndarray, sil: np.ndarray, fc: np.ndarray, mm: float) -> tuple:
	"""``(sinais HxWx19 float32, faixa bool, ds)`` de uma janela do scan: ``sil`` a silhueta lida, ``fc`` o corte
	traçado de hoje (:func:`src.desenho.sombra.face_by_shift`), ``mm`` mm por píxel; ``ds`` = distância com sinal à borda da
	silhueta em mm (positiva dentro)."""
	H, W = sil.shape
	lab = cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
	ds = _sdist(sil) * mm
	df = _sdist(fc) * mm
	inter = ds > 3.0
	ref = np.median(lab[inter], 0) if int(inter.sum()) > 50 else np.median(lab[sil], 0)
	gy, gx = np.gradient(cv2.GaussianBlur(ds, (0, 0), 2))
	nrm = np.hypot(gx, gy) + 1e-6
	nx, ny = -gx / nrm, -gy / nrm                                  # a normal para fora
	gLy, gLx = np.gradient(cv2.GaussianBlur(lab[..., 0], (0, 0), 1.0))
	yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

	def ao_longo(k_mm: float) -> np.ndarray:                       # a cor k mm ao longo da normal (negativo = para dentro)
		s = k_mm / mm
		return cv2.remap(lab, xx + (nx * s).astype(np.float32), yy + (ny * s).astype(np.float32), cv2.INTER_LINEAR,
						 borderMode=cv2.BORDER_REPLICATE)
	l4, l8, lo = ao_longo(-0.4), ao_longo(-0.8), ao_longo(0.4)
	croma = np.hypot(lab[..., 1], lab[..., 2])
	f = np.stack([ds, df, nx, ny, lab[..., 0], lab[..., 1], lab[..., 2], croma, lab[..., 0] - ref[0],
				  lab[..., 1] - ref[1], lab[..., 2] - ref[2], gLx * nx + gLy * ny, np.hypot(gLx, gLy),
				  l4[..., 0] - lab[..., 0], l8[..., 0] - lab[..., 0], lo[..., 0] - lab[..., 0], lo[..., 1],
				  np.hypot(l4[..., 1], l4[..., 2]) - croma, np.full((H, W), ref[0])], -1).astype(np.float32)
	return f, (ds > -FORA_MM) & (ds < DENTRO_MM), ds


def _corte_de_hoje(project, sil: np.ndarray, mm: float) -> np.ndarray:
	from src.desenho import sombra as SB
	v = SB.corte_mm(project)
	return sil if v is None else SB.face_by_shift(sil, mm, v, SB.corte_extra(project))


def _exemplo(project, pid: str, o: dict) -> tuple:
	"""``(sinais, faixa, verdade)`` do exemplo ``pid`` na sua janela do scan."""
	from src.desenho import render as R
	p = project.pieces[pid]
	mm = R._scan_mmpp(project, p.scan_id)
	auto = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
	ar = np.asarray(o["aresta_px"], float).reshape(-1, 2)
	off = np.floor(np.minimum(auto.min(0), ar.min(0))).astype(int) - MARGEM_PX
	fim = np.ceil(np.maximum(auto.max(0), ar.max(0))).astype(int) + MARGEM_PX
	sh = (int(fim[1] - off[1]), int(fim[0] - off[0]))
	sil = np.zeros(sh, np.uint8)
	cv2.fillPoly(sil, [np.round(auto - off).astype(np.int32)], 1)
	gt = np.zeros(sh, np.uint8)
	cv2.fillPoly(gt, [np.round(ar - off).astype(np.int32)], 1)
	sil = sil > 0
	f, faixa, _ = sinais(_janela(_scan(project, p.scan_id), off, sh), sil, _corte_de_hoje(project, sil, mm), mm)
	return f, faixa, gt > 0


def _treina(X: np.ndarray, Y: np.ndarray):
	cv2.setRNGSeed(0)
	rt = cv2.ml.RTrees_create()
	rt.setMaxDepth(FUNDURA)
	rt.setMinSampleCount(MIN_FOLHA)
	rt.setActiveVarCount(VARS_ATIVAS)
	rt.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, ARVORES, 0))
	rt.setRegressionAccuracy(0)
	rt.train(X, cv2.ml.ROW_SAMPLE, Y.astype(np.float32))           # regressão sobre 0/1 = probabilidade
	return rt


def amostras(project, exs=None, pause=None) -> tuple:
	"""``(X, Y, pids)``: os píxeis de treino de todos os exemplos (``pids[i]`` = o exemplo da linha ``i``)."""
	rng = np.random.default_rng(0)
	X, Y, G = [], [], []
	for pid, o in (exemplos(project) if exs is None else exs):
		if pause is not None:
			pause()
		try:
			f, faixa, gt = _exemplo(project, pid, o)
		except (OSError, ValueError, cv2.error):
			continue
		ys, xs = np.nonzero(faixa)
		if not len(ys):
			continue
		s = rng.choice(len(ys), min(AMOSTRAS, len(ys)), replace=False)
		X.append(f[ys[s], xs[s]])
		Y.append(gt[ys[s], xs[s]].astype(np.int32))
		G += [pid] * len(s)
	if not X:
		return np.zeros((0, 19), np.float32), np.zeros(0, np.int32), []
	return np.vstack(X), np.concatenate(Y), G


def treinar(project, pause=None) -> dict:
	"""Treina com todos os exemplos e grava o modelo e a sua ficha. Levanta ``ValueError`` com menos de
	:data:`MIN_EXEMPLOS` exemplos utilizáveis."""
	from src.projeto.state import write_atomic
	X, Y, G = amostras(project, pause=pause)
	n = len(set(G))
	if n < MIN_EXEMPLOS:
		raise ValueError(f"só {n} recortes manuais utilizáveis (mínimo {MIN_EXEMPLOS})")
	rt = _treina(X, Y)
	fp = modelo_path(project)
	os.makedirs(os.path.dirname(fp), exist_ok=True)
	tmp = fp[:-4] + f".tmp{os.getpid()}.yml"
	rt.save(tmp)
	os.replace(tmp, fp)
	d = {"versao": VERSAO, "n": n, "pixeis": int(len(Y)), "criado": time.strftime("%Y-%m-%dT%H:%M:%S")}

	def w(t):
		with open(t, "w", encoding="utf-8") as f:
			json.dump(d, f, ensure_ascii=False)
	write_atomic(fp[:-4] + ".json", w)
	with _lock:
		_modelos.pop(os.path.abspath(fp), None)
	return d


def a_treinar(project) -> bool:
	t = _treinos.get(os.path.abspath(modelo_path(project)))
	return bool(t is not None and t.is_alive())


def treinar_em_fundo(project, pause=None) -> bool:
	"""Lança o treino num fio (um de cada vez por projeto). True se ficou (ou já estava) a treinar; False se já
	falhou nesta execução (fica sem o nível, não se repete sozinho)."""
	k = os.path.abspath(modelo_path(project))
	with _lock:
		t = _treinos.get(k)
		if t is not None and t.is_alive():
			return True
		if k in _falhas:
			return False

		def corre():
			try:
				treinar(project, pause=pause)
			except Exception as e:              # o treino nunca deita o servidor abaixo
				_falhas.add(k)
				try:
					from src.projeto import activity as ACT
					ACT.get("erro").error(f"corte aprendido: o treino falhou ({type(e).__name__}: {e})")
				except Exception:
					pass
		t = threading.Thread(target=corre, name="recorte-aprendido", daemon=True)
		_treinos[k] = t
		t.start()
	return True


def _modelo(project):
	fp = os.path.abspath(modelo_path(project))
	if not pronto(project):
		return None
	try:
		mt = os.stat(fp).st_mtime_ns
	except OSError:
		return None
	with _lock:
		c = _modelos.get(fp)
		if c is not None and c[0] == mt:
			return c[1]
	try:
		rt = cv2.ml.RTrees_load(fp)
	except cv2.error:
		return None
	with _lock:
		_modelos[fp] = (mt, rt)
	return rt


def prever(rt, f: np.ndarray, faixa: np.ndarray, ds: np.ndarray) -> np.ndarray:
	"""A máscara (bool) da peça a partir dos sinais: fundo da peça = peça, faixa pela floresta, alisada, a maior
	componente, fechada 3 × 3."""
	ys, xs = np.nonzero(faixa)
	P = np.where(ds >= DENTRO_MM, 1.0, 0.0).astype(np.float32)
	if len(ys):
		with _lock:
			P[ys, xs] = rt.predict(f[ys, xs])[1].ravel()
	m = cv2.GaussianBlur(P, (0, 0), SIGMA_PX) > 0.5
	n, lb, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
	if n <= 1:
		return m
	m = lb == (1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])))
	return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0


def papel_do_perfil(project, pid: str) -> bool:
	"""True quando a folha de ``pid`` é do papel do perfil (o fundo em que o modelo aprendeu): o fundo da folha é o do
	perfil (:func:`src.desenho.render.piece_background_lab`)."""
	from src.desenho import render as R
	bg = project.profile.background_lab
	return bg is None or list(R.piece_background_lab(project, pid)) == [float(v) for v in bg]


def mascara_de(project, pid: str, sil: np.ndarray, mm: float) -> Optional[np.ndarray]:
	"""A face aprendida de ``pid`` no referencial do recorte (``sil`` = a silhueta lida, origem ``bbox[:2]``), sempre
	dentro de ``sil``. None sem modelo, sem scan, com recorte manual, ou se o resultado ficar com menos de 80 % da
	silhueta (nunca se desenha uma peça comida). None também numa folha de outro papel (:func:`papel_do_perfil`): o
	modelo aprendeu as cores à volta da peça no papel do perfil (2026-12-18, papel laranja: comia os fundos escuros)."""
	from src.desenho import render as R
	rt = _modelo(project)
	p = project.pieces.get(pid)
	if rt is None or p is None or not p.bbox or R.has_aresta(project, pid) or not papel_do_perfil(project, pid):
		return None
	sil = np.asarray(sil, bool)
	H, W = sil.shape
	g = MARGEM_PX
	big = np.zeros((H + 2 * g, W + 2 * g), bool)
	big[g:g + H, g:g + W] = sil
	off = (int(p.bbox[0]) - g, int(p.bbox[1]) - g)
	try:
		rgb = _janela(_scan(project, p.scan_id), off, big.shape)
	except (OSError, ValueError):
		return None
	if rgb.shape[:2] != big.shape:
		return None
	f, faixa, ds = sinais(rgb, big, _corte_de_hoje(project, big, mm), mm)
	m = prever(rt, f, faixa, ds)[g:g + H, g:g + W] & sil
	if int(m.sum()) < 0.8 * int(sil.sum()):
		return None
	return m


# ---------------------------------------------------------------------- a forma para o encaixe (2026-12-15)

_formas: dict = {}       # caminho do projeto -> {"ident", "c": {pid: (chave, contorno | None)}, "sh": {pid: (chave, Shape)}, "sujo"}


def formas_path(project) -> str:
	return os.path.join(project.p("render"), "recorte_aprendido_formas.npz")


def _forma_key(project, pid: str, mid: str) -> str:
	import hashlib
	from src.desenho import render as R
	k = (R.piece_asset_sig(project, pid), mid, VERSAO)
	if not papel_do_perfil(project, pid):
		k += ("outro_papel",)     # 2026-12-18: sem a máscara do modelo (as chaves do papel do perfil não mudam)
	return hashlib.sha1(repr(k).encode()).hexdigest()


def _formas_de(project, mid: str) -> dict:
	k = os.path.abspath(project.path)
	with _lock:
		d = _formas.get(k)
		if d is not None and d["ident"] == mid:
			return d
	d = {"ident": mid, "c": {}, "sh": {}, "ap": set(), "sujo": False, "novos": 0}
	try:
		d["sh"] = _ler_shapes(project, mid)
	except Exception:                       # ficheiro das formas partido: analisam-se de novo
		d["sh"] = {}
	try:
		z = read_npz(formas_path(project))
		# sem a lista das peças cujo contorno é a máscara do modelo (ficheiro de antes de 2026-12-15 tarde) não
		# serve: recalcula-se uma vez
		if str(z["__ident"]) == mid and "__aprendidas" in z:
			d["ap"] = set(str(x) for x in z["__aprendidas"].tolist())
			for n in z:
				if n.startswith("key__") and n[5:] in z:
					c = z[n[5:]]
					d["c"][n[5:]] = (str(z[n]), None if c.size == 0 else c.astype(np.float64))
	except (OSError, ValueError, KeyError, EOFError):
		pass
	except Exception:                       # ficheiro partido: recalcula-se
		d["c"] = {}
		d["ap"] = set()
	with _lock:
		_formas[k] = d
	return d


def shapes_path(project) -> str:
	return os.path.join(project.p("render"), "recorte_aprendido_shapes.npz")


_SHAPE_SIG = None


def _shape_sig() -> str:
	"""O código que analisa a forma (sha1 de ``src/leitura/shape.py``): mudá-lo deita fora as formas guardadas."""
	global _SHAPE_SIG
	if _SHAPE_SIG is None:
		import hashlib
		from src.leitura import shape as SH
		with open(SH.__file__, "rb") as f:
			_SHAPE_SIG = hashlib.sha1(f.read()).hexdigest()
	return _SHAPE_SIG


def _ler_shapes(project, mid: str) -> dict:
	"""``{pid: (chave, Shape | None)}`` de :func:`shapes_path` (vazio se o modelo ou o código da forma mudou).
	2026-12-15: a forma do corte aprendido analisava-se de novo em cada arranque (≈ 1800 peças × 35 ms, a 1.ª
	consulta dos buracos parada em «0 de 2» quase um minuto no PC do Tiago)."""
	from src.leitura.shape import Shape
	out = {}
	fp = shapes_path(project)
	if not os.path.exists(fp):
		return out
	with np.load(fp, allow_pickle=False) as z:
		if str(z["__ident"]) != mid or str(z["__shape"]) != _shape_sig():
			return out
		pids = [str(x) for x in z["__pids"].tolist()]
		keys = [str(x) for x in z["__keys"].tolist()]
		tem = z["__tem"].astype(bool)
		campos = [str(x) for x in z["__campos"].tolist()]
		dados = {f: (z[f"v__{f}"], z[f"f__{f}"]) for f in campos}
	pos = {f: 0 for f in campos}
	j = 0
	for i, pid in enumerate(pids):
		if not tem[i]:
			out[pid] = (keys[i], None)
			continue
		a = {}
		for f in campos:
			flat, formas = dados[f]
			sh = tuple(int(x) for x in formas[j])
			n = int(np.prod(sh)) if sh else 1
			a[f] = flat[pos[f]:pos[f] + n].reshape(sh)
			pos[f] += n
		j += 1
		try:
			out[pid] = (keys[i], Shape.from_arrays(a))
		except (KeyError, ValueError, IndexError):
			continue
	return out


def _contorno_aprendido(project, pid: str):
	"""``(contorno, do_modelo)``: o contorno (px do scan) da forma para o encaixe: a aresta pintada pelo Tiago, senão
	a máscara aprendida (``do_modelo`` True), senão o corte traçado de hoje (sem a sombra). ``(None, False)`` se nada
	disso existe."""
	from src.desenho import overrides as OV, render as R, sombra as SB
	p = project.pieces.get(pid)
	if p is None or not p.bbox:
		return None, False
	a = OV.latest_arestas(project).get(pid)
	if a is not None and a.get("aresta_px"):
		return np.asarray(a["aresta_px"], np.float64).reshape(-1, 2), False
	try:
		c = np.asarray(project.contour_px(pid), np.float64).reshape(-1, 2)
	except Exception:
		return None, False
	if len(c) < 10:
		return None, False
	mm = R._scan_mmpp(project, p.scan_id)
	x0, y0, w, h = (int(v) for v in p.bbox[:4])
	sil = np.zeros((h, w), np.uint8)
	cv2.fillPoly(sil, [np.round(c - (x0, y0)).astype(np.int32)], 1)
	sil = sil > 0
	m = mascara_de(project, pid, sil, mm)
	ap = m is not None
	if m is None:
		m = SB.face_by_shift(sil, mm, SB.corte_mm(project) or (1.0, -1.0), SB.corte_extra(project))
	cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None, False
	return max(cs, key=cv2.contourArea)[:, 0, :].astype(np.float64) + (x0, y0), ap


def _contorno_guardado(project, pid: str, mid: str) -> tuple:
	"""``(chave, contorno | None, do_modelo)`` de ``pid`` com o modelo ``mid``: da cache, senão calculado agora."""
	d = _formas_de(project, mid)
	k = _forma_key(project, pid, mid)
	cv = d["c"].get(pid)
	if cv is None or cv[0] != k:
		c, ap = _contorno_aprendido(project, pid)
		cv = (k, c)
		with _lock:
			d["c"][pid] = cv
			(d["ap"].add if ap else d["ap"].discard)(pid)
			d["sujo"] = True
			d["novos"] += 1
	return k, cv[1], pid in d["ap"]


def mascara_desenho(project, pid: str, sil: np.ndarray, mm: float) -> Optional[np.ndarray]:
	"""A face aprendida de ``pid`` para o DESENHO do tabuleiro (decisão do Tiago 2026-12-15: «ligar agora»): o mesmo
	que :func:`mascara_de` (None nos mesmos casos), mas lida do contorno guardado em
	``render/recorte_aprendido_formas.npz`` quando existe (o modelo só corre na 1.ª vez de cada peça; os buracos
	interiores da máscara, raros, ficam cheios). A cada :data:`GUARDAR_CADA` contornos novos grava o ficheiro."""
	mid = ident(project)
	p = project.pieces.get(pid)
	if not mid or p is None or not p.bbox:
		return None
	_, c, ap = _contorno_guardado(project, pid, mid)
	d = _formas_de(project, mid)
	if d["novos"] >= GUARDAR_CADA:
		guardar_formas(project)
	if c is None or not ap:
		return None
	sil = np.asarray(sil, bool)
	m = np.zeros(sil.shape, np.uint8)
	cv2.fillPoly(m, [np.round(c - np.asarray(p.bbox[:2], float)).astype(np.int32)], 1)
	return (m > 0) & sil


def forma(project, pid: str):
	"""A forma (:class:`src.leitura.shape.Shape`) de ``pid`` lida no corte aprendido, para o molde do buraco (decisão do Tiago
	2026-12-15: «sugestões primeiro»; `fit.calibration` liga-a com ``calibration.buraco.aprendido``). Uma peça com
	aresta pintada usa a aresta (a verdade de terreno); sem máscara do modelo, o corte traçado de hoje. None sem
	modelo ou quando a forma não tem 4 cantos (o chamador usa então a forma do índice). Contornos em memória e em
	``render/recorte_aprendido_formas.npz`` (:func:`guardar_formas`), com chave = recorte da peça + modelo."""
	mid = ident(project)
	if not mid:
		return None
	from src.desenho import render as R
	from src.leitura.shape import analyse
	d = _formas_de(project, mid)
	k = _forma_key(project, pid, mid)
	v = d["sh"].get(pid)
	if v is not None and v[0] == k:
		return v[1]
	cv = _contorno_guardado(project, pid, mid)
	sh = None
	if cv[1] is not None and len(cv[1]) >= 10:
		try:
			sh = analyse(cv[1], R._scan_mmpp(project, project.pieces[pid].scan_id))
		except Exception:
			sh = None
		if sh is not None and not sh.ok:
			sh = None
	with _lock:
		d["sh"][pid] = (k, sh)
		d["sh_sujo"] = True
	return sh


def guardar_formas(project) -> None:
	"""Grava os contornos calculados desde a última gravação (nada a fazer sem novos)."""
	d = _formas.get(os.path.abspath(project.path))
	if d is None:
		return
	_guardar_shapes(project, d)
	if not d["sujo"]:
		return
	with _lock:
		itens, ap = list(d["c"].items()), sorted(d["ap"])
		d["sujo"] = False
		d["novos"] = 0
	arrs = {"__ident": np.array(d["ident"]), "__aprendidas": np.array(ap, dtype=str)}
	for pid, (k, c) in itens:
		if pid in project.pieces:
			arrs[pid] = np.zeros((0, 2), np.float32) if c is None else np.asarray(c, np.float32)
			arrs[f"key__{pid}"] = np.array(k)
	from src.projeto.state import write_atomic
	os.makedirs(os.path.dirname(formas_path(project)), exist_ok=True)
	write_atomic(formas_path(project), lambda tmp: np.savez_compressed(tmp, **arrs))


def _guardar_shapes(project, d: dict) -> None:
	"""Grava as formas analisadas (:func:`forma`) quando há novas, para o próximo arranque."""
	if not d.get("sh_sujo"):
		return
	with _lock:
		itens = list(d["sh"].items())
		d["sh_sujo"] = False
	# um campo = todos os valores das peças em fila (+ a forma de cada um): poucos membros no ficheiro, que se lê em
	# menos de um segundo (um membro por campo e peça eram 30 000 e 15 s)
	pids, keys, tem, por = [], [], [], {}
	for pid, (k, sh) in itens:
		if pid not in project.pieces:
			continue
		pids.append(pid)
		keys.append(k)
		tem.append(sh is not None)
		if sh is not None:
			for campo, v in sh.to_arrays().items():
				por.setdefault(campo, []).append(np.asarray(v))
	arrs = {"__ident": np.array(d["ident"]), "__shape": np.array(_shape_sig()), "__pids": np.array(pids, dtype=str),
			"__keys": np.array(keys, dtype=str), "__tem": np.array(tem, bool), "__campos": np.array(sorted(por), dtype=str)}
	for campo, vs in por.items():
		arrs[f"v__{campo}"] = np.concatenate([v.reshape(-1) for v in vs])
		fs = np.zeros((len(vs), max(v.ndim for v in vs)), np.int64)
		for i, v in enumerate(vs):
			fs[i, :v.ndim] = v.shape
		arrs[f"f__{campo}"] = fs
	from src.projeto.state import write_atomic
	os.makedirs(os.path.dirname(shapes_path(project)), exist_ok=True)
	write_atomic(shapes_path(project), lambda tmp: np.savez(tmp, **arrs))


def _main(argv=None) -> int:
	import argparse
	from src.projeto.state import Project
	ap = argparse.ArgumentParser(description="Corte aprendido com os recortes manuais: estado e treino.")
	ap.add_argument("--project", required=True)
	ap.add_argument("--treinar", action="store_true", help="treina de novo com os recortes manuais de agora")
	a = ap.parse_args(argv)
	pr = Project.open(a.project)
	print(f"recortes manuais utilizáveis: {len(exemplos(pr))} (mínimo {MIN_EXEMPLOS})")
	if a.treinar:
		print("treinado:", treinar(pr))
	print("modelo:", meta(pr) if pronto(pr) else "não há")
	return 0


if __name__ == "__main__":
	raise SystemExit(_main())
