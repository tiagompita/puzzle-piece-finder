"""Tests for :mod:`src.projeto.state` (M12 minimum) and the CLIs ingest / photo / query / confirm.

Fast, synthetic: a 6 x 4 rot180 profile written to ``tmp_path``; ``src.encaixe.twin`` and
``src.imagem.locate`` are replaced by stubs in ``sys.modules`` (the real modules belong to another
milestone), so ``run_query`` / ``confirm`` are tested for orchestration only.
"""

import json
import os
import sys
import types
from dataclasses import dataclass

import numpy as np
import pytest
from PIL import Image

from src.projeto.profile import PuzzleProfile
from src.leitura.shape import analyse
from src.projeto.state import Board, Photo, Project, StateError, replay

MMPP = 25.4 / 300


# ---------------------------------------------------------------- fixtures / helpers
def _profile_path(tmp_path, cols=6, rows=4):
    pp = tmp_path / "puzzle.json"
    PuzzleProfile(id="t", grid={"cols": cols, "rows": rows}, symmetry={"type": "rot180"}).save(str(pp))
    return str(pp)


@pytest.fixture
def proj(tmp_path):
    return Project.create(str(tmp_path / "proj"), _profile_path(tmp_path))


_RECT = analyse(np.array([[0, 0], [220, 0], [220, 210], [0, 210]]) , MMPP)


def _add(pr, n, lote=1, n_flat=None, cls=None):
    sid = pr.add_scan(None, dpi=300, lote=lote)
    ids = []
    for i in range(n):
        d = {"index_in_scan": i, "n_no_lote": i + 1, "shape": _RECT}
        if n_flat is not None:
            d.update(n_flat=n_flat, cls=cls)
        ids.append(pr.add_piece(sid, d))
    return ids


def _ok(pr):
    assert pr.check_invariants() == []


def _photo(pr, full=(), empty_all=True):
    m = [[0 if empty_all else -1] * pr.profile.cols for _ in range(pr.profile.rows)]
    for l, c in full:
        m[l - 1][c - 1] = 1
    return Photo(id=None, file="foto.jpg", map=m)


# ---------------------------------------------------------------- model
def test_round_trip_and_replay(proj):
    pr = proj
    a, b, c, d, e = _add(pr, 5)
    _ok(pr)
    pr.place(a, (1, 1), origin="manual", theta_deg=90.0)
    _ok(pr)
    pr.set_position_known(b, (2, 2), origin="gt")
    _ok(pr)
    t = pr.register_pair(c, d, d1=0.3, margin=2.0, image={"dE": 10.0}, cells=[{"cell": [1, 3], "score": 1, "rank": 1}])
    _ok(pr)
    g = pr.register_section(None, "blocos", {e: (0, 0)}, candidates=[{"cell0": [4, 6], "rot": 0}])
    _ok(pr)
    pr.anchor_section(g, 4, 6, rot=0)
    _ok(pr)
    w = pr.register_photo(_photo(pr, full=[(1, 1), (3, 3), (4, 6)]))
    assert w == []
    _ok(pr)
    pr.reject_pair(t)
    _ok(pr)
    pr.save()
    assert pr.check_invariants(disk=True) == []

    q = Project.open(pr.path)
    assert q.board == pr.board
    assert {k: v.to_dict() for k, v in q.pieces.items()} == {k: v.to_dict() for k, v in pr.pieces.items()}
    assert {k: v.to_dict() for k, v in q.pairs.items()} == {k: v.to_dict() for k, v in pr.pairs.items()}
    assert {k: v.to_dict() for k, v in q.sections.items()} == {k: v.to_dict() for k, v in pr.sections.items()}
    assert q.meta["next_ids"] == pr.meta["next_ids"]
    assert q.last_photo().map == pr.last_photo().map
    rb, rp = replay(q.log_path, q.profile)
    assert rb == q.board and rp == q.model.pieces_state()
    assert q.check_invariants(disk=True) == []
    # shapes come back from the npz
    sh = q.shape(a)
    assert sh is not None and sh.cls == _RECT.cls and np.allclose(sh.z, _RECT.z)
    # states
    assert q.piece(a).estado == "colocada" and q.piece(a).celula == (1, 1) and q.piece(a).theta_deg == 90.0
    assert q.piece(b).estado == "posicao_conhecida"
    assert q.piece(c).estado == "solta" and q.pairs[t].estado == "rejeitado"
    assert q.board[(4, 6)] == {"estado": "colocada", "peca_id": e, "fonte": "legado_scan", "foto_id": None}
    assert q.board[(3, 3)]["estado"] == "ocupada_legado"
    # ids are never reused
    f = _add(q, 1)[0]
    assert int(f[1:]) == 6


def test_place_errors_and_unplace(proj):
    a, b = _add(proj, 2)
    proj.place(a, (2, 3))
    with pytest.raises(StateError):
        proj.place(b, (2, 3))
    with pytest.raises(StateError):
        proj.place(a, (1, 1))          # already placed
    with pytest.raises(StateError):
        proj.place(b, (9, 9))          # outside the grid
    _ok(proj)
    # place over ocupada_legado upgrades it; unplace restores it
    proj.register_photo(_photo(proj, full=[(1, 1), (2, 3)]))
    proj.place(b, (1, 1))
    assert proj.board[(1, 1)]["estado"] == "colocada"
    proj.unplace(b)
    assert proj.board[(1, 1)]["estado"] == "ocupada_legado" and proj.piece(b).estado == "solta"
    _ok(proj)


def test_pending_twins(proj):
    a, b = _add(proj, 2)
    assert proj.pending_twins() == []
    proj.place(a, (1, 2))
    pt = proj.pending_twins()
    assert [(p.id, cell) for p, cell in pt] == [(a, (4, 5))]
    proj.place(b, (4, 5))
    assert proj.pending_twins() == []
    _ok(proj)


