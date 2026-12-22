"""«Digitalizei esta peça de novo» (ronda 2026-12-03, :mod:`src.leitura.rescan`): ação ``piece_rescanned``.

Folhas sintéticas: a peça mantém id, saco, nº, estado e célula; a folha nova é um scan ``substituicao`` do saco da peça
(idempotente pelo sha256, sem peça nem nº novos); o desfazer é o mesmo evento com ``desfaz`` e repõe tudo (também o
contorno manual, que deixa de contar na folha nova); a pose no tabuleiro passa para a folha nova (``theta`` novo =
``theta`` antigo − rotação entre as folhas); a reconstrução da folha antiga continua a contar o lugar que a peça deixou;
«Mudar de saco» leva a folha nova com a folha de origem; sem ``piece_rescanned`` os contornos manuais lidos são os de
antes (o algoritmo antigo: a última linha de cada peça)."""

import os

import cv2
import numpy as np
from PIL import Image

import synth
from src.desenho import overrides as OV
from src.leitura import rescan as RS
from src.projeto.state import RESCAN_KIND, Project, replay
from test_ingest_multi import _scan
from test_query import BG, _piece_px, _project


def _ok(path):
	pr = Project.open(path)
	assert pr.check_invariants(disk=True) == []
	rb, rp = replay(pr.log_path, pr.profile)
	assert rb == pr.board and rp == pr.model.pieces_state()
	return pr


def _sheet_of(tmp_path, name, contour_mm, psi, colour):
	"""One piece (board contour ``contour_mm``) turned by ``psi`` on a green sheet."""
	img = np.full((800, 900, 3), BG, np.uint8)
	pts = _piece_px(contour_mm, psi, (450, 400))
	cv2.fillPoly(img, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], colour)
	fp = tmp_path / name
	Image.fromarray(img).save(fp)
	return str(fp)


def _board_contour():
	from test_query import KINDS
	return synth.body_mm(KINDS, deltas=(0.8, -0.5, 0.4, 0.3))


def _fields(p):
	return RS.piece_fields(p) | {"estado": p.estado, "celula": p.celula, "lote": p.lote, "n_no_lote": p.n_no_lote}


def test_colocada_troca_de_folha_e_desfaz(tmp_path):
	pr, placed, _tw, _dec = _project(tmp_path)          # P0001 colocada em (2, 3), digitalizada rodada de 23°
	antes = _fields(pr.piece(placed))
	crop0 = open(pr.p(antes["crop_path"]), "rb").read()
	f = _sheet_of(tmp_path, "nova.png", _board_contour(), 93.0, (200, 40, 40))     # a mesma peça, agora a 93°
	prev = RS.prepare(pr, placed, f)
	assert not prev.get("error"), prev
	assert prev["n_pecas_folha"] == 1 and prev["manual"] is False
	n_p = len(pr.pieces)
	r = RS.commit(pr, prev)
	assert r.get("ok"), r
	pr = _ok(pr.path)
	p = pr.piece(placed)
	sc = pr.model.scans[p.scan_id]
	assert sc["kind"] == RESCAN_KIND and sc["lote"] == antes["lote"] and sc["meta"]["substitui"] == placed
	assert len(pr.pieces) == n_p                                            # nenhuma peça nova
	assert (p.estado, p.celula, p.lote, p.n_no_lote) == (antes["estado"], antes["celula"], antes["lote"], antes["n_no_lote"])
	assert p.scan_id != antes["scan_id"] and p.crop_path != antes["crop_path"] and os.path.exists(pr.p(p.crop_path))
	# a pose passa para a folha nova: digitalizada a 93° → theta = −93 (antes −23 a 23°)
	assert abs(((p.theta_deg + 93.0 + 180.0) % 360.0) - 180.0) < 2.0, p.theta_deg
	assert pr.shape(placed) is not None and abs(p.area_mm2 - antes["area_mm2"]) < 0.05 * antes["area_mm2"]
	ev = [e for e in pr.events() if e["action"] == "piece_rescanned"]
	assert len(ev) == 1 and ev[0]["scan_novo"] == p.scan_id and ev[0]["antes"]["scan_id"] == antes["scan_id"]
	assert not ev[0].get("desfaz")
	# o mesmo ficheiro outra vez: nada a fazer (idempotente pelo sha256)
	n_log = len(pr.events())
	again = RS.prepare(pr, placed, f)
	assert again.get("igual") and RS.commit(pr, again).get("igual")
	assert len(Project.open(pr.path).events()) == n_log
	# desfazer: tudo como antes, o recorte antigo intacto
	r = RS.flip(pr, placed)
	assert r.get("ok") and r["desfaz"] is True
	pr = _ok(pr.path)
	assert _fields(pr.piece(placed)) == antes
	assert open(pr.p(antes["crop_path"]), "rb").read() == crop0
	ev = [e for e in pr.events() if e["action"] == "piece_rescanned"]
	assert ev[-1]["desfaz"] is True and ev[-1]["depois"]["scan_id"] == antes["scan_id"]
	# refazer pelo mesmo ficheiro: volta à folha nova sem segunda folha
	n_scans = len(pr.model.scans)
	pv = RS.prepare(pr, placed, f)
	assert pv.get("reusar")
	assert RS.commit(pr, pv).get("ok")
	pr = _ok(pr.path)
	assert len(pr.model.scans) == n_scans and pr.piece(placed).scan_id == pv["reusar"]


