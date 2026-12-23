"""GUI nova (em / desde a F6 passo 1; /novo/ redireciona) (redesenho F1b): casca + «Montar» em Chromium headless sobre o projeto sintético (slow).

A proposta de gémea do projeto de ``tests/test_query.py`` passa a «coloca agora» com uma vizinha marcada pelo
Tiago. Verifica: o cartão (saco, nº, linha · coluna, confiança em palavras), nenhum termo proibido no ecrã
Montar (ESPEC §2, §6), «Encaixa» em 1 clique e «Desfazer» em 1 clique, «Não encaixa» → «Porquê?» → motivo →
Ctrl+Z, «Saltar» e teclas, «Porquê esta peça?» com 3 traços, e a 390 px sem scroll horizontal e alvos ≥ 44 px.

F1c (2026-11-14): sem vizinha montada (``guarda_posicao``) o Montar nunca diz «Nada para ir buscar»: cartão «Guardar à
parte» (sem «Encaixa», alvo tracejado, «Guardei à parte» e «Não é esta» desfazíveis), ordem «coloca agora» primeiro,
ecrã vazio com as contagens e a ligação ao Diagnóstico (F5 parte 2; antes a interface completa), e a lupa com as propostas da peça e do lugar.
"""

import re
import socket
import threading
import time

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from src.interface import server as SV  # noqa: E402
from test_query import _project  # noqa: E402

# ESPEC §2/§6: nada disto no ecrã Montar (o identificador P#### só no elemento pequeno .pid)
FORBIDDEN = [r"\(\s*\d+\s*,\s*\d+\s*\)", r"\baceite\b", r"\balta\b", r"amb[ií]gua", r"\bColoquei\b", r"Vai buscar",
			 r"\bmm\b", r"\bmargem\b", "ΔE", "fit_version", r"\bclasse\b", r"\bP\d{4}\b", r"\bm[eé]dia\b"]


@pytest.fixture
def base(tmp_path):
	import uvicorn
	from src.encaixe.query import run_query
	pr, placed, tw, dec = _project(tmp_path)
	run_query(pr, use_image=False)
	from src.encaixe.query import load_fetch
	cell = [e for e in load_fetch(pr)["entries"] if e.get("piece")][0]["cell"]
	nb = [n for n in pr.board.neighbours(tuple(cell)) if pr.board[n]["estado"] == "vazia"][0]
	pr.mark_cell_full(nb)
	pr.save()
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
	server = uvicorn.Server(uvicorn.Config(SV.create_app(gui), host="127.0.0.1", port=port, log_level="warning"))
	th = threading.Thread(target=server.run, daemon=True)
	th.start()
	t0 = time.time()
	while not server.started and time.time() - t0 < 30:
		time.sleep(0.05)
	yield f"http://127.0.0.1:{port}", gui, tw
	server.should_exit = True
	th.join(10)


@pytest.fixture(scope="module")
def browser():
	with sync_api.sync_playwright() as pw:
		try:
			br = pw.chromium.launch()
		except Exception as e:  # chromium not installed
			pytest.skip(f"chromium indisponível: {e}")
		yield br
		br.close()


