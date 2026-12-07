"""Diagnóstico › Peças suspeitas em palavras (2026-12-06, pedido do Tiago: «não está intuitivo no que é que a peça é
suspeita»). Projeto sintético de ``test_gui_novo_f5._proj``: P0001 em (2, 3) e P0003 em (2, 4), as duas «impossível»
(lados B↔B), ambas com a rotação −90° sugerida.

* cada suspeita diz o que o programa acha em palavras, mostra «A) como está» ao lado de «B) como o programa sugere» e
  pergunta como está na mesa; P#### e números só em «Detalhes técnicos»;
* «Está como B: rodar» grava ``piece_rotated`` com os graus sugeridos, e «Desfazer» repõe;
* «Mostrar no tabuleiro» abre o painel do lugar com o mesmo bloco, «Está como A» e «Nenhuma: ajustar à mão»;
* «Respostas às sugestões»: uma frase por tipo de sugestão, a tabela fechada em «Números».
"""

import re

import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("playwright.sync_api")

from src.state import Project  # noqa: E402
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
		pg.wait_for_selector("#dg-alta", timeout=30_000)
		assert "Respostas às sugestões" in pg.inner_text("#dg-nav")
		assert "Reativar" in pg.inner_text("#dg-rejeicoes .dg-intro")
		assert not pg.locator("#dg-alta details.dg-razoes").first.evaluate("e => e.open") if pg.locator("#dg-alta details.dg-razoes").count() else True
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
		pg.wait_for_selector(row, timeout=60_000)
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
