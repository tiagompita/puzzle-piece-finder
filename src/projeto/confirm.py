"""Confirm or reject a suggestion and re-query only what it affects (``python -m src.projeto.confirm``).

Usage::

	python -m src.projeto.confirm P0123 --cell L C [--origin gemeo] [--theta DEG]
	python -m src.projeto.confirm P0123 --unplace
	python -m src.projeto.confirm P0123 --reject
	python -m src.projeto.confirm P0123 --position-known L C
	python -m src.projeto.confirm --anchor G0003 L C --rot R [--mirror]
	python -m src.projeto.confirm --unanchor G0003
	python -m src.projeto.confirm P0123 --discard
	python -m src.projeto.confirm --relot S0007 S0008 --lote 2
	python -m src.projeto.confirm --cheia L,C [L,C ...]      # the user says these cells are assembled
	python -m src.projeto.confirm --vazia L,C [L,C ...]      # the user says these cells are empty
	python -m src.projeto.confirm P0123 --pose THETA DX DY [--nota TXT]   # manual board pose of a placed piece
	python -m src.projeto.confirm P0123 --pose-repor                      # back to the automatic pose
	python -m src.projeto.confirm P0395 --mesma P0021 [--nota TXT]        # P0395 is a second scan of P0021
	python -m src.projeto.confirm P0395 --mesma-desfazer [--nota TXT]     # undo it

``--cheia`` / ``--vazia`` (also ``python -m src.leitura.photo --cheia/--vazia``) log
``cell_occupied_by_user`` / ``cell_cleared_by_user`` (ground truth, ``fonte='tiago'``; see the
doubt policy in :mod:`src.projeto.state`) and re-query the cells and their twins.

After the change the invariants are checked and :func:`src.encaixe.query.run_query` is re-run
incrementally on the affected cells (the changed cells, their twins and the free 4-neighbours
of both) and pieces (the piece and its pair partner); ``fetch.md`` is rewritten. The twin /
border queries whose candidates left the loose pool are re-run by ``run_query`` itself
(``cand_ids``). Neighbour cells are also reported (``neighbour_cells``) for the hole step (M11).

Pair rule: placing a piece of an active pair confirms the pair and gives the partner its
cell (``profile.twin`` of the new cell) as ``posicao_conhecida``, origin ``par``.

Pose rule: placing (or keeping aside) a piece for a cell the list proposed stores the list's
board pose (``theta_deg`` of the fetch entry, only when ``pose_known``) in the ``placed`` /
``position_known`` event, so the board render starts from it (:func:`src.desenho.render.initial_theta`).
A pair partner gets a pose only if the list has one for it in the twin cell (pair entries carry
no pose today).

``--theta DEG`` (with ``--cell``) gives the board pose when the list has none for that cell (e.g. a
correction of a wrong orientation: ``--unplace`` then ``--cell L C --theta DEG``); with a list pose for the
cell it is refused (the list pose is the measured one). ``--unplace`` (:meth:`src.projeto.state.Project.unplace`)
takes a placed loose piece back to the pool (its cell gets back its previous state); a piece of a
section is refused (use ``--unanchor``).

``--pose THETA DX DY`` (:meth:`src.projeto.state.Project.set_pose`, event ``pose_set``): the board pose of a
``colocada`` piece (a loose one, or a piece of an anchored section: both are ``colocada``) set by hand,
``x_board = R(theta) (x_scan - pivot) + centre(cell) + (dx, dy)`` (degrees clockwise on the screen, board mm,
y down; the pivot is the one of the pose shown now); ``--pose-repor`` (``pose_cleared``) goes back to the
automatic registration. Both re-query the cell, its twin cell and their free neighbours (the twin's proposal
pose and ghost follow this pose).

``--relot`` (:func:`relot`) moves whole sheets to another bag (``Project.set_lote``: continuous
renumbering in the target bag, the sheets left behind keep their numbers) and rewrites their
numbered overlays. It does not re-query: the twin/pair steps do not depend on the bag, only the
``lote`` / ``n_no_lote`` printed in ``fetch.md`` do, so re-run ``python -m src.encaixe.query`` to refresh it.
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional


AQUI_TXT = "É aqui"          # visible label of the action "this group goes here" (code/log ids keep "anchor")
__all__ = ["confirm", "relot", "parse_cells", "main"]

_CONFIRM_ACTION = {"gemeo": "twin_confirmed", "borda": "twin_confirmed", "par": "twin_confirmed", "imagem": "twin_confirmed",
				   "buraco": "hole_confirmed", "fronteira": "hole_confirmed"}
_REJECT_ACTION = {"gemeo": "twin_rejected", "borda": "twin_rejected", "imagem": "twin_rejected", "buraco": "hole_rejected",
				  "fronteira": "hole_rejected"}


def _fetch_entries(pr, pid: str) -> list:
	from src.encaixe.query import load_fetch
	return [e for e in load_fetch(pr).get("entries", []) if e.get("piece") == pid]


def _entry_theta(e: dict):
	"""Board pose of a fetch entry (``theta_deg``) when the list knows it, else None (never invented)."""
	if e and e.get("pose_known") and e.get("theta_deg") is not None:
		return float(e["theta_deg"])
	return None


def _cell_entry(pr, pid: str, cell) -> dict:
	"""The fetch entry of ``pid`` proposed for ``cell`` ({} if none)."""
	ent = [e for e in _fetch_entries(pr, pid) if e.get("cell") and tuple(e["cell"]) == tuple(cell)]
	return ent[0] if ent else {}


def _active_pair(pr, pid: str):
	for t in sorted(pr.pairs.values(), key=lambda t: t.id):
		if t.estado != "rejeitado" and pid in (t.a, t.b):
			return t
	return None


def _pair_of_placement(pr, pid: str) -> dict:
	"""What the last placement of ``pid`` did to its twin pair (:func:`confirm` with ``cell``): ``{pair, outra (the other
	piece), confirmou (t of the ``pair_confirmed`` it wrote, or None), outra_celula (the cell of the ``position_known``
	origin ``par`` it wrote for the other piece, or None)}``; {} when ``pid`` has no pair. Only events after that
	``placed`` count, so a pair confirmed by an earlier placement (of either piece) stays confirmed."""
	pair = _active_pair(pr, pid)
	if pair is None:
		return {}
	other = pair.b if pair.a == pid else pair.a
	evs = pr.events()
	k = next((i for i in range(len(evs) - 1, -1, -1) if evs[i].get("action") == "placed" and evs[i].get("piece") == pid), None)
	out = {"pair": pair.id, "outra": other, "confirmou": None, "outra_celula": None}
	if k is None:
		return out
	for ev in evs[k + 1:]:
		a = ev.get("action")
		if a == "pair_confirmed" and ev.get("pair") == pair.id:
			out["confirmou"] = ev.get("t")
		elif a == "pair_unconfirmed" and ev.get("pair") == pair.id:
			out["confirmou"] = None
		elif a == "position_known" and ev.get("piece") == other and ev.get("origin") == "par" and out["outra_celula"] is None:
			out["outra_celula"] = tuple(ev["cell"])
	return out


def _around(pr, cell) -> set:
	"""The changed cell, its twin cell and their free 4-neighbours (what the twin / border steps re-query:
	a pending twin or a missing border cell next to the change is re-evaluated, not carried over)."""
	out = {tuple(cell)}
	tw = pr.profile.twin(*cell)
	if tw:
		out.add(tuple(tw))
	for c in list(out):
		for nb in pr.board.neighbours(c):
			if not pr.board.occupied(nb):
				out.add(tuple(nb))
	return out


def parse_cells(items) -> list:
	"""``["3,10", "7,2"]`` (or ``"3,10 7,2"``) -> ``[(3, 10), (7, 2)]``."""
	out = []
	for s in items:
		for tok in str(s).replace(";", " ").split():
			try:
				l, c = tok.split(",")
				out.append((int(l), int(c)))
			except ValueError:
				raise ValueError(f"célula inválida {tok!r} (formato L,C)") from None
	return out


def confirm(pr, piece_id: Optional[str] = None, *, cell=None, origin: Optional[str] = None, reject: bool = False,
			position_known=None, anchor=None, rot: int = 0, mirror: bool = False, unanchor: Optional[str] = None,
			discard: bool = False, reason: str = "", cell_full=None, cell_empty=None, requery: bool = True,
			use_image: bool = True, unplace: bool = False, theta_deg: Optional[float] = None, pose=None,
			pose_repor: bool = False, nota: str = "", hole=None, hole_reject=None, gemea: bool = False,
			desfaz: bool = False, undo_reject=None, clear_position: bool = False, theta_force: bool = False,
			reposicao: bool = False, anchor_meta: Optional[dict] = None, same_as: Optional[str] = None,
			same_as_undo: bool = False, hole_origin: str = "buraco", undiscard: bool = False, redo_reject=None,
			grupo: Optional[dict] = None, rotate: Optional[int] = None, unrotate: bool = False) -> dict:
	"""Apply one confirmation; returns ``{messages, affected_cells, affected_pieces, entries, invariants}``
	or ``{'error': str}`` (nothing applied in that case, except steps already logged before the error).

	``cell_full`` / ``cell_empty``: a list of cells the user marks assembled / empty
	(:meth:`src.projeto.state.Project.mark_cell_full` / ``mark_cell_empty``).

	``theta_deg`` (with ``cell``): board pose when the fetch entry of that cell has none (refused
	otherwise); with ``theta_force`` it wins over the list (the user's «Rodar» of «Pôr uma peça à mão», GUI nova F2,
	ESPEC §8.7 P10b). With ``position_known`` it is the pose stored with the kept-aside position (else the list's).
	``reposicao`` (with ``cell``): the «desfazer» of «Tirar do lugar» (informative mark on ``placed``).
	``anchor_meta`` (with ``anchor``): ``confianca`` of the anchor (default ``confirmado``) and more keys of the anchor
	dict (``rot_fonte``, ``vizinhas``, ``vizinhas_pecas``): the «Fixar» of a loose group (F4 B2), decided by the
	server, never by the request body.
	``unplace``: undo the placement of a loose piece (not of a section piece); with ``desfaz`` it is the
	user's «desfazer» right after «Encaixa» (the confirmation stops counting, ESPEC §8.1). A piece of a twin pair also
	takes back what its placement did to the pair (decision c of 2026-11-14): the other piece's kept-aside position
	(``position_known`` origin ``par`` written by that placement, if still there) is cleared, and the pair goes back to
	``proposto`` if that placement confirmed it (a pair confirmed before stays confirmed).

	``clear_position``: undo a ``position_known`` (the piece is loose again; with ``desfaz`` it is the user's «desfazer»
	right after «Guardei à parte», GUI nova F1c).

	``undo_reject``: list of rejections to undo (ESPEC §5.1), each ``{piece, cell, origin}`` (``twin_rejected`` /
	``hole_rejected``) or ``{pair}`` (``pair_rejected``); the proposals come back with the re-query.

	``redo_reject``: list ``{piece, cell, origin}`` of rejections undone by ``undo_reject`` to put back (the «Desfazer»
	of «Anular» in the GUI's Diagnóstico, 2026-11-30): the original ``twin_rejected`` / ``hole_rejected`` is logged again
	with the same fields (a new time), through :meth:`src.projeto.state.Project.hole_reject` for the hole ones; a ``{pair}``
	(F6 passo 1) is rejected again with :meth:`src.projeto.state.Project.reject_pair` (only a ``proposto`` pair).

	``hole_origin`` (with ``hole`` / ``hole_reject``): ``teste`` for an answer of «Testar encaixes» (events with origin
	``teste``, the placement with origin ``teste``, never a twin event; see :meth:`src.projeto.state.Project.hole_confirm`).

	``same_as`` = the id of the other piece: ``piece_id`` is a second scan of it (:meth:`src.projeto.state.Project.mark_same_as`,
	``reason`` stored as ``motivo``); ``same_as_undo``: undo it (``same_as_cleared``). Both re-query the pieces and the
	cells around the other piece's cell (when it has one).

	``undiscard``: undo :meth:`src.projeto.state.Project.discard` (``piece_undiscarded`` with ``desfaz``, F3 2026-11-29): the
	piece goes back to the state it had before the discard and is re-queried.

	``pose`` = ``(theta_deg, dx_mm, dy_mm)``: manual board pose of a placed piece (``nota`` stored with it);
	``pose_repor``: drop it (see the module docstring).

	``rotate`` = 90 | 180 | 270: «Está no lugar certo, mas rodada» (R0038, ronda 2026-12-01 tarde): the placed piece
	keeps its cell and gets ``theta + rotate`` (:meth:`src.projeto.state.Project.rotate_placed`; a section piece starts from the
	pose the board uses, :func:`src.encaixe.fit.placed_theta`); ``unrotate``: undo the last one. Both re-query the cells around.

	``gemea`` (with ``hole`` / ``hole_reject``): the same piece and cell were also the accepted twin proposal (one
	fused card in «Vai buscar»): the hole event is written as usual (the ground truth of the ranking) **and** the
	twin outcome as today (``placed`` with origin ``gemeo`` + ``twin_confirmed``, or ``twin_rejected`` so the
	proposal leaves the list), in one write and one re-query."""
	msgs, cells, pieces = [], set(), set()
	grupo_out: dict = {}
	try:
		if cell_full is not None or cell_empty is not None:
			for lst, full in ((cell_full or [], True), (cell_empty or [], False)):
				for cl in lst:
					cl = (int(cl[0]), int(cl[1]))
					ev = pr.mark_cell_full(cl) if full else pr.mark_cell_empty(cl)
					what = "cheia" if full else "vazia"
					msgs.append(f"{cl} já estava marcada {what}" if ev.get("action") == "noop"
								else f"{cl} marcada {what} (pista do utilizador)")
					cells |= _around(pr, cl)
		elif cell is not None:
			cell = (int(cell[0]), int(cell[1]))
			e0 = _cell_entry(pr, piece_id, cell)
			org = origin or e0.get("origin") or "manual"
			pair = _active_pair(pr, piece_id)
			th = _entry_theta(e0)
			if theta_deg is not None:
				if th is not None and not theta_force:
					return {"error": f"a lista já tem a pose {th:.2f}° de {piece_id} em {cell}: --theta não se aplica"}
				th = float(theta_deg)
			pr.place(piece_id, cell, origin=org, rank=e0.get("rank"), score=e0.get("score"), theta_deg=th,
					 reposicao=reposicao)
			msgs.append(f"{piece_id} colocada em {cell} (origem {org}"
						+ (f", pose {th:.2f}°)" if th is not None else ")"))
			if org in _CONFIRM_ACTION:
				pr.log_event(_CONFIRM_ACTION[org], piece=piece_id, cell=cell, origin=org, query=e0.get("query"))
			cells |= _around(pr, cell)
			pieces.add(piece_id)
			if pair is not None:
				other = pair.b if pair.a == piece_id else pair.a
				pieces.add(other)
				if pair.estado == "proposto":
					pr.confirm_pair(pair.id)
				tw = pr.profile.twin(*cell)
				if tw and not pr.board.occupied(tw) and pr.piece(other).estado in ("solta", "emparelhada"):
					pr.set_position_known(other, tw, origin="par", theta_deg=_entry_theta(_cell_entry(pr, other, tw)))
					msgs.append(f"par {pair.id}: {other} fica com posição conhecida {tw}")
					cells |= _around(pr, tw)
		elif hole is not None or hole_reject is not None:
			# M11: a candidate of the «candidatas para este buraco» list, confirmed or refused physically.
			# ``hole`` / ``hole_reject`` = (cell, meta) with meta from src.encaixe.fit (rank, custo, margem, confianca, m,
			# fit_version, theta_deg); the only write path for the CLI and the server.
			hc, meta = (hole if hole is not None else hole_reject)
			hc = (int(hc[0]), int(hc[1]))
			meta = dict(meta or {})
			e0 = _cell_entry(pr, piece_id, hc) if (gemea and hole_origin == "buraco") else {}
			tw_ok = bool(gemea and e0.get("origin") in ("gemeo", "borda", "imagem"))
			if gemea and not tw_ok:
				msgs.append(f"aviso: {piece_id} não tem proposta de gémea para {hc} na lista atual; registado só como buraco")
			if hole is not None:
				th = meta.get("theta_deg")
				if th is None and tw_ok:
					th = _entry_theta(e0)
				pr.hole_confirm(piece_id, hc, meta=meta, theta_deg=(None if th is None else float(th)),
								place_origin=(e0["origin"] if tw_ok else hole_origin), origin=hole_origin)
				if tw_ok:
					pr.log_event(_CONFIRM_ACTION[e0["origin"]], piece=piece_id, cell=hc, origin=e0["origin"], query=e0.get("query"))
				msgs.append(f"{piece_id} colocada em {hc} (origem {e0['origin'] if tw_ok else hole_origin}"
							+ (" + buraco" if tw_ok else "") + f", rank {meta.get('rank')}, confiança {meta.get('confianca')}"
							+ (f", pose {float(th):.2f}°)" if th is not None else ")"))
				cells |= _around(pr, hc)
			else:
				pr.hole_reject(piece_id, hc, meta=meta, origin=hole_origin)
				if tw_ok:
					pr.log_event(_REJECT_ACTION[e0["origin"]], piece=piece_id, cell=hc, origin=e0["origin"], query=e0.get("query"))
				msgs.append(f"{piece_id} rejeitada para o buraco {hc} (rank {meta.get('rank')}, confiança {meta.get('confianca')}"
							+ (f"; proposta de gémea rejeitada também)" if tw_ok else ")"))
				cells.add(hc)
			pieces.add(piece_id)
		elif unplace:
			p = pr.piece(piece_id)
			if p.seccao_id is not None and not _hand_placed_member(pr, p):
				return {"error": f"{piece_id} é da secção {p.seccao_id}: usa --unanchor {p.seccao_id}"}
			if p.estado != "colocada" or p.celula is None:
				return {"error": f"{piece_id} está '{p.estado}': não está colocada"}
			c0 = tuple(p.celula)
			undo = _pair_of_placement(pr, piece_id)
			ev = pr.unplace(piece_id, desfaz=desfaz)
			msgs.append(f"{piece_id} retirada de {c0} (volta a '{ev['to']}'; a célula volta a '{ev['restore']['estado']}')")
			cells |= _around(pr, c0)
			pieces.add(piece_id)
			if undo:
				other, oc = undo["outra"], undo.get("outra_celula")
				q = pr.piece(other)
				if oc is not None:
					if q.estado == "posicao_conhecida" and q.celula is not None and tuple(q.celula) == tuple(oc):
						pr.clear_position_known(other, desfaz=desfaz)
						msgs.append(f"par {undo['pair']}: {other} deixa de estar «por confirmar» em {tuple(oc)}")
						cells |= _around(pr, oc)
					else:
						msgs.append(f"par {undo['pair']}: {other} já não está «por confirmar» em {tuple(oc)} "
									f"(está '{q.estado}'): fica como está")
					pieces.add(other)
				# the pair goes back to «proposto» only if this placement confirmed it and the other piece has not been
				# placed since (its own placement then stands on the pair too)
				if undo.get("confirmou") and pr.pairs[undo["pair"]].estado == "confirmado" and q.estado != "colocada":
					pr.unconfirm_pair(undo["pair"], ref_t=undo.get("confirmou"), desfaz=desfaz)
					msgs.append(f"par {undo['pair']}: volta a proposto")
				elif undo.get("confirmou") and q.estado == "colocada":
					msgs.append(f"par {undo['pair']}: fica confirmado ({other} já está colocada)")
		elif clear_position:
			p = pr.piece(piece_id)
			if p.estado != "posicao_conhecida" or p.celula is None:
				return {"error": f"{piece_id} está '{p.estado}': não está guardada à parte"}
			c0 = tuple(p.celula)
			ev = pr.clear_position_known(piece_id, desfaz=desfaz)
			msgs.append(f"{piece_id} deixa de estar guardada à parte para {c0} (volta a '{ev['to']}')")
			cells |= _around(pr, c0)
			pieces.add(piece_id)
		elif undo_reject is not None:
			if not undo_reject:
				return {"error": "nada a desfazer"}
			for r in undo_reject:
				if r.get("pair"):
					t = pr.pairs.get(r["pair"])
					ev = pr.unreject_pair(r["pair"], ref_t=r.get("t"))
					pieces.update((t.a, t.b))
					msgs.append(f"par {t.id}: rejeição desfeita")
				else:
					rc = None if r.get("cell") is None else (int(r["cell"][0]), int(r["cell"][1]))
					pr.undo_rejection(r["piece"], rc, r.get("origin"), ref_t=r.get("t"))
					pieces.add(r["piece"])
					if rc is not None:
						cells.add(rc)
					msgs.append(f"{r['piece']}: rejeição para {rc if rc else '-'} ({r.get('origin')}) desfeita")
		elif redo_reject is not None:
			from src.interface.diagnostico import rejection_event
			if not redo_reject:
				return {"error": "nada a repor"}
			evs = pr.events()
			for r in redo_reject:
				if r.get("pair"):
					# F6 passo 1: o desfazer do «Anular» de um par rejeitado volta a rejeitá-lo (a mesma ação do log)
					t = pr.pairs.get(r["pair"])
					if t is None:
						return {"error": f"par desconhecido {r['pair']}"}
					if t.estado != "proposto":
						return {"error": f"par {t.id} está '{t.estado}': só um par proposto volta a ser rejeitado"}
					pr.reject_pair(t.id)
					pieces.update((t.a, t.b))
					msgs.append(f"par {t.id}: rejeição reposta")
					continue
				rc = None if r.get("cell") is None else (int(r["cell"][0]), int(r["cell"][1]))
				key = (r.get("piece"), rc, r.get("origin"))
				if key in pr.model.rejections:
					return {"error": f"{key[0]} já tem a rejeição para {rc} ({key[2]})"}
				ev = rejection_event(evs, *key)
				if ev is None:
					return {"error": f"{key[0]}: nenhuma rejeição para {rc} ({key[2]}) no registo"}
				extra = {k: v for k, v in ev.items() if k not in ("t", "action", "piece", "cell", "origin")}
				if ev["action"] == "hole_rejected":
					pr.hole_reject(key[0], rc, meta=extra, origin=key[2])
				else:
					pr.log_event(ev["action"], piece=key[0], cell=rc, origin=key[2], **extra)
				pieces.add(key[0])
				if rc is not None:
					cells.add(rc)
				msgs.append(f"{key[0]}: rejeição para {rc if rc else '-'} ({key[2]}) reposta")
		elif rotate is not None or unrotate:
			p = pr.piece(piece_id)
			if p.estado != "colocada" or p.celula is None:
				return {"error": f"{piece_id} está '{p.estado}': não está colocada"}
			if unrotate:
				ev = pr.unrotate_placed(piece_id)
				msgs.append(f"{piece_id} em {tuple(p.celula)}: rotação desfeita (θ {ev['theta_deg'] if ev['theta_deg'] is None else round(ev['theta_deg'], 2)}°)")
			else:
				base = None
				if p.theta_deg is None:
					from src.encaixe.fit import placed_theta
					base = placed_theta(pr, piece_id)
				ev = pr.rotate_placed(piece_id, int(rotate), theta_base=base, nota=nota)
				old = ev["antes"] if ev["antes"] is not None else ev.get("theta_base")
				msgs.append(f"{piece_id} em {tuple(p.celula)}: rodada {ev['graus']}° (θ {old:.2f}° → {ev['theta_deg']:.2f}°)")
			cells |= _around(pr, p.celula)
			pieces.add(piece_id)
		elif pose is not None or pose_repor:
			from src.desenho import render
			p = pr.piece(piece_id)
			if p.estado != "colocada" or p.celula is None:
				return {"error": f"{piece_id} está '{p.estado}': não está colocada"}
			e0 = render.effective_pose(pr, piece_id)
			if "error" in e0:
				return {"error": e0["error"]}
			antes = render.pose_brief(e0)
			if pose is not None:
				ev = pr.set_pose(piece_id, float(pose[0]), float(pose[1]), float(pose[2]), nota=nota, antes=antes,
								 pivot_mm=e0["pivot_mm"])
				msgs.append(f"{piece_id} em {tuple(p.celula)}: pose manual θ {ev['theta_deg']:.2f}°, "
							f"dx {ev['dx_mm']:+.2f} mm, dy {ev['dy_mm']:+.2f} mm (antes θ {antes['theta_deg']:.2f}°, "
							f"dx {antes['dx_mm']:+.2f}, dy {antes['dy_mm']:+.2f}, {antes['method']})")
			else:
				pr.clear_pose(piece_id, antes={k: antes[k] for k in ("theta_deg", "dx_mm", "dy_mm")})
				a = render.pose_brief(render.effective_pose(pr, piece_id))
				msgs.append(f"{piece_id} em {tuple(p.celula)}: pose manual retirada (θ {antes['theta_deg']:.2f}° → "
							f"automática θ {a['theta_deg']:.2f}°, {a['method']})")
			cells |= _around(pr, p.celula)
		elif reject:
			ents = _fetch_entries(pr, piece_id)
			if not ents:
				return {"error": f"{piece_id} não tem proposta na lista atual"}
			for e in ents:
				if e["origin"] == "par" and e.get("pair") in pr.pairs and pr.pairs[e["pair"]].estado != "rejeitado":
					t = pr.pairs[e["pair"]]
					pr.reject_pair(t.id)
					pieces.update((t.a, t.b))
					msgs.append(f"par {t.id} rejeitado")
				elif e["origin"] in _REJECT_ACTION:
					pr.log_event(_REJECT_ACTION[e["origin"]], piece=piece_id, cell=e.get("cell"), origin=e["origin"],
								 query=e.get("query"))
					msgs.append(f"{piece_id} rejeitada para {tuple(e['cell']) if e.get('cell') else '-'} ({e['origin']})")
					if e.get("cell"):
						cells.add(tuple(e["cell"]))
			pieces.add(piece_id)
		elif position_known is not None:
			pc = (int(position_known[0]), int(position_known[1]))
			th = float(theta_deg) if theta_deg is not None else _entry_theta(_cell_entry(pr, piece_id, pc))
			pr.set_position_known(piece_id, pc, origin=origin or "manual", theta_deg=th)
			msgs.append(f"{piece_id} posição conhecida {pc}")
			pieces.add(piece_id)
			cells |= _around(pr, pc)
		elif anchor is not None:
			gid, l0, c0 = anchor[0], int(anchor[1]), int(anchor[2])
			meta = dict(anchor_meta or {})
			conf = meta.pop("confianca", "confirmado")
			ev = pr.anchor_section(gid, l0, c0, rot=rot, mirror=mirror, fonte="manual", confianca=conf, extra=meta or None)
			msgs.append(f"{gid}: «{AQUI_TXT}» em ({l0},{c0}) rot {rot} mirror {mirror}: {len(ev['placements'])} peças colocadas")
			for c in ev["conflicts"]:
				msgs.append(f"CONFLITO: {c['piece']} → {tuple(c['cell'])} já tem {c['occupant']} (não sobrescrito)")
			for pl in ev["placements"]:
				cells |= _around(pr, tuple(pl["cell"]))
		elif grupo is not None:
			r = _grupo(pr, grupo)
			if "error" in r:
				return r
			msgs.extend(r["messages"])
			pieces.update(r["pieces"])
			cells |= {tuple(pr.piece(x).celula) for x in r["pieces"] if pr.piece(x).celula}
			grupo_out = r
		elif unanchor is not None:
			ev = pr.unanchor_section(unanchor, desfaz=desfaz)
			msgs.append(f"{unanchor}: «{AQUI_TXT}» desfeito, {len(ev['placements'])} peças voltam a ficar sem lugar")
			for pl in ev["placements"]:
				cells |= _around(pr, tuple(pl["cell"]))
		elif same_as is not None or same_as_undo:
			p = pr.piece(piece_id)
			if same_as_undo:
				other = p.same_as
				pr.unmark_same_as(piece_id, motivo=reason or nota)
				msgs.append(f"{piece_id}: «segundo scan de {other}» desfeito")
			else:
				other = same_as
				ev = pr.mark_same_as(piece_id, other, motivo=reason or nota)
				msgs.append(f"{piece_id} já estava marcada como segundo scan de {other}" if ev.get("action") == "noop"
							else f"{piece_id} marcada como segundo scan de {other}")
			pieces.update(x for x in (piece_id, other) if x)
			for x in (piece_id, other):
				if x and pr.piece(x).celula is not None:
					cells |= _around(pr, tuple(pr.piece(x).celula))
		elif discard:
			pr.discard(piece_id, reason)
			msgs.append(f"{piece_id} descartada")
			pieces.add(piece_id)
		elif undiscard:
			ev = pr.undiscard(piece_id)
			msgs.append(f"{piece_id}: descarte desfeito (volta a '{ev['to']}')")
			pieces.add(piece_id)
			if ev.get("cell"):
				cells |= _around(pr, tuple(ev["cell"]))
		else:
			return {"error": "nada a fazer (indica --cell, --unplace, --reject, --position-known, --anchor, --unanchor, --discard, --buraco ou --buraco-rejeitar)"}
	except ValueError as e:
		pr.save()
		return {"error": str(e)}
	pr.save()
	bad = pr.check_invariants(disk=True)
	# 4-neighbours of the changed cells: their hole moulds change (M11, not built yet); the
	# known-position step (3) is recomputed in full on every run, so they are only reported.
	neigh = sorted({n for c in cells for n in pr.board.neighbours(c)} - cells)
	entries = []
	if requery and not bad:
		from src.encaixe.query import run_query
		entries = run_query(pr, only_cells=cells, only_pieces=pieces, use_image=use_image)
	out = {"messages": msgs, "affected_cells": sorted(cells), "neighbour_cells": neigh,
		   "affected_pieces": sorted(pieces), "entries": entries, "invariants": bad}
	if grupo is not None:
		out["grupo"] = {k: v for k, v in grupo_out.items() if k not in ("messages", "pieces")}
	return out


def _hand_placed_member(pr, p) -> bool:
	"""``p`` is a member of a loose group the user assembled, placed by hand («Tirar do lugar» puts it back in the
	group, :meth:`src.projeto.state.Project.unplace`; F4b)."""
	g = pr.sections.get(p.seccao_id) if p.seccao_id else None
	return bool(g is not None and g.fonte == "tiago" and not g.anchor.get("anchored"))


GRUPO_ACOES = ("tenho", "diferente", "nao_tenho", "repor", "dissolver", "juntar", "desjuntar")


def _grupo(pr, g: dict) -> dict:
	"""The answers to a proposed group (F4b, ronda 2026-12-01; ``grupo={acao, proposta?, pecas?, section?}``):

	* ``tenho``: «Tenho assim»: every available piece of the proposal (:func:`src.encaixe.propostas.disponiveis`) becomes a
	  loose group (``section_registered`` with ``rot_local``, ``proposta``, ``fonte='tiago'``; pieces already placed by
	  hand join it and keep their cell), then its place candidates by colour (:func:`src.encaixe.grupos.group_candidates`,
	  ``section_candidates_updated``); inverse ``dissolver``;
	* ``diferente``: «Está diferente» / «Só algumas»: ``pecas`` = the pieces that fitted
	  (:func:`src.encaixe.propostas.validar_escolha`), with the proposal's cells and rotations. Since 2026-12-16 the choice
	  may fall in several parts (a middle piece, the «bridge», did not fit): each part of >= 2 pieces becomes its own
	  group (:func:`src.encaixe.propostas.partes`), and for a group among loose pieces (``J-…``, :mod:`src.encaixe.soltas`) the links
	  of the available pieces left unmarked are refused (``group_proposal_declined`` of the ``J-…`` id of just those
	  links, so :func:`src.encaixe.soltas.ligacoes_recusadas` reads them and the rest of the proposal stays good). ``recusa``
	  given (the redo of an undo) = that refusal id exactly (None = none). Inverse ``dissolver`` of every part;
	* ``lugares`` {peça: [l, c, rot]} with ``tenho`` / ``diferente`` (2026-12-21, «Mudar posições»): the pieces sit in
	  those cells of the group, not the proposal's (:func:`src.encaixe.propostas.com_lugares`); for a ``J-…`` proposal the links
	  that are no longer contacts are refused with the answer (:func:`src.encaixe.soltas.ligacoes_desfeitas`);
	* ``nao_tenho``: «Não tenho / desmanchei» (``group_proposal_declined``); inverse ``repor``;
	* ``repor``: the undo of ``nao_tenho`` (``group_proposal_restored``); inverse ``nao_tenho``;
	* ``dissolver``: the undo of ``tenho`` / ``diferente`` (``section_dissolved`` of ``section`` or of every one of
	  ``sections``, groups not anchored, and the ``recusa`` restored); inverse: the same pieces again (``diferente``
	  with the groups' pieces and the same ``recusa``).

	Returns ``{messages, pieces, gid?, grupos, recusa, inversa}`` or ``{'error'}`` (nothing written)."""
	from src.encaixe import grupos as GR
	from src.encaixe import propostas as PRO
	from src.encaixe import soltas as SO
	acao = str(g.get("acao") or "")
	if acao not in GRUPO_ACOES:
		return {"error": f"ação de grupo desconhecida {acao!r}"}
	if acao == "dissolver":
		gids = list(g.get("sections") or ([g["section"]] if g.get("section") else []))
		ss = [pr.sections.get(x) for x in gids]
		recusa = g.get("recusa")
		if (not gids and not recusa) or any(s is None or s.fonte != "tiago" for s in ss):
			return {"error": f"grupo desconhecido {', '.join(map(str, gids)) or '?'}"}
		if any(s.anchor.get("anchored") for s in ss):
			return {"error": "Um destes grupos tem lugar no tabuleiro: tira-o do lugar primeiro."}
		pecas = sorted(pid for s in ss for pid in s.cells_local)
		marcadas = list(g.get("marcadas") or pecas)
		prop = ss[0].proposta if ss else g.get("proposta")
		for gid in gids:
			try:
				pr.dissolve_section(gid)
			except Exception as e:  # noqa: BLE001 - StateError (checked above: does not happen)
				return {"error": str(e)}
		if recusa and recusa in pr.model.propostas_recusadas:
			pr.restore_proposal(recusa)
		inv = {"acao": "diferente", "proposta": prop, "pecas": marcadas, "recusa": recusa}
		if g.get("lugares"):
			inv["lugares"] = g["lugares"]
		return {"messages": [f"{', '.join(gids) or recusa} desfeito: as peças voltam a estar soltas"], "pieces": pecas,
				"gid": gids[0] if gids else None, "grupos": [], "recusa": None,
				"inversa": {"acao": "grupo", "grupo": inv}}
	if acao in ("juntar", "desjuntar"):
		return _juntar(pr, g)
	prop = PRO.procurar(pr, g.get("proposta"))       # também os grupos entre soltas (J-…, src/encaixe/soltas.py, 2026-12-15)
	if prop is None:
		return {"error": f"proposta desconhecida {g.get('proposta')}"}
	pid_all = [p["peca"] for p in prop["pecas"]]
	if acao == "nao_tenho":
		if prop["id"] in pr.model.propostas_recusadas:
			return {"error": "Já disseste que não tens este grupo."}
		if PRO.estado(pr, prop)["grupo"]:
			return {"error": "Este grupo já está confirmado: desfaz primeiro."}
		pr.decline_proposal(prop["id"], pid_all, nota=str(g.get("nota") or "")[:200])
		return {"messages": [f"{prop['id']}: não tenho / desmanchei"], "pieces": [],
				"inversa": {"acao": "grupo", "grupo": {"acao": "repor", "proposta": prop["id"]}}}
	if acao == "repor":
		try:
			pr.restore_proposal(prop["id"])
		except Exception as e:  # noqa: BLE001
			return {"error": str(e)}
		return {"messages": [f"{prop['id']}: volta a estar por responder"], "pieces": [],
				"inversa": {"acao": "grupo", "grupo": {"acao": "nao_tenho", "proposta": prop["id"]}}}
	if PRO.estado(pr, prop)["grupo"]:
		return {"error": "Este grupo já está confirmado."}
	disp = PRO.disponiveis(pr, prop)
	recusa = None
	# «Mudar posições» (2026-12-21): o grupo gravado como o Tiago o tem na mesa (peças noutras células / rotações);
	# as ligações da proposta que deixaram de ser contactos ficam recusadas (estavam erradas)
	lug = PRO.ler_lugares(g.get("lugares")) if g.get("lugares") else None
	if g.get("lugares") and lug is None:
		return {"error": "posições do grupo mal formadas"}
	bad = PRO.validar_lugares(prop, lug)
	if bad:
		return {"error": bad}
	prop_l = PRO.com_lugares(prop, lug)
	desfeitas = []
	if lug:
		desfeitas = SO.ligacoes_desfeitas(prop["id"], {q["peca"]: (q["linha"], q["coluna"], q["rot"]) for q in prop_l["pecas"]})
	if acao == "tenho":
		sel = [x for x in pid_all if disp.get(x) is None]
		if len(sel) < 2:
			return {"error": "Este grupo já não tem duas peças disponíveis."}
		if "recusa" in g:
			recusa = g.get("recusa") or None
		elif desfeitas:
			recusa = SO.prop_id(desfeitas)
		partes = [c for c in PRO.partes(prop_l, sel) if len(c) >= 2] if lug else [sel]
		if not partes:
			return {"error": "Este grupo já não tem duas peças disponíveis juntas."}
	else:
		chosen = set(g.get("pecas") or [])
		sel = [x for x in pid_all if x in chosen]
		fora = [x for x in sel if disp.get(x) is not None]
		if fora:
			return {"error": "Há peças escolhidas que já não estão disponíveis (" + ", ".join(fora) + ")."}
		if "recusa" in g:
			recusa = g.get("recusa") or None
		else:
			soltas_fora = {x for x in pid_all if disp.get(x) is None and x not in chosen}
			links = [l for l in (SO.parse_id(prop["id"]) or []) if l[0] in soltas_fora or l[2] in soltas_fora]
			links += [l for l in desfeitas if l not in links]
			recusa = SO.prop_id(links) if links else None
		bad = PRO.validar_escolha(prop_l, [x for x in g.get("pecas") or []], recusa_possivel=recusa is not None)
		if bad:
			return {"error": bad}
		partes = [c for c in PRO.partes(prop_l, sel) if len(c) >= 2]
	if prop["id"] in pr.model.propostas_recusadas:
		pr.restore_proposal(prop["id"])          # changed his mind: the «não tenho» stops counting
	if recusa and recusa not in pr.model.propostas_recusadas:
		fora_ids = sorted({x for l in SO.parse_id(recusa) or () for x in (l[0], l[2])})
		pr.decline_proposal(recusa, fora_ids, nota="não encaixou")
	nota = ("tenho assim" if acao == "tenho" else "está diferente") + (", noutras posições" if lug else "")
	gids, msgs, cands_all = [], [], {}
	for parte in partes:
		cl, rl = PRO.layout(prop_l, parte)
		gid = pr.register_section(None, "seccao", cl, rot_local=rl, proposta=prop["id"], fonte="tiago",
								  aceitar_colocadas=True, notes=f"montado pelo Tiago ({nota})")
		gids.append(gid)
		msgs.append(f"{gid}: grupo {prop['id']} registado com {len(parte)} peças")
		try:
			cands = GR.group_candidates(pr, gid)
		except Exception as e:  # noqa: BLE001 - no candidates is not an error of the answer
			cands = []
			msgs.append(f"AVISO: lugares candidatos não calculados ({e})")
		if cands:
			pr.update_section_candidates(gid, cands)
		cands_all[gid] = cands
		ia = GR.implied_anchor(pr, gid)
		if ia and "error" in ia:
			msgs.append(f"AVISO: {ia['error']}")
	if recusa:
		msgs.append(f"ligações recusadas: {recusa}")
	pecas = [x for c in partes for x in c]
	inv = {"acao": "dissolver", "sections": gids, "recusa": recusa, "proposta": prop["id"], "marcadas": sel}
	if lug:
		inv["lugares"] = {pid: list(v) for pid, v in lug.items()}
	return {"messages": msgs, "pieces": pecas, "gid": gids[0] if gids else None,
			"candidatos": cands_all.get(gids[0], []) if gids else [],
			"grupos": [{"gid": x, "n": len(c)} for x, c in zip(gids, partes)], "recusa": recusa,
			"inversa": {"acao": "grupo", "grupo": inv}}


def _juntar(pr, g: dict) -> dict:
	"""«Encaixa» / desfazer de uma sugestão «crescer / juntar grupos soltos» (2026-12-17, :mod:`src.encaixe.juntar`):

	* ``juntar`` (``proposta`` = o id ``X-…``): a sugestão refeita com o projeto de agora; o grupo que fica
	  (``receptor``) passa a ter as peças da sugestão (a solta, os grupos que absorve) com as células e rotações dela
	  (:meth:`src.projeto.state.Project.reshape_section`); um «Não encaixa» anterior desta sugestão deixa de contar; os lugares
	  candidatos do grupo voltam a calcular-se. Inversa ``desjuntar``;
	* ``desjuntar`` (``section``): desfaz o último (:meth:`src.projeto.state.Project.unreshape_section`); inversa ``juntar``."""
	from src.encaixe import grupos as GR
	from src.encaixe import juntar as JU
	acao = g.get("acao")
	if acao == "desjuntar":
		gid = g.get("section")
		try:
			ev = pr.unreshape_section(gid)
		except Exception as e:  # noqa: BLE001 - StateError: nothing written
			return {"error": str(e)}
		pecas = sorted(ev.get("pecas") or {})
		return {"messages": [f"{gid}: desfeito (voltam as peças e os grupos de antes)"], "pieces": pecas, "gid": gid,
				"grupos": [{"gid": gid, "n": len(pr.sections[gid].cells_local)}] + [{"gid": d["id"], "n": len(d["cells_local"])}
																					for d in ev.get("repostas") or ()],
				"inversa": {"acao": "grupo", "grupo": {"acao": "juntar", "proposta": ev.get("proposta")}}}
	xid = g.get("proposta")
	if not JU.is_juntar_id(xid):
		return {"error": f"sugestão desconhecida {xid}"}
	if JU.estado(pr, xid) == "aceite":
		return {"error": "Já juntaste estas peças."}
	prop = JU.proposta_de_id(pr, xid)
	if prop is None:
		return {"error": "Esta sugestão já não se aplica (uma das peças mudou)."}
	rec = prop["receptor"]
	cl = {p: (int(v[0]), int(v[1])) for p, v in prop["local"].items()}
	rl = {p: int(v[2]) for p, v in prop["local"].items()}
	if xid in pr.model.propostas_recusadas:
		pr.restore_proposal(xid)                  # mudou de ideias: o «Não encaixa» deixa de contar
	absorver = [x for x in prop["grupos"] if x != rec]
	nota = ("juntou " + ", ".join(absorver) if absorver else "") + ("; " if absorver and prop["soltas"] else "") + \
		("cresceu com " + ", ".join(prop["soltas"]) if prop["soltas"] else "")
	try:
		pr.reshape_section(rec, cl, rl, absorver=absorver, proposta=xid, nota=nota)
	except Exception as e:  # noqa: BLE001 - StateError: nothing written
		return {"error": str(e)}
	msgs = [f"{rec}: {nota} ({len(cl)} peças)"]
	try:
		cands = GR.group_candidates(pr, rec)
	except Exception as e:  # noqa: BLE001
		cands = []
		msgs.append(f"AVISO: lugares candidatos não calculados ({e})")
	if cands:
		pr.update_section_candidates(rec, cands)
	return {"messages": msgs, "pieces": sorted(cl), "gid": rec, "candidatos": cands,
			"grupos": [{"gid": rec, "n": len(cl)}], "absorvidos": absorver, "soltas": prop["soltas"],
			"inversa": {"acao": "grupo", "grupo": {"acao": "desjuntar", "section": rec, "proposta": xid}}}


def _hole_meta_for(pr, piece_id: str, cell) -> dict:
	"""Rank / custo / margem / confiança / m / fit_version / theta_deg of ``piece_id`` for the hole ``cell`` from
	:func:`src.encaixe.fit.rank_all` (the same numbers the GUI shows), or ``{'error'}``."""
	from src.encaixe import fit as F
	if piece_id is None:
		return {"error": "falta a peça"}
	res = F.rank_all(pr, cells=[tuple(cell)], top=10 ** 6)
	if "error" in res:
		return {"error": res["error"]}
	if not res["holes"]:
		return {"error": f"célula {tuple(cell)} não é um buraco (ocupada ou sem vizinha montada com forma e pose)"}
	r = res["holes"][0]
	c = next((x for x in r["candidates"] if x["id"] == piece_id), None)
	meta = {"m": r["m"], "confianca": r["confidence"], "fit_version": r["version"], "margem": r.get("margin")}
	if c is None:
		meta.update(rank=None, custo=None, nota="fora do ranking (custo infinito)")
	else:
		meta.update(rank=c["rank"], custo=c["J"], theta_deg=c["theta_deg"])
	return meta


def relot(pr, scan_ids, lote, *, overlays: bool = True, numbers=None) -> dict:
	"""Move ``scan_ids`` to bag ``lote`` (renumbered), save, rewrite their overlays.

	``numbers`` ``{piece_id: n}``: these numbers instead of the renumbering (the GUI's undo, 2026-11-30;
	:meth:`src.projeto.state.Project.set_lote`). The CLI never passes it.

	Returns ``{event, numbers: {pid: (old_lote, old_n, new_lote, new_n)}, overlays, invariants}``
	or ``{'error': str}`` (nothing logged).
	"""
	from src.leitura.ingest import write_overlay
	old = {p.id: (p.lote, p.n_no_lote) for p in pr.pieces.values() if p.scan_id in set(scan_ids)}
	try:
		ev = pr.set_lote(scan_ids, lote, renumber=True, numbers=numbers)
	except ValueError as e:
		return {"error": str(e)}
	pr.save()
	paths, errs = [], []
	if overlays:
		for sid in ev["scan_ids"]:
			try:
				paths.append(write_overlay(pr, sid))
			except ValueError as e:
				errs.append(f"overlay {sid}: {e}")
	nums = {pid: (*old[pid], pr.piece(pid).lote, pr.piece(pid).n_no_lote) for pid in sorted(old)}
	return {"event": ev, "numbers": nums, "overlays": paths, "overlay_errors": errs,
			"invariants": pr.check_invariants(disk=True)}


def main(argv=None) -> int:
	from src.leitura.ingest import add_project_args, open_project
	ap = argparse.ArgumentParser(prog="python -m src.projeto.confirm", description="Confirma/rejeita uma sugestão.")
	ap.add_argument("piece_id", nargs="?", default=None)
	g = ap.add_mutually_exclusive_group(required=True)
	g.add_argument("--cell", nargs=2, type=int, metavar=("L", "C"))
	g.add_argument("--unplace", action="store_true", help="retira a peça colocada (volta a solta; a célula ao estado anterior)")
	g.add_argument("--reject", action="store_true")
	g.add_argument("--position-known", nargs=2, type=int, metavar=("L", "C"))
	g.add_argument("--anchor", nargs=3, metavar=("G", "L", "C"))
	g.add_argument("--unanchor", metavar="G")
	g.add_argument("--discard", action="store_true")
	g.add_argument("--desfazer-descarte", action="store_true", help="desfaz o --discard (a peça volta ao estado de antes)")
	g.add_argument("--relot", nargs="+", metavar="S", help="scans (folhas) a mudar de lote; exige --lote")
	g.add_argument("--cheia", nargs="+", metavar="L,C", help="células que o utilizador diz estarem montadas")
	g.add_argument("--vazia", nargs="+", metavar="L,C", help="células que o utilizador diz estarem vazias")
	g.add_argument("--pose", nargs=3, type=float, metavar=("THETA", "DX", "DY"),
				   help="pose manual da peça colocada: graus (sentido dos ponteiros no ecrã), dx e dy em mm (y para baixo)")
	g.add_argument("--mesma", metavar="P", help="a peça é um segundo scan da peça P (same_as)")
	g.add_argument("--mesma-desfazer", action="store_true", help="desfaz o «segundo scan de» da peça")
	g.add_argument("--pose-repor", action="store_true", help="retira a pose manual (volta ao registo automático)")
	g.add_argument("--rodar", type=int, choices=(90, 180, 270), metavar="GRAUS",
				   help="a peça colocada está no lugar certo mas rodada: roda-a GRAUS (90, 180 ou 270)")
	g.add_argument("--rodar-desfazer", action="store_true", help="desfaz a última --rodar da peça")
	g.add_argument("--buraco", nargs=2, type=int, metavar=("L", "C"),
				   help="M11: coloca a peça no buraco (L, C) a partir da lista «candidatas para este buraco» (rank/custo/margem/confiança do src.encaixe.fit)")
	g.add_argument("--buraco-rejeitar", nargs=2, type=int, metavar=("L", "C"), help="M11: a peça não encaixa no buraco (L, C)")
	ap.add_argument("--lote", type=int, default=None, help="lote de destino de --relot")
	ap.add_argument("--origin", default=None, help="gemeo | par | borda | buraco | gt | manual (omissão: a da lista)")
	ap.add_argument("--theta", type=float, default=None, metavar="DEG",
					help="com --cell: pose no tabuleiro (graus, sentido dos ponteiros no ecrã) quando a lista não a tem")
	ap.add_argument("--rot", type=int, default=0)
	ap.add_argument("--mirror", action="store_true")
	ap.add_argument("--reason", default="")
	ap.add_argument("--nota", default="", help="nota da pose manual (--pose) ou do --mesma/--mesma-desfazer")
	ap.add_argument("--no-image", action="store_true")
	ap.add_argument("--no-requery", action="store_true")
	add_project_args(ap)
	args = ap.parse_args(argv)
	from src.projeto import activity
	activity.setup(console=True)
	if args.relot:
		if args.lote is None:
			print("erro: --relot exige --lote N")
			return 1
		pr = open_project(args)
		r = relot(pr, args.relot, args.lote)
		if "error" in r:
			print(f"erro: {r['error']}")
			return 1
		for sid in r["event"]["scan_ids"]:
			ns = [v[3] for pid, v in r["numbers"].items() if pr.piece(pid).scan_id == sid]
			print(f"{sid} -> lote {args.lote}: {len(ns)} peças #{min(ns)}-{max(ns)}" if ns else f"{sid}: sem peças")
		for pid, (l0, n0, l1, n1) in r["numbers"].items():
			print(f"  {pid}: lote {l0} #{n0} -> lote {l1} #{n1}")
		for pth in r["overlays"]:
			print(f"overlay: {pth}")
		for e in r["overlay_errors"]:
			print(f"AVISO: {e}")
		if r["invariants"]:
			print("INVARIANTES VIOLADAS: " + "; ".join(r["invariants"]))
			return 1
		print("fetch.md/fetch.json ainda têm os números antigos: corre `python -m src.encaixe.query` para os atualizar")
		return 0
	needs_piece = (args.cell or args.unplace or args.reject or args.position_known or args.discard or args.desfazer_descarte or args.pose
				   or args.pose_repor or args.mesma or args.mesma_desfazer or args.rodar or args.rodar_desfazer)
	if needs_piece and not args.piece_id:
		print("erro: falta o id da peça")
		return 1
	if args.theta is not None and not args.cell:
		print("erro: --theta só se usa com --cell")
		return 1
	try:
		full = parse_cells(args.cheia) if args.cheia else None
		empty = parse_cells(args.vazia) if args.vazia else None
	except ValueError as e:
		print(f"erro: {e}")
		return 1
	try:
		pr = open_project(args)
		hole = hole_rej = None
		if args.buraco or args.buraco_rejeitar:
			hc = tuple(args.buraco or args.buraco_rejeitar)
			meta = _hole_meta_for(pr, args.piece_id, hc)
			if "error" in meta:
				print(f"erro: {meta['error']}")
				return 1
			if args.buraco:
				hole = (hc, meta)
			else:
				hole_rej = (hc, meta)
		r = confirm(pr, args.piece_id, cell=args.cell, origin=args.origin, reject=args.reject, hole=hole, hole_reject=hole_rej,
					position_known=args.position_known, anchor=args.anchor, rot=args.rot, mirror=args.mirror,
					unanchor=args.unanchor, discard=args.discard, reason=args.reason, cell_full=full, cell_empty=empty,
					requery=not args.no_requery, use_image=not args.no_image, unplace=args.unplace, theta_deg=args.theta,
					pose=args.pose, pose_repor=args.pose_repor, nota=args.nota, same_as=args.mesma,
					same_as_undo=args.mesma_desfazer, undiscard=args.desfazer_descarte, rotate=args.rodar,
					unrotate=args.rodar_desfazer)
	except ImportError as e:
		print(f"aplicado, mas a nova consulta falhou: {e}")
		return 1
	if "error" in r:
		print(f"erro: {r['error']}")
		return 1
	for m in r["messages"]:
		print(m)
	if (args.cell or args.unplace or args.position_known or args.anchor or args.unanchor or args.pose or args.pose_repor or args.buraco
			or args.rodar or args.rodar_desfazer):
		from src.encaixe.consistency import suspects_lines   # orientation check of the changed area (read-only, never blocks)
		print("\n".join(suspects_lines(pr, r["affected_cells"])))
	if r["invariants"]:
		print("INVARIANTES VIOLADAS: " + "; ".join(r["invariants"]))
		return 1
	if not args.no_requery:
		from src.encaixe.query import print_summary
		print(f"reconsulta: células {r['affected_cells']}, peças {r['affected_pieces']}")
		print_summary(pr, r["entries"])
	return 0


if __name__ == "__main__":
	sys.exit(main())
