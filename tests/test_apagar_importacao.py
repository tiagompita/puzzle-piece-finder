"""«Apagar esta importação» (2026-12-15): ``Project.remove_scans`` / ``restore_scans`` (``scan_removed`` /
``scan_restored``): as peças da folha ficam postas de lado, a folha deixa de contar como importada (o mesmo ficheiro
volta a entrar) e o desfazer dá o replay de antes; recusado com peças no tabuleiro ou num grupo."""

import os

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("fastapi")

import synth  # noqa: E402
from src.leitura.shape import analyse  # noqa: E402
from src.projeto.state import Project, StateError, _replay_model, read_log  # noqa: E402
from test_query import BG, _piece_px  # noqa: E402
from test_server_grupos import PSI_W, _board_project  # noqa: E402
from test_shape import MMPP  # noqa: E402


def _segunda_folha(pr, tmp_path, n=3, lote=7, cor=(30, 160, 60)):
	"""Uma 2.ª folha (saco ``lote``) com ``n`` peças soltas; devolve ``(scan_id, [ids], caminho)``."""
	pts_all = [_piece_px(synth.body_mm("TBTB", deltas=(0.1 * i, 0.2, -0.1, 0.0)), PSI_W, (400 + 600 * i, 400)) for i in range(n)]
	img = np.full((800, 600 * n + 200, 3), BG, np.uint8)
	import cv2
	for pts in pts_all:
		cv2.fillPoly(img, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], cor)
	scan = tmp_path / f"folha_{lote}.png"
	Image.fromarray(img).save(scan)
	sid = pr.add_scan(str(scan), dpi=300, lote=lote, unique=True)
	os.makedirs(pr.p("crops"), exist_ok=True)
	ids = []
	for i, pts in enumerate(pts_all):
		x0, y0 = np.floor(pts.min(0)).astype(int) - 10
		x1, y1 = np.ceil(pts.max(0)).astype(int) + 10
		ids.append(pr.add_piece(sid, {"index_in_scan": i, "n_no_lote": i + 1, "shape": analyse(pts, MMPP), "contour": pts,
									  "bbox": [int(x0), int(y0), int(x1 - x0), int(y1 - y0)], "crop_path": None}))
	pr.save()
	return sid, ids, str(scan)


def _estado(pr):
	m = _replay_model(read_log(pr.log_path), pr.profile)
	return (m.pieces_state(), {k: (v.estado, v.a, v.b) for k, v in m.pairs.items()}, dict(m.falsos_alarmes),
			{k: bool(v.get("removida")) for k, v in m.scans.items()})


def test_apagar_e_repor_da_o_replay_de_antes(tmp_path):
	pr, ids = _board_project(tmp_path)
	sid, novas, _ = _segunda_folha(pr, tmp_path)
	pr.set_position_known(novas[1], (1, 1), theta_deg=5.0)
	pr.register_pair(novas[0], ids["W"])
	pr.dismiss_suspect(novas[2], "recorte", "abc", cell=(1, 1))
	pr.discard(novas[2], "já estava")               # uma já posta de lado não volta com o «Repor»
	pr.save()
	antes = _estado(pr)
	r = pr.remove_scans([sid])
	assert r["pieces"] == novas[:2]
	assert all(pr.piece(p).estado == "descartada" for p in novas)
	assert pr.model.scans[sid]["removida"] is True
	pr.save()
	assert pr.check_invariants(disk=True) == []
	r2 = pr.restore_scans([sid])
	assert r2["pieces"] == novas[:2]
	pr.save()
	assert _estado(pr) == antes
	assert pr.piece(novas[1]).celula == (1, 1) and pr.piece(novas[0]).estado == "emparelhada"
	assert pr.check_invariants(disk=True) == []
	assert Project.open(pr.path).model.pieces_state() == antes[0]


def test_folha_apagada_pode_voltar_a_ser_importada(tmp_path):
	pr, _ = _board_project(tmp_path)
	sid, _, caminho = _segunda_folha(pr, tmp_path)
	with pytest.raises(StateError):
		pr.add_scan(caminho, dpi=300, lote=7, unique=True)
	pr.remove_scans([sid])
	sid2 = pr.add_scan(caminho, dpi=300, lote=7, unique=True)
	assert sid2 != sid and pr.scan_by_sha256(pr.model.scans[sid]["sha256"]) == sid2
	# com a folha importada de novo, o «Repor» da antiga é recusado (ficavam duas iguais)
	with pytest.raises(StateError, match="voltou a ser importada"):
		pr.restore_scans([sid])


def test_recusa_com_pecas_no_tabuleiro_ou_em_grupo(tmp_path):
	pr, ids = _board_project(tmp_path)           # a folha deste projeto tem uma peça colocada e dois grupos
	sid = pr.piece(ids["A"]).scan_id
	n = len(read_log(pr.log_path))
	plan = pr.remove_plan([sid])
	assert {b["piece"] for b in plan["bloqueadas"]} == {ids["A"], ids["X"], ids["Y"], ids["Z"]}
	with pytest.raises(StateError, match="tira-as primeiro"):
		pr.remove_scans([sid])
	assert len(read_log(pr.log_path)) == n         # nada escrito


def test_nao_apaga_duas_vezes_nem_repoe_o_que_nao_foi_apagado(tmp_path):
	pr, _ = _board_project(tmp_path)
	sid, _, _ = _segunda_folha(pr, tmp_path)
	with pytest.raises(StateError):
		pr.restore_scans([sid])
	pr.remove_scans([sid])
	with pytest.raises(StateError, match="já apagada"):
		pr.remove_scans([sid])


def test_importacao_apagada_liberta_os_numeros_do_saco(tmp_path):
	"""2026-12-16 (pedido do Tiago, saco 18): as peças de uma importação apagada deixam de ocupar os números do saco;
	um «Mudar de saco» / nova numeração recomeça no 1, os invariantes aceitam o nº repetido com a folha apagada e o
	«Repor» renumera a folha reposta depois do último nº do saco quando os números já foram tomados."""
	pr, ids = _board_project(tmp_path)
	sid, novas, _ = _segunda_folha(pr, tmp_path, lote=7)
	pr.remove_scans([sid])
	pr.save()
	sid2, outras, _ = _segunda_folha(pr, tmp_path, lote=8, cor=(30, 150, 70))
	# o que a importação faz ao numerar: nenhuma peça viva no saco 7, por isso começa no 1
	_, _, nums = pr.lote_plan([sid2], 7)
	assert sorted(nums.values()) == [1, 2, 3]
	pr.set_lote([sid2], 7)
	pr.save()
	assert sorted(pr.piece(p).n_no_lote for p in outras) == [1, 2, 3]
	assert pr.check_invariants(disk=True) == []
	r = pr.restore_scans([sid])
	pr.save()
	assert r["renumeradas"] == [sid]
	assert sorted(pr.piece(p).n_no_lote for p in novas) == [4, 5, 6]
	assert pr.check_invariants(disk=True) == []
