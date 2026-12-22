"""Ecrã «Montar» da GUI nova (ESPEC §4.1–§4.3, §8.2–§8.4): a fila «próxima peça», as palavras de confiança e os
traços do «Porquê esta peça?». Puro: recebe as entradas de ``/api/fetch`` (gémeas, borda, pares, posições
conhecidas) e as sugestões ``alta`` do molde do buraco (``Gui.alta_json``), o log e o perfil; não lê ficheiros.

Regras (decididas pelo Tiago em 2026-11-11, ESPEC §8):

* **Fila (§8.2).** Primeiro as peças com vizinha montada (``grupo == 'coloca_agora'``) e ainda soltas. Começa pelo saco
  ``saco_atual`` (o que o browser está a esgotar) enquanto tiver peças; senão pelo saco do último scan importado;
  senão pelo saco com mais «quase certo». Os outros sacos seguem por nº de «quase certo», depois nº de peças, depois
  número do saco. Dentro do saco: «quase certo» primeiro, depois gémea/borda/fundida, par, posição guardada e molde
  do buraco, e por fim a ``ordem`` da consulta. «Saltar» é do browser (só na sessão).
* **«Guardar à parte» (F1c, Tiago 2026-11-14).** Depois de esgotadas as «coloca agora», as propostas com peça sem
  vizinha montada (``grupo == 'guarda_posicao'``: gémea, borda ou par) entram na fila como cartões ``tipo ==
  'guardar'``: sempre «a confirmar por ti», sem «Encaixa» (não há vizinha para verificar), com «Guardei à parte»
  (``position_known``) e «Não é esta» (``reject``). Uma peça que já está na fila como «coloca agora» não volta como
  «guardar». O ecrã vazio diz o que ficou de fora (:func:`resumo`).
* **«quase certo» (§8.3).** Só com a decisão do motor ``aceite`` / ``colocavel`` / ``alta``, sem encaixe
  incompatível nem traço a falhar, e com o histórico físico da origem × zona com n >= :data:`QUASE_CERTO_N` decisões e limite inferior
  de Wilson 95 % >= :data:`QUASE_CERTO_WILSON`. Decisões desfeitas não contam (:func:`src.projeto.state.undone_decisions`).
  Tudo o resto é «a confirmar por ti». Um cartão fundido (gémea + buraco) é «quase certo» se uma das duas origens
  o for.
* **Traços (§8.4).** 3 = passa com folga, 2 = passa, 1 = falha, 0 = não testado («não verificado»). Folga =
  metade do limite (forma: ``d1 <= t95 / 2`` ou custo do encaixe ``<= t_abs / 2``; imagem: ``ΔE <= p90 / 2``) ou
  margem >= 2 × ``margin_min``. Estes fatores (½ e 2×) são do ecrã, não calibrados: só mudam 2 ↔ 3 traços.
* **Grupos (F4b, ronda 2026-12-01).** Uma peça de um grupo nunca aparece sozinha (está ``em_seccao``). Quando o
  programa tem lugar para o grupo (uma peça dele ganhou um buraco ``alta`` / ``uma_vizinha`` e a âncora que isso dá
  passa a validação do «Fixar»; peças do grupo já colocadas à mão; ou o lugar provável com pelo menos uma vizinha
  montada), o cartão ``tipo == 'grupo'`` propõe o grupo inteiro nesse lugar e rotação. Vêm primeiro na fila (os grupos
  estão na mesa: não há saco a ir buscar). «Encaixa» = o «Fixar» do grupo; «Não encaixa» = rejeição do par grupo ×
  lugar. A origem ``grupo`` conta à parte no histórico e no «quase certo».
"""

from __future__ import annotations

import math
from typing import Optional

__all__ = ["QUASE_CERTO_N", "QUASE_CERTO_WILSON", "PENDING_STATES", "GUARDAR_STATES", "track_record", "confidence",
		   "tracos", "fila", "resumo", "progress", "verificacoes", "RMS_FOLGA_MM"]

QUASE_CERTO_N = 10                  # §8.3: decisões físicas mínimas por origem × zona
QUASE_CERTO_WILSON = 0.80           # §8.3: limite inferior de Wilson 95 % mínimo
FOLGA_LIMITE = 0.5                  # «passa com folga»: valor <= FOLGA_LIMITE × limite (forma, encaixe, imagem)
FOLGA_MARGEM = 2.0                  # «passa com folga»: margem >= FOLGA_MARGEM × margin_min
PENDING_STATES = ("solta", "emparelhada", "posicao_conhecida")
GUARDAR_STATES = ("solta", "emparelhada")    # «Guardar à parte»: uma peça já guardada (posicao_conhecida) não volta
_GOOD = ("aceite", "colocavel", "alta")
_KIND_ORDER = {"gemea": 0, "fundida": 0, "borda": 0, "imagem": 0, "par": 1, "guardada": 2, "buraco": 3, "grupo": 0}
_GUARDAR_ORIGINS = ("gemeo", "borda", "par", "imagem")
_TWIN_LIKE = ("gemeo", "borda", "imagem")     # origins whose answers are ``twin_confirmed`` / ``twin_rejected`` events


