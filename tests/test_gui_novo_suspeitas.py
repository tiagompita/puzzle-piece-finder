"""Diagnóstico › Peças suspeitas em palavras (2026-12-06, pedido do Tiago: «não está intuitivo no que é que a peça é
suspeita»). Projeto sintético de ``test_gui_novo_f5._proj``: P0001 em (2, 3) e P0003 em (2, 4), as duas «impossível»
(lados B↔B), ambas com a rotação −90° sugerida.

* cada suspeita diz o que o programa acha em palavras, mostra «A) como está» ao lado de «B) como o programa sugere» e
  pergunta como está na mesa; P#### e números só em «Detalhes técnicos»;
* «Está como B: rodar» grava ``piece_rotated`` com os graus sugeridos, e «Desfazer» repõe;
* «Mostrar no tabuleiro» abre o painel do lugar com o mesmo bloco, «Está como A» e «Nenhuma: ajustar à mão»;
* ««Não encaixa» que deste» (antes «Respostas às sugestões»): «Anular» à vista, as contagens fechadas no fim.
"""

import re

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("playwright.sync_api")

from src.projeto.state import Project  # noqa: E402
from test_gui_novo import browser  # noqa: E402,F401
from test_gui_novo_f5b import PROIBIDO, _abrir, _diag, _get, f5b, _texto_fora_do_diagnostico, _sem_proibido  # noqa: E402,F401


def _visivel_sem_detalhes(pg, sel):
	"""O texto de ``sel`` sem os «Detalhes técnicos» (fechados ou não)."""
	return pg.evaluate("""(s) => { const c = document.querySelector(s).cloneNode(true);
		c.querySelectorAll('details.dg-razoes').forEach((x) => x.remove()); return c.innerText; }""", sel)


def test_suspeita_em_palavras_e_rodar_com_desfazer(f5b, browser):
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "suspeitas")
		row = f"#dg-susp .dg-susp[data-piece='{placed}']"
		pg.wait_for_selector(f"{row} [data-fig='sugerida'] img", timeout=30_000)
		t = _visivel_sem_detalhes(pg, row)
		assert "Está rodada 90° para a esquerda?" in t and "Saco 3 · nº 1" in t and "Linha 2 · coluna 3" in t
		assert "Agora" in t and "Sugerido" in t and "Sugestão certa: rodar" in t and "Sugestão errada" in t and "Nenhuma: ajustar à mão" in t
		assert len(t.split()) < 50, t                                       # poucas palavras (pedido do Tiago)
		for pat in PROIBIDO:
			assert not re.search(pat, t), (pat, t)
		pg.click(f"{row} details.susp-porque > summary")                   # o porquê, atrás de um toque
		assert "encaixes reentrantes" in pg.inner_text(f"{row} details.susp-porque")
		# a imagem B é a peça rodada pelos graus sugeridos (−90° → 270)
		it = next(x for x in _get(url, "/api/suspeitas")["items"] if x["piece"] == placed)
		src = pg.get_attribute(f"{row} [data-fig='sugerida'] img", "src")
		assert f"theta={it['theta_deg'] + 270:.2f}" in src
		antes = Project.open(gui.pr.path).piece(placed).theta_deg
		pg.click(f"{row} [data-acao=rodar]")
		pg.wait_for_selector("#dg-ultimo[data-tipo='rodar']", timeout=30_000)
		evs = [e for e in Project.open(gui.pr.path).events() if e.get("action") == "piece_rotated"]
		assert len(evs) == 1 and evs[0]["piece"] == placed and evs[0]["graus"] == 270
		pg.click("#dg-desfazer")
		pg.wait_for_function("!document.querySelector('#dg-ultimo') || document.querySelector('#dg-ultimo').dataset.tipo !== 'rodar'", timeout=30_000)
		pg.wait_for_function("!S.busy", timeout=30_000)
		assert Project.open(gui.pr.path).piece(placed).theta_deg == antes
		assert not errs, errs
	finally:
		pg.close()


def test_mostrar_no_tabuleiro_abre_o_painel_com_a_suspeita(f5b, browser):
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "suspeitas")
		row = f"#dg-susp .dg-susp[data-piece='{placed}']"
		pg.wait_for_selector(row, timeout=30_000)
		pg.click(f"{row} [data-acao=ver]")
		pg.wait_for_selector("#p-susp [data-acao=ajustar]", timeout=30_000)
		t = pg.inner_text("#p-susp")
		assert "SUSPEITA" in t.upper() and "Sugestão certa: rodar" in t and "Sugestão errada" in t and "Nenhuma: ajustar à mão" in t
		_sem_proibido(_texto_fora_do_diagnostico(pg))
		pg.click("#p-susp [data-acao=falso]")                          # «está certa»: falso alarme, com «Desfazer»
		pg.wait_for_function("!document.querySelector('#p-susp')", timeout=30_000)
		assert any(f["piece"] == placed for f in _get(url, "/api/suspeitas")["falsos_alarmes"])
		assert not errs, errs
	finally:
		pg.close()


