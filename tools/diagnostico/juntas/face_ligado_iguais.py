"""Ronda 2026-12-03 «juntas-desenho», C5 «ligado»: com a regra da face ligada, o que não é desenho fica igual byte a byte.

Numa cópia NOVA da base (``guarda.copytree``) com o interruptor como pedido (``--face 0|1``): ``run_query`` (o
``fetch.json`` escrito), ``Gui.holes_json(wait=True)`` (ranking dos buracos) e ``GET /api/montar`` (TestClient),
gravados em JSON canónico (chaves ordenadas; ``fetch.json`` pelos bytes do ficheiro sem o carimbo de tempo). Comparar
as duas saídas com ``--comparar a.json b.json``.

uso (raiz do repo): python tools/diagnostico/juntas/face_ligado_iguais.py <base> <trabalho> <saída.json> --face 0|1
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools", "diagnostico", "gui"))
import guarda  # noqa: E402

VOLATEIS = {"t", "gerado", "generated", "segundos", "s", "ms", "tempo", "tempos", "elapsed", "tiras", "versao_codigo"}


def limpa(o):
	if isinstance(o, dict):
		return {k: limpa(v) for k, v in o.items() if k not in VOLATEIS}
	if isinstance(o, list):
		return [limpa(v) for v in o]
	return o


def sha(o):
	return hashlib.sha1(json.dumps(limpa(o), sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def run(base, work, out, face):
	guarda.rmtree(work, ignore_errors=True)
	guarda.copytree(base, work)
	from src.projeto.profile import with_face_switch
	fp = os.path.join(work, "puzzle.json")
	with open(fp, "rb") as f:
		raw = f.read()
	with open(fp, "wb") as f:
		f.write(with_face_switch(raw, bool(face)))
	from fastapi.testclient import TestClient
	from src.interface import server as S
	from src.encaixe.query import run_query
	from src.projeto.state import Project
	pr = Project.open(work)
	run_query(pr, use_image=True)
	with open(pr.p("fetch.json"), encoding="utf-8") as f:
		fetch = json.load(f)
	gui = S.Gui(work, prepare=False, log=None)
	holes = gui.holes_json(wait=True)
	cl = TestClient(S.create_app(gui))
	montar = cl.get("/api/montar").json()
	res = {"face": bool(face), "fetch": sha(fetch), "holes": sha(holes), "montar": sha(montar),
		   "n_fetch": len(fetch.get("entries", [])), "n_holes": len(holes.get("holes", holes.get("entries", []))),
		   "montar_fila": len(montar.get("fila", []) or [])}
	gui.begin_shutdown() if hasattr(gui, "begin_shutdown") else None
	with open(out, "w", encoding="utf-8") as f:
		json.dump(res, f, indent=1)
	print(json.dumps(res, indent=1))


def comparar(a, b):
	A, B = (json.load(open(x, encoding="utf-8")) for x in (a, b))
	ok = all(A[k] == B[k] for k in ("fetch", "holes", "montar"))
	print(json.dumps({k: (A[k], B[k], A[k] == B[k]) for k in ("fetch", "holes", "montar")}, indent=1))
	print("IGUAIS" if ok else "DIFERENTES")
	return 0 if ok else 1


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("args", nargs="*")
	ap.add_argument("--face", type=int, default=0)
	ap.add_argument("--comparar", action="store_true")
	a = ap.parse_args(argv)
	if a.comparar:
		return comparar(*a.args)
	run(*a.args, face=a.face)
	return 0


if __name__ == "__main__":
	sys.exit(main())
