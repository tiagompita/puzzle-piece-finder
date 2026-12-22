"""Grupos propostos entre peças soltas (F4b, ronda 2026-12-01): o que o Tiago confirma na GUI.

Os 17 quadrados 2×2 de 2026-11-10 (``docs/diagnostico/grupos_soltos/quadrados_17.json``) foram montados fisicamente
pelo Tiago, mas nunca registados no estado. ``projects/<id>/grupos_propostos.json`` (gerado por
``tools/diagnostico/grupos_soltos/propostas.py``, configuração versionada) lista-os já fundidos quando partilham peças
(1+12; 7+8+16+17); cada proposta só passa a grupo (``Project.register_section`` com ``rot_local``, ``proposta`` e
``fonte='tiago'``) com a resposta do Tiago:

* «Tenho assim»: o grupo inteiro (as peças disponíveis, :func:`disponiveis`);
* «Está diferente» / «Só algumas»: as peças que ele marca como encaixadas (:func:`validar_escolha`), com as posições e
  rotações da proposta; desde 2026-12-16 a escolha pode partir-se em várias partes (uma peça do meio, a «ponte», que
  não encaixou): cada parte de 2 ou mais peças fica um grupo (:func:`partes`);
* «Mudar posições» (2026-12-21, pedido do Tiago: as peças encaixam todas, mas algumas noutro sítio do grupo): o
  Tiago muda peças de célula dentro do grupo (:func:`mover`, troca quando a célula tem peça) e grava o grupo como o
  tem na mesa; ``lugares`` {peça: (linha, coluna, rot)} substitui as posições da proposta (:func:`com_lugares`);
* «Não tenho / desmanchei»: ``group_proposal_declined`` (desfaz-se com ``group_proposal_restored``).

Puro: as funções recebem o projeto (só leitura) e as propostas já lidas; :func:`ler` é a única que lê um ficheiro.

Convenções (as de ``quadrados_17.json``): ``linha``/``coluna`` = célula local, (0, 0) no canto de cima à esquerda,
linha a crescer para baixo; ``rot`` = o lado k da peça olha a direção ``DIRS[(k - rot) % 4]`` (N, E, S, W).
"""

from __future__ import annotations

import json
import os
from typing import Optional

__all__ = ["FICHEIRO", "ler", "fundir_quadrados", "por_id", "procurar", "disponiveis", "estado", "estados", "validar_escolha",
		   "partes", "layout", "secao_hipotetica", "ESTADOS", "contagem", "ler_lugares", "lugares_txt", "com_lugares",
		   "validar_lugares", "mover"]

FICHEIRO = "grupos_propostos.json"
ESTADOS = ("por_responder", "confirmada", "diferente", "recusada", "sem_pecas")
_STEP = ((-1, 0), (0, 1), (1, 0), (0, -1))


def ler(project) -> Optional[dict]:
	"""O ``grupos_propostos.json`` do projeto, ou None quando não existe."""
	fp = project.p(FICHEIRO)
	if not os.path.exists(fp):
		return None
	with open(fp, encoding="utf-8") as f:
		return json.load(f)


def _turn(dr: int, dc: int, q: int) -> tuple:
	"""Offset after ``q`` quarter turns clockwise (the convention of :func:`src.projeto.state.section_cell`)."""
	for _ in range(q % 4):
		dr, dc = dc, -dr
	return dr, dc


def _pid(n: int) -> str:
	return f"Q{int(n):02d}"