def _open(browser, base, w=1366, h=768):
	pg = browser.new_page(viewport={"width": w, "height": h})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(base + "/novo/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	pg.wait_for_selector("#tab-montar .card[data-piece]", timeout=30_000)
	return pg, errs


def _montar_text(pg):
	return pg.evaluate("""(() => { const c = document.querySelector('#tab-montar').cloneNode(true);
		c.querySelectorAll('.pid, details.numeros').forEach((x) => x.remove()); return c.innerText + '\\n' + document.querySelector('#top').innerText; })()""")


def test_imagem_do_cartao_segue_proposta_e_nao_versao_do_tabuleiro(base, browser):
	url, gui, tw = base
	pg, errs = _open(browser, url)
	try:
		pg.wait_for_function("document.querySelector('.card .pimg img')?.naturalWidth > 0")
		assert pg.evaluate("""() => {
		  const it = current(), src = document.querySelector('.card .pimg img').getAttribute('src');
		  const q = new URL(src, location.href).searchParams;
		  const v = S.ver;
		  S.ver++;
		  const igual = cardUrl(it) === src;
		  S.ver = v;
		  pecaMudou(it.piece);
		  return igual && cardUrl(it) !== src && q.has('theta') && Number(q.get('theta')) === it.theta_deg
		    && Number(q.get('l')) === it.cell[0] && Number(q.get('c')) === it.cell[1];
		}""")
		assert not pg.evaluate("performance.getEntriesByType('resource').some(r => r.name.endsWith('/api/ghosts'))")
		pg.evaluate("document.querySelector('#m-fantasmas').click()")
		pg.wait_for_function("S.ghosts.length > 0")
		assert not errs
	finally:
		pg.close()


def test_montar_card_words_and_switch(base, browser):
	url, gui, tw = base
	pg, errs = _open(browser, url)
	try:
		card = pg.locator("#tab-montar .card")
		assert card.get_attribute("data-piece") == tw
		txt = _montar_text(pg)
		p = gui.pr.piece(tw)
		assert f"Saco {p.lote}" in txt and f"peça nº {p.n_no_lote}" in txt
		assert re.search(r"Linha \d+ · coluna \d+", txt)
		assert "A confirmar por ti" in txt                      # sem histórico físico: nunca «quase certo»
		assert "1 de 1 neste saco · 1 no total" in txt
		for pat in FORBIDDEN:
			assert not re.search(pat, txt), f"termo proibido {pat!r} no Montar: {txt!r}"
		assert pg.locator("#lyr-alvo rect.b-alvo").count() == 1
		assert "vai aqui" in pg.locator("#lyr-alvo").text_content()
		assert pg.locator("#legend [data-legend]").count() == 3          # ESPEC §4.1: 3 entradas (F1c: «Lugar provável»)
		# «Porquê esta peça?»: 3 frases com traços
		pg.click("#b-porque")
		assert pg.locator("#m-porque li").count() == 3
		assert pg.locator("#m-porque li .bars").count() == 3
		for pat in FORBIDDEN:
			assert not re.search(pat, _montar_text(pg)), pat
		pg.keyboard.press("Escape")
		assert pg.locator("#b-encaixa").count() == 1
		# interruptor
		pg.goto(url + "/?ui=novo")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		assert pg.url.endswith("/?ui=novo") and pg.locator("#tab-montar").count() == 1   # F6: a nova em /, sem redirecionar
		assert not errs, errs
	finally:
		pg.close()


def test_encaixa_and_undo(base, browser):
	url, gui, tw = base
	pg, errs = _open(browser, url)
	try:
		pg.click("#b-encaixa")
		pg.wait_for_function("document.querySelector('#tab-montar [data-estado=vazio]')", timeout=60_000)
		assert gui.pr.piece(tw).estado == "colocada"
		toast = pg.locator("#toast .undo-toast")
		assert "no lugar" in toast.inner_text() and not re.search(r"\bP\d{4}\b", toast.inner_text())
		toast.locator("button").click()
		pg.wait_for_selector(f"#tab-montar .card[data-piece='{tw}']", timeout=60_000)
		assert gui.pr.piece(tw).estado == "solta"
		evs = gui.pr.events()
		assert [e for e in evs if e["action"] == "unplaced"][-1].get("desfaz") is True
		assert not errs, errs
	finally:
		pg.close()


def test_nao_encaixa_reason_and_ctrl_z(base, browser):
	url, gui, tw = base
	pg, errs = _open(browser, url)
	try:
		pg.click("#b-nao")
		pg.wait_for_selector("#m-motivos", timeout=60_000)
		assert "Não encaixou" in pg.locator("#tab-montar").inner_text()
		assert pg.locator("#m-motivos button").count() == 3
		pg.click("#m-motivos [data-motivo=imagem]")
		pg.wait_for_selector("#tab-montar [data-estado=vazio]", timeout=30_000)
		noted = [e for e in gui.pr.events() if e["action"] == "rejection_noted"]
		assert noted and noted[-1]["motivo"] == "imagem" and noted[-1]["piece"] == tw
		pg.keyboard.press("Control+z")
		pg.wait_for_selector(f"#tab-montar .card[data-tipo][data-piece='{tw}']", timeout=60_000)
		assert [e for e in gui.pr.events() if e["action"] == "rejection_undone"]
		# teclas: S salta (só na sessão), N rejeita, «Enganei-me, desfazer» volta
		pg.keyboard.press("s")
		assert pg.locator(f"#tab-montar .card[data-piece='{tw}']").count() == 1      # é a única: volta a ela
		pg.keyboard.press("n")
		pg.wait_for_selector("#b-desfazer", timeout=60_000)
		pg.wait_for_function("!S._busy && !filaPorGravar().length", timeout=60_000)      # a gravar, «Desfazer» só pede para esperar
		pg.click("#b-desfazer")
		pg.wait_for_selector(f"#tab-montar .card[data-tipo][data-piece='{tw}']", timeout=60_000)
		assert not gui.pr.model.rejections
		assert not errs, errs
	finally:
		pg.close()


def test_phone_layout(base, browser):
	url, gui, tw = base
	pg, errs = _open(browser, url, 390, 844)
	try:
		assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth")
		# 2026-12-01 (Montar no telemóvel): o cartão é uma faixa; «Saltar» e «Porquê?» ficam atrás do ▲, os separadores no menu
		def medir(sels):
			for sel in sels:
				for bb in [pg.locator(sel).nth(i).bounding_box() for i in range(pg.locator(sel).count())]:
					assert bb and bb["height"] >= 44 - 0.5, (sel, bb)
		medir(("#b-encaixa", "#b-nao", "#b-mais-cartao", "#lupa-tel", "#vista-tel", "#hist-btn", "#menu-btn", "#z-in", "#lg-btn"))
		bb = pg.locator("#b-encaixa").bounding_box()
		assert bb["x"] >= 0 and bb["x"] + bb["width"] <= 390
		pg.click("#b-mais-cartao")
		medir(("#b-encaixa", "#b-nao", "#b-saltar", "#b-porque"))
		pg.click("#menu-btn")
		medir(("#m-tabs button",))
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- F1c: «Guardar à parte», ecrã vazio, lupa
NADA = "Nada para ir buscar"


def _serve(gui):
	import uvicorn
	s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
	server = uvicorn.Server(uvicorn.Config(SV.create_app(gui), host="127.0.0.1", port=port, log_level="warning"))
	th = threading.Thread(target=server.run, daemon=True)
	th.start()
	t0 = time.time()
	while not server.started and time.time() - t0 < 30:
		time.sleep(0.05)
	return f"http://127.0.0.1:{port}", server, th


@pytest.fixture
def guarda(tmp_path):
	"""Sem vizinha montada: a única proposta (gémea) é ``guarda_posicao``; 0 «coloca agora»."""
	from src.encaixe.query import run_query
	pr, placed, tw, dec = _project(tmp_path)
	run_query(pr, use_image=False)
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	url, server, th = _serve(gui)
	yield url, gui, tw, dec
	server.should_exit = True
	th.join(10)


def _open_any(browser, url, w=1366, h=768):
	pg = browser.new_page(viewport={"width": w, "height": h})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/novo/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	return pg, errs


def _no_forbidden(txt):
	for pat in FORBIDDEN:
		assert not re.search(pat, txt), f"termo proibido {pat!r}: {txt!r}"


def test_guardar_card_not_nada_no_encaixa_dashed(guarda, browser):
	"""Obrigatório: com propostas no fetch.json e 0 «coloca agora», o Montar NÃO diz «Nada para ir buscar»."""
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url)
	try:
		pg.wait_for_selector("#tab-montar .card[data-tipo='guardar']", timeout=30_000)
		txt = _montar_text(pg)
		assert NADA not in txt
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == tw
		assert "Ainda sem peças ao lado" in txt and "A confirmar por ti" in txt and "Lugar provável: linha" in txt
		assert pg.locator("#b-encaixa").count() == 0                                   # sem «Encaixa»
		assert pg.locator("#b-guardar").inner_text() == "Colocar aqui"                 # F1d (era «Guardei à parte»)
		assert pg.locator("#b-nao").inner_text() == "Não pertence aqui"                # F1d (era «Não é esta»)
		assert "quase certo" not in txt
		_no_forbidden(txt)
		# alvo tracejado com «lugar provável», não o «vai aqui» cheio
		assert pg.locator("#lyr-alvo rect.b-alvo-tracejado").count() == 1
		assert pg.locator("#lyr-alvo rect.b-alvo").count() == 0
		assert "lugar provável" in pg.locator("#lyr-alvo").text_content() and "vai aqui" not in pg.locator("#lyr-alvo").text_content()
		dash = pg.evaluate("getComputedStyle(document.querySelector('#lyr-alvo rect.b-alvo-tracejado')).strokeDasharray")
		assert dash and dash != "none", dash
		# Enter não faz nada neste cartão (não há «Encaixa»)
		pg.locator("#board").click(position={"x": 5, "y": 5})
		pg.keyboard.press("Enter")
		pg.wait_for_timeout(600)
		assert gui.pr.piece(tw).estado == "solta"
		assert not errs, errs
	finally:
		pg.close()


