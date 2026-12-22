"""Votação dos recortes (2026-12-14, pedido do Tiago): no Diagnóstico › «Escolher recortes» cada peça aparece com
vários recortes, do mais suave ao mais agressivo, e o Tiago escolhe o mais parecido com a peça real (ou «Nenhum está
bom»). Os votos servem para afinar o corte automático; nenhum voto liga nada sozinho.

Os níveis (:data:`NIVEIS`) são variações do bloco ``calibration.desenho`` do perfil, desenhadas pelo mesmo caminho do
tabuleiro (:func:`src.desenho.render.piece_ready` sobre uma vista do projeto com esse bloco trocado):

* ``sombra``: a silhueta lida, com a sombra do scanner;
* ``leve``: o corte traçado só com o 1.º deslocamento (``corte_mm``);
* ``hoje``: o corte traçado inteiro (``corte_mm`` + ``corte_extra_mm``), sem corte pela cor;
* ``curvas``: ``hoje`` + o corte pela cor nas curvas dos encaixes e dos buracos (``corte_cor: formas``);
* ``tudo``: ``hoje`` + o corte pela cor em toda a volta (``corte_cor: tudo``).

Níveis que dão o mesmo desenho numa peça aparecem uma só vez (o voto fica com todos os níveis que esse desenho
representa). A ordem em que aparecem é baralhada por peça (determinista), para o voto ser pela imagem.

Ficheiros do projeto (fora do log e do git):

* ``recortes_voto/amostra.json``: ``{formato, criado, pecas: [pid, ...]}`` (:func:`gerar_amostra`: repartida pelas
  zonas da arte e pelas peças fora do tabuleiro; barata, sem desenhar nada);
* ``recortes_voto.jsonl``: só acrescentar, ``{formato, t, pid, voto, niveis, opcoes}`` com ``voto`` = o nível
  representante da opção escolhida, ``"nenhum"`` ou ``null`` (o desfazer); a última linha de cada peça ganha.

As peças com um report aberto do tipo «o recorte está mal» passam para a frente da ronda. Uma peça com contorno
manual do Tiago fica de fora (já é a verdade de terreno). Nada aqui toca no log, no índice nem no tabuleiro.
"""
import copy
import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from typing import Optional

import numpy as np

__all__ = ["FORMATO", "NIVEIS", "APRENDIDO", "N_EXTRA", "niveis", "NENHUM", "N_AMOSTRA", "pasta", "amostra_path", "ficheiro", "disponivel", "desenho_de",
		   "ler_amostra", "gerar_amostra", "alargar_amostra", "nova_ronda", "pecas", "opcoes", "votos", "votar", "estado", "resumo", "peca", "imagem", "forget"]

FORMATO = 1
NIVEIS = ("sombra", "leve", "hoje", "curvas", "tudo")      # do mais suave ao mais agressivo
APRENDIDO = "aprendido"                                     # o corte aprendido com os recortes manuais, quando há modelo
NENHUM = "nenhum"
N_AMOSTRA = 60
N_EXTRA = 30
N_RONDA = 40                                                # peças de uma ronda nova só das zonas fracas
RONDA_GANHA = 0.5                                           # zona fraca: o aprendido escolhido em menos do que isto ...
RONDA_MIN = 5                                               # ... com pelo menos estes votos             # peças novas que entram na ronda quando o corte aprendido passa a estar à escolha
LETRAS = "ABCDEF"
IGUAL_PX = 12            # dois níveis são o mesmo desenho quando diferem em menos píxeis do que isto (alfa > 127)
CACHE_N = 6              # peças com as opções em memória

_lock = threading.Lock()
_cache: "OrderedDict[tuple, list]" = OrderedDict()


def pasta(project) -> str:
	return project.p("recortes_voto")


def amostra_path(project) -> str:
	return os.path.join(pasta(project), "amostra.json")


def ficheiro(project) -> str:
	return project.p("recortes_voto.jsonl")


def _desenho(project) -> dict:
	cal = getattr(project.profile, "calibration", None) or {}
	return dict(cal.get("desenho") or {})


def disponivel(project) -> bool:
	"""Os níveis são variações do corte traçado: sem ``calibration.desenho.corte_mm`` no perfil não há o que comparar."""
	from src.desenho import sombra as SOMBRA
	return SOMBRA.corte_mm(project) is not None


