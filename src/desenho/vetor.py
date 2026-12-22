"""O recorte de uma peça como vetor (2026-12-11, pedido do Tiago: «a peça real não é uma junção de quadradinhos»).

O modelo da peça real, como o Tiago o descreveu: cada lado é reto (lado liso) ou tem UMA forma, o encaixe (para fora)
ou o buraco (para dentro); entre o canto e o início dessa forma o lado é uma reta («os ombros»: nem ondinhas para cima
nem para baixo); a forma é uma curva lisa, com as voltas apertadas que tiver no pescoço; os cantos são o cruzamento das
retas dos dois lados, arredondados até tocarem a borda da peça.

A partir de um contorno (píxeis) e dos 4 cantos de :func:`src.leitura.shape.analyse`:

* **retas**: um lado liso é uma reta ajustada a todo o lado (sem os pontos que fogem dela, :func:`_reta_robusta`); num
  lado com encaixe ou buraco, cada ombro é a reta dos pontos colados a ela desde o canto (começa nos primeiros
  ``OMBRO_INI`` do lado e cresce enquanto os pontos ficam a menos de ``OMBRO_TOL_MM``), e a forma começa onde o contorno
  se afasta dessa reta;
* **cantos**: o cruzamento das duas retas (desde que a menos de ``CANTO_MAX_MM`` do canto detetado), arredondado por um
  arco tangente às duas retas cujo meio passa pelo ponto do contorno mais perto do cruzamento (raio ``CANTO_R_MIN`` a
  ``CANTO_R_MAX``);
* **a forma** (cabeça e pescoço): uma B-spline cúbica de ``N_CABECA`` pontos de controlo só sobre os pontos dela, presa
  às duas pontas dos ombros e tangente a eles (sem degraus nem «S» na junção), ajustada por mínimos quadrados com os
  pontos para dentro da curva a pesar ``DENTRO_PESO`` × (segue a borda para dentro: não passa por cima do papel);
* **a borda vista** (vetor-8, ``suporte``: :func:`src.desenho.sombra.suporte`): os pontos do contorno longe da borda que o scan
  mostra (um bloco de sombra que fica no pescoço) não contam nas retas nem na curva, e a curva atravessa esse sítio
  lisa (``SUAVE``: a menor dobra dos pontos de controlo);
* **o pincel da linha** (:func:`empurrar`, ferramenta ``linha`` do editor): o vetor é um modelo (:func:`modelo`: retas,
  cantos com arco, curvas); cada traço (para fora ou para dentro) mexe só no elemento que toca (a reta passa a
  passar por onde ele a pôs, a curva segue-o com o resto preso, o arco do canto muda de raio) e a linha continua
  feita de retas, cantos e curvas lisas.

Puro: nunca o índice nem o log. Usado no desenho do tabuleiro (``calibration.desenho.vetor``) e na linha do editor.
Medições e escolhas: ``privado/decisoes.md`` 2026-12-11.
"""
from typing import Optional

import cv2
import numpy as np

__all__ = ["VETOR_VERSION", "OMBRO_INI", "OMBRO_TOL_MM", "N_CABECA", "DENTRO_MM", "DENTRO_PESO", "CANTO_MAX_MM",
		   "CANTO_R_MIN", "CANTO_R_MAX", "JUNTA_RECUO_MM", "SUPORTE_PX", "SUAVE", "PUXADO_PESO", "ligado", "draw_token", "modelo",
		   "desenhar", "poligono", "mascara", "empurrar", "zona_formas", "cantos_de", "CANTO_DADO_MM"]

VETOR_VERSION = "vetor-10"
OMBRO_INI = 0.10          # a reta de um ombro começa nos primeiros 10 % do lado ...
OMBRO_TOL_MM = 0.20       # ... e cresce enquanto os pontos ficam a menos disto dela (sustentado por OMBRO_SUST_MM)
OMBRO_SUST_MM = 0.6
FORMA_MM = 0.60          # um ponto mais longe disto da reta do ombro já é da forma (encaixe ou buraco)
ENTALHE_MAX_MM = 2.0      # vetor-10: um desvio do ombro que volta à reta e não passa disto ...
ENTALHE_COMP_MM = 2.5     # ... nem dura mais do que isto ao longo da borda é um entalhe falso (não é a forma do lado)
N_CABECA = 12             # pontos de controlo da curva do encaixe / buraco
DENTRO_MM = 0.04          # um ponto do contorno mais disto para dentro da curva ...
DENTRO_PESO = 3.0         # ... pesa isto × no ajuste (a curva segue a borda para dentro)
SUPORTE_PX = 2.0          # vetor-8: um ponto a mais disto (px) da borda vista no scan é sombra adivinhada (não conta)
SUAVE = 0.05              # peso da regra «curva lisa» (2.ª diferença dos pontos de controlo): decide só onde não há pontos
PUXADO_PESO = 3.0         # um ponto que o Tiago empurrou com o pincel da linha pesa isto × o resto da linha
CANTO_MAX_MM = 2.0        # o cruzamento das retas só conta perto do canto detetado
CANTO_R_MIN, CANTO_R_MAX = 0.1, 1.5
BRACO_MIN_MM = 0.30      # o primeiro ponto de controlo da curva fica pelo menos isto ao longo do ombro (sem quinas)
JUNTA_RECUO_MM = 0.6      # o ombro acaba isto antes do último ponto colado à reta (a curva faz a volta)
CANTO_DADO_MM = 1.0       # um canto dado (``cantos``) tem de ter um ponto do contorno a menos disto
PASSO_MM = 0.05           # espaçamento dos pontos do polígono de saída


