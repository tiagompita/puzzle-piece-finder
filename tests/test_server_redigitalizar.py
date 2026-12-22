"""«Digitalizei esta peça de novo» pelo servidor (ronda 2026-12-03): pré-visualização (nada gravado), «Usar a nova»
com o pedido inverso, desfazer e refazer pelos pedidos inversos, e o aviso do contorno manual."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.desenho import overrides as OV  # noqa: E402
from src.interface import server as S  # noqa: E402
from src.projeto.state import Project, replay  # noqa: E402
from test_query import _project  # noqa: E402
from test_redigitalizar import _board_contour, _sheet_of  # noqa: E402


@pytest.fixture
def env(tmp_path):
	pr, placed, tw, dec = _project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	yield gui, TestClient(S.create_app(gui)), pr.path, placed, tmp_path
	gui.stop()


def _ok(path):
	pr = Project.open(path)
	assert pr.check_invariants(disk=True) == []
	rb, rp = replay(pr.log_path, pr.profile)
	assert rb == pr.board and rp == pr.model.pieces_state()
	return pr


def test_previsao_usar_desfazer_refazer(env):
	gui, cl, path, placed, tmp = env
	f = _sheet_of(tmp, "nova.png", _board_contour(), 70.0, (200, 40, 40))
	n_log = len(Project.open(path).events())
	with open(f, "rb") as fh:
		r = cl.post(f"/api/pieces/{placed}/redigitalizar/previsao", files={"file": ("nova.png", fh, "image/png")})
	assert r.status_code == 200, r.text
	pv = r.json()
	assert pv["token"] and pv["n_pecas_folha"] == 1 and pv["manual"] is False and not pv["igual"]
	assert len(Project.open(path).events()) == n_log                     # a pré-visualização não grava nada
	img = cl.get(pv["img_nova"])
	assert img.status_code == 200 and img.headers["content-type"] == "image/png" and img.content[:4] == b"\x89PNG"
	r = cl.post(f"/api/pieces/{placed}/redigitalizar", json={"token": pv["token"]})
	assert r.status_code == 200, r.text
	d = r.json()
	assert d["ok"] and d["inversa"] == {"url": f"/api/pieces/{placed}/redigitalizar/desfazer", "body": {}}
	assert [e["action"] for e in d["escritos"]][:2] == ["scan_added", "piece_rescanned"]
	pr = _ok(path)
	novo = pr.piece(placed).scan_id
	assert pr.model.scans[novo]["kind"] == "substituicao" and pr.piece(placed).celula == (2, 3)
	r = cl.post(d["inversa"]["url"], json=d["inversa"]["body"])
	assert r.status_code == 200, r.text
	u = r.json()
	assert u["inversa"]["url"].endswith("/redigitalizar/refazer")
	assert _ok(path).piece(placed).scan_id == "S0001"
	r = cl.post(u["inversa"]["url"], json={})
	assert r.status_code == 200, r.text
	assert _ok(path).piece(placed).scan_id == novo
	# refazer duas vezes: não há nada para refazer
	r = cl.post(f"/api/pieces/{placed}/redigitalizar/refazer", json={})
	assert r.status_code == 400 and "refazer" in r.json()["error"]


def test_previsao_avisa_do_contorno_manual(env):
	gui, cl, path, placed, tmp = env
	pr = Project.open(path)
	assert "error" not in OV.append_override(pr, placed, pr.contour_px(placed).reshape(-1, 2), nota="à mão")
	f = _sheet_of(tmp, "nova.png", _board_contour(), 70.0, (200, 40, 40))
	with open(f, "rb") as fh:
		r = cl.post(f"/api/pieces/{placed}/redigitalizar/previsao", files={"file": ("nova.png", fh, "image/png")})
	assert r.status_code == 200, r.text
	assert r.json()["manual"] is True


def test_token_desconhecido_e_ficheiro_ilegivel(env):
	gui, cl, path, placed, tmp = env
	r = cl.post(f"/api/pieces/{placed}/redigitalizar", json={"token": "nada"})
	assert r.status_code == 400 and "expirou" in r.json()["error"]
	bad = tmp / "x.png"
	bad.write_bytes(b"isto nao e uma imagem")
	with open(bad, "rb") as fh:
		r = cl.post(f"/api/pieces/{placed}/redigitalizar/previsao", files={"file": ("x.png", fh, "image/png")})
	assert r.status_code == 400 and r.json()["error"]