def _wilson_lo(k: int, n: int, z: float = 1.96) -> float:
	if n <= 0:
		return 0.0
	p = k / n
	d = 1 + z * z / n
	c = (p + z * z / (2 * n)) / d
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
	return max(0.0, c - h)


def _zone(profile, cell) -> Optional[str]:
	if profile is None or not cell:
		return None
	try:
		return profile.zone_of(int(cell[0]), int(cell[1]))
	except (ValueError, TypeError):
		return None


def track_record(events: list, profile) -> dict:
	"""Decisões físicas por ``(origem, zona)``: ``{(origem, zona): {n, acertos, falhas, wilson_lo}}``.

	Gémea / borda / imagem: ``twin_confirmed`` / ``twin_rejected`` (pela ``origin`` do evento). Buraco: só as decisões das
	sugestões ``alta`` de rank 1 (as que chegam ao Montar; as mesmas do contador de :func:`src.encaixe.fit.alta_counter`).
	Par: ``pair_confirmed`` / ``pair_rejected`` (sem célula: zona None). Grupo (F4b): ``section_anchored`` com
	``anchor.origem == 'grupo'`` (o «Encaixa» de um cartão de grupo; zona da ``anchor.celula``) e ``hole_rejected`` com
	``origin == 'grupo'``. Decisões desfeitas não contam."""
	from src.projeto.state import undone_decisions
	gone = undone_decisions(events)
	acc: dict = {}

	def add(key, ok):
		r = acc.setdefault(key, {"n": 0, "acertos": 0, "falhas": 0})
		r["n"] += 1
		r["acertos" if ok else "falhas"] += 1

	for i, e in enumerate(events):
		if i in gone:
			continue
		a = e.get("action")
		if a in ("twin_confirmed", "twin_rejected") and e.get("origin") in _TWIN_LIKE:
			add((e["origin"], _zone(profile, e.get("cell"))), a == "twin_confirmed")
		elif a in ("hole_confirmed", "hole_rejected") and e.get("origin") == "buraco":
			if e.get("confianca") == "alta" and e.get("rank") is not None and int(e["rank"]) == 1:
				add(("buraco", _zone(profile, e.get("cell"))), a == "hole_confirmed")
		elif a in ("pair_confirmed", "pair_rejected"):
			add(("par", None), a == "pair_confirmed")
		elif a == "section_anchored" and (e.get("anchor") or {}).get("origem") == "grupo":
			add(("grupo", _zone(profile, (e.get("anchor") or {}).get("celula"))), True)
		elif a == "hole_rejected" and e.get("origin") == "grupo":
			add(("grupo", _zone(profile, e.get("cell"))), False)
	for r in acc.values():
		r["wilson_lo"] = round(_wilson_lo(r["acertos"], r["n"]), 4)
	return acc


def _record_ok(record: dict, origin: str, zone) -> bool:
	r = record.get((origin, zone))
	return bool(r and r["n"] >= QUASE_CERTO_N and r["wilson_lo"] >= QUASE_CERTO_WILSON)


def confidence(item: dict, record: dict, profile=None) -> str:
	"""``'quase_certo'`` ou ``'a_confirmar'`` (§8.3) para um item da fila (ver :func:`fila`). Um item com um traço
	que falha (``item['tracos']``, ver :func:`tracos`) nunca é «quase certo»."""
	if item["tipo"] == "guardar":
		return "a_confirmar"          # sem vizinha montada o encaixe não se verifica: nunca «quase certo» (F1c)
	zone = _zone(profile, item.get("cell"))
	enc = (item.get("encaixe") or {}).get("estado")
	if enc == "incompativel" or any(t.get("estado") == "falha" for t in item.get("tracos") or []):
		return "a_confirmar"
	sources = []
	if item["tipo"] == "grupo":
		sources.append(("grupo", item.get("decision")))
	if item["tipo"] in ("gemea", "borda", "fundida", "par", "imagem"):
		sources.append((item.get("origin"), item.get("decision")))
	if item["tipo"] == "buraco":
		sources.append(("buraco", item.get("decision") or "alta"))     # «uma_vizinha» não está em _GOOD: a confirmar
	elif item["tipo"] == "fundida":
		sources.append(("buraco", "alta"))
	for org, dec in sources:
		if dec in _GOOD and _record_ok(record, org, zone if org != "par" else None):
			return "quase_certo"
	return "a_confirmar"


