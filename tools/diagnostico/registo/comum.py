"""Ronda 2026-12-03 «o que o registo de ontem ensina»: leitura comum do log, do registo de previsões e das pausas.

Só leitura. Tudo o que corre o ranking corre numa CÓPIA de ``projects/<id>`` (``tools/diagnostico/gui/guarda.py``); este
módulo nunca escreve no projeto. Fontes: ``log.jsonl`` (a verdade), ``previsoes.jsonl`` (o que o ranking previa em cada
estado publicado, ``src/encaixe/previsoes.py``), as pausas por regra refeitas com ``src.encaixe.fit.rule_counter`` sobre o prefixo do log.

Convenções:
* «período» = desde o 1.º evento depois do arranque do servidor de 2026-12-02 21:58:24 (o log não tem eventos entre
  13:08:15 e 22:02:03) até ao fim do log;
* «m» de um lugar vazio = vizinhas ortogonais com estado ``colocada`` (como ``fit.hole_queries``);
* «cartão possível» de um estado = o buraco tem ``regra`` (``sugestao`` do ranking: zona, cadeia e faixas ligadas já
  aplicadas), a afetação conjunta dá-lhe a 1.ª candidata e a regra não está em pausa nesse prefixo do log. O Montar mostra
  esses cartões por ordem de saco; não se sabe qual estava no ecrã (o servidor não o grava).
"""
import bisect
import collections
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from src.encaixe import fit as F  # noqa: E402
from src.encaixe import previsoes as PV  # noqa: E402
from src.projeto.state import Model, apply, undone_decisions, rotation_failures  # noqa: E402

__all__ = ["ROOT", "PERIODO_T0", "load_log", "ts", "replay", "pause_timeline", "paused_at", "states", "state_at",
		   "zone", "region", "fmt_min", "dist", "write_json"]

PERIODO_T0 = "2026-12-02T21:58:24"
DIRS4 = ((-1, 0), (1, 0), (0, -1), (0, 1))


def load_log(project_dir: str) -> list:
	with open(os.path.join(project_dir, "log.jsonl"), encoding="utf-8") as f:
		return [json.loads(x) for x in f if x.strip()]


def ts(t) -> float:
	return dt.datetime.fromisoformat(str(t)[:19]).timestamp()


def zone(profile, cell):
	try:
		return profile.zone_of(int(cell[0]), int(cell[1]))
	except (ValueError, TypeError):
		return None


def region(profile, cell) -> str:
	"""Zona do perfil; as filas 15–17 da montanha contam à parte («entre picos»: há lá céu, ronda 2026-12-02)."""
	z = zone(profile, cell)
	if z == "montanha" and 15 <= int(cell[0]) <= 17:
		return "montanha 15–17"
	return z or "?"


