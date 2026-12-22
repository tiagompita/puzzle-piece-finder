"""Cliques do cartão nunca perdidos (frente B, ronda 2026-12-02; ``privado/prompts/2026-12-02-montar-rapido.md``), no
browser: o clique fica registado no momento (o painel muda logo), entra numa fila aplicada por ordem, dois «Encaixa»
seguidos ficam ambos gravados e desfazem-se um a um; um pedido que falha por rede repete-se sozinho com o mesmo
``X-Pedido`` e grava uma vez; se falhar de vez, o cartão diz-o em palavras simples e «Tentar de novo» grava.

Projeto sintético de ``test_server_alta`` (o buraco (2,3) é ``alta`` com a peça A; D e E soltas). Para ter dois cartões
seguidos, o teste dos pares põe na página dois cartões de «Encaixa» das soltas D e E (``POST /api/confirm`` ``place``,
o mesmo caminho do servidor) e a fila especulativa do 1.º (a do 2.º cartão), como o servidor a daria."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from src.interface import server as S  # noqa: E402
from test_gui_novo import _serve, browser  # noqa: E402,F401
from test_server_alta import _alta_project  # noqa: E402

pytestmark = pytest.mark.slow

VPS = [(1366, 768), (390, 844)]


@pytest.fixture
def alta(tmp_path):
	pr, ids = _alta_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	gui.holes_json(wait=True)
	url, server, th = _serve(gui)
	yield url, gui, ids
	server.should_exit = True
	th.join(10)


def _page(browser, url, w=1366, h=768):
	pg = browser.new_page(viewport={"width": w, "height": h})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	pg.wait_for_selector("#tab-montar .card[data-piece] #b-encaixa", timeout=60_000)
	return pg, errs


def _events(gui, actions):
	return [(e["action"], e.get("piece"), tuple(e.get("cell") or ())) for e in gui.pr.events() if e["action"] in actions]


DOIS_CARTOES = """([d, e]) => {
  const real = S.montarReal, it0 = real.itens.find((x) => x.encaixa);
  const mk = (pid, cell) => Object.assign(JSON.parse(JSON.stringify(it0)), { piece: pid, cell, tipo: "buraco", rot_ambigua: false,
    encaixa: { url: "/api/confirm", body: { acao: "place", piece: pid, cell } }, encaixa_alt: null, nao_encaixa: null });
  const c1 = mk(d, [1, 1]), c2 = mk(e, [1, 2]);
  const m1 = Object.assign({}, real, { itens: [c1] }), m2 = Object.assign({}, real, { itens: [c2], versao: -1 });
  S.montarReal = m1; S.espec = {};
  S.espec[especChave(c1.encaixa, m1.versao)] = { versao: m1.versao, montar: m2 };
  aplicarMontar(); renderMontar();
}"""


@pytest.mark.parametrize("vp", VPS, ids=["1366", "390"])
def test_dois_encaixa_seguidos_gravados_por_ordem_e_desfeitos_um_a_um(alta, browser, vp):
	url, gui, ids = alta
	pg, errs = _page(browser, url, *vp)
	try:
		pg.evaluate(DOIS_CARTOES, [ids["D"], ids["E"]])
		assert pg.locator("#tab-montar .card[data-piece]").get_attribute("data-piece") == ids["D"]
		gui.wlock.acquire()                                    # as escritas ficam à espera: os cliques só podem ir para a fila
		try:
			t = pg.evaluate("""() => { const t0 = performance.now(); document.querySelector('#b-encaixa').click();
				const c = document.querySelector('#tab-montar .card[data-piece]'); return { dt: performance.now() - t0, piece: c && c.dataset.piece }; }""")
			assert t["piece"] == ids["E"] and t["dt"] < 150, t      # o cartão seguinte no mesmo instante
			# o 2.º clique já não é um toque duplo (> TOQUE_DUPLO_MS, 350 ms, desde o 1.º), e é dado antes de 2 s
			pg.wait_for_function("() => performance.now() - S.ultimoCliqueT > 450", timeout=2_000)
			pg.locator("#tab-montar .card[data-piece] #b-encaixa").click(timeout=2_000)
			pg.wait_for_function("() => S.fila.length === 2 && S.aEspera", timeout=2_000)
			assert pg.locator("#tab-montar .card.espera[data-estado=registado]").count() == 1
			assert "A gravar" in pg.locator("#m-ultimo").inner_text()
		finally:
			gui.wlock.release()
		pg.wait_for_function("() => !S.busy && !S.fila.length", timeout=60_000)
		placed = [x for x in _events(gui, ("placed",)) if x[1] in (ids["D"], ids["E"])]
		assert placed == [("placed", ids["D"], (1, 1)), ("placed", ids["E"], (1, 2))], placed
		assert pg.evaluate("() => S.hist.length") == 2
		pg.keyboard.press("Control+z")
		pg.wait_for_function("(e) => !S.busy && S.hist.length === 1", arg=ids["E"], timeout=60_000)
		assert gui.pr.piece(ids["E"]).estado == "solta" and gui.pr.piece(ids["D"]).estado == "colocada"
		pg.keyboard.press("Control+z")
		pg.wait_for_function("() => !S.busy && S.hist.length === 0", timeout=60_000)
		assert gui.pr.piece(ids["D"]).estado == "solta"
		unp = [x[1] for x in _events(gui, ("unplaced",))]
		assert unp[-2:] == [ids["E"], ids["D"]], unp
		assert not errs, errs
	finally:
		pg.close()


def test_toque_duplo_grava_uma_vez(alta, browser):
	url, gui, ids = alta
	pg, errs = _page(browser, url)
	try:
		pg.evaluate(DOIS_CARTOES, [ids["D"], ids["E"]])
		pg.evaluate("() => { document.querySelector('#b-encaixa').click(); document.querySelector('#tab-montar .card[data-piece] #b-encaixa').click(); }")
		pg.wait_for_function("() => !S.busy && !S.fila.length", timeout=60_000)
		placed = [x[1] for x in _events(gui, ("placed",)) if x[1] in (ids["D"], ids["E"])]
		assert placed == [ids["D"]], placed                     # o 2.º toque (< 350 ms) era o mesmo clique
		assert not errs, errs
	finally:
		pg.close()


def test_falha_de_rede_repete_com_o_mesmo_pedido_e_grava_uma_vez(alta, browser):
	url, gui, ids = alta
	pg, errs = _page(browser, url)
	seen = []

	def handler(route):
		seen.append(route.request.headers.get("x-pedido"))
		if len(seen) == 1:
			route.abort("connectionreset")                    # como o «Load failed»: o pedido não chega ao servidor
		else:
			route.continue_()
	try:
		pg.route("**/api/holes/2/3/confirmar", handler)
		pg.locator("#b-encaixa").click()
		pg.wait_for_function("() => !S.busy && !S.fila.length", timeout=60_000)
		assert len(seen) == 2 and seen[0] and seen[0] == seen[1], seen
		assert [x for x in _events(gui, ("hole_confirmed",))] == [("hole_confirmed", ids["A"], (2, 3))]
		assert not pg.locator("#tab-montar .card.espera.falhou").count()
		assert not errs, errs
	finally:
		pg.close()


def test_falha_de_vez_diz_em_palavras_e_tentar_de_novo_grava(alta, browser):
	url, gui, ids = alta
	pg, errs = _page(browser, url)
	try:
		pg.route("**/api/holes/2/3/confirmar", lambda r: r.abort("internetdisconnected"))
		pg.locator("#b-encaixa").click()
		card = pg.locator("#tab-montar .card.espera.falhou")
		card.wait_for(timeout=60_000)
		txt = card.inner_text()
		assert "não ficou gravado" in txt.lower() and "Sem ligação ao computador" in txt, txt
		for bad in ("Load failed", "Failed to fetch", "TypeError", "NetworkError"):
			assert bad not in pg.locator("#app").inner_text()
		assert not _events(gui, ("hole_confirmed",))
		pg.unroute("**/api/holes/2/3/confirmar")
		pg.click("#b-tentar")
		pg.wait_for_function("() => !S.busy && !S.fila.length", timeout=60_000)
		assert _events(gui, ("hole_confirmed",)) == [("hole_confirmed", ids["A"], (2, 3))]
		assert not errs, errs
	finally:
		pg.close()


def test_nao_encaixa_porque_logo_e_motivo_depois_da_gravacao(alta, browser):
	url, gui, ids = alta
	pg, errs = _page(browser, url)
	try:
		gui.wlock.acquire()
		try:
			pg.locator("#b-nao").click()
			pg.wait_for_selector("#m-motivos", timeout=2_000)          # o «Porquê?» logo, com a gravação presa
			pg.click("#m-motivos [data-motivo=forma]")
		finally:
			gui.wlock.release()
		pg.wait_for_function("() => !S.busy && !S.fila.length", timeout=60_000)
		rej = [e for e in gui.pr.events() if e["action"] == "hole_rejected"]
		noted = [e for e in gui.pr.events() if e["action"] == "rejection_noted"]
		assert len(rej) == 1 and noted and noted[-1]["motivo"] == "forma", (rej, noted)
		assert not errs, errs
	finally:
		pg.close()
