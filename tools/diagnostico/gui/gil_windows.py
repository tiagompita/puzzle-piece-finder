"""O intervalo de troca do GIL no Windows: 0,5 ms é uma espera de 0 ms (2026-12-22, ``docs/diagnostico/gui/ESPERA.md``).

Duas medidas para 0,5 · 1 · 2 · 5 ms: ``conta`` (o mesmo trabalho em Python repartido por 1, 2, 4 e 8 fios; o ideal é o
tempo não mudar) e ``cede`` (um fio que larga o GIL muitas vezes, como o OpenCV, ao lado de um que nunca o larga: o tempo de
300 passagens). No Windows repete com o relógio de 1 ms do processo (``timeBeginPeriod``), o que o servidor usa.

No Linux a espera do Windows imita-se com ``gil_como_windows.c`` (``gcc -O2 -shared -fPIC -o x.so gil_como_windows.c -ldl``,
``LD_PRELOAD=./x.so python tools/diagnostico/gui/gil_windows.py``; também ``espera_real.py --preload x.so``)."""
import hashlib
import os
import sys
import threading
import time

N = 1_500_000


def trabalho(n):
	s, d = 0, {}
	for i in range(n):
		s += i * i % 7
		d[i & 255] = s
	return s


def conta(k, itv):
	sys.setswitchinterval(itv)
	fios = [threading.Thread(target=trabalho, args=(N // k,)) for _ in range(k)]
	t0 = time.perf_counter()
	for t in fios:
		t.start()
	for t in fios:
		t.join()
	return time.perf_counter() - t0


def cede(itv, n=300):
	sys.setswitchinterval(itv)
	fim = threading.Event()

	def ocupado():
		while not fim.is_set():
			trabalho(2000)
	t = threading.Thread(target=ocupado, daemon=True)
	t.start()
	b = bytes(50_000)
	t0 = time.perf_counter()
	for _ in range(n):
		hashlib.sha256(b).digest()
	dt = time.perf_counter() - t0
	fim.set()
	t.join()
	return dt


def tabela(titulo):
	print(f"{titulo} ({sys.platform}, Python {sys.version.split()[0]}, {os.cpu_count()} CPU)")
	for itv in (0.0005, 0.001, 0.002, 0.005):
		print(f"  {itv * 1000:g} ms: " + ", ".join(f"{k} fios {conta(k, itv):.2f} s" for k in (1, 2, 4, 8)) + f"; cede {cede(itv):.2f} s", flush=True)


if __name__ == "__main__":
	tabela("relógio normal")
	if os.name == "nt":
		import ctypes
		ctypes.windll.winmm.timeBeginPeriod(1)
		tabela("relógio de 1 ms (timeBeginPeriod)")
