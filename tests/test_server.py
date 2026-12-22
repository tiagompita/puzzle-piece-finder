"""Tests for the web GUI server (:mod:`src.interface.server`) on a synthetic project (fast).

The project is the one of ``tests/test_query.py`` (a placed piece, its loose twin scanned
at another angle and a decoy; the real ``find_twin`` without the image proposes the twin).
Writes go through ``POST /api/confirm`` and must keep ``board == replay(log)`` and the
invariants. The legend test checks that every ``b-*`` class used by ``src/interface/web`` (the SVG
overlay of the board) has a row in :data:`src.interface.server.LEGEND` and vice versa.
"""

import os
import re
import time

import cv2
import numpy as np
import pytest
from PIL import Image

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.interface import server as S  # noqa: E402
from src.projeto.state import Project, replay  # noqa: E402
from test_query import _project  # noqa: E402

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "interface", "web")


@pytest.fixture
def env(tmp_path):
    from src.encaixe.query import run_query
    pr, placed, tw, dec = _project(tmp_path)
    run_query(pr, use_image=False)
    gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
    return gui, TestClient(S.create_app(gui)), placed, tw, dec


def _ok_on_disk(path):
    pr = Project.open(path)
    assert pr.check_invariants(disk=True) == []
    rb, _ = replay(pr.log_path, pr.profile)
    assert rb == pr.board
    return pr


def _jpeg_shape(content):
    assert content[:2] == b"\xff\xd8"
    img = cv2.imdecode(np.frombuffer(content, np.uint8), cv2.IMREAD_COLOR)
    return img.shape


# ---------------------------------------------------------------- pure helpers
def test_changed_cells_and_patch_regions():
    a = [("vazia", None)] * 12
    b = list(a)
    b[0] = ("colocada", "P0001")
    b[7] = ("ocupada_legado", None)
    assert S.changed_cells(a, b, cols=4) == [(1, 1), (2, 4)]
    assert S.patch_regions([(1, 1), (2, 4)], rows=3, cols=4) == [(1, 1, 2, 2), (1, 3, 3, 4)]


# ---------------------------------------------------------------- reads
def test_board_json_and_raster(env):
    gui, cl, placed, tw, dec = env
    r = cl.get("/api/board")
    assert r.status_code == 200
    b = r.json()
    assert (b["rows"], b["cols"]) == (4, 6) and len(b["cells"]) == 4 and len(b["cells"][0]) == 6
    assert b["cells"][1][2] == {"estado": "colocada", "peca_id": placed, "fonte": "log"}
    assert b["progresso"]["colocadas"] == 1 and b["progresso"]["total"] == 24
    assert {row["id"] for row in b["legend"]} >= {"peca", "vazia", "fantasma", "borda", "alvo"}   # F6 passo 2: sem «buscar»/«selecao»
    assert len(b["borda_em_falta"]) == 16                      # 4 x 6 grid: every border cell is empty
    r = cl.get("/api/board.jpg?ppc=60")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert _jpeg_shape(r.content)[:2] == (240, 360)
    small = cl.get("/api/board.jpg?ppc=10")
    assert _jpeg_shape(small.content)[:2] == (40, 60)
    reg = cl.get("/api/board.jpg?ppc=120&region=2,2,3,4")
    assert _jpeg_shape(reg.content)[:2] == (240, 360)
    assert cl.get("/api/board.jpg?ppc=200").status_code == 400          # full board above MAX_FULL_PPC
    assert os.path.exists(gui.pr.p("render", "gui", "board_60.jpg"))


def test_fetch_cell_pieces_sheets_ghosts_lots(env):
    gui, cl, placed, tw, dec = env
    f = cl.get("/api/fetch").json()
    e = next(x for x in f["entries"] if x["piece"] == tw)
    assert e["cell"] == [3, 4] and e["decision"] == "aceite" and e["razoes_txt"]
    assert any("forma" in t for t in e["razoes_txt"])
    c = cl.get("/api/cell/3/4").json()
    assert c["estado"] == "vazia" and c["gemea"]["cell"] == [2, 3] and c["gemea"]["peca"]["id"] == placed
    assert [p["piece"] for p in c["propostas"]] == [tw]
    assert c["fantasma"] is not None and c["fantasma"]["piece"] == placed
    assert cl.get("/api/cell/9/9").status_code == 404
    z = cl.get("/api/cell/3/4/zoom.jpg?side=both&dpi=100")
    assert z.status_code == 200 and z.content[:2] == b"\xff\xd8"
    g = cl.get("/api/ghosts").json()
    assert [x["cell"] for x in g["fantasmas"]] == [[3, 4]] and g["rotacao_gemea_deg"] == 180.0
    assert len(g["fantasmas"][0]["path"]) >= 20
    p = cl.get(f"/api/pieces/{tw}").json()
    assert p["estado"] == "solta" and p["pose_origem"] == "proposta"
    assert abs(p["pose_tabuleiro"] - e["theta_deg"]) < 1e-6
    png = cl.get(f"/api/pieces/{tw}.png?pose=board&size=120")
    assert png.status_code == 200 and png.headers["x-pose"] == "board" and png.content[:4] == b"\x89PNG"
    png2 = cl.get(f"/api/pieces/{placed}.png?pose=scan&size=64")
    assert png2.headers["x-pose"] == "scan"
    # 2026-12-16: a miniatura «como digitalizada» fica em disco e um servidor novo devolve-a igual sem a redesenhar
    pasta = gui.pr.p("render", "gui", "miniaturas")
    assert [f for f in os.listdir(pasta) if f.startswith(placed + "_")]
    gui._pieces.clear()
    assert cl.get(f"/api/pieces/{placed}.png?pose=scan&size=64").content == png2.content
    # e o pré-aquecimento em fundo faz as miniaturas de todas as peças (128 px), sem as pôr na memória
    gui._pieces.clear()
    gui._warm_thumbs()
    assert not gui._pieces
    for pid in (placed, tw, dec):
        assert [f for f in os.listdir(pasta) if f.startswith(pid + "_")]
    a = cl.get(f"/api/pieces/{tw}.png?pose=scan&size=128").content
    gui._pieces.clear()
    import shutil
    shutil.rmtree(pasta)
    assert cl.get(f"/api/pieces/{tw}.png?pose=scan&size=128").content == a     # o do disco = o desenhado na hora
    assert cl.get("/api/pieces/P9999").status_code == 404
    sh = cl.get(f"/api/sheets/{gui.pr.piece(tw).scan_id}.jpg?highlight={tw}&max=400")
    assert sh.status_code == 200 and max(_jpeg_shape(sh.content)[:2]) <= 400
    lots = cl.get("/api/lots").json()
    assert [x["lote"] for x in lots] == [3]
    assert lots[0]["n"] == 3 and len(lots[0]["folhas"]) == 1
    assert {q["id"]: q["estado"] for q in lots[0]["pecas"]} == {placed: "colocada", tw: "solta", dec: "solta"}
    assert cl.get("/api/sections").status_code == 404                 # saiu com a GUI antiga (F6 passo 2)
    st = cl.get("/api/status").json()
    assert st["estado"] == "pronto" and st["job"] is None


# ---------------------------------------------------------------- writes
def test_confirm_place_then_unplace(env):
    gui, cl, placed, tw, dec = env
    before = cl.get("/api/board.jpg?ppc=60").content
    seq0 = gui.seq
    r = cl.post("/api/confirm", json={"acao": "place", "piece": tw, "cell": [3, 4]})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] and d["invariantes"] == [] and d["celulas_mudadas"] == [[3, 4]]
    names = [n for _, n, _ in gui.events_after(seq0)]
    assert "board_changed" in names and "fetch_changed" in names
    pr = _ok_on_disk(gui.path)
    assert pr.board[(3, 4)]["estado"] == "colocada" and pr.board[(3, 4)]["peca_id"] == tw
    assert any(ev["action"] == "twin_confirmed" and ev["piece"] == tw for ev in pr.events())
    assert cl.get("/api/board").json()["cells"][2][3]["peca_id"] == tw
    after = cl.get("/api/board.jpg?ppc=60").content                    # patched raster
    assert after != before and _jpeg_shape(after)[:2] == (240, 360)
    assert not [x for x in cl.get("/api/fetch").json()["entries"] if x["piece"] == tw]
    assert cl.get("/api/cell/3/4").json()["pode_desfazer"] is True
    # placing on an occupied cell is refused, nothing logged
    n_log = len(pr.events())
    r = cl.post("/api/confirm", json={"acao": "place", "piece": dec, "cell": [3, 4]})
    assert r.status_code == 400 and "já tem" in r.json()["error"]
    assert len(Project.open(gui.path).events()) == n_log
    # undo
    r = cl.post("/api/confirm", json={"acao": "unplace", "piece": tw})
    assert r.status_code == 200, r.text
    pr = _ok_on_disk(gui.path)
    assert pr.board[(3, 4)]["estado"] == "vazia" and pr.piece(tw).estado == "solta"


