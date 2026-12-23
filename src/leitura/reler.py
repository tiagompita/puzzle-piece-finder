"""«Ler de novo esta folha» (2026-12-22): cut again the pieces of ONE imported sheet, from the same image, with the code of
today, keeping what the user did with them.

A sheet imported with a defect of the segmentation that was corrected later (the wrong background of bag 2) kept its bad
silhouettes for good: the only way out was to delete the import and import the PDF again, which gives the pieces new ids
and may give them new numbers. Here each piece keeps its id, bag, number, state and cell
(:func:`src.desenho.render.rebuild_assets` with ``rematch``: matched by where it is on the sheet), only its silhouette
changes; a piece the first reading had missed is added after the last number of the bag. Contours drawn by hand stay as
drawn, and a pose set by hand stays (it is written in the coordinates of the same image).

Two phases, like :mod:`src.leitura.ingest`: :func:`ler` segments, outside any lock, and writes nothing; :func:`aplicar` runs
under the caller's write lock. :func:`desfazer` puts back the silhouettes, crops and order of before, from the copy
:func:`aplicar` left in ``releituras/<sheet>-<n>/`` of the project (outside git, like ``pieces/`` and ``crops/``).
"""
import copy
import datetime as _dt
import json
import os
import shutil
from typing import Optional

import numpy as np

from src.projeto.state import RESEGMENT_FIELDS, StateError, write_atomic

__all__ = ["PASTA", "MOTIVO", "MOTIVO_DESFAZ", "ler", "aplicar", "desfazer", "ultima", "numeros_txt"]

PASTA = "releituras"
MOTIVO = "releitura"
MOTIVO_DESFAZ = "releitura_desfeita"
FEITA = ".desfeita"             # suffix of a copy already used by :func:`desfazer`


def _campos(p) -> dict:
	return {k: copy.deepcopy(getattr(p, k)) for k in RESEGMENT_FIELDS + ("index_in_scan",)}


def _recusa(project, sid: str) -> Optional[str]:
	sc = project.model.scans.get(sid)
	if sc is None:
		return f"folha desconhecida {sid}"
	if sc.get("removida"):
		return "esta importação foi apagada: repõe-na primeiro"
	if (sc.get("kind") or "soltas") != "soltas":
		return "só folhas de peças soltas podem ser lidas de novo"
	return None


def numeros_txt(ns: list) -> str:
	"""«nº 129», «nº 129 e 130», «nº 3, 4 e 9»."""
	t = [str(n) for n in ns]
	return "nº " + (t[0] if len(t) == 1 else ", ".join(t[:-1]) + " e " + t[-1]) if t else ""


def ler(project, sid: str, *, segment=None) -> dict:
	"""Segment the image of ``sid`` again (no lock, nothing written): ``{"seg": the segmentation}`` or ``{"error"}``."""
	from PIL import Image
	from src.desenho.render import REPO
	bad = _recusa(project, sid)
	if bad:
		return {"error": bad}
	sc = project.model.scans[sid]
	f = sc.get("file") or ""
	ap = f if os.path.isabs(f) else os.path.join(REPO, f)
	if not f or not os.path.exists(ap):
		return {"error": f"a imagem desta folha não está neste computador ({f or 'sem ficheiro'})"}
	if segment is None:
		from src.leitura.segmentation import segment_scan as segment
	try:
		with Image.open(ap) as im:
			photo = im.convert("RGB")
	except Exception as e:  # noqa: BLE001 - an unreadable file is an answer, not a crash
		return {"error": f"imagem ilegível: {type(e).__name__}: {e}"}
	seg = segment(photo, dpi=float(sc.get("dpi") or project.profile.dpi), normalize_rotation=False)
	return {"error": f"segment_scan: {seg['error']}"} if "error" in seg else {"seg": seg}


def _copias(project, sid: str) -> list:
	"""``[(n, folder)]`` of the copies of ``sid``, oldest first (the used ones too)."""
	base, out = project.p(PASTA), []
	for d in (os.listdir(base) if os.path.isdir(base) else []):
		s, _, n = d.replace(FEITA, "").rpartition("-")
		if s == sid and n.isdigit():
			out.append((int(n), os.path.join(base, d)))
	return sorted(out)


def ultima(project, sid: str) -> Optional[dict]:
	"""The last reading of ``sid`` that :func:`desfazer` can undo: its ``antes.json`` plus ``pasta``; None without one."""
	c = [d for _, d in _copias(project, sid) if not d.endswith(FEITA) and os.path.exists(os.path.join(d, "antes.json"))]
	if not c:
		return None
	with open(os.path.join(c[-1], "antes.json"), encoding="utf-8") as f:
		return dict(json.load(f), pasta=c[-1])