def niveis(project) -> tuple:
	"""Os níveis à escolha: :data:`NIVEIS` e, com o modelo treinado, :data:`APRENDIDO` (2026-12-14: o corte aprendido
	com os recortes manuais do Tiago, :mod:`src.desenho.recorte_aprendido`)."""
	from src.desenho import recorte_aprendido as APR
	return NIVEIS + ((APRENDIDO,) if APR.pronto(project) else ())


def desenho_de(project, nivel: str) -> dict:
	"""O bloco ``calibration.desenho`` do nível (o do perfil com as chaves do corte trocadas)."""
	if nivel not in NIVEIS and nivel != APRENDIDO:
		raise ValueError(f"nível desconhecido: {nivel}")
	d = _desenho(project)
	d.pop("corte_cor", None)
	d.pop("face", None)
	d.pop("aprendido", None)
	if nivel == APRENDIDO:
		d["aprendido"] = True
	d["sem_sombra"] = nivel != "sombra"
	if nivel == "leve":
		d.pop("corte_extra_mm", None)
	elif nivel in ("curvas", "tudo"):
		d["corte_cor"] = "formas" if nivel == "curvas" else "tudo"
	return d


class _Vista:
	"""O projeto com outro ``calibration.desenho`` (só leitura: tudo o resto é o projeto)."""

	def __init__(self, project, desenho: dict):
		self._pr = project
		prof = copy.copy(project.profile)
		cal = dict(getattr(prof, "calibration", None) or {})
		cal["desenho"] = desenho
		prof.calibration = cal
		self.profile = prof

	def __getattr__(self, k):
		return getattr(self._pr, k)


def ler_amostra(project) -> Optional[dict]:
	try:
		with open(amostra_path(project), encoding="utf-8") as f:
			d = json.load(f)
	except (OSError, ValueError):
		return None
	if not isinstance(d, dict) or not isinstance(d.get("pecas"), list):
		return None
	return d


def _candidata(project, pid: str) -> bool:
	from src.desenho import render as R
	p = project.pieces.get(pid)
	return bool(p is not None and p.bbox and p.estado != "descartada" and not R.has_aresta(project, pid))


def _ordem(pid: str, sal: str = "") -> str:
	return hashlib.sha1(f"{sal}{pid}".encode("utf-8")).hexdigest()


def _zona(project, pid: str) -> str:
	"""A zona da arte de uma peça no tabuleiro; ``fora`` para as que não estão lá."""
	p = project.pieces.get(pid)
	if p is not None and p.estado == "colocada" and p.celula is not None:
		return project.profile.zone_of(*p.celula) or "tabuleiro"
	return "fora"


def _escolher(project, n: int, fora=(), zonas=None) -> list:
	"""``n`` peças sem contorno manual (nenhuma de ``fora``; só das ``zonas`` dadas, quando dadas), repartidas por
	igual pelas zonas da arte (peças no tabuleiro) e pelas peças fora dele, numa ordem fixa (hash do id) e intercaladas."""
	fora = set(fora)
	grupos: dict = {}
	for pid in sorted(project.pieces):
		if pid in fora or not _candidata(project, pid):
			continue
		z = _zona(project, pid)
		if zonas is not None and z not in zonas:
			continue
		grupos.setdefault(z, []).append(pid)
	for g in grupos.values():
		g.sort(key=_ordem)
	escolha = []
	nomes = sorted(grupos)
	i = 0
	while len(escolha) < n and any(grupos[z] for z in nomes):
		z = nomes[i % len(nomes)]
		if grupos[z]:
			escolha.append(grupos[z].pop(0))
		i += 1
	return escolha


def gerar_amostra(project, n: int = N_AMOSTRA) -> dict:
	"""Escolhe ``n`` peças (:func:`_escolher`) e grava a amostra. Não desenha nada."""
	return _gravar_amostra(project, {"formato": FORMATO, "criado": time.strftime("%Y-%m-%dT%H:%M:%S"),
									 "pecas": _escolher(project, n)})


def alargar_amostra(project, n: int = N_EXTRA) -> Optional[dict]:
	"""Quando o corte aprendido passa a estar à escolha: junta ``n`` peças novas à amostra, uma só vez (marca
	``aprendido`` na amostra). None sem amostra, sem modelo, ou se já foi alargada."""
	am = ler_amostra(project)
	if am is None or am.get("aprendido") or APRENDIDO not in niveis(project):
		return None
	usadas = set(x for x in am["pecas"] if isinstance(x, str)) | set(votos(project))
	am = dict(am, pecas=list(am["pecas"]) + _escolher(project, n, usadas), aprendido=time.strftime("%Y-%m-%dT%H:%M:%S"))
	return _gravar_amostra(project, am)


