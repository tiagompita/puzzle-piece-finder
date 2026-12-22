"""Encaixes entre peças soltas (ronda 2026-12-15): peças soltas que encaixam umas nas outras sem lugar no tabuleiro.

O molde do buraco (:mod:`src.encaixe.fit`) só sugere uma peça para um lugar com vizinha montada. Uma peça cujo lugar ainda não
tem vizinhas (a folhagem amarela do vale, por exemplo) só se aproveita juntando-a a outras soltas: este módulo propõe
esses grupos, para o Tiago os experimentar na mesa.

Método (o de ``tools/diagnostico/grupos_soltos/loose.py`` de 2026-11-10, que deu os 17 quadrados 17/17, agora no
produto e com a forma das sugestões, :func:`src.encaixe.fit.calibration`: o corte aprendido quando há modelo, senão o índice):

* custo de cada lado T/B de cada peça do monte (:func:`src.encaixe.fit.pool_ids`: soltas + membros de grupos soltos) contra
  todos os lados das outras (:func:`src.encaixe.fit.side_costs`, o custo de um lado do molde do buraco); por par de peças conta o
  melhor dos 4 lados;
* uma **ligação** = dois lados que são o melhor um do outro (melhor mútuo), com custo <= :data:`CUSTO_MAX` e margem
  (custo da 2.ª peça / custo da 1.ª, nos dois sentidos) >= :data:`MARGEM_MIN`, entre duas peças ``solta``/``emparelhada``;
  as ligações que o Tiago recusou («Não encaixam») não contam e não tiram o melhor a ninguém;
* as ligações juntam-se em grupos pela ordem do custo (a mais barata primeiro); uma ligação que pusesse duas peças na
  mesma célula do grupo, uma peça em dois sítios, o grupo acima de :data:`MAX_PECAS` peças, ou **duas peças lado a lado
  que não podem encaixar** (encaixe contra encaixe, buraco contra buraco, lado liso virado para dentro: custo infinito
  de :func:`src.encaixe.fit.side_costs`), fica de fora. Todos os contactos do grupo contam, não só as ligações escolhidas: antes
  de 2026-12-16 um contacto que nenhuma ligação cobria nunca era testado (G0118 do Tiago: P1794 e P1810 com dois
  encaixes frente a frente, :func:`contactos`).

Cada grupo é uma proposta com o formato de ``grupos_propostos.json`` (:mod:`src.encaixe.propostas`) e responde-se pelo mesmo
caminho («Encaixam» = ``tenho``, «Só algumas» = ``diferente``, «Não encaixam» = ``nao_tenho``). O id diz as ligações
(``J-P0001.2-P0002.0~…``): :func:`proposta_de_id` refaz a proposta só a partir dele e do projeto (o desfazer e a
resposta não dependem de a lista ter sido calculada), e um «Não encaixam» guarda nas ligações do id quais foram
recusadas (:func:`ligacoes_recusadas`).

Medido às cegas (peças colocadas fingidas soltas, ``tools/diagnostico/soltas/cego.py``, resultados em
``docs/diagnostico/soltas/CEGO.md``): os limiares saem daí. Na relva o custo das ligações certas fica acima do corte
(a cor junto ao corte muda muito na relva): não sai nenhuma proposta, em vez de propostas erradas.

Puro: lê o projeto e não escreve nada.
"""

from __future__ import annotations

import collections
import re
import threading
from typing import Optional

import numpy as np

__all__ = ["CUSTO_MAX", "MARGEM_MIN", "MAX_PECAS", "MIN_PECAS", "PREFIXO", "LOOSE", "link_id", "prop_id", "parse_id", "is_soltas_id", "layout",
		   "proposta_de_id", "ligacoes_recusadas", "custos", "ligacoes", "contactos", "contacto_de", "cabe_no_tabuleiro", "agrupar", "grandes", "pecas_dos_pequenos", "pares_previstos", "ligacoes_previstas", "validacao_vizinhas", "veredito", "RMS_PREVISTO", "DE_PREVISTO", "RMS_CONTRADIZ", "DE_CONTRADIZ", "propostas", "CUSTO_PREVISTO",
		   "melhor_rotacao", "ligacoes_desfeitas"]

CUSTO_MAX = 0.8          # custo máximo de uma ligação (unidades do custo de lado de src.encaixe.fit; medido às cegas, CEGO.md)
MARGEM_MIN = 1.1         # margem mínima (2.ª / 1.ª) nos dois sentidos
RMS_PREVISTO = 0.6       # 2026-12-17 (:func:`veredito`): forma da junta entre duas sugestões vizinhas, onde a cor não decide
DE_PREVISTO = 30.0       # ... com a cor só como veto (relva: p95 das juntas certas 25,5)
RMS_CONTRADIZ = 0.8      # contradição clara (as juntas certas passam 96–100 % por zona)
DE_CONTRADIZ = 35.0
CUSTO_PREVISTO = 2.0     # 2.ª fonte (2026-12-15 noite): duas peças sugeridas para lugares vizinhos (gémea, par) contam como
						 # ligação se os lados virados um para o outro têm custo <= isto. Medido nas colocadas (lado previsto,
						 # não o melhor dos 4): certas <= 2,0 céu 99,6 %, montanha 91 %, relva 64 %; falsas 0,6-2 %.
