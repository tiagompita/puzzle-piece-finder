"""A connection that the CLIENT closes abruptly (the phone leaving the Wi-Fi, a closed tab) must not print an
«Exception in callback … ConnectionResetError: [WinError 10054]» traceback on the server terminal (2026-12-03,
``docs/diagnostico/terminal/FECHO.md``): :class:`src.interface.server.ClientClosed` turns it into one calm line of the activity
log, and every other exception of a loop callback still reaches asyncio's default handler with its traceback.

The WinError 10054 comes from ``socket.shutdown`` in ``_ProactorBasePipeTransport._call_connection_lost``; it is
injected here (``socket.socket.shutdown`` raising ``ConnectionResetError``) because a reset from a real peer did not
reproduce it on this machine. All waits are on conditions (``threading.Event``)."""

import asyncio
import logging
import os
import socket
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
pytest.importorskip("fastapi")
uvicorn = pytest.importorskip("uvicorn")

from src.interface import server as S  # noqa: E402
from test_consistency import _row_project  # noqa: E402

WAIT_S = 30.0
# only the Windows (proactor) loop calls ``socket.shutdown`` when a connection closes; the selector loop of Linux / macOS
# just closes the socket, so there the injected reset never happens and there is nothing to catch
so_no_windows = pytest.mark.skipif(not hasattr(asyncio, "ProactorEventLoop"), reason="o ciclo de eventos deste sistema não chama shutdown")


class _Capture(logging.Handler):
	"""Keeps the records of one logger and signals the first one."""

	def __init__(self, containing: str = ""):
		super().__init__()
		self.records = []
		self.containing = containing
		self.first = threading.Event()

	def emit(self, record):
		if self.containing in record.getMessage():
			self.records.append(record)
			self.first.set()


def _boom_like_the_c_call():
	"""A ``shutdown`` that raises as the C call does in the report: the innermost Python frame of the traceback is
	asyncio's own (``proactor_events.py``, the line ``self._sock.shutdown(...)``), so the function is compiled under
	that file name."""
	ns = {}
	code = ("def boom(self, how):\n"
			"\traise ConnectionResetError(10054, 'Foi forcado o fecho de uma ligacao existente pelo anfitriao remoto')\n")
	exec(compile(code, os.path.join(os.path.dirname(os.path.abspath(asyncio.__file__)), "proactor_events.py"), "exec"), ns)
	return ns["boom"]


@pytest.fixture
def reset_on_shutdown(monkeypatch):
	"""Every ``socket.shutdown`` fails as after a peer's RST on Windows (the line of the reported traceback)."""
	boom = _boom_like_the_c_call()
	return lambda: monkeypatch.setattr(socket.socket, "shutdown", boom)


@pytest.fixture
def served(tmp_path):
	"""``(gui, run, loop)``: ``run(server_factory)`` starts a server in a thread on a free port and returns
	``(server, port)``; every server started is stopped at the end."""
	pr, _ = _row_project(tmp_path)
	gui = S.Gui(pr.path, prepare=False, use_image=False, uploads=str(tmp_path / "uploads"), log=None)
	started = []

	def run(make):
		s = socket.socket()
		s.bind(("127.0.0.1", 0))
		port = s.getsockname()[1]
		s.close()
		server = make(S.create_app(gui), port)
		ready = threading.Event()
		orig = server.startup

		async def startup(sockets=None):
			await orig(sockets=sockets)
			ready.set()
		server.startup = startup
		th = threading.Thread(target=server.run, daemon=True)
		th.start()
		assert ready.wait(WAIT_S), "o servidor de teste não arrancou"
		started.append((server, th))
		return server, port

	yield gui, run
	for server, th in started:
		server.should_exit = True
		th.join(15)
	gui.stop()


def _open_and_drop(port):
	c = socket.create_connection(("127.0.0.1", port))
	c.sendall(b"GET /api/status HTTP/1.1\r\nHost: x\r\n\r\n")
	c.recv(65536)
	c.close()


def _capture(name, containing=""):
	lg = logging.getLogger(name)
	cap = _Capture(containing)
	old = (lg.level, lg.propagate)
	lg.addHandler(cap)
	lg.setLevel(logging.DEBUG)
	return lg, cap, old


