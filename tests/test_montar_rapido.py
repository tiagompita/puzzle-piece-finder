"""«Encaixa» rápido (frente B, ronda 2026-12-02; ``privado/prompts/2026-12-02-montar-rapido.md``), do lado do servidor:

* ``GET /api/montar`` calculado uma vez por estado: pedidos iguais em simultâneo esperam pelo que está a calcular, os
  repetidos vêm da cache, e a resposta é sempre igual ao cálculo de sempre (``Gui._montar_compute``);
* depois de uma escrita que usou o estado especulativo, o Montar dessa versão já está guardado (semeado) e é igual;
* a resposta de uma escrita traz ``versao`` (o browser sabe que recarga já a mostra);
* um POST repetido pelo browser com o mesmo ``X-Pedido`` não volta a escrever (``Idempotent``);
* os erros da carteira do Brave não vão para o registo (``cli_err_alheio``).

Projeto sintético de ``test_server_alta``: o buraco (2,3) é ``alta`` com a peça A."""
import asyncio
import json
import os
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytest.importorskip("httpx")
import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import server as S  # noqa: E402
from test_server_alta import _alta_project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=False)
	gui.holes_json(wait=True)
	yield gui, pr, ids
	gui.stop()


def _plain(o):
	return json.loads(json.dumps(o, default=float))


def test_montar_igual_ao_calculo_e_calculado_uma_vez(env, monkeypatch):
	gui, pr, ids = env
	ref = _plain(gui._montar_compute(None))
	calls = []
	orig = S.Gui._montar_compute
	all_in = threading.Event()
	got = []

	class Fly(dict):
		"""Counts the requests that found the computation in flight (they wait for it and share its answer)."""

		def get(self, k, d=None):
			ev = dict.get(self, k, d)
			if ev is not None:
				got.append(k)
				if len(got) == 5:
					all_in.set()
			return ev
	gui._mjson_fly = Fly()

	def slow(self, saco=None):
		calls.append(saco)
		all_in.wait(30)                        # the computation lasts until the other five are waiting for it
		return orig(self, saco)
	monkeypatch.setattr(S.Gui, "_montar_compute", slow)
	out = [None] * 6

	def one(i):
		out[i] = gui.montar_json(None)
	ths = [threading.Thread(target=one, args=(i,)) for i in range(6)]
	for t in ths:
		t.start()
	for t in ths:
		t.join()
	assert len(calls) == 1, calls
	assert all(_plain(o) == ref for o in out)
	assert gui.montar_stats["partilhadas"] == 5
	assert _plain(gui.montar_json(None)) == ref and len(calls) == 1          # repeated: from the cache
	assert gui.montar_stats["cache"] == 1
	gui.montar_json(4)                                                    # another bag: another computation
	assert calls == [None, 4]


def test_montar_volta_a_calcular_quando_o_estado_muda(env):
	gui, pr, ids = env
	m0 = gui.montar_json(None)
	assert gui.montar_json(None) is m0
	fp = pr.p("mesa.jsonl")                                               # a loose group moved (mesa.jsonl changed)
	with open(fp, "a", encoding="utf-8") as f:
		f.write("")
	os.utime(fp, ns=(time.time_ns(), time.time_ns() + 5_000_000))
	m1 = gui.montar_json(None)
	assert m1 is not m0 and _plain(m1) == _plain(gui._montar_compute(None))
	r = gui.hole_action(2, 3, {"piece": ids["A"]}, confirm_it=True)       # a write: a new log version
	assert "error" not in r and r["versao"] == gui.version()
	th = gui._holes_thread
	if th is not None:
		th.join()
	m2 = gui.montar_json(None)
	assert m2["versao"] == gui.version() and _plain(m2) == _plain(gui._montar_compute(None))
	assert all(it["piece"] != ids["A"] for it in m2["itens"])


def test_escrita_com_especulativo_deixa_o_montar_pronto_e_igual(env):
	gui, pr, ids = env
	r = gui.especular({"url": "/api/holes/2/3/confirmar", "body": {"piece": ids["A"]}}, wait_s=60)
	assert r["estado"] == "pronto"
	w = gui.hole_action(2, 3, {"piece": ids["A"]}, confirm_it=True)
	assert "error" not in w and w["versao"] == gui.version()
	assert gui.spec_stats["usadas"] == 1 and gui.montar_stats["semeadas"] == 1
	n = gui.montar_stats["calculadas"]
	got = gui.montar_json(None)
	assert gui.montar_stats["calculadas"] == n                            # served from the seeded answer
	assert got["versao"] == gui.version()
	assert _plain(got) == _plain(gui._montar_compute(None))               # equal field by field, versao included