MIN_PECAS = 4            # pedido do Tiago (2026-12-15): só se mostram grupos de 4 ou mais peças (sem «spam» de pares)
MAX_PECAS = 8            # peças por proposta: uma ligação errada estraga a proposta inteira e «Só algumas» num grupo
                         # grande é marcar peça a peça; uma ligação que passasse disto fica de fora (CEGO.md)
PREFIXO = "J-"
LOOSE = ("solta", "emparelhada")
DIRS = ("N", "E", "S", "W")
STEP = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}
_LINK = re.compile(r"^([A-Za-z0-9_]+)\.([0-3])-([A-Za-z0-9_]+)\.([0-3])$")


# ------------------------------------------------------------------ ids
def link_id(a: str, i: int, b: str, j: int) -> str:
	"""Id canónico de uma ligação (lado ``i`` de ``a`` com o lado ``j`` de ``b``): a ponta menor primeiro."""
	x, y = (a, int(i)), (b, int(j))
	if y < x:
		x, y = y, x
	return f"{x[0]}.{x[1]}-{y[0]}.{y[1]}"


def prop_id(links) -> str:
	"""Id da proposta de um grupo: :data:`PREFIXO` + os ids das ligações, ordenados, separados por ``~``."""
	return PREFIXO + "~".join(sorted(link_id(*l[:4]) for l in links))


def is_soltas_id(pid: str) -> bool:
	return isinstance(pid, str) and pid.startswith(PREFIXO)


def parse_id(pid: str) -> Optional[list]:
	"""``[(a, i, b, j)]`` das ligações de um id de :func:`prop_id`, ou None se não for um id destes."""
	if not is_soltas_id(pid):
		return None
	out = []
	for part in pid[len(PREFIXO):].split("~"):
		m = _LINK.match(part)
		if not m:
			return None
		out.append((m.group(1), int(m.group(2)), m.group(3), int(m.group(4))))
	return out or None


# ------------------------------------------------------------------ layout
def _turn(dr: int, dc: int, q: int) -> tuple:
	"""Deslocamento depois de ``q`` quartos de volta no sentido dos ponteiros (a convenção de :mod:`src.encaixe.propostas`)."""
	for _ in range(q % 4):
		dr, dc = dc, -dr
	return dr, dc


def _place(pos: dict, a: str, i: int, j: int) -> tuple:
	"""Onde fica a peça do outro lado do lado ``i`` de ``a`` (o seu lado ``j`` virado para ``a``): ``(r, c, rot)``.
	Convenção de ``quadrados_17.json``: o lado k de uma peça de rotação ``rot`` olha a direção ``DIRS[(k - rot) % 4]``."""
	ra, ca, rota = pos[a]
	d = (int(i) - rota) % 4
	dr, dc = STEP[DIRS[d]]
	return ra + dr, ca + dc, (int(j) - (d + 2)) % 4


def layout(links) -> Optional[dict]:
	"""``{peca: (linha, coluna, rot)}`` de um grupo dado pelas ligações (normalizado: mínimo 0), ou None quando as
	ligações não formam um grupo coerente (desligadas, duas peças na mesma célula, uma peça em dois sítios)."""
	links = list(links)
	if not links:
		return None
	pos = {links[0][0]: (0, 0, 0)}
	todo = list(links)
	while todo:
		progress = False
		for l in list(todo):
			a, i, b, j = l[:4]
			if a in pos or b in pos:
				if a not in pos:
					a, i, b, j = b, j, a, i
				new = _place(pos, a, i, j)
				if b in pos:
					if pos[b] != new:
						return None
				else:
					if any((v[0], v[1]) == new[:2] for v in pos.values()):
						return None
					pos[b] = new
				todo.remove(l)
				progress = True
		if not progress:
			return None
	r0 = min(v[0] for v in pos.values())
	c0 = min(v[1] for v in pos.values())
	return {k: (v[0] - r0, v[1] - c0, v[2]) for k, v in pos.items()}


def _pecas(project, lay: dict) -> list:
	out = []
	for pid, (r, c, rot) in sorted(lay.items(), key=lambda kv: (kv[1][0], kv[1][1])):
		x = project.pieces.get(pid)
		out.append({"peca": pid, "saco": getattr(x, "lote", None), "n_no_saco": getattr(x, "n_no_lote", None),
					"scan_id": getattr(x, "scan_id", None), "linha": int(r), "coluna": int(c), "rot": int(rot)})
	return out


def proposta_de_id(project, pid: str) -> Optional[dict]:
	"""A proposta de um id de :func:`prop_id`, refeita só pelo id (sem custos: ``margem``/``custo`` None), ou None se o
	id não for destes, não formar um grupo coerente ou tiver uma peça desconhecida."""
	links = parse_id(pid)
	if not links:
		return None
	if any(a not in project.pieces or b not in project.pieces for a, _i, b, _j in links):
		return None
	lay = layout(links)
	if lay is None:
		return None
	return {"id": pid, "origem": "soltas", "margem": None, "custo": None, "ligacoes": [link_id(*l) for l in links],
			"pecas": _pecas(project, lay)}


