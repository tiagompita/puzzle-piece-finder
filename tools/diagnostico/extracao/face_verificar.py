"""Verificação independente da face sem sombra (`src/leitura/scan_face.py`), ronda de comparação Claude × GPT (2026-12-18).

Não usa os guiões de `tools/diagnostico/segmentacao/contraste/`: prepara os dados de outra maneira (silhuetas novas no
treino e no teste, grupos de FOLHAS inteiras) para ver se os números do relatório `CONTRASTE.md` se repetem.
Resultados: `docs/diagnostico/segmentacao/COMPARACAO_GPT.md`.

passos:
  folhas   segmenta (debug=True, para ter a semente da face) as folhas com arestas pintadas; cache em PPF_SCRATCH.
  cv       validação cruzada por folha (5 grupos) contra as arestas pintadas: índice, face, face sem `_protect_edge`.
  final    treina com todas as arestas e corre as folhas de FOLHAS com face; grava pastas no formato do `medir.py`
           (contorno = face), para os critérios 1, 4 e 5.
  esym     gémeas (E-sym) com a face, sem as folhas E-sym no treino.

uso (raiz do repo, PYTHONPATH=.):
  PPF_SCRATCH=<pasta de trabalho> PPF_PROJETO=<cópia de projects/alpes> PPF_FOLHAS=<pasta escrita por segmentar.py>
  python -m tools.diagnostico.extracao.face_verificar folhas cv final esym

Só lê o projeto; escreve apenas em PPF_SCRATCH.
"""
import glob
import json
import os
import pickle
import sys
import time
from collections import Counter

import cv2
import numpy as np
from PIL import Image

from src.leitura import ingest, scan_face, segmentation, shape
from src.desenho import maskcmp, sombra
from src.projeto.state import Project

__all__ = ["folhas", "cv", "final", "esym"]

cv2.setNumThreads(3)
WK = os.environ.get("PPF_SCRATCH", "")
PROJ = os.environ.get("PPF_PROJETO", "")
BASE = os.environ.get("PPF_FOLHAS", "")
CACHE = WK + "/face_cache"
MM = 25.4 / 300
PAD = int(np.ceil(3 / MM))


def local_paths():
	out = {}
	for f in glob.glob(BASE + "/*.pkl"):
		with open(f, "rb") as fh:
			out[os.path.basename(f)[:-4]] = pickle.load(fh)["path"]
	return out


def arestas():
	ult, sc = {}, {}
	with open(PROJ + "/overrides.jsonl", encoding="utf-8") as f:
		for l in f:
			l = l.strip()
			if l:
				r = json.loads(l)
				if r.get("piece"):
					ult[r["piece"]] = r
	for f in glob.glob(PROJ + "/scans/S*.json"):
		with open(f, encoding="utf-8") as fh:
			s = json.load(fh)
		sc[s["id"]] = os.path.splitext(os.path.basename(s["file"].replace("\\", "/")))[0]
	return [(pid, sc[r["scan_id"]], np.rint(np.asarray(r["aresta_px"], float).reshape(-1, 2)).astype(np.int32))
			for pid, r in sorted(ult.items()) if r.get("aresta_px") and r.get("scan_id") in sc]


def shifts():
	pr = Project.open(PROJ)
	return (sombra.corte_mm(pr), *sombra.corte_extra(pr))


def seg(path, **kw):
	with Image.open(path) as im:
		rgb = np.array(im.convert("RGB"))
	t = time.perf_counter()
	r = segmentation.segment_scan(Image.fromarray(rgb), dpi=300, normalize_rotation=False, **kw)
	return rgb, r, time.perf_counter() - t