def _gravar(pasta: str, d: dict) -> None:
	def w(tmp):
		with open(tmp, "w", encoding="utf-8", newline="\n") as f:
			json.dump(d, f, ensure_ascii=False, indent=1)
	write_atomic(os.path.join(pasta, "antes.json"), w)


def _guardar(project, sid: str) -> tuple:
	"""Copy what :func:`desfazer` needs (arrays, crops, fields of every piece of the sheet); ``(folder, dict)``."""
	n = max([k for k, _ in _copias(project, sid)] or [0]) + 1
	pasta = project.p(PASTA, f"{sid}-{n}")
	os.makedirs(os.path.join(pasta, "crops"))
	npz = project.p("pieces", f"{sid}.npz")
	if os.path.exists(npz):
		shutil.copyfile(npz, os.path.join(pasta, "pieces.npz"))
	pecas = {}
	for p in project.pieces.values():
		if p.scan_id != sid:
			continue
		pecas[p.id] = _campos(p)
		if p.crop_path and os.path.exists(project.p(p.crop_path)):
			shutil.copyfile(project.p(p.crop_path), os.path.join(pasta, "crops", f"{p.id}.png"))
	d = {"scan": sid, "t": _dt.datetime.now().isoformat(timespec="seconds"), "pecas": pecas, "novas": []}
	_gravar(pasta, d)
	return pasta, d


def _poses(project, sid: str) -> dict:
	return {p.id: copy.deepcopy(p.pose_manual) for p in project.pieces.values() if p.scan_id == sid and p.pose_manual}


def _repor_poses(project, poses: dict) -> None:
	"""A new silhouette clears the pose set by hand; the image is the same, so the same numbers are the same pose."""
	from src.desenho import render
	postas = []
	for pid, m in poses.items():
		p = project.piece(pid)
		if p.pose_manual is None and p.estado == "colocada" and p.celula is not None and list(p.celula) == list(m["cell"]):
			project.set_pose(pid, m["theta_deg"], m["dx_mm"], m["dy_mm"], nota=m.get("nota") or "", pivot_mm=m["pivot_mm"])
			postas.append(pid)
	if postas:
		render.commit_placements(project, render.register_missing(project, postas)["entries"])


def _postas_de_lado_por_nos(project, sid: str) -> list:
	"""Pieces of the sheet set aside by :func:`desfazer` (their last ``piece_discarded`` has that reason)."""
	last = {}
	for e in project.events():
		if e.get("action") == "piece_discarded":
			last[e.get("piece")] = e.get("reason")
	return [p.id for p in project.pieces.values()
			if p.scan_id == sid and p.estado == "descartada" and last.get(p.id) == MOTIVO_DESFAZ]


def _juntar_novas(project, sid: str, recs: list, mmpp: float, mediana: float) -> list:
	"""Add the pieces the first reading had missed, numbered after the last number of the bag (the rule of an import)."""
	from PIL import Image
	from src.leitura.ingest import _mean_lab, grid_order, seg_flags
	from src.leitura.segmentation import piece_to_rgba
	from src.leitura.shape import analyse
	lote = project.model.scans[sid].get("lote")
	n0 = max([q.n_no_lote or 0 for q in project.pieces.values()
			  if (q.lote == lote and not project.scan_removed(q.scan_id) if lote is not None else q.scan_id == sid)] or [0])
	out = []
	for r, n in sorted(zip(recs, grid_order([r["bbox"] for r in recs])), key=lambda t: t[1]):
		cnt = np.asarray(r["contour"]).reshape(-1, 2)
		area = float(r["area_px"]) * mmpp * mmpp
		rgba = np.ascontiguousarray(np.asarray(piece_to_rgba(r["image"], r["mask"])))
		rel = f"crops/P{int(project.meta['next_ids']['P']):04d}.png"
		os.makedirs(project.p("crops"), exist_ok=True)
		Image.fromarray(rgba).save(project.p(rel))
		out.append(project.add_piece(sid, {
			"index_in_scan": int(r["index"]), "n_no_lote": n0 + int(n), "shape": analyse(cnt, mmpp), "contour": cnt,
			"bbox": [int(v) for v in r["bbox"]], "crop_path": rel, "mean_lab": _mean_lab(rgba),
			"area_mm2": round(area, 2), "flags": seg_flags(r, area, mediana)}))
	return out


