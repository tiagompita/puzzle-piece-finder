"""Servidor local (só loopback) do debugger da face: API JSON sobre o `Motor` e a página em `pagina/`.

Nada aqui muda os valores por omissão nem escreve no projeto: os parâmetros vêm em cada pedido, as experiências e
as imagens ficam na pasta de trabalho do debugger. A API só aceita folhas, peças e nomes de experiências conhecidos
(nunca caminhos) e nunca carrega pickle.
"""
import base64
import io
import json
import math
import os
import re
import threading
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw, ImageFont

from src.leitura.scan_face import PARAMS, STAGES, FaceParams

from .motor import AJUSTE_MAX, MM, PARES, Motor, item_id, ler_item

__all__ = ["criar_app", "FORMATO"]

FORMATO = 1
_AQUI = os.path.dirname(os.path.abspath(__file__))
_MARCACOES = os.path.abspath(os.path.join(_AQUI, "..", "..", "..", "..", "docs", "diagnostico", "segmentacao", "face_ajustes", "marcacoes-43.json"))
_PRIORITARIAS = {7, 11, 14, 21, 24, 26, 28, 29}
_CAMPOS_EXP = {"formato", "nome", "notas", "criado", "item", "folha", "peca", "resolucao_dpi", "codigo", "modelo", "parametros", "alterados", "locais"}


def _rotulo(chave):
	saco = re.match(r"lote_?0*(\d+)", chave)
	pag = re.search(r"_p(\d+)$", chave)
	papel = "laranja" if "laranja" in chave else "verde"
	return dict(chave=chave, papel=papel, saco=int(saco.group(1)) if saco else None, folha=int(pag.group(1)) if pag else 1)


def _params(d):
	try:
		return FaceParams.from_dict(d or {})
	except (ValueError, TypeError) as e:
		raise HTTPException(422, f"parâmetros inválidos: {e}")


_MAX_LOCAIS = 3000


def _locais(v):
	"""Ajustes locais do limiar vindos da página: `[[x, y, delta, raio_mm], ...]` em px do scan, validados."""
	if v is None:
		return ()
	if not isinstance(v, list) or len(v) > _MAX_LOCAIS:
		raise HTTPException(422, f"ajustes locais inválidos: uma lista com até {_MAX_LOCAIS} pontos")
	out = []
	for a in v:
		if not isinstance(a, (list, tuple)) or len(a) != 4 or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in a):
			raise HTTPException(422, "ajuste local inválido: cada ponto é [x, y, delta, raio_mm] com números")
		x, y, d, r = map(float, a)
		if not (-1e5 < x < 1e5 and -1e5 < y < 1e5) or abs(d) > AJUSTE_MAX + 1e-9 or not .2 <= r <= 3.:
			raise HTTPException(422, f"ajuste local fora dos limites: delta até ±{AJUSTE_MAX}, raio de 0,2 a 3 mm")
		out.append((round(x, 1), round(y, 1), round(d, 4), round(r, 3)))
	return tuple(out)


def _lista(a):
	return None if a is None else np.round(np.asarray(a, float), 2).tolist()


def _limpo(v):
	"""JSON sem NaN nem tipos do numpy."""
	if isinstance(v, dict):
		return {k: _limpo(x) for k, x in v.items()}
	if isinstance(v, (list, tuple)):
		return [_limpo(x) for x in v]
	if isinstance(v, (np.floating, float)):
		return None if not np.isfinite(v) else round(float(v), 4)
	if isinstance(v, np.integer):
		return int(v)
	if isinstance(v, np.bool_):
		return bool(v)
	if isinstance(v, np.ndarray):
		return _limpo(v.tolist())
	return v


