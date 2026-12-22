"""Rotação inicial dos grupos soltos sem lugar provável (ronda 2026-11-29c, decisão do Tiago: «roda logo para ficar
deitado»), medida numa CÓPIA do projeto (este guião não escreve; as cópias passam por ``guarda.py``).

Para cada grupo solto (``mesa.is_loose``): ``grupos.lying_rotation`` (cordas médias dos lados horizontais / verticais
na pose de rotação 0), a rotação que ``grupos.initial_position`` daria a um grupo nunca mostrado (centro do tabuleiro,
sem o próprio grupo nos mostrados), as rotações dos candidatos guardados e se a rotação escolhida tem a paridade
(0/180 contra 90/270) do 1.º candidato. Verdade de terreno: os grupos fixados (âncora conhecida; ``fonte`` à parte,
porque nos ``legado_scan`` a âncora veio do 1.º candidato), com a regra das cordas, a regra antiga (rotação 0) e o
1.º candidato.

Uso: ``python tools/diagnostico/gui/grupos_rotacao.py <cópia do projeto> <saída.json>``."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def _par(r):
	return None if r is None else (int(r) // 90) % 2


def main():
	proj, out = sys.argv[1], sys.argv[2]
	sys.path.insert(0, ROOT)
	from src.projeto.state import Project
	from src.encaixe import grupos as GR
	from src.projeto import mesa as ME
	pr = Project.open(proj)
	shown = ME.effective_positions(pr)
	soltos, fixados = [], []
	for gid in sorted(pr.sections):
		s = pr.sections[gid]
		lr = GR.lying_rotation(pr, gid)
		d = None if lr["largura_mm"] is None or lr["altura_mm"] is None else round(lr["altura_mm"] - lr["largura_mm"], 3)
		cands = [int(c.get("rot") or 0) % 360 for c in (s.candidates or []) if c.get("cell0")]
		row = {"gid": gid, "n": len(s.cells_local), "largura_mm": lr["largura_mm"], "altura_mm": lr["altura_mm"],
			   "d_mm": d, "rot_forma": lr["rot"], "candidatos": cands}
		if (s.anchor or {}).get("anchored"):
			row.update(ancora=int(s.anchor.get("rot") or 0) % 360, fonte=s.anchor.get("fonte"))
			fixados.append(row)
		elif ME.is_loose(pr, gid):
			lp = GR.likely_place(pr, gid, shown)
			ip = GR.initial_position(pr, gid, None, {k: v for k, v in shown.items() if k != gid})
			row.update(mostrado=gid in shown, lugar_provavel=lp is not None,
					   rot_inicial=None if ip is None else ip["rot"], origem=None if ip is None else ip["origem"])
			row["deitado"] = None if d is None or row["rot_inicial"] is None else (
				d <= 0 if _par(row["rot_inicial"]) == 0 else d >= 0)
			soltos.append(row)

	def conta(rows, key, ref):
		rr = [r for r in rows if r.get(key) is not None and r.get(ref) is not None]
		return {"iguais": sum(_par(r[key]) == _par(r[ref]) for r in rr), "n": len(rr)}

	sem_lp = [r for r in soltos if not r["lugar_provavel"]]
	res = {
		"soltos": {
			"n": len(soltos), "sem_lugar_provavel": len(sem_lp),
			"rodados": sum(r["rot_inicial"] not in (0, None) for r in sem_lp),
			"volta_a_rot0": sum(r["rot_forma"] != 0 and r["rot_inicial"] == 0 for r in sem_lp),
			"deitados": sum(bool(r["deitado"]) for r in sem_lp),
			"deitados_n": sum(r["deitado"] is not None for r in sem_lp),
			"paridade_cand1": {lab: conta([dict(r, c1=(r["candidatos"] or [None])[0]) for r in sem_lp if sel(r)],
										  "rot_inicial", "c1")
							   for lab, sel in (("todos", lambda r: True), ("n>=2", lambda r: r["n"] >= 2),
												("n=1", lambda r: r["n"] == 1))},
		},
		"fixados": {},
		"linhas_soltos": soltos, "linhas_fixados": fixados,
	}
	for lab, sel in (("todos", lambda r: True), ("n>=2", lambda r: r["n"] >= 2), ("n=1", lambda r: r["n"] == 1),
					 ("manual", lambda r: r["fonte"] == "manual")):
		rr = [dict(r, zero=0, c1=(r["candidatos"] or [None])[0]) for r in fixados if sel(r)]
		res["fixados"][lab] = {"forma": conta(rr, "rot_forma", "ancora"), "rot0": conta(rr, "zero", "ancora"),
							   "cand1": conta(rr, "c1", "ancora")}
	with open(out, "w", encoding="utf-8") as fh:
		json.dump(res, fh, indent=1, ensure_ascii=False)
	print(json.dumps({k: v for k, v in res.items() if not k.startswith("linhas")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
	main()
