"""F5 parte 2 (2026-11-30): nenhuma ligação da GUI nova abre a interface completa (``/``); ela continua acessível em
``/`` (não é removida nem deixa de ser a de omissão: isso é a F6). Verificação estática dos ficheiros de
``src/web/novo/``: zero ``href="/"``, ``href: "/"``, ``window.open("/"`` e ``location.href = "/"``."""

import os
import re

NOVO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "web", "novo")
PADROES = [r"""href\s*=\s*["']/["'?]""", r"""href\s*:\s*["']/["'?]""", r"""window\.open\(\s*["']/["'?]""",
		   r"""location(\.href)?\s*=\s*["']/["'?]""", r"""["']/\?peca="""]


def _fontes():
	for nome in sorted(os.listdir(NOVO)):
		if nome.endswith((".js", ".html", ".css")):
			with open(os.path.join(NOVO, nome), encoding="utf-8") as f:
				yield nome, f.read()


def test_nenhum_link_para_a_interface_antiga():
	achados = [(nome, m.group(0)) for nome, txt in _fontes() for p in PADROES for m in re.finditer(p, txt)]
	assert achados == []


def test_o_padrao_apanha_os_casos():
	for txt in ('<a href="/">x</a>', 'h("a", { href: "/" })', 'window.open("/", "_blank")', 'location.href = "/"',
				'window.open("/?peca=P0001")'):
		assert any(re.search(p, txt) for p in PADROES), txt
	assert not any(re.search(p, '<a href="/novo/">') for p in PADROES)
