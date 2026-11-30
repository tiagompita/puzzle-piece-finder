"""Diagnóstico do céu (2026-11-30, `docs/diagnostico/ceu/DIAGNOSTICO.md` §5): a afetação conjunta (:func:`src.fit.assign`)
dá a peça ao buraco com o custo ``J`` mais baixo, mesmo quando esse buraco tem 1 vizinha e confiança ``sem`` (nunca é
mostrado). Assim um buraco ``alta`` de 4 vizinhas perde a sua 1.ª para um buraco que nada mostra, e a sugestão desaparece
do Montar.

Caso real (cópia de `projects/alpes` de 2026-11-30): (3,51), 4 vizinhas, ``alta`` com P1471 a J 1,076 e margem 1,71;
P1471 foi afetada a (7,20), 1 vizinha, ``sem``, onde tem J 1,065. O mesmo em (6,15) (3 vizinhas, P1342) contra (7,18).
Hoje as duas únicas ``alta`` do tabuleiro somem por isto: o Montar não mostra nenhuma sugestão pelo encaixe.

O teste fixa o comportamento esperado (a sugestão ``alta`` não pode ser tirada por um buraco que não mostraria nada) e
falha hoje: fica ``xfail(strict=True)`` até a correção (fora desta ronda, que é só medição).

Segundo achado (mesma ronda): uma peça colocada sem pose no log não é vizinha de nenhum buraco (último teste)."""

import os

import pytest

from src import fit as F


def _hole(cell, m, conf, ranking):
	cands = [{"id": pid, "J": J, "rank": k} for k, (pid, J) in enumerate(ranking[:3], start=1)]
	d1 = ranking[0][1]
	d2 = ranking[1][1]
	return {"cell": cell, "m": m, "confidence": conf, "d1": d1, "d2": d2, "margin": d2 / d1,
			"candidates": cands, "ranking": [{"id": pid, "J": J, "rot": 0} for pid, J in ranking]}


def _caso_real():
	alta = _hole((3, 51), 4, "alta", [("P1471", 1.076), ("P0107", 1.845), ("P0200", 1.90)])
	sem = _hole((7, 20), 1, "sem", [("P1471", 1.065), ("P0300", 1.19), ("P0301", 1.20)])
	return alta, sem


def test_afetacao_hoje_da_a_peca_ao_buraco_de_uma_vizinha():
	"""O mecanismo, como está hoje (documenta o achado; não é o comportamento desejado)."""
	alta, sem = _caso_real()
	out = F.assign([alta, sem])
	assert out[(7, 20)] == "P1471" and out[(3, 51)] == "P0107"


@pytest.mark.xfail(strict=True, reason="bug do diagnóstico do céu 2026-11-30: a afetação conjunta deixa um buraco "
										"de 1 vizinha «sem» (nunca mostrado) tirar a 1.ª a um buraco «alta»; corrigir fora desta ronda")
def test_alta_nao_perde_a_peca_para_um_buraco_que_nada_mostra():
	alta, sem = _caso_real()
	F.assign([alta, sem])
	sug = F.alta_suggestions([alta, sem])
	assert [s["hole"]["cell"] for s in sug] == [(3, 51)]
	assert sug[0]["candidate"]["id"] == "P1471"


ALPES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "projects", "alpes")


@pytest.mark.xfail(strict=True, reason="diagnóstico do céu 2026-11-30: P0099 está colocada em (5,60) sem pose no log "
										"(«placed» de 2026-11-08 com theta_deg null, vinda de uma posição conhecida sem pose); o molde "
										"do buraco (fit.hole_queries via render.initial_theta) não a conta como vizinha de (6,60) e (5,59)")
def test_toda_colocada_tem_pose_para_o_molde(tmp_path):
	"""Cada peça colocada tem uma pose que o molde do buraco lê (:func:`src.render.initial_theta`); sem ela a peça é
	desenhada no tabuleiro (registo pelos cantos) mas não é vizinha de nenhum buraco. Lido numa cópia de projects/alpes."""
	import shutil
	from src import render
	from src.state import Project
	if not os.path.exists(os.path.join(ALPES, "log.jsonl")):
		pytest.skip("projects/alpes não está presente")
	for name in ("project.json", "puzzle.json", "log.jsonl"):
		shutil.copy(os.path.join(ALPES, name), tmp_path / name)
	pr = Project.open(str(tmp_path))
	sem = sorted(p.id for p in pr.pieces.values() if p.estado == "colocada" and render.initial_theta(pr, p.id) is None)
	assert sem == []