def fundir_quadrados(grupos: list) -> list:
	"""Os grupos de ``quadrados_17.json`` fundidos pelas peças partilhadas (componentes ligadas), num só referencial.

	Cada componente começa no quadrado de número mais baixo; um quadrado que partilha a peça p com o grupo já montado
	entra rodado ``q = rot_B(p) - rot_A(p)`` quartos de volta e transladado para p cair na sua célula. Uma peça
	partilhada com outra célula ou outra rotação, ou duas peças na mesma célula, é incoerência: ``ValueError``.
	Devolve ``[{id, quadrados, margem, pecas: [{peca, saco, n_no_saco, scan_id, linha, coluna, rot}]}]`` com as
	células normalizadas (mínimo 0) e as peças por (linha, coluna)."""
	by_n = {int(g["n"]): g for g in grupos}
	parent = {n: n for n in by_n}

	def find(x):
		while parent[x] != x:
			parent[x] = parent[parent[x]]
			x = parent[x]
		return x

	owner = {}
	for n in sorted(by_n):
		for p in by_n[n]["pecas"]:
			if p["peca"] in owner:
				a, b = find(owner[p["peca"]]), find(n)
				parent[max(a, b)] = min(a, b)
			else:
				owner[p["peca"]] = n
	comps = {}
	for n in sorted(by_n):
		comps.setdefault(find(n), []).append(n)
	out = []
	for root in sorted(comps):
		ns = comps[root]
		info = {}
		lay = {}
		for p in by_n[ns[0]]["pecas"]:
			lay[p["peca"]] = (int(p["linha"]), int(p["coluna"]), int(p["rot"]))
			info[p["peca"]] = p
		todo = list(ns[1:])
		while todo:
			n = next((m for m in todo if any(p["peca"] in lay for p in by_n[m]["pecas"])), None)
			if n is None:
				raise ValueError(f"quadrados {todo} sem peça em comum com {sorted(set(ns) - set(todo))}")
			todo.remove(n)
			sq = by_n[n]["pecas"]
			ref = next(p for p in sq if p["peca"] in lay)
			rA, cA, rlA = lay[ref["peca"]]
			q = (int(ref["rot"]) - rlA) % 4
			cells = {(r, c): pid for pid, (r, c, _) in lay.items()}
			for p in sq:
				dr, dc = _turn(int(p["linha"]) - int(ref["linha"]), int(p["coluna"]) - int(ref["coluna"]), q)
				new = (rA + dr, cA + dc, (int(p["rot"]) - q) % 4)
				if p["peca"] in lay:
					if lay[p["peca"]] != new:
						raise ValueError(f"{p['peca']}: posição incoerente entre quadrados ({lay[p['peca']]} != {new})")
					continue
				if (new[0], new[1]) in cells:
					raise ValueError(f"{p['peca']} e {cells[(new[0], new[1])]} na mesma célula local {new[:2]}")
				lay[p["peca"]] = new
				cells[(new[0], new[1])] = p["peca"]
				info[p["peca"]] = p
		r0 = min(v[0] for v in lay.values())
		c0 = min(v[1] for v in lay.values())
		pecas = []
		for pid, (r, c, rl) in sorted(lay.items(), key=lambda kv: (kv[1][0], kv[1][1])):
			src = info[pid]
			pecas.append({"peca": pid, "saco": src.get("saco"), "n_no_saco": src.get("n_no_saco"),
						  "scan_id": src.get("scan_id"), "linha": r - r0, "coluna": c - c0, "rot": rl})
		out.append({"id": "+".join(_pid(n) for n in ns), "quadrados": ns,
					"margem": round(min(float(by_n[n].get("margem") or 0.0) for n in ns), 4), "pecas": pecas})
	return out


def por_id(propostas: Optional[dict]) -> dict:
	"""``{id: proposta}`` do ``grupos_propostos.json`` lido."""
	return {p["id"]: p for p in ((propostas or {}).get("propostas") or [])}


def procurar(project, prop_id) -> Optional[dict]:
	"""A proposta ``prop_id``: a do ``grupos_propostos.json`` ou, para um id de grupo entre soltas (``J-…``,
	:mod:`src.encaixe.soltas`, ronda 2026-12-15), a refeita a partir do id. None quando não existe."""
	if not prop_id:
		return None
	from src.encaixe import juntar as JU
	from src.encaixe import soltas as SO
	if JU.is_juntar_id(prop_id):
		return JU.proposta_de_id(project, prop_id)      # 2026-12-17: crescer / juntar grupos soltos
	if SO.is_soltas_id(prop_id):
		return SO.proposta_de_id(project, prop_id)
	return por_id(ler(project)).get(prop_id)


