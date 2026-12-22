"""Montar no telemóvel (ronda 2026-12-01, ``privado/prompts/2026-12-01-telemovel-montar.md``), escrito ANTES do código.

A 390 × 844 e a 360 × 740, sem scroll, ao mesmo tempo: (1) o menu, (2) o tabuleiro, (3) a imagem da peça sugerida e
(4) os botões do cartão, com o cartão de cada tipo: gémea (projeto de ``test_gui_novo``), «ainda sem peças ao lado»
(«Colocar aqui» / «Não pertence aqui»), pelo encaixe com uma vizinha, «a testar», rotação ambígua (três botões) e grupo
(com a confirmação depois de «Encaixa»). «Visível» = dentro da janela e o centro não tapado (``elementFromPoint``).

Também: a lupa só abre ao tocar e fecha depois de procurar; o comutador «Peça a peça | Grupos soltos» é um ícone; a
legenda começa escondida e a escolha fica no aparelho; ▲ abre o cartão inteiro e ▼ volta à faixa; os separadores estão no
menu. **No PC nada muda:** a caixa de cada elemento visível do ecrã Montar a 1366 × 768 é igual à referência tirada com o
código de antes (``tests/data/telemovel_pc_1366.json``; ``PPF_GERAR_REF=1`` volta a escrevê-la).
"""
import copy
import json
import os
import pathlib

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("httpx")
pytest.importorskip("playwright.sync_api")

from src.interface import server as SV  # noqa: E402
from test_gui_novo import base, guarda, browser, _serve  # noqa: E402,F401
from test_gui_novo_f4b import gb  # noqa: E402,F401
from test_server_alta import _alta_project  # noqa: E402

TEL = [(390, 844), (360, 740)]
PC = (1366, 768)
REF = pathlib.Path(__file__).parent / "data" / "telemovel_pc_1366.json"
SHOTS = os.environ.get("PPF_SHOTS")           # pasta das capturas (opcional)


def _shot(pg, nome):
	if SHOTS:
		os.makedirs(SHOTS, exist_ok=True)
		pg.screenshot(path=os.path.join(SHOTS, f"{nome}_{pg.viewport_size['width']}.png"))

# a caixa e o elemento do topo no centro; "ok" = dentro da janela e não tapado
VIS = """(sel) => { const e = document.querySelector(sel); if (!e) return { sel, ok: false, porque: 'não existe' };
  const r = e.getBoundingClientRect(), vw = innerWidth, vh = innerHeight;
  if (!r.width || !r.height) return { sel, ok: false, porque: 'sem tamanho' };
  const dentro = r.left >= -0.5 && r.top >= -0.5 && r.right <= vw + 0.5 && r.bottom <= vh + 0.5;
  const t = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
  const ok = dentro && !!t && (t === e || e.contains(t));
  return { sel, ok, porque: ok ? '' : (dentro ? 'tapado por ' + (t ? (t.id || t.className || t.tagName) : '?') : 'fora da janela'),
    r: [r.left, r.top, r.right, r.bottom].map(Math.round) }; }"""
# píxeis do tabuleiro à vista: amostra a cada 4 px do #board-wrap, conta onde o elemento do topo é o SVG
BOARD = """() => { const r = document.querySelector('#board-wrap').getBoundingClientRect(), vw = innerWidth, vh = innerHeight;
  const x0 = Math.max(0, r.left), y0 = Math.max(0, r.top), x1 = Math.min(vw, r.right), y1 = Math.min(vh, r.bottom); let n = 0;
  for (let y = y0 + 2; y < y1; y += 4) for (let x = x0 + 2; x < x1; x += 4) { const e = document.elementFromPoint(x, y); if (e && e.closest('#board')) n++; }
  return n * 16; }"""
SCROLL = """() => ({ pagina: document.documentElement.scrollHeight > innerHeight + 0.5 || document.documentElement.scrollWidth > innerWidth + 0.5,
  painel: (() => { const t = document.querySelector('#tab-montar'); return t.scrollHeight > t.clientHeight + 1; })(),
  janela: scrollY !== 0 })"""