def test_folha_de_outra_peca_e_recusada(tmp_path):
	pr, placed, tw, _dec = _project(tmp_path)
	f = _sheet_of(tmp_path, "nova.png", _board_contour(), 40.0, (200, 40, 40))
	assert RS.commit(pr, RS.prepare(pr, placed, f)).get("ok")
	pr = Project.open(pr.path)
	r = RS.prepare(pr, tw, f)                       # a folha nova de P0001 não serve para outra peça
	assert "não é desta peça" in r["error"]
	orig = pr.model.scans["S0001"]["file"]
	r = RS.prepare(pr, tw, orig if os.path.isabs(orig) else os.path.join(os.path.dirname(os.path.dirname(__file__)), orig))
	assert r.get("igual") and not r.get("error")           # a folha onde a peça já está: nada a fazer


def test_contorno_manual_so_vale_na_folha_em_que_foi_desenhado(tmp_path):
	from src.desenho import render
	pr, placed, tw, _dec = _project(tmp_path)
	cnt = pr.contour_px(tw).reshape(-1, 2)
	assert "error" not in OV.append_override(pr, tw, cnt, nota="à mão")
	assert not render.rebuild_piece(pr, tw, progress=None).get("errors")
	pr = Project.open(pr.path)
	assert OV.has_override(pr, tw) and pr.piece(tw).flags.get(OV.MANUAL_FLAG)
	linhas = OV.read_overrides(pr)
	from test_query import _piece_px as _  # noqa: F401  (a mesma geometria)
	twin = synth.twin_board_contour(_board_contour(), pr.profile)
	f = _sheet_of(tmp_path, "nova_tw.png", twin, 10.0, (40, 60, 200))
	prev = RS.prepare(pr, tw, f)
	assert prev["manual"] is True
	assert RS.commit(pr, prev).get("ok")
	pr = _ok(pr.path)
	assert not OV.has_override(pr, tw) and not pr.piece(tw).flags.get(OV.MANUAL_FLAG)
	assert OV.lines_of_sheet(pr, tw) == []
	assert OV.read_overrides(pr) == linhas                  # a linha continua no ficheiro (nada se apaga)
	assert RS.flip(pr, tw).get("ok")
	pr = _ok(pr.path)
	assert OV.has_override(pr, tw) and pr.piece(tw).flags.get(OV.MANUAL_FLAG)
	assert OV.latest_overrides(pr)[tw] == linhas[-1]