def test_register_photo_reconciles(proj):
    a, b = _add(proj, 2)
    proj.place(a, (2, 2))
    proj.set_position_known(b, (3, 4))
    assert proj.placeable_known_positions() == []
    # (1,1) full without log -> ocupada_legado; (2,2) placed but empty -> warning; (3,3) full in the photo
    # only: drawn, but not a neighbour (doubt policy) -> b not placeable yet
    w = proj.register_photo(_photo(proj, full=[(1, 1), (3, 3)]))
    assert proj.board[(1, 1)]["estado"] == "ocupada_legado" and proj.board[(1, 1)]["fonte"] == "foto"
    assert proj.board[(2, 2)]["estado"] == "colocada"
    assert len(w) == 1 and "(2,2)" in w[0]
    assert [e for e in proj.events() if e["action"] == "position_placeable"] == []
    assert proj.placeable_known_positions() == []
    # Tiago confirms (3,3) is assembled -> b placeable
    proj.mark_cell_full((3, 3))
    ev = [e for e in proj.events() if e["action"] == "position_placeable"]
    assert [(e["piece"], tuple(e["cell"])) for e in ev] == [(b, (3, 4))]
    assert [(p.id, c) for p, c in proj.placeable_known_positions()] == [(b, (3, 4))]
    # second photo: (1,1) empty -> cleared back to vazia; (3,3) empty too, but the user's word prevails
    w = proj.register_photo(_photo(proj, full=[]))
    assert proj.board[(1, 1)]["estado"] == "vazia"
    assert proj.board[(3, 3)] == {"estado": "ocupada_legado", "peca_id": None, "fonte": "tiago", "foto_id": None}
    assert any("(3,3)" in x and "utilizador" in x for x in w)
    assert len([e for e in proj.events() if e["action"] == "position_placeable"]) == 1  # no repeat
    _ok(proj)


def test_photo_only_cell_does_not_block_twin_nor_count_as_neighbour(proj):
    a, b = _add(proj, 2)
    proj.place(a, (1, 2))                          # twin cell (4, 5) under rot180 on 6 x 4
    proj.register_photo(_photo(proj, full=[(4, 5), (3, 2)], empty_all=False))
    assert proj.board[(4, 5)]["estado"] == "ocupada_legado" and proj.board.unconfirmed((4, 5))
    assert not proj.board.occupied((4, 5))
    # photo only -> the twin is still pending; (3,2) does not count as a neighbour
    assert [(p.id, c) for p, c in proj.pending_twins()] == [(a, (4, 5))]
    assert proj.board.n_occupied_neighbours((3, 3)) == 0
    assert (4, 5) in proj.missing_border_cells()
    # the user marks both full -> twin blocked, neighbour counted, border no longer missing
    proj.mark_cell_full((4, 5))
    proj.mark_cell_full((3, 2))
    assert proj.board.occupied((4, 5)) and proj.board[(4, 5)]["fonte"] == "tiago"
    assert proj.pending_twins() == []
    assert proj.board.n_occupied_neighbours((3, 3)) == 1
    assert (4, 5) not in proj.missing_border_cells()
    assert proj.hint_cells() == [(3, 2), (4, 5)]
    st = proj.stats()
    assert st["celulas_pista"] == 2 and st["celulas_so_foto"] == 0 and st["celulas_ocupadas"] == 3
    # idempotent; placing a piece over a hint cell is allowed and unplace restores the hint
    assert proj.mark_cell_full((4, 5))["action"] == "noop"
    proj.place(b, (4, 5))
    with pytest.raises(StateError):
        proj.mark_cell_full((4, 5))
    with pytest.raises(StateError):
        proj.mark_cell_empty((4, 5))
    proj.unplace(b)
    assert proj.board[(4, 5)]["fonte"] == "tiago" and proj.board[(4, 5)]["estado"] == "ocupada_legado"
    # cleared by the user -> vazia/tiago, a later photo does not refill it
    proj.mark_cell_empty((3, 2))
    proj.register_photo(_photo(proj, full=[(3, 2)]))
    assert proj.board[(3, 2)] == {"estado": "vazia", "peca_id": None, "fonte": "tiago", "foto_id": None}
    _ok(proj)
    # replay round-trip (fresh open)
    q = Project.open(proj.path)
    assert q.board == proj.board and q.hint_cells() == [(4, 5)]
    assert q.check_invariants() == []


def test_invariant_rejects_foreign_ocupada_legado_source(proj):
    proj.mark_cell_full((2, 2))
    _ok(proj)
    proj.board[(2, 2)]["fonte"] = "log"            # corrupt the in-memory view
    errs = proj.check_invariants()
    assert any("ocupada_legado com fonte" in e for e in errs)


def test_anchor_and_unanchor_section(proj):
    a, b, c, x = _add(proj, 4)
    proj.place(x, (2, 3))
    g = proj.register_section(None, "montado", {a: (0, 0), b: (0, 1), c: (1, 0)})
    assert {proj.piece(i).estado for i in (a, b, c)} == {"em_seccao"}
    # rot 90 clockwise: (0,1) -> (1,0), (1,0) -> (0,-1)
    ev = proj.anchor_section(g, 1, 3, rot=90, fonte="manual", confianca=0.9)
    assert proj.piece(a).celula == (1, 3) and proj.piece(c).celula == (1, 2)
    assert [cf["piece"] for cf in ev["conflicts"]] == [b]            # (2,3) already holds x
    assert proj.piece(b).estado == "em_seccao"
    assert proj.board[(1, 3)]["fonte"] == "legado_scan"
    _ok(proj)
    proj.unanchor_section(g)
    assert {proj.piece(i).estado for i in (a, b, c)} == {"em_seccao"}
    assert proj.board[(1, 3)]["estado"] == "vazia" and proj.board[(2, 3)]["peca_id"] == x
    assert not proj.sections[g].anchor["anchored"]
    _ok(proj)