def _release(lg, cap, old):
	lg.removeHandler(cap)
	lg.setLevel(old[0])


@so_no_windows
def test_control_default_handler_prints_the_traceback(served, reset_on_shutdown):
	"""Without the handler (plain uvicorn server) the injected reset reaches asyncio's logger: the reported symptom."""
	gui, run = served
	lg, cap, old = _capture("asyncio", "Exception in callback")
	try:
		server, port = run(lambda app, p: uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=p, log_level="warning")))
		reset_on_shutdown()
		_open_and_drop(port)
		assert cap.first.wait(WAIT_S), "o traceback do relatório não apareceu: a injeção não reproduz o caso"
		exc = cap.records[0].exc_info[1]
		assert isinstance(exc, ConnectionResetError) and exc.errno == 10054
	finally:
		_release(lg, cap, old)


@so_no_windows
def test_client_close_is_one_calm_line_and_no_traceback(served, reset_on_shutdown):
	gui, run = served
	asy, cap_asy, old_asy = _capture("asyncio", "Exception in callback")
	ppf, cap_ppf, old_ppf = _capture("ppf.servidor", "ligação fechada")
	try:
		server, port = run(lambda app, p: S.make_server(app, gui, "127.0.0.1", p))
		reset_on_shutdown()
		_open_and_drop(port)
		assert cap_ppf.first.wait(WAIT_S), "a linha calma não apareceu no registo de atividade"
		assert cap_ppf.records[0].levelno == logging.INFO
		assert cap_asy.records == [], "o traceback continua a aparecer: " + repr(cap_asy.records)
		assert server.client_closed.total >= 1
	finally:
		_release(asy, cap_asy, old_asy)
		_release(ppf, cap_ppf, old_ppf)


def test_a_real_exception_in_a_callback_still_shows_with_traceback(served):
	gui, run = served
	asy, cap, old = _capture("asyncio", "Exception in callback")
	try:
		server, port = run(lambda app, p: S.make_server(app, gui, "127.0.0.1", p))
		loop = server.servers[0].get_loop()

		def broken():
			raise RuntimeError("erro verdadeiro")

		def broken_reset():                     # a reset raised by OUR code (not from asyncio's own frames) is no client close
			raise ConnectionResetError(10054, "vindo do código da aplicação")
		loop.call_soon_threadsafe(broken)
		assert cap.first.wait(WAIT_S)
		loop.call_soon_threadsafe(broken_reset)
		done = threading.Event()
		loop.call_soon_threadsafe(done.set)
		assert done.wait(WAIT_S)
		assert cap.records[0].exc_info[2] is not None
		assert server.client_closed.total == 0
		assert [type(r.exc_info[1]).__name__ for r in cap.records[:2]] == ["RuntimeError", "ConnectionResetError"]
	finally:
		_release(asy, cap, old)


def test_matches_rejects_other_types_and_resets_raised_outside_asyncio():
	assert not S.ClientClosed.matches({"message": "no exception"})
	assert not S.ClientClosed.matches({"exception": RuntimeError("x")})
	try:
		raise ConnectionResetError(10054, "da aplicação")
	except ConnectionResetError as e:
		assert not S.ClientClosed.matches({"exception": e})        # raised from this file, not from asyncio


def test_log_line_is_throttled_and_counts_what_it_skipped(monkeypatch):
	now = [100.0]
	cc = S.ClientClosed(every_s=60.0, clock=lambda: now[0])
	cap = _Capture("ligação fechada")
	lg = logging.getLogger("ppf.servidor")
	old = lg.level
	lg.addHandler(cap)
	lg.setLevel(logging.INFO)
	try:
		assert cc.note() is True
		now[0] += 5
		assert cc.note() is False and cc.note() is False
		now[0] += 61
		assert cc.note() is True
	finally:
		lg.removeHandler(cap)
		lg.setLevel(old)
	assert len(cap.records) == 2 and "3 desde a última" in cap.records[1].getMessage()
	assert cc.total == 4
