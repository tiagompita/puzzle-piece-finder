"""Guarda o passo de trabalho, o limiar e os contornos automáticos anteriores."""
import json
import time
from shutil import copyfile

import cv2
import numpy as np
from PIL import Image

from prep import D
from src.leitura import segmentation as sg, ingest
from src.desenho import overrides
from src.projeto.state import Project


def run(f, debug):
	"""Usar o código arquivado em bec2864 para a linha de base."""
	with Image.open(f) as im:
		a = im.convert("RGB")
	start = time.perf_counter()
	r = sg.segment_scan(a, normalize_rotation=False, debug=debug)
	sec = time.perf_counter() - start
	if "error" in r:
		raise ValueError(r["error"])
	ps = [p for p in r["pieces"] if p["area_px"] * r["mm_per_px"]**2 >= ingest.MIN_PIECE_MM2]
	ns = ingest.grid_order([p["bbox"] for p in ps])
	ps = [p for _, p in sorted(zip(ns, ps), key=lambda t: t[0])]
	print(f.name, len(ps), r["count"] - len(ps), round(sec, 3), r["scan_background_lab"], flush=True)
	items = [dict(c=np.array(p["contour"]).reshape(-1, 2).tolist(), idx=int(p["index"]),
				  cluster=bool(p["is_cluster"]), contact=bool(p.get("contacto"))) for p in ps]
	obj = dict(sec=sec, bg=r["scan_background_lab"], scale=r["working_scale"],
			   rejected=r["count"] - len(ps), pieces=items)
	f.with_suffix(".json").write_text(json.dumps(obj))
	if debug:
		r["debug"]["threshold_mask"].save(f.with_suffix(".thr.png"))
		r["debug"]["scan_strip_mask"].save(f.with_suffix(".strip.png"))
		raw = sg.segment_pieces(a, normalize_rotation=False)
		coarse = {int(p["index"]): np.array(p["contour"]).reshape(-1, 2).tolist() for p in raw["pieces"]}
		f.with_suffix(".raw.json").write_text(json.dumps(coarse))


if __name__ == "__main__":
	cv2.setNumThreads(3)
	for f in sorted(D.glob("??_p?.jpg")):
		run(f, True)
	pr = Project.open(str(D / "alpes"))
	ids = overrides.latest_arestas(pr).keys() | overrides.latest_overrides(pr).keys()
	for sid in sorted({pr.pieces[k].scan_id for k in ids}):
		j = json.loads((D / "alpes/scans" / f"{sid}.json").read_text(encoding="utf-8"))
		assert j["dpi"] == 300
		f = D / (sid + ".jpg")
		copyfile(j["file"], f)
		run(f, False)
