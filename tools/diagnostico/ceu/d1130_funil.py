"""Ronda 2026-11-30 (diagnóstico do céu), passos 1-4: funil por lugar e por peça, simulação do avanço, verificações.

Só leitura, numa cópia de ``projects/<id>`` (``tools/diagnostico/gui/guarda.py``). Nenhuma regra muda: o ranking é o de
:func:`src.encaixe.fit.rank_hole` / :func:`src.encaixe.fit.joint_costs` com a calibração do perfil, a orientação do tabuleiro, as
rejeições e a afetação gananciosa de :func:`src.encaixe.fit.assign` (reimplementada sobre as matrizes, mesmo desempate).

Critérios fixados ANTES de medir (não ajustados depois):

* funil por lugar vazio do céu, primeiro motivo que bloqueia, por esta ordem: mostrado (cartão no Montar) ->
  ``sem_vizinha`` -> ``uma_vizinha`` -> ``margem_baixa`` (m >= 2, margem < margin_min) -> ``custo_alto`` (d1 > t_abs)
  -> ``afetacao`` (a 1.ª foi dada a outro lugar) -> ``pausa`` (contador «alta» em pausa) -> ``grupo`` (o lugar está
  sob um grupo solto mostrado) -> ``outro``;
* variantes da simulação (todas exigem d1 <= t_abs e, salvo V3, a 1.ª = a peça da afetação):
  V0 hoje (m >= 2, margem >= margin_min); V1 + 1 vizinha com margem >= margin_min; V2 margem >= 1,3 com qualquer m;
  V3 top-3 (a peça da afetação está no top-3 do lugar, qualquer margem);
* simulação: todas as sugestões mostradas numa ronda são aceites como certas [NT], a peça entra como vizinha na pose
  do ranking, repete-se até nenhuma ser mostrada (máx. 200 rondas).

uso (raiz do repo, PYTHONPATH=.):
  python tools/diagnostico/ceu/d1130_funil.py <cópia> <zona.json> <pasta de saída>
"""
import collections
import json
import math
import os
import sys
import time

import numpy as np

from src.encaixe import fit, grupos, propostas
from src.projeto import mesa
from src.encaixe.fit import DIR_IDX, DIRS, OPP, STEP, HoleQuery, HoleSide, f_adjacent
from src.projeto.state import Project

VARIANTES = {
	"V0": {"txt": "hoje: 2+ vizinhas, margem >= 1,5", "m_min": 2, "margem": None, "top3": False},
	"V1": {"txt": "também 1 vizinha com margem >= 1,5", "m_min": 1, "margem": None, "top3": False},
	"V2": {"txt": "qualquer nº de vizinhas, margem >= 1,3", "m_min": 1, "margem": 1.3, "top3": False},
	"V3": {"txt": "top-3 por lugar (a peça da afetação no top-3)", "m_min": 1, "margem": None, "top3": True},
}
# Variantes «c»: a mesma regra, mas a afetação conjunta só entre os buracos que a regra pode mostrar (achado do passo 4:
# hoje um buraco de 1 vizinha «sem», que nunca é mostrado, tira a 1.ª a um buraco «alta»). Acrescentadas depois de o
# achado aparecer na primeira corrida; as regras V0-V3 e a ordem do funil não mudaram.
for _k in ("V0", "V1", "V2"):
	VARIANTES[_k + "c"] = dict(VARIANTES[_k], txt=VARIANTES[_k]["txt"] + "; afetação só entre os lugares mostráveis", elegiveis=True)
MAX_RONDAS = 200


def _f(x, nd=3):
	if x is None or (isinstance(x, float) and not math.isfinite(x)):
		return None
	return round(float(x), nd)


