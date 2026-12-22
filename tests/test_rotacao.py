"""«Está no lugar certo, mas rodada» (ronda 2026-12-01 tarde, R0038, pontos A e C).

A: ``piece_rotated`` (``Project.rotate_placed`` / ``unrotate_placed``, ``confirm(rotate=)``): a peça colocada fica na mesma
célula com θ + 90/180/270, o molde e o registo passam a usar a pose nova, o desfazer repõe a pose antiga; o log faz replay.
C: «lugar certo, rotação errada» conta como acerto do lugar e falha da rotação no contador da regra, e a pausa da regra
soma as falhas de rotação (:func:`src.encaixe.fit.rule_counter`)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.encaixe import fit as F  # noqa: E402
from src.projeto.confirm import confirm  # noqa: E402
from src.projeto.state import Project, StateError, replay, rotation_failures  # noqa: E402
from test_server_alta import _alta_project  # noqa: E402


def _hc(piece, cell, regra, t, ok=True):
	return {"t": t, "action": "hole_confirmed" if ok else "hole_rejected", "piece": piece, "cell": list(cell), "origin": "buraco",
			"rank": 1, "custo": 1.0, "margem": 1.4, "confianca": "sem", "m": 1, "regra": regra}


def _placed(piece, cell, t):
	return {"t": t, "action": "placed", "piece": piece, "cell": list(cell), "origin": "buraco", "theta_deg": 10.0}


def _rot(piece, cell, t, desfaz=False):
	e = {"t": t, "action": "piece_rotated", "piece": piece, "cell": list(cell), "theta_deg": -170.0, "antes": 10.0, "graus": 180}
	if desfaz:
		e["desfaz"] = True
	return e


class _Evs:
	def __init__(self, evs):
		self.evs = evs

	def events(self):
		return self.evs


def test_rotation_failure_counts_place_hit_and_rotation_miss():
	evs = [_hc("P1", (2, 3), "testar_1a", "t1"), _placed("P1", (2, 3), "t1"), _rot("P1", (2, 3), "t2")]
	assert rotation_failures(evs) == {0: 1}
	c = F.rule_counter(_Evs(evs), "testar_1a")
	assert (c["acertos"], c["falhas"], c["total"]) == (1, 0, 1)          # o lugar estava certo
	assert c["lugar"] == {"acertos": 1, "falhas": 0}
	assert c["rotacao"] == {"certas": 0, "erradas": 1, "total": 1}       # a rotação não
	assert (c["janela"]["falhas"], c["janela"]["falhas_rotacao"], c["janela"]["falhas_lugar"]) == (1, 1, 0)


def test_rotation_undone_is_not_a_failure():
	evs = [_hc("P1", (2, 3), "testar_1a", "t1"), _placed("P1", (2, 3), "t1"), _rot("P1", (2, 3), "t2"), _rot("P1", (2, 3), "t3", desfaz=True)]
	assert rotation_failures(evs) == {}
	assert F.rule_counter(_Evs(evs), "testar_1a")["rotacao"]["erradas"] == 0


def test_pause_sums_place_and_rotation_failures():
	evs = []
	for k, (p, ok) in enumerate((("P1", False), ("P2", False), ("P3", True))):
		evs.append(_hc(p, (1, k + 1), "testar_1a", f"t{k}", ok=ok))
		if ok:
			evs.append(_placed(p, (1, k + 1), f"t{k}"))
	assert not F.rule_counter(_Evs(evs), "testar_1a")["em_pausa"]        # 2 falhas de lugar: ainda não
	evs.append(_rot("P3", (1, 3), "t9"))
	c = F.rule_counter(_Evs(evs), "testar_1a")
	assert c["janela"]["falhas"] == 3 and c["em_pausa"]                  # + 1 de rotação = 3 em 20: pausa
	assert not F.rule_counter(_Evs(evs), "uma_vizinha")["em_pausa"]      # só a regra dessa decisão


def test_rotate_placed_round_trip(tmp_path):
	pr, ids = _alta_project(tmp_path)
	A = ids["A"]
	pr.hole_confirm(A, (2, 3), meta={"rank": 1, "custo": 0.7, "margem": 1.4, "confianca": "sem", "m": 1, "regra": "testar_1a"},
					theta_deg=30.0)
	pr.save()
	r = confirm(pr, A, rotate=180, requery=False)
	assert "error" not in r, r
	p = pr.piece(A)
	assert p.estado == "colocada" and tuple(p.celula) == (2, 3)
	assert p.theta_deg == pytest.approx(-150.0)
	ev = pr.events()[-1]
	assert ev["action"] == "piece_rotated" and ev["antes"] == 30.0 and ev["graus"] == 180 and ev["regra"] == "testar_1a"
	assert F.placed_theta(pr, A) == pytest.approx(-150.0)                 # o molde usa a pose nova
	assert F.rule_counter(pr, "testar_1a")["rotacao"]["erradas"] == 1
	pr2 = Project.open(pr.path)
	assert pr2.piece(A).theta_deg == pytest.approx(-150.0)
	assert replay(pr2.log_path, pr2.profile)[0] == pr2.board
	assert pr2.check_invariants(disk=True) == []
	r = confirm(pr2, A, unrotate=True, requery=False)
	assert "error" not in r, r
	assert pr2.piece(A).theta_deg == pytest.approx(30.0)
	assert F.rule_counter(pr2, "testar_1a")["rotacao"]["erradas"] == 0
	assert "error" in confirm(pr2, A, unrotate=True, requery=False)       # nada mais a desfazer


def test_rotate_refuses_bad_input(tmp_path):
	pr, ids = _alta_project(tmp_path)
	with pytest.raises(StateError):
		pr.rotate_placed(ids["A"], 180)                                  # solta: não está colocada
	with pytest.raises(StateError):
		pr.rotate_placed(ids["C"], 45)                                   # só 90/180/270
	ev = pr.rotate_placed(ids["C"], 270)
	assert ev["graus"] == 270 and pr.piece(ids["C"]).celula == (2, 2)


def test_rotation_moves_the_mould_side(tmp_path):
	"""A pose nova muda que lado da peça colocada olha para o buraco (o molde usa ``placed_theta``)."""
	pr, ids = _alta_project(tmp_path)
	C = ids["C"]
	cache = F._Cache(pr, F.calibration(pr))
	sh = cache.shape(C)
	d0 = F.board_dirs(sh, F.placed_theta(pr, C))
	pr.rotate_placed(C, 180)
	d1 = F.board_dirs(sh, F.placed_theta(pr, C))
	assert d1["E"] == d0["W"] and d1["N"] == d0["S"]


def test_chain_open_rule(tmp_path):
	"""D (R2): sem cartão de 1 vizinha sobre uma peça posta com 1 vizinha que ainda só tem essa ligação."""
	pr, ids = _alta_project(tmp_path)
	A, D = ids["A"], ids["D"]
	pr.hole_confirm(A, (1, 2), meta={"rank": 1, "custo": 0.7, "margem": 1.6, "confianca": "media", "m": 1, "regra": "uma_vizinha"},
					theta_deg=0.0)
	hole = {"cell": (1, 1), "m": 1, "sides": [{"direction": "E", "piece": A}]}
	assert F._placed_by(pr)[A] == "uma_vizinha"
	assert F.chain_open(pr, hole, F._placed_by(pr)) == A          # A só tem C (2,2) além do buraco
	assert F.chain_open(pr, dict(hole, m=2), F._placed_by(pr)) is None
	pr.rotate_placed(A, 180)                                       # o Tiago conferiu a rotação na mesa: deixa de travar
	assert F._placed_by(pr)[A] == "rodada_por_ti" and F.chain_open(pr, hole, F._placed_by(pr)) is None
	pr.unrotate_placed(A)
	assert F.chain_open(pr, hole, F._placed_by(pr)) == A
	pr.place(D, (1, 3), theta_deg=0.0)                             # 2.ª vizinha de A: a cadeia fecha
	assert F.chain_open(pr, hole, F._placed_by(pr)) is None


def test_rotation_alt_and_ambiguity_flag():
	"""D (R1): ``rotation_alt`` devolve a 2.ª rotação da mesma peça; com 1 vizinha e margem < MROT_AMBIGUA o candidato fica
	``rot_ambigua``. Peça TBTB contra um lado T: as duas rotações que põem um B nesse lado custam o mesmo."""
	import numpy as np
	from types import SimpleNamespace as NS
	cost = np.array([[1.0, np.inf, 1.05, np.inf]])                 # P = 1, 4 lados: B nos lados 0 e 2
	per = [{"cost": cost}]
	hole = F.HoleQuery(cell=(2, 2), sides=[NS(direction="W")], zone=None, f_required=())
	cal = F.FitCalibration(f_rule=False)
	rb, jb, ra, ja = F.rotation_alt(hole, None, per, np.array([F.DIR_IDX["W"]]), 0, cal)
	assert {rb, ra} == {(0 - F.DIR_IDX["W"]) % 4, (2 - F.DIR_IDX["W"]) % 4} and jb == 1.0 and ja == 1.05
	assert ja / jb < F.MROT_AMBIGUA


def test_server_rodar_e_inversa(tmp_path):
	"""``POST /api/confirm`` ``acao: rodar`` grava ``piece_rotated`` e devolve o inverso (``rodar_desfazer``), que repõe a pose
	e devolve por sua vez o ``rodar`` (o «Desfazer» / «Refazer» da GUI nova)."""
	pytest.importorskip("httpx")
	from fastapi.testclient import TestClient
	from src.interface import server as S
	pr, ids = _alta_project(tmp_path)
	C = ids["C"]
	th0 = pr.piece(C).theta_deg
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	cl = TestClient(S.create_app(gui))
	assert "error" in cl.post("/api/confirm", json={"acao": "rodar", "piece": C, "graus": 45}).json()
	r = cl.post("/api/confirm", json={"acao": "rodar", "piece": C, "graus": 90}).json()
	assert r.get("ok"), r
	assert r["inversa"] == {"url": "/api/confirm", "body": {"acao": "rodar_desfazer", "piece": C}}
	assert any(e["action"] == "piece_rotated" for e in r["escritos"])
	assert gui.pr.piece(C).theta_deg == pytest.approx(((th0 + 90 + 180) % 360) - 180)
	r2 = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
	assert r2.get("ok"), r2
	assert gui.pr.piece(C).theta_deg == pytest.approx(th0)
	assert r2["inversa"]["body"] == {"acao": "rodar", "piece": C, "graus": 90}
	gui.stop()


def test_rot_ambiguous_threshold_is_1_30():
	"""Decisão do Tiago (ronda 2026-12-01 «rotação e recorte»): MROT_AMBIGUA = 1,30; a margem de rotação de P0955 no
	leave-one-out (1,236) passa a dar o cartão das duas orientações; só com 1 vizinha."""
	assert F.MROT_AMBIGUA == pytest.approx(1.30)
	assert F.rot_ambiguous(1, 1.236) is True
	assert F.rot_ambiguous(1, 1.31) is False
	assert F.rot_ambiguous(2, 1.0) is False
	assert F.rot_ambiguous(1, None) is False


def test_orient_by_image_orders_the_two_orientations(monkeypatch):
	"""2b: num candidato de rotação ambígua, a imagem põe à frente a orientação com ΔE pelo menos ROT_IMG_DELTA mais
	baixo (θ, rot e o custo da orientação trocados; J do ranking igual); diferença menor = «indecisa», ordem da forma;
	candidatos não ambíguos ficam como estão."""
	import src.imagem.locate as L
	from types import SimpleNamespace as NS
	dE = {}
	monkeypatch.setattr(L, "render_item", lambda rgba, sh, th, art, mmpp: th)
	monkeypatch.setattr(L, "de_cell", lambda th, l, c, art: {"dE": dE[th]})
	art = NS(has_art=lambda l, c: True)
	pr = NS(crop_rgba=lambda pid: object(), shape=lambda pid: object(), profile=NS(dpi=300.0), path="projeto", piece_mm_per_px=lambda pid: 25.4 / 300)
	monkeypatch.setattr("src.desenho.render.piece_asset_sig", lambda project, pid: pid)

	def hole(alt_de):
		F._ORIENT_MEMO.clear()                                    # the image differences of this test change under the same key
		dE.clear()
		dE.update({10.0: 9.0, 190.0: alt_de})
		c = {"id": "P1", "rank": 1, "rot_ambigua": True, "theta_deg": 10.0, "theta_alt": 190.0, "rot": 0, "rot_alt": 2,
			 "J": 0.7, "J_alt": 0.9}
		other = {"id": "P2", "rank": 2, "rot_ambigua": False, "theta_deg": 5.0, "theta_alt": None}
		return {"cell": (2, 2), "candidates": [c, other], "reasons": []}

	h = hole(7.9)
	assert F.orient_by_image(pr, [h], art=art) == 1
	c = h["candidates"][0]
	assert (c["theta_deg"], c["theta_alt"], c["rot"], c["rot_alt"]) == (190.0, 10.0, 2, 0)
	assert c["J"] == 0.7 and c["J_orient"] == 0.9 and c["J_alt"] == 0.7 and c["orient_imagem"] == "trocada"
	assert "theta_alt" not in h["candidates"][1] or h["candidates"][1]["theta_alt"] is None
	assert "orient_imagem" not in h["candidates"][1]
	h = hole(8.5)                                                 # diferença 0,5 < ROT_IMG_DELTA: a forma manda
	assert F.orient_by_image(pr, [h], art=art) == 0
	assert h["candidates"][0]["theta_deg"] == 10.0 and h["candidates"][0]["orient_imagem"] == "indecisa"
	h = hole(10.5)
	assert F.orient_by_image(pr, [h], art=art) == 0
	assert h["candidates"][0]["theta_deg"] == 10.0 and h["candidates"][0]["orient_imagem"] == "mantida"
