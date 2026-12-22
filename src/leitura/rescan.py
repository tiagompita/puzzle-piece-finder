"""«Digitalizei esta peça de novo» (ronda 2026-12-03): replace the silhouette, crop and sheet of one piece by a new
scan of the same physical piece, keeping its id, bag, number, state and cell.

Two phases, like :mod:`src.leitura.ingest`: :func:`prepare` (segments the new sheet, outside any lock, writes nothing) and
:func:`commit` (under the caller's write lock: a scan of kind :data:`src.projeto.state.RESCAN_KIND` in the piece's bag,
idempotent by sha256, the new arrays in ``pieces/<scan>.npz``, the crop in ``crops/<piece>__<scan>.png``, one
``piece_rescanned`` event, the sheet overlays, the display caches and the board registration of a placed piece).
:func:`flip` is the undo (and the redo of the undo): another ``piece_rescanned`` with ``desfaz`` whose ``depois``
is the ``antes`` of the last one; the old arrays and crop were never touched, so it is exact.

Differences in shape between the old and the new silhouette only WARN (:func:`compare`): the reason to rescan is
usually that the old one was badly read. A manual contour drawn on the old sheet stops counting on the new one
(:func:`src.desenho.overrides.latest_overrides` reads only lines of the piece's current sheet) and comes back with the undo.
The board pose ``theta_deg`` is carried over through the rigid fit of the old silhouette onto the new one
(:func:`src.leitura.shape.register_rigid`; ``x_board = R(theta) (x_scan - pivot) + …``, so ``theta_new = theta_old - rot``).
"""
import copy
import os
from typing import Optional

import numpy as np

from src.projeto.state import RESCAN_FIELDS, RESCAN_KIND, StateError, file_sha256

__all__ = ["WARN_FREE_MM", "WARN_CHORD_MM", "piece_fields", "compare", "prepare", "commit", "flip", "last_rescan",
		   "shape_on", "rescan_rotation", "Preview"]

WARN_FREE_MM = 0.6      # free distance old vs new above which the GUI warns (E-sym: re-scan 0.27 mm, nearest non-twin >= 0.60)
WARN_CHORD_MM = 0.3     # a side chord that moved more than this (best cyclic alignment) is named in the warnings


class Preview(dict):
	"""What :func:`prepare` returns (a dict; ``res`` = the :class:`src.leitura.ingest.SheetResult`, kept in memory only)."""


def piece_fields(p) -> dict:
	"""The :data:`src.projeto.state.RESCAN_FIELDS` of piece ``p`` (deep copies; ``celula`` is not one of them)."""
	return {k: copy.deepcopy(getattr(p, k)) for k in RESCAN_FIELDS}


def _norm180(a: float) -> float:
	a = (float(a) + 180.0) % 360.0 - 180.0
	return 180.0 if a == -180.0 else a