def folhas():
	os.makedirs(CACHE, exist_ok=True)
	lp = local_paths()
	ar = arestas()
	for key in sorted({k for _, k, _ in ar}):
		out = f"{CACHE}/{key}.pkl"
		if os.path.exists(out):
			continue
		if key not in lp:
			print("SEM FOLHA", key, flush=True)
			continue
		rgb, r, sec = seg(lp[key], debug=True)
		rows = []
		for pid, k, a in ar:
			if k != key:
				continue
			ctr = (a.max(0) + a.min(0)) / 2

			def dist(p):
				c = np.asarray(p["contour"]).reshape(-1, 2)
				return np.linalg.norm((c.max(0) + c.min(0)) / 2 - ctr)
			p = min(r["pieces"], key=dist)
			if dist(p) > 150:
				print("SEM PECA", pid, key, flush=True)
				continue
			contact = bool(p.get("contacto"))
			c = np.int32(p["contour"]).reshape(-1, 2)
			seed = np.int32(c if contact else p.get("face_seed", c)).reshape(-1, 2)
			x, y, w, h = cv2.boundingRect(np.vstack([seed, a]))
			off = np.maximum([x - PAD, y - PAD], 0)
			img = rgb[off[1]:y + h + PAD, off[0]:x + w + PAD].copy()

			def mask(poly):
				return cv2.fillPoly(np.zeros(img.shape[:2], np.uint8), [poly - off], 1) > 0
			rows.append(dict(pid=pid, key=key, img=img, sil=mask(seed), idx=mask(c), gt=mask(a), contact=contact,
							 bg=r["scan_background_lab"], off=off))
		with open(out, "wb") as f:
			pickle.dump(rows, f)
		print(key, r["count"], len(rows), round(sec, 1), flush=True)


def carregar():
	rows = []
	for f in sorted(glob.glob(CACHE + "/*.pkl")):
		with open(f, "rb") as fh:
			rows.extend(pickle.load(fh))
	return rows


def resumo(nome, ms):
	g = lambda k: np.array([m[k] for m in ms], float)
	d = g("missing_depth_mm")
	print(f"{nome:22s} n {len(ms)} mordidas >0,3 {int((d > .3).sum())} >0,5 {int((d > .5).sum())} máx {d.max():.3f} | "
		  f"d média {g('d_mean').mean():.4f} p95 médio {g('d_p95').mean():.3f} | falta {g('missing_mm2').mean():.2f} mm² "
		  f"sobra {g('excess_mm2').mean():.2f} mm² sobra funda máx {g('excess_depth_mm').max():.2f} média {g('excess_depth_mm').mean():.2f}",
		  flush=True)


def cv():
	rows = carregar()
	sh = shifts()
	print("arestas", len(rows), "folhas", len({r["key"] for r in rows}), "shifts", sh, flush=True)
	rng = np.random.default_rng(42)
	data = [scan_face.samples(r["img"], r["sil"].astype(np.uint8), r["gt"], r["bg"], MM, sh, rng) for r in rows]
	counts, groups = [0] * 5, {}
	for key, size in sorted(Counter(r["key"] for r in rows).items(), key=lambda x: (-x[1], x[0])):
		groups[key] = int(np.argmin(counts))
		counts[groups[key]] += size
	folds = [groups[r["key"]] for r in rows]
	res = {"indice": {}, "face": {}, "face_bruta": {}}
	orig = scan_face._protect_edge
	for i in range(5):
		models = scan_face.train([d for f, d in zip(folds, data) if f != i])
		for r, f in zip(rows, folds):
			if f != i:
				continue
			res["indice"][r["pid"]] = maskcmp.mask_metrics(r["gt"], r["idx"], MM)
			for nome, fn in (("face", orig), ("face_bruta", lambda poly, *a, **k: poly)):
				scan_face._protect_edge = fn
				c, why = scan_face.extract(r["img"], r["sil"].astype(np.uint8), r["bg"], MM, sh, models, contact=r["contact"])
				if c is None:
					print("SEM FACE", nome, r["pid"], why, flush=True)
					continue
				m = maskcmp.mask_metrics(r["gt"], maskcmp.fill_contour(c, r["gt"].shape), MM)
				m["review"] = why
				res[nome][r["pid"]] = m
			scan_face._protect_edge = orig
		print("grupo", i, counts[i], flush=True)
	for nome, v in res.items():
		resumo(nome, list(v.values()))
		d = sorted(((m["missing_depth_mm"], p) for p, m in v.items()), reverse=True)[:8]
		print("   piores mordidas", [(p, round(x, 2)) for x, p in d])
		d = sorted(((m["excess_depth_mm"], p) for p, m in v.items()), reverse=True)[:8]
		print("   piores sobras  ", [(p, round(x, 2)) for x, p in d])
	with open(WK + "/face_cv.json", "w") as f:
		json.dump(res, f, indent=1, default=float)


FOLHAS8 = os.environ["FOLHAS"].split(",") if os.environ.get("FOLHAS") else ["lote02_20261217_194301_lote_2_p1", "lote02_20261217_194301_lote_2_p2", "lote05_20261217_194306_lote_5_p1",
		   "lote05_20261217_194306_lote_5_p2", "lote2_laranja_p1", "lote2_laranja_p2", "lote5_laranja_p1", "lote5_laranja_p2"]