def _trace(chave: str, n: int, frase: str, estado: str) -> dict:
	return {"chave": chave, "tracos": n, "estado": estado, "frase": frase}


_FRASES = {
	"forma": {3: "A forma bate. O recorte é quase igual ao do lugar.", 2: "A forma passa, mas sem folga.",
			  1: "A forma não bate bem com o lugar.", 0: "Forma: não verificado."},
	"imagem": {3: "A imagem é parecida. As cores continuam as do lugar.", 2: "A imagem passa, mas sem folga.",
			   1: "A imagem não bate com o lugar.", 0: "Imagem: não verificado."},
	"distancia": {3: "Não há outra parecida. A segunda melhor fica bem atrás.", 2: "A segunda melhor fica atrás, mas perto.",
				  1: "Há outra quase tão parecida.", 0: "Segunda candidata: não verificado."},
}
# a piece found by its picture among all the free places (origin ``imagem``, src.imagem.localizar)
_FRASES_IMAGEM = {
	"imagem": {3: "O desenho desta peça só existe neste sítio.", 2: "O desenho desta peça bate com este sítio."},
	"distancia": {3: "Nenhum outro lugar livre tem um desenho parecido.", 2: "O segundo lugar mais parecido fica atrás, mas perto."},
}
_ESTADO = {3: "folga", 2: "passa", 1: "falha", 0: "nao_testado"}


def _level(v, limit) -> int:
	if v is None or limit is None or not math.isfinite(float(v)) or not limit:
		return 0
	v = float(v)
	if v <= FOLGA_LIMITE * float(limit):
		return 3
	return 2 if v <= float(limit) else 1


def _margin_level(m, mmin) -> int:
	if m is None or mmin is None:
		return 0
	m = float(m)
	if not math.isfinite(m) or m >= FOLGA_MARGEM * float(mmin):
		return 3
	return 2 if m >= float(mmin) else 1


def tracos(item: dict, profile=None) -> list:
	"""Os 3 traços do «Porquê esta peça?» (§4.3, §8.4): forma, imagem, distância para a 2.ª candidata."""
	if item["tipo"] == "guardar":
		return tracos(dict(item, tipo=item.get("tipo_base") or "gemea"), profile)
	cal = (getattr(profile, "calibration", None) or {}) if profile is not None else {}
	t95 = (cal.get("silhueta_silhueta") or {}).get("t95")
	t_abs = (cal.get("buraco") or {}).get("t_abs")
	mmin = cal.get("margin_min", 1.5)
	if isinstance(mmin, dict):
		mmin = mmin.get("valor", 1.5)
	tipo = item["tipo"]
	enc = item.get("encaixe") or {}
	hole = item.get("hole") or {}
	forma = 0
	if tipo in ("gemea", "borda", "fundida", "par", "imagem"):
		forma = _level(item.get("d1_mm"), t95)
	if tipo in ("buraco", "fundida", "grupo"):
		f2 = _level(hole.get("J"), hole.get("t_abs") or t_abs)
		forma = f2 if not forma else (min(forma, f2) if f2 else forma)
	if enc.get("estado") == "ok":
		f2 = _level(enc.get("J"), enc.get("t_abs") or t_abs)
		forma = f2 if not forma else (min(forma, f2) if f2 else forma)
	elif enc.get("estado") == "duvida":
		forma = min(forma or 2, 2)            # the sides fit, the colour across the cut does not say so
	elif enc.get("estado") == "incompativel":
		forma = 1
	imagem = 0
	zone = _zone(profile, item.get("cell"))
	p90 = None
	if zone is not None and profile is not None:
		try:
			p90 = (profile.zones().get(zone) or {}).get("dE_p90")
		except AttributeError:
			p90 = None
	if tipo in ("gemea", "borda", "fundida") and item.get("dE") is not None and p90:
		imagem = _level(item.get("dE"), p90)
	if tipo in ("gemea", "borda", "fundida") and item.get("imagem"):
		imagem = {"confirma": 3, "duvida": 2}.get(item["imagem"], 1)      # what the twin decision read (src.encaixe.twin.image_verdict)
	by_picture = tipo == "imagem" or (tipo == "fundida" and item.get("origin") == "imagem")
	if by_picture:
		# the picture chose the place among all the free ones (src.imagem.localizar): its margin is both the evidence and the distance
		imagem = dist = 3 if item.get("decision") == "aceite" or item.get("gemea_decision") == "aceite" else 2
		if item.get("forma") == "confirma":
			forma = max(forma, 3) if enc.get("estado") != "incompativel" else forma
	elif tipo == "buraco" or (tipo == "grupo" and hole.get("margem") is not None):
		dist = _margin_level(hole.get("margem"), mmin)
	elif tipo == "guardada":
		dist = 0
	else:
		dist = _margin_level(item.get("margin"), mmin)
		if item.get("margin") is None and item.get("candidata_unica"):
			dist = 3                      # compared with every loose piece: no other passes shape and image
		if tipo == "fundida":
			d2 = _margin_level(hole.get("margem"), mmin)
			dist = max(dist, d2)
	out = []
	for k, n in (("forma", forma), ("imagem", imagem), ("distancia", dist)):
		out.append(_trace(k, n, (_FRASES_IMAGEM.get(k) or {}).get(n) or _FRASES[k][n] if by_picture else _FRASES[k][n], _ESTADO[n]))
	if imagem == 0 and tipo in ("gemea", "borda", "fundida") and item.get("dE") is not None and not p90:
		out[1]["frase"] = "Imagem: não verificado (nesta zona a imagem ainda não decide)."
	return out


