"""GUI nova, ronda 2026-12-03 «juntas-validacao»: Diagnóstico › «Validar juntas» (src/web/novo/validacao.js).

Projeto sintético de ``test_gui_novo_f5._proj`` (P0001 em (2, 3), P0003 em (2, 4)) com uma amostra de 3 itens (o 3.º é a
repetição escondida do 1.º) e imagens falsas. A 1366 e a 390 px: «Peça 1 de 3», três imagens (Hoje, A, B), o comutador
troca A por A com a linha, responder a A e a B grava e avança, «Desfazer» repõe (vários passos pelo histórico), a nota,
«Obrigado, respondeste a todas» no fim, sem scroll horizontal e alvos ≥ 44 px; o log fica igual.
"""
import hashlib
import json
import os
import threading

import cv2
import numpy as np
import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src import server as SV  # noqa: E402
from src import validacao as VA  # noqa: E402
from test_gui_novo import _serve, browser  # noqa: E402,F401
from test_gui_novo_f5 import _proj  # noqa: E402
from test_gui_novo_f5b import VPS, _abrir, _alvos_44, _diag, _sem_scroll, _toca  # noqa: E402

COR = {"hoje": (60, 60, 60), "A": (40, 160, 40), "A_linha": (200, 200, 0), "B": (160, 40, 40)}


def _amostra(pr, cells):
	pids = sorted(cells)
	itens = [{"item": "i01", "ordem": 1, "pid": pids[0], "rep_de": None},
			 {"item": "i02", "ordem": 2, "pid": pids[1], "rep_de": None},
			 {"item": "i03", "ordem": 3, "pid": pids[0], "rep_de": "i01"}]
	am = {"formato": 1, "itens": itens,
		  "pecas": {p: {"celula": list(cells[p]), "classe": "clara", "estrato": "claras"} for p in pids}}
	os.makedirs(VA.pasta(pr), exist_ok=True)
	with open(VA.amostra_path(pr), "w", encoding="utf-8") as f:
		json.dump(am, f)
	for p in pids:
		d = os.path.join(VA.pasta(pr), "img", p)
		os.makedirs(d, exist_ok=True)
		for v, c in COR.items():
			cv2.imwrite(os.path.join(d, f"{v}.jpg"), np.full((420, 440, 3), c, np.uint8))
	return am


@pytest.fixture
def vj(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path / "p")
	cells = {pid: tuple(pr.piece(pid).celula) for pid in ("P0001", "P0003")}
	_amostra(pr, cells)
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	url, server, th = _serve(gui)
	yield url, gui
	server.should_exit = True
	th.join(10)
	gui.stop()


def _sha(fp):
	with open(fp, "rb") as f:
		return hashlib.sha1(f.read()).hexdigest()


def _abre_juntas(pg, phone):
	_diag(pg, phone, "juntas")
	pg.wait_for_selector("#dg-main[data-sec='juntas'] #vj-pos", timeout=20_000)


def _src(pg, v):
	return pg.get_attribute(f"#vj-img-{v}", "src")


def _linhas(gui):
	return VA.respostas(gui.pr)


