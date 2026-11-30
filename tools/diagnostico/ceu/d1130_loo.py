"""Ronda 2026-11-30 (diagnóstico do céu), passo 3: precisão estimada de cada variante de regra por leave-one-out.

Lê as amostras do leave-one-out de ``r1128_pi.py`` (``<pi>_amostras.pkl``: cada colocada do céu tirada do tabuleiro,
com cada vizinha sozinha (m = 1) e cada par (m = 2), pool = soltas + a peça («presente») ou só as soltas («ausente»))
e aplica as regras das variantes de ``d1130_funil.py`` (sem a afetação conjunta, que o LOO não modela):

* V0: m >= 2, margem >= margin_min, d1 <= t_abs; certo se a 1.ª é a peça;
* V1: V0 + m = 1 com a mesma regra;
* V2: margem >= 1,3 com qualquer m;
* V3: d1 <= t_abs com qualquer m; «certo» se a peça está no top-3 (o Tiago experimenta até 3).

Precisão com a peça no pool em fração pi: ``pi P(mostra|presente) P(certo|mostra) / (pi P(mostra|presente) +
(1 - pi) P(mostra|ausente))``. Estratos: peças de lotes (``log``, as que faltam são todas de lotes) e todas.

uso: python tools/diagnostico/ceu/d1130_loo.py <pi_amostras.pkl> <pi.json> <saída.json>
"""
import json
import math
import pickle
import sys

PIS = (0.5, 0.73, 0.9)


def wilson(k, n, z=1.96):
	if n == 0:
		return (None, None)
	p = k / n
	d = 1 + z * z / n
	c = p + z * z / (2 * n)
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
	return (round((c - h) / d, 3), round((c + h) / d, 3))


def regra(var, m, st, t_abs, mmin):
	d1, _d2, mg, _rk = st
	if d1 is None or d1 > t_abs:
		return False
	if var == "V0":
		return m >= 2 and mg is not None and mg >= mmin
	if var == "V1":
		return mg is not None and mg >= mmin
	if var == "V2":
		return mg is not None and mg >= 1.3
	if var == "V3":
		return True
	raise ValueError(var)


def certo(var, st):
	rk = st[3]
	return rk is not None and (rk <= 3 if var == "V3" else rk == 1)


def main(argv=None):
	argv = argv or sys.argv[1:]
	S = pickle.load(open(argv[0], "rb"))
	P = json.load(open(argv[1], encoding="utf-8"))
	t_abs, mmin = P["calib"]["t_abs"], P["calib"]["margin_min"]
	out = {}
	for var in ("V0", "V1", "V2", "V3"):
		for fx in ("log", "todas"):
			for m in (1, 2):
				rows = [r for r in S if r["m"] == m and (fx == "todas" or r["fx"] == fx)]
				if not rows:
					continue
				shp = [r for r in rows if regra(var, m, r["p"], t_abs, mmin)]
				ok = sum(1 for r in shp if certo(var, r["p"]))
				sha = sum(1 for r in rows if regra(var, m, r["a"], t_abs, mmin))
				ps, pa = len(shp) / len(rows), sha / len(rows)
				pc = ok / len(shp) if shp else None
				d = {"n": len(rows), "n_pecas": len({r["X"] for r in rows}), "P_mostra_presente": round(ps, 3),
					 "P_certo_se_mostra": (round(pc, 3) if pc is not None else None), "ic_certo": wilson(ok, len(shp)),
					 "P_mostra_ausente": round(pa, 3)}
				for pi in PIS:
					den = pi * ps + (1 - pi) * pa
					d[f"precisao_pi{pi}"] = round(pi * ps * (pc or 0) / den, 3) if den else None
				out[f"{var} X={fx} m={m}"] = d
	with open(argv[2], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	for k, v in out.items():
		print(k, v)


if __name__ == "__main__":
	main()
