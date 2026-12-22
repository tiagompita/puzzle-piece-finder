"""Ronda 2026-12-02 «o céu parou», ponto 4: gémeas propostas com a cor claramente errada (zona sem ``dE_p90``).

Só leitura numa cópia (critério fixado antes em privado/prompts/2026-12-02-ceu-parou.md: T = 30).

1. As 5 ``twin_rejected`` de 2026-12-02 02:12–02:13: o estado do log logo antes da 1.ª (modelo refeito em memória) e a
   mesma chamada de ``find_twin`` que :func:`src.encaixe.query._step_twins` faz (pool = soltas usáveis sem a rejeição dessa célula);
   decisão, decisão da forma, margem, 1.ª candidata e o seu ΔE de imagem, razões; e o ΔE da cor média da peça contra a
   média da arte da célula (só para ler).
2. Pares gémeos verdadeiros já colocados (A e B colocadas, B em ``twin(A)``), nos dois sentidos, com a célula da candidata
   numa zona sem ``dE_p90``: o ΔE de B na sua célula pelo mesmo teste de imagem de ``find_twin`` (``twin._image_test``: pose
   de A, φ da forma). Critério: nenhum > T.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1202_gemeas_zona.py <cópia> <saída.json>
"""
import json
import sys

import numpy as np

from src.encaixe import query as Q
from src.encaixe import twin as TW
from src.imagem.locate import piece_mean_lab
from src.projeto.state import Project, _replay_model

T_HIDE = 30.0
REJ = (("P0148", "P1030", (36, 4)), ("P1163", "P1060", (39, 3)), ("P0153", "P1223", (38, 5)),
	   ("P0132", "P1143", (37, 62)), ("P1461", "P1161", (38, 62)))
FIRST_REJ_T = "2026-12-02T02:12:26"


def zone_has_p90(prof, cell):
	z = prof.zone_of(*cell)
	return z is not None and (prof.zones().get(z) or {}).get("dE_p90") is not None


def main(argv=None):
	argv = argv or sys.argv[1:]
	base = Project.open(argv[0])
	prof = base.profile
	evs = base.events()
	i0 = next(i for i, e in enumerate(evs) if e.get("action") == "twin_rejected" and e.get("t") == FIRST_REJ_T)
	pr0 = Project(base.path, dict(base.meta), base.profile, _replay_model(evs[:i0], base.profile))
	ctx = Q._Ctx(pr0, True)
	art = ctx.art
	rej = Q._rejected(pr0)
	loose = pr0.loose_pieces(None)
	out = {"T": T_HIDE, "rejeitadas": [], "pares": []}
	for qid, pid, cell in REJ:
		q = pr0.piece(qid)
		cands = [p for p in loose if Q._usable(pr0, p) and (p.id, cell) not in rej]
		res = ctx.find_twin(ctx.item(q), [ctx.item(p) for p in cands], profile=prof, modality=Q.MODALITY, art=art, topk=Q.TOPK,
							**Q._zone_kw(pr0, cell))
		c0 = (res.get("candidates") or [{}])[0]
		im = c0.get("image") or {}
		mean_de = None
		try:
			v = piece_mean_lab(pr0.crop_rgba(pid)) - np.array([art.l_shift, 0, 0])
			mean_de = round(float(np.linalg.norm(v - art.cell_lab_mean[cell[0] - 1, cell[1] - 1])), 1)
		except Exception:  # noqa: BLE001
			pass
		row = {"query": qid, "peca": pid, "celula": list(cell), "zona": prof.zone_of(*cell), "decisao": res.get("decision"),
			   "decisao_forma": res.get("decision_shape"), "margem": res.get("margin"), "c0": c0.get("id"),
			   "d1_mm": c0.get("d1_mm"), "dE_imagem": im.get("dE"), "dE_cor_media": mean_de,
			   "esconderia": bool(res.get("decision") == "ambigua" and not zone_has_p90(prof, cell) and im.get("dE") is not None
								  and im["dE"] > T_HIDE), "razoes": res.get("reasons")}
		out["rejeitadas"].append(row)
		print(qid, pid, cell, row["zona"], row["decisao"], "c0", row["c0"], "dE", None if row["dE_imagem"] is None else round(row["dE_imagem"], 1),
			  "cor media", mean_de, "esconderia", row["esconderia"])
	# pares verdadeiros no estado atual
	ctx2 = Q._Ctx(base, True)
	mmpp = prof.mm_per_px()
	placed = {p.celula: p for p in base.pieces.values() if p.estado == "colocada" and p.celula is not None}
	for cell_a, a in placed.items():
		tw = prof.twin(*cell_a)
		b = placed.get(tuple(tw)) if tw else None
		if b is None or zone_has_p90(prof, tw):
			continue
		ia, ib = ctx2.item(a), ctx2.item(b)
		if ia.shape is None or ib.shape is None or not ia.shape.ok or not ib.shape.ok:
			continue
		d, phi = TW.shape_distances(ia.shape, [ib.shape])
		try:
			im = TW._image_test(ib, ia.theta_deg, float(phi[0]), tuple(tw), prof, art)
		except Exception as e:  # noqa: BLE001
			out["pares"].append({"a": a.id, "b": b.id, "erro": str(e)})
			continue
		out["pares"].append({"a": a.id, "b": b.id, "celula_b": list(tw), "zona_b": prof.zone_of(*tw), "d_mm": round(float(d[0]), 3),
							 "theta_a": ia.theta_deg, "dE": (None if not np.isfinite(im["dE"]) else round(float(im["dE"]), 2))})
	vals = [p["dE"] for p in out["pares"] if p.get("dE") is not None]
	by_z = {}
	for p in out["pares"]:
		if p.get("dE") is not None:
			by_z.setdefault(p["zona_b"], []).append(p["dE"])
	out["resumo_pares"] = {"n": len(vals), "max": max(vals) if vals else None, "p99": float(np.percentile(vals, 99)) if vals else None,
						   "p90": float(np.percentile(vals, 90)) if vals else None, "acima_T": sum(1 for v in vals if v > T_HIDE),
						   "por_zona": {z: {"n": len(v), "p90": round(float(np.percentile(v, 90)), 1), "max": max(v)} for z, v in by_z.items()},
						   "sem_dE": sum(1 for p in out["pares"] if p.get("dE") is None)}
	out["criterio_passa"] = out["resumo_pares"]["acima_T"] == 0
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	print("pares", out["resumo_pares"], "criterio", out["criterio_passa"])


if __name__ == "__main__":
	main()
