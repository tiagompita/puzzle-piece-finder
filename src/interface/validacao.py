"""Validação humana do desenho das juntas (ronda 2026-12-03 «juntas-validacao»): as respostas do Tiago às imagens
pré-calculadas de uma amostra de peças colocadas (hoje × A recorte × B pintar).

Ficheiros do projeto (fora do log e do git, como ``previsoes.jsonl``):

* ``validacao_juntas/amostra.json`` (+ ``validacao_juntas/img/<pid>/{hoje,A,A_linha,B}.jpg``): escritos pelos guiões de
  ``tools/diagnostico/juntas/validacao/``, só lidos aqui;
* ``validacao_juntas.jsonl``: só acrescentar, uma linha por resposta ``{formato, t, item, pid, versao, resposta}`` (versão
  ``A`` | ``B``) ou nota ``{…, versao: "nota", nota}``; a última linha de cada (item, versão) ganha, ``resposta`` /
  ``nota`` ``null`` = apagada (o desfazer). Uma linha partida (escrita interrompida) é contada e saltada.

As respostas guardam-se por **item** da amostra (``i01``…): as repetições escondidas têm a mesma peça e resposta própria.
Nada aqui toca no log, no índice nem no tabuleiro.
"""
import json
import os
import time
from typing import Optional

__all__ = ["FORMATO", "RESPOSTAS", "NOTA_MAX", "VARIANTES_IMG", "pasta", "ficheiro", "amostra_path", "ler_amostra",
		   "img_path", "validar", "responder", "respostas_ficheiro", "respostas", "progresso", "avisos", "estado"]

FORMATO = 1
RESPOSTAS = {"A": ("recorte_certo", "corta", "sombra", "fundo", "nao_sei"), "B": ("bom", "linha_falsa", "nao_sei")}
NOTA_MAX = 500
VARIANTES_IMG = ("hoje", "A", "A_linha", "B")


def pasta(project) -> str:
	return project.p("validacao_juntas")


def ficheiro(project) -> str:
	return project.p("validacao_juntas.jsonl")


def amostra_path(project) -> str:
	return os.path.join(pasta(project), "amostra.json")


def ler_amostra(project) -> Optional[dict]:
	"""A amostra (``amostra.json``), ou None se não existe ou não se lê."""
	try:
		with open(amostra_path(project), encoding="utf-8") as f:
			d = json.load(f)
	except (OSError, ValueError):
		return None
	if not isinstance(d, dict) or not isinstance(d.get("itens"), list) or not isinstance(d.get("pecas"), dict):
		return None
	return d


def img_path(project, amostra: dict, pid: str, variante: str) -> Optional[str]:
	"""Caminho da imagem ``variante`` de ``pid``, só se ``pid`` é da amostra e ``variante`` é uma das conhecidas (nunca um
	caminho livre); None caso contrário."""
	if not amostra or pid not in amostra.get("pecas", {}) or variante not in VARIANTES_IMG:
		return None
	return os.path.join(pasta(project), "img", pid, f"{variante}.jpg")


def validar(amostra: dict, item: str, versao: str, resposta=None, nota=None) -> dict:
	"""O item da amostra, ou ``ValueError`` com a razão: item desconhecido, versão fora de A / B / nota, resposta fora da
	lista da versão (``None`` = apagar), nota que não é texto ou passa de ``NOTA_MAX`` caracteres."""
	its = {it["item"]: it for it in (amostra or {}).get("itens", [])}
	if item not in its:
		raise ValueError(f"item desconhecido: {item!r}")
	if versao == "nota":
		if nota is not None and not isinstance(nota, str):
			raise ValueError("a nota deve ser texto")
		if nota is not None and len(nota) > NOTA_MAX:
			raise ValueError(f"a nota tem mais de {NOTA_MAX} caracteres")
		return its[item]
	if versao not in RESPOSTAS:
		raise ValueError(f"versão desconhecida: {versao!r}")
	if resposta is not None and resposta not in RESPOSTAS[versao]:
		raise ValueError(f"resposta inválida para {versao}: {resposta!r}")
	if nota is not None:
		raise ValueError("a nota guarda-se à parte (versão «nota»)")
	return its[item]


def _append_line(fp: str, rec: dict) -> None:
	"""Acrescenta uma linha JSON (flush + fsync); uma última linha partida é fechada com uma mudança de linha antes (o
	padrão de :func:`src.encaixe.previsoes.append_line`)."""
	from src.projeto.state import read_retry
	lead = ""
	if os.path.exists(fp) and os.path.getsize(fp) > 0:
		def last_byte():
			with open(fp, "rb") as f:
				f.seek(-1, os.SEEK_END)
				return f.read(1)
		if read_retry(last_byte) != b"\n":
			lead = "\n"
	txt = lead + json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"
	with open(fp, "a", encoding="utf-8", newline="\n") as f:
		f.write(txt)
		f.flush()
		os.fsync(f.fileno())


