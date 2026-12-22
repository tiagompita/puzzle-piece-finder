"""Regras da ronda 2026-12-03 (``privado/prompts/2026-12-03-regras-redigitalizar.md``), todas desligadas por omissão:

* A ``resgate_cordas`` (R2a): buraco com m >= 3 sem regra por d1 > t_abs / nenhuma finita, refeito com ``chord_cut = None``;
* C ``pausa_por_lugar`` (R4 com «pool mudou») e ``pausa_regra_off``;
* D ``recusa_expira`` (R5): uma recusa feita com menos vizinhas volta uma só vez;
* ``fim_faixas_off``: faixas do «fim da zona» desligadas.
"""
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fit as TF  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.leitura.shape import analyse  # noqa: E402
from src.projeto.state import Project  # noqa: E402
from test_shape import MMPP, make_piece  # noqa: E402


# ---------------------------------------------------------------- interruptores
def test_interruptores_desligados_por_omissao_e_lidos_do_perfil():
	c = F.FitCalibration()
	assert not (c.resgate_cordas or c.pausa_por_lugar or c.recusa_expira) and c.pausa_regra_off == () and c.fim_faixas_off == ()
	assert c.switches() == {}
	base = F.FitCalibration.from_profile(SimpleNamespace(calibration={"buraco": {"t_abs": 2.6}}))
	for k in ("resgate_cordas", "pausa_por_lugar", "pausa_regra_off", "recusa_expira", "fim_faixas_off"):
		assert k not in base.to_dict()                      # desligados: o dicionário de antes, igual
	on = F.FitCalibration.from_profile(SimpleNamespace(calibration={"buraco": {
		"t_abs": 2.6, "resgate_cordas": True, "pausa_por_lugar": True, "pausa_regra_off": ["fim_zona", "testar_3"],
		"recusa_expira": True, "fim_faixas_off": ["m1_lt115"]}}))
	assert on.resgate_cordas and on.pausa_por_lugar and on.recusa_expira
	assert on.pausa_regra_off == ("fim_zona", "testar_3") and on.fim_faixas_off == ("m1_lt115",)
	assert on.to_dict()["pausa_regra_off"] == ["fim_zona", "testar_3"] and on.to_dict()["resgate_cordas"] is True
	assert F.rule_enabled(on, F.REGRA_RESGATE) and not F.rule_enabled(base, F.REGRA_RESGATE)
	assert F.rule_enabled(base, "testar_2a") and not F.rule_enabled(base, F.REGRA_FIM)


def test_fim_faixas_off_desliga_so_essa_faixa():
	cal = F.FitCalibration(t_abs=2.5, fim_faixas_off=("m1_lt115",))
	assert F.fim_band(1, 1.0, 1.05, cal) is None             # m = 1, margem < 1,15: desligada
	assert F.fim_band(1, 1.0, 1.2, cal) == 0.862              # as outras ficam
	assert F.fim_band(2, 1.0, 1.1, cal) == 1.0
	assert F.fim_band(1, 1.0, 1.05, F.FitCalibration(t_abs=2.5)) == 0.768


def test_pausa_regra_off_nunca_poe_a_regra_em_pausa():
	ev = {"action": "hole_rejected", "origin": "buraco", "rank": 1, "regra": F.REGRA_FIM, "confianca": "sem", "t": "x"}
	pr = SimpleNamespace(events=lambda: [ev] * 12)
	assert F.rule_counter(pr, F.REGRA_FIM)["em_pausa"]
	off = F.FitCalibration(pausa_regra_off=(F.REGRA_FIM,))
	c = F.rule_counter(pr, F.REGRA_FIM, calib=off)
	assert not c["em_pausa"] and not c["janela"]["em_pausa"] and c["pausa_desligada"] and c["janela"]["falhas"] == 12
	assert "pausa_desligada" not in F.rule_counter(pr, F.REGRA_FIM)
	ev2 = dict(ev, regra="testar_2a")
	pr2 = SimpleNamespace(events=lambda: [ev2] * 3)
	assert F.rule_counter(pr2, "testar_2a", calib=off)["em_pausa"]     # as outras regras mantêm a pausa


