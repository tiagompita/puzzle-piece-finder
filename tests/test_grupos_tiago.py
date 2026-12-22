"""Grupos montados pelo Tiago entre peças soltas (F4b, ronda 2026-12-01): o estado.

Sintético (perfil 8 x 6 rot180 de ``tests/test_mesa.py``). Cobre: ``section_registered`` com ``rot_local`` /
``proposta`` / ``fonte`` (e o legado sem esses campos igual ao de antes), peças já ``colocada`` que entram no grupo sem
mudar de estado, ``section_dissolved`` (o desfazer de «Tenho assim»: replay igual ao de antes), «Não tenho»
(``group_proposal_declined``) e o seu desfazer (``group_proposal_restored``), e «Tirar do lugar» de uma peça de um
grupo solto (volta ao grupo).
"""

import pytest

from src.projeto import mesa
from src.projeto.state import Project, StateError, _replay_model, read_log
from test_mesa import _add, proj  # noqa: F401 - fixtures


def _replay(pr):
	return _replay_model(read_log(pr.log_path), pr.profile)


def _snap(pr):
	m = _replay(pr)
	return m.pieces_state(), m.board.to_dict(), sorted(m.sections), dict(m.propostas_recusadas)


def test_legacy_section_dict_has_no_new_keys(proj):
	a, b = _add(proj, 2)
	gid = proj.register_section(None, "blocos", {a: (0, 0), b: (0, 1)})
	ev = proj.events()[-1]
	assert set(ev["section"]) == {"id", "scan_id", "kind", "cells_local", "anchor", "candidates", "notes"}
	assert proj.sections[gid].rot_local == {}


def test_register_with_rot_local_and_dissolve_round_trip(proj):
	a, b, c = _add(proj, 3)
	before = _snap(proj)
	gid = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 2}, proposta="Q01",
								fonte="tiago")
	s = proj.sections[gid]
	assert s.rot_local == {a: 0, b: 2} and s.proposta == "Q01" and s.fonte == "tiago"
	assert proj.piece(a).estado == "em_seccao" and proj.piece(a).seccao_id == gid
	assert _replay(proj).sections[gid].rot_local == {a: 0, b: 2}
	ev = proj.dissolve_section(gid)
	assert ev["action"] == "section_dissolved" and ev["desfaz"] is True
	assert gid not in proj.sections
	assert proj.piece(a).estado == "solta" and proj.piece(a).seccao_id is None
	assert _snap(proj) == before
	assert proj.check_invariants() == []


def test_rot_local_must_cover_the_cells(proj):
	a, b = _add(proj, 2)
	with pytest.raises(StateError):
		proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0})
	with pytest.raises(StateError):
		proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 5})


def test_placed_piece_enters_and_keeps_its_cell(proj):
	a, b = _add(proj, 2)
	proj.place(a, (3, 3), theta_deg=0.0)
	with pytest.raises(StateError):
		proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0})
	gid = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago",
								aceitar_colocadas=True)
	assert proj.piece(a).estado == "colocada" and proj.piece(a).celula == (3, 3) and proj.piece(a).seccao_id == gid
	assert proj.piece(b).estado == "em_seccao"
	assert proj.check_invariants() == []
	proj.dissolve_section(gid)
	assert proj.piece(a).estado == "colocada" and proj.piece(a).seccao_id is None
	assert proj.piece(b).estado == "solta"


def test_piece_in_another_section_refused(proj):
	a, b, c = _add(proj, 3)
	proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago")
	with pytest.raises(StateError):
		proj.register_section(None, "seccao", {b: (0, 0), c: (0, 1)}, rot_local={b: 0, c: 0}, fonte="tiago")


def test_dissolve_anchored_refused(proj):
	a, b = _add(proj, 2)
	gid = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago")
	proj.anchor_section(gid, 2, 2, 0)
	with pytest.raises(StateError):
		proj.dissolve_section(gid)
	proj.unanchor_section(gid)
	proj.dissolve_section(gid)
	assert proj.check_invariants() == []