def ligado(project) -> bool:
	"""``calibration.desenho.vetor`` do perfil (False quando ausente)."""
	cal = getattr(project.profile, "calibration", None) or {}
	return bool((cal.get("desenho") or {}).get("vetor", False))


def draw_token(project) -> tuple:
	return (VETOR_VERSION,) if ligado(project) else ()


# ---------------------------------------------------------------- retas
def _reta(P: np.ndarray, w=None):
	"""``(ponto, direção unitária)`` da reta de mínimos quadrados de ``P`` (pesos ``w``)."""
	if w is None:
		m = P.mean(0)
		_, _, vt = np.linalg.svd(P - m)
		return m, vt[0]
	w = np.asarray(w, float)
	m = (P * w[:, None]).sum(0) / w.sum()
	_, _, vt = np.linalg.svd((P - m) * np.sqrt(w)[:, None])
	return m, vt[0]


def _dist(P: np.ndarray, m, d) -> np.ndarray:
	return np.abs((P - m) @ np.array([-d[1], d[0]]))


def _reta_robusta(P: np.ndarray, tol: float = 0.15, it: int = 3, ok=None, w=None):
	"""A reta de ``P`` sem os pontos que ficam mais de ``tol`` dela (iterado); ``ok``: só os pontos vistos (quando há
	pelo menos um quarto deles); ``w``: pesos (um ponto empurrado, peso > 1, nunca sai)."""
	if ok is not None and ok.sum() >= max(3, len(P) // 4):
		P = P[ok]
		w = None if w is None else np.asarray(w, float)[ok]
	m, d = _reta(P, w)
	for _ in range(it):
		k = _dist(P, m, d) < tol
		if w is not None:
			k |= w > 1.5
		if k.sum() < max(3, len(P) // 4):
			break
		m, d = _reta(P[k], None if w is None else w[k])
	return m, d


def _sem_entalhes(dist: np.ndarray, ok: np.ndarray, passo: float) -> np.ndarray:
	"""``ok`` sem os pontos de um entalhe (ou bossa) do ombro (2026-12-15, regra do Tiago: cada lado é reto, ou tem UM
	buraco, ou UM encaixe; outra reentrância no mesmo lado não existe na peça).

	``dist``: a distância de cada ponto do lado à reta do ombro, do canto para o meio. Um troço que sai mais de
	``FORMA_MM`` da reta e VOLTA a ela (a menos de ``OMBRO_TOL_MM``, sustentado ``OMBRO_SUST_MM``) antes de meio do lado,
	sem passar de ``ENTALHE_MAX_MM`` nem durar mais de ``ENTALHE_COMP_MM``, não é a forma do lado (essa não volta à reta
	antes da cabeça): os pontos dele deixam de contar e o ombro segue a direito. Um desvio colado ao pescoço não volta
	à reta e fica como estava (um ombro torto não é um segundo buraco)."""
	L = len(dist)
	lim = int(0.5 * L)
	sust = max(2, int(round(OMBRO_SUST_MM / max(passo, 1e-6))))
	out = None
	i = 0
	while i < lim:
		if dist[i] <= FORMA_MM or not ok[i]:
			i += 1
			continue
		a = i
		while a > 0 and dist[a - 1] >= OMBRO_TOL_MM:
			a -= 1
		b = i
		while b < lim and not (dist[b:b + sust] < OMBRO_TOL_MM).all():
			b += 1
		if b >= lim or b + sust > L:
			break                             # não volta à reta antes de meio do lado: é a forma
		if float(dist[a:b].max()) <= ENTALHE_MAX_MM and (b - a) * passo <= ENTALHE_COMP_MM:
			if out is None:
				out = np.array(ok, bool, copy=True)
			out[a:b] = False
		i = b
	return ok if out is None else out


def _ombro(s: np.ndarray, passo: float, ok=None, w=None):
	"""``(m, d, k)``: a reta do ombro no início de ``s`` e quantos pontos dele lhe pertencem.

	O ombro vai do canto até onde a forma começa de facto: o primeiro ponto a mais de ``FORMA_MM`` da reta (já dentro
	do encaixe ou do buraco), recuado até ao último ponto a menos de ``OMBRO_TOL_MM`` dela. As ondinhas antes disso
	(o lado real é reto, o Tiago) não acabam o ombro: a reta é ajustada só aos pontos colados a ela (robusta). Só os
	pontos vistos (``ok``) decidem: um bloco de sombra no pescoço nem acaba o ombro nem entra nele."""
	L = len(s)
	ok = np.ones(L, bool) if ok is None else np.asarray(ok, bool)
	k = max(4, int(OMBRO_INI * L))
	ww = None if w is None else np.asarray(w, float)
	m, d = _reta_robusta(s[:k], tol=OMBRO_TOL_MM, ok=ok[:k], w=None if ww is None else ww[:k])
	for _ in range(3):
		dist = _dist(s, m, d)
		ok = _sem_entalhes(dist, ok, passo)
		fora = np.nonzero((dist[k:int(0.6 * L)] > FORMA_MM) & ok[k:int(0.6 * L)])[0]
		i = k + int(fora[0]) if len(fora) else int(0.45 * L)
		while i > k and (dist[i - 1] >= OMBRO_TOL_MM or not ok[i - 1]):
			i -= 1
		i = min(i, int(0.45 * L))
		if i <= k:
			break
		k = i
		m, d = _reta_robusta(s[:k], tol=OMBRO_TOL_MM, ok=ok[:k], w=None if ww is None else ww[:k])
	return m, d, k


def _cruzamento(m1, d1, m2, d2):
	A = np.array([d1, -d2]).T
	if abs(np.linalg.det(A)) < 1e-6:
		return None
	t = np.linalg.solve(A, m2 - m1)
	return m1 + t[0] * d1


# ---------------------------------------------------------------- a curva da forma
def _bspline_base(t: np.ndarray, n_ctrl: int) -> np.ndarray:
	"""Matriz ``(len(t), n_ctrl)`` das bases B-spline cúbicas abertas (clamped) uniformes em ``t`` ∈ [0, 1]."""
	k = 3
	knots = np.r_[np.zeros(k), np.linspace(0, 1, n_ctrl - k + 1), np.ones(k)]
	t = np.clip(np.asarray(t, float), 0, 1 - 1e-12)
	B = np.zeros((len(t), len(knots) - 1))
	for i in range(len(knots) - 1):
		B[:, i] = (knots[i] <= t) & (t < knots[i + 1])
	for d in range(1, k + 1):
		Bn = np.zeros((len(t), len(knots) - 1 - d))
		for i in range(len(knots) - 1 - d):
			a = (t - knots[i]) / (knots[i + d] - knots[i]) if knots[i + d] > knots[i] else 0.0
			b = (knots[i + d + 1] - t) / (knots[i + d + 1] - knots[i + 1]) if knots[i + d + 1] > knots[i + 1] else 0.0
			Bn[:, i] = a * B[:, i] + b * B[:, i + 1]
		B = Bn
	return B


def _cabeca_lsq(B: np.ndarray, alvo: np.ndarray, w: np.ndarray, n0, e0, n1, e1) -> np.ndarray:
	"""Os pontos de controlo (``N_CABECA`` × 2) da curva presa a ``n0``/``n1`` e tangente a ``e0``/``e1`` que segue
	``alvo`` (pesos ``w``; ``B`` = bases nos parâmetros dos alvos) com a regra «curva lisa» (``SUAVE``)."""
	n = B.shape[1]
	M = len(alvo)
	nm = n - 4                                   # pontos de controlo livres (2D)
	nz = 2 + 2 * nm
	A = np.zeros((2 * M, nz))
	rhs = np.zeros(2 * M)
	base = np.outer(B[:, 0] + B[:, 1], n0) + np.outer(B[:, -1] + B[:, -2], n1)
	for c in range(2):
		r = slice(c * M, (c + 1) * M)
		A[r, 0] = B[:, 1] * e0[c]
		A[r, 1] = B[:, -2] * e1[c]
		A[r, 2 + c * nm:2 + (c + 1) * nm] = B[:, 2:-2]
		rhs[r] = alvo[:, c] - base[:, c]
	G = np.zeros((n, 2, nz))
	K = np.zeros((n, 2))
	K[0], K[1], K[-2], K[-1] = n0, n0, n1, n1
	G[1, :, 0], G[-2, :, 1] = e0, e1
	for j in range(nm):
		G[2 + j, 0, 2 + j] = 1.0
		G[2 + j, 1, 2 + nm + j] = 1.0
	Ar = np.concatenate([SUAVE * (G[i - 1] - 2 * G[i] + G[i + 1]) for i in range(1, n - 1)], 0)
	rr = np.concatenate([-SUAVE * (K[i - 1] - 2 * K[i] + K[i + 1]) for i in range(1, n - 1)], 0)
	W = np.r_[w, w]
	z, *_ = np.linalg.lstsq(np.vstack([A * W[:, None], Ar]), np.r_[rhs * W, rr], rcond=None)
	z[0], z[1] = max(z[0], BRACO_MIN_MM), max(z[1], BRACO_MIN_MM)   # a curva sai dos ombros para a frente, suave
	return np.vstack([n0, n0 + z[0] * e0, np.stack([z[2:2 + nm], z[2 + nm:]], 1), n1 + z[1] * e1, n1])


def _forma(pts: np.ndarray, n0, e0, n1, e1, ctr, w0=None) -> Optional[np.ndarray]:
	"""Os pontos de controlo da curva de ``n0`` a ``n1`` pelos pontos ``pts``: B-spline cúbica de ``N_CABECA`` pontos de
	controlo com P0 = n0, P1 = n0 + a0·e0 (tangente ao ombro), P[-2] = n1 + a1·e1, P[-1] = n1; mínimos quadrados
	reponderados (os pontos para dentro da curva pesam ``DENTRO_PESO`` ×; ``w0`` 0 = ponto não visto) e a regra
	«curva lisa». None com pontos a menos."""
	n = N_CABECA
	seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
	if seg[-1] <= 0 or len(pts) < n:
		return None
	B = _bspline_base(seg / seg[-1], n)
	w0 = np.ones(len(pts)) if w0 is None else np.asarray(w0, float)
	w = w0.copy()
	P = None
	for _ in range(4):
		P = _cabeca_lsq(B, pts, w, n0, e0, n1, e1)
		curva_pts = B @ P
		tg = np.gradient(curva_pts, axis=0)
		nl = np.stack([tg[:, 1], -tg[:, 0]], 1)
		nl /= np.linalg.norm(nl, axis=1, keepdims=True) + 1e-12
		if np.mean(np.sum(nl * (curva_pts - ctr), axis=1)) < 0:     # normal para fora (a mesma regra em toda a curva)
			nl = -nl
		r = np.sum((pts - curva_pts) * nl, axis=1)
		w = w0 * np.where(r < -DENTRO_MM, DENTRO_PESO, 1.0)
	return P


# ---------------------------------------------------------------- o modelo (retas, cantos, curvas) e o desenho
def _amostra(a, b) -> np.ndarray:
	n = max(2, int(np.linalg.norm(b - a) / PASSO_MM) + 1)
	t = np.linspace(0, 1, n)[:, None]
	return a + t * (b - a)


def _raio(q, a, b, ponto) -> float:
	"""O raio do arco do canto ``q`` (direções ``a`` e ``b``, de ``q`` para os dois lados) cujo meio fica à distância
	de ``ponto`` ao canto (0 = sem arco: ângulo quase raso ou quase nulo)."""
	ang = float(np.arccos(np.clip(a @ b, -1.0, 1.0)))
	if ang < 0.3 or ang > np.pi - 0.2:
		return 0.0
	dist = float(np.linalg.norm(np.asarray(ponto, float) - q))
	f = 1.0 / np.sin(ang / 2) - 1.0
	return float(np.clip(dist / f if f > 1e-6 else CANTO_R_MIN, CANTO_R_MIN, CANTO_R_MAX))


def _arco(q, a, b, raio) -> tuple:
	"""``(t1, arco, t2)``: o arco de raio ``raio`` tangente às duas retas do canto ``q`` (``a`` = direção da que chega,
	de ``q`` para o lado anterior; ``b`` = a que sai)."""
	ang = float(np.arccos(np.clip(a @ b, -1.0, 1.0)))
	if raio <= 0 or ang < 0.3 or ang > np.pi - 0.2:
		return q, np.zeros((0, 2)), q
	t = raio / np.tan(ang / 2)
	bis = (a + b) / (np.linalg.norm(a + b) or 1.0)
	cen = q + bis * raio / np.sin(ang / 2)
	t1, t2 = q + a * t, q + b * t
	u1, u2 = t1 - cen, t2 - cen
	th1, th2 = np.arctan2(u1[1], u1[0]), np.arctan2(u2[1], u2[0])
	dth = (th2 - th1 + np.pi) % (2 * np.pi) - np.pi
	n = max(3, int(abs(dth) * raio / PASSO_MM))
	th = th1 + dth * np.linspace(0, 1, n)
	return t1, cen + raio * np.stack([np.cos(th), np.sin(th)], 1), t2


def _orienta(d, ref):
	d = np.asarray(d, float)
	return d if d @ ref >= 0 else -d


def modelo(contorno_px, mm_per_px: float, suporte=None, cantos=None) -> Optional[dict]:
	"""O modelo da peça em vetor (mm): por canto ``q`` (e se é o cruzamento das retas) e o raio do arco; por lado a reta
	do início ``(m0, e0)`` (``e0`` do canto para o lado) e a do fim ``(m1, e1)`` (do canto seguinte para o lado; num
	lado liso as duas são a mesma reta) e, num lado com encaixe ou buraco, os pontos de controlo ``P`` da curva (de
	``n0`` = P[0] na reta do início a ``n1`` = P[-1] na do fim). None sem 4 cantos. :func:`desenhar` dá o polígono.

	``suporte`` (:func:`src.desenho.sombra.suporte`, o referencial dos píxeis de ``contorno_px``): a distância à borda vista;
	os pontos a mais de ``SUPORTE_PX`` dela não contam (sem ele contam todos: uma aresta pintada é toda vista).
	``cantos`` (:func:`cantos_de`): os 4 cantos (mm) e o tipo do lado que sai de cada um, de outro contorno da mesma
	peça; os cantos deste contorno são os pontos dele mais perto (a menos de ``CANTO_DADO_MM``, senão None)."""
	from src.leitura.shape import analyse
	c0 = np.asarray(contorno_px, float).reshape(-1, 2)
	if len(c0) < 20:
		return None
	sh = analyse(c0, mm_per_px)
	tipos_dados = None
	if cantos is not None:
		# 2026-12-14: os cantos e o tipo de cada lado vêm de outro contorno da mesma peça (o corte antes da cor): um
		# contorno a que se tirou sombra num pescoço não pode mudar de cantos
		c = np.asarray(sh.c, float)
		if len(c) < 20:
			return None
		pts = np.asarray(cantos[0], float).reshape(4, 2)
		dd = np.linalg.norm(c[None, :, :] - pts[:, None, :], axis=2)
		ix = np.argmin(dd, axis=1)
		if dd[np.arange(4), ix].max() > CANTO_DADO_MM or len(set(int(i) for i in ix)) != 4:
			return None
		ordem = np.argsort(ix)
		if [int((ordem[k + 1] - ordem[k]) % 4) for k in range(3)] != [1, 1, 1]:
			return None                      # o contorno corre ao contrário do de referência
		idx = [int(ix[j]) for j in ordem]
		tipos_dados = [str(cantos[1][int(j)]) for j in ordem]
	elif not sh.ok or len(sh.corners) != 4:
		return None
	else:
		c, idx = sh.c, [int(i) for i in sh.corners]
	passo = float(np.mean(np.linalg.norm(np.diff(c, axis=0), axis=1)))
	ctr = c.mean(0)
	vis = np.ones(len(c), bool)
	if suporte is not None:
		H, W = suporte.shape
		q = np.round(c / float(mm_per_px)).astype(int)
		dentro = (q[:, 0] >= 0) & (q[:, 0] < W) & (q[:, 1] >= 0) & (q[:, 1] < H)
		vis[dentro] = suporte[q[dentro, 1], q[dentro, 0]] <= SUPORTE_PX
		if vis.mean() < 0.5:                  # sem borda vista que chegue (outro referencial?): conta tudo
			vis[:] = True
	segs, oks, tipos = [], [], []
	for j in range(4):
		i0, i1 = idx[j], idx[(j + 1) % 4]
		ix = np.arange(i0, i1 + 1) if i1 > i0 else np.r_[np.arange(i0, len(c)), np.arange(0, i1 + 1)]
		segs.append(c[ix])
		oks.append(vis[ix])
		tipos.append(sh.sides[j].kind if tipos_dados is None else tipos_dados[j])
	# as retas de cada ponta de cada lado: (m, d, k) no início e no fim (k = pontos do ombro)
	ini, fim = [], []
	for s, ok, tp in zip(segs, oks, tipos):
		if tp == "F":
			m, d = _reta_robusta(s, ok=ok)
			ini.append((m, d, len(s)))
			fim.append((m, d, len(s)))
		else:
			ini.append(_ombro(s, passo, ok))
			fim.append(_ombro(s[::-1], passo, ok[::-1]))
	lados = []
	for j in range(4):
		s = segs[j]
		mid = s[len(s) // 2]
		lados.append({"tipo": tipos[j], "m0": ini[j][0], "m1": fim[j][0],
					  "e0": _orienta(ini[j][1], mid - s[0]), "e1": _orienta(fim[j][1], mid - s[-1]), "P": None, "npts": 0})
	# os cantos: cruzamento da reta do fim do lado anterior com a do início do lado seguinte
	cantos = []
	for j in range(4):
		L0, L1 = lados[(j - 1) % 4], lados[j]
		q = segs[j][0]
		x = _cruzamento(L0["m1"], L0["e1"], L1["m0"], L1["e0"])
		cruz = x is not None and np.linalg.norm(x - q) < CANTO_MAX_MM
		cantos.append({"q": x if cruz else q, "cruz": bool(cruz), "r": 0.0})
	cv = c[vis]
	for j in range(4):
		q = cantos[j]["q"]
		perto = cv[int(np.argmin(np.linalg.norm(cv - q, axis=1)))]
		cantos[j]["r"] = _raio(q, lados[(j - 1) % 4]["e1"], lados[j]["e0"], perto)
	M = {"mm": float(mm_per_px), "ctr": ctr, "cantos": cantos, "lados": lados}
	tg = _tangentes(M)
	for j in range(4):
		s, L = segs[j], lados[j]
		if L["tipo"] == "F":
			continue
		q0, q1 = cantos[j]["q"], cantos[(j + 1) % 4]["q"]
		t_ini, t_fim = tg[j][1], tg[(j + 1) % 4][0]
		k0, k1 = ini[j][2], fim[j][2]
		e0, e1 = L["e0"], L["e1"]
		# o fim de cada ombro: o último ponto colado à reta, projetado nela (nunca antes do ponto de tangência do canto)
		# vetor-9 (2026-12-14): o ombro acaba ``JUNTA_RECUO_MM`` antes desse ponto e a curva leva os pontos desse troço:
		# a passagem do lado para o encaixe ou buraco é a volta que a borda faz, não uma quina
		a0 = max(float((s[k0 - 1] - q0) @ e0) - JUNTA_RECUO_MM, float((t_ini - q0) @ e0) + PASSO_MM)
		a1 = max(float((s[len(s) - k1] - q1) @ e1) - JUNTA_RECUO_MM, float((t_fim - q1) @ e1) + PASSO_MM)
		n0, n1 = q0 + e0 * a0, q1 + e1 * a1
		if JUNTA_RECUO_MM > 0:
			while k0 > 1 and float((s[k0 - 1] - q0) @ e0) > a0:
				k0 -= 1
			while k1 > 1 and float((s[len(s) - k1] - q1) @ e1) > a1:
				k1 -= 1
		meio = s[k0:len(s) - k1]
		wm = oks[j][k0:len(s) - k1].astype(float)
		if len(meio) < N_CABECA or (wm > 0).sum() < N_CABECA:
			continue
		P = _forma(meio, n0, e0, n1, e1, ctr, wm)
		if P is None:
			continue
		seg = float(np.sum(np.linalg.norm(np.diff(meio, axis=0), axis=1)))
		L["P"], L["npts"] = P, max(8, int(seg / PASSO_MM))
	return M


def _cantos_atuais(M) -> list:
	"""Por canto ``(q, a, b)`` com as retas de agora (o cruzamento, quando o canto é um cruzamento)."""
	out = []
	for j in range(4):
		L0, L1, C = M["lados"][(j - 1) % 4], M["lados"][j], M["cantos"][j]
		q = C["q"]
		if C["cruz"]:
			x = _cruzamento(L0["m1"], L0["e1"], L1["m0"], L1["e0"])
			if x is not None:
				q = x
		out.append((q, L0["e1"], L1["e0"]))
	return out


def _tangentes(M) -> list:
	return [(t1, t2) for (t1, _, t2) in (_arco(q, a, b, M["cantos"][j]["r"]) for j, (q, a, b) in enumerate(_cantos_atuais(M)))]


def desenhar(M, rotulos: bool = False):
	"""O polígono (px, denso, fechado) do modelo :func:`modelo`, ou None quando se cruza. Com ``rotulos``:
	``(poligono, el, tpar)``, por ponto o elemento (4 j + 0 arco do canto j, + 1 reta do início do lado j (a reta
	inteira num lado liso), + 2 curva, + 3 reta do fim) e o parâmetro da curva (NaN fora dela)."""
	partes, el, tp = [], [], []

	def junta(p, e, t=None):
		if len(p):
			partes.append(p)
			el.append(np.full(len(p), e, int))
			tp.append(np.full(len(p), np.nan) if t is None else t)

	cant = _cantos_atuais(M)
	arcos = [_arco(q, a, b, M["cantos"][j]["r"]) for j, (q, a, b) in enumerate(cant)]
	for j in range(4):
		L = M["lados"][j]
		t_ini, t_fim = arcos[j][2], arcos[(j + 1) % 4][0]
		junta(arcos[j][1], 4 * j)
		if L["tipo"] == "F" or L["P"] is None:
			junta(_amostra(t_ini, t_fim), 4 * j + 1)
			continue
		P = L["P"]
		junta(_amostra(t_ini, P[0]), 4 * j + 1)
		tt = np.linspace(0, 1, L["npts"])
		junta(_bspline_base(tt, len(P)) @ P, 4 * j + 2, tt)
		junta(_amostra(P[-1], t_fim), 4 * j + 3)
	v = np.vstack(partes)
	e = np.concatenate(el)
	t = np.concatenate(tp)
	keep = np.r_[True, np.linalg.norm(np.diff(v, axis=0), axis=1) > 1e-6]
	v, e, t = v[keep] / M["mm"], e[keep], t[keep]
	from src.desenho.overrides import is_simple
	if len(v) < 3 or not is_simple(v, touch=False):
		return None
	return (v, e, t) if rotulos else v


def cantos_de(alpha_bool: np.ndarray, mm_per_px: float) -> Optional[tuple]:
	"""``(cantos_mm (4, 2), tipos)`` da máscara (:func:`src.leitura.shape.analyse` do contorno dela), para dar a :func:`modelo`
	de outro contorno da mesma peça; None sem 4 cantos."""
	from src.leitura.shape import analyse
	cs, _ = cv2.findContours(np.asarray(alpha_bool, np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	sh = analyse(max(cs, key=cv2.contourArea)[:, 0, :].astype(float), mm_per_px)
	if not sh.ok or len(sh.corners) != 4:
		return None
	return np.asarray(sh.c, float)[[int(i) for i in sh.corners]], [s.kind for s in sh.sides]


def poligono(contorno_px, mm_per_px: float, suporte=None, cantos=None) -> Optional[np.ndarray]:
	"""O contorno em vetor (píxeis, denso, fechado), ou None (sem 4 cantos, ou um polígono que se cruza):
	:func:`desenhar` de :func:`modelo`."""
	M = modelo(contorno_px, mm_per_px, suporte, cantos)
	return None if M is None else desenhar(M)


def mascara(alpha_bool: np.ndarray, mm_per_px: float, ss: int = 4, suporte=None, cantos=None) -> Optional[np.ndarray]:
	"""Alfa (uint8, anti-aliasing por ``ss`` × sobreamostragem) da peça em vetor a partir da sua máscara, ou None."""
	cs, _ = cv2.findContours(np.asarray(alpha_bool, np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
	v = poligono(c, mm_per_px, suporte, cantos)
	if v is None:
		return None
	H, W = alpha_bool.shape
	big = np.zeros((H * ss, W * ss), np.uint8)
	cv2.fillPoly(big, [np.round((v + 0.5) * ss - 0.5).astype(np.int32)], 255)
	return cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)


def zona_formas(alpha_bool: np.ndarray, mm_per_px: float, raio_mm: float, suporte=None) -> Optional[np.ndarray]:
	"""Bool (o referencial de ``alpha_bool``): os píxeis a menos de ``raio_mm`` da curva de um encaixe ou de um buraco
	do vetor desta máscara (2026-12-14: onde o corte pela cor de :func:`src.desenho.sombra.corte_cor` pode cortar). None sem
	vetor (sem 4 cantos, ou um polígono que se cruza)."""
	a = np.asarray(alpha_bool, bool)
	cs, _ = cv2.findContours(a.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	M = modelo(max(cs, key=cv2.contourArea)[:, 0, :].astype(float), mm_per_px, suporte)
	r = None if M is None else desenhar(M, rotulos=True)
	if r is None:
		return None
	v, el, _ = r
	H, W = a.shape
	q = np.round(v[el % 4 == 2]).astype(int)
	q = q[(q[:, 0] >= 0) & (q[:, 0] < W) & (q[:, 1] >= 0) & (q[:, 1] < H)]
	if not len(q):
		return np.zeros(a.shape, bool)
	img = np.full((H, W), 255, np.uint8)
	img[q[:, 1], q[:, 0]] = 0
	return cv2.distanceTransform(img, cv2.DIST_L2, 5) * float(mm_per_px) <= float(raio_mm)


def _aplicar(M: dict, t: dict, shape: tuple) -> Optional[dict]:
	"""Um traço do pincel da linha sobre o modelo: a linha de agora com a área do traço acrescentada (``peca``) ou
	tirada (``fundo``); os pontos da borda nova onde o traço passou mexem só nos elementos a que estão mais perto
	(uma reta move-se para passar por eles e pelo resto dela; a curva ajusta-se a eles com o resto dela preso onde
	estava; um canto muda o raio do arco); tudo o resto fica igual."""
	import copy
	from src.desenho.strokes import _footprint
	r = desenhar(M, rotulos=True)
	if r is None:
		return None
	v, el, tpar = r
	mm = M["mm"]
	H, W = int(shape[0]), int(shape[1])
	ss = 4
	sub = lambda q: (np.asarray(q, float) + 0.5) * ss - 0.5
	old = np.zeros((H * ss, W * ss), np.uint8)
	cv2.fillPoly(old, [np.round(sub(v) * 8).astype(np.int32)], 1, cv2.LINE_8, 3)
	f = _footprint(dict(t, pontos=sub(np.asarray(t["pontos"], float).reshape(-1, 2)).tolist(),
						raio_px=float(t["raio_px"]) * ss), (H * ss, W * ss))
	new = (old | f) if t.get("marca") == "peca" else (old & (1 - f))
	if not (new ^ old).any():
		return M
	cs, _ = cv2.findContours(new, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cs:
		return None
	c = (max(cs, key=cv2.contourArea)[:, 0, :].astype(float) + 0.5) / ss - 0.5
	fo = cv2.dilate(_footprint(t, (H, W)), np.ones((3, 3), np.uint8))
	qi = lambda p: np.clip(np.round(p).astype(int), 0, [W - 1, H - 1])
	qc = qi(c)
	b = c[fo[qc[:, 1], qc[:, 0]] > 0]                 # a borda nova onde o traço passou (px)
	if not len(b):
		return M
	qv = qi(v)
	livre = fo[qv[:, 1], qv[:, 0]] == 0                # a linha de agora fora do traço (âncoras)
	near = np.empty(len(b), int)
	for i0 in range(0, len(b), 256):
		d = np.linalg.norm(b[i0:i0 + 256, None, :] - v[None, :, :], axis=2)
		near[i0:i0 + 256] = np.argmin(d, axis=1)
	N = copy.deepcopy(M)
	cant = _cantos_atuais(M)
	bm, vm = b * mm, v * mm
	for e in np.unique(el[near]):
		j, k = divmod(int(e), 4)
		L = N["lados"][j]
		pb = bm[el[near] == e]
		if k == 0:                                     # o canto: o arco passa pelo ponto empurrado mais perto
			q, a, bb = cant[j]
			N["cantos"][j]["r"] = _raio(q, a, bb, pb[int(np.argmin(np.linalg.norm(pb - q, axis=1)))])
			continue
		anc = vm[(el == e) & livre]
		if k in (1, 3):                               # uma reta: passa pelos pontos empurrados e pelo resto dela
			dados = np.vstack([anc, pb]) if len(anc) else pb
			w = np.r_[np.ones(len(anc)), np.full(len(pb), PUXADO_PESO)]
			if len(dados) < 2:
				continue
			m, d = _reta(dados, w)
			if L["tipo"] == "F" or L["P"] is None:
				L["m0"], L["e0"] = m, _orienta(d, L["e0"])
				L["m1"], L["e1"] = m, -L["e0"]
			elif k == 1:
				L["m0"], L["e0"] = m, _orienta(d, L["e0"])
				P = L["P"]
				a0 = float(np.linalg.norm(P[1] - P[0]))
				P[0] = m + L["e0"] * float((P[0] - m) @ L["e0"])
				P[1] = P[0] + a0 * L["e0"]
			else:
				L["m1"], L["e1"] = m, _orienta(d, L["e1"])
				P = L["P"]
				a1 = float(np.linalg.norm(P[-2] - P[-1]))
				P[-1] = m + L["e1"] * float((P[-1] - m) @ L["e1"])
				P[-2] = P[-1] + a1 * L["e1"]
			continue
		# a curva: segue os pontos empurrados, o resto dela preso onde estava
		P = L["P"]
		sel = el == e
		tb = tpar[near[el[near] == e]]
		ta = tpar[sel & livre]
		alvo = np.vstack([vm[sel & livre], pb])
		tt = np.r_[ta, tb]
		w = np.r_[np.ones(len(ta)), np.full(len(tb), PUXADO_PESO)]
		B = _bspline_base(tt, len(P))
		L["P"] = _cabeca_lsq(B, alvo, w, P[0], L["e0"], P[-1], L["e1"])
	return N


def empurrar(contorno_px, tracos, shape: tuple, mm_per_px: float, suporte=None) -> Optional[np.ndarray]:
	"""O pincel da linha (2026-12-11, pedido do Tiago: «um pincel próprio para editar o vetor»): ``tracos`` são traços
	normalizados (:func:`src.desenho.strokes.validar_tracos`) de ferramenta ``linha``, por ordem, sobre a linha em vetor de
	``contorno_px`` (a mesma de :func:`poligono`); ``marca`` ``peca`` empurra-a para fora, ``fundo`` para dentro. Cada
	traço mexe só no que toca (:func:`_aplicar`): a linha passa onde o Tiago a pôs e continua feita de retas, cantos e
	curvas lisas. Referencial do recorte ``shape`` = (h, w). None quando a linha deixa de ser válida (cruza-se)."""
	M = modelo(contorno_px, mm_per_px, suporte)
	if M is None:
		return None
	for t in tracos:
		M = _aplicar(M, t, shape)
		if M is None:
			return None
	return desenhar(M)
