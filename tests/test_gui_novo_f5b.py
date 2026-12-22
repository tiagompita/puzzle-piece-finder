"""GUI nova, F5 parte 2 (2026-11-30): ecrã «Diagnóstico» (src/interface/web/novo/diagnostico.js), ▲/▼ e «Mais opções» de
«Importar scan» (importar.js) e «Mudar de saco» (saco.js). Projeto sintético de ``test_gui_novo_f5._proj``: P0001 em
(2, 3), P0003 em (2, 4) (as duas «impossível» nas suspeitas), P0002 solta no saco 3; os buracos (3, 3) e (2, 2) têm a
P0002 como única candidata.

* menu › Diagnóstico e › Atividade do programa; as 7 secções, os contadores, a 1366 e a 390 px, com rato e toque;
* suspeitas: «Falso alarme» com «Desfazer» e «Restaurar» na lista dos falsos alarmes;
* reports: fechar com nota e «Desfazer» (reaberto);
* buracos: «Não encaixa» grava a rejeição; rejeições: «Anular» e «Desfazer»;
* fila: ▲/▼ mudam a ordem dos trabalhos em fila (e a fila inteira no Diagnóstico › Atividade);
* «Mudar de saco» na peça solta: previsão (quantas peças, nº novo), mudar e «Desfazer» (os números de antes);
* Importar › Mais opções: os três tipos de folha e a explicação (sem importar);
* sem scroll horizontal, alvos ≥ 44 px; nenhum P#### nem mm fora do Diagnóstico.
"""

import json
import re
import threading
import urllib.request

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.interface import server as SV  # noqa: E402
from src.projeto.state import Project, replay  # noqa: E402
from test_gui_novo import _serve, browser  # noqa: E402,F401
from test_gui_novo_f5 import _proj  # noqa: E402
from test_ingest_multi import _scan  # noqa: E402

VPS = [(1366, 768), (390, 844)]
PROIBIDO = [r"\bP\d{4}\b", r"\bG\d{4}\b", r"\d\s*mm\b"]
SECS = ["reports", "suspeitas", "votos", "numeros", "buracos", "atividade", "manutencao"]   # 2026-12-15: três blocos


@pytest.fixture
def f5b(tmp_path):
	from src.leitura.segmentation import segment_scan
	pr, placed, tw, dec = _proj(tmp_path / "p")
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=True)
	porta = threading.Event()                  # a segmentação espera por ela: a fila fica com trabalhos em espera

	def presa(photo, **k):
		porta.wait(120)
		return segment_scan(photo, **k)
	gui.ingest_segment = presa
	url, server, th = _serve(gui)
	yield url, gui, (placed, tw, dec), tmp_path, porta
	porta.set()
	server.should_exit = True
	th.join(10)
	gui.stop()


def _post(url, path, body=None):
	rq = urllib.request.Request(url + path, data=json.dumps(body or {}).encode(), method="POST",
								headers={"Content-Type": "application/json"})
	with urllib.request.urlopen(rq, timeout=60) as r:
		return json.loads(r.read())


def _get(url, path):
	with urllib.request.urlopen(url + path, timeout=60) as r:
		return json.loads(r.read())


def _abrir(browser, url, vp=(1366, 768)):
	phone = vp[0] <= 430
	pg = browser.new_page(viewport={"width": vp[0], "height": vp[1]}, has_touch=phone, is_mobile=phone)
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/novo/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	return pg, errs, phone


def _toca(pg, sel, phone):
	if phone:
		pg.locator(sel).first.tap()
	else:
		pg.locator(sel).first.click()


def _separador(pg, t, phone):
	"""Separador ``t``: no telemóvel (2026-12-01) os separadores estão no menu."""
	if phone:
		_toca(pg, "#menu-btn", phone)
		_toca(pg, f"#m-tabs [data-tab='{t}']", phone)
	else:
		_toca(pg, f"#tabs button[data-tab='{t}']", phone)


def _diag(pg, phone, sec=None):
	_toca(pg, "#menu-btn", phone)
	_toca(pg, "#m-diag", phone)
	pg.wait_for_selector("#tab-diagnostico.on #dg-nav", timeout=20_000)
	if sec == "rejeicoes":                      # 2026-12-15: dentro de Manutenção, fechado
		_toca(pg, "#dg-nav [data-sec='manutencao']", phone)
		pg.wait_for_selector("#dg-main[data-sec='manutencao'] #dg-rej-det", timeout=20_000)
		_toca(pg, "#dg-rej-det > summary", phone)
	elif sec:
		_toca(pg, f"#dg-nav [data-sec='{sec}']", phone)
		pg.wait_for_selector(f"#dg-main[data-sec='{sec}']", timeout=20_000)


