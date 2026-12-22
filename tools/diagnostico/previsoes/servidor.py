"""Registo de previsões no servidor (ronda 2026-12-01): custo por estado no ``Gui`` real, numa cópia do projeto.

Abre um ``Gui`` com ``previsoes=True`` sobre uma cópia (``guarda.copytree``), calcula o ranking dos buracos (arranque: linha
cheia, contexto frio) e faz N «Encaixa» seguidos nos cartões de buraco com sugestão (``alta``, 1 vizinha ou «a testar»; ``hole_action``), esperando em cada um pelo
ranking e pela linha das previsões. Mede por estado os segundos das previsões, o tamanho da linha e o pico de memória do
processo (working set do Windows), e confirma que cada linha tem o ``log_n`` do estado e que nenhuma foi gravada no projeto
real. Só lê o projeto real.

uso (raiz do repo): python -m tools.diagnostico.previsoes.servidor projects/alpes <saida.json> [--n 6]"""
import argparse
import hashlib
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

from src.encaixe import previsoes as PV  # noqa: E402
from src.interface import server as S  # noqa: E402
from tools.diagnostico.gui import guarda  # noqa: E402


def _rss_mb():
	"""Working set of this process (Windows, without psutil), MB; None elsewhere."""
	try:
		import ctypes
		from ctypes import wintypes

		class PMC(ctypes.Structure):
			_fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
						("WorkingSetSize", ctypes.c_size_t), ("a", ctypes.c_size_t), ("b", ctypes.c_size_t),
						("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
						("PeakPagefileUsage", ctypes.c_size_t)]
		pmc = PMC()
		pmc.cb = ctypes.sizeof(PMC)
		k32, ps = ctypes.windll.kernel32, ctypes.windll.psapi
		k32.GetCurrentProcess.restype = wintypes.HANDLE
		ps.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
		h = k32.GetCurrentProcess()
		if not ps.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
			return None
		return round(pmc.WorkingSetSize / 2**20, 1)
	except Exception:  # noqa: BLE001
		return None


def _sha(fp):
	with open(fp, "rb") as f:
		return hashlib.sha1(f.read()).hexdigest()


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("project")
	ap.add_argument("out")
	ap.add_argument("--n", type=int, default=6)
	ap.add_argument("--sem", action="store_true", help="previsões desligadas (referência da memória)")
	a = ap.parse_args(argv)
	sys.stdout.reconfigure(encoding="utf-8")
	real_log = os.path.join(a.project, "log.jsonl")
	sha0 = _sha(real_log)
	real_prev = os.path.exists(os.path.join(a.project, PV.PREV_FILE))
	tmp = tempfile.mkdtemp(prefix="ppf_prev_srv_")
	cp = os.path.join(tmp, "proj")
	guarda.copytree(a.project, cp, ignore=lambda d, names: [n for n in names if n in ("logs", PV.PREV_FILE)])
	try:
		gui = S.Gui(cp, prepare=False, use_image=True, uploads=os.path.join(tmp, "up"), log=None, queue=False, previsoes=not a.sem)
		rows = []
		t0 = time.perf_counter()
		gui.holes_json(wait=True)
		gui.prev_wait(300)
		rows.append(dict(gui.prev_stats["ultima"] or {}, passo="arranque", rss_mb=_rss_mb()))
		for k in range(a.n):
			hj = gui.holes_json(wait=True)
			h = next((x for x in hj["buracos"] if (x["confianca"] == "alta" or x.get("sugestao")) and x["candidatas"]
					  and x.get("atribuida") == x["candidatas"][0]["piece"]), None)
			if h is None:
				break
			l, c = h["cell"]
			w = gui.hole_action(l, c, {"piece": h["candidatas"][0]["piece"], "rank": 1}, confirm_it=True)
			if "error" in w:
				print("erro", w)
				break
			gui.holes_json(wait=True)
			gui.prev_wait(300)
			rows.append(dict(gui.prev_stats["ultima"] or {}, passo=f"encaixa ({l},{c})",
							 rss_mb=_rss_mb()))
			print(rows[-1], flush=True)
		lines = [json.loads(x) for x in open(PV.prev_path(gui.pr), encoding="utf-8") if x.strip()] if not a.sem else [{"log_n": len(gui.pr.events()), "tipo": "-"}]
		n_ev = len(gui.pr.events())
		ok_n = all(ln["log_n"] <= n_ev for ln in lines) and lines[-1]["log_n"] == n_ev
		ctx = gui._prev_store.get("ctx")
		memo = ({"entradas": len(ctx.memo), "mb": round(sum(v.nbytes for v in ctx.memo.values()) / 2**20, 1)}
				if ctx is not None else None)
		gui.stop()
		out = {"memo_custos_lado": memo, "estados": rows, "linhas": len(lines), "tipos": [ln["tipo"] for ln in lines], "log_n_ok": ok_n,
			   "bytes_ficheiro": (os.path.getsize(PV.prev_path(gui.pr)) if not a.sem else 0), "stats": gui.prev_stats,
			   "log_real_igual": _sha(real_log) == sha0,
			   "previsoes_no_projeto_real": os.path.exists(os.path.join(a.project, PV.PREV_FILE)) and not real_prev,
			   "segundos": round(time.perf_counter() - t0, 1)}
		with open(a.out, "w", encoding="utf-8") as f:
			json.dump(out, f, ensure_ascii=False, indent=1, default=float)
		print(json.dumps({k: v for k, v in out.items() if k != "estados"}, ensure_ascii=False, default=float))
	finally:
		guarda.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
	main()