# a disposição do PC: a caixa de cada elemento visível dentro de #app (sem o interior do SVG do tabuleiro), por ordem
DISPOSICAO = """() => { const out = [], vis = (e) => { const s = getComputedStyle(e); return s.display !== 'none' && s.visibility !== 'hidden'; };
  const nome = (e) => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (typeof e.className === 'string' && e.className.trim()
    ? '.' + e.className.trim().split(/\\s+/).filter((c) => !['entra', 'pisca', 'mudou', 'lupa-ult', 'abre'].includes(c)).sort().join('.') : '');
  const andar = (e, cam) => { if (!vis(e)) return; const r = e.getBoundingClientRect(); const c = cam + '>' + nome(e);
    if (r.width > 0 && r.height > 0) out.push([c, Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]);
    if (e.id === 'board' || e.classList.contains('trabalho')) return; for (const k of e.children) andar(k, c); };
  andar(document.querySelector('#app'), ''); return out; }"""


def _wrap(a):
	a = a % 360.0
	return a - 360.0 if a > 180.0 else a


def _alta_env(tmp_path, ambig):
	"""Cartão pelo encaixe com uma vizinha (``uma_vizinha``) em (2, 3); com ``ambig`` a 2.ª rotação quase tão boa."""
	pr, ids = _alta_project(tmp_path)
	gui = SV.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	d = copy.deepcopy(gui.holes_json(wait=True))
	h = next(x for x in d["buracos"] if x["cell"] == [2, 3])
	c0 = h["candidatas"][0]
	if ambig:
		c0.update(rot_ambigua=True, theta_alt=_wrap(c0["theta_deg"] + 180.0), margem_rot=1.05)
	h.update(confianca="media", sugestao="uma_vizinha", margem=1.8, atribuida=c0["piece"])
	for x in d["buracos"]:
		if x is not h:
			x["sugestao"] = None
	gui._holes = (gui._holes[0], d)
	gui.holes_json = lambda wait=False: d
	gui.especular = lambda body, wait_s=0.0: {"estado": "sem"}
	url, server, th = _serve(gui)
	return url, server, th


@pytest.fixture
def buraco(tmp_path):
	url, server, th = _alta_env(tmp_path, ambig=False)
	yield url
	server.should_exit = True
	th.join(10)


@pytest.fixture
def ambigua(tmp_path):
	url, server, th = _alta_env(tmp_path, ambig=True)
	yield url
	server.should_exit = True
	th.join(10)


def _abrir(browser, url, vp, sel="#tab-montar .card[data-piece]"):
	pg = browser.new_page(viewport={"width": vp[0], "height": vp[1]}, has_touch=vp[0] < 900, is_mobile=vp[0] < 900,
							reduced_motion="reduce")          # sem a entrada de 180 ms do cartão (transform) a mexer nas caixas
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	pg.wait_for_selector(sel, timeout=30_000)
	pg.wait_for_function("() => [...document.querySelectorAll('#tab-montar img')].every((i) => !i.getAttribute('src') || i.complete)", timeout=30_000)
	return pg, errs


def _testar(pg):
	"""O mesmo cartão como «a testar» (só a frase e a decisão mudam: é a disposição que se mede)."""
	pg.evaluate("() => { const c = current(); c.decision = 'testar_2a'; c.faixa_txt = 'encaixa nas peças ao lado, mas há outra quase tão boa'; renderMontar(); }")
	pg.wait_for_selector("#tab-montar .card p#m-testar", state="attached", timeout=5_000)


def _quatro(pg, img, botoes, nome=None):
	falhas = [v for v in (pg.evaluate(VIS, s) for s in ("#menu-btn", img, *botoes)) if not v["ok"]]
	assert not falhas, falhas
	sc = pg.evaluate(SCROLL)
	assert not any(sc.values()), sc
	area, vp = pg.evaluate(BOARD), pg.viewport_size
	assert area >= 0.25 * vp["width"] * vp["height"], (area, vp)          # o tabuleiro: ≥ ¼ do ecrã (antes: 29 %/28 % só a caixa)
	if nome:
		_shot(pg, nome)
	return area


