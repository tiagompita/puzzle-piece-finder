"""F3 da GUI nova (2026-11-29): separadores «Peças» e «Importar scan» (ESPEC §4.7, §4.8, §8.7 P9/P11/P13).

Playwright (Chromium headless, ``slow``) sobre o projeto sintético de ``tests/test_server_grupos.py`` (grelha 4 × 6, saco 4:
A colocada, W solta, X no grupo G1, Y e Z no grupo G2), com a fila de importação ligada e uma segmentação lenta para se
ver o trabalho a correr (o padrão de ``tests/test_gui_fila.py``):

- «Peças»: filtros com contagens e legenda, molduras por estado, descartadas só em «Todas»; tocar numa peça posta abre o
  painel do lugar (com «Voltar às peças»), numa solta o painel da peça solta (seta «Voltar às peças», filtro e scroll
  repostos); «Mais opções › Não é uma peça / está repetida» com confirmação antes e «Desfazer» depois;
- miniaturas só na área visível: 1500 peças desenham em < 300 ms e os PNG pedidos são só os da área visível (+ margem);
- «Importar scan»: 2 ficheiros, saco proposto pelo servidor, a fila ao vivo, Cancelar / Repetir, a mensagem do fim
  e «Ver o saco»;
- a lupa numa peça solta abre o painel da peça solta com a imagem (backlog P0980);
- 1366 e 390 px sem scroll horizontal, alvos ≥ 44 px, nenhum P####, G####, mm nem (l, c) no texto visível."""

import json
import os
import re
import sys
import threading
import urllib.request

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from src.interface import server as SV  # noqa: E402
from test_gui_novo import browser, _serve, _tab  # noqa: E402,F401
from test_ingest_multi import _scan  # noqa: E402
from test_server_grupos import _board_project, _cand  # noqa: E402

PROIBIDO = [r"\bP\d{4}\b", r"\bG\d{4}\b", r"\bS\d{4}\b", r"\d\s*mm\b", r"\(\s*\d+\s*,\s*\d+\s*\)"]
VPS = [(1366, 768), (390, 844)]


@pytest.fixture
def f3(tmp_path):
	from src.projeto.confirm import confirm
	from src.encaixe.query import run_query
	from src.leitura.segmentation import segment_scan
	pr, ids = _board_project(tmp_path, cand1=_cand((2, 4)), cand2=_cand((3, 3), margin=1.0))
	# W é uma peça «à espera»: tem o corte da gémea de A, e uma candidata única já tem cartão (2026-12-21); recusada, não tem
	run_query(pr, use_image=False)
	confirm(pr, ids["W"], reject=True, use_image=False)
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None, queue=True)
	porta = threading.Event()                  # a segmentação espera por ela: o teste decide quando o trabalho avança

	def presa(photo, **k):
		porta.wait(60)
		return segment_scan(photo, **k)
	gui.ingest_segment = presa
	url, server, th = _serve(gui)
	yield url, gui, ids, tmp_path, porta
	porta.set()
	server.should_exit = True
	th.join(10)


def _post(url, path, body=None):
	rq = urllib.request.Request(url + path, data=json.dumps(body or {}).encode(), method="POST",
								headers={"Content-Type": "application/json"})
	with urllib.request.urlopen(rq, timeout=60) as r:
		return json.loads(r.read())


def _abrir(browser, url, vp=(1366, 768), tab="pecas"):
	phone = vp[0] <= 430
	pg = browser.new_page(viewport={"width": vp[0], "height": vp[1]}, has_touch=phone, is_mobile=phone)
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/novo/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	if tab:
		_tab(pg, tab)
		if tab == "pecas":
			pg.wait_for_selector("#tab-pecas[data-ready='1'] .pc-tile", timeout=30_000)
		else:
			pg.wait_for_selector("#imp-fila li", timeout=30_000)
	return pg, errs


def _sem_proibido(txt):
	for pat in PROIBIDO:
		assert not re.search(pat, txt), (pat, re.search(pat, txt).group(0))


def _sem_scroll(pg):
	assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def _alvos_44(pg, sel):
	for i in range(pg.locator(sel).count()):
		el = pg.locator(sel).nth(i)
		if el.is_visible():
			bb = el.bounding_box()
			assert bb["height"] >= 44 - 0.5 and bb["width"] >= 44 - 0.5, (sel, i, bb)


def _visiveis(pg):
	return pg.evaluate("[...document.querySelectorAll('.pc-tile')].filter((t) => t.offsetParent !== null).map((t) => t.dataset.piece)")