def test_guardar_then_undo_toast_and_ctrl_z(guarda, browser):
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url)
	try:
		pg.wait_for_selector("#b-guardar", timeout=30_000)
		pg.click("#b-guardar")
		# ecrã vazio verdadeiro: 1 guardada à parte, ligação ao Diagnóstico; nunca «Nada para ir buscar»
		pg.wait_for_selector("#tab-montar [data-estado=vazio_com_propostas]", timeout=60_000)
		assert gui.pr.piece(tw).estado == "posicao_conhecida"
		txt = _montar_text(pg)
		assert NADA not in txt
		assert "1 peça guardada à parte" in pg.locator("#m-resumo [data-k=guardadas]").inner_text()
		# F5 parte 2 (2026-11-30): o botão abre o Diagnóstico › Números desta interface (já não a interface completa)
		assert pg.locator("#m-completa").get_attribute("href") is None
		_no_forbidden(txt)
		toast = pg.locator("#toast .undo-toast")
		assert "por confirmar" in toast.inner_text() and not re.search(r"\bP\d{4}\b", toast.inner_text())
		toast.locator("button").click()
		pg.wait_for_selector(f"#tab-montar .card[data-piece='{tw}'][data-tipo='guardar']", timeout=60_000)
		assert gui.pr.piece(tw).estado == "solta"
		assert [e for e in gui.pr.events() if e["action"] == "position_cleared"][-1].get("desfaz") is True
		# Ctrl+Z também desfaz
		pg.click("#b-guardar")
		pg.wait_for_selector("#tab-montar [data-estado=vazio_com_propostas]", timeout=60_000)
		pg.keyboard.press("Control+z")
		pg.wait_for_selector(f"#tab-montar .card[data-piece='{tw}']", timeout=60_000)
		assert gui.pr.piece(tw).estado == "solta"
		assert not errs, errs
	finally:
		pg.close()


def test_nao_pertence_aqui_no_porque_and_undo(guarda, browser):
	"""F1d ponto 3: «Não pertence aqui» (era «Não é esta») não pergunta «Porquê?»; desfaz-se pela faixa da última ação e
	por Ctrl+Z."""
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url)
	try:
		pg.wait_for_selector("#b-nao", timeout=30_000)
		pg.click("#b-nao")
		pg.wait_for_selector("#tab-montar [data-estado=vazio]", timeout=60_000)
		pg.wait_for_function("!S.busy", timeout=60_000)
		assert pg.locator("#m-motivos").count() == 0 and "Porquê?" not in pg.locator("#tab-montar").inner_text()
		assert [e for e in gui.pr.events() if e["action"] == "twin_rejected"]
		assert "não pertence" in pg.locator("#m-ultimo").inner_text()
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_selector(f"#tab-montar .card[data-tipo][data-piece='{tw}']", timeout=60_000)
		assert not gui.pr.model.rejections
		pg.click("#b-nao")
		pg.wait_for_selector("#tab-montar [data-estado=vazio]", timeout=60_000)
		pg.wait_for_function("!S.busy", timeout=60_000)
		assert pg.locator("#m-motivos").count() == 0
		pg.keyboard.press("Control+z")
		pg.wait_for_selector(f"#tab-montar .card[data-tipo][data-piece='{tw}']", timeout=60_000)
		assert not gui.pr.model.rejections
		assert len([e for e in gui.pr.events() if e["action"] == "rejection_undone"]) == 2
		assert not errs, errs
	finally:
		pg.close()