def test_missing_border_cells_and_holes(proj):
    pr = proj
    border = pr.missing_border_cells()
    assert len(border) == 6 * 4 - 4 * 2          # 16 border cells on a 6x4 grid
    assert (2, 2) not in border
    full = [lc for lc in border if lc != (1, 4)] + [(2, 2)]
    pr.register_photo(_photo(pr, full=full))
    assert pr.missing_border_cells() == border         # photo only: still missing (doubt policy)
    assert pr.holes() == []
    for lc in full:
        pr.mark_cell_full(lc)
    assert pr.missing_border_cells() == [(1, 4)]
    assert (2, 3) in pr.holes() and (1, 4) in pr.holes()
    _ok(pr)


def test_stats_p_twin_placed(proj):
    a, b, c = _add(proj, 3)
    proj.place(a, (1, 1))
    proj.place(b, (2, 2))
    proj.place(c, (4, 6))                       # twin of (1,1): not pending
    st = proj.stats()
    assert st["gemeas_pendentes"] == 1 and st["n_por_colocar"] == 24 - 3
    assert st["p_twin_placed"] == pytest.approx(1 / 21)
    assert "1 / 21" in st["p_twin_placed_formula"]
    assert st["por_estado"]["colocada"] == 3


def test_board_dict_round_trip(tmp_path):
    p = PuzzleProfile.load(_profile_path(tmp_path))
    b = Board.empty(p)
    b.set((1, 2), {"estado": "colocada", "peca_id": "P0001", "fonte": "log"})
    assert Board.from_dict(json.loads(json.dumps(b.to_dict()))) == b
    assert b != Board.empty(p)


# ---------------------------------------------------------------- query / confirm with stubs
@dataclass
class _Item:
    id: str
    shape: object
    rgba: object
    theta_deg: object
    cell: object
    mm_per_px: object = None
    scores: object = None


class _Stub:
    """find_twin: twins given by ``twin_of`` (symmetric); everything else 'sem'."""

    def __init__(self, twin_of):
        self.twin_of = dict(twin_of)
        self.twin_of.update({v: k for k, v in twin_of.items()})
        self.calls = []
        self.pair_calls = 0

    def find_twin(self, query, candidates, *, profile, modality="silhueta_silhueta", art=None, topk=3):
        self.calls.append(query.id)
        want = self.twin_of.get(query.id)
        ids = [c.id for c in candidates]
        if want in ids:
            return {"candidates": [{"id": want, "d1_mm": 0.3, "phi_deg": 180.0, "chord_ok": True,
                                    "image": {"dE": 12.5, "ncc": 0.4, "pctl": 0.2}, "twin_cell": None}],
                    "decision": "aceite", "margin": 2.1, "twin_cell": None, "reasons": ["stub"]}
        return {"candidates": [], "decision": "sem", "margin": None, "twin_cell": None, "reasons": ["stub sem"]}

    def locate_pair(self, project, a, b, phi_deg, art, **kw):  # 2026-12-22: the two pictures together (src.imagem.localizar)
        self.pair_calls += 1
        return {"cells": [{"cell": [1, 3], "score": 0.5, "rank": 1}], "margem": 1.5, "theta_a": 10.0, "theta_b": -170.0,
                "coerente": True}


@pytest.fixture
def stub(monkeypatch):
    s = _Stub({})
    twin = types.ModuleType("src.encaixe.twin")
    twin.TwinItem, twin.find_twin = _Item, s.find_twin
    twin.same_shape = lambda a, b: False
    twin.LONE_PROPOSED = True      # read by query.regras_assinatura (without it these tests failed when run alone)
    loc = types.ModuleType("src.imagem.locate")

    class CellArt:
        @classmethod
        def load(cls, profile, repo_root):
            return cls()

    loc.CellArt = CellArt
    twin.shape_distances = lambda a, others: ([0.3], [180.0])
    monkeypatch.setattr("src.imagem.localizar.locate_pair", s.locate_pair)
    monkeypatch.setattr("src.imagem.localizar.pair_places", lambda project, art: None)
    monkeypatch.setattr("src.projeto.profile.PuzzleProfile.zone_locate", lambda self, z: {"margem": 1.1, "certa": 1.2, "razao": None})
    loc.piece_mean_lab = lambda rgba: [50.0, 0.0, 0.0]
    monkeypatch.setitem(sys.modules, "src.encaixe.twin", twin)
    monkeypatch.setitem(sys.modules, "src.imagem.locate", loc)
    return s


def test_run_query_with_stubs(proj, stub):
    from src.encaixe.query import run_query
    pr = proj
    placed, t1, l1, l2, l3 = _add(pr, 5)
    pr.place(placed, (1, 2))                     # pending twin cell (4, 5)
    stub.twin_of.update({placed: t1, t1: placed, l1: l2, l2: l1})
    entries = run_query(pr)
    got = {(e["origin"], e["piece"]) for e in entries}
    assert ("gemeo", t1) in got
    assert ("par", l1) in got and ("par", l2) in got
    tw = [e for e in entries if e["origin"] == "gemeo"][0]
    assert tw["cell"] == [4, 5] and tw["decision"] == "aceite" and tw["query"] == placed
    assert [e["ordem"] for e in entries] == list(range(1, len(entries) + 1))
    assert entries[0]["origin"] == "gemeo"
    assert len(pr.pairs) == 1 and stub.pair_calls == 2          # once to register the pair, once for the place of today
    pa = {e["piece"]: e for e in entries if e["origin"] == "par"}
    assert sorted(e["cell"] for e in pa.values()) == [[1, 3], [4, 4]]       # A at the place found, B in its twin cell
    assert all(e["pose_known"] and e["pose_reason"] == "pela imagem" for e in pa.values())
    assert {pr.piece(l1).estado, pr.piece(l2).estado} == {"emparelhada"}
    md = open(pr.p("fetch.md"), encoding="utf-8").read()
    assert "| ordem | lote | nº no lote | id | célula | pose | origem | decisão | margem | ΔE | razões |" in md
    assert f"| {t1} | (4,5) | " in md and "| gemeo | aceite | 2.10 | 12.5 |" in md
    assert "p_twin_placed" in md
    assert os.path.exists(pr.p("fetch_1.jpg"))
    assert any(e["action"] == "fetch_listed" for e in pr.events())
    _ok(pr)
    # a second full run does not register the pair again
    run_query(pr)
    assert len(pr.pairs) == 1


