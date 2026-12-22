"""Ronda 2026-12-03 «juntas-validacao», passo 8: aplica os critérios (fixados no ficheiro da ronda antes de gerar imagens)
às respostas do Tiago e escreve ``resultado.json`` e um texto curto.

Unidade: uma resposta por peça e por versão (só os itens originais; as repetições escondidas só medem a consistência).
Bom: A «recorte_certo», B «bom». Mau: A «corta» | «sombra» | «fundo», B «linha_falsa». Neutro: «nao_sei» e sem resposta.
Tipos: claras (inclui nuvens), escuras, verdes, pela classe da amostra; as peças de dúvida contam no tipo da classe e são
relatadas à parte.

1. Passa num tipo: bons + maus ≥ 6 e bons / (bons + maus) ≥ 0,85 (6 -> 0 maus; 7–13 -> 1; 14–19 -> 2).
2. Sem decisão num tipo: < 6 não neutras, ou neutros > ⅓ das peças do tipo (numa das versões).
3. Escolha por tipo: só uma passa -> essa; as duas -> mais bons, empate -> B; nenhuma -> hoje.
4. Global: a mesma versão nos três -> essa; diferentes -> mistura por tipo; hoje em todos -> nada muda; um tipo sem decisão
   -> sem decisão global.
5. Ressalvas: ≥ 2 maus entre as peças de dúvida do tipo na versão escolhida; nuvens < 0,85 bons numa versão que passa nas
   claras.
6. Consistência: ≥ 2 repetições em que a resposta de uma versão muda de bom para mau (ou ao contrário) -> inconsistente.
7. Diagnóstico: contagens de corta / sombra / fundo por tipo; as notas.
8. Texto: Wilson 95 % da proporção de bons por tipo e versão + a frase fixa.

uso: python tools/diagnostico/juntas/validacao/analise.py <amostra.json> <validacao_juntas.jsonl> <pasta_saida>
"""
import json
import math
import os
import sys

__all__ = ["BONS", "MAUS", "TIPOS", "VERSOES", "MIN_NN", "P_MIN", "FRASE", "polaridade", "tipo_de", "wilson",
		   "passa", "analisar", "texto"]

VERSOES = ("A", "B")
BONS = {"A": {"recorte_certo"}, "B": {"bom"}}
MAUS = {"A": {"corta", "sombra", "fundo"}, "B": {"linha_falsa"}}
TIPOS = ("claras", "escuras", "verdes")
TIPO_DE_CLASSE = {"clara": "claras", "escura": "escuras", "verde": "verdes"}
MIN_NN = 6
P_MIN = 0.85
NEUTROS_MAX = 1.0 / 3.0
Z95 = 1.959963984540054
FRASE = "chega para escolher o desenho (reversível); não prova que a versão está certa em geral"


def polaridade(versao: str, resposta) -> int:
	"""+1 bom, −1 mau, 0 neutro (``nao_sei``, sem resposta, valor desconhecido)."""
	if resposta in BONS[versao]:
		return 1
	if resposta in MAUS[versao]:
		return -1
	return 0


def tipo_de(peca: dict) -> str:
	return TIPO_DE_CLASSE[peca["classe"]]


def wilson(k: int, n: int, z: float = Z95):
	"""Intervalo de Wilson ``(lo, hi)`` da proporção ``k / n``; None com ``n`` = 0."""
	if n <= 0:
		return None
	p = k / n
	d = 1 + z * z / n
	c = (p + z * z / (2 * n)) / d
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
	return (max(0.0, c - h), min(1.0, c + h))


def passa(bons: int, maus: int) -> bool:
	nn = bons + maus
	return nn >= MIN_NN and bons / nn >= P_MIN - 1e-12


def _conta(itens, pecas, resp, versao, filtro):
	c = {"bons": 0, "maus": 0, "neutros": 0, "n": 0, "corta": 0, "sombra": 0, "fundo": 0, "nao_sei": 0, "sem_resposta": 0}
	for it in itens:
		p = pecas[it["pid"]]
		if not filtro(p):
			continue
		c["n"] += 1
		r = resp.get((it["item"], versao))
		pol = polaridade(versao, r)
		c["bons" if pol > 0 else "maus" if pol < 0 else "neutros"] += 1
		if r in ("corta", "sombra", "fundo", "nao_sei"):
			c[r] += 1
		elif r is None:
			c["sem_resposta"] += 1
	return c


