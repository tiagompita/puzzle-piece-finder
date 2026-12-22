"""Validação por peça. Nenhuma anotação da peça testada entra no treino."""
import json
import sys
from collections import Counter
import cv2
import numpy as np
from PIL import Image
from src.leitura import scan_face, segmentation
from src.desenho import overrides, maskcmp, sombra
from src.projeto.state import Project
from prep import D, MM
cv2.setNumThreads(3)


def write_truth(pr):
	gt = overrides.latest_arestas(pr)
	manual = overrides.latest_overrides(pr)
	rows = {}
	for sid in sorted({pr.pieces[k].scan_id for k in gt.keys() | manual.keys()}):
		f = D / (sid + '.jpg')
		if not f.exists():
			from shutil import copyfile
			copyfile(pr.model.scans[sid]['file'], f)
		with Image.open(f) as im:
			res = segmentation.segment_scan(im, normalize_rotation=False, debug=True)
			rgb = np.array(im.convert('RGB'))
		print(sid, res['count'], flush=True)
		for pid in sorted(gt.keys() | manual.keys()):
			if pr.pieces[pid].scan_id != sid:
				continue
			line = gt.get(pid) or manual[pid]
			a = np.rint(line.get('aresta_px') or line['contour_px']).astype(np.int32).reshape(-1, 2)
			ctr = (a.max(0) + a.min(0)) / 2

			def distance(p):
				c = np.asarray(p['contour']).reshape(-1, 2)
				return np.linalg.norm((c.max(0) + c.min(0)) / 2 - ctr)
			p = min(res['pieces'], key=distance)
			o = np.load(D / (pid + '.npz')) if pid in gt else None
			contact = bool(p.get('contacto'))
			seed = np.int32(p['contour'] if contact else p.get('face_seed', p['contour'])).reshape(-1, 2)
			c = np.int32(p['contour']).reshape(-1, 2)
			x, y, w, h = cv2.boundingRect(seed)
			pad = int(np.ceil(3 / MM))
			off = np.maximum([x - pad, y - pad], 0)
			img = rgb[off[1]:y + h + pad, off[0]:x + w + pad]
			assert distance(p) < 150, (pid, distance(p))

			def mask(poly):
				return cv2.fillPoly(np.zeros(img.shape[:2], np.uint8), [poly - off], 1) > 0
			if pid in gt:
				np.savez(D / (pid + '.new.npz'), img=img, sil=mask(seed), gt=mask(a), bg=res['scan_background_lab'], off=off, idx=mask(c), contact=contact)
			if pid in manual:
				m = np.rint(manual[pid]['contour_px']).astype(np.int32).reshape(-1, 2)
				old = c
				if o is not None:
					old = max(cv2.findContours(np.uint8(o['sil']), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0] + o['off']
				else:
					j = json.loads((D / (sid + '.json')).read_text())
					old = min([np.int32(t['c']) for t in j['pieces']], key=lambda t: distance({'contour': t}))
				lo = np.vstack([c, old, m]).min(0) - 3
				wh = np.vstack([c, old, m]).max(0) - lo + 4
				truth, before, after = [cv2.fillPoly(np.zeros(tuple(wh[::-1]), np.uint8), [t - lo], 1) for t in (m, old, c)]
				rows[pid] = [maskcmp.mask_metrics(truth, t, MM) for t in (before, after)]
		del res
	(D / 'manual.json').write_text(json.dumps(rows, indent=1))


def validation(pr, *, by_sheet=False):
	"""Never train on the target piece. Optionally hold out its entire scan."""
	shifts = (sombra.corte_mm(pr), *sombra.corte_extra(pr))
	rng = np.random.default_rng(42)
	ids = sorted(overrides.latest_arestas(pr))
	data = []
	for pid in ids:
		with np.load(D / (pid + '.npz')) as z:
			data.append(scan_face.samples(z['img'], z['sil'], z['gt'], z['bg'], MM, shifts, rng))
	sids = [pr.pieces[pid].scan_id for pid in ids]
	if by_sheet:
		counts, groups = [0] * 5, {}
		for sid, size in sorted(Counter(sids).items(), key=lambda x: (-x[1], x[0])):
			groups[sid] = int(np.argmin(counts))
			counts[groups[sid]] += size
		folds = [groups[sid] for sid in sids]
	else:
		folds = [j % 5 for j in range(len(ids))]
		models = scan_face.train(data)
		for j, r in enumerate(models):
			r.save(str(D / f'face{j}.yml'))
		print('modelo pronto', flush=True)
	rows = {}
	for i in range(5):
		models = scan_face.train([row for fold, row in zip(folds, data) if fold != i])
		for pid, fold in zip(ids, folds):
			if fold != i:
				continue
			z = np.load(D / (pid + '.new.npz'))
			c, why = scan_face.extract(z['img'], z['sil'], z['bg'], MM, shifts, models, contact=bool(z['contact']))
			if c is None:
				raise ValueError((pid, why))
			m = maskcmp.fill_contour(c, z['gt'].shape)
			rows[pid] = dict(face=maskcmp.mask_metrics(z['gt'], m, MM), review=why,
							 indice=maskcmp.mask_metrics(z['gt'], z['idx'], MM), fold=i, sid=pr.pieces[pid].scan_id)
			if not by_sheet:
				np.save(D / (pid + '.face.npy'), c + z['off'])
			z.close()
		print('fold', i, len(rows), flush=True)
	assert len(rows) == len(ids)
	target = 'results_by_sheet.json' if by_sheet else 'results.json'
	(D / target).write_text(json.dumps(rows, indent=1))
	depth = np.array([r['face']['missing_depth_mm'] for r in rows.values()])
	print(target, '>0.3/0.5', sum(depth > .3), sum(depth > .5), 'máximo', depth.max())

if __name__ == '__main__':
	pr = Project.open(str(D / 'alpes'))
	grouped = '--por-folha' in sys.argv
	if not grouped:
		write_truth(pr)
	validation(pr, by_sheet=grouped)