def test_confirm_requeries_only_affected(proj, stub):
    from src.projeto.confirm import confirm
    from src.encaixe.query import run_query
    pr = proj
    p1, p2, t1, t2, x, y = _add(pr, 6)
    pr.place(p1, (1, 2))
    pr.place(p2, (2, 2))
    stub.twin_of.update({p1: t1, t1: p1})
    run_query(pr)
    n_full = len(stub.calls)
    assert n_full >= 2 + 3                        # 2 pending twins + loose<->loose queries
    # place a loose piece: only its new pending twin is re-queried (1 call)
    stub.calls.clear()
    stub.twin_of.update({x: t2, t2: x})
    r = confirm(pr, x, cell=(3, 3), origin="manual")
    assert "error" not in r and r["invariants"] == []
    assert stub.calls == [x]
    got = {(e["origin"], e["piece"], tuple(e["cell"])) for e in r["entries"] if e.get("cell")}
    assert ("gemeo", t2, (2, 4)) in got           # new proposal
    assert ("gemeo", t1, (4, 5)) in got           # kept from the previous list
    # confirming the proposal: t1 placed with origin from the list, logged as twin_confirmed
    stub.calls.clear()
    r = confirm(pr, t1, cell=(4, 5))
    assert "error" not in r
    assert any(e["action"] == "twin_confirmed" and e["piece"] == t1 for e in pr.events())
    # (4,5)'s twin (1,2) is occupied; p2's twin cell (3,5) is now a free 4-neighbour of (4,5): only that one is re-queried
    assert stub.calls == [p2]
    # reject the remaining proposal
    r = confirm(pr, t2, reject=True)
    assert "error" not in r
    assert (t2, (2, 4), "gemeo") in pr.model.rejections
    assert not any(e["piece"] == t2 for e in r["entries"])
    _ok(pr)


def test_confirm_pair_gives_partner_position(proj, stub):
    from src.projeto.confirm import confirm
    from src.encaixe.query import run_query
    pr = proj
    a, b, n1 = _add(pr, 3)
    stub.twin_of.update({a: b, b: a})
    run_query(pr)
    assert len(pr.pairs) == 1
    r = confirm(pr, a, cell=(1, 1))
    assert "error" not in r
    assert pr.piece(b).estado == "posicao_conhecida" and pr.piece(b).celula == (4, 6)
    assert list(pr.pairs.values())[0].estado == "confirmado"
    assert not any(e["piece"] == b for e in r["entries"])     # (4,6) has no occupied neighbour yet
    r = confirm(pr, n1, cell=(3, 6))
    assert any(e["origin"] == "posicao_conhecida" and e["piece"] == b and e["decision"] == "colocavel"
               for e in r["entries"])
    assert any(e["action"] == "position_placeable" and e["piece"] == b for e in pr.events())
    _ok(pr)


def _set_entry_pose(pr, pid, cell, theta):
    """Give the fetch.json entry of ``pid`` in ``cell`` a known board pose (as ``query._enrich`` does)."""
    fp = pr.p("fetch.json")
    with open(fp, encoding="utf-8") as f:
        js = json.load(f)
    hit = 0
    for e in js["entries"]:
        if e.get("piece") == pid and e.get("cell") and tuple(e["cell"]) == tuple(cell):
            e.update(theta_deg=theta, pose_known=True, phi_deg=180.0)
            hit += 1
    assert hit == 1
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(js, f)


def test_confirm_place_keeps_proposal_pose(proj, stub):
    from src.projeto.confirm import confirm
    from src.encaixe.query import run_query
    pr = proj
    placed, t1, other = _add(pr, 3)
    pr.place(placed, (1, 2))
    stub.twin_of.update({placed: t1})
    run_query(pr)
    _set_entry_pose(pr, t1, (4, 5), 91.0)
    r = confirm(pr, t1, cell=(4, 5))
    assert "error" not in r and r["invariants"] == []
    assert pr.piece(t1).theta_deg == pytest.approx(91.0)
    ev = [e for e in pr.events() if e["action"] == "placed" and e["piece"] == t1][-1]
    assert ev["theta_deg"] == pytest.approx(91.0)
    assert Project.open(pr.path).piece(t1).theta_deg == pytest.approx(91.0)      # replayed from the log
    # a proposal without a known pose places without theta (nothing invented)
    r = confirm(pr, other, cell=(2, 2), origin="manual")
    assert "error" not in r and pr.piece(other).theta_deg is None
    # unplace: the pose goes with the placement, live and on replay
    pr.unplace(t1)
    pr.save()
    assert pr.piece(t1).theta_deg is None
    assert Project.open(pr.path).piece(t1).theta_deg is None
    _ok(pr)


def test_confirm_position_known_keeps_proposal_pose(proj, stub):
    from src.projeto.confirm import confirm
    from src.encaixe.query import run_query
    pr = proj
    placed, t1 = _add(pr, 2)
    pr.place(placed, (1, 2))
    stub.twin_of.update({placed: t1})
    run_query(pr)
    _set_entry_pose(pr, t1, (4, 5), -33.5)
    r = confirm(pr, t1, position_known=(4, 5))
    assert "error" not in r
    assert pr.piece(t1).theta_deg == pytest.approx(-33.5)
    assert Project.open(pr.path).piece(t1).theta_deg == pytest.approx(-33.5)


