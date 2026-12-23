"""«Ler de novo esta folha» (2026-12-22, :mod:`src.leitura.reler`): uma folha importada com um recorte mau volta a ser recortada
da mesma imagem; as peças ficam com o id, o saco, o nº, o estado e o lugar, as que faltavam entram a seguir ao último nº do
saco e «Desfazer» repõe tudo. A «leitura má» é a boa com as silhuetas inchadas 1 mm e sem uma das peças (o defeito do
saco 2: papel de outro tom, 66 de 68 peças e contornos com a sombra)."""

import os

import cv2
import numpy as np
import pytest
from PIL import Image

from src.desenho import overrides as OV
from src.desenho import render
from src.leitura import reler
from src.leitura.ingest import ingest_scan
from src.leitura.segmentation import segment_scan
from src.projeto.state import Project, replay
from test_ingest_multi import _scan
from test_query import _project


def leitura_ma(falta=(1,), mm=1.0):
	"""Um ``segment_scan`` com o defeito: sem as peças ``falta`` e com as outras inchadas ``mm`` milímetros."""
	def seg(photo, **kw):
		r = segment_scan(photo, **kw)
		rgb = np.asarray(photo)
		k = 2 * int(round(mm / r["mm_per_px"])) + 1
		out = []
		for p in r["pieces"]:
			if int(p["index"]) in falta:
				continue
			m = np.zeros(rgb.shape[:2], np.uint8)
			cv2.fillPoly(m, [np.asarray(p["contour"]).reshape(-1, 1, 2).astype(np.int32)], 255)
			m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
			c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
			out.append(dict(p, **OV.polygon_record(rgb, c.reshape(-1, 2)), index=len(out)))
		return dict(r, pieces=out, count=len(out))
	return seg


def _ok(path):
	pr = Project.open(path)
	assert pr.check_invariants(disk=True) == []
	assert set(render.stale_assets(pr)["sheets"]) <= {"S0001"}                   # S0001 é escrita à mão pela fixture
	rb, rp = replay(pr.log_path, pr.profile)
	assert rb == pr.board and rp == pr.model.pieces_state()
	return pr


def _foto(pr, sid):
	out = {}
	for p in pr.pieces.values():
		if p.scan_id == sid:
			out[p.id] = dict(reler._campos(p), estado=p.estado, celula=p.celula, lote=p.lote, n=p.n_no_lote, theta=p.theta_deg,
							 contorno=pr.contour_px(p.id).tobytes(), recorte=open(pr.p(p.crop_path), "rb").read())
	return out


@pytest.fixture
def folha(tmp_path):
	"""Projeto com uma folha má de 4 das 5 peças no saco 6: ``(pr, sid, ids)``."""
	pr = _project(tmp_path)[0]
	r = ingest_scan(pr, _scan(tmp_path / "f.png", 5, seed=31), 6, segment=leitura_ma())
	assert len(r["pieces"]) == 4
	return pr, r["scan_id"], r["pieces"]


def test_rematch_pieces():
	a = [("P1", [0, 0, 100, 100]), ("P2", [200, 0, 100, 100]), ("P3", [400, 0, 100, 100])]
	par, novas, sem = render.rematch_pieces([(0, [410, 5, 90, 90]), (1, [5, 5, 90, 90]), (2, [200, 300, 90, 90])], a)
	assert (par, novas, sem) == ({"P1": 1, "P3": 0}, [2], ["P2"])
	assert render.rematch_pieces([], a) == ({}, [], ["P1", "P2", "P3"])
	assert render.rematch_pieces([(4, [0, 0, 9, 9])], []) == ({}, [4], [])


def test_mesmo_numero_recorte_novo_e_a_peca_que_faltava(folha):
	pr, sid, ids = folha
	antes = _foto(pr, sid)
	boa = {int(p["index"]): p for p in segment_scan(Image.open(pr.model.scans[sid]["file"]).convert("RGB"), dpi=300,
													normalize_rotation=False)["pieces"]}
	r = reler.aplicar(pr, sid, reler.ler(pr, sid)["seg"])
	assert r["pecas"] == ids and sorted(r["mudadas"]) == ids and len(r["novas"]) == 1 and r["numeros_novas"] == [5]
	pr = _ok(pr.path)
	depois = _foto(pr, sid)
	assert sorted(p["index_in_scan"] for p in depois.values()) == [0, 1, 2, 3, 4]
	for pid in ids:
		a, d = antes[pid], depois[pid]
		assert [a[k] for k in ("n", "lote", "estado", "celula")] == [d[k] for k in ("n", "lote", "estado", "celula")]
		assert d["area_mm2"] < 0.9 * a["area_mm2"]                              # sem o inchaço
		assert np.array_equal(pr.contour_px(pid).reshape(-1, 2), np.asarray(boa[d["index_in_scan"]]["contour"]).reshape(-1, 2))
	nova = pr.piece(r["novas"][0])
	assert (nova.estado, nova.lote, nova.index_in_scan) == ("solta", 6, 1) and os.path.exists(pr.p(nova.crop_path))
	# a folha fica como uma importada hoje: a reconstrução normal não muda nada
	rb = render.rebuild_assets(pr, progress=None, scans=[sid], force_scans=[sid], dry_run=True)
	assert rb["errors"] == [] and rb["changed"] == []


