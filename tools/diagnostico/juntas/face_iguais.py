"""Ronda 2026-12-03 «juntas-desenho», C5 «desligado»: com o interruptor desligado o desenho é o mesmo, byte a byte, que o do
HEAD de antes da ronda (correr com ``--repo`` = um ``git worktree`` em 95b066d e com o código novo; comparar com
``--comparar``). Complementa ``tools/diagnostico/gui/grupos_png_iguais.py`` (tabuleiro, regiões a ppc 100, caixas dos grupos
fixados) com: 6 regiões a 300 dpi, o PNG de um grupo solto, o de uma proposta (secção hipotética), a imagem de uma peça
(cartão, ``query._piece_image``) e a miniatura de uma secção (``piece_rgba_for_display`` das peças).

uso: python tools/diagnostico/juntas/face_iguais.py <cópia> <saída.json> [--repo R]
     python tools/diagnostico/juntas/face_iguais.py --comparar a.json b.json
"""
import argparse
import hashlib
import json
import os
import sys

REGS = [(3, 3, 5, 6), (8, 9, 10, 12), (42, 60, 45, 63), (20, 1, 23, 4), (30, 30, 33, 34), (1, 60, 3, 64)]


def sha(a) -> str:
	return hashlib.sha1(a.tobytes()).hexdigest()


def run(proj, out, repo):
	sys.path.insert(0, repo)
	import numpy as np
	from src.encaixe import grupos as GR
	from src.desenho import render
	from src.projeto.state import Project
	pr = Project.open(proj)
	res = {}
	ppc = float(pr.profile.cell_mm["w"]) * 300 / 25.4
	for reg in REGS:
		res[f"regiao300_{reg}"] = sha(render.compose_board(pr, ppc, region=reg, layers=("art", "pieces")))
	loose = [gid for gid, s in sorted(pr.sections.items()) if s.cells_local and not s.anchor.get("anchored")]
	if loose:
		res[f"grupo_{loose[0]}"] = sha(GR.group_rgba(pr, loose[0], 0, 96.0))
	try:
		from src.encaixe import propostas as PRO
		ps = PRO.ler(pr)
		if ps:
			p = ps[0] if isinstance(ps, list) else next(iter(ps.values()))
			sec = PRO.secao_hipotetica(p)
			res[f"proposta_{p['id']}"] = sha(GR.group_rgba(pr, p["id"], 0, 96.0, section=sec))
	except Exception as e:  # noqa: BLE001
		res["proposta_erro"] = str(e)
	from src.encaixe.query import _body_center, _piece_image
	placed = sorted(pid for pid, p in pr.pieces.items() if p.estado == "colocada")
	for pid in placed[:3]:
		im = _piece_image(pr, pid, 12.0, _body_center(pr.shape(pid)), 220, 220 / (2.6 * 18.5))
		res[f"peca_{pid}"] = sha(np.ascontiguousarray(im[0])) + sha(np.ascontiguousarray(im[1]))
	anchored = [gid for gid, s in sorted(pr.sections.items()) if s.cells_local]
	if anchored:
		s = pr.sections[anchored[0]]
		h = hashlib.sha1()
		for pid in sorted(s.cells_local):
			r = render.piece_rgba_for_display(pr, pid)
			if r is not None:
				h.update(r.tobytes())
		res[f"seccao_{anchored[0]}"] = h.hexdigest()
	with open(out, "w", encoding="utf-8") as f:
		json.dump(res, f, indent=1)
	print(json.dumps(res, indent=1))


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("args", nargs="*")
	ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
	ap.add_argument("--comparar", action="store_true")
	a = ap.parse_args(argv)
	if a.comparar:
		A, B = (json.load(open(x, encoding="utf-8")) for x in a.args)
		dif = sorted(k for k in set(A) | set(B) if A.get(k) != B.get(k))
		print(f"{len(set(A) | set(B))} itens; diferentes: {dif}")
		return 0 if not dif else 1
	run(a.args[0], a.args[1], a.repo)
	return 0


if __name__ == "__main__":
	sys.exit(main())