# ---------------------------------------------------------------- Peças
@pytest.mark.parametrize("vp", VPS)
def test_pecas_ecra_filtros_e_alvos(f3, browser, vp):
	url, gui, ids, _, _ = f3
	pg, errs = _abrir(browser, url, vp)
	try:
		assert pg.locator("#board-wrap").evaluate("e => getComputedStyle(e).visibility") == "hidden"
		assert pg.locator("#tab-pecas").is_visible()
		chips = pg.locator("#pc-filtros .pc-chip")
		assert [chips.nth(i).inner_text().split(" · ")[0].strip() for i in range(chips.count())] == \
			["Todas", "Para ir buscar", "Em grupos soltos", "Já no tabuleiro", "À espera", "Reportadas"]   # 2026-12-01: + «Reportadas»
		assert chips.nth(0).inner_text().replace("\xa0", " ").endswith("· 5")
		assert pg.locator("#pc-filtros .pc-dot").count() == 4                       # a legenda das molduras nos filtros
		assert pg.inner_text("#pc-saco-4 h3") == "Saco 4"
		assert sorted(_visiveis(pg)) == sorted(ids[k] for k in ("A", "W", "X", "Y", "Z"))
		f = {ids[k]: pg.get_attribute(f".pc-tile[data-piece='{ids[k]}']", "data-filtro") for k in ("A", "W", "X")}
		assert f == {ids["A"]: "tabuleiro", ids["W"]: "espera", ids["X"]: "grupo"}
		bw = {k: pg.locator(f".pc-tile[data-piece='{ids[k]}']").evaluate("e => getComputedStyle(e).borderTopStyle") for k in ("X", "A")}
		assert bw["X"] == "dashed" and bw["A"] == "solid"
		pg.click("#pc-filtros .pc-chip[data-f='grupo']")
		assert sorted(_visiveis(pg)) == sorted(ids[k] for k in ("X", "Y", "Z"))
		assert "grupo" in pg.inner_text(f".pc-tile[data-piece='{ids['Y']}']")
		assert pg.is_visible("#pc-frase")
		pg.click("#pc-filtros .pc-chip[data-f='buscar']")
		assert _visiveis(pg) == [] and pg.is_visible("#pc-vazio")
		assert "Nada para ir buscar" in pg.inner_text("#pc-vazio")
		pg.click("#pc-filtros .pc-chip[data-f='todas']")
		_alvos_44(pg, "#pc-filtros .pc-chip")
		_alvos_44(pg, ".pc-tile")
		_sem_scroll(pg)
		_sem_proibido(pg.evaluate("document.body.innerText"))
		assert not errs, errs
	finally:
		pg.close()


def test_descartadas_so_em_todas(f3, browser):
	url, gui, ids, _, _ = f3
	assert _post(url, "/api/confirm", {"acao": "discard", "piece": ids["W"]}).get("ok")
	pg, errs = _abrir(browser, url)
	try:
		w = f".pc-tile[data-piece='{ids['W']}']"
		assert pg.get_attribute(w, "data-filtro") == "descartada" and pg.is_visible(w)
		assert "posta de lado" in pg.inner_text(w)
		assert pg.locator(f"{w} .pc-n").evaluate("e => getComputedStyle(e).textDecorationLine") == "line-through"
		for fl in ("buscar", "grupo", "tabuleiro", "espera"):
			pg.click(f"#pc-filtros .pc-chip[data-f='{fl}']")
			assert not pg.is_visible(w), fl
		assert not errs, errs
	finally:
		pg.close()