def test_desfazer_e_ler_outra_vez(folha):
	pr, sid, ids = folha
	antes = _foto(pr, sid)
	r = reler.aplicar(pr, sid, reler.ler(pr, sid)["seg"])
	depois = _foto(pr, sid)
	assert reler.ultima(pr, sid)["novas"] == r["novas"]
	u = reler.desfazer(pr, sid)
	assert u["pecas"] == ids and u["novas"] == r["novas"]
	pr = _ok(pr.path)
	agora = _foto(pr, sid)
	assert {k: agora[k] for k in ids} == antes and pr.piece(r["novas"][0]).estado == "descartada"
	assert reler.ultima(pr, sid) is None and "não foi lida de novo" in reler.desfazer(pr, sid)["error"]
	# ler outra vez: a peça que faltava volta com o mesmo id e nº, não entra uma segunda
	r2 = reler.aplicar(pr, sid, reler.ler(pr, sid)["seg"])
	assert (r2["pecas"], r2["novas"], r2["numeros_novas"]) == (ids, r["novas"], [5])
	pr = _ok(pr.path)
	assert _foto(pr, sid) == depois
	assert reler.desfazer(pr, sid)["novas"] == r["novas"]
	assert {k: v for k, v in _foto(_ok(pr.path), sid).items() if k in ids} == antes


def test_contorno_manual_e_peca_no_tabuleiro_ficam(folha):
	pr, sid, ids = folha
	mao, posta = ids[0], ids[1]
	assert "error" not in OV.append_override(pr, mao, pr.contour_px(mao).reshape(-1, 2), nota="à mão")
	assert not render.rebuild_piece(pr, mao, progress=None).get("errors")
	pr.place(posta, (1, 1), origin="manual", theta_deg=7.0)
	pr.set_pose(posta, 12.0, 0.4, -0.3, nota="à mão")
	pr.save()
	antes = _foto(pr, sid)
	pose = dict(pr.piece(posta).pose_manual)
	r = reler.aplicar(pr, sid, reler.ler(pr, sid)["seg"])
	assert mao not in r["mudadas"] or pr.piece(mao).flags.get(OV.MANUAL_FLAG)
	pr = _ok(pr.path)
	p, m = pr.piece(posta), pr.piece(mao)
	assert (p.estado, p.celula, p.theta_deg) == ("colocada", (1, 1), 7.0) and p.area_mm2 < 0.9 * antes[posta]["area_mm2"]
	assert {k: v for k, v in p.pose_manual.items() if k != "t"} == {k: v for k, v in pose.items() if k != "t"}
	assert m.flags.get(OV.MANUAL_FLAG) and pr.contour_px(mao).tobytes() == antes[mao]["contorno"]       # o desenho dele manda
	assert reler.desfazer(pr, sid).get("pecas") == ids
	pr = _ok(pr.path)
	assert pr.piece(posta).pose_manual is not None and _foto(pr, sid)[posta]["contorno"] == antes[posta]["contorno"]


def test_recusas_sem_escrever_nada(folha):
	pr, sid, ids = folha
	n = len(pr.events())
	assert "desconhecida" in reler.ler(pr, "S9999")["error"]
	# uma peça da folha que a leitura nova não encontra: nada muda
	seg = leitura_ma(falta=(0, 1))(Image.open(pr.model.scans[sid]["file"]).convert("RGB"), dpi=300, normalize_rotation=False)
	r = reler.aplicar(pr, sid, seg)
	assert "não aparecem na nova segmentação" in r["error"] and len(pr.events()) == n and reler.ultima(pr, sid) is None
	assert os.listdir(pr.p(reler.PASTA)) == []
	# desfazer depois de pôr a peça nova no tabuleiro, ou de corrigir um recorte: recusado
	r = reler.aplicar(pr, sid, reler.ler(pr, sid)["seg"])
	pr.place(r["novas"][0], (1, 1), origin="manual")
	n = len(pr.events())
	assert "tira-as primeiro" in reler.desfazer(pr, sid)["error"] and len(pr.events()) == n
	pr.unplace(r["novas"][0])
	linha = OV.append_override(pr, ids[0], pr.contour_px(ids[0]).reshape(-1, 2), nota="depois")
	assert "error" not in linha
	d = reler.ultima(pr, sid)
	reler._gravar(d["pasta"], dict({k: v for k, v in d.items() if k != "pasta"}, t="2000-01-01T00:00:00"))
	assert "corrigiste o recorte" in reler.desfazer(pr, sid)["error"]
	assert reler._recusa(pr, "S0001") is None                                    # uma folha com peças no tabuleiro pode ser lida de novo


def test_numeros_txt():
	assert [reler.numeros_txt(x) for x in ([], [129], [129, 130], [3, 4, 9])] == ["", "nº 129", "nº 129 e 130", "nº 3, 4 e 9"]