def compare(old, new) -> dict:
	"""Pure: how the new silhouette ``new`` differs from ``old`` (:class:`src.leitura.shape.Shape`, either may be None).
	``{free_mm, cls_antes, cls_depois, cordas_antes, cordas_depois, cordas_dif_mm, avisos}``; the chords are
	compared on the best cyclic alignment (the new sheet may hold the piece turned)."""
	from src.leitura.shape import free_dist
	out = {"free_mm": None, "cls_antes": getattr(old, "cls", None), "cls_depois": getattr(new, "cls", None),
		   "cordas_antes": None, "cordas_depois": None, "cordas_dif_mm": None, "avisos": []}
	if old is None or new is None:
		out["avisos"].append("sem forma antiga para comparar" if old is None else "a nova silhueta não tem forma")
		return out
	out["free_mm"] = round(free_dist(old, new)[0], 3)
	a = [float(x) for x in (old.lens if old.ok else [])]
	b = [float(x) for x in (new.lens if new.ok else [])]
	if len(a) == 4 and len(b) == 4:
		k = min(range(4), key=lambda s: sum(abs(a[i] - b[(i + s) % 4]) for i in range(4)))
		b = [b[(i + k) % 4] for i in range(4)]
		out["cordas_antes"], out["cordas_depois"] = [round(x, 2) for x in a], [round(x, 2) for x in b]
		out["cordas_dif_mm"] = [round(y - x, 2) for x, y in zip(a, b)]
		big = [d for d in out["cordas_dif_mm"] if abs(d) > WARN_CHORD_MM]
		if big:
			out["avisos"].append(f"{len(big)} lado(s) com a corda diferente em mais de {WARN_CHORD_MM:g} mm".replace(".", ","))
	if out["cls_antes"] != out["cls_depois"]:
		out["avisos"].append(f"a classe muda ({out['cls_antes']} → {out['cls_depois']})")
	if out["free_mm"] > WARN_FREE_MM:
		out["avisos"].append(f"a silhueta muda {out['free_mm']:.2f} mm (uma peça digitalizada de novo costuma mudar menos de "
							 f"{WARN_FREE_MM:g} mm)".replace(".", ","))
	return out


def shape_on(project, pid: str, sid: str):
	"""The :class:`src.leitura.shape.Shape` of ``pid`` stored on sheet ``sid`` (pending arrays first, then
	``pieces/<sid>.npz``), whatever sheet the piece is on now; None when absent."""
	from src.leitura.shape import Shape
	from src.projeto.state import _SHAPE_SKIP, read_retry
	pre = f"{pid}__"
	arrs = project._pending_arrays.get(sid) or {}
	d = {k[len(pre):]: v for k, v in arrs.items() if k.startswith(pre)}
	if not d:
		fp = project.p("pieces", f"{sid}.npz")
		if not os.path.exists(fp):
			return None

		def rd():
			with np.load(fp, allow_pickle=False) as z:
				return {k[len(pre):]: z[k] for k in z.files if k.startswith(pre)}
		d = read_retry(rd)
	d = {k: v for k, v in d.items() if k not in _SHAPE_SKIP}
	return Shape.from_arrays(d) if "c" in d else None


def rescan_rotation(old, new) -> Optional[float]:
	"""Rotation (deg, :func:`src.leitura.shape.register_rigid` convention) that carries the old silhouette onto the new one,
	or None when either is missing / the fit failed."""
	from src.leitura.shape import register_rigid
	if old is None or new is None:
		return None
	r = register_rigid(np.asarray(old.c, float), np.asarray(new.c, float))
	return float(r["theta_deg"]) if r.get("theta_deg") is not None else None


def _theta_after(theta, rot) -> Optional[float]:
	if theta is None or rot is None:
		return None
	return round(_norm180(float(theta) - float(rot)), 4)


def last_rescan(project, pid: str) -> Optional[dict]:
	"""The last ``piece_rescanned`` event of ``pid`` (None if none)."""
	return next((e for e in reversed(project.events()) if e.get("action") == "piece_rescanned" and e.get("piece") == pid), None)


def _check_piece(project, pid: str):
	if pid not in project.pieces:
		raise StateError(f"peça desconhecida {pid}")
	p = project.piece(pid)
	if p.estado == "descartada":
		raise StateError(f"{pid} está descartada")
	if p.lote is None:
		raise StateError(f"{pid} não é de um saco (peça do legado)")
	return p