def _sem_scroll(pg):
	assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def _alvos_44(pg, sel):
	# medidos de uma vez no browser: entre perguntar se um botão se vê e medi-lo, o painel podia ser redesenhado
	for i, r in enumerate(pg.eval_on_selector_all(sel, "els => els.filter((e) => e.checkVisibility()).map((e) => { const r = e.getBoundingClientRect(); return [r.width, r.height, e.innerText]; })")):
		assert r[0] >= 44 - 0.5 and r[1] >= 44 - 0.5, (sel, i, r)


def _texto_fora_do_diagnostico(pg):
	return pg.evaluate("""(() => { const c = document.querySelector('#app').cloneNode(true);
		c.querySelectorAll('#tab-diagnostico, .pid, script, style').forEach((x) => x.remove());
		return c.innerText; })()""")


def _sem_proibido(txt):
	for pat in PROIBIDO:
		m = re.search(pat, txt)
		assert not m, (pat, m.group(0) if m else None)


# ---------------------------------------------------------------- menu, secções, contadores
@pytest.mark.parametrize("vp", VPS)
def test_diagnostico_seccoes_contadores_e_alvos(f5b, browser, vp):
	url, gui, (placed, tw, dec), _, _ = f5b
	# um report sem peça (com peça, a suspeita dela passaria para os reports e o contador seria 1)
	_post(url, "/api/report", {"piece": None, "cell": [1, 1], "tipo": "outro", "texto": "teste", "vista": "teste"})
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		_diag(pg, phone)
		assert pg.locator("#board-wrap").evaluate("e => getComputedStyle(e).visibility") == "hidden"
		assert "Precisa de ti" in pg.inner_text("#tab-diagnostico .dg-head")
		assert pg.inner_text("#dg-nav").count("Validar") == 0
		assert [pg.locator("#dg-nav .dg-nav-b").nth(i).get_attribute("data-sec") for i in range(7)] == SECS
		pg.wait_for_function("document.querySelector('#dg-nav [data-n=suspeitas]').textContent === '2'", timeout=30_000)
		pg.wait_for_function("document.querySelector('#dg-nav [data-n=reports]').textContent === '1'", timeout=30_000)
		_alvos_44(pg, "#dg-nav .dg-nav-b")
		esperado = {"numeros": "#dg-f-peca", "atividade": "#dg-act", "reports": "#dg-reps", "suspeitas": "#dg-susp",
					"votos": "#dg-votos > *", "buracos": "#dg-buracos details.dg-grupo", "manutencao": "#dg-manut"}
		for sec in SECS:
			_toca(pg, f"#dg-nav [data-sec='{sec}']", phone)
			pg.wait_for_selector(f"#dg-main[data-sec='{sec}'] {esperado[sec]}", timeout=30_000)
			_sem_scroll(pg)
			_alvos_44(pg, "#dg-main button")
		# Números: por saco e nº (a entrada da lupa), com P####, classe e mm só aqui
		_toca(pg, "#dg-nav [data-sec='numeros']", phone)
		pg.fill("#dg-q-peca", "3 2")
		_toca(pg, "#dg-f-peca button[type=submit]", phone)
		pg.wait_for_selector("#dg-alvo", timeout=20_000)
		t = pg.inner_text("#dg-num-out")
		assert tw in t and "classe" in t and "mm" in t
		pg.fill("#dg-q-pos", "3 3")
		_toca(pg, "#dg-f-pos button[type=submit]", phone)
		pg.wait_for_function("document.querySelector('#dg-alvo') && document.querySelector('#dg-alvo').innerText.includes('(3, 3)')", timeout=20_000)
		assert pg.locator("#dg-buraco-num table").count() >= 1
		# menu › «Atividade do programa» abre a secção Atividade, com o ficheiro do registo e a fila
		_toca(pg, "#menu-btn", phone)
		_toca(pg, "#m-atividade", phone)
		pg.wait_for_selector("#dg-main[data-sec='atividade'] #dg-act-ficheiro", timeout=20_000)
		assert pg.locator("#dg-fila").count() == 1
		_sem_scroll(pg)
		assert not errs, errs
	finally:
		pg.close()