def test_order_coloca_first_then_guardar(guarda, browser):
	"""Mesmo que o servidor mande um «guardar» à frente, o browser mostra primeiro as «coloca agora»; uma «coloca agora»
	saltada uma vez continua antes dos «guardar»; saltada duas vezes vai para o fim de tudo (§8.2)."""
	import json
	url, gui, tw, dec = guarda
	m = gui.montar_json()
	g = m["itens"][0]
	c = dict(g, piece=dec, n_no_lote=3, tipo="gemea", guardar=None, cell=[1, 1],
			 encaixa={"url": "/api/confirm", "body": {"acao": "place", "piece": dec, "cell": [1, 1], "origin": "gemeo"}})
	m.update(itens=[g, c], total=2, n_coloca=1, n_guardar=1, saco=3, ordem_sacos=[3])
	pg = browser.new_page(viewport={"width": 1366, "height": 768})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.route("**/api/montar*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(m)))
	try:
		pg.goto(url + "/novo/")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_selector("#tab-montar .card[data-piece]", timeout=30_000)
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == dec
		assert pg.locator("#b-encaixa").count() == 1
		assert pg.locator("#m-seguir [data-tipo=guardar]").count() == 1
		assert "ainda sem peças ao lado" in pg.locator("#m-seguir").inner_text()
		pg.click("#b-saltar")
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == dec        # 1.º salto: ainda antes
		pg.click("#b-saltar")
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == tw         # 2.º salto: fim de tudo
		assert pg.locator("#tab-montar .card").get_attribute("data-tipo") == "guardar"
		assert not errs, errs
	finally:
		pg.close()


def test_empty_screen_counts_groups_only(guarda, browser):
	"""fetch.json só com grupos por ancorar: o vazio conta-os e liga à interface completa (até à F4)."""
	import json
	url, gui, tw, dec = guarda
	fp = gui.pr.p("fetch.json")
	with open(fp, encoding="utf-8") as fh:
		f = json.load(fh)
	f["entries"] = [{"origin": "seccao", "decision": "por_ancorar", "piece": None, "cell": [2, 2], "section": "G0001",
					 "candidates": [], "ordem": 1},
					{"origin": "seccao", "decision": "por_ancorar", "piece": None, "cell": None, "section": "G0002",
					 "candidates": [], "ordem": 2}]
	with open(fp, "w", encoding="utf-8") as fh:
		json.dump(f, fh)
	pg, errs = _open_any(browser, url)
	try:
		pg.wait_for_selector("#tab-montar [data-estado=vazio_com_propostas]", timeout=30_000)
		txt = _montar_text(pg)
		assert NADA not in txt
		assert "2 grupos soltos por encaixar" in pg.locator("#m-resumo [data-k=grupos]").inner_text()
		assert pg.locator("#m-completa").get_attribute("href") is None      # F5 parte 2: abre o Diagnóstico desta interface
		assert "interface completa" not in pg.locator("#m-resumo [data-k=grupos]").inner_text()
		pg.click("#m-ver-grupos")                                   # aponta para os grupos soltos, não para a interface completa
		pg.wait_for_selector("#tab-montar [data-vista='grupos']", timeout=10_000)
		_no_forbidden(txt)
		assert not errs, errs
	finally:
		pg.close()


def _e_tel(pg):
	"""A disposição do telemóvel (``@media (max-width: 900px)``) está ativa."""
	return pg.evaluate("matchMedia('(max-width: 900px)').matches")


def _abrir_lupa(pg, modo):
	"""Abre a caixa do botão «Peça» (``peca``) ou «Lugar» (``pos``) se ainda não estiver aberta. No telemóvel (2026-12-01)
	«Peça | Lugar» só aparecem depois de tocar no ícone da lupa (``#lupa-tel``)."""
	if not pg.locator(f"#lupa-c-{modo}").is_visible():
		if not pg.locator(f"#lupa-b-{modo}").is_visible():
			pg.click("#lupa-tel")
		if not pg.locator(f"#lupa-c-{modo}").is_visible():
			pg.click(f"#lupa-b-{modo}")


def _tab(pg, t):
	"""Muda de separador: no PC pelos separadores do topo; no telemóvel (2026-12-01) pelo menu."""
	if _e_tel(pg):
		pg.click("#menu-btn")
		pg.click(f"#m-tabs [data-tab='{t}']")
	else:
		pg.click(f"#tabs button[data-tab='{t}']")


def _vista(pg, v):
	"""«Peça a peça» (``pecas``) / «Grupos soltos» (``grupos``): no telemóvel (2026-12-01) o ícone ``#vista-tel``."""
	if _e_tel(pg):
		if (pg.get_attribute("#vista-tel", "aria-pressed") == "true") != (v == "grupos"):
			pg.click("#vista-tel")
	else:
		pg.click("#vista-grupos" if v == "grupos" else "#vista-pecas")


def _buscar_peca(pg, saco, n=""):
	"""Lupa (F2c): botão «Peça», uma só caixa («9 89», «9/89», «9,89» ou «P1422»), Enter."""
	_abrir_lupa(pg, "peca")
	pg.fill("#lupa-q-peca", f"{saco} {n}".strip())
	pg.press("#lupa-q-peca", "Enter")


def _buscar_lugar(pg, l, c=None):
	"""Lupa (F2c): botão «Lugar», uma só caixa («1 29», «1,29», «1.29», «1-29»), Enter. ``l`` pode ser o texto todo."""
	_abrir_lupa(pg, "pos")
	pg.fill("#lupa-q-pos", str(l) if c is None else f"{l} {c}")
	pg.press("#lupa-q-pos", "Enter")


def test_lupa_shows_piece_and_place_proposals(guarda, browser):
	url, gui, tw, dec = guarda
	cell = [e for e in gui.fetch_entries() if e.get("piece") == tw][0]["cell"]
	p = gui.pr.piece(tw)
	pg, errs = _open_any(browser, url)
	try:
		_buscar_peca(pg, tw)
		pg.wait_for_selector("#lupa-res:not([hidden]) #lupa-props li", timeout=30_000)
		assert pg.locator("#lupa-res").get_attribute("data-kind") == "peca"
		li = pg.locator("#lupa-props li")
		assert li.count() == 1 and li.get_attribute("data-grupo") == "guarda_posicao"
		t = pg.locator("#lupa-res").inner_text()
		assert f"Saco {p.lote} · nº {p.n_no_lote}" in t and f"Linha {cell[0]} · coluna {cell[1]}" in t and "ainda sem peças ao lado" in t
		_no_forbidden(t)
		pg.click("#lupa-fechar")
		assert pg.locator("#lupa-res").is_hidden()
		_buscar_lugar(pg, cell[0], cell[1])
		pg.wait_for_selector("#lupa-res[data-kind=lugar]:not([hidden]) #lupa-props li", timeout=30_000)
		t = pg.locator("#lupa-res").inner_text()
		assert "Ainda vazio." in t and f"Saco {p.lote} · nº {p.n_no_lote}" in t and "ainda sem peças ao lado" in t
		assert pg.locator("#lupa-props li").get_attribute("data-piece") == tw
		_no_forbidden(t.replace(f"Linha {cell[0]} · coluna {cell[1]}", ""))
		# um lugar sem propostas diz-o
		_buscar_lugar(pg, 1, 1)
		pg.wait_for_selector("#lupa-res[data-kind=lugar] #lupa-sem", timeout=30_000)
		assert not errs, errs
	finally:
		pg.close()


def test_guardar_phone_layout(guarda, browser):
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url, 390, 844)
	try:
		pg.wait_for_selector("#b-guardar", timeout=30_000)
		assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth")
		# 2026-12-01: na faixa só os dois botões; «Saltar» e «Porquê?» depois do ▲
		for sels in (("#b-guardar", "#b-nao", "#b-mais-cartao"), ("#b-guardar", "#b-nao", "#b-saltar", "#b-porque")):
			for sel in sels:
				bb = pg.locator(sel).bounding_box()
				assert bb and bb["height"] >= 44 - 0.5 and bb["x"] >= 0 and bb["x"] + bb["width"] <= 390, (sel, bb)
			pg.click("#b-mais-cartao")
		_buscar_peca(pg, tw)
		pg.wait_for_selector("#lupa-res:not([hidden])", timeout=30_000)
		bb = pg.locator("#lupa-fechar").bounding_box()
		assert bb["height"] >= 44 - 0.5
		assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth")
		pg.click("#lupa-fechar")
		pg.click("#b-guardar")
		pg.wait_for_selector("#m-completa", timeout=60_000)
		assert pg.locator("#m-completa").bounding_box()["height"] >= 44 - 0.5
		assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth")
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- F1d: o desfazer fica visível depois da ação
def _undo_button_ok(pg):
	"""O botão «Desfazer» visível no ecrã, dentro do viewport e por cima de tudo (clicável), ou None."""
	return pg.evaluate("""(() => {
		const b = [...document.querySelectorAll('button')].find((x) => /Desfazer/.test(x.innerText) && x.offsetParent !== null);
		if (!b) return null;
		const r = b.getBoundingClientRect();
		const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
		return { id: b.id, inView: r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth,
				 onTop: !!top && (top === b || b.contains(top)), h: r.height };
	})()""")


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_undo_visible_after_colocar_aqui(guarda, browser, vp):
	"""F1d ponto 1: depois de «Colocar aqui» (o antigo «Guardei à parte») o desfazer tem de estar visível e clicável,
	também depois de o aviso temporário desaparecer (o Tiago não o viu: só havia um aviso de 9 s)."""
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url, *vp)
	try:
		pg.wait_for_selector("#b-guardar", timeout=30_000)
		pg.click("#b-guardar")
		pg.wait_for_selector("#tab-montar [data-estado=vazio_com_propostas]", timeout=60_000)
		pg.wait_for_function("!S.busy", timeout=60_000)
		assert gui.pr.piece(tw).estado == "posicao_conhecida"
		pg.wait_for_timeout(9_600)                    # o aviso temporário dura 9 s
		u = _undo_button_ok(pg)
		assert u and u["inView"] and u["onTop"] and u["h"] >= 44 - 0.5, u
		pg.click(f"#{u['id']}")
		pg.wait_for_selector(f"#tab-montar .card[data-piece='{tw}'][data-tipo='guardar']", timeout=60_000)
		assert gui.pr.piece(tw).estado == "solta"
		assert [e for e in gui.pr.events() if e["action"] == "position_cleared"][-1].get("desfaz") is True
		assert _undo_button_ok(pg) is None             # desfeito: o botão sai
		assert not errs, errs
	finally:
		pg.close()