# ------------------------------------------------------------ os 4 elementos, cartão de cada tipo
@pytest.mark.parametrize("vp", TEL)
def test_quatro_elementos_gemea(base, browser, vp):
	url, gui, tw = base
	pg, errs = _abrir(browser, url, vp)
	try:
		assert pg.evaluate("() => document.querySelector('#app').hasAttribute('data-compacto')")
		_quatro(pg, "#tab-montar .card .pimg", ("#b-encaixa", "#b-nao"), "gemea")
		# o resto está atrás do ▲: nada de «Porquê?», «Saltar», confiança nem «A seguir» na faixa
		for sel in ("#b-porque", "#b-saltar", "#tab-montar .conf", "#m-seguir", "#vista-sw", "#legend", "#tabs", "#lupa-b-peca"):
			assert not pg.locator(sel).first.is_visible() if pg.locator(sel).count() else True, sel
		assert not errs, errs
	finally:
		pg.close()


@pytest.mark.parametrize("vp", TEL)
def test_quatro_elementos_guardar(guarda, browser, vp):
	url, gui, tw, dec = guarda
	pg, errs = _abrir(browser, url, vp, "#tab-montar .card[data-tipo='guardar']")
	try:
		_quatro(pg, "#tab-montar .card .pimg", ("#b-guardar", "#b-nao"), "guardar")
		assert "Colocar aqui" in pg.inner_text("#b-guardar") and "Não pertence aqui" in pg.inner_text("#b-nao")
		assert not errs, errs
	finally:
		pg.close()


@pytest.mark.parametrize("vp", TEL)
@pytest.mark.parametrize("testar", [False, True], ids=["uma_vizinha", "a_testar"])
def test_quatro_elementos_buraco(buraco, browser, vp, testar):
	pg, errs = _abrir(browser, buraco, vp)
	try:
		if testar:
			_testar(pg)
		_quatro(pg, "#tab-montar .card .pimg", ("#b-encaixa", "#b-nao"), "a_testar" if testar else "uma_vizinha")
		assert not pg.locator("#tab-montar .card p.small").first.is_visible()        # a frase fica atrás do ▲
		assert not errs, errs
	finally:
		pg.close()


@pytest.mark.parametrize("vp", TEL)
def test_quatro_elementos_rotacao_ambigua(ambigua, browser, vp):
	pg, errs = _abrir(browser, ambigua, vp)
	try:
		pg.wait_for_function("() => [...document.querySelectorAll('#m-orient img')].every((i) => i.complete && i.naturalWidth > 0)", timeout=30_000)
		_quatro(pg, "#m-orient figure:first-child img", ("#b-encaixa", "#b-encaixa-alt", "#b-nao"), "ambigua")
		assert pg.evaluate(VIS, "#m-orient figure:last-child img")["ok"]
		assert pg.inner_text("#b-encaixa").strip() == "Encaixa 1.ª" and pg.inner_text("#b-encaixa-alt").strip() == "Encaixa 2.ª"
		assert not errs, errs
	finally:
		pg.close()


@pytest.mark.parametrize("vp", TEL)
def test_quatro_elementos_grupo(gb, browser, vp):
	url, gui, ids = gb
	pg, errs = _abrir(browser, url, vp, "#tab-montar .card-grupo")
	try:
		pg.wait_for_function("() => { const i = document.querySelector('.grp-cartao-png'); return i && i.complete && i.naturalWidth > 0; }", timeout=30_000)
		_quatro(pg, "#tab-montar .card-grupo .pimg", ("#b-encaixa", "#b-nao"), "grupo")
		pg.click("#b-encaixa")
		pg.wait_for_selector("#m-grupo-confirma", timeout=5_000)
		_quatro(pg, "#tab-montar .card-grupo .pimg", ("#b-grupo-sim", "#b-grupo-cancelar"), "grupo_confirma")
		assert "Confirma na mesa" in pg.inner_text("#m-grupo-confirma")
		assert not errs, errs
	finally:
		pg.close()


# ------------------------------------------------------------ ▲ / ▼, lupa, comutador, legenda, separadores
def test_mais_abre_o_cartao_inteiro_e_volta(base, browser):
	url, gui, tw = base
	pg, errs = _abrir(browser, url, TEL[0])
	try:
		a0 = pg.evaluate(BOARD)
		pg.click("#b-mais-cartao")
		pg.wait_for_function("() => !document.querySelector('#app').hasAttribute('data-compacto')", timeout=5_000)
		assert pg.get_attribute("#b-mais-cartao", "aria-expanded") == "true"
		_shot(pg, "cartao_inteiro")
		for sel in ("#b-porque", "#b-saltar", "#tab-montar .conf"):
			pg.locator(sel).scroll_into_view_if_needed()
			assert pg.locator(sel).is_visible(), sel
		pg.click("#b-mais-cartao")
		pg.wait_for_function("() => document.querySelector('#app').hasAttribute('data-compacto')", timeout=5_000)
		assert pg.evaluate(BOARD) == a0
		assert not errs, errs
	finally:
		pg.close()


