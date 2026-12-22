"""Gémea decidida pela forma e pela imagem juntas (``twin_tmax`` numa zona do perfil, ronda 2026-12-22): sintético, rápido.
Números nos dados reais: docs/diagnostico/gemeos/FORMA_E_IMAGEM.md; negativos reais: tests/test_twin_real.py."""
import dataclasses
from types import SimpleNamespace

import numpy as np
import pytest

import synth
from src.encaixe import query as Q, twin as T
from src.projeto.profile import without_fit_neutral
from src.encaixe.twin import find_twin, image_verdict, nearest_shapes, shape_distances
from test_twin import COLS, ROWS, _decoys, _image_world, _item

GATE = {"twin_tmax": 0.70, "twin_dE_max": 20.0, "twin_dE_ok": 16.0}


def _world(gate=True):
	prof, rgb, art, q, tw, tcell = _image_world({"type": "rot180"})
	if gate:
		prof.image_zones["ceu"].update(GATE)
	return prof, rgb, art, q, tw, tcell


def test_cordas_nao_deitam_fora_a_gemea_certa():
	for gate, quer in ((False, "sem"), (True, "aceite")):
		prof, rgb, art, q, tw, tcell = _world(gate)
		t = _item(rgb, "T", tw, tcell, 90.0)
		# the outline read with one rounded corner 1.6 mm further along its side: the chord moves, the outline does not
		t.shape.sides[0].chord_mm += 1.6
		r = find_twin(q, [t], profile=prof, art=art, zone="ceu")
		assert r["decision"] == quer, r["reasons"]
	assert r["candidates"][0]["id"] == "T" and r["candidates"][0]["chord_ok"] is False
	assert r["candidata_unica"] and r["margin"] is None and r["contraditas"] == []
	assert any("a imagem confirma" in x for x in r["reasons"])


def test_primeira_contradita_da_o_lugar_a_segunda():
	"""A wrong piece with a slightly better outline used to hide the right one (the query was thrown out whole)."""
	prof, rgb, art, q, tw, tcell = _world()
	rng = np.random.default_rng(3)
	good = _item(rgb, "T", tw + rng.normal(0, 0.12, tw.shape), tcell, 90.0)
	bad = _item(rgb, "X", tw, (4, 4), 20.0)
	d, _ = shape_distances(q.shape, [bad.shape, good.shape])
	assert d[0] < d[1] <= GATE["twin_tmax"]
	r = find_twin(q, [bad, good], profile=prof, art=art, zone="ceu")
	assert r["candidates"][0]["id"] == "T" and [c["id"] for c in r["contraditas"]] == ["X"], r["reasons"]
	assert any(x.startswith("a imagem contradiz X") for x in r["reasons"])
	# alone, the wrong one is not proposed and the list says why
	r2 = find_twin(q, [bad], profile=prof, art=art, zone="ceu")
	assert r2["decision"] == "sem" and r2["candidates"] == []
	pr = SimpleNamespace(pieces={"X": 1}, piece=lambda pid: SimpleNamespace(lote=9, n_no_lote=12))
	x = Q._image_contradiction(pr, "gemeo", r2, tcell, "Q")
	assert x["piece"] == "X" and x["motivo"] == "imagem_contradiz" and x["cand_ids"] == ["X"] and x["dE"] > 20
	assert Q._image_contradiction(pr, "gemeo", r, tcell, "Q") is None


def test_duas_que_passam_ficam_a_confirmar():
	prof, rgb, art, q, tw, tcell = _world()
	rng = np.random.default_rng(4)
	a = _item(rgb, "A", tw + rng.normal(0, 0.10, tw.shape), tcell, 90.0)
	b = _item(rgb, "B", tw + rng.normal(0, 0.10, tw.shape), tcell, 10.0)
	r = find_twin(q, [a, b], profile=prof, art=art, zone="ceu")
	assert r["decision"] == "ambigua" and r["margin"] is not None and r["margin"] < 1.5 and not r["candidata_unica"]
	assert {c["id"] for c in r["candidates"]} == {"A", "B"}