def aplicar(project, sid: str, seg: dict) -> dict:
	"""Write the reading ``seg`` of :func:`ler` (the caller holds the write lock): ``{scan, pecas: [ids kept], mudadas:
	[ids whose silhouette changed], novas: [ids], numeros_novas}`` or ``{"error"}`` with nothing written (a piece of the
	sheet that is not in the new reading, or a sheet that lent pieces to «Digitalizei esta peça de novo»)."""
	from src.desenho import render
	from src.leitura.ingest import MIN_PIECE_MM2, write_overlay
	bad = _recusa(project, sid)
	if bad:
		return {"error": bad}
	poses = _poses(project, sid)
	repor = _postas_de_lado_por_nos(project, sid)
	pasta, d = _guardar(project, sid)
	r = render.rebuild_assets(project, progress=None, scans=[sid], force_scans=[sid], motivo=MOTIVO,
							  segment=lambda *a, **k: seg, clean=False, register=False, rematch=True)
	if r["errors"]:
		shutil.rmtree(pasta, ignore_errors=True)
		return {"error": "; ".join(r["errors"])}
	mmpp = float(seg.get("mm_per_px") or 25.4 / float(project.model.scans[sid].get("dpi") or project.profile.dpi))
	areas = [a for a in (float(p["area_px"]) * mmpp * mmpp for p in seg["pieces"]) if a >= MIN_PIECE_MM2]
	novas = _juntar_novas(project, sid, r["novas"].get(sid) or [], mmpp, float(np.median(areas)) if areas else 0.0)
	for pid in repor:
		project.undiscard(pid)
	_repor_poses(project, poses)
	project.save()
	d["novas"] = novas + repor
	_gravar(pasta, d)
	write_overlay(project, sid)
	mud = [c["piece"] for c in r["changed"]]
	return {"scan": sid, "pecas": sorted(set(d["pecas"]) - set(repor)), "mudadas": mud, "novas": d["novas"],
			"numeros_novas": sorted(project.piece(q).n_no_lote for q in d["novas"] if project.piece(q).n_no_lote is not None)}


def desfazer(project, sid: str) -> dict:
	"""Undo the last :func:`aplicar` of ``sid`` (under the write lock): silhouettes, crops and order of before; the pieces it
	added are set aside. Refused, with nothing written, when a contour of the sheet was drawn by hand since, or an added
	piece is on the board or in a group. ``{scan, pecas, novas}`` or ``{"error"}``."""
	from src.desenho import overrides as OV
	from src.desenho import render
	from src.leitura.ingest import write_overlay
	d = ultima(project, sid)
	if d is None:
		return {"error": "esta folha não foi lida de novo"}
	usadas = [q for q in d["novas"] if q in project.pieces and project.piece(q).estado in ("colocada", "em_seccao")]
	if usadas:
		return {"error": f"{len(usadas)} das peças novas desta folha já estão no tabuleiro ou num grupo: tira-as primeiro"}
	man = OV.latest_overrides(project)
	if any(str((man.get(pid) or {}).get("t") or "") > d["t"] for pid in d["pecas"]):
		return {"error": "corrigiste o recorte de uma peça desta folha depois de a ler de novo: já não dá para voltar atrás"}
	npz, velho = project.p("pieces", f"{sid}.npz"), os.path.join(d["pasta"], "pieces.npz")
	if not os.path.exists(velho):
		return {"error": "falta a cópia da leitura anterior"}
	poses = _poses(project, sid)
	arrs = {}
	with np.load(npz, allow_pickle=False) as z:                    # the added pieces stay in the project, set aside
		arrs.update({k: z[k] for k in z.files if k.split("__")[0] not in d["pecas"]})
	with np.load(velho, allow_pickle=False) as z:
		arrs.update({k: z[k] for k in z.files})
	write_atomic(npz, lambda tmp: np.savez_compressed(tmp, **arrs))
	for pid in d["pecas"]:
		src = os.path.join(d["pasta"], "crops", f"{pid}.png")
		p = project.pieces.get(pid)
		if p is not None and p.crop_path and os.path.exists(src):
			write_atomic(project.p(p.crop_path), lambda tmp, src=src: shutil.copyfile(src, tmp))
		project.forget_shape(pid)
	render._drop_stale_caches(project, sid, sorted(d["pecas"]))
	for pid, campos in sorted(d["pecas"].items()):
		if pid in project.pieces and json.loads(json.dumps(_campos(project.piece(pid)))) != campos:
			project.resegment_piece(pid, motivo=MOTIVO_DESFAZ, **campos)
	_repor_poses(project, poses)
	for q in d["novas"]:
		try:
			project.discard(q, reason=MOTIVO_DESFAZ)
		except StateError:
			pass                                                    # already set aside by the user
	project.save()
	postas = [pid for pid in d["pecas"] if pid in project.pieces and project.piece(pid).estado == "colocada"]
	if postas:
		render.commit_placements(project, render.register_missing(project, postas)["entries"])
	write_overlay(project, sid)
	os.rename(d["pasta"], d["pasta"] + FEITA)
	return {"scan": sid, "pecas": sorted(d["pecas"]), "novas": list(d["novas"])}
