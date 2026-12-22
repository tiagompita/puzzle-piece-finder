"""``same_as`` (a piece is a re-scan of another) and its undo ``same_as_cleared`` (2026-11-28, R0036).

Synthetic project of :func:`test_query._project` (real :class:`src.projeto.state.Project` in ``tmp_path``): the
placed piece Q at (2, 3), its loose twin T, a decoy D.
"""

import json

import pytest

from src.projeto.confirm import main as cmain
from src.projeto.state import Project, StateError, replay
from test_query import _project


def _events(pr, action):
    with open(pr.log_path, encoding="utf-8") as f:
        return [e for e in map(json.loads, f) if e["action"] == action]


def _snapshot(pr):
    board, pieces = replay(pr.log_path, pr.profile)
    return json.dumps(board.to_dict() if hasattr(board, "to_dict") else board, sort_keys=True, default=str), \
        json.dumps(pieces, sort_keys=True, default=str)


def test_mark_and_undo_same_as_round_trip(tmp_path):
    pr, q, t, d = _project(tmp_path)
    before = _snapshot(pr)
    loose0 = {p.id for p in pr.loose_pieces()}
    assert d in loose0
    ev = pr.mark_same_as(d, q, motivo="teste")
    assert ev["action"] == "same_as" and ev["piece"] == d and ev["other"] == q and ev["motivo"] == "teste"
    assert pr.piece(d).same_as == q
    assert d not in {p.id for p in pr.loose_pieces()}          # a re-scan leaves the loose pool
    assert pr.check_invariants() == []
    ev = pr.unmark_same_as(d, motivo="afinal não")
    assert ev["action"] == "same_as_cleared" and ev["piece"] == d and ev["other"] == q
    assert pr.piece(d).same_as is None
    assert {p.id for p in pr.loose_pieces()} == loose0
    pr.save()
    assert pr.check_invariants(disk=True) == []
    # replay of the whole log gives back the state before the mark (board and pieces' dynamic state)
    assert _snapshot(Project.open(pr.path)) == before


def test_same_as_refusals(tmp_path):
    pr, q, t, d = _project(tmp_path)
    with pytest.raises(StateError):
        pr.unmark_same_as(d)                                    # nothing to undo
    with pytest.raises(StateError):
        pr.mark_same_as(d, d)                                   # two different pieces
    pr.mark_same_as(d, q)
    assert pr.mark_same_as(d, q)["action"] == "noop"            # idempotent
    with pytest.raises(StateError):
        pr.mark_same_as(d, t)                                   # already a re-scan of another piece: undo first
    assert len(_events(pr, "same_as")) == 1
    assert pr.check_invariants() == []


def test_invariant_same_as_points_to_a_real_other_piece(tmp_path):
    pr, q, t, d = _project(tmp_path)
    pr.mark_same_as(d, q)
    pr.model.pieces[d].same_as = d                               # corrupt the in-memory state only
    assert any("same_as" in e for e in pr.check_invariants())


def test_cli_same_as_and_undo(tmp_path, capsys):
    pr, q, t, d = _project(tmp_path)
    path = pr.path
    assert cmain([d, "--mesma", q, "--nota", "R0036", "--no-requery", "--project", path]) == 0
    p1 = Project.open(path)
    assert p1.piece(d).same_as == q
    assert _events(p1, "same_as")[-1]["motivo"] == "R0036"
    assert cmain([d, "--mesma-desfazer", "--no-requery", "--project", path]) == 0
    p2 = Project.open(path)
    assert p2.piece(d).same_as is None
    assert p2.check_invariants(disk=True) == []
    # refusals: undo twice, missing piece id
    assert cmain([d, "--mesma-desfazer", "--no-requery", "--project", path]) == 1
    assert cmain(["--mesma", q, "--no-requery", "--project", path]) == 1
    out = capsys.readouterr().out
    assert "segundo scan" in out and "desfeito" in out