# ---------------------------------------------------------------- C: pausa por lugar
def _rej(piece, cell, i_t="x", origin="buraco", top3=None):
	e = {"action": "hole_rejected", "piece": piece, "cell": list(cell), "origin": origin, "t": i_t}
	if top3 is not None:
		e["top3"] = top3
	return e


def _placed(piece, cell):
	return {"action": "placed", "piece": piece, "cell": list(cell), "t": "x"}


def test_pausa_por_lugar_duas_recusas_desde_a_ultima_vizinha():
	H = (5, 5)
	evs = [_placed("N", (4, 5)), _rej("A", H)]
	assert F.place_pause(F.rejection_history(evs), H) is None            # uma recusa só
	evs.append(_rej("B", H))
	pp = F.place_pause(F.rejection_history(evs), H)
	assert pp == {"recusas": 2, "ultima_recusa_i": 2, "vizinha_i": 0}
	# a vizinha nova tira a pausa
	assert F.place_pause(F.rejection_history(evs + [_placed("W", (5, 4))]), H) is None
	# recusas de antes da última vizinha não contam
	assert F.place_pause(F.rejection_history([_rej("A", H), _rej("B", H), _placed("N", (4, 5)), _rej("C", H)]), H) is None
	# recusa desfeita não conta
	und = {"action": "rejection_undone", "piece": "B", "cell": list(H), "origin": "buraco", "t": "x"}
	assert F.place_pause(F.rejection_history(evs + [und]), H) is None


def test_pausa_por_lugar_sai_quando_o_pool_muda():
	H = (5, 5)
	evs = [_placed("N", (4, 5)), _rej("A", H), _rej("B", H, top3=["B", "X", "Y"])]
	assert F.place_pause(F.rejection_history(evs), H) is not None
	assert F.place_pause(F.rejection_history(evs + [{"action": "piece_added", "piece": {"id": "P9"}, "t": "x"}]), H) is None
	assert F.place_pause(F.rejection_history(evs + [_placed("X", (9, 9))]), H) is None     # uma das 3 primeiras posta noutro lugar
	assert F.place_pause(F.rejection_history(evs + [_placed("Z", (9, 9))]), H) is not None   # outra peça: não
	# sem top3 no evento: o registo de previsões (top3_of)
	evs2 = [_placed("N", (4, 5)), _rej("A", H), _rej("B", H), _placed("Q", (9, 9))]
	hist = F.rejection_history(evs2)
	assert F.place_pause(hist, H) is not None
	assert F.place_pause(hist, H, top3_of=lambda i, cell: ["B", "Q", "R"] if (i, tuple(cell)) == (2, H) else None) is None


# ---------------------------------------------------------------- D: recusa que expira
def test_recusa_expira_uma_so_vez():
	H = (5, 5)
	evs = [_placed("N", (4, 5)), _rej("A", H)]
	assert F.expirable(F.rejection_history(evs), H) == []                  # ainda com as mesmas vizinhas
	evs.append(_placed("W", (5, 4)))
	assert F.expirable(F.rejection_history(evs), H) == ["A"]
	assert F.expirable(F.rejection_history(evs + [_rej("A", H)]), H) == []  # recusada de novo: nunca mais


# ---------------------------------------------------------------- A: resgate das cordas (puro)
def _rescue_case():
	hole, _ = TF._hole(("N", "E", "S"))
	pts = make_piece(TF.TRUE_KINDS, deltas=(0.8, -0.5, 0.6, -0.9), corners=[(0, 0), (18.5 + 1.4, 0), (18.5, 18.5), (0, 18.5)]) * MMPP
	true = TF._item("T", analyse(pts / MMPP, MMPP))
	pool = [x for x in TF._decoys(25) if x.id not in ("D21", "D18")] + [true]
	return hole, F.pool_arrays(pool)