def test_tocar_numa_peca_abre_o_painel_certo_e_volta(f3, browser):
	url, gui, ids, _, _ = f3
	pg, errs = _abrir(browser, url)
	try:
		pg.click("#pc-filtros .pc-chip[data-f='tabuleiro']")
		pg.click(f".pc-tile[data-piece='{ids['A']}']")                      # posta → painel do lugar (F2), no Montar
		pg.wait_for_selector("#painel[data-kind='peca']", timeout=30_000)
		assert pg.get_attribute("#tabs button[data-tab='montar']", "aria-selected") == "true"
		assert pg.inner_text("#p-voltar").strip() == "Voltar às peças"
		pg.click("#p-voltar")
		pg.wait_for_selector("#tab-pecas.on #pc-lista:not([hidden])")
		assert pg.get_attribute("#pc-lista", "data-f") == "tabuleiro"         # o filtro ficou
		pg.click("#pc-filtros .pc-chip[data-f='espera']")
		pg.click(f".pc-tile[data-piece='{ids['W']}']")                      # solta → painel da peça solta, em Peças
		pg.wait_for_selector("#painel-solta[data-kind='solta']", timeout=30_000)
		assert pg.is_hidden("#pc-lista")
		t = pg.inner_text("#painel-solta")
		assert "Saco 4" in t and "nº 2" in t and "À espera: ainda sem lugar." in t
		pg.wait_for_function("document.querySelector('#ps-peca img').naturalWidth > 0", timeout=30_000)
		assert pg.get_attribute("#ps-voltar", "aria-label") == "Voltar às peças"
		_sem_proibido(t)
		pg.click("#ps-voltar")
		pg.wait_for_selector("#pc-lista:not([hidden])")
		assert pg.get_attribute("#pc-lista", "data-f") == "espera"
		# um tile de um grupo solto: «Ver o grupo» leva ao grupo
		pg.click("#pc-filtros .pc-chip[data-f='grupo']")
		pg.click(f".pc-tile[data-piece='{ids['X']}']")
		pg.wait_for_selector("#ps-grupo", timeout=30_000)
		pg.click("#ps-grupo")
		pg.wait_for_function(f"S.grupoSel === {json.dumps(ids['G1'])}", timeout=30_000)
		assert pg.get_attribute("#vista-grupos", "aria-pressed") == "true"
		assert not errs, errs
	finally:
		pg.close()


def test_voltar_as_pecas_repoe_o_scroll(f3, browser):
	url, gui, ids, _, _ = f3
	pg, errs = _abrir(browser, url, (1366, 400))
	try:
		pg.evaluate("document.querySelector('#pc-blocos').style.paddingTop = '900px'")   # dá scroll ao separador
		pg.evaluate(f"document.querySelector(\".pc-tile[data-piece='{ids['W']}']\").scrollIntoView({{block: 'center'}})")
		y0 = pg.evaluate("document.querySelector('#tab-pecas').scrollTop")
		assert y0 > 100
		pg.evaluate(f"abrirPeca({json.dumps(ids['W'])})")
		pg.wait_for_selector("#painel-solta[data-kind='solta']", timeout=30_000)
		pg.click("#ps-voltar")
		pg.wait_for_selector("#pc-lista:not([hidden])")
		assert abs(pg.evaluate("document.querySelector('#tab-pecas').scrollTop") - y0) <= 2
		assert not errs, errs
	finally:
		pg.close()


def test_descartar_com_confirmacao_e_desfazer(f3, browser):
	url, gui, ids, _, _ = f3
	w = ids["W"]
	pg, errs = _abrir(browser, url)
	try:
		pg.click(f".pc-tile[data-piece='{w}']")
		pg.wait_for_selector("#painel-solta[data-kind='solta']", timeout=30_000)
		pg.click("#ps-mais > summary")
		pg.click("#ps-descartar")
		pg.wait_for_selector("#ps-confirmar")
		assert gui.pr.piece(w).estado == "solta"                               # nada gravado antes de confirmar
		pg.click("#ps-descartar-nao")
		assert pg.locator("#ps-confirmar").count() == 0 and gui.pr.piece(w).estado == "solta"
		if not pg.locator("#ps-mais").evaluate("e => e.open"):
			pg.click("#ps-mais > summary")
		pg.click("#ps-descartar")
		pg.click("#ps-descartar-sim")
		pg.wait_for_selector("#pc-ultimo-faixa", timeout=30_000)
		pg.wait_for_function("document.querySelector('#painel-solta') && document.querySelector('#painel-solta').dataset.kind === 'descartada'", timeout=30_000)
		assert gui.pr.piece(w).estado == "descartada"
		assert "posta de lado" in pg.inner_text("#pc-ultimo-faixa")
		assert pg.locator("#ps-repor").count() == 1                            # e daqui também se volta atrás
		pg.click("#pc-desfazer")
		pg.wait_for_function("!document.querySelector('#pc-ultimo-faixa')", timeout=30_000)
		pg.wait_for_function("document.querySelector('#painel-solta') && document.querySelector('#painel-solta').dataset.kind === 'solta'", timeout=30_000)
		assert gui.pr.piece(w).estado == "solta"
		evs = [e["action"] for e in gui.pr.events()]
		assert evs.count("piece_undiscarded") == 1
		assert max(i for i, a in enumerate(evs) if a == "piece_undiscarded") > max(i for i, a in enumerate(evs) if a == "piece_discarded")
		assert gui.pr.check_invariants() == []
		assert not errs, errs
	finally:
		pg.close()


