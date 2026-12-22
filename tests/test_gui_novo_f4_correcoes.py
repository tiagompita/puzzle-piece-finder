"""Correcoes dos grupos soltos na GUI nova (feedback do Tiago de 2026-11-28, ronda 2026-11-29), itens a-g:

a. «Tirar do tabuleiro»: X vermelho redondo no canto superior esquerdo do grupo escolhido (so mostrado, nunca fixado) e o
   botao do painel; o grupo volta a lista; desfazivel (``…/mover`` com ``repor``);
b. «Tirar o grupo inteiro do lugar» num grupo fixado poe-no de volta na lista (Q10 a invertida);
c. sem selecao, um grupo so mostrado (tracejado violeta, veu, etiqueta «solto») distingue-se de um grupo fixado (pecas do
   tabuleiro, sem contorno);
d. «Pre-visualizar» / «Localizar» (centra e pisca; marca estatica com ``prefers-reduced-motion``);
e. chip «lugar provavel» na linha, ou a linha «Nenhum grupo tem ainda lugar provavel.»;
f. «Corrigir recorte» a partir de um grupo mostrado (painel do grupo) e de um fixado (painel da peca); depois de gravar um
   contorno a imagem do grupo muda (endereco com a versao nova e PNG diferente);
g. a faixa «Desfazer» com texto claro depois de cada acao de grupo.

Playwright (Chromium headless, ``slow``), 1366 x 768 e 390 x 844, sobre o projeto sintetico de
``tests/test_server_grupos.py`` (grelha 4 x 6; G1 = 1 peca com lugar provavel (2,4), mostrada sozinha pelo F4b a; G2 = 2
pecas sem lugar provavel)."""

import json
import re
import urllib.request

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.interface import server as SV  # noqa: E402
from test_gui_novo import browser, _serve, _vista  # noqa: E402,F401
from test_gui_novo_f4 import PROIBIDO, gr, _abrir, _espiar, _grupo_api, _mostrar, _post, _visivel, _xy  # noqa: E402,F401
from test_server_grupos import _board_project, _cand  # noqa: E402

VPS = [(1366, 768), (390, 844)]


@pytest.fixture
def gr_sem_lugar(tmp_path):
	"""Nenhum grupo com lugar provavel (G1 com margem 1,0 < margin_min)."""
	from src.encaixe.query import run_query
	pr, ids = _board_project(tmp_path, cand1=_cand((2, 4), margin=1.0), cand2=_cand((3, 3), margin=1.0))
	run_query(pr, use_image=False)
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	url, server, th = _serve(gui)
	yield url, gui, ids
	server.should_exit = True
	th.join(10)


def _row(pg, gid):
	return pg.locator(f"#tab-montar .grp-row[data-grupo='{gid}']")


def _escolher_g(pg, gid):
	_row(pg, gid).locator(".grp-open").click()
	pg.wait_for_selector(f"#tab-montar .grp-painel[data-grupo='{gid}']", timeout=10_000)


def _faixa(pg, texto, timeout=15_000):
	pg.wait_for_function("(t) => { const e = document.querySelector('#m-ultimo .ultimo-txt'); return !!e && e.textContent === t && !S.busy; }",
						 arg=texto, timeout=timeout)


def _tocar(pg, l, c):
	a = _xy(pg, l, c)
	pg.mouse.click(a["x"], a["y"])


