"""Ponto 1 da ronda 2026-12-03: tempo até preencher um lugar, e onde a peça certa esteve entretanto.

Só leitura (log + registo de previsões + pausas refeitas do log). Para cada lugar preenchido no período (preenchimento
não desfeito) com m >= 2 vizinhas colocadas no momento de ser preenchido:

* ``espera`` = do evento em que o lugar ficou com esse m (o máximo que teve) até ao preenchimento, em minutos de relógio
  (início cortado no arranque do servidor quando era anterior: ``antes_do_arranque``) e em peças postas entretanto;
* pelo registo de previsões (estados com ``log_n`` nesse intervalo): desde quando a peça que acabou lá foi a 1.ª do
  ranking (``rank1``) e desde quando teve «cartão possível» (``comum`` docstring); por estado, o motivo de não haver
  cartão para ela: ``fora_pool``, ``rank2``/``rank3``/``rank>3`` (outra peça à frente), ``sem_regra`` (é a 1.ª mas a
  margem não cai em nenhuma regra ligada), ``cadeia``, ``noutro_cartao`` (a afetação deu-a a outro lugar com cartão),
  ``afetacao`` (a afetação deu-a a outro lugar sem cartão, ou deu outra peça a este), ``pausa``, ``cartao``.

uso: python tools/diagnostico/registo/p1_tempo.py <cópia do projeto> <saída.json>
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.projeto.state import Project  # noqa: E402


def reason(st, cell, piece, n, pt):
	if st is None:
		return "sem_estado"
	h = st["buracos"].get(cell)
	if piece not in st["pool"]:
		return "fora_pool"
	if h is None:
		return "sem_buraco"
	ids = [c["id"] for c in h["top"]]
	if not ids or ids[0] != piece:
		k = ids.index(piece) + 1 if piece in ids else None
		return f"rank{k}" if k else "rank>3"
	rg = h.get("regra")
	if h.get("cadeia"):
		return "cadeia"
	if rg is None:
		return "sem_regra"
	if h.get("atrib") not in (None, piece):
		other = [c for c, r in st["buracos"].items() if r.get("atrib") == piece and r.get("regra") and r["top"]
				 and r["top"][0]["id"] == piece and c != cell]
		return "noutro_cartao" if other else "afetacao"
	if K.paused_at(pt, rg, n):
		return "pausa"
	return "cartao"


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	pr = Project.open(copia)
	evs = K.load_log(copia)
	i0 = next(i for i, e in enumerate(evs) if e.get("t", "") >= K.PERIODO_T0)
	t0 = K.ts(K.PERIODO_T0)
	rp = K.replay(evs, pr.profile)
	pt = K.pause_timeline(evs)
	sts = K.states(copia)
	keys = [s["log_n"] for s in sts]
	import bisect
	fills_ok = [f for f in rp["fills"] if not f["desfeito"]]
	fill_idx = sorted(f["i"] for f in fills_ok)
	rows = []
	for f in fills_ok:
		if f["i"] < i0:
			continue
		cell = tuple(f["cell"])
		hist = [(i, m) for i, m in rp["m_hist"].get(cell, []) if i < f["i"]]
		if not hist or hist[-1][1] is None:
			continue
		m_fill = hist[-1][1]
		# start of the empty stretch: last time the cell was occupied before the fill
		emp = [i for i in rp["empties"].get(cell, []) if i < f["i"]]
		s0 = emp[-1] if emp else -1
		reach = None
		for i, m in reversed(hist):
			if i < s0:
				break
			if m is None or m < m_fill:
				break
			reach = i
		if reach is None:
			continue
		t_reach = K.ts(evs[reach]["t"]) if reach >= 0 and evs[reach].get("t") else None
		t_fill = K.ts(f["t"])
		antes = t_reach is None or t_reach < t0
		start_t = max(t_reach or t0, t0)
		n_between = bisect.bisect_left(fill_idx, f["i"]) - bisect.bisect_right(fill_idx, reach)
		# states in (reach, fill]: log_n - 1 >= reach and log_n <= fill
		a = bisect.bisect_left(keys, reach + 1)
		b = bisect.bisect_right(keys, f["i"])
		seq = []
		first_r1 = first_card = None
		cnt = collections.Counter()
		prev_reason, prev_t = None, None
		dur = collections.Counter()
		for st in sts[a:b]:
			r = reason(st, cell, f["piece"], st["log_n"], pt)
			t_st = max(K.ts(evs[st["log_n"] - 1]["t"]), t0) if st["log_n"] > 0 else t0
			cnt[r] += 1
			if prev_reason is not None:
				dur[prev_reason] += max(0.0, t_st - prev_t)
			prev_reason, prev_t = r, t_st
			if first_r1 is None and r not in ("fora_pool", "sem_buraco", "sem_estado") and not r.startswith("rank"):
				first_r1 = t_st
			if first_card is None and r == "cartao":
				first_card = t_st
			seq.append((st["log_n"], r))
		if prev_reason is not None:
			dur[prev_reason] += max(0.0, t_fill - prev_t)
		h_last = sts[b - 1]["buracos"].get(cell) if b - 1 >= a else None
		rows.append({
			"cell": list(cell), "piece": f["piece"], "origem": f["origem"], "regra": (f["origem"] if f["origem"].startswith("grupo") else (f["regra"] or f["origem"])),
			"zona": K.region(pr.profile, cell), "m": m_fill, "i_reach": reach, "i_fill": f["i"], "t_fill": f["t"],
			"antes_do_arranque": antes, "espera_s": t_fill - start_t, "pecas_entretanto": n_between,
			"rank1_s": (t_fill - first_r1) if first_r1 is not None else None,
			"cartao_s": (t_fill - first_card) if first_card is not None else None,
			"n_estados": len(seq), "motivos": dict(cnt), "motivos_s": {k: round(v) for k, v in dur.items()},
			"ultimo": ({k: h_last.get(k) for k in ("regra", "d1", "margem", "atrib", "cadeia")} if h_last else None),
		})
	# summaries
	summ = {}
	for key in ("m", "zona", "regra"):
		g = collections.defaultdict(list)
		for r in rows:
			g[str(r[key])].append(r)
		summ[key] = {k: {"espera_min": K.dist([x["espera_s"] / 60 for x in v]),
						 "pecas_entretanto": K.dist([x["pecas_entretanto"] for x in v]),
						 "desde_rank1_min": K.dist([x["rank1_s"] / 60 for x in v if x["rank1_s"] is not None]),
						 "desde_cartao_min": K.dist([x["cartao_s"] / 60 for x in v if x["cartao_s"] is not None]),
						 "sem_cartao_antes": sum(1 for x in v if x["cartao_s"] is None)}
					 for k, v in sorted(g.items())}
	worst = sorted([r for r in rows if r["m"] >= 2], key=lambda r: -r["espera_s"])[:10]
	out = {"i0": i0, "periodo_t0": K.PERIODO_T0, "n": len(rows), "resumo": summ, "piores": worst, "linhas": rows,
		   "pausas": {r: [(i, p, evs[i]["t"] if i >= 0 else None) for i, p in v] for r, v in pt.items()}}
	K.write_json(saida, out)
	for key in ("m", "regra", "zona"):
		print("==", key)
		for k, v in summ[key].items():
			print(f"  {k:16s} n={v['espera_min'].get('n')} espera {v['espera_min']}  peças {v['pecas_entretanto']}  "
				  f"rank1 {v['desde_rank1_min']}  cartão {v['desde_cartao_min']}  sem cartão {v['sem_cartao_antes']}")
	print("== piores")
	for r in worst:
		print(r["cell"], r["piece"], r["regra"], r["m"], f"{r['espera_s'] / 60:.1f} min", r["pecas_entretanto"], "peças",
			  r["motivos_s"], r["antes_do_arranque"])


if __name__ == "__main__":
	main()