class _Lote:
	"""Um teste em lote com progresso e cancelamento; cede sempre aos pedidos da interface."""

	def __init__(self, motor, tipo, itens, params):
		self.id, self.tipo, self.itens, self.params = uuid.uuid4().hex[:10], tipo, itens, params
		self.motor, self.linhas, self.feitas, self.cancelado, self.erro = motor, [], 0, False, None
		self.t0, self.t1 = time.time(), None
		threading.Thread(target=self._correr, name="lote-" + tipo, daemon=True).start()

	def _um(self, item):
		if self.cancelado:
			return None
		self.motor.ceder()
		r = self.motor.calcular(item, self.params, guardar=False)
		self.motor.ceder()
		return self.motor.medir(item, r["face"], r["motivos"], guardar=False)

	def _correr(self):
		try:
			with ThreadPoolExecutor(max_workers=3) as pool:
				for linha in pool.map(self._um, self.itens):
					if linha is not None:   # None = cancelado antes de começar esta peça
						self.linhas.append(linha)
						self.feitas += 1
		except Exception as e:  # o lote não pode derrubar o servidor
			self.erro = f"{type(e).__name__}: {e}"
		self.t1 = time.time()

	def estado(self, desde=0):
		fim = self.t1 is not None
		out = dict(id=self.id, tipo=self.tipo, total=len(self.itens), feitas=self.feitas, cancelado=self.cancelado, erro=self.erro, terminado=fim,
				   segundos=round((self.t1 or time.time()) - self.t0, 1), alterados=self.params.diff(), linhas=self.linhas[desde:])
		if fim and not self.cancelado and self.linhas:
			out["resumo"] = self._resumo()
		return out

	def _resumo(self):
		L = self.linhas
		s = dict(pecas=len(L), mudaram=sum(not l.get("igual", False) for l in L),
				 ganho_mm2=sum(l.get("ganho_mm2") or 0 for l in L), perda_mm2=sum(l.get("perda_mm2") or 0 for l in L))
		for k in ("estreitos", "curvas"):
			s[k], s[k + "_ref"] = sum(bool(l.get(k)) for l in L), sum(bool(l.get(k + "_ref")) for l in L)
			s[k + "_novas"] = [l["item"] for l in L if l.get(k) and not l.get(k + "_ref")]
			s[k + "_resolvidas"] = [l["item"] for l in L if l.get(k + "_ref") and not l.get(k)]
		s["motivos_mudaram"] = [l["item"] for l in L if l["motivos"] != l["motivos_ref"]]
		s["classe_mudou"] = [l["item"] for l in L if "classe" in l and l.get("classe") != l.get("classe_ref")]
		G = [l for l in L if "gt" in l and "gt_ref" in l]
		if G:
			m = lambda k, suf: float(np.mean([l["gt" + suf][k] for l in G]))
			s["manual"] = dict(n=len(G), d_media=m("d_mean", ""), d_media_ref=m("d_mean", "_ref"), p95=m("d_p95", ""), p95_ref=m("d_p95", "_ref"),
							   falta_mm2=m("missing_mm2", ""), falta_mm2_ref=m("missing_mm2", "_ref"), sobra_mm2=m("excess_mm2", ""), sobra_mm2_ref=m("excess_mm2", "_ref"))
			for lim in (0.3, 0.5):
				agora = {l["item"] for l in G if l["gt"]["missing_depth_mm"] > lim}
				antes = {l["item"] for l in G if l["gt_ref"]["missing_depth_mm"] > lim}
				t = str(lim).replace(".", "")
				s["manual"].update({f"mordidas_{t}": len(agora), f"mordidas_{t}_ref": len(antes), f"mordidas_{t}_novas": sorted(agora - antes),
									f"mordidas_{t}_resolvidas": sorted(antes - agora)})
		return s