CAIXAS = """() => { const r = (s) => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect();
	return { l: b.left, t: b.top, r: b.right, b: b.bottom, w: b.width, h: b.height }; };
	return { n: document.querySelectorAll('#b-localizar').length, loc: r('#b-localizar'), mais: r('#b-mais-cartao') }; }"""


@pytest.mark.parametrize("vp", TEL)
def test_localizar_ao_lado_da_seta_na_faixa_e_por_baixo_no_cartao_aberto(base, browser, vp):
	"""Telemóvel: na faixa o «localizar» fica à esquerda do ▲, na mesma linha; no cartão aberto fica logo por baixo do ▼,
	encostado e na mesma coluna à direita; em ambos os casos há um só «localizar»."""
	url, gui, tw = base
	pg, errs = _abrir(browser, url, vp)
	try:
		c = pg.evaluate(CAIXAS)
		assert c["n"] == 1 and c["loc"] and c["mais"], c
		assert abs((c["loc"]["t"] + c["loc"]["b"]) / 2 - (c["mais"]["t"] + c["mais"]["b"]) / 2) <= 1.5, c       # mesma linha
		assert c["loc"]["r"] <= c["mais"]["l"] + 0.5 and c["mais"]["l"] - c["loc"]["r"] <= 12, c                   # à esquerda, encostado
		assert pg.evaluate(VIS, "#b-localizar")["ok"]
		pg.click("#b-mais-cartao")
		pg.wait_for_function("() => !document.querySelector('#app').hasAttribute('data-compacto')", timeout=5_000)
		c = pg.evaluate(CAIXAS)
		assert c["n"] == 1 and c["loc"] and c["mais"], c
		assert abs(c["loc"]["t"] - c["mais"]["b"]) <= 1.5, c                                                        # logo por baixo, encostado
		assert abs(c["loc"]["r"] - c["mais"]["r"]) <= 1.5, c                                                        # mesma coluna à direita
		assert pg.locator("#tab-montar .where-row #b-localizar").count() == 0                                       # não há outro na linha do lugar
		_shot(pg, "localizar_aberto")
		assert not errs, errs
	finally:
		pg.close()


def test_localizar_no_pc_fica_na_linha_do_lugar(base, browser):
	url, gui, tw = base
	pg, errs = _abrir(browser, url, PC)
	try:
		assert pg.locator("#b-localizar").count() == 1
		assert pg.locator("#tab-montar .where-row #b-localizar").count() == 1
		assert not errs, errs
	finally:
		pg.close()


def test_lupa_so_ao_tocar_e_fecha_depois(base, browser):
	url, gui, tw = base
	pg, errs = _abrir(browser, url, TEL[0])
	try:
		assert not pg.locator("#lupa-q-peca").is_visible() and not pg.locator("#lupa-b-pos").is_visible()
		pg.click("#lupa-tel")
		pg.wait_for_selector("#lupa-q-peca", state="visible", timeout=5_000)
		assert pg.evaluate("() => document.activeElement && document.activeElement.id") == "lupa-q-peca"
		for sel in ("#lupa-b-peca", "#lupa-b-pos", "#lupa-q-peca"):
			assert pg.evaluate(VIS, sel)["ok"], sel
		_shot(pg, "lupa_aberta")
		box = pg.locator("#lupa-c-peca").bounding_box()
		assert box["y"] + box["height"] <= 844 * 0.45          # no topo: o teclado virtual (metade de baixo) não a tapa
		pg.click("#lupa-b-pos")
		pg.fill("#lupa-q-pos", "1 1")
		pg.press("#lupa-q-pos", "Enter")
		pg.wait_for_selector("#lupa-q-pos", state="hidden", timeout=10_000)
		assert not pg.locator("#lupa-b-peca").is_visible()
		assert pg.get_attribute("#lupa-tel", "aria-expanded") == "false"
		assert not errs, errs
	finally:
		pg.close()