def test_colocar_aqui_draws_por_confirmar_not_in_progress(guarda, browser):
	"""F1d ponto 2: depois de «Colocar aqui» a peça aparece no lugar, ténue e a tracejado («por confirmar»), com entrada na
	legenda curta; o progresso do topo não muda (o lugar continua vazio para o programa)."""
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url)
	try:
		pg.wait_for_selector("#b-guardar", timeout=30_000)
		before = pg.locator("#progress-txt").inner_text()
		assert pg.locator("#lyr-conhecida .por-confirmar").count() == 0
		assert pg.locator("#legend [data-legend=por_confirmar]").count() == 0
		pg.click("#b-guardar")
		pg.wait_for_selector(f"#lyr-conhecida .por-confirmar[data-piece='{tw}']", timeout=60_000)
		pg.wait_for_function("!S.busy", timeout=60_000)
		cell = gui.pr.piece(tw).celula
		g = pg.locator(f"#lyr-conhecida .por-confirmar[data-piece='{tw}']")
		assert g.get_attribute("data-cell") == f"{cell[0]},{cell[1]}"
		dash = pg.evaluate("getComputedStyle(document.querySelector('#lyr-conhecida .b-por-confirmar')).strokeDasharray")
		assert dash and dash != "none", dash
		if gui.pr.piece(tw).theta_deg is not None:                       # imagem rodada como fica, ténue
			op = float(pg.evaluate("getComputedStyle(document.querySelector('#lyr-conhecida .por-confirmar-img')).opacity"))
			assert 0 < op < 1, op
		assert pg.locator("#legend [data-legend=por_confirmar]").count() == 1
		assert pg.locator("#progress-txt").inner_text() == before
		# o menu esconde-as (e a legenda deixa de as mostrar)
		pg.click("#menu-btn")
		pg.click("#m-guardadas")
		assert pg.locator("#lyr-conhecida .por-confirmar").count() == 0
		assert pg.locator("#legend [data-legend=por_confirmar]").count() == 0
		pg.click("#m-guardadas")
		assert pg.locator("#lyr-conhecida .por-confirmar").count() == 1
		assert not errs, errs
	finally:
		pg.close()


