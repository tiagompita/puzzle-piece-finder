"""A interface não salta debaixo do rato (2026-12-15, pedido do Tiago depois de um grupo do céu tirado sem querer).

- o painel da peça guarda o espaço da folha digitalizada: com a imagem da folha atrasada, a chegada dela não mexe nos
  botões (posição de «Tirar do lugar» igual e CLS = 0 desde que o painel está desenhado);
- a guarda de ``src/interface/web/salto.js``: um botão que aparece debaixo do rato parado não recebe o clique nos primeiros
  ``SALTO.ms``; recebe-o depois, recebe-o quando o rato se mexeu até ele, quando é o mesmo botão que deslizou um pouco
  e quando vem do teclado;
- «Enviar» de um report fica desligado enquanto o pedido corre (dois cliques = um report) e o servidor junta um report
  repetido (mesma peça, mesmo tipo, aberto) ao que já está aberto, sem perder texto (R0040/R0041).

Playwright (Chromium headless, ``slow``) sobre o projeto sintético de ``tests/test_query.py`` (fixture ``f2``)."""

import io
import json
import urllib.request

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from src.projeto import reports as RP  # noqa: E402
from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_f2 import f2, _tap  # noqa: E402,F401

CLS_INIT = """
window.__cls = 0; window.__shifts = [];
new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) {
  window.__cls += e.value; window.__shifts.push(e.value); } }).observe({ type: 'layout-shift', buffered: true });
"""
FRAMES = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true))))"