def test_decline_and_restore(proj):
	a, b = _add(proj, 2)
	before = _snap(proj)
	proj.decline_proposal("Q03", [a, b])
	assert proj.model.propostas_recusadas == {"Q03": [a, b]}
	assert _replay(proj).propostas_recusadas == {"Q03": [a, b]}
	proj.restore_proposal("Q03")
	assert proj.model.propostas_recusadas == {}
	assert _snap(proj) == before
	with pytest.raises(StateError):
		proj.restore_proposal("Q03")


def test_unplace_member_of_loose_tiago_group_goes_back_to_the_group(proj):
	a, b = _add(proj, 2)
	proj.place(a, (3, 3), theta_deg=0.0)
	gid = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago",
								aceitar_colocadas=True)
	proj.unplace(a)
	assert proj.piece(a).estado == "em_seccao" and proj.piece(a).seccao_id == gid
	assert mesa.is_loose(proj, gid)
	assert proj.check_invariants() == []


def test_group_with_every_member_placed_is_not_loose(proj):
	a, b = _add(proj, 2)
	proj.place(a, (3, 3), theta_deg=0.0)
	proj.place(b, (3, 4), theta_deg=0.0)
	gid = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago",
								aceitar_colocadas=True)
	assert not mesa.is_loose(proj, gid)


def test_check_position_allows_the_members_own_placed_cell(proj):
	a, b, x = _add(proj, 3)
	proj.place(a, (3, 3), theta_deg=0.0)
	gid = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago",
								aceitar_colocadas=True)
	assert mesa.check_position(proj, gid, 3, 3, 0) is None
	assert mesa.check_position(proj, gid, 3, 2, 0)["motivo"] == "colocada"      # a's cell under b: refused
	proj.place(x, (5, 5), theta_deg=0.0)
	assert mesa.check_position(proj, gid, 5, 4, 0)["motivo"] == "colocada"


def test_invariants_of_the_groups(proj):
	a, b, c = _add(proj, 3)
	g1 = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago")
	g2 = proj.register_section(None, "seccao", {c: (0, 0)}, rot_local={c: 0}, fonte="tiago")
	assert proj.check_invariants() == []
	proj.sections[g1].rot_local.pop(b)                      # broken by hand
	assert any("rot_local" in e for e in proj.check_invariants())
	proj.sections[g1].rot_local[b] = 0
	proj.sections[g2].cells_local[a] = (0, 1)               # a in two groups
	errs = proj.check_invariants()
	assert any("em dois grupos" in e for e in errs)


# ---------------------------------------------------------------- pose per piece (pieces of different sheets)
def _rot_shape(deg):
	import numpy as np
	from src.leitura.shape import analyse
	from test_mesa import MMPP
	t = np.radians(deg)
	R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
	pts = np.array([[0, 0], [220, 0], [220, 210], [0, 210]], float) - [110, 105]
	return analyse((pts @ R.T + [400, 400]).astype(np.int32), MMPP)


def _facing_ok(sh, theta, rot):
	"""Side k of ``sh`` turned by ``theta`` faces DIRS[(k - rot) % 4]."""
	import numpy as np
	from src.imagem.locate import body_center_mm, wrap_deg
	from src.desenho.render import DIRS, _LAYOUT_NORMAL
	ctr = body_center_mm(sh)
	for k, sd in enumerate(sh.sides):
		v = 0.5 * (np.asarray(sd.p0_mm) + np.asarray(sd.p1_mm)) - ctr
		a = float(np.degrees(np.arctan2(v[1], v[0])))
		if abs(float(wrap_deg(a + theta - _LAYOUT_NORMAL[DIRS[(k - rot) % 4]]))) > 3.0:
			return False
	return True