# ---------------------------------------------------------------- a
@pytest.mark.parametrize("vp", VPS)
def test_a_x_vermelho_tira_do_tabuleiro_e_desfaz(gr, browser, vp):
	url, gui, ids = gr
	g2 = ids["G2"]
	_mostrar(url, ids, "G2", [3.0, 4.0])
	pos0 = _grupo_api(url, g2)["posicao"]
	pg, errs = _abrir(browser, url, vp=vp)
	reqs = _espiar(pg)
	try:
		_row(pg, g2).locator(".grp-mostrar").click()                       # «Localizar»: escolhe e centra
		pg.wait_for_selector("#g-x", timeout=10_000)
		assert pg.get_attribute("#g-x", "aria-label") == "Tirar do tabuleiro"
		bb = pg.locator("#g-x circle.grupo-x-toque").bounding_box()
		assert bb["width"] >= 31.5 and bb["height"] >= 31.5, bb              # alvo de toque >= 32 px (390 incluido; arredondamento do SVG)
		canto = _xy(pg, pos0["l0"] - 0.5, pos0["c0"] - 0.5)                  # canto superior esquerdo do grupo (rot 0)
		# 2026-12-01 (ponto 2): fora do canto, em cima e à esquerda, sem entrar no retângulo do grupo (nunca tapa a peça)
		assert bb["x"] + bb["width"] <= canto["x"] + 1 and bb["y"] + bb["height"] <= canto["y"] + 1, (bb, canto)
		assert canto["x"] - (bb["x"] + bb["width"]) < 60 and canto["y"] - (bb["y"] + bb["height"]) < 60, (bb, canto)   # mas perto dele
		fill = pg.evaluate("getComputedStyle(document.querySelector('#g-x circle.grupo-x-ver')).fill")
		r_, g_, b_ = (int(v) for v in re.findall(r"\d+", fill)[:3])
		assert r_ > 200 and g_ < 140 and b_ < 140, fill                       # vermelho
		pg.locator("#g-x").click()
		pg.wait_for_function("(gid) => !!grupo(gid) && !grupo(gid).mostrado && !S.busy", arg=g2, timeout=15_000)
		assert any(u.endswith(f"/api/grupos/{g2}/tirar") for m, u, b in reqs)
		assert not _grupo_api(url, g2)["mostrado"]
		_faixa(pg, "Grupo de 2 peças tirado do tabuleiro: voltou à lista.")
		assert pg.locator("#tab-montar .grp-lista").count() == 1             # de volta a lista
		assert _row(pg, g2).locator(".grp-mostrar").inner_text().strip() == "Pré-visualizar"
		assert pg.locator("#g-x").count() == 0
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_function("(gid) => !!grupo(gid) && grupo(gid).mostrado && !S.busy", arg=g2, timeout=15_000)
		mv = [json.loads(b) for m, u, b in reqs if u.endswith("/mover")]
		assert mv[-1]["repor"] is True
		p = _grupo_api(url, g2)["posicao"]
		assert (p["l0"], p["c0"], p["rot"]) == (pos0["l0"], pos0["c0"], pos0["rot"])
		assert not errs, errs
	finally:
		pg.close()


@pytest.mark.parametrize("vp", VPS)
def test_a_botao_tirar_do_tabuleiro_no_painel_e_ctrl_z(gr, browser, vp):
	url, gui, ids = gr
	g1 = ids["G1"]                                                            # mostrado sozinho no lugar provavel (F4b a)
	pg, errs = _abrir(browser, url, vp=vp)
	try:
		_escolher_g(pg, g1)
		assert pg.inner_text("#g-tirar").strip() == "Tirar do tabuleiro"
		assert pg.locator("#g-tirar").bounding_box()["height"] >= 44
		pg.click("#g-tirar")
		_faixa(pg, "Grupo de 1 peça tirado do tabuleiro: voltou à lista.")
		g = _grupo_api(url, g1)
		assert not g["mostrado"] and g["lugar_provavel"] is not None        # o lugar provavel nao o traz de volta sozinho
		pg.keyboard.press("Control+z")
		pg.wait_for_function("(gid) => !!grupo(gid) && grupo(gid).mostrado && !S.busy", arg=g1, timeout=15_000)
		assert _grupo_api(url, g1)["footprint"] == [[2, 4]]
		assert not errs, errs
	finally:
		pg.close()


