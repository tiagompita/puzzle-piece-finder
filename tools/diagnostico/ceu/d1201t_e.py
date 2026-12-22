"""Ronda 2026-12-01 «defeitos da tarde», ponto E: lê ``replay.json`` de ``d1201t_replay.py`` e resume.

* (5,33): cada momento com >= 3 vizinhas: m, rank / d1 / margem / faixa de P1115, cartão, motivo;
* frase «provavelmente ainda não foi digitalizada» (``ausente_provavel``): em quantos (buraco, momento) aparece com a peça
  certa (a que lá está no fim do log) no pool, e em quantos buracos distintos;
* m >= 3 com d1 <= t_abs e margem < 1,30 (a faixa nova ``testar_3``): por buraco distinto que ficou preenchido no fim do
  log, a peça que lá ficou era a 1.ª (precisão empírica) / estava no pool / não estava; e quantos ficariam sem cartão pela
  afetação (a 1.ª atribuída a outro buraco).

uso: python tools/diagnostico/ceu/d1201t_e.py docs/diagnostico/ceu/d1201t/replay.json <saída.json>
"""
import collections
import json
import sys


def main(argv=None):
	argv = argv or sys.argv[1:]
	d = json.load(open(argv[0], encoding="utf-8"))
	t_abs = d["calib"]["t_abs"]
	out = {"n_momentos": len(d["momentos"]), "t_abs": t_abs}
	rows533 = []
	for mo in d["momentos"]:
		for r in mo.get("linhas", []):
			if tuple(r["cell"]) == (5, 33) and max(r["m"], r["viz_ocupadas"]) >= 3:
				rows533.append({"t": mo["t"], "m": r["m"], "viz": r["viz_ocupadas"], "c0": r["c0"], "P1115_rank": r["verdade_rank"],
								"P1115_no_pool": r["verdade_no_pool"], "d1": round(r["d1"], 3) if r["d1"] else None,
								"margem": round(r["margem"], 3) if r["margem"] else None, "faixa": r["faixa"], "sugestao": r["sugestao"],
								"atribuida": r["atribuida"], "cartao": r["cartao"], "ausente_provavel": r["ausente_provavel"]})
	# agrupar momentos iguais
	grp = []
	for r in rows533:
		k = {x: r[x] for x in r if x != "t"}
		if grp and grp[-1]["k"] == k:
			grp[-1]["ate"] = r["t"]
			grp[-1]["n"] += 1
		else:
			grp.append({"k": k, "desde": r["t"], "ate": r["t"], "n": 1})
	out["(5,33)"] = grp
	# frase
	frase = [(mo["t"], r) for mo in d["momentos"] for r in mo.get("linhas", []) if r["ausente_provavel"]]
	pres = [(t, r) for t, r in frase if r["verdade"] and r["verdade_no_pool"]]
	out["frase"] = {"n_buraco_momento": len(frase), "com_peca_certa_no_pool": len(pres),
					"buracos_distintos": len({tuple(r["cell"]) for _, r in frase}),
					"buracos_distintos_com_peca_no_pool": sorted({tuple(r["cell"]) for _, r in pres}),
					"preenchidos_no_fim": len({tuple(r["cell"]) for _, r in frase if r["verdade"]})}
	# m >= 3, d1 <= t_abs, margem < 1,30
	by = collections.defaultdict(list)
	for mo in d["momentos"]:
		for r in mo.get("linhas", []):
			if r["m"] >= 3 and r["d1"] is not None and r["d1"] <= t_abs and r["margem"] is not None and r["margem"] < 1.30:
				by[tuple(r["cell"])].append(r)
	cel = []
	for c, rs in sorted(by.items()):
		last = rs[-1]
		cel.append({"cell": list(c), "momentos": len(rs), "verdade": last["verdade"], "verdade_no_pool": last["verdade_no_pool"],
					"c0_ultimo": last["c0"], "verdade_rank": last["verdade_rank"],
					"top1_era_verdade": (last["verdade"] == last["c0"]) if last["verdade"] else None,
					"afetacao_tira": sum(1 for r in rs if r["atribuida"] not in (None, r["c0"]))})
	fil = [x for x in cel if x["verdade"]]
	out["m3_margem_baixa"] = {"buracos": len(cel), "preenchidos": len(fil),
							  "peca_certa_no_pool": sum(1 for x in fil if x["verdade_no_pool"]),
							  "top1_certa": sum(1 for x in fil if x["top1_era_verdade"]),
							  "momentos_afetacao_tira": sum(x["afetacao_tira"] for x in cel),
							  "momentos": sum(x["momentos"] for x in cel), "linhas": cel}
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	for g in grp:
		print("(5,33)", g["desde"][11:19], "->", g["ate"][11:19], f"({g['n']} momentos)", g["k"])
	print("frase:", out["frase"])
	print("m>=3 margem<1,30:", {k: v for k, v in out["m3_margem_baixa"].items() if k != "linhas"})
	for x in cel:
		print("  ", x)


if __name__ == "__main__":
	main()
