"""Segmenta folhas com o código desta árvore e guarda o resultado num ficheiro por folha (sem imagens).

Serve para comparar duas versões do código (uma árvore de trabalho por versão, `git worktree add`): cada uma escreve a
sua pasta e `medir.py` / `pagina.py` leem as duas. Nada é escrito no projeto.

uso (raiz do repo, PYTHONPATH=.):
  python -m tools.diagnostico.extracao.segmentar <pasta de saída> <folha.jpg>[@dpi] [<folha.jpg>[@dpi] ...]

Uma folha que não é de 300 dpi leva o seu dpi depois de um @ (`lote18.jpg@600`).
"""
import os
import pickle
import sys
import time

import numpy as np

from src.leitura.ingest import segment_sheet

__all__ = ["segmentar", "main"]


def segmentar(caminho: str, saida: str, dpi: float = 300) -> dict:
	"""Segmenta uma folha (`ingest.segment_sheet`) e grava `saida` (pickle): contorno, caixa, área, flags,
	classe e se a forma tem 4 cantos, por peça, e o tempo e o fundo medido da folha."""
	t = time.time()
	r = segment_sheet(caminho, dpi=dpi)
	d = {"path": caminho, "error": r.error, "seconds": time.time() - t, "mm_per_px": r.mm_per_px,
		 "bg": r.background_lab8, "rejected": r.rejected, "n_segmented": r.n_segmented,
		 "pieces": [{"n": p["n"], "contour": np.asarray(p["contour"]), "bbox": p["bbox"], "area_mm2": p["area_mm2"],
					 "flags": p["flags"], "ok": bool(p["shape"].ok), "cls": getattr(p["shape"], "cls", None)}
					for p in r.pieces]}
	with open(saida, "wb") as f:
		pickle.dump(d, f)
	return d


def main(argv=None) -> int:
	argv = sys.argv[1:] if argv is None else argv
	if len(argv) < 2:
		print(__doc__)
		return 2
	os.makedirs(argv[0], exist_ok=True)
	for p in argv[1:]:
		dpi = 300.0
		if "@" in os.path.basename(p):
			p, _, v = p.rpartition("@")
			dpi = float(v)
		d = segmentar(p, os.path.join(argv[0], os.path.splitext(os.path.basename(p))[0] + ".pkl"), dpi)
		print(os.path.basename(p), "n", len(d["pieces"]), "rej", len(d["rejected"]), "fundo", d["bg"],
			  "s", round(d["seconds"], 1), flush=True)
	return 0


if __name__ == "__main__":
	sys.exit(main())
