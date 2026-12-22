"""6c da ronda F4b (2026-12-01): a peça de um grupo ganha o lugar certo? Leave-one-out com as secções do legado já fixadas.

Critério, fixado ANTES de medir (plano aprovado, «Alterações do Tiago ao 6»): a precisão das âncoras de grupo que o
fallback dá (a peça de um grupo ganha um buraco ``alta`` / ``uma_vizinha`` e a sugestão converte-se na âncora do grupo
inteiro, :func:`src.encaixe.grupos.member_anchor`, validada com :func:`src.encaixe.grupos.valid` + :func:`src.encaixe.grupos.rotation_check`)
tem de ser >= a precisão da regra que lhe deu origem, medida nos mesmos buracos. Se falhar, fica só o fallback ligado
como cartão a confirmar e diz-se; o 6a completo (restrição de rotação e bloco na afetação) só entra se passar.

Para cada secção S do legado fixada com >= 2 peças colocadas pela âncora, numa CÓPIA do projeto e só em memória (nada se
grava; ``state.apply`` dos eventos, sem ``save``):

1. a rotação de cada peça no grupo (``rot_local``) tira-se da pose com que está no tabuleiro (a rotação inteira do fit
   cuja :func:`src.desenho.render.layout_theta` fica mais perto de :func:`src.encaixe.fit.placed_theta`, mais os quartos de volta da âncora);
2. S solta-se (``section_unanchored`` aplicado em memória) e passa a grupo do Tiago (``fonte``/``rot_local``): as suas
   peças entram no ranking como peças individuais (o fallback);
3. ranking dos buracos só nas células de S (:func:`src.encaixe.fit.rank_all` com ``cells``, afetação conjunta);
4. em cada buraco com sugestão (``alta`` ou ``uma_vizinha``): regra certa = a 1.ª candidata é a peça de S dessa célula;
   conversão = a 1.ª candidata é uma peça de S → âncora → certa se todas as peças de S caem nas suas células verdadeiras;
   caiu = a validação recusou-a (não chega ao Montar);
5. S volta a ser fixada (``section_anchored`` original aplicado de novo).

Escreve ``<saida>.json`` com o resumo e cada caso. Uso: ``python tools/diagnostico/grupos_soltos/f4b_6c.py <cópia> <saida.json>``."""
import argparse
import copy
import json
import os
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, REPO)


