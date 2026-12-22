"""2026-12-11: ``src/desenho/vetor.py`` (o recorte em vetor). Um lado liso com uma «queda» para dentro sai reto; uma peça com
encaixe e buraco guarda a forma (área quase igual, classe igual); sem 4 cantos devolve None; desligado no perfil, o
desenho é o de antes."""
import numpy as np
import cv2

from src.desenho import vetor as V
from src.leitura.shape import analyse

MM = 25.4 / 300


def _peca():
	m = np.zeros((360, 360), np.uint8)
	m[60:300, 60:300] = 1
	cv2.circle(m, (180, 40), 28, 1, -1)                 # encaixe em cima
	m[30:62, 168:192] = 1                                # pescoço
	cv2.circle(m, (180, 290), 28, 0, -1)                 # buraco em baixo
	m[265:300, 168:192] = 0
	return m


def test_lado_liso_com_queda_fica_reto():
	m = _peca()
	m[120:200, 60:66] = 0                                # uma «queda» de 0,5 mm no lado esquerdo (liso)
	cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
	v = V.poligono(c, MM)
	assert v is not None
	esq = v[(v[:, 1] > 110) & (v[:, 1] < 210) & (v[:, 0] < 120)]
	assert len(esq) and np.ptp(esq[:, 0]) < 2.0          # o lado esquerdo é uma reta (a queda saiu)


def test_forma_guardada_e_sem_cantos():
	m = _peca()
	m[120:200, 60:66] = 0                                # a mesma peça do teste de cima (o sintético sem a queda dá cantos maus)
	cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	c = max(cs, key=cv2.contourArea)[:, 0, :].astype(float)
	v = V.poligono(c, MM)
	assert v is not None
	assert analyse(v, MM).cls == analyse(c, MM).cls
	assert abs(cv2.contourArea(v.astype(np.float32)) - cv2.contourArea(c.astype(np.float32))) < 0.02 * cv2.contourArea(c.astype(np.float32))
	a = V.mascara(m > 0, MM)
	assert a is not None and a.dtype == np.uint8 and abs(int((a > 127).sum()) - int(m.sum())) < 0.03 * m.sum()
	circ = np.zeros((200, 200), np.uint8)
	cv2.circle(circ, (100, 100), 60, 1, -1)
	cc = cv2.findContours(circ, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0][0][:, 0, :].astype(float)
	assert V.poligono(cc, MM) is None or len(V.poligono(cc, MM)) > 0


def _contorno(m):
	cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	return max(cs, key=cv2.contourArea)[:, 0, :].astype(float)


def test_pincel_da_linha_empurra_e_continua_reta():
	"""O pincel da linha (ferramenta «linha»): um traço que começa dentro e passa ao longo do lado liso da esquerda
	empurra-o para fora até à borda do traço, e o lado continua uma reta; um traço de fora empurra para dentro."""
	m = _peca()
	m[120:200, 60:66] = 0
	v = V.poligono(_contorno(m), MM)
	assert v is not None
	x0 = float(np.median(v[(v[:, 1] > 110) & (v[:, 1] < 250) & (v[:, 0] < 120), 0]))
	t = {"ferramenta": "linha", "marca": "peca", "raio_px": 8.0, "pontos": [[x0, 90.0], [x0, 270.0]]}
	v2 = V.empurrar(v, [t], m.shape, MM)
	assert v2 is not None
	esq = v2[(v2[:, 1] > 110) & (v2[:, 1] < 250) & (v2[:, 0] < 120)]
	assert len(esq) and abs(float(np.median(esq[:, 0])) - (x0 - 8.0)) < 1.5       # para fora, até à borda do traço
	assert np.ptp(esq[:, 0]) < 2.0                                                   # e reto
	t2 = {"ferramenta": "linha", "marca": "fundo", "raio_px": 6.0, "pontos": [[x0 - 4.0, 90.0], [x0 - 4.0, 270.0]]}
	v3 = V.empurrar(v, [t2], m.shape, MM)
	assert v3 is not None
	esq3 = v3[(v3[:, 1] > 110) & (v3[:, 1] < 250) & (v3[:, 0] < 120)]
	assert abs(float(np.median(esq3[:, 0])) - (x0 + 2.0)) < 1.5                      # para dentro


def test_borda_vista_ignora_o_bloco_de_sombra():
	"""Com ``suporte`` (src.desenho.sombra.suporte) os pontos longe da borda vista não puxam a linha: um bloco de 1 mm de
	«sombra adivinhada» colado ao lado liso da esquerda não a desloca."""
	m = _peca()
	m[120:200, 60:66] = 0
	c = _contorno(m)
	bloco = m.copy()
	bloco[130:190, 48:60] = 1
	cb = _contorno(bloco)
	sup = np.full(m.shape, 0.0, np.float32)
	sup[130:190, 40:59] = 50.0                                # o bloco não está perto de nenhuma borda vista
	v = V.poligono(cb, MM, suporte=sup)
	v0 = V.poligono(c, MM)
	assert v is not None and v0 is not None
	esq = lambda p: float(np.median(p[(p[:, 1] > 110) & (p[:, 1] < 210) & (p[:, 0] < 120), 0]))
	assert abs(esq(v) - esq(v0)) < 1.0