def test_comutador_grupos_e_um_icone(base, browser):
	url, gui, tw = base
	pg, errs = _abrir(browser, url, TEL[0])
	try:
		assert not pg.locator("#vista-sw").is_visible()
		assert pg.evaluate(VIS, "#vista-tel")["ok"]
		assert pg.get_attribute("#vista-tel", "aria-pressed") == "false"
		pg.click("#vista-tel")
		pg.wait_for_selector("#tab-montar [data-vista='grupos']", timeout=10_000)
		assert pg.get_attribute("#vista-tel", "aria-pressed") == "true"
		assert not pg.locator("#vista-sw").is_visible()
		pg.click("#vista-tel")
		pg.wait_for_selector("#tab-montar .card[data-piece]", timeout=10_000)
		assert pg.get_attribute("#vista-tel", "aria-pressed") == "false"
		assert not errs, errs
	finally:
		pg.close()


def test_legenda_escondida_e_guardada_no_aparelho(base, browser):
	url, gui, tw = base
	ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
	pg = ctx.new_page()
	try:
		pg.goto(url + "/")
		pg.wait_for_selector("#tab-montar .card[data-piece]", timeout=60_000)
		assert not pg.locator("#legend").is_visible()
		assert pg.get_attribute("#lg-btn", "aria-pressed") == "false" and pg.evaluate(VIS, "#lg-btn")["ok"]
		pg.click("#lg-btn")
		pg.wait_for_selector("#legend", state="visible", timeout=5_000)
		assert pg.get_attribute("#lg-btn", "aria-pressed") == "true"
		_shot(pg, "legenda")
		pg.reload()
		pg.wait_for_selector("#tab-montar .card[data-piece]", timeout=60_000)
		assert pg.locator("#legend").is_visible()                          # a escolha ficou neste aparelho
		pg.click("#lg-btn")
		pg.wait_for_selector("#legend", state="hidden", timeout=5_000)
		pg.reload()
		pg.wait_for_selector("#tab-montar .card[data-piece]", timeout=60_000)
		assert not pg.locator("#legend").is_visible()
	finally:
		ctx.close()


def test_separadores_no_menu(base, browser):
	url, gui, tw = base
	pg, errs = _abrir(browser, url, TEL[0])
	try:
		assert not pg.locator("#tabs").is_visible()
		assert pg.inner_text("#tab-atual").strip() == "Montar"
		pg.click("#menu-btn")
		for t in ("montar", "testar", "pecas", "importar"):
			assert pg.locator(f"#m-tabs [data-tab='{t}']").is_visible(), t
		assert pg.get_attribute("#m-tabs [data-tab='montar']", "aria-current") == "page"
		_shot(pg, "menu")
		pg.click("#m-tabs [data-tab='pecas']")
		pg.wait_for_selector("#tab-pecas.on", timeout=10_000)
		assert pg.locator("#menu").is_hidden() and pg.inner_text("#tab-atual").strip() == "Peças"
		pg.click("#menu-btn")
		pg.click("#m-tabs [data-tab='montar']")
		pg.wait_for_selector("#tab-montar.on .card[data-piece]", timeout=10_000)
		_quatro(pg, "#tab-montar .card .pimg", ("#b-encaixa", "#b-nao"))
		assert not errs, errs
	finally:
		pg.close()


# ------------------------------------------------------------ no PC nada muda
def _disp_pc(browser, url, sel, depois=None):
	pg, errs = _abrir(browser, url, PC, sel)
	try:
		if depois:
			depois(pg)
		pg.wait_for_function("() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true))))")
		return pg.evaluate(DISPOSICAO)
	finally:
		pg.close()


def _comparar(nome, disp):
	if os.environ.get("PPF_GERAR_REF"):
		ref = json.loads(REF.read_text(encoding="utf-8")) if REF.exists() else {}
		ref[nome] = disp
		REF.write_text(json.dumps(ref, ensure_ascii=False, indent=0), encoding="utf-8")
		return
	ref = json.loads(REF.read_text(encoding="utf-8"))[nome]
	antes = [x for x in disp if not any(n in x[0] for n in ENTRARAM_DEPOIS)]
	if len(antes) < len(disp) or _marca(disp) != _marca(ref):
		# o que entrou de propósito empurra o resto, e com outras letras (Linux) as larguras dos textos mudam: aí só se
		# compara que os elementos são os mesmos, pela mesma ordem
		disp = antes
		assert [x[0] for x in disp] == [x[0] for x in ref], sorted(set(x[0] for x in disp) ^ set(x[0] for x in ref))[:6]
		return
	assert [tuple(x) for x in disp] == [tuple(x) for x in ref], next(
		((a, b) for a, b in zip(disp, ref) if list(a) != list(b)), (len(disp), len(ref)))