def test_respostas_as_sugestoes_em_frase(f5b, browser):
	url, gui, _, _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "rejeicoes")
		pg.wait_for_selector("#dg-alta", state="attached", timeout=30_000)
		# 2026-12-08: um só propósito à vista (anular um «Não encaixa»); as contagens fechadas no fim
		assert "«Não encaixa» que deste" in pg.inner_text("#dg-rej-det > summary")
		assert "Anular" in pg.inner_text("#dg-rejeicoes .dg-intro")
		assert pg.locator("#dg-contas #dg-alta").count() == 1 and not pg.locator("#dg-contas").evaluate("e => e.open")
		assert not errs, errs
	finally:
		pg.close()


def test_manutencao_sem_null_e_buracos_sem_numeros_a_vista(f5b, browser):
	"""2026-12-07: «nullnull» solto na Manutenção; Buracos com os números só em «Números»."""
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "manutencao")
		pg.wait_for_selector("#dg-manut", timeout=30_000)
		assert not re.search(r"\bnull\b", pg.inner_text("#dg-manutencao"))
		_diag(pg, phone, "buracos")
		row = "#dg-buracos .dg-buraco[data-cell='3,3']"
		pg.wait_for_selector(row, state="attached", timeout=60_000)
		pg.evaluate("(s) => { document.querySelector(s).closest('details.dg-grupo').open = true; }", row)   # 2026-12-08: só o 1.º grupo vem aberto
		pg.click(f"{row} > summary")
		pg.wait_for_selector(f"{row} .dg-cand[data-piece='{tw}'] [data-hole-act=rejeitar]", timeout=30_000)
		t = _visivel_sem_detalhes(pg, "#dg-buracos")
		assert "Linha 3 · coluna 3" in t
		for pat in PROIBIDO:
			assert not re.search(pat, t), (pat, t)
		assert "custo" not in t and "margem" not in t
		assert not errs, errs
	finally:
		pg.close()


# ---------------------------------------------------------------- 2026-12-08 (feedback do Tiago à página Diagnóstico)
def test_ver_no_tabuleiro_aproxima_volta_e_regressa_depois_de_responder(f5b, browser):
	"""«Ver no tabuleiro» aproxima e centra no lugar (mesmo com a vista noutra zona), mostra «Voltar às suspeitas» no topo
	do painel, e depois de responder à suspeita volta sozinho ao Diagnóstico porque ainda há outra."""
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		pg.evaluate("zoomCells(S.rows, S.cols, S.rows, S.cols, 0)")          # a vista num canto, longe do lugar
		assert not pg.evaluate("cellInView(2, 3)")
		_diag(pg, phone, "suspeitas")
		row = f"#dg-susp .dg-susp[data-piece='{placed}']"
		pg.wait_for_selector(row, timeout=30_000)
		it = next(x for x in _get(url, "/api/suspeitas")["items"] if x["piece"] == placed)
		l, c = it["cell"]
		pg.click(f"{row} [data-acao=ver]")
		pg.wait_for_selector("#p-volta-diag", timeout=30_000)
		assert "Voltar às suspeitas" in pg.inner_text("#p-volta-diag")
		pg.wait_for_function("(lc) => cellInView(lc[0], lc[1])", arg=[l, c], timeout=10_000)
		# «Voltar às suspeitas»: de novo na secção
		pg.click("#p-volta-diag")
		pg.wait_for_selector("#tab-diagnostico.on #dg-main[data-sec='suspeitas'] #dg-susp", timeout=20_000)
		# responder no painel: volta sozinho (ainda há a outra suspeita)
		pg.click(f"{row} [data-acao=ver]")
		pg.wait_for_selector("#p-susp [data-acao=falso]", timeout=30_000)
		pg.click("#p-susp [data-acao=falso]")
		pg.wait_for_selector("#tab-diagnostico.on #dg-main[data-sec='suspeitas']", timeout=30_000)
		assert any(f["piece"] == placed for f in _get(url, "/api/suspeitas")["falsos_alarmes"])
		pg.wait_for_selector("#dg-desfazer", timeout=30_000)                  # o «Desfazer» seguiu para o Diagnóstico
		assert not errs, errs
	finally:
		pg.close()


