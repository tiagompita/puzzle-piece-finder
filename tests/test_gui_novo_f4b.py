"""F4b (ronda 2026-12-01) na GUI nova: «Grupos que montaste: confirma», a ordenação da lista e o cartão de grupo.

Playwright (Chromium headless, ``slow``) sobre o projeto de ``tests/test_server_f4b.py`` (G1 = 1 peça do legado com lugar
provável ao lado de A, G2 = 2 peças, proposta Q01 = 3 peças soltas em L). Cobre:

- o bloco no topo de «Grupos soltos» com a imagem, «Saco · nº» de cada peça e o contador no comutador;
- «Tenho assim» → o grupo aparece na lista («montado por ti»); «Desfazer» → volta a proposta (replay igual);
- «Está diferente» → caixas por peça, todas marcadas; uma escolha sem duas peças lado a lado dá a mensagem; uma ligada regista só essas;
- tocar na imagem do grupo abre-a em grande com uma zona de toque por peça; tocar numa peça mostra-a em grande;
- «Não tenho / desmanchei» e o desfazer;
- ordenar pelo nº de peças: 1.º clique ascendente, 2.º descendente, guardado por aparelho (recarregar mantém), ícone e
  ``aria-label`` «Ordenar por nº de peças»;
- o cartão de grupo no Montar (à frente da fila): «Encaixa» pede a confirmação do «Fixar aqui», fixa o grupo, «Desfazer».
"""

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.interface import server as SV  # noqa: E402
from src.projeto.state import _replay_model, read_log  # noqa: E402
from test_gui_novo import browser, _serve, _vista  # noqa: E402,F401
from test_server_f4b import _extra_pieces, _props  # noqa: E402
from test_server_grupos import _board_project, _cand  # noqa: E402


@pytest.fixture
def gb(tmp_path):
	from src.encaixe.query import run_query
	pr, ids = _board_project(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=1.0))
	_extra_pieces(pr, ids)
	_props(pr, ids)
	run_query(pr, use_image=False)
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	url, server, th = _serve(gui)
	yield url, gui, ids
	server.should_exit = True
	th.join(10)


def _snap(pr):
	m = _replay_model(read_log(pr.log_path), pr.profile)
	return m.pieces_state(), m.board.to_dict(), sorted(m.sections), dict(m.propostas_recusadas)


def _abrir(browser, url, vp=(1366, 768), grupos=True):
	pg = browser.new_page(viewport={"width": vp[0], "height": vp[1]})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	pg.wait_for_function("!!S.grupos && !!S.propostas", timeout=30_000)
	if grupos:
		_vista(pg, "grupos")
		pg.wait_for_selector("#tab-montar [data-vista='grupos']", timeout=10_000)
	return pg, errs


def test_bloco_tenho_assim_e_desfazer(gb, browser):
	url, gui, ids = gb
	before = _snap(gui.pr)
	pg, errs = _abrir(browser, url, grupos=False)
	try:
		assert pg.get_attribute("#vista-grupos .vista-badge", "aria-label") == "1 grupo a confirmar"
		assert pg.inner_text("#vista-grupos .vista-badge") == "1"
		_vista(pg, "grupos")
		pg.wait_for_selector("#grp-propostas .prop-card[data-proposta='Q01']")
		card = pg.locator(".prop-card[data-proposta='Q01']")
		assert "Grupos que montaste: confirma" in pg.inner_text("#grp-propostas")
		assert card.locator(".prop-peca").count() == 3
		assert "Saco 4 · " in card.inner_text()
		assert card.locator("img.prop-img").get_attribute("src").startswith("/api/grupos/propostas/Q01.png")
		card.locator("[data-acao='tenho']").click()
		pg.wait_for_function("!document.querySelector('#grp-propostas')", timeout=20_000)
		pg.wait_for_selector(".grp-row .grp-teu", timeout=20_000)
		assert pg.locator(".grp-row").count() == 3
		assert len([s for s in gui.pr.sections.values() if s.proposta == "Q01"]) == 1
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_selector("#grp-propostas .prop-card[data-proposta='Q01']", timeout=20_000)
		assert _snap(gui.pr) == before
		assert not errs, errs
	finally:
		pg.close()