def test_a_sem_x_nem_tirar_num_grupo_fixado(gr, browser):
	url, gui, ids = gr
	st, r = _post(url, f"/api/grupos/{ids['G1']}/fixar", {})
	assert st == 200, r
	pg, errs = _abrir(browser, url)
	try:
		assert pg.locator(f"#lyr-grupos [data-grupo='{ids['G1']}']").count() == 0
		assert pg.locator("#g-x").count() == 0
		_escolher_g(pg, ids["G2"])                                            # nao mostrado: sem X e sem «Tirar do tabuleiro»
		assert pg.locator("#g-x").count() == 0 and pg.locator("#g-tirar").count() == 0
		st, r = _post(url, f"/api/grupos/{ids['G1']}/tirar", {})
		assert st == 409 and r["motivo"] == "grupo_fixado"
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- b
@pytest.mark.parametrize("vp", VPS)
def test_b_tirar_do_lugar_volta_a_lista(gr, browser, vp):
	url, gui, ids = gr
	g1 = ids["G1"]
	st, r = _post(url, f"/api/grupos/{g1}/fixar", {})
	assert st == 200, r
	pg, errs = _abrir(browser, url, vp=vp, vista=False)
	try:
		pg.evaluate("showCell(2, 4, true)")
		_tocar(pg, 2, 4)
		pg.wait_for_selector("#p-tirar", timeout=10_000)
		pg.click("#p-tirar")
		_faixa(pg, "Grupo de 1 peça tirado do lugar: voltou à lista dos grupos soltos.")
		pg.wait_for_function("(gid) => !!grupo(gid) && !grupo(gid).mostrado", arg=g1, timeout=15_000)
		assert pg.locator(f"#lyr-grupos [data-grupo='{g1}']").count() == 0
		_vista(pg, "grupos")
		assert "ainda fora do tabuleiro" in _row(pg, g1).inner_text()
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- c
@pytest.mark.parametrize("vp", VPS)
def test_c_mostrado_e_fixado_distinguem_se_sem_selecao(gr, browser, vp):
	url, gui, ids = gr
	_mostrar(url, ids, "G2", [3.0, 4.0])
	st, r = _post(url, f"/api/grupos/{ids['G1']}/fixar", {})              # G1 fixado em (2,4)
	assert st == 200, r
	pg, errs = _abrir(browser, url, vp=vp, vista=False)
	try:
		pg.evaluate("zoomCells(1, 1, 4, 6, 0.04)")
		el = pg.locator(f"#lyr-grupos .grupo[data-grupo='{ids['G2']}']")
		assert el.count() == 1 and "tenue" in el.get_attribute("class")
		assert pg.locator(f"#lyr-grupos [data-grupo='{ids['G1']}']").count() == 0      # fixado: so pecas do tabuleiro
		cs = pg.evaluate("""(gid) => { const g = document.querySelector(`#lyr-grupos .grupo[data-grupo="${gid}"]`);
			const c = getComputedStyle(g.querySelector('.grupo-contorno')), f = getComputedStyle(g.querySelector('.grupo-fundo .grupo-cel'));
			return { dash: c.strokeDasharray, w: c.strokeWidth, stroke: c.stroke, fill: f.fill }; }""", ids["G2"])
		assert cs["dash"] not in ("none", "") and cs["w"] == "2px", cs        # tracejado violeta 2 px
		assert cs["fill"] not in ("none", "rgba(0, 0, 0, 0)"), cs             # veu leve
		assert el.locator(".solto-tag text").text_content() == "solto"
		b = json.loads(urllib.request.urlopen(url + "/api/board").read())
		assert b["cells"][1][3]["estado"] == "colocada"
		assert "tracejado" in pg.inner_text("#legend")
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- d
@pytest.mark.parametrize("vp", VPS)
def test_d_pre_visualizar_e_localizar(gr, browser, vp):
	url, gui, ids = gr
	g1, g2 = ids["G1"], ids["G2"]
	pg, errs = _abrir(browser, url, vp=vp)
	reqs = _espiar(pg)
	try:
		assert _row(pg, g1).locator(".grp-mostrar").inner_text().strip() == "Localizar"
		assert _row(pg, g1).locator(".grp-mostrar").get_attribute("data-acao") == "localizar"
		assert _row(pg, g2).locator(".grp-mostrar").inner_text().strip() == "Pré-visualizar"
		_row(pg, g2).locator(".grp-mostrar").click()
		pg.wait_for_selector(f"#lyr-grupos .grupo[data-grupo='{g2}']", timeout=10_000)
		_faixa(pg, "Grupo de 2 peças no tabuleiro, só para ver.")
		assert pg.inner_text("#g-mostrar").strip() == "Localizar"
		n0 = len(reqs)
		pg.click("#grp-voltar")
		_row(pg, g1).locator(".grp-mostrar").click()                       # «Localizar»: nada escrito, pisca uma vez
		pg.wait_for_function("(gid) => { const e = document.querySelector(`#lyr-grupos .grupo[data-grupo=\"${gid}\"]`); return !!e && e.dataset.localizado === 'pisca'; }",
							 arg=g1, timeout=5_000)
		assert [r for r in reqs[n0:] if "/api/grupos/" in r[1]] == []
		assert pg.evaluate("S.grupoSel") == g1
		# o desfazer da pre-visualizacao de G2 e «Tirar do tabuleiro»
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_function("(gid) => !!grupo(gid) && !grupo(gid).mostrado && !S.busy", arg=g2, timeout=15_000)
		assert any(u.endswith(f"/api/grupos/{g2}/tirar") for m, u, b in reqs)
		assert not errs, errs
	finally:
		pg.close()


