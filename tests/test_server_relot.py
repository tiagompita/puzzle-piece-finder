"""«Mudar de saco» pela GUI (F5 parte 2, 2026-11-30): ``GET /api/relot/previsao`` e ``POST /api/confirm`` ``acao: relot``
(:func:`src.projeto.confirm.relot`, o mesmo do ``--relot`` do CLI) com a ação inversa.

Ida e volta: a folha do meio de um saco vai para outro saco e volta pela inversa; o ``n_no_lote`` de todas as peças
dos dois sacos e o replay do log ficam iguais aos de antes. Uma renumeração de volta (sem números) não os repunha
(a folha deixou um buraco no saco de origem): por isso a inversa leva os números de antes (``numbers=``)."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import server as S  # noqa: E402
from src.leitura.ingest import main as imain  # noqa: E402
from src.projeto.state import Project, StateError, replay  # noqa: E402
from test_ingest_multi import _scan  # noqa: E402
from test_query import _project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	from src.encaixe.query import run_query
	pr, placed, tw, dec = _project(tmp_path)          # S0001: saco 3, nº 1–3
	for k, (n, lote) in enumerate(((2, 3), (2, 3), (1, 4))):   # S0002, S0003 no saco 3 (nº 4–7); S0004 no saco 4 (nº 1)
		f = _scan(tmp_path / f"s{k}.png", n, seed=10 + k)
		assert imain([f, "--lote", str(lote), "--project", pr.path]) == 0
	pr = Project.open(pr.path)
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	yield gui, TestClient(S.create_app(gui)), pr.path
	gui.stop()


def _numbers(path):
	pr = Project.open(path)
	return {p.id: (p.lote, p.n_no_lote) for p in pr.pieces.values()}, pr


def _replay_ok(pr):
	rb, rp = replay(pr.log_path, pr.profile)
	assert rb == pr.board and rp == pr.model.pieces_state()
	assert pr.check_invariants(disk=True) == []


def test_relot_ida_e_volta(env):
	gui, cl, path = env
	before, pr0 = _numbers(path)
	mine = sorted(pid for pid, p in pr0.pieces.items() if p.scan_id == "S0002")
	assert [before[p] for p in mine] == [(3, 4), (3, 5)]
	r = cl.get("/api/relot/previsao", params={"scan": "S0002", "lote": 4})
	assert r.status_code == 200, r.text
	pv = r.json()
	assert pv["n_pecas"] == 2 and pv["lote_atual"] == 3 and pv["lote_novo"] == 4 and not pv["igual"]
	assert {k: v[1] for k, v in pv["numeros"].items()} == {mine[0]: 2, mine[1]: 3}    # depois do nº 1 do saco 4
	assert 3 in pv["sacos"] and 4 in pv["sacos"]
	r = cl.post("/api/confirm", json={"acao": "relot", "scans": ["S0002"], "lote": 4})
	assert r.status_code == 200, r.text
	d = r.json()
	assert {k: v[1] for k, v in d["numeros"].items()} == {k: v[1] for k, v in pv["numeros"].items()}   # previsão = resultado
	inv = d["inversa"]
	assert inv["url"] == "/api/confirm" and inv["body"]["acao"] == "relot" and inv["body"]["lote"] == 3
	mid, pr1 = _numbers(path)
	assert [mid[p] for p in mine] == [(4, 2), (4, 3)]
	_replay_ok(pr1)
	# sem os números, voltar ao saco 3 renumeraria a seguir ao maior (nº 8, 9), não os de antes
	back = gui.read(lambda: gui.relot_preview("S0002", 3))
	assert sorted(v[1] for v in back["numeros"].values()) == [8, 9]
	r = cl.post(inv["url"], json=inv["body"])
	assert r.status_code == 200, r.text
	assert r.json()["inversa"]["body"]["lote"] == 4                 # o desfazer do desfazer é a mudança outra vez
	after, pr2 = _numbers(path)
	assert after == before                                          # todas as peças dos dois sacos, sem exceção
	_replay_ok(pr2)
	assert Project.open(path).model.scans["S0002"]["lote"] == 3


def test_relot_recusa(env):
	gui, cl, path = env
	pr = gui.pr
	sid = pr.add_scan(None, dpi=300, lote=None, kind="montado")
	pr.save()
	for body, txt in (({"acao": "relot", "scans": ["S9999"], "lote": 2}, "desconhecida"),
					  ({"acao": "relot", "scans": ["S0002"], "lote": 0}, "1 ou mais"),
					  ({"acao": "relot", "scans": ["S0002", "S0004"], "lote": 5}, "sacos diferentes"),
					  ({"acao": "relot", "scans": [sid], "lote": 5}, "legado")):
		r = cl.post("/api/confirm", json=body)
		assert r.status_code == 400 and txt in r.json()["error"], (body, r.text)
	r = cl.get("/api/relot/previsao", params={"scan": sid, "lote": 2})
	assert r.status_code == 400 and "legado" in r.json()["error"]


def test_set_lote_numbers(tmp_path):
	pr, *_ = _project(tmp_path)
	ids = sorted(pr.pieces)
	with pytest.raises(StateError):
		pr.set_lote(["S0001"], 5, numbers={ids[0]: 1})                 # falta uma peça da folha
	with pytest.raises(StateError):
		pr.set_lote(["S0001"], 5, numbers={p: 1 for p in ids})          # números repetidos
	ev = pr.set_lote(["S0001"], 5, numbers={p: 10 + k for k, p in enumerate(ids)})
	assert ev["pieces"] == {p: 10 + k for k, p in enumerate(ids)}
	assert [pr.piece(p).n_no_lote for p in ids] == [10, 11, 12]
	assert pr.lote_plan(["S0001"], 6)[2] == {p: k + 1 for k, p in enumerate(ids)}   # a previsão não grava
	assert pr.piece(ids[0]).lote == 5
