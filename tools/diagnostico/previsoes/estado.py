"""Ronda 2026-12-03 «olhar mais longe»: reconstruir os estados do registo de previsões sobre a cópia congelada.

``Mundo`` abre a cópia (``comum.COPIA``), lê o log, os estados prospetivos (``previsoes.read_states``) e as amostras
rotuladas de ``confirmar_amostras.json``; ``estados(ns)`` percorre o log UMA vez e devolve, para cada ``log_n`` pedido,
um :class:`src.encaixe.especular.SpecProject` com o modelo de ``eventos[:log_n]`` (sem informação do futuro: só o prefixo).
``ctx`` é um :class:`src.encaixe.previsoes.LookCtx` sobre a UNIÃO das pools de todos os estados (+ verdades e top-3): os custos
são por candidata, por isso uma pool maior com uma máscara dá os mesmos números (o mesmo argumento de ``ctx_store``).
Exceção declarada: formas, tiras e recortes são os de hoje (re-segmentações posteriores entram); ``verificar`` diz em
quantas amostras a top-1 e o d1 recalculados batem com os gravados."""
import os
import pickle
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

from src.encaixe import fit, previsoes as PV
from src.projeto import mesa  # noqa: E402
from src.encaixe.especular import SpecProject  # noqa: E402
from src.projeto.state import Model, Project, apply  # noqa: E402
from tools.diagnostico.previsoes import comum  # noqa: E402


class Mundo:
	def __init__(self):
		import json
		self.pr = Project.open(comum.COPIA)
		self.events = self.pr.events()
		self.sigs = [s.hex() for s in mesa.last_anchor_index(self.pr)["sigs"]]
		self.calib = fit.calibration(self.pr)
		self.cache = fit._Cache(self.pr, self.calib)
		self.cache.save = lambda: None
		self.states = {}
		for st in PV.read_states(PV.prev_path(self.pr)):
			if st["modo"] != "prospetivo":
				continue
			self.states[st["log_n"]] = {"log_n": st["log_n"], "t": st["t"], "t_abs": st["t_abs"],
										"margin_min": st.get("margin_min"), "buracos": dict(st["buracos"]),
										"pool": set(st["pool"])}
		with open(os.path.join(comum.OUT, "confirmar_amostras.json"), encoding="utf-8") as f:
			self.lab = json.load(f)
		self.amostras = [r for r in self.lab["amostras"] if r["modo"] == "prospetivo"]
		self._ctx = None

	def populacao(self):
		"""A população do critério do ponto 4: prospetivas, definitivas (já filtrado no rotulador), d1 <= t_abs."""
		return [r for r in self.amostras if r.get("d1") is not None and r.get("t_abs") is not None and r["d1"] <= r["t_abs"]]

	def ctx(self):
		if self._ctx is None:
			ids = set()
			for st in self.states.values():
				ids |= st["pool"]
				for h in st["buracos"].values():
					ids |= {c["id"] for c in h.get("top") or []}
			ids |= {r["verdade"] for r in self.amostras if r.get("verdade")}
			ids = sorted(p for p in ids if p in self.pr.pieces)
			items = fit.pool_items(self.pr, pieces=ids, cache=self.cache)
			self._ctx = PV.LookCtx(self.pr, self.calib, self.cache, items)
		return self._ctx

	def estados(self, ns):
		"""Gerador ``(log_n, SpecProject)`` por ordem crescente de ``ns``; o modelo é o de ``eventos[:log_n]``."""
		want = sorted(set(int(n) for n in ns))
		m = Model(self.pr.profile)
		k = 0
		for i in range(len(self.events) + 1):
			while k < len(want) and want[k] == i:
				sp = SpecProject.__new__(SpecProject)
				sp.__dict__.update(self.pr.__dict__)
				sp.model = pickle.loads(pickle.dumps(m, protocol=pickle.HIGHEST_PROTOCOL))
				sp._events = self.events[:i]
				sp.n_base_events = i
				yield i, sp
				k += 1
			if k >= len(want) or i == len(self.events):
				break
			apply(m, self.events[i])

	def bind(self, sp):
		"""Prepara o ctx para o estado ``sp`` (como ``predict`` faz quando reutiliza o ctx)."""
		ctx = self.ctx()
		ctx.pr, ctx.dirs, ctx.jmemo = sp, {}, {}
		return ctx

	def idx(self, pool, excluir=()):
		ctx = self.ctx()
		ex = set(excluir)
		return np.array(sorted(ctx.pos[p] for p in pool if p in ctx.pos and p not in ex), int)


def rejeitadas(sp, cell):
	return {pid for pid, c, _o in sp.model.rejections if c is not None and tuple(c) == tuple(cell)}


def custo_em(mundo, sp, st, cell):
	"""O custo conjunto no lugar ``cell`` do estado (pool do estado menos as rejeitadas nesse lugar, como o ranking):
	``(J, rot, idx, world)``; J sobre o array inteiro do ctx."""
	ctx = mundo.bind(sp)
	world = PV.LookWorld(ctx)
	sides = world.placed_sides(tuple(cell))
	J, rot = ctx.joint(sides, world.f_req(tuple(cell)))
	idx = mundo.idx(st["pool"], rejeitadas(sp, cell))
	return J, rot, idx, world, sides
