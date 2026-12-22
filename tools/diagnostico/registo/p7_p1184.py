"""Ponto 7 da ronda 2026-12-03: saco 7 nº 1 (P1184, R0039), digitalização original contra a nova.

Só leitura. A folha nova (``images/pieces/saco 7 n1 corrigida.jpg``, não importada) é segmentada em memória por
``src.leitura.ingest.segment_sheet`` sem projeto (nada é escrito); a peça nova é comparada com a forma guardada de P1184
(classe, cordas, ``shape.free_dist``) e com a gémea colocada de (11,49), se houver. Imagens de prova (recortes da folha
original e da nova com o contorno, e as duas silhuetas sobrepostas depois do registo rígido) em ``<pasta de saída>``.

uso: python tools/diagnostico/registo/p7_p1184.py <cópia> <pasta de saída>
"""
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K  # noqa: E402
from src.leitura import shape as SH  # noqa: E402
from src.leitura.ingest import segment_sheet  # noqa: E402
from src.projeto.state import Project  # noqa: E402

NOVA = os.path.join(K.ROOT, "images", "pieces", "saco 7 n1 corrigida.jpg")
PID = "P1184"


def crop_with_contour(img_bgr, contour_px, pad=60, color=(0, 0, 255)):
	x, y, w, h = cv2.boundingRect(contour_px.astype(np.int32))
	x0, y0 = max(0, x - pad), max(0, y - pad)
	x1, y1 = min(img_bgr.shape[1], x + w + pad), min(img_bgr.shape[0], y + h + pad)
	out = img_bgr[y0:y1, x0:x1].copy()
	raw = out.copy()
	cv2.polylines(out, [(contour_px - [x0, y0]).astype(np.int32).reshape(-1, 1, 2)], True, color, 2)
	return raw, out


def main(argv=None):
	argv = argv or sys.argv[1:]
	copia, outdir = argv[0], argv[1]
	os.makedirs(outdir, exist_ok=True)
	pr = Project.open(copia)
	p = pr.piece(PID)
	sc = pr.model.scans[p.scan_id]
	old_path = os.path.join(K.ROOT, sc["file"])
	sh_old = pr.shape(PID)
	# contorno guardado (px da folha)
	data = np.load(os.path.join(copia, "pieces", f"{p.scan_id}.npz"), allow_pickle=True)
	key = f"{PID}__contour_px" if f"{PID}__contour_px" in data.files else None
	cont_old = data[key] if key else None
	img_old = cv2.imread(old_path, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
	res = segment_sheet(NOVA, dpi=300, profile=pr.profile)
	info = {"scan_original": sc["file"], "npz_chave": key, "nova": os.path.relpath(NOVA, K.ROOT), "nova_erro": res.error,
			"nova_n_pecas": len(res.pieces), "nova_escala": res.escala, "nova_fundo": res.fundo, "avisos": res.avisos,
			"antiga": {"cls": sh_old.cls, "cordas": [round(s.chord_mm, 2) for s in sh_old.sides], "ok": sh_old.ok,
					   "area_mm2": p.area_mm2, "celula": p.celula, "theta": p.theta_deg}}
	img_new = cv2.imread(NOVA, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
	if cont_old is not None:
		raw, ov = crop_with_contour(img_old, np.asarray(cont_old, float).reshape(-1, 2))
		cv2.imwrite(os.path.join(outdir, "p7_original_recorte.jpg"), raw)
		cv2.imwrite(os.path.join(outdir, "p7_original_contorno.jpg"), ov)
	small = cv2.resize(img_new, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
	cv2.imwrite(os.path.join(outdir, "p7_nova_folha_25pc.jpg"), small)
	news = []
	for k, q in enumerate(res.pieces):
		shp = q["shape"]
		c = np.asarray(q["contour"], float).reshape(-1, 2)
		raw, ov = crop_with_contour(img_new, c, color=(255, 0, 0))
		cv2.imwrite(os.path.join(outdir, f"p7_nova_{k}_recorte.jpg"), raw)
		cv2.imwrite(os.path.join(outdir, f"p7_nova_{k}_contorno.jpg"), ov)
		d = {"k": k, "cls": shp.cls, "ok": shp.ok, "cordas": [round(s.chord_mm, 2) for s in shp.sides] if shp.ok else None,
			 "area_mm2": round(float(q.get("area_mm2") or 0), 2), "flags": q.get("flags")}
		if shp.ok and sh_old.ok:
			fd = SH.free_dist(sh_old, shp)
			d["free_dist_mm"] = (round(float(fd[0]), 3) if isinstance(fd, (tuple, list)) else round(float(fd), 3))
			# sobreposição: as duas silhuetas em mm depois do registo rígido (nova -> antiga)
			try:
				reg = SH.register_rigid(shp.c, sh_old.c)
				T = np.asarray(reg["points_mm"], float)
				d["registo"] = {"rms_mm": round(float(reg["rms_mm"]), 3), "ok": bool(reg.get("ok")),
								"rms_cantos_mm": (None if reg.get("rms_cantos_mm") is None else round(float(reg["rms_cantos_mm"]), 3))}
				if T is not None:
					allp = np.vstack([sh_old.c, T])
					mn = allp.min(0) - 1
					sc_ = 20.0
					W, H = (np.ptp(allp, 0) + 2) * sc_
					canvas = np.full((int(H) + 1, int(W) + 1, 3), 255, np.uint8)
					cv2.polylines(canvas, [((sh_old.c - mn) * sc_).astype(np.int32).reshape(-1, 1, 2)], True, (0, 0, 255), 2)
					cv2.polylines(canvas, [((T - mn) * sc_).astype(np.int32).reshape(-1, 1, 2)], True, (255, 0, 0), 2)
					cv2.imwrite(os.path.join(outdir, f"p7_sobreposicao_{k}.png"), canvas)
					dd = np.min(np.linalg.norm(T[:, None] - sh_old.c[None], axis=-1), axis=1)
					d["dist_nova_a_antiga_mm"] = {"mediana": round(float(np.median(dd)), 3), "p95": round(float(np.percentile(dd, 95)), 3),
												  "max": round(float(dd.max()), 3)}
			except Exception as ex:  # noqa: BLE001
				d["registo_erro"] = repr(ex)
		news.append(d)
	info["nova_pecas"] = news
	# gémea
	tw = pr.profile.twin(*p.celula) if p.celula else None
	occ = pr.board[tuple(tw)] if tw else None
	if occ and occ.get("peca_id"):
		st = pr.shape(occ["peca_id"])
		info["gemea"] = {"cell": list(tw), "piece": occ["peca_id"], "cls": st.cls, "cordas": [round(s.chord_mm, 2) for s in st.sides]}
		fo = SH.free_dist(sh_old, st)
		info["gemea"]["free_antiga"] = round(float(fo[0] if isinstance(fo, (tuple, list)) else fo), 3)
		for d, q in zip(news, res.pieces):
			if q["shape"].ok:
				fn = SH.free_dist(q["shape"], st)
				d["free_gemea_mm"] = round(float(fn[0] if isinstance(fn, (tuple, list)) else fn), 3)
	K.write_json(os.path.join(outdir, "p7_p1184.json"), info)
	print(json.dumps(info, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
	main()