def test_group_theta_uses_rot_local_for_pieces_of_different_sheets(tmp_path):
	from src.encaixe import grupos as GR
	from src.desenho import render
	from test_mesa import _profile_path
	pr = Project.create(str(tmp_path / "proj"), _profile_path(tmp_path))
	s1 = pr.add_scan(None, dpi=300, lote=1)
	s2 = pr.add_scan(None, dpi=300, lote=2)
	a = pr.add_piece(s1, {"index_in_scan": 0, "n_no_lote": 1, "shape": _rot_shape(0)})
	b = pr.add_piece(s2, {"index_in_scan": 0, "n_no_lote": 1, "shape": _rot_shape(37)})
	gid = pr.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 1, b: 3}, fonte="tiago")
	for rot in (0, 90, 180, 270):
		q = rot // 90
		for pid, rl in ((a, 1), (b, 3)):
			th = GR.group_theta(pr, pid, rot)
			assert _facing_ok(pr.shape(pid), th, (rl - q) % 4), (pid, rot, th)
	pr.anchor_section(gid, 2, 2, 90)
	for pid, rl in ((a, 1), (b, 3)):
		assert render.initial_theta(pr, pid) == pytest.approx(GR.group_theta(pr, pid, 90))


def test_legacy_group_theta_unchanged(proj):
	from src.encaixe import grupos as GR
	from src.imagem.locate import body_beta_deg, wrap_deg
	from src.desenho.render import _section_rotation
	a, b = _add(proj, 2)
	proj.register_section(None, "blocos", {a: (0, 0), b: (0, 1)})
	srot = _section_rotation(proj, proj.piece(a).seccao_id, {})
	for rot in (0, 90, 270):
		want = float(srot + wrap_deg(body_beta_deg(proj.shape(a)) - srot) + rot)
		assert GR.group_theta(proj, a, rot) == want


# ---------------------------------------------------------------- the answers (src.projeto.confirm, grupo=)
def _write_props(pr, pids):
	import json
	a, b, c, d = pids
	prop = {"id": "Q11", "quadrados": [11], "margem": 1.02, "pecas": [
		{"peca": a, "saco": 1, "n_no_saco": 1, "linha": 0, "coluna": 0, "rot": 0},
		{"peca": b, "saco": 1, "n_no_saco": 2, "linha": 0, "coluna": 1, "rot": 0},
		{"peca": c, "saco": 1, "n_no_saco": 3, "linha": 1, "coluna": 0, "rot": 0},
		{"peca": d, "saco": 1, "n_no_saco": 4, "linha": 1, "coluna": 1, "rot": 0}]}
	with open(pr.p("grupos_propostos.json"), "w", encoding="utf-8") as f:
		json.dump({"versao": 1, "propostas": [prop]}, f)
	return prop


def test_answers_round_trip(proj):
	from src.projeto.confirm import confirm
	pids = _add(proj, 4)
	_write_props(proj, pids)
	before = _snap(proj)
	r = confirm(proj, grupo={"acao": "tenho", "proposta": "Q11"}, requery=False)
	assert "error" not in r, r
	gid = r["grupo"]["gid"]
	assert proj.sections[gid].proposta == "Q11" and set(proj.sections[gid].cells_local) == set(pids)
	assert all(proj.piece(x).estado == "em_seccao" for x in pids)
	assert r["grupo"]["inversa"] == {"acao": "grupo", "grupo": {"acao": "dissolver", "sections": [gid], "recusa": None,
													 "proposta": "Q11", "marcadas": pids}}
	assert "error" in confirm(proj, grupo={"acao": "tenho", "proposta": "Q11"}, requery=False)
	r2 = confirm(proj, grupo={"acao": "dissolver", "section": gid}, requery=False)
	assert "error" not in r2
	assert _snap(proj) == before
	r3 = confirm(proj, grupo={"acao": "nao_tenho", "proposta": "Q11"}, requery=False)
	assert proj.model.propostas_recusadas == {"Q11": pids}
	confirm(proj, **{"grupo": r3["grupo"]["inversa"]["grupo"]}, requery=False)
	assert _snap(proj) == before
	bad = confirm(proj, grupo={"acao": "diferente", "proposta": "Q11", "pecas": [pids[0], pids[3]]}, requery=False)
	assert "duas" in bad["error"]
	r4 = confirm(proj, grupo={"acao": "diferente", "proposta": "Q11", "pecas": [pids[1], pids[3]]}, requery=False)
	assert proj.sections[r4["grupo"]["gid"]].cells_local == {pids[1]: (0, 0), pids[3]: (1, 0)}
	assert proj.piece(pids[0]).estado == "solta"
	assert proj.check_invariants() == []