class Mundo:
	"""Tabuleiro real + colocações virtuais (simulação), buracos e custos por buraco contra o pool inteiro."""

	def __init__(self, pr, cache, calib, sigma, items, rej):
		self.pr, self.cache, self.calib, self.sigma = pr, cache, calib, sigma
		self.prof = pr.profile
		self.pa = fit.pool_arrays(items)
		self.ids = list(self.pa.ids)
		self.idx = {p: i for i, p in enumerate(self.ids)}
		self.rej = rej
		self.virtual = {}            # cell -> (pid, rot)
		self.used = set()            # índices do pool já colocados virtualmente
		self.dcache = {}
		self.real = {tuple(h.cell): h for h in fit.hole_queries(pr, cache=cache, dcache=self.dcache)}
		self.holes = dict(self.real)
		self.J = {}

	def occupied(self, lc):
		return lc in self.virtual or self.pr.board.occupied(lc)

	def _virtual_side(self, lc, d):
		"""O lado da peça virtual em ``lc + STEP[d]`` que olha para ``lc`` (vizinha na direção ``d``)."""
		nb = (lc[0] + STEP[d][0], lc[1] + STEP[d][1])
		pid, r = self.virtual[nb]
		j = (self.sigma * DIR_IDX[OPP[d]] + r) % 4
		sds = self.cache.eroded(pid)
		fa = f_adjacent([s.kind for s in sds])
		return HoleSide(piece_id=pid, direction=d, side=sds[j], f_adj=bool(fa[j]), strip=self.cache.strip(pid)[j],
						scan_id=self.pr.piece(pid).scan_id)

	def rebuild(self, lc):
		"""Volta a calcular o buraco ``lc`` (vizinhas reais + virtuais)."""
		self.holes.pop(lc, None)
		self.J.pop(lc, None)
		if self.occupied(lc) or not self.prof.in_grid(*lc):
			return
		b = self.pr.board[lc]
		if b["estado"] == "ocupada_legado" and b.get("fonte") != "foto":
			return
		base = self.real.get(lc)
		sides = list(base.sides) if base is not None else []
		have = {s.direction for s in sides}
		for d in DIRS:
			nb = (lc[0] + STEP[d][0], lc[1] + STEP[d][1])
			if d not in have and nb in self.virtual:
				sides.append(self._virtual_side(lc, d))
		if sides:
			self.holes[lc] = HoleQuery(cell=lc, sides=sides, zone=fit.zone_of(lc, self.prof),
									   f_required=tuple(sorted(self.prof.flat_directions(*lc))))

	def costs(self, lc):
		if lc not in self.J:
			J, rot, _per, _xs = fit.joint_costs(self.holes[lc], self.pa, self.calib, self.sigma)
			ex = self.rej.get(lc, ())
			if ex:
				J = np.where(np.isin(np.array(self.ids), list(ex)), np.inf, J)
			self.J[lc] = (J, rot)
		J, rot = self.J[lc]
		if self.used:
			J = J.copy()
			J[list(self.used)] = np.inf
		return J, rot

	def place(self, lc, pid, rot):
		self.virtual[lc] = (pid, int(rot))
		self.used.add(self.idx[pid])
		self.holes.pop(lc, None)
		self.J.pop(lc, None)
		for d in DIRS:
			nb = (lc[0] + STEP[d][0], lc[1] + STEP[d][1])
			if self.prof.in_grid(*nb) and not self.occupied(nb):
				self.rebuild(nb)

	def snapshot(self, elegivel=None):
		"""Ranking de todos os buracos (custos já mascarados) + afetação gananciosa (o desempate de fit.assign).
		``elegivel(r)``: só os buracos onde é verdade entram na afetação (variantes «c»)."""
		res = {}
		pairs = []
		for lc, h in self.holes.items():
			J, rot = self.costs(lc)
			fin = np.isfinite(J)
			order = np.flatnonzero(fin)[np.argsort(J[fin], kind="stable")]
			d1 = float(J[order[0]]) if len(order) else None
			d2 = float(J[order[1]]) if len(order) > 1 else None
			mg = d2 / max(d1, fit.MIN_D1) if (d1 is not None and d2 is not None) else None
			res[lc] = {"cell": lc, "m": h.m, "d1": d1, "d2": d2, "margin": mg, "order": order[:10], "rot": rot,
					   "conf": fit.confidence(h.m, d1, d2, self.calib)}
			if elegivel is not None and not elegivel(res[lc]):
				continue
			for i in order:
				pairs.append((round(float(J[i]), 6), -h.m, lc, int(i)))
		pairs.sort()
		hole_of, piece_of = {}, set()
		for _J, _m, lc, i in pairs:
			if lc in hole_of or i in piece_of:
				continue
			hole_of[lc] = i
			piece_of.add(i)
		for lc, r in res.items():
			r["assigned"] = hole_of.get(lc)
		return res