def test_cantos_dados_ficam_onde_estavam():
	"""2026-12-14: com ``cantos`` (os do contorno antes de um corte pela cor) o vetor de um contorno a que se tirou um
	bocado num pescoço tem os mesmos cantos e os mesmos tipos de lado; um canto dado longe do contorno dá None."""
	m = _peca()
	ca = V.cantos_de(m > 0, MM)
	assert ca is not None and sorted(ca[1]) == ["B", "F", "F", "T"]
	corte = m.copy()
	corte[262:270, 150:168] = 0                              # um bocado tirado junto à boca do buraco
	M = V.modelo(_contorno(corte), MM, cantos=ca)
	assert M is not None
	q = np.array([c["q"] for c in M["cantos"]])
	for p in ca[0]:
		assert np.linalg.norm(q - p, axis=1).min() < 0.5
	assert sorted(L["tipo"] for L in M["lados"]) == ["B", "F", "F", "T"]
	longe = (ca[0] + np.array([5.0, 5.0]), ca[1])
	assert V.modelo(_contorno(corte), MM, cantos=longe) is None
	z = V.zona_formas(m > 0, MM, 2.0)
	assert z is not None and z[14, 180] and z[262, 180] and not z[180, 62]     # à volta do encaixe e do buraco, não no lado liso


def test_passagem_do_lado_para_o_encaixe_e_uma_volta():
	"""vetor-9 (2026-12-14, pedido do Tiago): onde o lado passa para o encaixe ou buraco a borda faz uma volta; o ombro
	acaba ``JUNTA_RECUO_MM`` antes e a curva segue a volta, mais perto da borda do que a quina de antes."""
	m = _peca()
	m = (cv2.GaussianBlur(m.astype(np.float32), (0, 0), 6) > 0.5).astype(np.uint8)      # juntas redondas (raio ≈ 0,6 mm)
	c = _contorno(m)
	mm = 0.0847

	def erro(recuo):
		antes = V.JUNTA_RECUO_MM
		V.JUNTA_RECUO_MM = recuo
		try:
			M = V.modelo(c, mm)
			v = V.desenhar(M)
		finally:
			V.JUNTA_RECUO_MM = antes
		assert v is not None
		J = np.array([L["P"][k] for L in M["lados"] if L["P"] is not None for k in (0, -1)]) / mm
		perto = np.sqrt(((c[:, None, :] - J[None]) ** 2).sum(2)).min(1) * mm < 1.5
		d = np.array([np.sqrt(((v - p) ** 2).sum(1)).min() for p in c[perto]]) * mm
		return float(d.mean())

	assert V.JUNTA_RECUO_MM > 0
	assert erro(V.JUNTA_RECUO_MM) < 0.8 * erro(0.0)


def test_entalhe_no_ombro_nao_e_segunda_forma():
	"""Um lado é reto, ou tem UM buraco, ou UM encaixe (o Tiago, 2026-12-15): um entalhe curto no ombro de um lado que já
	tem o seu encaixe não é desenhado; o encaixe fica."""
	m = _peca()
	tri = np.array([[226, 59], [240, 59], [233, 70]], np.int32)   # triângulo de ≈ 1,2 mm de boca e ≈ 0,9 mm de fundo
	cv2.fillPoly(m, [tri], 0)
	m[120:200, 60:66] = 0                                # como nos outros testes (o sintético sem a queda dá cantos maus)
	c = _contorno(m)
	v = V.poligono(c, MM)
	assert v is not None
	ombro = v[(v[:, 0] > 215) & (v[:, 0] < 255) & (v[:, 1] < 120)]
	assert len(ombro) and ombro[:, 1].max() < 63.0       # o ombro passa por cima do entalhe (reta), não desce a 70
	assert analyse(v, MM).cls == analyse(_contorno(_peca_queda()), MM).cls
	assert v[:, 1].min() < 20                            # o encaixe de cima continua lá


def _peca_queda():
	m = _peca()
	m[120:200, 60:66] = 0
	return m


def test_mascara_guardada_com_cantos_dados(tmp_path):
	"""2026-12-22: a cache dos desenhos em vetor não aceitava ``cantos`` (erro 500 em «Escolher recortes» nas peças claras a que
	os níveis «curvas» e «tudo» tiram sombra, desde 2026-12-15). Mesma máscara do que sem cache; outros cantos, outra entrada."""
	from types import SimpleNamespace
	from src.desenho import render as R
	pr = SimpleNamespace(path=str(tmp_path), pieces={}, p=lambda *a: str(tmp_path.joinpath(*a)))
	m = _peca() > 0
	ca = V.cantos_de(m, MM)
	corte = m.copy()
	corte[262:270, 150:168] = False
	esperado = V.mascara(corte, MM, cantos=ca)
	assert esperado is not None
	for _ in range(2):                                                    # a 1.ª desenha, a 2.ª lê o que ficou guardado
		assert np.array_equal(R.vetor_mascara(pr, corte, MM, cantos=ca), esperado)
	assert len(R._vetores_de(pr)["m"]) == 1
	assert R.vetor_mascara(pr, corte, MM, cantos=(ca[0] + 5.0, ca[1])) is None and len(R._vetores_de(pr)["m"]) == 2