def criar_app(motor: Motor, preparar=True):
	"""A aplicação FastAPI do debugger sobre um `Motor`. Com `preparar`, a preparação a frio corre em fundo."""
	app = FastAPI(title="Debugger da face sem sombra", docs_url=None, redoc_url=None, openapi_url=None)
	conj = motor.c
	estado = dict(pronto=False, passo="a começar", erro=None, t0=time.time(), frio_s=None, referencias=0)
	lotes = {}
	with open(_MARCACOES, encoding="utf-8") as f:
		marcacoes = json.load(f)

	def passo(txt):
		estado["passo"] = txt

	def preparacao():
		try:
			for i, k in enumerate(conj.folhas):
				passo(f"a ler as folhas: {i + 1} de {len(conj.folhas)}")
				conj.folha(k)
			conj.modelo(None, passo)
			estado.update(pronto=True, passo="pronto", frio_s=round(time.time() - estado["t0"], 1))
			for k in conj.folhas:   # a referência congelada de todas as peças, sem atrasar a interface
				motor.referencias_folha(k, motor.ceder)
				estado["referencias"] += 1
			for g in range(5):      # os modelos da validação fora do treino
				conj.modelo(g)
			estado["validacao_pronta"] = True
		except Exception as e:
			estado.update(erro=f"{type(e).__name__}: {e}", passo="erro")

	if preparar:
		threading.Thread(target=preparacao, name="preparacao", daemon=True).start()
	else:
		estado.update(pronto=True, passo="pronto")

	def pronto():
		if estado["erro"]:
			raise HTTPException(500, estado["erro"])
		if not estado["pronto"]:
			raise HTTPException(503, "a preparar: " + estado["passo"])

	def sessao(corpo):
		return re.sub(r"[^A-Za-z0-9]", "", str(corpo.get("sessao") or ""))[:32]

	def item_ok(texto):
		try:
			tipo, chave, n = ler_item(texto)
			motor.contexto(texto)
		except (ValueError, KeyError) as e:
			raise HTTPException(404, str(e.args[0]) if e.args else "item desconhecido")
		return texto

	@app.get("/api/estado")
	def api_estado():
		return dict(estado, segundos=round(time.time() - estado["t0"], 1), em_falta=list(conj.em_falta),
					lote=next((l.estado(10 ** 9) for l in lotes.values() if l.t1 is None), None))

	@app.get("/api/indice")
	def api_indice():
		pronto()
		folhas, por_peca = [], {}
		for pid, k, a in conj.arestas():
			por_peca.setdefault(k, []).append((pid, (a.max(0) + a.min(0)) / 2))
		for k in conj.folhas:
			f = conj.folha(k)
			pecas = []
			for n in sorted(f["por_n"]):
				p = f["pecas"][f["por_n"][n]]
				x, y, w, h = cv2.boundingRect(p["contour"])
				ctr = np.array([x + w / 2, y + h / 2])
				pid = next((pid for pid, c in por_peca.get(k, []) if np.linalg.norm(c - ctr) <= 150), None)
				pecas.append(dict(n=n, bbox=[x, y, w, h], contacto=p["contacto"], grupo=p["grupo"], aresta=pid))
			folhas.append(dict(_rotulo(k), tamanho=f["tamanho"], sha256=conj.sha(k), pecas=pecas))
		marc = []
		for m in marcacoes:
			f = conj.folha(m["folha"]) if m["folha"] in conj.folhas else None
			ok = bool(f) and m["numero_local"] in f["por_n"]
			if ok:   # a caixa tem de tocar a peça indicada, senão a identidade da folha ou da posição está errada
				x, y, w, h = cv2.boundingRect(f["pecas"][f["por_n"][m["numero_local"]]]["contour"])
				mx, my, mw, mh = m["xywh_px"]
				ok = mx < x + w + 40 and mx + mw > x - 40 and my < y + h + 40 and my + mh > y - 40
				W, H = f["tamanho"]
				caixa = [max(0, mx), max(0, my), min(W, mx + mw) - max(0, mx), min(H, my + mh) - max(0, my)]
			marc.append(dict(id=m["id"], folha=m["folha"], n=m["numero_local"], xywh=caixa if ok else m["xywh_px"], observacao=m["observacao"],
							 verificada=ok, prioritaria=m["id"] in _PRIORITARIAS, item=item_id("f", m["folha"], m["numero_local"])))
		rows, _, grupos = conj.dados_treino()
		arestas = [dict(pid=r["pid"], folha=r["key"], n=r["n"], grupo=grupos[r["key"]], item=item_id("a", r["pid"])) for r in rows]
		return dict(codigo=conj.codigo, modelo=conj.modelo()[1], formato=FORMATO, passo_mm=MM, etapas=list(STAGES), ajuste_max=AJUSTE_MAX, parametros=FaceParams.spec(),
					folhas=folhas, marcacoes=marc, arestas=arestas, sombra_mm=[list(v) for v in conj.shifts],
					pares=[[list(a), list(b)] for a, b in PARES.items()], frio_s=estado["frio_s"])

	@app.get("/api/imagem")
	def api_imagem(folha: str, x: int, y: int, w: int = Query(..., gt=0, le=2400), h: int = Query(..., gt=0, le=2400)):
		pronto()
		if folha not in conj.caminhos or (folha not in conj.folhas and folha not in conj.folhas_treino()):
			raise HTTPException(404, "folha desconhecida")
		rgb, _ = conj.imagem(folha)
		H, W = rgb.shape[:2]
		x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)   # interseta com a imagem antes de cortar
		if x1 <= x0 or y1 <= y0:
			raise HTTPException(416, "fora da folha")
		ok, png = cv2.imencode(".png", cv2.cvtColor(rgb[y0:y1, x0:x1], cv2.COLOR_RGB2BGR), [cv2.IMWRITE_PNG_COMPRESSION, 1])
		return Response(png.tobytes(), media_type="image/png", headers={"Cache-Control": "private, max-age=3600", "X-Origem": f"{x0},{y0}"})

	@app.get("/api/peca")
	def api_peca(item: str):
		pronto()
		item_ok(item)
		with motor.interativo():
			ctx = motor.contexto(item)
			ref = motor.referencia(item)
		h, w = ctx["janela"].shape[:2]
		H, W = (conj.folha(ctx["chave"])["tamanho"][::-1]) if ctx["chave"] in conj.folhas else (None, None)
		return _limpo(dict(item=item, tipo=ctx["tipo"], folha=_rotulo(ctx["chave"]), n=ctx["n"], pid=ctx.get("pid"), mm=ctx["mm"],
						   janela=[int(ctx["off"][0]), int(ctx["off"][1]), w, h], tamanho=[W, H], contacto=ctx["contacto"], grupo=ctx["grupo"],
						   indice=_lista(ctx["indice"]), semente=_lista(ctx["semente"]), manual=_lista(ctx["gt"]),
						   fora_do_treino=ctx["tipo"] == "a", modelo=conj.modelo(ctx["grupo_modelo"])[1],
						   referencia=dict(face=_lista(ref["face"]), motivos=ref["motivos"])))

	@app.post("/api/calcular")
	def api_calcular(corpo: dict = Body(...)):
		pronto()
		item = item_ok(corpo.get("item"))
		params = _params(corpo.get("parametros"))
		t = time.perf_counter()
		with motor.interativo():
			r = motor.calcular(item, params, sessao=sessao(corpo), locais=_locais(corpo.get("locais")))
			out = dict(item=item, seq=corpo.get("seq"), face=_lista(r["face"]), motivos=r["motivos"],
					   etapa=STAGES[r["etapa"]] if r["etapa"] < len(STAGES) else None, tempos_ms=r["tempos_ms"])
			if corpo.get("medir"):
				out["medidas"] = motor.medir(item, r["face"], r["motivos"], formas=bool(corpo.get("final")))
		out["servidor_ms"] = round((time.perf_counter() - t) * 1e3, 1)
		return _limpo(out)

	@app.post("/api/camadas")
	def api_camadas(corpo: dict = Body(...)):
		pronto()
		item = item_ok(corpo.get("item"))
		with motor.interativo():
			out = motor.camadas(item, _params(corpo.get("parametros")), sessao(corpo), _locais(corpo.get("locais")))
		if "probabilidade" in out:
			out["probabilidade"]["png"] = "data:image/png;base64," + base64.b64encode(out["probabilidade"]["png"]).decode()
		return _limpo(out)

	@app.post("/api/inspecionar")
	def api_inspecionar(corpo: dict = Body(...)):
		pronto()
		item = item_ok(corpo.get("item"))
		try:
			x, y = float(corpo["x"]), float(corpo["y"])
		except (KeyError, TypeError, ValueError):
			raise HTTPException(422, "falta o ponto (x, y)")
		with motor.interativo():
			return _limpo(motor.inspecionar(item, _params(corpo.get("parametros")), x, y, sessao(corpo), _locais(corpo.get("locais"))))

	@app.post("/api/ajustar")
	def api_ajustar(corpo: dict = Body(...)):
		"""Ajustes locais que encostam a face à tua pintura (só peças com pintura). Não grava nada."""
		pronto()
		item = item_ok(corpo.get("item"))
		with motor.interativo():
			return _limpo(motor.ajustar_a_pintura(item, _params(corpo.get("parametros")), _locais(corpo.get("locais")), sessao=sessao(corpo)))

	@app.post("/api/trocos")
	def api_trocos(corpo: dict = Body(...)):
		"""Os troços (canto, lateral, encaixe/buraco) da face atual, para mexer num lado de cada vez. Não grava nada."""
		pronto()
		item = item_ok(corpo.get("item"))
		with motor.interativo():
			return _limpo(motor.trocos(item, _params(corpo.get("parametros")), _locais(corpo.get("locais")), sessao=sessao(corpo)))

	@app.post("/api/par")
	def api_par(corpo: dict = Body(...)):
		pronto()
		item = item_ok(corpo.get("item"))
		if estado["referencias"] < len(conj.folhas):
			raise HTTPException(503, "a preparar a referência das folhas (a troca de papel precisa dela)")
		with motor.interativo():
			return _limpo(motor.par(item, _params(corpo.get("parametros"))))

	# ------------------------------------------------------------------ experiências
	def exp_caminho(nome):
		if not isinstance(nome, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.\-]{0,59}", nome) or ".." in nome:
			raise HTTPException(422, "nome inválido: letras, números, espaço, ponto, hífen e sublinhado, até 60 caracteres")
		return os.path.join(conj.trabalho, "experiencias", nome.strip() + ".json")

	def exp_validar(d):
		if not isinstance(d, dict):
			raise HTTPException(422, "não é uma experiência")
		extra = sorted(set(d) - _CAMPOS_EXP)
		if extra:
			raise HTTPException(422, "campos desconhecidos: " + ", ".join(extra))
		if d.get("formato") != FORMATO:
			raise HTTPException(422, f"versão incompatível: formato {d.get('formato')!r}, este debugger lê o formato {FORMATO}")
		params = _params(d.get("parametros"))
		avisos = []
		if (d.get("codigo") or {}).get("assinatura") != conj.codigo["assinatura"]:
			avisos.append("O código da face mudou desde que esta experiência foi guardada: o resultado pode não ser o mesmo.")
		f = d.get("folha") or {}
		if f.get("chave") in conj.folhas and f.get("sha256") and f["sha256"] != conj.sha(f["chave"]):
			avisos.append("O scan desta folha não é o mesmo ficheiro.")
		item = d.get("item")
		try:
			ler_item(item)
			if d.get("modelo") != conj.modelo(motor.contexto(item)["grupo_modelo"])[1]:
				avisos.append("O modelo ativo não é o da experiência: o resultado pode não ser o mesmo.")
		except (ValueError, KeyError):
			item = None
			avisos.append("A peça da experiência não existe neste conjunto.")
		locais = _locais(d.get("locais"))
		if locais and item is None:
			locais = ()
		return dict(nome=str(d.get("nome") or ""), notas=str(d.get("notas") or "")[:4000], criado=d.get("criado"), item=item,
					parametros=params.to_dict(), alterados=params.diff(), locais=[list(a) for a in locais], avisos=avisos)

	@app.get("/api/experiencias")
	def api_exp_lista():
		out = []
		pasta = os.path.join(conj.trabalho, "experiencias")
		for f in sorted(os.listdir(pasta)):
			if f.endswith(".json"):
				try:
					with open(os.path.join(pasta, f), encoding="utf-8") as fh:
						d = json.load(fh)
					out.append(dict(nome=f[:-5], criado=d.get("criado"), item=d.get("item"), notas=d.get("notas", ""), alterados=d.get("alterados", {}),
									locais=len(d.get("locais") or [])))
				except (OSError, ValueError):
					continue
		return out

	@app.post("/api/experiencias")
	def api_exp_guardar(corpo: dict = Body(...)):
		pronto()
		caminho = exp_caminho(corpo.get("nome"))
		so_devolver = bool(corpo.get("so_devolver"))   # exportar: o mesmo registo, sem o guardar no servidor
		if os.path.exists(caminho) and not corpo.get("substituir") and not so_devolver:
			raise HTTPException(409, "já existe uma experiência com esse nome")
		params = _params(corpo.get("parametros"))
		item = item_ok(corpo.get("item"))
		ctx = motor.contexto(item)
		d = dict(formato=FORMATO, nome=corpo["nome"].strip(), notas=str(corpo.get("notas") or "")[:4000], criado=time.strftime("%Y-%m-%dT%H:%M:%S"),
				 item=item, folha=dict(chave=ctx["chave"], sha256=conj.sha(ctx["chave"])), peca=ctx["n"], resolucao_dpi=300,
				 codigo=conj.codigo, modelo=conj.modelo(ctx["grupo_modelo"])[1], parametros=params.to_dict(), alterados=params.diff(),
				 locais=[list(a) for a in _locais(corpo.get("locais"))])
		if so_devolver:
			return d
		with open(caminho + ".tmp", "w", encoding="utf-8") as f:
			json.dump(d, f, indent=1, ensure_ascii=False)
		os.replace(caminho + ".tmp", caminho)
		return d

	@app.get("/api/experiencias/{nome}")
	def api_exp_abrir(nome: str, cru: bool = False):
		caminho = exp_caminho(nome)
		if not os.path.exists(caminho):
			raise HTTPException(404, "experiência desconhecida")
		with open(caminho, encoding="utf-8") as f:
			d = json.load(f)
		return d if cru else exp_validar(d)

	@app.delete("/api/experiencias/{nome}")
	def api_exp_apagar(nome: str):
		caminho = exp_caminho(nome)
		if not os.path.exists(caminho):
			raise HTTPException(404, "experiência desconhecida")
		os.remove(caminho)
		return {"ok": True}

	@app.post("/api/validar")
	def api_validar(corpo: dict = Body(...)):
		"""Valida um JSON importado (experiência inteira ou só `{parametros}`) sem o guardar."""
		pronto()
		if set(corpo) <= {"parametros"}:
			p = _params(corpo.get("parametros"))
			return dict(parametros=p.to_dict(), alterados=p.diff(), avisos=[], item=None, nome="", notas="")
		return exp_validar(corpo)

	# ------------------------------------------------------------------ imagem de prova
	@app.post("/api/png")
	def api_png(corpo: dict = Body(...)):
		pronto()
		item = item_ok(corpo.get("item"))
		params = _params(corpo.get("parametros"))
		with motor.interativo():
			locais = _locais(corpo.get("locais"))
			r = motor.calcular(item, params, locais=locais)
			ref = motor.referencia(item)
		ctx = r["ctx"]
		x0, y0 = ctx["off"]
		h, w = ctx["janela"].shape[:2]
		zona = corpo.get("zona")
		if zona:
			zx, zy, zw, zh = [float(v) for v in zona]
			ax, ay = int(max(x0, zx)), int(max(y0, zy))
			bx, by = int(min(x0 + w, zx + zw)), int(min(y0 + h, zy + zh))
			if bx - ax < 8 or by - ay < 8:
				raise HTTPException(422, "zona fora da peça")
		else:
			ax, ay, bx, by = int(x0), int(y0), int(x0 + w), int(y0 + h)
		Z = int(np.clip(round(900 / max(bx - ax, by - ay)), 2, 16))
		base = cv2.resize(ctx["janela"][ay - y0:by - y0, ax - x0:bx - x0], None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC)

		def painel(poli, cor):
			im = base.copy()
			if poli is not None:
				cv2.polylines(im, [np.round((np.asarray(poli, float) - [ax, ay]) * Z + Z / 2).astype(np.int32)], True, cor, 1, cv2.LINE_AA)
			return im

		paineis = [base, painel(ref["face"], (255, 255, 255)), painel(r["face"], (255, 40, 40))]
		alt = params.diff()
		linhas = [f"{item}   modelo {conj.modelo(ctx['grupo_modelo'])[1]}   código {conj.codigo['assinatura']} {conj.codigo['commit']}",
				  "scan  |  antes (valores por omissão, branco)  |  depois (vermelho)   ·   traço amarelo = 1 mm",
				  "valores alterados: " + (", ".join(f"{k} = {v:g}" for k, v in alt.items()) if alt else "nenhum")
				  + (f"   ·   {len(locais)} ajustes locais do limiar" if locais else "")]
		larg = sum(p.shape[1] for p in paineis) + 8 * 2
		tela = Image.new("RGB", (larg, base.shape[0] + 22 * len(linhas) + 14), (20, 20, 20))
		xx = 0
		for p in paineis:
			cv2.line(p, (10, 12), (10 + int(round(Z / ctx["mm"])), 12), (255, 230, 0), 3)
			tela.paste(Image.fromarray(p), (xx, 0))
			xx += p.shape[1] + 8
		fonte = None
		for nome_f in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
			try:
				fonte = ImageFont.truetype(nome_f, 15)
				break
			except OSError:
				continue
		if fonte is None:   # sem tipo de letra com acentos: escreve sem eles em vez de quadrados
			fonte = ImageFont.load_default()
			linhas = [unicodedata.normalize("NFKD", l).encode("ascii", "ignore").decode() for l in linhas]
		d = ImageDraw.Draw(tela)
		for i, l in enumerate(linhas):
			d.text((8, base.shape[0] + 8 + 22 * i), l, fill=(235, 235, 235), font=fonte)
		nome = time.strftime("%Y%m%d-%H%M%S") + "-" + re.sub(r"[^A-Za-z0-9]+", "_", item) + ".png"
		caminho = os.path.join(conj.trabalho, "imagens", nome)
		tela.save(caminho)
		return FileResponse(caminho, media_type="image/png", filename=nome)

	# ------------------------------------------------------------------ lotes
	@app.post("/api/lote")
	def api_lote(corpo: dict = Body(...)):
		pronto()
		tipo = corpo.get("tipo")
		params = _params(corpo.get("parametros"))
		if any(l.t1 is None for l in lotes.values()):
			raise HTTPException(409, "já há um teste a correr: cancela-o primeiro")
		if tipo == "marcadas":
			itens = sorted({item_id("f", m["folha"], m["numero_local"]) for m in marcacoes if m["folha"] in conj.folhas})
		elif tipo == "todas":
			itens = [item_id("f", k, n) for k in conj.folhas for n in sorted(conj.folha(k)["por_n"])]
		elif tipo == "arestas":
			itens = [item_id("a", r["pid"]) for r in conj.dados_treino()[0]]
		elif tipo == "fixadas":
			itens = [item_ok(i) for i in (corpo.get("itens") or [])][:60]
		else:
			raise HTTPException(422, "tipo de teste desconhecido")
		l = _Lote(motor, tipo, itens, params)
		lotes[l.id] = l
		for velho in list(lotes)[:-6]:
			lotes.pop(velho)
		return l.estado()

	@app.get("/api/lote/{ident}")
	def api_lote_estado(ident: str, desde: int = 0):
		if ident not in lotes:
			raise HTTPException(404, "teste desconhecido")
		return _limpo(lotes[ident].estado(max(0, desde)))

	@app.post("/api/lote/{ident}/cancelar")
	def api_lote_cancelar(ident: str):
		if ident not in lotes:
			raise HTTPException(404, "teste desconhecido")
		lotes[ident].cancelado = True
		return {"ok": True}

	@app.exception_handler(Exception)
	async def erro_geral(request, exc):
		return JSONResponse({"detail": f"{type(exc).__name__}: {exc}"}, status_code=500)

	app.mount("/", StaticFiles(directory=os.path.join(_AQUI, "pagina"), html=True), name="pagina")
	return app