def test_localizar_recentres_without_changing_piece(guarda, browser):
	"""F1d ponto 4: «localizar» (só ícone, aria-label e dica) volta a centrar o tabuleiro no alvo, sem mudar de peça."""
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url)
	try:
		pg.wait_for_selector("#b-localizar", timeout=30_000)
		b = pg.locator("#b-localizar")
		assert b.inner_text().strip() == "" and b.get_attribute("aria-label") and b.get_attribute("title")
		bb = b.bounding_box()
		assert bb["height"] >= 44 - 0.5 and bb["width"] >= 44 - 0.5
		cell = [e for e in gui.fetch_entries() if e.get("piece") == tw][0]["cell"]
		x, y = cell[1] - 0.5, (cell[0] - 0.5) * pg.evaluate("S.hr")
		pg.evaluate("setView({ x: S.cols + 5, y: 0, w: 2, h: 1.5 })")   # o Tiago deslocou o tabuleiro para longe do alvo
		vb = pg.evaluate("S.vb")
		assert not (vb["x"] < x < vb["x"] + vb["w"]), vb
		b.click()
		vb = pg.evaluate("S.vb")
		assert vb["x"] < x < vb["x"] + vb["w"] and vb["y"] < y < vb["y"] + vb["h"], (vb, cell)
		# alvo já à vista mas encostado à margem: «localizar» volta a enquadrá-lo na mesma (força o deslocamento)
		pg.evaluate(f"setView({{ x: {x} - 1.6, y: {y} - 1.6, w: 10, h: 7 }})")
		v0 = pg.evaluate("S.vb")
		b.click()
		vb = pg.evaluate("S.vb")
		assert vb != v0 and vb["x"] < x < vb["x"] + vb["w"] and vb["y"] < y < vb["y"] + vb["h"], (v0, vb, cell)
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == tw   # a mesma peça
		assert not errs, errs
	finally:
		pg.close()


@pytest.mark.parametrize("vp", [(1366, 768), (390, 844)])
def test_icons_local_aria_and_layout(guarda, browser, vp):
	"""F1d ponto 5: ícones Lucide servidos daqui (nenhum pedido fora do servidor), desenhados (máscara carregada), ícone com
	texto nas abas, nos botões principais e no menu; sem texto só «localizar» e os botões de ícone, sempre com aria-label;
	a 390 px sem scroll horizontal e alvos ≥ 44 px."""
	url, gui, tw, dec = guarda
	pg = browser.new_page(viewport={"width": vp[0], "height": vp[1]})
	errs, reqs = [], []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.on("request", lambda r: reqs.append(r.url))
	try:
		pg.goto(url + "/novo/")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_selector("#b-guardar", timeout=30_000)
		# F2c (2026-11-16, OK do Tiago): o menu passou a separador e esconde o cartão; os botões do cartão medem-se antes de o abrir
		def _medir(sels):
			for sel in sels:
				for i in range(pg.locator(sel).count()):
					bb = pg.locator(sel).nth(i).bounding_box()
					assert bb and bb["height"] >= 44 - 0.5 and bb["x"] >= 0 and bb["x"] + bb["width"] <= vp[0] + 0.5, (sel, bb)
		tel = vp[0] < 900          # 2026-12-01: no telemóvel o cartão abre-se pelo ▲ e os separadores estão no menu
		if tel:
			pg.click("#b-mais-cartao")
		_medir((() if tel else ("#tabs button",)) + ("#b-guardar", "#b-nao", "#b-saltar", "#b-porque", "#b-localizar"))
		pg.click("#menu-btn")
		pg.wait_for_timeout(300)
		# blob: da mesma origem = o raster de detalhe já descarregado (objectURL de loadDetail, DETALHE.md), não um pedido de fora
		ext = [u for u in reqs if not u.startswith(url) and not u.startswith("data:") and not u.startswith("blob:" + url)]
		assert not ext, ext
		icons = [u for u in reqs if "/novo/icons/" in u]
		assert icons, "nenhum ícone pedido"
		for sel in ("#tabs button", "#b-guardar", "#b-nao", "#b-saltar", "#b-porque", "#m-diag", "#m-atividade",
					"label:has(#m-fantasmas)", "label:has(#m-borda)", "label:has(#m-guardadas)"):
			loc = pg.locator(sel)
			for i in range(loc.count()):
				el = loc.nth(i)
				assert el.locator(".ico").count() == 1, sel
				assert el.inner_text().strip(), sel                                    # ícone COM texto
		bad = pg.evaluate("""[...document.querySelectorAll('.ico')].filter((e) => e.offsetParent !== null)
			.filter((e) => { const m = getComputedStyle(e).maskImage || getComputedStyle(e).webkitMaskImage;
							 return !m || m === 'none' || !/icons\//.test(m); }).map((e) => e.className)""")
		assert not bad, bad
		# todo o botão visível sem texto tem aria-label
		noname = pg.evaluate("""[...document.querySelectorAll('button, a')].filter((b) => b.offsetParent !== null)
			.filter((b) => !b.innerText.trim() && !b.getAttribute('aria-label')).map((b) => b.id || b.className)""")
		assert not noname, noname
		assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth")
		_medir(("#menu-btn", "#m-diag", "#m-atividade") + (("#m-tabs button",) if tel else ()))
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- detalhe: um só pedido em voo (DETALHE.md, B)
DETAIL_PROBE = """(() => {
  window.__det = { now: 0, peak: 0, sent: 0 };
  const f = window.fetch;
  window.fetch = function (u, o) {
    const isDet = String(u).includes('/api/board.jpg') && String(u).includes('region=');
    if (!isDet) return f.apply(this, arguments);
    window.__det.now++; window.__det.sent++; window.__det.peak = Math.max(window.__det.peak, window.__det.now);
    const p = f.apply(this, arguments);
    let over = false;
    const done = () => { if (!over) { over = true; window.__det.now--; } };
    // abort() cancels the request at once (the promise only rejects a microtask later)
    if (o && o.signal) o.signal.addEventListener('abort', done);
    p.then(done, done);
    return p;
  };
})();"""