def _section_of(project, prop_id: str):
	for gid, s in sorted(project.sections.items()):
		if s.proposta == prop_id:
			return gid, s
	return None, None


def disponiveis(project, prop: dict) -> dict:
	"""``{pid: motivo | None}``: None = a peça pode entrar no grupo agora (``solta``, ``emparelhada`` ou ``colocada``
	à mão); senão o motivo (``descartada``, ``repetida``, ``noutro_grupo``, ``guardada``, ``desconhecida``)."""
	out = {}
	for p in prop["pecas"]:
		pid = p["peca"]
		q = project.pieces.get(pid)
		if q is None:
			out[pid] = "desconhecida"
		elif q.estado == "descartada":
			out[pid] = "descartada"
		elif q.same_as:
			out[pid] = "repetida"
		elif q.seccao_id and q.seccao_id in project.sections and project.sections[q.seccao_id].proposta != prop["id"]:
			out[pid] = "noutro_grupo"
		elif q.estado == "posicao_conhecida":
			out[pid] = "guardada"
		else:
			out[pid] = None
	return out


def estado(project, prop: dict) -> dict:
	"""Estado de uma proposta a partir do estado do projeto (que vem do log): ``{estado, grupo, pecas_grupo,
	indisponiveis {pid: motivo}, colocadas [pid]}``. ``confirmada`` = um grupo registado com esta proposta e todas as
	peças disponíveis; ``diferente`` = um grupo com só parte delas («Está diferente»); ``recusada`` = «Não tenho /
	desmanchei» em vigor; ``sem_pecas`` = menos de 2 peças disponíveis; senão ``por_responder``."""
	gid, s = _section_of(project, prop["id"])
	disp = disponiveis(project, prop)
	ind = {pid: m for pid, m in disp.items() if m is not None}
	col = [pid for pid, m in disp.items() if m is None and project.pieces[pid].estado == "colocada"]
	if s is not None:
		ok = [pid for pid, m in disp.items() if m is None]
		est = "confirmada" if set(s.cells_local) >= set(ok) else "diferente"
		return {"estado": est, "grupo": gid, "pecas_grupo": sorted(s.cells_local), "indisponiveis": ind, "colocadas": col}
	if prop["id"] in project.model.propostas_recusadas:
		return {"estado": "recusada", "grupo": None, "pecas_grupo": [], "indisponiveis": ind, "colocadas": col}
	n_ok = sum(1 for m in disp.values() if m is None)
	return {"estado": "por_responder" if n_ok >= 2 else "sem_pecas", "grupo": None, "pecas_grupo": [],
			"indisponiveis": ind, "colocadas": col}


def estados(project, propostas: Optional[dict]) -> dict:
	"""``{id: estado(...)}`` de todas as propostas."""
	return {pid: estado(project, p) for pid, p in por_id(propostas).items()}


def partes(prop: dict, pecas) -> list:
	"""As partes ligadas de ``pecas`` na posição da proposta (peças lado a lado), cada uma uma lista pela ordem da
	proposta, as maiores primeiro (2026-12-16: uma peça do meio que não encaixou parte o grupo em dois)."""
	sel = set(pecas or [])
	order = [p["peca"] for p in prop["pecas"] if p["peca"] in sel]
	pos = {p["peca"]: (int(p["linha"]), int(p["coluna"])) for p in prop["pecas"] if p["peca"] in sel}
	at = {rc: pid for pid, rc in pos.items()}
	seen, out = set(), []
	for start in order:
		if start in seen:
			continue
		comp, todo = {start}, [start]
		seen.add(start)
		while todo:
			r, c = pos[todo.pop()]
			for dr, dc in _STEP:
				n = at.get((r + dr, c + dc))
				if n is not None and n not in seen:
					seen.add(n)
					comp.add(n)
					todo.append(n)
		out.append([x for x in order if x in comp])
	out.sort(key=lambda c: -len(c))
	return out


