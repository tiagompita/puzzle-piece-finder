"""Diagnóstico do céu (2026-11-30, `docs/diagnostico/ceu/DIAGNOSTICO.md` §5): a afetação conjunta (:func:`src.encaixe.fit.assign`)
dá a peça ao buraco com o custo ``J`` mais baixo, mesmo quando esse buraco tem 1 vizinha e confiança ``sem`` (nunca é
mostrado). Assim um buraco ``alta`` de 4 vizinhas perde a sua 1.ª para um buraco que nada mostra, e a sugestão desaparece
do Montar.

Caso real (cópia de `projects/alpes` de 2026-11-30): (3,51), 4 vizinhas, ``alta`` com P1471 a J 1,076 e margem 1,71;
P1471 foi afetada a (7,20), 1 vizinha, ``sem``, onde tem J 1,065. O mesmo em (6,15) (3 vizinhas, P1342) contra (7,18).
Hoje as duas únicas ``alta`` do tabuleiro somem por isto: o Montar não mostra nenhuma sugestão pelo encaixe.

Corrigido em 2026-11-30 (ronda «céu, regra (a)», `privado/decisoes.md`): a afetação é por camadas, primeiro os buracos
``alta``, depois os de 1 vizinha mostrados (``sugestao == 'uma_vizinha'``), depois os outros; os xfail saíram.

Segundo achado (mesma ronda): uma peça colocada sem pose no log não era vizinha de nenhum buraco; o molde usa agora a pose
registada (:func:`src.encaixe.fit.placed_theta`). Teste sintético no fim."""

import os
import sys

from src.encaixe import fit as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _hole(cell, m, conf, ranking, sugestao=None):
	cands = [{"id": pid, "J": J, "rank": k} for k, (pid, J) in enumerate(ranking[:3], start=1)]
	d1 = ranking[0][1]
	d2 = ranking[1][1]
	return {"cell": cell, "m": m, "confidence": conf, "sugestao": sugestao, "d1": d1, "d2": d2, "margin": d2 / d1,
			"candidates": cands, "ranking": [{"id": pid, "J": J, "rot": 0} for pid, J in ranking]}


def _caso_real():
	alta = _hole((3, 51), 4, "alta", [("P1471", 1.076), ("P0107", 1.845), ("P0200", 1.90)])
	sem = _hole((7, 20), 1, "sem", [("P1471", 1.065), ("P0300", 1.19), ("P0301", 1.20)])
	return alta, sem


def test_afetacao_por_camadas_o_buraco_de_uma_vizinha_fica_com_a_seguinte():
	"""Depois da correção: o buraco «alta» fica com a sua 1.ª; o de 1 vizinha «sem» recebe a melhor que sobra."""
	alta, sem = _caso_real()
	out = F.assign([alta, sem])
	assert out[(3, 51)] == "P1471" and out[(7, 20)] == "P0300"
	assert alta["candidates"][0]["melhor_para"] is None
	assert sem["candidates"][0]["melhor_para"] == (3, 51)


def test_alta_nao_perde_a_peca_para_um_buraco_que_nada_mostra():
	alta, sem = _caso_real()
	F.assign([alta, sem])
	sug = F.alta_suggestions([alta, sem])
	assert [s["hole"]["cell"] for s in sug] == [(3, 51)]
	assert sug[0]["candidate"]["id"] == "P1471"


def test_alta_tambem_ganha_a_um_buraco_de_uma_vizinha_mostrado():
	"""Mesmo um buraco de 1 vizinha que É mostrado (regra (a)) não tira a 1.ª a um «alta»; e o de 1 vizinha, sem a sua
	1.ª, deixa de ser sugestão (a afetação não coincide) em vez de mostrar outra peça."""
	alta = _hole((3, 51), 4, "alta", [("P1471", 1.076), ("P0107", 1.845), ("P0200", 1.90)])
	uma = _hole((7, 20), 1, "media", [("P1471", 0.60), ("P0300", 0.95), ("P0301", 1.20)], sugestao=F.REGRA_UMA_VIZINHA)
	F.assign([alta, uma])
	assert alta["assigned"] == "P1471" and uma["assigned"] == "P0300"
	assert [s["hole"]["cell"] for s in F.alta_suggestions([alta, uma])] == [(3, 51)]
	assert F.suggestions([alta, uma], F.REGRA_UMA_VIZINHA) == []


def test_uma_vizinha_ganha_a_um_buraco_que_nada_mostra():
	uma = _hole((7, 20), 1, "media", [("P1471", 1.10), ("P0300", 1.80), ("P0301", 1.90)], sugestao=F.REGRA_UMA_VIZINHA)
	sem = _hole((7, 21), 1, "sem", [("P1471", 1.00), ("P0302", 1.05), ("P0303", 1.10)])
	F.assign([sem, uma])
	assert uma["assigned"] == "P1471" and sem["assigned"] == "P0302"
	s = F.suggestions([sem, uma], F.REGRA_UMA_VIZINHA)
	assert [x["hole"]["cell"] for x in s] == [(7, 20)] and s[0]["candidate"]["id"] == "P1471"


def test_colocada_sem_pose_no_log_e_vizinha_pelo_registo(tmp_path):
	"""Uma peça colocada com ``theta_deg`` null (como P0099 em (5,60)) é vizinha do buraco: o molde lê a pose registada
	(:func:`src.encaixe.fit.placed_theta` → :func:`src.desenho.render.registered_theta`). Projeto sintético de ``test_server_alta``:
	C em (2,2), B em (2,4), o buraco (2,3) tem 2 vizinhas."""
	from src.desenho import render
	from test_server_alta import _alta_project
	pr, ids = _alta_project(tmp_path)
	C = ids["C"]
	th_log = pr.piece(C).theta_deg
	pr.unplace(C)
	pr.place(C, (2, 2), theta_deg=None)
	pr.save()
	assert render.initial_theta(pr, C) is None                     # a pose não está no log
	th = F.placed_theta(pr, C)
	assert th is not None and abs(float(render.wrap_deg(th - th_log))) < 1.0
	q = F.hole_queries(pr, cells=[(2, 3)])
	assert len(q) == 1 and q[0].m == 2 and sorted(s.direction for s in q[0].sides) == ["E", "W"]
	assert next(s for s in q[0].sides if s.direction == "W").piece_id == C
