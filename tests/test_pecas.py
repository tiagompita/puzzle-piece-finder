"""F3 (2026-11-29): ecrã «Peças» da GUI nova, puro (:func:`src.interface.pecas.vista`) e o desfazer do «Descartar»
(``piece_undiscarded``, :meth:`src.projeto.state.Project.undiscard`): ida e volta igual ao replay de antes."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.interface import pecas as PC  # noqa: E402
from src.projeto.state import Project, StateError, _replay_model, read_log  # noqa: E402


def _lots():
	def p(pid, n, estado, scan="S1", celula=None, sec=None, same=None):
		return {"id": pid, "n_no_lote": n, "estado": estado, "scan_id": scan, "celula": celula, "seccao_id": sec, "same_as": same}
	return [
		{"lote": 3, "n": 2, "folhas": [{"scan_id": "S3", "n": 2, "url": "/api/sheets/S3.jpg", "kind": "soltas"}],
		 "pecas": [p("P0001", 1, "solta", "S3"), p("P0002", 2, "colocada", "S3", [1, 1])]},
		{"lote": 7, "n": 6, "folhas": [{"scan_id": "S7", "n": 4, "url": "u7"}, {"scan_id": "S8", "n": 2, "url": "u8"}],
		 "pecas": [p("P0010", 1, "solta", "S7"), p("P0011", 2, "emparelhada", "S7"), p("P0012", 3, "posicao_conhecida", "S7", [2, 2]),
				   p("P0013", 4, "em_seccao", "S7", sec="G0005"), p("P0014", 5, "descartada", "S8"),
				   p("P0015", 6, "solta", "S8", same="P0001")]},
		{"lote": None, "n": 3, "folhas": [{"scan_id": "S20", "n": 2, "url": "u20", "kind": "montado"},
										  {"scan_id": "S09", "n": 1, "url": "u9", "kind": "gt"}],
		 "pecas": [p("P0100", 1, "colocada", "S20", [3, 3]), p("P0101", 2, "em_seccao", "S20", sec="G0009"),
				   p("P0102", 1, "solta", "S09")]},
	]


def test_filtros_por_estado():
	v = PC.vista(_lots(), [{"piece": "P0010"}, {"piece": "P0012"}], ["G0005"])
	f = {t["id"]: t["filtro"] for b in v["blocos"] for t in b["pecas"]}
	assert f["P0010"] == "buscar"                      # na fila do Montar
	assert f["P0012"] == "buscar"                      # guardada à parte com cartão na fila
	assert f["P0011"] == "espera"                      # par sem cartão (P13)
	assert f["P0013"] == "grupo"                       # grupo solto visível
	assert f["P0101"] == "espera"                      # grupo que já não é solto
	assert f["P0002"] == f["P0100"] == "tabuleiro"
	assert f["P0014"] == "descartada"
	assert f["P0001"] == f["P0102"] == "espera"
	t15 = next(t for b in v["blocos"] for t in b["pecas"] if t["id"] == "P0015")
	assert t15["repetida"] and t15["filtro"] == "espera"
	t13 = next(t for b in v["blocos"] for t in b["pecas"] if t["id"] == "P0013")
	assert t13["grupo_n"] == 5 and t13["grupo"] == "G0005"


def test_guardada_fora_da_fila_esta_a_espera_e_por_confirmar():
	v = PC.vista(_lots(), [], [])
	t = next(t for b in v["blocos"] for t in b["pecas"] if t["id"] == "P0012")
	assert t["filtro"] == "espera" and t["por_confirmar"] and "por confirmar" in t["estado_txt"]


def test_ordem_dos_blocos_e_legado_por_folha():
	v = PC.vista(_lots(), [{"piece": "P0010"}], ["G0005"])
	ids = [b["id"] for b in v["blocos"]]
	assert ids == ["saco-7", "saco-3", "folha-S09", "folha-S20"]       # saco mais recente em cima; legado no fim
	b7 = v["blocos"][0]
	assert b7["titulo"] == "Saco 7" and b7["n"] == 6 and b7["n_buscar"] == 1
	assert b7["subtitulo"] == "6 peças · 1 para ir buscar"
	assert [f["scan_id"] for f in b7["folhas"]] == ["S7", "S8"]
	leg = v["blocos"][2:]
	assert [b["titulo"] for b in leg] == ["Peças antigas · folha 1", "Peças antigas · folha 2"]
	assert all(b["legado"] and b["lote"] is None for b in leg)
	assert "já montadas antes" in leg[1]["subtitulo"]


def test_contagens():
	v = PC.vista(_lots(), [{"piece": "P0010"}, {"piece": "P0012"}], ["G0005"])
	c = v["contagens"]
	assert c["todas"] == 11
	assert (c["buscar"], c["grupo"], c["tabuleiro"], c["descartada"]) == (2, 1, 2, 1)
	assert c["espera"] == 11 - 2 - 1 - 2 - 1
	assert [f["id"] for f in v["filtros"]] == ["todas", "buscar", "grupo", "tabuleiro", "espera", "reportada"]
	assert c["reportada"] == 0


def test_reportadas_transversal_e_sem_as_postas_de_lado():
	"""2026-12-01 (ponto 4): «Reportadas» conta as peças com report aberto de qualquer filtro, menos as postas de lado."""
	lots = _lots()
	todas = [p for L in lots for p in L["pecas"]]
	desc = next(p["id"] for p in todas if p["estado"] == "descartada")
	col = next(p["id"] for p in todas if p["estado"] == "colocada")
	v = PC.vista(lots, [{"piece": "P0010"}], ["G0005"], {desc, col, "P0010"})
	assert v["contagens"]["reportada"] == 2
	tiles = {t["id"]: t for b in v["blocos"] for t in b["pecas"]}
	assert tiles[col]["reportada"] and tiles["P0010"]["reportada"] and tiles[desc]["reportada"]
	assert tiles[col]["filtro"] == "tabuleiro"                    # o filtro de cada peça não muda
	assert sum(t["reportada"] for t in tiles.values()) == 3


def test_sem_codigos_internos_nos_textos():
	import re
	v = PC.vista(_lots(), [{"piece": "P0010"}], ["G0005"])
	txt = " ".join([b["titulo"] + " " + b["subtitulo"] for b in v["blocos"]] +
				   [t["estado_txt"] for b in v["blocos"] for t in b["pecas"]])
	assert not re.search(r"\bP\d{4}\b|\bG\d{4}\b|\bS\d{2,4}\b|mm", txt)


# ---------------------------------------------------------------- desfazer o «Descartar» (piece_undiscarded)
def _proj(tmp_path):
	from test_server_grupos import _board_project
	return _board_project(tmp_path)


def _model_state(pr):
	m = _replay_model(read_log(pr.log_path), pr.profile)
	return m.board, m.pieces_state(), {k: (v.estado, v.a, v.b) for k, v in m.pairs.items()}, dict(m.falsos_alarmes)


@pytest.mark.parametrize("como", ["solta", "par", "guardada", "falso_alarme"])
def test_descartar_e_desfazer_da_o_replay_de_antes(tmp_path, como):
	pr, ids = _proj(tmp_path)
	w = ids["W"]
	if como == "par":
		pr.unplace(ids["A"])
		pr.register_pair(w, ids["A"])
		assert pr.piece(w).estado == "emparelhada"
	elif como == "guardada":
		pr.set_position_known(w, (1, 1), theta_deg=12.0)
	elif como == "falso_alarme":
		pr.dismiss_suspect(w, "recorte", "abc", cell=(1, 1))
	pr.save()
	antes = _model_state(pr)
	pr.discard(w, "teste")
	assert pr.piece(w).estado == "descartada"
	assert _model_state(pr) != antes
	ev = pr.undiscard(w)
	assert ev["action"] == "piece_undiscarded" and ev["desfaz"] is True
	pr.save()
	assert _model_state(pr) == antes
	assert pr.check_invariants(disk=True) == []
	# o modelo vivo também é o de antes, e reabrir o projeto também
	pr2 = Project.open(pr.path)
	assert pr2.model.pieces_state() == antes[1] and pr2.board == antes[0]


def test_desfazer_respeita_o_que_mudou_entretanto(tmp_path):
	pr, ids = _proj(tmp_path)
	w = ids["W"]
	pr.set_position_known(w, (1, 1))
	pr.discard(w)
	# outra peça passa a ocupar o lugar guardado: a desfeita fica solta, sem lugar
	pr.unplace(ids["A"])
	pr.place(ids["A"], (1, 1), theta_deg=0.0)
	ev = pr.undiscard(w)
	assert ev["to"] == "solta" and ev["cell"] is None
	assert pr.piece(w).estado == "solta" and pr.piece(w).celula is None
	assert pr.check_invariants() == []


def test_desfazer_so_numa_descartada(tmp_path):
	pr, ids = _proj(tmp_path)
	with pytest.raises(StateError):
		pr.undiscard(ids["W"])