# ---------------------------------------------------------------- ingest / photo CLI
def test_grid_order():
    from src.leitura.ingest import grid_order
    #            row 2 left        row 1 right       row 1 left       row 2 right
    bb = [(10, 300, 100, 100), (400, 20, 100, 100), (50, 0, 100, 100), (300, 320, 100, 100)]
    assert grid_order(bb) == [3, 2, 1, 4]
    assert grid_order([]) == []


def test_ingest_synthetic(tmp_path, capsys):
    from src.leitura.ingest import main
    bg = np.full((1000, 1400, 3), (40, 160, 60), np.uint8)
    rects = [(940, 310, 220, 210, (210, 170, 30)), (300, 320, 220, 210, (200, 40, 40)),
             (620, 330, 220, 210, (40, 60, 200))]
    for x, y, w, h, col in rects:
        bg[y:y + h, x:x + w] = col
    scan = tmp_path / "scan.png"
    Image.fromarray(bg).save(scan)
    proj = tmp_path / "proj"
    assert main([str(scan), "--lote", "7", "--project", str(proj), "--profile", _profile_path(tmp_path)]) == 0
    pr = Project.open(str(proj))
    ps = sorted(pr.pieces.values(), key=lambda p: p.n_no_lote)
    assert len(ps) == 3 and {p.estado for p in ps} == {"solta"}
    assert [p.n_no_lote for p in ps] == [1, 2, 3] and {p.lote for p in ps} == {7}
    assert [p.bbox[0] < 400 for p in ps] == [True, False, False]   # left to right
    for p in ps:
        assert os.path.exists(pr.p(p.crop_path))
        assert p.area_mm2 == pytest.approx(220 * 210 * MMPP ** 2, rel=0.05)
        assert not p.flags["objeto_duplo"] and pr.shape(p.id) is not None
        assert len(p.mean_lab) == 3
    assert os.path.exists(pr.p("overlays", "S0001.jpg"))
    assert pr.check_invariants(disk=True) == []
    # the same file again is ignored (sha256 already a scan of the project): same 3 pieces, «já importada»
    # (a second, different sheet of the bag continues the numbering: tests/test_ingest_multi.py)
    capsys.readouterr()
    assert main([str(scan), "--lote", "7", "--project", str(proj)]) == 0
    assert "já importada como S0001" in capsys.readouterr().out
    pr = Project.open(str(proj))
    assert sorted(p.n_no_lote for p in pr.pieces.values()) == [1, 2, 3] and len(pr.model.scans) == 1


def test_photo_from_json_cli(tmp_path):
    from src.leitura.photo import main
    pp = _profile_path(tmp_path)
    cells = [[1] * 6 for _ in range(4)]
    cells[1][1] = 0
    js = tmp_path / "occ.json"
    js.write_text(json.dumps({"celulas": cells, "fontes": ["x.jpg"]}), encoding="utf-8")
    proj = str(tmp_path / "proj")
    assert main(["--from-json", str(js), "--fix", "1,1=0", "--project", proj, "--profile", pp]) == 0
    pr = Project.open(proj)
    assert pr.board[(1, 1)]["estado"] == "vazia" and pr.board[(2, 2)]["estado"] == "vazia"
    assert pr.board[(3, 3)]["estado"] == "ocupada_legado"
    assert pr.last_photo().value(1, 1) == 0


def test_ingest_known_cells(tmp_path):
    from src.leitura.ingest import main
    bg = np.full((1000, 1400, 3), (40, 160, 60), np.uint8)
    for x, y in ((300, 320), (620, 330)):
        bg[y:y + 210, x:x + 220] = (200, 40, 40)
    scan = tmp_path / "scan.png"
    Image.fromarray(bg).save(scan)
    proj, pp = str(tmp_path / "proj"), _profile_path(tmp_path)
    pr = Project.create(proj, pp)
    pr.register_photo(_photo(pr, full=[(1, 1)]))
    pr.save()
    gt = tmp_path / "gt.json"
    gt.write_text(json.dumps({"cells": [{"index": 1, "cell": [1, 1]}, {"index": 2, "cell": [2, 2]}],
                              "theta_deg": 0}), encoding="utf-8")
    assert main([str(scan), "--lote", "1", "--project", proj, "--known-cells", str(gt)]) == 0
    pr = Project.open(proj)
    by_n = {p.n_no_lote: p for p in pr.pieces.values()}
    assert by_n[1].estado == "colocada" and by_n[1].celula == (1, 1)      # full in the last photo
    assert by_n[2].estado == "posicao_conhecida" and by_n[2].celula == (2, 2)
    assert pr.check_invariants(disk=True) == []


# ---------------------------------------------------------------- lotes (bags)
def _sheet(pr, n, lote):
    """A scan of ``lote`` whose pieces are numbered like ingest does (continuing the bag)."""
    sid = pr.add_scan(None, dpi=300, lote=lote)
    n0 = max([p.n_no_lote or 0 for p in pr.pieces.values() if p.lote == lote] or [0])
    # index_in_scan deliberately not in reading order: renumbering must follow n_no_lote
    ids = [pr.add_piece(sid, {"index_in_scan": n - 1 - i, "n_no_lote": n0 + i + 1, "shape": _RECT}) for i in range(n)]
    return sid, ids


def _nums(pr, ids):
    return [(pr.piece(p).lote, pr.piece(p).n_no_lote) for p in ids]