def test_miniaturas_so_na_area_visivel_com_1500_pecas(f3, browser):
	"""1500 peças falsas (30 sacos de 50) no ecrã: o desenho leva < 300 ms e só se pedem as miniaturas da área visível
	(com a margem de 300 px do observador), não as 1500."""
	url, gui, ids, _, _ = f3
	pg, errs = _abrir(browser, url)
	pedidos = []
	png1 = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
						 "1f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")
	pg.route(re.compile(r".*/api/pieces/Q\d+\.png.*"), lambda r: (pedidos.append(r.request.url),
																	 r.fulfill(status=200, content_type="image/png", body=png1)))
	try:
		ms = pg.evaluate("""() => {
			const blocos = [];
			for (let b = 0; b < 30; b++) {
				const pecas = [];
				for (let i = 1; i <= 50; i++) pecas.push({ id: `Q${b * 50 + i}`, n: i, estado: "solta", filtro: i % 5 ? "espera" : "buscar",
					estado_txt: "à espera", grupo: null, grupo_n: null, por_confirmar: false, repetida: false, celula: null, scan_id: null });
				blocos.push({ id: `saco-${100 + b}`, lote: 100 + b, titulo: `Saco ${100 + b}`, subtitulo: "50 peças", n: 50, n_buscar: 10, folhas: [], pecas });
			}
			S.pecas = { contagens: { todas: 1500, buscar: 300, grupo: 0, tabuleiro: 0, espera: 1200, descartada: 0 }, blocos };
			S.pecasFiltro = "todas";
			const t0 = performance.now(); renderPecas(); document.body.offsetHeight; return performance.now() - t0;
		}""")
		assert pg.evaluate("document.querySelectorAll('.pc-tile').length") == 1500     # as 5 reais saíram (outro conjunto)
		assert ms < 300, ms
		pg.wait_for_function("document.querySelectorAll('.pc-tile img[src]').length > 0", timeout=10_000)
		perto = pg.evaluate("""() => { const r = document.querySelector('#tab-pecas').getBoundingClientRect();
			return [...document.querySelectorAll('.pc-tile img')].filter((im) => { const b = im.getBoundingClientRect();
				return b.bottom >= r.top - 300 && b.top <= r.bottom + 300; }).length; }""")
		pg.wait_for_function(f"document.querySelectorAll('.pc-tile img[src]').length >= {perto}", timeout=15_000)
		assert 0 < len(set(pedidos)) <= perto < 300, (len(set(pedidos)), perto)
		# depois de descer, chegam as do sítio novo e não as do resto
		pg.evaluate("document.querySelector('#tab-pecas').scrollTop = 20000")
		pg.wait_for_function(f"document.querySelectorAll('.pc-tile img[src]').length > {perto}", timeout=15_000)
		assert len(set(pedidos)) < 2 * perto + 50 < 1500
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- lupa → peça solta (backlog P0980)
def test_lupa_numa_peca_solta_abre_o_painel_com_imagem(f3, browser):
	url, gui, ids, _, _ = f3
	pg, errs = _abrir(browser, url, tab=None)
	try:
		pg.evaluate(f"findPiece({json.dumps(ids['W'])})")
		pg.wait_for_selector("#tab-montar #painel-solta[data-kind='solta']", timeout=30_000)
		pg.wait_for_function("document.querySelector('#ps-peca img').naturalWidth > 0", timeout=30_000)
		assert pg.is_visible("#lupa-res[data-kind='peca']")
		assert pg.get_attribute("#ps-voltar", "aria-label") == "Voltar à fila"
		pg.click("#ps-voltar")
		assert pg.locator("#painel-solta").count() == 0
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- Importar scan
@pytest.mark.parametrize("vp", VPS)
def test_importar_ecra(f3, browser, vp):
	url, gui, ids, _, _ = f3
	pg, errs = _abrir(browser, url, vp, tab="importar")
	try:
		assert pg.inner_text("#tab-importar h2.imp-titulo") == "Junta um saco novo"
		assert pg.locator(".imp-passo").count() == 3
		assert pg.input_value("#imp-lote") == "5"                                # o seguinte ao saco 4
		assert pg.inner_text("#imp-nota") == "o seguinte ao último"
		assert pg.locator(".imp-regras li").count() == 3 and pg.locator(".imp-regras svg").count() == 3
		assert pg.is_disabled("#imp-go")                                       # sem ficheiros
		pg.click("#imp-mais-1")
		assert pg.input_value("#imp-lote") == "6" and pg.inner_text("#imp-nota") == ""
		pg.click("#imp-menos"); pg.click("#imp-menos")
		assert pg.input_value("#imp-lote") == "4" and "já existe" in pg.inner_text("#imp-nota")
		for sel in ("#imp-menos", "#imp-mais-1", "#imp-go", "#imp-mais > summary", "#tabs button"):
			_alvos_44(pg, sel)
		assert pg.locator("#imp-go").bounding_box()["height"] >= 56 - 0.5
		if vp[0] <= 430:                                                         # os desenhos descem para baixo dos passos
			assert pg.locator(".imp-regras").bounding_box()["y"] > pg.locator("#imp-p3").bounding_box()["y"]
		_sem_scroll(pg)
		_sem_proibido(pg.evaluate("document.body.innerText"))
		assert not errs, errs
	finally:
		pg.close()