def test_sem_redigitalizacao_os_contornos_manuais_sao_os_de_antes(tmp_path):
	"""O filtro por folha não muda nada num projeto sem ``piece_rescanned``: a última linha de cada peça."""
	pr, placed, tw, dec = _project(tmp_path)
	for pid in (tw, dec, tw):
		assert "error" not in OV.append_override(pr, pid, pr.contour_px(pid).reshape(-1, 2), nota=pid)
	antigo = {o["piece"]: o for o in OV.read_overrides(pr) if o.get("piece")}
	assert OV.latest_overrides(pr, incluir_reposicao=True) == antigo
	assert OV.latest_overrides(pr) == {k: v for k, v in antigo.items() if not OV.index_inactive(v)}


def test_folha_antiga_reconstroi_e_mudar_de_saco_leva_a_folha_nova(tmp_path):
	from src.desenho import render
	from src.leitura.ingest import main as imain
	pr, placed, tw, dec = _project(tmp_path)
	f0 = _scan(tmp_path / "s.png", 3, seed=7)
	assert imain([f0, "--lote", "5", "--project", pr.path]) == 0
	pr = Project.open(pr.path)
	sid = next(s for s, sc in pr.model.scans.items() if sc.get("lote") == 5)
	mine = sorted((p for p in pr.pieces.values() if p.scan_id == sid), key=lambda q: q.n_no_lote)
	alvo = mine[1]
	idx0, mine = int(alvo.index_in_scan), [q.id for q in mine]      # (o objeto da peça muda com o evento)
	# a folha nova: a mesma peça desenhada sozinha (a forma do 2.º recorte, rodada 90°)
	c = pr.contour_px(alvo.id).reshape(-1, 2).astype(float)
	ctr = c.mean(0)
	rot = (c - ctr) @ np.array([[0.0, 1.0], [-1.0, 0.0]]) + np.array([450.0, 400.0])
	img = np.full((800, 900, 3), (40, 160, 60), np.uint8)
	cv2.fillPoly(img, [np.round(rot).astype(np.int32).reshape(-1, 1, 2)], (190, 200, 170))
	f1 = str(tmp_path / "nova5.png")
	Image.fromarray(img).save(f1)
	prev = RS.prepare(pr, alvo.id, f1)
	assert not prev.get("error"), prev
	assert prev["comparacao"]["free_mm"] < RS.WARN_FREE_MM
	assert RS.commit(pr, prev).get("ok")
	pr = _ok(pr.path)
	novo = pr.piece(alvo.id).scan_id
	assert pr.model.away == {sid: {idx0: alvo.id}}
	# a reconstrução forçada da folha antiga não falha na contagem (o lugar da peça que saiu conta)
	out = render.rebuild_assets(pr, progress=None, scans=[sid], force_scans=[sid], clean=False, register=False)
	assert out["errors"] == [], out["errors"]
	out = render.rebuild_assets(pr, progress=None, scans=[novo], force_scans=[novo], clean=False, register=False)
	assert out["errors"] == [], out["errors"]
	pr = _ok(pr.path)
	# «Mudar de saco» da folha de origem leva a folha nova; a peça fica com o seu lugar na numeração
	sids, lote, nums = pr.lote_plan([sid], 8)
	assert sids == [sid, novo] and lote == 8
	assert [nums[q] for q in mine] == [1, 2, 3]
	pr.set_lote([sid], 8)
	pr.save()
	pr = _ok(pr.path)
	assert pr.model.scans[novo]["lote"] == 8 and pr.piece(alvo.id).lote == 8 and pr.piece(alvo.id).n_no_lote == 2


def folha_da_peca(pr, pid, path, *, graus=90, cor=(200, 40, 40)):
	"""Uma folha nova (fundo verde dos testes) só com a peça ``pid``: o seu contorno guardado rodado ``graus``."""
	c = pr.contour_px(pid).reshape(-1, 2).astype(float)
	t = np.radians(graus)
	R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
	pts = (c - c.mean(0)) @ R.T + np.array([450.0, 400.0])
	img = np.full((800, 900, 3), BG, np.uint8)
	cv2.fillPoly(img, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], cor)
	Image.fromarray(img).save(path)
	return str(path)
