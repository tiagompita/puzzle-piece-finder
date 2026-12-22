"""Ronda «sombra», F1: forma do modelo da sombra (§2.2 do plano), decidida SÓ com as folhas de afinação.

Lê as medições de ``medir.py``. Peças com contorno manual ficam fora (Tiago, 2026-12-02: só validação, linha própria).

1. Curva por folha ``w_s(φ)`` (mediana por sector de 22,5°) nas folhas com ≥ 5 peças cujos pontos válidos cobrem ≥ 12
   dos 16 sectores (≥ 3 pontos por sector); a curva só usa sectores com ≥ 20 pontos (os outros: a curva global).
2. Curva global = mediana por sector dos pontos válidos das folhas de afinação.
3. Regra (fixada no plano): desvio-padrão entre folhas de afinação de cada sector ≤ 0,15 mm e nenhuma folha com a
   direção dominante (argmax da curva suavizada [¼ ½ ¼], com interpolação parabólica) a > 30° da global → modelo
   global; senão por folha (global nas folhas sem dados; família divergente sem dados → sem modelo).
4. Termo de posição: regressão do desvio contra a posição na folha (E/O contra x, N/S contra y, normalizadas a 0..1)
   nos pontos de afinação; a variação ao longo da folha (|declive|) > 0,3 mm → o modelo ganharia o termo.
5. P1: C1 aplicado à afinação (contorno de encaixe sem δ, nas claras): |med(S) − med(N)| e |med(O) − med(E)| ≤ 0,20.

uso: python -m tools.diagnostico.sombra.modelo <cópia>   (grava docs/diagnostico/sombra/modelo.json)
"""
import glob
import json
import os
import sys
import time

import numpy as np

from tools.diagnostico.sombra import comum as C

MIN_PECAS, MIN_SECT, MIN_PTS_SECT_PECA, MIN_PTS_SECT = 5, 12, 3, 20
STD_MAX, DIR_MAX, POS_MAX = 0.15, 30.0, 0.30
DIRS = {"E": 0.0, "S": 90.0, "W": 180.0, "N": 270.0}


def carregar():
	out = {}
	for fp in sorted(glob.glob(os.path.join(C.SCRATCH, "sombra", "medida", "S*.pkl"))):
		r = C.ler_pickle(fp)
		out[r["scan"]] = r
	return out


def pontos(folha, *, incluir_manual=False):
	"""Pontos válidos (phi, off, x, y) das peças da folha (sem as de contorno manual, salvo pedido)."""
	P, O, X, Y, n_ok = [], [], [], [], 0
	H, W = folha["shape_hw"]
	for d in folha["pecas"].values():
		if d["flags"]["manual_override"] and not incluir_manual:
			continue
		v = d["valid"]
		if not v.any():
			continue
		s = C.sector_de(d["phi"][v])
		cnt = np.bincount(s, minlength=C.N_SECT)
		n_ok += int((cnt >= MIN_PTS_SECT_PECA).sum() >= MIN_SECT)
		P.append(d["phi"][v])
		O.append(d["off"][v])
		X.append(d["xy"][v, 0] / W)
		Y.append(d["xy"][v, 1] / H)
	if not P:
		return None
	return {"phi": np.concatenate(P), "off": np.concatenate(O), "x": np.concatenate(X), "y": np.concatenate(Y), "n_pecas_ok": n_ok}


def curva(phi, off, fallback=None):
	s = C.sector_de(phi)
	c = np.full(C.N_SECT, np.nan)
	n = np.bincount(s, minlength=C.N_SECT)
	for k in range(C.N_SECT):
		if n[k] >= MIN_PTS_SECT:
			c[k] = float(np.median(off[s == k]))
	if fallback is not None:
		c = np.where(np.isfinite(c), c, fallback)
	return c, n


def direcao(c):
	c = np.asarray(c, float)
	sm = 0.25 * np.roll(c, 1) + 0.5 * c + 0.25 * np.roll(c, -1)
	k = int(np.nanargmax(sm))
	a, b, d = sm[(k - 1) % C.N_SECT], sm[k], sm[(k + 1) % C.N_SECT]
	den = a - 2 * b + d
	sub = 0.5 * (a - d) / den if den != 0 else 0.0
	return float(((k + np.clip(sub, -0.5, 0.5)) * 360.0 / C.N_SECT) % 360.0)


def angd(a, b):
	return abs((a - b + 180.0) % 360.0 - 180.0)


