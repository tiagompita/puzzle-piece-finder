"""Compare the same detections, in the same order, in both papers."""
import json
from pathlib import Path

import cv2
import numpy as np
from src.leitura import shape, scan_face

from prep import D, MM


def read(name):
	return json.loads((D / name).read_text(encoding="utf-8"))


def geometry():
	sheets = sorted(f.stem for f in D.glob("??_p?.jpg"))
	fixed = read("pairs.json")
	details, pairs = [], []
	for key in sheets:
		b, a, r = [read(f"{key}.{name}.json") for name in ("antes", "indice", "face")]
		print(key, [round(k["sec"], 3) for k in (b, a, r)], "delta %",
			  [round(100 * (k["sec"] / b["sec"] - 1), 1) for k in (a, r)])
		for i, (p, q, f) in enumerate(zip(b["pieces"], a["pieces"], r["pieces"], strict=True)):
			assert q["c"] == f["c"] and p["idx"] == q["idx"] == f["idx"]
			details.append(dict(key=key, i=i, idx=p["idx"], review=f["review"], cluster=q["cluster"],
								area=q["area"], coords=np.min(p["c"], axis=0).tolist()))
	for kind in ("antes", "indice", "face"):
		all_shapes = {}
		for key in sheets:
			data = read(f"{key}.{kind}.json")
			for i, p in enumerate(data["pieces"]):
				c = p["face"] if kind == "face" else p["c"]
				if c is not None:
					all_shapes[key, i] = shape.analyse(c, MM)
		for col in "vl":
			items = [(k, s) for k, s in all_shapes.items() if k[0][0] == col]
			bad = [k for k, s in items if not s.ok or len(s.sides) != 4]
			notches = [(k, len(scan_face.shoulder_notches(s))) for k, s in items if scan_face.shoulder_notches(s)]
			print(kind, col, len(items), "invalid", bad, "notches", notches,
				  "flat", sum(s.n_flat for k, s in items))
		for p in fixed:
			v, l = [all_shapes.get(tuple(p[col])) for col in "vl"]
			if v is not None and l is not None:
				pairs.append(dict(**p, kind=kind, rms_mm=shape.free_dist(v, l)[0], delta=l.area_mm2 - v.area_mm2))
		for bag in ("2", "5", ""):
			ps = [p for p in pairs if p["kind"] == kind and (not bag or p["v"][0][1] == bag)]
			print(kind, bag, len(ps), "RMS p50/p90, area", np.percentile([p["rms_mm"] for p in ps], [50, 90]),
				  np.median([p["delta"] for p in ps]))
	print("clusters", sum(p["cluster"] for p in details), "review", [p for p in details if p["review"]])
	(D / "metrics.json").write_text(json.dumps(dict(pairs=pairs, pieces=details), indent=1))


def edges():
	b, a, m = [read(k + ".json") for k in ("baseline", "results", "manual")]
	assert set(b["aprendido_cv"]) == set(a)
	for name, group in list(b.items()) + [(name, {pid: x[name] for pid, x in a.items()}) for name in ("indice", "face")]:
		depth = np.array([r["missing_depth_mm"] for r in group.values()])
		print(name, len(group), ">0.3/0.5", sum(depth > .3), sum(depth > .5), "max", depth.max(),
			  "mean / mean p95", *[np.mean([r[z] for r in group.values()]) for z in ("d_mean", "d_p95")])
		print("worst", sorted(zip(depth, group), reverse=True)[:5])
	for i in (0, 1):
		print("manual", len(m), i, "median IoU", np.median([r[i]["iou"] for r in m.values()]))
	print("manual changed", [k for k, (p, q) in m.items() if p != q])


def esym():
	"""Check the optional face, withholding all the labelled E-sym sheets."""
	import shutil
	from PIL import Image
	from src.leitura import segmentation
	from src.desenho import sombra
	from src.projeto.state import Project
	from tools.verify import regressao as reg

	pr = Project.open(str(D / "alpes"))
	shifts = (sombra.corte_mm(pr), *sombra.corte_extra(pr))
	rng = np.random.default_rng(42)
	train = []
	for file in sorted(D.glob("P????.npz")):
		with np.load(file) as z:
			if pr.model.scans[str(z["sid"])]["file"] not in reg.ESYM_SCANS.values():
				train.append(scan_face.samples(z["img"], z["sil"], z["gt"], z["bg"], MM, shifts, rng))
	models = scan_face.train(train)
	scans = {}
	for name, path in reg.ESYM_SCANS.items():
		f = D / Path(path).name
		shutil.copyfile(path, f)
		with Image.open(f) as im:
			res = segmentation.segment_scan(im, face_models=models, shadow_shifts_mm=shifts)
		pieces = res["pieces"]
		assert len(pieces) == 20
		order = reg._ordem_grelha([p["bbox"] for p in pieces])
		scans[name] = [shape.analyse(pieces[i]["face_contour"], MM) for i in order]
		print(name, sum(x.ok for x in scans[name]), [p["face_review"] for p in pieces if p["face_review"]])
	twin = np.array([reg._esym_gemea(i) for i in range(20)])
	for name in ("A1", "A2"):
		m = np.array([[shape.free_dist(x, y)[0] for y in scans["B2"]] for x in scans[name]])
		print("E-sym", name, "train", len(train), "median", np.median(m[np.arange(20), twin]),
			  "top1 / reverse", (m.argmin(1) == twin).sum(), (m.argmin(0) == twin).sum())


