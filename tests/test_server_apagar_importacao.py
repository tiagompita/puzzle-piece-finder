"""«Parar» uma importação a correr e «Apagar esta importação» pelo servidor (2026-12-15): ``POST
/api/import_queue/{id}/parar`` pára antes da folha seguinte (as feitas ficam, o trabalho acaba ``cancelado`` com
``parado``); ``POST /api/confirm {acao: apagar_importacao, job}`` põe de lado as peças das folhas do trabalho, com o
pedido inverso; a mesma folha volta a entrar com «Importar de novo»."""

import threading

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from test_ingest_multi import _scan  # noqa: E402
from test_server_queue import _gated_segment, _ok_on_disk, _post, _wait_idle, _wait_state, env  # noqa: E402,F401


def _job(gui, jid):
	return next(j for j in gui.queue_json()["fila"] if j["id"] == jid)


def test_parar_uma_importacao_a_correr(env):
	gui, cl, _, tmp = env
	gate = threading.Event()
	gui.ingest_segment = _gated_segment(gate)
	try:
		jid = _post(cl, [_scan(tmp / "a.png", 2, seed=11), _scan(tmp / "b.png", 2, seed=12)], 6).json()["job"]
		_wait_state(gui, jid, "a_correr")
		assert cl.post(f"/api/import_queue/{jid}/cancelar").json().get("error")      # a correr: «Cancelar» não serve
		r = cl.post(f"/api/import_queue/{jid}/parar").json()
		assert r.get("ok") and _job(gui, jid)["parar"] is True
		assert cl.post(f"/api/import_queue/{jid}/parar").json().get("error")        # duas vezes: recusado
	finally:
		gate.set()
	_wait_idle(gui)
	j = _job(gui, jid)
	assert j["estado"] == "cancelado" and j["parado"] is True
	assert j["folhas_feitas"] == 1 and j["folhas_total"] == 2 and len(j["scans"]) == 1 and j["n_vivas"] == j["n_pecas"] > 0
	# «Continuar»: a folha feita fica «ignorada», a outra entra
	assert cl.post(f"/api/import_queue/{jid}/repetir").json().get("ok")
	_wait_idle(gui)
	j = _job(gui, jid)
	assert j["estado"] == "concluido" and [r["estado"] for r in j["resultados"]] == ["ignorada", "ok"]
	_ok_on_disk(gui.path)


def test_apagar_repor_e_importar_de_novo(env):
	gui, cl, _, tmp = env
	jid = _post(cl, [_scan(tmp / "a.png", 3, seed=21)], 6).json()["job"]
	_wait_idle(gui)
	j = _job(gui, jid)
	pecas = sorted(p.id for p in gui.pr.pieces.values() if p.scan_id in j["scans"])
	assert j["n_vivas"] == 3 and not j["apagada"] and gui.proximo_saco() == 7
	r = cl.post("/api/confirm", json={"acao": "apagar_importacao", "job": jid}).json()
	assert r.get("ok"), r
	assert sorted(r["pecas"]) == pecas and r["inversa"]["body"] == {"acao": "repor_importacao", "scans": j["scans"], "job": jid}
	assert all(gui.pr.piece(p).estado == "descartada" for p in pecas)
	j = _job(gui, jid)
	assert j["apagada"] and j["n_vivas"] == 0
	assert gui.proximo_saco() <= 6                   # o saco apagado já não conta para o próximo proposto
	# o desfazer (pedido inverso) repõe tudo
	r = cl.post("/api/confirm", json=r["inversa"]["body"]).json()
	assert r.get("ok") and sorted(r["pecas"]) == pecas
	assert all(gui.pr.piece(p).estado == "solta" for p in pecas) and not _job(gui, jid)["apagada"]
	# apagar outra vez e «Importar de novo»: a mesma folha entra com peças novas
	assert cl.post("/api/confirm", json={"acao": "apagar_importacao", "job": jid}).json().get("ok")
	assert cl.post(f"/api/import_queue/{jid}/repetir").json().get("ok")
	_wait_idle(gui)
	j = _job(gui, jid)
	assert j["estado"] == "concluido" and [r["estado"] for r in j["resultados"]] == ["ok"] and j["n_vivas"] == 3
	novas = [p for p in gui.pr.pieces.values() if p.scan_id in j["scans"]]
	assert not {p.id for p in novas} & set(pecas)
	# 2026-12-16: a importação apagada liberta os números (a nova recomeça no 1) e sai do ecrã «Peças»
	assert sorted(p.n_no_lote for p in novas) == [1, 2, 3]
	vistas = {t["id"] for b in cl.get("/api/pecas").json()["blocos"] for t in b["pecas"]}
	assert not vistas & set(pecas) and {p.id for p in novas} <= vistas
	_ok_on_disk(gui.path)


def test_nao_apaga_uma_importacao_a_correr(env):
	gui, cl, _, tmp = env
	gate = threading.Event()
	gui.ingest_segment = _gated_segment(gate)
	try:
		jid = _post(cl, [_scan(tmp / "a.png", 1, seed=31)], 6).json()["job"]
		_wait_state(gui, jid, "a_correr")
		r = cl.post("/api/confirm", json={"acao": "apagar_importacao", "job": jid}).json()
		assert "para-a primeiro" in r["error"]
	finally:
		gate.set()
	_wait_idle(gui)