def test_d_localizar_sem_animacoes_fica_marcado(gr, browser):
	url, gui, ids = gr
	ctx = browser.new_context(viewport={"width": 1366, "height": 768}, reduced_motion="reduce")
	pg = ctx.new_page()
	try:
		pg.goto(url + "/novo/")
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_function("!!S.grupos", timeout=30_000)
		_vista(pg, "grupos")
		_row(pg, ids["G1"]).locator(".grp-mostrar").click()
		pg.wait_for_function("(gid) => { const e = document.querySelector(`#lyr-grupos .grupo[data-grupo=\"${gid}\"]`); return !!e && e.dataset.localizado === 'marca'; }",
							 arg=ids["G1"], timeout=5_000)
		assert "localizado" in pg.get_attribute(f"#lyr-grupos .grupo[data-grupo='{ids['G1']}']", "class")
	finally:
		ctx.close()


# ---------------------------------------------------------------- e
@pytest.mark.parametrize("vp", VPS)
def test_e_chip_lugar_provavel(gr, browser, vp):
	url, gui, ids = gr
	pg, errs = _abrir(browser, url, vp=vp)
	try:
		assert _row(pg, ids["G1"]).locator(".grp-chip-provavel").inner_text().strip() == "lugar provável"
		assert _row(pg, ids["G2"]).locator(".grp-chip-provavel").count() == 0
		assert pg.locator("#grp-sem-provavel").count() == 0
		assert not errs, errs
	finally:
		pg.close()


@pytest.mark.parametrize("vp", VPS)
def test_e_linha_quando_nenhum_grupo_tem_lugar_provavel(gr_sem_lugar, browser, vp):
	url, gui, ids = gr_sem_lugar
	pg, errs = _abrir(browser, url, vp=vp)
	try:
		assert pg.inner_text("#grp-sem-provavel") == "Nenhum grupo tem ainda lugar provável."
		assert pg.locator(".grp-chip-provavel").count() == 0
		sw, cw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
		assert sw <= cw + 1
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- f
def _corrigir_contorno(url, pid, dx=6.0):
	from test_server import _editor_contour
	d = json.loads(urllib.request.urlopen(f"{url}/api/pieces/{pid}/contorno").read())
	c = _editor_contour(d, dx=dx)
	st, r = _post(url, f"/api/pieces/{pid}/contorno", {"contour": c, "origem": d["origem"], "tamanho": d["tamanho"]})
	assert st == 200, r


@pytest.mark.parametrize("vp", VPS)
def test_f_corrigir_recorte_a_partir_do_grupo_mostrado_e_do_fixado(gr, browser, vp):
	url, gui, ids = gr
	_mostrar(url, ids, "G2", [3.0, 4.0])
	st, r = _post(url, f"/api/grupos/{ids['G1']}/fixar", {})
	assert st == 200, r
	fp = _grupo_api(url, ids["G2"])["footprint"]
	pg, errs = _abrir(browser, url, vp=vp, vista=False)
	try:
		pg.evaluate("zoomCells(1, 1, 4, 6, 0.04)")
		_tocar(pg, *fp[0])                                                    # toque numa celula do grupo mostrado
		pg.wait_for_selector(f"#tab-montar .grp-painel[data-grupo='{ids['G2']}']", timeout=10_000)
		links = pg.locator("#tab-montar .grp-painel .grp-recorte")
		assert links.count() == 2
		# F5 (2026-11-29e): cada «Corrigir recorte» abre o editor da GUI nova para a sua peça
		abertos = []
		for i in range(2):
			pg.locator("#tab-montar .grp-painel .grp-recorte").nth(i).click()
			pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)
			abertos.append(pg.evaluate("S.ced.pid"))
			pg.click("#rc-voltar")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=10_000)
		assert sorted(abertos) == sorted((ids["Y"], ids["Z"]))
		# grupo fixado: o toque abre o painel da peca, com «Corrigir recorte»
		_vista(pg, "pecas")
		_tocar(pg, 2, 4)
		pg.wait_for_selector("#painel[data-kind='peca']", timeout=10_000)
		rec = pg.locator("#painel #p-recorte")
		assert rec.count() == 1 and rec.get_attribute("href") is None
		rec.click()
		pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)
		assert pg.evaluate("S.ced.pid") == ids["X"]
		pg.click("#rc-voltar")
		pg.wait_for_selector("#ced[hidden]", state="attached", timeout=10_000)
		assert not errs, errs
	finally:
		pg.close()


