"""O estado especulativo é igual ao cálculo normal? (ronda 2026-12-01 «Encaixa» mais rápido, ponto A).

Numa cópia do projeto (``guarda.copytree``), com ``Gui`` em processo e ``PPF_ESPEC_VERIFICAR`` ligado (o servidor
calcula a especulação mas, na escrita, NÃO a usa: recalcula tudo como antes). Para ``--n`` cartões seguidos do Montar
(só cartões de buraco; «Encaixa», ou «Não encaixa» com ``--nao``/alternado com ``--alterna``):

1. ``Gui.especular`` do pedido do cartão (espera até acabar) → Montar especulativo + ranking especulativo;
2. a escrita real (``hole_action``), o ranking normal da versão nova (``holes_json(wait=True)``), ``montar_json``;
3. compara campo a campo: Montar (sem ``versao``), ranking (sem ``versao`` e ``resumo.segundos``), eventos escritos
   (sem ``t``). Também confirma que o log, ``fetch.json`` e ``render/placements.json`` da cópia não mudaram durante a
   especulação (só memória).

Uso: ``python tools/diagnostico/gui/especular_iguais.py --out <json> [--n 10] [--alterna]``."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools", "diagnostico", "gui"))
sys.path.insert(0, ROOT)
import guarda  # noqa: E402


def sha(fp):
	if not os.path.exists(fp):
		return None
	with open(fp, "rb") as f:
		return hashlib.sha1(f.read()).hexdigest()


def diff(a, b, path="", out=None, limit=20):
	out = [] if out is None else out
	if len(out) >= limit:
		return out
	if isinstance(a, dict) and isinstance(b, dict):
		for k in sorted(set(a) | set(b), key=str):
			if k not in a or k not in b:
				out.append(f"{path}.{k}: só num lado")
			else:
				diff(a[k], b[k], f"{path}.{k}", out, limit)
	elif isinstance(a, list) and isinstance(b, list):
		if len(a) != len(b):
			out.append(f"{path}: listas {len(a)} vs {len(b)}")
		for i, (x, y) in enumerate(zip(a, b)):
			diff(x, y, f"{path}[{i}]", out, limit)
	elif a != b and not (isinstance(a, float) and isinstance(b, float) and abs(a - b) < 1e-12):
		out.append(f"{path}: {str(a)[:80]} != {str(b)[:80]}")
	return out


def strip_holes(h):
	h = json.loads(json.dumps(h, default=float))
	h.pop("versao", None)
	h.get("resumo", {}).pop("segundos", None)
	return h


def strip_montar(m):
	m = json.loads(json.dumps(m, default=float))
	m.pop("versao", None)
	return m


def card(m):
	for it in m.get("itens", []):
		if it.get("tipo") in ("buraco", "fundida") and "/api/holes/" in str((it.get("encaixa") or {}).get("url")):
			return it
	return None


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default=os.path.join(ROOT, "projects", "alpes"))
	ap.add_argument("--out", required=True)
	ap.add_argument("--n", type=int, default=10)
	ap.add_argument("--alterna", action="store_true", help="alterna Encaixa / Não encaixa")
	a = ap.parse_args()
	os.environ["PPF_ESPEC_VERIFICAR"] = "1"
	work = tempfile.mkdtemp(prefix="ppf_espec_")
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
			nao = a.alterna and k % 2 == 1
			req = it["nao_encaixa"] if nao else it["encaixa"]
			files = [os.path.join(proj, x) for x in ("log.jsonl", "fetch.json", os.path.join("render", "placements.json"), "board.json")]
			h0 = [sha(f) for f in files]
			t0 = time.perf_counter()
			sp = gui.especular({"url": req["url"], "body": req["body"]}, wait_s=120)
			t_spec = time.perf_counter() - t0
			h1 = [sha(f) for f in files]
			key = gui._spec_key(req["url"], req["body"])
			spd = gui._spec.get(key) or {}
			l, c = it["cell"]
			n_ev0 = len(gui.pr.events())
			r = gui.hole_action(int(l), int(c), dict(req["body"]), confirm_it=not nao)
			evs = gui.pr.events()[n_ev0:]
			th = getattr(gui, "_holes_thread", None)
			if th is not None:
				th.join()
			hj = gui.holes_json(wait=True)
			m1 = gui.montar_json(None)
			d_m = diff(strip_montar(sp.get("montar") or {}), strip_montar(m1))
			d_h = diff(strip_holes(spd.get("holes") or {}), strip_holes(hj))
			d_e = diff([{k2: v for k2, v in e.items() if k2 != "t"} for e in (spd.get("eventos") or [])],
					   [{k2: v for k2, v in e.items() if k2 != "t"} for e in evs])
			row = {"k": k, "acao": "nao" if nao else "encaixa", "piece": it["piece"], "cell": [l, c], "decision": it.get("decision"),
				   "estado_spec": sp.get("estado"), "erro_spec": sp.get("erro"), "segundos_spec": round(t_spec, 2),
				   "erro_real": r.get("error"), "ficheiros_iguais_durante_spec": h0 == h1,
				   "montar_igual": not d_m, "ranking_igual": not d_h, "eventos_iguais": not d_e,
				   "dif_montar": d_m[:8], "dif_ranking": d_h[:8], "dif_eventos": d_e[:8],
				   "n_itens": len(m1.get("itens", []))}
			rows.append(row)
			print(json.dumps(row, ensure_ascii=False), flush=True)
	finally:
		gui.stop()
		ok = all(r["montar_igual"] and r["ranking_igual"] and r["eventos_iguais"] and r["ficheiros_iguais_durante_spec"]
				 and r["estado_spec"] == "pronto" for r in rows)
		with open(a.out, "w", encoding="utf-8") as f:
			json.dump({"todos_iguais": ok, "n": len(rows), "cliques": rows}, f, ensure_ascii=False, indent=1)
		print("TODOS IGUAIS" if ok else "HÁ DIFERENÇAS", len(rows))
		guarda.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	main()
