"""Local web GUI ("mesa de montagem"): a thin FastAPI server over :class:`src.projeto.state.Project`.

Usage::

	python -m src.interface.server --project projects/alpes [--port 8765] [--lan] [--no-image]

Then open ``http://127.0.0.1:8765``. ``--lan`` binds 0.0.0.0 so a phone on the same Wi-Fi
can open ``http://<pc>:8765``; there is **no login**: anyone on that network can read and
change the project (a warning is printed).

Design (docs/gui-design.md):

* **Writes** go through :func:`src.projeto.confirm.confirm` (place / reject / position known /
  anchor / unanchor / discard, then the incremental re-query), :meth:`Project.unplace`
  and the import queue (:func:`src.leitura.ingest.commit_sheet` + :func:`src.encaixe.query.run_query`), all under one lock
  (``Gui.wlock``). The log stays the source of truth (``board == replay(log)``). A write waits up to
  :data:`WRITE_WAIT_S` for the lock (an import holds it for the commit of one sheet, seconds, and for the one full
  re-query of a job) and answers 409 only after that, or while an *exclusive* job (``Gui.job`` set by anything but
  the import queue) runs.
* **Import queue** (:mod:`src.leitura.import_queue`, ``<project>/import_queue.jsonl``): ``POST /api/ingest`` takes one or
  more files (images, PDF = one sheet per page, :mod:`src.leitura.sheets`) for one bag and appends a job; the thread
  ``fila-importacao`` runs the jobs in order, waiting on ``Gui._qcond`` (no polling): per sheet
  :func:`src.leitura.ingest.segment_sheet` **outside** the lock (minutes), then :func:`src.leitura.ingest.commit_sheet` under it;
  one full :func:`src.encaixe.query.run_query` per job. A sheet already imported (same sha256) is ``ignorada``. A job left
  running by a restart goes back to the head of the queue. ``GET /api/import_queue``,
  ``POST /api/import_queue/{id}/cancelar | parar | repetir | mover``; SSE ``queue_changed``.
* **Reads** never take the write lock; a read that races a write (``dict changed size``)
  is retried. If ``log.jsonl`` changes behind the server's back (a CLI run), the project is
  re-opened on the next request.
* **Board raster**: :func:`src.desenho.render.compose_board` with the layers ``art`` + ``pieces``
  only; everything else (legacy hatch, missing border, "vai buscar", known positions,
  ghosts, grid, selection) is the SVG overlay the browser draws from ``/api/board`` with the
  classes of :data:`LEGEND`. The full board at ``BOARD_PPC`` is cached in memory and in
  ``render/gui/`` keyed by the log size; after a change only the changed cells +/- 1 are
  re-composed and pasted. Smaller boards are downscaled from it; zoomed regions are
  composed on demand (``region=``) and kept in a small LRU.
* **Start-up rule**: if ``pieces/``, ``crops/``, ``overlays/`` or ``render/`` is missing or
  empty (a fresh clone: they are git-ignored), :func:`src.desenho.render.rebuild_assets` runs in a
  background thread, with progress in the terminal and on the "a preparar" page (SSE
  ``prepare_progress``); the data endpoints answer 503 until it ends. Then (always) the assets are
  checked against the log (:func:`src.desenho.render.stale_assets`: the log comes with ``git pull``, the npz /
  crops do not); stale sheets are re-segmented (:func:`src.desenho.render.rebuild_stale`) the same way, and the
  summary is ``ativos`` in ``/api/status`` (``eventos`` > 0 = this code segments differently). After the board,
  the placed pieces without a valid ``render/placements.json`` entry (:func:`src.desenho.render.missing_placements`) are
  a warning and are registered in a background thread (``Gui._fill_placements``: computed outside the write lock,
  yielding to the GUI, committed under it; ``placements`` in ``/api/status``; P-b, DETALHE.md §13.9).
* **Contour editor** (``/api/pieces/{id}/contorno``, docs/gui-design.md §18): the scan around the
  piece, a preview of a drawn outline, the stroke solver (``POST …/contorno/resolver``: strokes ->
  trimap -> :mod:`src.desenho.strokes` -> polygon, read-only, no lock; contract in
  docs/diagnostico/editor/TRACOS.md) and the save (``overrides.jsonl`` via
  :func:`src.desenho.overrides.append_override`, then :func:`src.desenho.render.rebuild_piece`, under the same lock).
* **Events** (SSE ``/api/events``, delivered on :meth:`Gui.emit` by waking one ``asyncio.Event`` per client: an idle
  server does no work per client; a keep-alive comment every 15 s): ``board_changed``, ``fetch_changed``,
  ``piece_changed``, ``ingest_progress``, ``queue_changed``, ``prepare_progress``, ``report_added``, ``report_edited``, ``report_changed``,
  ``suspeitas_changed`` (summary of ``/api/suspeitas`` + ``n_em_reports``: after a board write, a report write
  or a false-alarm mark), ``holes_changed``, ``holes_progress`` (strips ``n/N`` of a cold hole ranking),
  ``atividade`` (one activity line, :mod:`src.projeto.activity`), ``ready``.
* **Activity** (:mod:`src.projeto.activity`, docs/gui-design.md §23): every ``Gui.log`` line, the start-up steps, the
  queries (time per step), the caches (board, holes, strips), the progress of the long operations, every event
  written to the log and the slow requests (> 1 s; never a line per trivial request) go to the terminal, to
  ``<project>/logs/servidor-AAAAMMDD.log`` and to a ring the GUI panel reads (``GET /api/atividade``).
* **Hole suggestions in «Vai buscar»** (M11_CRITERIOS §8, docs/gui-design.md §22): ``/api/fetch`` carries
  ``buracos_alta`` (the rank-1 candidate of every ``alta`` hole that agrees with the joint assignment, the counter
  of the ``alta`` decisions with Wilson 95 % and the pause state); ``POST /api/holes/alta/reativar`` logs
  ``holes_alta_resumed``; ``POST /api/holes/{l}/{c}/confirmar|rejeitar`` accept ``gemea: true`` (fused card).
* **Manual pose** («Editar posicionamento», docs/diagnostico/render/POSE_MANUAL.md): ``GET /api/pieces/{id}/pose``
  (contour in cell-width units about the pivot, not rotated, the neighbours, the SVG transform),
  ``POST …/pose/avaliar`` (seams + orientation of a candidate pose, read-only, no lock),
  ``POST …/pose`` and ``POST …/pose/repor`` (events ``pose_set`` / ``pose_cleared`` under the write lock,
  incremental re-query, ``board_changed`` / ``fetch_changed`` / ``suspeitas_changed`` / ``piece_changed``).
* **Suspects** (``/api/suspeitas``, :mod:`src.encaixe.consistency`): items joined with the open reports
  (``report_aberto``); ``POST /api/suspeitas/{piece}/falso-alarme`` ``{grau, nota?}`` and
  ``POST …/restaurar`` ``{grau}`` log ``suspect_dismissed`` / ``suspect_restored`` under the write lock.

Pure helpers (legend, cell diff, patch regions, plain-language reasons) are separate from
the :class:`Gui` state object and from :func:`create_app` (routes).
"""

import argparse
import asyncio
import collections
import contextlib
import datetime as _dt
import hashlib
import json
import math
import logging
import os
import re
import socket
import sys
import threading
import time
import traceback
from typing import Optional

import cv2
import numpy as np

from src.projeto import activity
from src.desenho import overrides as OV
from src.leitura.import_queue import ImportQueue, QueueError
from src.desenho import strokes as ST
from src.encaixe.query import fetch_group, mounted_neighbours
from src.projeto.state import Project, StateError

__all__ = [
	"LEGEND", "legend_for", "BOARD_PPC", "DEFAULT_PORT", "SPAN_CELLS", "missing_assets", "changed_cells", "patch_regions",
	"plain_reasons", "cell_text", "undo_anchor_meta", "UNDO_ANCHOR_KEYS", "LEGACY_KINDS", "RELER_KIND", "job_name", "Gui", "create_app", "main",
	"cli_err_alheio", "Idempotent", "ClientClosed", "make_server",
]

DEFAULT_PORT = 8765
BOARD_PPC = 60                 # px per cell of the cached full-board raster (3840 x 2729 for the Alpes)
MAX_FULL_PPC = 80              # a full board above this is refused (use region=)
MAX_REGION_PPC = 240           # ~300 dpi is 218.5 px per cell
MAX_REGION_PX = 12_000_000     # output pixels of one region request
PATCH_MAX_CELLS = 40           # more changed cells than this -> full recompose instead of patches
SPAN_CELLS = 1.8               # piece PNG: the canvas spans this many cell widths, body centre in the middle
PIECE_PX_MAX = 600
SHEET_MAX_PX = 1400
IMAGEM_DE_LONGE = 2.0          # margin of the picture from which a card says «de longe» (src/imagem/localizar.py)
JPEG_Q = 86
SUSP_WAIT_S = 120            # a GET of the suspects waits at most this for the same evaluation already running
GZIP_LEVEL = 6               # 2026-12-15 (auditoria): o 9 do Starlette custava ≈ 7× o tempo do 6 para ≈ 1 % menos bytes
REGION_LRU = 24
PIECE_LRU = 600
GRUPO_PPC = 96                 # group PNG (F4 B2): px per cell width of /api/grupos/{gid}.png
GRUPO_PNG_LRU = 48
EVENTS_KEEP = 500
WRITE_WAIT_S = 90.0            # a write waits this long for the lock (an import commit / re-query) before 409
SUSP_APOS_BURACOS_S = 30.0   # the suspects wait at most this for the hole ranking after a write (:meth:`Gui._wait_holes`)
SEQ_TRIES = 3                  # torn attempts of a seqlock read (Gui.seq_read) before giving up (no write lock)
VERIF_WAIT_S = 0.5             # «verificar»: longest wait for a running write per attempt (it never waits for a write)
SSE_KEEPALIVE_S = 15.0
QUEUE_DONE_KEEP = 30           # finished jobs in the queue snapshot (the file keeps all)
# sys.setswitchinterval of the server process (Python default 0.005; --gil-intervalo 0 keeps it). Measured in
# docs/diagnostico/gui/DETALHE.md §6: detail during the cold hole ranking 19-22 -> 4.6-5.2 s, incremental re-query
# -28 %, import +2 %. 2026-12-22: 0.5 -> 1 ms (docs/diagnostico/gui/ESPERA.md): Windows waits in whole milliseconds, so
# below 1 ms the threads that wait for the GIL do not wait at all (:func:`apply_gil_interval`).
GIL_SWITCH_S = 0.001
GIL_MIN_WINDOWS_S = 0.001
YIELD_MAX_S = 30.0             # (b): longest single wait of a background job for the GUI
# P-a (2026-11-16, DETALHE.md §13.10): longest wait of /api/board, /api/ghosts and /api/montar for a detail region in
# composition (Gui.after_detail); a detail that fails or is dropped (409) lets them go at once
DETALHE_ESPERA_S = 1.0
# frente B (2026-12-02): GET /api/montar computed once per state (Gui.montar_json): answers kept, longest wait of a
# request for the identical one being computed (then it computes on its own)
MONTAR_KEEP = 8
MONTAR_WAIT_S = 30.0
# POST with ``X-Pedido`` (the browser's id of one click, repeated on a network failure): answers kept for this long,
# at most this many (Idempotent)
PEDIDO_KEEP_S = 900.0
PEDIDO_KEEP_N = 500
# uvicorn closes an idle keep-alive connection after this (its default is 5 s): with 5 s a POST sent by WebKit (Safari,
# Brave on the iPhone) just as the server closed the connection failed with «TypeError: Load failed» and never reached
# the server (reproduced with 40 ms of latency, 6 in 21; privado/prompts/2026-12-02-montar-rapido.md). 75 s is longer
# than the pauses between clicks; a failure left over is repeated by the browser (core.js ``api``, ``X-Pedido``)
KEEP_ALIVE_S = 75
PL_FILL_PASSES = 3             # P-b: passes of the start-up fill of render/placements.json (a write in between = one more)
READY_MB = 600.0               # E: budget of the pieces ready to draw (--cache-pecas-mb); ≈ 0,74 MB per piece
PATCH_MB = 128.0              # arrays of the detail regions for the patch (--cache-remendo-mb); ≈ 2 × 8,5 MB per céu region at ppc 100
PATCH_MAX_PECAS = 12          # more changed pieces than this in a region -> whole composition instead of a patch
PATCH_MAX_FRAC = 0.35         # a dirty zone above this share of the region -> whole composition
POSE_CONTOUR_PTS = 300         # GET /pose: points of each contour (cell-width units)
POSE_DIRS = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
NOVO_DIR = os.path.join(WEB_DIR, "novo")        # a GUI nova, em / desde a F6 passo 1 (2026-11-30)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSET_DIRS = ("pieces", "crops", "overlays", "render")

# One row per symbol drawn on the board. ``classe`` = the CSS class of the SVG overlay
# element (prefix ``b-``; tests/test_server.py checks every ``b-`` class used by src/interface/web has
# a row here); raster rows describe what the composed image itself shows.
LEGEND = [
	{"id": "peca", "tipo": "raster", "classe": None, "rotulo": "Peça colocada", "texto": "recorte real do scan",
	 "detalhe": "o recorte real do scan, limpo da franja verde e registado na sua célula"},
	{"id": "vazia", "tipo": "raster", "classe": None, "rotulo": "Célula vazia", "texto": "só a arte da caixa (34 %)",
	 "detalhe": "célula sem peça: vê-se a arte da caixa a 34 % de opacidade"},
	{"id": "legado", "tipo": "svg", "classe": "b-legado", "rotulo": "Ocupada sem silhueta", "texto": "cheia na foto, por confirmar",
	 "detalhe": "cheia na foto do tabuleiro, por confirmar: conta como vazia nas sugestões até a marcares; marcada por ti "
				"como montada (mesmo tracejado, o painel diz «marcada por ti») conta como ocupada; em ambos os casos a "
				"peça ainda não passou solta pelo scanner (não há recorte)"},
	{"id": "borda", "tipo": "svg", "classe": "b-borda-falta", "rotulo": "Borda em falta", "texto": "célula de borda vazia",
	 "detalhe": "célula de borda ainda vazia"},
	{"id": "fantasma", "tipo": "svg", "classe": "b-fantasma", "rotulo": "Fantasma", "texto": "forma da gémea, rodada {rot}°",
	 "detalhe": "contorno da gémea já colocada, rodado {rot}° (simetria do perfil): a forma exata da peça que falta nesta célula"},
	{"id": "grelha", "tipo": "svg", "classe": "b-grelha", "rotulo": "Grelha", "texto": "linhas das células (com zoom)",
	 "detalhe": "linhas das células; aparecem quando há zoom suficiente"},
	# redesenho F1b: ``curta`` = entra na legenda curta do Montar
	{"id": "alvo", "tipo": "svg", "classe": "b-alvo", "rotulo": "Onde vai a peça", "texto": "o lugar da peça atual",
	 "detalhe": "o lugar da peça do cartão «Próxima peça», a âmbar, com a etiqueta «vai aqui»", "gui": "novo", "curta": True},
	{"id": "alvo_guardar", "tipo": "svg", "classe": "b-alvo-tracejado", "rotulo": "Lugar provável", "texto": "sem vizinha montada",
	 "detalhe": "o lugar provável de uma peça de um cartão sem vizinha montada («Colocar aqui»), a tracejado",
	 "gui": "novo", "curta": True},
	# F1d: peça posta no lugar sem vizinha montada (posicao_conhecida); só entra na legenda curta quando há alguma
	{"id": "por_confirmar", "tipo": "svg", "classe": "b-por-confirmar", "rotulo": "Por confirmar",
	 "texto": "no lugar, à espera de uma vizinha",
	 "detalhe": "peça posta no lugar sem vizinha montada («Colocar aqui»): ténue e a tracejado até uma vizinha encaixar; "
				"para o programa o lugar continua vazio (não serve de molde nem de vizinha e não conta no progresso)",
	 "gui": "novo"},
	{"id": "seguinte", "tipo": "svg", "classe": "b-seguinte", "rotulo": "A seguir", "texto": "lugares das peças seguintes",
	 "detalhe": "os lugares de todas as outras peças da fila, com contorno ténue (só com um zoom acima de 1,3 × o da vista inteira)", "gui": "novo"},
	{"id": "por_montar", "tipo": "raster", "classe": None, "rotulo": "Por montar", "texto": "só a arte da caixa",
	 "detalhe": "lugar sem peça: vê-se a arte da caixa, esbatida", "gui": "novo", "curta": True},
]
NOVO_UI = "novo"               # a GUI (em /; ``?ui=novo`` e ``--ui novo`` ficam aceites, sem efeito, desde a F6 passo 2)


def legend_for(profile):
	"""The legend table with the profile's symmetry rotation filled in (never a fixed 180°). F6 passo 2 (2026-12-06):
	only the GUI in ``/`` is left, so every row is served (the rows only the old GUI drew are gone)."""
	rot = f"{profile.twin_rotation_deg():g}"
	return [{k: (v.replace("{rot}", rot) if isinstance(v, str) else v) for k, v in row.items() if k != "gui"}
			for row in LEGEND]

ESTADO_TXT = {"solta": "solta", "emparelhada": "emparelhada (par de gémeas soltas)",
			  "posicao_conhecida": "posição conhecida (guardada à parte)", "colocada": "colocada",
			  "em_seccao": "num grupo sem lugar", "descartada": "descartada"}
CELL_TXT = {"vazia": "vazia", "ocupada_legado": "ocupada (sem silhueta)", "colocada": "colocada"}
CELL_SOURCE_TXT = {("ocupada_legado", "foto"): "cheia na foto, por confirmar (conta como vazia nas sugestões)",
				   ("ocupada_legado", "tiago"): "montada, marcada por ti (sem silhueta)",
				   ("vazia", "tiago"): "vazia, marcada por ti"}
HINT_ACTIONS = {"cell_full": "cell_full", "cell_empty": "cell_empty"}   # POST /api/confirm acao -> confirm() kwarg
TESTE_ACTIONS = ("teste_encaixa", "teste_nao", "teste_nenhuma", "teste_mudar")   # «Testar encaixes» (2026-11-28)


def cell_text(cell: dict) -> str:
	"""Plain text of a board cell: state plus who says so (photo only vs the user)."""
	return CELL_SOURCE_TXT.get((cell["estado"], cell.get("fonte")), CELL_TXT.get(cell["estado"], cell["estado"]))
ORIGIN_TXT = {"gemeo": "gémea colocada", "borda": "borda", "par": "par de soltas", "imagem": "pela imagem",
			  "posicao_conhecida": "posição conhecida", "seccao": "grupo sem lugar", "buraco": "molde do buraco"}
ORIGIN_TXT_UMA = "pelo encaixe · 1 vizinha"    # the ``uma_vizinha`` hole suggestions (Gui.uma_json, 2026-11-30)
ORIGIN_TXT_TESTAR = "pelo encaixe · a testar"   # the bands of the level «a testar» (Gui.testar_json, 2026-12-01)
_LOG_TIPO = {"servidor": "servidor", "preparar": "arranque", "importar": "importar"}
_LOG_TAG = re.compile(r"^\[(\w+)\]\s*")


def cli_err_alheio(raw) -> bool:
	"""A browser error that is not the program's (frente B, 2026-12-02): the Brave wallet on the iPhone injects a script
	at line 1 of the page that sets ``window.ethereum…`` and fails, and WebKit reports it twice («TypeError … window.ethereum
	…» and a cross-origin «Script error.» with no source, ``@ :0:0``). ``raw``: the body of ``POST /api/cliente/erro``."""
	try:
		d = json.loads(raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else raw)
	except ValueError:
		return False
	if not isinstance(d, dict):
		return False
	msg, fonte, stack = (str(d.get(k) or "") for k in ("mensagem", "fonte", "stack"))
	if "window.ethereum" in msg or "window.ethereum" in stack:
		return True
	return msg.strip() in ("Script error.", "Script error") and fonte.strip() in ("", ":0:0") and not stack.strip()


def _activity_log(msg: str) -> None:
	"""Default ``Gui.log``: a ``[tag] text`` line goes to the activity logger of that tag (``[preparar]`` -> ``arranque``);
	a traceback is an error."""
	m = _LOG_TAG.match(str(msg))
	tipo = _LOG_TIPO.get(m.group(1), "servidor") if m else "servidor"
	text = str(msg)[m.end():] if m else str(msg)
	if text.startswith("Traceback") or text.startswith("ERRO"):
		activity.get("erro").error(text.rstrip())
	else:
		activity.get(tipo).info(text)


# ---------------------------------------------------------------- pure helpers
def _fmt(v, nd=2) -> str:
	return f"{v:.{nd}f}".replace(".", ",")


def missing_assets(project) -> list:
	"""Asset folders (``ASSET_DIRS``) missing or empty in a project that has pieces."""
	if not project.pieces:
		return []
	out = []
	for d in ASSET_DIRS:
		fp = project.p(d)
		if not os.path.isdir(fp) or not os.listdir(fp):
			out.append(d)
	return out


def board_snapshot(board, pieces: Optional[dict] = None, arestas: Optional[dict] = None,
				   placements: Optional[dict] = None) -> list:
	"""``[(estado, peca_id[, theta_deg, pose_manual_t[, aresta_t]]), ...]`` row-major: what the raster depends on
	per cell.

	With ``pieces`` (``Project.pieces``) each entry also carries the log pose of the cell's piece and the
	time stamp of its manual pose (``Piece.pose_manual['t']``, None without one), so a pose change alone
	(same piece, same cell) is a changed cell too (re-composed with its neighbours, :func:`patch_regions`).
	With ``arestas`` (:func:`src.desenho.overrides.latest_arestas`) a piece with a painted edge adds the ``t`` of that
	line (only those entries grow: a stored snapshot of the other cells stays equal), so an edge-only save,
	which writes nothing to the log, still re-composes its cell.
	With ``placements`` (:meth:`Gui.placements`: the valid entries of ``render/placements.json``) a piece with an
	entry adds a last element, :func:`placement_digest` (the 5th is then the edge ``t`` or None): a new entry or a
	changed pose of a piece that the log did not touch re-composes its cell too (2026-11-25: the 57 pieces
	registered after the board had been composed without them stayed missing from ``render/gui/board_60.jpg``)."""
	if pieces is None:
		return [(cell["estado"], cell["peca_id"]) for _, cell in board.iter_cells()]
	out = []
	for _, cell in board.iter_cells():
		p = pieces.get(cell["peca_id"]) if cell["peca_id"] else None
		pm = getattr(p, "pose_manual", None) if p is not None else None
		e = (cell["estado"], cell["peca_id"], None if p is None else p.theta_deg, None if pm is None else pm.get("t"))
		a = (arestas or {}).get(cell["peca_id"]) if cell["peca_id"] else None
		if a is not None:
			e = e + (a.get("t"),)
		d = placement_digest(placements.get(cell["peca_id"])) if placements and cell["peca_id"] else None
		if d is not None:
			e = e + (None,) * (5 - len(e)) + (d,)
		out.append(e)
	return out


def placement_digest(entry: Optional[dict]) -> Optional[str]:
	"""Short string of what an entry of ``render/placements.json`` draws (cell, theta, pivot, dx, dy: the pose of
	:meth:`Gui._region_parts`); None without an entry."""
	if not entry:
		return None
	pose = (tuple(entry.get("cell") or ()), entry.get("theta_deg"), tuple(entry.get("pivot_mm") or ()),
			entry.get("dx_mm"), entry.get("dy_mm"))
	return hashlib.sha1(repr(pose).encode("utf-8")).hexdigest()[:10]


def _fill_mask(poly, shape: tuple) -> np.ndarray:
	"""Bool mask of a polygon (crop px, rounded to int) filled in shape (h, w)."""
	m = np.zeros(shape[:2], np.uint8)
	cv2.fillPoly(m, [np.round(np.asarray(poly, float)).astype(np.int32).reshape(-1, 1, 2)], 1)
	return m > 0


UNDO_ANCHOR_KEYS = ("confianca", "rot_fonte", "vizinhas", "vizinhas_pecas")


def undo_anchor_meta(events: list, gid: str, l0: int, c0: int, rot: int, mirror: bool) -> Optional[dict]:
	"""The ``anchor_meta`` that the undo of «Tirar o grupo inteiro do lugar» gives back (M3, decision of Tiago
	2026-11-19): the :data:`UNDO_ANCHOR_KEYS` of the anchor that the group's LAST ``section_unanchored`` removed, when
	the group's last anchor / unanchor event is that unanchor and its cell, rot and mirror are the ones asked for;
	else None (the default of a manual anchor). Pure over the log's events."""
	seen_unanchor = False
	for ev in reversed(events):
		if ev.get("section") != gid:
			continue
		a = ev.get("action")
		if a == "section_unanchored":
			if seen_unanchor:
				return None
			seen_unanchor = True
		elif a == "section_anchored":
			if not seen_unanchor:
				return None                            # anchored now: nothing undone
			an = ev.get("anchor") or {}
			same = (int(an.get("l0", -1)) == int(l0) and int(an.get("c0", -1)) == int(c0)
					and int(an.get("rot") or 0) % 360 == int(rot) % 360 and bool(an.get("mirror")) == bool(mirror))
			if not same:
				return None
			return {k: an[k] for k in UNDO_ANCHOR_KEYS if k in an}
	return None


def changed_cells(old: list, new: list, cols: int) -> list:
	"""1-based cells whose snapshot entry differs."""
	return [(i // cols + 1, i % cols + 1) for i, (a, b) in enumerate(zip(old, new)) if a != b]


def patch_regions(cells, rows: int, cols: int) -> list:
	"""One region ``(l0, c0, l1, c1)`` per changed cell: the cell +/- 1, clamped, duplicates removed."""
	out = []
	for l, c in cells:
		r = (max(1, l - 1), max(1, c - 1), min(rows, l + 1), min(cols, c + 1))
		if r not in out:
			out.append(r)
	return out


def plain_reasons(e: dict, profile) -> list:
	"""Short Portuguese sentences for a "vai buscar" entry (shape distance, margin, image)."""
	cal = (profile.calibration or {}).get("silhueta_silhueta") or {}
	out = []
	if e.get("d1_mm") is not None:
		t = cal.get("t95")
		out.append(f"forma: diferença {_fmt(float(e['d1_mm']))} mm" + (f" (limite {_fmt(float(t))} mm)" if t else ""))
	if e.get("margin") is not None and e.get("origin") != "seccao":
		mm = (profile.calibration or {}).get("margin_min")
		out.append(f"margem para a 2.ª candidata: {_fmt(float(e['margin']), 1)}" + (f" (mínimo {_fmt(float(mm), 1)})" if mm else ""))
	if e.get("origin") == "imagem":
		m = e.get("margem_imagem")
		out.append("a imagem só bate com este sítio" + (", de longe" if m is not None and float(m) >= IMAGEM_DE_LONGE else ""))
		if e.get("twin_id") and e.get("forma") == "confirma":
			out.append("a forma também: tem o mesmo corte da gémea já montada")
	if e.get("dE") is not None:
		out.append(f"imagem: ΔE {_fmt(float(e['dE']), 1)} contra a arte da célula")
	if e.get("origin") == "posicao_conhecida":
		out.append("tem agora uma vizinha montada: já pode ser colocada")
	if e.get("origin") == "borda" and e.get("decision") == "candidata":
		out.append("tem os lados lisos certos; a gémea desta célula não tem silhueta")
	if not e.get("pose_known") and e.get("piece"):
		out.append("rotação desconhecida: a imagem mostra a peça como foi digitalizada")
	return out


def _region_param(s: Optional[str], rows: int, cols: int) -> Optional[tuple]:
	if not s:
		return None
	v = [int(x) for x in re.split(r"[,\s]+", s.strip()) if x]
	if len(v) != 4:
		raise ValueError("region = l0,c0,l1,c1")
	l0, c0, l1, c1 = v
	l0, l1 = sorted((max(1, l0), min(rows, l1)))
	c0, c1 = sorted((max(1, c0), min(cols, c1)))
	return (l0, c0, l1, c1)


def _json_rule(rule) -> list:
	"""The drawing rule (:func:`src.desenho.render.draw_params`) as it comes back from JSON: tuples nested in it (the
	``corte_extra_mm`` pairs of :mod:`src.desenho.sombra`) become lists. The disk cache of the board stores the rule in JSON
	and compares it with the current one; without this, a nested tuple never equals the stored list and every start
	re-composed the whole board (2026-12-15: 123–260 s on the Alpes)."""
	return json.loads(json.dumps(list(rule)))


def _jpeg(img: np.ndarray, q: int = JPEG_Q) -> bytes:
	ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(q)])
	if not ok:
		raise ValueError("falha a codificar JPEG")
	return buf.tobytes()


def _finite(o):
	"""Copy of ``o`` with non-finite floats (inf / NaN, also numpy scalars) replaced by None, recursively in dicts,
	lists and tuples; everything else is returned as is (``_json_default`` handles the rest)."""
	if isinstance(o, float):
		return o if math.isfinite(o) else None
	if isinstance(o, dict):
		return {k: _finite(v) for k, v in o.items()}
	if isinstance(o, (list, tuple)):
		return [_finite(v) for v in o]
	if isinstance(o, np.floating):
		return float(o) if np.isfinite(o) else None
	return o


def _json_default(o):
	if isinstance(o, np.floating):
		return float(o)
	if isinstance(o, np.integer):
		return int(o)
	if isinstance(o, np.bool_):
		return bool(o)
	if isinstance(o, np.ndarray):
		return o.tolist()
	if isinstance(o, (set, tuple)):
		return list(o)
	raise TypeError(type(o).__name__)


# ---------------------------------------------------------------- server state
class SeqLock:
	"""The write lock (``Gui.wlock``) with a sequence counter, a seqlock (2026-11-15, decision of Tiago): ``seq`` goes up
	by one when a write takes the lock (outermost acquire) and by one when it lets it go (outermost release), both
	while the lock is held, so ``seq`` is odd exactly while a write runs. A read done outside the lock (the suspects,
	:meth:`Gui.seq_read`) is accepted only if ``seq`` was even when it started and is the same when it ends: a write
	that started or ended in between (even one that raised nothing in the reader) makes it count as torn.
	Re-entrant like the ``RLock`` it wraps (same ``acquire(blocking, timeout)`` / ``release`` / ``with``)."""

	def __init__(self):
		self._lock = threading.RLock()
		self._cond = threading.Condition(threading.Lock())
		self._owner = None
		self._depth = 0
		self.seq = 0

	def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
		if not self._lock.acquire(blocking, timeout):
			return False
		self._depth += 1
		if self._depth == 1:
			self._owner = threading.get_ident()
			self.seq += 1                      # odd: a write is in progress
		return True

	def release(self) -> None:
		if self._depth == 1:
			self.seq += 1                      # even again, still under the lock
			self._owner = None
			self._depth = 0
			with self._cond:
				self._cond.notify_all()
		else:
			self._depth -= 1
		self._lock.release()

	def __enter__(self):
		self.acquire()
		return self

	def __exit__(self, *exc):
		self.release()
		return False

	def owned(self) -> bool:
		"""True when the calling thread holds the lock (a read made under it is consistent by itself)."""
		return self._owner == threading.get_ident()

	def wait_even(self, timeout: float) -> int:
		"""Wait (without taking the lock) until no write runs, at most ``timeout`` s; returns ``seq`` (odd = timed out)."""
		with self._cond:
			self._cond.wait_for(lambda: self.seq % 2 == 0, timeout)
		return self.seq


class _Crossed(Exception):
	"""A background pass crossed by a write: stopped, never published (it runs again)."""


def _open_project(path: str):
	""":meth:`Project.open` for the server: the sheets ``fetch_<lote>.jpg`` are not drawn on every write (2026-12-16:
	no screen of the GUI reads them and redrawing them took 2–6 s of each «Encaixa»; ``python -m src.encaixe.query`` still
	draws them)."""
	pr = Project.open(path)
	pr.fetch_sheets = False
	pr.rules_full = False      # a click never redoes the whole list (Gui._relista_start does it in the background)
	return pr


class ReadyCache:
	"""Pieces ready to draw (:func:`src.desenho.render.piece_ready`) kept in memory, LRU by bytes (2026-11-15, part E of the
	performance phase): a cold board region spent ≈ 2/3 of its time preparing each piece's crop (clean, shadow rim,
	bleed) again. The dictionary is under a lock; the computation is outside it, one per piece in flight (a second
	thread asking for the same piece waits for it). Key = piece id + :func:`src.desenho.render.piece_asset_sig` (bbox, crop
	file, painted edge, scan mm/px, background) + :func:`src.desenho.render.display_params` + sha1 of ``puzzle.json`` (the calibration)
	+ :func:`src.desenho.render.draw_params` (the drawing rule, 2026-12-03; with the face on, the face key of the sheet): a corrected crop gets a new key by
	itself (one ``os.stat`` per use); :meth:`forget` frees an entry at once. The arrays are read-only (shared)."""

	def __init__(self, budget_mb: float):
		self.budget = int(float(budget_mb) * 2**20)
		self.lock = threading.Lock()
		self.d = collections.OrderedDict()      # pid -> (key, ready, nbytes)
		self.nbytes = 0
		self.inflight = {}                      # pid -> (key, Event)
		self.hits = self.misses = self.evictions = 0

	@staticmethod
	def key(project, pid: str) -> tuple:
		from src.encaixe import fit
		from src.desenho import render
		k = (render.piece_asset_sig(project, pid), render.display_params(), fit._profile_sha(project))
		dp = render.draw_params(project)
		if not dp[1]:
			return k + (dp,)
		# drawn as its face (2026-12-03, src.desenho.face): the face of the sheet (computed now when missing) is in the key
		from src.desenho import face as FACE
		return k + (dp, FACE.piece_sig(project, pid))

	def get(self, project, pid: str):
		from src.desenho import render
		k = self.key(project, pid)
		for _ in range(3):
			with self.lock:
				e = self.d.get(pid)
				if e is not None and e[0] == k:
					self.d.move_to_end(pid)
					self.hits += 1
					return e[1]
				fl = self.inflight.get(pid)
				mine = fl is None or fl[0] != k
				if mine:
					fl = (k, threading.Event())
					self.inflight[pid] = fl
			if mine:
				break
			fl[1].wait(30)
		try:
			rd = render.piece_ready(project, pid)
			if rd is not None:
				for a in (rd[0], rd[1]):
					if a is not None:
						a.flags.writeable = False
			self.put(pid, k, rd)
			return rd
		finally:
			with self.lock:
				if self.inflight.get(pid) is fl:
					del self.inflight[pid]
			fl[1].set()

	def put(self, pid: str, k, rd) -> None:
		from src.desenho import render
		n = render.ready_nbytes(rd)
		with self.lock:
			self.misses += 1
			old = self.d.pop(pid, None)
			if old is not None:
				self.nbytes -= old[2]
			if n <= self.budget:
				self.d[pid] = (k, rd, n)
				self.nbytes += n
			while self.nbytes > self.budget and self.d:
				_, (_, _, m) = self.d.popitem(last=False)
				self.nbytes -= m
				self.evictions += 1

	def has(self, project, pid: str) -> bool:
		with self.lock:
			e = self.d.get(pid)
		return e is not None and e[0] == self.key(project, pid)

	def forget(self, pid: str) -> None:
		with self.lock:
			old = self.d.pop(pid, None)
			if old is not None:
				self.nbytes -= old[2]

	def clear(self) -> None:
		with self.lock:
			self.d.clear()
			self.nbytes = 0

	def stats(self) -> dict:
		with self.lock:
			return {"pecas": len(self.d), "mb": round(self.nbytes / 2**20, 1), "orcamento_mb": round(self.budget / 2**20),
					"acertos": self.hits, "calculos": self.misses, "expulsas": self.evictions}


class PatchCache:
	"""The arrays of the last composition of each detail region (2026-11-15, the patch of DETALHE.md §13.4): ``(ppc,
	region)`` -> ``{parts, art, img, boxes}`` (the parts of :meth:`Gui._region_parts`, the base under the pieces, the
	image, the box of each piece), LRU by bytes (``--cache-remendo-mb``). A request whose content changed redraws only
	the pieces that changed and their neighbours (:func:`src.desenho.render.compose_patch`) over the entry of the same region.
	The arrays are read-only (shared); a crop that changes changes the piece's part, so no ``forget`` per piece is
	needed (``clear`` where :class:`ReadyCache` is cleared: assets rebuilt)."""

	def __init__(self, budget_mb: float):
		self.budget = int(float(budget_mb) * 2**20)
		self.lock = threading.Lock()
		self.d = collections.OrderedDict()      # key -> (entry, nbytes)
		self.nbytes = 0
		self.evictions = 0

	def get(self, key):
		with self.lock:
			e = self.d.get(key)
			if e is None:
				return None
			self.d.move_to_end(key)
			return e[0]

	def put(self, key, entry: dict) -> None:
		for k in ("art", "img"):
			entry[k].flags.writeable = False
		n = int(entry["art"].nbytes) + int(entry["img"].nbytes) + 64 * (len(entry["parts"]) + len(entry["boxes"])) + 256
		with self.lock:
			old = self.d.pop(key, None)
			if old is not None:
				self.nbytes -= old[1]
			if n <= self.budget:
				self.d[key] = (entry, n)
				self.nbytes += n
			while self.nbytes > self.budget and self.d:
				_, (_, m) = self.d.popitem(last=False)
				self.nbytes -= m
				self.evictions += 1

	def touch(self, key) -> None:
		"""Mark ``key`` as used (a JPEG hit of the region): the LRU keeps the regions on screen."""
		with self.lock:
			if key in self.d:
				self.d.move_to_end(key)

	def clear(self) -> None:
		with self.lock:
			self.d.clear()
			self.nbytes = 0

	def stats(self) -> dict:
		with self.lock:
			return {"regioes": len(self.d), "mb": round(self.nbytes / 2**20, 1), "orcamento_mb": round(self.budget / 2**20),
					"expulsas": self.evictions}


class Busy(RuntimeError):
	"""A write was attempted while a background job holds the project."""


class DetailFirst:
	"""P-a (2026-11-16, DETALHE.md §13.10): pure ASGI middleware that holds :meth:`Gui.priority` for every detail
	request (``/api/board.jpg`` with ``region=``) from the moment the event loop reads it until its answer is sent.
	Taken here, not in the worker thread, because the browser asks for the detail and for ``/api/board``,
	``/api/ghosts``, ``/api/montar`` in the same instant: inside the thread the three often checked before the detail
	had registered (a synthetic test saw it in 1 of 2 runs). Since 2026-11-24 ``/api/grupos`` and the group PNG wait
	too (the groups load in the background right after «pronto» and slowed the 1st jump)."""

	def __init__(self, app, gui):
		self.app, self.gui = app, gui

	async def __call__(self, scope, receive, send):
		if scope.get("type") == "http" and scope.get("path") == "/api/board.jpg" and b"region=" in scope.get("query_string", b""):
			with self.gui.priority():
				await self.app(scope, receive, send)
		else:
			await self.app(scope, receive, send)


class Idempotent:
	"""Frente B (2026-12-02): pure ASGI middleware for the POSTs that carry ``X-Pedido`` (the browser's id of one click,
	``core.js`` ``api``). The first answer of an id is kept (``PEDIDO_KEEP_S``, at most ``PEDIDO_KEEP_N``); the same
	id again (the browser repeating after a network failure: «Load failed» on the iPhone) waits for the first to end
	and gets the same status and body without running the request again, so a write is never made twice. Without the
	header nothing changes. Only answers below 400 are kept (a refusal wrote nothing: its repetition runs again)."""

	def __init__(self, app):
		self.app = app
		self.done = collections.OrderedDict()      # key -> (t, [messages])
		self.fly = {}                              # key -> asyncio.Event
		self.stats = {"repetidos": 0}

	def _key(self, scope):
		if scope.get("type") != "http" or scope.get("method") != "POST":
			return None
		for k, v in scope.get("headers") or ():
			if k == b"x-pedido":
				v = v.decode("latin-1").strip()[:80]
				return (scope.get("path"), v) if v else None
		return None

	def _purge(self, now):
		while self.done and (now - next(iter(self.done.values()))[0] > PEDIDO_KEEP_S or len(self.done) > PEDIDO_KEEP_N):
			self.done.popitem(last=False)

	async def _replay(self, msgs, send):
		start = dict(msgs[0])
		start["headers"] = list(start.get("headers") or []) + [(b"x-pedido-repetido", b"1")]
		await send(start)
		for m in msgs[1:]:
			await send(m)

	async def __call__(self, scope, receive, send):
		key = self._key(scope)
		if key is None:
			await self.app(scope, receive, send)
			return
		now = time.monotonic()
		self._purge(now)
		ev = self.fly.get(key)
		if ev is not None:
			await ev.wait()
		got = self.done.get(key)
		if got is not None:
			self.stats["repetidos"] += 1
			activity.get("pedido").info(f"pedido repetido pelo browser {scope.get('path')} ({key[1]}): a mesma resposta, sem repetir a escrita")
			await self._replay(got[1], send)
			return
		ev = self.fly[key] = asyncio.Event()
		msgs, gone = [], [False]

		async def keep(m):
			if m.get("type") in ("http.response.start", "http.response.body"):
				msgs.append(m)
			if gone[0]:
				return
			try:
				await send(m)
			except Exception:  # noqa: BLE001 - the browser went away: the answer is still kept for its repetition
				gone[0] = True
		try:
			await self.app(scope, receive, keep)
		finally:
			# only an answer that did the work is kept: a refusal (409 «ocupado», 400) or an error is asked again
			if msgs and msgs[0].get("type") == "http.response.start" and int(msgs[0].get("status") or 500) < 400:
				self.done[key] = (time.monotonic(), msgs)
			self.fly.pop(key, None)
			ev.set()


class Superseded(RuntimeError):
	"""A detail-raster request older than the newest one of the same client (dropped before composing)."""


LEGACY_KINDS = ("montado", "blocos")          # legacy pages through the import queue (2026-11-30)
RELER_KIND = "reler"                          # «Ler de novo esta folha» (2026-12-22, src.leitura.reler): a job of one sheet already imported
LEGACY_KIND_TXT = {"montado": "folha de montadas", "blocos": "folha de blocos"}


def job_name(job: dict) -> str:
	"""«saco 9» for a bag, «folha de montadas p05» for a legacy page (labels of the import queue)."""
	t = (job or {}).get("tipo") or "soltas"
	if t == RELER_KIND:
		n = ((job or {}).get("folhas") or [{}])[0].get("n_folha")
		return f"saco {(job or {}).get('lote')}" + (f", folha {n}" if n else "")
	if t in LEGACY_KINDS:
		return f"{LEGACY_KIND_TXT[t]} {(job or {}).get('pagina_legado') or ''}".strip()
	return f"saco {(job or {}).get('lote')}"


class Gui:
	"""Project + locks + caches + event queue shared by the routes.

	``prepare``: run the start-up rule (rebuild missing assets, then warm the board raster
	and the ghosts) in a background thread. ``use_image``: image tie-break in the
	re-queries (``--no-image`` turns it off). ``uploads``: folder where imported scans are
	saved (default ``images/pieces/lotes/`` in the repo, so they can be committed and the
	assets rebuilt on another PC). ``queue``: run the import-queue worker thread (``False`` in
	tests that do not import; :meth:`stop` ends it).
	"""

	def __init__(self, project_path: str, *, prepare: bool = True, use_image: bool = True,
				 uploads: Optional[str] = None, log="activity", ring=None, queue: bool = True,
				 ready_mb: float = READY_MB, patch_mb: float = PATCH_MB, previsoes: bool = False):
		self.path = os.path.abspath(project_path)
		self.pr = _open_project(self.path)
		self.use_image = use_image
		# 2026-12-10: the browser keeps images by URL (``v=``); the log version alone does not change when the drawing
		# does (another drawing rule, new code after a git pull): this start stamp goes into every image URL
		self.boot = f"{time.time_ns():x}"
		self.uploads = uploads or os.path.join(REPO, "images", "pieces", "lotes")
		# ``log``: "activity" (default) routes every line to :mod:`src.projeto.activity` (silent until ``activity.setup``);
		# a callable gets the line as before; None = silent.
		self.log = _activity_log if log == "activity" else (log or (lambda *a, **k: None))
		self.ring = ring if ring is not None else activity.RingHandler()
		self.ring.callback = lambda rec: self.emit("atividade", rec)
		self._trigger = "pedido"     # who asked for the next board (re)composition: arranque | escrita | externo | pedido
		self._alta = None            # {regra: (version, fit.rule_counter)}
		self._holes_prev = None      # the last COMPLETE hole ranking: shown (validated) while the next one is recomputed
		self._holes_progress = None  # {n, N, segundos} while the strips of a cold hole ranking are computed
		self._holes_hit_logged = None
		self.wlock = SeqLock()
		self.rlock = threading.RLock()
		self.cond = threading.Condition()
		self.events = collections.deque(maxlen=EVENTS_KEEP)
		self.seq = 0
		self.state = "a_preparar" if prepare else "pronto"    # F2c: a página aberta nos primeiros segundos já vê a preparação
		self.prep_now = {"fase": "arranque", "texto": "A preparar o puzzle…", "n": None, "N": None} if prepare else None
		self.job = None
		self.prep_log = []
		self.job_log = []
		self._known_stat = self._log_stat()
		self._board = None            # {ver, img, snap}
		self._board_carry = None      # (board on disk before the start-up rebuild, pieces it made again): _base
		self._small = {}              # ppc -> (ver, bytes)
		self._regions = collections.OrderedDict()
		self.region_lock = threading.Lock()   # only _regions / _region_jobs / _detail_seq (never held while composing)
		self._region_jobs = {}        # (key, ver) -> {"ev", "data", "err"}: one composition per region in flight
		self._detail_seq = {}         # detail client id -> highest seq seen (X-Detail-Client / X-Detail-Seq)
		self._detail_locks = {}       # detail client id -> Lock: one composition per client at a time
		self._pieces = collections.OrderedDict()
		self._grupo_pngs = collections.OrderedDict()   # F4 B2: (gid, rot, ppc, pieces' signature) -> PNG bytes
		self._ghosts = None           # (ver, list)
		self._fetch = None            # (mtime, dict)
		self._placements = None       # (ver, dict)
		self._sheets = {}
		self._art = None
		self.ready = ReadyCache(ready_mb)     # E: pieces ready to draw (render.piece_ready), LRU by bytes
		self.patches = PatchCache(patch_mb)   # arrays of the detail regions: a changed region is patched, not recomposed
		self._patch_tl = threading.local()    # the patch context of the region composition running in this thread
		self.patch_lock = threading.Lock()
		self.patch_stats = {"remendos": 0, "inteiras": 0, "iguais": 0, "motivos": {}}
		self._fg_cond = threading.Condition()  # (b): GUI requests in progress (detail regions, «verificar»)
		self._fg_n = 0
		self._fg_spec = False                 # the next card is being prepared (:meth:`_spec_worker`): the other jobs yield to it
		self.yields = {"n": 0, "s": 0.0}      # (b): how often / how long the background work yielded
		self._det_cond = threading.Condition()  # P-a: detail regions in progress (Gui.priority)
		self._det_n = 0
		self.det_waits = {"n": 0, "s": 0.0}   # P-a: how often / how long /api/board, /api/ghosts, /api/montar waited
		self._last_region = None              # the last detail region asked for (the warm-up starts around it)
		self._susp_bg_lock = threading.Lock()   # P0b B: the suspects after a write, in one background thread
		self._susp_flight_lock = threading.Lock()   # 2026-12-15: one evaluation of the suspects per version (in flight)
		self._susp_flight = {}
		self._placed_thread = None       # :meth:`_compare_placed`, at most once
		self._susp_bg_thread = None
		self._susp_bg_pending = False
		self.n_susp_desatualizadas = 0   # suspects answers given as the previous result (seqlock gave up)
		self._verif_lock = threading.Lock()   # «verificar» (F2): one at a time on its own fit cache, never the write lock
		self._verif_cache = None              # src.encaixe.fit._Cache of «verificar» (the hole ranking has its own, _fitc)
		self._verif_last = {}                 # (l, c, pid, theta) -> the last consistent «verificar» answer (seqlock)
		self.n_verif_desatualizadas = 0       # «verificar» answers given as the previous one / «não verificado»
		self.n_holes_rasgados = 0             # hole rankings crossed by a write: not published, computed again
		# speculative state (2026-12-01, ponto A): {key: {versao, estado, montar, holes, ...}}, one worker thread
		self._spec = {}
		self._spec_queue = collections.deque()
		self._spec_cond = threading.Condition()
		self._spec_thread = None
		# the whole «Vai buscar» list redone in the background when its rules changed (2026-12-16, :meth:`_relista_start`)
		self._relista_lock = threading.Lock()
		self._relista_thread = None
		self._spec_verify = bool(os.environ.get("PPF_ESPEC_VERIFICAR"))   # measurement: recompute and compare, never reuse
		self._spec_verify_pending = None
		self.spec_stats = {"calculadas": 0, "usadas": 0, "sem": 0, "descartadas": 0, "verificadas": 0, "diferentes": 0}
		# GET /api/montar (frente B, 2026-12-02): one computation per state, shared by simultaneous requests and kept for
		# the repeated ones (:meth:`montar_json`); ``{sig: answer}`` (LRU) and ``{sig: Event}`` of the one being computed
		self._mjson = collections.OrderedDict()
		self._mjson_fly = {}
		self._mjson_lock = threading.Lock()
		self.montar_stats = {"calculadas": 0, "cache": 0, "partilhadas": 0, "semeadas": 0}
		# prediction log (ronda registo de previsões, 2026-12-01): one line per published hole ranking, in the background
		self._prev_on = bool(previsoes)
		self._prev_reg = None
		self._prev_pend = None           # (key, rows) of the last published ranking not yet recorded
		self._prev_busy = False
		self._prev_cond = threading.Condition()
		self._prev_thread = None
		self._prev_store = {}            # look-ahead side costs reused between states (src.encaixe.previsoes.predict)
		self._prev_report = None         # (key, report) of GET /api/previsoes
		self.val_lock = threading.Lock()  # votos dos recortes (recortes_voto.jsonl), nunca o wlock
		self.prev_stats = {"gravadas": 0, "descartadas": 0, "erros": 0, "ultima": None}
		self.ingest_segment = None    # tests: replacement for segment_scan
		self.stale_info = None        # start-up check of the assets against the log (render.stale_assets)
		# P-b (DETALHE.md §13.9): start-up fill of render/placements.json (``/api/status.placements``)
		self.pl_info = {"em_falta_no_arranque": None, "preenchidas": 0, "em_falta": None, "a_preencher": False,
						"gravacoes": 0, "passagens": 0, "descartadas": 0, "sem_registo": [], "segundos": None}
		self._pl_thread = None
		self._sse_waiters = set()     # one asyncio.Event per connected SSE client (set by emit, from any thread)
		self._loop = None             # the server's event loop (stored by the first /api/events)
		self.closing = False          # set by begin_shutdown (Ctrl+C): the SSE streams end so uvicorn can close
		self._job_queue = False       # True while ``job`` is the import queue's label (writes wait instead of 409)
		self._qcond = threading.Condition()
		self._qstop = False
		self._qthread = None
		self.iq = None
		if queue:
			self.iq = ImportQueue(os.path.join(self.path, "import_queue.jsonl"))
			back = self.iq.recover()
			if back:
				activity.get("importar").warning(f"fila: {', '.join(back)} interrompido(s) pelo reinício; de volta à cabeça da fila")
			with self._qcond:
				self._queue_label_locked()
			self._qthread = threading.Thread(target=self._queue_worker, name="fila-importacao", daemon=True)
			self._qthread.start()
		if prepare:
			threading.Thread(target=self._prepare, name="preparar", daemon=True).start()

	def stop(self, timeout: float = 5.0) -> None:
		"""End the import-queue worker (after the sheet in progress) and wake the SSE clients."""
		with self._qcond:
			self._qstop = True
			self._qcond.notify_all()
		if self._qthread is not None and self._qthread is not threading.current_thread():
			self._qthread.join(timeout)
		with self._spec_cond:
			self._spec_cond.notify_all()          # the speculation worker sees _qstop and ends
		with self._prev_cond:
			self._prev_cond.notify_all()          # the prediction worker sees _qstop and ends
		th = self._prev_thread
		if th is not None and th is not threading.current_thread():
			th.join(timeout)

	# ------------------------------------------------------------ events
	def emit(self, name: str, data=None) -> None:
		with self.cond:
			self.seq += 1
			self.events.append((self.seq, name, data if data is not None else {}))
			self.cond.notify_all()
			waiters, loop = list(self._sse_waiters), self._loop
		if loop is None or not waiters:
			return
		for ev in waiters:                           # emit runs in worker threads: wake the clients in their loop
			try:
				loop.call_soon_threadsafe(ev.set)
			except RuntimeError:                     # loop closed (server stopping)
				return

	def begin_shutdown(self) -> None:
		"""The server is stopping (Ctrl+C): end every SSE stream. uvicorn's graceful shutdown waits for the open
		connections, and an ``/api/events`` stream never ends by itself, so with a browser tab open the process stayed
		alive until the tab was closed (F2b, item 2)."""
		with self.cond:
			self.closing = True
			waiters, loop = list(self._sse_waiters), self._loop
		for ev in waiters:
			try:
				loop.call_soon_threadsafe(ev.set)
			except (RuntimeError, AttributeError):
				pass

	def sse_register(self, ev, loop) -> None:
		with self.cond:
			self._loop = loop
			self._sse_waiters.add(ev)

	def sse_unregister(self, ev) -> None:
		with self.cond:
			self._sse_waiters.discard(ev)

	def _exclusive(self) -> bool:
		"""An exclusive background job holds the project (``job`` set by anything but the import queue): writes get 409."""
		return bool(self.job) and not self._job_queue

	def events_after(self, n: int) -> list:
		with self.cond:
			return [e for e in self.events if e[0] > n]

	# ------------------------------------------------------------ versions / sync
	def _log_stat(self) -> tuple:
		try:
			st = os.stat(self.pr.log_path)
			return (st.st_size, st.st_mtime_ns)
		except OSError:
			return (0, 0)

	def version(self) -> int:
		return self._log_stat()[0]

	def _holes_key(self) -> tuple:
		"""Key of the hole ranking: ``(log version, project object)``, except that a log version reached only by
		informative appends (reports: add / edit / close / reopen / delete / restore) maps to the version before them
		(:meth:`_same_state`). Those events change nothing that :func:`src.encaixe.fit.rank_all` reads, so closing a report no
		longer throws the ranking away and the GUI no longer shows «A atualizar sugestões…» for 10–15 s (2026-12-15)."""
		k = (self.version(), id(self.pr))
		return getattr(self, "_holes_alias", {}).get(k, k)

	def _same_state(self, key_before: tuple) -> None:
		"""Record that the current log version holds the same board state as ``key_before`` (only informative events
		were appended since): the hole ranking of ``key_before`` stays valid (:meth:`_holes_key`). The log only grows,
		so a size is never reused by another state of the same project object."""
		al = getattr(self, "_holes_alias", None)
		if al is None or len(al) > 512:
			al = self._holes_alias = {}
		al[(self.version(), id(self.pr))] = al.get(key_before, key_before)

	def _pl_mtime(self) -> int:
		fp = self.pr.p("render", "placements.json")
		try:
			return os.stat(fp).st_mtime_ns
		except OSError:
			return 0

	def draw_version(self) -> str:
		"""Short token of what the board images depend on beyond the log (2026-12-10): this server start and the drawing
		rule (:func:`src.desenho.render.draw_params`). The GUI appends it to the ``v=`` of every image URL, so a browser that kept
		``/api/board.jpg?v=<log version>`` from a server with the old drawing (the zoomed-out board with the scanner's
		shadow after the change of 2026-12-10, same log) asks again."""
		from src.desenho import render as _render
		return hashlib.sha1(repr((self.boot, tuple(_render.draw_params(self.pr)))).encode("utf-8")).hexdigest()[:8]

	def render_version(self) -> tuple:
		"""What a drawing of the board depends on beyond the log: ``(log size, mtime of render/placements.json)``.
		A write refreshes ``placements.json`` after the log (:meth:`_refresh_render_assets`), so a region / placement
		cache keyed on the log alone could keep the on-the-fly pose drawn in between (DETALHE.md §8)."""
		return (self.version(), self._pl_mtime())

	def sync(self) -> None:
		"""Re-open the project if ``log.jsonl`` changed outside the server (CLI run)."""
		st = self._log_stat()
		if st == self._known_stat:
			return
		if not self.wlock.acquire(blocking=False):
			return                       # our own write in progress
		try:
			st = self._log_stat()
			if st != self._known_stat:
				self.pr = _open_project(self.path)
				self._known_stat = st
				self._placements = None
				self._alta = None
				self._trigger = "externo"
				self.log(f"[servidor] log.jsonl mudou fora do servidor: projeto reaberto (versão {st[0]})")
				self.emit("board_changed", {"versao": st[0], "externo": True})
				self.emit("fetch_changed", {})
		finally:
			self.wlock.release()

	def seq_read(self, fn, tries: int = SEQ_TRIES, wait_s: float = WRITE_WAIT_S):
		"""``(True, fn())`` for a read made outside the write lock with no write starting or ending under it
		(:class:`SeqLock`), else ``(False, None)`` after ``tries`` torn attempts. Never takes the write lock, so a write
		never waits for it; between attempts it only waits for the running write to end (at most ``wait_s`` per attempt:
		a write still running then makes the attempt count as torn). An exception raised while a
		write ran is a torn attempt too; one raised with no write is a real error and goes up. Under the write lock
		(the caller is a write) the read is consistent by itself and runs once."""
		if self.wlock.owned():
			return True, fn()
		for _ in range(tries):
			s0 = self.wlock.wait_even(wait_s)
			if s0 % 2:
				continue
			try:
				v, err = fn(), None
			except Exception as e:  # noqa: BLE001 - decided below: torn (retry) or real (raise)
				v, err = None, e
			if self.wlock.seq == s0:
				if err is not None:
					raise err
				return True, v
		return False, None

	def read(self, fn, tries: int = 4):
		"""Run a read, retrying when a concurrent write changed a dict under it."""
		for k in range(tries):
			try:
				return fn()
			except RuntimeError as e:
				if "changed size" not in str(e) or k == tries - 1:
					raise
				time.sleep(0.05)

	# ------------------------------------------------------------ start-up rule
	def _prep(self, msg: str) -> None:
		line = f"[preparar] {msg}"
		self.log(line)
		self.prep_log.append(msg)
		self.emit("prepare_progress", {"msg": msg, **(self.prep_now or {})})

	def _prep_now(self, fase: str, texto: str, n=None, N=None) -> None:
		"""What the start-up is doing now, in words and ``n`` of ``N`` (F2c): ``status.preparacao`` and the SSE
		``prepare_progress`` carry it, both GUIs show it instead of a bare «a carregar»."""
		self.prep_now = {"fase": fase, "texto": texto, "n": n, "N": N}
		self.emit("prepare_progress", {"msg": texto + (f" {n} de {N}" if N else ""), **self.prep_now})

	def _sheet_counter(self, fase: str, texto: str, N: int):
		"""A ``progress`` callback for :func:`src.desenho.render.rebuild_assets`: the sheet lines (``S0001 (...)``) count
		``n`` of ``N`` sheets; every line still goes to the log and the preparation list."""
		done = [0]
		self._prep_now(fase, texto, 0, N)

		def cb(msg):
			self._prep(msg)
			if re.match(r"^S\d+ \(", str(msg)):
				done[0] += 1
				self._prep_now(fase, texto, min(done[0], N), N)
		return cb

	def activity_setup(self, *, console: bool = True, file: bool = True, stream=None):
		""":func:`src.projeto.activity.setup` with this project's ``logs/`` folder and this GUI's ring (the server's ``main``)."""
		return activity.setup(self.path if file else None, console=console, ring=self.ring, stream=stream)

	def activity_json(self, desde: Optional[int] = None, n: int = 300) -> dict:
		"""``GET /api/atividade``: the ring lines after ``desde`` (or the last ``n``), the types and levels."""
		recs = self.ring.after(int(desde)) if desde is not None else self.ring.last(n)
		return {"linhas": recs, "seq": self.ring.seq, "tipos": list(activity.TIPOS), "niveis": list(activity.NIVEIS),
				"ficheiro": self._activity_file()}

	def _activity_file(self) -> Optional[str]:
		for hd in logging.getLogger(activity.LOGGER).handlers:
			if isinstance(hd, activity.DailyFileHandler):
				return hd.path or hd.path_for(_dt.date.today())
		return None

	def _check_stale(self) -> None:
		"""Assets (npz, crops) against the log; stale sheets re-segmented (:func:`src.desenho.render.rebuild_stale`).
		Sets :attr:`stale_info` = ``{desatualizados_antes, folhas, refeitos, eventos, restantes, segundos, aviso,
		erros}``."""
		from src.desenho import render
		t0 = time.time()
		self._prep_now("ativos", "A verificar as imagens…")
		papel = self._medir_papel()
		st = render.stale_assets(self.pr)
		info = {"desatualizados_antes": st["n_pecas"], "folhas": sorted(st["sheets"]), "refeitos": 0, "eventos": 0,
				"restantes": st["n_pecas"], "segundos": None, "aviso": None, "erros": []}
		if st["n_pecas"]:
			self.state = "a_preparar"
			self._prep(f"{st['n_pecas']} peças em {st['n_folhas']} folhas desatualizadas (depois de um git pull?): "
					   f"a refazer {', '.join(info['folhas'])}…")
			# the rebuild drops the board on disk and writes placements.json: read before it, the board only needs the
			# pieces made again (2026-12-22: before, the whole board was drawn anew, minutes with 1200 pieces)
			board = self._board_from_disk(_json_rule(render.draw_params(self.pr)))
			if board is None and self._board_carry is not None:
				board = self._board_carry[0]                         # :meth:`_medir_papel` already took it off the disk
			with self.wlock:
				r = render.rebuild_stale(self.pr, progress=self._sheet_counter("imagens", "A refazer imagens: folha", st["n_folhas"]))
				self.ready.clear()
				self.patches.clear()
				self._known_stat = self._log_stat()       # our own events (if any) are not an outside change
			left = r["depois"]["n_pecas"] if r.get("depois") else st["n_pecas"]
			info.update(refeitos=st["n_pecas"] - left, restantes=left, eventos=int(r.get("eventos") or 0),
						aviso=r.get("aviso"), erros=list(r.get("errors") or []))
			self._placements = None
			self._board_carry = (board, set(st["pecas"]) | {c["piece"] for c in r.get("changed") or []} | papel)
			for e in info["erros"]:
				self._prep(f"ERRO: {e}")
			self._prep(info["aviso"] or f"ativos refeitos: {info['refeitos']} peças, 0 eventos"
					   + (f"; {left} ainda desatualizadas" if left else ""))
		info["segundos"] = round(time.time() - t0, 1)
		self.stale_info = info

	def _medir_papel(self) -> set:
		"""The paper colour of the sheets that carry one of an older rule, measured again (:func:`src.leitura.reler.medir_papel`,
		2026-12-23): ``{piece ids}`` drawn otherwise from now on. Their cells are the only ones the board composes again."""
		from src.desenho import render
		from src.leitura import reler
		from src.projeto.state import remove_file
		try:
			with self.wlock:
				r = reler.medir_papel(self.pr)
				if r:
					self.pr.save()
					self._known_stat = self._log_stat()          # our own events are not an outside change
		except Exception as e:  # noqa: BLE001 - a sheet that cannot be measured never stops the start-up
			self.log(f"[servidor] cor do papel não medida: {type(e).__name__}: {e}")
			return set()
		ids = {pid for x in r if x["mudou"] for pid in x["pecas"]}
		for x in r:
			activity.get("ativos").info(f"{x['scan']}: cor do papel medida de novo, Lab {x['antes']} → {x['depois']}"
										+ (f"; {len(x['pecas'])} peças desenhadas de novo" if x["mudou"] else ""))
		if any(self.pr.piece(pid).estado == "colocada" for pid in ids):
			board = self._board_from_disk(_json_rule(render.draw_params(self.pr)))
			for fp in self._disk_cache(BOARD_PPC):
				remove_file(fp)                                  # drawn with the other colour: only through _board_carry
			self._board_carry = (board, set(ids))
		return ids

	def _prepare(self) -> None:
		miss = missing_assets(self.pr)
		try:
			if miss:
				self.state = "a_preparar"
				self.emit("prepare_progress", {"msg": f"em falta: {', '.join(miss)}"})
				self._prep(f"pastas em falta ou vazias: {', '.join(miss)}; a regenerar a partir dos scans "
						   "(segmentação, recortes, folhas numeradas, limpeza, registo: pode demorar vários minutos)")
				from src.desenho import render
				with self.wlock:
					r = render.rebuild_assets(self.pr, progress=self._sheet_counter("imagens", "A refazer imagens: folha", len(self.pr.model.scans)))
				self.ready.clear()
				self.patches.clear()
				for e in r.get("errors", []):
					self._prep(f"ERRO: {e}")
				self._prep("recursos regenerados" + (" com erros (ver acima)" if r.get("errors") else ""))
			self._check_stale()
			self._prep_now("tabuleiro", "A compor o tabuleiro…")
			self._prep("a compor o tabuleiro")
			t0 = time.time()
			self._trigger = "arranque"
			self.board_jpg(BOARD_PPC)
			self._prep(f"tabuleiro pronto ({time.time() - t0:.1f} s; versão do log {self.version()})")
			t1 = time.time()
			self._prep_now("formas", "A preparar as formas esperadas…")
			self.ghosts()
			activity.get("arranque").info(f"fantasmas prontos ({time.time() - t1:.1f} s)")
			# 2026-12-03 (src.desenho.face): with the face drawing rule on, the faces of every sheet read / computed in the
			# background, yielding to the GUI (a region asked first computes its own sheets on the spot)
			from src.desenho import face as FACE
			if FACE.enabled(self.pr):
				threading.Thread(target=self._faces_bg, name="faces", daemon=True).start()
			# P-b: the placed pieces without a registration entry are registered in the background, after the board (its
			# disk cache is kept: only the cells whose pose changes are drawn again) and after the ghosts
			# (measured: started before them, the two shared the GIL and «pronto» went 4.7 -> 21.9 s; DETALHE.md §13.9)
			# With a fill, the hole ranking starts when it ends (_fill_then_holes): its commit takes the write lock, and a
			# ranking running meanwhile was torn and computed again (measured, DETALHE.md §13.9)
			filling = self._start_fill(then_holes=True)
			self._relista_start()
			# 1d (2026-11-15, performance phase): the hole ranking starts now, in the background, instead of with the
			# first /api/montar of the GUI (the first jump after opening shared the process with it). «pronto» does not
			# wait for it; the Montar already works without it (``a_preparar.buracos``, «A preparar sugestões… n de N»).
			if not filling:
				self.holes_json(wait=False)
			# E: the placed pieces made ready to draw in the background, after the hole ranking
			threading.Thread(target=self._prewarm, name="pre-aquecer", daemon=True).start()
		except Exception as e:  # noqa: BLE001 - the server must still come up; reported on the page
			self._prep(f"ERRO na preparação: {type(e).__name__}: {e}")
			self.log(traceback.format_exc())
		finally:
			self.state = "pronto"
			self.emit("ready", {"versao": self.version()})
			with self._qcond:                      # the import queue waits for the start-up rule
				self._qcond.notify_all()

	# ------------------------------------------------------------ fetch list
	def fetch(self) -> dict:
		from src.encaixe.query import load_fetch
		fp = self.pr.p("fetch.json")
		mt = os.path.getmtime(fp) if os.path.exists(fp) else None
		if self._fetch is None or self._fetch[0] != mt:
			self._fetch = (mt, load_fetch(self.pr))
		return self._fetch[1]

	def fetch_entries(self) -> list:
		return [e for e in self.fetch().get("entries", []) if isinstance(e, dict)]

	# ------------------------------------------------------------ placements / poses
	def placements(self) -> dict:
		from src.desenho import render
		ver = self.render_version()
		if self._placements is None or self._placements[0] != ver:
			raw = render.load_placements(self.pr).get("placements") or {}
			# an entry registered for another cell / pose (log changed outside the server) is dropped:
			# compose_board then registers the piece on the fly from its current log pose
			fresh = {pid: e for pid, e in raw.items()
					 if pid in self.pr.pieces and e.get("key") == render._entry_key(self.pr, pid)}
			self._placements = (ver, fresh)
		return self._placements[1]

	def board_pose(self, pid: str) -> tuple:
		"""``(theta_deg | None, why)`` of a piece as it sits / will sit on the board."""
		from src.desenho import render
		p = self.pr.piece(pid)
		if p.estado == "colocada" and p.celula is not None:
			e = self.placements().get(pid)
			if e is not None and e.get("key") == render._entry_key(self.pr, pid):
				return float(e["theta_deg"]), "registo"
			th = render.registered_theta(self.pr, pid)
			return th, "registo (cantos)" if th is not None else "sem registo"
		for e in self.fetch_entries():
			if e.get("piece") == pid and e.get("pose_known") and e.get("theta_deg") is not None:
				return float(e["theta_deg"]), "proposta"
		if p.theta_deg is not None:
			return float(p.theta_deg), "log"
		return None, "desconhecida"

	def _susp_placements(self) -> dict:
		"""Poses for :func:`src.encaixe.consistency.evaluate`: :meth:`placements`, plus the pieces registered on the fly
		without the image by an earlier pass (``_susp_pl``) while their key (cell, pose, anchor) holds. The
		caller stores the dict back in ``_susp_pl`` (``evaluate`` adds what it registers)."""
		from src.desenho import render
		memo = getattr(self, "_susp_pl", {})
		pl = {pid: e for pid, e in memo.items() if pid in self.pr.pieces and e.get("key") == render._entry_key(self.pr, pid)}
		pl.update(self.placements())
		return pl

	def suspeitas_json(self, pause=None) -> dict:
		"""``{summary, items, falsos_alarmes, n_em_reports}``: :func:`src.encaixe.consistency.evaluate` (suspects of the
		placed pieces, read-only; false alarms with an unchanged signature left out) joined with the open
		reports: each item gets ``report_aberto`` (the most recent open report of the same piece, or of the
		same cell when the report has no piece; else null) and ``n_em_reports`` counts the items that have one.

		Cached per log version and project object (a reopened project recomputes). The evaluation itself is
		kept apart (``_susp_eval``) so a report write, which only appends informative events, re-joins the
		reports without re-evaluating (:meth:`_reports_changed`). Poses: :meth:`_susp_placements`."""
		from src.encaixe import consistency
		key = (self.version(), id(self.pr))
		c = getattr(self, "_suspeitas", None)
		if c is not None and c[0] == key:
			return c[1]
		ev = getattr(self, "_susp_eval", None)
		owner = None
		if (ev is None or ev[0] != key) and not self.wlock.owned():
			# 2026-12-15 (auditoria): one evaluation per version. The background pass after a write and a GET of the
			# GUI arriving at the same moment both evaluated (seconds of CPU each); the second now waits for the first.
			# A write (under ``wlock``) never waits: the evaluation in flight may be waiting for that write to end.
			owner = self._susp_flight_enter(key)
			if owner is not True:
				owner.wait(SUSP_WAIT_S)
				ev = getattr(self, "_susp_eval", None)
				owner = None
				if ev is None or ev[0] != key:
					owner = self._susp_flight_enter(key)
					if owner is not True:                  # another one started meanwhile: evaluate anyway
						owner = None
		try:
			return self._suspeitas_eval(key, ev, pause)
		finally:
			if owner is True:
				self._susp_flight_leave(key)

	def _susp_flight_enter(self, key):
		"""True when this thread now evaluates the suspects of ``key``; else the :class:`threading.Event` of the
		evaluation in flight."""
		with self._susp_flight_lock:
			e = self._susp_flight.get(key)
			if e is not None:
				return e
			self._susp_flight[key] = threading.Event()
			return True

	def _susp_flight_leave(self, key) -> None:
		with self._susp_flight_lock:
			e = self._susp_flight.pop(key, None)
		if e is not None:
			e.set()

	def _suspeitas_eval(self, key, ev, pause) -> dict:
		from src.encaixe import consistency
		if ev is not None and ev[0] == key:
			r = ev[1]
		else:
			# Evaluated outside the write lock (P0b B): ``evaluate`` reads the live model, and a write applies its
			# events to it before the log. A seqlock read (:meth:`seq_read`) keeps only an evaluation no write
			# started or ended under (a move under it gave a state that never existed, with no exception: DETALHE.md
			# §11.12). After SEQ_TRIES torn attempts: the previous result marked ``desatualizada``, never the write
			# lock (the evaluation takes seconds and would hold up the «Encaixa» POST), and one more background pass.
			def go():
				k = (self.version(), id(self.pr))
				pl = self._susp_placements()
				return k, pl, consistency.evaluate(self.pr, pl, pause=pause)
			ok, v = self.seq_read(go)
			if not ok:
				self.n_susp_desatualizadas += 1
				prev = getattr(self, "_susp_last", None)
				r = dict(prev) if prev is not None else {"summary": {}, "items": [], "falsos_alarmes": []}
				r["desatualizada"] = True
				self._suspeitas_bg()
				return self._join_reports(r)
			key, pl, r = v
			self._susp_pl = pl
			self._susp_eval = (key, r)
			self._susp_last = r
		out = self._join_reports(r)
		self._suspeitas = (key, out)
		return out

	def _join_reports(self, r: dict) -> dict:
		"""``r`` (an :func:`src.encaixe.consistency.evaluate` result, not modified) with ``report_aberto`` per item and
		``n_em_reports`` (rule of ``openReportsFor`` in the GUI: same piece, or a report without piece on the
		same cell)."""
		from src.projeto import reports
		try:
			abertos = reports.list_reports(self.pr, only_open=True)
		except Exception as e:  # noqa: BLE001 - a broken reports file must not hide the suspects
			self.log(f"[servidor] reports ilegíveis na junção com as suspeitas: {e}")
			abertos = []
		by_piece, by_cell = {}, {}
		for rep in abertos:
			rid = rep.get("id")
			if not rid:
				continue
			if rep.get("piece"):
				by_piece.setdefault(rep["piece"], []).append(rid)
			elif rep.get("cell"):
				by_cell.setdefault((int(rep["cell"][0]), int(rep["cell"][1])), []).append(rid)

		def newest(ids):
			return max(ids, key=lambda x: (int(x[1:]) if x[1:].isdigit() else -1, x)) if ids else None

		items = [dict(it, report_aberto=newest(by_piece.get(it["piece"], []) + by_cell.get(tuple(it["cell"]), [])),
					  **self._susp_extra(it))
				 for it in r["items"]]
		return dict(r, items=items, n_em_reports=sum(it["report_aberto"] is not None for it in items))

	def _susp_extra(self, it: dict) -> dict:
		"""What the GUI needs to show one suspect in plain words (2026-12-06, «Peças suspeitas» compreensíveis):
		``theta_deg`` (the board pose, for the «agora» / «sugerida» pictures), ``lote`` / ``n_no_lote`` (saco · nº),
		``rodavel`` (the suggested rotation can be applied with ``acao: rodar``: a ``colocada`` piece with a pose and a
		``rot_alt_deg``) and, for ``recorte``, the twin's ``gemea_theta_deg`` / ``gemea_lote`` / ``gemea_n_no_lote``.
		Never raises: a missing value is None."""
		out = {"theta_deg": None, "lote": None, "n_no_lote": None, "rodavel": False}
		try:
			p = self.pr.piece(it["piece"])
			out.update(lote=p.lote, n_no_lote=p.n_no_lote)
			th, _ = self.board_pose(it["piece"])
			out["theta_deg"] = th
			out["rodavel"] = bool(p.estado == "colocada" and th is not None and it.get("rot_alt_deg"))
			tw = it.get("gemea")
			if tw and tw in self.pr.pieces:
				q = self.pr.piece(tw)
				out.update(gemea_theta_deg=self.board_pose(tw)[0], gemea_lote=q.lote, gemea_n_no_lote=q.n_no_lote)
		except Exception as e:  # noqa: BLE001 - informative only
			self.log(f"[servidor] suspeita {it.get('piece')}: sem pose/saco para a GUI ({e})")
		return out

	def _emit_suspeitas(self, pause=None) -> Optional[dict]:
		"""SSE ``suspeitas_changed`` with the summary of :meth:`suspeitas_json` plus ``n_em_reports``; never raises
		(the suspects are informative; a failure is logged and None returned)."""
		try:
			s = self.suspeitas_json(pause=pause)
			data = dict(s["summary"], n_em_reports=s["n_em_reports"])
		except Exception as e:  # noqa: BLE001
			self.log(f"[servidor] suspeitas não recalculadas: {e}")
			return None
		self.emit("suspeitas_changed", data)
		return data

	@contextlib.contextmanager
	def foreground(self):
		"""(b), 2026-11-15, decision of Tiago: while a GUI request that someone is waiting for runs (a detail region
		being composed, a «verificar»), every background job yields (:meth:`yield_to_gui`): the hole ranking, the
		suspects after a write and the warm-up of the pieces ready to draw."""
		with self._fg_cond:
			self._fg_n += 1
		try:
			yield
		finally:
			with self._fg_cond:
				self._fg_n -= 1
				if self._fg_n == 0:
					self._fg_cond.notify_all()

	def card_write(self, fn):
		"""A card's write (``/api/confirm``, ``/api/holes/…/confirmar|rejeitar``) run as a GUI request (2026-12-16, the
		other AI's measurement on Windows: a 2nd click waited 4,4 s in its POST while the hole ranking, the predictions
		and the suspects of the 1st click took the processor): the background jobs yield to it at their next pause, as
		they do to the board and the Montar. No job waits for a write while it yields (the write lock is taken by the
		writes only; the suspects never wait under it)."""
		with self.foreground():
			return fn()

	def yield_to_gui(self, spec: bool = False) -> None:
		"""Called by the background jobs between pieces / holes: returns at once when no GUI request runs (nor, since
		2026-12-22, the preparation of the next card, which yields with ``spec``: the user presses the button in a few
		seconds, and the warm-up, the loose groups and the suspects doubled the time it took), else waits
		until none runs (at most :data:`YIELD_MAX_S` per call, so a stream of requests cannot starve the job; the
		work already done is kept, the job goes on where it was)."""
		if self.closing or not (self._fg_n or (self._fg_spec and not spec)):
			return
		t0 = time.perf_counter()
		with self._fg_cond:
			self._fg_cond.wait_for(lambda: self.closing or not (self._fg_n or (self._fg_spec and not spec)), timeout=YIELD_MAX_S)
		self.yields["n"] += 1
		self.yields["s"] += time.perf_counter() - t0

	@contextlib.contextmanager
	def priority(self):
		"""P-a (2026-11-16, DETALHE.md §13.10): a detail region (``board.jpg`` with ``region``) in progress, held by
		:class:`DetailFirst` from the arrival of the request to its answer. ``/api/board``, ``/api/ghosts`` and
		``/api/montar`` wait for it at their start (:meth:`after_detail`): after a write the browser asks for the detail
		of the new version and for those three at the same moment, and the three in Python took the GIL from the
		composition («perto» 1,21 s, 0,38 s without them). A detail that ends, fails or is dropped (409) leaves at once;
		nothing here takes a lock of the writes."""
		with self._det_cond:
			self._det_n += 1
		try:
			yield
		finally:
			with self._det_cond:
				self._det_n -= 1
				if self._det_n == 0:
					self._det_cond.notify_all()

	def after_detail(self) -> float:
		"""Called at the start of ``/api/board``, ``/api/ghosts``, ``/api/montar``, ``/api/grupos`` and the group PNG
		(no lock held): returns at once when no detail region is in progress, else waits until none is, at most
		:data:`DETALHE_ESPERA_S` (a detail that never ends cannot hold them longer). Returns the seconds waited."""
		if not self._det_n or self.closing:
			return 0.0
		t0 = time.perf_counter()
		with self._det_cond:
			self._det_cond.wait_for(lambda: self._det_n == 0 or self.closing, timeout=DETALHE_ESPERA_S)
		dt = time.perf_counter() - t0
		self.det_waits["n"] += 1
		self.det_waits["s"] += dt
		return dt

	def _faces_bg(self) -> None:
		"""The faces (:mod:`src.desenho.face`) of every sheet loaded or computed, one sheet at a time, yielding to the GUI.
		Never fails (a sheet that fails is computed again when a region asks for it)."""
		from src.desenho import face as FACE
		t0 = time.time()
		n = 0
		for sid in sorted(self.pr.model.scans):
			if self.closing:
				return
			self.yield_to_gui()
			try:
				self.read(lambda: FACE.load_sheet(self.pr, sid))
				n += 1
			except Exception as e:  # noqa: BLE001 - only a warm-up
				self.log(f"[servidor] face da folha {sid} não calculada: {e}")
		activity.get("cache").info(f"faces das peças (desenho sem a sombra): {n} folhas em {time.time() - t0:.1f} s")

	def _prewarm(self) -> None:
		"""E (2026-11-15): after the start-up hole ranking, make every placed piece ready to draw (:class:`ReadyCache`),
		the ones around the last detail region first, until the budget is nearly full. Never fails."""
		try:
			if self._pl_thread is not None:             # after the P-b fill, which starts the ranking when it ends
				self._pl_thread.join()
			th = getattr(self, "_holes_thread", None)
			if th is not None:
				th.join()
			t0 = time.time()
			pr = self.pr
			cells = {pid: tuple(p.celula) for pid, p in list(pr.pieces.items()) if p.estado == "colocada" and p.celula}
			reg = self._last_region
			if reg:
				cl, cc = (reg[0] + reg[2]) / 2.0, (reg[1] + reg[3]) / 2.0
			else:
				cl, cc = pr.profile.rows / 2.0, pr.profile.cols / 2.0
			order = sorted(cells, key=lambda pid: (cells[pid][0] - cl) ** 2 + (cells[pid][1] - cc) ** 2)
			# 2026-12-16: first the pieces of the «Vai buscar» list (the Montar cards draw them as the board does,
			# :func:`src.desenho.render.piece_rgba_final`): the next card's image is then ready before it is shown
			try:
				fila = [e["piece"] for e in self.fetch_entries() if e.get("piece") in pr.pieces]
			except Exception:  # noqa: BLE001 - only a warm-up
				fila = []
			order = list(dict.fromkeys(fila + order))
			n = 0
			for pid in order:
				if self.closing:
					return
				with self.ready.lock:
					full = self.ready.nbytes > 0.95 * self.ready.budget
				if full:
					break
				self.yield_to_gui()
				if not self.ready.has(self.pr, pid):
					self.read(lambda: self.ready.get(self.pr, pid))
					n += 1
			activity.get("cache").info(f"peças prontas a desenhar: {n} em {time.time() - t0:.1f} s ({self.ready.stats()['mb']} MB)")
			# 2026-12-15: o corte aprendido no desenho; os contornos calculados agora ficam em disco para o próximo arranque
			from src.desenho import recorte_aprendido as APR
			APR.guardar_formas(self.pr)
			from src.desenho import render as _R
			_R.guardar_vetores(self.pr)
			self._warm_thumbs()
		except Exception as e:  # noqa: BLE001 - only a warm-up
			self.log(f"[servidor] pré-aquecimento das peças parado: {e}")

	THUMB_PX = 128          # the thumbnail size every list asks for (pecas.js PC_THUMB, grupos.js, novo.js, diagnostico.js)

	def _warm_thumbs(self) -> None:
		"""2026-12-16 (o Tiago: «ao abrir a página de peças tenho sempre de esperar»): every thumbnail of «Peças» made
		in the background, on disk (:meth:`piece_png`), in the order of the page (newest bag first), yielding to the
		GUI; a thumbnail already on disk costs one ``open``. A cold one costs ≈ 0,5–4 s (the final drawing), so the
		first start after an update fills them over some minutes; then «Peças» opens from disk."""
		t0 = time.time()
		pr = self.pr
		rem = {sid for sid, sc in list(pr.model.scans.items()) if sc.get("removida")}
		pcs = [p for p in list(pr.pieces.values()) if p.scan_id not in rem]
		pcs.sort(key=lambda p: (p.lote is None, -(p.lote or 0), p.scan_id or "", p.n_no_lote or 0, p.id))
		n = feitas = 0
		for p in pcs:
			if self.closing:
				return
			self.yield_to_gui()
			try:
				t1 = time.perf_counter()
				self.piece_png(p.id, "scan", self.THUMB_PX, background=True)
				n += 1
				feitas += time.perf_counter() - t1 > 0.05
			except Exception:  # noqa: BLE001 - a piece without crop: no thumbnail, the page shows its fallback
				continue
		activity.get("cache").info(f"miniaturas de «Peças» prontas: {n} ({feitas} desenhadas agora) em {time.time() - t0:.0f} s")

	def _suspeitas_bg(self) -> None:
		"""Recompute the suspects and emit ``suspeitas_changed`` in a background thread, after the write answered
		(2026-11-15, P0b B, decision of Tiago: the panel and the SSE arrive after the answer; ``consistency.evaluate``
		was 1,6 s of the «Encaixa» POST, 2,6-3,6 s with the GUI open). Writes that come while it runs are coalesced
		into one more pass; reads go through :meth:`read` (retried if a write changes the project under it)."""
		with self._susp_bg_lock:
			self._susp_bg_pending = True
			th = self._susp_bg_thread
			if th is not None and th.is_alive():
				return

			def run():
				while True:
					with self._susp_bg_lock:
						if not self._susp_bg_pending:
							self._susp_bg_thread = None
							return
						self._susp_bg_pending = False
					self._wait_holes(SUSP_APOS_BURACOS_S)
					try:
						t0 = time.perf_counter()
						self.read(lambda: self._emit_suspeitas(pause=self.yield_to_gui))
						activity.get("cache").info(f"suspeitas recalculadas depois da escrita ({time.perf_counter() - t0:.1f} s)")
					except Exception as e:  # noqa: BLE001 - informative; logged
						self.log(f"[servidor] suspeitas não recalculadas: {e}")
			th = threading.Thread(target=run, name="suspeitas", daemon=True)
			self._susp_bg_thread = th
			th.start()

	def _wait_holes(self, timeout: float) -> None:
		"""Let the hole ranking of the current state finish first (2026-12-15): the suspects are informative, the next
		card of the Montar waits for the ranking, and on Tiago's PC the two together took 10-19 s each, competing for
		the GIL. Waits while the ranking thread runs (it starts right after a write), at most ``timeout`` s; returns at
		once when the ranking of this state is published or nobody is computing it."""
		t0 = time.time()
		while time.time() - t0 < timeout:
			th = getattr(self, "_holes_thread", None)
			if th is not None and th.is_alive():
				th.join(0.1)
				continue
			c = getattr(self, "_holes", None)
			if (c is not None and c[0] == self._holes_key()) or time.time() - t0 > 0.5:
				return
			time.sleep(0.05)

	def wait_suspeitas(self, timeout: float = 60.0) -> None:
		"""Wait for the background recomputation of the suspects (tests, CLI-like callers)."""
		t0 = time.time()
		while time.time() - t0 < timeout:
			with self._susp_bg_lock:
				th = self._susp_bg_thread
			if th is None:
				return
			th.join(0.05)

	def _reports_changed(self, key_before: tuple) -> None:
		"""After a report write (informative log events only): carry the evaluation over to the new log version
		when it was current before the write, drop the joined cache, emit ``suspeitas_changed``."""
		self._same_state(key_before)
		ev = getattr(self, "_susp_eval", None)
		if ev is not None and ev[0] == key_before:
			self._susp_eval = ((self.version(), id(self.pr)), ev[1])
		self._suspeitas = None
		self._emit_suspeitas()

	# ------------------------------------------------------------ hole mould (M11, src/encaixe/fit.py): «candidatas para este buraco»
	def _fit_cache(self):
		"""One :class:`src.encaixe.fit._Cache` (strips on disk in ``render/fit/strips.npz``, eroded sides in memory) bound to the
		current project object and calibration."""
		from src.encaixe import fit as F
		cal = F.calibration(self.pr)
		c = getattr(self, "_fitc", None)
		if c is None or c.calib != cal:
			c = F._Cache(self.pr, cal)
			self._fitc = c
			activity.get("cache").info(f"tiras das peças: {c.n_loaded} em cache (render/fit/strips.npz)"
									   + ("" if c.n_loaded else "; a primeira lista de buracos calcula-as (≈ 0,3 s por peça)"))
		elif c.pr is not self.pr:
			c.rebind(self.pr)
		self.pr.fit_cache = c           # the queries of the writes read it too (it took 0,3 s to read the file each time)
		return c

	def _alta_counter(self, regra: str = "alta") -> dict:
		"""``fit.rule_counter`` of rule ``regra`` (``alta`` = ``fit.alta_counter``) of the current log (cached per version)."""
		from src.encaixe import fit as F
		ver = self.version()
		c = self._alta if isinstance(self._alta, dict) else {}
		x = c.get(regra)
		if x is None or x[0] != ver:
			x = (ver, F.rule_counter(self.pr, regra))
			c[regra] = x
			self._alta = c
		return x[1]

	def uma_json(self, *, drawings: bool = True) -> dict:
		"""The ``uma_vizinha`` hole suggestions (ceu-regra-a, 2026-11-30): a hole with ONE mounted neighbour whose rank-1
		candidate has margin >= ``margin_one`` and cost <= ``t_abs`` (:func:`src.encaixe.fit.suggestion_rule`). Same shape as
		:meth:`alta_json` (``decision='uma_vizinha'``, own counter and pause); never «quase certo» in the Montar."""
		return self.alta_json(regra="uma_vizinha", drawings=drawings)

	def testar_json(self, *, drawings: bool = True) -> dict:
		"""The level «a testar» (ronda 2026-12-01): ``{faixas: {regra: alta_json(regra)}, ordem, desligadas}`` for the bands
		of :data:`src.encaixe.fit.TESTAR_RULES` that are on (``FitCalibration.testar_off``), each with its own counter and pause;
		always «a confirmar» in the Montar, after the current levels."""
		from src.encaixe import fit as F
		cal = F.calibration(self.pr)
		off = set(cal.testar_off)
		# «fim da zona» (2026-12-02) and «resgate das cordas» (2026-12-03) only with their switch on
		rules = [r for r in F.TESTAR_RULES if F.rule_enabled(cal, r)]
		on = [r for r in rules if r not in off]
		return {"ordem": on, "desligadas": [r for r in rules if r in off],
				"rotulos": {r: t for r, t in F.TESTAR_LABELS.items() if F.rule_enabled(cal, r)},
				"faixas": {r: dict(self.alta_json(regra=r, drawings=drawings), rotulo=F.TESTAR_LABELS[r]) for r in on}}

	def alta_json(self, regra: str = "alta", *, drawings: bool = True) -> dict:
		"""The ``alta`` hole suggestions for «Vai buscar» (M11_CRITERIOS §8): ``{a_calcular, em_pausa, contador,
		progresso, entries, conflitos, n_alta}``. Each entry has the shape of a fetch entry (``origin='buraco'``,
		``decision='alta'``, ``grupo='coloca_agora'``) plus ``hole`` (rank, J, margem, m, d1, d2, zona, vizinhas),
		``desenho`` (as ``GET /api/holes/{l}/{c}``), ``fundida_com_gemea`` (the accepted twin proposal says the same
		piece and cell: one card, two chips) and ``conflito_gemea`` (the twin proposal sends the piece elsewhere).
		While paused the entries are still returned (the GUI moves them to the «Buracos» page).

		While the ranking is recomputed (every write invalidates it; the first one takes minutes) the entries come from
		the LAST complete ranking, kept only if still valid (piece still loose, hole still empty, not rejected,
		neighbours still placed) and marked ``desatualizada``: the list the user was working with stays on screen
		until the new one is ready (F2b, item 3; before, the entries were [] during the whole recomputation)."""
		from src.encaixe import fit as F
		uma = regra == F.REGRA_UMA_VIZINHA
		testar = regra in F.TESTAR_RULES
		hj = self.holes_json(wait=False)
		cnt = self._alta_counter(regra)
		out = {"regra": regra, "a_calcular": bool(hj.get("a_calcular")), "em_pausa": bool(cnt["em_pausa"]), "contador": cnt,
			   "progresso": self._holes_progress if hj.get("a_calcular") else None, "entries": [], "conflitos": [],
			   "n_alta": 0, "erro": hj.get("erro"), "desatualizada": False}
		stale = False
		if hj.get("a_calcular") and not hj.get("erro"):
			prev = self._holes_prev
			if prev is None:
				return out
			hj, stale = prev, True
			out["desatualizada"] = True
		elif hj.get("erro"):
			return out
		rejected = {(pid, tuple(cell)) for pid, cell, _ in self.pr.model.rejections} if stale else set()
		twins = {}
		for e in self.fetch_entries():
			if e.get("piece") and e.get("cell") and e.get("origin") in ("gemeo", "borda", "imagem") and e.get("decision") in ("aceite", "ambigua"):
				twins.setdefault(e["piece"], []).append((tuple(e["cell"]), e))
		rows = []
		for h in hj.get("buracos", []):
			if (h.get("sugestao") != regra if (uma or testar) else h["confianca"] != "alta") or not h["candidatas"]:
				continue
			out["n_alta"] += 1
			c0 = h["candidatas"][0]
			if int(c0["rank"]) != 1:
				continue
			if stale and not self._alta_still_valid(h, c0["piece"], rejected):
				out["n_alta"] -= 1
				continue
			if h.get("atribuida") not in (None, c0["piece"]):
				out["conflitos"].append({"cell": h["cell"], "piece": c0["piece"], "atribuida": h["atribuida"]})
				continue
			pid = c0["piece"]
			p = self.pr.pieces.get(pid)
			tw = twins.get(pid, [])
			same = [e for cl, e in tw if cl == tuple(h["cell"])]
			other = [cl for cl, _ in tw if cl != tuple(h["cell"])]
			viz_txt = ", ".join(v["dir"] + " " + v["piece"] for v in h["vizinhas"])
			e = {"origin": "buraco", "piece": pid, "lote": c0.get("lote"), "n_no_lote": c0.get("n_no_lote"), "scan_id": c0.get("scan_id"),
				 "cell": list(h["cell"]), "decision": regra, "margin": h.get("margem"), "dE": None, "d1_mm": None, "query": None, "pair": None,
				 "rank": c0["rank"], "score": c0["J"], "phi_deg": None, "theta_deg": c0.get("theta_deg"),
				 "rot_ambigua": bool(c0.get("rot_ambigua")), "theta_alt": (c0.get("theta_alt") if c0.get("rot_ambigua") else None),
				 "pose_known": c0.get("theta_deg") is not None, "grupo": "coloca_agora",
				 "origem_txt": (ORIGIN_TXT_TESTAR if testar else ORIGIN_TXT_UMA if uma else ORIGIN_TXT["buraco"]),
				 "faixa_txt": (F.TESTAR_LABELS.get(regra) if testar else None),
				 "estado_atual": (p.estado if p is not None else None), "crop_path": (p.crop_path if p is not None else None),
				 "vizinhas_montadas": h["m"], "reasons": list(h.get("razoes") or []),
				 "razoes_txt": [(f"só 1 vizinha montada ({viz_txt}): a forma e a imagem desse lado encaixam (custo {_fmt(c0['J'])}); confirma na mesa"
								 if (uma or (testar and h["m"] == 1)) else f"{h['m']} vizinhas montadas ({viz_txt}): a forma e a imagem dos lados encaixam (custo {_fmt(c0['J'])})"),
								f"a 2.ª candidata fica a {('> 999' if (h.get('margem') or 0) > 999 else _fmt(h['margem']))}×"
								+ (" (abaixo de 1,5: a testar na mesa)" if testar else " (margem ≥ 1,5 exigida)")
								+ (f"; {h['n_finitas']} de {h['n_pool']} soltas com custo finito" if h.get("n_pool") else "")],
				 "hole": {"rank": c0["rank"], "J": c0["J"], "custo": c0["J"], "margem": h.get("margem"), "m": h["m"], "d1": h.get("d1"),
						  "d2": h.get("d2"), "t_abs": h.get("t_abs"), "zona": h.get("zona"), "vizinhas": h["vizinhas"], "confianca": h["confianca"],
						  "regra": regra, "fit_version": F.FIT_VERSION, "candidatas": h["candidatas"],
						  **({"fim_prec": h["fim_prec"]} if h.get("fim_prec") is not None else {})},
				 "fundida_com_gemea": bool(same),
				 **({"recusa_expirada": True, "aviso_txt": F.RECUSA_EXPIRA_TXT} if h.get("recusa_expirada") == pid else {}), "gemea_decision": (same[0].get("decision") if same else None),
				 "twin_id": (same[0].get("twin_id") if same else None), "twin_cell": (same[0].get("twin_cell") if same else None),
				 "conflito_gemea": (list(other[0]) if other else None),
				 "desenho": self._hole_drawing(h) if drawings else None}
			if stale:
				e["desatualizada"] = True
			rows.append(e)
		# «fim da zona» (2026-12-02): the band with the highest measured precision first, then the margin (fim_prec None = 0)
		rows.sort(key=lambda e: (-((e.get("hole") or {}).get("fim_prec") or 0.0), -(e["margin"] or 0.0), e["piece"]))
		for i, e in enumerate(rows, 1):
			e["ordem"] = i
		out["entries"] = rows
		return out

	def _alta_still_valid(self, h: dict, pid: str, rejected: set) -> bool:
		"""A suggestion of the previous ranking still stands: the piece is still loose, the hole still empty (and not
		marked), the pair not rejected and every neighbour that defined the mould still placed."""
		pr = self.pr
		p = pr.pieces.get(pid)
		cell = tuple(h["cell"])
		if p is None or (pid, cell) in rejected:
			return False
		if p.estado not in ("solta", "emparelhada"):
			from src.encaixe import grupos as GR
			if not (p.estado == "em_seccao" and GR.loose_member(pr, pid)):
				return False
		if pr.board[cell]["estado"] != "vazia" or any(q.estado == "posicao_conhecida" and q.celula == cell for q in pr.pieces.values()):
			return False
		for v in h.get("vizinhas", []):
			q = pr.pieces.get(v["piece"])
			if q is None or q.estado != "colocada":
				return False
		return True

	def resume_alta(self, body: dict) -> dict:
		"""``POST /api/holes/alta/reativar`` ``{nota?, regra?}``: log ``holes_alta_resumed`` (the pause window of that rule
		restarts; ``regra`` ``alta`` by default, or ``uma_vizinha``)."""
		from src.encaixe import fit as F
		regra = str((body or {}).get("regra") or "alta")
		if regra not in F.SUGGESTION_RULES:
			return {"error": f"regra desconhecida {regra!r}"}
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			nota = str((body or {}).get("nota") or "").strip()[:200]
			cnt = self._alta_counter(regra)
			ev = self.pr.resume_alta(autor="tiago", nota=nota, regra=regra)
			self.pr.save()
			self._known_stat = self._log_stat()
			self._alta = None
			activity.get("buracos").info(f"sugestões {regra} reativadas (janela anterior: {cnt['janela']['falhas']} falhas em {cnt['janela']['n']})")
			self.emit("fetch_changed", {})
			self.emit("holes_changed", {"versao": self.version(), "reativado": True, "regra": regra})
			return {"ok": True, "evento": ev, "contador": self._alta_counter(regra)}
		finally:
			self.wlock.release()

	def _holes_empty(self, key, **extra) -> dict:
		return {"versao": key[0], "a_calcular": True, "buracos": [], "resumo": {}, **extra}

	def holes_json(self, *, wait: bool = False) -> dict:
		"""``GET /api/holes``: every hole of the board (empty cell with >= 1 mounted neighbour with shape and pose)
		ranked against the loose pool by :func:`src.encaixe.fit.rank_all` (joint assignment on), ordered by confidence.
		Cached per log version and project object; the first computation takes minutes (strips of the mounted
		neighbours, ~0.3 s each, then cached on disk), so it runs in a background thread and the answer says
		``a_calcular`` until it is done (SSE ``holes_changed``); ``wait=True`` blocks (tests, CLI)."""
		key = self._holes_key()
		c = getattr(self, "_holes", None)
		if c is not None and c[0] == key:
			if self._holes_hit_logged != key:
				self._holes_hit_logged = key
				activity.get("cache").info(f"buracos: cache usada (versão {key[0]}, {c[1].get('resumo', {}).get('n_buracos', 0)} buracos)")
			return c[1]
		th = getattr(self, "_holes_thread", None)
		if th is not None and th.is_alive():
			if not wait:
				return self._holes_empty(key)
			th.join()
			c = getattr(self, "_holes", None)
			if c is not None and c[0] == key:
				return c[1]
		if wait:
			return self._compute_holes(key)
		th = threading.Thread(target=self._compute_holes, args=(key,), daemon=True, name="holes")
		self._holes_thread = th
		th.start()
		return self._holes_empty(key)

	def _holes_progress_cb(self, n: int, N: int, secs: float) -> None:
		self._holes_progress = {"n": n, "N": N, "segundos": round(secs, 1)}
		activity.get("progresso").info(f"tiras e lados das peças montadas e soltas: {n}/{N} ({secs:.0f} s)")
		self.emit("holes_progress", dict(self._holes_progress))

	def _compute_holes(self, key) -> dict:
		"""The hole ranking (:func:`src.encaixe.fit.rank_all`) published in ``_holes`` / ``_holes_prev`` with ``holes_changed``.

		Read outside the write lock (2026-11-15, decision of Tiago; DETALHE.md §13.5 / §13.7): ``rank_all`` reads the live
		model, and a write in the middle gave a ranking of a state that never existed, kept in ``_holes_prev`` (the list
		«Vai buscar» shows during the next recomputation). Seqlock: the pass starts when no write runs and is published
		only if no write started or ended under it; else nothing is touched (no ``_holes``, no ``_holes_prev``, no
		``holes_changed``: ``alta_json`` keeps showing the previous list marked ``desatualizada``) and it runs again, so
		it publishes as soon as the writes stop. Under the write lock (a write asking with ``wait=True``) one pass."""
		if self.wlock.owned():
			return self._holes_pass(key)[1]
		while True:
			s0 = self.wlock.wait_even(WRITE_WAIT_S)
			if s0 % 2:
				continue
			key = self._holes_key()
			# 2026-12-16: a write may have published this version's ranking meanwhile (the speculative one of its click)
			cached = getattr(self, "_holes", None)
			if cached is not None and cached[0] == key and self.wlock.seq == s0:
				return cached[1]
			torn_err, out = self._holes_pass(key, publish=lambda: self.wlock.seq == s0)
			if out is not None:
				if self.wlock.seq == s0:
					return out
				continue           # published, but a write came right after: its request was absorbed by this thread
			self.n_holes_rasgados += 1
			activity.get("buracos").info(f"buracos: ranking cruzado por uma escrita (versão {key[0]}): não publicado, a recalcular"
										 + (f" ({torn_err})" if torn_err else ""))

	def _holes_pass(self, key, publish=None) -> tuple:
		"""One pass of :meth:`_compute_holes`: ``(error_text | None, out)``; ``out`` None when ``publish()`` says a write
		crossed it (then nothing is published)."""
		from src.encaixe import fit as F
		t0 = time.time()
		activity.get("buracos").info(f"buracos: a recalcular o ranking (versão {key[0]})")
		err = None
		try:
			cache = self._fit_cache()
			# (b): from a background thread the ranking yields to the GUI's detail / «verificar» requests
			pause = self.yield_to_gui if threading.current_thread() is getattr(self, "_holes_thread", None) else None
			if pause is not None and publish is not None:
				# 2026-12-16: a pass crossed by a write stops at its next pause instead of finishing a ranking that
				# will not be published (the other AI saw the ranking of the version between two quick clicks run on)
				y = pause

				def pause():
					y()
					if not publish():
						raise _Crossed()
			r = self.read(lambda: F.rank_all(self.pr, calib=cache.calib, cache=cache, progress=self._holes_progress_cb,
											 pause=pause))
		except _Crossed:
			return None, None
		except Exception as e:  # noqa: BLE001 - the ranking is informative; the GUI shows the error
			err = f"{type(e).__name__}: {e}"
			r = {"error": str(e)}
		if publish is not None and not publish():
			return err, None
		if err is not None:
			self.log(f"[servidor] buracos não calculados: {err}")
		self._holes_progress = None
		out = self._holes_payload(r, key, time.time() - t0)
		self._holes = (key, out)
		if "erro" not in out["resumo"]:
			self._holes_prev = out
		rs = out["resumo"]
		tiras = r.get("tiras") or {}
		if "erro" in rs:
			activity.get("buracos").warning(f"buracos: sem ranking ({rs['erro']}) em {time.time() - t0:.1f} s")
		else:
			activity.get("buracos").info(f"buracos: {rs['n_buracos']} buracos × {rs['n_soltas']} soltas em {rs['segundos']} s; "
										 f"alta {rs['por_confianca'].get('alta', 0)} ({rs['alta_m2']} com ≥ 2 viz.), média {rs['por_confianca'].get('media', 0)}, "
										 f"sem {rs['por_confianca'].get('sem', 0)}; tiras calculadas {tiras.get('calculadas', 0)}, em cache {tiras.get('em_cache', 0)}")
		self.emit("holes_changed", dict(out["resumo"], versao=key[0]))
		self._prev_schedule(key, out)
		self._soltas_pass(key, cache if err is None else None)
		self._compare_placed()
		return None, out

	def _compare_placed(self) -> None:
		"""Compare with the art the placed pieces that never were (2026-12-22), once per run of the program, in a thread of
		its own behind everything the GUI asks: what the suspects of grade ``outro_sitio`` need (:func:`src.imagem.localizar.misplaced`).
		A piece is compared while it is loose, so only the ones placed before this existed are left (kept on disk)."""
		if self._placed_thread is not None:
			return

		def run():
			from src.imagem import localizar
			try:
				pr = self.pr
				art = localizar.usable_art(pr)
				if art is None:
					return
				ids = self.read(lambda: [p.id for p in pr.pieces.values() if p.estado == "colocada" and p.celula and pr.shape(p.id) is not None
										 and pr.shape(p.id).ok])
				st, t0 = localizar.score_maps(pr, art), time.time()
				n0 = len(st.data)
				st.get(pr, ids, art, pause=self.yield_to_gui)
				if len(st.data) > n0 and not self.closing:
					activity.get("progresso").info(f"peças já postas comparadas com a imagem do puzzle ({len(st.data) - n0} em {time.time() - t0:.0f} s)")
					for e in list(self._susp_flight.values()):      # an evaluation in flight did not see them
						e.wait(SUSP_WAIT_S)
					self._suspeitas = self._susp_eval = None
					self._suspeitas_bg()
			except Exception as e:  # noqa: BLE001 - informative; logged
				self.log(f"[servidor] peças postas não comparadas com a imagem: {type(e).__name__}: {e}")
		self._placed_thread = threading.Thread(target=run, name="comparar-postas", daemon=True)
		self._placed_thread.start()

	def _soltas_pass(self, key, cache) -> None:
		"""Grupos entre peças soltas (:func:`src.encaixe.soltas.propostas`, ronda 2026-12-15) calculados logo a seguir ao ranking
		dos buracos, com a mesma cache (as tiras e os lados das soltas já estão feitos): ``_soltas = (key, resultado)``
		e ``_soltas_prev`` (a lista anterior, mostrada enquanto se recalcula); SSE ``grupos_changed`` quando a lista de
		ids muda. Informativo: um erro fica no registo e não toca no ranking."""
		from src.encaixe import soltas as SO
		if cache is None:
			return
		t0 = time.time()
		try:
			# 2026-12-15 noite: também as sugestões de lugar vizinhas (gémea, par) confirmadas pelo encaixe entre elas
			r = self.read(lambda: SO.propostas(self.pr, cache=cache, previstas=self.fetch_entries(), pause=self.yield_to_gui))
		except Exception as e:  # noqa: BLE001 - informative
			activity.get("buracos").warning(f"grupos entre soltas não calculados: {type(e).__name__}: {e}")
			return
		try:
			from src.encaixe import historico
			historico.registar_grupos(self.pr, r)      # 2026-12-21: grupos mostrados e pequenos, para «porque agora?»
		except Exception:  # noqa: BLE001 - informative
			pass
		antes = getattr(self, "_soltas_prev", None)
		self._soltas = (key, r)
		self._soltas_prev = r
		activity.get("buracos").info(f"grupos entre soltas: {len(r['propostas'])} propostas, {r['n_ligacoes']} ligações ({r.get('n_ligacoes_lugar', 0)} pelo lugar) entre "
									 f"{r['n_soltas']} soltas (forma {r['forma']}); crescer/juntar grupos soltos: {len(r.get('juntar') or [])} "
									 f"em {time.time() - t0:.1f} s")
		if antes is None or [x["id"] for x in antes["propostas"]] != [x["id"] for x in r["propostas"]]:
			self.emit("grupos_changed", {"grupo": None, "acao": "soltas"})
		# 2026-12-15 noite: a validação das sugestões de lugar pelas vizinhas sugeridas muda a ordem do Montar
		if (antes or {}).get("vizinhas") != r.get("vizinhas"):
			self.emit("fetch_changed", {"motivo": "vizinhas_sugeridas"})
		# 2026-12-17: as sugestões «crescer / juntar grupos soltos» são cartões do Montar
		elif [x["id"] for x in (antes or {}).get("juntar") or []] != [x["id"] for x in r.get("juntar") or []]:
			self.emit("fetch_changed", {"motivo": "juntar"})

	@staticmethod
	def _hole_row(h: dict) -> dict:
		return {"cell": list(h["cell"]), "m": h["m"], "zona": h.get("zone"), "confianca": h["confidence"], "sugestao": h.get("sugestao"),
				"ausente_provavel": bool(h.get("ausente_provavel")), "d1": h["d1"],
				"d2": h["d2"], "margem": h["margin"], "n_finitas": h["n_finite"], "n_pool": h["n_pool"], "atribuida": h.get("assigned"),
				"razoes": h["reasons"], "f_exigidos": h.get("f_required", []), "t_abs": (h.get("calib") or {}).get("t_abs"),
				"vizinhas": [{"dir": x["direction"], "piece": x["piece"], "kind": x.get("kind"), "scan_id": x.get("scan_id")} for x in h.get("sides", [])],
				"candidatas": [{"piece": c["id"], "lote": c["lote"], "n_no_lote": c["n_no_lote"], "scan_id": c.get("scan_id"), "rank": c["rank"],
								"J": c["J"], "rot": c["rot"], "theta_deg": c["theta_deg"],
								"melhor_para": (list(c["melhor_para"]) if c.get("melhor_para") else None), "por_lado": c["per_side"],
								# 2026-12-01 tarde (D): a 2.ª rotação da mesma peça; com 1 vizinha e perto da 1.ª o cartão mostra as duas
								"theta_alt": c.get("theta_alt"), "margem_rot": c.get("margem_rot"), "rot_ambigua": bool(c.get("rot_ambigua"))}
							   for c in h["candidates"]],
				"cadeia_sem_fecho": h.get("cadeia_sem_fecho"),
				# 2026-12-02 «fim da zona»: the measured precision of the hole's band (orders those cards); absent otherwise
				**({"fim_prec": h["fim_prec"]} if h.get("fim_prec") is not None else {}),
				# 2026-12-03 (A, C, D): only when the switch made them (absent otherwise: the rows of before, byte for byte)
				**({"lugar_em_pausa": h["lugar_em_pausa"]} if h.get("lugar_em_pausa") else {}),
				**({"recusa_expirada": h["recusa_expirada"]} if h.get("recusa_expirada") else {}),
				**({"resgate": h["resgate"]} if h.get("resgate") else {})}

	def _holes_payload(self, r: dict, key, secs: float) -> dict:
		from src.encaixe import fit as F
		if "error" in r:
			return {"versao": key[0], "a_calcular": False, "erro": r["error"], "buracos": [],
					"resumo": {"erro": r["error"], "n_buracos": r.get("n_holes", 0), "sigma": r.get("sigma")}}
		holes = [self._hole_row(h) for h in r["holes"]]
		cnt = collections.Counter(h["confianca"] for h in holes)
		resumo = {"n_buracos": r["n_holes"], "n_soltas": r["n_pool"], "sigma": r["sigma"], "n_sigma": r.get("n_sigma"),
				  "por_confianca": {k: cnt.get(k, 0) for k in F.CONFIDENCES},
				  "alta_m2": sum(1 for h in holes if h["confianca"] == "alta" and h["m"] >= 2),
				  "uma_vizinha": sum(1 for h in holes if h.get("sugestao") == F.REGRA_UMA_VIZINHA),
				  "testar": {x: sum(1 for h in holes if h.get("sugestao") == x) for x in F.TESTAR_RULES
							 if (x != F.REGRA_FIM or (r.get("calib") or {}).get("fim_zonas"))
							 and (x != F.REGRA_RESGATE or (r.get("calib") or {}).get("resgate_cordas"))},
				  **({"lugares_em_pausa": sum(1 for h in holes if h.get("lugar_em_pausa"))}
					 if (r.get("calib") or {}).get("pausa_por_lugar") else {}),
				  "ausente_provavel": sum(1 for h in holes if h.get("ausente_provavel")),
				  "calibrado": bool(r["calib"].get("calibrated")), "versao_fit": F.FIT_VERSION, "segundos": round(secs, 1)}
		return {"versao": key[0], "a_calcular": False, "buracos": holes, "resumo": resumo, "calib": r["calib"]}

	def hole_json(self, l: int, c: int) -> dict:
		"""``GET /api/holes/{l}/{c}``: the ranking of one hole plus the drawing (contours in board units, as
		:meth:`pose_json`). While the full list is still being computed the cell is ranked alone (``parcial``: no
		joint assignment yet). ``{'buraco': False}`` when the cell is not a hole."""
		from src.encaixe import fit as F
		if not self.pr.profile.in_grid(l, c):
			raise FileNotFoundError(f"célula ({l},{c}) fora da grelha")
		hj = self.holes_json(wait=False)
		h = next((x for x in hj.get("buracos", []) if x["cell"] == [l, c]), None)
		parcial = False
		if h is None:
			if not hj.get("a_calcular"):
				return {"cell": [l, c], "buraco": False, "a_calcular": False}
			cache = self._fit_cache()
			r = self.read(lambda: F.rank_all(self.pr, calib=cache.calib, cache=cache, cells=[(l, c)], joint=False,
											 image="pronta"))
			if "error" in r:
				if not r.get("n_holes"):
					return {"cell": [l, c], "buraco": False, "a_calcular": True, "erro": r["error"]}
				return {"cell": [l, c], "buraco": False, "erro": r["error"]}
			if not r["holes"]:
				return {"cell": [l, c], "buraco": False, "a_calcular": True}
			h = self._hole_row(r["holes"][0])
			parcial = True
		return dict(h, buraco=True, parcial=parcial, desenho=self._hole_drawing(h))

	def _hole_drawing(self, h: dict) -> dict:
		"""Contours for the hole layer / cards: the mounted neighbours as in :meth:`pose_json` and each candidate about
		its body centre, placed on the hole cell with the pose ``theta_deg`` of the ranking."""
		from src.imagem.locate import body_center_mm
		pr = self.pr
		l, c = h["cell"]
		viz = {}
		for d, q in self._neighbours_placed((l, c)).items():
			if q is None:
				viz[d] = None
				continue
			eq = self._effective_entry(q)
			if "error" in eq:
				viz[d] = None
				continue
			cq = pr.piece(q).celula
			viz[d] = {"piece": q, "cell": list(cq), "contorno": self._pose_contour(q, eq["pivot_mm"]), "svg": self._svg_of(cq, eq)}
		cands = []
		for cd in h["candidatas"]:
			sh = pr.shape(cd["piece"])
			if sh is None or cd.get("theta_deg") is None:
				cands.append(None)
				continue
			piv = body_center_mm(sh)
			e = {"theta_deg": float(cd["theta_deg"]), "dx_mm": 0.0, "dy_mm": 0.0}
			cands.append({"piece": cd["piece"], "contorno": self._pose_contour(cd["piece"], piv), "svg": self._svg_of((l, c), e),
						  "img": f"/api/pieces/{cd['piece']}.png?pose=scan&size=600"})
		w, hh = float(pr.profile.cell_mm["w"]), float(pr.profile.cell_mm["h"])
		return {"hr": hh / w, "vizinhas": viz, "candidatas": cands}

	def hole_action(self, l: int, c: int, body: dict, *, confirm_it: bool) -> dict:
		"""``POST /api/holes/{l}/{c}/confirmar`` | ``rejeitar``: the user placed (or refused) a candidate of the hole
		ranking; the event carries rank, custo, margem, confianca, m and ``fit_version`` (ground truth of
		``python -m src.encaixe.fit --relatorio``). One write path with the CLI: :func:`src.projeto.confirm.confirm`. When the
		speculative state of this same request on this same log version is ready (:meth:`especular`), its hole ranking
		is published instead of recomputed (2026-12-01, ponto A)."""
		from src.encaixe import fit as F
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			pr = self.pr
			spec = self._spec_match(self._spec_key(f"/api/holes/{l}/{c}/{'confirmar' if confirm_it else 'rejeitar'}", body))
			before = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			t0 = time.time()
			off = self._log_size()
			r, meta = self._hole_apply(pr, self.hole_json(l, c) if pr.profile.in_grid(l, c) else None, l, c, body, confirm_it)
			if "error" in r:
				self._known_stat = self._log_stat()
				return {"error": r["error"]}
			pid = body.get("piece")
			regra = "alta" if meta.get("confianca") == "alta" else meta.get("regra")
			if regra in F.SUGGESTION_RULES and meta.get("rank") == 1:
				self._alta = None
				cnt = self._alta_counter(regra)
				activity.get("buracos").info(f"decisão {regra} {'confirmada' if confirm_it else 'REJEITADA'}: {pid} → ({l},{c}); contador "
											 f"{cnt['acertos']}/{cnt['falhas']}/{cnt['total']}, janela {cnt['janela']['falhas']} falhas em {cnt['janela']['n']}"
											 + (f"; SUGESTÕES {regra.upper()} EM PAUSA" if cnt["em_pausa"] else ""))
			now = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			placed = [p.id for p in pr.pieces.values() if p.estado == "colocada"
					  and before[(p.celula[0] - 1) * pr.profile.cols + p.celula[1] - 1]
					  != now[(p.celula[0] - 1) * pr.profile.cols + p.celula[1] - 1]]
			extra = self._after_write(before, placed, spec=spec)
			if not confirm_it:
				self.emit("board_changed", {"versao": self.version(), "celulas": [[l, c]]})
			return {"ok": True, "mensagens": r.get("messages", []), "invariantes": r.get("invariants", []),
					"segundos": round(time.time() - t0, 2), "meta": meta, "escritos": self._written_since(off), **extra}
		finally:
			self.wlock.release()

	def _hole_apply(self, pr, h: Optional[dict], l: int, c: int, body: dict, confirm_it: bool) -> tuple:
		"""The write of :meth:`hole_action` on project ``pr`` (the live one under the write lock, or a speculative copy,
		:class:`src.encaixe.especular.SpecProject`): checks, the event meta from the hole row ``h`` (:meth:`hole_json`) and
		:func:`src.projeto.confirm.confirm`. Returns ``(confirm result | {'error'}, meta)``."""
		from src.encaixe import fit as F
		from src.encaixe import grupos as GR
		from src.projeto.confirm import confirm
		pid = body.get("piece") if isinstance(body, dict) else None
		gemea = bool(body.get("gemea")) if isinstance(body, dict) else False
		if not pid or pid not in pr.pieces:
			return {"error": f"peça desconhecida {pid}"}, {}
		if not pr.profile.in_grid(l, c):
			return {"error": f"célula ({l},{c}) fora da grelha"}, {}
		if GR.loose_member(pr, pid):
			return {"error": "Esta peça está num grupo que montaste: usa o cartão do grupo no Montar (o grupo vai inteiro)."}, {}
		if h is None or "error" in h:
			return {"error": (h or {}).get("error", "sem ranking")}, {}
		if not h.get("buraco"):
			return {"error": f"a célula ({l},{c}) não é um buraco (ocupada ou sem vizinha montada com forma e pose)"}, {}
		cd = next((x for x in h["candidatas"] if x["piece"] == pid), None)
		meta = {"m": h["m"], "confianca": h["confianca"], "fit_version": F.FIT_VERSION, "margem": h.get("margem"),
				"rank": (cd["rank"] if cd else None), "custo": (cd["J"] if cd else None),
				"theta_deg": (cd["theta_deg"] if cd else None), "regra": h.get("sugestao")}
		nota = str(body.get("nota") or "").strip()
		if nota:
			meta["nota"] = nota[:200]
		if body.get("orientacao") == "alternativa" and cd is not None and cd.get("theta_alt") is not None:
			# 2026-12-01 tarde (D): cartão de rotação ambígua, o Tiago escolheu a 2.ª orientação
			meta["theta_deg"] = cd["theta_alt"]
			meta["orientacao"] = "alternativa"
		elif cd is not None and cd.get("rot_ambigua"):
			meta["orientacao"] = "primeira"
		if cd is None:
			meta["nota"] = (meta.get("nota", "") + " fora do top-3 mostrado").strip()
		if not confirm_it:
			# 2026-12-03 (C): the 3 first candidates at this rejection; the place pause ends when one is placed elsewhere
			meta["top3"] = [x["piece"] for x in (h.get("candidatas") or [])[:3]]
		if h.get("recusa_expirada") == pid:
			meta["recusa_expirada"] = True     # 2026-12-03 (D): the card of an expired rejection (a 2nd «Não encaixa»: never again)
		r = confirm(pr, pid, hole=((l, c), meta) if confirm_it else None, hole_reject=None if confirm_it else ((l, c), meta),
					gemea=gemea, use_image=self.use_image)
		return r, meta

	# ------------------------------------------------------------ board raster
	def _compose(self, ppc: float, region=None, contorno: bool = True):
		"""``contorno`` False: without the outline of the pieces (the GUI's switch, :mod:`src.desenho.contorno`)."""
		from src.desenho import render
		ctx = getattr(self._patch_tl, "ctx", None)
		if ctx is not None and region is not None and ctx["key"] == (float(ppc), tuple(region), bool(contorno)):
			self._patch_tl.ctx = None                      # one use: the detail composition of :meth:`_region_jpg`
			return self._compose_region(ppc, tuple(region), ctx)

		def go():
			pr = self.pr
			return render.compose_board(pr, ppc, region=region, layers=("art", "pieces"), placements=self.placements(),
										ready=lambda pid: self.ready.get(pr, pid), outline=None if contorno else False)
		return self.read(go)

	def _compose_both(self, ppc: float, region=None) -> tuple:
		"""``(img, plain)``: the full-board raster (or a patch of it) with and without the outline, from one drawing."""
		from src.desenho import render

		def go():
			pr = self.pr
			return render.compose_board(pr, ppc, region=region, layers=("art", "pieces"), placements=self.placements(),
										ready=lambda pid: self.ready.get(pr, pid), both=True)
		return self.read(go)

	def _compose_region(self, ppc: float, region: tuple, ctx: dict) -> np.ndarray:
		"""A detail region from the :class:`PatchCache` entry of the same ``(ppc, region)`` (2026-11-15, DETALHE.md
		§13.4): the parts of the request (``ctx['parts']``, :meth:`_region_parts`) against the stored ones give the
		pieces that changed (new, gone, another cell / pose / ready piece); none -> the stored image; up to
		``PATCH_MAX_PECAS`` -> :func:`src.desenho.render.compose_patch` (only the dirty zone redrawn; whole region if the zone is
		above ``PATCH_MAX_FRAC``); else, or without an entry, or with another art -> the whole composition. The new
		entry goes in ``ctx['entry']``: :meth:`_region_jpg` stores it only when no write crossed (seqlock)."""
		from src.desenho import render
		key, parts = ctx["key"], ctx["parts"]
		old = self.patches.get(key)
		changed, why = None, None
		if old is None:
			why = "sem_base"
		elif old["parts"][0] != parts[0]:
			why = "arte"
		else:
			a = {p[0]: p for p in old["parts"][1:]}
			b = {p[0]: p for p in parts[1:]}
			changed = {pid for pid in set(a) | set(b) if a.get(pid) != b.get(pid)}
			if len(changed) > PATCH_MAX_PECAS:
				why, changed = "muitas_pecas", None
		if changed is not None and not changed:
			ctx["entry"], ctx["modo"] = dict(old, parts=parts), "igual"
			self._count_patch("iguais")
			return np.array(old["img"], copy=True)

		def go():
			pr = self.pr
			kw = dict(placements=self.placements(), ready=lambda pid: self.ready.get(pr, pid),
					  outline=None if key[2] else False)
			if changed is None:
				base = old["art"] if old is not None and why != "arte" else None
				r = render.compose_board(pr, ppc, region=region, layers=("art", "pieces"), base_art=base, return_parts=True, **kw)
				return dict(r, modo="inteira")
			return render.compose_patch(pr, ppc, region, base_art=old["art"], old_img=old["img"], old_boxes=old["boxes"],
										changed=changed, max_frac=PATCH_MAX_FRAC, **kw)
		r = self.read(go)
		if r["modo"] == "inteira" and why is None:
			why = "zona_grande"
		ctx["entry"] = {"parts": parts, "art": r["art"], "img": r["img"], "boxes": r["boxes"]}
		ctx["modo"] = r["modo"]
		self._count_patch("remendos" if r["modo"] == "remendo" else "inteiras", why)
		return r["img"]

	def _count_patch(self, what: str, why: Optional[str] = None) -> None:
		with self.patch_lock:
			self.patch_stats[what] += 1
			if why:
				self.patch_stats["motivos"][why] = self.patch_stats["motivos"].get(why, 0) + 1

	def _disk_cache(self, ppc: int) -> tuple:
		d = self.pr.p("render", "gui")
		return os.path.join(d, f"board_{ppc}.jpg"), os.path.join(d, f"board_{ppc}.json")

	def _disk_plain(self, ppc: int) -> str:
		"""The full board without the outline of the pieces (the GUI's switch), next to :meth:`_disk_cache`."""
		return os.path.join(self.pr.p("render", "gui"), f"board_{ppc}_sem_contorno.jpg")

	def _raster_snapshot(self) -> list:
		"""Snapshot of what the full-board raster depends on: the log (:func:`board_snapshot`) plus the placement entries
		(:func:`placement_digest`), so the cache re-composes a cell whose entry appeared or moved without a log event."""
		return self.read(lambda: board_snapshot(self.pr.board, self.pr.pieces, OV.latest_arestas(self.pr),
												placements=self.placements()))

	def _board_from_disk(self, draw) -> Optional[dict]:
		"""The full board of ``render/gui`` (``{ver, img, plain, snap, desenho}``), or None: no files, drawn with another
		rule than ``draw``. What changed since (the log, the poses of ``render/placements.json``) is in the snapshot
		(:meth:`_raster_snapshot`), and whoever makes a crop again deletes these files (``render._drop_stale_caches``)."""
		jp, mp = self._disk_cache(BOARD_PPC)
		if not os.path.exists(jp) or not os.path.exists(mp):
			return None
		try:
			with open(mp, encoding="utf-8") as f:
				meta = json.load(f)
			if meta.get("snap") is None or meta.get("desenho", [draw[0] if draw else None, False]) != draw:
				return None
			img = cv2.imdecode(np.fromfile(jp, np.uint8), cv2.IMREAD_COLOR)
			pp = self._disk_plain(BOARD_PPC)
			plain = cv2.imdecode(np.fromfile(pp, np.uint8), cv2.IMREAD_COLOR) if os.path.exists(pp) else None
		except (OSError, ValueError):
			return None
		if img is None or plain is None or plain.shape != img.shape:
			return None
		return {"ver": meta.get("ver"), "img": img, "plain": plain, "snap": [tuple(x) for x in meta["snap"]], "jpg": None,
				"desenho": draw}

	def _base(self) -> dict:
		"""The full-board raster at ``BOARD_PPC`` for the current log (composed / patched / from disk)."""
		ver = self.version()
		snap = self._raster_snapshot()
		b = self._board
		from src.desenho import render as _render
		draw = _json_rule(_render.draw_params(self.pr))
		if b is not None and b.get("desenho") != draw:
			b = None                                   # another drawing rule (src.desenho.face switch): compose anew
		if b is not None and b["ver"] == ver:
			return b
		jp, mp = self._disk_cache(BOARD_PPC)
		from_disk, again = False, set()
		if b is None:
			b = self._board_from_disk(draw)
			if b is None and self._board_carry is not None:
				b, again = self._board_carry
			from_disk = b is not None
		rows, cols = self.pr.profile.rows, self.pr.profile.cols
		t0 = time.time()
		how = "completo"
		ver0 = None if b is None else b.get("ver")
		ch = []
		if b is not None:
			ch = changed_cells(b["snap"], snap, cols)
			ch = sorted(set(ch) | {tuple(p.celula) for p in map(self.pr.pieces.get, again) if p is not None and p.celula})
			if not ch:
				how = "sem mudanças"
			elif len(ch) <= PATCH_MAX_CELLS:
				img, plain = b["img"], b["plain"]
				w, h = float(self.pr.profile.cell_mm["w"]), float(self.pr.profile.cell_mm["h"])
				ppm = BOARD_PPC / w
				for (l0, c0, l1, c1) in patch_regions(ch, rows, cols):
					sub, sub_p = self._compose_both(BOARD_PPC, (l0, c0, l1, c1))
					x0, y0 = int(round((c0 - 1) * w * ppm)), int(round((l0 - 1) * h * ppm))
					hh, ww = min(sub.shape[0], img.shape[0] - y0), min(sub.shape[1], img.shape[1] - x0)
					img[y0:y0 + hh, x0:x0 + ww] = sub[:hh, :ww]
					plain[y0:y0 + hh, x0:x0 + ww] = sub_p[:hh, :ww]
				how = f"{len(ch)} células recompostas"
			else:
				b = None
		if b is None:
			im, pl_ = self._compose_both(BOARD_PPC)
			b = {"img": im, "plain": pl_}
		b.update(ver=ver, snap=snap, jpg=_jpeg(b["img"]), jpg_plain=_jpeg(b["plain"]), desenho=draw)
		self._board = b
		self._board_carry = None
		self._small = {}
		try:
			os.makedirs(os.path.dirname(jp), exist_ok=True)
			with open(jp, "wb") as f:
				f.write(b["jpg"])
			with open(self._disk_plain(BOARD_PPC), "wb") as f:
				f.write(b["jpg_plain"])
			with open(mp, "w", encoding="utf-8") as f:
				json.dump({"ver": ver, "ppc": BOARD_PPC, "snap": snap, "desenho": draw}, f)
		except OSError as e:
			self.log(f"[servidor] cache do tabuleiro não gravada: {e}")
		trig, self._trigger = self._trigger, "pedido"
		if how != "sem mudanças":
			cells = (" " + ", ".join(f"({l},{c})" for l, c in ch)) if 0 < len(ch) <= 5 else ""
			activity.get("cache").info(f"tabuleiro {how}{cells} em {time.time() - t0:.1f} s (versão do log {ver0} → {ver}, gatilho: {trig}"
									   + (", a partir da cache do disco render/gui" if from_disk else "") + ")")
		return b

	def board_jpg(self, ppc: float = BOARD_PPC, region: Optional[tuple] = None, *, client: Optional[str] = None,
				  seq: Optional[int] = None, contorno: bool = True) -> bytes:
		"""JPEG of the board (``region`` = (l0, c0, l1, c1) inclusive) at ``ppc`` px per cell.

		The full board (``region=None``) is composed / patched under ``rlock``. A region is composed OUTSIDE any
		lock (:meth:`_region_jpg`): ``region_lock`` only guards the LRU and the table of compositions in flight, so a
		cached region (or a zoom) never waits for another composition, and two equal requests share one."""
		ppc = float(ppc)
		prof = self.pr.profile
		if region is None:
			with self.rlock:
				if ppc > MAX_FULL_PPC:
					raise ValueError(f"tabuleiro inteiro só até ppc {MAX_FULL_PPC}; usa region=")
				b = self._base()
				if abs(ppc - BOARD_PPC) < 1e-6:
					return b["jpg"] if contorno else b["jpg_plain"]
				key = (round(ppc, 2), bool(contorno))
				c = self._small.get(key)
				if c is not None and c[0] == b["ver"]:
					return c[1]
				w, h = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
				W = int(round(prof.cols * ppc))
				H = int(round(prof.rows * h / w * ppc))
				interp = cv2.INTER_AREA if ppc < BOARD_PPC else cv2.INTER_CUBIC
				data = _jpeg(cv2.resize(b["img"] if contorno else b["plain"], (W, H), interpolation=interp))
				self._small[key] = (b["ver"], data)
				return data
		n_cells = (region[2] - region[0] + 1) * (region[3] - region[1] + 1)
		ppc = min(ppc, MAX_REGION_PPC)
		if n_cells * ppc * ppc > MAX_REGION_PX:
			raise ValueError(f"região grande demais para ppc {ppc:.0f} ({n_cells} células)")
		return self._region_jpg(ppc, region, client=client, seq=seq, contorno=contorno)

	def _region_cached(self, key, ver):
		"""Cached JPEG of ``key`` at log version ``ver`` (moved to the LRU end), else None. Caller holds ``region_lock``."""
		c = self._regions.get(key)
		if c is not None and c[0] == ver:
			self._regions.move_to_end(key)
			return c[1]
		return None

	def _region_store(self, key, ver, data) -> None:
		"""Insert into the region LRU. Caller holds ``region_lock``."""
		self._regions[key] = (ver, data)
		self._regions.move_to_end(key)
		while len(self._regions) > REGION_LRU:
			self._regions.popitem(last=False)

	def _region_sig(self, region: tuple) -> str:
		"""sha1 of :meth:`_region_parts` (the content key of a detail region)."""
		return hashlib.sha1(repr(self._region_parts(region)).encode("utf-8")).hexdigest()

	def _region_parts(self, region: tuple) -> list:
		"""What a detail region of :meth:`_compose` is made of (2026-11-15, decision of Tiago; DETALHE.md §13),
		so a write that does not touch the region keeps its cached JPEG (the key was :meth:`render_version`: any write
		dropped every region). The pieces :func:`src.desenho.render.compose_board` draws there are those with a cell in the
		region ± 1 (its bleed / overhang margin); for each, in its order: id, cell, the pose it is drawn with (the
		:meth:`placements` entry when it is valid for the piece, else the on-the-fly registration, keyed by
		:func:`src.desenho.render._entry_key`) and :meth:`ReadyCache.key` (crop, painted edge, scan mm/px, background, display
		constants, sha1 of ``puzzle.json`` = grid, art registration, calibration); plus the art file (the first part).
		Reads the live model, like the composition: :meth:`_region_jpg` stores only what no write crossed (seqlock).
		The parts per piece also give the pieces that changed for the patch (:meth:`_compose_region`)."""
		from src.desenho import render
		pr = self.pr
		l0, c0, l1, c1 = region
		pl = self.placements()
		cells = {}
		for pid, p in list(pr.pieces.items()):
			cel = p.celula
			if p.estado == "colocada" and cel is not None and l0 - 1 <= cel[0] <= l1 + 1 and c0 - 1 <= cel[1] <= c1 + 1:
				cells[pid] = tuple(cel)
		parts = [self._art_file_sig()]
		# 2026-12-10 (src.desenho.sombra): each piece is drawn moved against its neighbours; the move is part of its pose
		from src.desenho import sombra as SOMBRA
		offs = SOMBRA.offsets(pr, pl, lambda pid: self.ready.get(pr, pid)) if (cells and SOMBRA.enabled(pr)) else {}
		for pid in sorted(cells, key=lambda q: cells[q]):
			e = pl.get(pid)
			if e is not None and render._manual_entry_ok(pr, pid, e):
				pose = ("registo", tuple(e.get("cell") or ()), e.get("theta_deg"), tuple(e.get("pivot_mm") or ()),
						e.get("dx_mm"), e.get("dy_mm"))
			else:
				pose = ("na_hora", render._entry_key(pr, pid))
			if offs:
				pose = pose + (("encosto",) + tuple(round(v, 4) for v in offs.get(pid, (0.0, 0.0))),)
			parts.append((pid, cells[pid], pose, ReadyCache.key(pr, pid)))
		return parts

	def _art_file_sig(self) -> tuple:
		f = (self.pr.profile.art or {}).get("file")
		if not f:
			return ()
		try:
			st = os.stat(os.path.join(REPO, f))
			return (f, st.st_size, st.st_mtime_ns)
		except OSError:
			return (f,)

	def _region_jpg(self, ppc: float, region: tuple, *, client: Optional[str] = None, seq: Optional[int] = None,
					contorno: bool = True) -> bytes:
		"""One region JPEG: LRU hit, or join an equal composition in flight, or compose it (outside every lock).

		``client``/``seq`` (the detail raster of a browser tab, :func:`loadDetail`): compositions of one client run one
		at a time, and a request whose ``seq`` is older than the newest seen for that client is dropped
		(:class:`Superseded`, HTTP 409) before it starts composing, so a burst of jumps leaves one composition."""
		self._last_region = tuple(region)    # E: the warm-up of the pieces starts around the last region asked for
		s0 = self.wlock.seq
		parts = self._region_parts(region)
		ver = hashlib.sha1(repr(parts).encode("utf-8")).hexdigest()   # the content of the region (DETALHE.md §13)
		key = (round(ppc, 1), region) if contorno else (round(ppc, 1), region, "sem_contorno")
		jk = (key, ver)
		with self.region_lock:
			data = self._region_cached(key, ver)
			if data is not None:
				self.patches.touch((float(ppc), tuple(region), bool(contorno)))
				return data
			if client is not None and seq is not None:
				self._detail_seq[client] = max(int(seq), self._detail_seq.get(client, -1))
				clock = self._detail_locks.setdefault(client, threading.Lock())
			else:
				clock = None
			job = self._region_jobs.get(jk)
			owner = job is None
			if owner:
				job = {"ev": threading.Event(), "data": None, "err": None}
				self._region_jobs[jk] = job
		if not owner:
			job["ev"].wait()
			if isinstance(job["err"], Superseded):      # the owner's client moved on, not ours: try again
				return self._region_jpg(ppc, region, client=client, seq=seq, contorno=contorno)
			if job["err"] is not None:
				raise job["err"]
			return job["data"]
		try:
			if clock is not None:
				clock.acquire()
			try:
				if clock is not None:
					with self.region_lock:
						if int(seq) < self._detail_seq.get(client, -1):
							raise Superseded(f"pedido de detalhe {seq} ultrapassado")
						data = self._region_cached(key, ver)      # composed meanwhile by another client
				else:
					data = None
				if data is None:
					ctx = {"key": (float(ppc), tuple(region), bool(contorno)), "parts": parts, "entry": None, "modo": None}   # exact ppc: same frame
					self._patch_tl.ctx = ctx
					try:
						with self.foreground():
							data = _jpeg(self._compose(ppc, region) if contorno else self._compose(ppc, region, contorno=False))
					finally:
						self._patch_tl.ctx = None
					# kept under its content key only when no write started or ended from the signature to the end of
					# the composition (seqlock, no waiting): else the image may hold another content than ``ver`` says,
					# and a later request with that content (an «Encaixa» undone) would get it. Served either way. The
					# same rule for the arrays of the patch (a patch over a torn base would carry the tear on).
					if s0 % 2 == 0 and self.wlock.seq == s0:
						with self.region_lock:
							self._region_store(key, ver, data)
						if ctx["entry"] is not None:
							self.patches.put(ctx["key"], ctx["entry"])
			finally:
				if clock is not None:
					clock.release()
			job["data"] = data
			return data
		except BaseException as e:
			job["err"] = e
			raise
		finally:
			with self.region_lock:
				self._region_jobs.pop(jk, None)
			job["ev"].set()

	def zoom_jpg(self, l: int, c: int, side: str = "both", dpi: float = 300) -> bytes:
		"""3 x 3 cells around ``(l, c)`` at ``dpi``: the render, the art, or both side by side."""
		from src.desenho import render
		prof = self.pr.profile
		reg = (max(1, l - 1), max(1, c - 1), min(prof.rows, l + 1), min(prof.cols, c + 1))
		dpi = float(min(max(dpi, 50), 300))
		key = ("zoom", side, round(dpi), reg)
		ver = self.render_version()
		with self.region_lock:
			cc = self._region_cached(key, ver)
			if cc is not None:
				return cc
		ppc = float(prof.cell_mm["w"]) / (25.4 / dpi)
		if side == "render":
			img = self._compose(ppc, reg)
		elif side == "art":
			img = self.read(lambda: render.compose_board(self.pr, ppc, region=reg, layers=("art",), art_alpha=1.0))
		else:
			img = self.read(lambda: render.compose_zone_vs_art(self.pr, reg, dpi, placements=self.placements()))
		data = _jpeg(img, 88)
		with self.region_lock:
			self._region_store(key, ver, data)
		return data

	# ------------------------------------------------------------ ghosts
	def ghosts(self) -> list:
		"""Ghost of every pending twin: ``{cell (target), piece (placed), from (its cell), path}``.

		``path`` = :func:`src.encaixe.query.ghost_contour` (cell units about the target cell centre, x by
		the cell width, y by the cell height), using the profile's twin rotation."""
		from src.encaixe.query import _Ctx, _pose, ghost_contour
		ver = self.version()
		if self._ghosts is not None and self._ghosts[0] == ver:
			return self._ghosts[1]

		from src.desenho import render
		memo = getattr(self, "_ghost_memo", None)
		if memo is None:
			memo = self._ghost_memo = {}

		def run():
			ctx = _Ctx(self.pr, use_image=False)
			ctx.placements = self.placements()
			out = []
			seen = set()
			rot = self.pr.profile.twin_rotation_deg()
			for q, tw in self.pr.pending_twins():
				pose = _pose(ctx, q.id)
				if not pose:
					continue
				# 2026-12-16: the contour of a twin whose pose and cut did not change is the one of the last version
				# (the reload after each write computed every ghost again: 1–2 s, up to 10 s with the GUI busy)
				k = (q.id, tuple(tw), round(float(pose["theta_deg"]), 6), tuple(round(float(v), 6) for v in pose["pivot_mm"]),
					 round(float(pose.get("dx_mm") or 0.0), 6), round(float(pose.get("dy_mm") or 0.0), 6), rot,
					 render.piece_asset_sig(self.pr, q.id), self.pr._shape_gen.get(q.id, 0), id(self.pr))
				seen.add(k)
				g = memo.get(k)
				if g is None:
					g = memo[k] = ghost_contour(self.pr.shape(q.id), pose, self.pr.profile)
				if g:
					out.append({"cell": list(tw), "piece": q.id, "from": list(q.celula), "path": g})
			for k in [k for k in memo if k not in seen]:
				del memo[k]
			return out

		out = self.read(run)
		self._ghosts = (ver, out)
		return out

	def ghost_for(self, cell) -> Optional[dict]:
		for g in self.ghosts():
			if tuple(g["cell"]) == tuple(cell):
				return g
		return None

	# ------------------------------------------------------------ images of pieces / sheets / sections
	THUMBS_DIR = ("render", "gui", "miniaturas")

	def _thumb_path(self, key: tuple) -> Optional[str]:
		"""``render/gui/miniaturas/<pid>_<sha1 of the key>.png`` (see :meth:`piece_png`); an old file of the same piece
		under another key is simply not read again (a re-cut gives a new key)."""
		try:
			h = hashlib.sha1(repr(key).encode("utf-8")).hexdigest()[:20]
		except Exception:  # noqa: BLE001 - an odd key: no disk cache
			return None
		return self.pr.p(*self.THUMBS_DIR, f"{key[0]}_{h}.png")

	def piece_png(self, pid: str, pose: str = "board", size: int = 220, theta: Optional[float] = None,
				  desenho: bool = False, *, cell=None, outline: bool = True, background: bool = False) -> tuple:
		"""PNG (RGBA) of the cleaned crop: ``pose='board'`` turned as it sits / will sit on the board
		(placed: its registration; proposed: ``theta_deg`` of the list), else as scanned. The canvas
		spans ``SPAN_CELLS`` cell widths with the body centre in the middle. Returns
		``(bytes, pose_used, why, theta_deg | None)``. ``desenho`` (the pose editor, 2026-12-03): with the face drawing
		rule on (:mod:`src.desenho.face`), the piece as the board draws it: its face, centred on body centre + ``s``."""
		from src.encaixe.query import _body_center, _piece_image
		from src.desenho import face as FACE
		desenho = bool(desenho) and FACE.enabled(self.pr)
		size = int(min(max(size, 32), PIECE_PX_MAX))
		why = "scan"
		if theta is not None:
			theta, why = float(theta), "pedido"            # «Pôr uma peça à mão»: the rotation the user chose (F2)
		elif pose == "board" and cell is None:
			theta, why = self.read(lambda: self.board_pose(pid))
		if cell is not None:
			# 2026-12-16: a proposal's card (cell + theta of the card): the piece registered in that cell as the board
			# will draw it (:func:`src.desenho.render.card_rgba`); before, a hole card was drawn at the pose of the «Vai buscar»
			# list or of the log, which a hole proposal does not have (P1642 at 0° on the card, −90° on the board)
			if not self.pr.profile.in_grid(*cell) or theta is None or not math.isfinite(theta):
				raise ValueError("célula ou rotação da proposta inválida")
			key = (pid, "cartao", tuple(cell), float(theta), size, bool(outline), ReadyCache.key(self.pr, pid))
		else:
			key = (pid, round(theta, 2) if theta is not None else None, size, self.render_version() if pose == "board" else 0,
				   ReadyCache.key(self.pr, pid))      # 2026-12-16: the drawing of the board (a corrected cut gets a new image)
		if desenho:
			key = key + ("face", FACE.FACE_VERSION)
		c = self._pieces.get(key)
		if c is not None:
			self._pieces.move_to_end(key)
			return c
		# 2026-12-16: a piece as scanned (the thumbnails of «Peças» and of the bags) is kept on disk too: since the
		# thumbnails draw the final piece (cut learned, vector drawing) a cold one costs 1–4 s, and «Peças» asks for
		# hundreds at its first scroll after every start. Same key as the memory cache, so the same image.
		disk = self._thumb_path(key) if cell is None and not desenho and theta is None and pose != "board" else None
		if disk is not None:
			try:
				with open(disk, "rb") as f:
					out = (f.read(), "scan", why, None)
				if background:
					return out
				self._pieces[key] = out
				while len(self._pieces) > PIECE_LRU:
					self._pieces.popitem(last=False)
				return out
			except OSError:
				pass
		ppm = size / (SPAN_CELLS * float(self.pr.profile.cell_mm["w"]))
		if cell is not None:
			from src.desenho import render
			pr = self.pr
			bgra = self.read(lambda: render.card_rgba(pr, pid, tuple(cell), float(theta), size, ppm,
													 lambda q: self.ready.get(pr, q), outline))
			im = None if bgra is None else (bgra[..., :3].astype(float), bgra[..., 3:4].astype(float) / 255.0)
		elif desenho:
			im = self.read(lambda: self._piece_image_face(pid, theta or 0.0, size, ppm))
		elif not FACE.enabled(self.pr):
			# 2026-12-16 (o Tiago: «ver a peça final nesse ecrã»): the piece as the board draws it (the same cut, shadow
			# out, vector drawing, outline), from the same ready cache as the board
			from src.desenho import render
			pr = self.pr
			if background:          # the thumbnails warmed in the background never push the board's pieces out of memory
				rdy = lambda q: self.ready.get(pr, q) if self.ready.has(pr, q) else render.piece_ready(pr, q)  # noqa: E731
			else:
				rdy = lambda q: self.ready.get(pr, q)  # noqa: E731
			out = self.read(lambda: render.piece_rgba_final(pr, pid, theta_deg=theta or 0.0, size=size, px_per_mm=ppm,
															ready=rdy))
			im = None if out is None else (out[..., 2::-1].astype(float), out[..., 3:4].astype(float) / 255.0)
		else:
			im = self.read(lambda: _piece_image(self.pr, pid, theta or 0.0, _body_center(self.pr.shape(pid)), size, ppm))
		if im is None:
			raise FileNotFoundError(f"{pid}: recorte em falta")
		bgr, al = im
		rgba = np.dstack([np.clip(bgr + 0.5, 0, 255).astype(np.uint8), np.clip(al[..., 0] * 255 + 0.5, 0, 255).astype(np.uint8)])
		ok, buf = cv2.imencode(".png", rgba)
		out = (buf.tobytes(), "board" if theta is not None else "scan", why, theta)    # ``why`` «pedido» = theta given
		if disk is not None:
			try:
				from src.projeto.state import write_atomic
				os.makedirs(os.path.dirname(disk), exist_ok=True)
				data = out[0]

				def w(tmp):
					with open(tmp, "wb") as f:
						f.write(data)
				write_atomic(disk, w)
			except OSError as e:  # a full disk or a locked file never fails the image
				self.log(f"[servidor] miniatura não guardada em disco: {e}")
		if background:
			return out
		self._pieces[key] = out
		while len(self._pieces) > PIECE_LRU:
			self._pieces.popitem(last=False)
		return out

	def _piece_image_face(self, pid: str, theta: float, size: int, ppm: float):
		""":func:`src.encaixe.query._piece_image` drawn as the board with the face rule: the face, turned about body centre + s."""
		from src.desenho import face as FACE
		from src.desenho import render
		from src.encaixe.query import _body_center
		bc = _body_center(self.pr.shape(pid))
		e = FACE.piece_face(self.pr, pid)
		piv = None if bc is None else np.asarray(bc, float) + (np.zeros(2) if e is None else np.asarray(e["s"], float))
		out = render.piece_rgba_for_display(self.pr, pid, theta_deg=float(theta), pivot_mm=piv, size=int(size),
											px_per_mm=float(ppm), face=True)
		if out is None:
			return None
		return out[..., 2::-1].astype(float), out[..., 3:4].astype(float) / 255.0

	def sheet_jpg(self, scan_id: str, highlight: Optional[str] = None, max_px: int = SHEET_MAX_PX) -> bytes:
		"""Numbered scan sheet (:func:`src.leitura.ingest.sheet_overlay`), the piece ``highlight`` in amber; cached
		in ``render/gui/sheets/`` until the numbering of the scan changes."""
		from src.leitura.ingest import sheet_overlay
		from src.encaixe.query import _sheet_signature
		max_px = int(min(max(max_px, 200), SHEET_MAX_PX))
		if scan_id not in self.pr.model.scans:
			raise FileNotFoundError(f"scan desconhecido {scan_id}")
		sig = self.read(lambda: _sheet_signature(self.pr, scan_id, highlight or ""))
		name = f"{scan_id}_{highlight or 'todas'}_{max_px}.jpg"
		fp = self.pr.p("render", "gui", "sheets", name)
		if self._sheets.get(name) == sig and os.path.exists(fp):
			with open(fp, "rb") as f:
				return f.read()
		img = self.read(lambda: sheet_overlay(self.pr, scan_id, highlight=highlight, max_px=max_px))
		data = _jpeg(img, 80)
		os.makedirs(os.path.dirname(fp), exist_ok=True)
		with open(fp, "wb") as f:
			f.write(data)
		self._sheets[name] = sig
		return data

	# ------------------------------------------------------------ JSON views
	def piece_summary(self, pid: str) -> dict:
		p = self.pr.piece(pid)
		return {"id": p.id, "lote": p.lote, "n_no_lote": p.n_no_lote, "estado": p.estado,
				"estado_txt": ESTADO_TXT.get(p.estado, p.estado), "celula": list(p.celula) if p.celula else None,
				"scan_id": p.scan_id, "seccao_id": p.seccao_id, "same_as": p.same_as, "cls": p.cls, "n_flat": p.n_flat,
				"chords_mm": p.chords_mm, "area_mm2": p.area_mm2, "flags": {k: v for k, v in p.flags.items() if v},
				"theta_deg": p.theta_deg, "contorno_manual": bool(p.flags.get(OV.MANUAL_FLAG)),
				"contorno_nota": p.flags.get(OV.MANUAL_NOTE_FLAG) or "",
				"pose_manual": None if p.pose_manual is None else {k: p.pose_manual.get(k) for k in
																	("theta_deg", "dx_mm", "dy_mm", "t", "nota")}}

	def _own_outline(self, p) -> Optional[list]:
		"""Contorno da própria peça na sua célula (unidades de célula, à volta do centro), rodado por ``theta_deg`` à volta
		do centro do corpo, o mesmo pivô da imagem ``/api/pieces/{id}.png?pose=board``: o tracejado «por confirmar» da
		GUI nova (F1d). None sem rotação ou sem forma."""
		from src.encaixe.query import ghost_contour
		if p.theta_deg is None:
			return None
		try:
			return ghost_contour(self.pr.shape(p.id), {"theta_deg": float(p.theta_deg)}, self.pr.profile, rot_deg=0.0)
		except Exception:  # noqa: BLE001 - o desenho cai para o retângulo da célula
			return None

	def board_json(self) -> dict:
		pr = self.pr
		prof = pr.profile
		rows = [[{"estado": cell["estado"], "peca_id": cell["peca_id"], "fonte": cell["fonte"]}
				 for cell in row] for row in pr.board.cells]
		known = [{"piece": p.id, "cell": list(p.celula), "lote": p.lote, "n_no_lote": p.n_no_lote, "theta_deg": p.theta_deg,
				  "path": self._own_outline(p)}
				 for p in sorted(pr.pieces.values(), key=lambda q: q.id) if p.estado == "posicao_conhecida" and p.celula]
		st = pr.stats()
		n_occ = st["celulas_ocupadas"]
		n_placed = sum(1 for _, c in pr.board.iter_cells() if c["estado"] == "colocada")
		return {
			"projeto": pr.meta.get("id"), "puzzle": prof.name or prof.id,
			"rows": prof.rows, "cols": prof.cols, "cell_mm": prof.cell_mm, "hr": float(prof.cell_mm["h"]) / float(prof.cell_mm["w"]),
			"versao": self.version(), "desenho_v": self.draw_version(), "board_ppc": BOARD_PPC, "span_cells": SPAN_CELLS,
			"cells": rows, "posicoes_conhecidas": known, "borda_em_falta": [list(x) for x in pr.missing_border_cells()],
			"progresso": {"colocadas": n_placed, "ocupadas": n_occ, "total": prof.cell_count(),
						  "sem_silhueta": n_occ - n_placed},
			"stats": st, "legend": legend_for(prof), "rotacao_gemea_deg": prof.twin_rotation_deg(),
			"calibracao": {"t95": ((prof.calibration or {}).get("silhueta_silhueta") or {}).get("t95"),
						   "margin_min": (prof.calibration or {}).get("margin_min")},
		}

	def fetch_json(self, *, drawings: bool = True) -> dict:
		"""``drawings=False`` (the Montar, 2026-12-16): the hole suggestions without the outlines of neighbours and
		candidates (``montar._item`` drops them)."""
		f = self.fetch()
		prof = self.pr.profile
		entries = []
		for e in self.fetch_entries():
			e = dict(e)
			e["razoes_txt"] = plain_reasons(e, prof)
			e["origem_txt"] = ORIGIN_TXT.get(e.get("origin"), e.get("origin"))
			if e.get("cell"):
				e["vizinhas_montadas"] = mounted_neighbours(self.pr, e["cell"])
				e["grupo"] = fetch_group(self.pr, e)
			pid = e.get("piece")
			if pid and pid in self.pr.pieces:
				q = self.pr.piece(pid)
				e["estado_atual"] = q.estado
				# «Mudar de saco» (2026-11-30) não reconsulta: o saco e o nº são sempre os de agora, não os da lista
				e["lote"], e["n_no_lote"] = q.lote, q.n_no_lote
			entries.append(e)
		try:
			alta = self.alta_json(drawings=drawings)
		except Exception as e:  # noqa: BLE001 - the twin list must never depend on the hole ranking
			self.log(f"[servidor] sugestões de buraco indisponíveis: {e}")
			alta = {"a_calcular": False, "em_pausa": False, "contador": None, "entries": [], "conflitos": [], "erro": str(e)}
		try:
			uma = self.uma_json(drawings=drawings)
		except Exception as e:  # noqa: BLE001 - idem
			self.log(f"[servidor] sugestões de 1 vizinha indisponíveis: {e}")
			uma = {"regra": "uma_vizinha", "a_calcular": False, "em_pausa": False, "contador": None, "entries": [], "conflitos": [], "erro": str(e)}
		try:
			testar = self.testar_json(drawings=drawings)
		except Exception as e:  # noqa: BLE001 - idem
			self.log(f"[servidor] sugestões «a testar» indisponíveis: {e}")
			testar = {"ordem": [], "desligadas": [], "faixas": {}, "erro": str(e)}
		return {"t": f.get("t"), "entries": entries, "suprimidas": f.get("suprimidas", []),
				"notes": f.get("notes", []), "rest": len(f.get("rest", []) or []), "buracos_alta": alta,
				"buracos_uma_vizinha": uma, "buracos_testar": testar}

	def testes_json(self) -> dict:
		"""``GET /api/testes`` («Testar encaixes», 2026-11-28): os conjuntos ativos com o estado de cada lugar
		(:func:`src.interface.testes.estado`), as imagens (candidata rodada como fica no tabuleiro, vizinhas, arte do lugar) e o
		«Ir buscar» por saco; os inativos só pelo nome."""
		from src.interface import testes as TS
		pr = self.pr
		evs = pr.events()
		out = []
		for s in TS.load_sets(pr):
			if not s.get("ativo"):
				out.append({"id": s["id"], "nome": s.get("nome"), "ativo": False})
				continue
			st = TS.estado(pr, s, evs)
			for L in st["lugares"]:
				l, c = L["cell"]
				L["arte"] = f"/api/cell/{l}/{c}/zoom.jpg?side=art&dpi=150"
				for v in L.get("vizinhas") or []:
					v["img"] = f"/api/pieces/{v['piece']}.png?pose=board&size=160"
				for cd in L["candidatas"]:
					th = cd.get("theta_deg")
					cd["img"] = (f"/api/pieces/{cd['piece']}.png?size=220" + (f"&theta={th}" if th is not None else "&pose=scan"))
			out.append(st)
		return {"versao": self.version(), "conjuntos": out}

	def _teste(self, pr, acao: str, body: dict, kw: dict) -> dict:
		"""One answer of «Testar encaixes» (under the write lock, from :meth:`confirm`): ``teste_encaixa`` /
		``teste_nao`` {conjunto, cell, piece}, ``teste_nenhuma`` {conjunto, cell, pieces: the ones on screen} and
		``teste_mudar`` {conjunto, cell, piece, para: encaixa | nao | null} (undo the answer in force and write the new
		one). Events of the hole mould with origin ``teste`` (:mod:`src.interface.testes`); returns the :func:`src.projeto.confirm.confirm`
		dict of the last step plus ``inversa`` (the request that undoes it, for the GUI's «Desfazer»)."""
		from src.interface import testes as TS
		from src.projeto.confirm import confirm
		sid = body.get("conjunto")
		s = TS.get_set(pr, sid) if sid else None
		if s is None or not s.get("ativo"):
			return {"error": f"conjunto de teste {sid!r} desconhecido ou inativo"}
		try:
			cell = (int(body["cell"][0]), int(body["cell"][1]))
		except (KeyError, TypeError, ValueError, IndexError):
			return {"error": "falta a célula"}
		L = next((x for x in s["lugares"] if tuple(x["cell"]) == cell), None)
		if L is None:
			return {"error": f"o lugar {cell} não é deste conjunto"}
		cands = {c["piece"]: c for c in L["candidatas"]}
		ans = TS.respostas(pr.events(), sid)
		fonte = TS._fonte_lugar(L)

		def meta(pid):
			c = cands[pid]
			return {"rank": c["rank"], "custo": c.get("J"), "margem": L.get("margem"), "confianca": L.get("confianca"),
					"m": L.get("m"), "conjunto": sid, "zona": L.get("zona"), "fonte_viz": fonte, "theta_deg": c.get("theta_deg")}

		def rej(pid):
			return {"url": "/api/confirm", "body": {"acao": "undo_reject", "rejeicoes": [{"piece": pid, "cell": list(cell), "origin": TS.ORIGIN}]}}

		def step(kind, pid, last, nenhuma=False):
			kk = dict(kw, requery=last)
			if kind == "encaixa":
				return confirm(pr, pid, hole=(cell, meta(pid)), hole_origin=TS.ORIGIN, **kk)
			if kind == "nao":
				m = dict(meta(pid), nenhuma=True) if nenhuma else meta(pid)
				return confirm(pr, pid, hole_reject=(cell, m), hole_origin=TS.ORIGIN, **kk)
			if kind == "desfaz_encaixa":
				return confirm(pr, pid, unplace=True, desfaz=True, **kk)
			return confirm(pr, undo_reject=[{"piece": pid, "cell": list(cell), "origin": TS.ORIGIN}], **kk)

		pid = body.get("piece")
		if acao in ("teste_encaixa", "teste_nao", "teste_mudar") and pid not in cands:
			return {"error": "esta peça não é candidata deste lugar"}
		if acao in ("teste_encaixa", "teste_nao"):
			if (cell, pid) in ans:
				return {"error": "esta peça já tem resposta neste lugar: usa «Mudar resposta»"}
			kind = "encaixa" if acao == "teste_encaixa" else "nao"
			r = step(kind, pid, True)
			inv = ({"url": "/api/confirm", "body": {"acao": "unplace", "piece": pid, "desfaz": True}} if kind == "encaixa" else rej(pid))
		elif acao == "teste_nenhuma":
			ps = [p for p in (body.get("pieces") or []) if p in cands and (cell, p) not in ans
				  and TS._indisponivel(pr, p, cell) is None]
			if not ps:
				return {"error": "não há candidatas por responder neste lugar"}
			for k, p in enumerate(ps):
				r = step("nao", p, k == len(ps) - 1, nenhuma=True)
				if "error" in r:
					return r
			inv = {"url": "/api/confirm", "body": {"acao": "undo_reject", "rejeicoes": [{"piece": p, "cell": list(cell), "origin": TS.ORIGIN} for p in ps]}}
		else:
			para = body.get("para")
			if para not in ("encaixa", "nao", None):
				return {"error": f"resposta inválida {para!r}"}
			old = ans.get((cell, pid), {}).get("resposta")
			if old == para:
				return {"error": "a resposta já é essa"}
			steps = []
			if old == "encaixa":
				steps.append("desfaz_encaixa")
			elif old == "nao":
				steps.append("desfaz_nao")
			if para:
				steps.append(para)
			for k, kind in enumerate(steps):
				r = step(kind, pid, k == len(steps) - 1)
				if "error" in r:
					return r
			inv = {"url": "/api/confirm", "body": {"acao": "teste_mudar", "conjunto": sid, "cell": list(cell), "piece": pid, "para": old}}
		if "error" not in r:
			r["inversa"] = inv
		return r

	def _file_stat(self, name: str):
		try:
			st = os.stat(self.pr.p(name))
			return (st.st_size, st.st_mtime_ns)
		except OSError:
			return None

	def _montar_sig(self, saco_atual: Optional[int]) -> tuple:
		"""Everything :meth:`_montar_compute` reads that can change while the server runs (frente B, 2026-12-02): the
		project object and its log, the hole ranking (published one, the one being computed and its progress, the
		previous one shown meanwhile), ``fetch.json``, ``mesa.jsonl`` (loose groups), ``grupos_propostos.json``,
		``puzzle.json`` (calibration), ``render/placements.json`` (group rotation checks) and the bag asked for. Two
		requests with the same signature get the same answer (``tools/diagnostico/gui/montar_iguais.py``)."""
		h = getattr(self, "_holes", None)
		th = getattr(self, "_holes_thread", None)
		prog = self._holes_progress
		return (id(self.pr), self._log_stat(), saco_atual, None if h is None else (h[0], id(h[1])),
				bool(th is not None and th.is_alive()), id(self._holes_prev),
				None if prog is None else tuple(sorted(prog.items())), self._file_stat("fetch.json"),
				self._file_stat("mesa.jsonl"), self._file_stat("grupos_propostos.json"), self._file_stat("puzzle.json"),
				self._pl_mtime(), id(getattr(self, "_soltas_prev", None)))

	def _montar_keep(self, sig: tuple, out: dict) -> None:
		with self._mjson_lock:
			self._mjson[sig] = out
			self._mjson.move_to_end(sig)
			while len(self._mjson) > MONTAR_KEEP:
				self._mjson.popitem(last=False)

	def montar_json(self, saco_atual: Optional[int] = None) -> dict:
		"""``GET /api/montar``: :meth:`_montar_compute` once per state (frente B, 2026-12-02). Simultaneous requests with
		the same signature (:meth:`_montar_sig`) wait for the one computing and get its answer; repeated ones get it
		from a small LRU. An answer whose state moved while it was computed is returned but not kept. The answer is
		shared: callers must not change it. Before: every request computed it again, after a write 2–4 of them at once
		(the reload of each open page, ``holes_changed``) took 3–10 s each, all competing for the GIL."""
		sig = self._montar_sig(saco_atual)
		with self._mjson_lock:
			out = self._mjson.get(sig)
			if out is not None:
				self._mjson.move_to_end(sig)
				self.montar_stats["cache"] += 1
				return out
			ev = self._mjson_fly.get(sig)
			lead = ev is None
			if lead:
				ev = self._mjson_fly[sig] = threading.Event()
		if not lead:
			ev.wait(MONTAR_WAIT_S)
			with self._mjson_lock:
				out = self._mjson.get(sig)
			if out is not None:
				self.montar_stats["partilhadas"] += 1
				return out
			return self._montar_compute(saco_atual)        # the one computing failed, or its state moved: on our own
		try:
			out = self._montar_compute(saco_atual)
			self.montar_stats["calculadas"] += 1
			if self._montar_sig(saco_atual) == sig:
				self._montar_keep(sig, out)
			return out
		finally:
			with self._mjson_lock:
				self._mjson_fly.pop(sig, None)
			ev.set()

	def _montar_seed(self, saco_atual: Optional[int], out: dict) -> None:
		"""The Montar of the state just written, known before any request (the speculative one of this same click,
		equal field by field to :meth:`_montar_compute`, ``tests/test_especular.py``): kept under the current signature."""
		self._montar_keep(self._montar_sig(saco_atual), out)
		self.montar_stats["semeadas"] += 1

	def _montar_compute(self, saco_atual: Optional[int] = None) -> dict:
		"""``GET /api/montar`` (GUI nova, ESPEC §4.1): a fila da «Próxima peça» por saco (:func:`src.interface.montar.fila`), o
		progresso do topo (P12) e o estado das sugestões pelo encaixe (a calcular / em pausa)."""
		from src.encaixe import grupos as GR
		from src.interface import montar as MT
		f = self.fetch_json(drawings=False)     # montar._item drops the outlines (2026-12-16)
		pr = self.pr
		evs = pr.events()
		last_scan = next((e["scan"]["id"] for e in reversed(evs) if e.get("action") == "scan_added"), None)
		ultimo_saco = (pr.model.scans.get(last_scan) or {}).get("lote") if last_scan else None
		rec = MT.track_record(evs, pr.profile)
		gc = self.grupo_cards(f)
		q = MT.fila(f["entries"], f.get("buracos_alta"), rec, pr.profile, saco_atual=saco_atual, ultimo_saco=ultimo_saco,
					uma=f.get("buracos_uma_vizinha"), grupos=gc["cartoes"], testar=f.get("buracos_testar"),
					juntar=self.juntar_por_responder())
		# 2026-12-15 noite (o Tiago: «boa validação para sugestões futuras»): um cartão sem peça ao lado leva as sugestões
		# vizinhas que encaixam nele e as que não encaixam (:func:`src.encaixe.soltas.validacao_vizinhas`); o browser desce na
		# fila as que só têm vizinhas que não encaixam (uma das duas está errada, não se sabe qual: nenhuma sai)
		viz = (getattr(self, "_soltas_prev", None) or {}).get("vizinhas") or {}
		if viz:
			q["itens"] = [dict(it, vizinhas_sugeridas=viz[it["piece"]]) if it.get("tipo") == "guardar" and it.get("piece") in viz else it
						  for it in q["itens"]]
		alta = f.get("buracos_alta") or {}
		in_q = {it["piece"] for it in q["itens"]}
		guardadas = sum(1 for p in pr.pieces.values() if p.estado == "posicao_conhecida" and p.id not in in_q)
		return {"versao": self.version(), "puzzle": pr.profile.name or pr.profile.id, "total_celulas": pr.profile.cell_count(),
				"progresso": MT.progress(pr.board), "ultimo_scan": last_scan, "ultimo_saco": ultimo_saco, **q,
				"fora_da_fila": MT.resumo(f["entries"], q["itens"], guardadas, grupos_soltos=GR.count_loose(pr)),
				"a_preparar": {"buracos": bool(alta.get("a_calcular")), "progresso": alta.get("progresso")},
				"historico": [{"origem": k[0], "zona": k[1], **v}
							  for k, v in sorted(rec.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1])))],
				"grupos_caidos": gc["caidos"],
				"regra": {"n_min": MT.QUASE_CERTO_N, "wilson_min": MT.QUASE_CERTO_WILSON}}

	def juntar_por_responder(self) -> list:
		"""As sugestões «crescer / juntar grupos soltos» (:mod:`src.encaixe.juntar`, 2026-12-17) do último cálculo dos grupos
		entre soltas (a lista anterior enquanto se recalcula) que ainda estão por responder com o projeto de agora
		(:func:`src.encaixe.juntar.estado`; refeitas pelo id: uma peça que mudou tira a sugestão)."""
		from src.encaixe import juntar as JU
		sol = getattr(self, "_soltas_prev", None) or {}
		out = []
		for p in sol.get("juntar") or []:
			try:
				if JU.estado(self.pr, p["id"]) == "por_responder":
					out.append(p)
			except Exception:  # noqa: BLE001 - uma sugestão que já não se refaz não aparece
				continue
		return out

	def grupo_cards(self, f: Optional[dict] = None) -> dict:
		"""The group cards of the Montar (F4b, ronda 2026-12-01; :func:`src.interface.montar.fila` ``grupos=``): ``{cartoes,
		caidos}``. A card proposes the WHOLE group at one place and rotation, validated as «Fixar» validates
		(:func:`src.encaixe.grupos.valid` + :func:`src.encaixe.grupos.rotation_check`: no neighbour ``discordam``); one that does not
		validate falls (``caidos``, with the reason). Sources, in order:

		* a hole ``alta`` / ``uma_vizinha`` of the ranking won by a member of a loose group the user assembled (the
		  fallback of Tiago: the members stay in the ranking as individual pieces): the anchor that puts that member
		  there with its fit rotation (:func:`src.encaixe.grupos.member_anchor`);
		* the members placed by hand before the group was confirmed (:func:`src.encaixe.grupos.implied_anchor`, ``colocadas``);
		* the likely place (:func:`src.encaixe.grupos.likely_place`, any loose group) with at least one mounted neighbour
		  (``lugar_provavel``).

		A (member, cell, ``grupo``) rejection («Não encaixa» of a card) hides that card. Cached per log version and
		suggestion list."""
		from src.encaixe import grupos as GR
		from src.projeto import mesa as ME
		pr = self.pr
		f = f if f is not None else self.fetch_json()
		blocks = (("alta", f.get("buracos_alta") or {}), ("uma_vizinha", f.get("buracos_uma_vizinha") or {}))
		h = getattr(self, "_holes", None)                # 2026-12-22: the ranking makes the scores the likely places by the picture are read from
		key = (self.version(), h[0] if h is not None else None, tuple((r, e.get("piece"), tuple(e.get("cell") or ()))
									 for r, b in blocks for e in (b.get("entries") or [])))
		c = getattr(self, "_gcards", None)
		if c is not None and c[0] == key:
			return c[1]
		index = ME.last_anchor_index(pr)
		shown_all, lps = self._shown_all(index)
		placements = dict(self.placements())
		rejected = pr.model.rejections
		cards, drop, done = [], [], set()

		def check(gid, anchor):
			shown = {k: v for k, v in shown_all.items() if k != gid}
			bad = GR.valid(pr, gid, anchor, shown)
			if bad:
				return None, bad["error"]
			chk = GR.rotation_check(pr, gid, anchor, placements, shown=shown, checked=True)
			if chk["vizinhas"] == "discordam":
				return None, GR.AVISO_DISCORDAM
			return chk, None

		for regra, b in blocks:
			if b.get("em_pausa"):
				continue
			for e in b.get("entries") or []:
				pid = e.get("piece")
				gid = GR.loose_member(pr, pid) if pid else None           # 2026-12-11: any loose group, legacy ones too
				if gid is None or gid in done or not e.get("cell"):
					continue
				cell = (int(e["cell"][0]), int(e["cell"][1]))
				if (pid, cell, GR.ORIGEM_GRUPO) in rejected:
					continue
				try:
					rot = int(((e.get("hole") or {}).get("candidatas") or [{}])[0]["rot"])
				except (KeyError, TypeError, ValueError, IndexError):
					continue
				anchor = GR.member_anchor(pr, gid, pid, cell, rot)
				if anchor is None:
					drop.append({"gid": gid, "piece": pid, "cell": list(cell), "regra": regra,
								 "motivo": "A rotação da peça no lugar não é uma das quatro do grupo."})
					continue
				chk, why = check(gid, anchor)
				if why:
					drop.append({"gid": gid, "piece": pid, "cell": list(cell), "regra": regra, "motivo": why})
					continue
				done.add(gid)
				cards.append(self._grupo_card(gid, pid, cell, anchor, regra, chk, hole=e.get("hole"), margin=e.get("margin")))
		for gid in sorted(pr.sections):
			if gid in done or not GR.is_tiago(pr, gid) or not ME.is_loose(pr, gid):
				continue
			ia = GR.implied_anchor(pr, gid)
			if ia is None:
				continue
			if "error" in ia:
				drop.append({"gid": gid, "piece": ia.get("desacordo"), "cell": None, "regra": "colocadas", "motivo": ia["error"]})
				continue
			rep_pid = ia["pecas"][0]
			cell = tuple(pr.piece(rep_pid).celula)
			if (rep_pid, cell, GR.ORIGEM_GRUPO) in rejected:
				continue
			chk, why = check(gid, ia)
			if why:
				drop.append({"gid": gid, "piece": rep_pid, "cell": list(cell), "regra": "colocadas", "motivo": why})
				continue
			done.add(gid)
			cards.append(self._grupo_card(gid, rep_pid, cell, ia, "colocadas", chk))
		for gid, lp in sorted(lps.items()):
			if gid in done or lp is None or lp.get("vizinhas") in (None, "sem_vizinhas") or not ME.is_loose(pr, gid):
				continue
			anchor = {"l0": int(lp["cell0"][0]), "c0": int(lp["cell0"][1]), "rot": int(lp["rot"]), "mirror": bool(lp.get("mirror"))}
			s = pr.sections[gid]
			cells = dict(zip(sorted(s.cells_local), GR.footprint(s, anchor)))
			rep_pid = next((q for q, cl in cells.items() if pr.board.n_occupied_neighbours(cl)), None)
			if rep_pid is None:
				continue
			cell = tuple(cells[rep_pid])
			if (rep_pid, cell, GR.ORIGEM_GRUPO) in rejected:
				continue
			chk, why = check(gid, anchor)
			if why:
				drop.append({"gid": gid, "piece": rep_pid, "cell": list(cell), "regra": "lugar_provavel", "motivo": why})
				continue
			done.add(gid)
			cards.append(self._grupo_card(gid, rep_pid, cell, anchor, "lugar_provavel", chk, margin=lp.get("margin")))
		out = {"cartoes": cards, "caidos": drop}
		self._gcards = (key, out)
		return out

	def _grupo_card(self, gid: str, pid: str, cell, anchor: dict, regra: str, chk: dict, *, hole=None, margin=None) -> dict:
		"""One group card (:meth:`grupo_cards`), with the words of the Montar."""
		from src.encaixe import grupos as GR
		pr = self.pr
		s = pr.sections[gid]
		a = {"l0": int(anchor["l0"]), "c0": int(anchor["c0"]), "rot": int(anchor["rot"]) % 360, "mirror": False}
		fp = GR.footprint(s, a)
		pecas = [{"piece": q, "lote": pr.piece(q).lote, "n_no_lote": pr.piece(q).n_no_lote, "cell": list(cl),
				  "colocada": pr.piece(q).estado == "colocada"} for q, cl in zip(sorted(s.cells_local), fp)]
		p = pr.piece(pid)
		# a legacy piece has no bag: the card shows the group's image, the text does not name the piece (2026-12-11)
		quem = f"A peça saco {p.lote} · nº {p.n_no_lote} do grupo" if p.lote is not None else "Uma peça do grupo"
		quem2 = f"a peça saco {p.lote} · nº {p.n_no_lote}" if p.lote is not None else "uma peça do grupo"
		l, c = int(cell[0]), int(cell[1])
		frase = {"alta": f"{quem} encaixa na linha {l}, coluna {c}, com as peças ao lado: o grupo inteiro vai aqui.",
				 "uma_vizinha": f"{quem} encaixa na linha {l}, coluna {c}, com só uma peça ao lado: experimenta na mesa antes de o deixar.",
				 "colocadas": f"Já puseste {quem2} na linha {l}, coluna {c}: o resto do grupo vai à volta dela.",
				 "lugar_provavel": "Pela imagem, o grupo fica aqui, ao lado de peças já montadas."}[regra]
		viz = chk.get("vizinhas")
		txt = [frase]
		if viz == "confirmam":
			txt.append("As peças montadas ao lado confirmam a rotação.")
		return {"origin": "grupo", "gid": gid, "piece": pid, "cell": [l, c], "decision": regra, "anchor": a,
				"footprint": [list(x) for x in fp], "pecas": pecas, "n_pecas": len(pecas), "proposta": s.proposta,
				"vizinhas": viz, "hole": hole, "margin": margin, "lote": None, "n_no_lote": None, "theta_deg": None,
				"png": self._grupo_png_url(gid, a["rot"]),
				"origem_txt": "Grupo que montaste", "razoes_txt": txt}

	def cell_json(self, l: int, c: int) -> dict:
		pr = self.pr
		prof = pr.profile
		cell = pr.board[(l, c)]
		pid = cell["peca_id"]
		tw = prof.twin(l, c)
		tcell = pr.board[tw] if tw else None
		tpid = tcell["peca_id"] if tcell and tcell["estado"] == "colocada" else None
		props = [dict(e, razoes_txt=plain_reasons(e, prof), origem_txt=ORIGIN_TXT.get(e.get("origin"), e.get("origin")),
					  grupo=fetch_group(pr, e))
				 for e in self.fetch_entries()
				 if e.get("cell") and tuple(e["cell"]) == (l, c) and e.get("piece")]
		known = [self.piece_summary(p.id) for p in pr.pieces.values() if p.estado == "posicao_conhecida" and p.celula == (l, c)]
		neigh = []
		for (a, b), d in zip(((l - 1, c), (l, c + 1), (l + 1, c), (l, c - 1)), ("N", "E", "S", "O")):
			if prof.in_grid(a, b):
				nc = pr.board[(a, b)]
				neigh.append({"dir": d, "cell": [a, b], "estado": nc["estado"], "peca_id": nc["peca_id"], "fonte": nc["fonte"],
							  "ocupada": pr.board.occupied((a, b))})
		origin, posta_em = None, None
		if pid:
			for ev in reversed(pr.events()):
				if ev.get("action") == "placed" and ev.get("piece") == pid:
					origin, posta_em = ev.get("origin"), ev.get("t")
					break
				if ev.get("action") == "section_anchored" and any(x.get("piece") == pid for x in ev.get("placements", [])):
					origin = f"secção {ev.get('section')}"
					break
		reg = (max(1, l - 1), max(1, c - 1), min(prof.rows, l + 1), min(prof.cols, c + 1))
		sec = None
		if pid:
			p = pr.piece(pid)
			if p.seccao_id and p.seccao_id in pr.sections:
				s = pr.sections[p.seccao_id]
				a = s.anchor or {}
				sec = {"id": s.id, "n": sum(1 for q in pr.pieces.values() if q.seccao_id == s.id and q.estado == "colocada"),
					   "anchor": {k: a.get(k) for k in ("l0", "c0", "rot", "mirror")}}
		return {
			"posta_em": posta_em, "secao": sec, "vizinhas_com_forma": self.placed_neighbours_with_shape(l, c),
			"reports_abertos": self._open_reports(pid or (known[0]["id"] if known else None), (l, c)),
			"cell": [l, c], "estado": cell["estado"], "estado_txt": cell_text(cell),
			"por_confirmar": pr.board.unconfirmed((l, c)), "pista": cell["fonte"] == "tiago",
			"fonte": cell["fonte"], "borda": prof.is_border(l, c), "peca": self.piece_summary(pid) if pid else None,
			"origem": origin, "pode_desfazer": bool(pid and origin and not str(origin).startswith("secção")),
			"gemea": {"cell": list(tw) if tw else None, "estado": tcell["estado"] if tcell else None,
					  "peca": self.piece_summary(tpid) if tpid else None},
			"fantasma": self.ghost_for((l, c)) if cell["estado"] == "vazia" else None,
			"propostas": props, "conhecidas": known, "vizinhas": neigh,
			"ausente_provavel": (self._absent_hint(l, c) if cell["estado"] == "vazia" else False),
			"zoom": {"region": list(reg), "render": f"/api/cell/{l}/{c}/zoom.jpg?side=render",
					 "arte": f"/api/cell/{l}/{c}/zoom.jpg?side=art"},
			# 2026-12-03 (C): «lugar em pausa: N recusas desde a última peça ao lado» (only when the place pause is on and holds)
			**({"lugar_em_pausa": lp} if (lp := (self._cached_hole(l, c) or {}).get("lugar_em_pausa")) and cell["estado"] == "vazia" else {}),
		}

	def _absent_hint(self, l: int, c: int) -> bool:
		"""Ronda 2026-12-01, A(3): the hole's best candidate is above ``t_abs`` (or there is none) in a zone where the image
		decides (:func:`src.encaixe.fit.absent_hint`): «A peça deste lugar provavelmente ainda não foi digitalizada». Read from the
		hole ranking already computed for the current log version (never computes nor waits for it: otherwise False)."""
		h = self._cached_hole(l, c)
		return bool(h and h.get("ausente_provavel"))

	def _cached_hole(self, l: int, c: int) -> Optional[dict]:
		"""The row of hole ``(l, c)`` in the hole ranking already computed for the current log version (never computes nor
		waits for it), or None."""
		cached = getattr(self, "_holes", None)
		if cached is None or cached[0] != self._holes_key():
			return None
		return next((x for x in cached[1].get("buracos", []) if x["cell"] == [l, c]), None)

	def placed_neighbours_with_shape(self, l: int, c: int) -> int:
		"""Orthogonal neighbours of ``(l, c)`` that hold a placed piece with a shape in the index: with one, a piece put
		there by hand is ``place``; without, it stays «por confirmar» (``position_known``; F2, decision g of 2026-11-14)."""
		pr = self.pr
		n = 0
		for nb in pr.board.neighbours((l, c)):
			cell = pr.board[nb]
			if cell["estado"] == "colocada" and cell["peca_id"] and pr.shape(cell["peca_id"]) is not None:
				n += 1
		return n

	def _open_reports(self, pid, cell) -> list:
		"""Open reports of the piece (or, without one, of the cell): ``[{id, tipo, texto}]`` («já reportaste», F2)."""
		from src.projeto import reports
		try:
			rs = reports.read_reports(self.pr)
		except (OSError, ValueError):
			return []
		out = []
		for r in rs:
			if r.get("estado") != "aberto":
				continue
			if (pid and r.get("piece") == pid) or (not r.get("piece") and r.get("cell") and tuple(r["cell"]) == tuple(cell)):
				out.append({"id": r.get("id"), "tipo": r.get("tipo"), "texto": r.get("texto") or ""})
		return out

	def lookup_json(self, saco, n) -> dict:
		"""``GET /api/pieces/lookup?saco=N&n=X`` (F2, «Pôr uma peça à mão»): the piece «Saco N · nº X» in words."""
		try:
			saco, n = int(saco), int(n)
		except (TypeError, ValueError):
			return {"error": "saco e nº têm de ser números"}
		hits = [q for q in self.pr.pieces.values() if q.lote == saco and q.n_no_lote == n]
		p = next((q for q in hits if not self.pr.scan_removed(q.scan_id)), hits[0] if hits else None)   # a deleted import frees its nº
		if p is None:
			return {"piece": None, "lote": saco, "n_no_lote": n, "estado": None, "pode_por": False,
					"frase": f"Saco {saco} · nº {n} não existe."}
		lug = f"linha {p.celula[0]} · coluna {p.celula[1]}" if p.celula else None
		frase = {"solta": f"Saco {saco} · nº {n} está solta.", "emparelhada": f"Saco {saco} · nº {n} está solta.",
				 "colocada": f"Saco {saco} · nº {n} já está no lugar {lug}.",
				 "posicao_conhecida": f"Saco {saco} · nº {n} está no lugar {lug}, por confirmar.",
				 "em_seccao": f"Saco {saco} · nº {n} está num grupo.",
				 "descartada": f"Saco {saco} · nº {n} foi posta de lado."}.get(p.estado, p.estado)
		ok = p.estado in ("solta", "emparelhada", "posicao_conhecida")
		# the rotation the preview starts from (the first of the 4 that «verificar» tries): «Rodar» adds 90° to it
		th0 = self._theta_candidates(p.id, self.pr.shape(p.id))[0] if ok else None
		return {"piece": p.id, "lote": p.lote, "n_no_lote": p.n_no_lote, "estado": p.estado, "scan_id": p.scan_id,
				"celula": list(p.celula) if p.celula else None, "pode_por": ok, "frase": frase,
				"theta_base": None if th0 is None else round(th0, 2)}

	def _theta_candidates(self, pid: str, sh) -> list:
		"""The 4 rotations to try when the user has not turned the piece yet: the pose the board / list / log knows,
		else the rotation that puts side 0 facing north (:data:`src.encaixe.fit.NORMAL_DEG`); then + 90°, + 180°, + 270°."""
		from src.encaixe import fit as F
		from src.imagem.locate import body_center_mm
		th, _why = self.board_pose(pid)
		if th is None and sh is not None and sh.ok and sh.sides:
			v = 0.5 * (np.asarray(sh.sides[0].p0_mm) + np.asarray(sh.sides[0].p1_mm)) - body_center_mm(sh)
			th = F.NORMAL_DEG["N"] - float(np.degrees(np.arctan2(v[1], v[0])))
		th = float(th or 0.0)
		return [float(((th + 90.0 * k) + 180.0) % 360.0 - 180.0) for k in range(4)]

	def _border_check(self, sh, theta, l: int, c: int) -> dict:
		"""``{necessaria, ok}``: in a border place, do the F sides of ``sh`` turned by ``theta`` face out (exactly those)."""
		from src.encaixe import fit as F
		req = set(self.pr.profile.flat_directions(l, c))
		if not req:
			return {"necessaria": False, "ok": None}
		dirs = F.board_dirs(sh, theta) if sh is not None else None
		if dirs is None:
			return {"necessaria": True, "ok": None}
		kinds = [s.kind for s in sh.sides]
		return {"necessaria": True, "ok": all((kinds[dirs[d]] == "F") == (d in req) for d in F.DIRS)}

	def verify_json(self, l: int, c: int, pid: str, theta: Optional[float] = None) -> dict:
		"""``POST /api/cell/{l}/{c}/verificar`` (F2, «Pôr uma peça à mão», ESPEC §4.6): the 3 checks in words
		(:func:`src.interface.montar.verificacoes`) of ``pid`` in the place ``(l, c)`` turned by ``theta`` (None = the best of 4
		rotations, returned as ``theta_deg``). Read only and **without the write lock** (DETALHE.md §8): its own lock
		and fit cache; a seqlock read (:meth:`seq_read`): a check crossed by a write is done again (up to SEQ_TRIES),
		then the previous answer marked ``desatualizada`` or ``estado: nao_verificado``."""
		from src.encaixe import fit as F
		from src.interface import montar as MT
		from src.encaixe.query import _Ctx, fit_check
		t0 = time.perf_counter()
		if pid not in self.pr.pieces:
			return {"error": f"peça desconhecida {pid}"}
		if not self.pr.profile.in_grid(l, c):
			return {"error": f"célula ({l}, {c}) fora da grelha"}

		def run():
			pr = self.pr
			with self._verif_lock:
				cal = F.calibration(pr)
				vc = self._verif_cache
				if vc is None or vc.calib != cal:
					vc = F._Cache(pr, cal)
					self._verif_cache = vc
				elif vc.pr is not pr:
					vc.rebind(pr)
				ctx = _Ctx(pr, use_image=False)
				ctx.fit = {"F": F, "calib": cal, "cache": vc, "dcache": {}, "sigma": None}
				sh = pr.shape(pid)
				cands = [float(theta)] if theta is not None else self._theta_candidates(pid, sh)
				res = []
				for th in cands:
					enc = fit_check(ctx, pid, (l, c), th, marked_ok=True)
					res.append((th, enc, self._border_check(sh, th, l, c)))

				def key(x):
					th, enc, bd = x
					bad_b = bd["necessaria"] and bd["ok"] is False
					lados = enc.get("lados") or []
					bad_f = any(not r.get("comp") or r.get("hard") for r in lados)
					J = enc.get("J")
					return (bad_b, bad_f, enc.get("estado") == "incompativel", float("inf") if J is None else float(J))
				th, enc, bd = min(res, key=key) if theta is None else res[0]
				return th, enc, bd, cal

		# seqlock (2026-11-15, decision of Tiago; DETALHE.md §13.7): ``fit_check`` reads the live board, and a write in
		# the middle (no exception) gave the check of a state that never existed. A check is kept only if no write
		# started or ended under it, up to SEQ_TRIES times; then the previous answer of the same (l, c, piece, theta)
		# marked ``desatualizada``, or, without one, ``estado: nao_verificado`` (no verdict; the browser asks again).
		# Never the write lock: a write does not wait for a «verificar».
		mkey = (int(l), int(c), pid, None if theta is None else round(float(theta), 2))

		def full():
			th, enc, bd, cal = self.read(run)
			lines = MT.verificacoes(enc, bd, enc.get("t_abs", cal.t_abs))
			n_viz = self.placed_neighbours_with_shape(l, c)
			return {"piece": pid, "cell": [l, c], "theta_deg": round(float(th), 2), "verificacoes": lines, "estado": "verificado",
					"falha": any(x["estado"] == "falha" for x in lines), "vizinhas_com_forma": n_viz,
					"modo": "colocar" if n_viz else "por_confirmar",
					"diagnostico": {"encaixe": {k: enc.get(k) for k in ("estado", "pose", "m", "J", "t_abs", "motivo", "razao")},
									"lados": enc.get("lados"), "borda": bd}}
		with self.foreground():              # (b): the background jobs wait while the GUI waits for this
			# a running write is waited for at most VERIF_WAIT_S per attempt: the check never waits for a write (ESPEC §7 F2)
			ok, out = self.seq_read(full, wait_s=VERIF_WAIT_S)
		if ok:
			self._verif_last[mkey] = out
			return dict(out, segundos=round(time.perf_counter() - t0, 3))
		self.n_verif_desatualizadas += 1
		prev = self._verif_last.get(mkey)
		if prev is not None:
			return dict(prev, desatualizada=True, segundos=round(time.perf_counter() - t0, 3))
		n_viz = self.placed_neighbours_with_shape(l, c)
		return {"piece": pid, "cell": [l, c], "theta_deg": None if theta is None else round(float(theta), 2),
				"verificacoes": [], "estado": "nao_verificado", "falha": False, "vizinhas_com_forma": n_viz,
				"modo": "colocar" if n_viz else "por_confirmar", "segundos": round(time.perf_counter() - t0, 3),
				"diagnostico": None}

	def lots_json(self) -> list:
		pr = self.pr
		by = {}
		for p in sorted(pr.pieces.values(), key=lambda q: (q.n_no_lote or 0, q.id)):
			by.setdefault(p.lote, {}).setdefault(p.scan_id, []).append(p)
		out = []
		for lote in sorted(by, key=lambda x: (x is None, x if x is not None else 0)):
			scans = by[lote]
			pcs = [p for ps in scans.values() for p in ps]
			cnt = collections.Counter(p.estado for p in pcs)
			sheets = []
			for sid in sorted(scans):
				sc = pr.model.scans.get(sid) or {}
				sheets.append({"scan_id": sid, "ficheiro": os.path.basename(sc.get("file") or ""), "kind": sc.get("kind"),
							   "n": len(scans[sid]), "url": f"/api/sheets/{sid}.jpg"})
			out.append({"lote": lote, "n": len(pcs), "por_estado": dict(cnt), "folhas": sheets,
						"pecas": [{"id": p.id, "n_no_lote": p.n_no_lote, "estado": p.estado, "scan_id": p.scan_id,
								   "celula": list(p.celula) if p.celula else None, "seccao_id": p.seccao_id,
								   "same_as": p.same_as}
								  for p in sorted(pcs, key=lambda q: (q.n_no_lote or 10 ** 6, q.id))]})
		return out

	def pecas_json(self) -> dict:
		"""``GET /api/pecas`` (GUI nova, ecrã «Peças», F3): as peças por saco com o filtro de cada uma
		(:func:`src.interface.pecas.vista`): a fila do Montar (:meth:`montar_json`), os sacos (:meth:`lots_json`) e os grupos soltos
		visíveis (:func:`src.projeto.mesa.is_loose`) e as peças com report aberto. Sem cache própria: o custo é o do ``/api/montar``."""
		from src.projeto import mesa as ME
		from src.interface import pecas as PC
		m = self.montar_json()
		soltos = [gid for gid in self.pr.sections if ME.is_loose(self.pr, gid)]
		reportadas = self._open_reports_by_piece()                # 2026-12-01: o filtro «Reportadas»
		# 2026-12-16: the pieces of an import deleted by «Apagar esta importação» are not shown (they stay in the log and
		# come back with «Repor» in the import queue; before, saco 18 nº 1–51 showed as «postas de lado»)
		rem = {sid for sid, sc in list(self.pr.model.scans.items()) if sc.get("removida")}
		lots = self.lots_json()
		if rem:
			lots = [dict(L, pecas=[p for p in L.get("pecas") or [] if p.get("scan_id") not in rem],
						 folhas=[f for f in L.get("folhas") or [] if f.get("scan_id") not in rem]) for L in lots]
			lots = [L for L in lots if L["pecas"] or L["folhas"]]
		return dict(PC.vista(lots, m["itens"], soltos, reportadas), versao=self.version(), a_preparar=m["a_preparar"])

	def proximo_saco(self) -> int:
		"""O nº de saco proposto em «Importar scan»: 1 + o maior saco do projeto e dos trabalhos em fila / a correr
		(as duas GUIs usam este, F3)."""
		used = [int(sc.get("lote") or 0) for sc in list(self.pr.model.scans.values()) if not sc.get("removida")]
		if self.iq is not None:
			with self._qcond:
				used += [int(j.get("lote") or 0) for j in self.iq.snapshot() if j["estado"] in ("em_fila", "a_correr")]
		return 1 + max([0] + used)

	# ------------------------------------------------------------ loose groups on the board (F4, B2)
	def _shown_all(self, index: Optional[dict] = None) -> tuple:
		"""``(shown, lps)``: the effective positions of the loose groups (``mesa.jsonl``, plus the ones F4b (a) shows by
		themselves at their served likely place, ``origem`` ``provavel``: derived, never written; a group taken off the
		board by «Tirar do tabuleiro» never comes back by itself) and the likely places already computed for the derived
		pass (:func:`src.encaixe.grupos.auto_positions`)."""
		from src.encaixe import grupos as GR
		from src.projeto import mesa as ME
		pr = self.pr
		if index is None:
			index = ME.last_anchor_index(pr)
		own = ME.effective_positions(pr, index)
		auto, lps = GR.auto_positions(pr, own, self.placements(), hidden=ME.read_hidden(pr, index))
		return dict(own, **auto), lps

	def _open_reports_by_piece(self) -> dict:
		"""``{piece id: [{id, tipo, texto, piece}]}`` of the OPEN reports (one read of ``reports.jsonl``; A1, 2026-11-25)."""
		from src.projeto import reports
		try:
			rs = reports.read_reports(self.pr)
		except (OSError, ValueError):
			return {}
		out: dict = {}
		for r in rs:
			if r.get("estado") == "aberto" and r.get("piece"):
				out.setdefault(r["piece"], []).append({"id": r.get("id"), "tipo": r.get("tipo"),
													   "texto": r.get("texto") or "", "piece": r["piece"]})
		return out

	def _grupo_row(self, gid: str, shown: dict, lps: Optional[dict] = None, reps: Optional[dict] = None) -> dict:
		"""One loose group of ``GET /api/grupos`` (pure over the project; the caller reads under :meth:`read` or the
		write lock). ``lps``: the likely places of :meth:`_shown_all` (groups without a position of their own);
		``reps``: :meth:`_open_reports_by_piece` (read here when not given)."""
		from src.encaixe import grupos as GR
		pr = self.pr
		s = pr.sections[gid]
		pos = shown.get(gid)
		pecas = [{"id": pid, "rc": list(rc), "lote": pr.piece(pid).lote, "n_no_lote": pr.piece(pid).n_no_lote}
				 for pid, rc in sorted(s.cells_local.items())]
		sob = GR.sobreposto(pr, gid, pos, shown) if pos is not None else None
		rot = int(pos["rot"]) if pos is not None else 0
		if lps is not None and gid in lps:
			lp = lps[gid]
		else:
			lp = GR.likely_place(pr, gid, shown, self.placements())
			if lp is not None and not lp.get("imagem") and not GR.place_calibrated(pr.profile, lp["footprint"]):
				lp = None                              # decision 1 of Tiago (B4): only in zones with a calibrated dE_p90
		fr = GR.group_frame(pr.profile, s, rot, GRUPO_PPC)
		if reps is None:
			reps = self._open_reports_by_piece()
		rab = [r for p in pecas for r in reps.get(p["id"], [])]
		return {"id": gid, "kind": s.kind, "n": len(s.cells_local), "pecas": pecas,
				"montado_por_ti": GR.is_tiago(pr, gid), "proposta": s.proposta,
				"reports_abertos": rab, "tem_report": bool(rab),
				"sacos": sorted({p["lote"] for p in pecas if p["lote"] is not None}),
				"mostrado": pos is not None,
				"automatico": bool(pos is not None and pos.get("origem") == GR.AUTO_ORIGEM),
				"posicao": ({k: pos[k] for k in ("l0", "c0", "rot", "mirror", "origem")} if pos is not None else None),
				"footprint": [list(c) for c in GR.footprint(s, pos)] if pos is not None else None,
				"sobreposto": ({"motivo": sob["motivo"], "celula": sob.get("celula"), "texto": sob["error"]}
							   if sob else None),
				"rodado": bool(pos.get("rodado")) if pos is not None else False,
				"lugar_provavel": lp,
				"imagem": {"url": self._grupo_png_url(gid, rot), "ppc": GRUPO_PPC, "margem": fr["margem"],
						   "rot": rot, "origem_local": list(fr["origem_local"]), "celulas_n": list(fr["celulas_n"])}}

	def grupos_json(self) -> dict:
		"""``GET /api/grupos``: the visible loose groups (shown or not), their effective position, footprint, whether
		they sit over a placed piece now (``sobreposto``, derived), the likely place (:func:`src.encaixe.grupos.likely_place`:
		valid now, not contradicted by the neighbours, margin among those >= ``margin_min``; Q4 b, B2b), the counts and
		the ``mesa.jsonl`` lines skipped (``aviso``)."""
		from src.encaixe import grupos as GR
		from src.projeto import mesa as ME

		def run():
			pr = self.pr
			index = ME.last_anchor_index(pr)
			aviso = ME.read_positions(pr, index)[1]
			shown, lps = self._shown_all(index)
			reps = self._open_reports_by_piece()                   # one read of reports.jsonl per request (A1)
			rows = [self._grupo_row(gid, shown, lps, reps) for gid in sorted(pr.sections) if ME.is_loose(pr, gid)]
			cnt = GR.count_loose(pr)
			return {"versao": self.version(), "n_grupos": cnt["grupos"], "n_pecas": cnt["pecas"],
					"n_mostrados": len(shown), "grupos": rows, "aviso": aviso}
		return self.read(run)

	def _grupo_begin(self) -> None:
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
		except BaseException:
			self.wlock.release()
			raise

	def _grupo_target(self, gid: str):
		"""``(shown, None)`` or ``(None, refusal)`` for a write on the loose group ``gid`` (under the write lock)."""
		from src.projeto import mesa as ME
		pr = self.pr
		s = pr.sections.get(gid)
		if s is None:
			return None, {"error": f"grupo desconhecido {gid}", "motivo": "grupo_desconhecido", "_http": 404}
		if s.anchor.get("anchored"):
			return None, {"error": "O grupo já tem lugar: tira-o do lugar primeiro.", "motivo": "grupo_fixado"}
		if not ME.is_loose(pr, gid):
			return None, {"error": f"grupo desconhecido {gid}", "motivo": "grupo_desconhecido", "_http": 404}
		return self._shown_all(ME.last_anchor_index(pr))[0], None

	def _grupo_write(self, gid: str, pos: dict, shown: dict, rodado: Optional[bool] = None) -> dict:
		from src.projeto import mesa as ME
		rec = ME.write_position(self.pr, gid, int(pos["l0"]), int(pos["c0"]), int(pos.get("rot") or 0),
								wlock=self.wlock, mirror=bool(pos.get("mirror")), shown=shown, rodado=rodado)
		if "error" in rec:
			return rec
		shown2, lps2 = self._shown_all()
		row = self._grupo_row(gid, shown2, lps2)
		self.emit("grupos_changed", {"grupo": gid, "posicao": row["posicao"]})
		return {"ok": True, "linha": rec, "grupo": row}

	def grupo_mostrar(self, gid: str, body: dict) -> dict:
		"""``POST /api/grupos/{gid}/mostrar`` {centro: [linha, coluna] of the view, optional}: «Mostrar no tabuleiro»
		(Q3). Writes the initial position (:func:`src.encaixe.grupos.initial_position`) to ``mesa.jsonl``; a group already
		shown answers where it is, nothing written. No re-query, no ``board_changed``: only ``grupos_changed``."""
		from src.encaixe import grupos as GR
		centro = body.get("centro")
		try:
			centro = None if centro is None else (float(centro[0]), float(centro[1]))
		except (TypeError, ValueError, IndexError):
			return {"error": "centro = [linha, coluna]", "motivo": "pedido_invalido", "_http": 400}
		self._grupo_begin()
		try:
			shown, bad = self._grupo_target(gid)
			if bad:
				return bad
			if gid in shown:
				return {"ok": True, "linha": None, "grupo": self._grupo_row(gid, shown)}
			p = GR.initial_position(self.pr, gid, centro, shown)
			if p is None:
				return {"error": "Não há lugar livre no tabuleiro para este grupo.", "motivo": "sem_lugar"}
			return self._grupo_write(gid, p, shown)
		finally:
			self.wlock.release()

	def grupo_mover(self, gid: str, body: dict) -> dict:
		"""``POST /api/grupos/{gid}/mover`` {l0, c0, rot} (Ctrl+arrastar / «Mover») or {rodar: ±90} («Rodar», Q5 b:
		about the centre of the group, never slid): validated and appended to ``mesa.jsonl`` under the write lock, no
		re-query, no ``board_changed`` (only ``grupos_changed``). ``rodado`` is the state of each line (correction C1,
		F4 B4): a «Rodar» ({rodar}) writes ``rodado: true``; a «Mover» copies the group's current ``rodado`` unless the
		body carries ``rodado`` (bool) explicitly: the undo of a «Mover» / «Rodar» is a «Mover» back to ``anterior``
		with its ``rodado``, and «Levar para o lugar provável» sends ``rodado: false`` (the rotation is the solve's).
		The answer carries ``anterior`` = the effective position before the write ``{l0, c0, rot, mirror, rodado}``
		(what the GUI's undo sends back). ``repor: true`` with {l0, c0, rot[, mirror], rodado} puts a group that is NOT
		on the board back at that position (2026-11-29: the undo of «Tirar do tabuleiro» and the 2nd step of the undo of
		«Fixar», after the ``unanchor`` left it off the board); on a group already shown it is a plain «Mover».
		Refusals: 409 with the phrase and ``motivo``."""
		from src.encaixe import grupos as GR
		self._grupo_begin()
		try:
			shown, bad = self._grupo_target(gid)
			if bad:
				return bad
			cur = shown.get(gid)
			repor = body.get("repor") is True
			if cur is None and not repor:
				return {"error": "Mostra o grupo no tabuleiro primeiro.", "motivo": "nao_mostrado"}
			rodado = body.get("rodado")
			if rodado is not None and not isinstance(rodado, bool):
				return {"error": "rodado = true ou false", "motivo": "pedido_invalido", "_http": 400}
			if repor and cur is None:                   # undo of «Tirar do tabuleiro» / of «Fixar»: back on the board
				try:
					new = {"l0": int(body["l0"]), "c0": int(body["c0"]), "rot": int(body.get("rot") or 0),
						   "mirror": bool(body.get("mirror"))}
				except (KeyError, TypeError, ValueError):
					return {"error": "repor = {l0, c0, rot}", "motivo": "pedido_invalido", "_http": 400}
				out = self._grupo_write(gid, new, shown, rodado=bool(rodado))
				if "error" not in out:
					out["anterior"] = None
				return out
			if "rodar" in body:
				rodado = True
				try:
					d = int(body["rodar"])
				except (TypeError, ValueError):
					return {"error": "rodar = 90 ou -90", "motivo": "pedido_invalido", "_http": 400}
				new = GR.rotate(self.pr, gid, cur, d, shown)
				if "error" in new:
					return new
			else:
				try:
					new = {"l0": int(body["l0"]), "c0": int(body["c0"]), "rot": int(body.get("rot", cur["rot"])),
						   "mirror": cur["mirror"]}
				except (KeyError, TypeError, ValueError):
					return {"error": "mover = {l0, c0, rot}", "motivo": "pedido_invalido", "_http": 400}
			out = self._grupo_write(gid, new, shown, rodado=rodado)
			if "error" not in out:
				out["anterior"] = {"l0": int(cur["l0"]), "c0": int(cur["c0"]), "rot": int(cur["rot"]),
								   "mirror": bool(cur["mirror"]), "rodado": bool(cur.get("rodado"))}
			return out
		finally:
			self.wlock.release()

	def grupo_tirar(self, gid: str) -> dict:
		"""``POST /api/grupos/{gid}/tirar``: «Tirar do tabuleiro» (2026-11-29) = one ``oculto`` line in ``mesa.jsonl``
		(:func:`src.projeto.mesa.write_hidden`) under the write lock; the group goes back to the list and is never shown by
		itself again (not even at its likely place). Refused (409) for an anchored group (``grupo_fixado``) or one that
		is not on the board (``nao_mostrado``). The answer carries ``anterior`` = {l0, c0, rot, mirror, rodado}: the
		undo is ``POST …/mover`` with ``repor: true``. No re-query, only ``grupos_changed``."""
		from src.projeto import mesa as ME
		self._grupo_begin()
		try:
			shown, bad = self._grupo_target(gid)
			if bad:
				if bad.get("motivo") == "grupo_fixado":
					bad = dict(bad, error="O grupo já tem lugar: usa «Tirar o grupo inteiro do lugar».")
				return bad
			cur = shown.get(gid)
			if cur is None:
				return {"error": "O grupo não está no tabuleiro.", "motivo": "nao_mostrado"}
			rec = ME.write_hidden(self.pr, gid, wlock=self.wlock, shown=shown)
			if "error" in rec:
				return rec
			shown2, lps2 = self._shown_all()
			row = self._grupo_row(gid, shown2, lps2)
			self.emit("grupos_changed", {"grupo": gid, "posicao": None})
			return {"ok": True, "linha": rec, "grupo": row,
					"anterior": {"l0": int(cur["l0"]), "c0": int(cur["c0"]), "rot": int(cur["rot"]),
								 "mirror": bool(cur.get("mirror")), "rodado": bool(cur.get("rodado"))}}
		finally:
			self.wlock.release()

	def grupo_rejeitar(self, gid: str, body: dict) -> dict:
		"""``POST /api/grupos/{gid}/rejeitar`` {piece, cell, l0, c0, rot, regra} («Não encaixa» of a group card of the
		Montar, F4b): ``hole_rejected`` origin ``grupo`` of the member ``piece`` for ``cell`` (the card leaves, the member
		is no longer ranked for that cell). The answer carries ``inversa`` (``undo_reject``)."""
		from src.encaixe import grupos as GR
		self._grupo_begin()
		try:
			pr = self.pr
			s = pr.sections.get(gid)
			pid = body.get("piece")
			try:
				cell = (int(body["cell"][0]), int(body["cell"][1]))
			except (KeyError, TypeError, ValueError, IndexError):
				return {"error": "falta a célula", "motivo": "pedido_invalido", "_http": 400}
			if s is None or pid not in s.cells_local:
				return {"error": f"grupo desconhecido {gid}", "motivo": "grupo_desconhecido", "_http": 404}
			before = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			anc = f"{body.get('l0')},{body.get('c0')},{body.get('rot')}"
			try:
				pr.hole_reject(pid, cell, meta={"grupo": gid, "ancora": anc, "regra": body.get("regra")},
							   origin=GR.ORIGEM_GRUPO)
			except Exception as e:  # noqa: BLE001 - StateError: nothing written
				return {"error": str(e), "motivo": "estado", "_http": 400}
			pr.save()
			self._after_write(before, [])
			self._gcards = None
			self.emit("grupos_changed", {"grupo": gid, "acao": "rejeitar"})
			return {"ok": True, "inversa": {"url": "/api/confirm", "body": {"acao": "undo_reject", "rejeicoes": [
				{"piece": pid, "cell": list(cell), "origin": GR.ORIGEM_GRUPO}]}}}
		finally:
			self.wlock.release()

	def grupo_fixar(self, gid: str, body: Optional[dict] = None) -> dict:
		"""``POST /api/grupos/{gid}/fixar``: «Fixar aqui» = the ``anchor`` of today at the group's effective position
		(:func:`src.projeto.mesa.effective_position`), with ``fonte: "manual"`` and, decided here (C1), ``rot_fonte`` =
		``tiago`` when the group's LAST counting ``mesa.jsonl`` line has ``rodado: true`` (state of the line, F4 B4),
		else ``programa``; the neighbours' check of the rotation piece by piece (:func:`src.encaixe.grupos.rotation_check`,
		C2, timed apart in ``verificacao_s``) and ``confianca`` (:func:`src.encaixe.grupos.confidence`). Then the incremental
		re-query, as the ``anchor`` of ``/api/confirm``. Refused (409, C3) when the group is not shown or is
		``sobreposto``.

		F4b (ronda 2026-12-01): the «Encaixa» of a group card of the Montar sends ``{l0, c0, rot, origem: "grupo", piece,
		cell, regra}``: the group is anchored THERE (validated like any position; it need not be shown), the anchor
		carries ``origem: grupo``, ``celula`` and ``regra`` (the track record of origin ``grupo``) and the answer the
		``inversa`` (``unanchor`` with ``desfaz: true``). Without ``origem: grupo`` the body has no say (C1)."""
		from src.encaixe import grupos as GR
		body = body if isinstance(body, dict) else {}
		card = body.get("origem") == GR.ORIGEM_GRUPO
		self._grupo_begin()
		try:
			shown, bad = self._grupo_target(gid)
			if bad:
				return bad
			pos = shown.get(gid)
			if card:
				try:
					pos = {"l0": int(body["l0"]), "c0": int(body["c0"]), "rot": int(body.get("rot") or 0) % 360,
						   "mirror": False, "rodado": False}
				except (KeyError, TypeError, ValueError):
					return {"error": "fixar = {l0, c0, rot}", "motivo": "pedido_invalido", "_http": 400}
				shown = {k: v for k, v in shown.items() if k != gid}
			if pos is None:
				return {"error": "O grupo não está no tabuleiro: mostra-o primeiro.", "motivo": "nao_mostrado"}
			sob = GR.sobreposto(self.pr, gid, pos, shown)
			if sob:
				return {"error": f"Não dá para fixar aqui: {sob['error'][0].lower()}{sob['error'][1:]} Move o grupo primeiro.",
						"motivo": "sobreposto", "celula": sob.get("celula"), "causa": sob["motivo"]}
			rot_fonte = "tiago" if pos.get("rodado") else "programa"
			chk = GR.rotation_check(self.pr, gid, pos, placements=dict(self.placements()), shown=shown)
			if "error" in chk:                         # the same rule as «sobreposto»: refused before any evaluation
				return {"error": chk["error"], "motivo": "sobreposto", "celula": chk.get("celula"), "causa": chk["motivo"]}
			conf = GR.confidence(rot_fonte, chk["vizinhas"])
			meta = {"confianca": conf, "rot_fonte": rot_fonte, "vizinhas": chk["vizinhas"],
					"vizinhas_pecas": dict(chk["pecas"])}
			if card:
				cl = body.get("cell")
				meta.update(origem=GR.ORIGEM_GRUPO, regra=str(body.get("regra") or ""), peca=body.get("piece"),
							celula=([int(cl[0]), int(cl[1])] if isinstance(cl, (list, tuple)) and len(cl) == 2 else None))
			activity.get("evento").info(
				f"fixar {gid} em ({pos['l0']},{pos['c0']}) rot {pos['rot']}: rot_fonte {rot_fonte}, vizinhas "
				f"{chk['vizinhas']}, {conf}; verificação {chk['segundos']:.3f} s")
			r = self.confirm({"acao": "anchor", "section": gid, "cell": [pos["l0"], pos["c0"]], "rot": pos["rot"],
							  "mirror": pos["mirror"]}, anchor_meta=meta)
			if "error" in r:
				return dict(r, motivo="estado", _http=400)
			out = dict(r, grupo=gid, posicao={k: pos[k] for k in ("l0", "c0", "rot", "mirror")}, rot_fonte=rot_fonte,
					   vizinhas=chk["vizinhas"], vizinhas_pecas=chk["pecas"], rot_alt_deg=chk["rot_alt_deg"],
					   nao_avaliadas=chk["nao_avaliadas"], confianca=conf, verificacao_s=chk["segundos"],
					   inversa={"url": "/api/confirm", "body": {"acao": "unanchor", "section": gid, "desfaz": True}})
			if chk["vizinhas"] == "discordam":
				out["aviso"] = GR.aviso_discordam(self.pr, chk["pecas"])
			return out
		finally:
			self.wlock.release()

	def propostas_json(self) -> dict:
		"""``GET /api/grupos/propostas`` (F4b, ronda 2026-12-01): the groups the user assembled among loose pieces, for
		him to confirm (``grupos_propostos.json``, :mod:`src.encaixe.propostas`): ``{propostas: [{id, estado, grupo, n, margem,
		png, pecas: [{peca, saco, n_no_saco, linha, coluna, rot, estado, motivo}], colocadas}], n_por_responder}``. The
		bag and number are the piece's of now (a «Mudar de saco» renumbers)."""
		from src.encaixe import grupos as GR
		from src.encaixe import propostas as PRO

		def run():
			pr = self.pr
			d = PRO.ler(pr)
			rows = []
			# 2026-12-15: os grupos entre soltas que o programa encontrou (src/encaixe/soltas.py), depois dos do ficheiro; a lista do
			# último ranking (a anterior enquanto se recalcula), com o estado de agora
			sol = getattr(self, "_soltas_prev", None)
			calc = getattr(self, "_soltas", None)
			dyn = [dict(p, origem="soltas") for p in ((sol or {}).get("propostas") or [])]
			for p in list((d or {}).get("propostas") or []) + dyn:
				e = PRO.estado(pr, p)
				disp = PRO.disponiveis(pr, p)
				pcs = []
				for q in p["pecas"]:
					x = pr.pieces.get(q["peca"])
					pcs.append({"peca": q["peca"], "saco": (x.lote if x else q.get("saco")),
								"n_no_saco": (x.n_no_lote if x else q.get("n_no_saco")), "linha": q["linha"],
								"coluna": q["coluna"], "rot": q["rot"], "estado": (x.estado if x else None),
								"motivo": disp.get(q["peca"])})
				rows.append({"id": p["id"], "origem": p.get("origem", "montado"), "custo": p.get("custo"),
							 "quadrados": p.get("quadrados"), "margem": p.get("margem"), "estado": e["estado"],
							 "grupo": e["grupo"], "pecas_grupo": e["pecas_grupo"], "colocadas": e["colocadas"],
							 "n": len(p["pecas"]), "pecas": pcs, "lugares": p.get("lugares"),
							 "png": f"/api/grupos/propostas/{p['id']}.png?r={GR.png_rule(self.pr)}",
							 "png_margem": GR.PNG_MARGIN_CELLS,
							 "celula_hw": float(pr.profile.cell_mm["h"]) / float(pr.profile.cell_mm["w"])})
			return {"versao": self.version(), "propostas": rows,
					"n_por_responder": sum(1 for r in rows if r["estado"] == "por_responder"),
					"soltas": {"calculado": sol is not None,
							   "atual": calc is not None and calc[0] == (self.version(), id(self.pr)),
							   "forma": (sol or {}).get("forma"), "n_soltas": (sol or {}).get("n_soltas")}}
		return self.read(run)

	def proposta_mover(self, prop_id: str, body: dict) -> dict:
		"""``POST /api/grupos/propostas/{id}/mover`` {lugares?, peca, linha, coluna} (2026-12-21, «Mudar posições»; só
		leitura, nada gravado): a peça passa para essa célula do grupo como está agora (troca com a que lá estiver,
		:func:`src.encaixe.propostas.mover`) e a rotação de cada peça que mudou é a que melhor encaixa nas vizinhas
		(:func:`src.encaixe.soltas.melhor_rotacao`); ``{lugares {peça: [l, c, rot]}, mudadas, encaixa {peça: bool}, png}``.
		``rodar: true`` (sem célula) roda a peça 90° no sítio."""
		from src.encaixe import grupos as GR
		from src.encaixe import propostas as PRO
		from src.encaixe import soltas as SO
		pr = self.pr

		def run():
			prop = PRO.procurar(pr, prop_id)
			if prop is None:
				return {"error": f"proposta desconhecida {prop_id}"}
			lug = PRO.ler_lugares(body.get("lugares")) if body.get("lugares") else None
			bad = PRO.validar_lugares(prop, lug)
			if bad:
				return {"error": bad}
			peca = str(body.get("peca") or "")
			p2 = PRO.com_lugares(prop, lug)
			pos = {q["peca"]: (int(q["linha"]), int(q["coluna"]), int(q["rot"])) for q in p2["pecas"]}
			if peca not in pos:
				return {"error": "Essa peça não é deste grupo."}
			encaixa = {}
			if body.get("rodar"):
				r, c, rot = pos[peca]
				pos[peca] = (r, c, (rot + 1) % 4)
				mud = []
			else:
				try:
					pos, mud = PRO.mover(prop, lug, peca, int(body["linha"]), int(body["coluna"]))
				except (KeyError, TypeError, ValueError):
					return {"error": "falta a célula"}
				if mud:
					cache = self._fit_cache()
					for q in mud:
						m = SO.melhor_rotacao(pr, pos, q, cache=cache, calib=cache.calib)
						r, c, _ = pos[q]
						pos[q] = (r, c, m["rot"])
						encaixa[q] = m["encaixa"]
			lugares = {q: [int(v[0]), int(v[1]), int(v[2])] for q, v in pos.items()}
			bad = PRO.validar_lugares(prop, lugares)
			return {"lugares": lugares, "mudadas": mud, "encaixa": encaixa, "aviso": bad,
					"png": f"/api/grupos/propostas/{prop_id}.png?r={GR.png_rule(pr)}&lugares={PRO.lugares_txt(lugares)}"}
		return self.read(run)

	def proposta_png(self, prop_id: str, ppc: Optional[float] = None, lugares: Optional[str] = None,
					 novas: Optional[str] = None, so: bool = False) -> bytes:
		"""``GET /api/grupos/propostas/{id}.png``: the proposed group as «Tenho assim» would register it (every piece,
		:func:`src.encaixe.propostas.secao_hipotetica`, the pose of each piece from its rotation in the group), drawn like the
		image of a loose group (:func:`src.encaixe.grupos.group_rgba`); LRU with the groups' images. ``novas`` (2026-12-21,
		pieces separated by commas): the group with the place of those pieces highlighted instead of the finished group
		(:func:`src.encaixe.grupos.group_highlight_rgba`); with ``so``, only those pieces, cropped, turned as they go in."""
		from src.encaixe import grupos as GR
		from src.encaixe import propostas as PRO
		from src.desenho import render
		pr = self.pr
		prop = PRO.procurar(pr, prop_id)          # também os grupos entre soltas (J-…, 2026-12-15)
		if prop is None:
			raise FileNotFoundError(f"proposta desconhecida {prop_id}")
		ppc = float(min(max(float(ppc or GRUPO_PPC), 16.0), 240.0))
		lug = PRO.ler_lugares(lugares) if lugares else None
		if lug and PRO.validar_lugares(prop, lug) is None:
			prop = PRO.com_lugares(prop, lug)          # «Mudar posições» (2026-12-21): o grupo como o Tiago o está a pôr
		sec = PRO.secao_hipotetica(prop)
		sig = (tuple(sorted((pid, tuple(rc), sec.rot_local[pid]) for pid, rc in sec.cells_local.items())),
			   tuple((pid, render.piece_asset_sig(pr, pid), tuple(pr.piece(pid).chords_mm or ())) for pid in sorted(sec.cells_local)),
			   render.display_params(), GR.png_rule(pr))
		nv = tuple(sorted({x for x in (novas or "").split(",") if x in sec.cells_local}))
		if novas and not nv:
			raise FileNotFoundError(f"peças fora da proposta {prop_id}")
		key = ("proposta", prop_id, ppc, sig, nv, bool(so))
		c = self._grupo_pngs.get(key)
		if c is not None:
			self._grupo_pngs.move_to_end(key)
			return c
		def rd(pid):
			return self.ready.get(pr, pid)
		if nv:
			rgba = self.read(lambda: GR.group_highlight_rgba(pr, prop_id, 0, ppc, nv, so=bool(so), ready=rd, section=sec))
		else:
			rgba = self.read(lambda: GR.group_rgba(pr, prop_id, 0, ppc, ready=rd, section=sec))
		ok, buf = cv2.imencode(".png", np.ascontiguousarray(rgba[..., [2, 1, 0, 3]]))
		data = buf.tobytes()
		self._grupo_pngs[key] = data
		while len(self._grupo_pngs) > GRUPO_PNG_LRU:
			self._grupo_pngs.popitem(last=False)
		return data

	def _grupo_png_sig(self, gid: str) -> tuple:
		"""What the image of a group is made of (key of :meth:`grupo_png` and, hashed, the ``a=`` of its URL): the pieces
		and their crops, the drawing rule (``GR.PNG_REGRA``: corner poses, 2026-11-29b), the cell and the silhouette
		offset the poses use, and a manual pose (only in an anchored group)."""
		from src.encaixe import grupos as GR
		from src.desenho import render
		pr = self.pr
		s = pr.sections[gid]
		pm = {pid: render.manual_pose(pr, pid) for pid in s.cells_local}
		return (tuple(sorted((pid, tuple(rc)) for pid, rc in s.cells_local.items())),
				tuple((pid, render.piece_asset_sig(pr, pid), tuple(pr.piece(pid).chords_mm or ()),
					   None if pm[pid] is None else (float(pm[pid]["theta_deg"]), float(pm[pid]["dx_mm"]),
													  float(pm[pid]["dy_mm"])))
					  for pid in sorted(s.cells_local)), render.display_params(), GR.png_rule(pr),
				(float(pr.profile.cell_mm["w"]), float(pr.profile.cell_mm["h"]), render._grow(pr.profile)),
				s.anchor.get("rot") if s.anchor.get("anchored") else None)

	def _grupo_png_url(self, gid: str, rot: int) -> str:
		"""The address of the image of a group: the same while the image is the same. 2026-12-22: the browser used to add
		the board version, so every piece placed made every window download every group image again (half of the
		requests of a click with two windows open)."""
		from src.encaixe import grupos as GR
		a = hashlib.sha1(repr(self._grupo_png_sig(gid)).encode("utf-8")).hexdigest()[:10]
		return f"/api/grupos/{gid}.png?rot={rot}&r={GR.png_rule(self.pr)}&a={a}"

	def grupo_png(self, gid: str, rot: int = 0, ppc: Optional[float] = None) -> bytes:
		"""``GET /api/grupos/{gid}.png?rot=``: the assembled group (:func:`src.encaixe.grupos.group_rgba`, RGBA, transparent
		around the pieces) at ``ppc`` px per cell (default :data:`GRUPO_PPC`); LRU per (group, rot, ppc, pieces'
		signature)."""
		from src.encaixe import grupos as GR
		from src.desenho import render
		pr = self.pr
		s = pr.sections.get(gid)
		if s is None or not s.cells_local:
			raise FileNotFoundError(f"grupo desconhecido {gid}")
		if int(rot) % 90:
			raise ValueError("rot tem de ser múltiplo de 90")
		rot = int(rot) % 360
		ppc = float(min(max(float(ppc or GRUPO_PPC), 16.0), 240.0))
		sig = self._grupo_png_sig(gid)
		key = (gid, rot, ppc, sig)
		c = self._grupo_pngs.get(key)
		if c is not None:
			self._grupo_pngs.move_to_end(key)
			return c
		rgba = self.read(lambda: GR.group_rgba(pr, gid, rot, ppc, ready=lambda pid: self.ready.get(pr, pid)))
		ok, buf = cv2.imencode(".png", np.ascontiguousarray(rgba[..., [2, 1, 0, 3]]))
		data = buf.tobytes()
		self._grupo_pngs[key] = data
		while len(self._grupo_pngs) > GRUPO_PNG_LRU:
			self._grupo_pngs.popitem(last=False)
		return data

	def status_json(self) -> dict:
		try:
			cnt = self._alta_counter() if self.state == "pronto" else None    # not while preparing: answer at once
		except Exception:  # noqa: BLE001
			cnt = None
		return {"estado": self.state, "preparacao": self.prep_now if self.state != "pronto" else None,
				"job": self.job, "prep_log": self.prep_log[-60:], "job_log": self.job_log[-60:],
				"versao": self.version(), "seq": self.seq, "projeto": self.pr.meta.get("id"), "ativos": self.stale_info,
				"contador_alta": cnt, "atividade_seq": self.ring.seq, "fila": self.queue_summary(),
				"cache_pecas": self.ready.stats(), "remendo": self.patch_json(), "placements": dict(self.pl_info),
				"espera_detalhe": {"n": self.det_waits["n"], "s": round(self.det_waits["s"], 3)},
				"especulacao": dict(self.spec_stats),
				"montar": dict(self.montar_stats),          # frente B: GET /api/montar calculados / da cache / partilhados / semeados
				"previsoes": dict(self.prev_stats, ligado=self._prev_on)}

	def patch_json(self) -> dict:
		"""Counters of the detail regions composed since the start (``/api/status.remendo``): ``remendos`` (only the
		changed pieces redrawn), ``inteiras`` (whole region, with ``motivos``), ``iguais`` (same content, the stored
		array), plus the memory of :class:`PatchCache`."""
		with self.patch_lock:
			out = dict(self.patch_stats, motivos=dict(self.patch_stats["motivos"]))
		return dict(out, cache=self.patches.stats())

	# ------------------------------------------------------------ writes
	def _after_write(self, before_snap: list, placed: list, spec: Optional[dict] = None) -> dict:
		"""Refresh render assets of newly placed pieces, bump caches, emit events. ``spec``: the speculative result of
		this same request on the log version before the write (:meth:`_spec_match`): its hole ranking is published for
		the new version (no recomputation), before the events, so the reload they trigger already sees it."""
		self._known_stat = self._log_stat()
		self._placements = None
		self._alta = None
		self._trigger = "escrita"
		self._spec_clear()                # every speculation was of the version before this write
		if placed:
			self._refresh_render_assets(placed)
		snap = board_snapshot(self.pr.board, self.pr.pieces, OV.latest_arestas(self.pr))
		ch = changed_cells(before_snap, snap, self.pr.profile.cols)
		self._holes = None               # hole moulds changed (new neighbour / piece out of the pool / rejection): recompute in the background
		used = False
		if spec is not None and spec.get("holes") is not None and not self._spec_verify:
			key = (self.version(), id(self.pr))
			out = dict(spec["holes"], versao=key[0])
			self._holes = (key, out)
			self._holes_prev = out
			self._holes_progress = None
			self.spec_stats["usadas"] += 1
			used = True
			activity.get("buracos").info(f"buracos: ranking da versão {key[0]} = o calculado em fundo antes do clique "
										 f"({spec['segundos']} s em fundo)")
			if spec.get("montar") is not None:
				# frente B (2026-12-02): its Montar too, before the events, so the reload they trigger gets it at once
				self._montar_seed(spec.get("saco"), dict(spec["montar"], versao=key[0]))
		elif spec is not None and self._spec_verify:
			self._spec_verify_pending = (spec, self.version())
		self.emit("board_changed", {"versao": self.version(), "celulas": [list(x) for x in ch]})
		self.emit("fetch_changed", {})
		self._suspeitas = None
		self._suspeitas_bg()             # orientation suspects (read-only), after the answer (P0b B); never fails a write
		if used:
			self.emit("holes_changed", dict(self._holes[1]["resumo"], versao=self._holes[0][0], especulativo=True))
			self._prev_schedule(self._holes[0], self._holes[1])
		else:
			try:
				self.holes_json(wait=False)
			except Exception as e:  # noqa: BLE001
				self.log(f"[servidor] buracos não relançados: {e}")
		# versao (frente B): the browser knows which reload already shows this write (novo.js ``afterWrite``)
		return {"celulas_mudadas": [list(x) for x in ch], "versao": self.version()}

	# ------------------------------------------------------------ prediction log (ronda registo de previsões, 2026-12-01)
	def _prev_schedule(self, key, out: dict) -> None:
		"""A hole ranking was published for log version ``key``: record its predictions in the background
		(:mod:`src.encaixe.previsoes`), the last one only (an older pending one is replaced: its state is gone)."""
		from src.encaixe.especular import SPEC_VERSION
		if not self._prev_on or not out or "erro" in (out.get("resumo") or {}) or key[0] == SPEC_VERSION:
			return
		with self._prev_cond:
			self._prev_pend = (key, out.get("buracos") or [])
			if self._prev_thread is None or not self._prev_thread.is_alive():
				self._prev_thread = threading.Thread(target=self._prev_worker, name="previsoes", daemon=True)
				self._prev_thread.start()
			self._prev_cond.notify_all()

	def _prev_worker(self) -> None:
		while True:
			with self._prev_cond:
				while self._prev_pend is None and not self._qstop and not self.closing:
					self._prev_cond.wait(1.0)
				if self._qstop or self.closing:
					return
				key, rows = self._prev_pend
				self._prev_pend = None
				self._prev_busy = True
			try:
				self._prev_record(key, rows)
			except Exception as e:  # noqa: BLE001 - informative; never touches the GUI
				self.prev_stats["erros"] += 1
				activity.get("cache").warning(f"previsões não gravadas: {type(e).__name__}: {e}")
			finally:
				with self._prev_cond:
					self._prev_busy = False
					self._prev_cond.notify_all()

	def _prev_record(self, key, rows) -> Optional[dict]:
		"""One line of ``previsoes.jsonl`` for the state ``key`` (log version) whose ranking is ``rows``. Only if that is
		still the live state and no write starts or ends while the look-ahead runs (seqlock, as the ranking): a
		prediction never sees a later event; otherwise it is dropped (the next ranking schedules a new one). Yields to
		the GUI between holes. Returns the line written, or None."""
		from src.projeto import mesa
		from src.encaixe import previsoes as PV
		from src.encaixe.especular import cache_view

		class _Stale(Exception):
			pass
		s0 = self.wlock.wait_even(WRITE_WAIT_S)      # a ranking published under a write: wait for it to end
		if s0 % 2 or key[0] != self.version() or key[1] != id(self.pr):
			self.prev_stats["descartadas"] += 1       # the state moved on: its own ranking schedules a new line
			return None

		def pause():
			self.yield_to_gui()
			if self.wlock.seq != s0 or self._qstop or self.closing:
				raise _Stale()
		t0 = time.perf_counter()
		try:
			idx = mesa.last_anchor_index(self.pr)
			n = idx["n"]
			sig = mesa.log_sig(idx, n)
			base = self._fit_cache()
			cache = cache_view(base, self.pr)
			body = PV.predict(self.pr, rows, cache=cache, calib=base.calib, pause=pause, ctx_store=self._prev_store)
		except _Stale:
			self.prev_stats["descartadas"] += 1
			return None
		except Exception:  # noqa: BLE001 - a write changed the model under the read: the state is gone, drop
			if self.wlock.seq == s0:
				raise
			self.prev_stats["descartadas"] += 1
			return None
		if self.wlock.seq != s0 or key[0] != self.version():
			self.prev_stats["descartadas"] += 1
			return None
		secs = time.perf_counter() - t0
		if self._prev_reg is None:
			self._prev_reg = PV.Registo(PV.prev_path(self.pr), modo="prospetivo")
		line = self._prev_reg.make(body, log_n=n, log_sig=sig, calib=base.calib, segundos=secs)
		nb = self._prev_reg.write(line)
		self.prev_stats["gravadas"] += 1
		self.prev_stats["ultima"] = {"log_n": n, "tipo": line["tipo"], "bytes": nb, "segundos": round(secs, 2),
									 "buracos": line["n_buracos"], "com_lookahead": line["n_look"], "reutilizado": body.get("ctx_reusado")}
		activity.get("cache").info(f"previsões do estado {n} gravadas ({line['tipo']}, {nb} B, {secs:.1f} s)")
		return line

	def prev_wait(self, timeout: float = 60.0) -> bool:
		"""Wait until no prediction is pending or being recorded (tests); True if it got there."""
		with self._prev_cond:
			return self._prev_cond.wait_for(lambda: self._prev_pend is None and not self._prev_busy, timeout=timeout)

	def recortes_voto_json(self) -> dict:
		"""``GET /api/recortes_voto`` (2026-12-14): a ronda da votação dos recortes (:func:`src.interface.recortes_voto.estado`);
		a amostra cria-se sozinha no 1.º pedido (barata: não desenha nada)."""
		from src.interface import recortes_voto as RV
		if RV.disponivel(self.pr) and RV.ler_amostra(self.pr) is None:
			with self.val_lock:
				if RV.ler_amostra(self.pr) is None:
					RV.gerar_amostra(self.pr)
		# 2026-12-14: o corte aprendido com os recortes manuais como mais uma opção; treina-se uma vez, em fundo
		from src.desenho import recorte_aprendido as APR
		if RV.disponivel(self.pr) and not APR.pronto(self.pr) and APR.pode(self.pr):
			APR.treinar_em_fundo(self.pr, pause=self.yield_to_gui)
		elif RV.disponivel(self.pr) and APR.pronto(self.pr):
			am = RV.ler_amostra(self.pr) or {}
			# 2026-12-15: modelo novo (re-treino) = ronda nova só das zonas onde o aprendido perdeu
			if not am.get("aprendido") or am.get("modelo") != APR.ident(self.pr):
				with self.val_lock:
					RV.nova_ronda(self.pr)
		return RV.estado(self.pr)

	def recortes_voto_votar(self, body: dict) -> dict:
		"""``POST /api/recortes_voto/votar`` {pid, voto: letra | nível | "nenhum" | null}: uma linha em
		``recortes_voto.jsonl`` sob ``val_lock`` (o log não se toca); ``inversa`` = o mesmo POST com o voto anterior."""
		from src.interface import recortes_voto as RV
		pid = body.get("pid")
		if not isinstance(pid, str):
			return {"error": "pid é obrigatório", "_http": 400}
		voto = body.get("voto")
		if voto is not None and not isinstance(voto, str):
			return {"error": "voto inválido", "_http": 400}
		with self.val_lock:
			try:
				r = RV.votar(self.pr, pid, voto)
			except ValueError as e:
				return {"error": str(e), "_http": 400}
		r["inversa"] = {"url": "/api/recortes_voto/votar", "body": {"pid": pid, "voto": r["anterior"]}}
		self.emit("validacao_changed", {"pid": pid, "recortes_voto": True})
		return r

	def previsoes_json(self) -> dict:
		"""``GET /api/previsoes``: the labelled predictions report (:func:`src.encaixe.previsoes.report`) for the Diagnóstico,
		cached per (log size, file size). Derived from the log and ``previsoes.jsonl``; writes nothing."""
		from src.projeto import mesa
		from src.encaixe import previsoes as PV
		fp = PV.prev_path(self.pr)
		try:
			fsz = os.path.getsize(fp)
		except OSError:
			fsz = 0
		key = (self.version(), fsz, id(self.pr))
		c = self._prev_report
		if c is not None and c[0] == key:
			return c[1]
		t0 = time.perf_counter()
		st = {}
		tl = self.read(lambda: PV.timeline(self.pr))
		sigs = [x.hex() for x in mesa.last_anchor_index(self.pr)["sigs"]]
		lab = PV.label(PV.read_states(fp, st), tl, sigs)
		rep = PV.report(lab)
		rep["ficheiro"] = {"bytes": fsz, "linhas": st.get("linhas", 0), "partidas": st.get("partidas", 0),
						   "sem_base": st.get("sem_base", 0), "invalidas": st.get("invalidas", 0)}
		rep["ligado"] = self._prev_on
		rep["registo"] = dict(self.prev_stats)
		rep["segundos"] = round(time.perf_counter() - t0, 2)
		self._prev_report = (key, rep)
		return rep

	# ------------------------------------------------------------ speculative state (2026-12-01, ponto A)
	_SPEC_URL = re.compile(r"^/api/holes/(\d+)/(\d+)/(confirmar|rejeitar)$")
	_CARD_ACTIONS = ("place", "reject", "position_known")      # of ``POST /api/confirm``: what the other cards of the Montar ask

	@staticmethod
	def _spec_key(url: str, body: dict) -> str:
		"""Key of a speculated request: the URL and the body as the browser sends them (canonical JSON)."""
		return json.dumps([str(url), body if isinstance(body, dict) else None], sort_keys=True, ensure_ascii=False)

	def _spec_clear(self) -> None:
		with self._spec_cond:
			self._spec = {}
			self._spec_queue.clear()
			self._spec_cond.notify_all()

	def _spec_match(self, key: str) -> Optional[dict]:
		"""The finished speculation of ``key`` made on the current log version, or None (counted)."""
		with self._spec_cond:
			sp = self._spec.get(key)
		if sp is None or sp.get("estado") != "pronto":
			self.spec_stats["sem"] += 1
			return None
		if sp["versao"] != self.version():
			self.spec_stats["descartadas"] += 1
			return None
		return sp

	def especular(self, body: dict, wait_s: float = 0.0) -> dict:
		"""``POST /api/especular`` ``{url, body, saco?}``: compute in the background the state after this request (the
		buttons of the cards: ``/api/holes/{l}/{c}/confirmar|rejeitar`` and, since 2026-12-22, ``/api/confirm`` with an
		action of :data:`_CARD_ACTIONS`, nine out of ten cards since the places come from the picture) on the current log
		version, in memory (:class:`src.encaixe.especular.SpecProject`: nothing is written). Returns ``{estado, versao,
		montar?}``: ``pronto`` with the Montar of that state (as ``GET /api/montar?saco=`` would answer after the write,
		``versao`` = the version it was computed ON), ``a_calcular`` (waited ``wait_s`` s), ``sem`` (not a speculable
		request), ``descartado`` (a write came first) or ``erro``. A write discards every speculation
		(:meth:`_after_write`)."""
		url = str((body or {}).get("url") or "")
		req = (body or {}).get("body")
		m = self._SPEC_URL.match(url)
		card = url == "/api/confirm" and isinstance(req, dict) and req.get("acao") in self._CARD_ACTIONS
		if not (m or card) or not isinstance(req, dict) or not req.get("piece"):
			return {"estado": "sem", "motivo": "pedido não especulável"}
		saco = (body or {}).get("saco")
		try:
			saco = None if saco is None else int(saco)
		except (TypeError, ValueError):
			saco = None
		key = self._spec_key(url, req)
		ver = self.version()
		with self._spec_cond:
			sp = self._spec.get(key)
			if sp is None or sp["versao"] != ver or sp.get("saco") != saco or sp["estado"] == "erro":
				sp = {"versao": ver, "saco": saco, "estado": "a_calcular", "url": url, "body": req,
					  "hole": None if card else (int(m.group(1)), int(m.group(2)), m.group(3) == "confirmar")}
				self._spec[key] = sp
				self._spec_queue.append(key)
				self._spec_cond.notify_all()
				self._spec_start()
			if wait_s > 0:
				self._spec_cond.wait_for(lambda: self._spec.get(key) is not sp or sp["estado"] != "a_calcular" or self.closing,
										 timeout=wait_s)
			cur = self._spec.get(key)
		if cur is not sp:
			return {"estado": "descartado", "versao": sp["versao"]}
		out = {"estado": sp["estado"], "versao": sp["versao"]}
		if sp["estado"] == "pronto":
			out["montar"] = sp["montar"]
			out["segundos"] = sp["segundos"]
		elif sp["estado"] == "erro":
			out["erro"] = sp.get("erro")
		return out

	# ------------------------------------------------------------ list redone with new rules (2026-12-16)
	def _relista_start(self) -> bool:
		"""``fetch.json`` made with other rules (:func:`src.encaixe.query.regras_assinatura`, e.g. after a ``git pull``): redo
		the whole list in the background. Before, the first write after the pull did it inside the click, under the
		write lock: a «Guardar» of the recorte took 239 s (2026-12-16 05:03, «a guardar…» until a refresh). The pass
		computes on a speculative copy (:class:`src.encaixe.especular.SpecProject`) outside every lock, then, under the lock,
		writes the list and re-queries incrementally the pieces / cells of the writes that came meanwhile. Returns
		True when a pass was started."""
		from src.encaixe.query import load_fetch, regras_assinatura
		try:
			if not os.path.exists(self.pr.p("fetch.json")):
				return False                  # no list yet: the first import / CLI query makes it whole
			if load_fetch(self.pr).get("regras") == regras_assinatura(self.pr):
				return False
		except Exception:  # noqa: BLE001 - a broken fetch.json is redone by the next import / CLI query
			return False
		with self._relista_lock:
			th = self._relista_thread
			if th is not None and th.is_alive():
				return False
			th = threading.Thread(target=self._relista_worker, name="lista-regras", daemon=True)
			self._relista_thread = th
			th.start()
		return True

	def _relista_worker(self) -> None:
		from src.projeto import confirm as CF
		from src.encaixe.especular import SpecProject
		from src.encaixe.query import load_fetch, regras_assinatura, run_query, write_fetch
		alog = activity.get("consulta")
		try:
			t0 = time.perf_counter()
			alog.info("lista de sugestões: regras novas, a refazer a lista inteira em fundo (pode demorar alguns minutos)")
			with self.wlock:
				self.sync_locked()
				base = self.pr
				n0 = len(base.events())
				sp = SpecProject(base)
			run_query(sp, use_image=self.use_image)
			res = sp.spec_fetch or {}
			if self.closing or self._qstop or not res:
				return
			with self.wlock:
				self.sync_locked()
				pr = self.pr
				if load_fetch(pr).get("regras") == regras_assinatura(pr):
					return                        # an import (full query) did it meanwhile
				if res.get("regras") != regras_assinatura(pr):
					return                        # the rules changed again (another pull): the next start redoes it
				before = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
				write_fetch(pr, res["entries"], res.get("rest") or [], res.get("notes") or [], res.get("suprimidas") or [],
							regras=res["regras"])
				pr.fetch_listed(res["entries"])
				pr.save()
				novos = pr.events()[n0:]
				pieces, cells = set(), set()
				for ev in novos:
					if ev.get("action") in ("fetch_listed", "report", "report_edited", "report_closed", "report_reopened",
											"report_deleted", "report_restored"):
						continue
					for k in ("piece", "a", "b"):
						if isinstance(ev.get(k), str) and ev[k] in pr.pieces:
							pieces.add(ev[k])
					for k in ("pieces", "membros"):
						for x in ev.get(k) or []:
							if isinstance(x, str) and x in pr.pieces:
								pieces.add(x)
					for k in ("cell", "to_cell", "from_cell"):
						c = ev.get(k)
						if isinstance(c, (list, tuple)) and len(c) == 2:
							cells |= CF._around(pr, tuple(c))
				for pid in pieces:
					c = pr.piece(pid).celula
					if c is not None:
						cells |= CF._around(pr, tuple(c))
				if pieces or cells:
					run_query(pr, only_cells=cells, only_pieces={p for p in pieces if p in pr.pieces}, use_image=self.use_image)
				self._after_write(before, [])
			alog.info(f"lista de sugestões refeita com as regras novas em {time.perf_counter() - t0:.0f} s"
					  + (f" ({len(pieces)} peças e {len(cells)} lugares mudados entretanto, refeitos)" if pieces or cells else ""))
		except Exception as e:  # noqa: BLE001 - the old list stays; the next start tries again
			alog.warning(f"lista de sugestões não refeita: {type(e).__name__}: {e}")
			self.log(traceback.format_exc())

	def _spec_start(self) -> None:
		th = self._spec_thread
		if th is None or not th.is_alive():
			th = threading.Thread(target=self._spec_worker, name="especular", daemon=True)
			self._spec_thread = th
			th.start()

	def _spec_worker(self) -> None:
		while True:
			with self._spec_cond:
				self._spec_cond.wait_for(lambda: self._spec_queue or self.closing or self._qstop, timeout=60.0)
				if self.closing or self._qstop:
					return
				if not self._spec_queue:
					continue
				key = self._spec_queue.popleft()
				sp = self._spec.get(key)
			if sp is None or sp["estado"] != "a_calcular":
				continue
			self._fg_spec = True
			try:
				res = self._spec_compute(sp)
			except _SpecAbort:
				res = None
			except Exception as e:  # noqa: BLE001 - a speculation never breaks anything: the click falls back to the normal path
				res = {"estado": "erro", "erro": f"{type(e).__name__}: {e}"}
				activity.get("erro").warning(f"especulação falhou ({sp['url']}): {res['erro']}")
			finally:
				with self._fg_cond:
					self._fg_spec = False
					self._fg_cond.notify_all()
			with self._spec_cond:
				if self._spec.get(key) is sp:
					if res is None:
						self._spec.pop(key, None)
					else:
						sp.update(res)
				self._spec_cond.notify_all()

	def _spec_compute(self, sp: dict) -> dict:
		"""One speculation (worker thread, outside every lock): copy the model while no write runs (seqlock), apply the
		request with :meth:`_hole_apply` / :meth:`_card_apply` on the copy, register the newly placed pieces in memory (the rule of
		:meth:`_refresh_render_assets`), rank the holes on a view of the fit cache and build the Montar with
		:class:`_SpecGui`. Aborts (:class:`_SpecAbort`) as soon as the log version moves."""
		from src.encaixe import fit as F
		from src.desenho import render
		from src.encaixe.especular import SPEC_VERSION, SpecProject, cache_view
		t0 = time.perf_counter()
		ver = sp["versao"]

		def check():
			if self.version() != ver or self.closing:
				raise _SpecAbort()
			self.yield_to_gui(spec=True)

		hj = self.holes_json(wait=False)
		if hj.get("a_calcular") or hj.get("erro") or hj.get("versao") != ver:
			return {"estado": "erro", "erro": "sem ranking dos buracos desta versão"}
		ok, got = self.seq_read(lambda: (self.version(), SpecProject(self.pr), dict(self.placements())))
		if not ok or got[0] != ver:
			raise _SpecAbort()
		_, spr, pl0 = got
		check()
		before = {p.id: (p.estado, p.celula) for p in spr.pieces.values()}
		base_cache = self._fit_cache()
		cache = spr.fit_cache = cache_view(base_cache, spr)
		if sp["hole"] is None:
			r = self._card_apply(spr, sp["body"])
		else:
			l, c, sim = sp["hole"]
			hrow = next((x for x in hj.get("buracos", []) if x["cell"] == [l, c]), None)
			h = (dict(hrow, buraco=True, parcial=False) if hrow is not None else {"cell": [l, c], "buraco": False, "a_calcular": False})
			r, _meta = self._hole_apply(spr, h, l, c, sp["body"], sim)
		if "error" in r:
			return {"estado": "erro", "erro": r["error"]}
		check()
		# placements as the real write leaves them (Gui._refresh_render_assets): the newly placed pieces registered
		pl = {pid: e for pid, e in pl0.items() if pid in spr.pieces and e.get("key") == render._entry_key(spr, pid)}
		image = bool(render.REGISTER_IMAGE)
		art = (self._art or None) if image else None
		for p in spr.pieces.values():
			if p.estado == "colocada" and before.get(p.id) != (p.estado, p.celula):
				e = render.register_piece(spr, p.id, art=art, image=art is not None)
				if "error" not in e:
					e["key"] = render._entry_key(spr, p.id)
					e["image_used"] = art is not None
					e["regra"] = render.register_rule()
					pl[p.id] = json.loads(json.dumps(e, ensure_ascii=False, default=render._json_default))
		check()
		t1 = time.perf_counter()
		rk = F.rank_all(spr, calib=base_cache.calib, cache=cache, pause=check)
		holes = self._holes_payload(rk, (SPEC_VERSION, id(spr)), time.perf_counter() - t1)
		check()
		g = _SpecGui(self, spr, holes, spr.spec_fetch if spr.spec_fetch is not None else self.fetch(), pl)
		montar = g.montar_json(sp.get("saco"))
		check()
		self.spec_stats["calculadas"] += 1
		return {"estado": "pronto", "holes": holes, "montar": montar, "segundos": round(time.perf_counter() - t0, 2),
				"eventos": spr.spec_events()}


	def _refresh_render_assets(self, pids: list) -> None:
		"""Cleaned crop + fine registration of newly placed pieces with the current rule (:data:`src.desenho.render.REGISTER_IMAGE`,
		the same as every other path; the image only when the rule says so and the art loads), written to
		``render/clean/`` and ``render/placements.json`` (as :func:`src.desenho.render.register_all` would, without its global
		relaxation pass)."""
		from src.desenho import render
		image = bool(render.REGISTER_IMAGE)
		try:
			if self._art is None and self.use_image and image:
				from src.imagem.locate import CellArt
				self._art = CellArt.load(self.pr.profile, REPO)
		except Exception as e:  # noqa: BLE001 - registration falls back to the corners
			self.log(f"[servidor] arte indisponível para o registo: {e}")
			self._art = False
		art = (self._art or None) if image else None
		d = render.load_placements(self.pr)
		for pid in pids:
			self.ready.forget(pid)                 # its clean crop is rewritten (the key would move on anyway)
			p = self.pr.piece(pid)
			if p.estado != "colocada":
				continue
			try:
				rgba = self.pr.crop_rgba(pid)
				if rgba is not None:
					out = render.clean_crop(rgba, render.piece_background_lab(self.pr, pid), render._scan_mmpp(self.pr, p.scan_id))
					render.save_png(self.pr.p("render", "clean", f"{pid}.png"), out)
				r = render.register_piece(self.pr, pid, art=art, image=art is not None)
				if "error" not in r:
					# the key carries the current rule even when the art failed to load (corners): the rule is the
					# same everywhere, the image step is only skipped
					r["key"] = render._entry_key(self.pr, pid)
					r["image_used"] = art is not None
					r["regra"] = render.register_rule()
					d["placements"][pid] = r
			except Exception as e:  # noqa: BLE001 - the board still renders with the on-the-fly fallback
				self.log(f"[servidor] registo de {pid} falhou: {e}")
		d["log_len"] = render._log_len(self.pr)
		render.save_placements(self.pr, d)
		# the full-board raster may have patched these cells in between (a GET while this ran, outside the write lock)
		# with the on-the-fly pose: re-patch them on the next request (DETALHE.md §8)
		with self.rlock:
			b = self._board
			if b is not None:
				cols = self.pr.profile.cols
				b["ver"] = None
				for pid in pids:
					cel = self.pr.piece(pid).celula
					if cel is not None and b.get("snap") is not None:
						b["snap"][(cel[0] - 1) * cols + cel[1] - 1] = None

	def _start_fill(self, then_holes: bool = False) -> bool:
		"""P-b (2026-11-15, decision of Tiago; DETALHE.md §13.9): permanent check of ``render/placements.json`` at the
		start-up. Placed pieces without a valid entry (:func:`src.desenho.render.missing_placements`: none, another key or rule,
		an old file format) are a warning (activity + preparation log) and are registered in a background thread
		(:meth:`_fill_placements`); ``/api/status.placements`` follows it. ``then_holes``: that thread starts the hole
		ranking when it ends. Returns True when a fill was started."""
		from src.desenho import render
		try:
			miss = self.read(lambda: render.missing_placements(self.pr))
		except Exception as e:  # noqa: BLE001 - informative; the board still draws the on-the-fly pose
			self._prep(f"ERRO ao verificar render/placements.json: {type(e).__name__}: {e}")
			return False
		self.pl_info.update(em_falta_no_arranque=len(miss), em_falta=len(miss))
		if not miss:
			return False
		msg = (f"{len(miss)} peças colocadas sem registo em render/placements.json: a completar em fundo "
			   f"(regra {render.register_rule()})")
		activity.get("arranque").warning(msg)
		self.prep_log.append(msg)
		self.pl_info["a_preencher"] = True

		def run():
			try:
				self._fill_placements()
			finally:
				if then_holes:
					self.holes_json(wait=False)
		th = threading.Thread(target=run, name="registo-em-falta", daemon=True)
		self._pl_thread = th
		th.start()
		return True

	def wait_placements(self, timeout: Optional[float] = None) -> None:
		"""Wait for the start-up fill of ``render/placements.json`` (tests, measurements)."""
		th = self._pl_thread
		if th is not None and th is not threading.current_thread():
			th.join(timeout)

	def _fill_placements(self) -> dict:
		"""Register the placed pieces missing from ``render/placements.json`` (:func:`src.desenho.render.register_missing`) and
		write the file once per pass (:func:`src.desenho.render.commit_placements`).

		The computation runs outside the write lock and yields to the GUI (:meth:`yield_to_gui`, between pieces), after
		waiting for no write to run (the pattern of :meth:`_compute_holes`); only the commit is under the write lock:
		the file is read again, and an entry is kept only if its key and :func:`src.desenho.render.entry_token` (contour, crop)
		are still the ones it was computed from; what a write changed meanwhile is computed again in the next pass (at
		most :data:`PL_FILL_PASSES`). After a commit that changes no drawn pose (the current rule: the entries are the
		pose the board already drew on the fly) the full board keeps its image; a changed pose re-patches its cell.
		Returns :attr:`pl_info`."""
		from src.desenho import render
		info = self.pl_info
		t0 = time.time()
		info["a_preencher"] = True
		try:
			for _ in range(PL_FILL_PASSES):
				if self.closing:
					break
				s0 = self.wlock.wait_even(WRITE_WAIT_S)
				if s0 % 2:
					continue
				pr = self.pr
				miss = self.read(lambda: render.missing_placements(pr))
				if info["em_falta_no_arranque"] is None:
					info["em_falta_no_arranque"] = len(miss)
				miss = [pid for pid in miss if pid not in info["sem_registo"]]
				if not miss:
					break
				info["passagens"] += 1
				r = render.register_missing(pr, miss, pause=self.yield_to_gui)
				with self.wlock:
					if self.pr is not pr:                 # re-opened by an outside change: computed again
						continue
					c = render.commit_placements(pr, r["entries"], r["tokens"])
					self._placements = None
					if c["gravou"]:
						info["gravacoes"] += 1
						self._board_after_fill(c["pose_mudou"])
				info["preenchidas"] += c["gravadas"]
				info["descartadas"] += len(c["descartadas"])
				info["sem_registo"] = sorted(set(info["sem_registo"]) | set(r["errors"]))
				activity.get("cache").info(
					f"registo em falta: {c['gravadas']} entradas gravadas, {len(c['descartadas'])} descartadas (uma escrita "
					f"pelo meio), {len(r['errors'])} sem registo, {len(c['pose_mudou'])} poses mudadas")
				if not c["descartadas"]:
					break
		except Exception as e:  # noqa: BLE001 - informative: the board still draws the on-the-fly pose
			self.log(f"[servidor] registo em falta não completado: {type(e).__name__}: {e}")
			self.log(traceback.format_exc())
		finally:
			try:
				info["em_falta"] = len(render.missing_placements(self.pr))
			except Exception:  # noqa: BLE001
				pass
			info["a_preencher"] = False
			info["segundos"] = round(time.time() - t0, 2)
			activity.get("arranque").info(f"registo em falta: {info['preenchidas']} preenchidas em {info['segundos']} s, "
										  f"{info['em_falta']} ainda em falta, {info['gravacoes']} gravações do ficheiro")
		return info

	def _board_after_fill(self, moved: list) -> None:
		"""After a commit of :meth:`_fill_placements` (caller holds the write lock): the in-memory raster is compared with
		the snapshot that now includes the placement entries (:meth:`_raster_snapshot`). If a cell differs (a pose that
		changed, ``moved``, or an entry that did not exist: a piece the raster had not drawn, 2026-11-25) the next
		full-board request re-patches it."""
		with self.rlock:
			b = self._board
			if b is None:
				return
			snap = self._raster_snapshot()
			if b.get("snap") is None or len(b["snap"]) != len(snap) or any(x != y for x, y in zip(b["snap"], snap)):
				b["ver"] = None                    # _base compares the snapshots cell by cell and patches / recomposes

	def _log_size(self) -> int:
		try:
			return os.path.getsize(self.pr.log_path)
		except OSError:
			return 0

	def _written_since(self, offset: int) -> list:
		"""Summary of the events appended to the log after byte ``offset`` (``escritos`` of a write: the GUI builds
		its «desfazer» from them): ``[{action, t, piece, cell, origin, pair}]``."""
		out = []
		try:
			with open(self.pr.log_path, "rb") as f:
				f.seek(offset)
				for line in f.read().decode("utf-8").splitlines():
					if line.strip():
						ev = json.loads(line)
						out.append({k: ev.get(k) for k in ("action", "t", "piece", "cell", "origin", "pair")})
		except (OSError, ValueError):
			pass
		return out

	def note_rejection(self, body: dict) -> dict:
		"""``POST /api/confirm`` ``acao: reject_reason`` ``{rejeicoes: [{piece, cell, origin, pair, t}], motivo}``: one
		informative ``rejection_noted`` per rejection (ESPEC §4.2). No re-query, no board change."""
		from src.projeto.state import REJECTION_MOTIVES
		motivo = str(body.get("motivo") or "")
		rs = body.get("rejeicoes") or []
		if motivo not in REJECTION_MOTIVES:
			return {"error": f"motivo inválido {motivo!r}"}
		if not isinstance(rs, list) or not rs:
			return {"error": "falta a rejeição"}
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			off = self._log_size()
			for r in rs:
				pid = r.get("piece")
				if not pid and r.get("pair") in self.pr.pairs:
					pid = self.pr.pairs[r["pair"]].a
				self.pr.note_rejection(pid, motivo, cell=r.get("cell"), origin=r.get("origin"), pair=r.get("pair"),
									   ref_t=r.get("t"))
			self.pr.save()
			self._known_stat = self._log_stat()
			return {"ok": True, "escritos": self._written_since(off)}
		finally:
			self.wlock.release()

	def _card_apply(self, pr, body: dict) -> dict:
		"""The write of a :data:`_CARD_ACTIONS` action of :meth:`confirm` on project ``pr`` (the live one under the write
		lock, or a speculative copy): :func:`src.projeto.confirm.confirm`'s result, or ``{'error'}``."""
		from src.projeto.confirm import confirm
		acao, pid, cell, th = body.get("acao"), body.get("piece"), body.get("cell"), body.get("theta_deg")
		th = None if th is None else float(th)
		if pid not in pr.pieces:
			return {"error": f"peça desconhecida {pid}"}
		if acao == "reject":
			return confirm(pr, pid, reject=True, use_image=self.use_image)
		if not cell:
			return {"error": "falta a célula"}
		if acao == "position_known":
			return confirm(pr, pid, position_known=cell, origin=body.get("origin"), theta_deg=th, use_image=self.use_image)
		# the user's rotation wins over the list's only for a placement by hand («Rodar», F2, P10b)
		return confirm(pr, pid, cell=cell, origin=body.get("origin"), theta_deg=th,
					   theta_force=th is not None and body.get("origin") == "manual",
					   reposicao=bool(body.get("reposicao")), use_image=self.use_image)

	def confirm(self, body: dict, anchor_meta: Optional[dict] = None, leitura: Optional[dict] = None) -> dict:
		"""Apply one action of the GUI (see ``POST /api/confirm``). ``anchor_meta``: only from :meth:`grupo_fixar`
		(the anchor's ``confianca`` / ``rot_fonte`` / ``vizinhas``, decided here, never by the request body).
		``leitura``: only from :meth:`_run_reler` (the new segmentation of the sheet of ``acao: reler``)."""
		from src.projeto.confirm import _around, confirm
		acao = str(body.get("acao") or "")
		pid = body.get("piece")
		cell = body.get("cell")
		if acao == "reject_reason":
			return self.note_rejection(body)
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			pr = self.pr
			before = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			if pid is not None and pid not in pr.pieces:
				return {"error": f"peça desconhecida {pid}"}
			kw = {"use_image": self.use_image}
			t0 = time.time()
			off = self._log_size()
			modo = None
			inversa = None
			th = body.get("theta_deg")
			th = None if th is None else float(th)
			spec = None
			if acao in self._CARD_ACTIONS:
				spec = self._spec_match(self._spec_key("/api/confirm", body))
				r = self._card_apply(pr, body)
			elif acao == "por_mao":
				# «Pôr uma peça à mão» (F2, decision g of 2026-11-14): ``place`` only with a placed neighbour (with a shape);
				# without one the piece stays «por confirmar» (``position_known``), no mould, not counted in the progress
				if not cell:
					return {"error": "falta a célula"}
				cl = (int(cell[0]), int(cell[1]))
				other = [q.id for q in pr.pieces.values() if q.estado == "posicao_conhecida" and q.celula == cl and q.id != pid]
				if other:
					return {"error": f"este lugar já tem outra peça por confirmar ({other[0]}): tira-a primeiro"}
				if self.placed_neighbours_with_shape(*cl):
					modo = "colocada"
					r = confirm(pr, pid, cell=cl, origin="manual", theta_deg=th, theta_force=th is not None, **kw)
				else:
					modo = "por_confirmar"
					r = confirm(pr, pid, position_known=cl, origin="manual", theta_deg=th, **kw)
			elif acao == "anchor":
				sec, c0 = body.get("section"), cell or body.get("cell0")
				if not sec or not c0:
					return {"error": "falta o grupo ou a célula do «É aqui»"}
				rot, mir = int(body.get("rot") or 0), bool(body.get("mirror"))
				if anchor_meta is None and body.get("desfaz") is True:
					# the undo of «Tirar o grupo inteiro do lugar» (M3, decision of Tiago 2026-11-19)
					anchor_meta = undo_anchor_meta(pr.events(), sec, int(c0[0]), int(c0[1]), rot, mir)
				r = confirm(pr, anchor=(sec, int(c0[0]), int(c0[1])), rot=rot, mirror=mir, anchor_meta=anchor_meta, **kw)
			elif acao == "unanchor":
				if not body.get("section"):
					return {"error": "falta a secção"}
				r = confirm(pr, unanchor=body["section"], desfaz=body.get("desfaz") is True, **kw)
			elif acao == "grupo":
				# F4b (ronda 2026-12-01): «Tenho assim» / «Está diferente» / «Não tenho» and their undos
				g = body.get("grupo")
				if not isinstance(g, dict):
					return {"error": "falta o pedido do grupo"}
				r = confirm(pr, grupo=g, **kw)
				if "error" not in r:
					inversa = {"url": "/api/confirm", "body": r["grupo"]["inversa"]}
			elif acao == "rodar":
				# «Está no lugar certo, mas rodada» (R0038, ronda 2026-12-01 tarde): θ + graus na mesma célula, desfazível
				try:
					g = int(body.get("graus"))
				except (TypeError, ValueError):
					return {"error": "falta a rotação (90, 180 ou 270)"}
				r = confirm(pr, pid, rotate=g, nota=str(body.get("nota") or ""), **kw)
				if "error" not in r:
					inversa = {"url": "/api/confirm", "body": {"acao": "rodar_desfazer", "piece": pid}}
			elif acao == "rodar_desfazer":
				ultimo = next((e for e in reversed(pr.events()) if e["action"] == "piece_rotated" and e.get("piece") == pid
							   and not e.get("desfaz")), None)
				r = confirm(pr, pid, unrotate=True, **kw)
				if "error" not in r and ultimo is not None:
					inversa = {"url": "/api/confirm", "body": {"acao": "rodar", "piece": pid, "graus": int(ultimo.get("graus") or 180)}}
			elif acao == "discard":
				r = confirm(pr, pid, discard=True, reason=str(body.get("reason") or "gui"), **kw)
			elif acao == "undiscard":
				r = confirm(pr, pid, undiscard=True, **kw)                # «Desfazer» de «Descartar» (GUI nova, F3)
			elif acao == "unplace" and body.get("desfaz"):
				r = confirm(pr, pid, unplace=True, desfaz=True, **kw)     # «desfazer» de «Encaixa» (GUI nova)
			elif acao == "unplace" and body.get("tirar"):
				r = confirm(pr, pid, unplace=True, **kw)                  # «Tirar do lugar» (GUI nova F2): neutro, com o par
			elif acao == "unplace":
				r = self._unplace(pid, _around)
			elif acao == "position_clear":
				r = confirm(pr, pid, clear_position=True, desfaz=bool(body.get("desfaz")), **kw)   # «desfazer» de «Guardei à parte»
			elif acao == "undo_reject":
				rs = body.get("rejeicoes")
				if not isinstance(rs, list) or not rs:
					return {"error": "falta a lista de rejeições a desfazer"}
				r = confirm(pr, undo_reject=rs, **kw)
				if "error" not in r and all(isinstance(x, dict) for x in rs):
					# 2026-11-30 («Anular» no Diagnóstico): o desfazer volta a gravar a rejeição original; um par
					# (F6 passo 1) volta a ser rejeitado (``pair_rejected``)
					inversa = {"url": "/api/confirm", "body": {"acao": "redo_reject", "rejeicoes": [
						({"pair": x["pair"]} if x.get("pair") else
						 {"piece": x.get("piece"), "cell": x.get("cell"), "origin": x.get("origin")}) for x in rs]}}
			elif acao == "redo_reject":
				rs = body.get("rejeicoes")
				if not isinstance(rs, list) or not rs or not all(isinstance(x, dict) for x in rs):
					return {"error": "falta a lista de rejeições a repor"}
				r = confirm(pr, redo_reject=rs, **kw)
				if "error" not in r:
					inversa = {"url": "/api/confirm", "body": {"acao": "undo_reject", "rejeicoes": [
						({"pair": x["pair"]} if x.get("pair") else
						 {"piece": x.get("piece"), "cell": x.get("cell"), "origin": x.get("origin")}) for x in rs]}}
			elif acao == "relot":
				r, inversa = self._relot(pr, body)
			elif acao in ("apagar_importacao", "repor_importacao"):
				r, inversa = self._apagar_importacao(pr, body, acao)
			elif acao in ("reler", "reler_desfazer"):
				r, inversa = self._reler(pr, body, acao, leitura)
			elif acao in TESTE_ACTIONS:
				r = self._teste(pr, acao, body, kw)
			elif acao in HINT_ACTIONS:
				try:
					hc = (int(cell[0]), int(cell[1]))
				except (TypeError, ValueError, IndexError):
					return {"error": "falta a célula"}
				if not pr.profile.in_grid(*hc):
					return {"error": f"célula {hc} fora da grelha"}
				r = confirm(pr, **{HINT_ACTIONS[acao]: [hc]}, **kw)
			else:
				return {"error": f"ação desconhecida {acao!r}"}
			if "error" in r:
				self._known_stat = self._log_stat()
				return {"error": r["error"]}
			# newly placed pieces and placed pieces whose pose changed: re-clean and re-register
			now = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			placed = [p.id for p in pr.pieces.values() if p.estado == "colocada"
					  and before[(p.celula[0] - 1) * pr.profile.cols + p.celula[1] - 1]
					  != now[(p.celula[0] - 1) * pr.profile.cols + p.celula[1] - 1]]
			extra = self._after_write(before, placed, spec=spec)
			if acao == "unanchor":
				# 2026-11-29 (item b, Q10 a inverted): «Tirar o grupo inteiro do lugar» puts the group back in the list;
				# the ``oculto`` line keeps a group with a likely place from coming back by itself (F4b a)
				from src.projeto import mesa as ME
				ME.write_hidden(pr, body.get("section"), wlock=self.wlock, require_shown=False)
			if acao in ("anchor", "unanchor"):
				self.emit("grupos_changed", {"grupo": body.get("section"), "acao": acao})
			if acao == "grupo":
				self._gcards = None
				extra["grupo"] = {k: v for k, v in r["grupo"].items() if k != "inversa"}
				self.emit("grupos_changed", {"grupo": r["grupo"].get("gid"), "acao": "grupo",
											 "resposta": (body.get("grupo") or {}).get("acao")})
			if acao in HINT_ACTIONS:
				# the hatch may stay the same (photo -> user): tell the clients the cell changed anyway
				if list(hc) not in extra["celulas_mudadas"]:
					extra["celulas_mudadas"].append(list(hc))
					self.emit("board_changed", {"versao": self.version(), "celulas": [list(hc)]})
				extra["celula"] = self.cell_json(*hc)
				extra["vizinhas"] = extra["celula"]["vizinhas"]
			if modo:
				extra["modo"] = modo
			if inversa is not None:
				extra["inversa"] = inversa
			if acao == "relot":
				extra["numeros"] = r.get("numeros")
			if acao in ("apagar_importacao", "repor_importacao"):
				extra["pecas"] = r.get("pieces")
				self._emit_queue()
				self.emit("grupos_changed", {"grupo": None, "acao": acao})
			if acao in ("reler", "reler_desfazer"):
				extra["releitura"] = r["releitura"]
				self._emit_queue()
				self.emit("grupos_changed", {"grupo": None, "acao": acao})
				# ``externo``: every card image is asked again (their addresses do not follow the log version)
				self.emit("board_changed", {"versao": self.version(), "celulas": r["celulas"], "externo": True})
				# 2026-12-23: the thumbnails of «Peças» follow the counter of each piece, not ``externo``: without this they
				# stayed the old ones until the page was reloaded
				self.emit("piece_changed", {"pieces": r["pecas"]})
			if acao in TESTE_ACTIONS:
				extra["inversa"] = r.get("inversa")
				self.emit("testes_changed", {"conjunto": body.get("conjunto"), "celula": cell})
			return {"ok": True, "mensagens": r.get("messages", []), "invariantes": r.get("invariants", []),
					"n_propostas": len([e for e in r.get("entries", []) if e.get("piece")]),
					"segundos": round(time.time() - t0, 2), "escritos": self._written_since(off), **extra}
		finally:
			self.wlock.release()

	def relot_preview(self, scan: str, lote) -> dict:
		"""``GET /api/relot/previsao?scan=S&lote=N`` («Mudar de saco», 2026-11-30): what the move would do, without
		writing (:meth:`src.projeto.state.Project.lote_plan`): ``{scan, n_pecas, lote_atual, lote_novo, igual, numeros: {pid:
		[n0, n1]}, sacos}`` or ``{error}``. Only sheets of loose pieces (``kind`` soltas, with a bag) can move."""
		pr = self.pr
		sc = pr.model.scans.get(str(scan))
		if sc is None:
			return {"error": f"folha desconhecida {scan}"}
		if (sc.get("kind") or "soltas") != "soltas" or sc.get("lote") is None:
			return {"error": "esta folha não é de um saco (peças do legado)"}
		try:
			lote = int(lote)
		except (TypeError, ValueError):
			return {"error": "saco inválido"}
		if lote < 1:
			return {"error": "o saco tem de ser 1 ou mais"}
		try:
			_sids, lt, nums = pr.lote_plan([str(scan)], lote)
		except ValueError as e:
			return {"error": str(e)}
		pcs = sorted((p for p in pr.pieces.values() if p.scan_id == str(scan)), key=lambda q: (q.n_no_lote or 0, q.id))
		return {"scan": str(scan), "n_pecas": len(pcs), "lote_atual": sc.get("lote"), "lote_novo": lt,
				# the same bag is still a change when the numbers change (2026-12-16: a deleted import freed nº 1–51 of
				# saco 18 and the sheet imported again kept nº 52–102)
				"igual": lt == sc.get("lote") and all(nums.get(p.id) == p.n_no_lote for p in pcs),
				"numeros": {p.id: [p.n_no_lote, nums.get(p.id)] for p in pcs},
				"sacos": sorted({int(x.get("lote")) for x in pr.model.scans.values() if x.get("lote") is not None})}

	def _relot(self, pr, body: dict):
		"""``acao: relot`` of ``POST /api/confirm`` {scans, lote, numeros?} (under ``wlock``): :func:`src.projeto.confirm.relot`
		(the CLI's ``--relot``) and the inverse request: the old bag with the old numbers (``numeros``, because a
		renumbering back does not give them in general; ``privado/decisoes.md`` 2026-11-30). Returns ``(r, inversa)``."""
		from src.projeto.confirm import relot
		sids = body.get("scans")
		if isinstance(sids, str):
			sids = [sids]
		if not isinstance(sids, list) or not sids:
			return {"error": "falta a folha"}, None
		sids = [str(x) for x in sids]
		try:
			lote = int(body.get("lote"))
		except (TypeError, ValueError):
			return {"error": "saco inválido"}, None
		if lote < 1:
			return {"error": "o saco tem de ser 1 ou mais"}, None
		olds = set()
		for sid in sids:
			sc = pr.model.scans.get(sid)
			if sc is None:
				return {"error": f"folha desconhecida {sid}"}, None
			if (sc.get("kind") or "soltas") != "soltas" or sc.get("lote") is None:
				return {"error": "esta folha não é de um saco (peças do legado)"}, None
			olds.add(sc.get("lote"))
		if len(olds) != 1:
			return {"error": "as folhas estão em sacos diferentes"}, None
		old_lote = olds.pop()
		nums = body.get("numeros")
		if nums is not None and not isinstance(nums, dict):
			return {"error": "numeros deve ser um objeto {peça: nº}"}, None
		old_n = {p.id: p.n_no_lote for p in pr.pieces.values() if p.scan_id in set(sids)}
		rr = relot(pr, sids, lote, numbers=nums)
		if "error" in rr:
			return rr, None
		msgs = [f"{pid}: saco {v[0]} nº {v[1]} -> saco {v[2]} nº {v[3]}" for pid, v in rr["numbers"].items()]
		msgs += [f"AVISO: {e}" for e in rr.get("overlay_errors") or []]
		inv = {"url": "/api/confirm", "body": {"acao": "relot", "scans": sids, "lote": old_lote, "numeros": old_n}}
		activity.get("evento").info(f"mudar de saco: {', '.join(sids)} {old_lote} -> {lote} ({len(old_n)} peças)")
		return {"messages": msgs, "invariants": rr.get("invariants") or [], "entries": [],
				"numeros": {pid: [v[1], v[3]] for pid, v in rr["numbers"].items()}}, inv

	def rejeicoes_json(self) -> dict:
		"""``GET /api/rejeicoes`` (Diagnóstico › Rejeições e acertos, 2026-11-30): the active rejections
		(:func:`src.interface.diagnostico.rejeicoes`) and, since the F6 passo 1, the rejected loose-piece pairs (``pares``,
		:func:`src.interface.diagnostico.pares_rejeitados`), cached by the log version (read only). The ``alta`` counter comes from
		``GET /api/holes/alta``."""
		from src.interface import diagnostico as DG
		ver = self.version()
		c = getattr(self, "_rejeicoes", None)
		if c is None or c[0] != ver:
			pr = self.pr
			evs = pr.events()
			c = (ver, DG.rejeicoes(evs, set(pr.model.rejections), pr.pieces), DG.pares_rejeitados(evs, pr.pairs, pr.pieces))
			self._rejeicoes = c
		return {"versao": ver, "rejeicoes": c[1], "n": len(c[1]), "pares": c[2], "n_pares": len(c[2])}

	def add_report(self, body: dict) -> dict:
		"""``POST /api/report``: save a capture of what is on screen and append the report.

		The log grows by an informative event only, so ``_known_stat`` is refreshed here and no board / fetch
		cache is invalidated (no ``board_changed`` / ``fetch_changed``); the suspects are re-joined with the
		reports (``report_aberto``) and ``suspeitas_changed`` is emitted (:meth:`_reports_changed`)."""
		from src.projeto import reports
		piece, cell = body.get("piece"), body.get("cell")
		if piece is not None and piece not in self.pr.pieces:
			return {"error": f"peça desconhecida {piece}"}
		if cell is not None:
			try:
				cell = (int(cell[0]), int(cell[1]))
			except (TypeError, ValueError, IndexError):
				return {"error": "célula inválida"}
			if not self.pr.profile.in_grid(*cell):
				return {"error": f"célula {cell} fora da grelha"}
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			self.sync_locked()
			kb = (self.version(), id(self.pr))
			rows = reports.read_reports(self.pr)
			# 2026-12-15 (R0040/R0041): a repeat of an open report (two clicks while the server was busy) joins the open
			# one, without a new capture (reports.add_report merges the text and answers ``duplicado``)
			if reports.open_duplicate(rows, tipo=str(body.get("tipo") or ""), piece=piece, cell=cell) is not None:
				rep = reports.add_report(self.pr, tipo=str(body.get("tipo") or ""), texto=str(body.get("texto") or ""),
										 piece=piece, cell=cell, vista=body.get("vista"))
				self._known_stat = self._log_stat()
				if "error" not in rep:
					self.emit("report_edited", {"id": rep["id"]})
					self._reports_changed(kb)
				return rep
			rid = reports.next_report_id(rows)
			data, ext = None, "jpg"
			try:
				if cell:
					data = self.read(lambda: self.zoom_jpg(cell[0], cell[1], "both"))
				elif piece:
					data, ext = self.read(lambda: self.piece_png(piece, "scan", 400))[0], "png"
			except Exception as e:  # noqa: BLE001 - the report is worth more than its capture
				self.log(f"[servidor] captura do relatório falhou: {e}")
				data = None
			cap = None
			if data:
				os.makedirs(self.pr.p("reports"), exist_ok=True)
				cap = f"reports/{rid}.{ext}"
				with open(self.pr.p(cap), "wb") as f:
					f.write(data)
			rep = reports.add_report(self.pr, tipo=str(body.get("tipo") or ""), texto=str(body.get("texto") or ""),
									 piece=piece, cell=cell, scan_id=None, vista=body.get("vista"), captura_path=cap)
			self._known_stat = self._log_stat()
			if "error" not in rep:
				self.emit("report_added", {"id": rep["id"]})
				self._reports_changed(kb)
			return rep
		finally:
			self.wlock.release()

	def edit_report(self, rid: str, body: dict) -> dict:
		"""``POST /api/report/{rid}/edit``: append an edit event to an open report (``reports.jsonl`` stays
		append-only); like :meth:`add_report` it changes no board / fetch cache and re-joins the suspects."""
		from src.projeto import reports
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			self.sync_locked()
			kb = (self.version(), id(self.pr))
			rep = reports.edit_report(self.pr, rid, tipo=body.get("tipo"), texto=body.get("texto"))
			self._known_stat = self._log_stat()
			if "error" not in rep:
				self.emit("report_edited", {"id": rid})
				self._reports_changed(kb)
			return rep
		finally:
			self.wlock.release()

	def set_report_state(self, rid: str, acao: str, nota: str = "") -> dict:
		"""``POST /api/report/{rid}/estado``: one state event (close / reopen / delete / restore); like
		:meth:`add_report` it changes no board / fetch cache and re-joins the suspects."""
		from src.projeto import reports
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			self.sync_locked()
			kb = (self.version(), id(self.pr))
			rep = reports.set_state(self.pr, rid, acao, nota)
			self._known_stat = self._log_stat()
			if "error" not in rep:
				self.emit("report_changed", {"id": rid, "estado": rep.get("estado")})
				self._reports_changed(kb)
			return rep
		finally:
			self.wlock.release()

	def dismiss_suspect(self, pid: str, body: dict) -> dict:
		"""``POST /api/suspeitas/{pid}/falso-alarme`` ``{grau, nota?}``: mark the current suspect ``(pid, grau)`` as
		a false alarm with the signature of the item as it is now (:func:`src.encaixe.consistency.suspect_signature`,
		event ``suspect_dismissed``), then save, check the invariants, SSE ``suspeitas_changed``.
		``{ok, piece, grau, assinatura, summary, invariantes}``; ``{error}`` when the piece is not flagged with
		that grade (nothing written); FileNotFoundError (404) for an unknown piece; Busy (409)."""
		from src.encaixe import consistency
		grau, nota = body.get("grau"), body.get("nota")
		if grau not in consistency.GRAUS:
			return {"error": f"grau inválido {grau!r} (um de {', '.join(consistency.GRAUS)})"}
		if nota is not None and not isinstance(nota, str):
			return {"error": "nota deve ser texto"}
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			pr = self.pr
			if pid not in pr.pieces:
				raise FileNotFoundError(f"peça desconhecida {pid}")
			pl = self._susp_placements()
			r = consistency.evaluate(pr, pl, pieces=[pid], incluir_falsos=True)
			self._susp_pl = pl
			it = next((x for x in r["items"] if x["piece"] == pid and x["grau"] == grau), None)
			if it is None:
				return {"error": f"{pid} não está sinalizada como {grau}"}
			try:
				pr.dismiss_suspect(pid, grau, it["assinatura"], cell=it["cell"], nota=(nota or "").strip())
			except StateError as e:
				return {"error": str(e)}
			return self._after_suspect_write({"piece": pid, "grau": grau, "assinatura": it["assinatura"]})
		finally:
			self.wlock.release()

	def restore_suspect(self, pid: str, body: dict) -> dict:
		"""``POST /api/suspeitas/{pid}/restaurar`` ``{grau}``: undo a false-alarm mark (event ``suspect_restored``).
		``{ok, piece, grau, summary, invariantes}``; ``{error}`` if there is no such mark; 404 / 409 as
		:meth:`dismiss_suspect`."""
		from src.encaixe import consistency
		grau = body.get("grau")
		if grau not in consistency.GRAUS:
			return {"error": f"grau inválido {grau!r} (um de {', '.join(consistency.GRAUS)})"}
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			if pid not in self.pr.pieces:
				raise FileNotFoundError(f"peça desconhecida {pid}")
			try:
				self.pr.restore_suspect(pid, grau)
			except StateError as e:
				return {"error": str(e)}
			return self._after_suspect_write({"piece": pid, "grau": grau})
		finally:
			self.wlock.release()

	# ------------------------------------------------------------ manual pose («Editar posicionamento»)
	def _effective_entry(self, pid: str) -> dict:
		"""The pose the board shows (:func:`src.desenho.render.effective_pose` over :meth:`placements` and the on-the-fly
		registrations kept in ``_susp_pl``). Only the entry of this piece is looked at (its key is checked by
		``effective_pose``): building the whole dict checked the key of every placed piece for each neighbour asked."""
		from src.desenho import render
		e = self.placements().get(pid) or getattr(self, "_susp_pl", {}).get(pid)
		return render.effective_pose(self.pr, pid, {} if e is None else {pid: e})

	def _pose_placed(self, pid: str):
		"""The placed piece ``pid`` (FileNotFoundError if unknown, ValueError if not ``colocada``)."""
		if pid not in self.pr.pieces:
			raise FileNotFoundError(f"peça desconhecida {pid}")
		p = self.pr.piece(pid)
		if p.estado != "colocada" or p.celula is None:
			raise ValueError(f"{pid} não está colocada (está '{p.estado}')")
		return p

	def _pose_limits(self) -> dict:
		from src.projeto.state import POSE_MAX_FRAC
		cm = self.pr.profile.cell_mm
		return {"dx_max_mm": round(POSE_MAX_FRAC * float(cm["w"]), 4), "dy_max_mm": round(POSE_MAX_FRAC * float(cm["h"]), 4)}

	def _pose_body(self, body: dict) -> tuple:
		"""``(theta_deg, dx_mm, dy_mm)`` of a request body (ValueError with the reason, limits included)."""
		if not isinstance(body, dict):
			raise ValueError("o corpo deve ser um objeto JSON")
		vals = []
		for k in ("theta_deg", "dx_mm", "dy_mm"):
			v = body.get(k)
			if isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v):
				raise ValueError(f"{k} deve ser um número")
			vals.append(float(v))
		lim = self._pose_limits()
		if abs(vals[1]) > lim["dx_max_mm"] + 1e-9 or abs(vals[2]) > lim["dy_max_mm"] + 1e-9:
			raise ValueError(f"deslocamento ({vals[1]:.2f}, {vals[2]:.2f}) mm fora dos limites "
							 f"(±{lim['dx_max_mm']:.2f} × ±{lim['dy_max_mm']:.2f} mm)")
		return tuple(vals)

	def _svg_of(self, cell, e: dict) -> dict:
		"""Transform of a contour of :meth:`pose_json` into the board SVG (cell-width units, y = row × hr)."""
		w, h = float(self.pr.profile.cell_mm["w"]), float(self.pr.profile.cell_mm["h"])
		tx = (int(cell[1]) - 0.5) + float(e.get("dx_mm") or 0.0) / w
		ty = (int(cell[0]) - 0.5) * (h / w) + float(e.get("dy_mm") or 0.0) / w
		th = float(e["theta_deg"])
		return {"translate": [round(tx, 5), round(ty, 5)], "rotate_deg": round(th, 4),
				"transform": f"translate({tx:.5f} {ty:.5f}) rotate({th:.4f})"}

	def _pose_contour(self, pid: str, pivot_mm) -> list:
		"""``Shape.c`` (scan mm) relative to ``pivot_mm``, not rotated, divided by the cell width, <= ``POSE_CONTOUR_PTS``.
		With the face drawing rule on (2026-12-03, :mod:`src.desenho.face`): the face outline relative to ``pivot_mm + s``, as the
		board draws the piece."""
		from src.desenho import face as FACE
		from src.desenho import render
		sh = self.pr.shape(pid)
		if sh is None:
			return []
		c = np.asarray(sh.c, float).reshape(-1, 2)
		if FACE.enabled(self.pr):
			e = FACE.piece_face(self.pr, pid)
			if e is not None:
				pivot_mm = np.asarray(pivot_mm, float) + np.asarray(e["s"], float)
				p = self.pr.piece(pid)
				if e.get("poly") is not None and p.bbox:
					c = (np.asarray(e["poly"], float) + np.asarray(p.bbox[:2], float)) * render._scan_mmpp(self.pr, p.scan_id)
		idx = np.unique(np.linspace(0, len(c), min(POSE_CONTOUR_PTS, len(c)), endpoint=False).astype(int))
		g = (c[idx] - np.asarray(pivot_mm, float)) / float(self.pr.profile.cell_mm["w"])
		return [[round(float(x), 4), round(float(y), 4)] for x, y in g]

	def _neighbours_placed(self, cell) -> dict:
		"""``{N|E|S|W: piece id | None}``: the ``colocada`` pieces around ``cell``."""
		out = {}
		for d, (dl, dc) in POSE_DIRS.items():
			lc = (int(cell[0]) + dl, int(cell[1]) + dc)
			q = None
			if self.pr.profile.in_grid(*lc):
				cv = self.pr.board[lc]
				q = cv["peca_id"] if cv["estado"] == "colocada" else None
			out[d] = q
		return out

	def pose_json(self, pid: str) -> dict:
		"""``GET /api/pieces/{pid}/pose`` (docs/diagnostico/render/POSE_MANUAL.md §Contrato)."""
		from src.desenho import render
		p = self._pose_placed(pid)
		pr = self.pr
		w, h = float(pr.profile.cell_mm["w"]), float(pr.profile.cell_mm["h"])
		e = self._effective_entry(pid)
		if "error" in e:
			raise ValueError(e["error"])
		auto = e if not e.get("manual") else render.register_piece(pr, pid, art=None, image=False, manual=False)
		viz = {}
		for d, q in self._neighbours_placed(p.celula).items():
			if q is None:
				viz[d] = None
				continue
			eq = self._effective_entry(q)
			if "error" in eq:
				viz[d] = None
				continue
			cq = pr.piece(q).celula
			viz[d] = {"piece": q, "cell": list(cq), "theta_deg": float(eq["theta_deg"]), "dx_mm": float(eq.get("dx_mm") or 0.0),
					  "dy_mm": float(eq.get("dy_mm") or 0.0), "manual": bool(eq.get("manual")),
					  "contorno": self._pose_contour(q, eq["pivot_mm"]), "svg": self._svg_of(cq, eq)}
		pm = p.pose_manual
		return {"piece": pid, "cell": list(p.celula), "w_mm": w, "h_mm": h, "hr": h / w,
				"pivot_mm": [float(v) for v in e["pivot_mm"]],
				"efetiva": render.pose_brief(e), "automatica": {k: v for k, v in render.pose_brief(auto).items() if k != "manual"},
				"manual": None if pm is None else {k: pm.get(k) for k in ("theta_deg", "dx_mm", "dy_mm", "pivot_mm", "t", "nota")},
				"limites": self._pose_limits(), "contorno": self._pose_contour(pid, e["pivot_mm"]),
				"svg": self._svg_of(p.celula, e), "vizinhas": viz}

	def pose_evaluate(self, pid: str, body: dict) -> dict:
		"""``POST /api/pieces/{pid}/pose/avaliar``: the seams and the orientation check of a candidate pose, nothing
		written, no lock. ``{juntas: {N|E|S|W: {piece, gap_mm, gap_sil_mm} | None}, pior_mm, pior_dir, consistencia:
		{grau, falhas, texto}, ms}``."""
		t0 = time.time()
		th, dx, dy = self._pose_body(body)
		self._pose_placed(pid)
		out = self._evaluate_pose(pid, th, dx, dy)
		out["ms"] = round(1000 * (time.time() - t0), 1)
		return out

	def _evaluate_pose(self, pid: str, th: float, dx: float, dy: float, *, effective: bool = False) -> dict:
		"""Seams of ``pid`` with its placed neighbours (their effective poses) and the orientation grade, with the
		candidate pose (or, ``effective``, the stored one)."""
		from src.encaixe import consistency
		from src.desenho import render
		pr = self.pr
		p = pr.piece(pid)
		cur = self._effective_entry(pid)
		cand = cur if effective else render.candidate_entry(pr, pid, th, dx, dy, pivot_mm=cur.get("pivot_mm"))
		nb = self._neighbours_placed(p.celula)
		pl = {pid: cand}
		for q in nb.values():
			if q is not None:
				eq = self._effective_entry(q)
				if "error" not in eq:
					pl[q] = eq
		shapes = {q: pr.shape(q) for q in pl}
		gaps = render.seam_gaps(pr, pl, shapes=shapes)
		inv = {"E": "W", "S": "N"}
		juntas = {d: None for d in POSE_DIRS}
		for g in gaps:
			if pid not in (g["a"], g["b"]):
				continue
			d = g["dir"] if g["a"] == pid else inv[g["dir"]]
			q = g["b"] if g["a"] == pid else g["a"]
			juntas[d] = {"piece": q, "gap_mm": round(float(g["gap_mm"]), 3), "gap_sil_mm": round(float(g["gap_sil_mm"]), 3)}
		vals = [(abs(j["gap_mm"]), d, j["gap_mm"]) for d, j in juntas.items() if j is not None]
		worst = max(vals) if vals else None
		pl_all = dict(self._susp_placements())
		pl_all.update(pl)
		r = consistency.evaluate(pr, pl_all, pieces=[pid], dismissed={})
		it = next((x for x in r["items"] if x["piece"] == pid and x["grau"] in ("impossivel", "melhor_rotacao")), None)
		cons = ({"grau": None, "falhas": [], "texto": "sem falhas de orientação"} if it is None
				else {"grau": it["grau"], "falhas": it["falhas"], "texto": it["texto"]})
		return {"juntas": juntas, "pior_mm": None if worst is None else worst[2], "pior_dir": None if worst is None else worst[1],
				"consistencia": cons}

	def _pose_write(self, pid: str, fn) -> dict:
		"""Common cycle of the pose writes (under ``wlock``): ``fn(p, entry_before) -> extra dict`` logs the event,
		then save, invariants on disk, caches, incremental re-query of the cell / twin cell / free neighbours (the
		twin's proposal pose and ghost come from this pose), :meth:`_after_write` (``board_changed`` /
		``fetch_changed`` / ``suspeitas_changed``, the placement re-registered into ``placements.json``),
		``piece_changed``."""
		from src.projeto.confirm import _around
		from src.encaixe.query import run_query
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			t0 = time.time()
			try:
				p = self._pose_placed(pid)
			except ValueError as e:
				return {"error": str(e)}
			pr = self.pr
			before = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			e0 = self._effective_entry(pid)
			if "error" in e0:
				return {"error": e0["error"]}
			try:
				extra = fn(p, e0)
			except StateError as e:
				return {"error": str(e)}
			pr.save()
			bad = pr.check_invariants(disk=True)
			self._known_stat = self._log_stat()
			self._placements = None
			memo = getattr(self, "_susp_pl", None)
			if memo:
				memo.pop(pid, None)
			if not bad:
				run_query(pr, only_cells=_around(pr, p.celula), only_pieces=set(), use_image=self.use_image)
			w = self._after_write(before, [pid])
			self.emit("piece_changed", {"piece": pid})
			return dict(extra, ok=True, piece=pid, invariantes=bad, segundos=round(time.time() - t0, 2), **w)
		finally:
			self.wlock.release()

	def set_pose(self, pid: str, body: dict) -> dict:
		"""``POST /api/pieces/{pid}/pose`` ``{theta_deg, dx_mm, dy_mm, nota?}``: event ``pose_set`` (pivot = the one of the
		current effective pose) -> ``{ok, piece, antes, depois, juntas, invariantes, segundos, celulas_mudadas}``."""
		from src.desenho import render
		th, dx, dy = self._pose_body(body)
		nota = body.get("nota")
		if nota is not None and not isinstance(nota, str):
			raise ValueError("nota deve ser texto")

		def do(p, e0):
			antes = render.pose_brief(e0, full=True)      # the automatic pose, kept whole: the pair (auto, manual) is the GT of --pares
			self.pr.set_pose(pid, th, dx, dy, nota=(nota or "").strip(), antes=antes, pivot_mm=e0["pivot_mm"])
			return {"antes": antes}

		r = self._pose_write(pid, do)
		if "error" not in r:
			r["depois"] = render.pose_brief(self._effective_entry(pid))
			r["juntas"] = self._evaluate_pose(pid, 0.0, 0.0, 0.0, effective=True)["juntas"]
		return r

	def clear_pose(self, pid: str) -> dict:
		"""``POST /api/pieces/{pid}/pose/repor``: event ``pose_cleared`` -> ``{ok, piece, antes, automatica, juntas,
		invariantes, segundos, celulas_mudadas}`` (``{error}`` if the piece has no manual pose)."""
		from src.desenho import render

		def do(p, e0):
			antes = render.pose_brief(e0)
			self.pr.clear_pose(pid, antes={k: antes[k] for k in ("theta_deg", "dx_mm", "dy_mm")})
			return {"antes": antes}

		r = self._pose_write(pid, do)
		if "error" not in r:
			r["automatica"] = render.pose_brief(self._effective_entry(pid))
			r["juntas"] = self._evaluate_pose(pid, 0.0, 0.0, 0.0, effective=True)["juntas"]
		return r

	def _after_suspect_write(self, out: dict) -> dict:
		"""Save, invariants on disk, drop the suspects caches, SSE ``suspeitas_changed`` (under ``wlock``)."""
		self.pr.save()
		bad = self.pr.check_invariants(disk=True)
		self._known_stat = self._log_stat()
		self._suspeitas = None
		self._susp_eval = None
		summ = self._emit_suspeitas()
		return dict(out, ok=True, summary=summ, invariantes=bad)

	def report_capture(self, rid: str) -> Optional[str]:
		"""Absolute path of the capture of report ``rid`` (``None`` if there is none)."""
		from src.projeto import reports
		rep = next((r for r in reports.read_reports(self.pr) if r.get("id") == rid), None)
		cap = rep.get("captura") if rep else None
		if not cap:
			return None
		fp = os.path.abspath(self.pr.p(cap))
		root = os.path.abspath(self.pr.p("reports")) + os.sep
		return fp if fp.startswith(root) and os.path.isfile(fp) else None

	# ------------------------------------------------------------ contour editor (manual overrides, §18)
	def _scan_rgb(self, sid: str) -> np.ndarray:
		"""The scan as RGB, the last one kept in memory (the editor asks for the same sheet repeatedly)."""
		fp = OV.scan_file(self.pr, sid)
		key = (sid, fp, os.path.getmtime(fp) if fp and os.path.exists(fp) else None)
		c = getattr(self, "_scan_cache", None)
		if c is not None and c[0] == key:
			return c[1]
		rgb = OV.load_scan_rgb(self.pr, sid)
		self._scan_cache = (key, rgb)
		return rgb

	def contour_json(self, pid: str) -> dict:
		"""``GET /api/pieces/{pid}/contorno``: the editor's crop (bbox + ``MARGIN_MM``) and, in crop px,
		``denso`` = the current outline (the latest manual override, else the stored pixel chain),
		``contour`` = the handles (about every
		``RESAMPLE_MM``, corners kept) and ``indices`` = each handle's index in ``denso``. The client
		saves the handles with the untouched stretches expanded back to ``denso``
		(:func:`src.desenho.overrides.expand_polygon`), so an unchanged save keeps the shape exactly."""
		from src.desenho import render
		pr = self.pr
		p = pr.piece(pid)
		x0, y0, x1, y1, m = OV.crop_window(pr, pid)
		mmpp = render._scan_mmpp(pr, p.scan_id)
		ov = OV.latest_overrides(pr).get(pid)
		last = OV.latest_overrides(pr, incluir_reposicao=True).get(pid)     # an edge-only line (A2) keeps its strokes
		dense, _ = self._dense(pid)
		idx = OV.editor_indices(dense, OV.RESAMPLE_MM / mmpp)
		tracos = []
		if last is not None and last.get("metodo") == "tracos" and last.get("tracos") and last.get("origem"):
			# the strokes were drawn on the crop of that save; the bbox (hence the crop) may have changed since
			tracos = ST.traduzir_tracos(last["tracos"], last["origem"][0] - x0, last["origem"][1] - y0)
		dloc = np.round(dense - np.array([x0, y0], float), 2)
		loc = dloc[idx]
		ar = OV.aresta_px(pr, pid)
		aresta = None if ar is None else np.round(ar - np.array([x0, y0], float), 2).tolist()
		return {"scan_id": p.scan_id, "piece": pid, "lote": p.lote, "n_no_lote": p.n_no_lote, "estado": p.estado,
				"celula": list(p.celula) if p.celula else None,
				"bbox": p.bbox, "margem_px": int(m), "origem": [int(x0), int(y0)],
				"tamanho": [int(x1 - x0), int(y1 - y0)], "mmpp": mmpp, "passo_px": OV.RESAMPLE_MM / mmpp,
				"crop_png_url": f"/api/pieces/{pid}/contorno.png?v={self.version()}",
				"contour": loc.tolist(), "denso": dloc.tolist(), "indices": [int(i) for i in idx],
				"manual_override": bool(p.flags.get(OV.MANUAL_FLAG)),
				"override_pendente": ov is not None and not p.flags.get(OV.MANUAL_FLAG),
				"nota": (ov or {}).get("nota") or p.flags.get(OV.MANUAL_NOTE_FLAG) or "",
				"cls": p.cls, "chords_mm": p.chords_mm, "area_mm2": p.area_mm2,
				"limites": {"min_pontos": OV.MIN_POINTS, "area_min": OV.AREA_MIN_FRAC, "area_max": OV.AREA_MAX_FRAC},
				"tracos": tracos, "banda_mm": ST.BANDA_MM, "solver_omissao": ST.SOLVER_OMISSAO,
				"solvers": list(ST.SOLVERS), "aresta_gravada": aresta,
				"sugestao_gemea": self._sugestao_json(pid, ov if ov is not None else (last if ar is not None else None), (x0, y0))}

	def _sugestao_json(self, pid: str, ov, origem) -> Optional[dict]:
		"""``sugestao_gemea`` of ``GET /contorno``: the twin's manual contour registered onto this piece
		(:func:`src.desenho.overrides.twin_suggestion`), in crop px, only for a piece without an active override; None
		otherwise or when the twin has no usable contour."""
		if ov is not None:
			return None
		sg = OV.twin_suggestion(self.pr, pid)
		if sg is None:
			return None
		out = dict(sg)
		out["contour"] = np.round(np.asarray(sg["contour_px"], float) - np.array(origem, float), 2).tolist()
		del out["contour_px"]
		return out

	def _base_mask(self, pid: str, body: dict, win: tuple):
		"""``(dense polygon in scan px, origem_label, base_gemea | None)`` of the outline the editor starts from:
		the current one (:meth:`_dense`), or, with ``body["base"] == {"tipo": "gemea", "id", "t"}``, the twin's
		contour registered onto this piece (recomputed here, never trusted from the client; ValueError if the
		twin / record do not match the current suggestion)."""
		base = body.get("base")
		if not base or not isinstance(base, dict) or base.get("tipo") in (None, "automatico"):
			dense, origem = self._dense(pid)
			return dense, origem, None
		if base.get("tipo") != "gemea":
			raise ValueError(f"base desconhecida {base.get('tipo')!r} (automatico, gemea)")
		if OV.has_override(self.pr, pid):
			raise ValueError("a peça já tem contorno manual: a base só pode ser o atual")
		sg = OV.twin_suggestion(self.pr, pid)
		if sg is None or sg["gemea"] != base.get("id") or sg["t_gemea"] != base.get("t"):
			raise ValueError("a sugestão da gémea mudou ou não existe; reabre o editor")
		if not sg["utilizavel"]:
			raise ValueError(sg["motivo"] or "sugestão da gémea não utilizável")
		return OV.clean_polygon(sg["contour_px"]), "gemea", {"id": sg["gemea"], "t": sg["t_gemea"], "rms_mm": sg["rms_mm"]}

	def _dense(self, pid: str) -> tuple:
		"""``(polygon in scan px, origem)`` of the piece's current outline: the latest manual override
		(``"manual"``), else the stored pixel chain of the segmentation (``"segmentacao"``; exact, so an
		unchanged save keeps the shape)."""
		pr = self.pr
		ov = OV.latest_overrides(pr).get(pid)
		if ov is not None:
			return OV.clean_polygon(OV.index_contour(pr, ov)), "manual"
		c = pr.contour_px(pid)
		if c is None:
			raise FileNotFoundError(f"{pid}: contorno em falta (pieces/{pr.piece(pid).scan_id}.npz)")
		return OV.clean_polygon(c), "segmentacao"

	def _bg_lab(self, sid: str) -> np.ndarray:
		"""Background colour of the scan (OpenCV 8-bit Lab, :func:`src.leitura.segmentation._rim_background`),
		the last one kept (only the ``limiar`` solver needs it)."""
		from src.desenho import render
		from src.leitura.segmentation import _rim_background
		c = getattr(self, "_bg_cache", None)
		rgb = self._scan_rgb(sid)
		if c is not None and c[0] == sid and c[1] is rgb:
			return c[2]
		bg = _rim_background(cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32), render._scan_mmpp(self.pr, sid))
		self._bg_cache = (sid, rgb, bg)
		return bg

	@staticmethod
	def _solver_spec(body: dict) -> tuple:
		"""``(name, params)`` from ``{solver?: name | {nome, params}, iter?}`` (ValueError if invalid)."""
		sv = body.get("solver")
		params = {}
		if isinstance(sv, dict):
			params = dict(sv.get("params") or {})
			sv = sv.get("nome")
		sv = sv or ST.SOLVER_OMISSAO
		if sv not in ST.SOLVERS:
			raise ValueError(f"solver desconhecido {sv!r} ({', '.join(ST.SOLVERS)})")
		it = body.get("iter")
		if it is not None:
			if isinstance(it, bool) or not isinstance(it, int) or not 1 <= it <= 10:
				raise ValueError("iter deve ser um inteiro entre 1 e 10")
			if sv == "grabcut":
				params["iters"] = it
		return sv, ST.parametros(sv, params)

	def _strokes_window(self, pid: str, body: dict) -> tuple:
		"""``(normalised strokes, (x0, y0, w, h))`` of a ``{tracos, origem?, tamanho?}`` body."""
		x0, y0, w, h = self._window(pid, body.get("origem"), body.get("tamanho"))
		tr, err = ST.validar_tracos(body.get("tracos"), w, h)
		if err:
			raise ValueError(err)
		return tr, (x0, y0, w, h)

	def _vetor_linha(self, pid: str, cnt, tr, shape: tuple):
		"""``(vetor, erro)``: a linha em vetor (px do recorte) da aresta ``cnt`` dos traços de píxeis, com os traços do
		pincel da linha (``linha``) aplicados (:func:`src.desenho.vetor.empurrar`); ``vetor`` None quando não há vetor (então
		``erro`` diz porquê se havia traços da linha)."""
		from src.desenho import vetor as VETOR
		from src.desenho import render as _render
		mm = _render._scan_mmpp(self.pr, self.pr.piece(pid).scan_id)
		linha = [t for t in tr if t["ferramenta"] == "linha"]
		try:
			vet = VETOR.empurrar(cnt, linha, shape, mm) if linha else VETOR.poligono(cnt, mm)
		except Exception:  # noqa: BLE001 - a linha normal serve sempre
			vet = None
		erro = "Não consegui ajustar a linha assim: desfaz o último traço da linha." if (vet is None and linha) else None
		return vet, erro

	def contour_solve(self, pid: str, body: dict) -> dict:
		"""``POST /api/pieces/{pid}/contorno/resolver``: strokes -> trimap -> solver -> the two silhouettes of
		A2 on the editor crop (:meth:`_solve_a2`): ``contour`` = the EDGE (what the user paints, orange in the
		editor, saved as ``aresta_px``), ``indice`` = the index silhouette derived from it (saved as
		``contour_px``), both validated as a save would be (:func:`src.desenho.overrides.check_override`).
		``mascara_rle`` = the index filled in the crop. Writes nothing; no write lock. ValueError on a bad body."""
		t0 = time.perf_counter()
		pr = self.pr
		tr, win = self._strokes_window(pid, body)
		x0, y0, w, h = win
		name, params = self._solver_spec(body)
		s = self._solve_a2(pid, body, tr, win, name, params)
		ms = round((time.perf_counter() - t0) * 1000.0, 1)
		if "error" in s:
			return {"contour": [], "area_mm2": 0.0, "valido": False, "erro": s["error"], "solver": name,
					"params": params, "mascara_rle": None, "n_pontos": 0, "origem": [x0, y0], "tamanho": [w, h],
					"ms": ms, "ms_solver": None, "indice": [], "aresta_sem_tracos": [], "delta_mm": s.get("delta_mm"),
					"identidade": False, "indice_igual": False, "tracos_ignorados": [], "convencao": OV.CONVENCAO_ARESTA}
		org = np.array([x0, y0], float)
		cnt, icnt = s["aresta"], s["indice"]
		# 2026-12-11 (pedido do Tiago): a mesma linha em vetor (cantos fixos, retas e curvas), que o editor mostra e grava
		# quando a opção «Linha em vetor» está ligada, com os traços do pincel da linha
		linha = [t for t in tr if t["ferramenta"] == "linha"]
		vet, vetor_erro = self._vetor_linha(pid, cnt, tr, (h, w))
		if vet is not None:
			# a gravação lê a linha como máscara (``_solve_a2`` com ``aresta_cliente``): só se oferece o vetor se essa
			# leitura der um contorno válido (uma forma muito fina pode tocar-se a si própria em píxeis)
			vchain = ST.mascara_poligono(_fill_mask(np.asarray(vet, float), (h, w)))
			if (vchain is None or len(vchain) < 3 or OV.check_override(pr, pid, np.asarray(vchain, float) + org)[1] is not None
					or OV.check_override(pr, pid, np.round(np.asarray(vet, float), 2) + org)[1] is not None):
				vet = None
				if linha:
					vetor_erro = "Não consegui ajustar a linha assim: desfaz o último traço da linha."
		_, err = OV.check_override(pr, pid, cnt + org)
		if err is None:
			_, err = OV.check_override(pr, pid, icnt + org)
			err = None if err is None else f"silhueta do índice: {err}"
		mm2 = s["mmpp"] ** 2
		ref = s["aresta_gravada"] if s["aresta_gravada"] is not None else s["aresta0"]
		d_ar = float((s["mask_aresta"] ^ ref).sum()) * mm2
		return {"contour": cnt.astype(int).tolist(), "contour_vetor": None if vet is None else np.round(vet, 2).tolist(),
				"vetor_erro": vetor_erro,
				"area_mm2": round(float(s["mask_aresta"].sum()) * mm2, 3),
				"valido": err is None, "erro": err, "solver": name, "params": params,
				"mascara_rle": ST.rle_encode(s["mask_indice"]), "n_pontos": int(len(cnt)),
				"origem": [int(x0), int(y0)], "tamanho": [int(w), int(h)], "ms_solver": round(s["ms"], 1), "ms": ms,
				"indice": icnt.astype(int).tolist(), "area_indice_mm2": round(float(s["mask_indice"].sum()) * mm2, 3),
				"indice_igual": bool(s["indice_igual"]), "indice_automatico": bool(s["indice_automatico"]),
				"aresta_sem_tracos": s["aresta0_poly"].astype(int).tolist() if s["aresta0_poly"] is not None else [],
				"aresta_delta_mm2": round(d_ar, 2), "aresta_ref": "gravada" if s["aresta_gravada"] is not None else "detetada",
				"delta_mm": round(float(s["delta_mm"]), 3), "identidade": bool(s["identidade"]),
				"tracos_ignorados": [int(i) for i in s["tracos_ignorados"]], "convencao": OV.CONVENCAO_ARESTA,
				"base": s["base"]}

	def _solve_a2(self, pid: str, body: dict, tr: list, win: tuple, name: str, params: dict, aresta_cliente=None,
				  vetor: bool = False) -> dict:
		"""The two silhouettes of a stroke edit (A2, ``src.desenho.strokes``), in crop px: ``aresta`` / ``mask_aresta``
		(the edge: the raw solver with every stroke, or ``aresta_cliente`` when the client retouched it) and
		``indice`` / ``mask_indice`` (derived from the edge against the piece's CURRENT outline ``auto``: the
		automatic contour, or its active manual index). With the twin's edge as the starting point (``base``
		gemea) the strokes act on that edge and the index is derived from the difference to the piece's own
		edge without strokes (:func:`src.desenho.strokes.indice_de_aresta`). Also ``indice_igual`` (index == ``auto``
		bit for bit), ``indice_automatico`` (that, with ``auto`` the segmentation), ``dense_atual`` (scan px of
		``auto``), ``aresta0`` / ``aresta0_poly`` (the edge without strokes, the editor's white dashed line),
		``aresta_gravada`` (the stored edge as a mask, or None), ``delta_mm``, ``identidade``,
		``tracos_ignorados``, ``base``, ``base_gemea``, ``mmpp``, ``ms``; or ``{error, delta_mm}``."""
		from src.desenho import render
		pr = self.pr
		p = pr.piece(pid)
		x0, y0, w, h = win
		org = np.array([x0, y0], float)
		mmpp = render._scan_mmpp(pr, p.scan_id)
		rgb = self._scan_rgb(p.scan_id)[y0:y0 + h, x0:x0 + w]
		own, own_lbl = self._dense(pid)
		auto = _fill_mask(own - org, (h, w))
		bg = self._bg_lab(p.scan_id) if name == "limiar" else None
		delta = self._delta(pid, win, name, params, rgb, auto, mmpp, bg, own_lbl)
		dense, base_lbl, base_gemea = self._base_mask(pid, body, win)
		cli = None if aresta_cliente is None else _fill_mask(np.asarray(aresta_cliente, float) - org, (h, w))
		raio = ST.raio_influencia(params, delta["delta_mm"], mmpp)
		t0 = time.perf_counter()
		if base_lbl == "gemea":
			base = _fill_mask(dense - org, (h, w))
			if tr:
				r = ST.resolver(rgb, base, tr, mmpp, solver=name, params=params, bg_lab=bg)
				if "error" in r:
					return {"error": r["error"], "delta_mm": delta["delta_mm"]}
				am = r["mask"]
			else:
				am = base
			if cli is not None:
				am = cli
			idx = ST.indice_de_aresta(am, delta["aresta0"], auto, delta, mmpp, raio, ruido_mm=ST.GEMEA_RUIDO_MM)
			out = {"identidade": False, "tracos_ignorados": []}
			editado = True
		else:
			r = ST.resolver(rgb, auto, tr, mmpp, solver=name, params=params, bg_lab=bg, normalizar_indice=True, delta=delta)
			if "error" in r:
				return {"error": r["error"], "delta_mm": delta["delta_mm"]}
			am, idx = r["mask_aresta"], r["mask"]
			editado = not r["identidade"] or (cli is not None and not np.array_equal(cli, am))
			if cli is not None and not np.array_equal(cli, am) and vetor:
				# 2026-12-11: the vector line of these strokes (the server's own, :meth:`_save_extra`) is only the edge:
				# the index stays the strokes' one (below, with the edge whole inside it). Read as a vertex retouch it
				# was re-derived along the whole outline (P0670: corners rounded, one chord 17.70 -> 19.39 mm)
				am = cli
			elif cli is not None and not np.array_equal(cli, am):        # a vertex retouch of the edge
				idx = ST.indice_de_aresta(cli, am, auto, delta, mmpp, raio, raw=r["mask_bruta"], infl=r["influencia"],
										  tri=r["trimap_indice"])
				am = cli
			out = {"identidade": bool(r["identidade"]) and cli is None, "tracos_ignorados": r["tracos_ignorados"]}
		apoly = ST.mascara_poligono(am)
		limitado = False
		if apoly is not None and len(apoly) >= 3:
			am_mask = _fill_mask(apoly, (h, w))
			if ST.indice_fora_mm2(idx, am_mask, mmpp) > ST.INDICE_FORA_MIN_MM2:
				# R0036: the index never goes beyond the halo band of the edge (the automatic contour's strip / paper)
				idx = ST.limitar_indice(idx, am_mask, rgb, mmpp)
				limitado = True
			elif editado and (am_mask & ~idx).any():
				# 4.1 (c) = A (2026-11-26): the saved edge whole inside the index (retouch / twin base paths too)
				idx = ST.indice_com_aresta(idx, am_mask)
		ipoly = ST.mascara_poligono(idx)
		if apoly is None or len(apoly) < 3 or ipoly is None or len(ipoly) < 3:
			return {"error": "não sobrou nenhuma peça (marca alguma zona como peça)", "delta_mm": delta["delta_mm"]}
		igual = bool(np.array_equal(idx, auto))
		mi = auto if igual else _fill_mask(ipoly, (h, w))
		if igual:
			ipoly = ST.mascara_poligono(auto)
		ar = OV.aresta_px(pr, pid)
		out.update(aresta=apoly, mask_aresta=_fill_mask(apoly, (h, w)), indice=ipoly, mask_indice=mi, indice_igual=igual,
				   indice_automatico=igual and own_lbl == "segmentacao", dense_atual=own, aresta0=delta["aresta0"],
				   aresta0_poly=ST.mascara_poligono(delta["aresta0"]), delta_mm=delta["delta_mm"],
				   aresta_gravada=None if ar is None else _fill_mask(ar - org, (h, w)), base=base_lbl,
				   base_gemea=base_gemea, mmpp=mmpp, ms=(time.perf_counter() - t0) * 1000.0, indice_limitado=limitado)
		return out

	def _delta(self, pid: str, win: tuple, name: str, params: dict, rgb, auto, mmpp: float, bg, base: str = "atual") -> dict:
		"""Cached :func:`src.desenho.strokes.delta_peca` of the piece's current outline on this crop / solver (the
		editor asks several times per session; one GrabCut run per key), plus ``aresta0``: the raw solver
		without strokes (the edge the editor draws as a white dashed line). Keyed by the log version and the
		overrides file, so a save (new outline) refreshes it."""
		fp = OV.overrides_path(self.pr)
		ov_st = os.path.getsize(fp) if os.path.exists(fp) else 0
		key = (pid, tuple(int(v) for v in win), name, json.dumps(params, sort_keys=True), self.version(), ov_st, base)
		c = getattr(self, "_delta_cache", None)
		if c is None or c[0] != key:
			d = dict(ST.delta_peca(rgb, auto, mmpp, name, params, bg))
			r0 = ST.resolver(rgb, auto, [], mmpp, solver=name, params=params, bg_lab=bg)
			d["aresta0"] = r0["mask"] if "error" not in r0 else np.asarray(auto, bool).copy()
			self._delta_cache = (key, d)
			return d
		return c[1]

	def _save_extra(self, pid: str, body: dict, pts: np.ndarray, win: tuple) -> tuple:
		"""``(extra, index_pts)`` of a GUI save: the extra fields of the ``overrides.jsonl`` line
		(:data:`src.desenho.overrides.EXTRA_KEYS`) and the index polygon to store as ``contour_px`` (scan px).

		Always the outline being replaced (``auto_contour_px``, ``auto_area_mm2``, ``auto_origem``) and
		``metodo``. A save without strokes (``metodo: "vertices"``, the handle editor) stores ``pts`` as the
		index, ``convencao: "indice"``. A stroke save (A2): ``pts`` is the EDGE the user saw (orange, maybe
		retouched); the server re-solves (:meth:`_solve_a2`; never trusts a client index) and stores the edge
		in ``aresta_px``, the derived index as ``contour_px`` (the current outline exactly when it is unchanged;
		``indice: "automatico"`` when that outline is the segmentation's: a display-only line),
		``convencao: "aresta+indice"``, the strokes (crop px), the crop, the solver, the server's ``delta_mm``
		and the RLE of the index filled in the crop (a client ``mascara_rle`` is only checked for size)."""
		from src.desenho import render
		mmpp = render._scan_mmpp(self.pr, self.pr.piece(pid).scan_id)
		dense, origem, base_gemea = self._base_mask(pid, body, win)
		extra = {"auto_contour_px": np.round(dense).astype(int).tolist(),
				 "auto_area_mm2": round(OV.polygon_area(dense) * mmpp * mmpp, 3), "auto_origem": origem,
				 "metodo": "vertices", "convencao": "indice"}
		if base_gemea is not None:
			extra["base_gemea"] = base_gemea
		dm = body.get("delta_mm")
		if isinstance(dm, (int, float)) and not isinstance(dm, bool) and np.isfinite(dm):
			extra["delta_mm"] = round(float(dm), 3)
		if body.get("tracos") is None:
			return extra, pts
		tr, win2 = self._strokes_window(pid, body)
		x0, y0, w, h = win2
		name, params = self._solver_spec(body)
		cm = body.get("mascara_rle")
		if cm is not None:
			got = ST.rle_decode(cm)
			if got.shape != (h, w):
				raise ValueError(f"mascara_rle com {got.shape[1]} x {got.shape[0]} px; o recorte tem {w} x {h}")
		org = np.array([x0, y0], float)
		vetor = bool(body.get("vetor"))
		if vetor:
			# «Linha em vetor» (2026-12-11): the edge saved is the server's vector of these strokes (never a client
			# polygon taken as a retouch), and the index stays the strokes' own
			s0 = self._solve_a2(pid, body, tr, win2, name, params)
			if "error" in s0:
				raise ValueError(s0["error"])
			vet, verro = self._vetor_linha(pid, s0["aresta"], tr, (h, w))
			if vet is None:
				raise ValueError(verro or "a linha em vetor não é válida: desliga «Linha em vetor» para gravar a linha de píxeis")
			pts = np.round(np.asarray(vet, float), 2) + org
		s = self._solve_a2(pid, body, tr, win2, name, params, aresta_cliente=pts, vetor=vetor)
		if "error" in s:
			raise ValueError(s["error"])
		idx_pts = np.asarray(s["dense_atual"], float) if s["indice_igual"] else s["indice"] + org
		extra.update(metodo="tracos", tracos=ST.traduzir_tracos(tr, 0.0, 0.0), origem=[int(x0), int(y0)],
					 tamanho=[int(w), int(h)], solver={"nome": name, "params": params},
					 mascara_rle=ST.rle_encode(s["mask_indice"]), convencao=OV.CONVENCAO_ARESTA,
					 aresta_px=np.asarray(pts, float).reshape(-1, 2).tolist(), delta_mm=round(float(s["delta_mm"]), 3))
		if s["indice_automatico"]:
			extra["indice"] = OV.INDICE_AUTOMATICO
		return extra, idx_pts

	def _window(self, pid: str, origem=None, tamanho=None) -> tuple:
		"""``(x0, y0, w, h)`` of the editor crop: the client's (validated) or the current one."""
		x0, y0, x1, y1, _ = OV.crop_window(self.pr, pid)
		if origem is None:
			return x0, y0, x1 - x0, y1 - y0
		W, H = OV.scan_size(self.pr, self.pr.piece(pid).scan_id)
		try:
			ox, oy = int(origem[0]), int(origem[1])
			w, h = (int(tamanho[0]), int(tamanho[1])) if tamanho is not None else (x1 - x0, y1 - y0)
		except (TypeError, ValueError, IndexError):
			raise ValueError("origem / tamanho inválidos")
		if ox < 0 or oy < 0 or w < 1 or h < 1 or ox + w > W or oy + h > H:
			raise ValueError(f"recorte ({ox}, {oy}, {w}, {h}) fora do scan ({W} x {H})")
		return ox, oy, w, h

	def contour_png(self, pid: str) -> bytes:
		"""``GET /api/pieces/{pid}/contorno.png``: the scan crop of the editor (RGB, no alpha)."""
		x0, y0, w, h = self._window(pid)
		rgb = self._scan_rgb(self.pr.piece(pid).scan_id)
		ok, buf = cv2.imencode(".png", np.ascontiguousarray(rgb[y0:y0 + h, x0:x0 + w, ::-1]))
		return buf.tobytes()

	def _auto_contour(self, pid: str, lines: list) -> np.ndarray:
		"""The segmentation's contour of ``pid`` (scan px): the stored chain when the index is automatic, else the
		``auto_contour_px`` of the piece's first line that replaced the segmentation (ValueError when missing)."""
		pr = self.pr
		if not OV.has_override(pr, pid):
			c = pr.contour_px(pid)
			if c is None:
				raise ValueError(f"{pid}: contorno em falta")
			return np.asarray(c, float).reshape(-1, 2)
		src = next((o for o in lines if o.get("auto_contour_px") and (o.get("auto_origem") or "segmentacao") == "segmentacao"),
				   next((o for o in lines if o.get("auto_contour_px")), None))
		if src is None:
			raise ValueError(f"{pid}: não encontrei o contorno automático original")
		return np.asarray(src["auto_contour_px"], float).reshape(-1, 2)

	def contour_history(self, pid: str) -> dict:
		"""``GET /api/pieces/{pid}/contorno/historico`` (2026-12-10): the versions of the piece's cut-out on its current
		sheet, newest first: every line of ``overrides.jsonl`` (append-only, so the history of every piece is there,
		old ones included) plus the original automatic one (``n`` -1). ``tipo``: ``automatico`` (the original, or a
		*reposição* line) / ``manual``; ``atual`` = the one in use; ``repor`` = the body of ``POST …/contorno/repor`` that
		brings it back (None for the current one); ``linhas`` = the piece's line count (the restore is refused if
		another write came between)."""
		lines = OV.lines_of_sheet(self.pr, pid)
		n_lin = len(lines)
		cur = n_lin - 1                                  # -1: no line, the automatic cut-out is in use
		if lines and lines[-1].get("metodo") == OV.REPOSICAO:
			cur = -1
		out = []
		for i, o in enumerate(lines):
			rep_ = o.get("metodo") == OV.REPOSICAO
			tipo = "automatico" if rep_ else "manual"
			repor = None
			if i != n_lin - 1:
				repor = {"para": "automatico", "linhas": n_lin} if rep_ else {"para": "registo", "n": i, "linhas": n_lin}
			out.append({"n": i, "t": o.get("t"), "tipo": tipo, "nota": o.get("nota") or "", "desfeito": o.get("motivo") == "desfazer",
						"atual": i == n_lin - 1, "repor": None if (i == n_lin - 1 or (rep_ and cur == -1)) else repor})
		out.insert(0, {"n": -1, "t": None, "tipo": "automatico", "nota": "", "desfeito": False, "original": True,
					   "atual": cur == -1 and not lines, "repor": None if cur == -1 else {"para": "automatico", "linhas": n_lin}})
		return {"peca": pid, "linhas": n_lin, "versoes": out[::-1]}

	def contour_history_png(self, pid: str, n: int) -> bytes:
		"""``GET /api/pieces/{pid}/contorno/historico/{n}.png``: the editor's crop with version ``n`` of the cut-out
		(the line of :meth:`contour_history`; -1 = the original automatic one) drawn in orange."""
		lines = OV.lines_of_sheet(self.pr, pid)
		if n == -1:
			pts = self._auto_contour(pid, lines)
		elif 0 <= n < len(lines):
			o = lines[n]
			pts = np.asarray(o.get("aresta_px") or o["contour_px"], float).reshape(-1, 2)
		else:
			raise ValueError("versão do recorte inexistente")
		x0, y0, w, h = self._window(pid)
		bgr = np.ascontiguousarray(self._scan_rgb(self.pr.piece(pid).scan_id)[y0:y0 + h, x0:x0 + w, ::-1])
		k = max(1, int(round(max(w, h) / 200)))
		c = np.round(pts - np.array([x0, y0], float)).astype(np.int32).reshape(-1, 1, 2)
		cv2.polylines(bgr, [c], True, (0, 176, 255), k, cv2.LINE_AA)
		ok, buf = cv2.imencode(".png", bgr)
		return buf.tobytes()

	def _scan_points(self, pid: str, body: dict) -> tuple:
		"""``(points in scan px, (x0, y0, w, h))`` from ``{contour (crop px), origem?, tamanho?}``."""
		cnt = body.get("contour")
		if not isinstance(cnt, list) or not cnt:
			raise ValueError("falta o contorno (lista de pontos [x, y])")
		x0, y0, w, h = self._window(pid, body.get("origem"), body.get("tamanho"))
		try:
			pts = np.asarray(cnt, float).reshape(-1, 2) + np.array([x0, y0], float)
		except (TypeError, ValueError):
			raise ValueError("contorno inválido: esperava uma lista de pontos [x, y]")
		return pts, (x0, y0, w, h)

	def _contour_undo(self, pid: str) -> dict:
		"""The «Desfazer» of the next contour write of ``pid`` (F5, 2026-11-29e): the state before it, as the body of
		``POST /api/pieces/{pid}/contorno/repor``. ``{para: "automatico"}`` when the piece has no line or its last line
		is a *reposição*; else ``{para: "registo", n}`` = re-append the piece's n-th line (0-based, in file order).
		``linhas`` = the piece's line count right after the write (the undo is refused if another write came between)."""
		lines = OV.lines_of_sheet(self.pr, pid)
		last = lines[-1] if lines else None
		if last is None or last.get("metodo") == OV.REPOSICAO:
			return {"para": "automatico", "linhas": len(lines) + 1}
		return {"para": "registo", "n": len(lines) - 1, "linhas": len(lines) + 1}

	def _reset_line(self, pid: str, body: dict) -> tuple:
		"""``(contour_px, nota, extra)`` of a ``POST …/contorno/repor`` (ValueError on a bad body):
		``para: "automatico"`` = a *reposição* line (``metodo: "reposicao"``, ``contour_px`` = the segmentation's
		contour: the stored chain when the index is automatic, else the ``auto_contour_px`` of the piece's first line
		that replaced the segmentation); ``para: "registo", n`` = the piece's n-th line again, unchanged (the manual
		contour of Tiago is ground truth: the same points, edge, strokes and index), marked ``motivo: "desfazer"``,
		``derivado_de`` = its ``t``. ``linhas`` (optional) must equal the piece's current line count."""
		pr = self.pr
		lines = OV.lines_of_sheet(pr, pid)
		want = body.get("linhas")
		if want is not None and (isinstance(want, bool) or not isinstance(want, int) or want != len(lines)):
			raise ValueError("o recorte desta peça mudou entretanto: não há nada para desfazer")
		para = body.get("para")
		if para == "automatico":
			if not lines or lines[-1].get("metodo") == OV.REPOSICAO:
				raise ValueError("a peça já está com o recorte automático")
			auto = self._auto_contour(pid, lines)
			return auto, "reposição do contorno automático (GUI nova)", {"metodo": OV.REPOSICAO}
		if para == "registo":
			n = body.get("n")
			if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < len(lines):
				raise ValueError("registo do contorno inexistente")
			o = lines[n]
			extra = {k: o[k] for k in OV.EXTRA_KEYS if k in o}
			extra.update(motivo="desfazer", derivado_de=o.get("t"))
			return np.asarray(o["contour_px"], float).reshape(-1, 2), o.get("nota") or "", extra
		raise ValueError("para deve ser «automatico» ou «registo»")

	def reset_contour(self, pid: str, body: dict) -> dict:
		"""``POST /api/pieces/{pid}/contorno/repor``: «Voltar ao recorte automático» and the «Desfazer» of a contour
		write (F5): one line through :meth:`_reset_line`, applied by the same code as :meth:`save_contour`."""
		return self.save_contour(pid, body, _linha=lambda: self._reset_line(pid, body))

	def save_contour(self, pid: str, body: dict, _linha=None) -> dict:
		"""``POST /api/pieces/{pid}/contorno``: validate, append to ``overrides.jsonl``, apply
		(:func:`src.desenho.render.rebuild_piece`: npz, crop, overlay, ``piece_resegmented`` motivo ``manual``),
		drop the server caches of the piece, re-clean / re-register it if placed, re-query what its
		shape feeds (a loose piece: itself; a placed one: its cell, twin cell and their free
		neighbours), SSE ``board_changed`` / ``fetch_changed`` / ``piece_changed``. ``{error}`` on a
		validation failure (nothing written)."""
		from src.desenho import render
		from src.projeto.confirm import _around
		from src.encaixe.query import run_query
		from src.projeto.state import LOOSE_STATES
		nota = body.get("nota")
		if nota is not None and not isinstance(nota, str):
			return {"error": "nota deve ser texto"}
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			pr = self.pr
			if pid not in pr.pieces:
				return {"error": f"peça desconhecida {pid}"}
			try:
				if _linha is not None:
					idx_pts, nota, extra = _linha()
				else:
					pts, win = self._scan_points(pid, body)
					extra, idx_pts = self._save_extra(pid, body, pts, win)
			except ValueError as e:
				return {"error": str(e)}
			before = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			old = self.piece_summary(pid)
			t0 = time.time()
			was_manual = bool(pr.piece(pid).flags.get(OV.MANUAL_FLAG))
			desfazer = self._contour_undo(pid)
			rec = OV.append_override(pr, pid, idx_pts, nota=(nota or "").strip(), extra=extra)
			if "error" in rec:
				return {"error": rec["error"]}
			so_aresta = OV.index_inactive(rec)
			if so_aresta and was_manual:
				# the derived index is the automatic contour again: a reposição of the index (re-segment the sheet)
				sid = pr.piece(pid).scan_id
				r = render.rebuild_assets(pr, progress=None, scans=[sid], force_scans=[sid], motivo="reposicao",
										  clean=False, register=False)
				r = dict(r, changed=[c for c in r["changed"] if c["piece"] == pid])
			elif so_aresta:
				r = {"changed": [], "errors": []}           # edge-only line: the index (and the log) do not change
			else:
				r = render.rebuild_piece(pr, pid, progress=None)
			self._known_stat = self._log_stat()
			if r.get("error") or r.get("errors"):
				msg = r.get("error") or "; ".join(r["errors"])
				# 2026-11-24: on 2026-11-09 this answer reached only the browser and P0407 stayed unapplied for 15 days
				activity.get("erro").error(f"contorno de {pid} gravado em {OV.OVERRIDES_FILE} mas não aplicado: {msg}")
				return {"error": f"contorno gravado em {OV.OVERRIDES_FILE} mas não aplicado: {msg}"}
			bad = pr.check_invariants(disk=True)
			# caches that hold this piece's crop / contour (the version-keyed ones follow the log by themselves)
			self.ready.forget(pid)
			for ch in (r.get("changed") or []):
				if isinstance(ch, dict) and ch.get("piece"):
					self.ready.forget(ch["piece"])
			self._pieces.clear()
			self._sheets.clear()
			self._ghosts = None
			memo = getattr(self, "_susp_pl", None)
			if memo:
				memo.pop(pid, None)
			p = pr.piece(pid)
			cells = []
			if p.estado == "colocada" and p.celula is not None:
				cells = [list(p.celula)]
				b = self._board
				if b is not None and b.get("snap") is not None:     # force a re-composition of the cell
					k = (p.celula[0] - 1) * pr.profile.cols + p.celula[1] - 1
					b["snap"] = list(b["snap"])
					b["snap"][k] = ("__contorno_manual__", None)
			n_prop = None
			if not bad and (r["changed"] or not so_aresta):
				if p.estado == "colocada" and p.celula is not None:
					entries = run_query(pr, only_cells=_around(pr, p.celula), only_pieces=set(), use_image=self.use_image)
				elif p.estado in LOOSE_STATES or p.estado == "posicao_conhecida":
					entries = run_query(pr, only_cells=set(), only_pieces={pid}, use_image=self.use_image)
				else:
					entries = None
				if entries is not None:
					n_prop = len([e for e in entries if e.get("piece")])
			extra = self._after_write(before, [pid] if p.estado == "colocada" else [])
			for c in cells:
				if c not in extra["celulas_mudadas"]:
					extra["celulas_mudadas"].append(c)
			if cells:
				self.emit("board_changed", {"versao": self.version(), "celulas": cells})
			new = self.piece_summary(pid)
			self.emit("piece_changed", {"piece": pid})
			ch = r["changed"][0] if r["changed"] else None
			msg = (f"{pid}: contorno manual aplicado (classe {old['cls']} → {new['cls']}, cordas "
				   + "/".join(f"{x:.1f}" for x in (new["chords_mm"] or [])) + " mm)") if ch else f"{pid}: contorno igual ao atual"
			if so_aresta:
				msg = (f"{pid}: aresta gravada; a silhueta do índice voltou à automática" if ch else
					   f"{pid}: aresta gravada (só muda o desenho; a silhueta do índice fica a automática)")
			slim = {k: v for k, v in rec.items() if k not in ("tracos", "mascara_rle", "auto_contour_px", "aresta_px")}
			return {"ok": True, "piece": new, "antes": old, "mensagens": [msg], "invariantes": bad, "override": slim,
					"n_propostas": n_prop, "desfazer": desfazer, "segundos": round(time.time() - t0, 2), **extra}
		finally:
			self.wlock.release()

	# ------------------------------------------------------------ «Digitalizei esta peça de novo» (2026-12-03)
	RESCAN_KEEP = 4        # previews kept in memory (the segmented sheet of each, until «Usar a nova»)

	def rescan_preview(self, pid: str, path: str) -> dict:
		"""``POST /api/pieces/{pid}/redigitalizar/previsao``: :func:`src.leitura.rescan.prepare` of the uploaded sheet (outside
		every lock, nothing written in the project): ``{token, piece, avisos, manual, comparacao, n_pecas_folha, igual,
		reusar, img_antes, img_nova}`` or ``{error}``."""
		from src.leitura import rescan as RS
		pr = self.pr
		prev = RS.prepare(pr, pid, path)
		if prev.get("error"):
			return {"error": prev["error"]}
		import uuid
		tok = uuid.uuid4().hex[:12]
		with self.region_lock:
			store = self.__dict__.setdefault("_rescans", collections.OrderedDict())
			store[tok] = prev
			while len(store) > self.RESCAN_KEEP:
				store.popitem(last=False)
		cmp_ = prev.get("comparacao") or {}
		return {"token": tok, "piece": pid, "avisos": prev.get("avisos") or [], "manual": bool(prev.get("manual")),
				"comparacao": {k: v for k, v in cmp_.items() if k != "avisos"}, "n_pecas_folha": prev.get("n_pecas_folha"),
				"igual": bool(prev.get("igual")), "reusar": prev.get("reusar"),
				"img_antes": f"/api/pieces/{pid}.png?pose=scan&v={self.version()}",
				"img_nova": f"/api/redigitalizar/{tok}.png"}

	def rescan_png(self, tok: str) -> Optional[bytes]:
		"""``GET /api/redigitalizar/{token}.png``: the new crop of a preview (RGBA PNG), or None."""
		import cv2
		prev = (self.__dict__.get("_rescans") or {}).get(tok)
		if prev is None:
			return None
		if prev.get("res") is not None:
			rgba = prev["res"].pieces[prev["escolhida"]]["rgba"]
		else:
			sid = prev.get("reusar") or prev["antes"]["scan_id"]
			ev = next((e for e in reversed(self.pr.events()) if e.get("action") == "piece_rescanned"
					   and e.get("piece") == prev["piece"] and e["antes"]["scan_id"] == sid), None)
			fp = self.pr.p(ev["antes"]["crop_path"]) if ev is not None else None
			if fp is None or not os.path.exists(fp):
				return None
			from PIL import Image
			with Image.open(fp) as im:
				rgba = np.asarray(im.convert("RGBA"))
		ok, buf = cv2.imencode(".png", cv2.cvtColor(np.ascontiguousarray(rgba), cv2.COLOR_RGBA2BGRA))
		return buf.tobytes() if ok else None

	def rescan_apply(self, pid: str, body: dict) -> dict:
		"""``POST /api/pieces/{pid}/redigitalizar`` ``{token}`` («Usar a nova») and ``…/redigitalizar/desfazer`` |
		``…/refazer`` (``{}``): one ``piece_rescanned`` (:mod:`src.leitura.rescan`), the caches of the piece, the re-query of
		what its shape feeds (as :meth:`save_contour`), SSE. Returns ``{ok, piece, antes, mensagens, avisos, inversa,
		escritos, …}`` or ``{error}``."""
		from src.leitura import rescan as RS
		from src.projeto.confirm import _around
		from src.encaixe.query import run_query
		from src.projeto.state import LOOSE_STATES
		modo = body.get("_modo") or "aplicar"
		if not self.wlock.acquire(timeout=WRITE_WAIT_S):
			raise Busy(self.job or "ocupado")
		try:
			if self._exclusive():
				raise Busy(self.job)
			self.sync_locked()
			pr = self.pr
			if pid not in pr.pieces:
				return {"error": f"peça desconhecida {pid}"}
			before = board_snapshot(pr.board, pr.pieces, OV.latest_arestas(pr))
			old = self.piece_summary(pid)
			off = self._log_size()
			t0 = time.time()
			if modo == "aplicar":
				prev = (self.__dict__.get("_rescans") or {}).get(str(body.get("token") or ""))
				if prev is None or prev.get("piece") != pid:
					return {"error": "a pré-visualização expirou: escolhe o ficheiro outra vez"}
				r = RS.commit(pr, prev)
			else:
				ult = RS.last_rescan(pr, pid)
				if ult is None:
					return {"error": f"{pid} nunca foi digitalizada de novo"}
				if bool(ult.get("desfaz")) != (modo == "refazer"):
					return {"error": "não há nada para " + ("refazer" if modo == "refazer" else "desfazer")}
				r = RS.flip(pr, pid)
			self._known_stat = self._log_stat()
			if r.get("error"):
				return {"error": r["error"]}
			if r.get("igual"):
				return {"ok": True, "igual": True, "piece": old, "antes": old, "mensagens": ["esta folha já é a desta peça"],
						"avisos": r.get("avisos") or [], "escritos": []}
			bad = pr.check_invariants(disk=True)
			self.ready.forget(pid)
			self._pieces.clear()
			self._sheets.clear()
			self._ghosts = None
			memo = getattr(self, "_susp_pl", None)
			if memo:
				memo.pop(pid, None)
			p = pr.piece(pid)
			cells = []
			if p.estado == "colocada" and p.celula is not None:
				cells = [list(p.celula)]
				b = self._board
				if b is not None and b.get("snap") is not None:     # force a re-composition of the cell
					k = (p.celula[0] - 1) * pr.profile.cols + p.celula[1] - 1
					b["snap"] = list(b["snap"])
					b["snap"][k] = ("__redigitalizada__", None)
			n_prop = None
			if not bad:
				if p.estado == "colocada" and p.celula is not None:
					entries = run_query(pr, only_cells=_around(pr, p.celula), only_pieces=set(), use_image=self.use_image)
				elif p.estado in LOOSE_STATES or p.estado == "posicao_conhecida":
					entries = run_query(pr, only_cells=set(), only_pieces={pid}, use_image=self.use_image)
				else:
					entries = None
				if entries is not None:
					n_prop = len([e for e in entries if e.get("piece")])
			extra = self._after_write(before, [pid] if p.estado == "colocada" else [])
			for c in cells:
				if c not in extra["celulas_mudadas"]:
					extra["celulas_mudadas"].append(c)
			if cells:
				self.emit("board_changed", {"versao": self.version(), "celulas": cells})
			new = self.piece_summary(pid)
			self.emit("piece_changed", {"piece": pid})
			desfeita = modo == "desfazer"
			base = f"/api/pieces/{pid}/redigitalizar/"
			inversa = {"url": base + ("refazer" if desfeita else "desfazer"), "body": {}}
			msg = (f"{pid}: voltou à folha antiga" if desfeita else
				   f"{pid}: agora usa a folha nova ({r['scan_id']})")
			if r.get("erros"):
				activity.get("erro").error(f"redigitalização de {pid}: {'; '.join(r['erros'])}")
			return {"ok": True, "piece": new, "antes": old, "mensagens": [msg], "avisos": r.get("avisos") or [],
					"invariantes": bad, "n_propostas": n_prop, "inversa": inversa, "scan_id": r.get("scan_id"),
					"segundos": round(time.time() - t0, 2), "escritos": self._written_since(off), **extra}
		finally:
			self.wlock.release()

	def sync_locked(self) -> None:
		st = self._log_stat()
		if st != self._known_stat:
			self.pr = _open_project(self.path)
			self._known_stat = st
			self._placements = None

	def _unplace(self, pid: str, around) -> dict:
		"""Undo a placement (the cell gets its previous state) and re-query the cell and its twin."""
		from src.encaixe.query import run_query
		pr = self.pr
		try:
			p = pr.piece(pid)
			cell = p.celula
			pr.unplace(pid)
		except (StateError, ValueError) as e:
			return {"error": str(e)}
		pr.save()
		bad = pr.check_invariants(disk=True)
		entries = []
		if not bad:
			entries = run_query(pr, only_cells=around(pr, cell), only_pieces={pid}, use_image=self.use_image)
		return {"messages": [f"{pid} retirada de {tuple(cell)}"], "invariants": bad, "entries": entries}

	# ------------------------------------------------------------ import queue (src.leitura.import_queue; docs/gui-design.md §24)
	def queue_summary(self) -> Optional[dict]:
		if self.iq is None:
			return None
		with self._qcond:
			return self.iq.summary()

	def queue_json(self) -> dict:
		""" ``GET /api/import_queue``: ``{fila: snapshot (running, queued in order, the last finished), resumo}``."""
		if self.iq is None:
			return {"fila": [], "resumo": None, "ativa": False, "proximo_saco": self.proximo_saco()}
		with self._qcond:
			snap = self.iq.snapshot()
			summ = self.iq.summary()
		done = [j for j in snap if j["estado"] in ("concluido", "falhado", "cancelado")]
		keep = {j["id"] for j in done[:QUEUE_DONE_KEEP]}
		snap = [j for j in snap if j["estado"] not in ("concluido", "falhado", "cancelado") or j["id"] in keep]
		for j in snap:
			j.update(self._job_scans(j))
		return {"fila": snap, "resumo": summ, "ativa": True, "job": self.job, "proximo_saco": self.proximo_saco()}

	def _job_scans(self, j: dict) -> dict:
		"""«Apagar esta importação» (2026-12-15) for a queue row: ``{scans: the sheets this job imported, apagada: all of
		them removed, n_vivas: their pieces not set aside}`` (read only; the sheets the job found already imported are not
		its own)."""
		scans = self.pr.model.scans
		if j.get("tipo") == RELER_KIND:              # it imported nothing: no «Apagar»; the undo only for the last reading of the sheet
			from src.leitura import reler
			sid = (j.get("folhas") or [{}])[0].get("scan_id")
			ult = reler.ultima(self.pr, sid) if j.get("estado") == "concluido" else None
			txt = next((r.get("texto") for r in j.get("resultados") or [] if r.get("texto")), None)
			return {"scans": [], "apagada": False, "n_vivas": 0, "folha": sid, "folha_n": (j.get("folhas") or [{}])[0].get("n_folha"),
					"texto": txt, "desfazer": bool(ult and str(j.get("t_inicio") or "") <= ult["t"] <= str(j.get("t_fim") or "~"))}
		sids = [r.get("scan_id") for r in j.get("resultados") or [] if r.get("estado") == "ok" and r.get("scan_id") in scans]
		vivas = sum(1 for p in list(self.pr.pieces.values()) if p.scan_id in set(sids) and p.estado != "descartada")
		return {"scans": sids, "apagada": bool(sids) and all(scans[x].get("removida") for x in sids), "n_vivas": vivas}

	def _apagar_importacao(self, pr, body: dict, acao: str):
		"""``acao: apagar_importacao | repor_importacao`` of ``POST /api/confirm`` {job} or {scans} (under ``wlock``):
		:meth:`src.projeto.state.Project.remove_scans` / ``restore_scans``, an incremental re-query of those pieces, and the
		inverse request. Returns ``(r, inversa)``."""
		from src.encaixe.query import run_query
		from src.projeto.state import StateError
		sids = body.get("scans")
		jid = body.get("job")
		if isinstance(sids, str):
			sids = [sids]
		if not sids and jid:
			if self.iq is None or jid not in self.iq.state["jobs"]:
				return {"error": f"importação desconhecida {jid}"}, None
			with self._qcond:
				j = dict(self.iq.job(jid))
			if j["estado"] in ("em_fila", "a_correr"):
				return {"error": "esta importação ainda não acabou: para-a primeiro"}, None
			sids = self._job_scans(j)["scans"]
		if not isinstance(sids, list) or not sids:
			return {"error": "esta importação não tem folhas importadas"}, None
		sids = [str(x) for x in sids]
		try:
			r = pr.remove_scans(sids) if acao == "apagar_importacao" else pr.restore_scans(sids)
		except StateError as e:
			return {"error": str(e)}, None
		pr.save()
		bad = pr.check_invariants(disk=True)
		entries = [] if bad else run_query(pr, only_pieces=set(r["pieces"]), use_image=self.use_image)
		nome = "apagada" if acao == "apagar_importacao" else "reposta"
		activity.get("evento").info(f"importação {nome}: {', '.join(sids)} ({len(r['pieces'])} peças)")
		inv_body = {"acao": "repor_importacao" if acao == "apagar_importacao" else "apagar_importacao", "scans": sids}
		if jid:
			inv_body["job"] = jid
		return {"messages": [f"importação {nome}: {len(r['pieces'])} peças"], "invariants": bad, "entries": entries,
				"pieces": r["pieces"]}, {"url": "/api/confirm", "body": inv_body}

	# ------------------------------------------------------------ «Ler de novo esta folha» (2026-12-22)
	def folha_n(self, sid: str) -> Optional[int]:
		"""The number of a sheet inside its bag as «Peças» shows it («Folha 1»): order of the sheets not removed."""
		for L in self.lots_json():
			ids = [f["scan_id"] for f in L["folhas"] if not self.pr.scan_removed(f["scan_id"])]
			if sid in ids:
				return ids.index(sid) + 1
		return None

	def reler_pedir(self, sid: str) -> dict:
		"""``POST /api/scans/{sid}/reler``: queue a job that cuts the pieces of the sheet again from its own image
		(:mod:`src.leitura.reler`). Refused when the sheet cannot (removed, legacy page, image missing) or is queued."""
		from src.leitura import reler
		if self.iq is None:
			raise Busy("fila de importação desligada")
		bad = reler._recusa(self.pr, sid)
		if bad:
			return {"error": bad}
		sc = self.pr.model.scans[sid]
		with self._qcond:
			for x in self.iq.state["jobs"].values():
				if x.get("tipo") == RELER_KIND and x["estado"] in ("em_fila", "a_correr") and x["folhas"][0].get("scan_id") == sid:
					return {"error": "esta folha já está a ser lida de novo"}
			jid = self.iq.add(sc.get("lote"), [sc.get("file")], [{"scan_id": sid, "caminho": sc.get("file"), "origem": sc.get("file"),
																  "pagina": None, "n_folha": self.folha_n(sid)}], tipo=RELER_KIND)
			if not self.iq.running():
				self._queue_label_locked()
			self._qcond.notify_all()
			nome = job_name(self.iq.job(jid))
		activity.get("importar").info(f"{jid}: ler de novo {nome} ({sid})")
		self._emit_queue()
		return {"ok": True, "job": jid, "nome": nome}

	def _run_reler(self, job: dict) -> None:
		"""The job of :meth:`reler_pedir`: segmented outside the lock, written by :meth:`confirm` (``acao: reler``)."""
		from src.leitura import reler
		jid, sh, nome = job["id"], job["folhas"][0], job_name(job)
		sid, t0 = sh["scan_id"], time.time()
		self._set_job_label(f"a ler de novo: {nome}")
		self._jp(f"a ler de novo {nome}", etapa="segmentar", job=jid, k=1, n=1)
		r = reler.ler(self.pr, sid, segment=self.ingest_segment)
		if "error" not in r:
			r = self.confirm({"acao": "reler", "scan": sid}, leitura=r["seg"])
		if "error" in r:
			with self._qcond:
				self.iq.fail(jid, r["error"])
			activity.get("importar").error(f"{jid}: {nome} não foi lida de novo: {r['error']}")
			self._jp(f"ERRO: {r['error']}", etapa="erro", fim=True, job=jid)
			return
		e, secs = r["releitura"], time.time() - t0
		with self._qcond:
			self.iq.sheet(jid, 1, 1, caminho=sh.get("caminho"), estado="ok", scan_id=sid, n_pecas=e["n"], texto=e["texto"])
			self.iq.done(jid, n_folhas=1, n_pecas=e["n"], segundos=secs)
		activity.get("importar").info(f"{jid}: {nome} lida de novo em {secs:.0f} s: {e['texto']} ({e['n_mudadas']} silhuetas mudaram)")
		self._jp(f"{nome}: {e['texto']}", etapa="pronto", fim=True, job=jid, n=e["n"])

	def _reler(self, pr, body: dict, acao: str, leitura: Optional[dict]):
		"""``acao: reler`` (only with ``leitura``, from the queue) | ``reler_desfazer`` of :meth:`confirm` {scan} (under
		``wlock``): :func:`src.leitura.reler.aplicar` / ``desfazer``, the caches of those pieces, an incremental re-query
		of the pieces and of the places around the ones on the board. Returns ``(r, inversa)``."""
		from src.encaixe.query import run_query
		from src.leitura import reler
		from src.projeto.confirm import _around
		from src.projeto.state import LOOSE_STATES
		sid = str(body.get("scan") or "")
		if acao == "reler" and leitura is None:
			return {"error": "usa POST /api/scans/{folha}/reler"}, None
		r = reler.aplicar(pr, sid, leitura) if acao == "reler" else reler.desfazer(pr, sid)
		if "error" in r:
			return r, None
		ids = set(r["pecas"]) | set(r["novas"])
		for pid in ids:
			self.ready.forget(pid)
			(getattr(self, "_susp_pl", None) or {}).pop(pid, None)
		self._pieces.clear()
		self._sheets.clear()
		self._ghosts = None
		b, cells, around = self._board, [], set()
		for pid in ids:
			p = pr.piece(pid)
			if p.estado != "colocada" or p.celula is None:
				continue
			cells.append(list(p.celula))
			around |= set(_around(pr, p.celula))
			if b is not None and b.get("snap") is not None:            # force a re-composition of the cell
				b["snap"] = list(b["snap"])
				b["snap"][(p.celula[0] - 1) * pr.profile.cols + p.celula[1] - 1] = ("__releitura__", None)
		bad = pr.check_invariants(disk=True)
		soltas = {pid for pid in ids if pr.piece(pid).estado in LOOSE_STATES or pr.piece(pid).estado == "posicao_conhecida"}
		entries = [] if bad else run_query(pr, only_pieces=soltas, only_cells=around, use_image=self.use_image)
		if acao == "reler":
			n, k = len(r["pecas"]), len(r["novas"])
			txt = f"{n} peça{'s' if n != 1 else ''} com o mesmo número" + (
				f", mais {k} que faltava{'m' if k != 1 else ''}: {reler.numeros_txt(r['numeros_novas'])}" if k else "")
			info = {"scan": sid, "n": n + k, "n_mudadas": len(r["mudadas"]), "novas": r["novas"], "texto": txt}
			inversa = {"url": "/api/confirm", "body": {"acao": "reler_desfazer", "scan": sid}}
		else:
			info = {"scan": sid, "n": len(r["pecas"]), "novas": r["novas"], "texto": "voltou à leitura anterior"}
			inversa = None
		return {"messages": [info["texto"]], "invariants": bad, "entries": entries, "releitura": info, "celulas": cells,
				"pecas": sorted(ids)}, inversa

	def _emit_queue(self) -> None:
		self.emit("queue_changed", self.queue_json())

	def _queue_label_locked(self) -> None:
		"""``job`` while nothing runs: «na fila: saco N» for the next queued job, or None (under ``_qcond``). A job set
		by someone else (an exclusive one) is left alone."""
		if self.job and not self._job_queue:
			return
		nxt = self.iq.next_job() if self.iq is not None else None
		if nxt is None:
			self.job = None
			self._job_queue = False
		else:
			self._job_queue = True
			self.job = f"na fila: {job_name(nxt)}"

	def _set_job_label(self, label: str) -> None:
		with self._qcond:
			self._job_queue = True                  # flag first: a reader never sees a queue label as exclusive
			self.job = label

	def enqueue(self, lote: Optional[int], ficheiros: list, sheets: list, dpi: Optional[float] = None, *, tipo: str = "soltas",
				pagina: Optional[str] = None, auto_anchor: bool = True) -> dict:
		"""Append an import job (one bag, its sheets in order); the worker is woken. ``{ok, job, folhas, avisos, erros}``.
		``tipo`` ``montado`` / ``blocos`` (2026-11-30): one legacy page ``pagina`` (pNN), no bag (``lote`` None), run by
		the same :func:`src.leitura.legacy.ingest_page` as ``python -m src.leitura.ingest --montado/--blocos pNN [--no-auto-anchor]``."""
		if self.iq is None:
			raise Busy("fila de importação desligada")
		rel = [self._rel(f) for f in ficheiros]
		folhas = [dict(sh.to_dict(), caminho=sh.caminho) for sh in sheets]
		avisos = [f"{os.path.basename(sh.origem)}" + (f" p.{sh.pagina}" if sh.pagina else "") + f": {a}"
				  for sh in sheets for a in sh.avisos]
		erros = [sh.erro for sh in sheets if sh.erro]
		with self._qcond:
			jid = self.iq.add(None if lote is None else int(lote), rel, folhas, dpi=dpi, tipo=tipo, pagina_legado=pagina,
							  auto_anchor=auto_anchor)
			if not self.iq.running():
				self._queue_label_locked()
			self._qcond.notify_all()
		activity.get("importar").info(f"{jid}: {job_name({'lote': lote, 'tipo': tipo, 'pagina_legado': pagina})} na fila ({len(sheets)} folha{'s' if len(sheets) != 1 else ''}"
									  f"{'; ' + str(len(erros)) + ' com erro' if erros else ''})")
		self._emit_queue()
		return {"ok": True, "job": jid, "folhas": len(sheets), "avisos": avisos, "erros": erros}

	def queue_action(self, jid: str, acao: str, body: Optional[dict] = None) -> dict:
		""" ``POST /api/import_queue/{id}/cancelar | parar | repetir | mover {posicao}``."""
		if self.iq is None:
			raise Busy("fila de importação desligada")
		with self._qcond:
			if jid not in self.iq.state["jobs"]:
				raise FileNotFoundError(f"trabalho desconhecido {jid}")
			try:
				if acao == "cancelar":
					self.iq.cancel(jid)
				elif acao == "parar":
					self.iq.request_stop(jid)
				elif acao == "repetir":
					# «Importar de novo» de uma importação apagada (2026-12-15): as folhas voltam a entrar
					j = self.iq.job(jid)
					self.iq.retry(jid, concluido=j["estado"] == "concluido" and self._job_scans(j)["apagada"])
				elif acao == "mover":
					self.iq.move(jid, int((body or {}).get("posicao", 0)))
				else:
					raise ValueError(f"ação desconhecida {acao!r}")
			except QueueError as e:
				return {"error": str(e)}
			if not self.iq.running():
				self._queue_label_locked()
			self._qcond.notify_all()
		activity.get("importar").info(f"{jid}: {acao}")
		self._emit_queue()
		return dict(self.queue_json(), ok=True)

	def start_ingest(self, path: str, lote: Optional[int], dpi: Optional[float] = None) -> dict:
		"""One file for bag ``lote`` -> :meth:`enqueue` (kept for callers of the single-scan API)."""
		from src.leitura.sheets import expand_sources
		sheets = expand_sources([path], out_dir=os.path.dirname(os.path.abspath(path)))
		return self.enqueue(int(lote), [path], sheets, dpi)

	def _reencontrar(self, fp: Optional[str]) -> Optional[str]:
		"""The image of a queued sheet where it is now. The queue keeps full paths: after the whole folder of the program
		moved (D: to E:, 2026-12-21) «Importar de novo» looked for it in the old one; it is in the folder of the imports."""
		if not fp or os.path.exists(fp):
			return fp
		c = os.path.join(self.uploads, re.split(r"[\\/]", fp)[-1])
		return c if os.path.exists(c) else fp

	def _rel(self, fp: Optional[str]) -> Optional[str]:
		if not fp:
			return fp
		ap = os.path.abspath(fp)
		return os.path.relpath(ap, REPO).replace("\\", "/") if ap.lower().startswith(REPO.lower()) else ap

	def _jp(self, msg: str, **data) -> None:
		self.log(f"[importar] {msg}")
		self.job_log.append(msg)
		self.emit("ingest_progress", dict(data, msg=msg))

	def _legacy_sheet(self, base: dict, sh, job: dict) -> dict:
		"""One legacy page of an import job (2026-11-30): segmented outside the lock with the same call as
		:func:`src.leitura.legacy.ingest_page` (``segment_scan``, ``normalize_rotation=False``; ``ingest_segment`` in tests), then
		``ingest_page`` + ``save`` under ``wlock`` with that segmentation: the same writes as ``python -m src.leitura.ingest
		--montado/--blocos pNN [--no-auto-anchor]``. A page already in the project is an error (as in the CLI)."""
		from PIL import Image
		from src.leitura import legacy
		seg_fn = self.ingest_segment
		if seg_fn is None:
			from src.leitura.segmentation import segment_scan as seg_fn
		ts = time.time()
		try:
			with Image.open(sh.caminho) as im:
				photo = im.convert("RGB")
			dpi = float(sh.dpi or job.get("dpi") or self.pr.profile.dpi)
			seg = seg_fn(photo, dpi=dpi, normalize_rotation=False)
		except Exception as e:  # noqa: BLE001 - one sheet fails, the job reports it
			return dict(base, estado="erro", error=f"{type(e).__name__}: {e}", avisos=list(sh.avisos))
		if isinstance(seg, dict) and "error" in seg:
			return dict(base, estado="erro", error=f"segment_scan: {seg['error']}", avisos=list(sh.avisos))
		seg_s = time.time() - ts
		with self.wlock:
			self.sync_locked()
			tl = time.perf_counter()
			lr = legacy.ingest_page(self.pr, sh.caminho, job["tipo"], job.get("pagina_legado"),
									auto_anchor=bool(job.get("auto_anchor", True)), segment=lambda *a, **k: seg, dpi=dpi)
			if not (isinstance(lr, dict) and "error" in lr):
				self.pr.save()
			self._known_stat = self._log_stat()
			held = time.perf_counter() - tl
		if isinstance(lr, dict) and "error" in lr:
			return dict(base, estado="erro", error=lr["error"], avisos=list(sh.avisos))
		pieces = sorted(p.id for p in self.pr.pieces.values() if p.scan_id == lr["scan_id"])
		return dict(base, estado="ok", scan_id=lr["scan_id"], pieces=pieces, numbers={}, rejected=[],
					double=lr.get("double") or [], avisos=list(sh.avisos),
					legado={k: lr.get(k) for k in ("sections", "anchored", "same_as", "questions")},
					segundos_segmentar=round(seg_s, 1), segundos_wlock=round(held, 2))

	def _queue_worker(self) -> None:
		"""Thread ``fila-importacao``: wait on ``_qcond`` (woken by add / retry / move / cancel / the end of the start-up
		rule / :meth:`stop`; no polling), run the first queued job, repeat."""
		while True:
			with self._qcond:
				while not self._qstop and (self.state != "pronto" or self.iq.next_job() is None):
					self._qcond.wait()
				if self._qstop:
					return
				job = self.iq.next_job()
				self.iq.start(job["id"])
				self.job_log = []
			self._set_job_label(f"{'a ler de novo:' if job.get('tipo') == RELER_KIND else 'a importar'} {job_name(job)}")
			self._emit_queue()
			try:
				(self._run_reler if job.get("tipo") == RELER_KIND else self._run_job)(job)
			except Exception as e:  # noqa: BLE001 - the queue goes on
				self.log(traceback.format_exc())
				with self._qcond:
					if self.iq.job(job["id"])["estado"] == "a_correr":
						self.iq.fail(job["id"], f"{type(e).__name__}: {e}")
				self._jp(f"ERRO: {type(e).__name__}: {e}", etapa="erro", fim=True, job=job["id"])
			finally:
				with self._qcond:
					self.job = None                     # label first, then the flag (see _set_job_label)
					self._job_queue = False
					self._queue_label_locked()
				self._emit_queue()

	def _run_job(self, job: dict) -> None:
		"""One import job: each sheet segmented outside the lock, committed under it; one full re-query at the end."""
		from src.leitura.ingest import commit_sheet, prepare_sheet, sheet_outcome
		from src.encaixe.query import run_query
		from src.leitura.sheets import Sheet
		jid, lote = job["id"], job["lote"]
		nome = job_name(job)
		legado = (job.get("tipo") or "soltas") in LEGACY_KINDS
		alog = activity.get("importar")
		keys = set(Sheet.__dataclass_fields__)
		sheets = [Sheet(**{k: v for k, v in f.items() if k in keys}) for f in job["folhas"]]
		for sh in sheets:
			sh.caminho = self._reencontrar(sh.caminho)
		n = len(sheets)
		t0 = time.time()
		alog.info(f"{jid}: {nome}, {n} folha{'s' if n != 1 else ''}: a começar")
		rows, lock_s = [], []
		parado = False
		for k, sh in enumerate(sheets, 1):
			with self._qcond:
				parado = self.iq.stop_requested(jid)
			if parado:                                 # «Parar» (2026-12-15): stops between sheets, the done ones stay
				self._jp(f"parado a pedido antes da folha {k}/{n} ({nome})", etapa="parado", job=jid, k=k, n=n)
				break
			self._set_job_label(f"a importar {nome} (folha {k}/{n})")
			name = os.path.basename(sh.caminho or sh.origem or "?")
			base = {"k": k, "n": n, "caminho": sh.caminho, "origem": sh.origem, "pagina": sh.pagina}
			self._jp(f"folha {k}/{n}: a segmentar {name} ({nome})", etapa="segmentar", job=jid, k=k, n=n)
			if sh.erro or not sh.caminho:
				r = dict(base, estado="erro", error=sh.erro or "folha sem imagem", avisos=list(sh.avisos))
			elif legado:
				r = self._legacy_sheet(base, sh, job)
				if r["estado"] == "ok":
					lock_s.append(r["segundos_wlock"])
			else:
				ts = time.time()
				res = prepare_sheet(sh, self.pr, dpi=job.get("dpi"), segment=self.ingest_segment)
				seg_s = time.time() - ts
				with self.wlock:
					self.sync_locked()
					tl = time.perf_counter()
					cr = commit_sheet(self.pr, res, lote)
					self._known_stat = self._log_stat()
					held = time.perf_counter() - tl
				r = sheet_outcome(base, res, cr)
				if r["estado"] == "ok":
					lock_s.append(held)
					r["segundos_segmentar"], r["segundos_wlock"] = round(seg_s, 1), round(held, 2)
			rows.append(r)
			nums = sorted(r.get("numbers", {}).values())
			with self._qcond:
				self.iq.sheet(jid, k, n, caminho=self._rel(sh.caminho), estado=r["estado"], scan_id=r.get("scan_id"),
							  n_pecas=len(r.get("pieces") or []), avisos=r.get("avisos"), erro=r.get("error") or r.get("motivo"),
							  numeros=[nums[0], nums[-1]] if nums else None)
			if r["estado"] == "ok" and legado:
				lg = r.get("legado") or {}
				self._jp(f"folha {k}/{n}: {r['scan_id']}, {len(r['pieces'])} peças ({nome}); {len(lg.get('sections') or [])} grupos, "
						 f"{len(lg.get('anchored') or [])} fixados no tabuleiro, {len(lg.get('same_as') or [])} já conhecidas, "
						 f"{len(lg.get('questions') or [])} perguntas; segmentada em {r['segundos_segmentar']:.0f} s, gravada em "
						 f"{r['segundos_wlock']:.1f} s", etapa="segmentado", job=jid, k=k, n=n, scan_id=r["scan_id"],
						 n_pecas=len(r["pieces"]))
				self.emit("board_changed", {"versao": self.version(), "celulas": []})
				self.emit("grupos_changed", {"grupo": None, "acao": "importar"})
			elif r["estado"] == "ok":
				msg = (f"folha {k}/{n}: {r['scan_id']}, {len(r['pieces'])} peças no saco {lote} (números {nums[0]}–{nums[-1]}; "
					   f"{len(r['rejected'])} fragmentos rejeitados, {len(r['double'])} possivelmente duplas) em "
					   f"{r['segundos_segmentar']:.0f} s; gravada em {r['segundos_wlock']:.1f} s") if nums else \
					  f"folha {k}/{n}: {r['scan_id']} sem peças"
				self._jp(msg, etapa="segmentado", job=jid, k=k, n=n, scan_id=r["scan_id"], n_pecas=len(r["pieces"]))
				self.emit("board_changed", {"versao": self.version(), "celulas": []})
			elif r["estado"] == "ignorada":
				self._jp(f"folha {k}/{n}: ignorada, {r['motivo']}", etapa="ignorada", job=jid, k=k, n=n, scan_id=r["scan_id"])
			else:
				activity.get("importar").error(f"{jid} folha {k}/{n}: {r.get('error')}")
				self._jp(f"folha {k}/{n}: ERRO: {r.get('error')}", etapa="erro_folha", job=jid, k=k, n=n)
			for a in r.get("avisos") or []:
				alog.warning(f"{jid} folha {k}/{n}: {a}")
			self._emit_queue()
		ok = [r for r in rows if r["estado"] == "ok"]
		ign = [r for r in rows if r["estado"] == "ignorada"]
		n_pecas = sum(len(r["pieces"]) for r in ok)
		if not parado:
			with self._qcond:
				parado = self.iq.stop_requested(jid)  # «Parar» during the last sheet: the job ends stopped all the same
		if parado and not ok:
			with self._qcond:
				self.iq.stopped(jid, n_folhas=len(rows), n_pecas=0, segundos=time.time() - t0)
			alog.info(f"{jid}: {nome} parado sem folhas novas")
			self._jp(f"{nome}: parado (nenhuma folha nova)", etapa="pronto", fim=True, job=jid, n=0)
			return
		if not ok and not ign:
			err = next((r.get("error") for r in rows if r.get("error")), "nenhuma folha legível")
			with self._qcond:
				self.iq.fail(jid, err)
			alog.error(f"{jid}: falhou ({err})")
			self._jp(f"ERRO: {err}", etapa="erro", fim=True, job=jid)
			return
		propostas, q_s = None, None
		if ok or job.get("tentativas", 0) > 1:
			self._set_job_label(f"a importar {nome} (consulta)")
			self._jp("a procurar gémeas e pares para todas as peças soltas (lista completa; pode demorar alguns minutos)",
					 etapa="consultar", job=jid)
			with self.wlock:
				self.sync_locked()
				tq = time.perf_counter()
				entries = run_query(self.pr, use_image=self.use_image)
				self._known_stat = self._log_stat()
				q_s = time.perf_counter() - tq
			mine_ids = {pid for r in ok for pid in r["pieces"]}
			mine = [e for e in entries if e.get("piece") in mine_ids]
			propostas = len(mine)
			self._placements = None
			self._alta = None
			self._holes = None
			self._suspeitas = None
			self.emit("fetch_changed", {})
			self.emit("board_changed", {"versao": self.version(), "celulas": []})
			try:
				self.holes_json(wait=False)
			except Exception as e:  # noqa: BLE001
				self.log(f"[servidor] buracos não relançados: {e}")
			self._emit_suspeitas()
		secs = time.time() - t0
		with self._qcond:
			if parado:
				self.iq.stopped(jid, n_folhas=len(rows), n_pecas=n_pecas, propostas=propostas, segundos=secs)
			else:
				self.iq.done(jid, n_folhas=n, n_pecas=n_pecas, propostas=propostas, segundos=secs,
							 wlock_folhas_s=[round(x, 2) for x in lock_s], wlock_consulta_s=None if q_s is None else round(q_s, 1))
		if parado:
			alog.info(f"{jid}: {nome} parado a pedido depois de {len(rows)} de {n} folhas; {n_pecas} peças ficam")
		lk = (f"wlock: {', '.join(f'{x:.1f}' for x in lock_s)} s por folha" if lock_s else "wlock: sem gravações") + \
			 (f", consulta {q_s:.1f} s" if q_s is not None else "")
		alog.info(f"{jid}: {nome} concluído em {secs:.0f} s: {len(ok)} folhas importadas, {len(ign)} ignoradas, "
				  f"{len(rows) - len(ok) - len(ign)} com erro; {n_pecas} peças; {lk}")
		txt = (f"{nome}: {n_pecas} peças em {len(ok)} folha{'s' if len(ok) != 1 else ''}"
			   + (f", {len(ign)} já importada{'s' if len(ign) != 1 else ''}" if ign else "")
			   + (f"; {propostas} propostas para estas peças" if propostas is not None else "") + f" ({secs:.0f} s)")
		self._jp(txt, etapa="pronto", fim=True, job=jid, n=n_pecas, propostas=propostas,
				 scan_id=(ok[-1]["scan_id"] if ok else None))


# ---------------------------------------------------------------- routes
class _SpecAbort(Exception):
	"""A speculation stopped because the log version moved (or the server is closing)."""


class _SpecGui(Gui):
	"""The Montar of a speculative state (:meth:`Gui._spec_compute`): the methods of :class:`Gui` over a
	:class:`src.encaixe.especular.SpecProject`, with the hole ranking, the «Vai buscar» list and the placements given (never
	read from disk), version :data:`src.encaixe.especular.SPEC_VERSION`, no events, no logging. Shares the base's caches that
	are keyed by content; every cache keyed by the log version starts empty."""

	def __init__(self, base: Gui, pr, holes: dict, fetch: dict, placements: dict):  # noqa: D107 - no Gui.__init__ on purpose
		from src.encaixe.especular import SPEC_VERSION
		self.__dict__.update(base.__dict__)
		self.pr = pr
		self._spec_holes, self._spec_fetch, self._spec_pl = holes, fetch, placements
		self._spec_ver = SPEC_VERSION
		self._alta = None
		self._gcards = None
		self._fetch = None
		self._placements = None
		self._holes = None
		self._holes_prev = None
		self._holes_thread = None
		self._suspeitas = None

	def version(self) -> int:
		return self._spec_ver

	def montar_json(self, saco_atual: Optional[int] = None) -> dict:
		"""Always computed: the base's Montar cache (shared through ``__dict__``) is keyed by the live state."""
		return self._montar_compute(saco_atual)

	def render_version(self) -> tuple:
		return (self._spec_ver, 0)

	def holes_json(self, *, wait: bool = False) -> dict:
		return self._spec_holes

	def fetch(self) -> dict:
		return self._spec_fetch

	def placements(self) -> dict:
		return self._spec_pl

	def emit(self, name: str, data=None) -> None:
		pass

	def log(self, *a, **k) -> None:
		pass


def create_app(gui: Gui):
	"""FastAPI app over ``gui`` (API under ``/api``, the static frontend ``src/interface/web`` at ``/``)."""
	from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
	from fastapi.middleware.gzip import GZipMiddleware
	from fastapi.responses import JSONResponse, Response, StreamingResponse
	from fastapi.staticfiles import StaticFiles

	class JSON(JSONResponse):
		def render(self, content) -> bytes:
			# inf / NaN are not JSON: ``json.dumps`` would write ``Infinity`` and the browser's JSON.parse would fail
			# (seen with ``margin`` when d1 = 0, ronda 8); they become null
			return json.dumps(_finite(content), ensure_ascii=False, default=_json_default).encode("utf-8")

	app = FastAPI(title="Puzzle Piece Finder — mesa de montagem", docs_url="/api/docs", openapi_url="/api/openapi.json")
	app.add_middleware(GZipMiddleware, minimum_size=2000, compresslevel=GZIP_LEVEL)
	app.add_middleware(DetailFirst, gui=gui)      # P-a: the detail goes before /api/board, /api/ghosts, /api/montar, /api/grupos
	app.add_middleware(Idempotent)                # frente B: a POST repeated by the browser (same X-Pedido) runs once
	app.state.gui = gui

	@app.middleware("http")
	async def _slow_requests(request: Request, call_next):
		"""One activity line per request slower than :data:`src.projeto.activity.SLOW_REQUEST_S`; nothing for the rest."""
		t0 = time.perf_counter()
		resp = await call_next(request)
		path = request.url.path
		if not path.startswith("/api/") and "cache-control" not in resp.headers:
			# the page files (js/css/html) are revalidated (ETag) on every load: a browser with a stale core.js next to a
			# new app.js would throw «watchConnection is not defined» (F2c, item 2)
			resp.headers["Cache-Control"] = "no-cache"
		if path != "/api/events":
			activity.slow_request(request.method, path + (f"?{request.url.query}" if request.url.query else ""),
								  time.perf_counter() - t0, resp.status_code)
		return resp

	def ready():
		gui.sync()
		if gui.state != "pronto":
			raise HTTPException(503, detail={"a_preparar": True, "log": gui.prep_log[-20:]})

	def img(data: bytes, media: str, cache: bool = True) -> Response:
		return Response(data, media_type=media, headers={"Cache-Control": "private, max-age=3600" if cache else "no-store"})

	def guard(fn):
		try:
			return fn()
		except Superseded as e:
			raise HTTPException(409, detail=str(e))
		except Busy as e:
			raise HTTPException(409, detail=f"ocupado: {e}")
		except FileNotFoundError as e:
			raise HTTPException(404, detail=str(e))
		except (ValueError, StateError) as e:
			raise HTTPException(400, detail=str(e))

	@app.get("/api/status")
	def status():
		gui.sync()
		return JSON(gui.status_json())

	@app.get("/api/board")
	def board(ui: Optional[str] = None):           # ``ui`` aceite e ignorado (a GUI pede ?ui=novo; F6 passo 2)
		ready()
		gui.after_detail()             # P-a: a detail region being composed goes first (at most DETALHE_ESPERA_S)
		with gui.foreground():         # the reload after a write: the background jobs yield (DETALHE.md §13)
			return JSON(gui.read(gui.board_json))

	@app.get("/api/legend")
	def legend(ui: Optional[str] = None):          # idem
		return JSON(legend_for(gui.pr.profile))

	@app.get("/api/testes")
	def testes():
		ready()
		gui.after_detail()
		with gui.foreground():
			return JSON(gui.read(gui.testes_json))

	@app.post("/api/especular")
	async def post_especular(request: Request):
		"""2026-12-01 (ponto A): the state after a card's «Encaixa» / «Não encaixa», computed in the background on the
		current log version, never written (:meth:`Gui.especular`); ``espera`` = seconds to wait for it (<= 30)."""
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		try:
			espera = max(0.0, min(30.0, float(body.get("espera") or 0)))
		except (TypeError, ValueError):
			espera = 0.0
		return JSON(await asyncio.to_thread(lambda: gui.especular(body, wait_s=espera)))

	@app.get("/api/montar")
	def montar(saco: Optional[int] = None):
		ready()
		gui.after_detail()             # P-a: a detail region being composed goes first (at most DETALHE_ESPERA_S)
		with gui.foreground():         # the reload after a write: the background jobs yield (DETALHE.md §13)
			return JSON(gui.read(lambda: gui.montar_json(saco)))

	from fastapi.responses import FileResponse, RedirectResponse

	def _page(path: str):
		"""A página principal de uma GUI: ``Cache-Control: no-cache`` (o browser revalida sempre; o do telemóvel não
		mostra uma versão guardada da página)."""
		return FileResponse(path, media_type="text/html", headers={"Cache-Control": "no-cache"})

	def _to(url: str, request: Request):
		q = request.url.query
		return RedirectResponse(url + (f"?{q}" if q else ""), status_code=307)

	@app.get("/", include_in_schema=False)
	def root(ui: Optional[str] = None):
		"""A GUI (a nova desde a F6; ``/?ui=novo`` também, de marcadores antigos)."""
		return _page(os.path.join(NOVO_DIR, "index.html"))

	@app.get("/novo", include_in_schema=False)
	@app.get("/novo/", include_in_schema=False)
	@app.get("/novo/index.html", include_in_schema=False)
	@app.get("/index.html", include_in_schema=False)
	def novo_redirect(request: Request):
		"""Marcadores e ligações de telemóvel antigos (``/novo/``) e ``/index.html`` levam a ``/`` (com a pesquisa)."""
		return _to("/", request)

	@app.get("/antiga", include_in_schema=False)
	@app.get("/antiga/", include_in_schema=False)
	@app.get("/antiga/index.html", include_in_schema=False)
	def antiga_redirect(request: Request):
		"""F6 passo 2 (2026-12-06): a GUI antiga saiu; marcadores antigos de ``/antiga/`` levam à nova em ``/``."""
		return _to("/", request)

	@app.get("/api/board.jpg")
	def board_jpg(ppc: float = BOARD_PPC, region: Optional[str] = None, v: Optional[str] = None, contorno: int = 1,
				  x_detail_client: Optional[str] = Header(None), x_detail_seq: Optional[int] = Header(None)):
		ready()
		prof = gui.pr.profile
		reg = _region_param(region, prof.rows, prof.cols)
		cid = x_detail_client[:64] if x_detail_client and reg is not None and x_detail_seq is not None else None
		data = guard(lambda: gui.board_jpg(ppc, reg, client=cid, seq=x_detail_seq if cid else None, contorno=bool(contorno)))
		return img(data, "image/jpeg", cache=v is not None)

	@app.get("/api/cell/{l}/{c}")
	def cell(l: int, c: int):
		ready()
		if not gui.pr.profile.in_grid(l, c):
			raise HTTPException(404, detail=f"célula ({l}, {c}) fora da grelha")
		return JSON(gui.read(lambda: gui.cell_json(l, c)))

	@app.post("/api/cell/{l}/{c}/verificar")
	async def cell_verify(l: int, c: int, request: Request):
		"""As 3 verificações de «Pôr uma peça à mão» (F2): sem o bloqueio de escrita (DETALHE.md §8)."""
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		th = body.get("theta_deg")
		r = await asyncio.to_thread(lambda: guard(lambda: gui.verify_json(l, c, str(body.get("piece") or ""),
																		   None if th is None else float(th))))
		return JSON(r, status_code=400 if "error" in r else 200)

	@app.get("/api/cell/{l}/{c}/zoom.jpg")
	def cell_zoom(l: int, c: int, side: str = "both", dpi: float = 300, v: Optional[str] = None):
		ready()
		if not gui.pr.profile.in_grid(l, c):
			raise HTTPException(404, detail=f"célula ({l}, {c}) fora da grelha")
		return img(guard(lambda: gui.zoom_jpg(l, c, side, dpi)), "image/jpeg", cache=v is not None)

	@app.get("/api/pieces/lookup")
	def piece_lookup(saco: Optional[str] = None, n: Optional[str] = None):
		"""«Saco N · nº X» → a peça e o estado em palavras (F2, «Pôr uma peça à mão»)."""
		ready()
		r = gui.read(lambda: gui.lookup_json(saco, n))
		return JSON(r, status_code=400 if "error" in r else 200)

	@app.get("/api/pieces/{pid}.png")
	def piece_png(pid: str, pose: str = "board", size: int = 220, v: Optional[str] = None, theta: Optional[float] = None,
				  desenho: int = 0, l: Optional[int] = None, c: Optional[int] = None, contorno: int = 1):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		if (l is None) != (c is None):
			raise HTTPException(400, detail="a proposta precisa de linha e coluna")
		cell = None if l is None else (l, c)
		with gui.foreground() if cell is not None else contextlib.nullcontext():
			data, used, why, theta = guard(lambda: gui.piece_png(pid, pose, size, theta=theta, desenho=bool(desenho),
																cell=cell, outline=bool(contorno)))
		r = img(data, "image/png", cache=v is not None)
		r.headers["X-Pose"] = used
		if theta is not None:
			r.headers["X-Pose-Theta"] = f"{float(theta):.2f}"
		return r

	@app.get("/api/pieces/{pid}")
	def piece(pid: str):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")

		def run():
			d = gui.piece_summary(pid)
			th, why = gui.board_pose(pid)
			d.update(pose_tabuleiro=th, pose_origem=why,
					 propostas=[dict(e, razoes_txt=plain_reasons(e, gui.pr.profile),
									 origem_txt=ORIGIN_TXT.get(e.get("origin"), e.get("origin")),
									 grupo=fetch_group(gui.pr, e)) for e in gui.fetch_entries()
								if e.get("piece") == pid],
					 reports_abertos=gui._open_reports_by_piece().get(pid, []),
					 img=f"/api/pieces/{pid}.png?pose=board", img_scan=f"/api/pieces/{pid}.png?pose=scan",
					 folha=f"/api/sheets/{gui.pr.piece(pid).scan_id}.jpg?highlight={pid}")
			return d
		return JSON(gui.read(run))

	@app.get("/api/pieces/{pid}/pose")
	def piece_pose(pid: str):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		try:
			return JSON(guard(lambda: gui.read(lambda: gui.pose_json(pid))))
		except HTTPException as e:
			if e.status_code == 400:
				return JSON({"error": str(e.detail)}, status_code=400)
			raise

	async def _pose_post(request: Request, fn, body_needed: bool = True):
		ready()
		body = {}
		if body_needed:
			try:
				body = await request.json()
			except ValueError:
				return JSON({"error": "corpo JSON inválido"}, status_code=400)
			if not isinstance(body, dict):
				return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		try:
			r = await asyncio.to_thread(lambda: guard(lambda: fn(body)))
		except HTTPException as e:
			if e.status_code == 400:
				return JSON({"error": str(e.detail)}, status_code=400)
			raise
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.post("/api/pieces/{pid}/pose/avaliar")
	async def piece_pose_evaluate(pid: str, request: Request):
		return await _pose_post(request, lambda body: gui.read(lambda: gui.pose_evaluate(pid, body)))

	@app.post("/api/pieces/{pid}/pose")
	async def piece_pose_set(pid: str, request: Request):
		return await _pose_post(request, lambda body: gui.set_pose(pid, body))

	@app.post("/api/pieces/{pid}/pose/repor")
	async def piece_pose_clear(pid: str, request: Request):
		return await _pose_post(request, lambda body: gui.clear_pose(pid), body_needed=False)

	@app.get("/api/pieces/{pid}/contorno")
	def piece_contour(pid: str):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		return JSON(guard(lambda: gui.read(lambda: gui.contour_json(pid))))

	@app.get("/api/pieces/{pid}/contorno.png")
	def piece_contour_png(pid: str, v: Optional[str] = None):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		return img(guard(lambda: gui.contour_png(pid)), "image/png", cache=v is not None)

	@app.get("/api/pieces/{pid}/contorno/historico")
	def piece_contour_history(pid: str):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		return JSON(gui.read(lambda: gui.contour_history(pid)))

	@app.get("/api/pieces/{pid}/contorno/historico/{n}.png")
	def piece_contour_history_png(pid: str, n: int, v: Optional[str] = None):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		try:
			data = gui.read(lambda: gui.contour_history_png(pid, n))
		except ValueError as e:
			raise HTTPException(404, detail=str(e))
		return img(data, "image/png", cache=v is not None)

	@app.post("/api/pieces/{pid}/contorno/resolver")
	async def piece_contour_solve(pid: str, request: Request):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		try:
			r = await asyncio.to_thread(lambda: gui.contour_solve(pid, body))
		except ValueError as e:
			return JSON({"error": str(e)}, status_code=400)
		except FileNotFoundError as e:
			raise HTTPException(404, detail=str(e))
		return JSON(r)

	@app.post("/api/pieces/{pid}/contorno/repor")
	async def piece_contour_reset(pid: str, request: Request):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		r = await asyncio.to_thread(lambda: guard(lambda: gui.reset_contour(pid, body)))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.post("/api/pieces/{pid}/contorno")
	async def piece_contour_save(pid: str, request: Request):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		r = await asyncio.to_thread(lambda: guard(lambda: gui.save_contour(pid, body)))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.post("/api/pieces/{pid}/redigitalizar/previsao")
	async def piece_rescan_preview(pid: str, file: Optional[UploadFile] = File(None)):
		"""«Digitalizei esta peça de novo»: the new sheet (one image or a one-page PDF), segmented here; nothing
		is written in the project (the file is kept in the uploads folder, as an import)."""
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		if file is None or not (file.filename or ""):
			raise HTTPException(400, detail="nenhum ficheiro")
		p = gui.pr.piece(pid)
		os.makedirs(gui.uploads, exist_ok=True)
		stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
		name = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(file.filename or "scan.jpg"))
		pre = f"lote{int(p.lote):02d}_" if p.lote is not None else ""
		dst = os.path.join(gui.uploads, f"{pre}{stamp}_redigitalizar_{pid}_{name}")
		with open(dst, "wb") as f:
			while True:
				chunk = await file.read(1 << 20)
				if not chunk:
					break
				f.write(chunk)
		r = await asyncio.to_thread(lambda: gui.rescan_preview(pid, dst))
		if "error" in r or r.get("igual") or r.get("reusar"):
			# a sheet already in the project (or refused): the copy just written is not needed
			try:
				from src.projeto.state import file_sha256
				if r.get("error") or gui.pr.scan_by_sha256(file_sha256(dst)) is not None:
					os.remove(dst)
			except OSError:
				pass
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.get("/api/redigitalizar/{tok}.png")
	def rescan_png(tok: str):
		ready()
		b = gui.rescan_png(tok)
		if b is None:
			raise HTTPException(404, detail="pré-visualização desconhecida")
		return Response(b, media_type="image/png", headers={"Cache-Control": "no-store"})

	@app.post("/api/pieces/{pid}/redigitalizar")
	async def piece_rescan_apply(pid: str, request: Request):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		body = {k: v for k, v in body.items() if k != "_modo"}
		r = await asyncio.to_thread(lambda: guard(lambda: gui.rescan_apply(pid, body)))
		return JSON(r, status_code=400 if "error" in r else 200)

	@app.post("/api/pieces/{pid}/redigitalizar/{modo}")
	async def piece_rescan_flip(pid: str, modo: str):
		ready()
		if pid not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {pid}")
		if modo not in ("desfazer", "refazer"):
			raise HTTPException(404, detail=f"modo desconhecido {modo}")
		r = await asyncio.to_thread(lambda: guard(lambda: gui.rescan_apply(pid, {"_modo": modo})))
		return JSON(r, status_code=400 if "error" in r else 200)

	@app.get("/api/fetch")
	def fetch():
		ready()
		return JSON(gui.read(gui.fetch_json))

	@app.get("/api/sheets/{scan_id}.jpg")
	def sheet(scan_id: str, highlight: Optional[str] = None, max: int = SHEET_MAX_PX, v: Optional[str] = None):
		ready()
		if highlight and highlight not in gui.pr.pieces:
			raise HTTPException(404, detail=f"peça desconhecida {highlight}")
		return img(guard(lambda: gui.sheet_jpg(scan_id, highlight, max)), "image/jpeg", cache=v is not None)

	@app.get("/api/ghosts")
	def ghosts():
		ready()
		gui.after_detail()             # P-a: a detail region being composed goes first (at most DETALHE_ESPERA_S)
		with gui.foreground():         # the reload after a write: the background jobs yield (DETALHE.md §13)
			return JSON({"versao": gui.version(), "rotacao_gemea_deg": gui.pr.profile.twin_rotation_deg(),
						 "fantasmas": gui.ghosts()})

	@app.get("/api/lots")
	def lots():
		ready()
		return JSON(gui.read(gui.lots_json))

	@app.get("/api/pecas")
	def pecas():
		ready()
		gui.after_detail()             # P-a: a detail region being composed goes first (as /api/montar)
		with gui.foreground():
			return JSON(gui.read(gui.pecas_json))

	@app.get("/api/grupos")
	def grupos_list():
		ready()
		gui.after_detail()             # 2026-11-24: loaded in the background right after «pronto», it slowed the 1st jump
		return JSON(gui.grupos_json())

	@app.get("/api/grupos/{gid}.png")
	def grupo_png(gid: str, rot: int = 0, ppc: Optional[float] = None):
		ready()
		gui.after_detail()             # 2026-11-24: same rule as /api/grupos (reads only; the writes never wait)
		return img(guard(lambda: gui.grupo_png(gid, rot, ppc)), "image/png")

	async def _grupo_post(request: Request, fn):
		ready()
		try:
			raw = await request.body()
			body = json.loads(raw) if raw.strip() else {}
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			raise HTTPException(400, detail="corpo JSON inválido")
		r = await asyncio.to_thread(lambda: guard(lambda: fn(body)))
		if "error" in r:
			code = r.pop("_http", 409)
			return JSON(r, status_code=code)
		return JSON(r)

	@app.post("/api/grupos/{gid}/mostrar")
	async def post_grupo_mostrar(gid: str, request: Request):
		return await _grupo_post(request, lambda b: gui.grupo_mostrar(gid, b))

	@app.post("/api/grupos/{gid}/mover")
	async def post_grupo_mover(gid: str, request: Request):
		return await _grupo_post(request, lambda b: gui.grupo_mover(gid, b))

	@app.post("/api/grupos/{gid}/tirar")
	async def post_grupo_tirar(gid: str, request: Request):
		return await _grupo_post(request, lambda b: gui.grupo_tirar(gid))

	@app.post("/api/grupos/{gid}/fixar")
	async def post_grupo_fixar(gid: str, request: Request):
		return await _grupo_post(request, lambda b: gui.grupo_fixar(gid, b))   # the body has a say only for a Montar card (F4b)

	@app.post("/api/grupos/{gid}/rejeitar")
	async def post_grupo_rejeitar(gid: str, request: Request):
		return await _grupo_post(request, lambda b: gui.grupo_rejeitar(gid, b))

	@app.get("/api/grupos/propostas")
	def grupos_propostas():
		ready()
		gui.after_detail()
		return JSON(gui.propostas_json())

	@app.get("/api/grupos/propostas/{prop_id}.png")
	def grupo_proposta_png(prop_id: str, ppc: Optional[float] = None, lugares: Optional[str] = None,
						   novas: Optional[str] = None, so: int = 0):
		ready()
		gui.after_detail()
		return img(guard(lambda: gui.proposta_png(prop_id, ppc, lugares, novas, bool(so))), "image/png")

	@app.post("/api/grupos/propostas/{prop_id}/mover")
	async def grupo_proposta_mover(prop_id: str, request: Request):
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			raise HTTPException(400, detail="corpo JSON inválido")
		r = await asyncio.to_thread(lambda: guard(lambda: gui.proposta_mover(prop_id, body)))
		return JSON(r, status_code=400 if "error" in r else 200)

	@app.post("/api/confirm")
	async def post_confirm(request: Request):
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		r = await asyncio.to_thread(lambda: guard(lambda: gui.card_write(lambda: gui.confirm(body))))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.post("/api/report")
	async def post_report(request: Request):
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		r = await asyncio.to_thread(lambda: guard(lambda: gui.add_report(body)))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.post("/api/report/{rid}/edit")
	async def post_report_edit(rid: str, request: Request):
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		for k in ("tipo", "texto"):
			if body.get(k) is not None and not isinstance(body[k], str):
				return JSON({"error": f"{k} deve ser texto"}, status_code=400)
		r = await asyncio.to_thread(lambda: guard(lambda: gui.edit_report(rid, body)))
		if "error" in r:
			return JSON(r, status_code=404 if "relatório desconhecido" in r["error"] else 400)
		return JSON(r)

	@app.post("/api/report/{rid}/estado")
	async def post_report_estado(rid: str, request: Request):
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		nota = body.get("nota")
		if nota is not None and not isinstance(nota, str):
			return JSON({"error": "nota deve ser texto"}, status_code=400)
		acao = body.get("acao")
		if not isinstance(acao, str):
			return JSON({"error": "falta a acao"}, status_code=400)
		r = await asyncio.to_thread(lambda: guard(lambda: gui.set_report_state(rid, acao, nota or "")))
		if "error" in r:
			return JSON(r, status_code=404 if "relatório desconhecido" in r["error"] else 400)
		return JSON(r)

	@app.get("/api/reports")
	def get_reports(todos: bool = False, eliminados: bool = False):
		ready()
		from src.projeto import reports
		return JSON({"reports": reports.list_reports(gui.pr, only_open=not todos, eliminados=eliminados)})

	@app.get("/api/recortes_voto")
	def get_recortes_voto():
		ready()
		return JSON(gui.read(gui.recortes_voto_json))

	@app.get("/api/recortes_voto/img/{pid}/{letra}.jpg")
	def get_recortes_voto_img(pid: str, letra: str, v: Optional[str] = None):
		from src.interface import recortes_voto as RV
		ready()
		if pid not in {x for x, _ in RV.pecas(gui.pr)}:
			raise HTTPException(404, detail="peça fora da ronda")
		try:
			data = gui.read(lambda: RV.imagem(gui.pr, pid, letra))
		except ValueError as e:
			raise HTTPException(404, detail=str(e))
		return img(data, "image/jpeg", cache=v is not None)

	@app.post("/api/recortes_voto/votar")
	async def post_recortes_voto(request: Request):
		return await _grupo_post(request, gui.recortes_voto_votar)

	@app.get("/api/recortes_voto/{pid}")
	def get_recortes_voto_peca(pid: str):
		from src.interface import recortes_voto as RV
		ready()
		if pid not in {x for x, _ in RV.pecas(gui.pr)}:
			raise HTTPException(404, detail="peça fora da ronda")
		return JSON(gui.read(lambda: RV.peca(gui.pr, pid)))

	@app.get("/api/previsoes")
	def get_previsoes():
		ready()
		return JSON(gui.previsoes_json())

	@app.get("/api/rejeicoes")
	def get_rejeicoes():
		ready()
		return JSON(gui.read(gui.rejeicoes_json))

	@app.get("/api/relot/previsao")
	def get_relot_previsao(scan: str, lote: int):
		ready()
		r = gui.read(lambda: gui.relot_preview(scan, lote))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.get("/api/suspeitas")
	def get_suspeitas():
		ready()
		return JSON(gui.read(gui.suspeitas_json))

	async def _suspect_post(request: Request, fn):
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		r = await asyncio.to_thread(lambda: guard(lambda: fn(body)))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.post("/api/suspeitas/{piece}/falso-alarme")
	async def post_falso_alarme(piece: str, request: Request):
		return await _suspect_post(request, lambda body: gui.dismiss_suspect(piece, body))

	@app.post("/api/suspeitas/{piece}/restaurar")
	async def post_restaurar_suspeita(piece: str, request: Request):
		return await _suspect_post(request, lambda body: gui.restore_suspect(piece, body))

	@app.get("/api/holes")
	def get_holes():
		ready()
		return JSON(gui.holes_json())

	@app.get("/api/holes/alta")
	def get_holes_alta():
		ready()
		return JSON(gui.read(gui.alta_json))

	@app.get("/api/holes/uma_vizinha")
	def get_holes_uma_vizinha():
		ready()
		return JSON(gui.read(gui.uma_json))

	@app.get("/api/holes/testar")
	def get_holes_testar():
		ready()
		return JSON(gui.read(gui.testar_json))

	@app.post("/api/holes/alta/reativar")
	async def post_holes_alta_reativar(request: Request):
		ready()
		try:
			body = await request.json()
		except ValueError:
			body = {}
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		r = await asyncio.to_thread(lambda: guard(lambda: gui.resume_alta(body)))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	# --- F2c: browser errors (``core.js`` hooks) → one ``erro_cliente`` activity line each
	CLI_ERR_MAX_BYTES = 4096        # body read and every line written is cut at this size
	CLI_ERR_PER_MIN = 20            # per client (IP): beyond this, 429 and no line
	cli_err_seen: dict = {}

	def cli_err_line(raw: bytes) -> str:
		"""One short line from the (cut) body: a JSON object from ``core.js`` or, if it is not one, the text itself."""
		def one(v, n: int) -> str:
			return " ".join(str(v if v is not None else "").replace("\r", " ").replace("\n", " | ").split())[:n]
		try:
			d = json.loads(raw.decode("utf-8", errors="replace"))
		except ValueError:
			d = None
		if not isinstance(d, dict):
			d = {"tipo": "?", "mensagem": raw.decode("utf-8", errors="replace")}
		parts = [f"{one(d.get('tipo'), 30) or '?'}: {one(d.get('mensagem'), 400)}"]
		for k, n, pre in (("fonte", 300, "@ "), ("pagina", 100, "página "), ("ua", 200, "ua "), ("stack", 1500, "stack ")):
			if d.get(k):
				parts.append(pre + one(d[k], n))
		return " · ".join(parts).encode("utf-8")[:CLI_ERR_MAX_BYTES].decode("utf-8", errors="ignore")

	@app.post("/api/cliente/erro")
	async def post_cliente_erro(request: Request):
		now = time.monotonic()
		who = request.client.host if request.client else "?"
		hits = cli_err_seen.setdefault(who, collections.deque())
		while hits and now - hits[0] > 60.0:
			hits.popleft()
		if len(cli_err_seen) > 1000:
			for k in [k for k, v in cli_err_seen.items() if not v or now - v[-1] > 60.0]:
				cli_err_seen.pop(k, None)
			hits = cli_err_seen.setdefault(who, hits)
		if len(hits) >= CLI_ERR_PER_MIN:
			return Response(status_code=429)
		raw = b""
		async for chunk in request.stream():          # at most 4 KB are read, however big the body is
			raw += chunk
			if len(raw) >= CLI_ERR_MAX_BYTES:
				break
		raw = raw[:CLI_ERR_MAX_BYTES]
		if not raw.strip():
			return JSON({"error": "corpo vazio"}, status_code=400)
		if cli_err_alheio(raw):
			return Response(status_code=204)       # frente B: the Brave wallet's own script, not ours: no line
		hits.append(now)
		activity.get("erro_cliente").warning(cli_err_line(raw))
		return Response(status_code=204)

	@app.get("/api/atividade")
	def get_atividade(desde: Optional[int] = None, n: int = 300):
		return JSON(gui.activity_json(desde, max(1, min(int(n), 1000))))

	@app.get("/api/holes/{l}/{c}")
	def get_hole(l: int, c: int):
		ready()
		if not gui.pr.profile.in_grid(l, c):
			raise HTTPException(404, detail=f"célula ({l},{c}) fora da grelha")
		r = guard(lambda: gui.read(lambda: gui.hole_json(l, c)))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	async def _hole_post(l: int, c: int, request: Request, confirm_it: bool):
		ready()
		try:
			body = await request.json()
		except ValueError:
			raise HTTPException(400, detail="corpo JSON inválido")
		if not isinstance(body, dict):
			return JSON({"error": "o corpo deve ser um objeto JSON"}, status_code=400)
		r = await asyncio.to_thread(lambda: guard(lambda: gui.card_write(lambda: gui.hole_action(l, c, body, confirm_it=confirm_it))))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.post("/api/holes/{l}/{c}/confirmar")
	async def post_hole_confirmar(l: int, c: int, request: Request):
		return await _hole_post(l, c, request, True)

	@app.post("/api/holes/{l}/{c}/rejeitar")
	async def post_hole_rejeitar(l: int, c: int, request: Request):
		return await _hole_post(l, c, request, False)

	@app.get("/api/reports/{rid}/captura")
	def get_report_captura(rid: str):
		ready()
		fp = gui.report_capture(rid)
		if not fp:
			raise HTTPException(404, detail="sem captura")
		with open(fp, "rb") as f:
			data = f.read()
		return img(data, "image/png" if fp.lower().endswith(".png") else "image/jpeg", cache=False)

	@app.post("/api/ingest")
	async def post_ingest(lote: Optional[str] = Form(None), dpi: Optional[str] = Form(None),
						  files: Optional[list[UploadFile]] = File(None), file: Optional[UploadFile] = File(None),
						  tipo: Optional[str] = Form(None), pagina: Optional[str] = Form(None),
						  auto_anchor: Optional[str] = Form(None)):
		"""One or more files (images / PDF) of bag ``lote`` -> one job at the end of the import queue (never 409 for an
		import in progress). ``dpi`` empty = the file decides (PDF MediaBox / JFIF), else 300.

		``tipo`` (2026-11-30): ``soltas`` (default, ``lote`` required), ``montado`` or ``blocos``: one legacy page
		(exactly one file of one sheet), ``pagina`` pNN, ``auto_anchor`` (default on; off = ``--no-auto-anchor``), no
		bag: the job runs the CLI's ``python -m src.leitura.ingest --montado/--blocos pNN``."""
		from src.leitura.sheets import expand_sources, safe_stem
		ready()
		ups = [f for f in (files or []) if f is not None and (f.filename or "")] + ([file] if file is not None else [])
		if not ups:
			raise HTTPException(400, detail="nenhum ficheiro")
		tipo = (tipo or "soltas").strip()
		if tipo not in ("soltas",) + LEGACY_KINDS:
			raise HTTPException(400, detail=f"tipo de folha inválido {tipo!r} (soltas | montado | blocos)")
		legado = tipo in LEGACY_KINDS
		aa = True
		if legado:
			pagina = (pagina or "").strip().lower()
			if re.fullmatch(r"\d{1,3}", pagina):
				pagina = f"p{int(pagina):02d}"
			if not re.fullmatch(r"p\d{1,3}", pagina):
				raise HTTPException(400, detail=f"página inválida {pagina!r}: escreve pNN, por exemplo p05")
			if len(ups) != 1:
				raise HTTPException(400, detail="uma folha de montadas ou de blocos vai sozinha (um ficheiro)")
			aa = str(auto_anchor if auto_anchor is not None else "1").strip().lower() not in ("0", "false", "nao", "não", "off", "")
			lote = None
		else:
			try:
				lote = int(str(lote).strip())
			except (TypeError, ValueError):
				raise HTTPException(400, detail="falta o nº do saco")
			if lote < 1:
				raise HTTPException(400, detail="o saco tem de ser 1 ou mais")
		try:
			d = float(str(dpi).replace(",", ".")) if dpi not in (None, "") else None
		except ValueError:
			raise HTTPException(400, detail=f"dpi inválido {dpi!r}")
		if d is not None and not (50 <= d <= 2400):
			raise HTTPException(400, detail=f"dpi fora do intervalo 50–2400: {d:g}")
		os.makedirs(gui.uploads, exist_ok=True)
		stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
		paths = []
		for up in ups:
			name = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(up.filename or "scan.jpg"))
			pre = f"{tipo}_{pagina}" if legado else f"lote{int(lote):02d}"
			dst = os.path.join(gui.uploads, f"{pre}_{stamp}_{name}")
			k = 2
			while os.path.exists(dst) or dst in paths:
				dst = os.path.join(gui.uploads, f"{pre}_{stamp}_{k}_{name}")
				k += 1
			with open(dst, "wb") as f:
				while True:
					chunk = await up.read(1 << 20)
					if not chunk:
						break
					f.write(chunk)
			paths.append(dst)
		sheets = await asyncio.to_thread(lambda: [sh for p in paths
												  for sh in expand_sources([p], out_dir=gui.uploads, prefix=safe_stem(p))])
		if legado and len(sheets) != 1:
			for fp in paths:
				try:
					os.remove(fp)
				except OSError:
					pass
			raise HTTPException(400, detail=f"uma folha de montadas ou de blocos é uma só página (este ficheiro tem {len(sheets)})")
		r = guard(lambda: gui.enqueue(lote, paths, sheets, d, tipo=tipo, pagina=pagina if legado else None, auto_anchor=aa))
		rel = [gui._rel(p) for p in paths]
		return JSON(dict(r, ficheiro=rel[0], ficheiros=rel,
						 paginas=[{"origem": gui._rel(sh.origem), "pagina": sh.pagina, "caminho": gui._rel(sh.caminho),
								   "dpi": sh.dpi, "dpi_fontes": sh.dpi_fontes, "erro": sh.erro} for sh in sheets]))

	@app.post("/api/scans/{sid}/reler")
	def post_reler(sid: str):
		ready()
		r = guard(lambda: gui.reler_pedir(sid))
		return JSON(r, status_code=400 if "error" in r else 200)

	@app.get("/api/import_queue")
	def get_import_queue():
		return JSON(gui.queue_json())

	@app.post("/api/import_queue/{jid}/{acao}")
	async def post_import_queue(jid: str, acao: str, request: Request):
		if acao not in ("cancelar", "parar", "repetir", "mover"):
			raise HTTPException(404, detail=f"ação desconhecida {acao!r}")
		body = {}
		if acao == "mover":
			try:
				body = await request.json()
			except ValueError:
				raise HTTPException(400, detail="corpo JSON inválido")
			if not isinstance(body, dict) or not isinstance(body.get("posicao"), int):
				return JSON({"error": "falta posicao (inteiro, 0 = a seguir)"}, status_code=400)
		r = guard(lambda: gui.queue_action(jid, acao, body))
		if "error" in r:
			return JSON(r, status_code=400)
		return JSON(r)

	@app.get("/api/events")
	async def events(request: Request):
		"""SSE: the events after ``Last-Event-ID`` / ``?from=`` (else from now), delivered when :meth:`Gui.emit` wakes this
		client's ``asyncio.Event`` (no polling); ``: keep-alive`` after :data:`SSE_KEEPALIVE_S` without events."""
		last = int(request.headers.get("last-event-id") or request.query_params.get("from") or gui.seq)
		last = min(last, gui.seq)           # a browser that reconnects to a RESTARTED server brings an id from the old counter
		loop = asyncio.get_running_loop()
		wake = asyncio.Event()

		async def gen():
			nonlocal last
			gui.sse_register(wake, loop)
			try:
				if gui.closing:
					return
				yield f"retry: 2000\nevent: hello\ndata: {json.dumps(gui.status_json(), default=_json_default)}\n\n"
				while True:
					if gui.closing:
						break
					for n, name, data in gui.events_after(last):
						last = n
						yield f"id: {n}\nevent: {name}\ndata: {json.dumps(data, ensure_ascii=False, default=_json_default)}\n\n"
					try:
						await asyncio.wait_for(wake.wait(), timeout=SSE_KEEPALIVE_S)
					except asyncio.TimeoutError:
						yield ": keep-alive\n\n"
						if await request.is_disconnected():
							break
						continue
					wake.clear()                     # cleared before reading: an emit after this wakes the next wait
					if gui.closing or await request.is_disconnected():
						break
			finally:
				gui.sse_unregister(wake)

		return StreamingResponse(gen(), media_type="text/event-stream",
								 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

	# os ficheiros da GUI (caminhos absolutos: /core.js, /novo/novo.js)
	app.mount("/", StaticFiles(directory=WEB_DIR), name="web")
	return app


# ---------------------------------------------------------------- CLI
def _lan_ips() -> list:
	ips = set()
	try:
		s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		s.connect(("10.255.255.255", 1))
		ips.add(s.getsockname()[0])
		s.close()
	except OSError:
		pass
	return sorted(ips)


def apply_gil_interval(seconds: float) -> float:
	"""``sys.setswitchinterval(seconds)`` when ``seconds > 0`` (else Python's own value stays); returns the interval
	in force. With the default 5 ms, a CPU-bound thread (the cold hole ranking, a re-query) makes every numpy / OpenCV
	call of the other threads wait up to 5 ms to get the GIL back after releasing it (convoy effect): a board region
	that composes in 2-3 s alone took 19-22 s while the ranking ran (DETALHE.md §6).

	On Windows never below :data:`GIL_MIN_WINDOWS_S` (2026-12-22, ESPERA.md): CPython turns the interval into whole
	milliseconds there (``Python/condvar.h``: ``(DWORD)(us/1000)``), so the 0.5 ms of before were a wait of 0 ms: every
	waiting thread asked for the GIL again at once, without pause, and the one working lost it at every step. Alone a
	request was as fast as ever; with several at the same time all of them slowed down 10 to 40 times. The clock of the
	process is set to 1 ms too (Windows' own is about 15 ms)."""
	if seconds and seconds > 0:
		seconds = float(seconds)
		if os.name == "nt":
			seconds = max(seconds, GIL_MIN_WINDOWS_S)
			_windows_clock_1ms()
		sys.setswitchinterval(seconds)
	return sys.getswitchinterval()


def _windows_clock_1ms() -> bool:
	"""``timeBeginPeriod(1)``: waits of 1 ms last 1-2 ms instead of up to 15 (this process only, until it ends). Never
	raises: without it the program works, only with longer waits."""
	try:
		import ctypes
		return ctypes.windll.winmm.timeBeginPeriod(1) == 0
	except Exception:  # noqa: BLE001 - only a faster clock
		return False


GRACEFUL_SHUTDOWN_S = 3


CLIENT_CLOSE_LOG_EVERY_S = 60.0     # a calm line for a connection the client closed: the first at once, then at most this often
_CLIENT_CLOSE_ERRORS = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)
_ASYNCIO_DIR = os.path.dirname(os.path.abspath(asyncio.__file__))


class ClientClosed:
	"""Handler of the asyncio loop's uncaught callback exceptions (``loop.set_exception_handler``): a connection that
	the CLIENT closed abruptly (the phone leaving the Wi-Fi, a tab closed with data in flight) makes the Windows
	ProactorEventLoop raise ``ConnectionResetError: [WinError 10054]`` from ``socket.shutdown`` inside
	``_ProactorBasePipeTransport._call_connection_lost``, and asyncio prints an «Exception in callback» traceback on the
	terminal. Only that case is swallowed: ``ConnectionResetError`` / ``ConnectionAbortedError`` / ``BrokenPipeError``
	raised from a frame of the asyncio package itself; it becomes one calm info line of the activity log (the first at
	once, then at most one per ``every_s`` with the count). Everything else goes to the loop's default handler,
	traceback included."""

	def __init__(self, every_s: float = CLIENT_CLOSE_LOG_EVERY_S, clock=time.monotonic):
		self.every_s, self.clock = every_s, clock
		self.total = 0
		self._pending = 0
		self._last: Optional[float] = None

	@staticmethod
	def matches(context: dict) -> bool:
		exc = context.get("exception")
		if not isinstance(exc, _CLIENT_CLOSE_ERRORS):
			return False
		tb = exc.__traceback__
		while tb is not None and tb.tb_next is not None:
			tb = tb.tb_next
		if tb is None:
			return False
		return os.path.abspath(tb.tb_frame.f_code.co_filename).startswith(_ASYNCIO_DIR)

	def note(self) -> bool:
		"""Counts one closed connection; writes the calm line when due. Returns whether a line was written."""
		self.total += 1
		self._pending += 1
		now = self.clock()
		if self._last is not None and now - self._last < self.every_s:
			return False
		n, self._pending, self._last = self._pending, 0, now
		extra = f" ({n} desde a última linha)" if n > 1 else ""
		activity.get("servidor").info(f"ligação fechada pelo telemóvel/browser{extra}")
		return True

	def __call__(self, loop, context: dict) -> None:
		if self.matches(context):
			self.note()
		else:
			loop.default_exception_handler(context)


def make_server(app, gui, host: str, port: int):
	"""The ``uvicorn.Server`` of :func:`serve` (not started): Ctrl+C that closes at once (the first signal ends the SSE
	streams, :meth:`Gui.begin_shutdown`, before uvicorn waits for the connections; the signal is NOT re-raised after
	the graceful shutdown) and the loop's :class:`ClientClosed` handler installed when the server starts."""
	import uvicorn

	class _Server(uvicorn.Server):
		def handle_exit(self, sig, frame):
			gui.begin_shutdown()
			super().handle_exit(sig, frame)

		async def serve(self, sockets=None):
			self.client_closed = ClientClosed()
			asyncio.get_running_loop().set_exception_handler(self.client_closed)
			await super().serve(sockets=sockets)

		@contextlib.contextmanager
		def capture_signals(self):
			with super().capture_signals():
				try:
					yield
				finally:
					getattr(self, "_captured_signals", []).clear()     # the stop was asked for: nothing to re-raise

	return _Server(uvicorn.Config(app, host=host, port=port, log_level="warning", timeout_keep_alive=KEEP_ALIVE_S,
								  timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_S))


def serve(app, gui, host: str, port: int) -> int:
	"""``uvicorn`` run of :func:`make_server` with a quiet Ctrl+C: the stop is not re-raised after the graceful
	shutdown (uvicorn does, which ends a terminal run with a ``KeyboardInterrupt`` traceback and a non-zero exit
	code). Prints one line, «Servidor parado.» (F2c, item 6); returns 0."""
	try:
		make_server(app, gui, host, port).run()
	except KeyboardInterrupt:       # a second Ctrl+C before the first one finished
		pass
	print("Servidor parado.", flush=True)
	return 0


def _parser() -> argparse.ArgumentParser:
	ap = argparse.ArgumentParser(prog="python -m src.interface.server", description="Interface web local (mesa de montagem).")
	ap.add_argument("--project", default=os.path.join("projects", "alpes"))
	ap.add_argument("--port", type=int, default=DEFAULT_PORT)
	ap.add_argument("--lan", action="store_true", help="escuta em 0.0.0.0 (telemóvel na mesma rede; SEM login)")
	ap.add_argument("--no-image", action="store_true", help="reconsultas sem desempate pela imagem (mais rápidas)")
	ap.add_argument("--no-prepare", action="store_true", help="não regenera recursos em falta no arranque")
	ap.add_argument("--uploads", default=None, help="pasta onde os scans importados são gravados")
	ap.add_argument("--ui", choices=(NOVO_UI,), default=NOVO_UI,
					help="obsoleto, só aceita «novo» (a GUI antiga saiu na F6 passo 2; mantido para atalhos que o passam)")
	ap.add_argument("--gil-intervalo", type=float, default=GIL_SWITCH_S, metavar="S",
					help=f"sys.setswitchinterval do processo (omissão {GIL_SWITCH_S}; 0 = o do Python, 0,005)")
	ap.add_argument("--cache-remendo-mb", type=float, default=PATCH_MB, metavar="MB",
					help=f"memória das regiões de detalhe guardadas para o remendo (omissão {PATCH_MB:.0f} MB)")
	ap.add_argument("--cache-pecas-mb", type=float, default=READY_MB, metavar="MB",
					help=f"memória das peças prontas a desenhar (omissão {READY_MB:g} MB; 0 = sem cache)")
	ap.add_argument("--sem-previsoes", action="store_true",
					help="não grava o registo de previsões (previsoes.jsonl; ronda 2026-12-01)")
	return ap


def main(argv=None) -> int:
	args = _parser().parse_args(argv)
	gil = apply_gil_interval(args.gil_intervalo)    # before any thread starts (the start-up preparation is one)
	try:
		import uvicorn
	except ImportError:
		print("erro: falta o uvicorn (pip install -r requirements.txt)")
		return 1
	ring = activity.RingHandler()
	activity.setup(os.path.abspath(args.project), console=True, ring=ring)   # terminal + logs/servidor-AAAAMMDD.log + GUI ring
	log = activity.get("arranque")
	try:
		gui = Gui(args.project, prepare=not args.no_prepare, use_image=not args.no_image, uploads=args.uploads, ring=ring,
				  ready_mb=args.cache_pecas_mb, patch_mb=args.cache_remendo_mb, previsoes=not args.sem_previsoes)
	except (StateError, ValueError) as e:
		log.error(f"erro: {e}")
		return 1
	app = create_app(gui)
	host = "0.0.0.0" if args.lan else "127.0.0.1"
	log.info(f"mesa de montagem: projeto {gui.path} ({len(gui.pr.pieces)} peças, versão do log {gui.version()}; "
			 f"intervalo do GIL {gil * 1000:g} ms)")
	page = "/"
	log.info(f"abre http://127.0.0.1:{args.port}{page}; registo em {gui._activity_file()}")
	if args.lan:
		for ip in _lan_ips():
			log.info(f"na rede local: http://{ip}:{args.port}{page}")
		log.warning("sem login. Qualquer pessoa nesta rede Wi-Fi pode ver e alterar o projeto. "
					"O firewall do Windows pode pedir autorização para a porta.")
	return serve(app, gui, host, args.port)


if __name__ == "__main__":
	sys.exit(main())