def test_confirm_place_applies_proposal_pose(env):
    """'Coloquei' keeps the list's pose: the log, the registration and the card all show it."""
    from src.encaixe.query import wrap180
    gui, cl, placed, tw, dec = env
    e = next(x for x in cl.get("/api/fetch").json()["entries"] if x["piece"] == tw)
    assert e["pose_known"] and e["theta_deg"] is not None
    r = cl.post("/api/confirm", json={"acao": "place", "piece": tw, "cell": [3, 4]})
    assert r.status_code == 200, r.text
    pr = _ok_on_disk(gui.path)
    ev = [x for x in pr.events() if x["action"] == "placed" and x["piece"] == tw][-1]
    assert ev["theta_deg"] == pytest.approx(e["theta_deg"])
    png = cl.get(f"/api/pieces/{tw}.png?pose=board&size=120")
    assert png.headers["x-pose"] == "board"
    assert abs(wrap180(float(png.headers["x-pose-theta"]) - e["theta_deg"])) <= 2.0
    p = cl.get(f"/api/pieces/{tw}").json()
    assert p["pose_origem"] == "registo" and abs(wrap180(p["pose_tabuleiro"] - e["theta_deg"])) <= 2.0
    # undo: the pose goes with the placement
    assert cl.post("/api/confirm", json={"acao": "unplace", "piece": tw}).status_code == 200
    assert Project.open(gui.path).piece(tw).theta_deg is None


def test_confirm_reject_position_known_discard_and_errors(env):
    gui, cl, placed, tw, dec = env
    r = cl.post("/api/confirm", json={"acao": "position_known", "piece": tw, "cell": [3, 4]})
    assert r.status_code == 200, r.text
    pr = _ok_on_disk(gui.path)
    assert pr.piece(tw).estado == "posicao_conhecida" and pr.piece(tw).celula == (3, 4)
    assert cl.get("/api/board").json()["posicoes_conhecidas"][0]["piece"] == tw
    r = cl.post("/api/confirm", json={"acao": "discard", "piece": dec})
    assert r.status_code == 200 and Project.open(gui.path).piece(dec).estado == "descartada"
    assert cl.post("/api/confirm", json={"acao": "voar", "piece": tw}).status_code == 400
    assert cl.post("/api/confirm", json={"acao": "place", "piece": "P9999", "cell": [1, 1]}).status_code == 400
    assert cl.post("/api/confirm", json={"acao": "reject", "piece": dec}).status_code == 400   # no proposal
    gui.job = "importar x"
    assert cl.post("/api/confirm", json={"acao": "discard", "piece": tw}).status_code == 409
    gui.job = None
    _ok_on_disk(gui.path)


def test_confirm_cell_full_and_empty(env):
    """User hints: 'cell_full' blocks the twin proposal of that cell, 'cell_empty' gives it back."""
    gui, cl, placed, tw, dec = env
    assert any(e["piece"] == tw and e["cell"] == [3, 4] for e in cl.get("/api/fetch").json()["entries"])
    r = cl.post("/api/confirm", json={"acao": "cell_full", "cell": [3, 4]})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["celula"]["estado"] == "ocupada_legado" and j["celula"]["pista"] and not j["celula"]["por_confirmar"]
    assert "marcada por ti" in j["celula"]["estado_txt"]
    assert [3, 4] in j["celulas_mudadas"]
    assert {v["dir"] for v in j["vizinhas"]} == {"N", "E", "S", "O"}
    assert next(v for v in j["vizinhas"] if v["cell"] == [2, 4])["ocupada"] is False
    pr = _ok_on_disk(gui.path)
    assert pr.board[(3, 4)] == {"estado": "ocupada_legado", "peca_id": None, "fonte": "tiago", "foto_id": None}
    assert not any(e["piece"] == tw and e["cell"] == [3, 4] for e in cl.get("/api/fetch").json()["entries"])
    assert cl.get("/api/board").json()["cells"][2][3]["fonte"] == "tiago"
    # empty again (the user's word): the twin proposal comes back
    r = cl.post("/api/confirm", json={"acao": "cell_empty", "cell": [3, 4]})
    assert r.status_code == 200, r.text
    assert r.json()["celula"]["estado"] == "vazia" and "marcada por ti" in r.json()["celula"]["estado_txt"]
    assert any(e["piece"] == tw and e["cell"] == [3, 4] for e in cl.get("/api/fetch").json()["entries"])
    # errors: a placed cell cannot be marked empty; the cell is required and must be in the grid
    assert cl.post("/api/confirm", json={"acao": "cell_empty", "cell": [2, 3]}).status_code == 400
    assert cl.post("/api/confirm", json={"acao": "cell_full"}).status_code == 400
    assert cl.post("/api/confirm", json={"acao": "cell_full", "cell": [9, 9]}).status_code == 400
    _ok_on_disk(gui.path)


def test_legend_row_legado_says_unconfirmed():
    row = next(r for r in S.LEGEND if r["id"] == "legado")
    assert row["texto"] == "cheia na foto, por confirmar" and "marcada por ti" in row["detalhe"]
    assert S.cell_text({"estado": "ocupada_legado", "fonte": "foto"}).startswith("cheia na foto, por confirmar")
    assert S.cell_text({"estado": "ocupada_legado", "fonte": "tiago"}).startswith("montada, marcada por ti")


def test_ingest_endpoint(env, tmp_path):
    gui, cl, placed, tw, dec = env
    bg = np.full((900, 1300, 3), (40, 160, 60), np.uint8)
    for x, y, col in ((300, 320, (200, 40, 40)), (700, 330, (40, 60, 200))):
        bg[y:y + 210, x:x + 220] = col
    fp = tmp_path / "saco5.png"
    Image.fromarray(bg).save(fp)
    with open(fp, "rb") as f:
        r = cl.post("/api/ingest", files={"file": ("saco 5.png", f, "image/png")}, data={"lote": "5", "dpi": "300"})
    assert r.status_code == 200, r.text
    assert os.path.basename(r.json()["ficheiro"]).startswith("lote05_")
    t0 = time.time()
    while gui.job and time.time() - t0 < 120:
        time.sleep(0.2)
    assert gui.job is None
    msgs = [d.get("etapa") for _, n, d in gui.events_after(0) if n == "ingest_progress"]
    assert msgs[0] == "segmentar" and msgs[-1] == "pronto", gui.job_log
    lots = {x["lote"]: x for x in cl.get("/api/lots").json()}
    assert lots[5]["n"] == 2 and [q["n_no_lote"] for q in lots[5]["pecas"]] == [1, 2]
    assert os.path.exists(os.path.join(gui.uploads, os.listdir(gui.uploads)[0]))
    _ok_on_disk(gui.path)


# ---------------------------------------------------------------- start-up rule
def test_prepare_runs_rebuild_when_assets_missing(env, monkeypatch):
    gui, cl, placed, tw, dec = env
    import shutil
    from src.desenho import render
    shutil.rmtree(gui.pr.p("render"), ignore_errors=True)
    assert "render" in S.missing_assets(gui.pr)
    calls = []

    def fake_rebuild(project, progress=print, **kw):
        calls.append(project.path)
        progress("regenerado (falso)")
        os.makedirs(project.p("render"), exist_ok=True)
        return {"scans": {}, "errors": [], "overlays": []}

    monkeypatch.setattr(render, "rebuild_assets", fake_rebuild)
    # the hand-made pieces of _project (bbox +10 px, polygon area) are not what an ingest writes: keep the
    # stale-asset check of the start-up (test_prepare_rebuilds_stale_assets_after_pull) out of this test
    monkeypatch.setattr(render, "stale_assets", lambda project: {"sheets": {}, "pecas": {}, "n_pecas": 0, "n_folhas": 0})
    g2 = S.Gui(gui.path, prepare=True, use_image=False, log=None)
    t0 = time.time()
    while not any(n == "ready" for _, n, _ in g2.events_after(0)) and time.time() - t0 < 60:
        time.sleep(0.1)
    assert calls == [g2.path] and g2.state == "pronto"
    assert any("regenerado (falso)" in m for m in g2.prep_log)
    assert os.path.exists(g2.pr.p("render", "gui", "board_60.jpg"))


# ---------------------------------------------------------------- legend coverage
def test_legend_covers_every_board_class():
	# F1a (2026-11-11): the board's JS / CSS moved to board.js / board.css (utilities to core.js). F6 passo 2
	# (2026-12-06): the old GUI (app.js / app.css / index.html) is gone; the shell is novo/, whose buttons also use
	# ``b-`` ids (b-encaixa, .b-mais-cartao), so the overlay classes are read from board.css and from cls() only
	def rd(*names):
		return "\n".join(open(os.path.join(WEB, n), encoding="utf-8").read() for n in names)
	novo = sorted(os.path.join("novo", n) for n in os.listdir(os.path.join(WEB, "novo")) if n.endswith(".js"))
	css = rd("board.css")
	js = rd("core.js", "board.js", *novo)
	used = set(re.findall(r"\.(b-[a-z][a-z-]*[a-z])", css))
	legend = {row["classe"] for row in S.LEGEND if row["classe"]}
	assert used, "no b-* class found in board.css"
	assert used <= legend, f"classes without a legend row: {sorted(used - legend)}"
	assert legend <= used, f"legend rows without a style: {sorted(legend - used)}"
	ids = {row["id"] for row in S.LEGEND}
	for i in re.findall(r'cls\("([a-z_]+)"\)', js):
		assert i in ids, f"the GUI uses legend id {i!r} not in LEGEND"
	# every SVG row is drawn by the GUI (its id appears in the shell or the board), so the full legend of
	# Diagnóstico never lists a symbol the board cannot show
	drawn = {row["id"] for row in S.LEGEND if row["tipo"] == "svg" and re.search(r'["\']' + row["id"] + r'["\']', js)}
	assert drawn == {row["id"] for row in S.LEGEND if row["tipo"] == "svg"}, sorted({row["id"] for row in S.LEGEND if row["tipo"] == "svg"} - drawn)
	assert all(row["rotulo"] and row["texto"] for row in S.LEGEND)


# ---------------------------------------------------------------- item 6: coloca agora / guarda com posição
def _twin_entry(client):
    es = [e for e in client.get("/api/fetch").json()["entries"] if e.get("piece")]
    assert es
    return es[0]