_FRASES_V = {
	"borda": {3: "O lado liso fica virado para fora do puzzle.", 1: "O lado liso não fica virado para fora: roda a peça.",
			  0: "Lado liso: não verificado."},
	"forma": {3: "A forma encaixa nas peças ao lado.", 2: "A forma passa, mas um lado fica justo.",
			  1: "A forma não encaixa numa das peças ao lado.", 0: "Forma: não verificado."},
	"imagem": {3: "A imagem continua a das peças ao lado.", 2: "A imagem passa, mas sem folga.",
			   1: "A imagem não bate com as peças ao lado.", 0: "Imagem: não verificado."},
}
RMS_FOLGA_MM = 1.1      # «forma com folga»: o pior lado com RMS do perfil <= isto (= fit.RMS_SCALE, a mediana das adjacências verdadeiras)


def verificacoes(enc: Optional[dict], borda: Optional[dict], t_abs=None) -> list:
	"""As 3 verificações de «Pôr uma peça à mão» (ESPEC §4.6, §8.4; F2) em palavras e traços: ``borda`` (só num lugar de
	borda), ``forma`` e ``imagem`` com as peças montadas ao lado.

	``enc``: :func:`src.encaixe.query.fit_check` na rotação escolhida; ``borda``: ``{necessaria, ok}`` (``ok`` None = rotação sem
	lados alinhados). Regras (decididas na F2, ``privado/decisoes.md``): a **forma** falha (1) se um lado é impossível (tipo
	T↔T / B↔B ou corda acima do corte), passa com folga (3) se o pior lado tem RMS do perfil <= :data:`RMS_FOLGA_MM`, senão
	passa (2); a **imagem** é o custo conjunto do molde (tiras de imagem + forma) contra ``t_abs`` (o único limiar
	calibrado: 3 = <= metade, 2 = <= ``t_abs``, 1 = acima); sem peças ao lado (ou sem tira de imagem) dizem «não
	verificado» (0), como no «Porquê» (§8.4). O lado liso verifica-se sempre pela classe e pela rotação."""
	out = []
	if borda and borda.get("necessaria"):
		ok = borda.get("ok")
		n = 0 if ok is None else (3 if ok else 1)
		out.append(_trace("borda", n, _FRASES_V["borda"][n], _ESTADO[n]))
	enc = enc or {}
	lados = enc.get("lados") or []
	imposs = [r for r in lados if not r.get("comp") or r.get("hard")]
	sem_viz = enc.get("estado") == "nao_testado" and not lados
	if sem_viz:
		forma = 0
	elif imposs:
		forma = 1
	else:
		worst = max((float(r["rms"]) for r in lados if r.get("rms") is not None), default=None)
		forma = 0 if worst is None else (3 if worst <= RMS_FOLGA_MM else 2)
	J = enc.get("J")
	imagem = 0 if (sem_viz or imposs or J is None or enc.get("estado") == "nao_testado") else _level(J, t_abs)
	f = _trace("forma", forma, _FRASES_V["forma"][forma], _ESTADO[forma])
	i = _trace("imagem", imagem, _FRASES_V["imagem"][imagem], _ESTADO[imagem])
	if sem_viz:
		f["frase"] = "Forma: não verificado (ainda sem peças ao lado)."
		i["frase"] = "Imagem: não verificado (ainda sem peças ao lado)."
	elif imagem == 0 and imposs:
		i["frase"] = "Imagem: não verificado (a forma não encaixa)."
	elif imagem == 0 and forma:
		i["frase"] = "Imagem: não verificado (sem imagem nas bordas)."
	return out + [f, i]


