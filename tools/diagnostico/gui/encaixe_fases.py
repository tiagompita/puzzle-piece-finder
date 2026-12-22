"""Fases do «Encaixa» no servidor, sem browser (ronda 2026-12-01 «Encaixa» mais rápido, ponto A, passo 0).

Numa cópia do projeto (``guarda.copytree``), com ``Gui`` em processo (``prepare=False``, imagem ligada como no servidor):
ranking dos buracos quente, depois ``--n`` vezes: o 1.º cartão do Montar com «Encaixa» de um buraco
(``/api/holes/{l}/{c}/confirmar``) → ``hole_action`` cronometrado por fase (``hole_json``, ``src.projeto.confirm.confirm`` e
dentro dele ``run_query``, ``_refresh_render_assets``, ``_after_write``), depois o ranking novo (``holes_json(wait=True)``),
``montar_json`` e as suspeitas (``suspeitas_json``). Uma linha JSON por clique; o resumo no fim.

Uso: ``python tools/diagnostico/gui/encaixe_fases.py --base projects/alpes --out <json> [--n 8]``."""
import argparse
import functools
import json
import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools", "diagnostico", "gui"))
sys.path.insert(0, ROOT)
import guarda  # noqa: E402

_tl = threading.local()


def wrap(owner, name, label):
	fn = getattr(owner, name)

	@functools.wraps(fn)
	def inner(*a, **k):
		acc = getattr(_tl, "acc", None)
		if acc is None:
			return fn(*a, **k)
		t0 = time.perf_counter()
		try:
			return fn(*a, **k)
		finally:
			n, s = acc.get(label, (0, 0.0))
			acc[label] = (n + 1, s + time.perf_counter() - t0)
	setattr(owner, name, inner)


def first_hole_card(m):
	for it in m.get("itens", []):
		enc = it.get("encaixa") or {}
		if it.get("tipo") in ("buraco", "fundida") and "/api/holes/" in str(enc.get("url")):
			return it
	return None


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default=os.path.join(ROOT, "projects", "alpes"))
	ap.add_argument("--out", required=True)
	ap.add_argument("--n", type=int, default=8)
	a = ap.parse_args()
	work = tempfile.mkdtemp(prefix="ppf_encfases_")
	proj = os.path.join(work, "proj")
	guarda.copytree(a.base, proj)
	from src.projeto import confirm as CF
	from src.encaixe import query as Q
	from src.interface import server as S
	wrap(CF, "run_query", "run_query") if hasattr(CF, "run_query") else None
	wrap(Q, "run_query", "query.run_query")
	for nm in ("hole_json", "_refresh_render_assets", "_after_write", "sync_locked"):
		wrap(S.Gui, nm, nm)
	import src.projeto.confirm
	orig_confirm = src.projeto.confirm.confirm

	def timed_confirm(*x, **k):
		acc = getattr(_tl, "acc", None)
		t0 = time.perf_counter()
		try:
			return orig_confirm(*x, **k)
		finally:
			if acc is not None:
				n, s = acc.get("confirm", (0, 0.0))
				acc["confirm"] = (n + 1, s + time.perf_counter() - t0)
	src.projeto.confirm.confirm = timed_confirm
	gui = S.Gui(proj, prepare=False, use_image=True, uploads=os.path.join(work, "up"), log=None, queue=False)
	rows = []
	try:
		t0 = time.perf_counter()
		gui.holes_json(wait=True)
		cold = time.perf_counter() - t0
		t0 = time.perf_counter()
		gui._holes = None
		gui.holes_json(wait=True)
		warm = time.perf_counter() - t0
		print(json.dumps({"ranking_frio_s": round(cold, 2), "ranking_quente_s": round(warm, 2)}), flush=True)
		for k in range(a.n):
			t0 = time.perf_counter()
			m = gui.montar_json()
			t_m0 = time.perf_counter() - t0
			it = first_hole_card(m)
			if it is None:
				print(json.dumps({"fim": "sem cartão de buraco"}))
				break
			l, c = it["cell"]
			_tl.acc = {}
			t0 = time.perf_counter()
			r = gui.hole_action(int(l), int(c), dict(it["encaixa"]["body"]), confirm_it=True)
			post = time.perf_counter() - t0
			fases = {kk: [v[0], round(v[1], 3)] for kk, v in _tl.acc.items()}
			_tl.acc = None
			th = getattr(gui, "_holes_thread", None)
			t0 = time.perf_counter()
			if th is not None:
				th.join()
			gui.holes_json(wait=True)
			rank = time.perf_counter() - t0
			t0 = time.perf_counter()
			m2 = gui.montar_json()
			t_m = time.perf_counter() - t0
			t0 = time.perf_counter()
			gui.wait_suspeitas() if hasattr(gui, "wait_suspeitas") else None
			susp = time.perf_counter() - t0
			nxt = first_hole_card(m2)
			row = {"k": k, "piece": it["piece"], "cell": [l, c], "tipo": it["tipo"], "decision": it.get("decision"),
				   "erro": r.get("error"), "post_s": round(post, 3), "fases": fases, "ranking_depois_s": round(rank, 3),
				   "montar_antes_s": round(t_m0, 3), "montar_s": round(t_m, 3), "suspeitas_espera_s": round(susp, 3),
				   "seguinte": (nxt or {}).get("piece")}
			rows.append(row)
			print(json.dumps(row), flush=True)
	finally:
		gui.stop() if hasattr(gui, "stop") else None
		with open(a.out, "w", encoding="utf-8") as f:
			json.dump({"ranking_frio_s": round(cold, 2), "ranking_quente_s": round(warm, 2), "cliques": rows}, f, indent=1)
		guarda.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	main()
