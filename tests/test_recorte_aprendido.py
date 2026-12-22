"""Corte aprendido com os recortes manuais (2026-12-14): ``src/desenho/recorte_aprendido.py`` puro sobre peças sintéticas
(aprende a tirar uma faixa escura que a silhueta lida inclui) e a sua entrada em «Escolher recortes» como mais um
nível (só com modelo; sem modelo nada muda; um voto de antes volta a pedir-se; a amostra alarga-se uma vez)."""
import hashlib
import os
import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from test_server_grupos import _env  # noqa: E402
from test_recortes_voto import DESENHO  # noqa: E402

from src.desenho import recorte_aprendido as APR  # noqa: E402
from src.interface import recortes_voto as RV  # noqa: E402

MM = 0.0847


def _peca(seed: int):
	"""Uma peça clara sobre papel verde com uma faixa quase preta por baixo (a sombra), que a silhueta lida apanha:
	``(rgb, silhueta, verdade)``."""
	rng = np.random.default_rng(seed)
	H = W = 200
	rgb = np.zeros((H, W, 3), np.uint8)
	rgb[:] = (40, 150, 60)
	x0, y0 = 40 + int(rng.integers(-6, 6)), 40 + int(rng.integers(-6, 6))
	x1, y1 = 150 + int(rng.integers(-6, 6)), 150 + int(rng.integers(-6, 6))
	faixa = int(rng.integers(9, 14))                                 # ≈ 0,8–1,2 mm de sombra
	rgb[y0:y1, x0:x1] = (200 + int(rng.integers(-15, 15)), 205, 215)
	rgb[y1:y1 + faixa, x0:x1] = (22, 22, 24)
	rgb = np.clip(rgb.astype(int) + rng.integers(-4, 5, rgb.shape), 0, 255).astype(np.uint8)
	gt = np.zeros((H, W), bool)
	gt[y0:y1, x0:x1] = True
	sil = np.zeros((H, W), bool)
	sil[y0:y1 + faixa, x0:x1] = True
	return rgb, sil, gt


def test_aprende_a_tirar_a_faixa_escura():
	X, Y = [], []
	rng = np.random.default_rng(0)
	for k in range(12):
		rgb, sil, gt = _peca(k)
		f, faixa, _ = APR.sinais(rgb, sil, sil, MM)
		assert f.shape == sil.shape + (19,) and f.dtype == np.float32
		ys, xs = np.nonzero(faixa)
		s = rng.choice(len(ys), 800, replace=False)
		X.append(f[ys[s], xs[s]])
		Y.append(gt[ys[s], xs[s]].astype(np.int32))
	rt = APR._treina(np.vstack(X), np.concatenate(Y))
	rgb, sil, gt = _peca(99)
	f, faixa, ds = APR.sinais(rgb, sil, sil, MM)
	m = APR.prever(rt, f, faixa, ds) & sil
	assert (m ^ gt).sum() < 0.25 * (sil ^ gt).sum()                 # quase toda a faixa sai, a peça fica
	assert (gt & ~m).sum() < 0.02 * gt.sum()
	m2 = APR.prever(APR._treina(np.vstack(X), np.concatenate(Y)), f, faixa, ds) & sil
	assert (m == m2).all()                                          # treino determinista


def test_janela_fora_da_folha_repete_a_borda():
	rgb = np.arange(5 * 6 * 3, dtype=np.uint8).reshape(5, 6, 3)
	w = APR._janela(rgb, (-2, -1), (9, 10))
	assert w.shape == (9, 10, 3) and (w[1:6, 2:8] == rgb).all() and (w[0, 0] == rgb[0, 0]).all() and (w[8, 9] == rgb[4, 5]).all()


@pytest.fixture
def env(tmp_path):
	gui, cl, ids = _env(tmp_path)
	RV.forget()
	APR.forget()
	cal = dict(gui.pr.profile.calibration or {})
	cal["desenho"] = dict(DESENHO)
	gui.pr.profile.calibration = cal
	return gui, cl, ids


def test_sem_modelo_nada_muda(env):
	gui, cl, ids = env
	assert not APR.pode(gui.pr) and not APR.pronto(gui.pr) and APR.ident(gui.pr) == ""
	assert RV.niveis(gui.pr) == RV.NIVEIS
	e = cl.get("/api/recortes_voto").json()
	assert e["amostra"] and set(e["resumo"]["niveis"]) == set(RV.NIVEIS)
	assert not APR.a_treinar(gui.pr) and RV.alargar_amostra(gui.pr) is None
	pid = e["itens"][0]["pid"]
	# o interruptor ligado sem modelo desenha o corte de hoje, igual
	from src.desenho import render as R
	a = R.piece_ready(RV._Vista(gui.pr, RV.desenho_de(gui.pr, "hoje")), pid)[0]
	b = R.piece_ready(RV._Vista(gui.pr, RV.desenho_de(gui.pr, RV.APRENDIDO)), pid)[0]
	assert (a == b).all()
	with pytest.raises(ValueError):
		APR.treinar(gui.pr)


