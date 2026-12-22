"""``POST /api/pieces/{id}/contorno/repor`` (F5, 2026-11-29e): «Voltar ao recorte automático» e o «Desfazer» de uma
gravação do recorte. O ``desfazer`` da resposta de ``POST …/contorno`` repõe exatamente o estado de antes (npz, classe,
cordas, recorte); a reposição recusa-se numa peça já automática e quando outra escrita veio pelo meio."""

import hashlib
import os

import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.desenho import overrides as OV  # noqa: E402
from src.desenho import render  # noqa: E402
from src.interface import server as S  # noqa: E402
from src.projeto.state import Project  # noqa: E402
from test_query import _project  # noqa: E402


@pytest.fixture
def env(tmp_path):
	from src.encaixe.query import run_query
	pr, placed, tw, dec = _project(tmp_path)
	sid = pr.piece(placed).scan_id
	# as formas sintéticas passam a ser as da segmentação (como no projeto real): a reposição é então exata
	assert not render.rebuild_assets(pr, progress=None, scans=[sid], force_scans=[sid], motivo="teste", clean=False, register=False)["errors"]
	pr.save()
	run_query(pr, use_image=False)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	return gui, TestClient(S.create_app(gui)), placed


def _state(path, pid):
	pr = Project.open(path)
	p = pr.piece(pid)
	with open(os.path.join(path, "crops", f"{pid}.png"), "rb") as f:
		crop = hashlib.sha1(f.read()).hexdigest()
	return {"contour": np.asarray(pr.contour_px(pid)).tolist(), "cls": p.cls, "chords": p.chords_mm, "area": p.area_mm2,
			"manual": bool(p.flags.get(OV.MANUAL_FLAG)), "crop": crop}


def _save(cl, pid, f=0.97):
	"""a vertex save (no strokes): the current outline pulled ``f`` towards its centroid."""
	d = cl.get(f"/api/pieces/{pid}/contorno").json()
	D = np.asarray(d["denso"], float)
	c = D.mean(axis=0)
	poly = np.round(c + (D - c) * f, 2).tolist()
	r = cl.post(f"/api/pieces/{pid}/contorno", json={"contour": poly, "origem": d["origem"], "tamanho": d["tamanho"], "nota": ""})
	assert r.status_code == 200, r.text
	return r.json()


def test_repor_desfaz_uma_gravacao_e_volta_ao_automatico(env):
	gui, cl, pid = env
	antes = _state(gui.path, pid)
	r = cl.post(f"/api/pieces/{pid}/contorno/repor", json={"para": "automatico"})
	assert r.status_code == 400 and "automático" in r.json()["error"]
	r1 = _save(cl, pid)
	assert r1["desfazer"] == {"para": "automatico", "linhas": 1}
	m1 = _state(gui.path, pid)
	assert m1["manual"] and m1["contour"] != antes["contour"]
	# um 2.º recorte desfaz-se para o 1.º, exato (a mesma linha outra vez, marcada «desfazer»)
	r2 = _save(cl, pid, 0.95)
	assert r2["desfazer"] == {"para": "registo", "n": 0, "linhas": 2}
	r = cl.post(f"/api/pieces/{pid}/contorno/repor", json=r2["desfazer"])
	assert r.status_code == 200, r.text
	lines = [o for o in OV.read_overrides(Project.open(gui.path)) if o.get("piece") == pid]
	assert lines[-1]["motivo"] == "desfazer" and lines[-1]["derivado_de"] == lines[0]["t"]
	assert lines[-1]["contour_px"] == lines[0]["contour_px"]
	assert _state(gui.path, pid) == m1
	# outra escrita pelo meio: o «Desfazer» antigo recusa-se e nada se escreve
	n = len(lines)
	r = cl.post(f"/api/pieces/{pid}/contorno/repor", json=r2["desfazer"])
	assert r.status_code == 400 and "mudou" in r.json()["error"]
	assert len([o for o in OV.read_overrides(Project.open(gui.path)) if o.get("piece") == pid]) == n
	# «Voltar ao recorte automático»: igual ao de antes; o seu «Desfazer» devolve o manual
	r = cl.post(f"/api/pieces/{pid}/contorno/repor", json={"para": "automatico"})
	assert r.status_code == 200, r.text
	assert r.json()["desfazer"] == {"para": "registo", "n": n - 1, "linhas": n + 1}
	assert OV.read_overrides(Project.open(gui.path))[-1]["metodo"] == OV.REPOSICAO
	assert _state(gui.path, pid) == antes
	r = cl.post(f"/api/pieces/{pid}/contorno/repor", json=r.json()["desfazer"])
	assert r.status_code == 200, r.text
	assert _state(gui.path, pid) == m1


def test_repor_corpo_invalido(env):
	gui, cl, pid = env
	assert cl.post(f"/api/pieces/{pid}/contorno/repor", json={"para": "x"}).status_code == 400
	assert cl.post(f"/api/pieces/{pid}/contorno/repor", json={"para": "registo", "n": 3}).status_code == 400
	assert cl.post("/api/pieces/P9999/contorno/repor", json={"para": "automatico"}).status_code == 404
	assert not os.path.exists(os.path.join(gui.path, OV.OVERRIDES_FILE)) or not OV.read_overrides(Project.open(gui.path))