def zonas_fracas(project) -> dict:
	"""``{zona: (votos no aprendido, votos)}`` das zonas onde, nos votos em vigor da ronda, o corte aprendido foi
	escolhido em menos de :data:`RONDA_GANHA` das peças (com pelo menos :data:`RONDA_MIN` votos)."""
	am = ler_amostra(project) or {}
	conta: dict = {}
	for pid, v in votos(project).items():
		if _antigo(v, am) or pid not in project.pieces:
			continue
		c = conta.setdefault(_zona(project, pid), [0, 0])
		c[1] += 1
		c[0] += int(APRENDIDO in (v["niveis"] or [v["voto"]]))
	return {z: (a, n) for z, (a, n) in conta.items() if n >= RONDA_MIN and a < RONDA_GANHA * n}


def nova_ronda(project, n: int = N_RONDA) -> Optional[dict]:
	"""O modelo do corte aprendido mudou (re-treino): a 1.ª vez alarga a amostra (:func:`alargar_amostra`); depois,
	uma ronda nova só com peças das zonas onde o aprendido perdeu (:func:`zonas_fracas`): as da ronda anterior nessas
	zonas que continuam sem recorte manual e peças novas das mesmas zonas, até ``n``. Os votos das rondas anteriores
	ficam no ficheiro e deixam de contar (``ronda`` na amostra e em cada voto). Sem zona fraca a ronda fica como está.
	None quando não há nada a fazer."""
	from src.desenho import recorte_aprendido as APR
	am = ler_amostra(project)
	if am is None or APRENDIDO not in niveis(project):
		return None
	mid = APR.ident(project)
	if not am.get("aprendido"):
		am = alargar_amostra(project)
		return None if am is None else _gravar_amostra(project, dict(am, modelo=mid))
	if am.get("modelo") == mid:
		return None
	fracas = zonas_fracas(project)
	if not fracas:
		return _gravar_amostra(project, dict(am, modelo=mid))
	antes = [x for x in am["pecas"] if isinstance(x, str)]
	fica = [x for x in antes if _candidata(project, x) and _zona(project, x) in fracas]
	novas = _escolher(project, max(0, n - len(fica)), set(antes) | set(votos(project)), zonas=set(fracas))
	return _gravar_amostra(project, dict(am, pecas=fica + novas, modelo=mid, ronda=_ronda(am) + 1,
										 zonas={z: list(c) for z, c in sorted(fracas.items())},
										 aprendido=time.strftime("%Y-%m-%dT%H:%M:%S")))


def _ronda(d) -> int:
	return int((d or {}).get("ronda") or 1)


def _gravar_amostra(project, d: dict) -> dict:
	os.makedirs(pasta(project), exist_ok=True)
	from src.projeto.state import write_atomic

	def w(tmp):
		with open(tmp, "w", encoding="utf-8") as f:
			json.dump(d, f, ensure_ascii=False, indent=1)
	write_atomic(amostra_path(project), w)
	return d


def _reportadas(project) -> list:
	"""Peças com um report aberto «o recorte está mal» (as mais recentes primeiro), ainda candidatas."""
	try:
		from src.projeto import reports as RP
		reps = RP.read_reports(project)
	except Exception:
		return []
	out = []
	for r in reversed(reps):
		pid = r.get("piece")
		if r.get("estado") == "aberto" and r.get("tipo") == "mal_lida" and isinstance(pid, str) and pid not in out \
				and _candidata(project, pid):
			out.append(pid)
	return out


def pecas(project) -> list:
	"""``[(pid, reportada)]`` da ronda: as reportadas à frente, depois a amostra (sem repetir, só as ainda candidatas)."""
	am = ler_amostra(project)
	if am is None:
		return []
	rep = _reportadas(project)
	out = [(pid, True) for pid in rep]
	out += [(pid, False) for pid in am["pecas"] if isinstance(pid, str) and pid not in rep and _candidata(project, pid)]
	return out


def _key(project, pid: str) -> tuple:
	from src.desenho import render as R
	from src.desenho import recorte_aprendido as APR
	return (os.path.abspath(project.path), pid, repr(R.piece_asset_sig(project, pid)),
			json.dumps(_desenho(project), sort_keys=True), APR.ident(project))


