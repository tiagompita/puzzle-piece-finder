"""Ponto 3 da ronda 2026-12-03: as recusas («Não encaixa») e o que eram.

Só leitura (log + registo de previsões). Para cada ``hole_rejected`` (por omissão só as do período; ``--tudo`` = o log
inteiro), com o motivo do ``rejection_noted`` que lhe aponta (``ref_t``):

* destino da peça recusada no fim do log: ``mesmo_lugar`` (acabou nesse lugar: erro na mesa ou acerto tardio),
  ``noutro_lugar`` (célula, distância em células, se é a gémea do lugar), ``por_por`` (ainda solta / em grupo);
* quem ficou no lugar: a peça e se estava no top-3 do ranking no estado da recusa (e em que posição);
* sinais de outra causa depois da recusa: uma vizinha do lugar rodada (``piece_rotated``) ou tirada (``unplaced``) depois
  (vizinha mal posta), a peça recusada re-segmentada / com contorno manual / com report (contorno mal lido);
* faixa da regra (para ``fim_zona``: a célula de ``FIM_FAIXAS``) e a precisão realizada por faixa contra o teto da
  medição B2 (``privado/prompts/2026-12-02-ceu-parou.md``).

uso: python tools/diagnostico/registo/p3_recusas.py <cópia> <saída.json> [--tudo]
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.projeto.state import Project  # noqa: E402

B2 = {"m2 <1,30": 1.0, "m1 1,15–1,30": 0.862, "m1 <1,15": 0.768}


def fim_faixa(m, mg):
	if mg is None:
		return None
	for fm, lo, hi, _p in F.FIM_FAIXAS:
		if m == fm and lo <= mg < hi:
			return "m2 <1,30" if fm == 2 else ("m1 1,15–1,30" if lo > 0 else "m1 <1,15")
	return None


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	tudo = "--tudo" in argv
	pr = Project.open(copia)
	evs = K.load_log(copia)
	i0 = 0 if tudo else next(i for i, e in enumerate(evs) if e.get("t", "") >= K.PERIODO_T0)
	gone = K.undone_decisions(evs)
	sts = K.states(copia)
	final = {pid: tuple(p.celula) for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula is not None}
	occupant = {c: pid for pid, c in final.items()}
	estado = {pid: p.estado for pid, p in pr.pieces.items()}
	notes = {}
	for e in evs:
		if e.get("action") == "rejection_noted":
			notes[(e.get("piece"), tuple(e.get("cell") or ()), e.get("ref_t"))] = e.get("motivo")
	reports = collections.defaultdict(list)
	for e in evs:
		if e.get("action") == "report" and e.get("piece"):
			reports[e["piece"]].append(e.get("t"))
	rows = []
	for i, e in enumerate(evs):
		if i < i0 or e.get("action") != "hole_rejected":
			continue
		pid, cell = e.get("piece"), tuple(e["cell"])
		fc = final.get(pid)
		occ = occupant.get(cell)
		st = K.state_at(sts, i)
		h = st["buracos"].get(cell) if st else None
		top = [c["id"] for c in h["top"]] if h else []
		twin = pr.profile.twin(*cell)
		later = evs[i + 1:]
		nb = {(cell[0] + dl, cell[1] + dc) for dl, dc in K.DIRS4}
		viz_mexida = sorted({(x.get("action"), x.get("piece"), tuple(x.get("cell") or ())) for x in later
							 if x.get("action") in ("piece_rotated", "unplaced") and tuple(x.get("cell") or ()) in nb})
		reseg = any(x.get("action") == "piece_resegmented" and x.get("piece") == pid for x in later)
		if fc == cell:
			dest = "mesmo_lugar"
		elif fc is not None:
			dest = "noutro_lugar"
		else:
			dest = "por_por"
		mg = e.get("margem")
		hf = st["buracos"].get(fc) if (st and fc) else None
		top_f = [c["id"] for c in hf["top"]] if hf else []
		rows.append({
			"i": i, "t": e.get("t"), "piece": pid, "cell": list(cell), "origin": e.get("origin"), "regra": e.get("regra"),
			"m": e.get("m"), "margem": mg, "custo": e.get("custo"), "desfeita": i in gone,
			"motivo": notes.get((pid, cell, e.get("t"))),
			"faixa": fim_faixa(e.get("m"), mg) if e.get("regra") == F.REGRA_FIM else None,
			"zona": K.region(pr.profile, cell), "destino": dest, "destino_cel": list(fc) if fc else None,
			"destino_dist": (abs(fc[0] - cell[0]) + abs(fc[1] - cell[1])) if fc else None,
			"destino_gemea": (fc == tuple(twin)) if (fc and twin) else False, "estado_fim": estado.get(pid),
			"ocupante": occ, "ocupante_rank": (top.index(occ) + 1 if occ in top else (">3" if occ else None)),
			"ocupante_no_pool": (occ in st["pool"]) if (st and occ) else None,
			"top_no_estado": top,
			"destino_era_buraco": hf is not None, "destino_m": hf["m"] if hf else None,
			"rank_no_destino": (top_f.index(pid) + 1 if pid in top_f else (">3" if hf else None)), "estado_log_n": st["log_n"] if st else None,
			"vizinha_mexida_depois": viz_mexida, "resegmentada_depois": reseg, "report": reports.get(pid, []),
		})
	# realized precision per rule/band in the same span
	dec = collections.defaultdict(lambda: [0, 0])
	rot = K.rotation_failures(evs)
	rotbad = collections.Counter()
	for i, e in enumerate(evs):
		if i < i0 or i in gone or e.get("origin") != "buraco":
			continue
		if e.get("action") not in ("hole_confirmed", "hole_rejected"):
			continue
		key = e.get("regra") or ("alta" if e.get("confianca") == "alta" else "?")
		if key == F.REGRA_FIM:
			key = "fim_zona " + str(fim_faixa(e.get("m"), e.get("margem")))
		dec[key][0 if e["action"] == "hole_confirmed" else 1] += 1
		if e["action"] == "hole_confirmed" and i in rot:
			rotbad[key] += 1
	prec = {k: {"acertos": a, "falhas": b, "precisao": round(a / (a + b), 3) if a + b else None,
				"rotacao_errada": rotbad.get(k, 0), "ic95": F.wilson(a, a + b),
				"teto_B2": B2.get(k.replace("fim_zona ", "")) if k.startswith("fim_zona") else None}
			for k, (a, b) in sorted(dec.items())}
	out = {"i0": i0, "n": len(rows), "linhas": rows, "precisao": prec,
		   "destinos": dict(collections.Counter(r["destino"] for r in rows if not r["desfeita"])),
		   "motivos": dict(collections.Counter(str(r["motivo"]) for r in rows if not r["desfeita"]))}
	K.write_json(saida, out)
	for r in rows:
		print(r["t"][11:19], r["piece"], r["cell"], r["regra"], r["m"], r["margem"] and round(r["margem"], 3), r["motivo"],
			  r["destino"], r["destino_cel"], "gémea" if r["destino_gemea"] else "", "ocup", r["ocupante"], r["ocupante_rank"], "dest_buraco", r["destino_m"], r["rank_no_destino"],
			  "viz" if r["vizinha_mexida_depois"] else "", "DESF" if r["desfeita"] else "")
	print(json.dumps(prec, ensure_ascii=False, indent=0))
	print(out["destinos"], out["motivos"])


if __name__ == "__main__":
	main()
