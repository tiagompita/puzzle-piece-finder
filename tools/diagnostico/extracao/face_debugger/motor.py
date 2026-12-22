"""Motor do debugger da face sem sombra: dados, modelos, etapas em cache e medições.

Lê uma pasta de dados só de leitura (`<chave da folha>.jpg` e `alpes/` = cópia do projeto com `overrides.jsonl`,
`scans/` e `puzzle.json`) e escreve apenas na pasta de trabalho do debugger (caches .npz sem pickle, modelos .yml,
experiências .json, imagens .png). Nunca escreve no projeto nem carrega ficheiros pickle.

A face de uma peça calcula-se com as mesmas funções de `src/leitura/scan_face.py` que a importação usaria
(`_probabilities → _face_from → _validate → _refine`), na janela, origem, fundo Lab e ordem reais do scan; cada etapa
fica em memória com os parâmetros com que foi feita e só se refaz a partir da primeira etapa que um valor alterado
toca (`FaceParams.stage`).
"""
import glob
import hashlib
import inspect
import json
import os
import threading
import time
import types
from collections import Counter, OrderedDict

import cv2
import numpy as np
from PIL import Image

from src.leitura import ingest, scan_face, segmentation, shape
from src.desenho import maskcmp, sombra, vetor
from src.leitura.scan_face import PARAMS, STAGES, FaceParams

from .. import face_formas

__all__ = ["FOLHAS", "Conjunto", "Motor", "item_id", "ler_item", "AJUSTE_RAIO_MM", "AJUSTE_MAX", "TROCO_RAIO_MM"]

MM = 25.4 / 300
PAD_ARESTA = int(np.ceil(3 / MM))
AJUSTE_RAIO_MM = .8   # raio por omissão de um ajuste local do limiar
AJUSTE_MAX = .55      # |delta| máximo de um ajuste local (o limiar fica sempre entre 0,02 e 0,98)
TROCO_RAIO_MM = 1.05  # raio dos ajustes de um troço inteiro (lado, encaixe/buraco, canto): distingue-os do pincel
TROCO_PASSO_MM = 1.0  # um ajuste por mm ao longo do troço
FOLHAS = ("lote01_20261216_222906_lote1_extra", "lote02_20261217_194301_lote_2_p1", "lote02_20261217_194301_lote_2_p2",
		  "lote05_20261217_194306_lote_5_p1", "lote05_20261217_194306_lote_5_p2", "lote12_20261215_191018_lote_12_p1",
		  "lote12_20261215_191018_lote_12_p2", "lote13_20261215_191006_lote_13", "lote2_laranja_p1", "lote2_laranja_p2",
		  "lote5_laranja_p1", "lote5_laranja_p2")
PARES = {("lote02_20261217_194301_lote_2_p1", "lote02_20261217_194301_lote_2_p2"): ("lote2_laranja_p1", "lote2_laranja_p2"),
		 ("lote05_20261217_194306_lote_5_p1", "lote05_20261217_194306_lote_5_p2"): ("lote5_laranja_p1", "lote5_laranja_p2")}
_RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
_FONTES = ("src/leitura/scan_face.py", "src/leitura/segmentation.py", "src/leitura/shape.py", "src/desenho/sombra.py", "src/desenho/vetor.py")
_FONTES_FOLHA = ("src/leitura/segmentation.py", "src/leitura/shape.py", "src/leitura/ingest.py")   # o que decide as peças e a numeração de uma folha


def item_id(tipo, a, b=None):
	return f"f:{a}:{b}" if tipo == "f" else f"a:{a}"


def ler_item(texto):
	"""`f:<folha>:<n>` (peça de uma folha) ou `a:<P####>` (aresta pintada). Devolve `(tipo, chave, n)`."""
	partes = str(texto).split(":")
	if len(partes) == 3 and partes[0] == "f" and partes[2].isdigit():
		return "f", partes[1], int(partes[2])
	if len(partes) == 2 and partes[0] == "a":
		return "a", partes[1], None
	raise ValueError("item desconhecido")


def _sha(caminho, n=12):
	h = hashlib.sha256()
	with open(caminho, "rb") as f:
		for bloco in iter(lambda: f.read(1 << 20), b""):
			h.update(bloco)
	return h.hexdigest()[:n]