def validar_escolha(prop: dict, pecas, recusa_possivel: bool = False) -> Optional[str]:
	"""None quando ``pecas`` (as que o Tiago marcou como encaixadas em «Está diferente» / «Só algumas») dão uma
	resposta: todas da proposta e pelo menos uma parte (:func:`partes`) de 2 peças ou mais. ``recusa_possivel``: as
	peças por marcar têm ligações que se podem recusar (grupos entre soltas): então chega uma peça marcada. Senão a
	frase para o ecrã."""
	sel = list(dict.fromkeys(pecas or []))
	mine = {p["peca"] for p in prop["pecas"]}
	if [pid for pid in sel if pid not in mine]:
		return "Há peças escolhidas que não são deste grupo."
	if recusa_possivel and sel:
		return None
	if not any(len(c) >= 2 for c in partes(prop, sel)):
		return "Marca pelo menos duas peças que encaixaram uma na outra."
	return None


def layout(prop: dict, pecas=None) -> tuple:
	"""``(cells_local, rot_local)`` da proposta (ou só de ``pecas``), com as células normalizadas (mínimo 0)."""
	sel = set(pecas) if pecas is not None else None
	ps = [p for p in prop["pecas"] if sel is None or p["peca"] in sel]
	if not ps:
		return {}, {}
	r0 = min(int(p["linha"]) for p in ps)
	c0 = min(int(p["coluna"]) for p in ps)
	return ({p["peca"]: (int(p["linha"]) - r0, int(p["coluna"]) - c0) for p in ps},
			{p["peca"]: int(p["rot"]) for p in ps})


def ler_lugares(x) -> Optional[dict]:
	"""``{peça: (linha, coluna, rot)}`` de um dicionário (JSON: ``{peça: [l, c, rot]}``) ou do texto da URL
	(``P0001:0,1,2;P0002:1,1,0``, :func:`lugares_txt`); None quando vazio ou mal formado."""
	if not x:
		return None
	try:
		if isinstance(x, str):
			items = []
			for part in x.split(";"):
				if not part.strip():
					continue
				pid, v = part.split(":")
				items.append((pid.strip(), v.split(",")))
		else:
			items = list(dict(x).items())
		out = {}
		for pid, v in items:
			l, c, rot = (int(v[0]), int(v[1]), int(v[2]))
			out[str(pid)] = (l, c, rot % 4)
		return out or None
	except (ValueError, TypeError, IndexError, AttributeError):
		return None


def lugares_txt(lug: Optional[dict]) -> str:
	"""O texto de :func:`ler_lugares` (ordenado: o mesmo grupo dá o mesmo texto)."""
	return ";".join(f"{pid}:{int(v[0])},{int(v[1])},{int(v[2]) % 4}" for pid, v in sorted((lug or {}).items()))


def com_lugares(prop: dict, lugares: Optional[dict]) -> dict:
	"""A proposta com as peças de ``lugares`` (:func:`ler_lugares`) noutra célula / rotação, as células normalizadas
	(mínimo 0); o resto igual. Sem ``lugares``, a própria proposta."""
	if not lugares:
		return prop
	pcs = []
	for q in prop["pecas"]:
		v = lugares.get(q["peca"])
		pcs.append(dict(q, linha=int(v[0]), coluna=int(v[1]), rot=int(v[2]) % 4) if v is not None else dict(q))
	r0 = min(int(q["linha"]) for q in pcs)
	c0 = min(int(q["coluna"]) for q in pcs)
	for q in pcs:
		q["linha"], q["coluna"] = int(q["linha"]) - r0, int(q["coluna"]) - c0
	return dict(prop, pecas=pcs)