def test_fetch_group_guarda_posicao_without_neighbour(env):
    gui, client, placed, tw, dec = env
    e = _twin_entry(client)
    assert e["vizinhas_montadas"] == 0
    assert e["grupo"] == "guarda_posicao"


def test_fetch_group_foto_neighbour_does_not_count(env):
    gui, client, placed, tw, dec = env
    e = _twin_entry(client)
    l, c = e["cell"]
    nb = gui.pr.board.neighbours((l, c))[0]
    gui.pr.log_event("cell_occupied_by_photo", cell=list(nb), photo="F0001")
    assert gui.pr.board[nb]["estado"] == "ocupada_legado"
    gui._known_stat = gui._log_stat()
    e = _twin_entry(client)
    assert e["vizinhas_montadas"] == 0 and e["grupo"] == "guarda_posicao"


def test_fetch_group_coloca_agora_with_placed_neighbour(env):
    gui, client, placed, tw, dec = env
    e = _twin_entry(client)
    l, c = e["cell"]
    nb = [n for n in gui.pr.board.neighbours((l, c)) if gui.pr.board[n]["estado"] == "vazia"][0]
    gui.pr.place(dec, nb, theta_deg=0.0)
    gui.pr.save()
    gui._known_stat = gui._log_stat()
    e = _twin_entry(client)
    assert e["vizinhas_montadas"] >= 1 and e["grupo"] == "coloca_agora"


# ---------------------------------------------------------------- item 9: reportar
def test_report_roundtrip(env):
    from src.projeto import reports
    gui, client, placed, tw, dec = env
    ver = gui.version()
    r = client.post("/api/report", json={"tipo": "mal_lida", "texto": "recorte cortado", "piece": placed,
                                         "cell": [2, 3], "vista": "celula"})
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["id"] == "R0001" and rep["estado"] == "aberto" and rep["piece"] == placed
    assert os.path.exists(gui.pr.p(rep["captura"]))
    assert os.path.exists(os.path.join(gui.path, "reports.jsonl"))
    acts = [ev["action"] for ev in gui.pr.events()]
    assert "report" in acts
    assert gui.version() > ver and gui._known_stat == gui._log_stat()     # our own write: no reopen
    got = client.get("/api/reports").json()["reports"]
    assert [x["id"] for x in got] == ["R0001"]
    assert client.post("/api/report", json={"tipo": "xx"}).status_code == 400
    # a second report of a piece without cell uses the piece crop
    r2 = client.post("/api/report", json={"tipo": "outro", "piece": tw}).json()
    assert r2["id"] == "R0002" and r2["captura"].endswith(".png")
    # close
    c = reports.close_report(gui.pr, "R0001", "feito")
    assert c["estado"] == "fechado" and c["nota"] == "feito"
    assert "report_closed" in [ev["action"] for ev in gui.pr.events()]
    assert [x["id"] for x in reports.list_reports(gui.pr)] == ["R0002"]
    assert "error" in reports.close_report(gui.pr, "R0001")
    # reopen and replay with report events
    pr = _ok_on_disk(gui.path)
    assert len(reports.list_reports(pr, only_open=False)) == 2


def test_report_edit_endpoint(env):
    """``POST /api/report/{id}/edit`` appends an edit event (append-only) and returns the edited report."""
    gui, client, placed, tw, dec = env
    rep = client.post("/api/report", json={"tipo": "outro", "texto": "primeiro", "piece": tw}).json()
    with open(os.path.join(gui.path, "reports.jsonl"), encoding="utf-8") as f:
        before = f.read().splitlines()
    r = client.post(f"/api/report/{rep['id']}/edit", json={"tipo": "nao_encaixa", "texto": "segundo"})
    assert r.status_code == 200, r.text
    assert r.json()["texto"] == "segundo" and r.json()["tipo"] == "nao_encaixa" and r.json()["n_edicoes"] == 1
    with open(os.path.join(gui.path, "reports.jsonl"), encoding="utf-8") as f:
        after = f.read().splitlines()
    assert after[:len(before)] == before and len(after) == len(before) + 1
    assert gui._known_stat == gui._log_stat()                                   # our own write: no reopen
    assert client.post("/api/report/R9999/edit", json={"texto": "x"}).status_code == 404
    assert client.post(f"/api/report/{rep['id']}/edit", json={"tipo": "xx"}).status_code == 400


def test_report_edit_endpoint_rejects_bad_types(env):
    """A body that is not an object, or ``tipo`` / ``texto`` that are not strings, answer 400 (never 500) and
    write nothing."""
    gui, client, placed, tw, dec = env
    rep = client.post("/api/report", json={"tipo": "outro", "texto": "x", "piece": tw}).json()
    path = os.path.join(gui.path, "reports.jsonl")
    n0 = open(path, encoding="utf-8").read()
    url = f"/api/report/{rep['id']}/edit"
    bad = [["tipo", "texto"], "texto", 3, None,                       # body not an object
           {"tipo": ["mal_lida"]}, {"tipo": {"a": 1}}, {"tipo": 3},   # tipo not a string (a list used to be a 500)
           {"texto": 3}, {"texto": ["a"]}, {"texto": {"a": 1}}]       # texto not a string
    for body in bad:
        r = client.post(url, json=body)
        assert r.status_code == 400, (body, r.status_code, r.text)
    assert open(path, encoding="utf-8").read() == n0


def test_report_estado_endpoint(env):
    """``POST /api/report/{id}/estado``: close / reopen / delete / restore, each one a single appended line in
    ``reports.jsonl`` and one in the log; 404 for unknown, 400 for invalid transitions."""
    gui, client, placed, tw, dec = env
    rep = client.post("/api/report", json={"tipo": "outro", "texto": "x", "piece": tw}).json()
    rid, path = rep["id"], os.path.join(gui.path, "reports.jsonl")

    def lines():
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()

    def go(acao, nota=None):
        before, ver = lines(), gui.version()
        body = {"acao": acao} if nota is None else {"acao": acao, "nota": nota}
        r = client.post(f"/api/report/{rid}/estado", json=body)
        if r.status_code == 200:
            after = lines()
            assert after[:len(before)] == before and len(after) == len(before) + 1
            assert gui._known_stat == gui._log_stat()                               # our own write: no reopen
        return r

    r = go("close", "feito")
    assert r.status_code == 200 and r.json()["estado"] == "fechado" and r.json()["nota"] == "feito"
    assert go("close").status_code == 400
    assert go("reopen").json()["estado"] == "aberto"
    assert go("delete").json()["estado"] == "eliminado"
    assert client.get("/api/reports?todos=true").json()["reports"] == []
    assert [x["id"] for x in client.get("/api/reports?todos=true&eliminados=true").json()["reports"]] == [rid]
    assert go("restore").json()["estado"] == "aberto"
    assert go("restore").status_code == 400
    assert go("explodir").status_code == 400
    assert client.post("/api/report/R9999/estado", json={"acao": "close"}).status_code == 404
    for bad in (["close"], 3, {"acao": 3}, {}, {"acao": "close", "nota": 3}):
        assert client.post(f"/api/report/{rid}/estado", json=bad).status_code == 400, bad
    acts = [ev["action"] for ev in gui.pr.events()]
    for a in ("report_closed", "report_reopened", "report_deleted", "report_restored"):
        assert a in acts
    _ok_on_disk(gui.path)


def test_report_captura_endpoint(env):
    gui, client, placed, tw, dec = env
    r1 = client.post("/api/report", json={"tipo": "outro", "cell": [2, 3]}).json()        # jpg capture of the cell
    r2 = client.post("/api/report", json={"tipo": "outro", "texto": "geral"}).json()      # no capture
    c = client.get(f"/api/reports/{r1['id']}/captura")
    assert c.status_code == 200 and c.headers["content-type"] == "image/jpeg"
    with open(gui.pr.p(r1["captura"]), "rb") as f:
        assert c.content == f.read()
    assert client.get(f"/api/reports/{r2['id']}/captura").status_code == 404
    assert client.get("/api/reports/R9999/captura").status_code == 404
    # a capture file that vanished is a 404, not a 500
    os.remove(gui.pr.p(r1["captura"]))
    assert client.get(f"/api/reports/{r1['id']}/captura").status_code == 404


def test_suspeitas_endpoint_and_event(env):
    gui, client, placed, tw, dec = env
    r = client.get("/api/suspeitas")
    assert r.status_code == 200, r.text
    d = r.json()
    assert isinstance(d["items"], list) and d["items"] == []
    assert d["summary"]["n_colocadas"] == 1 and d["summary"]["n_verificadas"] == 1 and d["summary"]["n_impossivel"] == 0
    seq0 = gui.seq
    assert client.post("/api/confirm", json={"acao": "place", "piece": tw, "cell": [3, 4]}).status_code == 200
    gui.wait_suspeitas()          # after the answer, and after the hole ranking (2026-12-15)
    ev = [data for _, n, data in gui.events_after(seq0) if n == "suspeitas_changed"]
    assert ev and ev[-1]["n_colocadas"] == 2
    assert client.get("/api/suspeitas").json()["summary"]["n_colocadas"] == 2


# ---------------------------------------------------------------- contour editor (manual overrides, §18)
def _editor_contour(d, dx=6.0):
    """What the editor saves (crop px) after pushing its rightmost handles out by ``dx`` px: the handles,
    with the untouched stretches expanded back to ``denso`` (as the JS ``cedExpanded``)."""
    from src.desenho import overrides as OV
    c = np.asarray(d["contour"], float)
    x = c[:, 0]
    moved = x > x.min() + 0.8 * (x.max() - x.min())
    c[moved, 0] += dx
    n = len(c)
    oi = [None if moved[i] else d["indices"][i] for i in range(n)]
    keep = [not (moved[i] or moved[(i + 1) % n]) for i in range(n)]
    return OV.expand_polygon(d["denso"], c, oi, keep).tolist()


