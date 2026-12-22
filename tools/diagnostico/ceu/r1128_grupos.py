"""Ronda 2026-11-28 (a): porque é que nenhum grupo solto tem lugar provável (só leitura, numa cópia).

Repete o caminho de :func:`src.encaixe.grupos.likely_place` e de :func:`src.encaixe.grupos.auto_positions` passo a passo e diz,
por grupo, o primeiro motivo que o elimina. Não muda regras.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/r1128_grupos.py <cópia do projeto> <saída.json>
"""
import json
import math
import sys

from src.encaixe import grupos
from src.projeto import mesa
from src.encaixe.grupos import _cand_pos, _cheb, margin_min, place_calibrated, rotation_check, valid, MARGIN_ROUND
from src.leitura.legacy import DISTINCT_CELLS
from src.projeto.state import Project


def motivo(pr, gid, shown, placements):
	s = pr.sections[gid]
	n = len(s.cells_local)
	base = {"gid": gid, "pecas": n, "kind": s.kind, "candidatos": []}
	if not s.candidates:
		return dict(base, motivo="sem_candidatos", texto="o legado não guardou nenhum candidato de lugar")
	left, inval = [], []
	for i, cd in enumerate(s.candidates):
		row = {"i": i + 1, "cell0": cd.get("cell0"), "rot": cd.get("rot"), "score": cd.get("score"), "margin": cd.get("margin")}
		base["candidatos"].append(row)
		if not cd.get("cell0"):
			row["fora"] = "sem cell0"
			continue
		p = _cand_pos(cd)
		v = valid(pr, gid, p, shown)
		if v is not None:
			row["invalido"] = v.get("motivo") or v.get("error")
			inval.append(row["invalido"])
			continue
		chk = rotation_check(pr, gid, p, placements, shown=shown, checked=True)
		row["vizinhas"] = chk["vizinhas"]
		row["impossiveis"] = bool(chk["impossiveis"])
		if chk["impossiveis"] and not left:
			return dict(base, motivo="impossivel_antes", texto=f"candidato {i + 1}: uma peça é impossível em todas as rotações")
		if chk["vizinhas"] == "discordam":
			continue
		left.append((i, cd, p, chk))
	if not left:
		if inval:
			return dict(base, motivo="todos_invalidos", texto="todos os candidatos estão ocupados/fora: " + ", ".join(sorted(set(map(str, inval)))))
		return dict(base, motivo="vizinhas_discordam", texto="as vizinhas montadas contradizem todos os candidatos")
	i0, best, p0, chk0 = left[0]
	s0 = float(best.get("score") or 0.0)
	kept = {i for i, _, _, _ in left}
	alts = [cd for _, cd, p, _ in left[1:] if _cheb(s, p0, p) >= DISTINCT_CELLS]
	u = (min(float(cd.get("score") or 0.0) for cd in alts) / s0 if s0 > 0 else float("inf")) if alts else None
	m = None
	if i0 == 0 and best.get("margin") is not None:
		mm = float(best["margin"])
		culprit = s0 > 0 and any(j not in kept and _cheb(s, p0, _cand_pos(cd)) >= DISTINCT_CELLS
								 and abs(float(cd.get("score") or 0.0) / s0 - mm) <= MARGIN_ROUND
								 for j, cd in enumerate(s.candidates) if cd.get("cell0"))
		m = u if culprit else mm
	elif i0 > 0:
		m = u
	base.update(lugar=[p0["l0"], p0["c0"]], candidato=i0 + 1, margem=m, vizinhas=chk0["vizinhas"])
	mmin = margin_min(pr.profile)
	if m is None:
		return dict(base, motivo="sem_margem", texto="sem alternativa distinta para medir a margem")
	if not m >= mmin:
		return dict(base, motivo="margem_baixa", texto=f"margem da imagem {m:.2f} < {mmin}")
	fp = [list(c) for c in mesa.footprint(s, p0)]
	if not place_calibrated(pr.profile, fp):
		zs = sorted({pr.profile.zone_of(*c) for c in fp})
		return dict(base, motivo="zona_nao_calibrada", texto=f"lugar em zona sem imagem calibrada ({', '.join(map(str, zs))})")
	return dict(base, motivo="tem_lugar", texto=f"lugar ({p0['l0']},{p0['c0']}) margem {m:.2f}")


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	shown = mesa.effective_positions(pr)
	from src.desenho import render
	raw = render.load_placements(pr).get("placements") or {}
	placements = {pid: e for pid, e in raw.items() if pid in pr.pieces and e.get("key") == render._entry_key(pr, pid)}
	rows = []
	for gid in sorted(pr.sections):
		if not mesa.is_loose(pr, gid):
			continue
		r = motivo(pr, gid, {k: v for k, v in shown.items() if k != gid}, placements)
		r["mostrado"] = gid in shown
		rows.append(r)
	cnt = {}
	for r in rows:
		cnt[r["motivo"]] = cnt.get(r["motivo"], 0) + 1
	out = {"n": len(rows), "por_motivo": cnt, "margin_min": margin_min(pr.profile), "grupos": rows}
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=lambda x: None if isinstance(x, float) and not math.isfinite(x) else str(x))
	print(json.dumps(cnt, ensure_ascii=False))
	for r in rows:
		print(f"{r['gid']} ({r['pecas']} p){' [mostrado]' if r['mostrado'] else ''}: {r['motivo']} — {r['texto']}")


if __name__ == "__main__":
	main()