def respostas_ficheiro(fp: str) -> dict:
	"""Leitura tolerante de ``fp``: ``{respostas: {(item, versao): resposta}, notas: {item: texto}, linhas, partidas,
	invalidas}`` (a última linha de cada chave ganha; ``null`` apaga)."""
	out = {"respostas": {}, "notas": {}, "linhas": 0, "partidas": 0, "invalidas": 0}
	try:
		with open(fp, "rb") as f:
			data = f.read()
	except OSError:
		return out
	for raw in data.split(b"\n"):
		if not raw.strip():
			continue
		try:
			d = json.loads(raw)
		except ValueError:
			out["partidas"] += 1
			continue
		if not isinstance(d, dict) or d.get("formato") != FORMATO or not isinstance(d.get("item"), str):
			out["invalidas"] += 1
			continue
		out["linhas"] += 1
		v = d.get("versao")
		if v == "nota":
			n = d.get("nota")
			if isinstance(n, str) and n:
				out["notas"][d["item"]] = n
			else:
				out["notas"].pop(d["item"], None)
		elif v in RESPOSTAS:
			r = d.get("resposta")
			if r in RESPOSTAS[v]:
				out["respostas"][(d["item"], v)] = r
			elif r is None:
				out["respostas"].pop((d["item"], v), None)
			else:
				out["invalidas"] += 1
		else:
			out["invalidas"] += 1
	return out


def respostas(project) -> dict:
	return respostas_ficheiro(ficheiro(project))


def responder(project, item: str, versao: str, resposta=None, nota=None, amostra: Optional[dict] = None) -> dict:
	"""Grava a resposta (ou a nota, ``versao == "nota"``) de ``item``: valida contra a amostra e acrescenta uma linha a
	``validacao_juntas.jsonl``. Devolve ``{item, pid, versao, resposta | nota, anterior}`` com o valor que estava em vigor
	(o desfazer grava-o de volta). O chamador serializa as escritas (o servidor tem um lock próprio)."""
	am = amostra if amostra is not None else ler_amostra(project)
	if am is None:
		raise ValueError("não há amostra de validação neste projeto")
	if versao == "nota" and isinstance(nota, str):
		nota = nota.strip() or None
	it = validar(am, item, versao, resposta, nota)
	st = respostas(project)
	if versao == "nota":
		anterior = st["notas"].get(item)
		rec = {"formato": FORMATO, "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "item": item, "pid": it["pid"],
			   "versao": "nota", "nota": nota}
	else:
		anterior = st["respostas"].get((item, versao))
		rec = {"formato": FORMATO, "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "item": item, "pid": it["pid"],
			   "versao": versao, "resposta": resposta}
	_append_line(ficheiro(project), rec)
	out = {k: rec[k] for k in rec if k not in ("formato", "t")}
	out["anterior"] = anterior
	return out


def progresso(amostra: dict, st: dict) -> dict:
	"""``{n_itens, completos (A e B respondidos), respondidos_A, respondidos_B, primeira_sem_resposta, acabou}``."""
	its = (amostra or {}).get("itens", [])
	r = st["respostas"]
	comp = [it["item"] for it in its if (it["item"], "A") in r and (it["item"], "B") in r]
	falta = [it["item"] for it in its if it["item"] not in set(comp)]
	return {"n_itens": len(its), "completos": len(comp), "respondidos_A": sum(1 for it in its if (it["item"], "A") in r),
			"respondidos_B": sum(1 for it in its if (it["item"], "B") in r),
			"primeira_sem_resposta": falta[0] if falta else None, "acabou": bool(its) and not falta}


def avisos(project, amostra: dict) -> dict:
	"""``{pid: texto}`` das peças da amostra que já não estão colocadas na célula das imagens (as imagens ficaram
	desatualizadas)."""
	out = {}
	for pid, pc in (amostra or {}).get("pecas", {}).items():
		try:
			p = project.piece(pid)
		except Exception:            # StateError (peça desconhecida) ou outra: a imagem já não corresponde
			p = None
		if p is None:
			out[pid] = "Esta peça já não existe no projeto: a imagem é de antes."
		elif p.estado != "colocada" or not p.celula or list(p.celula) != list(pc.get("celula") or []):
			out[pid] = "Esta peça mudou de lugar depois de a imagem ser feita: a imagem é de antes."
	return out


def estado(project) -> dict:
	"""``GET /api/validacao_juntas``: a amostra (itens pela ordem de apresentação), as respostas em vigor por item, as
	notas, o progresso e os avisos. Sem amostra: ``{amostra: False}``."""
	am = ler_amostra(project)
	if am is None:
		return {"amostra": False, "itens": [], "progresso": progresso(None, {"respostas": {}})}
	st = respostas(project)
	av = avisos(project, am)
	itens = []
	for it in am["itens"]:
		pc = am["pecas"].get(it["pid"], {})
		itens.append({"item": it["item"], "ordem": it["ordem"], "pid": it["pid"], "celula": pc.get("celula"),
					  "A": st["respostas"].get((it["item"], "A")), "B": st["respostas"].get((it["item"], "B")),
					  "nota": st["notas"].get(it["item"]), "aviso": av.get(it["pid"])})
	return {"amostra": True, "itens": itens, "progresso": progresso(am, st), "respostas_validas": dict(RESPOSTAS),
			"nota_max": NOTA_MAX, "linhas_partidas": st["partidas"], "linhas_invalidas": st["invalidas"]}
