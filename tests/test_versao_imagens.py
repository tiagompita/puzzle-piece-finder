"""As imagens do tabuleiro e das peças mudam de URL quando o desenho muda sem o log mudar (2026-12-10).

O browser guarda ``/api/board.jpg?ppc=60&v=<versão do log>`` (``max-age`` 1 h, e a imagem em memória da página): depois
de a regra do desenho mudar (a sombra do scanner tirada do desenho) o log era o mesmo, o URL também, e a vista afastada
continuava a mostrar os recortes com a sombra. ``desenho_v`` (arranque do servidor + regra do desenho) entra no ``v=``.
"""

import glob
import os
import re

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import server as S  # noqa: E402
from test_query import _project  # noqa: E402

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "interface", "web")


def _gui(path, tmp_path):
	return S.Gui(path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)


def test_desenho_v_muda_com_o_arranque_e_com_a_regra(tmp_path, monkeypatch):
	pr, *_ = _project(tmp_path)
	g1 = _gui(pr.path, tmp_path)
	v1 = TestClient(S.create_app(g1)).get("/api/board").json()["desenho_v"]
	assert re.fullmatch(r"[0-9a-f]{8}", v1)
	assert v1 == g1.draw_version()                               # estável dentro do mesmo arranque
	g2 = _gui(pr.path, tmp_path)
	assert g2.draw_version() != v1                               # outro arranque (código novo depois de um git pull)
	from src.desenho import render
	antes = g2.draw_version()
	monkeypatch.setattr(render, "draw_params", lambda project: ("outra", True))
	assert g2.draw_version() != antes                            # outra regra do desenho, mesmo log


def test_todas_as_imagens_levam_o_desenho_v_no_url():
	"""Nenhum ``v=${S.ver}`` sem ``S.dv`` nos ficheiros da GUI: uma imagem sem ele volta a ficar velha no browser."""
	sem = []
	for fp in glob.glob(os.path.join(WEB, "*.js")) + glob.glob(os.path.join(WEB, "novo", "*.js")):
		with open(fp, encoding="utf-8") as f:
			for i, line in enumerate(f, 1):
				for m in re.finditer(r"v=\$\{S\.ver\}(\$\{S\.dv[^}]*\})?", line):
					if not m.group(1):
						sem.append(f"{os.path.basename(fp)}:{i}")
	assert sem == []
	with open(os.path.join(WEB, "board.js"), encoding="utf-8") as f:
		assert "S.dv = b.desenho_v" in f.read()
