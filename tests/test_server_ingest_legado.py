"""Folhas de montadas e de blocos pela GUI (F5 parte 2, 2026-11-30): ``POST /api/ingest`` com ``tipo`` montado | blocos,
``pagina`` pNN e ``auto_anchor``, corrido pela fila com :func:`src.leitura.legacy.ingest_page`, o mesmo caminho do CLI
``python -m src.leitura.ingest --montado/--blocos pNN [--no-auto-anchor]``.

Sempre em projetos novos numa pasta temporária (perfil do puzzle real, nunca o projeto real): a mesma página pelo
CLI num projeto e pelo servidor noutro dá as mesmas peças (contornos, classe), os mesmos grupos (células locais,
candidatos, notas) e as mesmas fixações; a mesma página outra vez é um erro (as folhas importam-se uma vez);
``blocos`` nunca fixa; com «Fixar no tabuleiro automaticamente» desligado nenhum grupo fica fixado."""

import os

import numpy as np
import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import server as S  # noqa: E402
from src.leitura.ingest import main as imain  # noqa: E402
from src.projeto.state import Project, replay  # noqa: E402
from test_server_queue import _wait_idle  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = os.path.join(REPO, "projects", "alpes", "puzzle.json")
LEG = os.path.join(REPO, "images", "pieces", "legado")
MONTADO, BLOCOS = os.path.join(LEG, "montado_p01_300dpi.jpg"), os.path.join(LEG, "blocos_p01_300dpi.jpg")
REAL = os.path.normcase(os.path.abspath(os.path.join(REPO, "projects", "alpes")))

if not (os.path.exists(PROFILE) and os.path.exists(MONTADO) and os.path.exists(BLOCOS)):
	pytest.skip("perfil ou folhas do legado em falta", allow_module_level=True)


def _not_real(path):
	assert not os.path.normcase(os.path.abspath(path)).startswith(REAL), path      # nunca o projeto real


def _cli(path, page, kind, pnn, auto=True):
	_not_real(path)
	args = [page, f"--{kind}", pnn, "--project", path, "--profile", PROFILE] + ([] if auto else ["--no-auto-anchor"])
	assert imain(args) == 0
	return Project.open(path)


def _server(tmp, name):
	path = str(tmp / name)
	_not_real(path)
	Project.open_or_create(path, PROFILE).save()
	gui = S.Gui(path, prepare=False, use_image=False, uploads=str(tmp / f"up_{name}"), log=None, queue=True)
	return gui, TestClient(S.create_app(gui)), path


def _post(cl, page, tipo, pagina, auto=None):
	data = {"tipo": tipo, "pagina": pagina}
	if auto is not None:
		data["auto_anchor"] = "1" if auto else "0"
	with open(page, "rb") as fh:
		return cl.post("/api/ingest", files=[("files", (os.path.basename(page), fh, "image/jpeg"))], data=data)


def _summary(pr):
	pcs = sorted(pr.pieces.values(), key=lambda q: (q.scan_id, q.index_in_scan))
	out = {"pieces": [(q.id, q.scan_id, q.index_in_scan, q.lote, q.n_no_lote, q.cls, q.estado, q.celula, q.seccao_id,
					   q.same_as) for q in pcs],
		   "contours": [np.asarray(pr.contour_px(q.id)).round(3).tolist() for q in pcs],
		   "sections": {gid: {k: v for k, v in s.to_dict().items()} for gid, s in sorted(pr.sections.items())},
		   "scans": {sid: (sc.get("sha256"), sc.get("lote"), sc.get("kind")) for sid, sc in pr.model.scans.items()},
		   "board": [(lc, c["estado"], c["peca_id"]) for lc, c in pr.board.iter_cells() if c["estado"] != "vazia"]}
	return out


def _ok(pr):
	rb, rp = replay(pr.log_path, pr.profile)
	assert rb == pr.board and rp == pr.model.pieces_state()
	assert pr.check_invariants(disk=True) == []


def test_montado_e_blocos_iguais_ao_cli(tmp_path):
	a = _cli(str(tmp_path / "cli"), MONTADO, "montado", "p01")
	a = _cli(a.path, BLOCOS, "blocos", "p01")
	gui, cl, path = _server(tmp_path, "srv")
	try:
		r = _post(cl, MONTADO, "montado", "p01")
		assert r.status_code == 200, r.text
		q = _wait_idle(gui, timeout=600)
		r = _post(cl, BLOCOS, "blocos", "1")                  # «1» = p01
		assert r.status_code == 200, r.text
		q = _wait_idle(gui, timeout=600)
		jobs = {j["tipo"]: j for j in q["fila"]}
		assert jobs["montado"]["estado"] == "concluido" and jobs["montado"]["pagina_legado"] == "p01"
		assert jobs["blocos"]["estado"] == "concluido" and jobs["blocos"]["pagina_legado"] == "p01"
		assert jobs["montado"]["lote"] is None and jobs["montado"]["n_pecas"] > 0
		b = Project.open(path)
		sa, sb = _summary(a), _summary(b)
		assert sa == sb
		assert any(s.anchor.get("anchored") for s in b.sections.values() if s.kind == "montado")   # auto: alta fixa
		assert not any(s.anchor.get("anchored") for s in b.sections.values() if s.kind == "blocos")
		_ok(b)
		# a mesma página outra vez: erro (a folha já está no projeto), nada novo
		n0 = len(b.events())
		r = _post(cl, MONTADO, "montado", "p01")
		assert r.status_code == 200, r.text
		q = _wait_idle(gui, timeout=600)
		last = next(j for j in q["fila"] if j["id"] == r.json()["job"])
		assert last["estado"] == "falhado" and "já importada" in (last["erro"] or "")
		assert len(Project.open(path).events()) == n0
	finally:
		gui.stop()


def test_sem_fixar_automaticamente_e_validacao(tmp_path):
	a = _cli(str(tmp_path / "cli"), MONTADO, "montado", "p01", auto=False)
	gui, cl, path = _server(tmp_path, "srv")
	try:
		for data, txt in (({"tipo": "outro", "pagina": "p01"}, "tipo de folha"), ({"tipo": "montado", "pagina": "x"}, "página")):
			with open(MONTADO, "rb") as fh:
				r = cl.post("/api/ingest", files=[("files", ("m.jpg", fh, "image/jpeg"))], data=data)
			assert r.status_code == 400 and txt in r.text
		with open(MONTADO, "rb") as fh:
			r = cl.post("/api/ingest", files=[("files", ("m.jpg", fh, "image/jpeg"))], data={})
		assert r.status_code == 400 and "saco" in r.text                 # peças soltas sem saco
		r = _post(cl, MONTADO, "montado", "p01", auto=False)
		assert r.status_code == 200, r.text
		_wait_idle(gui, timeout=600)
		b = Project.open(path)
		assert _summary(a) == _summary(b)
		assert not any(s.anchor.get("anchored") for s in b.sections.values())
		_ok(b)
	finally:
		gui.stop()
