"""Estado especulativo do Montar (ronda 2026-12-01, ponto A): ``Gui.especular`` calcula em fundo, só em memória
(:class:`src.encaixe.especular.SpecProject`), a fila do Montar e o ranking dos buracos depois de «Encaixa» / «Não encaixa» de um
cartão de buraco; na escrita real do mesmo pedido sobre a mesma versão do registo o ranking especulativo é publicado em
vez de recalculado.

Projeto sintético de ``test_server_alta``: o buraco (2,3) é ``alta`` com a peça A."""
import hashlib
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import server as S  # noqa: E402
from src.encaixe.especular import SPEC_VERSION, SpecProject  # noqa: E402
from src.projeto.state import Project  # noqa: E402
from test_server_alta import _alta_project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=False)
	gui.holes_json(wait=True)
	yield gui, pr, ids
	gui.stop()


def _tree(path):
	out = {}
	for root, _dirs, files in os.walk(path):
		for f in files:
			fp = os.path.join(root, f)
			with open(fp, "rb") as fh:
				out[os.path.relpath(fp, path)] = hashlib.sha1(fh.read()).hexdigest()
	return out


def _req(ids, confirm=True):
	return {"url": f"/api/holes/2/3/{'confirmar' if confirm else 'rejeitar'}", "body": {"piece": ids["A"]}}


def _plain(o, drop=("versao",)):
	o = json.loads(json.dumps(o, default=float))
	for k in drop:
		o.pop(k, None)
	o.get("resumo", {}).pop("segundos", None)
	return o


def test_spec_project_never_writes(env):
	gui, pr, ids = env
	before = _tree(pr.path)
	sp = SpecProject(gui.pr)
	sp.hole_confirm(ids["A"], (2, 3), meta={"rank": 1}, theta_deg=0.0)
	sp.save()
	assert sp.board[(2, 3)]["peca_id"] == ids["A"] and gui.pr.board[(2, 3)]["estado"] == "vazia"
	assert [e["action"] for e in sp.spec_events()] == ["hole_confirmed", "placed"]
	assert sp.check_invariants(disk=True) == []
	assert _tree(pr.path) == before


@pytest.mark.parametrize("confirm", [True, False])
def test_speculation_equals_the_normal_computation(env, confirm):
	"""Verification mode: the write ignores the speculation and recomputes; both must be equal field by field."""
	gui, pr, ids = env
	gui._spec_verify = True
	before = _tree(pr.path)
	r = gui.especular(_req(ids, confirm), wait_s=60)
	assert r["estado"] == "pronto", r
	assert r["versao"] == gui.version() and r["montar"]["versao"] == SPEC_VERSION
	assert _tree(pr.path) == before                       # nothing written while speculating
	key = gui._spec_key(_req(ids, confirm)["url"], _req(ids, confirm)["body"])
	spec = dict(gui._spec[key])
	n0 = len(gui.pr.events())
	w = gui.hole_action(2, 3, {"piece": ids["A"]}, confirm_it=confirm)
	assert "error" not in w, w
	written = gui.pr.events()[n0:]
	th = gui._holes_thread
	if th is not None:
		th.join()
	holes = gui.holes_json(wait=True)
	assert _plain(spec["holes"]) == _plain(holes)
	assert _plain(r["montar"]) == _plain(gui.montar_json(None))
	assert [{k: v for k, v in e.items() if k != "t"} for e in spec["eventos"]] == [{k: v for k, v in e.items() if k != "t"} for e in written]
	assert gui.spec_stats["usadas"] == 0


