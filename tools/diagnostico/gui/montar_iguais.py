"""O ``GET /api/montar`` com cache e pedidos partilhados é igual ao cálculo de sempre? (frente B, ronda 2026-12-02,
critério C2 em ``privado/prompts/2026-12-02-montar-rapido.md``).

Numa cópia do projeto (``guarda.copytree``), com ``Gui`` em processo, para ``--n`` estados seguidos (escritas «Encaixa»
/ «Não encaixa» alternadas em cartões de buraco; metade com o estado especulativo pronto antes da escrita, para passar
pela resposta semeada a partir dele, metade sem):

1. logo depois da escrita (ranking dos buracos ainda a calcular quando não houve especulativo) e depois de o ranking
   acabar: ``Gui.montar_json(saco)`` (o caminho com cache, como o servidor responde) contra ``Gui._montar_compute(saco)``
   (o cálculo de sempre, sem cache), para ``saco`` = None e o saco da resposta;
2. 4 pedidos ``montar_json`` em simultâneo (fios) contra o cálculo de sempre;
3. compara campo a campo (``especular_iguais.diff``), incluindo ``versao``.

Uso: ``python tools/diagnostico/gui/montar_iguais.py --base <projeto> --out <json> [--n 20]``."""
import argparse
import json
import os
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools", "diagnostico", "gui"))
sys.path.insert(0, ROOT)
import guarda  # noqa: E402
from especular_iguais import card, diff  # noqa: E402


def norm(m):
	return json.loads(json.dumps(m, default=float))


def compare(gui, saco, tries=5):
	"""Cached answer vs fresh computation; also 4 concurrent cached calls. Returns a list of differences. A state that
	moved between the two (the hole ranking finished in the background) is measured again."""
	for _ in range(tries):
		s0 = gui._montar_sig(saco)
		got = norm(gui.montar_json(saco))
		ref = norm(gui._montar_compute(saco))
		if gui._montar_sig(saco) == s0:
			break
	out = diff(got, ref, "cache")
	res = [None] * 4

	def one(i):
		res[i] = norm(gui.montar_json(saco))
	ths = [threading.Thread(target=one, args=(i,)) for i in range(4)]
	for t in ths:
		t.start()
	for t in ths:
		t.join()
	ref2 = norm(gui._montar_compute(saco))
	for i, r in enumerate(res):
		out += diff(r, ref2, f"concorrente{i}")
	return out


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--out", required=True)
	ap.add_argument("--n", type=int, default=20)
	a = ap.parse_args()
	work = tempfile.mkdtemp(prefix="ppf_mi_")
	proj = os.path.join(work, "proj")
	guarda.copytree(a.base, proj)
	from src.interface import server as S
	gui = S.Gui(proj, prepare=False, use_image=True, uploads=os.path.join(work, "up"), log=None, queue=False)
	rows = []
	try:
		gui.holes_json(wait=True)
		for k in range(a.n):
			m0 = gui.montar_json()
			it = card(m0)
			if it is None:
				break
			nao = k % 2 == 1
			com_spec = (k // 2) % 2 == 0
			req = it["nao_encaixa"] if nao else it["encaixa"]
			if com_spec:
				gui.especular({"url": req["url"], "body": req["body"], "saco": m0.get("saco")}, wait_s=120)
			l, c = it["cell"]
			r = gui.hole_action(int(l), int(c), dict(req["body"]), confirm_it=not nao)
			difs = {}
			for saco in (None, m0.get("saco")):
				difs[f"logo_saco{saco}"] = compare(gui, saco)
			th = getattr(gui, "_holes_thread", None)
			if th is not None:
				th.join()
			gui.holes_json(wait=True)
			for saco in (None, m0.get("saco")):
				difs[f"depois_saco{saco}"] = compare(gui, saco)
			n_dif = sum(len(v) for v in difs.values())
			row = {"k": k, "acao": "nao" if nao else "encaixa", "especulativo": com_spec, "piece": it["piece"], "cell": [l, c],
				   "erro": r.get("error"), "igual": n_dif == 0, "diferencas": {k2: v[:6] for k2, v in difs.items() if v},
				   "stats": dict(gui.montar_stats)}
			rows.append(row)
			print(json.dumps(row, ensure_ascii=False), flush=True)
	finally:
		gui.stop()
		ok = bool(rows) and all(r["igual"] and not r["erro"] for r in rows)
		with open(a.out, "w", encoding="utf-8") as f:
			json.dump({"todos_iguais": ok, "n": len(rows), "estados": rows}, f, ensure_ascii=False, indent=1)
		print("TODOS IGUAIS" if ok else "HÁ DIFERENÇAS", len(rows))
		guarda.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	main()