def final():
	rows = carregar()
	sh = shifts()
	rng = np.random.default_rng(42)
	models = scan_face.train([scan_face.samples(r["img"], r["sil"].astype(np.uint8), r["gt"], r["bg"], MM, sh, rng) for r in rows])
	lp = local_paths()
	orig = scan_face._protect_edge
	for pasta, fn in (("face", orig), ("face_bruta", lambda poly, *a, **k: poly)):
		scan_face._protect_edge = fn
		os.makedirs(f"{WK}/{pasta}", exist_ok=True)
		for key in FOLHAS8:
			rgb, r, sec = seg(lp[key], face_models=models, shadow_shifts_mm=sh)
			ps = [p for p in r["pieces"] if p["area_px"] * r["mm_per_px"] ** 2 >= ingest.MIN_PIECE_MM2]
			ns = ingest.grid_order([p["bbox"] for p in ps])
			out = []
			for n, p in sorted(zip(ns, ps), key=lambda t: t[0]):
				fc = p.get("face_contour")
				c = np.asarray(p["contour"]).reshape(-1, 2) if fc is None else np.asarray(fc, float).reshape(-1, 2)
				s = shape.analyse(c, MM)
				out.append({"n": n, "contour": c, "indice": np.asarray(p["contour"]).reshape(-1, 2), "bbox": p["bbox"],
							"area_mm2": float(cv2.contourArea(np.float32(c))) * MM * MM, "flags": {"review": p.get("face_review"), "sem_face": fc is None},
							"ok": bool(s.ok), "cls": getattr(s, "cls", None)})
			with open(f"{WK}/{pasta}/{key}.pkl", "wb") as f:
				pickle.dump({"path": lp[key], "error": None, "seconds": sec, "mm_per_px": r["mm_per_px"], "bg": r["scan_background_lab"],
							 "rejected": [], "n_segmented": r["count"], "pieces": out}, f)
			print(pasta, key, len(out), round(sec, 2), [(q["n"], q["flags"]["review"]) for q in out if q["flags"]["review"] or q["flags"]["sem_face"]], flush=True)
	scan_face._protect_edge = orig


def esym():
	from tools.verify import regressao as reg
	sh = shifts()
	fora = {os.path.splitext(os.path.basename(v))[0] for v in reg.ESYM_SCANS.values()}
	rows = [r for r in carregar() if r["key"] not in fora]
	rng = np.random.default_rng(42)
	models = scan_face.train([scan_face.samples(r["img"], r["sil"].astype(np.uint8), r["gt"], r["bg"], MM, sh, rng) for r in rows])
	print("treino", len(rows), flush=True)
	faces, indice = {}, {}
	for nome, path in reg.ESYM_SCANS.items():
		with Image.open(path) as im:
			res = segmentation.segment_scan(im, face_models=models, shadow_shifts_mm=sh)
		ps = res["pieces"]
		ordem = reg._ordem_grelha([p["bbox"] for p in ps])
		faces[nome] = [shape.analyse(ps[i]["face_contour"], MM) for i in ordem]
		indice[nome] = [shape.analyse(np.asarray(ps[i]["contour"]).reshape(-1, 2), MM) for i in ordem]
	gemea = np.array([reg._esym_gemea(i) for i in range(20)])
	for nome, S in (("indice", indice), ("face", faces)):
		for a in ("A1", "A2"):
			m = np.array([[shape.free_dist(x, y)[0] for y in S["B2"]] for x in S[a]])
			d = m[np.arange(20), gemea]
			outra = np.where(np.eye(20)[gemea] > 0, np.inf, m).min(1)
			print(nome, a, "x B2: gémea mediana", round(float(np.median(d)), 3), "máx", round(float(d.max()), 3), "top-1",
				  int((m.argmin(1) == gemea).sum()), "inverso", int((m.argmin(0) == gemea).sum()), "| não gémea mais perto (mediana)",
				  round(float(np.median(outra)), 3), "margem mínima", round(float((outra - d).min()), 3), flush=True)


if __name__ == "__main__":
	if not (WK and PROJ and BASE):
		print(__doc__)
		sys.exit(2)
	for passo in sys.argv[1:]:
		{"folhas": folhas, "cv": cv, "final": final, "esym": esym}[passo]()
