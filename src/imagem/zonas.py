"""Per-cell zone map of a puzzle from its art (2026-12-11): the sky is what the art shows, not a band of rows.

Why: the rules that show a suggestion with one mounted neighbour (``uma_vizinha``, the level «a testar», ``fim_zona``)
only run where the image decides (a zone with a calibrated ``dE_p90``: in the Alpes the sky). With the zones as row
bands (sky = rows 1–14) the sunset sky between and above the peaks (rows 15–18) counted as «mountain» and its 17 light
loose pieces got no card at all, while the lit hill of rows 10–14 (columns 1–8) counted as sky
(privado/decisoes.md 2026-12-11).

* :func:`sky_mask` (pure): the sky pixels of the rectified art. A pixel is a sky *candidate* when it is light
  (L* >= ``L_MIN``) and smooth (local std of L* in a ``WIN`` × ``WIN`` window <= ``SD_MAX``); the sky is the candidates
  connected (4-connectivity) to the top edge of the art, then every pixel above the lowest sky pixel of its column
  (the dark clouds and the cloud edges inside the sky are sky too). Textured or dark ground (forest, rocks, meadow)
  stops it.
* :func:`cell_fraction`: share of sky pixels per cell.
* :func:`zone_map` (pure): the map in the format of :data:`src.projeto.profile.ZONE_MAP_FILE`: a cell with a sky share >=
  ``MIN_FRAC`` is the sky zone; any other cell keeps the zone of its row band, and a non-sky cell inside the sky's row
  band takes the first non-sky zone (only the sky / not-sky split comes from the image: the other zones have no
  ``dE_p90``, so their label changes no rule).
* ``python -m src.imagem.zonas --project projects/<id> [--figura out.jpg]``: writes ``projects/<id>/zonas.json``.
"""
import argparse
import datetime
import json
import os
import sys
from typing import Optional

import cv2
import numpy as np

__all__ = ["L_MIN", "SD_MAX", "WIN", "MIN_FRAC", "SKY_ZONE", "sky_mask", "cell_fraction", "zone_map", "build", "write", "main"]

L_MIN = 45.0       # L* of a sky candidate (the deep blue at the top left of the Alpes art is L* ≈ 45–55; 35 and 45 give the same map)
SD_MAX = 3.0       # local std of L* (forest and rocks: >> 3; sky and the inside of clouds: < 3)
WIN = 5            # window of the local std, art px (≈ 1/5 of a cell)
MIN_FRAC = 0.5     # a cell is sky when at least half of it is
SKY_ZONE = "ceu"


def sky_mask(rgb: np.ndarray, *, l_min: float = L_MIN, sd_max: float = SD_MAX, win: int = WIN) -> np.ndarray:
	"""Bool mask of the sky pixels of an RGB uint8 image (the art rectified to the grid), see the module docstring."""
	lab = cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)
	L = lab[..., 0]
	mu = cv2.blur(L, (win, win))
	sd = np.sqrt(np.maximum(cv2.blur(L * L, (win, win)) - mu * mu, 0.0))
	cand = ((L >= l_min) & (sd <= sd_max)).astype(np.uint8)
	_n, lbl = cv2.connectedComponents(cand, connectivity=4)
	top = np.unique(lbl[0][cand[0] > 0])
	comp = np.isin(lbl, top) & (cand > 0)
	sky = np.zeros(comp.shape, bool)
	has = comp.any(axis=0)
	low = comp.shape[0] - 1 - np.argmax(comp[::-1], axis=0)       # lowest sky pixel of each column
	for x in np.nonzero(has)[0]:
		sky[:low[x] + 1, x] = True
	return sky


def cell_fraction(mask: np.ndarray, rows: int, cols: int) -> np.ndarray:
	"""``(rows, cols)`` share of True pixels of ``mask`` in each cell (the mask spans the whole grid)."""
	H, W = mask.shape
	ch, cw = H / rows, W / cols
	out = np.zeros((rows, cols))
	for l in range(rows):
		for c in range(cols):
			out[l, c] = mask[int(round(l * ch)):int(round((l + 1) * ch)), int(round(c * cw)):int(round((c + 1) * cw))].mean()
	return out


def _codes(keys) -> dict:
	"""One character per zone key: its first letter in upper case, else a digit."""
	out, used = {}, set()
	for i, k in enumerate(keys):
		ch = str(k)[:1].upper()
		if not ch.isalpha() or ch in used:
			ch = str(i % 10)
		used.add(ch)
		out[k] = ch
	return out


