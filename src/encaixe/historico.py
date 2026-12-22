"""Histórico das sugestões e «porque é que esta peça só apareceu agora?» (pedido do Tiago, 2026-12-21).

Caso que o motivou: peças digitalizadas há dias (saco 11, sacos 1 e 5) só apareceram como sugestão depois de outro saco
entrar. Os dados disseram duas causas (``docs/diagnostico/sugestoes/TARDIAS.md``): (1) uma gémea sem peça montada ao lado
fica «guardar à parte» até o lugar vizinho ganhar uma peça; (2) uma gémea com uma só candidata era escondida até um saco
novo trazer uma rival pior (regra de 2026-11-01, mudada em :data:`src.encaixe.twin.LONE_PROPOSED`). Para o próximo caso se
explicar sozinho:

* :func:`registar_lista` / :func:`registar_grupos` gravam em ``projects/<id>/historico_sugestoes.jsonl`` (só acrescentar,
  fora do log e do git) o que a lista de sugestões mostra e o que esconde, e os grupos entre soltas (também os pequenos,
  com menos de :data:`src.encaixe.soltas.MIN_PECAS` peças, que não se mostram), só quando mudou desde a última linha do mesmo
  tipo. Nunca é lido pelas sugestões;
* :func:`porque` junta o log (``piece_added``, ``fetch_listed``, colocações), este histórico e o registo de previsões
  dos buracos (``previsoes.jsonl``) numa linha do tempo de uma peça, com a causa provável de cada mudança;
* ``python -m src.encaixe.historico --project projects/<id> P1993 [P2001 …] [--grupo G0129]``.

Puro onde pode (:func:`porque` sobre listas); a escrita é tolerante (um erro nunca estraga a consulta)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from typing import Optional

__all__ = ["HIST_FILE", "hist_path", "registar_lista", "registar_grupos", "ler", "porque", "formatar", "main"]

HIST_FILE = "historico_sugestoes.jsonl"
_LOCK = threading.Lock()
_ULTIMA: dict = {}             # {(caminho, tipo): assinatura da última linha}

DIRS4 = ((-1, 0), (0, 1), (1, 0), (0, -1))


def hist_path(project) -> str:
	return project.p(HIST_FILE)


def _cell(c):
	return [int(c[0]), int(c[1])] if c else None


def _sig(rec: dict) -> str:
	return json.dumps({k: v for k, v in rec.items() if k not in ("t", "log_n")}, sort_keys=True, ensure_ascii=False)


def _ultima_assinatura(fp: str, tipo: str) -> Optional[str]:
	"""A assinatura da última linha do ``tipo`` no ficheiro (lido uma vez por processo)."""
	k = (os.path.abspath(fp), tipo)
	if k in _ULTIMA:
		return _ULTIMA[k]
	last = None
	for d in ler(fp):
		if d.get("tipo") == tipo:
			last = d
	_ULTIMA[k] = _sig(last) if last else None
	return _ULTIMA[k]


def _append(project, rec: dict) -> bool:
	fp = hist_path(project)
	try:
		with _LOCK:
			s = _sig(rec)
			if _ultima_assinatura(fp, rec["tipo"]) == s:
				return False
			with open(fp, "a", encoding="utf-8") as f:
				f.write(json.dumps(rec, ensure_ascii=False) + "\n")
			_ULTIMA[(os.path.abspath(fp), rec["tipo"])] = s
			return True
	except OSError:
		return False


def _log_n(project) -> Optional[int]:
	try:
		return len(project.events())
	except Exception:  # noqa: BLE001
		return None


def registar_lista(project, entries: list, suprimidas: list, *, completa: bool) -> bool:
	"""Uma linha ``tipo: lista`` com as sugestões de lugar (peça, célula, origem, decisão, ``ao_lado`` = há peça montada
	ao lado, o que faz o cartão normal em vez de «guardar à parte») e as escondidas (peça, célula, motivo: candidata
	única ou a imagem contradiz). Só se mudou. Devolve True se escreveu."""
	from src.encaixe.query import fetch_group
	cart = []
	for e in entries:
		if not e.get("piece") or not e.get("cell"):
			continue
		try:
			g = fetch_group(project, e)
		except Exception:  # noqa: BLE001
			g = None
		cart.append([e["piece"], _cell(e["cell"]), e.get("origin"), e.get("decision"), g == "coloca_agora",
					 len(e.get("cand_ids") or []) or None])
	esc = []
	for s in suprimidas or []:
		if s.get("piece"):
			esc.append([s["piece"], _cell(s.get("cell")), s.get("motivo") or "candidata_unica", s.get("query")])
	cart.sort(key=lambda x: (x[0], x[1] or []))
	esc.sort(key=lambda x: (x[0], x[1] or []))
	rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "log_n": _log_n(project), "tipo": "lista", "completa": bool(completa),
		   "cartoes": cart, "escondidas": esc}
	return _append(project, rec)


def registar_grupos(project, r: dict) -> bool:
	"""Uma linha ``tipo: grupos`` com os grupos entre soltas de :func:`src.encaixe.soltas.propostas` (os mostrados e os pequenos,
	que não se mostram) e as ligações (peças, custo, margem, ``lugar`` = vem das sugestões de lugar). Só se mudou."""
	props = [[p["id"], sorted(x["peca"] for x in p.get("pecas") or []), p.get("pelo_lugar", 0)] for p in r.get("propostas") or []]
	peq = [sorted(g) for g in r.get("pequenos") or []]
	rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "log_n": _log_n(project), "tipo": "grupos",
		   "propostas": sorted(props), "pequenos": sorted(peq), "n_ligacoes": r.get("n_ligacoes"),
		   "n_ligacoes_lugar": r.get("n_ligacoes_lugar")}
	return _append(project, rec)


def ler(fp: str):
	"""As linhas do histórico (tolerante: uma linha partida salta-se)."""
	if not os.path.exists(fp):
		return
	with open(fp, encoding="utf-8") as f:
		for ln in f:
			ln = ln.strip()
			if not ln:
				continue
			try:
				yield json.loads(ln)
			except ValueError:
				continue


# ================================================================ «porque agora?»
def _pid(e):
	p = e.get("piece")
	return p.get("id") if isinstance(p, dict) else p


def _placements(e) -> list:
	a = e.get("action")
	if a == "placed" and e.get("cell") is not None:
		return [(_pid(e), tuple(e["cell"]))]
	if a == "section_anchored":
		return [(pl.get("piece"), tuple(pl["cell"])) for pl in e.get("placements") or [] if pl.get("cell")]
	return []


def _hhmm(t):
	return (t or "?").replace("T", " ")[:16]


def porque(events: list, pid: str, *, hist: Optional[list] = None, prev_states=None) -> dict:
	"""A linha do tempo de ``pid`` (puro): ``{'peca', 'lote', 'entrou', 'linhas': [(t, texto)]}``.

	* do log: quando entrou (saco), cada mudança do que a lista de sugestões (``fetch_listed``) diz dela (lugar, origem,
	  decisão, ``encaixe``: ``nao_testado`` = sem peça montada ao lado, ou seja «guardar à parte»); numa passagem de
	  «sem peça ao lado» para testada, a colocação no lugar vizinho que a causou; numa primeira aparição, o que entrou
	  antes (sacos novos) e se estava escondida no histórico; as colocações e recusas da própria peça;
	* do histórico (:data:`HIST_FILE`, quando existe): escondida por candidata única / imagem, e os grupos entre soltas
	  (pequenos e mostrados) onde entrou, com a peça que fez o grupo chegar ao mínimo;
	* das previsões dos buracos (``prev_states`` de :func:`src.encaixe.previsoes.read_states`): o primeiro estado em que é a 1.ª
	  de um buraco com regra, e o que mudou nesse buraco face ao estado anterior."""
	lot, entrou = None, None
	added_lots = []                # (i, t, lote) of piece_added of other pieces, one per bag and minute
	placed_at = {}                 # cell -> [(i, t, piece)]
	out = []
	last = None
	seen_bag = set()
	for i, e in enumerate(events):
		a = e.get("action")
		if a == "piece_added":
			p = e.get("piece") or {}
			if isinstance(p, dict) and p.get("id") == pid:
				lot, entrou = p.get("lote"), e.get("t")
				out.append((e.get("t"), i, f"entrou no programa (saco {lot}, nº {p.get('n_no_lote')})"))
			elif isinstance(p, dict):
				k = (p.get("lote"), (e.get("t") or "")[:16])
				if k not in seen_bag:
					seen_bag.add(k)
					added_lots.append((i, e.get("t"), p.get("lote")))
			continue
		for q, c in _placements(e):
			placed_at.setdefault(c, []).append((i, e.get("t"), q))
			if q == pid:
				out.append((e.get("t"), i, f"colocada em {c} ({e.get('origin') or a})"))
		if a in ("hole_rejected", "twin_rejected") and _pid(e) == pid:
			out.append((e.get("t"), i, f"recusada em {tuple(e['cell']) if e.get('cell') else '?'} ({a})"))
		elif a in ("position_known",) and _pid(e) == pid:
			out.append((e.get("t"), i, f"posição guardada à parte em {tuple(e['cell']) if e.get('cell') else '?'}"))
		elif a == "section_registered" and pid in ((e.get("section") or {}).get("cells_local") or {}):
			s = e["section"]
			out.append((e.get("t"), i, f"entrou no grupo {s.get('id')} ({len(s.get('cells_local') or {})} peças"
									  + (f", proposta {s['proposta']}" if s.get("proposta") else "") + ")"))
		if a != "fetch_listed":
			continue
		mine = [x for x in e.get("entries") or [] if x.get("piece") == pid]
		key = tuple(sorted((tuple(x.get("cell") or ()), x.get("origin"), x.get("decision"), x.get("encaixe") == "nao_testado")
						   for x in mine))
		if key == last:
			continue
		if not mine:
			if last:
				out.append((e.get("t"), i, "saiu da lista de sugestões"))
			last = key
			continue
		for x in mine:
			c = tuple(x.get("cell") or ())
			sem_lado = x.get("encaixe") == "nao_testado"
			txt = (f"sugerida para {c} ({x.get('origin')}, {x.get('decision')}"
				   + (f", par {x['pair']}" if x.get("pair") else "") + "): "
				   + ("sem peça montada ao lado = cartão «guardar à parte», no fim da fila (escondido com «Só onde já há peças ao lado»)"
					  if sem_lado else "com peça montada ao lado = cartão normal"))
			before = {k for k in (last or ())}
			was_here_sem = any(k[0] == c and k[3] for k in before)
			if was_here_sem and not sem_lado:
				# which neighbour got a piece since the previous listing?
				nb = []
				for dl, dc in DIRS4:
					for j, t, q in placed_at.get((c[0] + dl, c[1] + dc), []):
						nb.append((j, t, q, (c[0] + dl, c[1] + dc)))
				nb.sort()
				if nb:
					j, t, q, cc = nb[-1]
					txt += f". Causa: o lugar ao lado {cc} recebeu {q} às {_hhmm(t)}"
			elif not any(k[0] == c for k in before):
				prev_add = [(t, L) for (j, t, L) in added_lots if j < i and (entrou is None or t > entrou)]
				if prev_add:
					bags = sorted({L for _t, L in prev_add[-6:]}, key=lambda v: (v is None, v))
					txt += f". Primeira vez neste lugar; antes disto entraram peças dos sacos {bags} (última às {_hhmm(prev_add[-1][0])})"
			out.append((e.get("t"), i, txt))
		last = key
	# --- histórico: escondidas e grupos
	if hist:
		was_hidden, in_small, in_shown = None, None, None
		for d in hist:
			if d.get("tipo") == "lista":
				h = [x for x in d.get("escondidas") or [] if x[0] == pid]
				hk = tuple((tuple(x[1] or ()), x[2]) for x in h)
				if hk != was_hidden:
					if h:
						out.append((d.get("t"), d.get("log_n") or 0, "escondida da lista: " + "; ".join(
							f"{tuple(x[1] or ())} {'(candidata única: só ela passa a forma)' if x[2] == 'candidata_unica' else '(' + str(x[2]) + ')'}"
							for x in h)))
					elif was_hidden:
						out.append((d.get("t"), d.get("log_n") or 0, "deixou de estar escondida"))
					was_hidden = hk
			elif d.get("tipo") == "grupos":
				sm = next((g for g in d.get("pequenos") or [] if pid in g), None)
				sh = next((p for p in d.get("propostas") or [] if pid in p[1]), None)
				if sm != in_small and sm:
					out.append((d.get("t"), d.get("log_n") or 0, f"num grupo pequeno de {len(sm)} (não mostrado, mínimo 4): {sm}"))
				if (sh[0] if sh else None) != (in_shown[0] if in_shown else None) and sh:
					novas = sorted(set(sh[1]) - set(in_small or sm or []))
					out.append((d.get("t"), d.get("log_n") or 0, f"grupo mostrado {sh[0]} com {len(sh[1])} peças {sh[1]}"
											 + (f"; entraram {novas}" if novas and (in_small or sm) else "")))
				in_small, in_shown = sm, sh
	# --- previsões dos buracos
	if prev_states is not None:
		prev = None
		for st in prev_states:
			hit = [(c, r) for c, r in st["buracos"].items() if r.get("regra") and (r.get("top") or [{}])[0].get("id") == pid]
			if hit and prev is not None:
				c, r = hit[0]
				p0 = prev["buracos"].get(c)
				why = []
				if p0 is None:
					why.append("o lugar passou a ter peça montada ao lado")
				else:
					if p0.get("m") != r.get("m"):
						why.append(f"vizinhas montadas {p0.get('m')} → {r.get('m')}")
					t0 = [x.get("id") for x in p0.get("top") or []]
					if t0 and t0[0] != pid:
						why.append(f"antes a 1.ª era {t0[0]}" + (" (saiu das soltas)" if t0[0] not in st["pool"] else ""))
					if p0.get("cadeia") and not r.get("cadeia"):
						why.append("deixou de ser cadeia sem fecho")
					if p0.get("atrib") not in (None, pid) and r.get("atrib") == pid:
						why.append(f"antes a peça ia para outro lugar ({p0.get('atrib')})")
					if p0.get("margem") != r.get("margem"):
						rival = t0[1] if len(t0) > 1 else None
						why.append(f"margem {p0.get('margem')} → {r.get('margem')}"
								   + (f"; a 2.ª era {rival}" + (" e saiu das soltas" if rival not in st["pool"] else "") if rival else ""))
					if not p0.get("regra") and not why:
						why.append("sem mudança visível no buraco (pausa do lugar, ou ordem da fila)")
				out.append((st.get("t"), st.get("log_n") or 0, f"1.ª do buraco {c} ({r.get('regra')}, custo {r.get('d1')}, margem "
										   f"{r.get('margem')}): " + "; ".join(why)))
				break
			prev = st
	out.sort(key=lambda x: ((x[0] or ""), x[1]))
	return {"peca": pid, "lote": lot, "entrou": entrou, "linhas": [(t, txt) for t, _i, txt in out]}


def formatar(r: dict) -> str:
	head = f"{r['peca']} (saco {r['lote']}, entrou {_hhmm(r['entrou'])})"
	return "\n".join([head] + [f"  {_hhmm(t)}  {txt}" for t, txt in r["linhas"]])


def main(argv=None) -> int:
	ap = argparse.ArgumentParser(description="Porque é que uma peça só apareceu como sugestão agora? (linha do tempo)")
	ap.add_argument("pecas", nargs="*", help="ids P####")
	ap.add_argument("--project", required=True, help="pasta do projeto (projects/<id>)")
	ap.add_argument("--grupo", help="todas as peças de um grupo (G####)")
	ap.add_argument("--sem-previsoes", action="store_true", help="não ler previsoes.jsonl (mais rápido)")
	a = ap.parse_args(argv)
	from src.projeto.state import read_jsonl_cached
	log = os.path.join(a.project, "log.jsonl")
	events = read_jsonl_cached(log)
	pecas = list(a.pecas)
	if a.grupo:
		for e in events:
			s = e.get("section") or {}
			if e.get("action") == "section_registered" and s.get("id") == a.grupo:
				pecas += [p for p in s.get("cells_local") or {} if p not in pecas]
	if not pecas:
		ap.error("indica peças ou --grupo")
	hist = list(ler(os.path.join(a.project, HIST_FILE)))
	states = None
	if not a.sem_previsoes:
		fp = os.path.join(a.project, "previsoes.jsonl")
		if os.path.exists(fp):
			from src.encaixe import previsoes as PV
			states = [dict(st, buracos=dict(st["buracos"]), pool=set(st["pool"])) for st in PV.read_states(fp)]
	for p in pecas:
		print(formatar(porque(events, p, hist=hist, prev_states=states)))
		print()
	if not hist:
		print("(sem histórico_sugestoes.jsonl: só o que o log guarda; o histórico começa a ser escrito pelo servidor)")
	return 0


if __name__ == "__main__":
	sys.exit(main())
