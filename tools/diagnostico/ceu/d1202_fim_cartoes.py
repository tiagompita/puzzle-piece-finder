"""Ronda 2026-12-02 «o céu parou», ponto 3: quantos cartões dá o modo «fim da zona» no estado atual.

Duas cópias do projeto (``tools/diagnostico/gui/guarda.py``): a de hoje (interruptor desligado) e outra igual com
``calibration.buraco.fim_de_zona = ["ceu"]`` no ``puzzle.json``. Em cada uma, o servidor (``Gui``, sem preparar, sem
previsões) calcula o ranking dos buracos e a fila do Montar (``montar_json``). Conta os cartões por tipo/regra e, com o
interruptor ligado, lista os cartões ``fim_zona`` (célula, m, margem, precisão da faixa, peça, saco · nº). Confirma também
que, com o interruptor desligado, o ranking é o mesmo que o de :func:`src.encaixe.fit.rank_all` com a calibração sem
``fim_zonas`` na cópia ligada (as duas diferenças só podem ser as ``sugestao`` ``fim_zona``).

Só lê o log (nenhum evento escrito; o sha1 do log de cada cópia é verificado antes e depois).

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1202_fim_cartoes.py <cópia_desligado> <cópia_ligado> <saída.json>
"""
import collections
import hashlib
import json
import os
import sys
import tempfile

from src.encaixe import fit as F
from src.interface import server as S


def sha(p):
	with open(os.path.join(p, "log.jsonl"), "rb") as f:
		return hashlib.sha1(f.read()).hexdigest()


def run(path):
	h0 = sha(path)
	gui = S.Gui(path, prepare=False, use_image=True, uploads=tempfile.mkdtemp(prefix="ppf_up_"), log=None, previsoes=False)
	try:
		hj = gui.holes_json(wait=True)
		m = gui.montar_json()
	finally:
		gui.stop()
	assert sha(path) == h0, "o log mudou"
	itens = m.get("itens") or []
	by = collections.Counter((it.get("tipo"), it.get("decision")) for it in itens)
	sug = collections.Counter(h.get("sugestao") for h in hj.get("buracos", []))
	fim = [{"cell": it["cell"], "piece": it["piece"], "lote": it.get("lote"), "n_no_lote": it.get("n_no_lote"),
			"m": (it.get("hole") or {}).get("m"), "margem": (it.get("hole") or {}).get("margem"),
			"fim_prec": (it.get("hole") or {}).get("fim_prec"), "posicao": it.get("posicao"), "faixa_txt": it.get("faixa_txt")}
		   for it in itens if it.get("decision") == F.REGRA_FIM]
	return {"n_itens": len(itens), "por_tipo": {f"{a}|{b}": n for (a, b), n in sorted(by.items(), key=str)},
			"sugestao_buracos": {str(k): v for k, v in sug.items()}, "em_pausa_testar": m.get("em_pausa_testar"),
			"fim": fim, "buracos": {f"{h['cell'][0]},{h['cell'][1]}": h.get("sugestao") for h in hj.get("buracos", [])},
			"candidatas": {f"{h['cell'][0]},{h['cell'][1]}": [c["piece"] for c in h.get("candidatas", [])] for h in hj.get("buracos", [])}}


def main(argv=None):
	argv = argv or sys.argv[1:]
	off, on = run(argv[0]), run(argv[1])
	diff_rank = [k for k in off["candidatas"] if off["candidatas"][k] != on["candidatas"].get(k)]
	diff_sug = {k: (off["buracos"][k], on["buracos"].get(k)) for k in off["buracos"] if off["buracos"][k] != on["buracos"].get(k)}
	out = {"desligado": {k: v for k, v in off.items() if k not in ("buracos", "candidatas")},
		   "ligado": {k: v for k, v in on.items() if k not in ("buracos", "candidatas")},
		   "candidatas_diferentes": diff_rank, "sugestao_diferente": diff_sug,
		   "so_fim_muda": all(b == F.REGRA_FIM and a is None for a, b in diff_sug.values())}
	with open(argv[2], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	for k in ("n_itens", "por_tipo", "em_pausa_testar"):
		print(k, "desligado", off[k], "| ligado", on[k])
	print("cartões fim_zona:", len(on["fim"]))
	for r in on["fim"]:
		print("  ", r)
	print("candidatas diferentes:", len(diff_rank), "| sugestão diferente:", len(diff_sug), "| só fim_zona muda:", out["so_fim_muda"])


if __name__ == "__main__":
	main()
