"""Ronda 2026-11-29b (imagem dos grupos soltos pelos cantos): o tabuleiro não muda, byte a byte.

A ronda mexe em :mod:`src.desenho.render` (``corner_register(flat=)``, o registo partido em ``_register_core`` +
``register_at``, ``_draw_jobs(alpha=)``). Este guião corre com o ``src`` de ``--repo`` sobre uma CÓPIA do projeto (não
escreve nela: ``compose_board`` e ``register_piece`` só leem) e imprime um JSON de sha1:

* ``register_piece`` de cada peça colocada, regra atual (sem imagem) e, nas primeiras ``--n-imagem``, com a imagem
  (a regra «imagem» também passa pelo código partido);
* ``compose_board`` do tabuleiro inteiro (ppc 60, as camadas por omissão), das regiões fixas (céu, vale, relva, ppc
  100) e da caixa de cada grupo fixado (secção ancorada, ± 1 célula, ppc 100);
* ``compose_patch`` de uma região com 3 peças «mudadas».

Correr com o código antigo (``git worktree``) e com o novo e comparar os dois JSON (``--comparar a.json b.json``).

Uso: ``python tools/diagnostico/gui/grupos_png_iguais.py <cópia do projeto> <saída.json> [--repo R]`` e
``python tools/diagnostico/gui/grupos_png_iguais.py --comparar antes.json depois.json``."""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FIXAS = {"ceu": (1, 20, 14, 40), "vale": (20, 1, 33, 21), "relva": (34, 30, 47, 50)}


def sha(b) -> str:
	return hashlib.sha1(b).hexdigest()


def comparar(fa: str, fb: str) -> int:
	a, b = (json.load(open(f, encoding="utf-8")) for f in (fa, fb))
	diff = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
	print(json.dumps({"chaves": len(set(a) | set(b)), "diferentes": diff[:50], "n_diferentes": len(diff)},
					 ensure_ascii=False, indent=1))
	return 1 if diff else 0


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("proj", nargs="?")
	ap.add_argument("out", nargs="?")
	ap.add_argument("--repo", default=ROOT)
	ap.add_argument("--n-imagem", type=int, default=40)
	ap.add_argument("--comparar", nargs=2)
	a = ap.parse_args()
	if a.comparar:
		sys.exit(comparar(*a.comparar))
	sys.path.insert(0, os.path.abspath(a.repo))
	import numpy as np
	from src.projeto.state import Project
	from src.desenho import render
	from src.imagem.locate import CellArt

	pr = Project.open(a.proj)
	out = {}
	ids = render.placed_ids(pr)
	cache = {}
	for pid in ids:
		r = render.register_piece(pr, pid, art=None, image=False, _cache=cache)
		out[f"reg/{pid}"] = sha(json.dumps(r, sort_keys=False, default=render._json_default).encode())
	art = CellArt.load(pr.profile, os.path.abspath(a.repo))
	for pid in ids[:a.n_imagem]:
		r = render.register_piece(pr, pid, art=art, image=True, _cache=cache)
		out[f"reg_img/{pid}"] = sha(json.dumps(r, sort_keys=False, default=render._json_default).encode())
	pl = render.load_placements(pr)["placements"]
	out["board/60"] = sha(render.compose_board(pr, 60, placements=pl).tobytes())
	for k, reg in FIXAS.items():
		out[f"regiao/{k}"] = sha(render.compose_board(pr, 100, region=reg, placements=pl).tobytes())
	for gid, s in sorted(pr.sections.items()):
		if not s.anchor.get("anchored"):
			continue
		cells = [tuple(pr.piece(p).celula) for p in s.cells_local if pr.piece(p).celula is not None]
		if not cells:
			continue
		ls, cs = [c[0] for c in cells], [c[1] for c in cells]
		reg = (max(1, min(ls) - 1), max(1, min(cs) - 1), min(pr.profile.rows, max(ls) + 1),
			   min(pr.profile.cols, max(cs) + 1))
		out[f"grupo_fixado/{gid}"] = sha(render.compose_board(pr, 100, region=reg, placements=pl).tobytes())
	reg = FIXAS["ceu"]
	parts = render.compose_board(pr, 100, region=reg, placements=pl, return_parts=True)
	changed = [p for p in ids if pr.piece(p).celula and reg[0] <= pr.piece(p).celula[0] <= reg[2]
			   and reg[1] <= pr.piece(p).celula[1] <= reg[3]][:3]
	pt = render.compose_patch(pr, 100, reg, base_art=parts["art"], old_img=parts["img"], old_boxes=parts["boxes"],
							  changed=changed, placements=pl)
	img = pt.get("img") if isinstance(pt, dict) else pt
	out["patch/ceu"] = sha(np.ascontiguousarray(img).tobytes()) if img is not None else str(pt)[:200]
	with open(a.out, "w", encoding="utf-8") as fh:
		json.dump(out, fh, indent=1)
	print(f"{len(out)} chaves ({sum(1 for k in out if k.startswith('grupo_fixado/'))} grupos fixados) -> {a.out}")


if __name__ == "__main__":
	main()