@pytest.mark.parametrize("which", ["tw", "placed"])
def test_contorno_get_preview_save(env, which):
    from src.desenho import overrides as OV
    gui, cl, placed, tw, dec = env
    pid = tw if which == "tw" else placed
    d = cl.get(f"/api/pieces/{pid}/contorno").json()
    assert d["piece"] == pid and d["manual_override"] is False and d["nota"] == ""
    assert d["margem_px"] == round(3.0 / d["mmpp"]) and len(d["contour"]) >= 20
    x0, y0 = d["origem"]
    bx, by, bw, bh = d["bbox"]
    assert x0 == max(0, bx - d["margem_px"]) and y0 == max(0, by - d["margem_px"])
    png = cl.get(d["crop_png_url"])
    assert png.status_code == 200 and png.content[:4] == b"\x89PNG"
    im = cv2.imdecode(np.frombuffer(png.content, np.uint8), cv2.IMREAD_UNCHANGED)
    assert im.shape == (d["tamanho"][1], d["tamanho"][0], 3)
    c = _editor_contour(d)
    body = {"contour": c, "origem": d["origem"], "tamanho": d["tamanho"]}
    n_log = len(Project.open(gui.path).events())
    # invalid outlines: 400 with the reason, nothing written
    bow = c[: len(c) // 2] + c[len(c) // 2:][::-1]
    r = cl.post(f"/api/pieces/{pid}/contorno", json=dict(body, contour=bow))
    assert r.status_code == 400 and "cruza" in r.json()["error"]
    r = cl.post(f"/api/pieces/{pid}/contorno", json=dict(body, contour=c[:10]))
    assert r.status_code == 400 and "pelo menos" in r.json()["error"]
    assert cl.post(f"/api/pieces/{pid}/contorno", json={"origem": d["origem"]}).status_code == 400
    assert not os.path.exists(OV.overrides_path(gui.pr))
    assert len(Project.open(gui.path).events()) == n_log
    # save
    seq0 = gui.seq
    r = cl.post(f"/api/pieces/{pid}/contorno", json=dict(body, nota="comido à direita"))
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["ok"] and s["invariantes"] == [] and s["piece"]["contorno_manual"] is True
    assert s["piece"]["contorno_nota"] == "comido à direita" and s["piece"]["flags"]["manual_override"] is True
    assert s["piece"]["area_mm2"] > s["antes"]["area_mm2"]
    names = [n for _, n, _ in gui.events_after(seq0)]
    assert "board_changed" in names and "piece_changed" in names and "fetch_changed" in names
    pr = _ok_on_disk(gui.path)
    evs = [e for e in pr.events()[n_log:] if e["action"] == "piece_resegmented"]
    assert len(evs) == 1 and evs[0]["motivo"] == "manual" and evs[0]["piece"] == pid
    assert len(OV.read_overrides(pr)) == 1
    d2 = cl.get(f"/api/pieces/{pid}/contorno").json()
    assert d2["manual_override"] is True and d2["nota"] == "comido à direita"
    assert np.allclose(np.asarray(d2["denso"]) + d2["origem"], np.asarray(c) + d["origem"], atol=0.01)
    assert len(d2["contour"]) == len(d2["indices"]) < len(d2["denso"])
    assert cl.get(f"/api/pieces/{pid}").json()["contorno_manual"] is True
    assert cl.get(f"/api/pieces/{pid}.png?pose=scan&size=120").status_code == 200
    if which == "placed":
        assert cl.get("/api/cell/2/3").json()["peca"]["contorno_manual"] is True
        assert [2, 3] in s["celulas_mudadas"]
    assert cl.get("/api/pieces/P9999/contorno").status_code == 404


def test_contorno_busy_is_409(env):
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{tw}/contorno").json()
    gui.job = "importar x"
    try:
        r = cl.post(f"/api/pieces/{tw}/contorno", json={"contour": _editor_contour(d), "origem": d["origem"]})
        assert r.status_code == 409
    finally:
        gui.job = None


def test_contorno_not_applied_is_logged(env, tmp_path):
    """A contour saved but not applied (scan sha256 changed: P0407, 2026-11-09) is an ``erro`` in the activity log."""
    import logging
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{tw}/contorno").json()
    with open(tmp_path / "scan.png", "ab") as f:       # same pixels, different sha256
        f.write(b"\0")
    got = []

    class _H(logging.Handler):
        def emit(self, rec):
            got.append((rec.levelno, rec.getMessage()))

    lg = logging.getLogger("ppf.erro")
    h = _H()
    lg.addHandler(h)
    old = lg.level
    lg.setLevel(logging.INFO)
    try:
        r = cl.post(f"/api/pieces/{tw}/contorno", json={"contour": _editor_contour(d), "origem": d["origem"]})
    finally:
        lg.removeHandler(h)
        lg.setLevel(old)
    assert "não aplicado" in r.text
    assert any(lv == logging.ERROR and tw in m and "não aplicado" in m and "sha256" in m for lv, m in got), got


# ---------------------------------------------------------------- stroke editor (POST …/contorno/resolver, TRACOS.md)
def _bump_lasso(d, w=14):
    """A ``peca`` lasso (crop px) sticking ``w`` px out of the right side of the current outline."""
    c = np.asarray(d["denso"], float)
    x1 = c[:, 0].max()
    yc = float(np.median(c[:, 1]))
    return {"ferramenta": "laco", "marca": "peca",
            "pontos": [[x1 - 10, yc - 12], [x1 + w, yc - 12], [x1 + w, yc + 12], [x1 - 10, yc + 12]]}


def _tip_lasso(d, w=20, half=14):
    """A peca lasso (crop px) over the rightmost point of the current outline, w px beyond it
    (connected to the piece, so the gain survives ``limpar``)."""
    c = np.asarray(d["denso"], float)
    k = int(np.argmax(c[:, 0]))
    x1, yc = c[k]
    return {"ferramenta": "laco", "marca": "peca",
            "pontos": [[x1 - 12, yc - half], [x1 + w, yc - half], [x1 + w, yc + half], [x1 - 12, yc + half]]}


def test_contorno_resolver(env):
    from src.desenho import overrides as OV
    from src.desenho import strokes as ST
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{tw}/contorno").json()
    assert d["tracos"] == [] and d["banda_mm"] == ST.BANDA_MM and d["solver_omissao"] in d["solvers"]
    w, h = d["tamanho"]
    body = {"tracos": [], "origem": d["origem"], "tamanho": d["tamanho"]}
    for solver in (None, "grabcut", "watershed", "limiar"):
        r = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=dict(body, solver=solver) if solver else body)
        assert r.status_code == 200, r.text
        s = r.json()
        assert s["valido"] is True and s["erro"] is None and s["solver"] == (solver or ST.SOLVER_OMISSAO)
        assert s["n_pontos"] == len(s["contour"]) >= 20 and s["origem"] == d["origem"] and s["ms"] > 0
        m = ST.rle_decode(s["mascara_rle"])
        assert m.shape == (h, w)
        assert abs(m.sum() - OV.polygon_area(s["contour"])) / m.sum() < 0.05
        dense = _fill_poly(d["denso"], (h, w))
        assert (m & dense).sum() / (m | dense).sum() > 0.95                    # flat synthetic piece: the same outline
    r = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=dict(body, tracos=[_bump_lasso(d)], iter=3)).json()
    assert r["valido"] and r["params"]["iters"] == 3 and r["area_mm2"] > d["area_mm2"]
    assert not os.path.exists(OV.overrides_path(gui.pr))                        # nothing written
    # an outline the save would refuse: valido false with the reason (still 200)
    huge = {"ferramenta": "laco", "marca": "peca", "pontos": [[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]}
    r = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=dict(body, tracos=[huge])).json()
    assert r["valido"] is False and "área" in r["erro"]


def _fill_poly(poly, shape):
    from src.desenho.maskcmp import fill_contour
    return fill_contour(poly, shape)


def test_contorno_resolver_errors(env):
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{tw}/contorno").json()
    url = f"/api/pieces/{tw}/contorno/resolver"
    base = {"tracos": [], "origem": d["origem"], "tamanho": d["tamanho"]}
    for bad, word in ((dict(base, tracos={"x": 1}), "lista"),
                      (dict(base, tracos=[{"ferramenta": "spray", "pontos": [[1, 1]]}]), "ferramenta"),
                      (dict(base, origem=[-5, 0]), "fora do scan"),
                      (dict(base, origem=[0, 0], tamanho=[99999, 10]), "fora do scan"),
                      (dict(base, solver="magia"), "solver"),
                      (dict(base, iter=0), "iter")):
        r = cl.post(url, json=bad)
        assert r.status_code == 400 and word in r.json()["error"], (bad, r.text)
    assert cl.post(url, json=[1, 2]).status_code == 400
    assert cl.post(url, content=b"{", headers={"content-type": "application/json"}).status_code == 400
    assert cl.post("/api/pieces/P9999/contorno/resolver", json=base).status_code == 404


