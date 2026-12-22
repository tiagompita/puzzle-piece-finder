"""Debugger da face sem sombra: configuração única, etapas em cache, API e isolamento, numa folha sintética."""
import dataclasses
import json
import os

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from src.desenho import maskcmp
from src.leitura import scan_face, segmentation as sg
from src.leitura.scan_face import PARAMS, STAGES, FaceParams
from synth import meadow_scan
from tools.diagnostico.extracao.face_debugger.motor import AJUSTE_MAX, Conjunto, Motor
from tools.diagnostico.extracao.face_debugger.servidor import FORMATO, criar_app

CHAVE = "folha_teste"


def _ficheiros(pasta):
	return {os.path.join(d, f): (os.path.getsize(os.path.join(d, f)), os.path.getmtime(os.path.join(d, f))) for d, _, fs in os.walk(pasta) for f in fs}


@pytest.fixture(scope="module")
def caso(tmp_path_factory):
	"""Uma pasta de dados só de leitura (folha sintética com sombra, 2 arestas pintadas) e o motor sobre ela."""
	dados, trabalho = tmp_path_factory.mktemp("dados"), tmp_path_factory.mktemp("trabalho")
	im, masks, _ = meadow_scan(sombra_mm=1.0)
	im.save(dados / (CHAVE + ".jpg"), quality=97)
	(dados / "alpes" / "scans").mkdir(parents=True)
	(dados / "alpes" / "puzzle.json").write_text(json.dumps({"calibration": {"desenho": {"corte_mm": [1.0, -1.0]}}}), encoding="utf-8")
	(dados / "alpes" / "scans" / "S0001.json").write_text(json.dumps({"id": "S0001", "file": "images/" + CHAVE + ".jpg"}), encoding="utf-8")
	with open(dados / "alpes" / "overrides.jsonl", "w", encoding="utf-8") as f:
		for i, m in enumerate(masks[:2]):
			c = max(cv2.findContours(np.uint8(m), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)[:, 0]
			f.write(json.dumps({"piece": f"P000{i + 1}", "scan_id": "S0001", "aresta_px": c.tolist()}) + "\n")
	antes = _ficheiros(dados)
	conj = Conjunto(str(dados), str(trabalho), folhas=(CHAVE,))
	motor = Motor(conj)
	return dict(dados=str(dados), trabalho=str(trabalho), conj=conj, motor=motor, antes=antes, cliente=TestClient(criar_app(motor, preparar=False)))


def _itens(caso):
	return [f"f:{CHAVE}:{n}" for n in sorted(caso["conj"].folha(CHAVE)["por_n"])]


# ---------------------------------------------------------------- configuração
def test_valores_iniciais_tem_uma_so_fonte():
	assert PARAMS == FaceParams() and PARAMS.diff() == {}
	spec = {p["nome"]: p for p in FaceParams.spec()}
	assert set(spec) == {f.name for f in dataclasses.fields(FaceParams)}
	for nome, p in spec.items():
		assert p["inicial"] == getattr(PARAMS, nome) and p["min"] <= p["inicial"] <= p["max"] and p["passo"] > 0 and 0 <= p["etapa"] < len(STAGES)
	assert sum(p["principal"] for p in spec.values()) == 11
	with pytest.raises(dataclasses.FrozenInstanceError):
		PARAMS.prob_limiar = 0.5


@pytest.mark.parametrize("mau", [{"prob_limiar": float("nan")}, {"prob_limiar": float("inf")}, {"prob_limiar": 9}, {"xpto": 1}, {"prob_limiar": "0.4"},
                                 {"rep_tentativas": 2.5}, {"ref_area_min": 5, "ref_area_max": 2}, {"prob_limiar": None}, {"prob_limiar": True}])
def test_configuracao_recusa_valores_invalidos(mau):
	with pytest.raises((ValueError, TypeError)):
		FaceParams.from_dict(mau)


def test_etapa_de_um_valor_alterado():
	troca = lambda **k: dataclasses.replace(PARAMS, **k)
	assert PARAMS.stage(PARAMS) == len(STAGES)
	assert PARAMS.stage(troca(banda_fora_mm=.9)) == 0 and PARAMS.stage(troca(prob_limiar=.45)) == 1
	assert PARAMS.stage(troca(rep_raio_mm=.8)) == 2 and PARAMS.stage(troca(suave_livre_mm=.5)) == 3
	assert PARAMS.stage(troca(suave_livre_mm=.5, prob_limiar=.45)) == 1


# ---------------------------------------------------------------- motor
def test_previsao_igual_a_execucao_direta(caso):
	"""A face do debugger com os valores iniciais é a que `segment_scan(face_models=…)` devolve na folha inteira."""
	conj, motor = caso["conj"], caso["motor"]
	modelos, _ = conj.modelo()
	rgb, _ = conj.imagem(CHAVE)
	r = sg.segment_scan(Image.fromarray(rgb), dpi=300, normalize_rotation=False, face_models=modelos, shadow_shifts_mm=conj.shifts)
	folha = conj.folha(CHAVE)
	vistos = 0
	for item in _itens(caso):
		n = int(item.rsplit(":", 1)[1])
		meu = folha["pecas"][folha["por_n"][n]]
		p = next(p for p in r["pieces"] if np.array_equal(np.int32(p["contour"]).reshape(-1, 2), meu["contour"]))
		out = motor.calcular(item)
		assert out["motivos"] == list(p.get("face_review") or [])
		if p.get("face_contour") is None:
			assert out["face"] is None
			continue
		assert np.allclose(out["face"], np.asarray(p["face_contour"], float), atol=1e-6)
		vistos += 1
	assert vistos >= 3


def test_etapas_em_cache_dao_o_mesmo_que_calcular_de_raiz(caso):
	item = _itens(caso)[0]
	quente = caso["motor"]
	quente.calcular(item, sessao="q")
	for mudanca in (dict(suave_livre_mm=.45), dict(rep_raio_mm=.9), dict(prob_limiar=.47), dict(peso_floresta=.4), dict(patch_textura=3.0), {}):
		params = dataclasses.replace(PARAMS, **mudanca)
		a = quente.calcular(item, params, sessao="q")
		b = Motor(caso["conj"]).calcular(item, params)
		assert (a["face"] is None) == (b["face"] is None) and a["motivos"] == b["motivos"]
		if a["face"] is not None:
			assert np.array_equal(a["face"], b["face"])
		assert a["etapa"] <= PARAMS.stage(params) or not mudanca
	assert quente.calcular(item, PARAMS, sessao="q")["etapa"] == len(STAGES)   # nada refeito
	ref = quente.referencia(item)
	assert np.array_equal(ref["face"], Motor(caso["conj"]).calcular(item)["face"])   # a referência não se contamina


def test_duas_sessoes_na_mesma_peca_nao_se_estorvam(caso):
	item, motor = _itens(caso)[1], caso["motor"]
	pa, pb = dataclasses.replace(PARAMS, prob_limiar=.40), dataclasses.replace(PARAMS, prob_limiar=.50)
	a1, b1 = motor.calcular(item, pa, sessao="a"), motor.calcular(item, pb, sessao="b")
	a2, b2 = motor.calcular(item, pa, sessao="a"), motor.calcular(item, pb, sessao="b")
	assert a2["etapa"] == len(STAGES) and b2["etapa"] == len(STAGES)
	assert np.array_equal(a1["face"], a2["face"]) and np.array_equal(b1["face"], b2["face"]) and not np.array_equal(a1["face"], b1["face"])


def test_medidas_distinguem_alteracao_de_erro_comprovado(caso):
	motor = caso["motor"]
	com = next(i for i in _itens(caso) if motor.contexto(i)["gt"] is not None)
	sem = next(i for i in _itens(caso) if motor.contexto(i)["gt"] is None)
	r = motor.calcular(com, dataclasses.replace(PARAMS, prob_limiar=.55))
	m = motor.medir(com, r["face"], r["motivos"])
	assert m["referencia_manual"] and {"gt", "gt_ref", "ganho_mm2", "perda_mm2", "estreitos", "curvas", "classe"} <= set(m) and not m["igual"]
	r = motor.calcular(sem)
	m = motor.medir(sem, r["face"], r["motivos"])
	assert not m["referencia_manual"] and "gt" not in m and m["igual"] and m["ganho_mm2"] == 0


# ---------------------------------------------------------------- API
def test_api_calcula_e_recusa(caso):
	c, item = caso["cliente"], _itens(caso)[0]
	ix = c.get("/api/indice").json()
	assert len(ix["parametros"]) == len(dataclasses.fields(FaceParams)) and ix["folhas"][0]["chave"] == CHAVE and len(ix["arestas"]) == 2
	r = c.post("/api/calcular", json={"item": item, "parametros": PARAMS.to_dict(), "seq": 7, "medir": True, "final": True})
	assert r.status_code == 200 and r.json()["seq"] == 7 and r.json()["medidas"]["igual"]
	assert c.post("/api/calcular", json={"item": item, "parametros": {"prob_limiar": 5}}).status_code == 422
	assert c.post("/api/calcular", json={"item": item, "parametros": {"xpto": 1}}).status_code == 422
	assert c.post("/api/calcular", json={"item": "f:outra:1", "parametros": {}}).status_code == 404
	assert c.post("/api/calcular", json={"item": "../../x", "parametros": {}}).status_code == 404
	assert c.get("/api/imagem", params=dict(folha="../alpes/puzzle", x=0, y=0, w=10, h=10)).status_code == 404
	img = c.get("/api/imagem", params=dict(folha=CHAVE, x=-50, y=-50, w=120, h=120))   # interseta com a folha antes de cortar
	assert img.status_code == 200 and img.headers["x-origem"] == "0,0"
	assert c.get("/api/imagem", params=dict(folha=CHAVE, x=99999, y=0, w=10, h=10)).status_code == 416
	cam = c.post("/api/camadas", json={"item": item, "parametros": {}}).json()
	assert {"semente", "face_sombra", "limiar", "protegida", "final", "probabilidade"} <= set(cam)
	x, y = cam["final"][10]
	insp = c.post("/api/inspecionar", json={"item": item, "parametros": {}, "x": x, "y": y}).json()
	assert len(insp["d_mm"]) == len(insp["luminancia"]) == len(insp["probabilidade"]) == len(insp["floresta1"]) and "erro_manual_mm" in insp


def test_api_experiencias_validadas_e_sem_mudar_os_valores_iniciais(caso):
	c, item = caso["cliente"], _itens(caso)[0]
	params = dict(PARAMS.to_dict(), rep_raio_mm=.9)
	corpo = {"nome": "raio maior", "notas": "teste", "item": item, "parametros": params}
	so = c.post("/api/experiencias", json=dict(corpo, so_devolver=True))
	assert so.status_code == 200 and c.get("/api/experiencias").json() == []   # exportar não guarda
	d = c.post("/api/experiencias", json=corpo).json()
	assert d["formato"] == FORMATO and d["alterados"] == {"rep_raio_mm": .9} and d["folha"]["sha256"] and d["codigo"]["assinatura"] and d["modelo"] and d["resolucao_dpi"] == 300
	assert c.post("/api/experiencias", json=corpo).status_code == 409
	assert c.post("/api/experiencias", json=dict(corpo, substituir=True)).status_code == 200
	aberta = c.get("/api/experiencias/raio maior").json()
	assert aberta["parametros"] == params and aberta["item"] == item and aberta["avisos"] == []
	cru = c.get("/api/experiencias/raio maior", params={"cru": True}).json()
	assert c.post("/api/validar", json=cru).status_code == 200
	for mau in (dict(cru, surpresa=1), dict(cru, formato=FORMATO + 1), dict(cru, parametros=dict(params, xpto=1)), dict(cru, parametros=dict(params, prob_limiar=None)),
	            dict(cru, parametros=dict(params, ref_area_min=5, ref_area_max=2))):
		assert c.post("/api/validar", json=mau).status_code == 422
	assert c.post("/api/validar", json=dict(cru, codigo={"assinatura": "outra"})).json()["avisos"]
	for nome in ("../fora", "a/b", "", "x" * 80, "..", "con\\x"):
		assert c.post("/api/experiencias", json=dict(corpo, nome=nome)).status_code == 422
	assert c.delete("/api/experiencias/raio maior").status_code == 200 and c.get("/api/experiencias/raio maior").status_code == 404
	assert PARAMS == FaceParams() and scan_face.PARAMS is PARAMS


def test_api_lote_termina_resume_e_cancela(caso):
	c = caso["cliente"]
	lote = c.post("/api/lote", json={"tipo": "todas", "parametros": dict(PARAMS.to_dict(), prob_limiar=.5)}).json()
	motor = caso["motor"]
	fim = _esperar(c, lote["id"])
	assert fim["feitas"] == fim["total"] == len(_itens(caso)) and fim["resumo"]["pecas"] == fim["total"] and fim["resumo"]["mudaram"] >= 1
	assert {"estreitos_novas", "curvas_resolvidas", "motivos_mudaram", "classe_mudou"} <= set(fim["resumo"])
	with motor.interativo():   # com a interface ocupada o lote espera; cancelado, acaba sem fazer as peças
		lote = c.post("/api/lote", json={"tipo": "arestas", "parametros": {}}).json()
		assert c.post("/api/lote", json={"tipo": "todas", "parametros": {}}).status_code == 409
		assert c.post(f"/api/lote/{lote['id']}/cancelar").status_code == 200
	fim = _esperar(c, lote["id"])
	assert fim["cancelado"] and fim["feitas"] < fim["total"] and "resumo" not in fim
	assert c.post("/api/lote", json={"tipo": "xpto", "parametros": {}}).status_code == 422


def _esperar(c, ident):
	import threading
	pronto = threading.Event()
	for _ in range(2000):
		st = c.get(f"/api/lote/{ident}").json()
		if st["terminado"]:
			return st
		pronto.wait(0.05)
	raise AssertionError("o lote não terminou")


def test_nada_escrito_na_pasta_de_dados(caso):
	"""Corre no fim do módulo: a pasta de dados fica byte a byte como estava e o trabalho só tem as pastas do debugger."""
	assert _ficheiros(caso["dados"]) == caso["antes"]
	assert set(os.listdir(caso["trabalho"])) == {"cache", "modelos", "experiencias", "imagens"}
	assert not [f for _, _, fs in os.walk(caso["trabalho"]) for f in fs if f.endswith((".pkl", ".pickle"))]


# ---------------------------------------------------------------- ajustes locais do limiar
def test_limiar_local_so_muda_perto_do_ponto():
	thr = scan_face.local_threshold((200, 300), .43, [(150, 100, .3, 1.0)], .0847)
	assert thr[100, 150] == pytest.approx(.73, abs=1e-3) and thr[0, 0] == pytest.approx(.43) and thr[100, 299] == pytest.approx(.43, abs=1e-4)
	assert scan_face.local_threshold((10, 10), .43, [(5, 5, .9, 1.0)], .0847).max() == pytest.approx(.98)


def test_ajuste_local_muda_so_a_zona_dele_e_sem_ajustes_e_igual(caso):
	motor = caso["motor"]
	item = next(i for i in _itens(caso) if motor.contexto(i)["gt"] is not None)
	ctx = motor.contexto(item)
	base = motor.calcular(item, sessao="l")
	assert np.array_equal(motor.calcular(item, sessao="l", locais=())["face"], base["face"])
	x, y = base["face"][len(base["face"]) // 3]
	r = motor.calcular(item, sessao="l", locais=[(x, y, .45, .8)])
	assert r["etapa"] == 1   # as florestas não se refazem
	h, w = ctx["janela"].shape[:2]
	m0, m1 = (maskcmp.fill_contour(np.asarray(f, float) - ctx["off"], (h, w)) for f in (base["face"], r["face"]))
	dif = np.uint8(m0 != m1)
	assert dif.any() and m1.sum() < m0.sum()   # menos peça onde o limiar subiu
	gy, gx = np.mgrid[:h, :w]
	longe = dif & np.uint8(np.hypot(gx + ctx["off"][0] - x, gy + ctx["off"][1] - y) * ctx["mm"] > 3.5)
	# longe do ponto só a cintilação de um píxel do contorno reamostrado, nunca uma zona
	assert not cv2.erode(longe, np.ones((3, 3), np.uint8)).any()
	assert motor.calcular(item, sessao="l", locais=[(x, y, .45, .8)])["etapa"] == len(STAGES)   # em cache
	assert np.array_equal(motor.calcular(item, sessao="l")["face"], base["face"])   # tirar o ajuste volta ao início
	assert np.array_equal(motor.referencia(item)["face"], base["face"])


def test_ajustar_a_pintura_aproxima_e_nao_grava(caso):
	motor = caso["motor"]
	com = next(i for i in _itens(caso) if motor.contexto(i)["gt"] is not None)
	sem = next(i for i in _itens(caso) if motor.contexto(i)["gt"] is None)
	r = motor.ajustar_a_pintura(com)
	assert r["medidas"][-1]["d_mean"] <= r["medidas"][0]["d_mean"] + 1e-9 and all(abs(d) <= AJUSTE_MAX + 1e-9 for _, _, d, _ in r["locais"])
	assert "erro" in motor.ajustar_a_pintura(sem)


def test_api_ajustes_locais_validados_e_guardados_na_experiencia(caso):
	c, motor = caso["cliente"], caso["motor"]
	item = next(i for i in _itens(caso) if motor.contexto(i)["gt"] is not None)
	f = c.post("/api/calcular", json={"item": item, "parametros": {}}).json()["face"]
	loc = [[round(f[5][0], 1), round(f[5][1], 1), .3, .8]]
	r = c.post("/api/calcular", json={"item": item, "parametros": {}, "locais": loc, "medir": True}).json()
	assert r["face"] != f and not r["medidas"]["igual"]
	for mau in ([[1, 2, 9, .8]], [[1, 2, .1, .05]], [[1, 2, .1]], [[1, 2, True, .8]], "x", [[1, 2, .1, .8]] * 3001):
		assert c.post("/api/calcular", json={"item": item, "parametros": {}, "locais": mau}).status_code == 422
	aj = c.post("/api/ajustar", json={"item": item, "parametros": {}}).json()
	assert aj["locais"] and len(aj["medidas"]) == 7
	d = c.post("/api/experiencias", json={"nome": "com-locais", "item": item, "parametros": {}, "locais": loc}).json()
	assert d["locais"] == loc and c.get("/api/experiencias/com-locais").json()["locais"] == loc
	assert c.post("/api/validar", json=dict(d, locais=[[0, 0, 5, 1]])).status_code == 422
	assert c.delete("/api/experiencias/com-locais").status_code == 200
	assert PARAMS == FaceParams()


def test_trocos_dividem_a_face_e_mexer_num_so_muda_esse_lado(caso):
	motor, c = caso["motor"], caso["cliente"]
	item = next(i for i in _itens(caso) if motor.contexto(i)["gt"] is not None)
	t = motor.trocos(item)
	assert "erro" not in t
	tr = t["trocos"]
	assert sum(q["parte"] == "canto" for q in tr) == 4 and sum(q["parte"] == "lateral" for q in tr) == 4
	assert all(q["ancoras"] and q["partes"] and all(len(a) >= 2 for a in q["partes"]) for q in tr)
	lat = max((q for q in tr if q["parte"] == "lateral"), key=lambda q: len(q["ancoras"]))
	ctx = motor.contexto(item)
	base = motor.calcular(item, sessao="t")
	r = motor.calcular(item, sessao="t", locais=[(x, y, -.25, t["raio_mm"]) for x, y in lat["ancoras"]])
	h, w = ctx["janela"].shape[:2]
	m0, m1 = (maskcmp.fill_contour(np.asarray(f, float) - ctx["off"], (h, w)) for f in (base["face"], r["face"]))
	dif = np.uint8(m0 != m1)
	assert dif.any() and m1.sum() > m0.sum()   # mais peça onde o limiar desceu
	anc = np.asarray(lat["ancoras"], float) - ctx["off"]
	gy, gx = np.mgrid[:h, :w]
	perto = np.min([np.hypot(gx - a[0], gy - a[1]) for a in anc], axis=0) * ctx["mm"] <= 4.0
	assert not cv2.erode(dif & np.uint8(~perto), np.ones((3, 3), np.uint8)).any()   # longe do lado: nada
	assert c.post("/api/trocos", json={"item": item, "parametros": {}}).json()["trocos"] == json.loads(json.dumps(tr))
	assert c.post("/api/trocos", json={"item": item, "parametros": {}, "locais": [[1, 2, 9, .8]]}).status_code == 422
