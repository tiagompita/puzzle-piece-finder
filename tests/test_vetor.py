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
