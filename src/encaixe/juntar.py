"""Crescer e juntar grupos soltos (ronda 2026-12-17, pedido do Tiago): uma peça solta que encaixa num grupo solto, dois
grupos soltos que encaixam um no outro, e uma peça solta que liga dois grupos («conectora»).

O Tiago: «sugestões para peças soltas se encaixarem a grupos soltos, e se validar, a peça fica encaixada ao grupo solto»;
«se uma peça era sugerida para 2 grupos soltos, era conectora desses dois grupos: se tudo se validar fisicamente, fica
tudo num grupo só». As sugestões para o tabuleiro (peças e grupos) não mudam: isto só lê os custos que
:mod:`src.encaixe.soltas` já calcula sobre o mesmo monte.

Método (o de :mod:`src.encaixe.soltas`, com os grupos como peças rígidas):

* o monte de :func:`src.encaixe.fit.pool_ids` já tem as soltas e os membros dos grupos soltos; os custos de cada lado contra
  cada lado são os de :func:`src.encaixe.soltas.custos` (a mesma memória: nada se calcula de novo);
* uma **ligação** é a de :func:`src.encaixe.soltas.ligacoes` (melhor mútuo), agora também com os membros dos grupos, com custo <=
  :data:`CUSTO_MAX` e margem >= :data:`MARGEM_MIN` (mais exigente na margem do que os grupos entre soltas: medido às cegas); contam só as que ligam uma solta a um membro
  de um grupo, ou membros de dois grupos diferentes (uma ligação entre duas soltas é da :mod:`src.encaixe.soltas`; dentro do
  mesmo grupo não é nada);
* cada **sugestão** é uma unidade pequena, para se confirmar na mesa numa só vez: uma solta com as suas ligações (a um
  grupo: «crescer»; a dois ou mais: «conectora»), ou dois grupos ligados diretamente («juntar»);
* o grupo que fica é o maior (empate: o id menor), no seu referencial (a posição na mesa mantém-se); os outros rodam e
  deslocam-se para lá. Fica de fora uma sugestão que ponha duas peças na mesma célula, duas ligações que não concordem,
  **um contacto novo que não pode encaixar** (todas as peças lado a lado de origens diferentes: :func:`src.encaixe.soltas.contacto_de`,
  que também recusa as ligações que o Tiago já recusou) ou um lado liso virado para dentro
  (:func:`src.encaixe.soltas.cabe_no_tabuleiro`);
* uma peça que encaixa em dois lados do grupo (num canto) é uma prova mais forte: ``contactos`` conta os contactos
  novos e ``fortes`` os que têm custo <= :data:`src.encaixe.soltas.CUSTO_MAX`.

O id (``X-`` + as ligações, como o ``J-…`` de :mod:`src.encaixe.soltas`) chega para refazer a sugestão com o projeto de agora
(:func:`proposta_de_id`); «Não encaixa» recusa as ligações do id (:func:`src.encaixe.soltas.ligacoes_recusadas` lê-as).
A resposta grava ``section_reshaped`` (:meth:`src.projeto.state.Project.reshape_section`), desfazível.

Puro: lê o projeto e não escreve nada.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

__all__ = ["PREFIXO", "CUSTO_MAX", "MARGEM_MIN", "is_juntar_id", "prop_id", "parse_id", "layout_grupo", "grupos_soltos", "transformar",
		   "montar", "recusadas_dos_grupos", "propostas", "proposta_de_id", "estado"]

PREFIXO = "X-"
CUSTO_MAX = 1.2              # custo máximo de cada ligação (unidades do custo de lado de src.encaixe.fit)
MARGEM_MIN = 1.5             # margem mínima (2.ª / 1.ª, nos dois sentidos) de cada ligação
# Medido às cegas (tools/diagnostico/juntar/cego.py, docs/diagnostico/juntar/CEGO.md): uma ligação sozinha a um grupo é
# pouca prova; o que separa as certas das erradas é a margem, não o custo. Com a regra dos grupos entre soltas (0,8 / 1,1)
# só 38 % das sugestões certas na montanha e no vale (a peça certa quase nunca está no monte e outra fica em 1.º); com
# 1,2 / 1,5, 27 de 29 certas nas três zonas (semente 17) e na validação noutra semente (ver CEGO.md).


def is_juntar_id(pid) -> bool:
	return isinstance(pid, str) and pid.startswith(PREFIXO)


def prop_id(links) -> str:
	"""``X-`` + os ids das ligações (:func:`src.encaixe.soltas.link_id`), ordenados, separados por ``~``."""
	from src.encaixe.soltas import link_id
	return PREFIXO + "~".join(sorted(link_id(*l[:4]) for l in links))


def parse_id(pid) -> Optional[list]:
	"""``[(a, i, b, j)]`` das ligações de um id :func:`prop_id`, ou None."""
	from src.encaixe import soltas as SO
	if not is_juntar_id(pid):
		return None
	return SO.parse_id(SO.PREFIXO + pid[len(PREFIXO):])


# ------------------------------------------------------------------ grupos
def _rot_legado(project, pid: str, section) -> Optional[int]:
	"""A rotação no grupo (a convenção de ``rot_local``) de um membro de um grupo do legado (sem ``rot_local``): o quarto
	de volta cuja pose (:func:`src.desenho.render.layout_theta`) fica mais perto da pose do membro no grupo
	(:func:`src.encaixe.grupos.group_theta` com o grupo sem rodar), dentro de :data:`src.encaixe.grupos.IMPLIED_TOL_DEG`."""
	from src.encaixe import grupos as GR
	from src.imagem.locate import wrap_deg
	from src.desenho.render import layout_theta
	sh = project.shape(pid)
	if sh is None:
		return None
	g = GR.group_theta(project, pid, 0, section=section)
	if g is None:
		return None
	d = {}
	for q in range(4):
		th = layout_theta(sh, q)
		if th is not None:
			d[q] = abs(float(wrap_deg(float(th) - float(g))))
	if not d:
		return None
	q = min(d, key=lambda k: (d[k], k))
	return q if d[q] <= GR.IMPLIED_TOL_DEG else None


def layout_grupo(project, gid: str) -> Optional[dict]:
	"""``{peça: (linha, coluna, rot)}`` do grupo no seu referencial (``cells_local``, ``rot_local``; num grupo do legado
	a rotação vem da pose, :func:`_rot_legado`), ou None quando o grupo não pode crescer: com lugar no tabuleiro, com
	uma peça que não está ``em_seccao`` (posta à mão, repetida) ou sem rotação conhecida para uma peça."""
	s = project.sections.get(gid)
	if s is None or s.anchor.get("anchored") or not s.cells_local:
		return None
	out = {}
	for pid, rc in s.cells_local.items():
		p = project.pieces.get(pid)
		if p is None or p.estado != "em_seccao" or p.same_as:
			return None
		rot = s.rot_local.get(pid) if s.rot_local else None
		if rot is None:
			rot = _rot_legado(project, pid, s)
		if rot is None:
			return None
		out[pid] = (int(rc[0]), int(rc[1]), int(rot))
	return out


def grupos_soltos(project) -> dict:
	"""``{gid: layout}`` dos grupos soltos que podem crescer (visíveis, :func:`src.projeto.mesa.is_loose`, e
	:func:`layout_grupo` não None)."""
	from src.projeto import mesa
	out = {}
	for gid in sorted(project.sections):
		if not mesa.is_loose(project, gid):
			continue
		lay = layout_grupo(project, gid)
		if lay:
			out[gid] = lay
	return out


def transformar(lay: dict, q: int, dr: int, dc: int) -> dict:
	"""O layout ``lay`` rodado ``q`` quartos de volta no sentido dos ponteiros (as células e as rotações, a convenção
	de :func:`src.encaixe.soltas._turn`) e deslocado de ``(dr, dc)`` (puro)."""
	from src.encaixe.soltas import _turn
	out = {}
	for p, (r, c, rot) in lay.items():
		a, b = _turn(r, c, q)
		out[p] = (a + dr, b + dc, (int(rot) - q) % 4)
	return out


def _juntar_em(pos: dict, a: str, i: int, b: str, j: int, lay_b: dict) -> Optional[dict]:
	"""``lay_b`` (o grupo de ``b``) no referencial de ``pos``, com o lado ``j`` de ``b`` virado para o lado ``i`` de
	``a`` (``a`` em ``pos``), ou None."""
	from src.encaixe.soltas import _place
	R, C, rb = _place(pos, a, i, j)
	r2, c2, rot2 = lay_b[b]
	q = (int(rot2) - int(rb)) % 4
	t = transformar(lay_b, q, 0, 0)
	return transformar(lay_b, q, R - t[b][0], C - t[b][1])


def montar(origem: dict, links: list, receptor: str, layouts: dict) -> Optional[dict]:
	"""O layout de uma sugestão (puro): ``origem`` = ``{peça: gid ou None}`` (None = solta), ``links`` = ``[(a, i, b,
	j)]``, ``receptor`` = o gid que fica, ``layouts`` = ``{gid: layout}``. ``{peça: (r, c, rot)}`` no referencial do
	receptor, ou None quando as ligações não concordam ou duas peças caem na mesma célula."""
	pos = dict(layouts[receptor])
	todo = list(links)
	while todo:
		progress = False
		for l in list(todo):
			a, i, b, j = l
			if a not in pos and b not in pos:
				continue
			if a not in pos:
				a, i, b, j = b, j, a, i
			gb = origem.get(b)
			lay_b = layouts[gb] if gb is not None else {b: (0, 0, 0)}
			novo = _juntar_em(pos, a, i, b, j, lay_b)
			if novo is None:
				return None
			if b in pos:
				if pos[b] != novo[b]:
					return None
			else:
				cel = {(v[0], v[1]) for v in pos.values()}
				if any((v[0], v[1]) in cel for v in novo.values()):
					return None
				pos.update(novo)
			todo.remove(l)
			progress = True
		if not progress:
			return None
	return pos


# ------------------------------------------------------------------ sugestões
def _contactos_novos(lay: dict, origem: dict) -> list:
	"""Os contactos (:func:`src.encaixe.soltas.contactos`) entre peças de origens diferentes (dois grupos, ou uma solta)."""
	from src.encaixe.soltas import contactos
	def o(p):
		g = origem.get(p)
		return g if g is not None else "solta:" + p
	return [t for t in contactos(lay) if o(t[0]) != o(t[2])]


def _pecas(project, lay: dict, origem: dict) -> list:
	r0 = min(v[0] for v in lay.values())
	c0 = min(v[1] for v in lay.values())
	out = []
	for pid, (r, c, rot) in sorted(lay.items(), key=lambda kv: (kv[1][0], kv[1][1], kv[0])):
		x = project.pieces.get(pid)
		out.append({"peca": pid, "saco": getattr(x, "lote", None), "n_no_saco": getattr(x, "n_no_lote", None),
					"scan_id": getattr(x, "scan_id", None), "linha": int(r - r0), "coluna": int(c - c0), "rot": int(rot),
					"grupo": origem.get(pid)})
	return out


def _receptor(gids, layouts: dict) -> str:
	return sorted(gids, key=lambda g: (-len(layouts[g]), g))[0]


def _sugestao(project, links: list, origem: dict, layouts: dict, contacto=None, lisos=None, custo: dict = None,
			  margens: Optional[dict] = None) -> Optional[dict]:
	"""Uma sugestão a partir das suas ligações, validada, ou None."""
	from src.encaixe import soltas as SO
	gids = sorted({origem[p] for t in links for p in (t[0], t[2]) if origem.get(p) is not None})
	if not gids:
		return None
	rec = _receptor(gids, layouts)
	lay = montar(origem, links, rec, layouts)
	if lay is None:
		return None
	if any(g not in gids for g in {origem.get(p) for p in lay if origem.get(p) is not None}):
		return None
	novos = _contactos_novos(lay, origem)
	if contacto is not None and not all(contacto(*t) for t in novos):
		return None
	if lisos is not None and not SO.cabe_no_tabuleiro(lay, lisos):
		return None
	soltas = sorted(p for p in lay if origem.get(p) is None)
	cus = custo if custo is not None else {}
	cs = [float(cus.get(SO.link_id(*t), np.nan)) for t in links]
	fortes = sum(1 for t in novos if float(cus.get(SO.link_id(*t), np.inf)) <= SO.CUSTO_MAX)
	mg = [float(margens[SO.link_id(*t)]) for t in links if margens and SO.link_id(*t) in margens]
	tipo = "juntar" if len(gids) >= 2 else "crescer"
	pid = prop_id(links)
	return {"id": pid, "origem": "juntar", "tipo": tipo, "receptor": rec, "grupos": gids, "soltas": soltas,
			"ligacoes": [SO.link_id(*t) for t in links], "custo": (max(cs) if cs and all(np.isfinite(cs)) else None),
			"margem": (min(mg) if mg and len(mg) == len(links) else None),
			"contactos": len(novos), "fortes": int(fortes), "local": {p: list(v) for p, v in lay.items()},
			"pecas": _pecas(project, lay, origem)}


def recusadas_dos_grupos(project, layouts: dict) -> set:
	"""As ligações das propostas de onde cada grupo saiu (``Section.proposta``, ``J-…`` de :mod:`src.encaixe.soltas`) que ligam
	uma peça que ficou fora do grupo: o Tiago respondeu «Só algumas» sem ela, por isso não encaixou ali (as respostas
	de antes de 2026-12-16 não gravaram a recusa dessas ligações)."""
	from src.encaixe import soltas as SO
	out = set()
	for gid, lay in layouts.items():
		s = project.sections.get(gid)
		for a, i, b, j in (SO.parse_id(getattr(s, "proposta", None)) or ()):
			if a not in lay or b not in lay:
				out.add(SO.link_id(a, i, b, j))
	return out


def propostas(project, ids: list, meta: list, M: np.ndarray, *, items=None, recusadas=(), contra=(),
			  custo_max: float = None, margem_min: float = None, layouts: Optional[dict] = None,
			  elegiveis=None) -> list:
	"""As sugestões «crescer» / «juntar» do projeto, com os custos ``(ids, meta, M)`` de :func:`src.encaixe.soltas.custos` sobre
	o monte (que já inclui os membros dos grupos soltos). ``items``: os :class:`src.encaixe.fit.FitItem` do monte (os lados
	lisos para :func:`src.encaixe.soltas.cabe_no_tabuleiro`); ``recusadas``: ligações recusadas (:func:`src.encaixe.soltas.ligacoes_recusadas`);
	``contra``: contactos que não podem ficar lado a lado. ``layouts``: ``{gid: layout}`` (por omissão
	:func:`grupos_soltos`). Ordenadas: as com mais contactos fortes primeiro, depois o custo."""
	from src.encaixe import soltas as SO
	custo_max = CUSTO_MAX if custo_max is None else custo_max
	margem_min = MARGEM_MIN if margem_min is None else margem_min
	layouts = grupos_soltos(project) if layouts is None else layouts
	if not layouts:
		return []
	idset = set(ids)
	membro = {p: g for g, lay in layouts.items() for p in lay}
	if not all(p in idset for p in membro):
		layouts = {g: lay for g, lay in layouts.items() if all(p in idset for p in lay)}
		membro = {p: g for g, lay in layouts.items() for p in lay}
	if elegiveis is not None:
		soltas = {p for p in elegiveis if p in idset and p not in membro}
	else:
		soltas = {p for p in ids if p not in membro and project.pieces[p].estado in SO.LOOSE and not project.pieces[p].same_as}
	rec = set(recusadas or ()) | recusadas_dos_grupos(project, layouts)
	ls = SO.ligacoes(ids, meta, M, elegiveis=soltas | set(membro), recusadas=rec, custo_max=custo_max, margem_min=margem_min)
	# custo de cada par de lados (para dizer quantos contactos novos são fortes)
	row = {(ids[k], i): r for r, (k, i) in enumerate(meta)}
	col = {p: k for k, p in enumerate(ids)}

	class _Custo(dict):
		def get(self, lid, default=None):
			m = SO._LINK.match(lid)
			if not m:
				return default
			a, i, b, j = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
			r1, r2 = row.get((a, i)), row.get((b, j))
			if r1 is None or r2 is None or a not in col or b not in col:
				return default
			return max(float(M[r1, col[b], j]), float(M[r2, col[a], i]))
	custo = _Custo()
	contacto = SO.contacto_de(ids, meta, M, recusadas=rec | set(contra or ()))
	lisos = None
	if items is not None:
		lisos = {it.id: {k for k, sd in enumerate(it.sides) if sd.kind == "F"} for it in items}
	margens = {SO.link_id(x["a"], x["i"], x["b"], x["j"]): x["margem"] for x in ls}
	por_solta, diretas = {}, {}
	for x in ls:
		a, b = x["a"], x["b"]
		ga, gb = membro.get(a), membro.get(b)
		t = (a, x["i"], b, x["j"])
		if ga is None and gb is None:
			continue                           # solta com solta: é da src/encaixe/soltas.py
		if ga is not None and gb is not None:
			if ga != gb:
				diretas.setdefault(tuple(sorted((ga, gb))), []).append(t)
			continue
		s = a if ga is None else b
		por_solta.setdefault(s, []).append(t)
	origem_base = dict(membro)
	out, vistos = [], set()
	for s, links in sorted(por_solta.items()):
		origem = dict(origem_base, **{s: None})
		sg = _sugestao(project, links, origem, layouts, contacto, lisos, custo, margens)
		if sg is None and len({membro.get(t[0]) or membro.get(t[2]) for t in links}) > 1:
			# a conectora não fecha: fica a ligação mais barata dela a um só grupo
			best = min(links, key=lambda t: custo.get(SO.link_id(*t), np.inf))
			sg = _sugestao(project, [best], origem, layouts, contacto, lisos, custo, margens)
		if sg is not None and sg["id"] not in vistos:
			vistos.add(sg["id"])
			out.append(sg)
	for (g1, g2), links in sorted(diretas.items()):
		sg = _sugestao(project, links, dict(origem_base), layouts, contacto, lisos, custo, margens)
		if sg is not None and sg["id"] not in vistos:
			vistos.add(sg["id"])
			out.append(sg)
	out.sort(key=lambda p: (-p["fortes"], p["custo"] if p["custo"] is not None else 9e9, p["id"]))
	return out


def proposta_de_id(project, pid: str) -> Optional[dict]:
	"""A sugestão de um id :func:`prop_id`, refeita com os grupos de agora (sem custos nem validação de contactos), ou
	None quando o id não é destes, uma peça já não está onde estava (uma solta que já não está solta, um membro que já
	não está num grupo solto) ou as ligações deixaram de fazer sentido."""
	from src.encaixe import soltas as SO
	links = parse_id(pid)
	if not links:
		return None
	origem, layouts = {}, {}
	for a, _i, b, _j in links:
		for p in (a, b):
			q = project.pieces.get(p)
			if q is None:
				return None
			if q.estado == "em_seccao" and q.seccao_id:
				lay = layouts.get(q.seccao_id) or layout_grupo(project, q.seccao_id)
				if lay is None:
					return None
				layouts[q.seccao_id] = lay
				origem[p] = q.seccao_id
			elif q.estado in SO.LOOSE and not q.same_as:
				origem[p] = None
			else:
				return None
	for g, lay in layouts.items():
		for p in lay:
			origem.setdefault(p, g)
	sg = _sugestao(project, links, origem, layouts)
	if sg is not None:
		sg["id"] = pid
	return sg


def estado(project, pid: str) -> str:
	"""``aceite`` (um grupo tem este id nas ``juntas``), ``recusada`` («Não encaixa» em vigor), ``por_responder`` (a
	sugestão ainda se refaz com o projeto de agora) ou ``sem_pecas``."""
	for s in project.sections.values():
		if pid in (s.juntas or ()):
			return "aceite"
	if pid in (getattr(project.model, "propostas_recusadas", None) or {}):
		return "recusada"
	return "por_responder" if proposta_de_id(project, pid) is not None else "sem_pecas"
