"""src/encaixe/historico.py (2026-12-21): o histórico das sugestões e «porque é que esta peça só apareceu agora?»."""
import json

from src.encaixe import historico as H
from src.encaixe.soltas import pecas_dos_pequenos


def _add(pid, lote, t):
    return {"t": t, "action": "piece_added", "piece": {"id": pid, "lote": lote, "n_no_lote": 1}}


def _listed(t, entries):
    return {"t": t, "action": "fetch_listed", "entries": entries}


def test_guardar_a_parte_ate_o_lugar_ao_lado_ganhar_peca():
    ev = [_add("P1", 11, "2026-12-16T00:07:00"),
          _listed("2026-12-16T00:11:00", [{"piece": "P1", "cell": [41, 15], "origin": "gemeo", "decision": "ambigua",
                                           "encaixe": "nao_testado"}]),
          _add("P2", 1, "2026-12-16T22:29:00"),
          {"t": "2026-12-17T00:39:27", "action": "placed", "piece": "P2", "cell": [42, 15], "origin": "gemeo"},
          _listed("2026-12-17T00:39:28", [{"piece": "P1", "cell": [41, 15], "origin": "gemeo", "decision": "ambigua",
                                           "encaixe": "ok"}])]
    r = H.porque(ev, "P1")
    txt = H.formatar(r)
    assert r["lote"] == 11
    assert "guardar à parte" in txt
    assert "Causa: o lugar ao lado (42, 15) recebeu P2" in txt


def test_escondida_por_candidata_unica_e_grupo_que_chega_a_4():
    ev = [_add("P9", 1, "2026-12-16T22:29:00")]
    hist = [{"t": "2026-12-17T19:49:00", "log_n": 1, "tipo": "lista", "cartoes": [],
             "escondidas": [["P9", [38, 6], "candidata_unica", "P1205"]]},
            {"t": "2026-12-17T19:50:00", "log_n": 1, "tipo": "grupos", "propostas": [], "pequenos": [["A", "B", "C"]]},
            {"t": "2026-12-21T15:17:00", "log_n": 2, "tipo": "lista", "cartoes": [["P9", [38, 6], "gemeo", "ambigua", False, 2]],
             "escondidas": []},
            {"t": "2026-12-21T15:19:00", "log_n": 2, "tipo": "grupos", "propostas": [["J-x", ["A", "B", "C", "P9"], 3]],
             "pequenos": []}]
    txt = H.formatar(H.porque(ev, "P9", hist=hist))
    assert "candidata única" in txt and "deixou de estar escondida" in txt
    assert "grupo mostrado J-x com 4 peças" in txt


def test_registar_so_quando_muda(tmp_path):
    class Pr:
        def p(self, *parts):
            return str(tmp_path.joinpath(*parts))

        def events(self):
            return []

        board = None
    pr = Pr()
    r = {"propostas": [{"id": "J-a", "pecas": [{"peca": "P1"}, {"peca": "P2"}], "pelo_lugar": 0}], "pequenos": [["P3", "P4"]]}
    assert H.registar_grupos(pr, r) is True
    assert H.registar_grupos(pr, r) is False            # igual: não escreve
    r2 = dict(r, pequenos=[])
    assert H.registar_grupos(pr, r2) is True
    lines = [json.loads(x) for x in open(H.hist_path(pr), encoding="utf-8")]
    assert [d["tipo"] for d in lines] == ["grupos", "grupos"] and lines[0]["pequenos"] == [["P3", "P4"]]


def test_pecas_dos_pequenos():
    g3 = [{"a": "A", "b": "B"}, {"a": "B", "b": "C"}]
    g4 = [{"a": "D", "b": "E"}, {"a": "E", "b": "F"}, {"a": "F", "b": "G"}]
    assert pecas_dos_pequenos([g3, g4]) == [["A", "B", "C"]]