def test_sem_numeros_fora_do_diagnostico(f5b, browser):
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_sem_proibido(_texto_fora_do_diagnostico(pg))                 # Montar
		pg.click("#tabs button[data-tab='pecas']")
		pg.wait_for_selector("#tab-pecas[data-ready='1'] .pc-tile", timeout=30_000)
		_sem_proibido(_texto_fora_do_diagnostico(pg))
		pg.click(f".pc-tile[data-piece='{tw}']")
		pg.wait_for_selector("#painel-solta[data-kind='solta']", timeout=20_000)
		pg.click("#ps-mais summary")
		pg.click("#ms-abrir")
		pg.wait_for_selector("#ms-prev[data-estado]", timeout=20_000)
		_sem_proibido(_texto_fora_do_diagnostico(pg))
		pg.click("#tabs button[data-tab='importar']")
		pg.wait_for_selector("#imp-fila li", timeout=30_000)
		pg.click("#imp-mais summary")
		_sem_proibido(_texto_fora_do_diagnostico(pg))
		# o Diagnóstico mostra-os (e só ele)
		_diag(pg, False, "suspeitas")
		pg.wait_for_selector("#dg-susp .dg-susp", timeout=20_000)
		# 2026-12-06: nas suspeitas o P#### fica em «Detalhes técnicos» (fechado): está no DOM, não à vista
		assert re.search(r"P\d{4}\b", pg.text_content("#tab-diagnostico"))
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- suspeitas: falso alarme e restaurar
def test_falso_alarme_desfazer_e_restaurar(f5b, browser):
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "suspeitas")
		row = f"#dg-susp .dg-susp[data-piece='{placed}']"
		pg.wait_for_selector(row, timeout=30_000)
		pg.click(f"{row} [data-acao=falso]")                          # um clique (2026-12-06), com «Desfazer»
		pg.wait_for_selector(f"#dg-falsos .dg-falso[data-piece='{placed}']", timeout=30_000)
		assert pg.locator(row).count() == 0
		assert any(f["piece"] == placed for f in _get(url, "/api/suspeitas")["falsos_alarmes"])
		pg.click("#dg-desfazer")                                       # o desfazer restaura a suspeita
		pg.wait_for_selector(row, timeout=30_000)
		assert not any(f["piece"] == placed for f in _get(url, "/api/suspeitas")["falsos_alarmes"])
		pg.click(f"{row} [data-acao=falso]")
		pg.wait_for_selector(f"#dg-falsos .dg-falso[data-piece='{placed}'][data-estado='ativo']", timeout=30_000)
		pg.click(f"#dg-falsos .dg-falso[data-piece='{placed}'] [data-acao=restaurar]")
		pg.wait_for_selector(row, timeout=30_000)
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- reports: fechar e reabrir
def test_report_fechar_e_desfazer(f5b, browser):
	url, gui, (placed, tw, dec), _, _ = f5b
	rid = _post(url, "/api/report", {"piece": placed, "cell": [2, 3], "tipo": "mal_lida", "texto": "sombra", "vista": "teste"})["id"]
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "reports")
		card = f"#dg-reps [data-rep='{rid}']"
		pg.wait_for_selector(f"{card}[data-estado='aberto']", timeout=30_000)
		pg.click(f"{card} [data-acao=close]")
		pg.fill("#dg-rep-nota", "corrigido no teste")
		pg.click("#dg-rep-ok")
		pg.wait_for_selector("#dg-rep-vazio", timeout=30_000)              # os abertos: nenhum
		st = {r["id"]: r for r in _get(url, "/api/reports?todos=true")["reports"]}
		assert st[rid]["estado"] == "fechado"
		pg.click("#dg-rep-ver [data-ver=todos]")
		pg.wait_for_selector(f"{card}[data-estado='fechado']", timeout=30_000)
		pg.click("#dg-desfazer")
		pg.wait_for_selector(f"{card}[data-estado='aberto']", timeout=30_000)
		assert {r["id"]: r for r in _get(url, "/api/reports")["reports"]}[rid]["estado"] == "aberto"
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- buracos «Não encaixa», rejeições «Anular»
def test_buraco_nao_encaixa_anular_e_desfazer(f5b, browser):
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "buracos")
		row = "#dg-buracos .dg-buraco[data-cell='3,3']"
		pg.wait_for_selector(row, state="attached", timeout=60_000)
		pg.evaluate("(s) => { document.querySelector(s).closest('details.dg-grupo').open = true; }", row)   # 2026-12-08: só o 1.º grupo vem aberto
		pg.click(f"{row} > summary")
		pg.wait_for_selector(f"{row} .dg-cand[data-piece='{tw}'] [data-hole-act=rejeitar]", timeout=30_000)
		pg.click(f"{row} .dg-cand[data-piece='{tw}'] [data-hole-act=rejeitar]")
		pg.wait_for_selector("#dg-ultimo[data-tipo='nao']", timeout=30_000)
		assert (tw, (3, 3), "buraco") in Project.open(gui.pr.path).model.rejections
		_diag(pg, phone, "rejeicoes")
		rj = f"#dg-rej .dg-rej[data-piece='{tw}']"
		pg.wait_for_selector(rj, timeout=30_000)
		assert "linha 3 · coluna 3" in pg.inner_text(rj)
		pg.click(f"{rj} [data-acao=anular]")
		pg.wait_for_selector("#dg-rej-vazio", timeout=30_000)
		assert (tw, (3, 3), "buraco") not in Project.open(gui.pr.path).model.rejections
		pg.click("#dg-desfazer")                                        # a rejeição volta (o mesmo evento, a mesma meta)
		pg.wait_for_selector(rj, timeout=30_000)
		pr = Project.open(gui.pr.path)
		assert (tw, (3, 3), "buraco") in pr.model.rejections
		evs = [e for e in pr.events() if e.get("action") == "hole_rejected"]
		assert len(evs) == 2 and {k: v for k, v in evs[0].items() if k != "t"} == {k: v for k, v in evs[1].items() if k != "t"}
		rb, rp = replay(pr.log_path, pr.profile)
		assert rb == pr.board and rp == pr.model.pieces_state()
		assert pg.locator("#dg-alta").count() == 1
		assert pg.locator("#dg-testar_2a").count() == 1 and pg.locator("#dg-testar_2b").count() == 0   # nível «a testar»: só as faixas ligadas
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- fila: ▲/▼
def test_fila_mudar_a_ordem(f5b, browser):
	url, gui, _, tmp, porta = f5b
	jobs = []
	for k in range(3):
		f = _scan(tmp / f"q{k}.png", 1, seed=40 + k)
		with open(f, "rb") as fh:
			data = fh.read()
		bd = "----f5b"
		body = (f"--{bd}\r\nContent-Disposition: form-data; name=\"lote\"\r\n\r\n{7 + k}\r\n"
				f"--{bd}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"q{k}.png\"\r\nContent-Type: image/png\r\n\r\n").encode() \
			+ data + f"\r\n--{bd}--\r\n".encode()
		rq = urllib.request.Request(url + "/api/ingest", data=body, method="POST", headers={"Content-Type": f"multipart/form-data; boundary={bd}"})
		with urllib.request.urlopen(rq, timeout=60) as r:
			jobs.append(json.loads(r.read())["job"])
	pg, errs, phone = _abrir(browser, url)
	try:
		pg.click("#tabs button[data-tab='importar']")
		a, b = jobs[1], jobs[2]                                          # jobs[0] está a correr (preso)
		pg.wait_for_selector(f"#imp-fila [data-job='{b}'][data-posicao='1'] [data-acao=subir]", timeout=30_000)
		assert pg.locator(f"#imp-fila [data-job='{a}'] [data-acao=subir]").is_disabled()
		_alvos_44(pg, "#imp-fila .imp-ord")
		pg.click(f"#imp-fila [data-job='{b}'] [data-acao=subir]")
		pg.wait_for_selector(f"#imp-fila [data-job='{b}'][data-posicao='0']", timeout=30_000)
		q = [j for j in gui.queue_json()["fila"] if j["estado"] == "em_fila"]
		assert [j["id"] for j in sorted(q, key=lambda j: j["posicao"])] == [b, a]
		# a fila inteira também no Diagnóstico › Atividade, com os mesmos botões
		_diag(pg, phone, "atividade")
		pg.wait_for_selector(f"#dg-fila [data-job='{a}'] [data-acao=subir]", timeout=30_000)
		pg.click(f"#dg-fila [data-job='{a}'] [data-acao=subir]")
		pg.wait_for_selector(f"#dg-fila [data-job='{a}'][data-posicao='0']", timeout=30_000)
		_sem_scroll(pg)
		assert not errs, errs
	finally:
		porta.set()
		pg.close()


