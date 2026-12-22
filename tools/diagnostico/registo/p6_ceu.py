"""Ponto 6 da ronda 2026-12-03: o céu que ainda não é sugerido (estado no fim do log).

Só leitura numa CÓPIA (``fit.rank_all`` escreve caches). Arte de céu como na ronda 2026-12-02 (``d1202_parou``: L* médio
da arte da célula >= 60 e desvio de L* <= 6). Conta:

* lugares vazios de céu nas filas 1–14 (zona «ceu») e nas filas 15–17 com arte de céu (zona montanha, sem ``dE_p90``);
* peças por pôr: soltas (pool do ranking), membros de grupos do Tiago por fixar, membros de grupos do legado por fixar
  (fora do pool), com a célula vazia de arte mais parecida (cor média) e se essa célula tem arte de céu;
* por buraco de céu (m >= 1): a regra que o ranking lhe dá, e o primeiro motivo de não haver cartão (``sem_finita``,
  ``d1>t_abs``, ``margem`` (nenhuma regra ligada; para o ``fim_zona`` a faixa), ``cadeia``, ``zona`` (fora das zonas
  com ``dE_p90`` / do ``fim_de_zona``), ``afetacao``, ``pausa``, ``cartao``); lugares vazios sem vizinha (m = 0).

uso: python tools/diagnostico/registo/p6_ceu.py <cópia> <saída.json>
"""
import collections
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.encaixe import fit as F  # noqa: E402
from src.imagem.locate import piece_mean_lab  # noqa: E402
from src.projeto.state import Project  # noqa: E402

SKY_L, SKY_STD = 60.0, 6.0


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, saida = argv[0], argv[1]
	pr = Project.open(copia)
	prof = pr.profile
	calib = F.calibration(pr)
	evs = pr.events()
	res = F.rank_all(pr, calib=calib, top=3)
	paused = {r: F.rule_counter(pr, r)["em_pausa"] for r in F.SUGGESTION_RULES}
	counters = {r: {k: F.rule_counter(pr, r)[k] for k in ("acertos", "falhas")} | {"janela": F.rule_counter(pr, r)["janela"]["falhas"]}
				for r in F.SUGGESTION_RULES}
	art = F._cell_art(pr)
	cw, ch = art.cell_px

	def sky_art(l, c):
		if not art.has_art(l, c):
			return False
		y0, y1 = int(round((l - 1) * ch)), int(round(l * ch))
		x0, x1 = int(round((c - 1) * cw)), int(round(c * cw))
		return bool(art.cell_lab_mean[l - 1, c - 1, 0] >= SKY_L and float(art.lab[y0:y1, x0:x1, 0].std()) <= SKY_STD)
	empty = [lc for lc, b in pr.board.iter_cells() if b["estado"] != "colocada"]
	ceu_top = [lc for lc in empty if lc[0] <= 14]
	picos = [lc for lc in empty if 15 <= lc[0] <= 17 and sky_art(*lc)]
	holes = {tuple(h["cell"]): h for h in res.get("holes", []) if "error" not in h}

	def motive(h):
		if h.get("d1") is None:
			return "sem_finita"
		if calib.t_abs is not None and h["d1"] > calib.t_abs:
			return "d1>t_abs"
		rg = h.get("sugestao")
		if rg is None:
			if h.get("cadeia_sem_fecho"):
				return "cadeia"
			if not F.uma_zone_ok(prof, h["cell"]) or not F.fim_zone_ok(prof, h["cell"], calib):
				return "zona"
			return "margem"
		c0 = h["candidates"][0]["id"]
		if h.get("assigned") not in (None, c0):
			return "afetacao"
		if paused.get(rg):
			return f"pausa {rg}"
		return f"cartao {rg}"
	rows = []
	for lc in ceu_top + picos:
		h = holes.get(lc)
		if h is None:
			rows.append({"cell": list(lc), "regiao": "1–14" if lc[0] <= 14 else "15–17", "m": 0, "motivo": "sem_vizinha"})
			continue
		c0 = h["candidates"][0]["id"] if h.get("candidates") else None
		rows.append({"cell": list(lc), "regiao": "1–14" if lc[0] <= 14 else "15–17", "m": h["m"], "d1": h.get("d1"),
					 "margem": h.get("margin"), "sugestao": h.get("sugestao"), "fim_prec": h.get("fim_prec"),
					 "faixa_fim": F.fim_band(h["m"], h.get("d1"), h.get("d2"), calib), "c0": c0, "atribuida": h.get("assigned"),
					 "ausente": h.get("ausente_provavel"), "motivo": motive(h)})
	# pieces still to place
	pool = F.pool_ids(pr)
	tiago_groups, legacy_groups = {}, {}
	for gid, s in pr.sections.items():
		if s.anchor.get("anchored"):
			continue
		mem = [p for p in s.cells_local if pr.piece(p).estado == "em_seccao" and not pr.piece(p).same_as]
		if not mem:
			continue
		(tiago_groups if s.fonte == "tiago" else legacy_groups)[gid] = mem
	legacy_members = sorted({p for v in legacy_groups.values() for p in v})
	E = np.array([art.cell_lab_mean[l - 1, c - 1] if art.has_art(l, c) else [np.nan] * 3 for l, c in empty], float)

	def nearest(pid):
		try:
			rgba = pr.crop_rgba(pid)
		except Exception:  # noqa: BLE001
			return None
		if rgba is None:
			return None
		v = piece_mean_lab(rgba) - np.array([art.l_shift, 0, 0])
		d = np.linalg.norm(E - v, axis=1)
		i = int(np.nanargmin(d))
		return empty[i]
	pieces = {}
	for kind, ids in (("solta", [p for p in pool if pr.piece(p).estado != "em_seccao"]),
					  ("grupo_tiago", [p for p in pool if pr.piece(p).estado == "em_seccao"]),
					  ("grupo_legado", legacy_members)):
		cnt = collections.Counter()
		for pid in ids:
			lc = nearest(pid)
			if lc is None:
				cnt["sem_recorte"] += 1
				continue
			cnt["ceu 1–14" if lc[0] <= 14 else ("ceu 15–17" if (15 <= lc[0] <= 17 and sky_art(*lc)) else "outra")] += 1
		pieces[kind] = {"n": len(ids), "arte_mais_parecida": dict(cnt)}
	mot = collections.Counter((r["regiao"], r["motivo"]) for r in rows)
	out = {"n_vazias": len(empty), "vazias_ceu_1_14": len(ceu_top), "vazias_ceu_15_17": len(picos),
		   "buracos_ceu": sum(1 for r in rows if r["m"] >= 1), "motivos": {f"{a} | {b}": n for (a, b), n in sorted(mot.items())},
		   "pausas": {r: p for r, p in paused.items() if p}, "contadores": counters, "pecas": pieces,
		   "grupos_tiago_por_fixar": {g: len(v) for g, v in tiago_groups.items()},
		   "grupos_legado_por_fixar": {g: len(v) for g, v in legacy_groups.items()},
		   "n_pool": res.get("n_pool"), "linhas": rows}
	K.write_json(saida, out)
	for k, v in out.items():
		if k != "linhas":
			print(k, v)


if __name__ == "__main__":
	main()