def test_contorno_save_with_tracos(env):
    from src.desenho import overrides as OV
    from src.desenho import strokes as ST
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{tw}/contorno").json()
    lasso = _bump_lasso(d)
    body = {"tracos": [lasso], "origem": d["origem"], "tamanho": d["tamanho"], "solver": "grabcut", "iter": 2}
    s = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=body).json()
    assert s["valido"]
    n_log = len(Project.open(gui.path).events())
    r = cl.post(f"/api/pieces/{tw}/contorno", json=dict(body, contour=s["contour"], mascara_rle=s["mascara_rle"],
                                                       nota="traços"))
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["ok"] and "tracos" not in out["override"] and "auto_contour_px" not in out["override"]
    assert out["override"]["metodo"] == "tracos"
    pr = _ok_on_disk(gui.path)
    evs = [e for e in pr.events()[n_log:] if e["action"] == "piece_resegmented"]
    assert len(evs) == 1 and evs[0]["motivo"] == "manual" and evs[0]["piece"] == tw
    (line,) = OV.read_overrides(pr)
    assert line["metodo"] == "tracos" and line["auto_origem"] == "segmentacao" and line["nota"] == "traços"
    assert line["origem"] == d["origem"] and line["tamanho"] == d["tamanho"]
    assert line["solver"]["nome"] == "grabcut" and line["solver"]["params"]["iters"] == 2
    assert line["tracos"][0]["marca"] == "peca" and line["tracos"][0]["pontos"] == [[float(x), float(y)] for x, y in lasso["pontos"]]
    auto = np.asarray(line["auto_contour_px"])
    assert auto.dtype.kind == "i" and np.allclose(auto, np.round(np.asarray(d["denso"]) + d["origem"]))
    assert abs(line["auto_area_mm2"] - d["area_mm2"]) / d["area_mm2"] < 0.03
    m = ST.rle_decode(line["mascara_rle"])
    assert m.shape == (d["tamanho"][1], d["tamanho"][0])
    assert np.array_equal(m, _fill_poly(np.asarray(line["contour_px"]) - d["origem"], m.shape))
    # reopen: the strokes come back in the NEW crop (the bbox grew to the right, the origin may move)
    d2 = cl.get(f"/api/pieces/{tw}/contorno").json()
    assert d2["manual_override"] is True and len(d2["tracos"]) == 1
    p_new = np.asarray(d2["tracos"][0]["pontos"]) + d2["origem"]
    assert np.allclose(p_new, np.asarray(lasso["pontos"]) + d["origem"], atol=0.01)
    # the next save records the manual outline as the one it replaces
    s2 = cl.post(f"/api/pieces/{tw}/contorno/resolver", json={"tracos": d2["tracos"], "origem": d2["origem"],
                                                              "tamanho": d2["tamanho"]}).json()
    assert s2["valido"]
    assert cl.post(f"/api/pieces/{tw}/contorno", json={"contour": s2["contour"], "origem": d2["origem"],
                                                       "tamanho": d2["tamanho"], "tracos": d2["tracos"]}).status_code == 200
    last = OV.read_overrides(Project.open(gui.path))[-1]
    assert last["auto_origem"] == "manual" and last["solver"]["nome"] == ST.SOLVER_OMISSAO
    # bad stroke / mask size on save: 400, nothing more written
    n = len(OV.read_overrides(Project.open(gui.path)))
    bad = cl.post(f"/api/pieces/{tw}/contorno", json={"contour": s2["contour"], "origem": d2["origem"],
                                                      "tracos": [{"ferramenta": "x"}]})
    assert bad.status_code == 400 and "ferramenta" in bad.json()["error"]
    bad = cl.post(f"/api/pieces/{tw}/contorno", json={"contour": s2["contour"], "origem": d2["origem"], "tracos": [],
                                                      "mascara_rle": {"w": 2, "h": 2, "runs": [4]}})
    assert bad.status_code == 400 and "mascara_rle" in bad.json()["error"]
    assert len(OV.read_overrides(Project.open(gui.path))) == n


def test_contorno_save_vertices_records_auto(env):
    """A handle-editor save (no strokes) also records the outline it replaces (metodo vertices)."""
    from src.desenho import overrides as OV
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{placed}/contorno").json()
    r = cl.post(f"/api/pieces/{placed}/contorno", json={"contour": _editor_contour(d), "origem": d["origem"]})
    assert r.status_code == 200, r.text
    (line,) = OV.read_overrides(Project.open(gui.path))
    assert line["metodo"] == "vertices" and line["auto_origem"] == "segmentacao" and "tracos" not in line
    assert len(line["auto_contour_px"]) == len(d["denso"])


def test_prepare_rebuilds_stale_assets_after_pull(tmp_path):
    """A log pulled without its npz: the shrunk contour of one piece is re-segmented at start-up, 0 events."""
    from src.desenho import render
    from test_render import _ingested, _shrink_npz_contour
    pr, sid = _ingested(tmp_path)
    os.makedirs(pr.p("render", "gui"), exist_ok=True)         # assets present: only the stale check runs
    assert S.missing_assets(pr) == []
    pid = sorted(pr.pieces)[1]
    with np.load(pr.p("pieces", f"{sid}.npz")) as z:
        good = z[f"{pid}__contour_px"].copy()
    _shrink_npz_contour(pr, sid, pid)
    n_log = len(pr.events())
    g = S.Gui(pr.path, prepare=True, use_image=False, log=None)
    t0 = time.time()
    while not any(n == "ready" for _, n, _ in g.events_after(0)) and time.time() - t0 < 60:
        time.sleep(0.1)
    info = g.stale_info
    assert info["desatualizados_antes"] == 1 and info["refeitos"] == 1 and info["eventos"] == 0
    assert info["restantes"] == 0 and info["folhas"] == [sid] and info["erros"] == []
    with np.load(pr.p("pieces", f"{sid}.npz")) as z:
        assert np.array_equal(z[f"{pid}__contour_px"], good)
    assert len(Project.open(pr.path).events()) == n_log
    st = TestClient(S.create_app(g)).get("/api/status").json()
    assert st["ativos"]["refeitos"] == 1 and st["ativos"]["eventos"] == 0
    assert render.stale_assets(Project.open(pr.path))["n_pecas"] == 0
    # coherent start-up: nothing to redo
    g2 = S.Gui(pr.path, prepare=True, use_image=False, log=None)
    t0 = time.time()
    while not any(n == "ready" for _, n, _ in g2.events_after(0)) and time.time() - t0 < 60:
        time.sleep(0.1)
    assert g2.stale_info["desatualizados_antes"] == 0 and g2.stale_info["refeitos"] == 0


# ---------------------------------------------------------------- suspeitas: falso alarme + junção com reports
@pytest.fixture
def susp_env(tmp_path):
    """Row project of ``tests/test_consistency.py``: B (2,4) placed turned +90°, ``impossivel``."""
    from test_consistency import _row_project
    pr, ids = _row_project(tmp_path, rot_b=90.0)
    gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
    return gui, TestClient(S.create_app(gui)), ids


def test_suspeitas_report_aberto_join_and_event(susp_env):
    gui, cl, ids = susp_env
    b, a = ids["B"], ids["A"]
    d = cl.get("/api/suspeitas").json()
    assert [(x["piece"], x["grau"]) for x in d["items"]] == [(b, "impossivel")]
    assert d["items"][0]["report_aberto"] is None and d["n_em_reports"] == 0 and d["falsos_alarmes"] == []
    assert len(d["items"][0]["assinatura"]) == 12
    eval0 = gui._susp_eval[1]
    seq0 = gui.seq
    r1 = cl.post("/api/report", json={"tipo": "mal_colocada", "piece": b}).json()
    ev = [data for _, n, data in gui.events_after(seq0) if n == "suspeitas_changed"]
    assert ev and ev[-1]["n_impossivel"] == 1 and ev[-1]["n_em_reports"] == 1
    assert gui._susp_eval[1] is eval0              # a report write re-joins, it does not re-evaluate
    d = cl.get("/api/suspeitas").json()
    assert d["items"][0]["report_aberto"] == r1["id"] and d["n_em_reports"] == 1
    # a report of another piece does not count; a report without piece on the same cell does, the newest wins
    cl.post("/api/report", json={"tipo": "outro", "piece": a})
    r3 = cl.post("/api/report", json={"tipo": "outro", "cell": [2, 4]}).json()
    assert cl.get("/api/suspeitas").json()["items"][0]["report_aberto"] == r3["id"]
    seq1 = gui.seq
    for rid in (r1["id"], r3["id"]):
        assert cl.post(f"/api/report/{rid}/estado", json={"acao": "close", "nota": "ok"}).status_code == 200
    ev = [data for _, n, data in gui.events_after(seq1) if n == "suspeitas_changed"]
    assert len(ev) == 2 and ev[-1]["n_em_reports"] == 0
    d = cl.get("/api/suspeitas").json()
    assert d["items"][0]["report_aberto"] is None and d["n_em_reports"] == 0
    # editing an open report also re-joins
    r4 = cl.post("/api/report", json={"tipo": "outro", "piece": b}).json()
    seq2 = gui.seq
    assert cl.post(f"/api/report/{r4['id']}/edit", json={"texto": "x"}).status_code == 200
    assert [n for _, n, _ in gui.events_after(seq2)].count("suspeitas_changed") == 1


