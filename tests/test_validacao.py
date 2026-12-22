"""Validação humana das juntas (ronda 2026-12-03): ``src/interface/validacao.py`` (respostas só acrescentar, por item).

Ida e volta, a última linha ganha, desfazer (``null`` apaga), linha partida saltada e contada, valores inválidos recusados,
nota limitada, progresso, avisos de peça que mudou de lugar, e nada fora de ``validacao_juntas.jsonl`` escrito.
"""
import hashlib
import json
import os
from types import SimpleNamespace

import pytest

from src.interface import validacao as VA


class _Proj:
	def __init__(self, root, pieces=None):
		self.path = str(root)
		self._pieces = pieces or {}

	def p(self, *parts):
		return os.path.join(self.path, *parts)

	def piece(self, pid):
		if pid not in self._pieces:
			raise KeyError(pid)
		return self._pieces[pid]


AMOSTRA = {
	"formato": 1,
	"itens": [{"item": "i01", "ordem": 1, "pid": "P0001", "rep_de": None},
			  {"item": "i02", "ordem": 2, "pid": "P0002", "rep_de": None},
			  {"item": "i03", "ordem": 3, "pid": "P0001", "rep_de": "i01"}],
	"pecas": {"P0001": {"celula": [2, 3], "classe": "clara", "estrato": "claras"},
			  "P0002": {"celula": [4, 5], "classe": "verde", "estrato": "verdes"}},
}


def _proj(tmp_path, pieces=None):
	pr = _Proj(tmp_path, pieces if pieces is not None else {
		"P0001": SimpleNamespace(estado="colocada", celula=(2, 3)),
		"P0002": SimpleNamespace(estado="colocada", celula=(4, 5))})
	os.makedirs(VA.pasta(pr), exist_ok=True)
	with open(VA.amostra_path(pr), "w", encoding="utf-8") as f:
		json.dump(AMOSTRA, f)
	with open(pr.p("log.jsonl"), "w", encoding="utf-8") as f:
		f.write('{"acao":"x"}\n')
	return pr


def _sha(fp):
	with open(fp, "rb") as f:
		return hashlib.sha1(f.read()).hexdigest()


def _tree(root):
	out = {}
	for d, _, fs in os.walk(root):
		for n in fs:
			fp = os.path.join(d, n)
			out[os.path.relpath(fp, root)] = _sha(fp)
	return out


def test_ida_e_volta_e_a_ultima_linha_ganha(tmp_path):
	pr = _proj(tmp_path)
	r = VA.responder(pr, "i01", "A", "corta")
	assert r["anterior"] is None and r["pid"] == "P0001" and r["resposta"] == "corta"
	r2 = VA.responder(pr, "i01", "A", "recorte_certo")
	assert r2["anterior"] == "corta"
	VA.responder(pr, "i03", "A", "sombra")              # a repetição tem resposta própria
	st = VA.respostas(pr)
	assert st["respostas"] == {("i01", "A"): "recorte_certo", ("i03", "A"): "sombra"}
	assert st["linhas"] == 3 and st["partidas"] == 0


def test_desfazer_grava_o_anterior_e_null_apaga(tmp_path):
	pr = _proj(tmp_path)
	r = VA.responder(pr, "i02", "B", "bom")
	VA.responder(pr, "i02", "B", r["anterior"])          # o desfazer: o mesmo pedido com o valor anterior (None)
	assert ("i02", "B") not in VA.respostas(pr)["respostas"]
	n = VA.responder(pr, "i02", "nota", nota="  linha escura no lado de cima  ")
	assert n["nota"] == "linha escura no lado de cima" and n["anterior"] is None
	VA.responder(pr, "i02", "nota", nota=n["anterior"])
	assert VA.respostas(pr)["notas"] == {}


