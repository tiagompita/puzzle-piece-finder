"""Speculative project state: «what if the user answers this card» computed in memory (ronda 2026-12-01, ponto A).

While a card of the Montar is open, the server computes the state after «Encaixa» (and after «Não encaixa») on a
:class:`SpecProject`: a copy of the live model that applies the same operations (:func:`src.projeto.confirm.confirm`) and the
same re-query (:func:`src.encaixe.query.run_query`) but never writes a file: the events stay in memory, ``save`` does nothing,
the query keeps its list in ``spec_fetch`` instead of ``fetch.json``, the invariants replay the in-memory events. The
hole ranking runs on a view of the server's fit cache (:func:`cache_view`) that shares the strips and eroded sides
and never saves. The server serves the Montar of that state at the click and, when the real write is the same action
on the same log version, publishes the speculative ranking instead of recomputing it (``src/interface/server.py``,
``Gui.especular``). Equality with the normal computation: ``tests/test_especular.py``.

Pure over the project: no file is written here."""
from __future__ import annotations

import collections
import copy
import json
import pickle
import threading
from typing import Optional

from src.projeto.state import ACTIONS, Project, StateError, _now, apply

__all__ = ["SpecProject", "cache_view", "SPEC_VERSION"]

SPEC_VERSION = -1          # the «log version» a speculative view reports (never a real log size)


class SpecProject(Project):
	"""A speculative copy of ``base`` (see the module docstring). ``events``: the base log (read once if None)."""

	spec = True

	def __init__(self, base: Project, events: Optional[list] = None):  # noqa: D107 - shares base's read-only caches
		self.path = base.path
		self.meta = copy.deepcopy(base.meta)
		self.profile = base.profile
		self.model = pickle.loads(pickle.dumps(base.model, protocol=pickle.HIGHEST_PROTOCOL))
		self.photo_maps = base.photo_maps
		self._pending_arrays = {}
		self._shape_cache = base._shape_cache         # shapes do not change with a placement / rejection
		self._shape_gen = base._shape_gen
		self._json_written = {}
		self._crop_cache = collections.OrderedDict()   # its own LRU (the byte counter is per object)
		self._crop_bytes = 0
		self._crop_lock = threading.Lock()
		self._events = list(base.events() if events is None else events)
		self.n_base_events = len(self._events)
		self.fit_cache = None                          # a view of the server's fit cache (Gui._spec_compute)
		self.spec_fetch = None                         # the list run_query would have written to fetch.json
		self.rules_full = getattr(base, "rules_full", True)   # as the base: the server never redoes the list in a click

	def _emit(self, action: str, **data) -> dict:
		if action not in ACTIONS:
			raise StateError(f"ação desconhecida {action!r}")
		ev = {"t": _now(), "action": action, **data}
		ev = json.loads(json.dumps(ev, ensure_ascii=False))   # as Project._emit / replay see it
		apply(self.model, ev)
		self._events.append(ev)
		return ev

	def events(self) -> list:
		return list(self._events)

	def spec_events(self) -> list:
		"""The events this speculation added (not on disk)."""
		return self._events[self.n_base_events:]

	def save(self) -> None:
		"""Nothing: a speculative project never writes."""

	def _write_json(self, rel: str, obj) -> None:
		"""Nothing: a speculative project never writes."""

	def check_invariants(self, disk: bool = False, events: Optional[list] = None) -> list:
		"""The invariants against the in-memory events (``board.json`` on disk is the base's, so never ``disk``)."""
		return super().check_invariants(disk=False, events=self._events if events is None else events)


def cache_view(cache, project):
	"""A view of a :class:`src.encaixe.fit._Cache` bound to ``project`` (a :class:`SpecProject`): shares the strips, their keys
	and the eroded sides (read-mostly dicts; a strip computed here is kept, and written by the next ranking of the
	server) and never saves."""
	v = copy.copy(cache)
	v.pr = project
	v.on_compute = v.on_side = v.pause = None
	v.save = lambda: None
	return v