def _kind(e: dict) -> str:
	org = e.get("origin")
	if org == "buraco":
		return "buraco"
	if org == "par":
		return "par"
	if org == "posicao_conhecida":
		return "guardada"
	if org == "borda":
		return "borda"
	if org == "imagem":
		return "imagem"
	return "gemea"


def _kind_rank(it: dict) -> int:
	"""Ordem do tipo dentro do saco (:data:`_KIND_ORDER`); o buraco de 1 vizinha fica depois do buraco «alta»."""
	k = _KIND_ORDER.get(it["tipo"], 9)
	return k + 1 if it["tipo"] == "buraco" and it.get("decision") == "uma_vizinha" else k


def _actions(item: dict) -> tuple:
	"""(encaixa, nao_encaixa): ``{url, body}`` dos pedidos que o botão faz (o servidor diz qual)."""
	pid, cell = item["piece"], item["cell"]
	l, c = int(cell[0]), int(cell[1])
	if item["tipo"] == "grupo":
		a, gid = item["anchor"], item["gid"]
		body = {"l0": a["l0"], "c0": a["c0"], "rot": a["rot"], "origem": "grupo", "piece": pid, "cell": [l, c],
				"regra": item.get("decision")}
		return ({"url": f"/api/grupos/{gid}/fixar", "body": body}, {"url": f"/api/grupos/{gid}/rejeitar", "body": body})
	if item["tipo"] == "guardar":
		return None, {"url": "/api/confirm", "body": {"acao": "reject", "piece": pid}}
	if item["tipo"] == "fundida":
		return ({"url": f"/api/holes/{l}/{c}/confirmar", "body": {"piece": pid, "gemea": True}},
				{"url": f"/api/holes/{l}/{c}/rejeitar", "body": {"piece": pid, "gemea": True}})
	if item["tipo"] == "buraco":
		return ({"url": f"/api/holes/{l}/{c}/confirmar", "body": {"piece": pid}},
				{"url": f"/api/holes/{l}/{c}/rejeitar", "body": {"piece": pid}})
	enc = {"url": "/api/confirm", "body": {"acao": "place", "piece": pid, "cell": [l, c], "origin": item.get("origin")}}
	if item["tipo"] == "guardada":
		return enc, None                  # a posição guardada não tem proposta a rejeitar (como hoje)
	return enc, {"url": "/api/confirm", "body": {"acao": "reject", "piece": pid}}


def _item(e: dict, tipo: str) -> dict:
	keep = ("piece", "lote", "n_no_lote", "cell", "origin", "decision", "margin", "dE", "imagem", "forma", "margem_imagem", "candidata_unica", "d1_mm",
			"theta_deg", "pose_known", "scan_id", "ordem", "encaixe", "pair", "twin_id", "twin_cell", "reasons", "razoes_txt", "hole", "gemea_decision",
			"origem_txt", "rot_ambigua", "theta_alt")
	it = {k: e.get(k) for k in keep}
	it["tipo"] = tipo
	if e.get("recusa_expirada"):
		# 2026-12-03 (D): a piece the user refused here with fewer neighbours, back once («já recusaste esta peça aqui...»)
		it["recusa_expirada"] = True
		it["aviso_txt"] = e.get("aviso_txt")
	return it


def _guardar_action(item: dict) -> dict:
	"""«Guardei à parte»: a posição fica conhecida (como o «Guardei num saquinho» da interface completa)."""
	return {"url": "/api/confirm", "body": {"acao": "position_known", "piece": item["piece"], "cell": list(item["cell"]),
											"origin": item.get("origin"), "nota": "saquinho"}}


_GROUP_KEEP = ("gid", "anchor", "footprint", "pecas", "n_pecas", "proposta", "vizinhas", "png", "hole", "margin",
			   "lote", "n_no_lote", "razoes_txt", "origem_txt", "decision", "piece", "cell", "origin", "theta_deg")


