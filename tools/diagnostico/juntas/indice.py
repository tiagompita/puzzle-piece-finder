"""Ronda 2026-12-03 «juntas-desenho»: sha256 do conjunto do índice de um projeto (C5: nada disto muda).

Conjunto: ``log.jsonl``, ``overrides.jsonl``, ``render/placements.json``, ``pieces/*.npz``, ``scans/*.json``,
``render/clean/*``. Imprime o sha1 do log, o sha256 do conjunto (ficheiros por ordem, caminho relativo + bytes) e o
número de ficheiros.

uso: python tools/diagnostico/juntas/indice.py <projeto> [<projeto2>]
"""
import hashlib
import os
import sys


def ficheiros(proj):
	out = []
	for rel in ("log.jsonl", "overrides.jsonl", os.path.join("render", "placements.json")):
		if os.path.exists(os.path.join(proj, rel)):
			out.append(rel)
	for sub, ext in (("pieces", ".npz"), ("scans", ".json"), (os.path.join("render", "clean"), "")):
		d = os.path.join(proj, sub)
		if os.path.isdir(d):
			out += [os.path.join(sub, f) for f in sorted(os.listdir(d)) if f.endswith(ext)]
	return sorted(out)


def sha_indice(proj):
	h = hashlib.sha256()
	fs = ficheiros(proj)
	for rel in fs:
		h.update(rel.replace(os.sep, "/").encode())
		with open(os.path.join(proj, rel), "rb") as f:
			h.update(f.read())
	with open(os.path.join(proj, "log.jsonl"), "rb") as f:
		log = f.read()
	return {"sha256_indice": h.hexdigest(), "n": len(fs), "sha1_log": hashlib.sha1(log).hexdigest(), "log_bytes": len(log)}


if __name__ == "__main__":
	for p in sys.argv[1:]:
		print(p, sha_indice(p))
