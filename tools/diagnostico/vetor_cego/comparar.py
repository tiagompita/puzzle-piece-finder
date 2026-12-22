"""Compara as formas do teste às cegas (`cego.py`) ligação a ligação e lugar a lugar (pares: as mesmas peças).

uso (raiz do repo): python -m tools.diagnostico.vetor_cego.comparar <cópia do projeto> <resultado.json>... [--saida saida.json]
(cada resultado traz uma ou mais formas; 2026-12-15: qualquer número de formas, todos os pares contra a 1.ª e entre si)
"""
import json
import sys
from math import comb, sqrt

from src.projeto.state import Project

__all__ = ["wilson", "mcnemar", "main"]


def wilson(k, n, z=1.96):
	"""Intervalo de Wilson a 95 % de ``k/n`` (em fração)."""
	if not n:
		return (0.0, 1.0)
	p = k / n
	d = 1 + z * z / n
	c = (p + z * z / (2 * n)) / d
	h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
	return (c - h, c + h)


def mcnemar(b, c):
	"""p bilateral exato (binomial) de ``b`` contra ``c`` pares discordantes."""
	n = b + c
	if not n:
		return 1.0
	return min(1.0, 2 * sum(comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n)


def main(argv=None):
	a = sys.argv[1:] if argv is None else argv
	pr = Project.open(a[0])
	saida = None
	if "--saida" in a:
		i = a.index("--saida")
		saida, a = a[i + 1], a[:i] + a[i + 2:]
	res = {}
	for f in a[1:]:
		res.update(json.load(open(f))["formas"])
	out = {"erosao": {n: r["erosao"] for n, r in res.items()}, "afinacao": {n: r["afinacao"] for n, r in res.items()}}
	for chave, nome in (("lig_ids", "ligacoes"), ("lug_ids", "lugares")):
		ids = sorted(set.intersection(*(set(r["validacao"][chave]) for r in res.values())))
		zona = {i: pr.profile.zone_of(*pr.piece(i.split("|")[0]).celula) for i in ids}
		bloco = {"n": len(ids), "formas": {}, "pares": {}, "zonas": {}}
		for n, r in res.items():
			k = sum(r["validacao"][chave][i] for i in ids)
			bloco["formas"][n] = {"ok": k, "pct": round(100 * k / len(ids), 1), "ic95": [round(100 * x, 1) for x in wilson(k, len(ids))]}
		nomes = list(res)
		for x, y in [(nomes[i], nomes[j]) for i in range(len(nomes)) for j in range(i + 1, len(nomes))]:
			b = sum(1 for i in ids if res[y]["validacao"][chave][i] and not res[x]["validacao"][chave][i])
			c = sum(1 for i in ids if res[x]["validacao"][chave][i] and not res[y]["validacao"][chave][i])
			bloco["pares"][f"{x}->{y}"] = {"ganha": b, "perde": c, "p": round(mcnemar(b, c), 5)}
		for z in sorted(set(zona.values()), key=str):
			zi = [i for i in ids if zona[i] == z]
			bloco["zonas"][str(z)] = {"n": len(zi), **{n: sum(r["validacao"][chave][i] for i in zi) for n, r in res.items()}}
		rot = chave.replace("_ids", "_rot")
		bloco["rotacao"] = {n: {"n": len(r["validacao"].get(rot, {})), "ok": sum(r["validacao"].get(rot, {}).values())} for n, r in res.items()}
		out[nome] = bloco
	print(json.dumps(out, indent=1, ensure_ascii=False))
	if saida:
		json.dump(out, open(saida, "w"), indent=1, ensure_ascii=False)
	return 0


if __name__ == "__main__":
	sys.exit(main())
