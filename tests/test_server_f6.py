"""F6 passo 1 (2026-11-30): a GUI nova passa a ser a de omissão e os pares de peças soltas rejeitados entram no
Diagnóstico.

* rotas: a nova em ``/`` (e ``/?ui=novo``); ``/novo/``, ``/index.html`` e, desde o passo 2 (2026-12-06, a antiga
  saiu), ``/antiga/`` levam a ``/`` com a pesquisa; os ficheiros da antiga já não são servidos; a página principal com
  ``Cache-Control: no-cache``; todos os ``src``/``href`` resolvem (200); ``--ui`` só aceita ``novo``;
* ``GET /api/rejeicoes`` → ``pares`` (:func:`src.interface.diagnostico.pares_rejeitados`); «Anular» = ``undo_reject`` com
  ``{pair}`` (``pair_unrejected``), o desfazer = ``redo_reject`` com ``{pair}`` (``pair_rejected``); ida e volta com o
  replay igual; um par com uma peça que já não está solta não é anulável.
"""

import re

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import diagnostico as DG  # noqa: E402
from src.interface import server as S  # noqa: E402
from src.projeto.state import Project, replay, undone_decisions  # noqa: E402
from test_query import _project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	from src.encaixe.query import run_query
	pr, placed, a, b = _project(tmp_path)
	tid = pr.register_pair(a, b)
	pr.reject_pair(tid)
	pr.save()
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	yield gui, TestClient(S.create_app(gui)), pr.path, a, b, tid
	gui.stop()


# ---------------------------------------------------------------- rotas e cache
def test_rotas_nova_em_raiz_e_antiga_leva_a_nova(env):
	gui, cl, *_ = env
	nova = cl.get("/")
	assert nova.status_code == 200 and "<title>Montar</title>" in nova.text and "/novo/novo.js" in nova.text
	assert cl.get("/?ui=novo").text == nova.text
	for url, dest in (("/novo/", "/"), ("/novo", "/"), ("/novo/?peca=P0001", "/?peca=P0001"), ("/novo/index.html", "/"),
					  ("/index.html", "/"), ("/antiga", "/"), ("/antiga/", "/"), ("/antiga/index.html", "/"),
					  ("/antiga/?peca=P0001&contorno=1", "/?peca=P0001&contorno=1")):
		r = cl.get(url, follow_redirects=False)
		assert r.status_code == 307 and r.headers["location"] == dest, (url, r.status_code, r.headers.get("location"))
	assert cl.get("/novo/").text == nova.text                          # o redirecionamento chega à nova
	assert cl.get("/antiga/").text == nova.text
	# F6 passo 2: os ficheiros da GUI antiga saíram (nem em / nem em /antiga/)
	for u in ("/app.js", "/app.css", "/holes.js", "/pose.js", "/editor.js", "/activity.js", "/queue.js",
			  "/antiga/app.js", "/antiga/core.js"):
		assert cl.get(u).status_code == 404, u


def test_paginas_principais_sem_cache(env):
	gui, cl, *_ = env
	for url in ("/", "/?ui=novo"):
		r = cl.get(url)
		assert r.status_code == 200 and r.headers.get("cache-control") == "no-cache", (url, r.headers.get("cache-control"))


def _refs(html):
	return re.findall(r"""(?:src|href)="([^"#]+)\"""", html)


def test_todos_os_ficheiros_da_pagina_resolvem(env):
	gui, cl, *_ = env
	nova = _refs(cl.get("/").text)
	assert nova and all(u.startswith("/") for u in nova), nova         # absolutos: resolvem em / e em /novo/
	for u in nova:
		assert cl.get(u).status_code == 200, u
	assert "/png_core.js" in nova and "/novo/encaixe.js" in nova
	# os ícones da nova (pedidos pelo CSS em /novo/novo.css → /novo/icons/…)
	css = cl.get("/novo/novo.css").text
	for nome in sorted(set(re.findall(r'url\("icons/([a-z0-9-]+\.svg)"\)', css))):
		assert cl.get(f"/novo/icons/{nome}").status_code == 200, nome


def test_ui_por_omissao_e_a_nova():
	assert S._parser().parse_args([]).ui == S.NOVO_UI
	assert S._parser().parse_args(["--ui", "novo"]).ui == S.NOVO_UI      # atalhos antigos (abrir_mesa.ps1) passam-no
	with pytest.raises(SystemExit):
		S._parser().parse_args(["--ui", "antiga"])


# ---------------------------------------------------------------- pares rejeitados
def _rej(cl):
	r = cl.get("/api/rejeicoes")
	assert r.status_code == 200, r.text
	return r.json()