def por_direcao(phi, off):
	out = {}
	for nm, a in DIRS.items():
		m = np.abs((phi - a + 180.0) % 360.0 - 180.0) < 45.0
		out[nm] = {"n": int(m.sum()), "mediana": (round(float(np.median(off[m])), 3) if m.sum() else None),
				   "p10": (round(float(np.percentile(off[m], 10)), 3) if m.sum() else None),
				   "p90": (round(float(np.percentile(off[m], 90)), 3) if m.sum() else None),
				   "p5": (round(float(np.percentile(off[m], 5)), 3) if m.sum() else None),
				   "frac_lt_-0.30": (round(float(np.mean(off[m] < -0.30)), 4) if m.sum() else None)}
	return out


def residuo(d, c_der_mm):
	"""Desvio contorno de ENCAIXE − face nos pontos válidos de uma peça, no mesmo raio da medição: ``off`` menos o recuo
	do contorno de encaixe ao longo da normal do índice nesse ponto (:func:`comum.recuo_no_raio`)."""
	v = d["valid"]
	if not v.any() or c_der_mm is None:
		return None
	ph = np.radians(d["phi"][v].astype(float))
	n = np.stack([np.cos(ph), np.sin(ph)], 1)
	rec = C.recuo_no_raio(c_der_mm, d["xy"][v].astype(float) * d["mmpp"], n)
	ok = np.isfinite(rec)
	return d["phi"][v][ok], d["off"][v][ok] - rec[ok]


def modelo_fn(mod):
	"""``scan_id -> wfun | None`` a partir do JSON do modelo."""
	g = C.wfun_de(mod["global"])
	por = {k: C.wfun_de(v) for k, v in (mod.get("por_folha") or {}).items()}
	sem = set(mod.get("sem_modelo") or [])

	def f(sid):
		if sid in sem:
			return None
		if mod["tipo"] == "por_folha" and sid in por:
			return por[sid]
		return g
	return f