def _open(browser, url, w=1366, h=768):
	pg = browser.new_page(viewport={"width": w, "height": h})
	errs = []
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.add_init_script(CLS_INIT)
	pg.goto(url + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	assert pg.evaluate("SALTO.ms") == 0                                          # desligada nos testes automáticos
	pg.evaluate("SALTO.ms = 400")                                               # ligada aqui, como para o Tiago
	return pg, errs


def _post(url, path, body):
	req = urllib.request.Request(url + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
	with urllib.request.urlopen(req, timeout=60) as r:
		return json.loads(r.read())


def _rect(pg, sel):
	return pg.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }", sel)


def test_folha_atrasada_nao_empurra_os_botoes_do_painel(f2, browser):
	url, gui, placed, tw, dec = f2
	pg, errs = _open(browser, url)
	presos = []
	pg.route("**/api/sheets/**", lambda route: presos.append(route))          # a folha só chega quando o teste deixa
	try:
		_tap(pg, 2, 3)
		pg.wait_for_selector("#painel[data-kind='peca'] #p-tirar", timeout=20_000)
		pg.wait_for_function("() => document.getAnimations().length === 0", timeout=10_000)   # a entrada do painel acabou
		pg.evaluate(FRAMES)
		assert pg.evaluate("document.querySelector('#p-folha img').naturalWidth") == 0        # ainda não chegou
		antes = {s: _rect(pg, s) for s in ("#p-tirar", "#p-recorte", "#p-errado")}
		pg.evaluate("window.__cls = 0; window.__shifts = []")
		# uma folha A4 ao alto, como as do Tiago (a do projeto sintético é baixa e não mostrava o salto)
		from PIL import Image
		buf = io.BytesIO()
		Image.new("RGB", (495, 700), (40, 160, 70)).save(buf, "JPEG")
		for r in presos:
			r.fulfill(status=200, content_type="image/jpeg", body=buf.getvalue())
		pg.unroute("**/api/sheets/**")
		pg.wait_for_function("document.querySelector('#p-folha img').complete && document.querySelector('#p-folha img').naturalWidth > 0",
							 timeout=20_000)
		pg.evaluate(FRAMES)
		depois = {s: _rect(pg, s) for s in antes}
		cls = pg.evaluate("window.__cls")
		print(f"CLS depois de a folha chegar: {cls:.4f}; Tirar antes {antes['#p-tirar']} depois {depois['#p-tirar']}")
		assert depois == antes
		assert cls == 0, pg.evaluate("window.__shifts")
		assert pg.evaluate("document.querySelector('#p-folha img').getBoundingClientRect().height") == 180
		assert not errs, errs
	finally:
		pg.close()


GUARDA_JS = """([id, txt, x, y]) => {
  window.__cliques = window.__cliques || {};
  const b = document.createElement('button'); b.id = id; b.type = 'button'; b.textContent = txt;
  Object.assign(b.style, { position: 'fixed', left: x + 'px', top: y + 'px', width: '160px', height: '44px', zIndex: 9999 });
  b.onclick = () => { window.__cliques[id] = (window.__cliques[id] || 0) + 1; };
  document.body.append(b);
}"""


def _cliques(pg, bid):
	return pg.evaluate("(i) => (window.__cliques || {})[i] || 0", bid)


def test_guarda_trava_o_botao_que_veio_ter_com_o_rato_parado(f2, browser):
	url = f2[0]
	pg, errs = _open(browser, url)
	try:
		pg.evaluate(GUARDA_JS, ["x-fechar", "Fechar", 400, 300])
		pg.evaluate(FRAMES)
		pg.mouse.move(480, 322)                                                   # o rato em cima de «Fechar», parado
		pg.evaluate(FRAMES)
		# a página mexe: «Fechar» desce e no sítio dele aparece outro botão
		pg.evaluate("document.querySelector('#x-fechar').style.top = '400px'")
		pg.evaluate(GUARDA_JS, ["x-tirar", "Tirar o grupo do lugar", 400, 300])
		t0 = pg.evaluate("performance.now()")
		pg.mouse.click(480, 322)                                                  # o clique que ia para «Fechar»
		assert _cliques(pg, "x-tirar") == 0 and _cliques(pg, "x-fechar") == 0
		assert pg.evaluate("SALTO.travados") == 1
		assert "O ecrã mexeu-se" in pg.inner_text("#toast")
		pg.wait_for_function("(t) => performance.now() - t > SALTO.ms + 50", arg=t0)
		pg.mouse.click(480, 322)                                                  # depois de o ver, o clique conta
		assert _cliques(pg, "x-tirar") == 1
		assert not errs, errs
	finally:
		pg.close()


def test_guarda_distingue_dois_fechar_de_reports_diferentes(f2, browser):
	"""Dois «Fechar» iguais em reports diferentes: a lista mexe e o do 2.º report fica debaixo do rato parado = travado."""
	url = f2[0]
	pg, errs = _open(browser, url)
	try:
		mk = """([rep, y]) => { const d = document.createElement('div'); d.dataset.report = rep;
		  Object.assign(d.style, { position: 'fixed', left: '400px', top: y + 'px', zIndex: 9999 });
		  const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Fechar';
		  Object.assign(b.style, { width: '160px', height: '44px' });
		  b.onclick = () => { window.__cliques = window.__cliques || {}; window.__cliques[rep] = (window.__cliques[rep] || 0) + 1; };
		  d.append(b); document.body.append(d); return true; }"""
		pg.evaluate(mk, ["R1", 300])
		pg.evaluate(mk, ["R2", 360])
		pg.mouse.move(480, 322)                                                   # em cima do «Fechar» do R1
		pg.evaluate("document.querySelector('[data-report=R1]').style.top = '240px'; document.querySelector('[data-report=R2]').style.top = '300px'")
		pg.mouse.click(480, 322)                                                  # agora é o «Fechar» do R2
		assert _cliques(pg, "R1") == 0 and _cliques(pg, "R2") == 0 and pg.evaluate("SALTO.travados") == 1
		pg.mouse.click(480, 322)                                                  # avisado: o 2.º clique conta
		assert _cliques(pg, "R2") == 1
		assert not errs, errs
	finally:
		pg.close()


def test_guarda_deixa_passar_rato_que_se_mexeu_o_mesmo_botao_e_o_teclado(f2, browser):
	url = f2[0]
	pg, errs = _open(browser, url)
	try:
		# o rato mexe-se até um botão acabado de aparecer: é intencional
		pg.mouse.move(100, 600)
		pg.evaluate(GUARDA_JS, ["x-novo", "Novo", 400, 300])
		pg.mouse.click(480, 322)
		assert _cliques(pg, "x-novo") == 1
		# o mesmo botão desliza um pouco debaixo do rato parado (uma animação de entrada): conta
		pg.evaluate(GUARDA_JS, ["x-mesmo", "Mesmo", 700, 300])
		pg.evaluate(FRAMES)
		pg.mouse.move(780, 322)
		pg.evaluate(FRAMES)
		pg.evaluate("document.querySelector('#x-mesmo').style.top = '306px'")
		pg.mouse.click(780, 322)
		assert _cliques(pg, "x-mesmo") == 1
		# teclado num botão acabado de aparecer: conta
		pg.evaluate(GUARDA_JS, ["x-tecla", "Tecla", 400, 500])
		pg.focus("#x-tecla")
		pg.keyboard.press("Enter")
		assert _cliques(pg, "x-tecla") == 1
		assert pg.evaluate("SALTO.travados") == 0
		assert not errs, errs
	finally:
		pg.close()


def test_enviar_report_duas_vezes_da_um_so_report(f2, browser):
	url, gui, placed, tw, dec = f2
	pg, errs = _open(browser, url)
	try:
		_tap(pg, 2, 3)
		pg.wait_for_selector("#painel[data-kind='peca'] #p-errado", timeout=20_000)
		pg.click("#p-errado")
		pg.click("#p-report .tipos [data-tipo='mal_lida']")
		pg.fill("#p-report-txt", "torta")
		pg.dblclick("#p-report-enviar")
		pg.wait_for_selector("[data-report]", timeout=20_000)
		abertos = [r for r in RP.read_reports(gui.pr) if r.get("estado") == "aberto"]
		assert len(abertos) == 1 and abertos[0]["texto"] == "torta"
		assert pg.locator(".p-reportado-linha").count() == 1
		assert not errs, errs
	finally:
		pg.close()


def test_servidor_junta_report_repetido_sem_perder_texto(f2):
	url, gui, placed, tw, dec = f2
	a = _post(url, "/api/report", {"piece": placed, "cell": [2, 3], "tipo": "mal_lida", "texto": "torta", "vista": "t"})
	b = _post(url, "/api/report", {"piece": placed, "cell": [2, 3], "tipo": "mal_lida", "texto": "", "vista": "t"})
	c = _post(url, "/api/report", {"piece": placed, "cell": [2, 3], "tipo": "mal_lida", "texto": "e comida", "vista": "t"})
	assert b["id"] == a["id"] == c["id"] and b.get("duplicado") and c.get("duplicado") and not a.get("duplicado")
	d = _post(url, "/api/report", {"piece": placed, "cell": [2, 3], "tipo": "mal_colocada", "texto": "", "vista": "t"})
	assert d["id"] != a["id"]                                                     # outro tipo = outro problema
	rows = RP.read_reports(gui.pr)
	abertos = [r for r in rows if r.get("estado") == "aberto"]
	assert len(abertos) == 2
	assert next(r for r in abertos if r["id"] == a["id"])["texto"] == "torta · e comida"
	# fechado o primeiro, um novo report do mesmo tipo volta a abrir-se
	RP.set_state(gui.pr, a["id"], "close", "feito")
	e = _post(url, "/api/report", {"piece": placed, "cell": [2, 3], "tipo": "mal_lida", "texto": "", "vista": "t"})
	assert e["id"] not in (a["id"], d["id"]) and not e.get("duplicado")


def test_merge_text():
	assert RP.merge_text("", "") is None
	assert RP.merge_text("torta", "") is None
	assert RP.merge_text("torta", "torta") is None
	assert RP.merge_text("", "torta") == "torta"
	assert RP.merge_text("torta", "comida") == "torta · comida"