def shown_by(r, var, calib):
	"""A peça (índice do pool) que a variante mostra neste buraco, ou None."""
	v = VARIANTES[var]
	if r["d1"] is None or r["d1"] > calib.t_abs or r["m"] < v["m_min"]:
		return None
	a = r["assigned"]
	if a is None:
		return None
	if v["top3"]:
		return a if a in list(r["order"][:3]) else None
	thr = v["margem"] if v["margem"] is not None else calib.margin_min
	if r["margin"] is None or r["margin"] < thr or int(r["order"][0]) != a:
		return None
	return a


def motivo_lugar(lc, r, shown, paused, grupo_cells, calib):
	"""Primeiro motivo que bloqueia um lugar vazio (ordem fixada no topo do ficheiro)."""
	if lc in shown:
		return "mostrado"
	if r is None:
		return "sem_vizinha"
	if r["m"] == 1:
		return "uma_vizinha"
	if r["d1"] is None:
		return "sem_candidata"
	if r["margin"] is None or r["margin"] < calib.margin_min:
		return "margem_baixa"
	if r["d1"] > calib.t_abs:
		return "custo_alto"
	if r["assigned"] is None or r["assigned"] != int(r["order"][0]):
		return "afetacao"
	if paused:
		return "pausa"
	if lc in grupo_cells:
		return "grupo"
	return "outro"


def group_cells(pr):
	"""Células sob um grupo solto mostrado (posição própria no mesa.jsonl ou lugar provável derivado)."""
	shown = mesa.effective_positions(pr)
	try:
		from src.desenho import render
		raw = render.load_placements(pr).get("placements") or {}
		placements = {pid: e for pid, e in raw.items() if pid in pr.pieces and e.get("key") == render._entry_key(pr, pid)}
		auto = grupos.auto_positions(pr, shown, placements)
		auto = auto[0] if isinstance(auto, tuple) else auto
	except Exception:          # noqa: BLE001 - só informativo
		auto = {}
	cells = {}
	for gid, pos in list(shown.items()) + list((auto or {}).items()):
		if gid not in pr.sections or not pos:
			continue
		for c in mesa.footprint(pr.sections[gid], pos):
			cells[tuple(c)] = gid
	return cells, sorted(shown), sorted(auto or {})


def simular(pr, cache, calib, sigma, items, rej, var, sky):
	w = Mundo(pr, cache, calib, sigma, items, rej)
	rondas, aceites = [], []
	el = (lambda r: elegivel(r, var, calib)) if VARIANTES[var].get("elegiveis") else None
	for k in range(MAX_RONDAS):
		snap = w.snapshot(el)
		acc = []
		for lc, r in snap.items():
			i = shown_by(r, var, calib)
			if i is not None:
				acc.append((lc, i, int(r["rot"][i]), r["m"], r["margin"], int(list(r["order"]).index(i)) + 1))
		if not acc:
			break
		for lc, i, rot, _m, _mg, _rk in acc:
			w.place(lc, w.ids[i], rot)
		rondas.append({"ronda": k + 1, "aceites": len(acc), "ceu": sum(1 for a in acc if a[0] in sky),
					   "m1": sum(1 for a in acc if a[3] == 1)})
		aceites += [{"cell": list(a[0]), "ronda": k + 1, "piece": w.ids[a[1]], "m": a[3], "margem": _f(a[4]), "rank": a[5],
					 "ceu": a[0] in sky} for a in acc]
	snap = w.snapshot(el)
	return w, snap, rondas, aceites


def elegivel(r, var, calib):
	"""O buraco passa a regra da variante pela sua 1.ª (sem olhar para a afetação)."""
	v = VARIANTES[var]
	if r["d1"] is None or r["d1"] > calib.t_abs or r["m"] < v["m_min"]:
		return False
	if v["top3"]:
		return True
	thr = v["margem"] if v["margem"] is not None else calib.margin_min
	return r["margin"] is not None and r["margin"] >= thr