def test_linha_partida_e_saltada_e_a_seguinte_le_se(tmp_path):
	pr = _proj(tmp_path)
	VA.responder(pr, "i01", "A", "fundo")
	with open(VA.ficheiro(pr), "a", encoding="utf-8") as f:
		f.write('{"formato":1,"item":"i01","versao":"B","resp')      # escrita interrompida, sem \n
	VA.responder(pr, "i01", "B", "linha_falsa")
	st = VA.respostas(pr)
	assert st["partidas"] == 1
	assert st["respostas"] == {("i01", "A"): "fundo", ("i01", "B"): "linha_falsa"}


@pytest.mark.parametrize("item,versao,resposta,nota", [
	("i99", "A", "corta", None),            # item desconhecido
	("i01", "C", "bom", None),              # versão desconhecida
	("i01", "A", "bom", None),              # «bom» é de B
	("i01", "B", "corta", None),            # «corta» é de A
	("i01", "A", "corta", "nota junta"),    # a nota vai à parte
	("i01", "nota", None, "x" * 501),       # nota grande demais
	("i01", "nota", None, 12),              # nota que não é texto
])
def test_valores_invalidos_recusados_e_nada_escrito(tmp_path, item, versao, resposta, nota):
	pr = _proj(tmp_path)
	with pytest.raises(ValueError):
		VA.responder(pr, item, versao, resposta, nota)
	assert not os.path.exists(VA.ficheiro(pr))


def test_nota_ate_500_caracteres(tmp_path):
	pr = _proj(tmp_path)
	VA.responder(pr, "i01", "nota", nota="y" * 500)
	assert VA.respostas(pr)["notas"]["i01"] == "y" * 500


def test_progresso_e_primeira_sem_resposta(tmp_path):
	pr = _proj(tmp_path)
	am = VA.ler_amostra(pr)
	assert VA.progresso(am, VA.respostas(pr))["primeira_sem_resposta"] == "i01"
	VA.responder(pr, "i01", "A", "recorte_certo")
	VA.responder(pr, "i01", "B", "nao_sei")
	VA.responder(pr, "i02", "A", "corta")
	pg = VA.progresso(am, VA.respostas(pr))
	assert pg["completos"] == 1 and pg["respondidos_A"] == 2 and pg["primeira_sem_resposta"] == "i02"
	assert not pg["acabou"]
	for it in ("i02", "i03"):
		for v, r in (("A", "corta"), ("B", "bom")):
			VA.responder(pr, it, v, r)
	assert VA.progresso(am, VA.respostas(pr))["acabou"]


def test_avisos_quando_a_peca_mudou_de_lugar(tmp_path):
	pr = _proj(tmp_path, {"P0001": SimpleNamespace(estado="colocada", celula=(2, 4)),
						  "P0002": SimpleNamespace(estado="colocada", celula=(4, 5))})
	av = VA.avisos(pr, VA.ler_amostra(pr))
	assert set(av) == {"P0001"}
	e = VA.estado(pr)
	assert e["amostra"] and [x["aviso"] is not None for x in e["itens"]] == [True, False, True]


def test_img_path_so_da_amostra_e_variantes_conhecidas(tmp_path):
	pr = _proj(tmp_path)
	am = VA.ler_amostra(pr)
	assert VA.img_path(pr, am, "P0001", "A_linha").endswith(os.path.join("img", "P0001", "A_linha.jpg"))
	assert VA.img_path(pr, am, "P0003", "A") is None
	assert VA.img_path(pr, am, "P0001", "../../log") is None
	assert VA.img_path(pr, am, "..", "A") is None


def test_so_escreve_o_ficheiro_das_respostas(tmp_path):
	pr = _proj(tmp_path)
	antes = _tree(tmp_path)
	VA.responder(pr, "i01", "A", "corta")
	VA.responder(pr, "i01", "nota", nota="ok")
	depois = _tree(tmp_path)
	novo = {k for k in depois if k not in antes}
	assert novo == {"validacao_juntas.jsonl"}
	assert all(depois[k] == antes[k] for k in antes)     # log e amostra iguais


def test_sem_amostra(tmp_path):
	pr = _Proj(tmp_path)
	assert VA.estado(pr)["amostra"] is False
	with pytest.raises(ValueError):
		VA.responder(pr, "i01", "A", "corta")