def test_resgate_das_cordas_so_quando_o_normal_nao_da_regra():
	hole, pa = _rescue_case()
	cal = F.FitCalibration(chord_cut=1.0, t_abs=0.4, f_rule=False, resgate_cordas=True)
	r = F.rank_hole(hole, pa, calib=cal, sigma=1)
	assert r["d1"] > cal.t_abs and r["sugestao"] is None and all(e["id"] != "T" for e in r["ranking"])
	r3 = F._chord_rescue(r, hole, pa, cal, 1, 3, (), True)
	assert r3["sugestao"] == F.REGRA_RESGATE and r3["candidates"][0]["id"] == "T"
	assert r3["d1"] <= cal.t_abs and r3["margin"] >= F.RESGATE_MARGEM and r3["confidence"] == r["confidence"] == "sem"
	assert r3["resgate"]["d1_normal"] == r["d1"] and r3["calib"] == r["calib"]
	# condições: zona sem dE_p90, m < 3, rejeitada, margem baixa
	assert F._chord_rescue(r, hole, pa, cal, 1, 3, (), False) is r
	h2, _ = TF._hole(("N", "E"))
	r2 = F.rank_hole(h2, pa, calib=cal, sigma=1)
	assert F._chord_rescue(r2, h2, pa, cal, 1, 3, (), True) is r2
	assert F._chord_rescue(r, hole, pa, cal, 1, 3, ("T",), True)["candidates"][0]["id"] != "T" or \
		F._chord_rescue(r, hole, pa, cal, 1, 3, ("T",), True) is r
	# o normal já dá regra (d1 <= t_abs): não mexe
	cal_hi = F.FitCalibration(chord_cut=1.0, t_abs=5.0, f_rule=False, resgate_cordas=True)
	rr = F.rank_hole(hole, pa, calib=cal_hi, sigma=1)
	assert F._chord_rescue(rr, hole, pa, cal_hi, 1, 3, (), True) is rr


def test_afetacao_poe_o_resgate_depois_das_faixas_e_antes_do_resto():
	t = F._assign_tier
	assert t({"sugestao": "testar_3"}) < t({"sugestao": F.REGRA_RESGATE}) < t({"sugestao": F.REGRA_FIM}) == t({"sugestao": None})


# ---------------------------------------------------------------- integração (projeto sintético do test_server_alta)
def _project(tmp_path, buraco=None):
	from test_server_alta import _alta_project
	pr, ids = _alta_project(tmp_path)
	if buraco:
		fp = pr.p(pr.meta.get("puzzle", "puzzle.json"))
		with open(fp, encoding="utf-8") as f:
			d = json.load(f)
		d.setdefault("calibration", {}).setdefault("buraco", {}).update(buraco)
		with open(fp, "w", encoding="utf-8") as f:
			json.dump(d, f)
		pr = Project.open(pr.path)
	return pr, ids


def _hole23(res):
	return next(h for h in res["holes"] if tuple(h["cell"]) == (2, 3))


def test_rank_all_recusa_expira(tmp_path):
	pr, ids = _project(tmp_path, {"recusa_expira": True})
	A, B = ids["A"], ids["B"]
	pr.unplace(B)                       # (2,3) só com C ao lado
	pr.hole_reject(A, (2, 3), meta={"rank": 1, "m": 1, "regra": "uma_vizinha"})
	pr.place(B, (2, 4), theta_deg=-TF_PSI()["B"])
	pr.save()
	h = _hole23(F.rank_all(pr))
	assert h["recusa_expirada"] == A and h["candidates"][0]["id"] == A and h["sugestao"] == "alta"
	assert any("recusa que expira" in x for x in h["reasons"])
	# desligada: a recusa fica
	pr0 = Project.open(pr.path)
	off = F.calibration(pr0)
	off.recusa_expira = False
	h0 = _hole23(F.rank_all(pr0, calib=off))
	assert "recusa_expirada" not in h0 and all(c["id"] != A for c in h0["candidates"])
	# recusada outra vez: nunca mais
	pr.hole_reject(A, (2, 3), meta={"rank": 1, "m": 2, "regra": "alta", "recusa_expirada": True})
	pr.save()
	h2 = _hole23(F.rank_all(Project.open(pr.path)))
	assert "recusa_expirada" not in h2 and all(c["id"] != A for c in h2["candidates"])


