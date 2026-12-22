"""Verifica as afirmações factuais do relatório externo sobre o recorte (2026-12-15).

Uso: PYTHONPATH=. python tools/diagnostico/relatorio_recorte/verifica.py <cópia do projeto>
Só lê. Conta: exemplos do corte aprendido e a origem da base, área do recorte manual fora da silhueta da base,
gémeas colocadas, vizinhas colocadas e pares de vizinhas com recorte manual.
"""
import json
import sys
from collections import Counter

import cv2
import numpy as np

from src.projeto.state import Project
from src.desenho import overrides as OV, recorte_aprendido as RA, render as R

pr = Project.open(sys.argv[1])
exs = RA.exemplos(pr)
print("exemplos utilizáveis:", len(exs))
print("origem da base (auto_origem):", Counter(o.get("auto_origem") for _, o in exs))

# linhas anteriores da mesma peça/folha com base de segmentação (para recuperar a segmentação original)
lines = OV.read_overrides(pr)
rec = 0
for pid, o in exs:
	if o.get("auto_origem") == "segmentacao":
		continue
	seg = [l for l in lines if l.get("piece") == pid and l.get("scan_id") == o.get("scan_id")
		   and l.get("auto_origem") == "segmentacao" and l.get("auto_contour_px")]
	print(f"  {pid} base={o.get('auto_origem')} linhas anteriores com base de segmentação: {len(seg)}")
	rec += bool(seg)
print("bases não-segmentação com uma linha anterior de segmentação:", rec)

fora = []
for pid, o in exs:
	p = pr.pieces[pid]
	mm = R._scan_mmpp(pr, p.scan_id)
	a = np.asarray(o["auto_contour_px"], float).reshape(-1, 2)
	g = np.asarray(o["aresta_px"], float).reshape(-1, 2)
	off = np.floor(np.minimum(a.min(0), g.min(0))).astype(int) - 5
	fim = np.ceil(np.maximum(a.max(0), g.max(0))).astype(int) + 5
	sh = (int(fim[1] - off[1]), int(fim[0] - off[0]))
	s = np.zeros(sh, np.uint8); cv2.fillPoly(s, [np.round(a - off).astype(np.int32)], 1)
	t = np.zeros(sh, np.uint8); cv2.fillPoly(t, [np.round(g - off).astype(np.int32)], 1)
	fora.append(((t > 0) & (s == 0)).sum() * mm * mm)
fora = np.array(fora)
seg = np.array([o.get("auto_origem") == "segmentacao" for _, o in exs])
print(f"área manual fora da base: >0 {int((fora > 0).sum())}, >1 mm² {int((fora > 1).sum())}, "
	  f"média {fora.mean():.2f}, mediana {np.median(fora):.2f}, máx {fora.max():.2f} mm²")
print(f"  só base=segmentação ({int(seg.sum())}): >1 mm² {int((fora[seg] > 1).sum())}, média {fora[seg].mean():.2f}")

# gémeas e vizinhas
cel = {}
for pid, p in pr.pieces.items():
	if p.estado == "colocada" and p.celula:
		cel[tuple(p.celula)] = pid
print("peças colocadas:", len(cel))
man = {pid for pid, _ in exs}
col = [pid for pid in man if pr.pieces[pid].estado == "colocada" and pr.pieces[pid].celula]
print("exemplos colocados:", len(col))
tw = 0
for pid in col:
	l, c = pr.pieces[pid].celula
	tw += tuple(pr.profile.twin(l, c)) in cel
print("exemplos colocados com a célula gémea ocupada por uma peça colocada:", tw)
nv = Counter(); pares = set()
for pid in col:
	l, c = pr.pieces[pid].celula
	k = 0
	for dl, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
		q = cel.get((l + dl, c + dc))
		if q:
			k += 1
			if q in man:
				pares.add(tuple(sorted((pid, q))))
	nv[k] += 1
print("vizinhas colocadas por exemplo:", dict(sorted(nv.items())))
print("pares adjacentes com recorte manual nas duas:", len(pares))