@pytest.mark.parametrize("acao", ["place", "reject", "position_known"])
def test_the_other_cards_are_speculated_too(env, acao):
	"""2026-12-22: the twin / picture / «guardar» cards write through ``/api/confirm``; before, only the hole cards were
	computed ahead and the others waited for the whole ranking after every click. Equal field by field, and used."""
	gui, pr, ids = env
	from src.encaixe.query import _Ctx, _enrich, _entry, write_fetch
	e = _entry(gui.pr, "imagem", ids["A"], (2, 3), "aceite", margin=1.3, reasons=["teste"], theta_img=10.0)
	e = dict(_enrich(_Ctx(gui.pr, False), e, False), ordem=1, grupo="coloca_agora", vizinhas_montadas=2)
	write_fetch(gui.pr, [e], [], [])          # the card on the screen (what «reject» looks up)
	body = {"acao": acao, "piece": ids["A"], "cell": [2, 3], "origin": "imagem"}          # as the card asks it (src/interface/montar.py)
	if acao == "position_known":
		body["theta_deg"] = 10.0
	before = _tree(pr.path)
	r = gui.especular({"url": "/api/confirm", "body": body}, wait_s=60)
	assert r["estado"] == "pronto", r
	assert _tree(pr.path) == before
	n0 = len(gui.pr.events())
	assert gui.confirm(body)["ok"]
	assert gui.spec_stats["usadas"] == 1
	acts = [e["action"] for e in gui.pr.events()[n0:] if e["action"] != "fetch_listed"]
	assert acts[:1] == {"place": ["placed"], "position_known": ["position_known"]}.get(acao, acts[:1])
	used, montar = _plain(gui._holes[1]), _plain(gui.montar_json(None))
	gui._holes = gui._montar_cache = None
	assert used == _plain(gui.holes_json(wait=True))
	assert montar["itens"] == _plain(gui.montar_json(None))["itens"] == _plain(r["montar"])["itens"]


def test_speculation_is_used_by_the_same_write(env):
	gui, pr, ids = env
	r = gui.especular(_req(ids), wait_s=60)
	assert r["estado"] == "pronto"
	gui.hole_action(2, 3, {"piece": ids["A"]}, confirm_it=True)
	assert gui.spec_stats["usadas"] == 1
	key = (gui.version(), id(gui.pr))
	assert gui._holes is not None and gui._holes[0] == key and gui._holes[1]["versao"] == key[0]
	used = _plain(gui._holes[1])
	gui._holes = None
	assert used == _plain(gui.holes_json(wait=True))       # the published ranking is the normal one
	assert gui._spec == {}                                 # every speculation of the old version discarded


def test_speculation_discarded_when_the_log_changed(env):
	gui, pr, ids = env
	assert gui.especular(_req(ids), wait_s=60)["estado"] == "pronto"
	gui.confirm({"acao": "cell_empty", "cell": [1, 1]})       # another write in between
	assert gui._spec == {}
	gui.hole_action(2, 3, {"piece": ids["A"]}, confirm_it=True)
	assert gui.spec_stats["usadas"] == 0 and gui.spec_stats["sem"] >= 1


def test_endpoint_and_non_speculable_requests(env):
	gui, pr, ids = env
	client = TestClient(S.create_app(gui))
	r = client.post("/api/especular", json=dict(_req(ids), espera=30)).json()
	assert r["estado"] == "pronto" and r["montar"]["itens"] is not None
	for body in ({"acao": "discard", "piece": ids["A"]}, {"acao": "place"}):       # not a card's button; no piece
		assert client.post("/api/especular", json={"url": "/api/confirm", "body": body}).json()["estado"] == "sem"
	# a card's button that the write would refuse: the speculation says so and the click goes the normal way
	assert client.post("/api/especular", json={"url": "/api/confirm", "body": {"acao": "place", "piece": ids["A"]}, "espera": 30}).json()["estado"] == "erro"
	assert client.get("/api/status").json()["especulacao"]["calculadas"] >= 1


def test_stop_ends_the_worker(env):
	gui, pr, ids = env
	gui.especular(_req(ids), wait_s=60)
	th = gui._spec_thread
	assert th is not None
	gui.stop()
	th.join(10)
	assert not th.is_alive()
	assert isinstance(Project.open(pr.path), Project)