def ligacoes_recusadas(project) -> set:
	"""Ids das ligações das propostas de soltas com «Não encaixam» em vigor (``propostas_recusadas`` do modelo)."""
	from src.encaixe import juntar as JU
	out = set()
	for pid in (getattr(project.model, "propostas_recusadas", None) or {}):
		for l in (parse_id(pid) or JU.parse_id(pid) or ()):     # 2026-12-17: também as «crescer / juntar» (X-…)
			out.add(link_id(*l))
	return out


# ------------------------------------------------------------------ custos e ligações
def _custos_rows(items: list, cols: list, calib, pause=None) -> tuple:
	"""``(meta, rows)`` of :func:`custos` for the T/B sides of ``items`` against the pool ``cols`` (the item itself, when
	it is in ``cols``, infinite)."""
	from src.encaixe.fit import HoleSide, pool_arrays, side_cost
	from src.leitura.shape import f_adjacent
	pa = pool_arrays(cols)
	pos = {it.id: k for k, it in enumerate(cols)}
	meta, rows = [], []
	for it in items:
		if pause is not None:
			pause()
		fa = f_adjacent([s.kind for s in it.sides])
		for i, s in enumerate(it.sides):
			if s.kind not in ("T", "B"):
				continue
			hs = HoleSide(piece_id=it.id, direction="N", side=s, f_adj=bool(fa[i]),
						  strip=None if it.strips is None else it.strips[i])
			c = side_cost(hs, pa, calib).astype(np.float32)
			if it.id in pos:
				c[pos[it.id], :] = np.inf
			rows.append(c)
			meta.append((it.id, i))
	return meta, rows


def _item_sig(it) -> bytes:
	"""What the costs of a piece's row and column are made of (its sides and strips): equal bytes, equal costs."""
	import hashlib
	h = hashlib.sha1(it.id.encode("utf-8"))
	for s in it.sides:
		h.update(str(s.kind).encode("utf-8"))
		h.update(np.float64(s.chord_mm).tobytes())
		h.update(np.ascontiguousarray(np.asarray(s.profile, float)).tobytes())
	h.update(b"-" if it.strips is None else np.ascontiguousarray(np.asarray(it.strips, np.float32)).tobytes())
	return h.digest()


_MEMO = {}                   # the last :func:`custos` (2026-12-16): {calib, ids, sigs, meta, M}
_MEMO_LOCK = threading.Lock()