def test_relot_replay_and_invariants(proj):
    s1, a = _sheet(proj, 3, 1)
    s2, b = _sheet(proj, 2, 1)
    s3, c = _sheet(proj, 4, 1)
    s4, d = _sheet(proj, 1, 1)
    assert _nums(proj, a + b + c + d) == [(1, k) for k in range(1, 11)]
    proj.place(c[1], (1, 1))
    ev = proj.set_lote([s3, s4], 2)
    assert ev["action"] == "lote_changed" and ev["scan_ids"] == [s3, s4] and ev["lote"] == 2
    assert _nums(proj, c + d) == [(2, 1), (2, 2), (2, 3), (2, 4), (2, 5)]
    assert _nums(proj, a + b) == [(1, k) for k in range(1, 6)]           # the sheets that stay keep their numbers
    assert proj.model.scans[s3]["lote"] == 2 and proj.model.scans[s1]["lote"] == 1
    assert proj.piece(c[1]).estado == "colocada" and proj.piece(c[1]).celula == (1, 1)
    _ok(proj)
    proj.save()
    assert proj.check_invariants(disk=True) == []
    with open(proj.p("scans", f"{s3}.json"), encoding="utf-8") as f:
        js = json.load(f)
    assert js["lote"] == 2 and sorted(p["n_no_lote"] for p in js["pieces"]) == [1, 2, 3, 4]
    q = Project.open(proj.path)                                          # replay reproduces it
    assert _nums(q, a + b + c + d) == _nums(proj, a + b + c + d)
    assert q.model.scans[s4]["lote"] == 2
    rb, rp = replay(proj.log_path, proj.profile)
    assert rb == q.board and rp == q.model.pieces_state()
    assert q.check_invariants() == []
    with pytest.raises(StateError):
        proj.set_lote(["S9999"], 2)
    with pytest.raises(StateError):
        proj.set_lote([s1], 2, renumber=False)                            # #1-3 clash with lote 2 #1-3


def test_relot_continuous_across_sheets_and_into_used_bag(proj):
    s1, a = _sheet(proj, 3, 1)
    s2, b = _sheet(proj, 2, 5)
    s3, c = _sheet(proj, 2, 5)
    proj.set_lote([s3, s2], 1)        # scan order given by the caller: s3 first, then s2
    assert _nums(proj, a) == [(1, 1), (1, 2), (1, 3)]
    assert _nums(proj, c) == [(1, 4), (1, 5)] and _nums(proj, b) == [(1, 6), (1, 7)]
    _ok(proj)


def test_relot_stable_when_a_sheet_leaves(proj):
    s1, a = _sheet(proj, 2, 1)
    s2, b = _sheet(proj, 3, 1)
    s3, c = _sheet(proj, 2, 1)
    proj.set_lote([s2], 3)
    assert _nums(proj, a + c) == [(1, 1), (1, 2), (1, 6), (1, 7)]     # gap left, no renumbering of the stayers
    assert _nums(proj, b) == [(3, 1), (3, 2), (3, 3)]
    s4, d = _sheet(proj, 1, 1)                                        # a new sheet continues after the max
    assert _nums(proj, d) == [(1, 8)]
    _ok(proj)


def test_invariant_duplicate_number_in_bag(proj):
    sid = proj.add_scan(None, dpi=300, lote=1)
    proj.add_piece(sid, {"index_in_scan": 0, "n_no_lote": 1, "shape": _RECT})
    proj.add_piece(sid, {"index_in_scan": 1, "n_no_lote": 1, "shape": _RECT})
    assert any("repetido" in e for e in proj.check_invariants())


def test_relot_cli_rewrites_overlays(tmp_path):
    from src.projeto.confirm import main as cmain
    from src.leitura.ingest import main as imain, sheet_base, sheet_overlay
    bg = np.full((1000, 1400, 3), (40, 160, 60), np.uint8)
    for x, y in ((300, 320), (620, 330)):
        bg[y:y + 210, x:x + 220] = (200, 40, 40)
    proj, pp = str(tmp_path / "proj"), _profile_path(tmp_path)
    for k in range(3):
        # ronda 8: a importação é idempotente por sha256, por isso cada folha tem de ter bytes diferentes (1 píxel)
        bg[5, 5] = (40 + k, 160, 60)
        scan = tmp_path / f"scan{k}.png"
        Image.fromarray(bg).save(scan)
        assert imain([str(scan), "--lote", "1", "--project", proj, "--profile", pp]) == 0
    ov = os.path.join(proj, "overlays", "S0003.jpg")
    t0 = os.path.getmtime(ov)
    os.utime(ov, (t0 - 100, t0 - 100))
    assert cmain(["--relot", "S0003", "--lote", "2", "--project", proj]) == 0
    assert os.path.getmtime(ov) > t0 - 50
    pr = Project.open(proj)
    assert sorted(_nums(pr, [p.id for p in pr.pieces.values() if p.scan_id == "S0003"])) == [(2, 1), (2, 2)]
    assert pr.check_invariants(disk=True) == []
    pid = next(p.id for p in pr.pieces.values() if p.scan_id == "S0003")
    a = sheet_overlay(pr, "S0003", highlight=pid, max_px=500)
    assert a.shape == (357, 500, 3)
    assert cmain(["--relot", "S0003", "--project", proj]) == 1        # --lote required
    amber = lambda im: int((np.abs(im.astype(int) - (0, 191, 255)).sum(-1) < 12).sum())
    assert amber(a) > 3 * amber(sheet_overlay(pr, "S0003", max_px=500))   # border pieces are orange, close to amber
    # 2026-12-22: several sheets of one scan drawn on a base read once: the same pixels, and the base stays clean
    base = sheet_base(pr, "S0003", max_px=500)
    clean = base["img"].copy()
    assert np.array_equal(a, sheet_overlay(pr, "S0003", highlight=pid, base=base)) and np.array_equal(base["img"], clean)
    ids = [p.id for p in pr.pieces.values() if p.scan_id == "S0003"]
    many = pr.contours_px("S0003")
    assert sorted(many) == sorted(ids) and all(np.array_equal(many[i], pr.contour_px(i)) for i in ids)