def prepare(project, pid: str, path: str, *, dpi: Optional[float] = None, segment=None) -> Preview:
	"""Read the new sheet ``path`` (image or one-page PDF) for piece ``pid``; nothing is written (outside any lock).

	* the file's sha256 already a scan of the project: the sheet this piece was rescanned to before -> ``reusar`` =
	  that scan (no segmentation; the commit flips back to it), the piece's current sheet -> ``igual`` (nothing to
	  do), any other sheet -> ``error``;
	* else ``segment_sheet`` (the import's own path); several pieces on the sheet -> the closest to the old
	  silhouette (free distance), the others go to ``indices_ignorados``.

	Returns a :class:`Preview` ``{piece, sha256, caminho, dpi, escolhida, n_pecas_folha, comparacao, avisos, manual,
	antes, res}`` or ``{error}``."""
	from src.desenho import overrides as OV
	from src.leitura.ingest import segment_sheet
	from src.leitura.sheets import expand_sources
	try:
		p = _check_piece(project, pid)
	except StateError as e:
		return Preview(error=str(e))
	sheets = expand_sources([path])
	if len(sheets) != 1:
		return Preview(error=f"o ficheiro tem {len(sheets)} páginas: escolhe uma folha só")
	sh = sheets[0]
	if sh.erro:
		return Preview(error=sh.erro)
	sha = file_sha256(sh.caminho)
	manual = bool(OV.has_override(project, pid))
	base = Preview(piece=pid, sha256=sha, caminho=sh.caminho, manual=manual, antes=piece_fields(p))
	old = project.scan_by_sha256(sha)
	if old is not None:
		sc = project.model.scans[old]
		if old == p.scan_id:
			return Preview(base, igual=True, scan_id=old, avisos=["esta folha já é a desta peça"])
		if sc.get("kind") == RESCAN_KIND and (sc.get("meta") or {}).get("substitui") == pid:
			new = shape_on(project, pid, old)
			cmp_ = compare(project.shape(pid), new)
			return Preview(base, reusar=old, comparacao=cmp_, avisos=list(cmp_["avisos"]), n_pecas_folha=None, escolhida=None)
		return Preview(error=f"esta folha já foi importada como {old} (saco {sc.get('lote')}); não é desta peça")
	d = float(sh.dpi or dpi or project.profile.dpi or 300)
	res = segment_sheet(sh.caminho, dpi=d, segment=segment, kind=RESCAN_KIND, profile=project.profile)
	if res.error:
		return Preview(error=res.error)
	if not res.pieces:
		return Preview(error="não encontrei nenhuma peça nesta folha")
	oldsh = project.shape(pid)
	if len(res.pieces) == 1 or oldsh is None:
		k = max(range(len(res.pieces)), key=lambda i: res.pieces[i]["area_mm2"])
	else:
		from src.leitura.shape import free_dist
		k = min(range(len(res.pieces)), key=lambda i: free_dist(oldsh, res.pieces[i]["shape"])[0])
	cmp_ = compare(oldsh, res.pieces[k]["shape"])
	avisos = list(res.avisos) + list(cmp_["avisos"])
	if len(res.pieces) > 1:
		avisos.insert(0, f"a folha tem {len(res.pieces)} peças; usei a mais parecida com a antiga (nº {res.pieces[k]['n']} da folha)")
	return Preview(base, dpi=d, escolhida=k, n_pecas_folha=len(res.pieces), comparacao=cmp_, avisos=avisos, res=res)


def _after(project, pid: str, sids) -> dict:
	"""Overlays of the sheets involved, display caches of the piece, board registration of a placed piece."""
	from src.desenho import render
	from src.leitura.ingest import write_overlay
	errs = []
	for sid in sids:
		try:
			write_overlay(project, sid)
		except (ValueError, OSError) as e:
			errs.append(f"{sid}: overlay: {e}")
		render._drop_stale_caches(project, sid, [pid])
	p = project.piece(pid)
	reg = None
	if p.estado == "colocada" and p.celula is not None:
		rr = render.register_missing(project, [pid])
		render.commit_placements(project, rr["entries"], rr["tokens"])
		reg = {"registadas": sorted(rr["entries"]), "erros": rr.get("errors") or {}}
	return {"erros": errs, "registo": reg}


