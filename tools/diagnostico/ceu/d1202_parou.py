"""Ronda 2026-12-02 «o céu parou», ponto 1: porque é que o Montar não tem nenhum cartão com peça.

Só leitura numa cópia de ``projects/<id>`` (``tools/diagnostico/gui/guarda.py``). Corre :func:`src.encaixe.fit.rank_all` (o ranking
do servidor: zona, cadeia sem fecho, afetação por camadas) no estado atual e, para cada buraco (célula vazia com >= 1
vizinha montada):

* m, d1, d2, margem, confiança, a regra crua (:func:`src.encaixe.fit.suggestion_rule` sem zona nem cadeia), a faixa «a testar»
  (:func:`src.encaixe.fit.testar_band`, também as desligadas), a regra final (``sugestao``), se a 1.ª candidata foi atribuída a
  outro buraco, rotação ambígua, cadeia sem fecho, ``ausente_provavel``;
* o motivo de não haver cartão (o primeiro que falha): ``sem_finita``, ``d1>t_abs``, ``sem_2a``, ``zona`` (regra fora da
  zona com ``dE_p90``), ``cadeia``, ``margem_baixa`` (m = 1 abaixo do corte baixo, ou faixa desligada), ``afetacao``,
  ``pausa`` (contador da regra em pausa), ``cartao`` (tem cartão);
* os contadores de todas as regras (pausa).

Arte: «arte de céu» = L* médio da arte da célula >= ``SKY_L`` e desvio-padrão de L* dentro da célula <= ``SKY_STD`` (céu
liso e claro; o céu do pôr do sol vai do azul ao laranja, por isso a cor não serve); conta as células vazias com arte de
céu fora da zona do perfil com ``dE_p90`` (figura ``arte_ceu.jpg`` ao lado da saída: azul = na zona, vermelho = fora).
Peças soltas: média Lab de cada solta (L* deslocado como no ``locate``) contra a arte das células vazias: zona da célula
vazia mais próxima.

uso (raiz do repo, PYTHONPATH=.): python tools/diagnostico/ceu/d1202_parou.py <cópia> <saída.json>
"""
import collections
import json
import sys
import time

import cv2
import numpy as np

from src.encaixe import fit as F
from src.imagem.locate import piece_mean_lab
from src.projeto.state import Project

SKY_L = 60.0
SKY_STD = 6.0


def motive(h, calib, counters):
	if "error" in h:
		return "erro"
	if h.get("d1") is None:
		return "sem_finita"
	if calib.t_abs is not None and h["d1"] > calib.t_abs:
		return "d1>t_abs"
	if h.get("d2") is None:
		return "sem_2a"
	raw = h["regra_crua"]
	if raw is None:
		return "margem_baixa"
	if h.get("sugestao") is None:
		if h.get("cadeia_sem_fecho"):
			return "cadeia"
		return "zona"
	c0 = h["candidates"][0]
	if h.get("assigned") not in (None, c0["id"]):
		return "afetacao"
	if counters.get(h["sugestao"], {}).get("em_pausa"):
		return "pausa"
	return "cartao"


