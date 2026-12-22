"""Gémeas já colocadas como verdade de terreno: o que ``src.encaixe.twin.find_twin`` responde quando se finge que uma das duas
está solta (ronda 2026-12-22, ``docs/diagnostico/gemeos/FORMA_E_IMAGEM.md``). Só leitura.

Para cada par colocado (a, b), nos dois sentidos: ``a`` pergunta pela gémea entre um conjunto de peças com ``b`` (conta
certa / errada / nenhuma) e outra vez sem ``b`` (qualquer proposta é falsa). ``--pool todas`` usa todas as peças do projeto
como rivais (o caso mais difícil: o puzzle inteiro digitalizado); ``soltas`` só as que estão soltas hoje. ``--regra antiga``
desliga ``twin_tmax`` do perfil. A exceção c32|c33 (cortes diferentes, confirmada pelo Tiago) fica de fora.

Uso: ``python -m tools.diagnostico.gemeos.forma_e_imagem --project projects/alpes [--pool todas|soltas] [--regra nova|antiga]
[--processos N] [--json FICHEIRO]``.
"""
from __future__ import annotations

import argparse
import json
import os
from multiprocessing import get_context

EXCECAO_COLUNAS = (32, 33)
_G: dict = {}


def preparar(project: str, pool: str, regra: str) -> None:
	os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
	import cv2
	cv2.setNumThreads(1)
	from src.encaixe import query as Q
	from src.projeto.state import Project
	pr = Project.open(project)
	if regra == "antiga":
		for z in pr.profile.zones().values():
			z.pop("twin_tmax", None)
	ctx = Q._Ctx(pr, True)
	usable = [p for p in sorted(pr.pieces.values(), key=lambda p: p.id)
			  if p.estado != "descartada" and not p.same_as and Q._usable(pr, p) and pr.shape(p.id).ok]
	loose = {p.id for p in pr.loose_pieces()}
	rivals = usable if pool == "todas" else [p for p in usable if p.id in loose]
	placed = {p.celula: p for p in usable if p.estado == "colocada" and p.celula}
	pairs = [(a, placed[pr.profile.twin(*c)]) for c, a in sorted(placed.items())
			 if pr.profile.twin(*c) in placed and c[1] not in EXCECAO_COLUNAS]
	_G.update(pr=pr, ctx=ctx, items=[ctx.item(p) for p in rivals], pairs=pairs)


def um(i: int) -> dict:
	from src.encaixe.twin import find_twin
	pr, ctx = _G["pr"], _G["ctx"]
	a, b = _G["pairs"][i]
	zone = pr.profile.zone_of(*b.celula)
	rivals = [x for x in _G["items"] if x.id not in (a.id, b.id)]
	kw = dict(profile=pr.profile, art=ctx.art, zone=zone)
	com = find_twin(ctx.item(a), rivals + [ctx.item(b)], **kw)
	sem = find_twin(ctx.item(a), rivals, **kw)
	first = lambda r: r["candidates"][0]["id"] if r.get("decision") in ("aceite", "ambigua") and r.get("candidates") else None
	return {"q": a.id, "gemea": b.id, "cell": list(b.celula), "zona": zone, "com": first(com), "dec_com": com.get("decision"),
			"sem": first(sem), "dec_sem": sem.get("decision"), "razoes": com.get("reasons")}


def resumo(rows: list) -> list:
	out = []
	for z in [None] + sorted({r["zona"] for r in rows}):
		y = [r for r in rows if z is None or r["zona"] == z]
		n = len(y) or 1
		ok = sum(r["com"] == r["gemea"] for r in y)
		bad = sum(r["com"] is not None and r["com"] != r["gemea"] for r in y)
		ac = [r for r in y if r["dec_com"] == "aceite"]
		out.append({"zona": z or "tudo", "n": len(y), "certa": ok, "errada": bad, "falsa_sem_gemea": sum(r["sem"] is not None for r in y),
					"aceite_certa": sum(r["com"] == r["gemea"] for r in ac), "aceite_errada": sum(r["com"] != r["gemea"] for r in ac),
					"aceite_falsa": sum(r["dec_sem"] == "aceite" for r in y), "certa_pct": round(100 * ok / n, 1)})
	return out


def main(argv=None) -> int:
	ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
	ap.add_argument("--project", default="projects/alpes")
	ap.add_argument("--pool", choices=("todas", "soltas"), default="todas")
	ap.add_argument("--regra", choices=("nova", "antiga"), default="nova")
	ap.add_argument("--processos", type=int, default=os.cpu_count() or 1)
	ap.add_argument("--json", default=None)
	a = ap.parse_args(argv)
	preparar(a.project, a.pool, a.regra)
	n = len(_G["pairs"])
	if a.processos > 1 and hasattr(os, "fork"):
		with get_context("fork").Pool(a.processos) as p:
			rows = p.map(um, range(n), chunksize=8)
	else:
		rows = [um(i) for i in range(n)]
	res = resumo(rows)
	print(f"pares colocados (2 sentidos): {n}; rivais: {len(_G['items'])} ({a.pool}); regra {a.regra}")
	for r in res:
		print(f"{r['zona']:9s} n {r['n']:4d}  certa {r['certa']:4d} ({r['certa_pct']:5.1f} %)  errada {r['errada']:3d}  falsa sem gémea "
			  f"{r['falsa_sem_gemea']:3d}  | aceite: certa {r['aceite_certa']:4d} errada {r['aceite_errada']} falsa {r['aceite_falsa']}")
	if a.json:
		with open(a.json, "w", encoding="utf-8") as f:
			json.dump({"resumo": res, "linhas": rows}, f, ensure_ascii=False, indent=0)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