def commit(project, prev: dict, *, nota: str = "") -> dict:
	"""Apply a :func:`prepare` result (the caller holds the project's write lock). Returns ``{ok, piece, scan_id,
	evento, avisos, igual?, depois}`` or ``{error}``."""
	from PIL import Image
	if prev.get("error"):
		return {"error": prev["error"]}
	pid = prev["piece"]
	try:
		p = _check_piece(project, pid)
	except StateError as e:
		return {"error": str(e)}
	if (p.scan_id, int(p.index_in_scan)) != (prev["antes"]["scan_id"], int(prev["antes"]["index_in_scan"])):
		return {"error": f"{pid} mudou de folha entretanto; volta a escolher o ficheiro"}
	if prev.get("igual"):
		return {"ok": True, "igual": True, "piece": pid, "scan_id": p.scan_id, "avisos": prev.get("avisos") or []}
	if prev.get("reusar"):
		ult = last_rescan(project, pid)
		if ult is None or ult["antes"]["scan_id"] != prev["reusar"]:
			return {"error": f"a folha {prev['reusar']} não é a anterior desta peça; desfaz pela ordem"}
		return flip(project, pid, nota=nota)
	old_sid = project.scan_by_sha256(prev["sha256"])
	if old_sid is not None:
		return {"error": f"esta folha já foi importada como {old_sid}"}
	res = prev["res"]
	pp = res.pieces[prev["escolhida"]]
	sc_old = project.model.scans.get(p.scan_id) or {}
	origem = (sc_old.get("meta") or {}).get("folha_original") if sc_old.get("kind") == RESCAN_KIND else p.scan_id
	meta = {"substitui": pid, "folha_original": origem, "n_segmented": res.n_segmented, "n_rejected": len(res.rejected),
			"method": res.method, "mm_per_px": res.mm_per_px, "escala": res.escala, "fundo": res.fundo,
			"avisos": list(res.avisos),
			"indices_ignorados": sorted(int(q["index_in_scan"]) for i, q in enumerate(res.pieces) if i != prev["escolhida"])}
	try:
		sid = project.add_scan(res.scan_path, dpi=res.dpi, lote=p.lote, kind=RESCAN_KIND, meta=meta, unique=True)
	except StateError as e:
		return {"error": str(e)}
	shape = pp["shape"]
	arrs = project._pending_arrays.setdefault(sid, {})
	for k, v in shape.to_arrays().items():
		arrs[f"{pid}__{k}"] = v
	arrs[f"{pid}__contour_px"] = np.asarray(pp["contour"]).reshape(-1, 2).astype(np.int32)
	os.makedirs(project.p("crops"), exist_ok=True)
	crop_rel = f"crops/{pid}__{sid}.png"
	Image.fromarray(pp["rgba"]).save(project.p(crop_rel))
	rot = rescan_rotation(project.shape(pid), shape)
	antes = piece_fields(p)
	depois = {"scan_id": sid, "index_in_scan": int(pp["index_in_scan"]), "bbox": [int(v) for v in pp["bbox"]],
			  "cls": shape.cls, "n_flat": int(shape.n_flat), "chords_mm": [round(float(x), 3) for x in shape.lens],
			  "area_mm2": pp["area_mm2"], "shape_ok": bool(shape.ok), "flags": dict(pp["flags"]), "mean_lab": pp["mean_lab"],
			  "crop_path": crop_rel, "theta_deg": _theta_after(p.theta_deg, rot), "pose_manual": None}
	info = {"rot_deg": None if rot is None else round(rot, 4), "celula": None if p.celula is None else list(p.celula),
			"avisos": list(prev.get("avisos") or []),
			"manual_antes": bool(prev.get("manual"))}
	if nota:
		info["nota"] = str(nota)
	ev = project.rescan_piece(pid, antes, depois, **info)
	project.save()
	after = _after(project, pid, [antes["scan_id"], sid])
	return {"ok": True, "piece": pid, "scan_id": sid, "evento": ev, "avisos": info["avisos"], "depois": depois, **after}


