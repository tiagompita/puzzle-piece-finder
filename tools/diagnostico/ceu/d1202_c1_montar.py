"""Ronda 2026-12-02 «fim do céu», critério C1 (b): o ``holes_json`` e o ``/api/montar`` com o código de ``<repo>`` sobre uma
cópia nova de ``<base>``, gravados em JSON com chaves ordenadas; ``--comparar a.json b.json [campos…]`` compara byte a byte
depois de tirar os campos de relógio dados (por nome, a qualquer profundidade).

Uso (raiz do repo da ronda): ``python tools/diagnostico/ceu/d1202_c1_montar.py <repo> <base> <cópia nova> <saída.json>``.
Só lê o log (o sha1 do log da cópia é verificado antes e depois)."""
import hashlib
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools", "diagnostico", "gui"))
import guarda  # noqa: E402


def sha(p):
	with open(os.path.join(p, "log.jsonl"), "rb") as f:
		return hashlib.sha1(f.read()).hexdigest()


def run(repo, base, work, out):
	sys.path.insert(0, repo)
	guarda.rmtree(work, ignore_errors=True)
	guarda.copytree(base, work)
	from src.interface import server as S
	h0 = sha(work)
	gui = S.Gui(work, prepare=False, use_image=True, uploads=tempfile.mkdtemp(prefix="ppf_up_"), log=None, previsoes=False)
	try:
		hj = gui.holes_json(wait=True)
		m = gui.montar_json()
	finally:
		gui.stop()
	assert sha(work) == h0, "o log mudou"
	with open(out, "w", encoding="utf-8") as f:
		json.dump({"log_sha1": h0, "src": S.__file__, "holes": hj, "montar": m}, f, ensure_ascii=False, sort_keys=True, default=str)


def strip(x, keys):
	if isinstance(x, dict):
		return {k: strip(v, keys) for k, v in x.items() if k not in keys}
	if isinstance(x, list):
		return [strip(v, keys) for v in x]
	return x


def diffs(a, b, path="", out=None, lim=20):
	out = [] if out is None else out
	if len(out) >= lim:
		return out
	if isinstance(a, dict) and isinstance(b, dict):
		for k in sorted(set(a) | set(b)):
			if k not in a or k not in b:
				out.append(f"{path}/{k}: só num")
			else:
				diffs(a[k], b[k], f"{path}/{k}", out, lim)
	elif isinstance(a, list) and isinstance(b, list):
		if len(a) != len(b):
			out.append(f"{path}: len {len(a)} != {len(b)}")
		for i, (x, y) in enumerate(zip(a, b)):
			diffs(x, y, f"{path}[{i}]", out, lim)
	elif a != b:
		out.append(f"{path}: {str(a)[:60]} != {str(b)[:60]}")
	return out


def comparar(a, b, keys):
	A = json.load(open(a, encoding="utf-8"))
	B = json.load(open(b, encoding="utf-8"))
	keys = set(keys) | {"src"}
	sa = json.dumps(strip(A, keys), sort_keys=True, ensure_ascii=False)
	sb = json.dumps(strip(B, keys), sort_keys=True, ensure_ascii=False)
	ok = sa == sb
	print("IGUAIS" if ok else "DIFERENTES", "| log", A["log_sha1"][:12], B["log_sha1"][:12], "| tirados:", sorted(keys))
	if not ok:
		for d in diffs(strip(A, keys), strip(B, keys)):
			print("  ", d)
	return 0 if ok else 1


if __name__ == "__main__":
	if sys.argv[1] == "--comparar":
		sys.exit(comparar(sys.argv[2], sys.argv[3], sys.argv[4:]))
	run(*sys.argv[1:5])