def versao_codigo():
	"""Assinatura do código que decide os recortes (os ficheiros de `_FONTES`), a do que decide as peças de uma
	folha (`segmentacao`: uma mudança só na face não obriga a ler as folhas outra vez) e o commit, se houver git."""
	def de(fontes):
		h = hashlib.sha256()
		for f in fontes:
			with open(os.path.join(_RAIZ, f), "rb") as fh:
				h.update(fh.read())
		return h
	h, seg = de(_FONTES), de(_FONTES_FOLHA).hexdigest()[:12]
	commit = ""
	try:
		import subprocess
		commit = subprocess.run(["git", "-C", _RAIZ, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()
	except Exception:
		pass
	return {"assinatura": h.hexdigest()[:12], "segmentacao": seg, "commit": commit}


def _poli(mask):
	"""Contornos exteriores de uma máscara como listas de pontos (px da janela)."""
	cs, _ = cv2.findContours(np.uint8(mask), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
	return [c[:, 0] for c in cs if len(c) >= 3]


class Conjunto:
	"""As folhas, as arestas pintadas e os modelos de uma pasta de dados. Só lê a pasta; as caches vão para `trabalho`."""

	def __init__(self, dados, trabalho, folhas=FOLHAS):
		self.dados, self.trabalho = os.path.abspath(dados), os.path.abspath(trabalho)
		self.projeto = os.path.join(self.dados, "alpes")
		for sub in ("cache", "modelos", "experiencias", "imagens"):
			os.makedirs(os.path.join(self.trabalho, sub), exist_ok=True)
		self.codigo = versao_codigo()
		self.caminhos = {os.path.splitext(os.path.basename(f))[0]: f for f in sorted(glob.glob(os.path.join(self.dados, "*.jpg")))}
		self.folhas = tuple(k for k in folhas if k in self.caminhos)
		self.em_falta = tuple(k for k in folhas if k not in self.caminhos)
		with open(os.path.join(self.projeto, "puzzle.json"), encoding="utf-8") as f:
			cal = json.load(f).get("calibration") or {}
		pr = types.SimpleNamespace(profile=types.SimpleNamespace(calibration=cal))
		self.shifts = (sombra.corte_mm(pr), *sombra.corte_extra(pr))
		if self.shifts[0] is None:
			raise ValueError("O perfil não tem calibration.desenho.corte_mm: a face precisa dos deslocamentos da sombra.")
		self._lock = threading.RLock()
		self._img, self._folha, self._linhas, self._modelos, self._sha = OrderedDict(), {}, {}, {}, {}
		self._arestas = None
		self._dados_treino = None

	# ------------------------------------------------------------------ folhas
	def sha(self, chave):
		with self._lock:
			if chave not in self._sha:
				self._sha[chave] = _sha(self.caminhos[chave])
			return self._sha[chave]

	def imagem(self, chave):
		"""`(rgb, lab)` da folha inteira (uint8), com as 3 últimas em memória."""
		with self._lock:
			if chave in self._img:
				self._img.move_to_end(chave)
				return self._img[chave]
		with Image.open(self.caminhos[chave]) as im:
			rgb = np.array(im.convert("RGB"))
		par = (rgb, cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB))
		with self._lock:
			self._img[chave] = par
			while len(self._img) > 3:
				self._img.popitem(last=False)
		return par

	def folha(self, chave):
		"""Peças da folha como a importação as vê (índice, semente da face, contactos), numeradas pela grelha."""
		with self._lock:
			if chave in self._folha:
				return self._folha[chave]
		cache = os.path.join(self.trabalho, "cache", f"folha-{chave}-{self.sha(chave)}-{self.codigo['segmentacao']}.npz")
		if os.path.exists(cache):
			with np.load(cache, allow_pickle=False) as z:
				meta = json.loads(str(z["meta"]))
				for i, p in enumerate(meta["pecas"]):
					p["contour"], p["seed"] = z[f"c{i}"], z[f"s{i}"]
		else:
			rgb, _ = self.imagem(chave)
			t = time.perf_counter()
			r = segmentation.segment_scan(Image.fromarray(rgb), dpi=300, normalize_rotation=False, debug=True)
			if r.get("error"):
				raise ValueError(f"{chave}: {r['error']}")
			ps = r["pieces"]
			grandes = [i for i, p in enumerate(ps) if p["area_px"] * r["mm_per_px"] ** 2 >= ingest.MIN_PIECE_MM2]
			ns = dict(zip(grandes, ingest.grid_order([ps[i]["bbox"] for i in grandes])))
			pecas, arrs = [], {}
			for i, p in enumerate(ps):
				c = np.int32(p["contour"]).reshape(-1, 2)
				arrs[f"c{i}"], arrs[f"s{i}"] = c, np.int32(p.get("face_seed", c)).reshape(-1, 2)
				ct = p.get("contacto")
				pecas.append({"n": ns.get(i), "grupo": bool(p["is_cluster"]), "contacto": bool(ct),
							  "baixa": bool(ct) and (ct or {}).get("confianca") == "baixa"})
			meta = {"mm": float(r["mm_per_px"]), "bg": [float(v) for v in r["scan_background_lab"]], "segundos": time.perf_counter() - t,
					"tamanho": [int(rgb.shape[1]), int(rgb.shape[0])], "pecas": pecas}
			np.savez_compressed(cache + ".tmp.npz", meta=np.array(json.dumps(meta)), **arrs)
			os.replace(cache + ".tmp.npz", cache)
			for i, p in enumerate(pecas):
				p["contour"], p["seed"] = arrs[f"c{i}"], arrs[f"s{i}"]
		meta["por_n"] = {p["n"]: i for i, p in enumerate(meta["pecas"]) if p["n"] is not None}
		with self._lock:
			self._folha[chave] = meta
		return meta

	def ocupado(self, chave):
		f = self.folha(chave)
		with self._lock:
			if "ocupado" not in f:
				w, h = f["tamanho"]
				occ = np.zeros((h, w), np.uint8)
				for p in f["pecas"]:
					cv2.fillPoly(occ, [p["contour"]], 1)
				f["ocupado"] = occ
			return f["ocupado"]

	# ------------------------------------------------------------------ arestas pintadas e treino
	def arestas(self):
		"""`[(peça, chave da folha, polígono int32)]` das arestas pintadas pelo Tiago (última linha de cada peça)."""
		with self._lock:
			if self._arestas is None:
				ult, sc = {}, {}
				with open(os.path.join(self.projeto, "overrides.jsonl"), encoding="utf-8") as f:
					for l in f:
						l = l.strip()
						if l:
							r = json.loads(l)
							if r.get("piece"):
								ult[r["piece"]] = r
				for f in glob.glob(os.path.join(self.projeto, "scans", "S*.json")):
					with open(f, encoding="utf-8") as fh:
						s = json.load(fh)
					sc[s["id"]] = os.path.splitext(os.path.basename(s["file"].replace("\\", "/")))[0]
				self._arestas = [(pid, sc[r["scan_id"]], np.rint(np.asarray(r["aresta_px"], float).reshape(-1, 2)).astype(np.int32))
								 for pid, r in sorted(ult.items()) if r.get("aresta_px") and r.get("scan_id") in sc]
			return self._arestas

	def folhas_treino(self):
		return sorted({k for _, k, _ in self.arestas() if k in self.caminhos})

	def linhas(self, chave):
		"""Janelas das arestas pintadas de uma folha: imagem, semente, índice, verdade, contacto, origem."""
		with self._lock:
			if chave in self._linhas:
				return self._linhas[chave]
		f = self.folha(chave)
		rgb, _ = self.imagem(chave)
		rows = []
		for pid, k, a in self.arestas():
			if k != chave:
				continue
			ctr = (a.max(0) + a.min(0)) / 2
			dist = lambda p: np.linalg.norm((p["contour"].max(0) + p["contour"].min(0)) / 2 - ctr)
			p = min(f["pecas"], key=dist)
			if dist(p) > 150:
				continue
			c = p["contour"]
			seed = c if p["contacto"] else p["seed"]
			x, y, w, h = cv2.boundingRect(np.vstack([seed, a]))
			off = np.maximum([x - PAD_ARESTA, y - PAD_ARESTA], 0)
			img = rgb[off[1]:y + h + PAD_ARESTA, off[0]:x + w + PAD_ARESTA].copy()
			mask = lambda poly: cv2.fillPoly(np.zeros(img.shape[:2], np.uint8), [poly - off], 1) > 0
			rows.append(dict(pid=pid, key=chave, img=img, sil=mask(seed), idx=mask(c), gt=mask(a), contact=p["contacto"],
							 bg=tuple(f["bg"]), off=off, aresta=a, indice=c, n=p["n"]))
		with self._lock:
			self._linhas[chave] = rows
		return rows

	def todas_linhas(self, progresso=None):
		out = []
		chaves = self.folhas_treino()
		for i, k in enumerate(chaves):
			if progresso:
				progresso(f"arestas pintadas: folha {i + 1} de {len(chaves)}")
			out.extend(self.linhas(k))
		return out

	def dados_treino(self, progresso=None):
		"""Amostras de treino de cada aresta, na ordem e com o gerador do `face_verificar` (semente 42)."""
		with self._lock:
			if self._dados_treino is not None:
				return self._dados_treino
		rows = self.todas_linhas(progresso)
		rng = np.random.default_rng(42)
		data = [scan_face.samples(r["img"], r["sil"].astype(np.uint8), r["gt"], r["bg"], MM, self.shifts, rng) for r in rows]
		grupos, contagem = {}, [0] * 5
		for key, size in sorted(Counter(r["key"] for r in rows).items(), key=lambda x: (-x[1], x[0])):
			grupos[key] = int(np.argmin(contagem))
			contagem[grupos[key]] += size
		with self._lock:
			self._dados_treino = (rows, data, grupos)
		return self._dados_treino

	def modelo(self, grupo=None, progresso=None):
		"""As duas florestas: com todas as arestas (`grupo=None`, o das folhas) ou sem as folhas do grupo 0–4
		(validação fora do treino). Treina uma vez e guarda em `modelos/`. Devolve `(modelos, identificação)`."""
		with self._lock:
			if grupo in self._modelos:
				return self._modelos[grupo]
		rows, data, grupos = self.dados_treino(progresso)
		sel = [d for r, d in zip(rows, data) if grupo is None or grupos[r["key"]] != grupo]
		# o modelo depende das amostras e do código do treino, não do resto da face: afinar uma regra não o refaz
		h = hashlib.sha256("".join(inspect.getsource(f) for f in (scan_face.train, scan_face.samples, scan_face._features)).encode())
		for (xs, y) in sel:
			for x in xs:
				h.update(np.ascontiguousarray(x).tobytes())
			h.update(np.ascontiguousarray(y).tobytes())
		ident = ("todas" if grupo is None else f"sem-grupo-{grupo}") + "-" + h.hexdigest()[:12]
		ficheiros = [os.path.join(self.trabalho, "modelos", f"{ident}-{i}.yml") for i in range(2)]
		if all(os.path.exists(f) for f in ficheiros):
			modelos = tuple(cv2.ml.RTrees_load(f) for f in ficheiros)
		else:
			if progresso:
				progresso("a treinar o modelo " + ident)
			modelos = scan_face.train(sel)
			for m, f in zip(modelos, ficheiros):
				m.save(f + ".tmp.yml")
				os.replace(f + ".tmp.yml", f)
		with self._lock:
			self._modelos[grupo] = (modelos, ident)
		return self._modelos[grupo]


class Motor:
	"""Calcula faces por etapas com cache, mede contra a referência congelada e contra as arestas pintadas."""

	def __init__(self, conjunto, cache_pecas=96):
		self.c = conjunto
		self._lock = threading.RLock()
		self._ctx = OrderedDict()      # item -> contexto (janelas)
		self._etapas = OrderedDict()   # item -> {etapa: (params, valor)}
		self._ref = {}                 # item -> resultado da referência (parâmetros por omissão)
		self._max = cache_pecas
		self._max_etapas = max(8, cache_pecas // 2)
		self._interativos = 0
		self._ultimo = 0.0
		self._livre = threading.Condition()

	# ------------------------------------------------------------------ prioridade à interação
	def interativo(self):
		motor = self

		class _Ctx:
			def __enter__(self):
				with motor._livre:
					motor._interativos += 1

			def __exit__(self, *a):
				with motor._livre:
					motor._interativos -= 1
					motor._ultimo = time.monotonic()
					motor._livre.notify_all()
		return _Ctx()

	def ceder(self, limite=30.0, sossego=0.35):
		"""Chamado pelos lotes entre peças: espera enquanto houver um pedido da interface a correr e até ela
		estar sossegada há `sossego` segundos (durante um arrasto os pedidos chegam uns atrás dos outros)."""
		fim = time.monotonic() + limite
		with self._livre:
			while time.monotonic() < fim:
				if self._interativos:
					self._livre.wait(timeout=0.5)
					continue
				falta = self._ultimo + sossego - time.monotonic()
				if falta <= 0:
					return
				self._livre.wait(timeout=falta)

	# ------------------------------------------------------------------ contexto de uma peça
	def contexto(self, item, guardar=True):
		with self._lock:
			if item in self._ctx:
				if guardar:
					self._ctx.move_to_end(item)
				return self._ctx[item]
		tipo, chave, n = ler_item(item)
		if tipo == "f":
			if chave not in self.c.folhas:
				raise KeyError("folha desconhecida")
			f = self.c.folha(chave)
			if n not in f["por_n"]:
				raise KeyError("peça desconhecida")
			p = f["pecas"][f["por_n"][n]]
			rgb, lab = self.c.imagem(chave)
			pad = int(np.ceil(3 / f["mm"]))
			c = p["contour"] if p["contacto"] else p["seed"]
			x, y, w, h = cv2.boundingRect(c)
			x0, y0 = max(0, x - pad), max(0, y - pad)
			janela = rgb[y0:y + h + pad, x0:x + w + pad]
			sil = cv2.fillPoly(np.zeros(janela.shape[:2], np.uint8), [c - (x0, y0)], 1)
			occ = self.c.ocupado(chave)
			ctx = dict(item=item, tipo="f", chave=chave, n=n, mm=f["mm"], bg=tuple(f["bg"]), off=np.array([x0, y0]), janela=janela,
					   lab=np.uint8(lab[y0:y + h + pad, x0:x + w + pad]), sil=sil, contacto=p["contacto"], baixa=p["baixa"], grupo=p["grupo"],
					   limite=sil if p["contacto"] else None, obstaculos=occ[y0:y0 + sil.shape[0], x0:x0 + sil.shape[1]] & (1 - sil),
					   indice=p["contour"], semente=p["seed"], grupo_modelo=None, gt=None)
			for pid, k, a in self.c.arestas():
				if k == chave and np.linalg.norm((a.max(0) + a.min(0)) / 2 - (p["contour"].max(0) + p["contour"].min(0)) / 2) <= 150:
					ctx["gt"], ctx["pid"] = a, pid
		else:
			rows, _, grupos = self.c.dados_treino()
			r = next((r for r in rows if r["pid"] == chave), None)
			if r is None:
				raise KeyError("aresta desconhecida")
			sil = r["sil"].astype(np.uint8)
			ctx = dict(item=item, tipo="a", chave=r["key"], n=r["n"], pid=chave, mm=MM, bg=r["bg"], off=np.asarray(r["off"]), janela=r["img"],
					   lab=None, sil=sil, contacto=r["contact"], baixa=False, grupo=False, limite=sil if r["contact"] else None,
					   obstaculos=None, indice=r["indice"], semente=None, grupo_modelo=grupos[r["key"]], gt=r["aresta"])
		if guardar:
			with self._lock:
				self._ctx[item] = ctx
				while len(self._ctx) > self._max:
					velho, _ = self._ctx.popitem(last=False)
					for k in [k for k in self._etapas if k[1] == velho]:
						self._etapas.pop(k, None)
		return ctx

	# ------------------------------------------------------------------ cálculo por etapas
	def calcular(self, item, params=PARAMS, rasto=None, guardar=True, sessao="", locais=()):
		"""Face da peça com `params`. Devolve `dict(face, motivos, etapa, tempos_ms, ctx)`; `face` em px do scan.

		`etapa` é a primeira etapa refeita (`len(STAGES)` = nada refeito). Com `rasto` (um dicionário) as etapas
		depois das florestas correm sempre e enchem-no com os dados do inspetor. As etapas em cache são por
		`sessao` e peça: duas sessões com valores diferentes na mesma peça não se estorvam.

		`locais`: ajustes locais do limiar, `(x, y, delta, raio_mm)` em px do scan (só desta peça); mudam as
		etapas a partir do limiar."""
		ctx = self.contexto(item, guardar)
		locais = tuple(tuple(float(v) for v in a) for a in locais)
		local = [(x - ctx["off"][0], y - ctx["off"][1], d, r) for x, y, d, r in locais] or None
		if ctx["grupo"]:
			return dict(face=None, motivos=["grupo"], etapa=0, tempos_ms={}, ctx=ctx)
		modelos, _ = self.c.modelo(ctx["grupo_modelo"])
		with self._lock:
			guard = dict(self._etapas.get((sessao, item)) or {})
		tempos, primeira = {}, len(STAGES)
		mm, shifts, ct = ctx["mm"], self.c.shifts, ctx["contacto"]

		def etapa(k, fn, forcar=False):
			nonlocal primeira
			g = guard.get(k)
			if g is not None and not forcar and params.stage(g[0]) > k and (k == 0 or g[1] == locais):
				return g[2]
			t = time.perf_counter()
			v = fn()
			tempos[STAGES[k]] = round((time.perf_counter() - t) * 1e3, 1)
			primeira = min(primeira, k)
			guard[k] = (params, locais, v)
			return v

		tr = rasto is not None
		estado = etapa(0, lambda: scan_face._probabilities(ctx["janela"], ctx["sil"], ctx["bg"], mm, shifts, modelos, contact=ct, lab=ctx["lab"], params=params))
		cand, motivos = etapa(1, lambda: scan_face._face_from(estado, mm, shifts, contact=ct, params=params, trace=rasto, local=local), tr)
		if tr:
			rasto["estado"], rasto["candidato"] = estado, cand
		face, porque = etapa(2, lambda: scan_face._validate(cand, list(motivos), mm, limit=ctx["limite"], params=params, trace=rasto), tr)
		if tr:
			rasto["validada"] = face
		final = etapa(3, lambda: None if face is None else scan_face._refine(face, ctx["janela"], mm, ctx["limite"], ctx["obstaculos"], params, rasto), tr)
		porque = list(porque) + (["contacto"] if ctx["baixa"] else [])
		if not tr and guardar:
			with self._lock:
				self._etapas[(sessao, item)] = guard
				self._etapas.move_to_end((sessao, item))
				while len(self._etapas) > self._max_etapas:
					self._etapas.popitem(last=False)
		return dict(face=None if final is None else np.asarray(final, float) + ctx["off"], motivos=porque, etapa=primeira, tempos_ms=tempos, ctx=ctx)

	def referencia(self, item, guardar=True):
		"""A face com os valores por omissão (a versão congelada), calculada uma vez."""
		with self._lock:
			if item in self._ref:
				return self._ref[item]
		r = self.calcular(item, PARAMS, guardar=guardar)
		ref = dict(face=r["face"], motivos=r["motivos"])
		with self._lock:
			self._ref[item] = ref
		return ref

	def referencias_folha(self, chave, pausa=None):
		"""A referência congelada de todas as peças de uma folha, lida de `cache/` ou calculada e guardada lá."""
		folha = self.c.folha(chave)
		_, ident = self.c.modelo()
		cache = os.path.join(self.c.trabalho, "cache", f"ref-{chave}-{self.c.sha(chave)}-{self.c.codigo['assinatura']}-{ident}.npz")
		itens = [item_id("f", chave, n) for n in sorted(folha["por_n"])]
		if os.path.exists(cache):
			with np.load(cache, allow_pickle=False) as z:
				motivos = json.loads(str(z["motivos"]))
				with self._lock:
					for it in itens:
						n = it.rsplit(":", 1)[1]
						self._ref.setdefault(it, dict(face=z["f" + n] if "f" + n in z.files else None, motivos=motivos[n]))
			return
		arrs, motivos = {}, {}
		for it in itens:
			if pausa:
				pausa()
			r = self.referencia(it, guardar=False)
			n = it.rsplit(":", 1)[1]
			motivos[n] = r["motivos"]
			if r["face"] is not None:
				arrs["f" + n] = r["face"]
		np.savez_compressed(cache + ".tmp.npz", motivos=np.array(json.dumps(motivos)), **arrs)
		os.replace(cache + ".tmp.npz", cache)

	# ------------------------------------------------------------------ medições
	def _mascaras(self, ctx, *polis):
		h, w = ctx["janela"].shape[:2]
		return [None if p is None else maskcmp.fill_contour(np.asarray(p, float) - ctx["off"], (h, w)) for p in polis]

	def medir(self, item, face, motivos, formas=True, guardar=True):
		"""Compara `face` com a referência congelada e, se houver, com a aresta pintada (erro comprovado)."""
		ctx = self.contexto(item, guardar)
		ref = self.referencia(item, guardar)
		out = {"item": item, "motivos": motivos, "motivos_ref": ref["motivos"], "sem_face": face is None, "sem_face_ref": ref["face"] is None,
			   "referencia_manual": ctx["gt"] is not None}
		mm = ctx["mm"]
		m_face, m_ref, m_gt = self._mascaras(ctx, face, ref["face"], ctx["gt"])
		if m_face is not None and m_ref is not None:
			if np.array_equal(m_face, m_ref):
				out.update(ganho_mm2=0.0, perda_mm2=0.0, ganho_fundo_mm=0.0, perda_fundo_mm=0.0, d_max_mm=0.0, igual=True)
			else:
				m = maskcmp.mask_metrics(m_ref, m_face, mm)
				out.update(ganho_mm2=m["excess_mm2"], perda_mm2=m["missing_mm2"], ganho_fundo_mm=m["excess_depth_mm"],
						   perda_fundo_mm=m["missing_depth_mm"], d_max_mm=m["d_max"], igual=False)
		for nome, mk in (("", m_face), ("_ref", m_ref)):
			if mk is None:
				continue
			out["area_mm2" + nome] = float(mk.sum()) * mm * mm
			if formas:
				cv = face_formas.curvas(mk, mm)
				out["estreitos" + nome] = len(face_formas.estreitos(mk, mm))
				out["curvas" + nome] = None if cv is None else max(0, cv[0])
				out["classe" + nome] = None if cv is None else cv[1]
			if m_gt is not None:
				g = maskcmp.mask_metrics(m_gt, mk, mm)
				out["gt" + nome] = {k: g[k] for k in ("missing_depth_mm", "excess_depth_mm", "missing_mm2", "excess_mm2", "d_mean", "d_p95")}
		return out

	# ------------------------------------------------------------------ camadas e inspetor
	def camadas(self, item, params=PARAMS, sessao="", locais=()):
		"""Tudo o que o inspetor desenha, em px do scan: semente, face prevista pela sombra, limiar, proteção,
		reparo, ganhos aceites e rejeitados, papel removido, obstáculos e a face final."""
		rasto = {}
		r = self.calcular(item, params, rasto, sessao=sessao, locais=locais)
		ctx, off = r["ctx"], r["ctx"]["off"]
		mm = ctx["mm"]
		lista = lambda ps: [(np.asarray(p, float) + off).round(2).tolist() for p in ps]
		out = {"item": item, "motivos": r["motivos"], "final": None if r["face"] is None else np.round(r["face"], 2).tolist()}
		est = rasto.get("estado")
		if est is None:
			return out
		out["semente"] = lista(_poli(est["sil"]))
		out["face_sombra"] = lista(_poli(sombra.face_by_shift(est["sil"] > 0, mm, self.c.shifts[0], self.c.shifts[1:])))
		cand = rasto.get("candidato")
		if cand is not None:
			out["limiar"], out["protegida"] = lista([cand[0]]), lista([cand[1]])
		pr = rasto.get("protecao")
		if pr is not None:
			nomes = ["canto", "tinta", "orla", "ponta", "plano"]
			passo = max(1, len(pr["antes"]) // 180)
			out["protecao"] = [dict(p=(pr["antes"][i] + off).round(2).tolist(), n=pr["normal"][i].round(3).tolist(), termo=nomes[int(pr["vencedor"][i])],
									mm=round(float(pr["deslocamento"][i]) * mm, 3)) for i in range(0, len(pr["antes"]), passo)
							   if pr["termos"][:, i].max() > 0.3]
		if rasto.get("validada") is not None:
			out["reparada"] = lista([rasto["validada"]])
		out["reparos"] = [(np.asarray(c, float) + off).round(1).tolist() for c in rasto.get("reparos", [])]
		out["ganhos"] = [dict(g, xywh=[g["xywh"][0] + int(off[0]), g["xywh"][1] + int(off[1]), g["xywh"][2], g["xywh"][3]]) for g in rasto.get("ganhos", [])]
		if "papel" in rasto:
			out["papel"] = lista(_poli(rasto["papel"]))
			out["ganho_aceite"] = lista(_poli(rasto["ganho"]))
			out["corrigida"] = rasto["corrigida"]
		if ctx["obstaculos"] is not None:
			out["obstaculos"] = lista(_poli(ctx["obstaculos"]))
		if ctx["limite"] is not None:
			out["limite_contacto"] = lista(_poli(ctx["limite"]))
		soft = rasto.get("probabilidade")
		if soft is not None:
			cor = cv2.applyColorMap(np.uint8(np.clip(soft, 0, 1) * 255), cv2.COLORMAP_VIRIDIS)
			alfa = np.uint8(np.where((soft > .02) & (soft < .98), 200, 0))
			ok, png = cv2.imencode(".png", np.dstack([cor, alfa]))
			out["probabilidade"] = dict(png=png.tobytes(), x=int(off[0]), y=int(off[1]), w=int(soft.shape[1]), h=int(soft.shape[0]))
		return out

	def inspecionar(self, item, params, x, y, sessao="", locais=()):
		"""Perfis ao longo da normal no ponto do contorno final mais perto de (x, y) px do scan."""
		rasto = {}
		r = self.calcular(item, params, rasto, sessao=sessao, locais=locais)
		ctx = r["ctx"]
		if r["face"] is None or rasto.get("estado") is None:
			return {"erro": "sem face nesta peça"}
		off, mm = ctx["off"], ctx["mm"]
		face = r["face"] - off
		i = int(np.argmin(np.linalg.norm(face - (np.array([x, y], float) - off), axis=1)))
		liso = shape._smooth_closed(face, 4)
		t = np.roll(liso, -4, 0)[i] - np.roll(liso, 4, 0)[i]
		nrm = np.array([t[1], -t[0]]) / (np.linalg.norm(t) + 1e-6)
		centro = face.mean(0)
		if np.dot(nrm, face[i] - centro) < 0:
			nrm = -nrm
		d_mm = np.arange(-1.6, 1.6001, MM / 2)
		pos = np.float32(face[i][None, :] + (d_mm / mm)[:, None] * nrm[None, :])[None]
		amostra = lambda a: cv2.remap(np.float32(a), pos, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0]
		est = rasto["estado"]
		lab = est["lab"]
		lum = amostra(lab[..., 0])
		cols = np.stack([amostra(lab[..., k]) for k in range(3)], axis=1)
		papel = np.linalg.norm((cols - np.asarray(ctx["bg"], float)) * [0.707, 1, 1], axis=1)
		s = est["stride"]
		denso = lambda v: cv2.warpAffine(v, np.float32([[s, 0, 0], [0, s, 0]]), (est["df"].shape[1], est["df"].shape[0]))
		base = (est["df"][::s, ::s] > 0).astype(np.float32)
		us, vs = base.copy(), base.copy()
		us[est["ix"]], vs[est["ix"]] = est["u"], est["v"]
		out = {"ponto": (face[i] + off).round(2).tolist(), "normal": nrm.round(4).tolist(), "d_mm": d_mm.round(3).tolist(),
			   "luminancia": lum.round(1).tolist(), "papel": papel.round(1).tolist(),
			   "floresta1": amostra(denso(us)).round(3).tolist(), "floresta2": amostra(denso(vs)).round(3).tolist(),
			   "probabilidade": amostra(rasto["probabilidade"]).round(3).tolist(),
			   "limiar": params.prob_limiar if rasto.get("limiar_local") is None else amostra(rasto["limiar_local"]).round(3).tolist(),
			   "sombra_mm": round(max(0.0, max(-(v[0] * nrm[0] + v[1] * nrm[1]) for v in self.c.shifts)), 3)}
		if "textura" in rasto:
			out["textura"] = amostra(rasto["textura"]).round(2).tolist()
		for nome, mk in (("obstaculo_mm", ctx["obstaculos"]), ("limite_mm", None if ctx["limite"] is None else 1 - ctx["limite"])):
			if mk is not None:
				bate = np.flatnonzero((amostra(mk) > .5) & (d_mm > 0))
				out[nome] = None if not len(bate) else round(float(d_mm[bate[0]]), 2)
		pr = rasto.get("protecao")
		if pr is not None:
			j = int(np.argmin(np.linalg.norm(pr["antes"] - face[i], axis=1)))
			out["protecao"] = dict(zip(["canto", "tinta", "orla", "ponta", "plano"], [round(float(v), 2) for v in pr["termos"][:, j]]),
								   deslocamento_mm=round(float(pr["deslocamento"][j]) * mm, 3))
		px, py = np.array([x, y], float) - off
		for g in rasto.get("ganhos", []):
			gx, gy, gw, gh = g["xywh"]
			if gx - 2 <= px <= gx + gw + 2 and gy - 2 <= py <= gy + gh + 2:
				out["mancha"] = dict(g, xywh=[gx + int(off[0]), gy + int(off[1]), gw, gh])
		if ctx["gt"] is not None:
			gt = np.asarray(ctx["gt"], float)
			out["erro_manual_mm"] = round(float(np.abs(cv2.pointPolygonTest(np.float32(gt), tuple(map(float, face[i] + off)), True))) * mm, 3)
		else:
			out["erro_manual_mm"] = None
		return out

	# ------------------------------------------------------------------ ajuste local à pintura
	def ajustar_a_pintura(self, item, params=PARAMS, locais=(), raio_mm=AJUSTE_RAIO_MM, passos=6, sessao=""):
		"""Ajustes locais do limiar que levam a face até à aresta pintada, como faria uma pessoa com o pincel.

		Um ponto de ajuste por mm da aresta; em cada passo, onde a face passa a pintura o limiar sobe ali, onde
		fica aquém desce. Mostra até onde a imagem (o que o modelo vê) deixa chegar a peça: onde nem assim chega,
		a falta não é do limiar. Devolve `dict(locais, medidas_por_passo)`; não grava nada."""
		ctx = self.contexto(item)
		if ctx["gt"] is None:
			return {"erro": "esta peça não tem pintura tua"}
		mm, off = ctx["mm"], ctx["off"]
		h, w = ctx["janela"].shape[:2]
		g = shape._ccw(shape._resample_closed(np.asarray(ctx["gt"], float), 600))
		m_gt = maskcmp.fill_contour(g - off, (h, w))
		k = max(1, int(600 / (shape._perimeter(g) * mm)))
		pts = {tuple(np.round(a[:2], 1)): float(a[2]) for a in locais if abs(float(a[3]) - raio_mm) < 1e-6}
		outros = [tuple(a) for a in locais if abs(float(a[3]) - raio_mm) >= 1e-6]
		medidas = []
		lista = lambda: tuple(outros) + tuple((x, y, d, raio_mm) for (x, y), d in pts.items() if abs(d) > 1e-6)
		for passo in range(passos + 1):
			r = self.calcular(item, params, sessao=sessao, locais=lista())
			if r["face"] is None:
				return {"erro": "sem face com estes valores"}
			fm = maskcmp.fill_contour(r["face"] - off, (h, w)).astype(np.uint8)
			m = maskcmp.mask_metrics(m_gt, fm, mm)
			medidas.append({c: round(float(m[c]), 4) for c in ("d_mean", "d_p95", "missing_depth_mm", "excess_depth_mm")})
			if passo == passos:
				break
			sd = cv2.distanceTransform(fm, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - fm, cv2.DIST_L2, 5)
			q = np.clip(np.rint(g - off).astype(int), 0, [w - 1, h - 1])
			e = sd[q[:, 1], q[:, 0]] * mm   # > 0: a face passa a pintura (sobra)
			for s0 in range(0, 600, k):
				sl = slice(s0, min(600, s0 + k))
				err = float(e[sl].mean())
				if abs(err) < .06:
					continue
				p = tuple(np.round(g[(s0 + sl.stop) // 2 % 600], 1))
				pts[p] = float(np.clip(pts.get(p, 0.) + .6 * np.clip(err, -.4, .4), -AJUSTE_MAX, AJUSTE_MAX))
		return {"locais": [list(a) for a in lista()], "medidas": medidas}

	# ------------------------------------------------------------------ troços (um lado de cada vez)
	def trocos(self, item, params=PARAMS, locais=(), sessao=""):
		"""Os troços da face atual, para mexer num lado de cada vez: por lado o canto de onde sai, a lateral (as duas
		retas do ombro) e, se o lado tem encaixe ou buraco, a curva. Vêm do vetor da peça (:func:`src.desenho.vetor.modelo`:
		retas cruzadas nos cantos, arco no canto, curva lisa no encaixe/buraco), lido na face que se vê agora.
		Cada troço traz `partes` (linhas para desenhar: a lateral são duas) e `ancoras` (um ajuste do limiar por mm ao longo dele, raio
		`TROCO_RAIO_MM`); o debugger põe o mesmo delta em todas as âncoras do troço. Não grava nada."""
		r = self.calcular(item, params, sessao=sessao, locais=locais)
		if r["face"] is None:
			return {"erro": "sem face com estes valores"}
		mm = r["ctx"]["mm"]
		M = vetor.modelo(np.asarray(r["face"], float), mm)
		rr = None if M is None else vetor.desenhar(M, rotulos=True)
		if rr is None:
			return {"erro": "não encontrei os 4 cantos desta peça: usa o pincel"}
		v, el, _ = rr
		ctr = v.mean(0)
		DIRS = ((0, -1, "de cima"), (0, 1, "de baixo"), (-1, 0, "da esquerda"), (1, 0, "da direita"))
		out = []
		ondes = []
		for k in range(4):
			n = v[(el // 4) == k].mean(0) - ctr
			ondes.append(max(DIRS, key=lambda d: d[0] * n[0] + d[1] * n[1])[2])
		for k in range(4):
			lado = M["lados"][k]
			onde = ondes[k]
			curva = {"T": "encaixe", "B": "buraco"}.get(lado["tipo"])
			for parte, sel, nome in (("canto", el == 4 * k, f"Canto entre o lado {ondes[k - 1]} e o {onde}"),
									 ("lateral", (el == 4 * k + 1) | (el == 4 * k + 3), f"Lado {onde}" + (" (sem o " + curva + ")" if curva else "")),
									 ("curva", el == 4 * k + 2, f"{curva.capitalize() if curva else ''} do lado {onde}")):
				if parte == "curva" and not curva:
					continue
				idx = np.flatnonzero(sel)
				if len(idx) < 2:
					continue
				p = v[idx]
				comp = np.linalg.norm(np.diff(p, axis=0), axis=1)
				t = np.r_[0, np.cumsum(comp)] * mm
				passo = TROCO_PASSO_MM if parte != "canto" else min(TROCO_PASSO_MM, max(t[-1] / 2, .1))
				alvo = np.arange(passo / 2, max(t[-1], passo / 2) + 1e-9, passo)
				anc = np.c_[np.interp(alvo, t, p[:, 0]), np.interp(alvo, t, p[:, 1])]
				passo_d = max(1, int(.3 / (np.median(comp) * mm + 1e-9)))
				partes = []
				for bloco in np.split(np.arange(len(idx)), np.flatnonzero(np.diff(idx) > 1) + 1):   # a lateral são duas retas
					q = p[bloco]
					d = q[::passo_d]
					partes.append(np.round(d if np.array_equal(d[-1], q[-1]) and len(d) > 1 else np.vstack([d, q[-1:]]), 1).tolist())
				out.append({"id": f"{parte}-{k}", "lado": k, "parte": parte, "nome": nome, "tipo": lado["tipo"],
							"partes": partes, "ancoras": np.round(anc, 1).tolist()})
		return {"trocos": out, "raio_mm": TROCO_RAIO_MM}

	# ------------------------------------------------------------------ a mesma peça no outro papel
	def par(self, item, params=PARAMS):
		"""A mesma peça física no outro papel (afetação pela forma, com a referência congelada das folhas do saco)
		e o contorno dela alinhado rigidamente sobre esta, com o erro."""
		tipo, chave, n = ler_item(item)
		grupo = next(((v, l) for v, l in PARES.items() if chave in v or chave in l), None)
		if tipo != "f" or grupo is None or not all(k in self.c.folhas for k in grupo[0] + grupo[1]):
			return {"erro": "esta folha não tem par noutro papel neste conjunto"}
		tabela = self._pares(grupo)
		outro = tabela.get((chave, n))
		if outro is None:
			return {"erro": "sem par para esta peça"}
		aqui, la = self.calcular(item, params), self.calcular(item_id("f", *outro), params)
		if aqui["face"] is None or la["face"] is None:
			return {"erro": "uma das duas peças não tem face"}
		mm = aqui["ctx"]["mm"]
		sa, sb = shape.analyse(aqui["face"], mm), shape.analyse(la["face"], mm)
		rms, _, phi = shape.free_dist(sa, sb)
		reg = shape.register_rigid(la["face"] * mm, aqui["face"] * mm, rotation_deg=phi)
		alinhado = reg["points_mm"] / mm
		m_a, m_b = self._mascaras(aqui["ctx"], aqui["face"], alinhado)
		m = maskcmp.mask_metrics(m_a, m_b, mm)
		return {"item": item_id("f", *outro), "alinhado": np.round(alinhado, 2).tolist(), "rms_forma_mm": round(float(rms), 3),
				"rms_alinhado_mm": round(float(reg["rms_mm"]), 3), "falta_aqui_mm": round(m["excess_depth_mm"], 3),
				"falta_la_mm": round(m["missing_depth_mm"], 3), "d_p95_mm": round(m["d_p95"], 3)}

	def _pares(self, grupo):
		with self._lock:
			cache = self.__dict__.setdefault("_tab_pares", {})
			if grupo in cache:
				return cache[grupo]
		from ..medir import afetacao
		lados = []
		for chaves in grupo:
			ps = []
			for k in chaves:
				for n in sorted(self.c.folha(k)["por_n"]):
					f = self.referencia(item_id("f", k, n))["face"]
					if f is not None:
						sh = shape.analyse(f, self.c.folha(k)["mm"])
						if sh.ok:
							ps.append(((k, n), sh))
			lados.append(ps)
		a, b = lados
		troca = len(a) > len(b)
		if troca:
			a, b = b, a
		custo = np.array([[shape.free_dist(x[1], y[1])[0] for y in b] for x in a])
		tabela = {}
		for i, j in enumerate(afetacao(custo)):
			if j is not None and j >= 0 and custo[i, j] <= 1.5:
				tabela[a[i][0]], tabela[b[j][0]] = b[j][0], a[i][0]
		with self._lock:
			cache[grupo] = tabela
		return tabela