def forget() -> None:
	with _lock:
		_cache.clear()


def opcoes(project, pid: str) -> list:
	"""As opções de ``pid``: ``[{letra, niveis: [...], rgba}]``, uma por desenho diferente, na ordem baralhada da peça.
	``niveis`` = os níveis que dão esse desenho (o 1.º é o representante, o mais suave). ``[]`` sem imagem ou sem corte
	traçado no perfil."""
	from src.desenho import render as R
	if not disponivel(project) or not _candidata(project, pid):
		return []
	k = _key(project, pid)
	with _lock:
		if k in _cache:
			_cache.move_to_end(k)
			return _cache[k]
	distintas = []
	for nv in niveis(project):
		rd = R.piece_ready(_Vista(project, desenho_de(project, nv)), pid)
		if rd is None:
			return []
		rgba = rd[0]
		a = rgba[..., 3] > 127
		for o in distintas:
			if o["a"].shape == a.shape and int(np.count_nonzero(o["a"] ^ a)) < IGUAL_PX:
				o["niveis"].append(nv)
				break
		else:
			distintas.append({"niveis": [nv], "rgba": rgba, "a": a})
	distintas.sort(key=lambda o: _ordem(pid, o["niveis"][0]))
	out = [{"letra": LETRAS[i], "niveis": o["niveis"], "rgba": o["rgba"]} for i, o in enumerate(distintas)]
	with _lock:
		_cache[k] = out
		while len(_cache) > CACHE_N:
			_cache.popitem(last=False)
	return out


def votos(project) -> dict:
	"""``{pid: {voto, niveis, opcoes, t}}`` em vigor (a última linha ganha; ``voto`` null apaga); linhas partidas saltadas."""
	out = {}
	try:
		with open(ficheiro(project), "rb") as f:
			data = f.read()
	except OSError:
		return out
	for raw in data.split(b"\n"):
		if not raw.strip():
			continue
		try:
			d = json.loads(raw)
		except ValueError:
			continue
		if not isinstance(d, dict) or d.get("formato") != FORMATO or not isinstance(d.get("pid"), str):
			continue
		v = d.get("voto")
		if v in NIVEIS or v in (APRENDIDO, NENHUM):
			out[d["pid"]] = {"voto": v, "niveis": d.get("niveis") or [], "opcoes": d.get("opcoes") or [], "t": d.get("t"),
							 "ronda": _ronda(d)}
		elif v is None:
			out.pop(d["pid"], None)
	return out


def votar(project, pid: str, voto) -> dict:
	"""Grava o voto de ``pid`` (da ronda): ``voto`` = a letra de uma opção, um nível, ``"nenhum"`` ou None (apagar).
	Devolve ``{pid, voto, anterior}`` (níveis, não letras). O chamador serializa as escritas."""
	if pid not in {x for x, _ in pecas(project)}:
		raise ValueError("peça fora da ronda de recortes")
	ops = opcoes(project, pid)
	escolhida = None
	if voto is not None and voto != NENHUM:
		escolhida = next((o for o in ops if voto == o["letra"] or voto in o["niveis"]), None)
		if escolhida is None:
			raise ValueError("voto deve ser uma das opções da peça, «nenhum» ou vazio")
		voto = escolhida["niveis"][0]
	anterior = (votos(project).get(pid) or {}).get("voto")
	from src.interface.validacao import _append_line
	_append_line(ficheiro(project), {"formato": FORMATO, "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": pid, "voto": voto,
									  "niveis": [] if escolhida is None else list(escolhida["niveis"]),
									  "opcoes": [list(o["niveis"]) for o in ops], "ronda": _ronda(ler_amostra(project))})
	return {"pid": pid, "voto": voto, "anterior": anterior}


def resumo(project) -> dict:
	"""Os votos em vigor por nível: ``{n, nenhum, niveis: {nivel: {votos, mostrado}}}``. Um voto conta para todos os
	níveis que o desenho escolhido representa; ``mostrado`` = em quantas peças votadas esse nível estava à escolha."""
	st = votos(project)
	niv = {nv: {"votos": 0, "mostrado": 0} for nv in niveis(project)}
	nenhum = 0
	for v in st.values():
		for grupo in v["opcoes"]:
			for nv in grupo:
				if nv in niv:
					niv[nv]["mostrado"] += 1
		if v["voto"] == NENHUM:
			nenhum += 1
			continue
		for nv in (v["niveis"] or [v["voto"]]):
			if nv in niv:
				niv[nv]["votos"] += 1
	return {"n": len(st), "nenhum": nenhum, "niveis": niv}