def replay(events: list, profile):
	"""Uma passagem pelo log: ``{'m_hist': {cell: [(i, m)]}`` (nº de vizinhas colocadas de cada lugar vazio depois do
	evento i, só quando muda), ``'fills': [{i, cell, piece, origem, regra, desfeito}]``, ``'empties': {cell: [i]}``
	(lugar que deixou de estar colocado), ``'model'``: o modelo no fim}. ``regra`` = a do ``hole_confirmed`` que precede
	o ``placed`` (origem buraco); ``grupo`` = membro de um ``section_anchored``."""
	m = Model(profile)
	R, C = profile.rows, profile.cols
	occ = set()
	m_now = {}
	m_hist = collections.defaultdict(list)
	fills, empties = [], collections.defaultdict(list)
	last_conf = {}
	open_fill = {}
	for i, ev in enumerate(events):
		a = ev.get("action")
		if a == "hole_confirmed":
			last_conf[ev.get("piece")] = ev.get("regra") or ("alta" if ev.get("confianca") == "alta" else None)
		apply(m, ev)
		if a in PV.INFO_ACTIONS:
			continue
		cur = {}
		for li, row in enumerate(m.board.cells):
			for ci, c in enumerate(row):
				if c.get("estado") == "colocada" and c.get("peca_id"):
					cur[(li + 1, ci + 1)] = c["peca_id"]
		new_occ = set(cur)
		if new_occ == occ and all(open_fill.get(c, (None,))[0] == p for c, p in cur.items()):
			continue
		for cell, pid in cur.items():
			if open_fill.get(cell, (None,))[0] != pid:
				if a == "placed":
					org = ev.get("origin") or "?"
					rg = last_conf.pop(pid, None) if org == "buraco" else None
				elif a == "section_anchored":
					org, rg = "grupo", (ev.get("anchor") or {}).get("regra")
					org = "grupo_cartao" if (ev.get("anchor") or {}).get("origem") == "grupo" else "grupo_mao"
				else:
					org, rg = a, None
				open_fill[cell] = (pid, len(fills))
				fills.append({"i": i, "t": ev.get("t"), "cell": cell, "piece": pid, "origem": org, "regra": rg,
							  "desfeito": False})
		for cell in list(open_fill):
			if cell not in cur:
				pid, k = open_fill.pop(cell)
				empties[cell].append(i)
				if ev.get("desfaz") and a in ("unplaced", "section_unanchored"):
					fills[k]["desfeito"] = True
		touched = (occ ^ new_occ)
		cells = set()
		for (l, c) in touched:
			cells.add((l, c))
			for dl, dc in DIRS4:
				cells.add((l + dl, c + dc))
		for (l, c) in cells:
			if not (1 <= l <= R and 1 <= c <= C):
				continue
			if (l, c) in new_occ:
				mm = None
			else:
				mm = sum(1 for dl, dc in DIRS4 if (l + dl, c + dc) in new_occ)
			if m_now.get((l, c), "x") != mm:
				m_now[(l, c)] = mm
				m_hist[(l, c)].append((i, mm))
		occ = new_occ
	return {"m_hist": m_hist, "fills": fills, "empties": empties, "model": m}


def pause_timeline(events: list, rules=None) -> dict:
	"""``{rule: [(i, em_pausa)]}``: o estado de pausa de cada regra depois de cada evento que o pode mudar (decisões de
	buraco, ``holes_alta_resumed``, desfazer, ``piece_rotated``), por ``fit.rule_counter`` sobre o prefixo."""
	rules = rules or F.SUGGESTION_RULES
	cuts = [i for i, e in enumerate(events) if e.get("action") in (
		"hole_confirmed", "hole_rejected", "holes_alta_resumed", "rejection_undone", "unplaced", "piece_rotated")]
	out = {r: [(-1, False)] for r in rules}
	for i in cuts:
		pre = events[:i + 1]
		for r in rules:
			p = F.rule_counter(None, r, events=pre)["em_pausa"]
			if out[r][-1][1] != p:
				out[r].append((i, p))
	return out


def paused_at(pt: dict, rule: str, n: int) -> bool:
	"""A regra está em pausa no estado com ``n`` eventos de log (prefixo events[:n])."""
	seq = pt.get(rule)
	if not seq:
		return False
	idx = [i for i, _p in seq]
	k = bisect.bisect_right(idx, n - 1) - 1
	return seq[k][1] if k >= 0 else False


def states(project_dir: str) -> list:
	"""Os estados do registo de previsões, por ordem: ``[{'log_n', 't', 'buracos': {cell: rec}, 'pool': set}]``
	(cópias). Estados repetidos com o mesmo ``log_n``: fica o último."""
	out = {}
	for s in PV.read_states(os.path.join(project_dir, PV.PREV_FILE)):
		out[s["log_n"]] = {"log_n": s["log_n"], "t": s["t"], "buracos": dict(s["buracos"]), "pool": set(s["pool"])}
	return [out[k] for k in sorted(out)]


def state_at(sts: list, n: int):
	"""O último estado com ``log_n <= n`` (ou None)."""
	keys = [s["log_n"] for s in sts]
	k = bisect.bisect_right(keys, n) - 1
	return sts[k] if k >= 0 else None


def fmt_min(sec) -> str:
	return "—" if sec is None else f"{sec / 60:.1f}"


def dist(xs) -> dict:
	xs = sorted(x for x in xs if x is not None)
	if not xs:
		return {"n": 0}
	import math

	def q(p):
		k = max(0, min(len(xs) - 1, int(math.ceil(p * len(xs))) - 1))
		return xs[k]
	return {"n": len(xs), "mediana": q(0.5), "p90": q(0.9), "max": xs[-1]}


def write_json(path: str, obj) -> None:
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as f:
		json.dump(obj, f, ensure_ascii=False, indent=1, default=str)