def test_com_modelo_e_mais_um_nivel_e_os_votos_de_antes_voltam_a_pedir_se(env, monkeypatch):
	import cv2
	gui, cl, ids = env
	e = cl.get("/api/recortes_voto").json()
	pid = e["itens"][0]["pid"]
	n0 = len(e["itens"])
	antes = cl.get(f"/api/recortes_voto/{pid}").json()["opcoes"]
	assert cl.post("/api/recortes_voto/votar", json={"pid": pid, "voto": antes[0]}).status_code == 200
	assert cl.get("/api/recortes_voto").json()["progresso"]["feitas"] == 1

	monkeypatch.setattr(APR, "pronto", lambda project: True)
	monkeypatch.setattr(APR, "ident", lambda project: "teste")
	monkeypatch.setattr(APR, "mascara_de", lambda project, p, sil, mm: cv2.erode(sil.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
	RV.forget()
	assert RV.niveis(gui.pr) == RV.NIVEIS + (RV.APRENDIDO,)
	e2 = cl.get("/api/recortes_voto").json()
	assert RV.APRENDIDO in e2["resumo"]["niveis"]
	assert e2["progresso"]["feitas"] == 0 and e2["itens"][0]["voto"] is None      # o voto de antes não tinha esta opção
	assert RV.votos(gui.pr)[pid]["voto"] is not None                               # mas fica guardado (o par da comparação)
	assert (RV.ler_amostra(gui.pr) or {}).get("aprendido")                         # a amostra alargou-se (uma vez)
	assert len(e2["itens"]) >= n0 and RV.alargar_amostra(gui.pr) is None
	ops = RV.opcoes(gui.pr, pid)
	assert sorted(nv for o in ops for nv in o["niveis"]) == sorted(RV.niveis(gui.pr))
	apr = next(o for o in ops if RV.APRENDIDO in o["niveis"])
	hoje = next(o for o in ops if "hoje" in o["niveis"])
	assert apr is not hoje and ((apr["rgba"][..., 3] > 127) ^ (hoje["rgba"][..., 3] > 127)).sum() >= RV.IGUAL_PX
	p = cl.get(f"/api/recortes_voto/{pid}").json()
	assert p["voto"] is None and len(p["opcoes"]) == len(ops) and "niveis" not in p
	j = cl.post("/api/recortes_voto/votar", json={"pid": pid, "voto": apr["letra"]}).json()
	assert j["voto"] == apr["niveis"][0]
	e3 = cl.get("/api/recortes_voto").json()
	assert e3["progresso"]["feitas"] == 1 and e3["resumo"]["niveis"][RV.APRENDIDO]["votos"] == 1
	assert cl.get(f"/api/recortes_voto/{pid}").json()["voto"] == apr["letra"]


def test_modelo_novo_da_uma_ronda_so_das_zonas_onde_o_aprendido_perdeu(env, monkeypatch):
	import cv2
	gui, cl, ids = env
	cl.get("/api/recortes_voto")
	modelo = {"id": "m1"}
	monkeypatch.setattr(APR, "pronto", lambda project: True)
	monkeypatch.setattr(APR, "ident", lambda project: modelo["id"])
	monkeypatch.setattr(APR, "mascara_de", lambda project, p, sil, mm: cv2.erode(sil.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
	# duas zonas inventadas (pelo id), para o teste não depender do tabuleiro
	monkeypatch.setattr(RV, "_zona", lambda project, pid: "a" if int(hashlib.sha1(pid.encode()).hexdigest(), 16) % 2 else "b")
	monkeypatch.setattr(RV, "RONDA_MIN", 2)
	RV.forget()
	e = cl.get("/api/recortes_voto").json()
	am1 = RV.ler_amostra(gui.pr)
	assert am1.get("modelo") == "m1" and RV.nova_ronda(gui.pr) is None
	# vota: na zona «a» o aprendido, na zona «b» outro desenho
	votadas = {"a": [], "b": []}
	for it in e["itens"]:
		z = RV._zona(gui.pr, it["pid"])
		if len(votadas[z]) >= 3:
			continue
		ops = RV.opcoes(gui.pr, it["pid"])
		o = next(o for o in ops if (RV.APRENDIDO in o["niveis"]) == (z == "a"))
		assert cl.post("/api/recortes_voto/votar", json={"pid": it["pid"], "voto": o["letra"]}).status_code == 200
		votadas[z].append(it["pid"])
	assert len(votadas["a"]) >= 2 and len(votadas["b"]) >= 2
	assert RV.zonas_fracas(gui.pr) == {"b": (0, len(votadas["b"]))}
	assert RV.nova_ronda(gui.pr) is None                                           # mesmo modelo: nada muda
	# re-treino: ronda nova só com peças da zona «b»; os votos de antes deixam de contar mas ficam guardados
	modelo["id"] = "m2"
	RV.forget()
	e2 = cl.get("/api/recortes_voto").json()
	am2 = RV.ler_amostra(gui.pr)
	assert am2["ronda"] == 2 and am2["modelo"] == "m2" and list(am2["zonas"]) == ["b"]
	assert e2["itens"] and all(RV._zona(gui.pr, it["pid"]) == "b" for it in e2["itens"])
	assert set(votadas["b"]) <= {it["pid"] for it in e2["itens"]} and e2["progresso"]["feitas"] == 0
	assert all(RV.votos(gui.pr)[p]["voto"] is not None for p in votadas["a"] + votadas["b"])
	pid = votadas["b"][0]
	assert cl.get(f"/api/recortes_voto/{pid}").json()["voto"] is None
	letra = cl.get(f"/api/recortes_voto/{pid}").json()["opcoes"][0]
	assert cl.post("/api/recortes_voto/votar", json={"pid": pid, "voto": letra}).status_code == 200
	e3 = cl.get("/api/recortes_voto").json()
	assert e3["progresso"]["feitas"] == 1 and RV.votos(gui.pr)[pid]["ronda"] == 2
	assert RV.nova_ronda(gui.pr) is None and RV.ler_amostra(gui.pr)["ronda"] == 2


def test_encaixe_so_le_o_corte_aprendido_com_bloco_no_perfil_e_modelo(env, monkeypatch):
	import cv2
	from src.encaixe import fit
	gui, cl, ids = env
	pr = gui.pr
	cal = dict(pr.profile.calibration or {})
	cal[fit.CALIB_KEY] = dict(cal.get(fit.CALIB_KEY) or {}, erosion_mm=0.6, t_abs=2.5)
	pr.profile.calibration = cal
	base = fit.calibration(pr)
	assert base.forma == "" and "forma" not in base.to_dict() and base.erosion_mm == 0.6
	cal[fit.CALIB_KEY]["aprendido"] = {"erosion_mm": 0.0, "t_abs": 1.8, "testar_desligadas": ["testar_3"]}
	assert fit.calibration(pr) == base                                             # bloco sem modelo: tudo como antes
	monkeypatch.setattr(APR, "pronto", lambda project: True)
	monkeypatch.setattr(APR, "ident", lambda project: "teste")
	chamadas = []

	def mascara(project, p, sil, mm):
		chamadas.append(p)
		return cv2.erode(sil.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
	monkeypatch.setattr(APR, "mascara_de", mascara)
	APR.forget()
	c = fit.calibration(pr)
	assert c.forma == "teste" and c.erosion_mm == 0.0 and c.t_abs == 1.8 and c.testar_off == ("testar_3",)
	assert c.margin_min == base.margin_min and c.to_dict()["forma"] == "teste"
	cal[fit.CALIB_KEY]["aprendido"]["ligado"] = False
	assert fit.calibration(pr) == base                                             # o interruptor
	cal[fit.CALIB_KEY]["aprendido"].pop("ligado")
	pid = next(p for p in sorted(pr.pieces) if pr.shape(p) is not None and pr.shape(p).ok)
	sh = APR.forma(pr, pid)
	assert sh is not None and sh.ok and chamadas == [pid]
	assert APR.forma(pr, pid) is sh and chamadas == [pid]                          # em memória
	cache = fit._Cache(pr, c)
	assert cache.shape(pid) is sh and fit._Cache(pr, base).shape(pid) is pr.shape(pid)
	assert abs(sh.area_mm2 - pr.shape(pid).area_mm2) > 1.0 if hasattr(sh, "area_mm2") else True
	assert fit.strip_key(pr, pid, c.forma) != fit.strip_key(pr, pid)
	assert cache.strip(pid).shape == (4, fit.N_STRIP, 3) and cache.eroded(pid) is not None
	cache.save()
	assert os.path.exists(APR.formas_path(pr))
	APR.forget()
	sh2 = APR.forma(pr, pid)                                                       # do disco, sem voltar ao modelo
	assert chamadas == [pid] and np.allclose(sh2.c, sh.c, atol=1e-3)
	monkeypatch.setattr(APR, "forma", lambda project, p: None)
	assert fit._Cache(pr, c).shape(pid) is pr.shape(pid)                           # sem forma aprendida: a do índice


def test_desenho_do_tabuleiro_usa_o_corte_aprendido_so_com_interruptor_e_modelo(env, monkeypatch):
	"""2026-12-15 («ligar agora»): com ``calibration.desenho.aprendido`` e modelo, a peça do tabuleiro desenha-se no
	corte aprendido, a regra entra nas chaves (peças prontas, encosto) e a máscara vem do contorno guardado."""
	import cv2
	from src.desenho import render as R, sombra as SB
	gui, cl, ids = env
	pr = gui.pr
	pid = next(p for p in sorted(pr.pieces) if R.piece_ready(pr, p) is not None and not R.has_aresta(pr, p))
	antes, chave0, v0 = R.piece_ready(pr, pid)[0], R.draw_params(pr), SB._version(pr)
	pr.profile.calibration["desenho"]["aprendido"] = True
	assert R.draw_params(pr) == chave0 and (R.piece_ready(pr, pid)[0] == antes).all()   # sem modelo: tudo igual
	monkeypatch.setattr(APR, "pronto", lambda project: True)
	monkeypatch.setattr(APR, "ident", lambda project: "teste")
	chamadas = []

	def mascara(project, p, sil, mm):
		chamadas.append(p)
		return cv2.erode(sil.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
	monkeypatch.setattr(APR, "mascara_de", mascara)
	APR.forget()
	dp = R.draw_params(pr)
	assert dp != chave0 and SB._version(pr) != v0 and dp[dp.index("aprendido") + 1] == "teste"
	a = R.piece_ready(pr, pid)[0]
	assert chamadas == [pid] and ((a[..., 3] > 127) ^ (antes[..., 3] > 127)).sum() > 50
	b = R.piece_ready(pr, pid)[0]
	assert chamadas == [pid] and (a == b).all()                                    # do contorno em memória
	APR.guardar_formas(pr)
	APR.forget()
	c = R.piece_ready(pr, pid)[0]
	assert chamadas == [pid] and (a == c).all()                                    # do disco, sem voltar ao modelo
	pr.profile.calibration["desenho"]["aprendido"] = False
	assert R.draw_params(pr) == chave0 and (R.piece_ready(pr, pid)[0] == antes).all()   # o interruptor


def test_forma_e_desenho_em_vetor_ficam_no_disco_para_o_proximo_arranque(env, monkeypatch):
	"""2026-12-15 (arranque lento no PC do Tiago): a forma analisada do corte aprendido e a máscara do desenho em vetor
	gravam-se em ``render/``; depois de esquecer tudo (= novo arranque) lêem-se do disco iguais, sem analisar nem
	desenhar de novo; mudar o código da forma deita-as fora."""
	import cv2
	from src.encaixe import fit
	from src.desenho import render as R, vetor as VT
	from src.leitura import shape as SHP
	gui, cl, ids = env
	pr = gui.pr
	cal = dict(pr.profile.calibration or {})
	cal[fit.CALIB_KEY] = dict(cal.get(fit.CALIB_KEY) or {}, erosion_mm=0.6, t_abs=2.5, aprendido={"erosion_mm": 0.0})
	pr.profile.calibration = cal
	monkeypatch.setattr(APR, "pronto", lambda project: True)
	monkeypatch.setattr(APR, "ident", lambda project: "teste")
	monkeypatch.setattr(APR, "mascara_de",
						lambda project, p, sil, mm: cv2.erode(sil.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)
	APR.forget()
	pids = [p for p in sorted(pr.pieces) if pr.shape(p) is not None and pr.shape(p).ok][:4]
	formas = {p: APR.forma(pr, p) for p in pids}
	assert all(s is not None and s.ok for s in formas.values())
	pr.profile.calibration.setdefault("desenho", {})["vetor"] = True
	R._vetores.clear()
	prontas = {p: R.piece_ready(pr, p) for p in pids}
	assert len(R._vetores_de(pr)["m"]) >= len(pids)                                # o desenho passou pelo vetor
	APR.guardar_formas(pr)
	R.guardar_vetores(pr)
	assert os.path.exists(APR.shapes_path(pr)) and os.path.exists(R.vetores_path(pr))

	def nao(*a, **k):
		raise AssertionError("calculado de novo")
	APR.forget()
	R._vetores.clear()
	monkeypatch.setattr(APR, "analyse", nao, raising=False)
	monkeypatch.setattr(SHP, "analyse", nao)
	monkeypatch.setattr(VT, "mascara", nao)
	for p in pids:
		s = APR.forma(pr, p)
		assert s.cls == formas[p].cls and np.array_equal(s.c, formas[p].c) and np.array_equal(s.vec, formas[p].vec)
		assert [x.chord_mm for x in s.sides] == [x.chord_mm for x in formas[p].sides]
		r = R.piece_ready(pr, p)
		assert all((x is None and y is None) or np.array_equal(np.asarray(x), np.asarray(y))
				   for x, y in zip(r, prontas[p]))
	APR.forget()
	monkeypatch.setattr(APR, "_SHAPE_SIG", "outro código")
	assert APR._formas_de(pr, "teste")["sh"] == {}                                # código da forma mudou: recalcula
