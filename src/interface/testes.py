"""«Testar encaixes» (GUI nova, 2026-11-28): conjuntos fixos de lugares e candidatas para o Tiago testar na mesa.

Um **conjunto** é uma lista fixa de lugares vazios, cada um com as suas candidatas (peças soltas, por ordem do ranking
do molde do buraco, :mod:`src.encaixe.fit`), congelada uma vez e guardada em ``projects/<id>/testes/conjuntos.json``. Fixa de
propósito: a medição de pi (a peça certa já está digitalizada?) e da precisão por posição só não fica enviesada se a
amostra e as candidatas mostradas não mudarem com as respostas.

As respostas vivem no log como os eventos do molde do buraco, com origem ``teste`` (:meth:`src.projeto.state.Project.hole_confirm`
/ :meth:`~src.projeto.state.Project.hole_reject`) e o id do conjunto em ``conjunto``:

* «Encaixa» = ``hole_confirmed`` + ``placed`` (a peça fica no tabuleiro, como «Pôr aqui»);
* «Não encaixa» = ``hole_rejected`` (a peça deixa de ser candidata **só a esse lugar**: ``model.rejections``);
* «Nenhuma encaixa» = ``hole_rejected`` com ``nenhuma: true`` para cada candidata mostrada ainda sem resposta;
* desfazer / mudar a resposta = ``unplaced`` com ``desfaz`` ou ``rejection_undone`` (:func:`src.projeto.state.undone_decisions`).

O contador e a pausa das sugestões ``alta`` (:func:`src.encaixe.fit.alta_counter`), :func:`src.encaixe.fit.report` e
:func:`src.interface.montar.track_record` só contam a origem ``buraco``: as respostas de teste não entram neles.

Este módulo lê o projeto e o log; só :func:`congelar` / :func:`save_sets` escrevem (o ficheiro dos conjuntos, nunca o
log). CLI::

	python -m src.interface.testes --project projects/alpes --congelar medir_pi_1128 --de docs/diagnostico/ceu/MEDIR_PI/dados.json \\
		--nome "Céu: a peça certa já está digitalizada?" --p-topk 0.94
	python -m src.interface.testes --project projects/alpes --congelar montanha_15_59 --de docs/diagnostico/montanha/M15_59/dados.json \\
		--nome "Montanha à volta de (15,59)" --max 10
	python -m src.interface.testes --project projects/alpes --regra ceu_1vizinha --zona ceu --m 1 --nome "Céu: lugares com 1 vizinha"
	python -m src.interface.testes --project projects/alpes --relatorio [--conjunto ID]
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import sys
import time
from typing import Optional

from src.projeto.state import LOOSE_STATES, undone_decisions, write_atomic

__all__ = ["SETS_FILE", "ORIGIN", "load_sets", "save_sets", "get_set", "congelar", "definir_regra", "estado",
		   "onde_encontrar", "respostas", "relatorio", "format_relatorio", "main"]

SETS_FILE = ("testes", "conjuntos.json")
ORIGIN = "teste"
MOSTRAR = 3
MOTIVOS = {
	"colocada": "já está colocada noutro lugar",
	"same_as": "é a mesma peça que outra já digitalizada",
	"em_seccao": "está num grupo solto",
	"descartada": "foi posta de parte",
	"posicao_conhecida": "está guardada à parte para outro lugar",
	"desconhecida": "já não existe no programa",
}


# ------------------------------------------------------------------ ficheiro dos conjuntos
def _path(pr) -> str:
	return pr.p(*SETS_FILE)


def load_sets(pr) -> list:
	"""Os conjuntos do projeto (lista vazia sem ficheiro)."""
	fp = _path(pr)
	if not os.path.exists(fp):
		return []
	with open(fp, encoding="utf-8") as f:
		d = json.load(f)
	return list(d.get("conjuntos", []))


def save_sets(pr, sets: list) -> None:
	os.makedirs(os.path.dirname(_path(pr)), exist_ok=True)
	txt = json.dumps({"versao": 1, "conjuntos": sets}, ensure_ascii=False, indent=1) + "\n"

	def w(tmp):
		with open(tmp, "w", encoding="utf-8", newline="\n") as f:
			f.write(txt)
	write_atomic(_path(pr), w)


def get_set(pr, sid: str) -> Optional[dict]:
	return next((s for s in load_sets(pr) if s.get("id") == sid), None)


def _put(pr, s: dict) -> None:
	sets = [x for x in load_sets(pr) if x.get("id") != s["id"]]
	sets.append(s)
	save_sets(pr, sets)


# ------------------------------------------------------------------ congelar
def _page_places(dados) -> list:
	"""``[(cell, m, d1, margem, confianca, [piece ids por ordem])]`` de um ``dados.json`` das páginas de 2026-11-28
	(``{buracos: [...]}`` da página de pi, ou a lista da página da montanha)."""
	rows = dados.get("buracos", []) if isinstance(dados, dict) else dados
	out = []
	for r in rows:
		ids = [t["id"] for t in sorted(r.get("top", []), key=lambda t: t["rank"])]
		out.append((tuple(r["cell"]), r.get("m"), r.get("d1"), r.get("margin"), r.get("confidence"), ids))
	return out


def _fonte_of(pr, pid: str) -> Optional[str]:
	p = pr.piece(pid)
	if p.celula is None:
		return None
	return pr.board[tuple(p.celula)].get("fonte")


def _freeze_places(pr, places: list, max_c: int) -> tuple:
	"""Lugares congelados (com ``theta_deg`` e ``J`` de cada candidata pedida, calculados agora) e avisos."""
	from src.encaixe import fit
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	dcache = {}
	sigma = fit.board_sigma(pr, cache, dcache)["sigma"]
	cells = [c for c, *_ in places]
	holes = {tuple(h.cell): h for h in fit.hole_queries(pr, cells=cells, cache=cache, dcache=dcache)}
	want = sorted({pid for *_, ids in places for pid in ids[:max_c]})
	items = fit.pool_items(pr, pieces=[p for p in want if p in pr.pieces], cache=cache)
	cache.save()
	pa = fit.pool_arrays(items) if items else None
	pos = {pid: i for i, pid in enumerate(pa.ids)} if pa else {}
	avisos, out = [], []
	for cell, m, d1, mg, conf, ids in places:
		h = holes.get(cell)
		J = rot = None
		if h is None:
			avisos.append(f"{cell}: já não é um buraco com vizinha (ocupado ou sem vizinha)")
		elif pa is not None:
			J, rot, _, _ = fit.joint_costs(h, pa, calib, sigma)
		cands = []
		for k, pid in enumerate(ids[:max_c], start=1):
			c = {"piece": pid, "rank": k, "J": None, "theta_deg": None}
			if h is not None and pid in pos:
				i = pos[pid]
				if math.isfinite(float(J[i])):
					c["J"] = round(float(J[i]), 4)
					th = fit.theta_for(h, pa.items[i], int(rot[i]), sigma)
					c["theta_deg"] = None if th is None else round(float(th), 2)
			elif pid not in pos:
				avisos.append(f"{cell}: {pid} sem forma ou fora do índice")
			cands.append(c)
		viz = [{"piece": s.piece_id, "dir": s.direction, "fonte": _fonte_of(pr, s.piece_id)} for s in (h.sides if h else [])]
		out.append({"cell": list(cell), "m": m, "d1": d1, "margem": mg, "confianca": conf,
					"zona": pr.profile.zone_of(*cell), "vizinhas": viz, "candidatas": cands})
	return out, avisos


def congelar(pr, sid: str, dados_path: str, *, nome: str, max_c: int = MOSTRAR, mostrar: int = MOSTRAR,
			 ativo: bool = True, p_topk: Optional[float] = None, fonte: Optional[str] = None) -> dict:
	"""Congela um conjunto a partir do ``dados.json`` de uma página (as células e as peças da página, pela ordem da
	página: a amostra é a dela). Recusa um id que já existe. Devolve ``{conjunto, avisos}``."""
	if get_set(pr, sid) is not None:
		raise ValueError(f"o conjunto {sid} já existe")
	with open(dados_path, encoding="utf-8") as f:
		dados = json.load(f)
	lugares, avisos = _freeze_places(pr, _page_places(dados), max_c)
	s = {"id": sid, "nome": nome, "ativo": bool(ativo), "criado": time.strftime("%Y-%m-%dT%H:%M:%S"),
		 "fonte": fonte or dados_path.replace("\\", "/"), "mostrar": int(mostrar), "max": int(max_c),
		 "p_topk": p_topk, "semente": dados.get("seed") if isinstance(dados, dict) else None, "lugares": lugares}
	_put(pr, s)
	return {"conjunto": s, "avisos": avisos}


def definir_regra(pr, sid: str, *, nome: str, zona: Optional[str], m: Optional[int], max_c: int = MOSTRAR) -> dict:
	"""Um conjunto por regra (ex.: todos os lugares do céu com 1 vizinha), **inativo e sem lugares**: fica preparado;
	os lugares congelam-se quando for ativado (:func:`congelar_regra`)."""
	if get_set(pr, sid) is not None:
		raise ValueError(f"o conjunto {sid} já existe")
	s = {"id": sid, "nome": nome, "ativo": False, "criado": time.strftime("%Y-%m-%dT%H:%M:%S"),
		 "regra": {"zona": zona, "m": m}, "mostrar": MOSTRAR, "max": int(max_c), "p_topk": None, "lugares": []}
	_put(pr, s)
	return s


def congelar_regra(pr, sid: str, *, ativar: bool = True) -> dict:
	"""Congela agora os lugares de um conjunto por regra (todos os buracos da zona com ``m`` vizinhas, top ``max`` do
	ranking atual) e ativa-o. Não é chamado por nada: a ativação é uma decisão."""
	from src.encaixe import fit
	s = get_set(pr, sid)
	if s is None or not s.get("regra"):
		raise ValueError(f"{sid} não é um conjunto por regra")
	rg = s["regra"]
	res = fit.rank_all(pr, top=s["max"], joint=False)
	places = [(tuple(h["cell"]), h["m"], h.get("d1"), h.get("margin"), h.get("confidence"), [c["id"] for c in h["candidates"]])
			  for h in res.get("holes", []) if (rg.get("zona") is None or pr.profile.zone_of(*h["cell"]) == rg["zona"])
			  and (rg.get("m") is None or h["m"] == rg["m"]) and h.get("candidates")]
	s["lugares"], avisos = _freeze_places(pr, places, s["max"])
	s["ativo"] = bool(ativar)
	s["congelado"] = time.strftime("%Y-%m-%dT%H:%M:%S")
	_put(pr, s)
	return {"conjunto": s, "avisos": avisos}


# ------------------------------------------------------------------ estado
def respostas(events: list, sid: str) -> dict:
	"""``{(cell, piece): {resposta: encaixa|nao, nenhuma, t, i}}`` das respostas em vigor do conjunto ``sid`` (a última
	ganha; as desfeitas não contam)."""
	gone = undone_decisions(events)
	out = {}
	for i, ev in enumerate(events):
		a = ev.get("action")
		if a not in ("hole_confirmed", "hole_rejected") or ev.get("origin") != ORIGIN or ev.get("conjunto") != sid:
			continue
		if i in gone:
			continue
		out[(tuple(ev["cell"]), ev["piece"])] = {"resposta": "encaixa" if a == "hole_confirmed" else "nao",
												  "nenhuma": bool(ev.get("nenhuma")), "t": ev.get("t"), "i": i}
	return out


def onde_encontrar(pr, pid: str) -> dict:
	"""Onde está a peça, em palavras de mesa: ``{saco, n, texto, grupo}`` (``grupo``: a chave do «Ir buscar»)."""
	p = pr.pieces.get(pid)
	if p is None:
		return {"saco": None, "n": None, "texto": "peça desconhecida", "grupo": "?"}
	if p.lote is not None:
		return {"saco": p.lote, "n": p.n_no_lote, "texto": f"Saco {p.lote} · nº {p.n_no_lote}", "grupo": f"saco:{p.lote}"}
	sc = pr.model.scans.get(p.scan_id) or {}
	base = os.path.splitext(os.path.basename(sc.get("file") or p.scan_id))[0]
	nome = base.replace("_300dpi", "").replace("_600dpi", "").replace("_", " ")
	return {"saco": None, "n": p.n_no_lote, "texto": f"Folha do legado «{nome}» · nº {p.n_no_lote}", "grupo": f"folha:{nome}"}


def _indisponivel(pr, pid: str, cell: tuple) -> Optional[str]:
	p = pr.pieces.get(pid)
	if p is None:
		return MOTIVOS["desconhecida"]
	if p.same_as:
		return MOTIVOS["same_as"]
	if p.estado in LOOSE_STATES:
		return None
	if p.estado == "colocada" and p.celula is not None and tuple(p.celula) == tuple(cell):
		return None                                            # posta aqui (pelo «Encaixa» deste teste)
	if p.estado == "posicao_conhecida" and p.celula is not None and tuple(p.celula) == tuple(cell):
		return None
	return MOTIVOS.get(p.estado, MOTIVOS["desconhecida"])


def estado(pr, s: dict, events: Optional[list] = None) -> dict:
	"""O estado de um conjunto: por lugar as candidatas (resposta em vigor, disponibilidade), se está resolvido e
	como (``encaixa`` / ``nenhuma`` / ``ocupado``), o contador e o «Ir buscar» por saco (só as candidatas visíveis
	(as ``mostrar`` primeiras), disponíveis e sem resposta dos lugares abertos). ``testados`` conta só os lugares com
	resposta (``encaixa`` / ``nenhuma``); ``ocupado`` e ``sem_candidatas`` saem da lista sem contar."""
	events = pr.events() if events is None else events
	ans = respostas(events, s["id"])
	lugares = []
	busca = collections.OrderedDict()
	for L in s.get("lugares", []):
		cell = tuple(L["cell"])
		cands = []
		for c in L["candidatas"]:
			a = ans.get((cell, c["piece"]))
			ind = _indisponivel(pr, c["piece"], cell)
			if a and a["resposta"] == "encaixa":
				ind = None
			cands.append({**c, **onde_encontrar(pr, c["piece"]), "resposta": a["resposta"] if a else None,
						  "nenhuma": bool(a and a["nenhuma"]), "indisponivel": ind})
		b = pr.board[cell]
		hit = next((c for c in cands if c["resposta"] == "encaixa"), None)
		disp = [c for c in cands if not c["indisponivel"]]
		if hit is not None:
			res = "encaixa"
		elif b["estado"] == "colocada":
			res = "ocupado"
		elif any(c["nenhuma"] for c in cands) or (disp and all(c["resposta"] == "nao" for c in disp)):
			res = "nenhuma"
		elif not disp:
			res = "sem_candidatas"
		else:
			res = None
		lugares.append({**{k: L.get(k) for k in ("cell", "m", "d1", "margem", "confianca", "zona", "vizinhas")},
						"candidatas": cands, "resolvido": res})
		if res is None:
			for c in cands[:s.get("mostrar", MOSTRAR)]:
				if c["indisponivel"] or c["resposta"]:
					continue
				g = busca.setdefault(c["grupo"], {"grupo": c["grupo"], "saco": c["saco"], "texto": c["texto"].split(" · ")[0],
												  "pecas": []})
				if not any(x["piece"] == c["piece"] for x in g["pecas"]):
					g["pecas"].append({"piece": c["piece"], "n": c["n"]})
	grupos = sorted(busca.values(), key=lambda g: (g["saco"] is None, g["saco"] if g["saco"] is not None else 0, g["grupo"]))
	for g in grupos:
		g["pecas"].sort(key=lambda x: (x["n"] is None, x["n"] or 0))
	feitos = sum(1 for L in lugares if L["resolvido"] in ("encaixa", "nenhuma"))   # com resposta do Tiago
	return {"id": s["id"], "nome": s.get("nome"), "ativo": bool(s.get("ativo")), "mostrar": s.get("mostrar", MOSTRAR),
			"max": s.get("max", MOSTRAR), "lugares": lugares, "testados": feitos, "total": len(lugares),
			"ir_buscar": grupos}


# ------------------------------------------------------------------ relatório
def _wilson(k: int, n: int, z: float = 1.96):
	if n == 0:
		return None, None
	p = k / n
	d = 1 + z * z / n
	c = p + z * z / (2 * n)
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
	return round((c - h) / d, 3), round((c + h) / d, 3)


def _fonte_lugar(L: dict) -> str:
	fs = sorted({v.get("fonte") or "?" for v in L.get("vizinhas") or []})
	nome = {"log": "lote", "legado_scan": "legado"}
	return "+".join(nome.get(f, f) for f in fs) or "?"


def relatorio(pr, sid: Optional[str] = None, calib_t_abs: Optional[float] = None, margin_min: float = 1.5) -> dict:
	"""A partir do log: por conjunto e no total, acertos por posição, «nenhuma», pi (cru e corrigido pelo ``p_topk``
	do conjunto) e precisão (da 1.ª e da regra (b): 1 vizinha, margem >= ``margin_min``, d1 <= ``t_abs``), por zona e
	por fonte das vizinhas. Só lugares respondidos (``encaixa`` / ``nenhuma``); ``ocupado`` não conta."""
	if calib_t_abs is None:
		from src.encaixe import fit
		cal = fit.calibration(pr)
		calib_t_abs, margin_min = cal.t_abs, cal.margin_min
	events = pr.events()
	out = {"conjuntos": [], "t_abs": calib_t_abs, "margin_min": margin_min}
	todos = []
	for s in load_sets(pr):
		if sid is not None and s["id"] != sid:
			continue
		st = estado(pr, s, events)
		rows = []
		for L in st["lugares"]:
			if L["resolvido"] not in ("encaixa", "nenhuma"):
				continue
			hit = next((c for c in L["candidatas"] if c["resposta"] == "encaixa"), None)
			b = (L.get("m") == 1 and L.get("margem") is not None and L["margem"] >= margin_min
				 and L.get("d1") is not None and (calib_t_abs is None or L["d1"] <= calib_t_abs))
			rows.append({"conjunto": s["id"], "cell": L["cell"], "zona": L.get("zona"), "fonte": _fonte_lugar(L),
						 "rank": hit["rank"] if hit else None, "regra_b": b, "p_topk": s.get("p_topk"),
						 "nao": sum(1 for c in L["candidatas"] if c["resposta"] == "nao")})
		todos.extend(rows)
		out["conjuntos"].append({"id": s["id"], "nome": s.get("nome"), "testados": st["testados"], "total": st["total"],
								 **_agg(rows)})
	out["total"] = _agg(todos)
	for key in ("zona", "fonte"):
		g = collections.defaultdict(list)
		for r in todos:
			g[r[key]].append(r)
		out[f"por_{key}"] = {k: _agg(v) for k, v in sorted(g.items(), key=lambda kv: str(kv[0]))}
	return out


def _agg(rows: list) -> dict:
	n = len(rows)
	pos = collections.Counter(r["rank"] for r in rows if r["rank"] is not None)
	hits = sum(pos.values())
	nenhuma = n - hits
	pk = [r["p_topk"] for r in rows if r["p_topk"]]
	ptk = (sum(pk) / len(pk)) if pk and len(pk) == n else None
	pi = hits / n if n else None
	b = [r for r in rows if r["regra_b"]]
	return {"respondidos": n, "posicoes": {"1": pos.get(1, 0), "2": pos.get(2, 0), "3": pos.get(3, 0),
										   "4-10": sum(v for k, v in pos.items() if k and k >= 4)},
			"nenhuma": nenhuma, "pi_cru": None if pi is None else round(pi, 3), "pi_cru_ic": _wilson(hits, n),
			"pi_corrigido": None if (pi is None or ptk is None) else round(min(1.0, pi / ptk), 3),
			"precisao_1a": None if not n else round(pos.get(1, 0) / n, 3), "precisao_1a_ic": _wilson(pos.get(1, 0), n),
			"regra_b": {"n": len(b), "certas_1a": sum(1 for r in b if r["rank"] == 1),
						"ic": _wilson(sum(1 for r in b if r["rank"] == 1), len(b))}}


def format_relatorio(r: dict) -> str:
	def linha(nome, a):
		if not a["respondidos"]:
			return f"{nome}: sem respostas"
		p = a["posicoes"]
		ic = a["pi_cru_ic"]
		s = (f"{nome}: {a['respondidos']} respondidos; encaixou a 1.ª {p['1']}, 2.ª {p['2']}, 3.ª {p['3']}, 4.ª–10.ª {p['4-10']}; "
			 f"nenhuma {a['nenhuma']}; pi cru {a['pi_cru']} [{ic[0]}; {ic[1]}]")
		if a["pi_corrigido"] is not None:
			s += f", corrigido {a['pi_corrigido']}"
		s += f"; precisão da 1.ª {a['precisao_1a']}"
		if a["regra_b"]["n"]:
			s += f"; regra (b) {a['regra_b']['certas_1a']}/{a['regra_b']['n']}"
		return s
	out = []
	for c in r["conjuntos"]:
		out.append(linha(f"{c['id']} ({c['testados']} de {c['total']} testados)", c))
	out.append(linha("total", r["total"]))
	for key in ("por_zona", "por_fonte"):
		for k, a in r[key].items():
			out.append(linha(f"  {key[4:]} {k}", a))
	return "\n".join(out)


# ------------------------------------------------------------------ CLI
def main(argv=None) -> int:
	from src.projeto.state import Project
	ap = argparse.ArgumentParser(prog="python -m src.interface.testes", description="«Testar encaixes»: conjuntos e relatório")
	ap.add_argument("--project", required=True, help="pasta do projeto (ex.: projects/<id>)")
	g = ap.add_mutually_exclusive_group(required=True)
	g.add_argument("--congelar", metavar="ID")
	g.add_argument("--regra", metavar="ID", help="define um conjunto por regra (inativo, sem lugares)")
	g.add_argument("--relatorio", action="store_true")
	g.add_argument("--listar", action="store_true")
	ap.add_argument("--de", help="dados.json da página (com --congelar)")
	ap.add_argument("--nome", default="")
	ap.add_argument("--max", type=int, default=MOSTRAR)
	ap.add_argument("--p-topk", type=float, default=None)
	ap.add_argument("--zona", default=None)
	ap.add_argument("--m", type=int, default=None)
	ap.add_argument("--conjunto", default=None)
	a = ap.parse_args(argv)
	pr = Project.open(a.project)
	if a.congelar:
		if not a.de:
			print("erro: --congelar precisa de --de dados.json")
			return 1
		try:
			r = congelar(pr, a.congelar, a.de, nome=a.nome or a.congelar, max_c=a.max, p_topk=a.p_topk)
		except ValueError as e:
			print(f"erro: {e}")
			return 1
		s = r["conjunto"]
		print(f"{s['id']}: {len(s['lugares'])} lugares, até {s['max']} candidatas, ativo {s['ativo']}")
		for w in r["avisos"]:
			print(f"AVISO: {w}")
		return 0
	if a.regra:
		try:
			s = definir_regra(pr, a.regra, nome=a.nome or a.regra, zona=a.zona, m=a.m, max_c=a.max)
		except ValueError as e:
			print(f"erro: {e}")
			return 1
		print(f"{s['id']}: regra {s['regra']}, inativo, sem lugares")
		return 0
	if a.listar:
		for s in load_sets(pr):
			st = estado(pr, s)
			print(f"{s['id']} [{'ativo' if s.get('ativo') else 'inativo'}] {s.get('nome')}: {st['testados']} de {st['total']} testados")
		return 0
	print(format_relatorio(relatorio(pr, a.conjunto)))
	return 0


if __name__ == "__main__":
	sys.exit(main())
