"""Ronda 2026-12-02 C2: juntas pretas no tabuleiro (só diagnóstico; critérios em privado/prompts/2026-12-02-juntas.md).

Numa CÓPIA do projeto (nunca no real). Passos:

* ``dados``: por peça colocada, a origem da colocação (log), a folha, a pose θ das ``placements.json``, a direção no scan
  de cada lado do tabuleiro, o excesso contorno − face por direção do scan (método de ``d1201r_sombra.piece_offsets``;
  só onde a face se vê, filas ``--filas``); por junta, o ``seam_gap`` do RENDER §1.2, k (lados virados para a junta que
  são S/O no scan) e a folga da face prevista.
* ``render``: compõe o tabuleiro como a GUI (``compose_board`` por omissão, 300 dpi) por blocos de células e mede, por
  junta, numa faixa de ±1,5 mm em torno da aresta comum (sem 15 % em cada ponta): fração «preta» (L* < mediana L* do
  interior das duas células − 20 na composição da GUI), fração de buraco (fundo à vista numa composição sem arte com fundo
  magenta) e fração escura desenhada (escura e não buraco). Variantes (H2): ``gui`` (omissão), ``semsombra``
  (``BOARD_SHADOW`` desligado), ``banda07`` (banda das peças claras a 0,7 mm, limpeza feita na hora), ``corrigida``
  (desenho da GUI com a translação corrigida pela sombra, :func:`corrected`: a correção proposta, simulada), ``face``
  (2026-12-03: a regra de desenho de ``src/desenho/face.py`` ligada, ``piece_ready(face=True)``: a face sem a faixa de sombra,
  posta pelo centro da face; as outras variantes desenham com ``face=False``).
* ``rebuild`` (H3): pose de ``register_piece`` feita agora contra a entrada da ``placements.json`` (incremental).

uso (raiz do worktree, PYTHONPATH=.):
  python tools/diagnostico/juntas/juntas.py dados   <cópia> <saída.json> [--filas 1-14]
  python tools/diagnostico/juntas/juntas.py render  <cópia> <dados.json> <saída.json> [--filas 1-47] [--variantes gui,semsombra,banda07]
  python tools/diagnostico/juntas/juntas.py rebuild <cópia> <saída.json>
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ceu"))
from d1201r_sombra import piece_offsets  # noqa: E402

from src.desenho import render as R  # noqa: E402
from src.projeto.state import Project  # noqa: E402

DIRV = {"N": (0.0, -1.0), "E": (1.0, 0.0), "S": (0.0, 1.0), "W": (-1.0, 0.0)}
OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}
SHADOW = {"S", "W"}
DPI = 300.0
BAND_MM = 1.5
END_TRIM = 0.15
DARK_DROP = 20.0
# excesso contorno − face por direção do scan quando a peça não tem medição: medianas das 264 peças do céu
# (docs/diagnostico/ceu/d1201t/rotacao/sombra.json)
E_MED = {"N": 0.45, "E": 0.30, "S": 1.30, "W": 1.15}


def _rows(s):
	a, b = s.split("-")
	return int(a), int(b)


def scan_dir(theta_deg: float, board_side: str) -> str:
	"""Direção no referencial do scan do lado ``board_side`` de uma peça posta com a pose ``theta_deg``."""
	b = np.array(DIRV[board_side])
	v = R._R(-float(theta_deg)) @ b
	a = np.degrees(np.arctan2(v[1], v[0]))
	return ("E", "S", "W", "N")[int(np.round(a / 90.0)) % 4]


def origins(pr) -> dict:
	"""Origem da colocação em vigor de cada peça (último evento que a pôs)."""
	kind = {}
	for f in os.listdir(pr.p("scans")):
		if f.endswith(".json"):
			d = json.load(open(pr.p("scans", f), encoding="utf-8"))
			kind[d["id"]] = d.get("kind")
	out = {}
	with open(pr.log_path, encoding="utf-8") as fh:
		for ln in fh:
			e = json.loads(ln)
			a = e.get("action")
			if a == "placed":
				out[e["piece"]] = {"buraco": "encaixa", "gemeo": "gemea", "gt": "gt", "manual": "mao",
								   "teste": "teste"}.get(e.get("origin"), str(e.get("origin")))
			elif a == "section_anchored":
				for pl in e.get("placements") or []:
					out[pl["piece"]] = "secao"
			elif a in ("unplaced", "section_unanchored"):
				for pid in ([e.get("piece")] if e.get("piece") else [pl.get("piece") for pl in e.get("placements") or []]):
					out.pop(pid, None)
	res = {}
	for pid, o in out.items():
		p = pr.piece(pid)
		if p.estado != "colocada" or p.celula is None:
			continue
		if o == "secao":
			s = pr.sections.get(p.seccao_id)
			if s is not None and getattr(s, "fonte", None) == "tiago":
				o = "grupo_tiago"
			else:
				o = "legado_" + str(kind.get(p.scan_id))
		res[pid] = o
	return res


def cmd_dados(a):
	pr = Project.open(a.copia)
	prof = pr.profile
	l0, l1 = _rows(a.filas)
	pl = R.load_placements(pr)["placements"] or {}
	miss = R.missing_placements(pr, pl)
	for pid in miss:                       # como a GUI: entrada em falta = registo na hora
		pl[pid] = R.register_piece(pr, pid, art=None, image=False)
	orig = origins(pr)
	pieces = {}
	cache = {}
	ids = sorted(R.placed_ids(pr), key=lambda i: pr.piece(i).scan_id)
	t0 = time.time()
	for pid in ids:
		p = pr.piece(pid)
		e = pl.get(pid)
		if e is None or "error" in e:
			continue
		th = float(e["theta_deg"])
		row = {"cell": list(p.celula), "scan": p.scan_id, "origem": orig.get(pid, "?"), "theta": th,
			   "zona": prof.zone_of(*p.celula), "metodo": e.get("method"), "manual": bool(e.get("manual")),
			   "secao": p.seccao_id, "scan_de": {d: scan_dir(th, d) for d in DIRV}}
		if l0 <= p.celula[0] <= l1:
			r = piece_offsets(pr, pid, cache)
			if r is not None:
				row["L"] = round(r["ref_L"], 1)
				ex = {}
				for d in DIRV:
					v = r["off"][r["dir"] == d]
					if len(v) >= 10:
						ex[d] = round(float(np.median(v)), 3)
				row["excesso_scan"] = ex
		pieces[pid] = row
	print(f"peças {len(pieces)} ({time.time() - t0:.0f} s); entradas em falta registadas na hora: {len(miss)}")
	gaps = R.seam_gaps(pr, {k: v for k, v in pl.items() if k in pieces})
	seams = []
	for g in gaps:
		A, B = g["a"], g["b"]
		da = g["dir"]                       # lado de A virado para B (E ou S)
		db = OPP[da]
		sa, sb = pieces[A]["scan_de"][da], pieces[B]["scan_de"][db]

		def ex(pid, sd):
			m = pieces[pid].get("excesso_scan") or {}
			return (m[sd], True) if sd in m else (E_MED[sd], False)

		ea, ma = ex(A, sa)
		eb, mb = ex(B, sb)
		seams.append({"a": A, "b": B, "cells": g["cells"], "dir": da, "gap_mm": round(g["gap_mm"], 3),
					  "gap_sil_mm": round(g["gap_sil_mm"], 3), "scan_a": sa, "scan_b": sb,
					  "k": int(sa in SHADOW) + int(sb in SHADOW), "e_a": ea, "e_b": eb, "e_medido": [ma, mb],
					  "face_gap_mm": round(g["gap_sil_mm"] + ea + eb, 3),
					  "zona": pieces[A]["zona"], "origem": [pieces[A]["origem"], pieces[B]["origem"]],
					  "mesma_folha": pieces[A]["scan"] == pieces[B]["scan"],
					  "mesma_secao": bool(pieces[A]["secao"]) and pieces[A]["secao"] == pieces[B]["secao"]})
	json.dump({"filas_excesso": a.filas, "pecas": pieces, "juntas": seams}, open(a.saida, "w", encoding="utf-8"),
			  ensure_ascii=False, indent=0)
	print(f"juntas {len(seams)}")


def _lab(bgr):
	return cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)


class _Variant:
	"""Interruptores do render por variante (repostos no fim)."""

	def __init__(self, name):
		self.name = name
		self.saved = {}

	def __enter__(self):
		self.saved = {"BOARD_SHADOW": R.BOARD_SHADOW, "_clean_or_crop": R._clean_or_crop}
		if self.name == "semsombra":
			R.BOARD_SHADOW = False
		elif self.name == "banda07":
			orig = self.saved["_clean_or_crop"]

			def coc(project, pid):
				if R.aresta_rgba(project, pid) is not None:
					return orig(project, pid)
				rgba = project.crop_rgba(pid)
				if rgba is None:
					return None
				p = project.piece(pid)
				return R.clean_crop(rgba, project.profile.background_lab, R._scan_mmpp(project, p.scan_id),
									light_band_mm=None)
			R._clean_or_crop = coc
		return self

	def __exit__(self, *exc):
		R.BOARD_SHADOW = self.saved["BOARD_SHADOW"]
		R._clean_or_crop = self.saved["_clean_or_crop"]


def _measure_tile(pr, reg, seams_here, pl, ready, variant):
	prof = pr.profile
	w, h = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	ppc = w * DPI / 25.4
	l0, c0, l1, c1 = reg
	gui = R.compose_board(pr, ppc, region=reg, placements=pl, ready=ready, layers=("art", "pieces"))
	mag = R.compose_board(pr, ppc, region=reg, placements=pl, ready=ready, layers=("pieces",), base_bgr=(255, 0, 255))
	ppm = ppc / w
	L = _lab(gui)[..., 0]
	hole = (np.abs(mag[..., 0].astype(int) - 255) + mag[..., 1].astype(int) + np.abs(mag[..., 2].astype(int) - 255)) < 90
	out = []
	for s in seams_here:
		(la, ca), _ = s["cells"]
		if s["dir"] == "E":
			x = (ca * w - (c0 - 1) * w) * ppm
			ya, yb = ((la - 1) * h + END_TRIM * h - (l0 - 1) * h) * ppm, (la * h - END_TRIM * h - (l0 - 1) * h) * ppm
			band = (slice(int(ya), int(yb)), slice(int(x - BAND_MM * ppm), int(x + BAND_MM * ppm) + 1))
			ia = (slice(int(ya), int(yb)), slice(int(x - 0.45 * w * ppm), int(x - 0.25 * w * ppm)))
			ib = (slice(int(ya), int(yb)), slice(int(x + 0.25 * w * ppm), int(x + 0.45 * w * ppm)))
		else:
			y = (la * h - (l0 - 1) * h) * ppm
			xa, xb = ((ca - 1) * w + END_TRIM * w - (c0 - 1) * w) * ppm, (ca * w - END_TRIM * w - (c0 - 1) * w) * ppm
			band = (slice(int(y - BAND_MM * ppm), int(y + BAND_MM * ppm) + 1), slice(int(xa), int(xb)))
			ia = (slice(int(y - 0.45 * h * ppm), int(y - 0.25 * h * ppm)), slice(int(xa), int(xb)))
			ib = (slice(int(y + 0.25 * h * ppm), int(y + 0.45 * h * ppm)), slice(int(xa), int(xb)))
		ref = float(min(np.median(L[ia]), np.median(L[ib])))
		Lb, Hb = L[band], hole[band]
		dark = Lb < ref - DARK_DROP
		# largura média da faixa preta (mm): píxeis pretos / comprimento da aresta medida
		length_px = Lb.shape[0] if s["dir"] == "E" else Lb.shape[1]
		out.append({"a": s["a"], "b": s["b"], "variante": variant, "ref_L": round(ref, 1),
					"preto": round(float(dark.mean()), 4), "buraco": round(float(Hb.mean()), 4),
					"escuro_desenhado": round(float((dark & ~Hb).mean()), 4),
					"largura_preta_mm": round(float(dark.sum()) / max(1, length_px) / ppm, 3)})
	return out


def corrected(pl: dict, e: dict = None) -> dict:
	"""Simulação da correção proposta: a translação passa a pôr o centro da FACE (não o da silhueta com a sombra) no
	centro da célula. Face − silhueta no scan = (−(e_E − e_W)/2, −(e_S − e_N)/2) (``e`` = excesso contorno − face por
	direção do scan, por omissão as medianas do céu); no tabuleiro ``d −= R(θ) · isso``. Rotação igual."""
	e = e or E_MED
	f = np.array([-(e["E"] - e["W"]) / 2.0, -(e["S"] - e["N"]) / 2.0])
	out = {}
	for pid, v in pl.items():
		w = dict(v)
		if not w.get("manual"):
			dd = R._R(float(w["theta_deg"])) @ f
			w["dx_mm"], w["dy_mm"] = float(w["dx_mm"]) - float(dd[0]), float(w["dy_mm"]) - float(dd[1])
		out[pid] = w
	return out


def cmd_render(a):
	pr = Project.open(a.copia)
	d = json.load(open(a.dados, encoding="utf-8"))
	pl = R.load_placements(pr)["placements"] or {}
	for pid in R.missing_placements(pr, pl):
		pl[pid] = R.register_piece(pr, pid, art=None, image=False)
	l0, l1 = _rows(a.filas)
	prof = pr.profile
	seams = [s for s in d["juntas"] if l0 <= s["cells"][0][0] <= l1]
	TR, TC = 4, 8
	res = []
	t0 = time.time()
	for var in a.variantes.split(","):
		cache = {}
		plv = corrected(pl) if var == "corrigida" else pl
		with _Variant(var):
			def ready(pid, _c=cache, _f=(var == "face")):
				if pid not in _c:
					_c[pid] = R.piece_ready(pr, pid, face=_f)
				return _c[pid]
			for r0 in range(l0, l1 + 1, TR):
				for q0 in range(1, prof.cols + 1, TC):
					here = [s for s in seams if r0 <= s["cells"][0][0] < r0 + TR and q0 <= s["cells"][0][1] < q0 + TC]
					if not here:
						continue
					reg = (max(1, r0 - 1), max(1, q0 - 1), min(prof.rows, r0 + TR), min(prof.cols, q0 + TC))
					res += _measure_tile(pr, reg, here, plv, ready, var)
				print(f"  {var}: filas {r0}-{r0 + TR - 1} ({time.time() - t0:.0f} s)", flush=True)
	json.dump({"filas": a.filas, "medidas": res}, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
	print(f"medidas {len(res)} em {time.time() - t0:.0f} s")


def cmd_rebuild(a):
	pr = Project.open(a.copia)
	pl = R.load_placements(pr)
	ents = pl["placements"] or {}
	rows = []
	t0 = time.time()
	for pid in R.placed_ids(pr):
		e = ents.get(pid)
		n = R.register_piece(pr, pid, art=None, image=False)
		if "error" in n:
			continue
		if e is None:
			rows.append({"pid": pid, "falta": True})
			continue
		dth = float(R.wrap_deg(float(n["theta_deg"]) - float(e["theta_deg"])))
		dd = float(np.hypot(float(n["dx_mm"]) - float(e["dx_mm"]), float(n["dy_mm"]) - float(e["dy_mm"])))
		dp = float(np.hypot(*(np.asarray(n["pivot_mm"], float) - np.asarray(e["pivot_mm"], float))))
		rows.append({"pid": pid, "dtheta": dth, "dd": dd, "dpivot": dp, "relaxed": bool(e.get("relaxed")),
					 "chave_igual": e.get("key") == R._entry_key(pr, pid)})
	diff = [r for r in rows if not r.get("falta") and (abs(r["dtheta"]) >= 0.01 or r["dd"] >= 0.01 or r["dpivot"] >= 0.01)]
	out = {"n": len(rows), "relaxed_ficheiro": pl.get("relaxed"), "log_len_ficheiro": pl.get("log_len"),
		   "em_falta": sum(1 for r in rows if r.get("falta")), "diferentes": len(diff),
		   "chave_diferente": sum(1 for r in rows if not r.get("falta") and not r["chave_igual"]),
		   "max_dtheta": max((abs(r["dtheta"]) for r in rows if not r.get("falta")), default=0),
		   "max_dd": max((r["dd"] for r in rows if not r.get("falta")), default=0), "exemplos": diff[:20],
		   "segundos": round(time.time() - t0, 1)}
	json.dump(out, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
	print(json.dumps({k: v for k, v in out.items() if k != "exemplos"}, indent=1))


def main(argv=None):
	ap = argparse.ArgumentParser()
	sp = ap.add_subparsers(dest="cmd", required=True)
	p = sp.add_parser("dados")
	p.add_argument("copia")
	p.add_argument("saida")
	p.add_argument("--filas", default="1-14")
	p = sp.add_parser("render")
	p.add_argument("copia")
	p.add_argument("dados")
	p.add_argument("saida")
	p.add_argument("--filas", default="1-47")
	p.add_argument("--variantes", default="gui")
	p = sp.add_parser("rebuild")
	p.add_argument("copia")
	p.add_argument("saida")
	a = ap.parse_args(argv)
	{"dados": cmd_dados, "render": cmd_render, "rebuild": cmd_rebuild}[a.cmd](a)


if __name__ == "__main__":
	sys.exit(main())