ENTRARAM_DEPOIS = ("#m-so-encaixe-lab",)          # pedidos pelo Tiago depois da referência: «Só onde já há peças ao lado» (2026-12-15)


def _marca(disp):
	"""A caixa do nome do programa no topo: só depende das letras do aparelho (a referência foi tirada em Windows)."""
	return next(tuple(x[1:]) for x in disp if x[0].endswith(">div.brand"))


def test_pc_igual_gemea(base, browser):
	_comparar("gemea", _disp_pc(browser, base[0], "#tab-montar .card[data-piece]"))


def test_pc_igual_guardar(guarda, browser):
	_comparar("guardar", _disp_pc(browser, guarda[0], "#tab-montar .card[data-tipo='guardar']"))


def test_pc_igual_buraco_a_testar(buraco, browser):
	_comparar("a_testar", _disp_pc(browser, buraco, "#tab-montar .card[data-piece]", _testar))


def test_pc_igual_rotacao_ambigua(ambigua, browser):
	_comparar("ambigua", _disp_pc(browser, ambigua, "#tab-montar .card[data-piece]",
		lambda pg: pg.wait_for_function("() => [...document.querySelectorAll('#m-orient img')].every((i) => i.complete && i.naturalWidth > 0)", timeout=30_000)))


def test_pc_igual_grupo(gb, browser):
	_comparar("grupo", _disp_pc(browser, gb[0], "#tab-montar .card-grupo",
		lambda pg: pg.wait_for_function("() => { const i = document.querySelector('.grp-cartao-png'); return i && i.complete && i.naturalWidth > 0; }", timeout=30_000)))


@pytest.mark.parametrize("vp", TEL)
def test_aviso_do_fundo_fica_acima_da_faixa(base, browser, vp):
	"""Um aviso em baixo não tapa «Encaixa» / «Não encaixa»: fica logo acima da faixa do cartão."""
	url, gui, tw = base
	pg, errs = _abrir(browser, url, vp)
	try:
		pg.evaluate("toast('Um aviso de teste com texto comprido para ocupar largura no fundo do ecrã', true)")
		pg.wait_for_function("() => { const t = document.querySelector('#toast > div'); return t && t.getBoundingClientRect().height > 0; }", timeout=5_000)
		pg.wait_for_function("""() => { const t = document.querySelector('#toast > div').getBoundingClientRect();
			return t.bottom <= document.querySelector('#panel').getBoundingClientRect().top + 0.5; }""", timeout=5_000)
		_quatro(pg, "#tab-montar .card .pimg", ("#b-encaixa", "#b-nao"))
		assert not errs, errs
	finally:
		pg.close()


# ------------------------------------------------------------ a vista inicial enche o tabuleiro (2026-12-01, decisão do Tiago)
VISTA = """() => { const s = document.querySelector('#board'), r = s.getBoundingClientRect(), v = S.vb;
	return { asp_ecra: r.height / r.width, asp_vista: v.h / v.w, y: v.y, h: v.h, bh: boardH() }; }"""


@pytest.mark.parametrize("vp", TEL + [(1366, 768)])
def test_vista_inicial_sem_faixa_vazia(base, browser, vp):
	"""A vista tem a proporção do próprio tabuleiro no ecrã (antes ficava a do 1.º cálculo, feito antes de a faixa do cartão
	assentar, e o SVG punha uma faixa vazia por cima) e, com o tabuleiro mais alto do que a vista, não sai dele."""
	url, gui, tw = base
	pg, errs = _abrir(browser, url, vp)
	try:
		pg.wait_for_function(f"() => {{ const v = ({VISTA})(); return Math.abs(v.asp_vista / v.asp_ecra - 1) < 0.02; }}", timeout=5_000)
		v = pg.evaluate(VISTA)
		if v["h"] < v["bh"]:
			assert v["y"] >= -1e-6 and v["y"] + v["h"] <= v["bh"] + 1e-6, v
		assert not errs, errs
	finally:
		pg.close()