def zone_map(profile, frac: np.ndarray, *, sky_zone: str = SKY_ZONE, min_frac: float = MIN_FRAC) -> dict:
	"""``{'codigos': {code: zone}, 'linhas': [...]}`` for ``profile`` from the per-cell sky share ``frac``. Needs the
	profile's ``image_zones`` with ``rows`` and a ``sky_zone`` among them. Raises ``ValueError``."""
	zones = profile.zones()
	if sky_zone not in zones:
		raise ValueError(f"zone {sky_zone!r} not in image_zones {sorted(zones)}")
	bands = sorted(((int(v["rows"][0]), int(v["rows"][1]), k) for k, v in zones.items() if v.get("rows") is not None))
	if not bands:
		raise ValueError("image_zones without rows: nothing to fall back to for the cells that are not sky")
	ground = [k for _a, _b, k in bands if k != sky_zone]
	if not ground:
		raise ValueError("image_zones has only the sky zone")
	code = _codes([k for _a, _b, k in bands])
	nothing = next(ch for ch in "._-#" if ch not in code.values())

	def band_of(l):
		for a, b, k in bands:
			if a <= l <= b:
				return k
		return None

	lines = []
	for l in range(1, profile.rows + 1):
		row = band_of(l)
		other = row if row != sky_zone else ground[0]
		t = []
		for c in range(1, profile.cols + 1):
			z = sky_zone if frac[l - 1, c - 1] >= min_frac else other
			t.append(nothing if z is None else code[z])
		lines.append("".join(t))
	codigos = {ch: k for k, ch in code.items()}
	if any(nothing in t for t in lines):
		codigos[nothing] = None
	return {"codigos": codigos, "linhas": lines}


def build(profile, repo_root: str) -> tuple:
	"""``(doc, sky, frac)``: the map document for :data:`src.projeto.profile.ZONE_MAP_FILE` (with the method, parameters and
	counts), the sky mask of the rectified art and the per-cell sky share."""
	from src.imagem.locate import load_art_rectified
	rgb = load_art_rectified(profile, repo_root)
	sky = sky_mask(rgb)
	frac = cell_fraction(sky, profile.rows, profile.cols)
	doc = zone_map(profile, frac)
	n = {}
	for t in doc["linhas"]:
		for ch in t:
			z = doc["codigos"][ch]
			n[z] = n.get(z, 0) + 1
	doc = {"versao": 1,
		   "metodo": "céu = píxeis claros e lisos da arte ligados ao topo (src/imagem/zonas.py); restantes zonas pelas filas",
		   "parametros": {"L_min": L_MIN, "sd_max": SD_MAX, "janela_px": WIN, "fracao_min": MIN_FRAC, "zona_ceu": SKY_ZONE},
		   "arte": (profile.art or {}).get("file"), "data": datetime.date.today().isoformat(),
		   "contagem": n, **doc}
	return doc, sky, frac


def write(doc: dict, path: str) -> None:
	"""Write the map (UTF-8; one line per row of the grid so a diff shows the cells that changed)."""
	head = {k: v for k, v in doc.items() if k != "linhas"}
	body = json.dumps(head, ensure_ascii=False)[:-1]
	lines = ",\n".join("    " + json.dumps(t) for t in doc["linhas"])
	with open(path, "w", encoding="utf-8", newline="\n") as f:
		f.write(body + ',\n  "linhas": [\n' + lines + "\n  ]\n}\n")


def figure(profile, repo_root: str, sky: np.ndarray, doc: dict, path: str) -> None:
	"""The art with the sky pixels tinted and the sky cells outlined (visual check)."""
	from src.imagem.locate import load_art_rectified
	rgb = load_art_rectified(profile, repo_root)
	im = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
	im[sky] = (0.6 * im[sky] + 0.4 * np.array([255, 0, 255])).astype(np.uint8)
	H, W = sky.shape
	ch, cw = H / profile.rows, W / profile.cols
	for l, t in enumerate(doc["linhas"]):
		for c, code in enumerate(t):
			if doc["codigos"].get(code) == SKY_ZONE:
				cv2.rectangle(im, (int(c * cw), int(l * ch)), (int((c + 1) * cw) - 1, int((l + 1) * ch) - 1), (0, 255, 0), 1)
	cv2.imencode(os.path.splitext(path)[1] or ".jpg", im)[1].tofile(path)


def main(argv: Optional[list] = None) -> int:
	ap = argparse.ArgumentParser(prog="python -m src.imagem.zonas", description="Mapa de zonas por casa a partir da arte (céu = o que a arte mostra).")
	ap.add_argument("--project", required=True)
	ap.add_argument("--figura", help="grava a arte com o céu marcado (verificação visual)")
	ap.add_argument("--so-mostrar", action="store_true", help="não grava o zonas.json")
	a = ap.parse_args(argv)
	from src.projeto.profile import PuzzleProfile, ZONE_MAP_FILE
	repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
	prof = PuzzleProfile.load(os.path.join(a.project, "puzzle.json"))
	prof.set_cell_zones(None)
	doc, sky, _frac = build(prof, repo)
	prof.set_cell_zones(doc)                                       # validated against the profile
	print("zonas:", doc["contagem"])
	if a.figura:
		figure(prof, repo, sky, doc, a.figura)
		print("figura:", a.figura)
	if not a.so_mostrar:
		out = os.path.join(a.project, ZONE_MAP_FILE)
		write(doc, out)
		print("escrito:", out)
	return 0


if __name__ == "__main__":
	sys.exit(main())