def test_f_a_imagem_do_grupo_muda_depois_de_gravar_o_recorte(gr, browser):
	url, gui, ids = gr
	g2 = ids["G2"]
	_mostrar(url, ids, "G2", [3.0, 4.0])
	pg, errs = _abrir(browser, url, vista=False)
	try:
		sel = f"#lyr-grupos [data-grupo='{g2}'] image.grupo-img"
		pg.wait_for_function("(s) => { const e = document.querySelector(s); return !!e && e.getAttribute('href') === e.getAttribute('data-url'); }",
							 arg=sel, timeout=15_000)
		u0 = pg.get_attribute(sel, "data-url")
		png0 = urllib.request.urlopen(url + u0).read()
		v0 = pg.evaluate("S.ver")
		_corrigir_contorno(url, ids["Y"])
		pg.wait_for_function("(v) => S.ver !== v", arg=v0, timeout=15_000)
		pg.wait_for_function("([s, u]) => { const e = document.querySelector(s); return !!e && e.getAttribute('data-url') !== u && e.getAttribute('href') === e.getAttribute('data-url'); }",
							 arg=[sel, u0], timeout=15_000)
		u1 = pg.get_attribute(sel, "data-url")
		png1 = urllib.request.urlopen(url + u1).read()
		assert png1 != png0                                                   # a imagem refez-se com o recorte novo
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- g
@pytest.mark.parametrize("vp", VPS)
def test_g_faixa_desfazer_depois_de_cada_acao(gr, browser, vp):
	url, gui, ids = gr
	g2 = ids["G2"]
	pg, errs = _abrir(browser, url, vp=vp)
	try:
		_row(pg, g2).locator(".grp-mostrar").click()                       # pre-visualizar
		_faixa(pg, "Grupo de 2 peças no tabuleiro, só para ver.")
		p = pg.evaluate("(gid) => grupo(gid).posicao", g2)
		# mover pela mesma escrita do arrasto (ponto 1, 2026-12-01: sem «Mover» … «Feito»), uma coluna para onde couber
		dc = next(d for d in (1, -1, 2, -2) if pg.evaluate("([g, d]) => motivoNaoCabe(g, 0, d) === null", [g2, d]))
		pg.evaluate("([g, d]) => { const p = grupo(g).posicao; gravarGrupo(g, { l0: p.l0, c0: p.c0 + d, rot: p.rot }, `Grupo de ${pecasTxt(grupo(g).n)} movido.`); }", [g2, dc])
		_faixa(pg, "Grupo de 2 peças movido.")
		pg.wait_for_function("([g, c]) => grupo(g).posicao.c0 === c", arg=[g2, p["c0"] + dc], timeout=10_000)
		# rodar (o servidor recusa se nao couber: entao a faixa continua a do mover)
		pg.click("#g-rodar-dir")
		pg.wait_for_function("!S.busy", timeout=10_000)
		if pg.evaluate("(gid) => grupo(gid).posicao.rot", g2) == 90:
			_faixa(pg, "Grupo de 2 peças rodado para a direita.")
		# fixar: a faixa aparece e o cartao nao traz outro «Desfazer»
		pg.click("#g-fixar")
		pg.click("#g-fixar-sim")
		pg.wait_for_selector("#g-fixado", timeout=15_000)
		_faixa(pg, "Grupo de 2 peças fixado.")
		assert pg.locator("#g-fixado-desfazer").count() == 0
		# tirar do lugar (painel da peca)
		_vista(pg, "pecas")
		from src.projeto.state import Project, section_cell
		sec = Project.open(gui.path).sections[g2]
		cells = [section_cell(sec.anchor, rc) for rc in sec.cells_local.values()]
		pg.evaluate("([l, c]) => openPainel(l, c)", list(cells[0]))          # o toque no tabuleiro e o do teste f
		pg.wait_for_selector("#p-tirar", timeout=10_000)
		pg.click("#p-tirar")
		_faixa(pg, "Grupo de 2 peças tirado do lugar: voltou à lista dos grupos soltos.")
		for rx in PROIBIDO:
			assert not re.search(rx, _visivel(pg)), rx
		assert not errs, errs
	finally:
		pg.close()
