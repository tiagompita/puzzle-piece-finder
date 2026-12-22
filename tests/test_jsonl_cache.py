"""2026-12-15 (auditoria de desempenho): ``state.read_jsonl_cached`` lê ``log.jsonl`` / ``overrides.jsonl`` uma vez
por processo e depois só o que foi acrescentado; o resultado tem de ser sempre igual a uma leitura completa."""
import json
import os

import pytest

from src.projeto import state as ST


def _w(fp, recs, mode="a", nl=True):
	with open(fp, mode, encoding="utf-8", newline="\n") as f:
		for i, r in enumerate(recs):
			f.write(json.dumps(r) + ("\n" if nl or i < len(recs) - 1 else ""))


def _plain(fp):
	with open(fp, encoding="utf-8") as f:
		return [json.loads(x) for x in f if x.strip()]


def test_acrescentar_le_so_o_novo_e_fica_igual(tmp_path):
	fp = str(tmp_path / "log.jsonl")
	_w(fp, [{"a": 1}, {"a": 2}], "w")
	assert ST.read_jsonl_cached(fp) == _plain(fp)
	first = ST.read_jsonl_cached(fp)
	_w(fp, [{"a": 3}])
	got = ST.read_jsonl_cached(fp)
	assert got == _plain(fp) == [{"a": 1}, {"a": 2}, {"a": 3}]
	assert got[0] is first[0]                                   # the old lines were not parsed again


def test_lista_nova_em_cada_chamada(tmp_path):
	fp = str(tmp_path / "log.jsonl")
	_w(fp, [{"a": 1}], "w")
	x = ST.read_jsonl_cached(fp)
	x.append({"b": 2})
	assert ST.read_jsonl_cached(fp) == [{"a": 1}]


def test_reescrita_e_truncagem_leem_tudo_de_novo(tmp_path):
	fp = str(tmp_path / "log.jsonl")
	_w(fp, [{"a": 1}, {"a": 2}, {"a": 3}], "w")
	ST.read_jsonl_cached(fp)
	_w(fp, [{"z": 9}], "w")                                     # shorter
	assert ST.read_jsonl_cached(fp) == [{"z": 9}]
	_w(fp, [{"q": 1}, {"q": 2}, {"q": 3}, {"q": 4}], "w")       # longer, other content
	assert ST.read_jsonl_cached(fp) == _plain(fp)
	tmp = fp + ".tmp"                                           # replaced (another file, as write_atomic does)
	_w(tmp, [{"r": 1}], "w")
	os.replace(tmp, fp)
	assert ST.read_jsonl_cached(fp) == [{"r": 1}]
	os.remove(fp)
	assert ST.read_jsonl_cached(fp) == []


def test_ultima_linha_a_meio(tmp_path):
	fp = str(tmp_path / "ov.jsonl")
	_w(fp, [{"a": 1}], "w")
	with open(fp, "a", encoding="utf-8") as f:
		f.write('{"a": 2, "b"')                                 # still being written
	assert ST.read_jsonl_cached(fp, tolerant_tail=True) == [{"a": 1}]
	with pytest.raises(ValueError):
		ST.read_jsonl_cached(fp)
	with open(fp, "a", encoding="utf-8") as f:
		f.write(': 3}\n')
	assert ST.read_jsonl_cached(fp, tolerant_tail=True) == [{"a": 1}, {"a": 2, "b": 3}]


def test_ultima_linha_sem_fim_de_linha_que_se_le(tmp_path):
	fp = str(tmp_path / "ov.jsonl")
	_w(fp, [{"a": 1}, {"a": 2}], "w", nl=False)
	assert ST.read_jsonl_cached(fp) == [{"a": 1}, {"a": 2}]
	with open(fp, "a", encoding="utf-8") as f:
		f.write('\n{"a": 3}\n')
	assert ST.read_jsonl_cached(fp) == [{"a": 1}, {"a": 2}, {"a": 3}]


def test_linha_completa_estragada_falha(tmp_path):
	fp = str(tmp_path / "ov.jsonl")
	with open(fp, "w", encoding="utf-8") as f:
		f.write('{"a": 1}\nnao é json\n')
	with pytest.raises(ValueError):
		ST.read_jsonl_cached(fp, tolerant_tail=True)


def test_igual_a_ler_o_ficheiro_real(tmp_path):
	for name in ("log.jsonl", "overrides.jsonl"):
		fp = os.path.join("projects", "alpes", name)
		if os.path.exists(fp):
			assert ST.read_jsonl_cached(fp) == _plain(fp)