def test_esta_diferente_e_nao_tenho(gb, browser):
	url, gui, ids = gb
	pg, errs = _abrir(browser, url)
	try:
		card = pg.locator(".prop-card[data-proposta='Q01']")
		card.locator("[data-acao='diferente']").click()
		cbs = pg.locator(".prop-card[data-proposta='Q01'] input.prop-cb")
		assert cbs.count() == 3
		assert all(cbs.nth(i).is_checked() for i in range(3))        # 2026-12-16: começa com todas marcadas
		pg.uncheck(f".prop-cb[data-peca='{ids['W']}']")              # W2 e W3 não estão lado a lado: nenhum grupo
		pg.click("[data-acao='gravar_diferente']")
		pg.wait_for_selector("#toast >> text=duas", timeout=10_000)
		assert not [s for s in gui.pr.sections.values() if s.proposta == "Q01"]
		pg.uncheck(f".prop-cb[data-peca='{ids['W2']}']")
		pg.check(f".prop-cb[data-peca='{ids['W']}']")
		pg.click("[data-acao='gravar_diferente']")
		pg.wait_for_function("!document.querySelector('#grp-propostas')", timeout=20_000)
		s = next(s for s in gui.pr.sections.values() if s.proposta == "Q01")
		assert set(s.cells_local) == {ids["W"], ids["W3"]}
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_selector(".prop-card[data-proposta='Q01'] [data-acao='nao_tenho']", timeout=20_000)
		pg.click(".prop-card[data-proposta='Q01'] [data-acao='nao_tenho']")
		pg.wait_for_function("!document.querySelector('#grp-propostas')", timeout=20_000)
		assert gui.pr.model.propostas_recusadas.get("Q01")
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_selector(".prop-card[data-proposta='Q01']", timeout=20_000)
		assert not gui.pr.model.propostas_recusadas
		assert not errs, errs
	finally:
		pg.close()


def _ns(pg):
	return [int(t.split()[0]) for t in pg.locator(".grp-row .grp-n").all_inner_texts()]


def test_ordenar_pelo_numero_de_pecas(gb, browser):
	url, gui, ids = gb
	from src.projeto.confirm import confirm
	with gui.wlock:
		confirm(gui.pr, grupo={"acao": "tenho", "proposta": "Q01"}, requery=False)
	pg, errs = _abrir(browser, url)
	try:
		pg.wait_for_function("document.querySelectorAll('.grp-row').length === 3", timeout=20_000)
		b = pg.locator("#grp-ordenar")
		assert b.get_attribute("aria-label") == "Ordenar por nº de peças" and b.get_attribute("title") == "Ordenar por nº de peças"
		assert b.get_attribute("data-ordem") == "nenhuma"
		antes = _ns(pg)
		assert antes == [1, 2, 3]                               # a ordem do servidor (a de hoje): G0001, G0002, o novo
		b.click()
		assert pg.get_attribute("#grp-ordenar", "data-ordem") == "asc"
		assert pg.locator("#grp-ordenar .ico.i-arrow-up-narrow-wide").count() == 1
		assert _ns(pg) == sorted(antes)
		pg.click("#grp-ordenar")
		assert pg.get_attribute("#grp-ordenar", "data-ordem") == "desc"
		assert pg.locator("#grp-ordenar .ico.i-arrow-down-wide-narrow").count() == 1
		assert _ns(pg) == sorted(antes, reverse=True)
		assert pg.evaluate("localStorage.getItem('novo-grupos-ordem')") == "desc"
		pg.reload()
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_function("!!S.grupos", timeout=30_000)
		_vista(pg, "grupos")
		pg.wait_for_function("document.querySelectorAll('.grp-row').length === 3", timeout=20_000)
		assert pg.get_attribute("#grp-ordenar", "data-ordem") == "desc" and _ns(pg) == [3, 2, 1]
		pg.click("#grp-ordenar")
		assert pg.get_attribute("#grp-ordenar", "data-ordem") == "asc" and _ns(pg) == [1, 2, 3]
		assert not errs, errs
	finally:
		pg.close()


