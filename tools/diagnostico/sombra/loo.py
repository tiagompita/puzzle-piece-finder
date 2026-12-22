"""Ronda «sombra»: lados por variante (hoje / contorno de encaixe V1 / V2) e o leave-one-out do molde em todas as zonas.

Leave-one-out (como ``tools/diagnostico/ceu/d1201t_rot.py``, alargado a todas as zonas e a todas as colocadas): cada peça
colocada X sai do tabuleiro (``fit.hole_queries(exclude_piece=X)``); com cada vizinha sozinha (m = 1) e com todas as
vizinhas reais quando são ≥ 2 (o buraco verdadeiro, «m ≥ 2») calcula o custo das 4 rotações de cada candidata do pool
atual (``fit.pool_ids``) mais X. Guarda d1/d2 com X («presente») e sem X («ausente»), a posição de X, a rotação escolhida
contra o θ colocado (< 45°) e o RMS do perfil do lado verdadeiro (para o ``RMS_SCALE``). As regras de sugestão
(``fit.suggestion_rule`` + ``fit.uma_zone_ok``) aplicam-se depois, com o ``t_abs`` que se quiser (:func:`regras`).

Os lados do molde vêm de :class:`Lados` (substitui ``_Cache.eroded`` numa instância: nada se grava no projeto).
"""
import itertools
import time

import numpy as np

from src.encaixe import fit
from tools.diagnostico.ceu.d1201t_rot import angdiff, rot_costs
from tools.diagnostico.sombra import comum as C

__all__ = ["Lados", "run", "regras", "resumo"]

L_CLARA_V2 = 70.0          # V2: só peças com L* mediano ≥ 70 (§5, F2)
EROSAO_HOJE = 0.60


class Lados:
	"""``pid -> lados do molde`` de uma variante. ``modo``: ``hoje`` (erosão isotrópica 0,60) ou ``encaixe`` (contorno
	derivado: ``w(φ)·outside_ok + delta``). ``modelo(scan_id) -> wfun | None`` (None = sem modelo: lados de hoje).
	``so_claras``: V2 (as peças com L* mediano < 70 ficam com os lados de hoje). ``quedas``: peças que caíram para os
	lados de hoje e porquê (C9)."""

	def __init__(self, pr, medidas=None, modelo=None, delta=0.0, modo="hoje", so_claras=False, erosao_hoje=EROSAO_HOJE):
		self.pr, self.med, self.modelo, self.delta = pr, medidas or {}, modelo, float(delta)
		self.modo, self.so_claras, self.e0 = modo, so_claras, erosao_hoje
		self.mem, self.quedas, self.usa = {}, {}, set()

	def hoje(self, sh):
		return fit.eroded_sides(sh, self.e0) or list(sh.sides)

	def contorno(self, pid, delta=None):
		"""Contorno de encaixe (mm) de ``pid`` ou None quando a variante lhe dá os lados de hoje."""
		sh = self.pr.shape(pid)
		m = self.med.get(pid)
		if sh is None or not sh.ok or m is None or "phi_c" not in m:
			return None
		if self.so_claras and not (m["L_med"] >= L_CLARA_V2):
			return None
		wf = self.modelo(m["scan"]) if self.modelo else None
		if wf is None:
			return None
		cm = np.asarray(sh.c, float)
		w = wf(m["phi_c"]) * m["ok_c"]
		return C.contorno_derivado(cm, C.normais_mm(cm), w, self.delta if delta is None else delta)

	def __call__(self, pid):
		if pid in self.mem:
			return self.mem[pid]
		sh = self.pr.shape(pid)
		if sh is None or not sh.ok:
			self.mem[pid] = None
			return None
		out = None
		if self.modo == "encaixe":
			cand = self.contorno(pid)
			if cand is not None:
				out, why = C.lados_derivados(sh, cand)
				if out is None:
					self.quedas[pid] = why
				else:
					self.usa.add(pid)
		if out is None:
			out = self.hoje(sh)
		self.mem[pid] = out
		return out


def _stats(J, ids, x=None):
	v = J[ids]
	fin = np.isfinite(v)
	if not fin.any():
		return None, None, None
	order = ids[fin][np.argsort(v[fin], kind="stable")]
	d1 = float(J[order[0]])
	d2 = float(J[order[1]]) if len(order) > 1 else None
	rk = None
	if x is not None:
		w = np.where(order == x)[0]
		rk = int(w[0]) + 1 if len(w) else None
	return d1, d2, rk


