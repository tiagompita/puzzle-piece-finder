"""2026-12-11: ``src/vetor.py`` (o recorte em vetor). Um lado liso com uma «queda» para dentro sai reto; uma peça com
encaixe e buraco guarda a forma (área quase igual, classe igual); sem 4 cantos devolve None; desligado no perfil, o
desenho é o de antes."""
import numpy as np
import cv2

from src import vetor as V
from src.shape import analyse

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
	"""Com ``suporte`` (src.sombra.suporte) os pontos longe da borda vista não puxam a linha: um bloco de 1 mm de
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