def test_cartao_de_grupo_no_montar(gb, browser):
	url, gui, ids = gb
	pg, errs = _abrir(browser, url, grupos=False)
	try:
		pg.wait_for_selector("#tab-montar .card-grupo", timeout=20_000)
		card = pg.locator("#tab-montar .card-grupo")
		assert card.get_attribute("data-grupo") == ids["G1"]
		assert "Grupo de 1 peça" in card.inner_text() and "Linha 2 · coluna 4" in card.inner_text()
		pg.click("#b-encaixa")
		pg.wait_for_selector("#m-grupo-confirma", timeout=5_000)
		assert "Confirma na mesa que está nesta rotação" in pg.inner_text("#m-grupo-confirma")
		gui.wlock.acquire()                                    # 2026-12-23: o cartão sai no próprio clique, com a gravação ainda presa
		try:
			r = pg.evaluate("""() => { document.querySelector('#b-grupo-sim').click();
				const c = document.querySelector('#tab-montar .card'); return [c && c.dataset.tipo, c && c.dataset.piece, S.fila.length, S._busy]; }""")
			assert r[0] != "grupo" and r[2] == 1 and not r[3], r
		finally:
			gui.wlock.release()
		pg.wait_for_function(f"!document.querySelector(\"#tab-montar .card-grupo[data-grupo='{ids['G1']}']\")", timeout=20_000)
		pg.wait_for_function("() => !S.busy && !S.fila.length", timeout=20_000)                     # o cartão sai no clique, a gravação segue
		a = gui.pr.sections[ids["G1"]].anchor
		assert a["anchored"] and a.get("origem") == "grupo"
		pg.click("#b-desfazer-ultimo")
		pg.wait_for_selector(f"#tab-montar .card-grupo[data-grupo='{ids['G1']}']", timeout=20_000)
		assert not gui.pr.sections[ids["G1"]].anchor["anchored"]
		assert not errs, errs
	finally:
		pg.close()


def test_imagem_do_grupo_e_pecas_em_grande(gb, browser):
	"""2026-12-16 (pedido do Tiago): a imagem do grupo abre em grande, cada peça tem uma zona de toque com «saco · nº»
	que a mostra em grande (com «Ver o grupo» para voltar); a miniatura de uma peça no cartão também; no telemóvel igual."""
	url, gui, ids = gb
	for vp in ((1366, 768), (390, 844)):
		pg, errs = _abrir(browser, url, vp=vp)
		try:
			card = pg.locator(".prop-card[data-proposta='Q01']")
			card.locator(".prop-img-b").click()
			pg.wait_for_selector("#lightbox:not([hidden])")
			assert "ppc=" in pg.get_attribute("#lb-img", "src")
			hot = pg.locator("#lb-hot .lb-peca")
			assert hot.count() == 3
			pg.wait_for_function("document.querySelector('#lb-img').complete && document.querySelector('#lb-img').naturalWidth > 0")
			caixa = pg.locator("#lb-img").bounding_box()
			assert caixa["width"] <= vp[0]
			for i in range(3):                                      # as zonas de toque ficam dentro da imagem
				b = hot.nth(i).bounding_box()
				assert b["x"] >= caixa["x"] - 1 and b["x"] + b["width"] <= caixa["x"] + caixa["width"] + 1
			pg.locator(f"#lb-hot .lb-peca[data-peca='{ids['W2']}']").click()
			pg.wait_for_function(f"document.querySelector('#lb-img').src.includes('/api/pieces/{ids['W2']}.png')")
			assert "Saco 4" in pg.inner_text("#lb-cap")
			assert pg.locator("#lb-hot .lb-peca").count() == 0
			pg.click("#lb-voltar-grupo")
			pg.wait_for_function("document.querySelectorAll('#lb-hot .lb-peca').length === 3")
			pg.click("#lb-close")
			card.locator(f".prop-peca[data-peca='{ids['W3']}'] .prop-peca-ver").click()
			pg.wait_for_function(f"document.querySelector('#lb-img').src.includes('/api/pieces/{ids['W3']}.png')")
			pg.click("#lb-close")
			assert not errs, errs
		finally:
			pg.close()