def run(pr, lados, xs, *, rms_scale=fit.RMS_SCALE, progresso=False):
	"""Linhas do leave-one-out para as peças ``xs`` (colocadas) com os lados ``lados``."""
	calib = fit.calibration(pr)
	old = fit.RMS_SCALE
	fit.RMS_SCALE = float(rms_scale)
	try:
		cache = fit._Cache(pr, calib)
		cache.eroded = lados
		dcache = {}
		sigma = fit.board_sigma(pr, cache, dcache)["sigma"]
		prof = pr.profile
		pool = fit.pool_ids(pr)
		items = fit.pool_items(pr, pieces=sorted(set(pool) | set(xs)), cache=cache)
		pa = fit.pool_arrays(items)
		pos = {pid: i for i, pid in enumerate(pa.ids)}
		pool_idx = np.array([pos[p] for p in pool if p in pos])
		rows = []
		t0 = time.time()
		for n, X in enumerate(xs):
			if X not in pos:
				continue
			th_true = fit.placed_theta(pr, X)
			if th_true is None:
				continue
			cell = tuple(pr.piece(X).celula)
			qs = fit.hole_queries(pr, cells=[cell], exclude_piece=X, cache=cache, dcache=dcache)
			if not qs:
				continue
			q = qs[0]
			subs = [("m1", (s,)) for s in q.sides]
			if len(q.sides) >= 2:
				subs.append(("full", tuple(q.sides)))
			px = pos[X]
			it = pa.items[px]
			for kind, sub in subs:
				h = fit.HoleQuery(cell=q.cell, sides=list(sub), zone=q.zone, f_required=q.f_required)
				R = rot_costs(h, pa, calib, sigma)
				J = R.min(0)
				d1, d2, rk = _stats(J, np.append(pool_idx, px), px)
				if d1 is None:
					continue
				a1, a2, _ = _stats(J, pool_idx)
				rx = R[:, px]
				thetas = [fit.theta_for(h, it, r, sigma) for r in range(4)]
				diffs = [angdiff(t, th_true) if t is not None else 999 for t in thetas]
				r_true = int(np.argmin(diffs))
				r_best = int(np.argmin(rx))
				row = {"X": X, "scan": pr.piece(X).scan_id, "cell": list(cell), "zone": q.zone,
					   "zone_ok": bool(fit.uma_zone_ok(prof, cell)), "kind": kind, "m": len(sub), "m_real": len(q.sides),
					   "viz": [s.piece_id for s in sub], "d1": d1, "d2": d2, "rank": rk, "top1": rk == 1,
					   "J_X": float(rx.min()) if np.isfinite(rx.min()) else None, "rot_ok": r_best == r_true,
					   "a_d1": a1, "a_d2": a2}
				if kind == "m1":
					hs = sub[0]
					j = (sigma * fit.DIR_IDX[hs.direction] + r_true) % 4
					sc = fit.side_costs(hs, pa, calib)
					row["rms_true"] = float(sc["rms"][px, j])
				rows.append(row)
			if progresso and (n + 1) % 100 == 0:
				print(f"  loo {n + 1}/{len(xs)} {time.time() - t0:.0f} s", flush=True)
		return rows
	finally:
		fit.RMS_SCALE = old


def regras(row, calib, *, ausente=False):
	"""Regra que mostraria o rank 1 (``alta`` | ``uma_vizinha`` | ``testar_*`` | None), com a condição de zona."""
	d1, d2 = (row["a_d1"], row["a_d2"]) if ausente else (row["d1"], row["d2"])
	if d1 is None:
		return None
	r = fit.suggestion_rule(row["m"], d1, d2, calib)
	if r is not None and r != fit.REGRA_ALTA and not row["zone_ok"]:
		return None
	return r


def resumo(rows, calib, filtro=lambda r: True):
	"""Contagens por m (m = 1 e m ≥ 2): 1.ª certa, rotação errada entre as 1.ª certas, sugestões por regra."""
	out = {}
	for mk, sel in (("m=1", lambda r: r["kind"] == "m1"), ("m>=2", lambda r: r["kind"] == "full")):
		S = [r for r in rows if sel(r) and filtro(r)]
		T = [r for r in S if r["top1"]]
		d = {"n": len(S), "top1": len(T), "rot_errada": sum(not r["rot_ok"] for r in T), "sugestoes": {}}
		for r in S:
			g = regras(r, calib)
			if g is None:
				continue
			e = d["sugestoes"].setdefault(g, {"certas": 0, "erradas": 0})
			e["certas" if r["top1"] else "erradas"] += 1
		d["alta_erradas"] = d["sugestoes"].get("alta", {}).get("erradas", 0)
		d["mostradas_certas"] = sum(v["certas"] for v in d["sugestoes"].values())
		d["mostradas_erradas"] = sum(v["erradas"] for v in d["sugestoes"].values())
		out[mk] = d
	return out


def pecas_colocadas(pr, partes=None):
	"""Peças colocadas com célula (as X do leave-one-out), opcionalmente só das folhas de ``partes``."""
	out = []
	for p in pr.pieces.values():
		if p.estado != "colocada" or p.celula is None:
			continue
		if partes is not None and C.parte_de(p.scan_id) not in partes:
			continue
		out.append(p.id)
	return sorted(out)


def subconjuntos(q):
	return [s for k in range(1, len(q.sides) + 1) for s in itertools.combinations(q.sides, k)]