def test_importar_dois_ficheiros_fila_e_fim(f3, browser):
	url, gui, ids, tmp, porta = f3
	a = _scan(tmp / "a.png", 2, seed=1)
	b = _scan(tmp / "b.png", 1, seed=2)
	c = _scan(tmp / "c.png", 1, seed=3)
	pg, errs = _abrir(browser, url, tab="importar")
	try:
		pg.set_input_files("#imp-file", [a, b])
		assert pg.locator("#imp-ficheiros li").count() == 2
		assert not pg.is_disabled("#imp-go")
		pg.click("#imp-go")
		pg.wait_for_selector("#imp-fila li[data-job]", timeout=15_000)
		j1 = pg.get_attribute("#imp-fila li[data-job]", "data-job")
		assert "Saco 5" in pg.inner_text(f"#imp-fila li[data-job='{j1}']")
		assert pg.locator("#imp-ficheiros li").count() == 0
		# um segundo saco enquanto o primeiro corre: fica na fila, cancela-se e repete-se
		pg.wait_for_function("document.querySelector('#imp-lote').value === '6'", timeout=15_000)
		pg.set_input_files("#imp-file", [c])
		pg.click("#imp-go")
		pg.wait_for_selector("#imp-fila li[data-estado='em_fila']", timeout=15_000)
		j2 = pg.get_attribute("#imp-fila li[data-estado='em_fila']", "data-job")
		pg.click(f"#imp-fila li[data-job='{j2}'] button[data-acao='cancelar']")
		pg.wait_for_selector(f"#imp-fila li[data-job='{j2}'][data-estado='cancelado']", timeout=15_000)
		pg.click(f"#imp-fila li[data-job='{j2}'] button[data-acao='repetir']")
		pg.wait_for_selector(f"#imp-fila li[data-job='{j2}']:not([data-estado='cancelado'])", timeout=15_000)
		assert pg.get_attribute(f"#imp-fila li[data-job='{j1}']", "data-estado") == "a_correr"
		assert "a importar a folha 1 de 2" in pg.inner_text(f"#imp-fila li[data-job='{j1}']")
		porta.set()                                                               # os trabalhos avançam
		pg.wait_for_selector(f"#imp-fila li[data-job='{j1}'][data-estado='concluido']", timeout=120_000)
		assert "folhas 2/2" in pg.inner_text(f"#imp-fila li[data-job='{j1}']")
		pg.wait_for_selector(f"#imp-fila li[data-job='{j2}'][data-estado='concluido']", timeout=120_000)
		pg.wait_for_selector("#imp-fim [data-estado='concluido']", timeout=30_000)
		t = pg.inner_text("#imp-fim-txt")
		assert re.match(r"Encontrei \d+ peças? no saco 6", t), t
		_sem_proibido(pg.evaluate("document.body.innerText"))
		pg.click("#imp-ver-saco")
		pg.wait_for_selector("#tab-pecas.on #pc-saco-6", timeout=30_000)
		assert pg.get_attribute("#pc-lista", "data-f") == "todas"
		assert pg.locator("#pc-saco-5").count() == 1
		assert {gui.pr.piece(p).lote for p in gui.pr.pieces if gui.pr.piece(p).lote in (5, 6)} == {5, 6}
		assert not errs, errs
	finally:
		pg.close()