def _wilson(k, n, z=1.96):
	import math
	if not n:
		return (None, None)
	p = k / n
	d = 1 + z * z / n
	c = (p + z * z / (2 * n)) / d
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
	return (round(max(0.0, c - h), 3), round(min(1.0, c + h), 3))


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("proj")
	ap.add_argument("saida")
	ap.add_argument("--max", type=int, default=0, help="só as primeiras N secções (teste rápido)")
	a = ap.parse_args(argv)
	from src.encaixe import fit as F
	from src.encaixe import grupos as GR
	from src.projeto import mesa as ME
	from src.imagem.locate import wrap_deg
	from src.desenho.render import layout_theta
	from src.projeto.state import Project, apply

	pr = Project.open(a.proj)
	assert F.board_sigma(pr)["sigma"] == 1, "a conversão assume sigma +1"
	evs = pr.events()
	last_anchor = {}
	for ev in evs:
		if ev["action"] == "section_anchored":
			last_anchor[ev["section"]] = ev
	secs = []
	for gid, s in sorted(pr.sections.items()):
		if not s.anchor.get("anchored") or s.rot_local or gid not in last_anchor:
			continue
		ev = last_anchor[gid]
		pls = [pl for pl in ev["placements"] if pr.piece(pl["piece"]).estado == "colocada"
			   and tuple(pr.piece(pl["piece"]).celula) == tuple(pl["cell"])]
		if len(pls) >= 2 and len(pls) == len(s.cells_local):
			secs.append((gid, ev, pls))
	if a.max:
		secs = secs[:a.max]
	casos, regra, conv = [], {"alta": [0, 0], "uma_vizinha": [0, 0]}, {"alta": [0, 0, 0], "uma_vizinha": [0, 0, 0]}
	t0 = time.time()
	sem_rot = 0
	for gid, ev, pls in secs:
		s = pr.sections[gid]
		qA = int(round(float(s.anchor["rot"]) / 90.0)) % 4
		true_cell = {pl["piece"]: tuple(pl["cell"]) for pl in pls}
		rl = {}
		for pid in s.cells_local:
			sh = pr.shape(pid)
			th = F.placed_theta(pr, pid)
			if sh is None or not sh.ok or th is None:
				rl = None
				break
			d = {r: abs(float(wrap_deg(layout_theta(sh, r) - th))) for r in range(4)}
			r = min(d, key=lambda k: (d[k], k))
			rl[pid] = (r + qA) % 4
		if rl is None:
			sem_rot += 1
			continue
		saved = (copy.deepcopy(s.anchor), dict(s.rot_local), s.fonte)
		un = {"action": "section_unanchored", "section": gid, "placements": [dict(pl) for pl in pls]}
		apply(pr.model, un)
		s.rot_local, s.fonte = rl, "tiago"
		try:
			holes = [c for c in true_cell.values() if pr.board.n_occupied_neighbours(c)]
			res = F.rank_all(pr, cells=holes, top=3)
			for h in res.get("holes", []):
				sug = "alta" if h.get("confidence") == "alta" else (h.get("sugestao") if h.get("sugestao") == "uma_vizinha" else None)
				if sug is None or not h.get("candidates"):
					continue
				c0 = h["candidates"][0]
				cell = tuple(h["cell"])
				truth = next((p for p, c in true_cell.items() if c == cell), None)
				ok_rule = c0["id"] == truth
				regra[sug][0] += int(ok_rule)
				regra[sug][1] += 1
				caso = {"grupo": gid, "n": len(true_cell), "cell": list(cell), "regra": sug, "rank1": c0["id"], "verdade": truth,
						"regra_certa": ok_rule, "m": h.get("m"), "margem": h.get("margin")}
				if c0["id"] in true_cell:
					anc = GR.member_anchor(pr, gid, c0["id"], cell, int(c0["rot"]))
					fp = dict(zip(sorted(s.cells_local), GR.footprint(s, anc)))
					certo = all(tuple(fp[p]) == true_cell[p] for p in true_cell)
					shown = {k: v for k, v in ME.effective_positions(pr).items() if k != gid}
					bad = GR.valid(pr, gid, anc, shown)
					caiu = bad["motivo"] if bad else None
					if not bad:
						chk = GR.rotation_check(pr, gid, anc, {}, shown=shown, checked=True)
						if chk["vizinhas"] == "discordam":
							caiu = "discordam"
						caso["vizinhas"] = chk["vizinhas"]
					caso.update(conversao=True, ancora=anc, ancora_certa=certo, caiu=caiu)
					if caiu:
						conv[sug][2] += 1
					else:
						conv[sug][0] += int(certo)
						conv[sug][1] += 1
				casos.append(caso)
		finally:
			apply(pr.model, ev)
			s.anchor, s.rot_local, s.fonte = saved
	tot_r = [sum(v[0] for v in regra.values()), sum(v[1] for v in regra.values())]
	tot_c = [sum(v[0] for v in conv.values()), sum(v[1] for v in conv.values()), sum(v[2] for v in conv.values())]
	pr_r = tot_r[0] / tot_r[1] if tot_r[1] else None
	pr_c = tot_c[0] / tot_c[1] if tot_c[1] else None
	out = {"secoes": len(secs), "sem_rotacao": sem_rot, "segundos": round(time.time() - t0, 1),
		   "regra": {k: {"certas": v[0], "n": v[1], "wilson": _wilson(*v)} for k, v in regra.items()},
		   "conversao": {k: {"certas": v[0], "n": v[1], "caidas": v[2], "wilson": _wilson(v[0], v[1])} for k, v in conv.items()},
		   "precisao_regra": None if pr_r is None else round(pr_r, 4),
		   "precisao_conversao": None if pr_c is None else round(pr_c, 4),
		   "criterio": "precisao_conversao >= precisao_regra",
		   "passa": (pr_c is not None and pr_r is not None and pr_c >= pr_r),
		   "casos": casos}
	with open(a.saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=list)
	print(json.dumps({k: v for k, v in out.items() if k != "casos"}, ensure_ascii=False, indent=1))
	return 0


if __name__ == "__main__":
	sys.exit(main())