def TF_PSI():
	from test_server_alta import PSI2
	return PSI2


def test_rank_all_pausa_por_lugar(tmp_path):
	pr, ids = _project(tmp_path, {"pausa_por_lugar": True})
	A, E = ids["A"], ids["E"]
	h = _hole23(F.rank_all(pr))
	assert h["sugestao"] == "alta" and "lugar_em_pausa" not in h
	# duas recusas em pé de peças que já não estão no pool (o ranking de (2,3) fica igual: só a pausa o cala)
	for x in ("PX1", "PX2"):
		pr.log_event("hole_rejected", piece=x, cell=[2, 3], origin="buraco", rank=1, m=2, top3=[x, E])
	pr.save()
	h = _hole23(F.rank_all(Project.open(pr.path)))
	assert h["sugestao"] is None and h["lugar_em_pausa"]["recusas"] == 2 and h["candidates"][0]["id"] == A
	assert h["confidence"] == "alta" and any("lugar em pausa" in x for x in h["reasons"])
	# uma das 3 primeiras da última recusa (E) posta noutro lugar: o pool mudou
	pr.place(E, (4, 6), theta_deg=0.0)
	pr.save()
	h = _hole23(F.rank_all(Project.open(pr.path)))
	assert "lugar_em_pausa" not in h


def test_rank_all_desligado_igual_ao_de_antes(tmp_path):
	pr, ids = _project(tmp_path)
	for x in ("PX1", "PX2"):
		pr.log_event("hole_rejected", piece=x, cell=[2, 3], origin="buraco", rank=1, m=2)
	pr.save()
	a = F.rank_all(Project.open(pr.path))
	h = _hole23(a)
	assert h["sugestao"] == "alta" and "lugar_em_pausa" not in h and "recusa_expirada" not in h and "resgate" not in h
	for k in ("resgate_cordas", "pausa_por_lugar", "recusa_expira", "pausa_regra_off", "fim_faixas_off"):
		assert k not in a["calib"]


# ---------------------------------------------------------------- servidor: top3 na recusa, cartão D no Montar
def test_servidor_grava_top3_e_mostra_o_cartao_d(tmp_path):
	pytest.importorskip("httpx")
	from fastapi.testclient import TestClient
	from src.interface import server as S
	pr, ids = _project(tmp_path, {"recusa_expira": True})
	A, B, D = ids["A"], ids["B"], ids["D"]
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "up"), log=None)
	client = TestClient(S.create_app(gui))
	gui.holes_json(wait=True)
	r = client.post("/api/holes/2/3/rejeitar", json={"piece": D})
	assert r.status_code == 200, r.text
	with open(pr.log_path, encoding="utf-8") as f:
		ev = [e for e in map(json.loads, f) if e["action"] == "hole_rejected"][-1]
	assert isinstance(ev["top3"], list) and ev["top3"][0] == A
	# D: A recusada com 1 vizinha, depois B volta
	p2 = Project.open(pr.path)
	p2.unplace(B)
	p2.hole_reject(A, (2, 3), meta={"rank": 1, "m": 1})
	p2.place(B, (2, 4), theta_deg=-TF_PSI()["B"])
	p2.save()
	gui.sync()
	gui.holes_json(wait=True)
	m = client.get("/api/montar").json()
	it = next(x for x in m["itens"] if x["piece"] == A)
	assert it["recusa_expirada"] is True and it["aviso_txt"] == F.RECUSA_EXPIRA_TXT
	assert all("recusa_expirada" not in x for x in m["itens"] if x["piece"] != A)
	r = client.post("/api/holes/2/3/confirmar", json={"piece": A})
	assert r.status_code == 200, r.text
	with open(pr.log_path, encoding="utf-8") as f:
		ev = [e for e in map(json.loads, f) if e["action"] == "hole_confirmed"][-1]
	assert ev["recusa_expirada"] is True and ev["piece"] == A
	gui.stop()
