"""Ecrã «Peças» da GUI nova (ESPEC §4.7, §8.7 P9/P13; F3, 2026-11-29): as peças digitalizadas por saco, com o estado de
cada uma num de cinco filtros. Puro: recebe a lista dos sacos (``Gui.lots_json``), os itens da fila do Montar
(:func:`src.interface.montar.fila`) e os grupos soltos visíveis (:func:`src.projeto.mesa.is_loose`); não lê ficheiros.

Filtros (um por peça, por esta ordem de prioridade):

* ``tabuleiro`` «Já no tabuleiro»: estado ``colocada`` (também as peças de um grupo fixado).
* ``descartada``: estado ``descartada``; só aparece em «Todas», com marca própria (P13).
* ``grupo`` «Em grupos soltos»: estado ``em_seccao`` num grupo solto visível.
* ``buscar`` «Para ir buscar»: a peça tem um cartão na fila do Montar (também os «Colocar aqui» sem vizinha montada).
* ``espera`` «À espera»: o resto (soltas sem sugestão, pares, guardadas à parte = ``posicao_conhecida`` fora da fila,
  P13; e os segundos scans de outra peça, marcados ``repetida``).

Além destes, um filtro transversal ``reportada`` «Reportadas» (2026-12-01, ajustes da GUI, ponto 4): as peças com um report
aberto, qualquer que seja o filtro delas (menos as postas de lado, que só aparecem em «Todas»); marca ``reportada`` em cada
peça.

Blocos: um por saco, do mais recente (nº maior) para o mais antigo; as peças sem saco (legado e verdade de terreno) num
bloco por folha, «Peças antigas · folha N», depois dos sacos. Os textos não mostram P####, mm nem (l, c) (ESPEC §6):
o id vai só nos dados, para o painel da peça.
"""

from __future__ import annotations

from typing import Iterable, Optional

__all__ = ["FILTROS", "FILTRO_TXT", "ESTADO_TXT", "filtro_de", "vista"]

FILTROS = ("buscar", "grupo", "tabuleiro", "espera", "descartada")
FILTRO_TXT = {"todas": "Todas", "buscar": "Para ir buscar", "grupo": "Em grupos soltos", "tabuleiro": "Já no tabuleiro",
			  "espera": "À espera", "descartada": "Postas de lado", "reportada": "Reportadas"}
ESTADO_TXT = {"buscar": "para ir buscar", "grupo": "num grupo solto", "tabuleiro": "no tabuleiro",
			  "espera": "à espera: ainda sem lugar", "descartada": "posta de lado (não é peça ou está repetida)"}
LEGADO_TIPO_TXT = {"montado": "já montadas antes", "blocos": "em blocos", "gt": "de teste"}


def _grupo_n(gid: Optional[str]) -> Optional[int]:
	"""O número do grupo para o rótulo «grupo N» (o mesmo grupo tem o mesmo número em todos os sacos)."""
	if not gid:
		return None
	digits = "".join(ch for ch in str(gid) if ch.isdigit())
	return int(digits) if digits else None


def filtro_de(p: dict, na_fila: set, soltos: set) -> str:
	"""O filtro de uma peça de ``lots_json`` (``{id, estado, seccao_id, ...}``); ver o docstring do módulo."""
	est = p.get("estado")
	if est == "colocada":
		return "tabuleiro"
	if est == "descartada":
		return "descartada"
	if est == "em_seccao" and p.get("seccao_id") in soltos:
		return "grupo"
	if p.get("id") in na_fila:
		return "buscar"
	return "espera"


def _tile(p: dict, f: str, reportadas: frozenset = frozenset()) -> dict:
	est = p.get("estado")
	txt = ESTADO_TXT[f]
	if f == "espera" and est == "posicao_conhecida":
		txt = "no lugar, por confirmar: à espera de uma vizinha"
	elif f == "espera" and est == "emparelhada":
		txt = "à espera: tem uma gémea provável entre as soltas"
	elif f == "espera" and est == "em_seccao":
		txt = "num grupo já tratado"
	if p.get("same_as"):
		txt = "segundo scan de outra peça"
	g = p.get("seccao_id") if f == "grupo" else None
	return {"id": p["id"], "n": p.get("n_no_lote"), "estado": est, "filtro": f, "estado_txt": txt,
			"grupo": g, "grupo_n": _grupo_n(g), "por_confirmar": est == "posicao_conhecida",
			"repetida": bool(p.get("same_as")), "celula": p.get("celula"), "scan_id": p.get("scan_id"),
			"reportada": p["id"] in reportadas}


