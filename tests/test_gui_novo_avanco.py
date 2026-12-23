"""O cartão seguinte no próprio clique, sem cálculo à frente (2026-12-22, ``avancar`` em novo.js; docs/diagnostico/gui/ESPERA.md):
a lista que o browser já tem, sem a peça clicada nem as casas que ela muda, enquanto a gravação e a lista nova ainda vêm.
Quando a lista nova chega, o cartão que já está à frente do Tiago fica; se deixou de ser sugerido, uma linha diz qual era.

As respostas do servidor (gravar e ``GET /api/montar``) são dadas pelo teste: só o browser está a ser provado."""
import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("playwright.sync_api")

from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_fila import _page, alta  # noqa: E402,F401

pytestmark = pytest.mark.slow

# três cartões: D em (1,1), E ao lado (1,2) e A longe (3,5)
LISTA = """([d, e, a]) => {
  const real = S.montarReal, it0 = real.itens.find((x) => x.encaixa);
  const mk = (pid, cell, n) => Object.assign(JSON.parse(JSON.stringify(it0)), { piece: pid, cell, tipo: "buraco", rot_ambigua: false, n_no_lote: n,
    encaixa: { url: "/api/confirm", body: { acao: "place", piece: pid, cell } }, encaixa_alt: null, nao_encaixa: null });
  return Object.assign({}, real, { itens: [mk(d, [1, 1], 31), mk(e, [1, 2], 32), mk(a, [3, 5], 33)] });
}"""
CARTAO = "() => { const c = document.querySelector('#tab-montar .card[data-piece]'); return c && c.dataset.piece; }"
CLIQUE = """() => { const t0 = performance.now(); document.querySelector('#b-encaixa').click();
  const c = document.querySelector('#tab-montar .card[data-piece]');
  return { dt: performance.now() - t0, piece: c && c.dataset.piece, avanco: S.montar.avanco === true, n: S.montar.progresso.n }; }"""


def _preparar(pg, ids):
	"""A lista de três cartões servida pelo teste; devolve ``(lista, estado)``: ``estado["montar"]`` = a próxima resposta."""
	lista = pg.evaluate(LISTA, [ids["D"], ids["E"], ids["A"]])
	est = {"montar": lista, "gravar": True}
	pg.route("**/api/montar*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(est["montar"])))
	pg.route("**/api/especular", lambda r: r.fulfill(status=200, content_type="application/json", body='{"estado": "sem"}'))
	pg.evaluate("(m) => { S.espec = {}; S.montarReal = m; aplicarMontar(); renderMontar(); }", lista)
	assert pg.evaluate(CARTAO) == ids["D"]
	return lista, est


def _gravar_quando(pg, versao):
	"""O POST do clique fica preso até se chamar o que isto devolve (os que cheguem depois já não ficam presos)."""
	presos, est = [], {"solto": False}

	def responde(r):
		r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "versao": versao, "celulas_mudadas": []}))

	def solta():
		est["solto"] = True
		while presos:
			responde(presos.pop())
	pg.route("**/api/confirm", lambda r: responde(r) if est["solto"] else presos.append(r))
	return solta


def test_cartao_seguinte_no_clique_sem_a_casa_ao_lado(alta, browser):
	url, gui, ids = alta
	pg, errs = _page(browser, url)
	try:
		lista, est = _preparar(pg, ids)
		# as imagens dos próximos cartões já foram pedidas antes do clique
		assert pg.evaluate("() => S.montar.itens.slice(1).every((it) => S.adiantadas.has(cardUrl(it)))")
		solta = _gravar_quando(pg, lista["versao"] + 1)
		r = pg.evaluate(CLIQUE)
		# a de (1,2) depende da que acabou de entrar em (1,1): espera pela lista a sério; a de (3,5) não
		assert r["piece"] == ids["A"] and r["avanco"] and r["dt"] < 150 and r["n"] == lista["progresso"]["n"] + 1, r
		# a lista nova chega com a de (1,2) à frente: o cartão que ele já foi buscar não muda
		est["montar"] = dict(lista, versao=lista["versao"] + 1, itens=lista["itens"][1:])
		assert pg.evaluate("() => S.fila.length") == 1
		solta()
		pg.wait_for_function("(v) => !S.fila.length && S.montar.versao === v", arg=lista["versao"] + 1, timeout=30_000)
		assert pg.evaluate(CARTAO) == ids["A"] and not pg.locator("#m-mudou").count()
		assert not errs, errs
	finally:
		pg.close()


def test_cartao_que_deixou_de_ser_sugerido_diz_qual_era(alta, browser):
	url, gui, ids = alta
	pg, errs = _page(browser, url)
	try:
		lista, est = _preparar(pg, ids)
		solta = _gravar_quando(pg, lista["versao"] + 1)
		assert pg.evaluate(CLIQUE)["piece"] == ids["A"]
		est["montar"] = dict(lista, versao=lista["versao"] + 1, itens=lista["itens"][1:2])          # a de (3,5) saiu
		solta()
		pg.wait_for_selector("#m-mudou", timeout=30_000)
		txt = pg.inner_text("#m-mudou")
		assert "nº 33" in txt and "deixou de ser sugerida" in txt and "põe-na de lado" in txt, txt
		assert pg.evaluate(CARTAO) == ids["E"]
		assert not errs, errs
	finally:
		pg.close()


def test_sem_mais_cartoes_diz_que_esta_a_preparar(alta, browser):
	url, gui, ids = alta
	pg, errs = _page(browser, url)
	try:
		lista, est = _preparar(pg, ids)
		_gravar_quando(pg, lista["versao"] + 1)
		assert pg.evaluate(CLIQUE)["piece"] == ids["A"]
		pg.wait_for_function("() => performance.now() - S.ultimoCliqueT > 450")                    # já não é um toque duplo
		assert pg.evaluate(CLIQUE)["piece"] is None                                                 # só sobra a de (1,2), à espera
		assert "A preparar a próxima peça" in pg.inner_text("#tab-montar .card.espera")
		assert not errs, errs
	finally:
		pg.close()