def main(argv=None):
	argv = argv or sys.argv[1:]
	path, zpath, outd = argv[0], argv[1], argv[2]
	os.makedirs(outd, exist_ok=True)
	t0 = time.time()
	pr = Project.open(path)
	prof = pr.profile
	calib = fit.calibration(pr)
	cache = fit._Cache(pr, calib)
	todo_tiras = len(cache.strips_todo())
	todo_lados = len(cache.sides_todo())
	sg = fit.board_sigma(pr, cache, {})
	sigma = sg["sigma"]
	loose = pr.loose_pieces()
	items = fit.pool_items(pr, cache=cache)
	rej = fit._rejected_for(pr)
	cnt = fit.alta_counter(pr)
	paused = bool(cnt["em_pausa"])
	Z = json.load(open(zpath, encoding="utf-8"))["pecas"] if os.path.exists(zpath) else {}
	if not Z:            # sem a zona pela imagem: só a cor (kNN, o mesmo de d1130_zona.py)
		sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
		from d1130_zona import knn_zones
		rows = [(p.id, p.mean_lab, prof.zone_of(*p.celula) if (p.estado == "colocada" and p.celula) else None)
				for p in pr.pieces.values()]
		Z = {pid: {"zona_img": None, "zona_cor": z} for pid, z in knn_zones(rows).items()}
	sky = {lc for lc, _ in pr.board.iter_cells() if prof.zone_of(*lc) == "ceu"}
	empty_sky = sorted(lc for lc in sky if not pr.board.occupied(lc))
	gcells, g_shown, g_auto = group_cells(pr)

	# ------------------------------------------------ passo 1: funil por lugar (estado de hoje)
	w = Mundo(pr, cache, calib, sigma, items, rej)
	snap = w.snapshot()
	shown_today = {}
	if not paused:
		for lc, r in snap.items():
			i = shown_by(r, "V0", calib)
			if i is not None:
				shown_today[lc] = w.ids[i]
	lugares = {}
	for lc in empty_sky:
		r = snap.get(lc)
		mot = motivo_lugar(lc, r, shown_today, paused, gcells, calib)
		tw = prof.twin(*lc)
		twc = pr.board[tw]["estado"] if tw else None
		viz_real = []
		for d in DIRS:
			nb = (lc[0] + STEP[d][0], lc[1] + STEP[d][1])
			if prof.in_grid(*nb) and pr.board[nb]["estado"] == "colocada":
				viz_real.append(d)
		row = {"cell": list(lc), "motivo": mot, "m": r["m"] if r else 0, "viz_colocadas": len(viz_real),
			   "d1": _f(r["d1"]) if r else None, "margem": _f(r["margin"]) if r else None, "conf": r["conf"] if r else None,
			   "top3": [w.ids[i] for i in r["order"][:3]] if r else [], "afetada": (w.ids[r["assigned"]] if r and r["assigned"] is not None else None),
			   "gemea": list(tw) if tw else None, "gemea_estado": twc, "grupo": gcells.get(lc)}
		if r is not None:
			row["regra_m1_margem15"] = bool(r["m"] == 1 and r["d1"] is not None and r["d1"] <= calib.t_abs and (r["margin"] or 0) >= calib.margin_min)
			row["regra_m1_margem15_coerente"] = bool(row["regra_m1_margem15"] and r["assigned"] == int(r["order"][0]))
			row["regra_top3"] = bool(r["d1"] is not None and r["d1"] <= calib.t_abs)
		lugares[lc] = row
	funil = collections.Counter(v["motivo"] for v in lugares.values())
	sub_m1 = collections.Counter(v["conf"] for v in lugares.values() if v["motivo"] == "uma_vizinha")
	sem_viz_sub = collections.Counter("tem colocada sem forma/pose" if v["viz_colocadas"] else "nenhuma colocada"
									  for v in lugares.values() if v["motivo"] == "sem_vizinha")
	gem = collections.Counter(v["gemea_estado"] for v in lugares.values())
	regra = {"m1_margem15_d1": sum(1 for v in lugares.values() if v.get("regra_m1_margem15")),
			 "m1_margem15_d1_coerente_afetacao": sum(1 for v in lugares.values() if v.get("regra_m1_margem15_coerente")),
			 "top3_d1_ok_qualquer_m": sum(1 for v in lugares.values() if v.get("regra_top3")),
			 "top3_m1": sum(1 for v in lugares.values() if v.get("regra_top3") and v["m"] == 1)}
	por_fila = collections.defaultdict(collections.Counter)
	for v in lugares.values():
		por_fila[v["cell"][0]][v["motivo"]] += 1

	# ------------------------------------------------ passo 2: funil por peça solta do céu
	pool_ids = set(w.ids)
	rank1 = collections.defaultdict(list)          # pid -> [(cell, conf, m, margem, afetada_a_outra)]
	intop3 = collections.defaultdict(list)
	rank1_sem_rej = {}
	for lc, r in snap.items():
		if len(r["order"]):
			pid = w.ids[int(r["order"][0])]
			rank1[pid].append({"cell": list(lc), "conf": r["conf"], "m": r["m"], "margem": _f(r["margin"]),
							   "afetada_outra": r["assigned"] is not None and r["assigned"] != int(r["order"][0]),
							   "ceu": lc in sky})
		for i in r["order"][:3]:
			intop3[w.ids[int(i)]].append(list(lc))
		if rej.get(lc):
			J, _rot = w.J[lc]
			J0, _r0, _p, _x = fit.joint_costs(w.holes[lc], w.pa, calib, sigma)
			o = np.flatnonzero(np.isfinite(J0))
			if len(o):
				b = w.ids[int(o[np.argmin(J0[o])])]
				if b in rej[lc]:
					rank1_sem_rej[b] = list(lc)
	def zona_de(pid):
		z = Z.get(pid) or {}
		return z.get("zona_img"), z.get("zona_cor")
	pecas = {}
	for p in loose:
		zi, zc = zona_de(p.id)
		if zi != "ceu" and zc != "ceu":
			continue
		fl = p.flags or {}
		susp = bool(fl.get("suspeita_recorte")) if isinstance(fl, dict) else ("suspeita_recorte" in fl)
		if p.id not in pool_ids:
			mot = "fora_do_ranking"
		elif p.estado == "emparelhada":
			mot = "par_sem_lugar"
		elif p.id in set(shown_today.values()):
			mot = "no_montar"
		elif p.id in rank1:
			rs = rank1[p.id]
			if paused and any(x["conf"] == "alta" and not x["afetada_outra"] for x in rs):
				mot = "primeira_pausa"
			elif any(x["afetada_outra"] and x["conf"] == "alta" for x in rs):      # 1.ª de um buraco «alta» que a afetação tirou
				mot = "primeira_afetacao"
			elif any(x["m"] == 1 for x in rs):
				mot = "primeira_uma_vizinha"
			else:
				mot = "primeira_confianca_baixa"
		elif p.id in rank1_sem_rej:
			mot = "rejeitada_antes"
		elif p.id in intop3:
			mot = "top3_nao_primeira"
		else:
			mot = "nenhum_top3"
		pecas[p.id] = {"motivo": mot, "lote": p.lote, "estado": p.estado, "suspeita": susp, "zona_img": zi, "zona_cor": zc,
					   "rank1": rank1.get(p.id, []), "top3_em": intop3.get(p.id, [])}
	funil_pecas = {k: collections.Counter(v["motivo"] for v in pecas.values() if (k == "todas" or v["zona_img"] == "ceu"))
				   for k in ("todas", "so_imagem_ceu")}

	# ------------------------------------------------ passo 3: simulação
	sims = {}
	for var in VARIANTES:
		ts = time.time()
		ws, sn, rondas, aceites = simular(pr, cache, calib, sigma, items, rej, var, sky)
		vmot = {}
		for lc in empty_sky:
			if lc in ws.virtual:
				vmot[lc] = "cheio_sim"
			else:
				vmot[lc] = motivo_lugar(lc, sn.get(lc), {}, False, {}, calib)
		sims[var] = {"txt": VARIANTES[var]["txt"], "rondas": rondas, "n_rondas": len(rondas),
					 "cheios_total": len(ws.virtual), "cheios_ceu": sum(1 for lc in ws.virtual if lc in sky),
					 "cheios_por_fila": dict(sorted(collections.Counter(lc[0] for lc in ws.virtual if lc in sky).items())),
					 "motivos_final": dict(collections.Counter(vmot.values())),
					 "mapa": {f"{lc[0]},{lc[1]}": m for lc, m in vmot.items()},
					 "colocacoes": {f"{lc[0]},{lc[1]}": v[0] for lc, v in ws.virtual.items()}, "aceites": aceites,
					 "segundos": round(time.time() - ts, 1)}
		print(var, sims[var]["cheios_ceu"], "no céu,", sims[var]["n_rondas"], "rondas", sims[var]["motivos_final"], flush=True)

	# ------------------------------------------------ passo 4: verificações do programa
	por_lote = collections.defaultdict(lambda: [0, 0])
	for p in loose:
		por_lote[p.lote][0] += 1
		por_lote[p.lote][1] += p.id in pool_ids
	rej_ceu = [(pid, c, o) for pid, c, o in pr.model.rejections if c is not None and tuple(c) in sky]
	rej_vivas = [(pid, c, o) for pid, c, o in rej_ceu if not pr.board.occupied(tuple(c)) and pr.piece(pid).estado in ("solta", "emparelhada")]
	verif = {"tiras_por_calcular": todo_tiras, "lados_por_calcular": todo_lados, "sigma": sigma, "n_sigma": sg.get("n"),
			 "contador_alta": {k: cnt[k] for k in ("acertos", "falhas", "total", "em_pausa")} | {"janela": cnt["janela"]},
			 "pool_por_lote": {str(k): {"soltas": v[0], "no_ranking": v[1]} for k, v in sorted(por_lote.items(), key=lambda x: (x[0] is None, x[0] or 0))},
			 "fora_do_ranking": sorted(p.id for p in loose if p.id not in pool_ids),
			 "rejeicoes_ceu": len(rej_ceu), "rejeicoes_ceu_vivas": len(rej_vivas),
			 "rejeicoes_ceu_por_origem": dict(collections.Counter(o for _p, _c, o in rej_ceu)),
			 "rejeitada_seria_primeira": rank1_sem_rej,
			 "grupos_mostrados": g_shown, "grupos_derivados": g_auto, "celulas_sob_grupo_ceu": sum(1 for c in gcells if c in sky and not pr.board.occupied(c)),
			 # F4b (ronda 2026-12-01): peças em grupos montados pelo Tiago entre soltas, por confirmar / confirmadas
			 "grupos_tiago": propostas.contagem(pr, propostas.ler(pr))}

	out = {"segundos": round(time.time() - t0, 1), "calib": {"t_abs": calib.t_abs, "margin_min": calib.margin_min},
		   "n_pool": len(items), "n_soltas": len(loose), "n_ceu": len(sky), "n_vazias_ceu": len(empty_sky),
		   "n_buracos": len(snap), "n_buracos_ceu": sum(1 for lc in snap if lc in sky),
		   "mostrados_hoje": {f"{k[0]},{k[1]}": v for k, v in shown_today.items()}, "em_pausa": paused,
		   "funil_lugares": dict(funil), "uma_vizinha_por_conf": dict(sub_m1), "sem_vizinha_sub": dict(sem_viz_sub),
		   "gemea_estado": {str(k): v for k, v in gem.items()}, "regra_mudada": regra,
		   "por_fila": {str(k): dict(v) for k, v in sorted(por_fila.items())},
		   "lugares": {f"{k[0]},{k[1]}": v for k, v in lugares.items()},
		   "funil_pecas": {k: dict(v) for k, v in funil_pecas.items()}, "pecas": pecas,
		   "simulacao": sims, "verificacoes": verif}
	with open(os.path.join(outd, "funil.json"), "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x))
	print(json.dumps({k: out[k] for k in ("segundos", "n_pool", "n_vazias_ceu", "n_buracos_ceu", "em_pausa", "funil_lugares",
											"uma_vizinha_por_conf", "sem_vizinha_sub", "gemea_estado", "regra_mudada", "funil_pecas")},
					 ensure_ascii=False, indent=1))
	print(json.dumps({k: v for k, v in verif.items() if k not in ("fora_do_ranking",)}, ensure_ascii=False, default=str))


if __name__ == "__main__":
	main()