def vista(lots: list, fila_itens: Iterable[dict], soltos: Iterable[str], reportadas: Iterable[str] = ()) -> dict:
	"""``GET /api/pecas``: ``{contagens: {todas, buscar, grupo, tabuleiro, espera, descartada, reportada}, blocos: [{id, lote,
	legado, titulo, subtitulo, n, n_buscar, folhas: [{scan_id, n, url}], pecas: [tile]}]}``.

	``lots``: a lista de ``Gui.lots_json`` (por saco, com ``folhas`` e ``pecas``); ``fila_itens``: os itens de
	:func:`src.interface.montar.fila` (só se usa ``piece``); ``soltos``: ids dos grupos soltos visíveis. ``tile`` = ``{id, n,
	estado, filtro, estado_txt, grupo, grupo_n, por_confirmar, repetida, celula, scan_id, reportada}``; ``reportadas``: ids das
	peças com um report aberto (contadas em ``reportada`` fora das postas de lado)."""
	na_fila = {it.get("piece") for it in fila_itens if it.get("piece")}
	soltos = set(soltos)
	reportadas = frozenset(reportadas)
	cont = {k: 0 for k in ("todas",) + FILTROS + ("reportada",)}
	sacos, legado = [], []
	for L in lots:
		pecas = [_tile(p, filtro_de(p, na_fila, soltos), reportadas) for p in L.get("pecas") or []]
		for t in pecas:
			cont["todas"] += 1
			cont[t["filtro"]] += 1
			if t["reportada"] and t["filtro"] != "descartada":
				cont["reportada"] += 1
		if L.get("lote") is not None:
			n_b = sum(1 for t in pecas if t["filtro"] == "buscar")
			n = len(pecas)
			sacos.append({"id": f"saco-{L['lote']}", "lote": L["lote"], "legado": False, "titulo": f"Saco {L['lote']}",
						  "subtitulo": f"{n} peça{'s' if n != 1 else ''}" + (f" · {n_b} para ir buscar" if n_b else ""),
						  "n": n, "n_buscar": n_b,
						  "folhas": [{"scan_id": f["scan_id"], "n": f.get("n"), "kind": f.get("kind"), "url": f.get("url")} for f in L.get("folhas") or []],
						  "pecas": pecas})
			continue
		# sem saco: um bloco por folha, pela ordem dos scans
		by = {}
		for t in pecas:
			by.setdefault(t["scan_id"], []).append(t)
		for f in L.get("folhas") or []:
			ts = by.get(f["scan_id"], [])
			if ts:
				legado.append((f, ts))
	sacos.sort(key=lambda b: -int(b["lote"]))
	blocos = list(sacos)
	for k, (f, ts) in enumerate(sorted(legado, key=lambda x: str(x[0]["scan_id"])), 1):
		n, n_b = len(ts), sum(1 for t in ts if t["filtro"] == "buscar")
		tipo = LEGADO_TIPO_TXT.get(f.get("kind"))
		blocos.append({"id": f"folha-{f['scan_id']}", "lote": None, "legado": True, "titulo": f"Peças antigas · folha {k}",
					   "subtitulo": f"{n} peça{'s' if n != 1 else ''}" + (f" {tipo}" if tipo else "")
					   + (f" · {n_b} para ir buscar" if n_b else ""),
					   "n": n, "n_buscar": n_b, "folhas": [{"scan_id": f["scan_id"], "n": f.get("n"), "url": f.get("url")}],
					   "pecas": ts})
	return {"contagens": cont, "blocos": blocos, "filtros": [{"id": k, "rotulo": FILTRO_TXT[k]}
															  for k in ("todas", "buscar", "grupo", "tabuleiro", "espera", "reportada")]}