# ---------------------------------------------------------------- «Mudar de saco»
@pytest.mark.parametrize("vp", VPS)
def test_mudar_de_saco_e_desfazer(f5b, browser, vp):
	url, gui, (placed, tw, dec), _, _ = f5b
	antes = {p.id: (p.lote, p.n_no_lote) for p in Project.open(gui.pr.path).pieces.values()}
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		_separador(pg, "pecas", phone)
		pg.wait_for_selector("#tab-pecas[data-ready='1'] .pc-tile", timeout=30_000)
		_toca(pg, f".pc-tile[data-piece='{tw}']", phone)
		pg.wait_for_selector("#painel-solta[data-kind='solta']", timeout=20_000)
		_toca(pg, "#ps-mais summary", phone)
		_toca(pg, "#ms-abrir", phone)
		pg.wait_for_selector("#ms-prev[data-estado='igual']", timeout=20_000)
		assert pg.locator("#ms-sim").is_disabled()
		pg.fill("#ms-lote", "5")
		pg.wait_for_selector("#ms-prev[data-estado='ok']", timeout=20_000)
		t = pg.inner_text("#ms-prev")
		assert "3 peças" in t and "saco 5" in t and "nº 2" in t
		_alvos_44(pg, "#ms button")
		_sem_scroll(pg)
		_toca(pg, "#ms-sim", phone)
		pg.wait_for_selector("#pc-ultimo-faixa[data-tipo='relot']", timeout=30_000)
		meio = {p.id: (p.lote, p.n_no_lote) for p in Project.open(gui.pr.path).pieces.values()}
		assert meio == {pid: (5, n) for pid, (_, n) in antes.items()}
		pg.wait_for_function("document.querySelector('#painel-solta .bag') && document.querySelector('#painel-solta .bag').innerText.includes('Saco 5')", timeout=30_000)
		_toca(pg, "#pc-desfazer", phone)
		pg.wait_for_function("document.querySelector('#painel-solta .bag') && document.querySelector('#painel-solta .bag').innerText.includes('Saco 3')", timeout=30_000)
		pr = Project.open(gui.pr.path)
		assert {p.id: (p.lote, p.n_no_lote) for p in pr.pieces.values()} == antes
		rb, rp = replay(pr.log_path, pr.profile)
		assert rb == pr.board and rp == pr.model.pieces_state() and pr.check_invariants(disk=True) == []
		assert not errs, errs
	finally:
		pg.close()


