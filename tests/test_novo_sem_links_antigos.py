"""F5 parte 2 (2026-11-30): nenhuma ligação da GUI nova abre a interface completa. Desde a F6 passo 1 (2026-11-30) a
nova está em ``/`` e a antiga em ``/antiga/`` (até ao passo 2, que a remove): nenhuma menção a ``/antiga`` nos ficheiros
de ``src/web/novo/`` (ligação, ``window.open``, ``location``, ``fetch`` ou texto), nem a ponte antiga ``/?peca=``."""

import os
import re

NOVO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "web", "novo")
PADROES = [r"""/antiga\b""", r"""["'`]/\?peca="""]


def _fontes():
	for nome in sorted(os.listdir(NOVO)):
		if nome.endswith((".js", ".html", ".css")):
			with open(os.path.join(NOVO, nome), encoding="utf-8") as f:
				yield nome, f.read()


def test_nenhum_link_para_a_interface_antiga():
	achados = [(nome, m.group(0)) for nome, txt in _fontes() for p in PADROES for m in re.finditer(p, txt)]
	assert achados == []


def test_o_padrao_apanha_os_casos():
	for txt in ('<a href="/antiga/">x</a>', 'h("a", { href: "/antiga" })', 'window.open("/antiga/", "_blank")',
				'location.href = "/antiga/"', 'fetch(`/antiga/app.js`)', 'window.open("/?peca=P0001")'):
		assert any(re.search(p, txt) for p in PADROES), txt
	assert not any(re.search(p, '<a href="/">') for p in PADROES)
