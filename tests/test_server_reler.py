"""«Ler de novo» uma folha pelo servidor (2026-12-22): ``POST /api/scans/{folha}/reler`` põe um trabalho ``reler`` na fila (não
importa nada: sem «Apagar»), as peças ficam com o mesmo nº, a que faltava entra, ``reler_desfazer`` repõe; e «Importar de
novo» encontra a imagem depois de a pasta do programa mudar de sítio."""

import os

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from src.interface import server as S  # noqa: E402
from test_ingest_multi import _scan  # noqa: E402
from test_reler import com_papel, leitura_ma, papel_mau  # noqa: E402
from test_server_queue import _ok_on_disk, _post, _wait_idle, env  # noqa: E402,F401


def _job(gui, jid):
	return next(j for j in gui.queue_json()["fila"] if j["id"] == jid)


def _importar_mal(gui, cl, tmp, lote=6, n=4):
	gui.ingest_segment = leitura_ma()
	jid = _post(cl, [_scan(tmp / "a.png", n, seed=31)], lote).json()["job"]
	_wait_idle(gui)
	gui.ingest_segment = None
	return jid, _job(gui, jid)["scans"][0]


def test_reler_e_desfazer(env):
	gui, cl, _, tmp = env
	jid0, sid = _importar_mal(gui, cl, tmp)
	antes = {p.id: (p.n_no_lote, p.area_mm2) for p in gui.pr.pieces.values() if p.scan_id == sid}
	assert len(antes) == 3
	seq = gui.seq
	r = cl.post(f"/api/scans/{sid}/reler").json()
	assert r["ok"] and r["nome"] == "saco 6, folha 1"
	_wait_idle(gui)
	j = _job(gui, r["job"])
	assert (j["estado"], j["tipo"], j["folha"], j["folha_n"], j["desfazer"]) == ("concluido", "reler", sid, 1, True)
	assert j["texto"] == "3 peças com o mesmo número, mais 1 que faltava: nº 4"
	assert j["scans"] == [] and _job(gui, jid0)["scans"] == [sid]                 # só a importação se pode apagar
	pcs = {p.id: p for p in gui.pr.pieces.values() if p.scan_id == sid}
	assert len(pcs) == 4 and all(pcs[k].n_no_lote == n and pcs[k].area_mm2 < 0.9 * a for k, (n, a) in antes.items())
	evs = [(k, d) for _, k, d in gui.events_after(seq)]
	assert any(k == "board_changed" and d.get("externo") for k, d in evs)          # as imagens dos cartões pedem-se de novo
	assert [sorted(d["pieces"]) for k, d in evs if k == "piece_changed"] == [sorted(pcs)]   # e as miniaturas de «Peças»
	_ok_on_disk(gui.path)
	r = cl.post("/api/confirm", json={"acao": "reler_desfazer", "scan": sid}).json()
	assert r["ok"] and r["releitura"]["texto"] == "voltou à leitura anterior"
	assert {p.id: (p.n_no_lote, p.area_mm2) for p in gui.pr.pieces.values() if p.scan_id == sid and p.estado != "descartada"} == antes
	assert _job(gui, j["id"])["desfazer"] is False
	assert "não foi lida de novo" in cl.post("/api/confirm", json={"acao": "reler_desfazer", "scan": sid}).json()["error"]
	_ok_on_disk(gui.path)


def test_arranque_mede_o_papel_das_folhas_antigas(env):
	"""2026-12-23: uma folha relida antes da correção ficou com a cor do papel errada; o arranque mede-a uma vez, e a miniatura
	guardada em disco com a cor velha deixa de servir (a cor está na chave)."""
	gui, cl, _, tmp = env
	com_papel(gui.pr)
	gui.ingest_segment = papel_mau(leitura_ma())
	jid = _post(cl, [_scan(tmp / "a.png", 4, seed=31)], 6).json()["job"]
	_wait_idle(gui)
	gui.ingest_segment = None
	sid = _job(gui, jid)["scans"][0]
	pid = next(p.id for p in gui.pr.pieces.values() if p.scan_id == sid)
	assert gui._medir_papel() == set()
	gui.pr.model.scans[sid]["meta"]["fundo"].pop("v")
	k = S.ReadyCache.key(gui.pr, pid)
	ids = gui._medir_papel()
	assert pid in ids and gui.pr.model.scans[sid]["meta"]["fundo"]["dE"] < 5 and S.ReadyCache.key(gui.pr, pid) != k
	assert gui._medir_papel() == set()
	_ok_on_disk(gui.path)


def test_reler_recusas(env):
	gui, cl, _, tmp = env
	jid, sid = _importar_mal(gui, cl, tmp)
	assert cl.post("/api/scans/S9999/reler").status_code == 400
	assert "usa POST" in cl.post("/api/confirm", json={"acao": "reler", "scan": sid}).json()["error"]
	# a leitura nova não tem uma das peças: o trabalho falha, com a razão, e nada muda
	gui.ingest_segment = leitura_ma(falta=(0, 1))
	n = len(gui.pr.events())
	j = cl.post(f"/api/scans/{sid}/reler").json()["job"]
	_wait_idle(gui)
	assert _job(gui, j)["estado"] == "falhado" and "não aparecem" in _job(gui, j)["erro"] and len(gui.pr.events()) == n
	# apagada: já não se lê de novo
	assert cl.post("/api/confirm", json={"acao": "apagar_importacao", "job": jid}).json().get("ok")
	assert "apagada" in cl.post(f"/api/scans/{sid}/reler").json()["error"]


def test_importar_de_novo_depois_de_a_pasta_mudar(env, monkeypatch):
	"""A fila guarda o caminho inteiro da imagem; a pasta do programa mudou de D: para E: (2026-12-21)."""
	gui, cl, _, tmp = env
	jid, sid = _importar_mal(gui, cl, tmp)
	folha = gui.iq.job(jid)["folhas"][0]
	nome = os.path.basename(folha["caminho"])
	folha["caminho"] = "D:\\antiga\\images\\pieces\\lotes\\" + nome
	assert gui._reencontrar(folha["caminho"]) == os.path.join(gui.uploads, nome)
	assert gui._reencontrar("D:\\antiga\\outra.png") == "D:\\antiga\\outra.png" and gui._reencontrar(None) is None
	assert cl.post("/api/confirm", json={"acao": "apagar_importacao", "job": jid}).json().get("ok")
	assert cl.post(f"/api/import_queue/{jid}/repetir").json().get("ok")
	_wait_idle(gui)
	j = _job(gui, jid)
	assert j["estado"] == "concluido" and [r["estado"] for r in j["resultados"]] == ["ok"] and j["n_vivas"] == 4


def test_nome_do_trabalho():
	assert S.job_name({"tipo": "reler", "lote": 2, "folhas": [{"n_folha": 1}]}) == "saco 2, folha 1"
	assert S.job_name({"tipo": "reler", "lote": 2, "folhas": [{}]}) == "saco 2"