@pytest.mark.parametrize("vp", VPS)
def test_validar_juntas_responder_desfazer_e_comutador(browser, vj, vp):
	url, gui = vj
	log0 = _sha(gui.pr.log_path)
	pg, errs, phone = _abrir(browser, url, vp)
	_abre_juntas(pg, phone)
	assert pg.inner_text("#vj-pos") == "Peça 1 de 3"
	assert "Olha para a peça do meio" in pg.inner_text("#dg-main")
	assert [pg.inner_text(f".vj-fig[data-v='{v}'] figcaption") for v in ("hoje", "A", "B")] == ["Hoje · como está agora", "A · corta a sombra", "B · pinta a sombra"]
	assert "linha preta" in pg.inner_text("#vj-intro")                         # 2026-12-06: a tarefa numa frase
	assert _src(pg, "A").endswith("/A.jpg")
	pg.wait_for_function("[...document.querySelectorAll('.vj-fig img')].every((i) => i.complete && i.naturalWidth > 0)", timeout=20_000)
	# comutador: A -> A com a linha e volta
	_toca(pg, "#vj-linha", phone)
	pg.wait_for_function("document.querySelector('#vj-img-A').src.endsWith('/A_linha.jpg')", timeout=10_000)
	_toca(pg, "#vj-linha", phone)
	pg.wait_for_function("document.querySelector('#vj-img-A').src.endsWith('/A.jpg')", timeout=10_000)
	_sem_scroll(pg)
	_alvos_44(pg, "#vj-resp-A .btn, #vj-resp-B .btn, .vj-nav .btn")
	# responder a A: fica na peça; responder a B: avança
	_toca(pg, "#vj-resp-A [data-r='fundo']", phone)
	pg.wait_for_selector("#vj-resp-A [data-r='fundo'][aria-pressed='true']", timeout=20_000)
	assert pg.inner_text("#vj-pos") == "Peça 1 de 3"
	_toca(pg, "#vj-resp-B [data-r='bom']", phone)
	pg.wait_for_function("document.querySelector('#vj-pos') && document.querySelector('#vj-pos').textContent === 'Peça 2 de 3'", timeout=20_000)
	st = _linhas(gui)
	assert st["respostas"] == {("i01", "A"): "fundo", ("i01", "B"): "bom"}
	# desfazer dois passos: B e depois A, de volta à peça 1
	_toca(pg, "#dg-desfazer", phone)
	pg.wait_for_function("document.querySelector('#vj-pos') && document.querySelector('#vj-pos').textContent === 'Peça 1 de 3'", timeout=20_000)
	pg.wait_for_selector("#vj-resp-B [data-r='bom'][aria-pressed='false']", timeout=20_000)
	_toca(pg, "#dg-desfazer", phone)
	pg.wait_for_selector("#vj-resp-A [data-r='fundo'][aria-pressed='false']", timeout=20_000)
	assert _linhas(gui)["respostas"] == {}
	# nota
	_toca(pg, "details.vj-nota > summary", phone)                           # 2026-12-06: a nota fica fechada
	pg.fill("#vj-nota", "linha escura em cima")
	_toca(pg, "#vj-nota-g", phone)
	pg.wait_for_function("document.querySelector('#dg-ultimo') && document.querySelector('#dg-ultimo').textContent.includes('nota guardada')", timeout=20_000)
	assert _linhas(gui)["notas"] == {"i01": "linha escura em cima"}
	_sem_scroll(pg)
	assert _sha(gui.pr.log_path) == log0
	assert errs == []
	pg.close()


def test_fim_obrigado_e_primeira_sem_resposta(browser, vj):
	url, gui = vj
	for it in ("i01", "i02"):
		VA.responder(gui.pr, it, "A", "recorte_certo")
		VA.responder(gui.pr, it, "B", "linha_falsa")
	VA.responder(gui.pr, "i03", "A", "corta")
	pg, errs, phone = _abrir(browser, url)
	_abre_juntas(pg, phone)
	assert pg.inner_text("#vj-pos") == "Peça 3 de 3"          # abre na primeira sem resposta
	_toca(pg, "#vj-ant", phone)
	pg.wait_for_function("(document.querySelector('#vj-pos') || {}).textContent === 'Peça 2 de 3'", timeout=10_000)
	_toca(pg, "#vj-primeira", phone)
	pg.wait_for_function("(document.querySelector('#vj-pos') || {}).textContent === 'Peça 3 de 3'", timeout=10_000)
	_toca(pg, "#vj-resp-B [data-r='nao_sei']", phone)
	pg.wait_for_selector("#vj-fim", timeout=20_000)
	assert pg.inner_text("#vj-fim") == "Obrigado, respondeste a todas."
	# a imagem em ecrã inteiro
	_toca(pg, "#vj-ant", phone)
	pg.wait_for_selector("#vj-img-B", timeout=10_000)
	_toca(pg, ".vj-fig[data-v='B'] .vj-img-b", phone)
	pg.wait_for_function("!document.querySelector('#lightbox').hidden && document.querySelector('#lb-img').src.endsWith('/B.jpg')", timeout=10_000)
	assert errs == []
	pg.close()