def test_photo_and_confirm_cli_hints(proj, capsys):
    from src.projeto.confirm import main as confirm_main, parse_cells
    from src.leitura.photo import main as photo_main
    assert parse_cells(["3,10", "7,2 8,2"]) == [(3, 10), (7, 2), (8, 2)]
    with pytest.raises(ValueError):
        parse_cells(["3;"])
    proj.save()
    assert photo_main(["--cheia", "2,2", "3,3", "--no-requery", "--project", proj.path]) == 0
    assert confirm_main(["--vazia", "3,3", "--no-requery", "--project", proj.path]) == 0
    q = Project.open(proj.path)
    assert q.board[(2, 2)]["fonte"] == "tiago" and q.board[(2, 2)]["estado"] == "ocupada_legado"
    assert q.board[(3, 3)]["fonte"] == "tiago" and q.board[(3, 3)]["estado"] == "vazia"
    assert q.check_invariants(disk=True) == []
    assert photo_main(["--cheia", "9,9", "--no-requery", "--project", proj.path]) == 1
    assert "pista" in capsys.readouterr().out


# ---------------------------------------------------------------- re-segmentation
def test_piece_resegmented_updates_static_fields_and_replays(proj):
    a, b = _add(proj, 2)
    proj.save()
    old_dyn = proj.piece(a).dynamic
    ev = proj.resegment_piece(a, motivo="recover_bays", bbox=[1, 2, 30, 40], cls="BFBT", n_flat=1,
                              chords_mm=[18.4, 18.3, 19.9, 17.4], area_mm2=358.1, shape_ok=True,
                              flags={"touches_frame": False, "recuperado_mm2": 17.9}, mean_lab=[43.1, -7.7, 27.5])
    assert ev["action"] == "piece_resegmented" and ev["scan_id"] == proj.piece(a).scan_id and ev["index_in_scan"] == 0
    with pytest.raises(StateError):
        proj.resegment_piece(a, motivo="x", estado="colocada")      # dynamic fields are not re-segmentation
    proj.save()
    q = Project.open(proj.path)
    p = q.piece(a)
    assert (p.bbox, p.cls, p.n_flat, p.chords_mm, p.area_mm2) == ([1, 2, 30, 40], "BFBT", 1, [18.4, 18.3, 19.9, 17.4], 358.1)
    assert p.flags["recuperado_mm2"] == 17.9 and p.mean_lab == [43.1, -7.7, 27.5]
    assert p.dynamic == old_dyn and q.piece(b).cls == proj.piece(b).cls
    assert q.check_invariants(disk=True) == []
    with open(q.p("scans", f"{p.scan_id}.json"), encoding="utf-8") as f:
        view = {d["id"]: d for d in json.load(f)["pieces"]}
    assert view[a]["cls"] == "BFBT" and view[a]["chords_mm"] == [18.4, 18.3, 19.9, 17.4] and view[a]["bbox"] == [1, 2, 30, 40]


def test_suspect_dismissed_and_restored_replay(proj):
    a, b = _add(proj, 2)
    proj.place(a, (2, 2))
    n0 = len(proj.events())
    ev = proj.dismiss_suspect(a, "recorte", "abc123def456", cell=(2, 2), nota="corte assimétrico")
    assert ev["action"] == "suspect_dismissed" and ev["autor"] == "manual" and ev["cell"] == [2, 2]
    assert len(proj.events()) == n0 + 1
    assert proj.falsos_alarmes == {(a, "recorte"): {"assinatura": "abc123def456", "cell": [2, 2],
                                                    "nota": "corte assimétrico", "t": ev["t"]}}
    proj.dismiss_suspect(a, "recorte", "000000000000", cell=(2, 2))          # a new dismissal replaces the old
    proj.dismiss_suspect(b, "impossivel", "111111111111", cell=(3, 3))
    assert proj.falsos_alarmes[(a, "recorte")]["assinatura"] == "000000000000"
    for bad in [dict(piece_id=a, grau="xx", assinatura="a1", cell=(2, 2)),
                dict(piece_id=a, grau="recorte", assinatura="", cell=(2, 2)),
                dict(piece_id=a, grau="recorte", assinatura="a1", cell=(9, 9)),
                dict(piece_id="P9999", grau="recorte", assinatura="a1", cell=(2, 2))]:
        with pytest.raises(StateError):
            proj.dismiss_suspect(bad.pop("piece_id"), bad.pop("grau"), bad.pop("assinatura"), **bad)
    proj.restore_suspect(a, "recorte")
    with pytest.raises(StateError):
        proj.restore_suspect(a, "recorte")                                     # nothing to restore
    assert set(proj.falsos_alarmes) == {(b, "impossivel")}
    _ok(proj)
    proj.save()
    q = Project.open(proj.path)
    assert q.falsos_alarmes == proj.falsos_alarmes and q.check_invariants(disk=True) == []
    # the replay compares the marks: a mark only in memory is a violation
    q.model.falsos_alarmes[(a, "melhor_rotacao")] = {"assinatura": "x", "cell": [2, 2], "nota": "", "t": None}
    assert "falsos alarmes != replay(log)" in q.check_invariants()


def test_piece_discarded_clears_its_false_alarms(proj):
    a, b = _add(proj, 2)
    proj.dismiss_suspect(a, "recorte", "aaaaaaaaaaaa", cell=(2, 2))
    proj.dismiss_suspect(a, "impossivel", "bbbbbbbbbbbb", cell=(2, 2))
    proj.dismiss_suspect(b, "recorte", "cccccccccccc", cell=(3, 3))
    proj.discard(a, "partida")
    assert set(proj.falsos_alarmes) == {(b, "recorte")}
    with pytest.raises(StateError):
        proj.dismiss_suspect(a, "recorte", "aaaaaaaaaaaa", cell=(2, 2))        # a discarded piece is not on the board
    proj.save()
    q = Project.open(proj.path)
    assert set(q.falsos_alarmes) == {(b, "recorte")} and q.check_invariants(disk=True) == []