def custos(items: list, calib, pause=None, memo: bool = False) -> tuple:
	"""``(meta, M)``: ``meta[r] = (k, i)`` (peça ``items[k]``, lado ``i``) dos lados T/B e ``M[r]`` = custo
	(:func:`src.encaixe.fit.side_costs`) desse lado contra cada lado de cada peça, ``(P, 4)``, infinito na própria peça.

	2026-12-16: the cost of one side against another depends only on the two pieces (and the calibration), so the
	pairs of pieces that did not change since the last call are taken from it and only the rows and columns of the
	pieces that are new or changed are computed (the same numbers: ``tests/test_soltas.py``); before, every write
	(one piece placed) computed the whole P x P again (3–5 s, competing with the GUI). ``pause``: called between
	pieces (the server yields to the GUI there). ``memo``: use and keep the last call's numbers (only the call on the
	whole pool, :func:`propostas`, sets it; a small call does not replace them)."""
	if not memo:
		meta_id, rows = _custos_rows(items, items, calib, pause)
		pos = {it.id: k for k, it in enumerate(items)}
		return [(pos[pid], i) for pid, i in meta_id], (np.stack(rows) if rows else np.zeros((0, len(items), 4), np.float32))
	ck = repr(calib)
	sigs = [_item_sig(it) for it in items]
	ids = [it.id for it in items]
	with _MEMO_LOCK:
		old = dict(_MEMO) if _MEMO.get("calib") == ck else None
	keep = set()
	if old is not None:
		osig = dict(zip(old["ids"], old["sigs"]))
		keep = {pid for pid, sg in zip(ids, sigs) if osig.get(pid) == sg}
	if len(keep) < max(1, len(items) // 2):
		meta_id, rows = _custos_rows(items, items, calib, pause)
		M = np.stack(rows) if rows else np.zeros((0, len(items), 4), np.float32)
	else:
		ocol = {pid: k for k, pid in enumerate(old["ids"])}
		orow = {key: r for r, key in enumerate(old["meta"])}
		new_items = [it for it in items if it.id not in keep]
		cidx = np.array([ocol.get(pid, 0) for pid in ids], int)
		kept_col = np.array([pid in keep for pid in ids], bool)
		# the columns of the new / changed pieces, for every row (old rows included)
		_, cnew = _custos_rows(items, new_items, calib, pause) if new_items else ([], [])
		meta_full, rnew = _custos_rows(new_items, items, calib, pause)
		fresh = dict(zip(meta_full, rnew))
		newpos = [k for k, pid in enumerate(ids) if pid not in keep]
		meta_id, rows = [], []
		r_c = 0
		for it in items:
			fa_rows = [(it.id, i) for i, s in enumerate(it.sides) if s.kind in ("T", "B")]
			for key in fa_rows:
				if it.id in keep:
					c = old["M"][orow[key]][cidx].copy()
					c[~kept_col] = np.inf
					if newpos:
						c[newpos] = cnew[r_c]
				else:
					c = fresh[key]
				r_c += 1
				rows.append(c)
				meta_id.append(key)
		M = np.stack(rows) if rows else np.zeros((0, len(items), 4), np.float32)
	with _MEMO_LOCK:
		_MEMO.clear()
		_MEMO.update({"calib": ck, "ids": ids, "sigs": sigs, "meta": meta_id, "M": M})
	pos = {pid: k for k, pid in enumerate(ids)}
	return [(pos[pid], i) for pid, i in meta_id], M


def ligacoes(ids: list, meta: list, M: np.ndarray, *, elegiveis=None, recusadas=(), custo_max: float = CUSTO_MAX,
			 margem_min: float = MARGEM_MIN) -> list:
	"""Ligações melhor-mútuas (puro): ``[{a, i, b, j, custo, margem}]`` com custo <= ``custo_max`` e margem >=
	``margem_min`` nos dois sentidos, as duas peças em ``elegiveis`` (None = todas). ``recusadas``: ids de ligações
	(:func:`link_id`) que não contam (custo infinito antes de procurar o melhor)."""
	M = M.copy()
	row = {(ids[k], i): r for r, (k, i) in enumerate(meta)}
	col = {pid: k for k, pid in enumerate(ids)}
	for lid in recusadas:
		m = _LINK.match(lid)
		if not m:
			continue
		a, i, b, j = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
		for (x, xi, y, yj) in ((a, i, b, j), (b, j, a, i)):
			r = row.get((x, xi))
			if r is not None and y in col:
				M[r, col[y], yj] = np.inf
	pm = M.min(2) if len(meta) else np.zeros((0, len(ids)))
	pj = M.argmin(2) if len(meta) else np.zeros((0, len(ids)), int)
	best = {}
	for r in range(len(meta)):
		o = np.argsort(pm[r])[:2]
		c1 = float(pm[r][o[0]])
		if not np.isfinite(c1):
			continue
		c2 = float(pm[r][o[1]]) if len(o) > 1 else np.inf
		best[r] = (ids[o[0]], int(pj[r][o[0]]), c1, (c2 / c1) if c1 > 0 else np.inf)
	out = []
	for r, (b, j, c, mg) in best.items():
		a, i = ids[meta[r][0]], meta[r][1]
		r2 = row.get((b, j))
		if r2 is None or r2 not in best or r2 < r:
			continue
		b2, j2, c2, mg2 = best[r2]
		if (b2, j2) != (a, i):
			continue
		if elegiveis is not None and (a not in elegiveis or b not in elegiveis):
			continue
		cost, mrg = max(c, c2), min(mg, mg2)
		if cost <= custo_max and mrg >= margem_min:
			out.append({"a": a, "i": int(i), "b": b, "j": int(j), "custo": float(cost), "margem": float(mrg)})
	out.sort(key=lambda l: (l["custo"], link_id(l["a"], l["i"], l["b"], l["j"])))
	return out


def _n_pecas(links) -> int:
	return len({x["a"] for x in links} | {x["b"] for x in links})


def contactos(lay: dict) -> list:
	"""Todos os pares de peças lado a lado num layout ``{peca: (r, c, rot)}`` (puro): ``[(a, i, b, j)]`` com o lado
	``i`` de ``a`` virado para o lado ``j`` de ``b`` (convenção de :func:`_place`), cada par uma vez (``b`` a este ou a
	sul de ``a``)."""
	at = {(r, c): (p, rot) for p, (r, c, rot) in lay.items()}
	out = []
	for (r, c), (a, ra) in sorted(at.items()):
		for d in ("E", "S"):
			dr, dc = STEP[d]
			q = at.get((r + dr, c + dc))
			if q is None:
				continue
			k = DIRS.index(d)
			out.append((a, (k + ra) % 4, q[0], ((k + 2) % 4 + q[1]) % 4))
	return out


def contacto_de(ids: list, meta: list, M: np.ndarray, recusadas=()):
	"""O teste de um contacto (puro): ``f(a, i, b, j) -> bool``, verdadeiro quando o lado ``i`` de ``a`` pode encaixar no
	lado ``j`` de ``b`` (custo finito em :func:`custos`: T contra B, corda dentro do corte, imagem válida). Um lado liso
	não tem linha em ``M``: virado para outra peça, não encaixa. Uma ligação em ``recusadas`` (ids de :func:`link_id`,
	:func:`ligacoes_recusadas`) também não: sem isto, uma ligação que o Tiago recusou voltava como contacto implícito
	de outro grupo (2.ª ronda da outra IA, 2026-12-16)."""
	row = {(ids[k], i): r for r, (k, i) in enumerate(meta)}
	col = {pid: k for k, pid in enumerate(ids)}
	rec = set(recusadas or ())

	def ok(a, i, b, j) -> bool:
		if rec and link_id(a, i, b, j) in rec:
			return False
		for x, xi, y, yj in ((a, i, b, j), (b, j, a, i)):
			r = row.get((x, int(xi)))
			if r is None or y not in col or not np.isfinite(M[r, col[y], int(yj)]):
				return False
		return True
	return ok


def cabe_no_tabuleiro(lay: dict, lisos: dict) -> bool:
	"""O grupo ``lay`` (:func:`layout`) pode estar no tabuleiro com os lados lisos ``lisos`` (``{peça: {lado, …}}``)
	(puro). Um lado liso virado para a direção d põe a peça na borda d do tabuleiro, por isso: (1) nenhuma peça do
	grupo fica para lá dela (a peça está na linha/coluna extrema do grupo em d); (2) todas as peças nessa linha/coluna
	extrema estão também na borda e têm de ter um lado liso virado para d; (3) um grupo pequeno não toca em duas
	bordas opostas (N e S, E e W: o tabuleiro tem dezenas de células). Vale para qualquer rotação do grupo inteiro
	(2.ª ronda da outra IA, 2026-12-16: um grupo com um lado liso virado para uma casa interior passava)."""
	por_dir: dict = {}
	for p, (r, c, rot) in lay.items():
		for k in lisos.get(p, ()):
			por_dir.setdefault(DIRS[(int(k) - rot) % 4], set()).add(p)
	if not por_dir:
		return True
	if ("N" in por_dir and "S" in por_dir) or ("E" in por_dir and "W" in por_dir):
		return False
	for d, ps in por_dir.items():
		eixo = 0 if d in ("N", "S") else 1
		vals = [v[eixo] for v in lay.values()]
		ext = min(vals) if d in ("N", "W") else max(vals)
		for p, v in lay.items():
			na_linha = v[eixo] == ext
			if (p in ps) != na_linha:
				return False
	return True


def _coerente(cand: list, contacto, lisos=None) -> bool:
	"""O grupo das ligações ``cand`` tem layout, cabe no tabuleiro pelos lados lisos (:func:`cabe_no_tabuleiro`, com
	``lisos``) e, com ``contacto``, todos os contactos que nenhuma ligação cobre podem encaixar."""
	tl = [(x["a"], x["i"], x["b"], x["j"]) for x in cand]
	lay = layout(tl)
	if lay is None:
		return False
	if lisos is not None and not cabe_no_tabuleiro(lay, lisos):
		return False
	if contacto is None:
		return True
	feitas = {frozenset(((a, int(i)), (b, int(j)))) for a, i, b, j in tl}
	return all(contacto(a, i, b, j) for a, i, b, j in contactos(lay) if frozenset(((a, i), (b, j))) not in feitas)


def agrupar(links: list, max_pecas: int = MAX_PECAS, contacto=None, lisos=None) -> list:
	"""As ligações em grupos coerentes (puro), pela ordem dada (a mais barata primeiro): ``[[ligação, …]]``. Uma
	ligação que tornasse o seu grupo incoerente (:func:`layout` None), maior do que ``max_pecas``, ou (com
	``contacto``, :func:`contacto_de`) pusesse lado a lado duas peças que não podem encaixar, ou (com ``lisos``) não
	coubesse no tabuleiro pelos lados lisos (:func:`cabe_no_tabuleiro`), fica de fora."""
	grupos: list = []
	de: dict = {}
	for l in links:
		ga, gb = de.get(l["a"]), de.get(l["b"])
		if ga is not None and ga is gb:
			cand = ga + [l]
			if _coerente(cand, contacto, lisos):
				ga.append(l)
			continue
		cand = (ga or []) + (gb or []) + [l]
		if _n_pecas(cand) > max_pecas or not _coerente(cand, contacto, lisos):
			continue
		novo = list(cand)
		for g in (ga, gb):
			if g is not None:
				grupos[:] = [x for x in grupos if x is not g]
		grupos.append(novo)
		for x in novo:
			de[x["a"]] = novo
			de[x["b"]] = novo
	return grupos


def grandes(grupos: list, min_pecas: int = MIN_PECAS) -> tuple:
	"""``(grupos com min_pecas peças ou mais, nº dos que ficaram de fora)`` (puro)."""
	ok = [g for g in grupos if _n_pecas(g) >= min_pecas]
	return ok, len(grupos) - len(ok)


def pecas_dos_pequenos(grupos: list, min_pecas: int = MIN_PECAS) -> list:
	"""As peças de cada grupo com menos de ``min_pecas`` peças (puro; não mostrados, só para o histórico, 2026-12-21)."""
	return [sorted({x["a"] for x in g} | {x["b"] for x in g}) for g in grupos if _n_pecas(g) < min_pecas]


def _cor_decide(profile, cell) -> bool:
	"""A cor na junta separa encaixes certos de errados na zona da célula: a zona do perfil tem ``dE_p90`` calibrado
	(a imagem decide lá). Sem perfil, ou fora das zonas, não."""
	try:
		z = profile.zone_of(int(cell[0]), int(cell[1]))
		return z is not None and (profile.zones().get(z) or {}).get("dE_p90") is not None
	except (AttributeError, ValueError, TypeError, KeyError):
		return False


def _medidas_par(project, items: dict, a: str, i: int, b: str, j: int, calib) -> dict:
	"""``{rms, dE, pen, cost}`` do lado ``i`` de ``a`` contra o lado ``j`` de ``b`` (:func:`src.encaixe.fit.side_costs`; um lado
	liso, ou T contra T / B contra B, dá ``cost`` infinito)."""
	from src.encaixe import fit as F
	from src.leitura.shape import f_adjacent
	inf = {"rms": float("inf"), "dE": float("nan"), "pen": 0.0, "cost": float("inf")}
	A, B = items.get(a), items.get(b)
	if A is None or B is None or A.sides[int(i)].kind not in ("T", "B"):
		return inf
	fa = f_adjacent([s.kind for s in A.sides])
	hs = F.HoleSide(piece_id=a, direction="N", side=A.sides[int(i)], f_adj=bool(fa[int(i)]),
					strip=None if A.strips is None else A.strips[int(i)])
	r = F.side_costs(hs, F.pool_arrays([B]), calib)
	return {k: float(r[k][0, int(j)]) for k in ("rms", "dE", "pen", "cost")}


def melhor_rotacao(project, lay: dict, peca: str, *, cache, calib) -> dict:
	"""A rotação de ``peca`` na sua célula de ``lay`` ({peça: (r, c, rot)}) que melhor encaixa nas vizinhas do grupo
	(2026-12-21, «Mudar posições»): para cada rotação, os custos (:func:`_medidas_par`) dos lados virados para as
	vizinhas; ganha a com menos lados impossíveis (liso, encaixe contra encaixe) e depois a de menor soma.
	``{rot, custos: [soma por rotação], encaixa: bool (nenhum lado impossível), n_vizinhas}``. Sem vizinhas, ou sem
	forma, fica a rotação que tinha."""
	from src.encaixe import fit as F
	r, c, rot0 = lay[peca]
	viz = []
	for d, (dr, dc) in STEP.items():
		for q, (rq, cq, rotq) in lay.items():
			if q != peca and (rq, cq) == (r + dr, c + dc):
				viz.append((DIRS.index(d), q, rotq))
	if not viz:
		return {"rot": int(rot0) % 4, "custos": None, "encaixa": True, "n_vizinhas": 0}
	ids = sorted({peca} | {q for _, q, _ in viz})
	items = {it.id: it for it in F.pool_items(project, pieces=ids, cache=cache)}
	if peca not in items:
		return {"rot": int(rot0) % 4, "custos": None, "encaixa": False, "n_vizinhas": len(viz)}
	best, somas = None, []
	for q in range(4):
		n_inf, tot = 0, 0.0
		for di, b, rb in viz:
			i = (di + q) % 4
			j = ((di + 2) % 4 + rb) % 4
			m = _medidas_par(project, items, peca, i, b, j, calib)["cost"] if b in items else float("inf")
			if np.isfinite(m):
				tot += m
			else:
				n_inf += 1
		somas.append(None if n_inf else round(float(tot), 4))
		k = (n_inf, tot, (q - int(rot0)) % 4)
		if best is None or k < best[0]:
			best = (k, q)
	return {"rot": best[1], "custos": somas, "encaixa": best[0][0] == 0, "n_vizinhas": len(viz)}


def ligacoes_desfeitas(prop_id_: str, lay: dict) -> list:
	"""As ligações da proposta ``prop_id_`` (``J-…``) que já não são contactos no ``lay`` gravado pelo Tiago (as peças
	mudaram de sítio: essas ligações estavam erradas), ``[(a, i, b, j)]``; [] para outro id."""
	links = parse_id(prop_id_) or []
	agora = {link_id(*l) for l in contactos(lay)}
	return [l for l in links if link_id(*l) not in agora]


def veredito(x: dict) -> str:
	"""O que a junta entre duas sugestões de lugar vizinhas diz (puro; ronda 2026-12-17, pedido do Tiago «se as
	sugestões ao lado formam um grupo, verificar se encaixam»): ``'encaixam'`` (ligação: conta para um grupo e confirma
	as duas), ``'nao'`` (contradição clara: uma das duas está errada) ou ``'duvida'`` (nem uma coisa nem outra).

	Antes só havia o custo <= :data:`CUSTO_PREVISTO`, medido no céu: na relva recusava 37 % das juntas verdadeiras (a cor
	muda muito de um lado do corte para o outro), e num grupo de 4 peças com 3 ou 4 juntas quase nunca passavam todas: o
	Tiago via 4+ sugestões lado a lado e nenhum grupo. Agora, onde a cor não decide (zona sem ``dE_p90``), conta a forma
	(rms <= :data:`RMS_PREVISTO`, sem penalização da corda) com a cor só como veto (dE <= :data:`DE_PREVISTO`); no céu, o
	custo como antes. Medido nas juntas das colocadas contra peças ao acaso da mesma zona (docs/diagnostico/soltas/
	VIZINHAS.md): relva certas 63 -> 94 %, falsas 3 -> 7 %; montanha 83 -> 94 %, 3 -> 5 %; céu igual (100 %, 9 %).
	Contradição: custo infinito, rms > :data:`RMS_CONTRADIZ` ou dE > :data:`DE_CONTRADIZ` (as certas passam 96–100 %)."""
	cost, rms, de, pen = (float(x.get(k, np.nan)) for k in ("custo", "rms", "dE", "pen"))
	if not np.isfinite(cost):
		return "nao"
	if cost <= CUSTO_PREVISTO:
		return "encaixam"
	if not np.isfinite(rms):
		return "duvida"            # só o custo (chamadas antigas sem as medidas): como antes, sem contradição
	de_ok = lambda lim: (not np.isfinite(de)) or de <= lim
	if not x.get("cor_decide") and rms <= RMS_PREVISTO and pen <= 0 and de_ok(DE_PREVISTO):
		return "encaixam"
	if rms > RMS_CONTRADIZ or not de_ok(DE_CONTRADIZ):
		return "nao"
	return "duvida"


def pares_previstos(project, entradas, *, cache, calib) -> list:
	"""Todos os pares de peças soltas que as sugestões de lugar (``fetch.json``: gémea, par…) põem em células vizinhas,
	com as medidas dos lados virados um para o outro (pedido do Tiago, 2026-12-15 noite). Cada sugestão dá a célula e a
	pose (``theta_deg``); duas vizinhas viram um lado uma para a outra (:func:`src.encaixe.fit.board_dirs`) e as medidas são as
	de :func:`src.encaixe.fit.side_costs` (custo infinito quando os dois lados não podem encaixar: liso, ou encaixe contra
	encaixe). Uma peça sugerida para dois lugares, ou um lugar com duas peças, fica de fora (não se sabe qual vale).
	``[{a, i, b, j, custo, rms, dE, pen, cor_decide, veredito, cell_a, cell_b}]`` (:func:`veredito`)."""
	from src.encaixe import fit as F
	porp, porc = collections.defaultdict(list), collections.defaultdict(list)
	for e in entradas or ():
		pid, cell, th = e.get("piece"), e.get("cell"), e.get("theta_deg")
		if not pid or not cell or th is None or pid not in project.pieces:
			continue
		p = project.pieces[pid]
		if p.estado not in LOOSE or p.same_as:
			continue
		porp[pid].append((tuple(cell), float(th)))
		porc[tuple(cell)].append(pid)
	pos = {}
	for pid, xs in porp.items():
		if len({c for c, _ in xs}) != 1 or len(set(porc[xs[0][0]])) != 1:
			continue
		sh = cache.shape(pid)
		d = F.board_dirs(sh, xs[0][1]) if sh is not None else None
		if d:
			pos[pid] = (xs[0][0], d)
	if len(pos) < 2:
		return []
	at = {c: pid for pid, (c, _) in pos.items()}
	items = {it.id: it for it in F.pool_items(project, pieces=sorted(pos), cache=cache)}
	prof = getattr(project, "profile", None)
	out = []
	for a, ((l, c), da) in sorted(pos.items()):
		for d, o in (("E", "W"), ("S", "N")):
			b = at.get((l + F.STEP[d][0], c + F.STEP[d][1]))
			if b is None or a not in items or b not in items:
				continue
			i, j = da[d], pos[b][1][o]
			m = _medidas_par(project, items, a, i, b, j, calib)
			x = {"a": a, "i": int(i), "b": b, "j": int(j), "custo": m["cost"], "rms": m["rms"], "dE": m["dE"], "pen": m["pen"],
				 "cor_decide": _cor_decide(prof, (l, c)) and _cor_decide(prof, pos[b][0]), "cell_a": [l, c], "cell_b": list(pos[b][0])}
			x["veredito"] = veredito(x)
			out.append(x)
	return out


def ligacoes_previstas(project, entradas, *, cache, calib, pares=None) -> list:
	"""As ligações dos :func:`pares_previstos` cujos lados encaixam (:func:`veredito` ``'encaixam'``): o encaixe entre
	duas sugestões vizinhas confirma as duas. ``[{a, i, b, j, custo, margem: None, origem: 'lugar'}]``."""
	pares = pares if pares is not None else pares_previstos(project, entradas, cache=cache, calib=calib)
	out = [{"a": x["a"], "i": x["i"], "b": x["b"], "j": x["j"], "custo": x["custo"], "margem": None, "origem": "lugar"}
		   for x in pares if (x.get("veredito") or veredito(x)) == "encaixam"]
	out.sort(key=lambda x: (x["custo"], link_id(x["a"], x["i"], x["b"], x["j"])))
	return out


def validacao_vizinhas(pares: list, grupo_de: Optional[dict] = None) -> dict:
	"""Validação das sugestões de lugar pelas vizinhas sugeridas (puro; o Tiago, 2026-12-15 noite: «é uma boa validação
	para sugestões futuras»): ``{peça: {encaixam: [{peca, cell}], nao: [{peca, cell}], grupo?}}`` (:func:`veredito`; uma
	junta em dúvida não entra em nenhuma das listas). Quando duas sugestões vizinhas não encaixam, uma delas está errada,
	mas não se sabe qual: as duas descem na fila, nenhuma sai. ``grupo_de``: ``{peça: {id, n}}`` das propostas de grupo
	(:func:`propostas`) em que a peça entra; o cartão diz então que forma um grupo com as sugestões ao lado."""
	out: dict = {}
	for x in pares:
		k = {"encaixam": "encaixam", "nao": "nao"}.get(x.get("veredito") or veredito(x))
		if k is None:
			continue
		for p, q, cq in ((x["a"], x["b"], x["cell_b"]), (x["b"], x["a"], x["cell_a"])):
			out.setdefault(p, {"encaixam": [], "nao": []})[k].append({"peca": q, "cell": list(cq)})
	for p, g in (grupo_de or {}).items():
		if p in out:
			out[p]["grupo"] = dict(g)
	return out


def propostas(project, *, cache=None, calib=None, ids=None, elegiveis=None, custo_max: float = CUSTO_MAX,
			  margem_min: float = MARGEM_MIN, min_pecas: int = MIN_PECAS, previstas=None, pause=None) -> dict:
	"""As propostas de grupos entre soltas do projeto: ``{propostas: [...], n_ligacoes, n_pecas_monte, forma}``.

	Cada proposta: ``{id, origem: 'soltas', custo (o da ligação mais cara), margem (a mais fraca), ligacoes, pecas}``
	(``pecas`` como em ``grupos_propostos.json``), ordenadas pela ligação mais cara (a mais segura primeiro). Só grupos
	com ``min_pecas`` peças ou mais (:data:`MIN_PECAS`); ``n_pequenas`` conta os que ficaram de fora por serem menores.
	``cache``/``calib``: os de :mod:`src.encaixe.fit` (por omissão os do projeto); ``ids``: o monte (por omissão
	:func:`src.encaixe.fit.pool_ids`); ``elegiveis``: as peças que podem entrar numa proposta (por omissão as do monte em
	``solta``/``emparelhada``; a medição às cegas passa as colocadas que finge soltas)."""
	from src.encaixe import fit as F
	calib = calib or (cache.calib if cache is not None else F.calibration(project))
	cache = cache or F._Cache(project, calib)
	pool = list(ids) if ids is not None else F.pool_ids(project)
	items = F.pool_items(project, pieces=pool, cache=cache)
	ids_ok = [it.id for it in items]
	if elegiveis is not None:
		eleg = set(elegiveis) & set(ids_ok)
	else:
		eleg = {pid for pid in ids_ok if project.pieces[pid].estado in LOOSE and not project.pieces[pid].same_as}
	meta, M = custos(items, calib, pause=pause, memo=True)
	rec = ligacoes_recusadas(project)
	ls = ligacoes(ids_ok, meta, M, elegiveis=eleg, recusadas=rec, custo_max=custo_max, margem_min=margem_min)
	# 2.ª fonte: as sugestões de lugar vizinhas confirmadas pelo encaixe entre elas (primeiro: o lugar já é uma prova)
	pares = pares_previstos(project, previstas, cache=cache, calib=calib) if previstas else []
	lp = [x for x in ligacoes_previstas(project, previstas, cache=cache, calib=calib, pares=pares)
		  if link_id(x["a"], x["i"], x["b"], x["j"]) not in rec]
	vistas = {link_id(x["a"], x["i"], x["b"], x["j"]) for x in lp}
	ls = lp + [x for x in ls if link_id(x["a"], x["i"], x["b"], x["j"]) not in vistas]
	out = []
	lisos = {it.id: {k for k, sd in enumerate(it.sides) if sd.kind == "F"} for it in items}
	# 2026-12-17: duas sugestões vizinhas que se contradizem (:func:`veredito` 'nao') nunca ficam lado a lado num grupo
	contra = {link_id(x["a"], x["i"], x["b"], x["j"]) for x in pares if x.get("veredito") == "nao"}
	todos = agrupar(ls, contacto=contacto_de(ids_ok, meta, M, recusadas=rec | contra), lisos=lisos)
	gs, n_pequenas = grandes(todos, min_pecas)
	for g in gs:
		tl = [(x["a"], x["i"], x["b"], x["j"]) for x in g]
		lay = layout(tl)
		out.append({"id": prop_id(tl), "origem": "soltas", "custo": round(max(x["custo"] for x in g), 4),
					"margem": (round(min(ms), 4) if (ms := [x["margem"] for x in g if x.get("margem") is not None]) else None),
					"pelo_lugar": sum(1 for x in g if x.get("origem") == "lugar"), "ligacoes": [link_id(*t) for t in tl],
					"pecas": _pecas(project, lay)})
	out.sort(key=lambda p: (p["custo"], -len(p["pecas"]), p["id"]))
	# 2026-12-17: onde as sugestões de lugar põem as peças de um grupo feito por elas (o cartão diz «sugeridas para …»)
	cel = {}
	for x in pares:
		cel[x["a"]], cel[x["b"]] = list(x["cell_a"]), list(x["cell_b"])
	for p in out:
		if p.get("pelo_lugar"):
			p["lugares"] = {x["peca"]: cel[x["peca"]] for x in p["pecas"] if x["peca"] in cel}
	grupo_de = {x["peca"]: {"id": p["id"], "n": len(p["pecas"])} for p in out if p.get("pelo_lugar") for x in p["pecas"]}
	# 2026-12-17 (src/encaixe/juntar.py): soltas que encaixam num grupo solto e grupos soltos que encaixam entre si, com os
	# mesmos custos (o monte já tem os membros dos grupos soltos)
	from src.encaixe import juntar as JU
	try:
		jun = JU.propostas(project, ids_ok, meta, M, items=items, recusadas=rec, contra=contra)
	except Exception as e:  # noqa: BLE001 - nunca estraga os grupos entre soltas
		jun = []
		import logging
		logging.getLogger("ppf.buracos").warning(f"crescer/juntar grupos soltos não calculado: {type(e).__name__}: {e}")
	return {"propostas": out, "juntar": jun, "n_pequenas": n_pequenas, "pequenos": pecas_dos_pequenos(todos, min_pecas), "n_ligacoes": len(ls), "n_ligacoes_lugar": len(lp),
			"vizinhas": validacao_vizinhas(pares, grupo_de), "n_pecas_monte": len(ids_ok), "n_soltas": len(eleg),
			"forma": getattr(calib, "forma", "") or "indice"}
