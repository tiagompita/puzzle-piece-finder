"""Localizar peças pela imagem (``src/imagem/localizar.py``, ronda 2026-12-22): sintético e rápido (uma arte com desenho, peças
recortadas dela). Números nos dados reais: docs/diagnostico/imagem/LOCALIZAR.md."""
import os
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

import synth
from src.imagem import localizar as LZ
from src.imagem.locate import MATCH_COLOUR, MATCH_COLOUR_MAX, MATCH_GAIN, MATCH_SD, _twin_index, body_beta_deg, match_render, match_scores_many, wrap_deg
from src.leitura.shape import analyse
from src.projeto.state import Board

ROWS, COLS = 6, 8
LOC = {"loc_margem": 1.1, "loc_certa": 1.3, "loc_razao": 1.05, "loc_rotacao": 1.0}
KINDS = "TBTB"


def _rgb(seed=5):
	"""Art with a drawing in every cell (blurred noise at two scales)."""
	rng = np.random.default_rng(seed)
	H, W = ROWS * synth.CELL_PX, COLS * synth.CELL_PX
	a = np.zeros((H, W, 3), np.float32)
	for step, amp in ((synth.CELL_PX // 2, 70.0), (synth.CELL_PX // 6, 45.0)):
		n = rng.normal(0, amp, (H // step + 2, W // step + 2, 3)).astype(np.float32)
		a += cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC)
	return np.clip(a + 128, 0, 255).astype(np.uint8)


class FakeProject:
	"""What :mod:`src.imagem.localizar` reads of a project."""

	def __init__(self, tmp, rgb, zones=True, l_shift=0.0):
		self.path = str(tmp)
		self.profile = synth.profile(ROWS, COLS, p90=None)
		self.profile.image_zones = {"z": dict({"rows": [1, ROWS], "dE_p90": None}, **(LOC if zones else {}))}
		self.board, self.pieces, self._d, self.rgb = Board(ROWS, COLS), {}, {}, rgb
		self.art = synth.make_art(rgb, ROWS, COLS)

	def p(self, *a):
		return os.path.join(self.path, *a)

	def add(self, pid, cell, psi=0.0, estado="solta", at=None, contour=None, dpi=300, kinds=KINDS):
		"""A piece whose picture is the one of ``cell``; ``at``: where it lies on the board."""
		pts, rgba = synth.scan_piece(self.rgb, synth.body_mm(kinds) if contour is None else contour, cell, psi=psi)
		mm = synth.MMPP
		if dpi == 600:
			rgba, pts, mm = cv2.resize(rgba, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST), pts * 2, mm / 2
		fp = f"{pid}.png"
		cv2.imwrite(self.p(fp), rgba)
		self._d[pid] = (rgba, analyse(pts, mm), mm)
		self.pieces[pid] = SimpleNamespace(id=pid, estado=estado, celula=at, crop_path=fp)
		if at is not None and estado == "colocada":
			self.board.set(at, {"estado": "colocada", "peca_id": pid})
		return pid

	def piece(self, pid):
		return self.pieces[pid]

	def shape(self, pid):
		return self._d[pid][1]

	def crop_rgba(self, pid):
		return self._d[pid][0]

	def piece_mm_per_px(self, pid):
		return self._d[pid][2]


@pytest.fixture(scope="module")
def rgb():
	return _rgb()


@pytest.fixture
def pr(tmp_path, rgb):
	LZ.clear_cache()
	os.makedirs(tmp_path / "render", exist_ok=True)
	yield FakeProject(tmp_path, rgb)
	LZ.clear_cache()


def _slope(x, y):
	x = x - x.mean()
	return (x * y).sum() / (x * x).sum()


def _score_brute(rnd, art, l, c, jit):
	"""The score of the piece over the art at one cell, pixel by pixel."""
	P, m = art._padded(), rnd["mask"]
	H, W = m.shape
	x0, y0 = art.cell_tl(l, c, (W, H))

	def px(dy, dx):
		ys, xs = slice(y0 + dy, y0 + dy + H), slice(x0 + dx, x0 + dx + W)
		v = m & (P["V"][ys, xs] > 0)
		return np.stack([ch[ys, xs][v] for ch in P["AV"]], -1).astype(float), rnd["lab"][v].astype(float), np.nonzero(v)
	best = None
	for dy in range(-jit, jit + 1):
		for dx in range(-jit, jit + 1):
			A, S, _ = px(dy, dx)
			da, ds = A - A.mean(0), S - S.mean(0)
			r = (da * ds).sum() / np.sqrt((da ** 2).sum() * (ds ** 2).sum())
			if best is None or r > best[0]:
				best = (r, S.mean(0) - A.mean(0))
	A, S, (yy, xx) = px(0, 0)
	d = np.concatenate([best[1], [_slope(xx / W, (S - A)[:, k]) for k in range(3)], [_slope(yy / H, (S - A)[:, k]) for k in range(3)]])
	col = MATCH_COLOUR * ((d / np.array(MATCH_SD)) ** 2).sum()
	return np.exp(MATCH_GAIN * (min(1.0 - best[0], 1.2) + col / (1.0 + col / MATCH_COLOUR_MAX)))


@pytest.mark.parametrize("cell", [(3, 4), (1, 1)])
def test_pontuacao_igual_a_conta_pixel_a_pixel(pr, cell):
	from src.imagem.locate import JIT
	pr.add("A", cell, psi=25.0)
	sh = pr.shape("A")
	r = match_render(pr.crop_rgba("A"), sh, body_beta_deg(sh), pr.art, synth.MMPP)
	s = match_scores_many([r], pr.art)[0]
	for l, c in ((3, 4), (2, 2), (1, 1), (5, 7), (4, 4)):       # (1, 1): the window goes over the edge of the art
		assert s[l - 1, c - 1] == pytest.approx(_score_brute(r, pr.art, l, c, JIT), rel=5e-3)


def test_cada_peca_no_seu_lugar_e_a_rotacao_certa(pr):
	for i, cell in enumerate(((2, 3), (5, 6), (4, 2))):
		pr.add(f"P{i}", cell, psi=40.0 * i + 10)
	pr.add("P9", (3, 5), psi=100.0, dpi=600)            # a sheet at 600 dpi is compared at its own scale
	places, refused = LZ.locate_pieces(pr, sorted(pr.pieces), pr.art)
	assert not refused
	assert {r["piece"]: r["cell"] for r in places} == {"P0": (2, 3), "P1": (5, 6), "P2": (4, 2), "P9": (3, 5)}
	for r, psi in zip(places, (10.0, 50.0, 90.0, 100.0)):
		assert abs(float(wrap_deg(r["theta_deg"] + psi))) < 3.0
		assert r["certa"] and r["margem"] > 1.3 and r["forma"] is None


def test_nao_ha_lugar_sem_folga_ocupado_recusado_ou_prometido(pr):
	pr.add("A", (3, 4))
	cel = lambda **k: [r["cell"] for r in LZ.locate_pieces(pr, ["A"], pr.art, **k)[0]]
	assert cel() == [(3, 4)]
	assert (3, 4) not in cel(rejected={("A", (3, 4))})                 # answered «não»
	assert cel(taken={(3, 4)}) == []                                    # another proposal has it: never the second best place
	pr.board.set((3, 4), {"estado": "colocada", "peca_id": "X"})
	assert (3, 4) not in cel()
	pr.board.set((3, 4), {"estado": "vazia"})
	pr.profile.image_zones["z"]["loc_margem"] = 1e6
	assert cel() == []
	del pr.profile.image_zones["z"]["loc_margem"]                       # a zone without the limit: nothing is located there
	assert LZ.locate_pieces(pr, ["A"], pr.art) == ([], [])


def test_duas_pecas_no_mesmo_lugar_fica_a_melhor(pr):
	pr.add("A", (3, 4))
	pr.add("B", (3, 4))
	noise = np.random.default_rng(0).normal(0, 25, pr._d["B"][0][..., :3].shape)
	pr._d["B"][0][..., :3] = np.clip(pr._d["B"][0][..., :3] + noise, 0, 255).astype(np.uint8)
	places, _ = LZ.locate_pieces(pr, ["A", "B"], pr.art)
	assert [(r["piece"], r["cell"]) for r in places] == [("A", (3, 4))]


def test_a_forma_da_gemea_colocada_confirma_ou_recusa(pr):
	cont = synth.body_mm(KINDS, deltas=(0.8, -0.5, 0.4, 0.3))
	tw = pr.profile.twin(3, 4)
	pr.add("T", tw, contour=synth.twin_board_contour(cont, pr.profile), estado="colocada", at=tw)
	pr.add("A", (3, 4), contour=cont, psi=30.0)
	pr.add("B", (3, 4), contour=synth.body_mm(KINDS, deltas=(-2.0, 1.8, -2.0, 2.0)))
	places, refused = LZ.locate_pieces(pr, ["A"], pr.art)
	assert [(r["forma"], r["twin"], r["certa"]) for r in places] == [("confirma", "T", True)] and not refused
	places, refused = LZ.locate_pieces(pr, ["B"], pr.art)
	assert not places and [(r["piece"], r["cell"], r["forma"]) for r in refused] == [("B", (3, 4), "contradiz")]


def test_par_de_gemeas_pela_soma_das_duas_imagens(pr):
	tw = pr.profile.twin(2, 3)
	cont = synth.body_mm(KINDS, deltas=(0.8, -0.5, 0.4, 0.3))
	pr.add("A", (2, 3), contour=cont, psi=15.0)
	pr.add("B", tw, contour=synth.twin_board_contour(cont, pr.profile), psi=70.0)
	from src.encaixe.twin import shape_distances
	_, phi = shape_distances(pr.shape("A"), [pr.shape("B")])
	r = LZ.locate_pair(pr, "A", "B", float(phi[0]), pr.art)
	assert r["cells"][0]["cell"] == [2, 3] and r["coerente"] and r["margem"] > 1.1
	assert abs(float(wrap_deg(r["theta_a"] + 15.0))) < 3.0 and abs(float(wrap_deg(r["theta_b"] + 70.0))) < 3.0
	pr.board.set(tw, {"estado": "colocada", "peca_id": "X"})             # the place of B is taken: never that pair of cells
	assert LZ.locate_pair(pr, "A", "B", float(phi[0]), pr.art)["cells"][0]["cell"] != [2, 3]


def test_quem_e_de_outro_sitio_nao_e_candidata(pr):
	pr.add("A", (3, 4))
	pr.add("B", (5, 2))
	m = LZ.misfits(pr, ["A", "B"], [(3, 4), (5, 2)], pr.art)
	assert m == {(3, 4): {"B"}, (5, 2): {"A"}}
	del pr.profile.image_zones["z"]["loc_razao"]
	assert LZ.misfits(pr, ["A", "B"], [(3, 4)], pr.art) == {}


def test_rotacao_pela_imagem(pr):
	pr.add("A", (3, 4), psi=33.0)
	assert abs(float(wrap_deg(LZ.picture_theta(pr, "A", (3, 4), pr.art) + 33.0))) < 3.0
	k = LZ.rotations(pr, ["A"], [(3, 4)], pr.art)[(3, 4)]
	assert abs(float(wrap_deg(body_beta_deg(pr.shape("A")) + 90.0 * k[0] + 33.0))) < 3.0
	pr.profile.image_zones["z"]["loc_rotacao"] = 1e6                    # the next rotation is never that much worse
	assert LZ.picture_theta(pr, "A", (3, 4), pr.art) is None
	del pr.profile.image_zones["z"]["loc_rotacao"]
	assert LZ.picture_theta(pr, "A", (3, 4), pr.art) is None and LZ.rotations(pr, ["A"], [(3, 4)], pr.art) == {}


def test_peca_posta_no_sitio_errado(pr):
	pr.add("A", (3, 4), estado="colocada", at=(5, 2))
	pr.add("B", (4, 6), estado="colocada", at=(4, 6))
	assert LZ.misplaced(pr, pr.art) == []                                # nothing was compared before: nothing is computed
	LZ.score_maps(pr, pr.art).get(pr, ["A", "B"], pr.art)
	out = LZ.misplaced(pr, pr.art)
	assert [(r["piece"], r["cell"], r["outra"], r["forma"]) for r in out] == [("A", [5, 2], [3, 4], None)]
	assert out[0]["margem"] >= LZ.FORA_MARGEM and out[0]["razao"] >= LZ.FORA_RAZAO
	assert LZ.misplaced(pr, pr.art, ["B"]) == []


def test_peca_no_sitio_errado_tem_a_gemea_a_palavra(pr):
	"""The picture says (3, 4) and the piece lies in (5, 2): the piece in the twin cell of one or of the other decides."""
	cont = synth.body_mm(KINDS, deltas=(0.8, -0.5, 0.4, 0.3))
	outro = synth.body_mm(KINDS, deltas=(-2.0, 1.8, -2.0, 2.0))
	pr.add("A", (3, 4), contour=cont, estado="colocada", at=(5, 2))
	LZ.score_maps(pr, pr.art).get(pr, ["A"], pr.art)

	def gemea(pid, cell, contour):
		tw = pr.profile.twin(*cell)
		pr.add(pid, tw, contour=synth.twin_board_contour(contour, pr.profile), estado="colocada", at=tw)
	gemea("T1", (3, 4), cont)
	assert [r["forma"] for r in LZ.misplaced(pr, pr.art, ["A"])] == ["confirma"]                    # it has the cut of the other place
	gemea("T1", (3, 4), outro)
	assert LZ.misplaced(pr, pr.art, ["A"]) == []                                                    # it has not
	del pr.pieces["T1"]
	pr.board = Board(ROWS, COLS)
	pr.board.set((5, 2), {"estado": "colocada", "peca_id": "A"})
	gemea("T2", (5, 2), cont)
	assert LZ.misplaced(pr, pr.art, ["A"]) == []                                                    # it has the cut of where it lies

def test_cache_em_disco_so_faz_o_que_falta(pr, monkeypatch):
	pr.add("A", (3, 4))
	pr.add("B", (5, 2))
	n = []
	real = LZ.piece_scores
	monkeypatch.setattr(LZ, "piece_scores", lambda *a: n.append(1) or real(*a))
	a = LZ.locate_pieces(pr, ["A"], pr.art)
	assert len(n) == 1 and os.path.exists(pr.p(*LZ.CACHE_FILE))
	LZ.clear_cache()                                                     # another start of the program
	assert LZ.locate_pieces(pr, ["A"], pr.art) == a and len(n) == 1
	assert [r["piece"] for r in LZ.locate_pieces(pr, ["A", "B"], pr.art, limit=0)[0]] == ["A"] and len(n) == 1
	assert [r["piece"] for r in LZ.locate_pieces(pr, ["A", "B"], pr.art, limit=1)[0]] == ["A", "B"] and len(n) == 2
	os.utime(pr.p("B.png"), (1, 1))                                      # the crop was made again: compared again
	LZ.locate_pieces(pr, ["A", "B"], pr.art)
	assert len(n) == 3
	with open(pr.p(*LZ.CACHE_FILE), "wb") as f:
		f.write(b"estragado")
	LZ.clear_cache()
	assert LZ.locate_pieces(pr, ["A"], pr.art) == a and len(n) == 4      # unreadable = empty


def test_sem_escrita_nada_vai_para_o_disco(pr):
	pr.add("A", (3, 4))
	assert LZ.locate_pieces(pr, ["A"], pr.art, write=False)[0]
	assert not os.path.exists(pr.p(*LZ.CACHE_FILE))


def _grupo(pr, cells, q, sid="G1"):
	"""A group assembled by the user, in a frame that goes to the board turned by ``90 q``: its pieces lie as they were scanned."""
	from src.imagem.locate import _rot_rc
	from src.desenho.render import layout_theta
	l0, c0 = cells[0]
	loc, rl = {}, {}
	for i, (l, c) in enumerate(cells):
		pid, psi = f"{sid}p{i}", 25.0 + 80.0 * i
		pr.add(pid, (l, c), psi=psi)
		pr.pieces[pid].seccao_id = sid
		loc[pid] = tuple(int(v) for v in _rot_rc(l - l0, c - c0, -90 * q))
		k = min(range(4), key=lambda k: abs(float(wrap_deg(layout_theta(pr.shape(pid), k) + psi))))
		rl[pid] = (k + q) % 4
	pr.sections = {sid: SimpleNamespace(id=sid, cells_local=loc, rot_local=rl, anchor={}, candidates=[])}
	return pr.sections[sid]


@pytest.mark.parametrize("q", [0, 1, 2, 3])
def test_grupo_pelas_imagens_de_todas_as_pecas(pr, q):
	s = _grupo(pr, ((3, 4), (3, 5), (4, 4)), q)
	assert LZ.group_places(pr, s, pr.art) is None                        # nothing compared yet: a click never waits for it
	out = LZ.group_places(pr, s, pr.art, limit=None)
	assert out[0]["cell0"] == [3, 4] and out[0]["rot"] == 90 * q and out[0]["mirror"] is False
	assert out[0]["margin"] > 5.0 and out[0]["score"] < out[1]["score"]
	assert LZ.group_places(pr, s, pr.art) == out                         # now the scores are there


def test_grupo_so_onde_todas_as_pecas_cabem(pr):
	s = _grupo(pr, ((3, 4), (3, 5), (4, 4)), 0)
	pr.add("X", (1, 1), estado="colocada", at=(4, 4))
	out = LZ.group_places(pr, s, pr.art, limit=None)
	assert [3, 4, 0] not in [[*r["cell0"], r["rot"]] for r in out]
	pr.board = Board(ROWS, COLS)
	pr.pieces["G1p2"].estado, pr.pieces["G1p2"].celula = "colocada", (4, 4)      # one of its own pieces already lies there
	pr.board.set((4, 4), {"estado": "colocada", "peca_id": "G1p2"})
	assert LZ.group_places(pr, s, pr.art)[0]["cell0"] == [3, 4]
	for l in range(1, ROWS + 1):
		for c in range(1, COLS + 1):
			pr.board.set((l, c), {"estado": "colocada", "peca_id": "X"})
	assert LZ.group_places(pr, s, pr.art) == []                          # a full board: nowhere


def test_grupo_sem_zonas_nao_tem_resposta(pr):
	s = _grupo(pr, ((3, 4), (3, 5)), 0)
	pr.profile.image_zones = {"z": {"rows": [1, ROWS], "dE_p90": None}}
	assert LZ.group_places(pr, s, pr.art, limit=None) is None


def test_dois_pedidos_ao_mesmo_tempo_comparam_cada_peca_uma_vez(pr, monkeypatch):
	"""The list and the ranking of the holes ask for the same pieces at the first start."""
	import threading
	ids = [pr.add(f"A{k}", (1 + k % ROWS, 1 + k % COLS)) for k in range(12)]
	from src.imagem import locate
	done, real = [], locate.match_scores_many
	monkeypatch.setattr(locate, "match_scores_many", lambda rs, *a, **k: (done.append(1), real(rs, *a, **k))[1])
	st, res = LZ.score_maps(pr, pr.art), {}
	ts = [threading.Thread(target=lambda n=n: res.__setitem__(n, st.get(pr, list(ids), pr.art))) for n in range(3)]
	[t.start() for t in ts]
	[t.join(60) for t in ts]
	assert len(done) == len(ids) and all(sorted(res[n]) == sorted(ids) for n in range(3))
	for pid in ids:
		assert np.array_equal(res[0][pid][1], res[2][pid][1])


def test_um_pedido_da_gui_nao_espera_por_quem_espera_pela_gui(pr, monkeypatch):
	"""2026-12-22: no 1.º arranque o «Montar» esperava pelo lote de peças em curso, e os fios do lote esperavam que o «Montar» acabasse
	(30 s por peça). Quem cede à GUI cede entre lotes, sem nenhum bloqueio na mão."""
	import threading
	monkeypatch.setattr(LZ, "WORKERS", 3)
	monkeypatch.setattr(LZ, "LOTE", 4)
	ids = [pr.add(f"A{k}", (1 + k % ROWS, 1 + k % COLS)) for k in range(12)]
	st = LZ.score_maps(pr, pr.art)
	livre, parado, n = threading.Event(), threading.Event(), []

	def pause():
		n.append(1)
		if len(n) > 1:                       # o 1.º lote já está feito; agora a GUI está a trabalhar
			parado.set()
			livre.wait(30)
	fundo = threading.Thread(target=lambda: st.get(pr, list(ids), pr.art, pause=pause), daemon=True)
	fundo.start()
	assert parado.wait(30)
	res = {}
	gui = threading.Thread(target=lambda: res.update(st.get(pr, ids[:1] + ids[-3:], pr.art)), daemon=True)
	gui.start()
	gui.join(20)
	acabou = not gui.is_alive()
	livre.set()
	fundo.join(30)
	assert acabou and sorted(res) == sorted(ids[:1] + ids[-3:]) and not fundo.is_alive()