def test_mudar_de_saco_na_peca_no_lugar(f5b, browser):
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		pg.evaluate("openPainel(2, 3)")
		pg.wait_for_selector("#painel[data-kind='peca']", timeout=20_000)
		pg.click("#p-mais summary")
		pg.click("#ms-abrir")
		pg.fill("#ms-lote", "6")
		pg.wait_for_selector("#ms-prev[data-estado='ok']", timeout=20_000)
		pg.click("#ms-sim")
		pg.wait_for_selector("#m-ultimo[data-tipo='relot']", timeout=30_000)
		assert Project.open(gui.pr.path).piece(placed).lote == 6
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_function("!document.querySelector('#m-ultimo[data-tipo=relot]')", timeout=30_000)
		assert Project.open(gui.pr.path).piece(placed).lote == 3
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- Importar › Mais opções
@pytest.mark.parametrize("vp", VPS)
def test_importar_mais_opcoes_tipos_de_folha(f5b, browser, vp):
	url, gui, _, _, _ = f5b
	pg, errs, phone = _abrir(browser, url, vp)
	try:
		_separador(pg, "importar", phone)
		pg.wait_for_selector("#imp-fila li", timeout=30_000)
		_toca(pg, "#imp-mais summary", phone)
		assert pg.locator("#imp-tipo input[type=radio]").count() == 3
		assert pg.locator("#imp-tipo-soltas").is_checked() and not pg.locator("#imp-legado").is_visible()
		txt = pg.inner_text("#imp-tipo")
		assert "Peças soltas" in txt and "Peças já montadas (vista explodida)" in txt and "Blocos soltos" in txt
		_toca(pg, "label:has(#imp-tipo-montado)", phone)
		pg.wait_for_selector("#imp-legado:not([hidden])", timeout=10_000)
		assert not pg.locator("#imp-lote-linha").is_visible()
		assert "já estavam montadas" in pg.inner_text("#imp-tipo-txt")
		assert pg.locator("#imp-auto").is_checked() and pg.locator("#imp-auto").is_enabled()
		_toca(pg, "label:has(#imp-tipo-blocos)", phone)
		assert "nunca se fixam" in pg.inner_text("#imp-tipo-txt") and pg.locator("#imp-auto").is_disabled()
		_alvos_44(pg, "#imp-tipo label.imp-tipo-o")
		_sem_scroll(pg)
		_toca(pg, "label:has(#imp-tipo-soltas)", phone)
		assert pg.locator("#imp-lote-linha").is_visible()
		assert not errs, errs
	finally:
		pg.close()