def test_suspeitas_falso_alarme_and_restaurar_endpoints(susp_env):
    gui, cl, ids = susp_env
    b, a = ids["B"], ids["A"]
    item = cl.get("/api/suspeitas").json()["items"][0]
    n0 = len(Project.open(gui.path).events())
    # errors: grade not flagged / invalid / body not an object / unknown piece; nothing written
    r = cl.post(f"/api/suspeitas/{b}/falso-alarme", json={"grau": "recorte"})
    assert r.status_code == 400 and r.json()["error"] == f"{b} não está sinalizada como recorte"
    assert cl.post(f"/api/suspeitas/{a}/falso-alarme", json={"grau": "impossivel"}).status_code == 400
    assert cl.post(f"/api/suspeitas/{b}/falso-alarme", json={"grau": "xx"}).status_code == 400
    assert cl.post(f"/api/suspeitas/{b}/falso-alarme", json=["impossivel"]).status_code == 400
    assert cl.post("/api/suspeitas/P9999/falso-alarme", json={"grau": "impossivel"}).status_code == 404
    assert cl.post(f"/api/suspeitas/{b}/restaurar", json={"grau": "impossivel"}).status_code == 400   # no mark yet
    assert len(Project.open(gui.path).events()) == n0
    # busy -> 409
    gui.job = "importar x"
    try:
        assert cl.post(f"/api/suspeitas/{b}/falso-alarme", json={"grau": "impossivel"}).status_code == 409
        assert cl.post(f"/api/suspeitas/{b}/restaurar", json={"grau": "impossivel"}).status_code == 409
    finally:
        gui.job = None
    seq0 = gui.seq
    r = cl.post(f"/api/suspeitas/{b}/falso-alarme", json={"grau": "impossivel", "nota": " visto na mesa "})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] and d["piece"] == b and d["grau"] == "impossivel" and d["assinatura"] == item["assinatura"]
    assert d["summary"]["n_impossivel"] == 0 and d["summary"]["n_falsos_alarmes"] == 1 and d["invariantes"] == []
    assert [data for _, n, data in gui.events_after(seq0) if n == "suspeitas_changed"][-1]["n_falsos_alarmes"] == 1
    pr = _ok_on_disk(gui.path)
    evs = pr.events()
    assert len(evs) == n0 + 1 and evs[-1]["action"] == "suspect_dismissed" and evs[-1]["nota"] == "visto na mesa"
    s = cl.get("/api/suspeitas").json()
    assert s["items"] == [] and [(f["piece"], f["estado"]) for f in s["falsos_alarmes"]] == [(b, "ativo")]
    r = cl.post(f"/api/suspeitas/{b}/restaurar", json={"grau": "impossivel"})
    assert r.status_code == 200 and r.json()["summary"]["n_impossivel"] == 1 and r.json()["summary"]["n_falsos_alarmes"] == 0
    pr = _ok_on_disk(gui.path)
    assert len(pr.events()) == n0 + 2 and pr.events()[-1]["action"] == "suspect_restored" and pr.falsos_alarmes == {}
    assert [x["piece"] for x in cl.get("/api/suspeitas").json()["items"]] == [b]


# ---------------------------------------------------------------- pose manual («Editar posicionamento»)
def test_pose_get_contour_neighbours_and_svg(susp_env):
    gui, cl, ids = susp_env
    a, b, c = ids["A"], ids["B"], ids["C"]
    r = cl.get(f"/api/pieces/{a}/pose")
    assert r.status_code == 200, r.text
    d = r.json()
    w, h = d["w_mm"], d["h_mm"]
    assert d["piece"] == a and d["cell"] == [2, 3] and abs(d["hr"] - h / w) < 1e-12 and d["manual"] is None
    assert d["efetiva"]["manual"] is False and d["efetiva"]["method"] == d["automatica"]["method"] != "manual"
    assert d["limites"] == {"dx_max_mm": round(0.5 * w, 4), "dy_max_mm": round(0.5 * h, 4)}
    assert 20 <= len(d["contorno"]) <= S.POSE_CONTOUR_PTS
    assert max(abs(x) for p in d["contorno"] for x in p) < 0.9          # cell-width units about the pivot
    assert d["vizinhas"]["W"]["piece"] == c and d["vizinhas"]["E"]["piece"] == b
    assert d["vizinhas"]["N"] is None and d["vizinhas"]["S"] is None and d["vizinhas"]["E"]["contorno"]
    # the SVG transform: translate(column - 0.5 + dx / w, (row - 0.5) * hr + dy / w) rotate(theta)
    tx, ty = d["svg"]["translate"]
    assert abs(tx - (3 - 0.5 + d["efetiva"]["dx_mm"] / w)) < 1e-4 and abs(ty - (1.5 * d["hr"] + d["efetiva"]["dy_mm"] / w)) < 1e-4
    assert d["svg"]["rotate_deg"] == round(d["efetiva"]["theta_deg"], 4)
    # a contour point mapped by that transform is the board-mm point of the registration / w
    from src.desenho import render as R
    e = R.register_piece(gui.pr, a, art=None, image=False)
    sh = gui.pr.shape(a)
    p0 = (np.asarray(sh.c[0]) - np.asarray(d["pivot_mm"])) / w
    th = np.radians(d["svg"]["rotate_deg"])
    svg_pt = np.array([tx + np.cos(th) * p0[0] - np.sin(th) * p0[1], ty + np.sin(th) * p0[0] + np.cos(th) * p0[1]])
    board_pt = R.board_contour(sh, e, gui.pr.profile)[0] / w
    assert np.allclose(svg_pt, board_pt, atol=1e-3)
    assert cl.get("/api/pieces/P9999/pose").status_code == 404


def test_pose_evaluate_set_and_reset(susp_env):
    gui, cl, ids = susp_env
    a, b = ids["A"], ids["B"]
    d = cl.get(f"/api/pieces/{b}/pose").json()
    th = d["efetiva"]["theta_deg"]
    n0 = len(Project.open(gui.path).events())
    r = cl.post(f"/api/pieces/{b}/pose/avaliar", json={"theta_deg": th, "dx_mm": 0.0, "dy_mm": 0.0})
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["juntas"]["W"]["piece"] == a and v["juntas"]["E"] is None and v["ms"] >= 0
    assert v["pior_dir"] == "W" and v["consistencia"]["grau"] == "impossivel"
    v2 = cl.post(f"/api/pieces/{b}/pose/avaliar", json={"theta_deg": th - 90.0, "dx_mm": 0.0, "dy_mm": 0.0}).json()
    assert v2["consistencia"]["grau"] is None
    v3 = cl.post(f"/api/pieces/{b}/pose/avaliar", json={"theta_deg": th - 90.0, "dx_mm": -0.5, "dy_mm": 0.0}).json()
    assert v3["juntas"]["W"]["gap_mm"] < v2["juntas"]["W"]["gap_mm"]                  # towards A: the seam closes
    assert len(Project.open(gui.path).events()) == n0                                  # nothing written
    # errors: out of the limits, not a number, unknown piece
    for bad in ({"theta_deg": 0, "dx_mm": 50, "dy_mm": 0}, {"theta_deg": "x", "dx_mm": 0, "dy_mm": 0}, {"theta_deg": 0}):
        rr = cl.post(f"/api/pieces/{b}/pose/avaliar", json=bad)
        assert rr.status_code == 400 and "error" in rr.json(), bad
        assert cl.post(f"/api/pieces/{b}/pose", json=bad).status_code == 400
    assert cl.post("/api/pieces/P9999/pose/avaliar", json={"theta_deg": 0, "dx_mm": 0, "dy_mm": 0}).status_code == 404
    assert cl.post(f"/api/pieces/{b}/pose/repor").status_code == 400                     # no manual pose yet
    gui.job = "importar x"
    try:
        assert cl.post(f"/api/pieces/{b}/pose", json={"theta_deg": th, "dx_mm": 0, "dy_mm": 0}).status_code == 409
    finally:
        gui.job = None
    # write: one pose_set event, the cell raster changes, suspects see the manual pose
    before = cl.get("/api/board.jpg?ppc=120&region=2,4,2,4").content
    seq0 = gui.seq
    r = cl.post(f"/api/pieces/{b}/pose", json={"theta_deg": th - 90.0, "dx_mm": -0.3, "dy_mm": 0.1, "nota": "rodada à mão"})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["ok"] and s["invariantes"] == [] and s["antes"]["manual"] is False and s["depois"]["method"] == "manual"
    assert abs(s["depois"]["dx_mm"] + 0.3) < 1e-9 and s["juntas"]["W"]["piece"] == a and [2, 4] in s["celulas_mudadas"]
    gui.wait_suspeitas()          # the suspects come after the answer and after the hole ranking (2026-12-15)
    names = [n for _, n, _ in gui.events_after(seq0)]
    assert {"board_changed", "fetch_changed", "suspeitas_changed", "piece_changed"} <= set(names)
    pr = _ok_on_disk(gui.path)
    evs = pr.events()[n0:]
    # one state event; the incremental re-query adds its informative fetch_listed
    assert [e["action"] for e in evs] == ["pose_set", "fetch_listed"] and evs[0]["nota"] == "rodada à mão"
    assert pr.piece(b).pose_manual["dx_mm"] == -0.3
    after = cl.get("/api/board.jpg?ppc=120&region=2,4,2,4").content
    assert after != before
    full = cl.get("/api/board.jpg?ppc=60")
    assert full.status_code == 200
    assert cl.get(f"/api/pieces/{b}").json()["pose_manual"]["nota"] == "rodada à mão"
    g = cl.get(f"/api/pieces/{b}/pose").json()
    assert g["efetiva"]["manual"] is True and g["manual"]["dx_mm"] == -0.3 and g["automatica"]["method"] != "manual"
    sp = cl.get("/api/suspeitas").json()
    assert sp["summary"]["n_pose_manual"] == 1 and sp["summary"]["n_impossivel"] == 0
    # reset: pose_cleared, back to the automatic pose
    r = cl.post(f"/api/pieces/{b}/pose/repor")
    assert r.status_code == 200, r.text
    assert r.json()["antes"]["manual"] is True and r.json()["automatica"]["manual"] is False
    pr = _ok_on_disk(gui.path)
    assert [e["action"] for e in pr.events()[-2:]] == ["pose_cleared", "fetch_listed"] and pr.piece(b).pose_manual is None
    assert cl.get("/api/suspeitas").json()["summary"]["n_impossivel"] == 1
    # a piece not placed: 400
    gui.pr.unplace(a)
    gui.pr.save()
    rr = cl.post(f"/api/pieces/{a}/pose", json={"theta_deg": 0, "dx_mm": 0, "dy_mm": 0})
    assert rr.status_code == 400 and "não está colocada" in rr.json()["error"]
    assert cl.get(f"/api/pieces/{a}/pose").status_code == 400