def _antigo(v, am=None) -> bool:
	"""Um voto dado quando o corte aprendido ainda não estava à escolha, ou numa ronda anterior
	(``ronda`` na amostra): a peça volta a votar-se (o voto antigo fica no ficheiro, é o par da comparação)."""
	if not v:
		return False
	if not any(APRENDIDO in g for g in (v.get("opcoes") or [])):
		return True
	return _ronda(v) != _ronda(am)


def estado(project) -> dict:
	"""``GET /api/recortes_voto``: a ronda (peça, saco · nº, voto em letra quando as opções já são conhecidas) e o
	progresso. Sem corte traçado no perfil: ``{amostra: False, motivo}``. Sem amostra: ``{amostra: False}``."""
	from src.desenho import render as R
	from src.desenho import recorte_aprendido as APR
	if not disponivel(project):
		return {"amostra": False, "motivo": "sem_corte"}
	if APR.a_treinar(project):
		return {"amostra": False, "motivo": "a_aprender"}
	ps = pecas(project)
	am = ler_amostra(project)
	if am is None:
		return {"amostra": False}
	st = votos(project)
	com_apr = APRENDIDO in niveis(project)
	itens = []
	for pid, rep in ps:
		p = project.pieces.get(pid)
		v = None if (com_apr and _antigo(st.get(pid), am)) else (st.get(pid) or {}).get("voto")
		itens.append({"pid": pid, "lote": p.lote, "n_no_lote": p.n_no_lote,
					  "celula": None if p.celula is None or p.estado != "colocada" else list(p.celula),
					  "reportada": rep, "voto": v})
	feitas = sum(1 for it in itens if it["voto"] is not None)
	falta = next((it["pid"] for it in itens if it["voto"] is None), None)
	return {"amostra": True, "itens": itens, "resumo": resumo(project),
			"progresso": {"n": len(itens), "feitas": feitas, "primeira_sem_voto": falta,
						  "acabou": bool(itens) and falta is None}}


def peca(project, pid: str) -> dict:
	"""``GET /api/recortes_voto/{pid}``: as opções da peça (letras, sem dizer os níveis) e a letra votada."""
	ops = opcoes(project, pid)
	vv = votos(project).get(pid)
	v = None if (APRENDIDO in niveis(project) and _antigo(vv, ler_amostra(project))) else (vv or {}).get("voto")
	letra = NENHUM if v == NENHUM else next((o["letra"] for o in ops if v in o["niveis"]), None)
	return {"pid": pid, "opcoes": [o["letra"] for o in ops], "voto": letra}


def imagem(project, pid: str, letra: str, alvo_px: int = 900) -> bytes:
	"""JPEG da opção ``letra``: à esquerda o scan com o corte (laranja), à direita a peça recortada sobre uma cor que
	não existe no puzzle (para se ver tanto o preto que fica como a cor que falta)."""
	from src.interface import validacao_recortes as VR
	o = next((o for o in opcoes(project, pid) if o["letra"] == letra), None)
	if o is None:
		raise ValueError(f"{pid}: sem a opção {letra}")
	return VR.imagem_de(project, pid, o["rgba"], alvo_px=alvo_px, fundo=(200, 70, 200))



def _main(argv=None) -> int:
	import argparse
	from src.projeto.state import Project
	ap = argparse.ArgumentParser(description="Votação dos recortes: amostra e resumo dos votos.")
	ap.add_argument("--project", required=True)
	ap.add_argument("--gerar", action="store_true", help="grava uma amostra nova")
	ap.add_argument("-n", type=int, default=N_AMOSTRA)
	a = ap.parse_args(argv)
	pr = Project.open(a.project)
	if a.gerar:
		print(f"amostra: {len(gerar_amostra(pr, a.n)['pecas'])} peças")
	r = resumo(pr)
	print(f"votos: {r['n']} (nenhum está bom: {r['nenhum']})")
	for nv in niveis(pr):
		x = r["niveis"][nv]
		print(f"  {nv:8s} {x['votos']:3d} / {x['mostrado']:3d}")
	return 0


if __name__ == "__main__":
	raise SystemExit(_main())