def test_five_jumps_leave_one_detail_in_flight(base, browser, monkeypatch):
	"""5 saltos seguidos (lupa → lupa …, 400 ms): no máximo 1 pedido de detalhe em voo no browser, nunca 2
	composições ao mesmo tempo no servidor para este cliente, e o detalhe mostrado é o da última vista."""
	url, gui, tw = base
	real = gui._compose
	st = {"now": 0, "peak": 0, "n": 0}
	lk = threading.Lock()

	def slow(ppc, region=None):
		if region is not None:
			with lk:
				st["now"] += 1; st["n"] += 1; st["peak"] = max(st["peak"], st["now"])
		try:
			if region is not None:
				time.sleep(0.7)
			return real(ppc, region)
		finally:
			if region is not None:
				with lk:
					st["now"] -= 1
	monkeypatch.setattr(gui, "_compose", slow)
	pg = browser.new_page(viewport={"width": 1366, "height": 768})
	pg.add_init_script(DETAIL_PROBE)
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/novo/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	pg.wait_for_function("!!document.body.dataset.raster", timeout=30_000)
	pg.wait_for_timeout(1500)                         # the detail of the opening view, if any
	pg.evaluate("window.__det.peak = window.__det.now; window.__det.sent = 0")
	for l, c in ((1, 1), (4, 6), (2, 3), (3, 5), (1, 4)):
		pg.evaluate(f"zoomCells({l}, {c}, {l}, {c}, 0.02)")
		pg.wait_for_timeout(400)
	pg.wait_for_function("S.detailKey && document.body.dataset.detail === S.detailKey", timeout=30_000)
	d = pg.evaluate("window.__det")
	assert d["sent"] >= 4 and d["peak"] <= 1, d
	assert st["peak"] <= 1, st
	l0, c0, l1, c1 = (int(x) for x in pg.evaluate("document.body.dataset.detail").split("@")[0].split(","))
	assert l0 <= 1 <= l1 and c0 <= 4 <= c1                       # a chave mostrada é a da última vista (1,4)
	assert pg.evaluate("document.querySelector('#detail').getAttribute('href')").startswith("blob:")
	assert errs == []
	pg.close()



DETAIL_TIMES = """(() => {
  window.__dt = { fetch: [], wheel: 0, move: 0 };
  const f = window.fetch;
  window.fetch = function (u, o) {
    if (String(u).includes('/api/board.jpg') && String(u).includes('region=')) window.__dt.fetch.push(performance.now());
    return f.apply(this, arguments);
  };
  addEventListener('wheel', () => { window.__dt.wheel = performance.now(); }, { capture: true, passive: true });
  addEventListener('pointermove', () => { window.__dt.move = performance.now(); }, { capture: true });
})();"""

_JUMP = """(() => { const n = window.__dt.fetch.length, t = performance.now();
	%s;
	return { n, sent: window.__dt.fetch.length, dt: window.__dt.fetch.length > n ? window.__dt.fetch[n] - t : null }; })()"""


def test_jump_asks_detail_at_once_drag_and_wheel_keep_debounce(guarda, browser):
	"""Ronda 2 do detalhe (DETALHE.md §6): um salto (lupa e «localizar» passam por ``zoomCells``) pede o detalhe na
	mesma tarefa, sem a espera de 280 ms; arrastar e a roda continuam a pedi-lo só ≥ 250 ms depois do último
	movimento. No código anterior o salto também esperava 280 ms (o 1.º ``assert`` falha)."""
	url, gui, tw, dec = guarda
	pg = browser.new_page(viewport={"width": 1366, "height": 768})
	pg.add_init_script(DETAIL_TIMES)
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	shown = "S.detailKey && document.body.dataset.detail === S.detailKey"
	try:
		pg.goto(url + "/novo/")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_selector("#b-localizar", timeout=30_000)
		pg.wait_for_function("!!document.body.dataset.raster", timeout=30_000)
		pg.wait_for_timeout(1500)                            # os eventos do arranque (recarregar o Montar) acalmam
		pg.evaluate("setView({ x: 0, y: 0, w: 2 })")         # o Tiago está noutro canto, com o detalhe dessa vista
		pg.wait_for_function(shown, timeout=30_000)
		# salto 1 (o caminho da lupa: showCell → zoomCells): o pedido sai na mesma tarefa
		r = pg.evaluate(_JUMP % "zoomCells(1, 1, 1, 1, 0.02)")
		assert r["sent"] == r["n"] + 1 and r["dt"] < 50, r
		pg.wait_for_function(shown, timeout=30_000)
		bb = pg.locator("#board").bounding_box()
		cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
		# arrastar: nenhum pedido durante o arrasto; sai ≥ 250 ms depois do último movimento
		n = pg.evaluate("window.__dt.fetch.length")
		x0, x1 = bb["x"] + 0.9 * bb["width"], bb["x"] + 0.1 * bb["width"]   # quase a largura da vista: muda a região
		pg.mouse.move(x0, cy)
		pg.mouse.down()
		for i in range(1, 9):
			pg.mouse.move(x0 + (x1 - x0) * i / 8, cy)
			pg.wait_for_timeout(30)
		pg.mouse.up()
		assert pg.evaluate("window.__dt.fetch.length") == n
		pg.wait_for_function(f"window.__dt.fetch.length > {n}", timeout=5_000)   # o arrasto mudou a região
		d = pg.evaluate(f"window.__dt.fetch[{n}] - window.__dt.move")
		assert d >= 250, d
		pg.wait_for_function(shown, timeout=30_000)
		# roda (afastar): idem, ≥ 250 ms depois da última volta
		n = pg.evaluate("window.__dt.fetch.length")
		pg.mouse.move(cx, cy)
		for _ in range(3):
			pg.mouse.wheel(0, 120)
			pg.wait_for_timeout(40)
		pg.wait_for_function(f"window.__dt.fetch.length > {n}", timeout=5_000)
		d = pg.evaluate(f"window.__dt.fetch[{n}] - window.__dt.wheel")
		assert d >= 250, d
		pg.wait_for_function(shown, timeout=30_000)
		# salto 2: o botão «localizar» do cartão (a vista está longe do alvo)
		r = pg.evaluate(_JUMP % "document.querySelector('#b-localizar').click()")
		assert r["sent"] == r["n"] + 1 and r["dt"] < 50, r
		pg.wait_for_function(shown, timeout=30_000)
		assert errs == []
	finally:
		pg.close()