def analisar(amostra: dict, resp: dict, notas: dict = None) -> dict:
	"""``resp``: ``{(item, versao): resposta}`` (respostas em vigor); ``notas``: ``{item: texto}``. Puro."""
	notas = notas or {}
	pecas = amostra["pecas"]
	orig = [it for it in amostra["itens"] if not it.get("rep_de")]
	reps = [it for it in amostra["itens"] if it.get("rep_de")]
	por_item = {it["item"]: it for it in amostra["itens"]}
	tipos = {}
	for t in TIPOS:
		em = lambda p, t=t: tipo_de(p) == t  # noqa: E731
		vs = {}
		for v in VERSOES:
			c = _conta(orig, pecas, resp, v, em)
			nn = c["bons"] + c["maus"]
			sem = nn < MIN_NN or c["neutros"] > NEUTROS_MAX * c["n"]
			c["nao_neutras"] = nn
			c["prop_bons"] = None if nn == 0 else round(c["bons"] / nn, 4)
			w = wilson(c["bons"], nn)
			c["wilson95"] = None if w is None else [round(w[0], 4), round(w[1], 4)]
			c["estado"] = "sem_decisao" if sem else ("passa" if passa(c["bons"], c["maus"]) else "falha")
			c["duvida"] = _conta(orig, pecas, resp, v, lambda p, t=t: tipo_de(p) == t and p.get("estrato") == "duvida")
			c["nuvens"] = _conta(orig, pecas, resp, v, lambda p, t=t: tipo_de(p) == t and p.get("estrato") == "nuvens")
			vs[v] = c
		if any(vs[v]["estado"] == "sem_decisao" for v in VERSOES):
			esc, motivo = None, "sem decisão: < 6 respostas não neutras ou neutros > ⅓ das peças"
		else:
			ok = [v for v in VERSOES if vs[v]["estado"] == "passa"]
			if len(ok) == 1:
				esc, motivo = ok[0], f"só {ok[0]} passa"
			elif len(ok) == 2:
				if vs["A"]["bons"] > vs["B"]["bons"]:
					esc, motivo = "A", "as duas passam; A tem mais bons"
				else:
					esc, motivo = "B", ("as duas passam; empate em bons, fica B" if vs["A"]["bons"] == vs["B"]["bons"]
										else "as duas passam; B tem mais bons")
			else:
				esc, motivo = "hoje", "nenhuma passa: fica o desenho de hoje"
		ress = []
		if esc in VERSOES and vs[esc]["duvida"]["maus"] >= 2:
			ress.append("rever as peças de dúvida antes de ligar")
		if t == "claras":
			for v in VERSOES:
				nu = vs[v]["nuvens"]
				nn = nu["bons"] + nu["maus"]
				if vs[v]["estado"] == "passa" and nn and nu["bons"] / nn < P_MIN:
					ress.append(f"as nuvens falham em {v}")
		tipos[t] = {"versoes": vs, "escolha": esc, "motivo": motivo, "ressalvas": ress, "n_pecas": vs["A"]["n"]}
	# 6. consistência: repetições com uma versão que muda de bom para mau ou ao contrário
	cons = []
	for it in reps:
		o = it["rep_de"]
		muda = []
		for v in VERSOES:
			a, b = polaridade(v, resp.get((o, v))), polaridade(v, resp.get((it["item"], v)))
			if a and b and a != b:
				muda.append(v)
		cons.append({"item": it["item"], "original": o, "pid": it["pid"], "muda": muda})
	n_muda = sum(1 for x in cons if x["muda"])
	inconsistente = n_muda >= 2
	escs = [tipos[t]["escolha"] for t in TIPOS]
	if any(e is None for e in escs):
		glob = {"resultado": "sem_decisao", "tipos_sem_decisao": [t for t in TIPOS if tipos[t]["escolha"] is None]}
	elif all(e == "hoje" for e in escs):
		glob = {"resultado": "nada_muda"}
	elif len(set(escs)) == 1:
		glob = {"resultado": escs[0]}
	else:
		glob = {"resultado": "mistura", "por_tipo": {t: tipos[t]["escolha"] for t in TIPOS}}
	glob["inconsistente"] = inconsistente
	glob["propor_ligar"] = (not inconsistente and glob["resultado"] not in ("sem_decisao", "nada_muda")
							and not any(tipos[t]["ressalvas"] for t in TIPOS))
	duv = {v: _conta(orig, pecas, resp, v, lambda p: p.get("estrato") == "duvida") for v in VERSOES}
	diag = {t: {k: tipos[t]["versoes"]["A"][k] for k in ("corta", "sombra", "fundo")} for t in TIPOS}
	nl = [{"item": i, "pid": por_item[i]["pid"] if i in por_item else None, "nota": n} for i, n in sorted(notas.items()) if n]
	return {"tipos": tipos, "global": glob, "consistencia": {"repeticoes": cons, "n_muda": n_muda,
			"inconsistente": inconsistente}, "duvida": duv, "diagnostico_A": diag, "notas": nl,
			"n_itens": len(amostra["itens"]), "n_respondidos": sum(1 for it in amostra["itens"]
																   if all((it["item"], v) in resp for v in VERSOES))}


