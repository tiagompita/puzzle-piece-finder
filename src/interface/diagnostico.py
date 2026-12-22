"""Diagnóstico da GUI nova (F5 parte 2, 2026-11-30): leituras puras sobre o log para o ecrã «Diagnóstico».

* :func:`rejeicoes` — as rejeições em vigor (``model.rejections``: «a peça X não vai no lugar Y») com a data, a meta
  e o motivo do «Porquê?», a partir do log (o modelo só guarda o triplo peça, lugar, origem);
* :func:`rejection_event` — o evento original de uma rejeição em vigor (o desfazer de «Anular» volta a gravá-lo igual);
* :func:`pares_rejeitados` — os pares de peças soltas rejeitados em vigor (F6 passo 1, 2026-11-30), com a data, o motivo
  e se o par ainda pode voltar (as duas peças soltas).

Puro: recebe os eventos do log e o modelo; não lê nem escreve ficheiros.
"""

from typing import Optional

__all__ = ["REJECT_ACTIONS", "rejeicoes", "rejection_event", "pares_rejeitados"]

REJECT_ACTIONS = ("twin_rejected", "hole_rejected")
_META = ("rank", "custo", "margem", "confianca", "m", "fit_version", "nota", "query", "conjunto")


def _cell(c) -> Optional[tuple]:
	return None if c is None else (int(c[0]), int(c[1]))


def _rejection_index(events: list, piece: str, cell, origin: Optional[str]) -> int:
	"""Index in ``events`` of the last ``twin_rejected`` / ``hole_rejected`` of ``(piece, cell, origin)``, or -1."""
	key = (piece, _cell(cell), origin)
	for k in range(len(events) - 1, -1, -1):
		ev = events[k]
		if ev.get("action") in REJECT_ACTIONS and (ev.get("piece"), _cell(ev.get("cell")), ev.get("origin")) == key:
			return k
	return -1


def rejection_event(events: list, piece: str, cell, origin: Optional[str]) -> Optional[dict]:
	"""The last ``twin_rejected`` / ``hole_rejected`` of ``(piece, cell, origin)`` in ``events``, or None."""
	k = _rejection_index(events, piece, cell, origin)
	return events[k] if k >= 0 else None


def rejeicoes(events: list, rejections, pieces: dict) -> list:
	"""The active rejections, most recent first (by position in the log, not by the time, which ties within a second):
	``[{piece, lote, n_no_lote, cell, origin, acao, t, motivo, meta}]``.

	``rejections``: the set ``(piece, cell | None, origin)`` of :class:`src.projeto.state.Model`. The date and meta come from
	the last rejection event with that triple; ``motivo`` from the last ``rejection_noted`` linked to it (same piece,
	cell and ``ref_t`` = the rejection's time; the rule of :func:`src.encaixe.fit` ``_motivos``), else None."""
	notes = {}
	for ev in events:
		if ev.get("action") == "rejection_noted" and ev.get("piece"):
			notes[(ev["piece"], _cell(ev.get("cell")), ev.get("ref_t"))] = ev.get("motivo")
	out = []
	order = []
	for pid, cell, origin in rejections:
		k = _rejection_index(events, pid, cell, origin)
		ev = events[k] if k >= 0 else {}
		p = pieces.get(pid)
		order.append(k)
		out.append({"piece": pid, "lote": getattr(p, "lote", None), "n_no_lote": getattr(p, "n_no_lote", None),
					"cell": None if cell is None else list(cell), "origin": origin, "acao": ev.get("action"),
					"t": ev.get("t"), "motivo": notes.get((pid, _cell(cell), ev.get("t"))),
					"meta": {k: ev[k] for k in _META if ev.get(k) is not None}})
	return [r for _, r in sorted(zip(order, out), key=lambda kr: (kr[0], kr[1]["piece"]), reverse=True)]


_LOOSE = ("solta", "emparelhada")       # :data:`src.projeto.state.LOOSE_STATES` (sem importar o estado: módulo puro)


def pares_rejeitados(events: list, pairs: dict, pieces: dict) -> list:
	"""The loose-piece pairs rejected and still standing (``pair.estado == "rejeitado"``), most recent first (by the
	position of their last ``pair_rejected`` in the log): ``[{pair, a: {piece, lote, n_no_lote, estado}, b: {…}, t,
	motivo, anulavel, bloqueio}]``.

	``t``: the time of the last ``pair_rejected`` of the pair; ``motivo``: the last ``rejection_noted`` with that pair and
	``ref_t`` = that time (the «Porquê?»), else None. ``anulavel``: both pieces are still loose (the rule of
	:meth:`src.projeto.state.Project.unreject_pair`); otherwise ``bloqueio`` says which one is not."""
	last = {}
	for k, ev in enumerate(events):
		if ev.get("action") == "pair_rejected" and ev.get("pair"):
			last[ev["pair"]] = k
	notes = {}
	for ev in events:
		if ev.get("action") == "rejection_noted" and ev.get("pair"):
			notes[(ev["pair"], ev.get("ref_t"))] = ev.get("motivo")

	def _p(pid):
		p = pieces.get(pid)
		return {"piece": pid, "lote": getattr(p, "lote", None), "n_no_lote": getattr(p, "n_no_lote", None),
				"estado": getattr(p, "estado", None)}

	out = []
	for tid, pr in pairs.items():
		if getattr(pr, "estado", None) != "rejeitado":
			continue
		k = last.get(tid, -1)
		t = events[k].get("t") if k >= 0 else None
		a, b = _p(pr.a), _p(pr.b)
		presas = [x["piece"] for x in (a, b) if x["estado"] not in _LOOSE]
		out.append({"pair": tid, "a": a, "b": b, "t": t, "motivo": notes.get((tid, t)), "anulavel": not presas,
					"bloqueio": (f"{', '.join(presas)} já não está solta: o par não volta" if presas else None), "_k": k})
	out.sort(key=lambda r: (r["_k"], r["pair"]), reverse=True)
	for r in out:
		del r["_k"]
	return out