def main(argv=None):
	argv = argv or sys.argv[1:]
	t0 = time.time()
	pr = Project.open(argv[0])
	prof = pr.profile
	calib = F.calibration(pr)
	res = F.rank_all(pr, calib=calib, top=3)
	if "error" in res:
		print(res)
		return
	counters = {r: F.rule_counter(pr, r) for r in F.SUGGESTION_RULES}
	off = set(calib.testar_off)
	rows = []
	for h in res["holes"]:
		if "error" in h:
			continue
		h["regra_crua"] = F.suggestion_rule(h["m"], h.get("d1"), h.get("d2"), calib)
		band = F.testar_band(h["m"], h.get("d1"), h.get("d2"), calib)
		mv = motive(h, calib, counters)
		c0 = h["candidates"][0] if h.get("candidates") else {}
		rows.append({"cell": list(h["cell"]), "zona": h.get("zone"), "zona_ok": F.uma_zone_ok(prof, h["cell"]), "m": h["m"],
					 "d1": h.get("d1"), "d2": h.get("d2"), "margem": h.get("margin"), "confianca": h.get("confidence"),
					 "regra_crua": h["regra_crua"], "faixa": band, "faixa_desligada": band in off if band else None,
					 "sugestao": h.get("sugestao"), "c0": c0.get("id"), "atribuida": h.get("assigned"),
					 "rot_ambigua": bool(c0.get("rot_ambigua")), "cadeia_sem_fecho": h.get("cadeia_sem_fecho"),
					 "ausente_provavel": h.get("ausente_provavel"), "n_finitas": h.get("n_finite"), "motivo": mv})
	# arte
	art = F._cell_art(pr)
	empty = [lc for lc, b in pr.board.iter_cells() if b["estado"] != "colocada"]
	cw, ch = art.cell_px

	def l_std(l, c):
		y0, y1 = int(round((l - 1) * ch)), int(round(l * ch))
		x0, x1 = int(round((c - 1) * cw)), int(round(c * cw))
		return float(art.lab[y0:y1, x0:x1, 0].std())

	def sky_art(l, c):
		return bool(art.has_art(l, c) and art.cell_lab_mean[l - 1, c - 1, 0] >= SKY_L and l_std(l, c) <= SKY_STD)

	sky_cells = [lc for lc in empty if sky_art(*lc)]
	by_zone = collections.Counter(F.zone_of(lc, prof) for lc in sky_cells)
	out_zone = [list(lc) for lc in sky_cells if not F.uma_zone_ok(prof, lc)]
	empty_ceu_zone = [lc for lc in empty if F.uma_zone_ok(prof, lc)]
	# soltas contra a arte das vazias
	pool = F.pool_ids(pr)
	E = np.array([art.cell_lab_mean[l - 1, c - 1] if art.has_art(l, c) else [np.nan] * 3 for l, c in empty], float)
	near = collections.Counter()
	piece_zone = {}
	for pid in pool:
		try:
			rgba = pr.crop_rgba(pid)
		except Exception:  # noqa: BLE001
			rgba = None
		if rgba is None:
			near["sem_recorte"] += 1
			continue
		v = piece_mean_lab(rgba) - np.array([art.l_shift, 0, 0])
		d = np.linalg.norm(E - v, axis=1)
		i = int(np.nanargmin(d))
		lc = empty[i]
		z = F.zone_of(lc, prof)
		piece_zone[pid] = {"cell": list(lc), "zona": z, "dE": round(float(d[i]), 1), "arte_ceu": sky_art(*lc)}
		near[z] += 1
		near["arte_ceu" if sky_art(*lc) else "arte_outra"] += 1
	mot = collections.Counter((r["zona"], r["motivo"]) for r in rows)
	sky_rows = [r for r in rows if r["zona_ok"]]
	out = {"segundos": round(time.time() - t0, 1), "n_pool": res["n_pool"], "n_holes": res["n_holes"],
		   "n_vazias": len(empty), "n_vazias_zona_ceu": len(empty_ceu_zone),
		   "contadores": {r: {"acertos": c["acertos"], "falhas": c["falhas"], "janela": c["janela"], "em_pausa": c["em_pausa"]}
						  for r, c in counters.items()},
		   "testar_off": sorted(off), "calib": res["calib"],
		   "motivos": {f"{z} | {m}": n for (z, m), n in sorted(mot.items())},
		   "ceu": {"n_buracos": len(sky_rows), "por_m": dict(collections.Counter(min(r["m"], 3) for r in sky_rows)),
				   "motivo_por_m": {f"m={k} {m}": n for (k, m), n in sorted(collections.Counter((min(r['m'], 3), r['motivo']) for r in sky_rows).items())},
				   "faixa_crua": dict(collections.Counter(str(r["faixa"]) for r in sky_rows)),
				   "rot_ambigua": sum(r["rot_ambigua"] for r in sky_rows), "cadeia": sum(1 for r in sky_rows if r["cadeia_sem_fecho"]),
				   "ausente_provavel": sum(1 for r in sky_rows if r["ausente_provavel"])},
		   "arte": {"SKY_L": SKY_L, "SKY_STD": SKY_STD, "vazias_arte_ceu": len(sky_cells), "por_zona": dict(by_zone),
					"fora_da_zona_ceu": out_zone},
		   "soltas_celula_vazia_mais_proxima": dict(near),
		   "buracos": rows, "soltas": piece_zone}
	for r in rows:
		r["arte_ceu"] = sky_art(*r["cell"])
	out["ceu"]["buracos_arte_ceu_fora_da_zona"] = sum(1 for r in rows if r["arte_ceu"] and not r["zona_ok"])
	img = cv2.cvtColor(art.rgb, cv2.COLOR_RGB2BGR).copy()
	for (l, c) in empty:
		if sky_art(l, c):
			col = (255, 0, 0) if F.uma_zone_ok(prof, (l, c)) else (0, 0, 255)
			cv2.rectangle(img, (int((c - 1) * cw) + 2, int((l - 1) * ch) + 2), (int(c * cw) - 2, int(l * ch) - 2), col, 1)
	cv2.imwrite(argv[1].rsplit(".", 1)[0] + "_arte_ceu.jpg", img[:int(20 * ch)])
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	for k in ("segundos", "n_pool", "n_holes", "n_vazias", "n_vazias_zona_ceu", "testar_off", "motivos", "ceu", "soltas_celula_vazia_mais_proxima"):
		print(k, json.dumps(out[k], ensure_ascii=False, default=str))
	print("contadores", json.dumps({r: (c["acertos"], c["falhas"], c["janela"]["falhas"], c["em_pausa"]) for r, c in counters.items()}))
	print("arte", json.dumps({k: v for k, v in out["arte"].items() if k != "fora_da_zona_ceu"}, ensure_ascii=False), "fora:", len(out_zone))


if __name__ == "__main__":
	main()