def flip(project, pid: str, *, nota: str = "") -> dict:
	"""Undo the last ``piece_rescanned`` of ``pid`` (and, called again, redo it): a new ``piece_rescanned`` whose
	``depois`` is the last one's ``antes`` (``desfaz`` = not the last one's). The pose is carried over again from the
	current silhouette; a manual pose comes back only if the piece is still in the same cell. Returns ``{ok, piece,
	scan_id, evento, desfaz}`` or ``{error}``."""
	try:
		p = _check_piece(project, pid)
	except StateError as e:
		return {"error": str(e)}
	ult = last_rescan(project, pid)
	if ult is None:
		return {"error": f"{pid} nunca foi digitalizada de novo"}
	if (ult["depois"]["scan_id"], int(ult["depois"]["index_in_scan"])) != (p.scan_id, int(p.index_in_scan)):
		return {"error": f"{pid} já não está na folha {ult['depois']['scan_id']}"}
	alvo = copy.deepcopy(ult["antes"])
	rot = rescan_rotation(project.shape(pid), shape_on(project, pid, alvo["scan_id"]))
	if p.theta_deg == ult["depois"].get("theta_deg") and p.celula is not None and list(p.celula) == list(ult.get("celula") or []):
		alvo["theta_deg"] = ult["antes"].get("theta_deg")       # nothing moved since: the exact pose of before
	else:
		alvo["theta_deg"] = _theta_after(p.theta_deg, rot)
	pm = alvo.get("pose_manual")
	if pm is not None and not (p.estado == "colocada" and p.celula is not None and list(pm.get("cell") or []) == list(p.celula)):
		alvo["pose_manual"] = None
	antes = piece_fields(p)
	desfaz = not ult.get("desfaz")
	info = {"rot_deg": None if rot is None else round(rot, 4), "celula": None if p.celula is None else list(p.celula),
			"desfaz_t": ult.get("t")}
	if nota:
		info["nota"] = str(nota)
	ev = project.rescan_piece(pid, antes, alvo, desfaz=desfaz, **info)
	project.save()
	after = _after(project, pid, [antes["scan_id"], alvo["scan_id"]])
	return {"ok": True, "piece": pid, "scan_id": alvo["scan_id"], "evento": ev, "desfaz": desfaz, **after}


def main(argv=None) -> int:
	"""``python -m src.leitura.rescan --project DIR P#### ficheiro`` («Digitalizei esta peça de novo») or ``--desfazer``."""
	import argparse
	from src.projeto.state import Project
	ap = argparse.ArgumentParser(description="Digitalizei esta peça de novo")
	ap.add_argument("--project", required=True)
	ap.add_argument("piece")
	ap.add_argument("ficheiro", nargs="?")
	ap.add_argument("--dpi", type=float, default=None)
	ap.add_argument("--desfazer", action="store_true", help="desfaz (ou refaz) a última redigitalização da peça")
	ap.add_argument("--so-ver", action="store_true", help="mostra o que mudaria, sem gravar")
	a = ap.parse_args(argv)
	pr = Project.open(a.project)
	if a.desfazer:
		r = flip(pr, a.piece)
	else:
		if not a.ficheiro:
			ap.error("falta o ficheiro")
		prev = prepare(pr, a.piece, a.ficheiro, dpi=a.dpi)
		if prev.get("error"):
			print("ERRO", prev["error"])
			return 1
		print("avisos:", prev.get("avisos"), "| comparação:", {k: v for k, v in (prev.get("comparacao") or {}).items() if k != "avisos"})
		if a.so_ver:
			return 0
		r = commit(pr, prev)
	if r.get("error"):
		print("ERRO", r["error"])
		return 1
	print({k: v for k, v in r.items() if k != "evento"})
	bad = pr.check_invariants(disk=True)
	print("invariantes:", bad or "ok")
	return 0 if not bad else 2


if __name__ == "__main__":
	raise SystemExit(main())
