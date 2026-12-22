"""Puzzle Piece Finder.

The matrix products of numpy run on one core each (set here, before numpy is loaded; a value set outside wins). The program
splits its work over threads of its own (:mod:`src.imagem.localizar`, the server), and OpenBLAS starting as many threads as cores in
each of them makes them wait for each other: 4 pieces at a time cost 0.34 s each that way and 0.05 s this way."""

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
