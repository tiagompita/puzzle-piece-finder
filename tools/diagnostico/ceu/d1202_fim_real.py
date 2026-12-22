"""Ronda 2026-12-02 «fim do céu», critérios C2 e C3: com ``fim_de_zona: ["ceu"]`` no perfil, o ranking dos buracos e a fila
do Montar como o servidor os calcula (``Gui``, ``prepare=False``, sem previsões), numa cópia do projeto. Conta os buracos e
os cartões ``fim_zona`` por faixa e por fila (C2: nenhum fora das filas 1–14), confere a ordem dentro de cada saco e na
fila inteira e a frase (C3), e mostra o contador/pausa da regra.

Uso (raiz do repo): ``python tools/diagnostico/ceu/d1202_fim_real.py <cópia> <saída.json>``. Só lê o log (sha1 verificado)."""
import collections
import hashlib
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from src.encaixe import fit as F  # noqa: E402
from src.interface import server as S  # noqa: E402


def sha(p):
	with open(os.path.join(p, "log.jsonl"), "rb") as f:
		return hashlib.sha1(f.read()).hexdigest()


def faixa(m, mg):
	if m == 2:
		return "m=2 <1,30"
	return "m=1 1,15-1,30" if mg is not None and mg >= 1.15 else "m=1 <1,15"


def main(path, out):
	h0 = sha(path)
	gui = S.Gui(path, prepare=False, use_image=True, uploads=tempfile.mkdtemp(prefix="ppf_up_"), log=None, previsoes=False)
	try:
		cal = F.calibration(gui.pr)
		hj = gui.holes_json(wait=True)
		m = gui.montar_json()
		cont = F.rule_counter(gui.pr, F.REGRA_FIM)
	finally:
		gui.stop()
	assert sha(path) == h0, "o log mudou"
	holes = hj.get("buracos", [])
	hf = [h for h in holes if h.get("sugestao") == F.REGRA_FIM]
	itens = m.get("itens") or []
	fim = [it for it in itens if it.get("decision") == F.REGRA_FIM]
	# C3 (a) por saco e na fila inteira
	ok_saco = True
	for lote in {it.get("lote") for it in itens}:
		xs = [it for it in itens if it.get("lote") == lote]
		pf = [it["posicao"] for it in xs if it.get("decision") == F.REGRA_FIM]
		po = [it["posicao"] for it in xs if it.get("decision") != F.REGRA_FIM]
		if pf and po and min(pf) < max(po):
			ok_saco = False
	pf = [it["posicao"] for it in fim]
	po = [it["posicao"] for it in itens if it.get("decision") != F.REGRA_FIM]
	ok_fila = not (pf and po and min(pf) < max(po))
	ok_prec = True
	for lote in {it.get("lote") for it in fim}:
		ps = [(it.get("hole") or {}).get("fim_prec") for it in sorted(fim, key=lambda x: x["posicao"]) if it.get("lote") == lote]
		ok_prec &= all(a >= b for a, b in zip(ps, ps[1:]))
	frase = all(F.TESTAR_LABELS[F.REGRA_FIM] in (it.get("faixa_txt") or "") for it in fim)
	res = {
		"log_sha1": h0, "fim_zonas": list(cal.fim_zonas),
		"buracos_sugestao": dict(collections.Counter(str(h.get("sugestao")) for h in holes)),
		"buracos_fim_por_faixa": dict(collections.Counter(faixa(h["m"], h.get("margem")) for h in hf)),
		"buracos_fim_por_fila": dict(sorted(collections.Counter(h["cell"][0] for h in hf).items())),
		"cartoes": len(itens), "cartoes_por_tipo": dict(collections.Counter(f"{it.get('tipo')}|{it.get('decision')}" for it in itens)),
		"cartoes_fim": len(fim),
		"cartoes_fim_por_faixa": dict(collections.Counter(faixa((it.get("hole") or {}).get("m"), (it.get("hole") or {}).get("margem")) for it in fim)),
		"cartoes_fim_por_fila": dict(sorted(collections.Counter(it["cell"][0] for it in fim).items())),
		"cartoes_fim_por_saco": dict(collections.Counter(str(it.get("lote")) for it in fim)),
		"C2_fora_1_14": sum(1 for h in hf if not 1 <= h["cell"][0] <= 14) + sum(1 for it in fim if not 1 <= it["cell"][0] <= 14),
		"C3a_por_saco": ok_saco, "C3a_fila_inteira": ok_fila, "C3b_prec_nao_cresce": ok_prec, "C3c_frase": frase,
		"em_pausa_testar": m.get("em_pausa_testar"), "contador_fim": {k: cont.get(k) for k in ("acertos", "falhas", "total", "janela", "em_pausa")},
		"lista": [{"posicao": it["posicao"], "cell": it["cell"], "piece": it["piece"], "lote": it.get("lote"), "n_no_lote": it.get("n_no_lote"),
				   "m": (it.get("hole") or {}).get("m"), "margem": (it.get("hole") or {}).get("margem"),
				   "fim_prec": (it.get("hole") or {}).get("fim_prec")} for it in fim],
	}
	with open(out, "w", encoding="utf-8") as f:
		json.dump(res, f, ensure_ascii=False, indent=1, default=str)
	for k, v in res.items():
		if k != "lista":
			print(k, v)


if __name__ == "__main__":
	main(*sys.argv[1:3])