def test_post_repetido_com_o_mesmo_pedido_nao_volta_a_escrever(env):
	gui, pr, ids = env
	client = TestClient(S.create_app(gui))
	n0 = len(gui.pr.events())
	h = {"X-Pedido": "clique-1"}
	r1 = client.post("/api/confirm", json={"acao": "cell_empty", "cell": [1, 1]}, headers=h)
	assert r1.status_code == 200 and "x-pedido-repetido" not in r1.headers
	n1 = len(gui.pr.events())
	assert n1 > n0
	r2 = client.post("/api/confirm", json={"acao": "cell_empty", "cell": [1, 1]}, headers=h)
	assert r2.status_code == 200 and r2.headers.get("x-pedido-repetido") == "1"
	assert r2.json() == r1.json() and len(gui.pr.events()) == n1          # the same answer, nothing written again
	r3 = client.post("/api/confirm", json={"acao": "cell_full", "cell": [1, 1]}, headers={"X-Pedido": "clique-2"})
	assert r3.status_code == 200 and len(gui.pr.events()) > n1             # another id: written


def test_idempotent_pedidos_em_simultaneo_correm_uma_vez():
	from fastapi import FastAPI
	app = FastAPI()
	n = {"w": 0}
	second = asyncio.Event()

	@app.post("/w")
	async def w():
		n["w"] += 1
		if n["w"] == 1:
			await asyncio.wait_for(second.wait(), 30)                     # the first lasts until the repetition waits for it
		return {"n": n["w"]}
	mw = S.Idempotent(app)

	class Fly(dict):
		"""Tells when a request found the same id in flight (it waits for it and replays its answer)."""

		def get(self, k, d=None):
			ev = dict.get(self, k, d)
			if ev is not None:
				second.set()
			return ev
	mw.fly = Fly()

	async def go():
		async with httpx.AsyncClient(transport=httpx.ASGITransport(app=mw), base_url="http://t") as c:
			a, b = await asyncio.gather(c.post("/w", headers={"X-Pedido": "x"}), c.post("/w", headers={"X-Pedido": "x"}))
			free = await c.post("/w")                                       # no header: a normal request
			return a, b, free
	a, b, free = asyncio.run(go())
	assert n["w"] == 2 and a.json() == b.json() == {"n": 1} and free.json() == {"n": 2}
	assert sorted([a.headers.get("x-pedido-repetido"), b.headers.get("x-pedido-repetido")], key=str) == ["1", None]


def test_erros_da_carteira_do_brave_nao_vao_para_o_registo(env, monkeypatch):
	ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 Brave"
	eth = {"tipo": "error", "mensagem": "TypeError: undefined is not an object (evaluating 'window.ethereum.selectedAddress = undefined')",
		   "fonte": "http://192.168.1.10:8765/:1:16", "stack": "global code@http://192.168.1.10:8765/:1:16", "pagina": "/", "ua": ua}
	scr = {"tipo": "error", "mensagem": "Script error.", "fonte": ":0:0", "stack": "", "pagina": "/", "ua": ua}
	nosso = {"tipo": "error", "mensagem": "TypeError: x is undefined", "fonte": "http://h/novo/novo.js:10:2", "stack": "", "pagina": "/"}
	assert S.cli_err_alheio(json.dumps(eth).encode()) and S.cli_err_alheio(json.dumps(scr).encode())
	assert not S.cli_err_alheio(json.dumps(nosso).encode()) and not S.cli_err_alheio(b"texto solto")
	gui, pr, ids = env
	lines = []

	class Cap:
		def __init__(self, tipo):
			self.tipo = tipo

		def warning(self, msg, *a, **k):
			lines.append((self.tipo, msg))
		info = error = warning
	monkeypatch.setattr(S.activity, "get", lambda tipo: Cap(tipo))
	client = TestClient(S.create_app(gui))
	for d in (eth, scr):
		assert client.post("/api/cliente/erro", content=json.dumps(d)).status_code == 204
	assert not [x for x in lines if x[0] == "erro_cliente"]
	assert client.post("/api/cliente/erro", content=json.dumps(nosso)).status_code == 204
	assert [x[1] for x in lines if x[0] == "erro_cliente"] and "x is undefined" in [x[1] for x in lines if x[0] == "erro_cliente"][0]


def test_idempotent_recusa_nao_fica_guardada():
	"""Uma recusa (409 «ocupado») não escreveu nada: a repetição com o mesmo ``X-Pedido`` corre outra vez."""
	from fastapi import FastAPI
	from fastapi.responses import JSONResponse
	app = FastAPI()
	n = {"w": 0}

	@app.post("/w")
	async def w():
		n["w"] += 1
		return JSONResponse({"n": n["w"]}, status_code=409 if n["w"] == 1 else 200)
	app.add_middleware(S.Idempotent)

	async def go():
		async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
			a = await c.post("/w", headers={"X-Pedido": "y"})
			b = await c.post("/w", headers={"X-Pedido": "y"})
			d = await c.post("/w", headers={"X-Pedido": "y"})
			return a, b, d
	a, b, d = asyncio.run(go())
	assert (a.status_code, b.status_code, d.status_code) == (409, 200, 200)
	assert n["w"] == 2 and d.json() == {"n": 2} and d.headers.get("x-pedido-repetido") == "1"