def test_sem_porta_sem_arte_ou_regra_antiga_fica_como_antes(monkeypatch):
	prof, rgb, art, q, tw, tcell = _world()
	t = _item(rgb, "T", tw, tcell, 90.0)
	monkeypatch.setattr(T, "_twin_by_shape_and_image", lambda *a, **k: pytest.fail("não devia usar a regra nova"))
	assert "contraditas" not in find_twin(q, [t], profile=prof, art=None, zone="ceu")
	assert "contraditas" not in find_twin(q, [t], profile=prof, art=art, zone=None)
	assert "contraditas" not in find_twin(q, [t], profile=prof, art=art, zone="ceu", lone=False)
	monkeypatch.setattr(type(art), "has_art", lambda self, l, c: False)
	r = find_twin(q, [t], profile=prof, art=art, zone="ceu")
	assert "contraditas" not in r and r["decision"] == "ambigua"


def test_image_verdict():
	ceu = {"tmax": 0.7, "dE_max": 20.0, "dE_ok": 16.0}
	posto = {"tmax": 0.7, "dE_max": None, "dE_ok": None}
	im = lambda de, pct=None, passa=False: {"dE": de, **({} if pct is None else {"rank": {"pct": pct, "passa": passa}})}
	assert [image_verdict(im(d), ceu) for d in (15.9, 16.0, 18.0, 20.0, 20.1)] == ["confirma", "confirma", "duvida", "duvida", "contradiz"]
	assert [image_verdict(im(30, p, p <= 0.005), posto) for p in (0.0, 0.005, T.RANK_CONTRADICTS, 1.1 * T.RANK_CONTRADICTS)] == ["confirma", "confirma", "duvida", "contradiz"]
	assert image_verdict(im(5.0), posto) is None and image_verdict(None, ceu) is None and image_verdict(im(float("nan")), ceu) is None


def test_perfil_valida_e_nao_mexe_na_chave_do_encaixe():
	prof, *_ = _world()
	assert prof.zone_twin("ceu") == {"tmax": 0.70, "dE_max": 20.0, "dE_ok": 16.0} and prof.zone_twin("outra") is None
	assert synth.profile(ROWS, COLS).zone_twin("ceu") is None
	base = {"dE_p90": 15.0}
	no_image = {"dE_p90": None, "twin_tmax": 0.7}          # no way to judge the image
	for z in (dict(base, twin_tmax=-1), dict(base, twin_tmax=0.7, twin_dE_max=10.0, twin_dE_ok=12.0), dict(base, twin_tmax=True), no_image):
		with pytest.raises(ValueError):
			dataclasses.replace(synth.profile(ROWS, COLS), image_zones={"ceu": z})
	a = b'"ceu": {"rows": [1, 14], "dE_p90": 50.0, "rotulo": "c"}'
	b = a[:-1] + b', "twin_tmax": 0.70, "twin_dE_max": 20.0, "twin_dE_ok": 16.0}'
	assert without_fit_neutral(a) == without_fit_neutral(b) == a
	# 2026-12-22: o castigo por um lado mau (``rms_max``, ``rms_slope``) soma-se a custos já feitos: ligá-lo não refaz as tiras
	a = b'"aprendido": {"erosion_mm": 0.0, "t_abs": 1.8, "testar_desligadas": ["testar_3"]}'
	b = a.replace(b'"t_abs": 1.8', b'"t_abs": 1.8, "rms_max": 0.8, "rms_slope": 10.0')
	assert b != a and without_fit_neutral(b) == a
	assert without_fit_neutral(a.replace(b"0.0", b"0.6")) != a                # a erosão, essa, muda as tiras