# ---------------------------------------------------------------- manual pose (pose_set / pose_cleared)
def test_pose_set_cleared_replay_and_limits(proj):
    a, b = _add(proj, 2)
    proj.place(a, (2, 2), theta_deg=10.0)
    with pytest.raises(StateError):
        proj.set_pose(b, 0.0, 0.0, 0.0)                                         # not placed
    w, h = proj.profile.cell_mm["w"], proj.profile.cell_mm["h"]
    for bad in [(0.0, 0.5 * w + 0.01, 0.0), (0.0, 0.0, -0.5 * h - 0.01), (float("nan"), 0.0, 0.0), ("x", 0.0, 0.0)]:
        with pytest.raises(StateError):
            proj.set_pose(a, *bad)
    with pytest.raises(StateError):
        proj.clear_pose(a)                                                       # nothing to clear
    antes = {"theta_deg": 9.5, "dx_mm": 0.0, "dy_mm": 0.0, "method": "corners", "manual": False}
    ev = proj.set_pose(a, 370.0, 0.3, -0.2, nota="encosta à vizinha", antes=antes)
    assert ev["action"] == "pose_set" and ev["theta_deg"] == 10.0 and ev["autor"] == "manual" and ev["antes"] == antes
    pm = proj.piece(a).pose_manual
    assert pm["cell"] == [2, 2] and (pm["theta_deg"], pm["dx_mm"], pm["dy_mm"]) == (10.0, 0.3, -0.2)
    assert len(pm["pivot_mm"]) == 2 and pm["nota"] == "encosta à vizinha" and pm["t"] == ev["t"]
    assert proj.set_pose(a, -180.0, 0.0, 0.0)["theta_deg"] == 180.0                # (-180, 180]
    proj.save()
    q = Project.open(proj.path)
    assert q.piece(a).pose_manual == proj.piece(a).pose_manual and q.check_invariants(disk=True) == []
    with open(q.p("scans", f"{q.piece(a).scan_id}.json"), encoding="utf-8") as f:
        view = {d["id"]: d for d in json.load(f)["pieces"]}
    assert view[a]["pose_manual"]["theta_deg"] == 180.0 and "pose_manual" not in view[b]
    ev = q.clear_pose(a)
    assert ev["action"] == "pose_cleared" and ev["antes"] == {"theta_deg": 180.0, "dx_mm": 0.0, "dy_mm": 0.0}
    assert q.piece(a).pose_manual is None and q.check_invariants() == []
    # the piece_added events carry no pose_manual key (older checkouts keep reading them)
    assert all("pose_manual" not in e["piece"] for e in q.events() if e["action"] == "piece_added")


def test_pose_manual_cleared_by_unplace_place_and_resegment(proj):
    a, b = _add(proj, 2)
    proj.place(a, (2, 2))
    proj.set_pose(a, 5.0, 0.0, 0.0)
    proj.unplace(a)
    assert proj.piece(a).pose_manual is None
    proj.place(a, (2, 2))
    assert proj.piece(a).pose_manual is None
    proj.set_pose(a, 5.0, 0.0, 0.0)
    ev = proj.resegment_piece(a, motivo="manual", cls="BBBB")
    assert ev["pose_manual_limpa"] is True and proj.piece(a).pose_manual is None
    assert "pose_manual_limpa" not in proj.resegment_piece(a, motivo="manual", cls="BBBB")
    proj.set_pose(a, 5.0, 0.0, 0.0)
    proj.place(b, (3, 3))
    proj.set_pose(b, 1.0, 0.1, 0.1)
    proj.save()
    assert Project.open(proj.path).check_invariants(disk=True) == []
    # a pose in memory that is not in the log, or a pose of another cell, is a violation
    proj.piece(b).pose_manual = dict(proj.piece(b).pose_manual, cell=[3, 4])
    errs = proj.check_invariants()
    assert "estado das peças != replay(log)" in errs and any("pose manual da célula" in e for e in errs)


def test_copy_is_deepcopy_for_the_data_of_the_log():
    import copy
    from src.projeto.state import _copy
    v = {"a": [1, 2.5, None, True, {"b": (1, [2])}], "c": "x", "d": np.arange(3), "e": {}, "f": np.float64(2.0)}
    w = _copy(v)
    assert np.array_equal(w.pop("d"), v["d"]) and v["d"] is not w.get("d")
    u = {k: x for k, x in v.items() if k != "d"}
    assert w == copy.deepcopy(u) and type(w["f"]) is np.float64
    w["a"][4]["b"][1].append(3)
    w["e"]["novo"] = 1
    assert v["a"][4]["b"] == (1, [2]) and v["e"] == {}                         # nothing shared with the original


def test_replay_does_not_change_the_events_it_reads(proj):
    """The events are kept in memory between two reads: what a later action changes in a piece must not go into them."""
    import copy
    from src.projeto.state import _replay_model
    _add(proj, 3)
    ids = sorted(proj.pieces)
    proj.place(ids[0], (2, 3), theta_deg=10.0)
    evs = proj.events()
    before = copy.deepcopy(evs)
    m = _replay_model(evs, proj.profile)
    m.pieces[ids[1]].chords_mm.append(99.0)
    m.board.set((1, 1), {"estado": "colocada", "peca_id": ids[1]})
    assert evs == before
    assert 99.0 not in _replay_model(evs, proj.profile).pieces[ids[1]].chords_mm


def test_fetch_json_one_entry_per_line_reads_back_the_same(proj, stub):
    from src.encaixe.query import run_query
    placed, t1, l1, l2 = _add(proj, 4)
    proj.place(placed, (1, 2))
    stub.twin_of.update({placed: t1, t1: placed, l1: l2, l2: l1})
    entries = run_query(proj)
    assert len(entries) >= 3
    raw = open(proj.p("fetch.json"), encoding="utf-8").read()
    d = json.loads(raw)
    assert d["entries"] == json.loads(json.dumps(entries, default=float))
    assert sum(json.loads(ln.rstrip(",")) in d["entries"] for ln in raw.splitlines() if ln.startswith("{") and len(ln) > 1) == len(d["entries"])