def validar_lugares(prop: dict, lugares: Optional[dict]) -> Optional[str]:
	"""None quando ``lugares`` dá um grupo possível: só peças da proposta, uma peça por célula e todas ligadas lado a
	lado; senão a frase para o ecrã."""
	if not lugares:
		return None
	mine = {q["peca"] for q in prop["pecas"]}
	if any(pid not in mine for pid in lugares):
		return "Há peças que não são deste grupo."
	p2 = com_lugares(prop, lugares)
	cells = [(int(q["linha"]), int(q["coluna"])) for q in p2["pecas"]]
	if len(set(cells)) != len(cells):
		return "Duas peças no mesmo sítio."
	if len(partes(p2, [q["peca"] for q in p2["pecas"]])) != 1:
		return "Há peças que ficam soltas do resto do grupo."
	return None


def mover(prop: dict, lugares: Optional[dict], peca: str, linha: int, coluna: int) -> tuple:
	"""``(lugares, mudadas)``: ``peca`` passa para a célula ``(linha, coluna)`` do referencial ATUAL do grupo (o de
	:func:`com_lugares` com ``lugares``; pode ficar fora da caixa: as células normalizam-se). Uma peça que lá estava
	troca de célula com ela. ``lugares`` devolvido tem TODAS as peças (posição já normalizada) e ``mudadas`` as peças
	que mudaram de célula (a rotação delas escolhe-se depois, :func:`src.encaixe.soltas.melhor_rotacao`)."""
	p2 = com_lugares(prop, lugares)
	pos = {q["peca"]: (int(q["linha"]), int(q["coluna"]), int(q["rot"])) for q in p2["pecas"]}
	if peca not in pos:
		raise KeyError(peca)
	old = pos[peca]
	dest = (int(linha), int(coluna))
	if dest == old[:2]:
		return pos, []
	outra = next((pid for pid, v in pos.items() if v[:2] == dest), None)
	pos[peca] = (dest[0], dest[1], old[2])
	mudadas = [peca]
	if outra is not None:
		pos[outra] = (old[0], old[1], pos[outra][2])
		mudadas.append(outra)
	r0 = min(v[0] for v in pos.values())
	c0 = min(v[1] for v in pos.values())
	return {k: (v[0] - r0, v[1] - c0, v[2]) for k, v in pos.items()}, mudadas


def secao_hipotetica(prop: dict, pecas=None):
	"""A :class:`src.projeto.state.Section` que «Tenho assim» registaria (não registada: só para desenhar o grupo)."""
	from src.projeto.state import Section
	cl, rl = layout(prop, pecas)
	return Section(id=prop["id"], scan_id=None, kind="seccao", cells_local=cl, rot_local=rl, proposta=prop["id"],
				   fonte="tiago")


def contagem(project, propostas: Optional[dict]) -> dict:
	"""Peças em grupos montados pelo Tiago (diagnóstico do céu, ronda 2026-12-01): ``por_confirmar`` = peças disponíveis
	das propostas ainda por responder (``propostas_por_confirmar`` = quantas propostas); ``confirmadas`` = peças dos
	grupos que ele confirmou (``fonte == 'tiago'``), separadas em ``em_grupo_solto`` (``em_seccao``) e ``colocadas``
	(pela âncora do grupo ou à mão); ``recusadas`` = peças das propostas com «Não tenho / desmanchei»."""
	por_conf, n_prop, rec = 0, 0, 0
	for p in por_id(propostas).values():
		e = estado(project, p)
		if e["estado"] == "por_responder":
			n_prop += 1
			por_conf += sum(1 for m in disponiveis(project, p).values() if m is None)
		elif e["estado"] == "recusada":
			rec += len(p["pecas"])
	solto = col = 0
	for s in project.sections.values():
		if s.fonte != "tiago":
			continue
		for pid in s.cells_local:
			q = project.pieces.get(pid)
			if q is None:
				continue
			solto += q.estado == "em_seccao"
			col += q.estado == "colocada"
	return {"por_confirmar": por_conf, "propostas_por_confirmar": n_prop,
			"confirmadas": {"em_grupo_solto": solto, "colocadas": col, "total": solto + col}, "recusadas": rec}