def _pct(x):
	return "—" if x is None else f"{100 * x:.0f} %"


def texto(res: dict) -> str:
	"""Texto curto por tipo e versão: bons/maus, Wilson 95 %, a frase fixa; a escolha, as ressalvas e a consistência."""
	L = []
	for t in TIPOS:
		T = res["tipos"][t]
		L.append(f"{t} ({T['n_pecas']} peças): escolha {T['escolha'] or 'nenhuma (sem decisão)'} — {T['motivo']}")
		for v in VERSOES:
			c = T["versoes"][v]
			w = c["wilson95"]
			wt = "sem respostas não neutras" if w is None else f"bons {_pct(c['prop_bons'])}, Wilson 95 % [{_pct(w[0])}, {_pct(w[1])}]"
			L.append(f"  {v}: {c['bons']} bons, {c['maus']} maus, {c['neutros']} neutros; {wt}; {c['estado']}. {FRASE}.")
		for r in T["ressalvas"]:
			L.append(f"  ressalva: {r}")
	g = res["global"]
	L.append(f"global: {g['resultado']}" + (f" {g.get('por_tipo')}" if g.get("por_tipo") else "")
			 + (f" (sem decisão em {', '.join(g['tipos_sem_decisao'])})" if g.get("tipos_sem_decisao") else ""))
	c = res["consistencia"]
	L.append(f"consistência: {c['n_muda']} de {len(c['repeticoes'])} repetições mudam"
			 + (" -> inconsistente, não se propõe ligar nada" if c["inconsistente"] else ""))
	d = res["diagnostico_A"]
	L.append("A, direção do erro: " + "; ".join(f"{t}: corta {d[t]['corta']}, sombra {d[t]['sombra']}, fundo {d[t]['fundo']}"
												 for t in TIPOS))
	for n in res["notas"]:
		L.append(f"nota {n['item']} ({n['pid']}): {n['nota']}")
	return "\n".join(L) + "\n"


def main(argv=None):
	argv = sys.argv[1:] if argv is None else argv
	if len(argv) != 3:
		print(__doc__)
		return 2
	here = os.path.dirname(os.path.abspath(__file__))
	sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here)))))
	from src.interface import validacao as VA
	with open(argv[0], encoding="utf-8") as f:
		am = json.load(f)
	st = VA.respostas_ficheiro(argv[1])
	res = analisar(am, st["respostas"], st["notas"])
	os.makedirs(argv[2], exist_ok=True)
	with open(os.path.join(argv[2], "resultado.json"), "w", encoding="utf-8", newline="\n") as f:
		json.dump(res, f, ensure_ascii=False, indent=1)
	tx = texto(res)
	with open(os.path.join(argv[2], "resultado.txt"), "w", encoding="utf-8", newline="\n") as f:
		f.write(tx)
	print(tx)
	return 0


if __name__ == "__main__":
	sys.exit(main())