def test_placed_by_hand_then_tenho_assim(proj):
	"""P1284 placed with «Pôr uma peça aqui» before the confirmation: the group takes it as placed, no conflict, no
	duplicate, and the implied anchor is its cell; «Fixar» there places only the other three."""
	from src.encaixe import grupos as GR
	from src.projeto.confirm import confirm
	pids = _add(proj, 4)
	a, b, c, d = pids
	_write_props(proj, pids)
	th = GR.group_theta  # noqa: F841 - documentation: the pose rule
	proj.place(c, (4, 3), theta_deg=None)
	r = confirm(proj, grupo={"acao": "tenho", "proposta": "Q11"}, requery=False)
	gid = r["grupo"]["gid"]
	assert proj.piece(c).estado == "colocada" and proj.piece(c).celula == (4, 3)
	pos = {"l0": 3, "c0": 3, "rot": 0}
	assert GR.valid(proj, gid, pos) is None
	ev = proj.anchor_section(gid, 3, 3, 0)
	assert sorted(pl["piece"] for pl in ev["placements"]) == sorted([a, b, d]) and ev["conflicts"] == []
	cells = [p.celula for p in proj.pieces.values() if p.estado == "colocada"]
	assert len(cells) == len(set(cells)) == 4
	assert proj.check_invariants() == []


def test_implied_anchor_from_placed_members(proj):
	from src.encaixe import grupos as GR
	from src.projeto.confirm import confirm
	from src.desenho.render import layout_theta
	pids = _add(proj, 4)
	a, b, c, d = pids
	_write_props(proj, pids)
	# c at local (1, 0) with rot_local 0; the group turned 90° puts (1, 0) at offset (0, -1)
	proj.place(c, (4, 3), theta_deg=layout_theta(proj.shape(c), (0 - 1) % 4))
	gid = confirm(proj, grupo={"acao": "tenho", "proposta": "Q11"}, requery=False)["grupo"]["gid"]
	ia = GR.implied_anchor(proj, gid)
	assert (ia["l0"], ia["c0"], ia["rot"], ia["pecas"]) == (4, 4, 90, [c])
	assert GR.valid(proj, gid, ia) is None
	confirm(proj, grupo={"acao": "dissolver", "section": gid}, requery=False)
	proj.place(b, (2, 2), theta_deg=layout_theta(proj.shape(b), 0))      # b somewhere else: disagreement
	gid = confirm(proj, grupo={"acao": "tenho", "proposta": "Q11"}, requery=False)["grupo"]["gid"]
	ia = GR.implied_anchor(proj, gid)
	assert "error" in ia and ia["desacordo"] in (b, c)


def test_pool_keeps_the_members_of_user_groups_as_individuals(proj):
	from src.encaixe import fit as F
	a, b, c, d, e = _add(proj, 5)
	before = F.pool_ids(proj)
	assert before == sorted([a, b, c, d, e])
	g2 = proj.register_section(None, "blocos", {d: (0, 0), e: (0, 1)})               # legacy: in the pool too (2026-12-11)
	gid = proj.register_section(None, "seccao", {a: (0, 0), b: (0, 1)}, rot_local={a: 0, b: 0}, fonte="tiago")
	assert F.pool_ids(proj) == sorted([a, b, c, d, e])
	proj.anchor_section(gid, 2, 2, 0)
	assert F.pool_ids(proj) == sorted([c, d, e])
	proj.anchor_section(g2, 3, 2, 0)
	assert F.pool_ids(proj) == [c]