def _juntar_item(p: dict) -> dict:
	"""O cartão do Montar de uma sugestão «crescer / juntar grupos soltos» (:mod:`src.encaixe.juntar`)."""
	sol = p.get("soltas") or []
	ps = {x["peca"]: x for x in p.get("pecas") or []}
	s0 = ps.get(sol[0]) if sol else None
	n_grupo = {g: sum(1 for x in p.get("pecas") or [] if x.get("grupo") == g) for g in p.get("grupos") or []}
	body = {"acao": "grupo", "grupo": {"acao": "juntar", "proposta": p["id"]}}
	nao = {"acao": "grupo", "grupo": {"acao": "nao_tenho", "proposta": p["id"]}}
	return {"tipo": "juntar", "piece": p["id"], "id": p["id"], "juntar_tipo": p.get("tipo"), "conectora": bool(sol) and len(p.get("grupos") or []) >= 2,
			"grupos": list(p.get("grupos") or []), "n_por_grupo": n_grupo, "receptor": p.get("receptor"), "soltas": list(sol),
			"solta": sol[0] if sol else None, "lote": (s0 or {}).get("saco"), "n_no_lote": (s0 or {}).get("n_no_saco"),
			# 2026-12-21: o que se vai buscar (a solta, ou o grupo mais pequeno), destacado no desenho do conjunto
			"novas": list(sol) or [x["peca"] for x in p.get("pecas") or [] if x.get("grupo") != p.get("receptor")],
			"n_pecas": len(ps), "contactos": p.get("contactos"), "fortes": p.get("fortes"), "custo": p.get("custo"),
			"pecas": list(p.get("pecas") or []), "cell": None, "confianca": "a_confirmar", "tracos": [],
			"png": f"/api/grupos/propostas/{p['id']}.png?j=1", "png_margem": 0.5,
			"encaixa": {"url": "/api/confirm", "body": body}, "nao_encaixa": {"url": "/api/confirm", "body": nao},
			"encaixa_alt": None, "guardar": None}