def test_pre_visualizacao_com_deslizador(f5b, browser):
	"""À direita da suspeita: a peça com as vizinhas e um deslizador de «Agora» para «Sugerido» que só roda a imagem."""
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "suspeitas")
		row = f"#dg-susp .dg-susp[data-piece='{placed}']"
		pg.wait_for_selector(f"{row} .susp-lado .susp-prev-svg", timeout=30_000)
		assert pg.locator(f"{row} .susp-lado [data-acao=ver]").count() == 1          # «Ver no tabuleiro» por baixo
		assert pg.locator(f"{row} .susp-prev-viz").count() >= 1                       # pelo menos uma vizinha
		t0 = pg.get_attribute(f"{row} .susp-prev-peca", "transform")
		n0 = len(Project.open(gui.pr.path).events())
		pg.locator(f"{row} .susp-slider").fill("100")
		t1 = pg.get_attribute(f"{row} .susp-prev-peca", "transform")
		r0 = float(re.search(r"rotate\(([-\d.]+)\)", t0).group(1))
		r1 = float(re.search(r"rotate\(([-\d.]+)\)", t1).group(1))
		assert abs(abs(r1 - r0) - 90) < 0.01                                          # sugerido: −90° (270)
		assert len(Project.open(gui.pr.path).events()) == n0                         # não grava nada
		assert not errs, errs
	finally:
		pg.close()


def test_recorte_numa_zona_sem_simetria_nao_mostra_gemea(f5b, browser):
	"""Peça (47,33) do Tiago: numa exceção da simetria não há gémea para comparar (nem imagem, nem «mesma forma»)."""
	url, gui, _, _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "suspeitas")
		pg.wait_for_selector("#dg-susp", timeout=30_000)
		r = pg.evaluate("""() => { const it = {piece: 'P0001', cell: [2, 3], grau: 'recorte', gemea: 'P0003', gemea_theta_deg: 0,
			theta_deg: 0, excecao: 'corte não simétrico', falhas: ['gémea local 2,4 mm']};
			const el = suspBloco(it, {act: () => {}, recorte: () => {}});
			return {t: el.innerText, figs: el.querySelectorAll('.susp-fig').length, v: suspVista(it)}; }""")
		assert r["figs"] == 1 and "mesma forma" not in r["t"] and "Gémea" not in r["t"]
		assert r["v"]["titulo"] == "O recorte segue bem a peça?"
		assert "Não: corrigir recorte" in r["t"] and "Sim, está bem" in r["t"]          # 2026-12-09: respostas certas para a pergunta
		# fora da exceção a gémea aparece, rodada
		r2 = pg.evaluate("""() => { const it = {piece: 'P0001', cell: [2, 3], grau: 'recorte', gemea: 'P0003', gemea_theta_deg: 0,
			theta_deg: 0, excecao: null, falhas: ['gémea local 2,4 mm']};
			return suspBloco(it, {act: () => {}}).querySelectorAll('.susp-fig').length; }""")
		assert r2 == 2
		assert not errs, errs
	finally:
		pg.close()


def test_peca_de_outro_sitio_mostra_a_arte_dos_dois_e_tira(f5b, browser):
	"""2026-12-22: a imagem da peça é a de outra casa: a peça ao lado da arte daqui e da de lá, e «Sim: tirar do lugar»."""
	url, gui, (placed, tw, dec), _, _ = f5b
	pg, errs, phone = _abrir(browser, url)
	try:
		_diag(pg, phone, "suspeitas")
		pg.wait_for_selector("#dg-susp", timeout=30_000)
		r = pg.evaluate("""(pid) => { window.__req = null;
			const it = {piece: pid, cell: [2, 3], grau: 'outro_sitio', outra: [3, 5], forma_outra: 'confirma', theta_deg: 0, lote: 3, n_no_lote: 1,
				falhas: ['imagem 29× pior'], texto: ''};
			const el = suspBloco(it, {act: (req) => { window.__req = req; }});
			el.querySelector('[data-acao=tirar]').click();
			return {t: el.innerText, v: suspVista(it), arte: [...el.querySelectorAll('.susp-fig img')].map((i) => i.getAttribute('src')), req: window.__req}; }""", placed)
		assert r["v"]["titulo"] == "É de outro sítio?" and "linha 3" in r["v"]["porque"][0] and len(r["v"]["porque"]) == 2
		assert len(r["arte"]) == 3 and "/api/cell/2/3/" in r["arte"][1] and "/api/cell/3/5/" in r["arte"][2]
		assert "Sim: tirar do lugar" in r["t"] and "Não, está bem aqui" in r["t"]
		assert r["req"]["body"] == {"acao": "unplace", "piece": placed, "tirar": True}
		assert not errs, errs
	finally:
		pg.close()