def test_interruptor_so_onde_ja_ha_pecas_ao_lado(guarda, browser):
	"""2026-12-15 noite (pedido do Tiago): o interruptor «Só onde já há peças ao lado» tira da fila e do tabuleiro os
	cartões sem peça ao lado (lugar provável) e volta a pô-los; fica guardado no aparelho."""
	url, gui, tw, dec = guarda
	pg, errs = _open_any(browser, url)
	try:
		pg.wait_for_selector("#tab-montar .card[data-tipo='guardar']", timeout=30_000)
		assert not pg.is_checked("#m-so-encaixe")
		assert "1 sem peças ao lado" in pg.inner_text("#m-so-encaixe-lab")
		pg.click("#m-so-encaixe")
		pg.wait_for_function("!document.querySelector('#tab-montar .card[data-tipo=\"guardar\"]')", timeout=10_000)
		assert pg.locator("#lyr-alvo rect.b-alvo-tracejado").count() == 0
		assert "1 sugestão escondida" in pg.inner_text("#m-so-encaixe-lab")
		pg.reload()
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_selector("#m-so-encaixe", timeout=30_000)
		assert pg.is_checked("#m-so-encaixe")                                            # guardado no aparelho
		pg.click("#m-so-encaixe")
		pg.wait_for_selector("#tab-montar .card[data-tipo='guardar']", timeout=10_000)
		assert not errs, errs
	finally:
		pg.close()


def test_guardar_que_nao_encaixa_na_sugestao_ao_lado_desce_e_diz_porque(guarda, browser):
	"""2026-12-15 noite (o Tiago: «boa validação para sugestões futuras»): um cartão sem peça ao lado cuja sugestão vizinha
	não encaixa nele vai para depois dos outros e diz porquê; um que encaixa diz «bom sinal»."""
	import json
	url, gui, tw, dec = guarda
	m = gui.montar_json()
	g = m["itens"][0]
	mau = dict(g, vizinhas_sugeridas={"encaixam": [], "nao": [{"peca": dec, "cell": [2, 2]}]})
	bom = dict(g, piece=dec, n_no_lote=3, cell=[2, 2], vizinhas_sugeridas={"encaixam": [{"peca": "P9999", "cell": [2, 3]}], "nao": []})
	m.update(itens=[mau, bom], total=2, n_coloca=0, n_guardar=2)
	pg = browser.new_page(viewport={"width": 1366, "height": 768})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.route("**/api/montar*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(m)))
	try:
		pg.goto(url + "/novo/")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_selector("#tab-montar .card[data-tipo='guardar']", timeout=30_000)
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == dec           # o que encaixa vem primeiro
		assert pg.get_attribute("#m-vizinhas", "data-viz") == "encaixam" and "bom sinal" in pg.inner_text("#m-vizinhas")
		pg.click("#b-saltar")
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == dec           # 1 salto não o passa para trás
		pg.click("#b-saltar")                                                               # 2 saltos: fim de tudo
		pg.wait_for_selector(f"#tab-montar .card[data-piece='{tw}']", timeout=10_000)
		assert pg.get_attribute("#m-vizinhas", "data-viz") == "nao"
		t = pg.inner_text("#m-vizinhas")
		assert "Não encaixa na peça sugerida ao lado (linha 2, coluna 2)" in t and "ficou para o fim" in t
		assert not errs, errs
	finally:
		pg.close()


def test_guardar_que_forma_grupo_com_as_sugestoes_ao_lado_sobe_e_diz_onde(guarda, browser):
	"""2026-12-17 (o Tiago: 4+ sugestões lado a lado devem ser verificadas como grupo): um cartão sem peça ao lado que
	entra num grupo de sugestões vizinhas vem antes dos outros «guardar» e diz que o grupo está em «Sugestões de grupos»."""
	import json
	url, gui, tw, dec = guarda
	m = gui.montar_json()
	g = m["itens"][0]
	normal = dict(g, vizinhas_sugeridas={"encaixam": [{"peca": "P9998", "cell": [2, 4]}], "nao": []})
	grupo = dict(g, piece=dec, n_no_lote=3, cell=[2, 2], vizinhas_sugeridas={"encaixam": [{"peca": "P9999", "cell": [2, 3]}], "nao": [],
																			 "grupo": {"id": "J-x", "n": 5}})
	m.update(itens=[normal, grupo], total=2, n_coloca=0, n_guardar=2)
	pg = browser.new_page(viewport={"width": 1366, "height": 768})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.route("**/api/montar*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(m)))
	try:
		pg.goto(url + "/novo/")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_selector("#tab-montar .card[data-tipo='guardar']", timeout=30_000)
		assert pg.locator("#tab-montar .card").get_attribute("data-piece") == dec           # o do grupo vem primeiro
		assert pg.get_attribute("#m-vizinhas", "data-viz") == "grupo"
		t = pg.inner_text("#m-vizinhas")
		assert "grupo de 5 peças" in t and "Sugestões de grupos" in t
		assert not errs, errs
	finally:
		pg.close()