def test_pares_lista_anular_e_desfazer(env):
	gui, cl, path, a, b, tid = env
	j = _rej(cl)
	assert j["n_pares"] == 1 and j["n"] == 0
	p = j["pares"][0]
	assert p["pair"] == tid and {p["a"]["piece"], p["b"]["piece"]} == {a, b} and p["t"] and p["anulavel"] is True
	assert p["bloqueio"] is None and p["a"]["lote"] is not None
	pr0 = Project.open(path)
	st0 = (pr0.board, pr0.model.pieces_state(), {k: v.estado for k, v in pr0.pairs.items()})
	# «Anular»
	r = cl.post("/api/confirm", json={"acao": "undo_reject", "rejeicoes": [{"pair": tid}]})
	assert r.status_code == 200, r.text
	inv = r.json()["inversa"]
	assert inv["body"] == {"acao": "redo_reject", "rejeicoes": [{"pair": tid}]}
	assert _rej(cl)["pares"] == []
	pr = Project.open(path)
	assert pr.pairs[tid].estado == "proposto"
	evs = pr.events()
	k_rej = max(i for i, e in enumerate(evs) if e.get("action") == "pair_rejected")
	assert k_rej in undone_decisions(evs) and [e["action"] for e in evs[k_rej + 1:] if e["action"].startswith("pair_")] == ["pair_unrejected"]
	# «Desfazer» = rejeitar outra vez (a mesma ação do log, nenhuma nova)
	r = cl.post(inv["url"], json=inv["body"])
	assert r.status_code == 200, r.text
	assert r.json()["inversa"]["body"] == {"acao": "undo_reject", "rejeicoes": [{"pair": tid}]}
	pr = Project.open(path)
	assert [e["action"] for e in pr.events()[k_rej + 1:] if e["action"].startswith("pair_")] == ["pair_unrejected", "pair_rejected"]
	assert (pr.board, pr.model.pieces_state(), {k: v.estado for k, v in pr.pairs.items()}) == st0
	rb, rp = replay(pr.log_path, pr.profile)
	assert rb == pr.board and rp == pr.model.pieces_state()
	assert pr.check_invariants(disk=True) == []
	assert [x["pair"] for x in _rej(cl)["pares"]] == [tid]
	# repor um par que já está rejeitado é um erro (nada gravado)
	n0 = len(pr.events())
	r = cl.post("/api/confirm", json={"acao": "redo_reject", "rejeicoes": [{"pair": tid}]})
	assert r.status_code == 400 and "rejeitado" in r.json()["error"]
	assert len(Project.open(path).events()) == n0


def test_par_com_peca_que_ja_nao_esta_solta_nao_e_anulavel(env):
	gui, cl, path, a, b, tid = env
	pr = Project.open(path)
	pr.place(a, (1, 1), theta_deg=0.0)
	pr.save()
	gui.sync()
	p = _rej(cl)["pares"][0]
	assert p["anulavel"] is False and a in p["bloqueio"]
	r = cl.post("/api/confirm", json={"acao": "undo_reject", "rejeicoes": [{"pair": tid}]})
	assert r.status_code == 400


def test_pares_rejeitados_puro():
	class P:
		def __init__(self, estado):
			self.lote, self.n_no_lote, self.estado = 3, 1, estado

	class T:
		def __init__(self, a, b, estado):
			self.a, self.b, self.estado = a, b, estado
	evs = [{"t": "2026-11-01T10:00:00", "action": "pair_rejected", "pair": "T0001"},
		   {"t": "2026-11-01T10:00:02", "action": "rejection_noted", "piece": "P1", "pair": "T0001", "motivo": "forma",
			"ref_t": "2026-11-01T10:00:00"},
		   {"t": "2026-11-02T10:00:00", "action": "pair_rejected", "pair": "T0002"},
		   {"t": "2026-11-02T10:00:00", "action": "pair_rejected", "pair": "T0003"}]
	pairs = {"T0001": T("P1", "P2", "rejeitado"), "T0002": T("P3", "P4", "rejeitado"), "T0003": T("P1", "P3", "proposto")}
	pieces = {"P1": P("solta"), "P2": P("emparelhada"), "P3": P("colocada"), "P4": P("solta")}
	out = DG.pares_rejeitados(evs, pairs, pieces)
	assert [x["pair"] for x in out] == ["T0002", "T0001"]
	assert out[1]["motivo"] == "forma" and out[1]["anulavel"] is True and out[0]["motivo"] is None
	assert out[0]["anulavel"] is False and "P3" in out[0]["bloqueio"]