def test_nearest_shapes_igual_a_medir_todas():
	rng = np.random.default_rng(5)
	q = _decoys(1, rng)[0].shape
	S = [d.shape for d in _decoys(140, rng)]
	d, _ = shape_distances(q, S)
	for n in (1, 2, 5):
		o = np.argsort(d, kind="stable")[:n]
		got = nearest_shapes(q, S, n=n)
		assert [k for k, _ in got] == [int(k) for k in o] and [v for _, v in got] == pytest.approx([d[k] for k in o], abs=1e-9)
	assert nearest_shapes(q, [], n=2) == []


# ---------------------------------------------------------------- one loose piece wanted by two places
class _Falso:
	"""``_step_twins`` with a table of distances instead of shapes and images."""

	def __init__(self, tab, pend, soltas):
		self.tab, self.notes, self.suppressed, self.asked = tab, [], [], []
		pcs = {p: SimpleNamespace(id=p, lote=1, n_no_lote=i) for i, p in enumerate(soltas)}
		self.pr = SimpleNamespace(profile=SimpleNamespace(), pieces=pcs, piece=lambda i: pcs[i], shape=lambda i: 1,
								  pending_twins=lambda: [(SimpleNamespace(id=q), tw) for q, tw in pend])
		self.art = None
		self.pool = list(pcs.values())

	def item(self, p):
		return p

	def find_twin(self, q, cands, **kw):
		self.asked.append(q.id)
		c = sorted((self.tab[q.id][x.id], x.id) for x in cands if x.id in self.tab[q.id])
		if not c:
			return {"decision": "sem", "candidates": [], "contraditas": []}
		return {"decision": "ambigua", "margin": None, "contraditas": [], "candidates": [{"id": i, "d1_mm": d} for d, i in c]}


def _corre(monkeypatch, tab, ordem, prior=None, only=None):
	monkeypatch.setattr(Q, "_usable", lambda pr, p: True)
	monkeypatch.setattr(Q, "_zone_kw", lambda pr, c: {})
	cells = {"A": (1, 1), "B": (2, 2), "C": (3, 3)}
	f = _Falso(tab, [(q, cells[q]) for q in ordem], ["p1", "p2", "p3"])
	proposed = {e["piece"] for e in prior or []}
	out = Q._step_twins(f, f.pool, only, None, proposed, set(), prior=prior)
	return {e["query"]: e["piece"] for e in out}, proposed, f


def test_a_peca_vai_para_o_lugar_onde_bate_melhor(monkeypatch):
	tab = {"A": {"p1": 0.40, "p2": 0.60}, "B": {"p1": 0.18}, "C": {"p2": 0.30, "p3": 0.5}}
	for ordem in ("ABC", "CBA", "BCA", "CAB"):
		got, proposed, f = _corre(monkeypatch, tab, ordem)
		assert got == {"B": "p1", "C": "p2"}, ordem          # A loses p1 to B, then p2 to C, and has nothing left
		assert proposed == {"p1", "p2"}


def test_incremental_tira_a_peca_a_um_lugar_antigo_pior(monkeypatch):
	tab = {"A": {"p1": 0.40, "p3": 0.60}, "B": {"p1": 0.18}, "C": {}}
	old = {"origin": "gemeo", "query": "A", "piece": "p1", "cell": [1, 1], "decision": "ambigua", "d1_mm": 0.40}
	other = {"origin": "borda", "query": "Z", "piece": "p2", "cell": [9, 9], "decision": "ambigua", "d1_mm": 0.1}
	prior = [old, other]
	got, proposed, f = _corre(monkeypatch, tab, "ABC", prior=prior, only={(2, 2)})
	assert got == {"B": "p1", "A": "p3"} and prior == [other]
	# and a better old place keeps it
	prior = [dict(old, d1_mm=0.10), other]
	got, _, f = _corre(monkeypatch, dict(tab, B={"p1": 0.18, "p3": 0.2}), "ABC", prior=prior, only={(2, 2)})
	assert got == {"B": "p3"} and len(prior) == 2
