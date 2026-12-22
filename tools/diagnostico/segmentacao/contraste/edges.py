"""Mede máscaras em coordenadas da folha, sem alinhar à resposta."""
import json
import cv2
import numpy as np
from prep import D, MM
from src.desenho import overrides, maskcmp, sombra, recorte_aprendido as ra
from src.projeto.state import Project
from collections import defaultdict
cv2.setNumThreads(3)


def truth():
	pr = Project.open(str(D / 'alpes'))
	gt = overrides.latest_arestas(pr)
	for sid in sorted({pr.pieces[k].scan_id for k in gt}):
		j = json.loads((D / (sid + '.json')).read_text())
		rgb = cv2.cvtColor(cv2.imread(str(D / (sid + '.jpg'))), cv2.COLOR_BGR2RGB)
		cs = [np.int32(p['c']) for p in j['pieces']]
		for pid, line in gt.items():
			if pr.pieces[pid].scan_id != sid:
				continue
			ar = np.rint(line['aresta_px']).astype(np.int32).reshape(-1, 2)
			ctr = (ar.max(0) + ar.min(0)) / 2
			c = min(cs, key=lambda a: np.linalg.norm((a.max(0) + a.min(0)) / 2 - ctr))
			off = np.maximum(0, np.minimum(c.min(0), ar.min(0)) - 50)
			x, y = off
			X, Y = np.maximum(c.max(0), ar.max(0)) + 51
			img = rgb[y:Y, x:X].copy()

			def mask(poly):
				return cv2.fillPoly(np.zeros(img.shape[:2], np.uint8), [poly - off], 1) > 0
			yield (pid, sid, img, mask(c), mask(ar), j['bg'], off)


def report(rows):
	for k, v in rows.items():
		x = np.array([r['missing_depth_mm'] for r in v.values()])
		print(k, len(x), '>0.3/0.5', sum(x > 0.3), sum(x > 0.5), 'max', round(max(x), 3), 'avg / mean p95', *[round(np.mean([r[z] for r in v.values()]), 4) for z in ('d_mean', 'd_p95', 'missing_mm2', 'excess_mm2')])
		print(sorted(zip(np.round(x, 2), v), reverse=True)[:8])


def baseline():
	pr = Project.open(str(D / 'alpes'))
	shifts = (sombra.corte_mm(pr), *sombra.corte_extra(pr))
	rows = defaultdict(dict)
	X, Y, G = ([], [], [])
	rng = np.random.default_rng(0)
	for pid, sid, img, sil, gt, bg, off in truth():
		fc = sombra.face_by_shift(sil, MM, shifts[0], shifts[1:])
		for name, mask in [('indice', sil), ('deslocado', fc)]:
			rows[name][pid] = maskcmp.mask_metrics(gt, mask, MM)
		np.savez(D / (pid + '.npz'), img=img, sil=sil, gt=gt, bg=bg, off=off, sid=sid)
		f, b, ds = ra.sinais(img, sil, fc, MM)
		ix = np.flatnonzero(b)
		s = rng.choice(ix, min(len(ix), ra.AMOSTRAS), replace=False)
		X.append(f.reshape(-1, f.shape[-1])[s])
		Y.append(gt.ravel()[s])
		G.extend([pid] * len(s))
	report(rows)
	X, Y = (np.vstack(X), np.concatenate(Y))
	folds = {p: i % 5 for i, p in enumerate(sorted(set(G)))}
	for n in range(5):
		train = np.array([folds[p] != n for p in G])
		rt = ra._treina(X[train], Y[train])
		for pid, fold in folds.items():
			if fold != n:
				continue
			z = np.load(D / (pid + '.npz'))
			img, sil, gt = (z['img'], z['sil'], z['gt'])
			fc = sombra.face_by_shift(sil, MM, shifts[0], shifts[1:])
			m = ra.prever(rt, *ra.sinais(img, sil, fc, MM)) & sil
			np.save(D / (pid + '.old.npy'), m)
			rows['aprendido_cv'][pid] = maskcmp.mask_metrics(gt, m, MM)
	report(rows)
	(D / 'baseline.json').write_text(json.dumps(rows, indent=1))

if __name__ == '__main__':
	baseline()