def main(argv=None):
	t0 = time.time()
	F = carregar()
	afin = [s for s in F if F[s]["parte"] == "afinacao"]
	# 2. global (afinação)
	pa = [pontos(F[s]) for s in afin]
	pa = [p for p in pa if p is not None]
	gphi = np.concatenate([p["phi"] for p in pa])
	goff = np.concatenate([p["off"] for p in pa])
	g, gn = curva(gphi, goff)
	g = np.where(np.isfinite(g), g, 0.0)
	gdir = direcao(g)
	# 1. por folha (todas: auto-calibração), decisão só com as de afinação
	folhas = {}
	for s, fo in sorted(F.items()):
		p = pontos(fo)
		info = {"kind": fo["kind"], "parte": fo["parte"], "lote": fo["lote"], "n_pecas": len(fo["pecas"]),
				"n_pecas_cobertura": (p["n_pecas_ok"] if p else 0), "n_pontos": (int(len(p["off"])) if p else 0)}
		if p is not None and p["n_pecas_ok"] >= MIN_PECAS:
			c, n = curva(p["phi"], p["off"], fallback=g)
			info["curva"] = [round(float(x), 3) for x in c]
			info["direcao"] = round(direcao(c), 1)
			info["dif_direcao_global"] = round(angd(direcao(c), gdir), 1)
			info["por_direcao"] = por_direcao(p["phi"], p["off"])
		folhas[s] = info
	com = [s for s in afin if "curva" in folhas[s]]
	M = np.array([folhas[s]["curva"] for s in com])
	std = M.std(0) if len(com) >= 2 else np.zeros(C.N_SECT)
	dirmax = max((folhas[s]["dif_direcao_global"] for s in com), default=0.0)
	tipo = "global" if (float(std.max()) <= STD_MAX and dirmax <= DIR_MAX) else "por_folha"
	# famílias (todas as folhas com curva: só para o registo e para a regra das folhas sem dados)
	fam = {}
	for k in ("soltas", "montado", "blocos", "gt"):
		ss = [s for s in folhas if folhas[s]["kind"] == k and "curva" in folhas[s]]
		pp = [pontos(F[s]) for s in folhas if folhas[s]["kind"] == k]
		pp = [p for p in pp if p is not None and len(p["off"])]
		if pp:
			c, _ = curva(np.concatenate([p["phi"] for p in pp]), np.concatenate([p["off"] for p in pp]), fallback=g)
			fam[k] = {"folhas_com_curva": ss, "curva": [round(float(x), 3) for x in c], "direcao": round(direcao(c), 1),
					  "dif_direcao_global": round(angd(direcao(c), gdir), 1),
					  "max_dif_sector_global": round(float(np.max(np.abs(c - g))), 3)}
	sem_modelo = []
	if tipo == "por_folha":
		for s, info in folhas.items():
			if "curva" not in info:
				fk = fam.get(info["kind"])
				if fk and fk["dif_direcao_global"] > DIR_MAX:
					sem_modelo.append(s)
	# 4. termo de posição (afinação)
	pos = {}
	X = np.concatenate([p["x"] for p in pa])
	Y = np.concatenate([p["y"] for p in pa])
	for nm, a in DIRS.items():
		m = np.abs((gphi - a + 180.0) % 360.0 - 180.0) < 45.0
		u = X[m] if nm in ("E", "W") else Y[m]
		A = np.vstack([np.ones(m.sum()), u]).T
		coef = np.linalg.lstsq(A, goff[m], rcond=None)[0]
		pos[nm] = {"declive_mm_por_folha": round(float(coef[1]), 3), "n": int(m.sum())}
	pos_max = max(abs(v["declive_mm_por_folha"]) for v in pos.values())
	mod = {"tipo": tipo, "global": [round(float(x), 3) for x in g], "direcao_global": round(gdir, 1),
		   "n_pontos_global": [int(x) for x in gn],
		   "por_folha": ({s: folhas[s]["curva"] for s in folhas if "curva" in folhas[s]} if tipo == "por_folha" else {}),
		   "sem_modelo": sem_modelo, "termo_posicao": pos_max > POS_MAX}
	# 5. P1: C1 na afinação (claras, sem contorno manual)
	fn = modelo_fn(mod)
	from src.projeto.state import Project
	from tools.diagnostico.sombra import loo as LOO
	pr = Project.open((argv or sys.argv[1:])[0])
	med = {pid: d for s in afin for pid, d in F[s]["pecas"].items()}
	lados = LOO.Lados(pr, med, fn, delta=0.0, modo="encaixe")
	ph, rs, ph0, of0 = [], [], [], []
	for s in afin:
		for d in F[s]["pecas"].values():
			if d["flags"]["manual_override"] or not d["valid"].any():
				continue
			r = residuo(d, lados.contorno(d["id"]))
			if r is None:
				continue
			ph.append(r[0])
			rs.append(r[1])
			ph0.append(d["phi"][d["valid"]])
			of0.append(d["off"][d["valid"]])
	ph, rs = np.concatenate(ph), np.concatenate(rs)
	antes = por_direcao(np.concatenate(ph0), np.concatenate(of0))
	depois = por_direcao(ph, rs)
	asim = {"S-N": round(depois["S"]["mediana"] - depois["N"]["mediana"], 3),
			"W-E": round(depois["W"]["mediana"] - depois["E"]["mediana"], 3)}
	asim0 = {"S-N": round(antes["S"]["mediana"] - antes["N"]["mediana"], 3),
			 "W-E": round(antes["W"]["mediana"] - antes["E"]["mediana"], 3)}
	p1 = abs(asim["S-N"]) <= 0.20 and abs(asim["W-E"]) <= 0.20
	out = {"regras": {"MIN_PECAS": MIN_PECAS, "MIN_SECT": MIN_SECT, "MIN_PTS_SECT_PECA": MIN_PTS_SECT_PECA,
					  "MIN_PTS_SECT": MIN_PTS_SECT, "STD_MAX": STD_MAX, "DIR_MAX": DIR_MAX, "POS_MAX": POS_MAX},
		   "decisao": {"tipo": tipo, "std_max_entre_folhas_afinacao": round(float(std.max()), 3),
					   "std_por_sector": [round(float(x), 3) for x in std],
					   "dif_direcao_max_afinacao": dirmax, "folhas_afinacao_com_curva": com,
					   "termo_posicao_variacao_max_mm": round(pos_max, 3)},
		   "modelo": mod, "termo_posicao": pos, "familias": fam, "folhas": folhas,
		   "P1_afinacao": {"antes": antes, "depois_sem_delta": depois, "assimetria_antes": asim0,
						   "assimetria_depois": asim, "passa": p1},
		   "segundos": round(time.time() - t0, 1)}
	C.guardar_json(os.path.join(C.OUT_DOCS, "modelo.json"), out)
	print(json.dumps({k: out[k] for k in ("decisao", "P1_afinacao")}, ensure_ascii=False, indent=1))
	print("global", mod["global"], "dir", mod["direcao_global"])
	print("termo_posicao", pos)
	for k, v in fam.items():
		print("familia", k, v["direcao"], v["dif_direcao_global"], v["max_dif_sector_global"], len(v["folhas_com_curva"]))
	for s, info in folhas.items():
		print(s, info["kind"], info["parte"], info["n_pecas_cobertura"], info.get("direcao"), info.get("dif_direcao_global"))


if __name__ == "__main__":
	sys.exit(main())