def test_contorno_resolver_convencao_aresta_indice(env):
    """A2 (ronda 10): the editor's solver answers with two silhouettes. ``contour`` is the EDGE (orange; without
    strokes = the solver's own edge, ``aresta_sem_tracos``), ``indice`` / ``mascara_rle`` the index derived from
    it (without strokes = the current outline bit for bit, ``indice_igual``). A stroke save records
    ``convencao: "aresta+indice"``, the edge in ``aresta_px`` and the derived index in ``contour_px``."""
    from src.desenho import overrides as OV
    from src.desenho import strokes as ST
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{tw}/contorno").json()
    assert d["aresta_gravada"] is None
    w, h = d["tamanho"]
    body = {"tracos": [], "origem": d["origem"], "tamanho": d["tamanho"]}
    s = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=body).json()
    assert s["valido"] and s["identidade"] is True and s["indice_igual"] is True and s["indice_automatico"] is True
    assert s["convencao"] == OV.CONVENCAO_ARESTA and s["tracos_ignorados"] == []
    assert isinstance(s["delta_mm"], float) and 0.0 <= s["delta_mm"] <= ST.DELTA_MAX_MM
    assert s["contour"] == s["aresta_sem_tracos"] and len(s["contour"]) >= 20 and s["aresta_delta_mm2"] == 0.0
    assert np.array_equal(ST.rle_decode(s["mascara_rle"]), _fill_poly(d["denso"], (h, w)))   # bit for bit the current outline
    # a peca lasso: the edge grows, the index follows; the save keeps both
    lasso = _bump_lasso(d)
    s2 = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=dict(body, tracos=[lasso])).json()
    assert s2["valido"] and s2["identidade"] is False and s2["indice_igual"] is False and s2["area_mm2"] > d["area_mm2"] * 0.98
    assert s2["area_indice_mm2"] > d["area_mm2"]
    r = cl.post(f"/api/pieces/{tw}/contorno", json=dict(body, tracos=[lasso], contour=s2["contour"], solver="grabcut",
                                                        delta_mm=s2["delta_mm"], nota="convenção"))
    assert r.status_code == 200, r.text
    assert "aresta_px" not in r.json()["override"]
    line = OV.read_overrides(gui.pr)[-1]
    assert line["piece"] == tw and line["convencao"] == OV.CONVENCAO_ARESTA and line["delta_mm"] == round(s2["delta_mm"], 3)
    assert line["metodo"] == "tracos" and "indice" not in line and "aresta_px" in OV.EXTRA_KEYS
    org = np.asarray(d["origem"], float)
    assert np.allclose(np.asarray(line["aresta_px"]), np.asarray(s2["contour"], float) + org)
    assert np.array_equal(_fill_poly(np.asarray(line["contour_px"]) - org, (h, w)), _fill_poly(s2["indice"], (h, w)))
    assert gui.pr.piece(tw).flags.get(OV.MANUAL_FLAG) is True and OV.has_override(gui.pr, tw)
    d2 = cl.get(f"/api/pieces/{tw}/contorno").json()
    assert len(d2["aresta_gravada"]) == len(line["aresta_px"]) and len(d2["tracos"]) == 1


def test_contorno_save_edge_only_is_display_only(env):
    """A stroke save whose derived index is the automatic contour bit for bit (here: no stroke at all) is an
    edge-only line: ``indice: "automatico"``, ``contour_px`` = the automatic chain, no ``piece_resegmented``,
    no ``manual_override``, out of ``latest_overrides`` and in ``latest_arestas``; the display crop is the edge."""
    from src.desenho import overrides as OV
    from src.desenho import render
    gui, cl, placed, tw, dec = env
    d = cl.get(f"/api/pieces/{placed}/contorno").json()
    body = {"tracos": [], "origem": d["origem"], "tamanho": d["tamanho"]}
    s = cl.post(f"/api/pieces/{placed}/contorno/resolver", json=body).json()
    n_log = len(Project.open(gui.path).events())
    r = cl.post(f"/api/pieces/{placed}/contorno", json=dict(body, contour=s["contour"], solver="grabcut"))
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["ok"] and "só muda o desenho" in out["mensagens"][0] and out["invariantes"] == []
    pr = _ok_on_disk(gui.path)
    assert len(pr.events()) == n_log                                        # nothing in the log
    (line,) = OV.read_overrides(pr)
    assert line["indice"] == OV.INDICE_AUTOMATICO and line["convencao"] == OV.CONVENCAO_ARESTA
    assert np.array_equal(np.round(line["contour_px"]), np.round(np.asarray(d["denso"]) + d["origem"]))
    assert not OV.has_override(pr, placed) and placed in OV.latest_arestas(pr)
    assert not pr.piece(placed).flags.get(OV.MANUAL_FLAG)
    ar = render.aresta_rgba(pr, placed)
    crop = pr.crop_rgba(placed)
    assert ar is not None and ar.shape == crop.shape and 0 < (ar[..., 3] > 0).sum() <= (crop[..., 3] > 0).sum()
    assert cl.get(f"/api/pieces/{placed}.png?pose=board&size=120").status_code == 200
    d2 = cl.get(f"/api/pieces/{placed}/contorno").json()
    assert d2["aresta_gravada"] is not None and d2["manual_override"] is False
    s2 = cl.post(f"/api/pieces/{placed}/contorno/resolver", json=body).json()
    assert s2["aresta_ref"] == "gravada" and s2["aresta_delta_mm2"] == 0.0 and s2["indice_igual"] is True