def fila(entries: list, alta: Optional[dict], record: dict, profile=None, *, saco_atual=None,
		 ultimo_saco=None, uma: Optional[dict] = None, grupos: Optional[list] = None, testar: Optional[dict] = None,
		 juntar: Optional[list] = None) -> dict:
	"""A fila do Montar. ``entries``: entradas de ``/api/fetch`` (com ``grupo`` e ``estado_atual``); ``alta``: o
	``buracos_alta`` de ``/api/fetch`` (``em_pausa``, ``entries``); ``uma``: o ``buracos_uma_vizinha`` (regra (a) do céu,
	2026-11-30: buracos de 1 vizinha com margem; cartões ``buraco`` com ``decision == 'uma_vizinha'``, sempre «a
	confirmar por ti», depois dos ``alta`` do mesmo saco, nunca fundidos com uma gémea, uma só vez por peça, fora da
	fila enquanto a sua pausa durar). Devolve ``{itens, saco, ordem_sacos, total, em_pausa, em_pausa_alta,
	em_pausa_uma_vizinha, n_coloca, n_guardar}``; cada item tem ``tipo`` (gemea | borda | fundida | par | imagem | guardada |
	buraco | guardar | grupo), ``confianca``, ``tracos``, ``encaixa`` / ``nao_encaixa`` / ``guardar`` (pedidos) e os
	campos da entrada de que o ecrã precisa. Os cartões ``guardar`` vêm sempre depois de todos os outros (F1c).
	``grupos`` (F4b): os cartões de grupo já validados pelo servidor (``Gui.grupo_cards``: ``gid``, ``anchor``,
	``decision`` alta | uma_vizinha | colocadas | lugar_provavel, ...), um por grupo, à frente de todos; os de uma regra
	em pausa ficam de fora. ``testar`` (nível «a testar», 2026-12-01): o ``buracos_testar`` de ``/api/fetch`` (``{ordem,
	faixas: {regra: bloco como o de uma}}``); cartões ``buraco`` com ``decision`` = a faixa, sempre «a confirmar por ti»,
	no fim do seu saco (depois dos níveis de cima desse saco; 2026-12-01 tarde: o saco atual continua enquanto tiver cartões de qualquer nível) e antes dos «Guardar à parte», uma vez
	por peça, fora da fila a faixa em pausa; ``em_pausa_testar`` = as faixas em pausa. ``juntar`` (2026-12-17,
	:func:`src.encaixe.juntar.propostas`, por responder): cartões ``tipo == 'juntar'`` («esta peça solta encaixa neste grupo
	solto», «estes dois grupos encaixam um no outro»), sempre «a confirmar por ti», no fim do saco da peça solta (os de
	dois grupos sem solta no fim de todos os sacos), antes dos «Guardar à parte»; uma solta que já tem outro cartão na
	fila não tem cartão destes (o do tabuleiro manda). ``piece`` = o id da sugestão (``X-…``)."""
	alta = alta or {}
	uma = uma or {}
	paused = bool(alta.get("em_pausa"))
	paused_uma = bool(uma.get("em_pausa"))
	fused = {}
	if not paused:
		for a in alta.get("entries") or []:
			if a.get("fundida_com_gemea"):
				fused[(a["piece"], tuple(a["cell"]))] = a
	items, seen = [], set()
	for e in entries:
		if not e.get("piece") or not e.get("cell") or e.get("grupo") != "coloca_agora":
			continue
		if e.get("estado_atual") and e["estado_atual"] not in PENDING_STATES:
			continue
		key = (e["piece"], tuple(e["cell"]))
		if key in seen:
			continue
		seen.add(key)
		tipo = _kind(e)
		h = fused.get(key) if tipo in ("gemea", "borda", "imagem") else None
		it = _item(e, "fundida" if h else tipo)
		if h:
			it["hole"] = h.get("hole")
		items.append(it)
	if not paused:
		for a in alta.get("entries") or []:
			if a.get("fundida_com_gemea"):
				continue
			if a.get("estado_atual") and a["estado_atual"] not in PENDING_STATES:
				continue
			key = (a["piece"], tuple(a["cell"]))
			if key in seen:
				continue
			seen.add(key)
			items.append(_item(a, "buraco"))
	if not paused_uma:
		pieces = {it["piece"] for it in items}
		for a in uma.get("entries") or []:
			if a.get("estado_atual") and a["estado_atual"] not in PENDING_STATES:
				continue
			key = (a["piece"], tuple(a["cell"]))
			if key in seen or a["piece"] in pieces:
				continue                  # a gémea / «alta» da mesma peça já está na fila: esse cartão manda
			seen.add(key)
			pieces.add(a["piece"])
			items.append(_item(a, "buraco"))
	titems, paused_t = [], []
	for regra in (testar or {}).get("ordem") or []:
		b = ((testar or {}).get("faixas") or {}).get(regra) or {}
		if b.get("em_pausa"):
			paused_t.append(regra)
			continue
		pieces = {it["piece"] for it in items + titems}
		for a in b.get("entries") or []:
			if a.get("estado_atual") and a["estado_atual"] not in PENDING_STATES:
				continue
			key = (a["piece"], tuple(a["cell"]))
			if key in seen or a["piece"] in pieces:
				continue                  # outro cartão da mesma peça já está na fila: esse manda
			seen.add(key)
			pieces.add(a["piece"])
			it = _item(a, "buraco")
			it["faixa_txt"] = a.get("faixa_txt")
			it["a_testar"] = True
			titems.append(it)
	gitems, gseen = [], set()
	for g in grupos or []:
		if g.get("gid") in gseen or (paused and g.get("decision") == "alta") or (paused_uma and g.get("decision") == "uma_vizinha"):
			continue
		gseen.add(g["gid"])
		it = {k: g.get(k) for k in _GROUP_KEEP}
		it["tipo"] = "grupo"
		gitems.append(it)
	in_queue = {it["piece"] for it in items + titems}
	jitems = []
	for p in juntar or []:
		if any(x in in_queue for x in p.get("soltas") or ()):
			continue
		jitems.append(_juntar_item(p))
	keep = []
	for e in entries:
		if not e.get("piece") or not e.get("cell") or e.get("grupo") != "guarda_posicao":
			continue
		if e.get("origin") not in _GUARDAR_ORIGINS or e["piece"] in in_queue:
			continue
		if e.get("estado_atual") and e["estado_atual"] not in GUARDAR_STATES:
			continue
		in_queue.add(e["piece"])
		it = _item(e, "guardar")
		it["tipo_base"] = _kind(e)
		keep.append(it)
	for it in gitems + items + titems + keep:
		if it["tipo"] == "juntar":
			continue
		it["tracos"] = tracos(it, profile)
		it["confianca"] = confidence(it, record, profile)
		it["encaixa"], it["nao_encaixa"] = _actions(it)
		# 2026-12-01 tarde (D): rotação ambígua (1 vizinha, 2.ª rotação da mesma peça perto da 1.ª): «Encaixa assim» também
		# para a 2.ª orientação; o servidor grava a pose dela (``orientacao: alternativa``)
		it["encaixa_alt"] = ({"url": it["encaixa"]["url"], "body": dict(it["encaixa"]["body"], orientacao="alternativa")}
							 if it["tipo"] == "buraco" and it.get("rot_ambigua") and it.get("theta_alt") is not None and it.get("encaixa") else None)
		it["guardar"] = _guardar_action(it) if it["tipo"] == "guardar" else None
	by: dict = {}
	for it in items:
		by.setdefault(it.get("lote"), []).append(it)
	for k, xs in by.items():
		xs.sort(key=lambda it: (it["confianca"] != "quase_certo", _kind_rank(it),
								it.get("ordem") if it.get("ordem") is not None else 10 ** 6, it["piece"]))
	tord = {r: i for i, r in enumerate((testar or {}).get("ordem") or [])}
	tby: dict = {}
	for it in titems:
		tby.setdefault(it.get("lote"), []).append(it)
	for xs in tby.values():
		xs.sort(key=lambda it: (tord.get(it.get("decision"), 99), it.get("ordem") if it.get("ordem") is not None else 10 ** 6, it["piece"]))

	def nq(k):
		return sum(1 for it in by.get(k, []) if it["confianca"] == "quase_certo")

	# 2026-12-01 tarde (F): a regra «mesmo saco até acabar as sugestões desse saco» vale em todos os níveis: um saco que só
	# tem cartões «a testar» continua a ser o saco atual (antes a ordem dos sacos só via os níveis de cima e saltava de saco)
	jby: dict = {}
	for it in jitems:
		jby.setdefault(it.get("lote"), []).append(it)
	bags = set(by) | set(tby) | {k for k in jby if k is not None}
	rest = sorted(bags, key=lambda k: (k is None, -nq(k), -len(by.get(k, [])), -len(tby.get(k, [])), k if k is not None else 0))
	order = []
	if rest:
		start = next((k for k in (saco_atual, ultimo_saco) if k is not None and k in bags), rest[0])
		order = [start] + [k for k in rest if k != start]
	gitems.sort(key=lambda it: (it["confianca"] != "quase_certo", {"alta": 0, "colocadas": 1, "uma_vizinha": 2}.get(
		it.get("decision"), 3), -(it.get("margin") or 0.0), it["gid"]))
	# dentro de cada saco: os níveis de cima, depois os «a testar» desse saco
	out = gitems + [it for k in order for it in by.get(k, []) + tby.get(k, []) + jby.get(k, [])] + \
		(jby.get(None, []) if None not in order else [])
	rank = {k: i for i, k in enumerate(order)}
	n_coloca = len(out)
	keep.sort(key=lambda it: (rank.get(it.get("lote"), len(order)), it.get("lote") is None, it.get("lote") or 0,
							  it.get("ordem") if it.get("ordem") is not None else 10 ** 6, it["piece"]))
	out += keep
	for i, it in enumerate(out):
		it["posicao"] = i
	return {"itens": out, "saco": (order[0] if order else None), "ordem_sacos": order, "total": len(out),
			"n_coloca": n_coloca, "n_guardar": len(keep), "n_grupos": len(gitems), "n_juntar": len(jitems), "em_pausa": paused or paused_uma or bool(paused_t),
			"em_pausa_alta": paused, "em_pausa_uma_vizinha": paused_uma, "em_pausa_testar": paused_t, "n_testar": len(titems),
			"n_por_saco": {str(k): len(by.get(k, [])) + len(tby.get(k, [])) for k in order}}