def pooled():
	"""Pool both directed distances. A percentile of all pixels differs from a mean of percentiles."""
	from src.desenho import maskcmp

	for kind in ("aprendido_cv", "indice", "face"):
		distances = []
		for pid in read("results.json"):
			with np.load(D / (pid + (".npz" if kind == "aprendido_cv" else ".new.npz"))) as z:
				gt = z["gt"]
				if kind == "face":
					poly = np.load(D / (pid + ".face.npy")) - z["off"]
					pred = maskcmp.fill_contour(poly, gt.shape)
				elif kind == "indice":
					pred = z["idx"]
				else:
					pred = np.load(D / (pid + ".old.npy"))
				a, b = maskcmp.boundary(gt), maskcmp.boundary(pred)
				for s, t in ((a, b), (b, a)):
					distances.append(cv2.distanceTransform(np.uint8(~t), cv2.DIST_L2, 5)[s] * MM)
		d = np.concatenate(distances)
		print(kind, "boundary", len(d), "mean / pooled p95", d.mean(), np.percentile(d, 95))


def alignment():
	"""Cross-check pair identities by the artwork alone, without changing the scores."""
	images = {f.stem: cv2.imread(str(f), 0) for f in D.glob("??_p?.jpg")}
	sheets = {k: read(k + ".face.json")["pieces"] for k in images}
	correlations = []
	for pair in read("pairs.json"):
		ka, ia = pair["v"]
		kb, ib = pair["l"]
		ca, cb = [np.array(sheets[k][i]["face"]) for k, i in ((ka, ia), (kb, ib))]
		_, _, angle = shape.free_dist(shape.analyse(ca, MM), shape.analyse(cb, MM))
		ma, mb = ca.mean(0), cb.mean(0)
		rot = cv2.getRotationMatrix2D(tuple(mb), -angle, 1)
		off = np.int32(ma) - 180
		rot[:, 2] += ma - mb - off
		a = cv2.getRectSubPix(images[ka], (360, 360), tuple(off + 179.5))
		b = cv2.warpAffine(images[kb], rot, (360, 360))
		inside = cv2.fillPoly(np.zeros(a.shape, np.uint8), [np.int32(ca - off)], 1)
		inside = cv2.erode(inside, np.ones((41, 41), np.uint8))
		try:
			cc, _ = cv2.findTransformECC(a, b, np.eye(2, 3, dtype=np.float32), cv2.MOTION_AFFINE,
										 (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, .0001), inside, 5)
		except cv2.error:
			cc = 0
		correlations.append(cc)
		if cc <= .85:
			print("rever par", ka, ia, kb, ib, round(cc, 3), "votos", pair["votes"])
	print("ECC > .85", sum(x > .85 for x in correlations), "de", len(correlations))


def backgrounds():
	"""Repeat the unchanged detection step on the 11 older papers at 300 dpi."""
	import shutil
	from PIL import Image
	from src.leitura.segmentation import segment_pieces

	for path in sorted(Path("images/pieces/fundos").glob("digitalização_fundo_*.jpg")):
		if "grupo" in path.name:
			continue
		f = D / path.name
		shutil.copyfile(path, f)
		with Image.open(f) as im:
			dpi = round(im.info["dpi"][0])
			assert dpi in (300, 600)
			if dpi == 600:
				im = Image.fromarray(cv2.resize(np.array(im), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
			res = segment_pieces(im, normalize_rotation=False)
		print(path.name, dpi, res.get("count"), sum(p["is_cluster"] for p in res.get("pieces", [])),
			  res.get("error", ""), flush=True)


if __name__ == "__main__":
	import sys

	cv2.setNumThreads(3)
	for step in sys.argv[1:] or ("geometry", "edges"):
		{"geometry": geometry, "edges": edges, "esym": esym, "pooled": pooled,
		 "alignment": alignment, "backgrounds": backgrounds}[step]()
