"""Efeito do teste de imagem por posto na lista de sugestões (critério 7 de ZONAS_CRITERIOS.md), numa CÓPIA do projeto.

Corre ``fit.rank_all`` duas vezes sobre o mesmo projeto: com o perfil como está e com ``rank_q`` nas zonas dadas (estado
``a_testar``, só em memória: o ``puzzle.json`` não é escrito). Compara a ``sugestao`` buraco a buraco e lista os cartões
novos. Escreve ``docs/diagnostico/imagem/zonas_efeito.json``.

    python tools/diagnostico/imagem/zonas_efeito.py --project <cópia> --zona montanha=0.02 --zona vale=0.02
"""

import argparse
import copy
import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if REPO not in sys.path:
	sys.path.insert(0, REPO)

from src.encaixe import fit as F  # noqa: E402
from src.imagem import imagerank  # noqa: E402
from src.projeto.state import Project  # noqa: E402

DOC = os.path.join(REPO, "docs", "diagnostico", "imagem")


def run(pr):
	t = time.time()
	res = F.rank_all(pr)
	return res, time.time() - t


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--project", required=True)
	ap.add_argument("--zona", action="append", default=[], help="zona=q")
	ap.add_argument("--out", default=os.path.join(DOC, "zonas_efeito.json"))
	a = ap.parse_args()
	pr = Project.open(a.project)
	old_zones = copy.deepcopy(pr.profile.image_zones)
	# a base é o perfil SEM o teste por posto (o puzzle.json pode já o ter ligado: tira-se só em memória)
	for v in pr.profile.image_zones.values():
		if isinstance(v, dict):
			for k in ("rank_q", "rank_estado", "rank_blur_px"):
				v.pop(k, None)
	imagerank.clear_cache()
	base, t0 = run(pr)
	if "error" in base:
		print("erro:", base["error"])
		return 1
	for kv in a.zona:
		z, q = kv.split("=")
		pr.profile.image_zones[z]["rank_q"] = float(q)
		pr.profile.image_zones[z]["rank_estado"] = "a_testar"
	imagerank.clear_cache()
	new, t1 = run(pr)
	pr.profile.image_zones = old_zones
	b = {tuple(h["cell"]): h for h in base["holes"]}
	n = {tuple(h["cell"]): h for h in new["holes"]}
	changed, cards, tested = [], [], []
	for cell, h in n.items():
		h0 = b.get(cell)
		s0, s1 = (h0 or {}).get("sugestao"), h.get("sugestao")
		z = pr.profile.zone_of(*cell)
		if h.get("imagem_rank") is not None:
			rk = h["imagem_rank"]
			tested.append(dict(cell=list(cell), zona=z, peca=rk.get("peca"), pct=rk["pct"], passa=rk["passa"],
							   regra_base=h.get("regra_base") or (h0 or {}).get("sugestao") or None, m=h.get("m"),
							   d1=h.get("d1"), d2=h.get("d2")))
		if s0 != s1:
			changed.append(dict(cell=list(cell), zona=z, antes=s0, depois=s1))
		if s1 == F.REGRA_ZONA:
			c0 = (h.get("candidates") or [{}])[0]
			cards.append(dict(cell=list(cell), zona=z, peca=c0.get("id"), lote=c0.get("lote"), n_no_lote=c0.get("n_no_lote"),
							  m=h.get("m"), d1=h.get("d1"), margem=(h["d2"] / h["d1"] if h.get("d1") and h.get("d2") else None),
							  pct=h["imagem_rank"]["pct"], regra_base=h.get("regra_base"),
							  atribuida=h.get("assigned")))
	other = [c for c in changed if c["depois"] != F.REGRA_ZONA]
	shown_b = {(tuple(h["cell"]), h.get("assigned")) for h in base["holes"] if h.get("sugestao") and h.get("sugestao") != F.REGRA_ZONA}
	shown_n = {(tuple(h["cell"]), h.get("assigned")) for h in new["holes"] if h.get("sugestao") and h.get("sugestao") != F.REGRA_ZONA}
	out = dict(zonas=a.zona, segundos=[round(t0, 1), round(t1, 1)], n_buracos=len(n), n_pool=new.get("n_pool"),
			   testados=tested, cartoes_novos=cards, mudancas=changed, outras_mudancas=other,
			   outras_sugestoes_iguais=(shown_b == shown_n))
	with open(a.out, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=float)
	print(f"buracos {len(n)}, soltas {new.get('n_pool')}, {t0:.0f}/{t1:.0f} s")
	print(f"testados {len(tested)} (passam {sum(1 for t in tested if t['passa'])}); cartões novos {len(cards)}")
	for c in cards:
		print("  ", c)
	print("outras mudanças:", other)
	print("outras sugestões (célula, peça atribuída) iguais:", shown_b == shown_n)
	return 0


if __name__ == "__main__":
	sys.exit(main())