def resumo(entries: list, itens: list, guardadas: int = 0, grupos_soltos: Optional[dict] = None) -> dict:
	"""O que fica fora da fila, para o ecrã vazio dizer a verdade (F1c, Tiago 2026-11-14): ``guardar`` (cartões
	«Guardar à parte» na fila), ``guardadas`` (peças já guardadas à parte à espera de uma vizinha montada, contadas
	pelo chamador), ``grupos_sem_lugar`` (grupos por ancorar na consulta, ``origin == 'seccao'``) e ``propostas``
	(entradas da consulta com peça ou grupo). ``grupos_soltos`` (F4 B2, T2 «N em grupos soltos»): ``{grupos, pecas}``
	dos grupos visíveis sem lugar (:func:`src.encaixe.grupos.count_loose`, contado pelo chamador); só entra quando é dado."""
	n_sec = sum(1 for e in entries if e.get("origin") == "seccao")
	n_prop = sum(1 for e in entries if e.get("piece") or e.get("origin") == "seccao")
	out = {"guardar": sum(1 for it in itens if it.get("tipo") == "guardar"), "guardadas": int(guardadas),
		   "grupos_sem_lugar": n_sec, "propostas": n_prop}
	if grupos_soltos is not None:
		out["grupos_soltos"] = {"grupos": int(grupos_soltos["grupos"]), "pecas": int(grupos_soltos["pecas"])}
	return out


def progress(board, user_source: str = "tiago") -> dict:
	"""Progresso do topo (P12): colocadas + lugares marcados cheios pelo Tiago; «cheia na foto» não conta."""
	n_placed = n_user = 0
	for _, cell in board.iter_cells():
		if cell["estado"] == "colocada":
			n_placed += 1
		elif cell["estado"] == "ocupada_legado" and cell.get("fonte") == user_source:
			n_user += 1
	return {"colocadas": n_placed, "marcadas": n_user, "n": n_placed + n_user}