def test_contorno_sugestao_gemea(env):
    """A piece without manual contour whose placed twin has a stroke save gets ``sugestao_gemea`` from the
    twin's EDGE (A2: ``fonte: "aresta"``, registered onto it, crop px); ``/resolver`` and the save accept
    ``base: {tipo: gemea, id, t}`` and record ``auto_origem: "gemea"`` + ``base_gemea``; the index derived from
    the twin's edge carries the bump; a piece with its own override, or whose twin has none, gets None."""
    from src.desenho import overrides as OV
    gui, cl, placed, tw, dec = env
    gui.pr.place(tw, (3, 4), theta_deg=61.0)                 # the twin cell of (2, 3) in the 4 x 6 synthetic board
    gui.pr.save()
    assert cl.get(f"/api/pieces/{tw}/contorno").json()["sugestao_gemea"] is None      # the twin has no override yet
    d = cl.get(f"/api/pieces/{placed}/contorno").json()
    body = {"tracos": [_tip_lasso(d)], "origem": d["origem"], "tamanho": d["tamanho"]}    # > GANHO_MIN_MM2 beyond the edge
    s = cl.post(f"/api/pieces/{placed}/contorno/resolver", json=body).json()
    r = cl.post(f"/api/pieces/{placed}/contorno", json=dict(body, contour=s["contour"], solver="grabcut", delta_mm=s["delta_mm"]))
    assert r.status_code == 200, r.text
    assert cl.get(f"/api/pieces/{placed}/contorno").json()["sugestao_gemea"] is None  # has its own override
    d2 = cl.get(f"/api/pieces/{tw}/contorno").json()
    sg = d2["sugestao_gemea"]
    assert sg and sg["gemea"] == placed and sg["relacao"] == "celula" and sg["utilizavel"] is True and sg["motivo"] is None
    assert sg["fonte"] == "aresta" and sg["rms_mm"] < 0.5 and len(sg["contour"]) >= 20
    w, h = d2["tamanho"]
    sug = _fill_poly(sg["contour"], (h, w))
    auto = _fill_poly(d2["denso"], (h, w))
    assert (sug & auto).sum() / (sug | auto).sum() > 0.9                              # the twin is this piece (synthetic exact twin)
    bump = sug & ~auto
    assert bump.sum() * d2["mmpp"] ** 2 > 3.0                                         # ... with the lasso bump carried over
    base = {"tipo": "gemea", "id": sg["gemea"], "t": sg["t_gemea"]}
    body2 = {"tracos": [], "origem": d2["origem"], "tamanho": d2["tamanho"], "base": base}
    s2 = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=body2).json()
    assert s2["valido"] and s2["base"] == "gemea" and s2["indice_igual"] is False
    a2 = _fill_poly(s2["contour"], (h, w))                                             # no stroke: the edge IS the suggestion
    assert (a2 & sug).sum() / (a2 | sug).sum() > 0.995
    m2 = ST_rle(s2["mascara_rle"])                                                     # the index: own outline + the bump
    mm2 = d2["mmpp"] ** 2                                                              # the bump is carried, registration slivers are not
    gain, loss = m2 & ~auto, auto & ~m2
    assert gain.sum() * mm2 > 3.0 and loss.sum() * mm2 < 3.0
    near = cv2.dilate(bump.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    assert (gain & near).sum() >= 0.95 * gain.sum()
    bad = cl.post(f"/api/pieces/{tw}/contorno/resolver", json=dict(body2, base={"tipo": "gemea", "id": placed, "t": "1999"}))
    assert bad.status_code == 400 and "sugestão" in bad.json()["error"]
    r2 = cl.post(f"/api/pieces/{tw}/contorno", json=dict(body2, contour=s2["contour"], solver="grabcut", delta_mm=s2["delta_mm"]))
    assert r2.status_code == 200, r2.text
    line = OV.read_overrides(gui.pr)[-1]
    assert line["piece"] == tw and line["auto_origem"] == "gemea" and line["base_gemea"] == {"id": placed, "t": sg["t_gemea"], "rms_mm": sg["rms_mm"]}
    assert line["convencao"] == OV.CONVENCAO_ARESTA and "indice" not in line
    assert cl.get(f"/api/pieces/{tw}/contorno").json()["sugestao_gemea"] is None      # now it has its own


def ST_rle(rle):
    from src.desenho import strokes as ST
    return ST.rle_decode(rle)



# ---------------------------------------------------------------- detail raster (DETALHE.md, A + B)
def test_region_pixels_identical_to_compose_board(env, monkeypatch):
    """The region path (composed outside the lock) hands _jpeg exactly ``compose_board(region)``: max diff 0."""
    from src.desenho import render
    gui, cl, placed, tw, dec = env
    seen = []
    real = S._jpeg
    monkeypatch.setattr(S, "_jpeg", lambda img, q=S.JPEG_Q: (seen.append(img.copy()), real(img, q))[1])
    for ppc in (120, 240):
        for reg in ((1, 1, 4, 6), (2, 2, 3, 4), (1, 1, 1, 1), (4, 6, 4, 6), (2, 3, 2, 3)):
            seen.clear()
            data = gui.board_jpg(ppc, reg, client="t", seq=ppc)
            assert len(seen) == 1
            ref = render.compose_board(gui.pr, ppc, region=reg, layers=("art", "pieces"), placements=gui.placements())
            assert seen[0].shape == ref.shape and int(np.abs(seen[0].astype(int) - ref.astype(int)).max()) == 0
            assert data == real(ref)
            assert gui.board_jpg(ppc, reg) == data and len(seen) == 1                  # second call: LRU hit


def _slow_compose(gui, monkeypatch, delay):
    """``gui._compose`` that sleeps ``delay`` s; returns the per-call log and the peak of concurrent compositions."""
    import threading
    real = gui._compose
    st = {"calls": [], "now": 0, "peak": 0}
    lk = threading.Lock()

    def slow(ppc, region=None):
        with lk:
            st["now"] += 1
            st["peak"] = max(st["peak"], st["now"])
            st["calls"].append(region)
        try:
            time.sleep(delay)
            return real(ppc, region)
        finally:
            with lk:
                st["now"] -= 1
    monkeypatch.setattr(gui, "_compose", slow)
    return st


def test_region_composition_does_not_block_other_routes(env, monkeypatch):
    """While a region composes (2 s), /api/status and a cached board.jpg answer in < 200 ms (no lock held)."""
    import threading
    gui, cl, placed, tw, dec = env
    cached = "/api/board.jpg?ppc=120&region=1,1,2,2&v=1"
    assert cl.get(cached).status_code == 200
    _slow_compose(gui, monkeypatch, 2.0)
    out = {}
    th = threading.Thread(target=lambda: out.setdefault("r", TestClient(S.create_app(gui)).get("/api/board.jpg?ppc=120&region=2,2,4,5")))
    th.start()
    time.sleep(0.3)
    lat = {}
    for name, url in (("status", "/api/status"), ("cache", cached), ("cell", "/api/cell/2/3")):
        t0 = time.perf_counter()
        r = cl.get(url)
        lat[name] = time.perf_counter() - t0
        assert r.status_code == 200, (name, r.text)
    th.join(10)
    assert out["r"].status_code == 200
    assert max(lat.values()) < 0.2, lat


def test_equal_region_requests_share_one_composition(env, monkeypatch):
    import threading
    gui, cl, placed, tw, dec = env
    st = _slow_compose(gui, monkeypatch, 0.6)
    res = []
    ths = [threading.Thread(target=lambda: res.append(gui.board_jpg(120, (1, 2, 3, 4)))) for _ in range(3)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(10)
    assert len(res) == 3 and len(set(res)) == 1 and st["calls"] == [(1, 2, 3, 4)]


def test_superseded_detail_request_is_dropped_before_composing(env, monkeypatch):
    """One client: seq 1 composes; seq 2 (queued behind it) is dropped once seq 3 arrived; seq 3 composes; never
    two compositions of the same client at once. Another client is not affected by this client's seq."""
    import threading
    gui, cl, placed, tw, dec = env
    st = _slow_compose(gui, monkeypatch, 0.5)
    out = {}

    def get(seq, reg, client="a"):
        c = TestClient(S.create_app(gui))
        out[(client, seq)] = c.get(f"/api/board.jpg?ppc=120&region={reg}&v=1",
                                   headers={"X-Detail-Client": client, "X-Detail-Seq": str(seq)})
    ths = []
    for seq, reg in ((1, "1,1,2,2"), (2, "2,2,3,3"), (3, "3,3,4,4")):
        ths.append(threading.Thread(target=get, args=(seq, reg)))
        ths[-1].start()
        # order by arrival, not by ``sleep(0.1)``: with the machine loaded the thread of seq 1 could reach the server
        # after seq 2 had registered, and was then dropped as superseded (409 where 200 was expected)
        t0 = time.time()
        while gui._detail_seq.get("a", -1) < seq and time.time() - t0 < 10:
            time.sleep(0.005)
        assert gui._detail_seq.get("a", -1) >= seq
    ths.append(threading.Thread(target=get, args=(1, "1,4,2,6", "b")))
    ths[-1].start()
    for t in ths:
        t.join(10)
    assert out[("a", 1)].status_code == 200 and out[("a", 3)].status_code == 200
    assert out[("a", 2)].status_code == 409 and "ultrapassado" in out[("a", 2)].json()["detail"]
    assert out[("b", 1)].status_code == 200
    assert (2, 2, 3, 3) not in st["calls"] and len(st["calls"]) == 3
    # without the headers (old clients, other callers) nothing is dropped
    assert cl.get("/api/board.jpg?ppc=120&region=1,1,1,2").status_code == 200


def test_gil_interval_on_by_default_and_zero_keeps_python_default(monkeypatch):
    """DETALHE.md §6 (ronda 2): o servidor arranca com ``sys.setswitchinterval(GIL_SWITCH_S)``; ``--gil-intervalo 0``
    deixa o valor do Python."""
    import sys
    old = sys.getswitchinterval()
    try:
        assert S._parser().parse_args([]).gil_intervalo == S.GIL_SWITCH_S == 0.001
        sys.setswitchinterval(0.005)
        assert S.apply_gil_interval(S._parser().parse_args(["--gil-intervalo", "0"]).gil_intervalo) == pytest.approx(0.005)
        assert S.apply_gil_interval(S._parser().parse_args([]).gil_intervalo) == pytest.approx(0.001)
    finally:
        sys.setswitchinterval(old)


def test_gil_interval_no_windows_nunca_abaixo_de_1_ms(monkeypatch):
    """2026-12-22 (a próxima peça demorava 15–24 s no PC do Tiago): o Windows espera em milissegundos inteiros; abaixo de
    1 ms os fios à espera do GIL não esperam e atropelam-se. O relógio do processo passa a 1 ms."""
    import sys
    old = sys.getswitchinterval()
    relogio = []
    monkeypatch.setattr(S, "_windows_clock_1ms", lambda: relogio.append(1) or True)
    try:
        with monkeypatch.context() as m:
            m.setattr(S.os, "name", "nt")
            r = [S.apply_gil_interval(0.0005), S.apply_gil_interval(0.004)]
        assert r == [pytest.approx(0.001), pytest.approx(0.004)] and relogio == [1, 1]
    finally:
        sys.setswitchinterval(old)


def test_cartao_proposta_usa_pose_e_pixels_do_tabuleiro(env):
    """2026-12-16 (da outra IA): o cartão de uma proposta (célula + rotação) tem os píxeis da peça sozinha no
    tabuleiro composto, e não muda depois de a peça ser posta lá."""
    from src.desenho import render
    gui, cl, placed, tw, dec = env
    e = next(x for x in gui.fetch_entries() if x["piece"] == tw)
    url = f"/api/pieces/{tw}.png?size=216&l=3&c=4&theta="
    assert cl.get(url + "nan").status_code == 400
    assert cl.get(url.split("&theta")[0]).status_code == 400
    assert cl.get(url + str(e["theta_deg"] + 90)).content != cl.get(url + str(e["theta_deg"])).content
    card = cl.get(url + str(e["theta_deg"]))
    assert card.status_code == 200
    png = cv2.imdecode(np.frombuffer(card.content, np.uint8), cv2.IMREAD_UNCHANGED)
    assert cl.post("/api/confirm", json={"acao": "place", "piece": tw, "cell": [3, 4]}).status_code == 200
    assert cl.get(url + str(e["theta_deg"])).content == card.content
    ref = render.compose_board(gui.pr, 120, region=(2, 3, 4, 5), piece_ids={tw}, layers=("pieces",),
                               base_bgr=(0, 0, 0), placements=gui.placements())
    y, x = (np.array(ref.shape[:2]) - 216) // 2
    ref = ref[y:y + 216, x:x + 216]
    actual = np.rint(png[..., :3].astype(float) * png[..., 3:] / 255)
    assert np.max(np.abs(actual - ref)) <= 1
