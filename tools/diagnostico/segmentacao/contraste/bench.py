"""Tempo de segment_scan e máscaras. A correspondência usa o identificador do detetor."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from src.leitura import segmentation as sg, ingest
from src.desenho import sombra
from src.projeto.state import Project
from prep import D
cv2.setNumThreads(3)


def bench(mode):
	"""Decode outside the timing window. The forest is loaded once per run."""
	if mode not in ('antes', 'indice', 'face'):
		raise ValueError(mode)
	kwargs = {}
	if mode == 'face':
		pr = Project.open(str(D / 'alpes'))
		kwargs = dict(face_models=tuple(cv2.ml.RTrees_load(str(D / f'face{j}.yml')) for j in range(2)),
					  shadow_shifts_mm=(sombra.corte_mm(pr), *sombra.corte_extra(pr)))
	for f in sorted(D.glob('??_p?.jpg')):
		with Image.open(f) as im:
			a = im.convert('RGB')
		t = time.perf_counter()
		r = sg.segment_scan(a, normalize_rotation=False, **kwargs)
		sec = time.perf_counter() - t
		ps = [p for p in r['pieces'] if p['area_px'] * r['mm_per_px'] ** 2 >= ingest.MIN_PIECE_MM2]
		ref = json.loads(f.with_suffix('.json').read_text())
		by_idx = {int(p['index']): p for p in ps}
		assert set(by_idx) == {p['idx'] for p in ref['pieces']}
		items = []
		for orig in ref['pieces']:
			p = by_idx[orig['idx']]
			c = np.array(p['contour']).reshape(-1, 2)
			if mode == 'antes':
				assert np.array_equal(c, orig['c'])
			items.append(dict(c=c.tolist(), face=None if p.get('face_contour') is None else p['face_contour'].tolist(),
							  review=p.get('face_review', []), area=p.get('regiao_mm2', 0),
							  cluster=bool(p['is_cluster']), contact=p.get('contacto'), idx=int(p['index'])))
		print(mode, f.name, len(items), round(sec, 3), [p['review'] for p in items if p['review']], flush=True)
		f.with_suffix('.' + mode + '.json').write_text(json.dumps(dict(sec=sec, n=r['count'], pieces=items)))

def series():
	"""Alternate execution order. Save all times and require identical repeated contours."""
	repo = str(Path.cwd())
	if not (D / 'antigo/src/leitura/segmentation.py').is_file():
		raise FileNotFoundError('Arquivar primeiro o código de partida em PPF_SCRATCH/antigo.')
	sheets = sorted(f.stem for f in D.glob('??_p?.jpg'))
	rows = {s: {k: [] for k in ('antes', 'face', 'indice')} for s in sheets}
	for j, modes in enumerate([('antes', 'face', 'indice'), ('face', 'antes'), ('antes', 'face')], 1):
		for mode in modes:
			path = os.pathsep.join([str(D / 'antigo'), repo]) if mode == 'antes' else repo
			subprocess.run([sys.executable, __file__, mode], env=dict(os.environ, PYTHONPATH=path), check=True)
			for key in sheets:
				file = D / f'{key}.{mode}.json'
				data = json.loads(file.read_text())
				rows[key][mode].append(data['sec'])
				first = D / 'ronda1' / file.name
				if j == 1:
					first.parent.mkdir(exist_ok=True)
					first.write_bytes(file.read_bytes())
				elif data['pieces'] != json.loads(first.read_text())['pieces']:
					raise ValueError(f'Contornos diferentes na ronda {j} de {file.name}')
	for key, t in rows.items():
		for mode in ('antes', 'face'):
			file = D / f'{key}.{mode}.json'
			data = json.loads(file.read_text())
			data['sec'] = float(np.median(t[mode]))
			file.write_text(json.dumps(data))
		t['delta'] = float((np.median(t['face']) / np.median(t['antes']) - 1) * 100)
		t['rondas'] = ((np.array(t['face']) / np.array(t['antes']) - 1) * 100).tolist()
	(D / 'tempos2.json').write_text(json.dumps(rows, indent=2))


if __name__ == '__main__':
	if sys.argv[1:] == ['--rondas']:
		series()
	else:
		for mode in sys.argv[1:]:
			bench(mode)
