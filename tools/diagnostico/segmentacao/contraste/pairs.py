"""Identificação entre folhas por descritores do interior e atribuição um a um."""
import json
import cv2
import numpy as np
from src.leitura import shape
from prep import D, MM


def assignment(cost):
	"""Hungarian, custos quadrados. Devolve a coluna escolhida para cada linha."""
	n, m = cost.shape
	assert n == m
	u, v = (np.zeros(n + 1), np.zeros(n + 1))
	p, w = (np.zeros(n + 1, int), np.zeros(n + 1, int))
	for i in range(1, n + 1):
		p[0] = i
		j = 0
		low, used = (np.full(n + 1, np.inf), np.zeros(n + 1, bool))
		while p[j]:
			used[j] = True
			cols = np.flatnonzero(~used)
			cur = cost[p[j] - 1, cols - 1] - u[p[j]] - v[cols]
			k = cur < low[cols]
			low[cols[k]] = cur[k]
			w[cols[k]] = j
			j = cols[np.argmin(low[cols])]
			delta = low[j]
			u[p[used]] += delta
			v[used] -= delta
			low[~used] -= delta
		while j:
			p[j] = p[w[j]]
			j = w[j]
	return np.argsort(p[1:])


def bag(col, n):
	return [(f'{col}{n}_p{pg}', i, np.int32(p['c'])) for pg in (1, 2) for i, p in enumerate(json.loads((D / f'{col}{n}_p{pg}.json').read_text())['pieces'])]


def features(data):
	sift = cv2.SIFT_create(nfeatures=250, contrastThreshold=0.015)
	key, desc = ([], [])
	last = None
	for i, (k, _, c) in enumerate(data):
		if k != last:
			im = cv2.imread(str(D / (k + '.jpg')), 0)
			last = k
		x, y, w, h = cv2.boundingRect(c)
		m = cv2.fillPoly(np.zeros((h, w), np.uint8), [c - [x, y]], 255)
		m = cv2.erode(m, np.ones((25, 25), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0)
		_, a = sift.detectAndCompute(im[y:y + h, x:x + w], m)
		if a is not None:
			desc.extend(a)
			key.extend([i] * len(a))
	return (np.array(key), np.float32(desc))


def match(n):
	a, b = (bag('v', n), bag('l', n))
	A, B = [[shape.analyse(c, MM) for _, _, c in s] for s in (a, b)]
	cost = np.array([[shape.free_dist(s, t)[0] for t in B] for s in A])
	votes = np.zeros_like(cost)
	ia, da = features(a)
	ib, db = features(b)
	for f, g in cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=64)).knnMatch(da, db, k=2):
		if f.distance < 0.74 * g.distance:
			votes[ia[f.queryIdx], ib[f.trainIdx]] += 1
	order = assignment(np.minimum(cost, 2) - 0.7 * np.log1p(votes))
	rows = np.arange(len(a))
	print(n, 'shape-only', np.percentile(cost[rows, assignment(cost)], [50, 90]), 'fixed', np.percentile(cost[rows, order], [50, 90]), 'weak', [(i, j, votes[i, j], round(cost[i, j], 2), votes[i].max()) for i, j in enumerate(order) if votes[i, j] < 4 or j != votes[i].argmax()])
	print('votes', np.percentile(votes[rows, order], [0, 10, 50]), 'area', np.median([B[j].area_mm2 - A[i].area_mm2 for i, j in enumerate(order)]))
	return [dict(v=a[i][:2], l=b[j][:2], votes=int(votes[i, j]), other=int(np.delete(votes[i], j).max()), rms=cost[i, j]) for i, j in enumerate(order)]

if __name__ == '__main__':
	cv2.setNumThreads(3)
	cv2.setRNGSeed(0)
	(D / 'pairs.json').write_text(json.dumps(match(2) + match(5), indent=1))
