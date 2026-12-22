"""Ajustes da GUI nova pedidos pelo Tiago (2026-12-01, ``privado/prompts/2026-12-01-gui-ajustes.md``), pontos 2 a 5 (o ponto 1,
arrastar o grupo escolhido sem «Mover», está em ``tests/test_gui_novo_f4.py``):

2. o X do grupo solto tem tamanho fixo em relação à peça num intervalo de zoom, esconde-se abaixo dele e nunca tapa a peça;
3. «Peças»: a barra dos filtros fica à vista ao fazer scroll (1366 × 768 e 390 × 844);
4. «Peças»: filtro «Reportadas» e, no painel da peça, «Fechar» / «Eliminar» do report com «Desfazer» (o mesmo pedido do
   Diagnóstico › Problemas reportados);
5. desfazer de vários passos: Ctrl+Z repete para trás, o histórico (botão ao lado da procura) com a hora e «Voltar até
   aqui» com confirmação; uma ação sem inverso trava o recuo para trás dela; um recuo que falha a meio pára e diz o passo.

Playwright (Chromium headless, ``slow``) sobre o projeto sintético de ``tests/test_server_grupos.py`` (grelha 4 × 6; A
colocada em (2,3), W solta, G1 = X com lugar provável (2,4), G2 = Y + Z)."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from src.projeto import reports as RP  # noqa: E402
from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_f4 import gr, _abrir, _post, _mostrar, _grupo_api, _espiar, _movers  # noqa: E402,F401
from test_gui_novo_f3 import f3  # noqa: E402,F401
from test_gui_novo_f3 import _abrir as _abrir_pecas  # noqa: E402

VPS = [(1366, 768), (390, 844)]
SEL = "#lyr-grupos [data-grupo='%s']"


def _escolher_g(pg, gid):
	pg.evaluate("(gid) => escolherGrupo(gid)", gid)
	pg.wait_for_selector("#g-barra", timeout=10_000)


def _zoom_px(pg, cpx, l=2, c=4):
	"""Vista centrada em (l, c) com ``cpx`` px de ecrã por célula."""
	pg.evaluate("""([cpx, l, c]) => { const r = svgRect(), w = r.width / cpx, h = w * r.height / r.width;
		setView({ x: c - 0.5 - w / 2, y: (l - 0.5) * S.hr - h / 2, w }, true); }""", [cpx, l, c])
	pg.wait_for_function("(k) => Math.abs(pxPerCell() - k) < 0.5", arg=cpx, timeout=5_000)


# ---------------------------------------------------------------- 2: o X do grupo
@pytest.mark.parametrize("vp", VPS)
def test_x_segue_a_peca_esconde_se_longe_e_nunca_tapa_o_grupo(gr, browser, vp):
	url, gui, ids = gr
	g1 = ids["G1"]                                                     # mostrado no lugar provável (2,4)
	pg, errs = _abrir(browser, url, vp=vp)
	try:
		_escolher_g(pg, g1)
		pg.wait_for_selector("#g-x", state="attached", timeout=10_000)
		medidas = {}
		# o tabuleiro sintético tem 6 colunas e a vista vai até 3 tabuleiros: a 1366 px a célula não desce de ≈ 55 px
		cmin = pg.evaluate("svgRect().width / (S.cols * 3)")
		for cpx in (40, 60, 90, 120, 200):
			if cpx < cmin + 1:
				continue
			_zoom_px(pg, cpx)
			m = pg.evaluate("""() => { const x = document.querySelector('#g-x'), v = x.querySelector('.grupo-x-ver'), t = x.querySelector('.grupo-x-toque');
				const r = svgRect(), k = r.width / S.vb.w, X = (u) => r.left + (u - S.vb.x) * k, Y = (u) => r.top + (u - S.vb.y) * k;
				const g = grupo(S.grupoSel), ls = g.footprint.map((p) => p[0]), cs = g.footprint.map((p) => p[1]);
				const bv = v.getBoundingClientRect(), bt = t.getBoundingClientRect();
				return { longe: x.classList.contains('longe'), visivel: getComputedStyle(x).display !== 'none', rv: bv.width / 2, rt: bt.width / 2,
					v: [bv.left, bv.top, bv.right, bv.bottom], t: [bt.left, bt.top, bt.right, bt.bottom],
					g: [X(Math.min(...cs) - 1), Y((Math.min(...ls) - 1) * S.hr), X(Math.max(...cs)), Y(Math.max(...ls) * S.hr)],
					folga: 0.22 * k }; }""")
			medidas[cpx] = m
			if cpx == 40:
				assert m["longe"] and not m["visivel"], (vp, cpx, m)       # raio 0,2 × 40 = 8 px < 10: escondido, como a etiqueta «solto»
				continue
			assert not m["longe"] and m["visivel"], (vp, cpx, m)
			assert abs(m["rv"] - min(0.2 * cpx, 24)) < 1.0, (vp, cpx, m)    # segue a peça até ao máximo de 24 px
			assert m["rt"] >= 16 - 0.5, (vp, cpx, m)                         # alvo de toque com pelo menos 32 px
			# nem o X nem o círculo de toque entram no retângulo do grupo alargado pela saliência das peças (0,22 da célula)
			gx0, gy0 = m["g"][0] - m["folga"], m["g"][1] - m["folga"]
			for caixa in (m["v"], m["t"]):
				assert caixa[2] <= gx0 + 1 or caixa[3] <= gy0 + 1, (vp, cpx, caixa, m["g"])
		assert vp[0] > 1000 or 40 in medidas                               # a 390 px vê-se o X escondido
		assert medidas[60]["rv"] < medidas[90]["rv"] < medidas[120]["rv"]  # tamanho fixo em relação à peça
		assert abs(medidas[200]["rv"] - 24) < 1.0                          # acima do intervalo fica no máximo
		# continua a tirar o grupo do tabuleiro
		_zoom_px(pg, 120)
		pg.locator("#g-x").click()
		pg.wait_for_function("(gid) => !!grupo(gid) && !grupo(gid).mostrado && !S.busy", arg=g1, timeout=15_000)
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- 3: a barra dos filtros à vista
@pytest.mark.parametrize("vp", VPS)
def test_barra_dos_filtros_fica_a_vista_ao_fazer_scroll(f3, browser, vp):
	url, gui, ids, _, _ = f3
	pg, errs = _abrir_pecas(browser, url, vp)
	try:
		pg.evaluate("document.querySelector('#pc-blocos').style.paddingBottom = '3000px'")   # dá scroll ao separador
		topo0 = pg.evaluate("document.querySelector('#pc-filtros').getBoundingClientRect().top")
		pg.evaluate("document.querySelector('#tab-pecas').scrollTop = 1500")
		pg.wait_for_function("document.querySelector('#tab-pecas').scrollTop > 1000", timeout=5_000)
		r = pg.evaluate("""() => { const t = document.querySelector('#tab-pecas').getBoundingClientRect(), f = document.querySelector('#pc-filtros').getBoundingClientRect();
			const chip = document.querySelector('#pc-filtros .pc-chip[data-f="reportada"]');
			chip.scrollIntoView({ block: 'nearest', inline: 'nearest' });
			const c = chip.getBoundingClientRect();
			const e = document.elementFromPoint(c.left + c.width / 2, c.top + c.height / 2);
			return { tab: t.top, top: f.top, bottom: f.bottom, por_cima: !!e && !!e.closest('#pc-filtros') }; }""")
		assert r["top"] >= r["tab"] - 1 and r["top"] <= r["tab"] + 2, (vp, r, topo0)     # colada ao topo do separador
		assert r["por_cima"], (vp, r)                                                    # e nada a tapa
		if vp[0] < 900:                                                                    # no telemóvel: uma só linha (decisão do Tiago)
			chips = pg.evaluate("[...document.querySelectorAll('#pc-filtros .pc-chip')].map(c => Math.round(c.getBoundingClientRect().top))")
			assert len(set(chips)) == 1, (vp, chips)
		pg.click("#pc-filtros .pc-chip[data-f='tabuleiro']")                              # e funciona lá em cima
		assert pg.get_attribute("#pc-lista", "data-f") == "tabuleiro"
		assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- 4: «Reportadas», fechar / eliminar com desfazer
def _reportar(url, piece, cell=None, texto="teste"):
	st, r = _post(url, "/api/report", {"piece": piece, "cell": cell, "tipo": "mal_lida", "texto": texto, "vista": "teste"})
	assert st == 200, r
	return r["id"]


def _estado(gui, rid):
	return next(r for r in RP.read_reports(gui.pr) if r["id"] == rid)["estado"]


@pytest.mark.parametrize("vp", VPS)
def test_filtro_reportadas_e_fechar_eliminar_com_desfazer(f3, browser, vp):
	url, gui, ids, _, _ = f3
	rw = _reportar(url, ids["W"])                                       # solta
	ra = _reportar(url, ids["A"], [2, 3])                               # posta no tabuleiro
	pg, errs = _abrir_pecas(browser, url, vp)
	reqs = _espiar(pg)
	try:
		chip = pg.locator("#pc-filtros .pc-chip[data-f='reportada']")
		assert chip.inner_text().strip().endswith("Reportadas · 2")
		chip.click()
		vis = pg.evaluate("[...document.querySelectorAll('#pc-lista .pc-tile')].filter((e) => e.offsetParent !== null).map((e) => e.dataset.piece).sort()")
		assert vis == sorted([ids["W"], ids["A"]])
		assert pg.locator(f".pc-tile[data-piece='{ids['W']}'] .pc-flag").is_visible()
		# fechar o report da peça solta, no painel dela
		pg.click(f".pc-tile[data-piece='{ids['W']}']")
		pg.wait_for_selector("#painel-solta[data-kind='solta']", timeout=30_000)
		pg.click(f"[data-report='{rw}'] button[data-acao='close']")
		pg.wait_for_selector("#pc-ultimo-faixa", timeout=30_000)
		assert _estado(gui, rw) == "fechado"
		est = [json.loads(b) for m, u, b in reqs if u.endswith(f"/api/report/{rw}/estado")]
		assert est[-1]["acao"] == "close"                                  # o mesmo pedido do Diagnóstico
		pg.wait_for_function(f"!document.querySelector(\"[data-report='{rw}']\")", timeout=15_000)
		pg.click("#pc-desfazer")
		pg.wait_for_function(f"!!document.querySelector(\"[data-report='{rw}']\")", timeout=15_000)
		assert _estado(gui, rw) == "aberto"
		assert [json.loads(b) for m, u, b in reqs if u.endswith(f"/api/report/{rw}/estado")][-1]["acao"] == "reopen"
		# eliminar o report da peça posta, no painel do lugar
		pg.click("#ps-voltar")
		pg.click(f".pc-tile[data-piece='{ids['A']}']")
		pg.wait_for_selector(f"#painel [data-report='{ra}']", timeout=30_000)
		pg.click(f"#painel [data-report='{ra}'] button[data-acao='delete']")
		pg.wait_for_selector("#m-ultimo .ultimo-txt", timeout=30_000)
		pg.wait_for_function("!S.busy", timeout=30_000)
		assert _estado(gui, ra) == "eliminado"
		pg.keyboard.press("Control+z")
		pg.wait_for_function(f"!!document.querySelector(\"#painel [data-report='{ra}']\")", timeout=15_000)
		assert _estado(gui, ra) == "aberto"
		# de volta a «Peças»: o filtro segue os reports (fechar tira a peça da lista)
		pg.click("#p-voltar")
		pg.wait_for_selector("#pc-lista:not([hidden])", timeout=10_000)
		assert _post(url, f"/api/report/{rw}/estado", {"acao": "close", "nota": "teste"})[0] == 200
		pg.wait_for_function("document.querySelector(\"#pc-filtros .pc-chip[data-f='reportada']\").innerText.trim().endsWith('Reportadas · 1')", timeout=15_000)
		assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- 5: desfazer de vários passos
def _tres_acoes(pg, url, ids):
	"""Pré-visualizar G2, movê-lo uma coluna e tirá-lo do tabuleiro, pela GUI (cada uma entra na pilha)."""
	g2 = ids["G2"]
	pg.evaluate("(gid) => mostrarGrupo(gid)", g2)
	pg.wait_for_function("(gid) => !!grupo(gid) && grupo(gid).mostrado && !S.busy", arg=g2, timeout=15_000)
	dc = pg.evaluate("(g) => { for (const d of [1, -1, 2, -2]) if (!motivoNaoCabe(g, 0, d)) return d; return null; }", g2)
	assert dc is not None
	c0 = pg.evaluate("(gid) => grupo(gid).posicao.c0", g2)
	pg.evaluate("([g, d]) => { const p = grupo(g).posicao; return gravarGrupo(g, { l0: p.l0, c0: p.c0 + d, rot: p.rot }, `Grupo de 2 peças movido.`); }", [g2, dc])
	pg.wait_for_function("([g, c]) => grupo(g).posicao.c0 === c && !S.busy", arg=[g2, c0 + dc], timeout=15_000)
	pg.evaluate("(gid) => tirarGrupo(gid)", g2)
	pg.wait_for_function("(gid) => !!grupo(gid) && !grupo(gid).mostrado && !S.busy", arg=g2, timeout=15_000)
	assert pg.evaluate("S.hist.length") == 3
	return c0, dc


@pytest.mark.parametrize("vp", VPS)
def test_ctrl_z_repete_para_tras_e_historico_volta_ate_aqui(gr, browser, vp):
	url, gui, ids = gr
	g2 = ids["G2"]
	pg, errs = _abrir(browser, url, vp=vp)
	try:
		assert pg.locator("#hist-btn .i-history").count() == 1
		assert pg.locator("#hist-btn").bounding_box()["height"] >= 44
		c0, dc = _tres_acoes(pg, url, ids)
		# Ctrl+Z duas vezes: tirar desfeito (volta ao tabuleiro), depois mover desfeito (volta à coluna de antes)
		pg.keyboard.press("Control+z")
		pg.wait_for_function("(gid) => grupo(gid).mostrado && S.hist.length === 2 && !S.busy", arg=g2, timeout=15_000)
		pg.keyboard.press("Control+z")
		pg.wait_for_function("([g, c]) => grupo(g).posicao.c0 === c && S.hist.length === 1 && !S.busy", arg=[g2, c0], timeout=15_000)
		assert _grupo_api(url, g2)["posicao"]["c0"] == c0
		# o histórico: a lista com hora, da mais recente para a mais antiga
		pg.click("#hist-btn")
		pg.wait_for_selector("#historico:not([hidden]) #hist-l", timeout=5_000)
		linhas = pg.evaluate("[...document.querySelectorAll('#hist-l .hist-row')].map((e) => [e.dataset.hist, e.querySelector('.hist-hora').textContent, e.querySelector('.hist-txt').textContent])")
		assert len(linhas) == 2 and linhas[-1][0] == "inicio"
		assert linhas[0][2] == "Grupo de 2 peças no tabuleiro, só para ver." and len(linhas[0][1]) == 5
		# mais duas ações e «Voltar até aqui» na primeira: desfaz as duas posteriores, com confirmação
		pg.click("#hist-fechar")
		pg.evaluate("([g, d]) => { const p = grupo(g).posicao; return gravarGrupo(g, { l0: p.l0, c0: p.c0 + d, rot: p.rot }, `Grupo de 2 peças movido.`); }", [g2, dc])
		pg.wait_for_function("([g, c]) => grupo(g).posicao.c0 === c && !S.busy", arg=[g2, c0 + dc], timeout=15_000)
		pg.evaluate("(gid) => tirarGrupo(gid)", g2)
		pg.wait_for_function("(gid) => !grupo(gid).mostrado && S.hist.length === 3 && !S.busy", arg=g2, timeout=15_000)
		pg.click("#hist-btn")
		primeira = pg.locator("#hist-l .hist-row").nth(2)
		assert primeira.locator(".hist-voltar").get_attribute("data-n") == "2"
		primeira.locator(".hist-voltar").click()
		assert "Desfazer 2 ações, da mais recente para trás?" in pg.inner_text("#hist-conf")
		assert _grupo_api(url, g2)["mostrado"] is False                    # nada antes de confirmar
		pg.click("#hist-sim")
		pg.wait_for_selector("#hist-res", timeout=15_000)
		assert "Desfeitas 2 ações." in pg.inner_text("#hist-res")
		g = _grupo_api(url, g2)
		assert g["mostrado"] and g["posicao"]["c0"] == c0
		assert pg.evaluate("S.hist.length") == 1
		assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
		assert not errs, errs
	finally:
		pg.close()


def test_acao_sem_inverso_trava_o_recuo_com_a_razao(gr, browser):
	"""Uma entrada sem inverso (aqui posta à mão como o «Corrigir recorte» quando o servidor não devolve o inverso) fica
	na lista e trava «Voltar até aqui» para trás dela, e o Ctrl+Z diz porquê."""
	url, gui, ids = gr
	pg, errs = _abrir(browser, url)
	reqs = _espiar(pg)
	try:
		_tres_acoes(pg, url, ids)
		pg.evaluate("S.undo = { painel: true, tipo: 'recorte', msg: 'Recorte de saco 4 · nº 2 guardado.', inversa: null, razao: \"o servidor não disse como repor o recorte de antes.\" }")
		n0 = len([1 for m, u, b in reqs if m == "POST"])
		pg.keyboard.press("Control+z")
		pg.wait_for_function("document.querySelector('#toast').innerText.includes('não disse como repor')", timeout=5_000)
		assert pg.evaluate("S.hist.length") == 4 and len([1 for m, u, b in reqs if m == "POST"]) == n0
		pg.click("#hist-btn")
		pg.wait_for_selector("#hist-l", timeout=5_000)
		topo = pg.locator("#hist-l .hist-row").nth(0)
		assert "Não se desfaz: o servidor não disse como repor" in topo.inner_text()
		for i in (1, 2, 3, 4):                                             # as 3 anteriores e o início da sessão: travadas, com a razão
			row = pg.locator("#hist-l .hist-row").nth(i)
			assert row.locator(".hist-voltar").count() == 0, i
			assert "Recorte de saco 4 · nº 2 guardado." in row.locator(".hist-trava").inner_text(), i
		assert not errs, errs
	finally:
		pg.close()


def test_recuo_que_falha_a_meio_para_e_diz_o_passo(gr, browser):
	url, gui, ids = gr
	g2 = ids["G2"]
	pg, errs = _abrir(browser, url)
	try:
		c0, dc = _tres_acoes(pg, url, ids)
		# o 2.º passo (desfazer o «mover») falha uma vez no servidor
		falhou = []

		def recusa(route):
			if not falhou and json.loads(route.request.post_data or "{}").get("c0") == c0:
				falhou.append(1)
				route.fulfill(status=409, content_type="application/json", body=json.dumps({"error": "Não cabe aqui: teste."}))
			else:
				route.continue_()
		pg.route(f"**/api/grupos/{g2}/mover", recusa)
		pg.click("#hist-btn")
		pg.locator("#hist-l .hist-row[data-hist='inicio'] .hist-voltar").click()
		assert "Desfazer 3 ações" in pg.inner_text("#hist-conf")
		pg.click("#hist-sim")
		pg.wait_for_selector("#hist-res.erro", timeout=15_000)
		t = pg.inner_text("#hist-res")
		assert "Parei no passo 2 de 3" in t and "Grupo de 2 peças movido." in t and "Não cabe aqui: teste." in t, t
		# a pilha ficou coerente: o 1.º passo saiu, o que falhou ficou no topo, a 1.ª ação continua
		assert pg.evaluate("S.hist.map((u) => u.msg)") == ["Grupo de 2 peças no tabuleiro, só para ver.", "Grupo de 2 peças movido."]
		g = _grupo_api(url, g2)
		assert g["mostrado"] and g["posicao"]["c0"] == c0 + dc
		# de novo (já sem a falha): acaba
		pg.locator("#hist-l .hist-row[data-hist='inicio'] .hist-voltar").click()
		pg.click("#hist-sim")
		pg.wait_for_function("document.querySelector('#hist-res') && !document.querySelector('#hist-res').classList.contains('erro')", timeout=15_000)
		assert pg.evaluate("S.hist.length") == 0
		assert _grupo_api(url, g2)["mostrado"] is False
		assert not errs, errs
	finally:
		pg.close()


def test_a_pilha_e_da_sessao_do_separador_e_sobrevive_a_recarregar(gr, browser):
	url, gui, ids = gr
	g2 = ids["G2"]
	ctx = browser.new_context(viewport={"width": 1366, "height": 768})
	pg = ctx.new_page()
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.goto(url + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	pg.wait_for_function("!!S.grupos", timeout=30_000)
	try:
		c0, dc = _tres_acoes(pg, url, ids)
		pg.reload()
		pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
		pg.wait_for_function("!!S.grupos", timeout=30_000)
		assert pg.evaluate("S.hist.length") == 3
		pg.keyboard.press("Control+z")                                     # sem o redesenho próprio: refresca tudo
		pg.wait_for_function("(gid) => grupo(gid).mostrado && S.hist.length === 2 && !S.busy", arg=g2, timeout=15_000)
		assert _grupo_api(url, g2)["posicao"]["c0"] == c0 + dc
		# outro separador (outra sessão do browser) começa vazio
		pg2 = ctx.new_page()
		pg2.goto(url + "/")
		pg2.wait_for_selector("body[data-ready='1']", timeout=60_000)
		assert pg2.evaluate("S.hist.length") == 0
		pg2.close()
		assert not errs, errs
	finally:
		ctx.close()
