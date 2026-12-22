"""Ronda 2026-12-03 «olhar mais longe»: cópia única do projeto e leitura comum (só leitura do projeto real).

A cópia é feita UMA vez (``copiar``) para ``%TEMP%/ppf_lookahead/alpes`` com ``tools/diagnostico/gui/guarda.py`` e todos
os guiões desta pasta leem dessa cópia (o log e o ``previsoes.jsonl`` ficam congelados: o servidor real pode continuar a
escrever no projeto real). ``snapshot.json`` ao lado da cópia guarda o sha1 e o n.º de linhas do log e do registo.

uso: python -m tools.diagnostico.previsoes.comum copiar [projects/alpes]   (do diretório do worktree)"""
import hashlib
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from tools.diagnostico.gui import guarda  # noqa: E402

REAL = r"E:\Projects\puzzle_piece_finder\projects\alpes"
BASE = os.path.join(tempfile.gettempdir(), "ppf_lookahead")
COPIA = os.path.join(BASE, "alpes")
OUT = os.path.join(ROOT, "docs", "diagnostico", "previsoes")


def _sha(fp):
	h = hashlib.sha1()
	n = 0
	with open(fp, "rb") as f:
		for line in f:
			h.update(line)
			n += 1
	return h.hexdigest(), n


def copiar(src=REAL):
	os.makedirs(BASE, exist_ok=True)
	if os.path.exists(COPIA):
		guarda.rmtree(COPIA)
	guarda.copytree(src, COPIA, ignore=lambda d, names: [n for n in names if n == "logs"])
	snap = {}
	for name in ("log.jsonl", "previsoes.jsonl"):
		s, n = _sha(os.path.join(COPIA, name))
		s0, n0 = _sha(os.path.join(src, name))
		snap[name] = {"sha1": s, "linhas": n, "igual_ao_real_depois_da_copia": (s == s0)}
	with open(os.path.join(BASE, "snapshot.json"), "w", encoding="utf-8") as f:
		json.dump(snap, f, indent=1)
	return snap


def snapshot():
	with open(os.path.join(BASE, "snapshot.json"), encoding="utf-8") as f:
		return json.load(f)


def write_json(name, obj):
	os.makedirs(OUT, exist_ok=True)
	with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
		json.dump(obj, f, ensure_ascii=False, indent=1, default=float)


if __name__ == "__main__":
	sys.stdout.reconfigure(encoding="utf-8")
	if sys.argv[1:2] == ["copiar"]:
		print(json.dumps(copiar(*(sys.argv[2:3] or [REAL])), indent=1))
