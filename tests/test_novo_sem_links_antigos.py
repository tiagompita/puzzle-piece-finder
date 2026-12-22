"""F5 parte 2 (2026-11-30): nenhuma ligação da GUI nova abre a interface completa. Desde a F6 passo 1 (2026-11-30) a
nova está em ``/``; desde o passo 2 (2026-12-06) a antiga saiu e ``/antiga/`` leva a ``/``: nenhuma menção a ``/antiga``
nos ficheiros de ``src/interface/web/novo/`` (ligação, ``window.open``, ``location``, ``fetch`` ou texto), nem a ponte antiga
``/?peca=``; os ficheiros da antiga não voltam a ``src/interface/web/``; e nenhum texto visível diz «ancorar» (veio de
``tests/test_gui_mesa_b.py``, que saiu com a antiga)."""

import os
import re

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "interface", "web")
NOVO = os.path.join(WEB, "novo")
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


def test_ficheiros_da_antiga_nao_voltam():
	"""F6 passo 2: a GUI antiga saiu (o servidor só serve a nova)."""
	for nome in ("app.js", "app.css", "index.html", "holes.js", "pose.js", "editor.js", "activity.js", "queue.js"):
		assert not os.path.exists(os.path.join(WEB, nome)), nome


def test_nenhum_texto_diz_ancorar():
	from src.projeto import confirm
	from src.interface import server
	allowed = re.compile(r"por_ancorar")                                  # identificador de código (estado/CSS), nunca mostrado
	nomes = ["core.js", "board.js", "board.css"] + [os.path.join("novo", n) for n in sorted(os.listdir(NOVO))
													  if n.endswith((".js", ".html", ".css"))]
	for nome in nomes:
		with open(os.path.join(WEB, nome), encoding="utf-8") as f:
			src = allowed.sub("", f.read())
		assert not re.search(r"ancor", src, re.I), nome
	texts = [str(v) for row in server.LEGEND for v in row.values()] + list(server.ESTADO_TXT.values()) + list(server.ORIGIN_TXT.values())
	assert not [t for t in texts if re.search(r"ancor", t, re.I)]
	with open(confirm.__file__, encoding="utf-8") as f:
		code = f.read()
	assert not [ln for ln in code.splitlines() if "msgs.append" in ln and re.search(r"ancor", ln, re.I)]
