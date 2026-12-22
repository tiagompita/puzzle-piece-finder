"""Stroke-based contour editor: strokes -> 5-zone trimap -> marker solver -> polygon (pure, no I/O).

The user does not drag vertices; they paint over the editor crop (``src.desenho.overrides.crop_window``,
the piece bbox + 3 mm, origin ``origem`` in scan px). A **stroke** is a dict, in CROP px::

	{"ferramenta": "laco" | "pincel" | "borracha",
	 "marca": "peca" | "fundo" | "incerto" | None,      # None (or absent) only for "borracha"
	 "raio_px": float,                                   # brush / eraser radius; ignored by "laco"
	 "pontos": [[x, y], ...]}

``laco`` fills the closed polygon of its points with the mark; ``pincel`` paints the polyline with
thickness ``2 raio_px`` (round caps; a single point is a disc); ``borracha`` paints "unmarked" with
the brush geometry. Strokes apply in order, each over the previous ones; undo / redo is the client
sending a prefix of its list.

**Trimap** (:func:`trimap`, uint8): from the current contour of the piece (``auto_mask``), the
interior eroded by :data:`BANDA_MM` is "probable piece", the exterior beyond the contour dilated by
:data:`BANDA_MM` is "probable background", the band between them is "uncertain". The strokes then
overwrite: ``peca`` -> certain piece, ``fundo`` -> certain background, ``incerto`` -> uncertain.
Codes: :data:`FUNDO_CERTO` 0, :data:`FUNDO_PROV` 1, :data:`INCERTO` 2, :data:`PECA_PROV` 3,
:data:`PECA_CERTA` 4.

**Solvers** (:data:`SOLVERS`, same signature ``(rgb_crop, tri, mm_per_px, bg_lab=None, **params) ->
bool mask``) decide the *free* zone: the uncertain pixels plus the probable ones within
``alcance_mm`` of them (:func:`dominio`); certain pixels and probable ones farther away are fixed.
``grabcut`` (``cv2.grabCut`` with the trimap as mask), ``watershed`` (``cv2.watershed`` from the fixed
markers, over the smoothed colour image or the black-hat(L*) + Lab-gradient relief of the contact
watershed, or the exact priority flood of that relief) and ``limiar`` (the segmenter's
``sqrt(0.5 dL^2 + da^2 + db^2) > 28`` against the scan background; the baseline).
:func:`limpar` closes / opens by :data:`LIMPEZA_MM`, re-imposes the certain marks, keeps the largest
component and fills holes; :func:`mascara_poligono` returns the outer pixel chain.
:func:`resolver` chains it all. Measured against two hand-cut masks in
``docs/diagnostico/editor/TRACOS.md`` (choice of :data:`SOLVER_OMISSAO` and of the constants).

**Convention of the index** (``normalizar_indice``, docs/diagnostico/editor/CONVENCAO.md): the silhouettes
of the index (``segment_scan``) include the cast shadow / penumbra (median 0.2-0.3 mm, 1.0-1.5 mm on the
shadow sides); the solvers find the true edge. The twin thresholds and the hole erosion are calibrated on
the index convention, so what the editor SAVES must follow it. :func:`delta_peca` runs the solver without
strokes (``S0``) and measures the piece's own halo ``H = (auto & ~S0) | nucleo_sombra`` (local, per pixel;
the black core of the shadow, dark and neutral, which the chroma-only solver keeps unless a ``fundo``
stroke teaches it otherwise: TRACOS.md §2.4) and its scalar
summary δ (minus the median signed offset of ``S0`` to the automatic boundary, dead-zone
:data:`DELTA_ZONA_MORTA_PX`, clamp [0, :data:`DELTA_MAX_MM`]). :func:`influencia` is the region ``I`` the
strokes may change (their footprint grown by band + reach + δ; a lasso whole). :func:`normalizar` builds
the saved mask: the automatic outside ``I`` (a save without strokes is the identity), ``raw | H`` inside
``I`` (a ``fundo`` stroke on the shadow line is a no-op by convention; a deeper cut survives), and regions
gained beyond the automatic (a recovered bite) grown by δ so they carry the same halo as the rest. With an
effective stroke :func:`resolver` then adds the painted edge (:func:`indice_com_aresta`; 4.1 (c) = A, Tiago
2026-11-26: the edge is exact, D5, so the index holds it whole; the derivation alone left 1-3 px of it outside,
D2).

The RLE (:func:`rle_encode` / :func:`rle_decode`) is row-major, runs alternating background /
piece and starting with background (a first run of 0 when the first pixel is piece).
"""

import time
from typing import Optional

import cv2
import numpy as np

__all__ = [
	"FUNDO_CERTO", "FUNDO_PROV", "INCERTO", "PECA_PROV", "PECA_CERTA", "MARCAS", "FERRAMENTAS",
	"BANDA_MM", "LIMPEZA_MM", "SOLVER_OMISSAO", "SOLVER_PARAMS", "SOLVERS", "MAX_TRACOS", "MAX_PONTOS",
	"MAX_RAIO_PX",
	"parametros", "validar_tracos", "traduzir_tracos", "rasterizar_tracos", "trimap", "dominio",
	"solve_grabcut", "solve_watershed", "solve_limiar", "limpar", "mascara_poligono", "resolver",
	"DELTA_MAX_MM", "DELTA_ZONA_MORTA_PX", "SOMBRA_L_MAX", "SOMBRA_CHROMA_MAX", "SOMBRA_BANDA_MM", "SOMBRA_TRACO_FRAC",
	"SOMBRA_TRACO_MIN_MM2", "S0_INCERTO", "GANHO_MIN_MM2", "GEMEA_RUIDO_MM",
	"desvio_assinado", "nucleo_sombra", "delta_peca", "tracos_de_sombra", "influencia", "normalizar",
	"raio_influencia", "indice_de_aresta",
	"INDICE_HALO_MAX_MM", "INDICE_FORA_MIN_MM2", "PAPEL_LIMIAR", "indice_fora_mm2", "limitar_indice", "indice_com_aresta",
	"rle_encode", "rle_decode",
]

FUNDO_CERTO, FUNDO_PROV, INCERTO, PECA_PROV, PECA_CERTA = 0, 1, 2, 3, 4
MARCAS = {"peca": PECA_CERTA, "fundo": FUNDO_CERTO, "incerto": INCERTO}
FERRAMENTAS = ("laco", "pincel", "borracha", "linha")   # «linha» (2026-12-11): o pincel da linha em vetor
														  # (src.desenho.vetor.empurrar); o resolver de píxeis ignora-o
BANDA_MM = 1.0          # half-width of the uncertain band around the current contour (TRACOS.md §3)
LIMPEZA_MM = 0.3        # closing / opening of the solved mask (kernel side, odd px)
MAX_TRACOS = 2000       # payload guards
MAX_PONTOS = 200000
MAX_RAIO_PX = 500.0
DELTA_MAX_MM = 0.8          # convention offset applied to gained regions: clamp (more is a solver failure, not a halo)
DELTA_ZONA_MORTA_PX = 1.0   # |δ| of one pixel or less is quantisation (the flat synthetic scan gives exactly 1 px): no offset
S0_INCERTO = "bgd"          # the halo estimate seeds the uncertain band as background: conservative towards the index
SOMBRA_L_MAX = 60.0         # black core of the cast shadow (OpenCV 8-bit L*; measured 8-10 on the 17 records, paper ~200)
SOMBRA_CHROMA_MAX = 40.0    # ... with low chroma (core ~7, its blurred rim up to ~35; the green penumbra ~45 is already outside S0)
SOMBRA_BANDA_MM = 2.0       # ... within this depth of the automatic boundary (the shadow sides measure 1.0-1.5 mm, the core up to 1.9)
SOMBRA_TRACO_FRAC = 0.6     # a ``fundo`` stroke with this share of its in-piece footprint on the halo is a shadow stroke: ignored
SOMBRA_TRACO_MIN_MM2 = 1.5  # ... as is one that barely enters the piece (a graze of the brush along the edge)
GEMEA_RUIDO_MM = 0.25       # indice_de_aresta from the twin's edge: thinner differences are registration noise (p95 0.24 mm, CONVENCAO §5)
GANHO_MIN_MM2 = 2.0         # a component gained beyond the automatic smaller than this is edge noise: dropped, not grown by δ
							# (set after P0045, 2026-11-09: a 0.75 mm² solver sliver grown by δ 0.59 became 4.2 mm² of paper;
							# real bites are 30+ mm², COMIDO.md; the synthetic meadow corner ~20 mm²)
INDICE_HALO_MAX_MM = SOMBRA_BANDA_MM   # the index never lies farther than this from the painted edge (the halo band):
							# on the 34 other edited pieces of 2026-11-25 the index stays within 1.94 mm of its edge; P0395 (R0036)
							# went 13.9 mm out (the scanner strip at the sheet edge and the paper bridge to it)
INDICE_FORA_MIN_MM2 = 1.0   # index area beyond that band (mm²) above which the index is limited (:func:`limitar_indice`)
PAPEL_LIMIAR = 28.0         # paper vs not-paper, the segmenter's ``sqrt(0.5 dL^2 + da^2 + db^2)`` (as ``solve_limiar``)
_NAO_MARCADO = -1

# Default parameters of each solver (the caller's ``params`` override them; unknown keys are an error).
# Chosen on the R0011/R0012 hand-cut masks (TRACOS.md §2): chroma only (Lab, L* weight 0) because the
# cast shadow has the paper's hue and the lit rim the piece's; 2 GrabCut iterations = 3 or 5 in quality.
SOLVER_PARAMS = {
	"grabcut": {"iters": 2, "alcance_mm": 1.0, "incerto": "perto", "janela": "livre", "espaco": "lab", "peso_l": 0.0,
				"limiar": 0.0},
	"watershed": {"alcance_mm": 1.0, "paisagem": "cor", "suave_px": 1.0, "espaco": "lab", "peso_l": 0.0},
	"limiar": {"alcance_mm": 0.0, "limiar": 28.0, "abertura_mm": 0.42, "peso_l": 0.5},
}
SOLVER_OMISSAO = "grabcut"


# ---------------------------------------------------------------- strokes
def validar_tracos(tracos, w: Optional[int] = None, h: Optional[int] = None) -> tuple:
	"""``(normalised strokes, None)`` or ``(None, reason in Portuguese)``.

	Normalised: ``ferramenta``, ``marca`` (None for the eraser), ``raio_px`` (float; 0 for a lasso)
	and ``pontos`` as a float ``(n, 2)`` list. Rules: a list of at most :data:`MAX_TRACOS` dicts and
	:data:`MAX_PONTOS` points in all; known tool; ``laco`` / ``pincel`` with a known mark, ``borracha``
	without one; finite points (a lasso >= 3, a brush >= 1); brush / eraser radius in
	``(0, MAX_RAIO_PX]``; with ``w`` / ``h`` the points must lie within one crop size of the crop
	(strokes may overflow its edge, raster clipping handles that)."""
	if tracos is None:
		return [], None
	if not isinstance(tracos, list):
		return None, "tracos deve ser uma lista"
	if len(tracos) > MAX_TRACOS:
		return None, f"demasiados traços ({len(tracos)} > {MAX_TRACOS})"
	out, total = [], 0
	for i, t in enumerate(tracos):
		if not isinstance(t, dict):
			return None, f"traço {i}: deve ser um objeto"
		f = t.get("ferramenta")
		if f not in FERRAMENTAS:
			return None, f"traço {i}: ferramenta desconhecida {f!r} (laco, pincel, borracha, linha)"
		m = t.get("marca")
		if f == "borracha":
			if m not in (None, ""):
				return None, f"traço {i}: a borracha não leva marca"
			m = None
		elif f == "linha" and m not in ("peca", "fundo"):
			return None, f"traço {i}: o pincel da linha leva marca peca (para fora) ou fundo (para dentro)"
		elif m not in MARCAS:
			return None, f"traço {i}: marca desconhecida {m!r} (peca, fundo, incerto)"
		try:
			p = np.asarray(t.get("pontos"), float).reshape(-1, 2)
		except (TypeError, ValueError):
			return None, f"traço {i}: pontos inválidos (lista de [x, y])"
		if not np.all(np.isfinite(p)):
			return None, f"traço {i}: pontos não finitos"
		if len(p) < (3 if f == "laco" else 1):
			return None, f"traço {i}: {len(p)} pontos (o laço precisa de 3, o pincel de 1)"
		total += len(p)
		if total > MAX_PONTOS:
			return None, f"demasiados pontos nos traços (> {MAX_PONTOS})"
		if w is not None and h is not None and len(p):
			if p[:, 0].min() < -w or p[:, 1].min() < -h or p[:, 0].max() > 2 * w or p[:, 1].max() > 2 * h:
				return None, f"traço {i}: pontos muito fora do recorte ({w} x {h})"
		r = 0.0
		if f != "laco":
			try:
				r = float(t.get("raio_px"))
			except (TypeError, ValueError):
				return None, f"traço {i}: raio_px em falta"
			if not np.isfinite(r) or r <= 0 or r > MAX_RAIO_PX:
				return None, f"traço {i}: raio_px fora de (0, {MAX_RAIO_PX:.0f}]"
		out.append({"ferramenta": f, "marca": m, "raio_px": r, "pontos": p.tolist()})
	return out, None


def traduzir_tracos(tracos, dx: float, dy: float) -> list:
	"""Strokes moved by ``(dx, dy)`` (another crop origin: ``old origem - new origem``)."""
	out = []
	for t in tracos or []:
		p = np.asarray(t["pontos"], float).reshape(-1, 2) + np.array([dx, dy], float)
		out.append(dict(t, pontos=np.round(p, 2).tolist()))
	return out


def _footprint(t: dict, shape: tuple) -> np.ndarray:
	"""uint8 0/1 raster of one normalised stroke (sub-pixel vertices, ``shift=4``)."""
	m = np.zeros(shape[:2], np.uint8)
	p = np.round(np.asarray(t["pontos"], float).reshape(-1, 2) * 16).astype(np.int32)
	if t["ferramenta"] == "laco":
		cv2.fillPoly(m, [p.reshape(-1, 1, 2)], 1, lineType=cv2.LINE_8, shift=4)
		return m
	r = float(t["raio_px"])
	if len(p) > 1:
		cv2.polylines(m, [p.reshape(-1, 1, 2)], False, 1, thickness=max(1, int(round(2 * r))),
					  lineType=cv2.LINE_8, shift=4)
	for x, y in p:
		cv2.circle(m, (int(x), int(y)), int(round(r * 16)), 1, thickness=-1, lineType=cv2.LINE_8, shift=4)
	return m


def rasterizar_tracos(tracos, shape: tuple) -> np.ndarray:
	"""int8 map of ``shape``: -1 unmarked, else the trimap code of the last stroke covering the pixel
	(``laco`` / ``pincel`` with their mark, ``borracha`` back to -1). ``tracos`` must be normalised
	(:func:`validar_tracos`)."""
	lbl = np.full(shape[:2], _NAO_MARCADO, np.int8)
	for t in tracos or []:
		fp = _footprint(t, shape) > 0
		lbl[fp] = _NAO_MARCADO if t["ferramenta"] == "borracha" else MARCAS[t["marca"]]
	return lbl


def _ellipse(r: int) -> np.ndarray:
	return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def trimap(auto_mask: np.ndarray, tracos, mm_per_px: float, banda_mm: float = BANDA_MM) -> np.ndarray:
	"""uint8 5-zone map (see the module docstring) of the crop: ``auto_mask`` (bool, the current
	contour filled) eroded / dilated by ``banda_mm`` gives probable piece / probable background and the
	uncertain band; the normalised ``tracos`` overwrite it."""
	am = np.asarray(auto_mask, bool).astype(np.uint8)
	r = max(1, int(round(banda_mm / mm_per_px)))
	k = _ellipse(r)
	inner = cv2.erode(am, k, borderType=cv2.BORDER_CONSTANT, borderValue=0) > 0
	outer = cv2.dilate(am, k) > 0
	t = np.full(am.shape, FUNDO_PROV, np.uint8)
	t[outer] = INCERTO
	t[inner] = PECA_PROV
	lbl = rasterizar_tracos(tracos, am.shape)
	sel = lbl >= 0
	t[sel] = lbl[sel].astype(np.uint8)
	return t


def dominio(tri: np.ndarray, alcance_px: float) -> tuple:
	"""``(fixed_piece, fixed_background, free)`` bool masks: free = uncertain pixels plus the probable
	ones within ``alcance_px`` of them; the rest of each probable zone is fixed with the certain one."""
	inc = tri == INCERTO
	prov = (tri == PECA_PROV) | (tri == FUNDO_PROV)
	livre = inc.copy()
	if alcance_px > 0 and inc.any():
		d = cv2.distanceTransform((~inc).astype(np.uint8), cv2.DIST_L2, 5)
		livre |= prov & (d <= alcance_px)
	fg = (tri == PECA_CERTA) | ((tri == PECA_PROV) & ~livre)
	bg = (tri == FUNDO_CERTO) | ((tri == FUNDO_PROV) & ~livre)
	return fg, bg, livre


def _window(livre: np.ndarray, pad: int) -> tuple:
	"""Slices of the bbox of ``livre`` grown by ``pad`` (the whole frame if ``livre`` is empty)."""
	ys, xs = np.nonzero(livre)
	h, w = livre.shape
	if len(ys) == 0:
		return slice(0, h), slice(0, w)
	return (slice(max(0, ys.min() - pad), min(h, ys.max() + pad + 1)),
			slice(max(0, xs.min() - pad), min(w, xs.max() + pad + 1)))


def parametros(nome: str, params: Optional[dict] = None) -> dict:
	"""The defaults of solver ``nome`` (:data:`SOLVER_PARAMS`) updated with ``params``; ValueError on an unknown key."""
	base = dict(SOLVER_PARAMS[nome])
	for k, v in (params or {}).items():
		if k not in base:
			raise ValueError(f"parâmetro desconhecido do solver {nome}: {k}")
		base[k] = v
	return base


# ---------------------------------------------------------------- solvers
def solve_grabcut(rgb_crop, tri, mm_per_px, bg_lab=None, iters=2, alcance_mm=1.0, incerto="perto",
				  janela="livre", espaco="lab", peso_l=0.0, limiar=0.0) -> np.ndarray:
	"""``cv2.grabCut`` (``GC_INIT_WITH_MASK``, ``iters`` iterations) on the free zone of the trimap.

	Fixed piece / background -> ``GC_FGD`` / ``GC_BGD``; free probable piece / background ->
	``GC_PR_FGD`` / ``GC_PR_BGD``; the uncertain pixels -> ``GC_PR_FGD`` when nearer to the piece
	zones than to the background ones (``incerto="perto"``: the midline of the band, i.e. the current
	contour for the automatic trimap), or all ``GC_PR_FGD`` (``"fgd"``) / ``GC_PR_BGD`` (``"bgd"``).
	``janela="livre"`` runs on the bbox of the free zone + 2 ``alcance`` (colour models local to the
	edge, faster), ``"recorte"`` on the whole crop. ``espaco`` / ``peso_l``: the image the colour
	models see (:func:`_feature_image`; ``"lab"`` with a low ``peso_l`` lets the chroma decide: the cast
	shadow has the paper's hue, the lit rim the piece's). ``limiar`` > 0: free pixels that the
	segmenter's threshold calls background become ``GC_BGD`` (``bg_lab`` used only then; measured
	worse, TRACOS.md)."""
	alc = alcance_mm / mm_per_px
	fg, bg, livre = dominio(tri, alc)
	out = fg.copy()
	if not livre.any():
		return out
	mask = np.where(fg, cv2.GC_FGD, cv2.GC_BGD).astype(np.uint8)
	mask[livre & (tri == PECA_PROV)] = cv2.GC_PR_FGD
	mask[livre & (tri == FUNDO_PROV)] = cv2.GC_PR_BGD
	inc = livre & (tri == INCERTO)
	if incerto == "perto":
		pz = ((tri == PECA_PROV) | (tri == PECA_CERTA)).astype(np.uint8)
		bz = ((tri == FUNDO_PROV) | (tri == FUNDO_CERTO)).astype(np.uint8)
		dp = cv2.distanceTransform(1 - pz, cv2.DIST_L2, 5) if pz.any() else np.full(tri.shape, np.inf, np.float32)
		db = cv2.distanceTransform(1 - bz, cv2.DIST_L2, 5) if bz.any() else np.full(tri.shape, np.inf, np.float32)
		near_p = dp < db
		mask[inc & near_p] = cv2.GC_PR_FGD
		mask[inc & ~near_p] = cv2.GC_PR_BGD
	elif incerto == "fgd":
		mask[inc] = cv2.GC_PR_FGD
	elif incerto == "bgd":
		mask[inc] = cv2.GC_PR_BGD
	else:
		raise ValueError(f"incerto deve ser perto, fgd ou bgd (não {incerto!r})")
	if limiar and limiar > 0:                    # background by the segmenter's threshold: hard background
		mask[livre & ~_threshold_fg(rgb_crop, tri, mm_per_px, bg_lab, limiar)] = cv2.GC_BGD
	if janela == "livre":
		sy, sx = _window(livre, int(round(2 * alc)) + 8)
	elif janela == "recorte":
		sy, sx = slice(0, tri.shape[0]), slice(0, tri.shape[1])
	else:
		raise ValueError(f"janela deve ser livre ou recorte (não {janela!r})")
	m = np.ascontiguousarray(mask[sy, sx])
	is_f = np.isin(m, (cv2.GC_FGD, cv2.GC_PR_FGD))
	if not is_f.any() or is_f.all():           # grabCut needs both classes
		out[sy, sx] |= is_f
		return out
	img = _feature_image(rgb_crop[sy, sx], espaco, peso_l)
	bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
	cv2.setRNGSeed(0)                          # grabCut seeds its GMMs with k-means on the thread RNG: same input, same output
	cv2.grabCut(img, m, None, bgd, fgd, int(iters), cv2.GC_INIT_WITH_MASK)
	res = np.zeros(tri.shape, bool)
	res[sy, sx] = (m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)
	return fg | (res & livre)


def _relief(rgb_crop: np.ndarray, mm_per_px: float, region: np.ndarray) -> np.ndarray:
	"""black-hat(L*) / p99 + Lab gradient / p99 (p99 over ``region``): the contact watershed's landscape
	(:func:`src.leitura.segmentation._blackhat_gradient`)."""
	from src.leitura.segmentation import _blackhat_gradient
	lab = cv2.cvtColor(np.ascontiguousarray(rgb_crop), cv2.COLOR_RGB2LAB).astype(np.float32)
	bh, grad = _blackhat_gradient(lab, mm_per_px)
	sel = region if region.any() else np.ones(region.shape, bool)
	return (bh / max(float(np.percentile(bh[sel], 99)), 1.0)
			+ grad / max(float(np.percentile(grad[sel], 99)), 1.0))


def _feature_image(rgb: np.ndarray, espaco: str = "rgb", peso_l: float = 1.0) -> np.ndarray:
	"""uint8 3-channel image for the OpenCV solvers: ``"rgb"`` = BGR; ``"lab"`` = (``peso_l`` L*, a*, b*)
	in OpenCV 8-bit Lab (``peso_l`` 0 = chroma only)."""
	if espaco == "rgb":
		return np.ascontiguousarray(rgb[..., ::-1])
	if espaco != "lab":
		raise ValueError(f"espaco deve ser rgb ou lab (não {espaco!r})")
	lab = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2LAB)
	out = lab.copy()
	out[..., 0] = np.clip(lab[..., 0].astype(np.float32) * float(peso_l), 0, 255).astype(np.uint8)
	return np.ascontiguousarray(out)


def solve_watershed(rgb_crop, tri, mm_per_px, bg_lab=None, alcance_mm=1.0, paisagem="cor", suave_px=1.0,
					espaco="lab", peso_l=0.0) -> np.ndarray:
	"""Marker watershed of the free zone from the fixed piece / background markers.

	``paisagem``: ``"cor"`` = ``cv2.watershed`` on the colour image (:func:`_feature_image` of ``espaco``
	/ ``peso_l``) blurred by ``suave_px`` (it floods by the colour difference between neighbours, so
	the line lands on colour edges); ``"relevo"`` =
	``cv2.watershed`` on the black-hat(L*) + Lab-gradient relief (as an 8-bit grey image);
	``"inundacao"`` = the exact priority flood of that relief
	(:func:`src.leitura.segmentation._priority_flood`, private, pure Python: slow on wide bands).
	Watershed lines (-1) go to the background. ``bg_lab`` is unused."""
	fg, bg, livre = dominio(tri, alcance_mm / mm_per_px)
	if not livre.any() or not fg.any():
		return fg
	if not bg.any():
		return fg | livre
	sy, sx = _window(livre, 4)
	f, b, lv = fg[sy, sx], bg[sy, sx], livre[sy, sx]
	mk = np.zeros(f.shape, np.int32)
	mk[b] = 1
	mk[f] = 2
	mk[lv] = 0
	crop = np.ascontiguousarray(rgb_crop[sy, sx])
	if paisagem == "cor":
		img = _feature_image(crop, espaco, peso_l)
		if suave_px and suave_px > 0:
			img = cv2.GaussianBlur(img, (0, 0), float(suave_px))
		cv2.watershed(np.ascontiguousarray(img), mk)
		res = mk == 2
	elif paisagem in ("relevo", "inundacao"):
		hgt = _relief(crop, mm_per_px, lv)
		if paisagem == "relevo":
			g = np.clip(hgt * 127.0, 0, 255).astype(np.uint8)
			cv2.watershed(np.ascontiguousarray(np.dstack([g, g, g])), mk)
			res = mk == 2
		else:
			from src.leitura.segmentation import _priority_flood
			fl = _priority_flood(hgt, mk, lv)
			res = (fl == 2) | f
	else:
		raise ValueError(f"paisagem deve ser cor, relevo ou inundacao (não {paisagem!r})")
	out = fg.copy()
	out[sy, sx] |= res & lv
	return out


def _threshold_fg(rgb_crop, tri, mm_per_px, bg_lab, limiar, abertura_mm=0.42, peso_l=0.5) -> np.ndarray:
	"""Opened threshold ``sqrt(peso_l dL^2 + da^2 + db^2) > limiar`` (OpenCV 8-bit Lab; with ``peso_l``
	0.5 it is the segmenter's :func:`src.leitura.segmentation._scan_open_mask`) on the crop against ``bg_lab`` or,
	without it, the median of the crop's background zones (all True if none)."""
	from src.leitura.segmentation import _odd_kernel
	lab = cv2.cvtColor(np.ascontiguousarray(rgb_crop), cv2.COLOR_RGB2LAB).astype(np.float32)
	if bg_lab is None:
		bz = tri <= FUNDO_PROV
		if not bz.any():
			return np.ones(tri.shape, bool)
		bg_lab = np.median(lab[bz], axis=0)
	d = lab - np.asarray(bg_lab, np.float32)
	dist = np.sqrt(float(peso_l) * d[..., 0] ** 2 + d[..., 1] ** 2 + d[..., 2] ** 2)
	k = _odd_kernel(abertura_mm, mm_per_px)
	m = (dist > float(limiar)).astype(np.uint8)
	return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)) > 0


def solve_limiar(rgb_crop, tri, mm_per_px, bg_lab=None, alcance_mm=0.0, limiar=28.0, abertura_mm=0.42,
				 peso_l=0.5) -> np.ndarray:
	"""Baseline: in the free zone, the segmenter's threshold (``sqrt(0.5 dL^2 + da^2 + db^2) > limiar`` in
	OpenCV 8-bit Lab, opened by ``abertura_mm``, as :func:`src.leitura.segmentation._scan_open_mask`; ``peso_l``
	changes the 0.5) against ``bg_lab`` (the scan rim background, :func:`src.leitura.segmentation._rim_background`) or, without
	it, the median of the crop's background zones."""
	fg, bg, livre = dominio(tri, alcance_mm / mm_per_px)
	return fg | (livre & _threshold_fg(rgb_crop, tri, mm_per_px, bg_lab, limiar, abertura_mm, peso_l))


SOLVERS = {"grabcut": solve_grabcut, "watershed": solve_watershed, "limiar": solve_limiar}


# ---------------------------------------------------------------- post-processing
def _largest(mask: np.ndarray) -> np.ndarray:
	n, cc, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
	if n < 2:
		return np.zeros(mask.shape, bool)
	return cc == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))


def _fill_holes(mask: np.ndarray) -> np.ndarray:
	cnts, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	m = np.zeros(mask.shape, np.uint8)
	cv2.drawContours(m, cnts, -1, 1, thickness=cv2.FILLED)
	return m > 0


def limpar(mask: np.ndarray, mm_per_px: float, tri: Optional[np.ndarray] = None,
		   limpeza_mm: float = LIMPEZA_MM) -> np.ndarray:
	"""Closing then opening with a disc of side ``limpeza_mm`` (odd px; 0 = none), the certain marks
	of ``tri`` re-imposed (piece added, background removed), largest 8-connected component, holes
	filled."""
	from src.leitura.segmentation import _odd_kernel
	m = np.asarray(mask, bool).astype(np.uint8)
	if limpeza_mm and limpeza_mm > 0:
		k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_odd_kernel(limpeza_mm, mm_per_px),) * 2)
		m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
		m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
	m = m > 0
	if tri is not None:
		m |= tri == PECA_CERTA
		m &= tri != FUNDO_CERTO
	return _fill_holes(_largest(m))


def mascara_poligono(mask: np.ndarray) -> Optional[np.ndarray]:
	"""Outer pixel chain (``findContours`` ``CHAIN_APPROX_NONE``, largest) of the mask as ``(n, 2)``
	float (x, y), or None when empty. Filling it (``cv2.fillPoly``) gives back the cleaned mask."""
	cnts, _ = cv2.findContours(np.asarray(mask, bool).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
	if not cnts:
		return None
	return max(cnts, key=cv2.contourArea).reshape(-1, 2).astype(float)


def resolver(rgb_crop: np.ndarray, auto_mask: np.ndarray, tracos, mm_per_px: float,
			 solver: str = SOLVER_OMISSAO, params: Optional[dict] = None, bg_lab=None,
			 banda_mm: float = BANDA_MM, limpeza_mm: float = LIMPEZA_MM, normalizar_indice: bool = False,
			 delta: Optional[dict] = None) -> dict:
	"""Strokes -> trimap -> ``solver`` -> :func:`limpar` -> polygon, on the crop.

	``tracos`` must be normalised (:func:`validar_tracos`). Returns ``{mask (bool, = the polygon
	filled), contour ((n, 2) float, crop px), trimap, area_mm2, ms, solver, params}`` or
	``{'error': str}`` (unknown solver, nothing left of the piece).

	``normalizar_indice=True`` (the server's editor; A2 of ronda 10, CONVENCAO.md §6): two silhouettes.
	The **edge** (``aresta``, the official outline the user paints: what the editor shows in orange and the
	display crop uses) is the raw path with ALL the strokes (a ``fundo`` on the shadow or the penumbra takes
	them out); ``mask_aresta`` is its filled polygon. The **index** (``mask`` / ``contour``: what
	``contour_px`` stores and shape / twin / fit read) is derived from it in the convention of the index
	(:func:`normalizar`; ``delta`` = a cached :func:`delta_peca` of the same crop / solver, else computed
	here): the ``fundo`` strokes that only mark the shadow (:func:`tracos_de_sombra`) are dropped for it
	(listed in ``tracos_ignorados``, a diagnostic of the index only); with an effective stroke the index also holds
	the edge whole (:func:`indice_com_aresta`, 4.1 (c) = A, 2026-11-26; identity stays the automatic mask). Also ``mask_bruta`` (the raw mask the
	index is derived from), ``trimap_indice``, ``influencia``, ``delta_mm``, ``identidade`` (no stroke
	effective for the index: the index IS the automatic mask, bit for bit) and ``indice_automatico`` (the
	index mask equals ``auto_mask`` bit for bit, with or without effective strokes). The raw path (default)
	is what the tests and ``tools/diagnostico/editor/tracos_gt.py`` measure."""
	t0 = time.perf_counter()
	if solver not in SOLVERS:
		return {"error": f"solver desconhecido {solver!r} ({', '.join(SOLVERS)})"}
	# os traços do pincel da linha (ferramenta «linha») não são píxeis: agem sobre a linha em vetor (src.desenho.vetor.empurrar)
	orig = [i for i, t in enumerate(tracos) if t.get("ferramenta") != "linha"]
	tracos = [tracos[i] for i in orig]
	try:
		pr = parametros(solver, params)
	except ValueError as e:
		return {"error": str(e)}
	tri = trimap(auto_mask, tracos, mm_per_px, banda_mm)
	raw = SOLVERS[solver](rgb_crop, tri, mm_per_px, bg_lab=bg_lab, **pr)
	m = limpar(raw, mm_per_px, tri, limpeza_mm)
	poly = mascara_poligono(m)
	if poly is None or len(poly) < 3:
		return {"error": "não sobrou nenhuma peça (marca alguma zona como peça)"}
	if not normalizar_indice:
		fill = _fill(poly, m.shape)
		return {"mask": fill, "contour": poly, "trimap": tri, "area_mm2": float(fill.sum()) * mm_per_px * mm_per_px,
				"ms": (time.perf_counter() - t0) * 1000.0, "solver": solver, "params": pr}
	# A2: the edge = the raw path with every stroke; the index is derived from the strokes minus the shadow ones
	auto = np.asarray(auto_mask, bool)
	if delta is None:
		delta = delta_peca(rgb_crop, auto, mm_per_px, solver, pr, bg_lab, banda_mm, limpeza_mm)
	aresta, mask_aresta = poly, _fill(poly, m.shape)
	ignorados = tracos_de_sombra(tracos, auto, delta["halo"], mm_per_px)
	tri_i, m_i = tri, m
	if ignorados:
		tracos = [t for i, t in enumerate(tracos) if i not in set(ignorados)]
		tri_i = trimap(auto_mask, tracos, mm_per_px, banda_mm)
		m_i = limpar(SOLVERS[solver](rgb_crop, tri_i, mm_per_px, bg_lab=bg_lab, **pr), mm_per_px, tri_i, limpeza_mm)
	infl = influencia(tracos, auto.shape, raio_influencia(pr, delta["delta_mm"], mm_per_px, banda_mm))
	idx = normalizar(m_i, auto, delta["halo"], infl, delta["delta_mm"], mm_per_px, tri_i, limpeza_mm)
	if infl.any():
		idx = indice_com_aresta(idx, mask_aresta)       # 4.1 (c) = A: the edge whole inside the index (not on identity)
	ipoly = mascara_poligono(idx)
	if ipoly is None or len(ipoly) < 3:
		return {"error": "não sobrou nenhuma peça (marca alguma zona como peça)"}
	identidade = not infl.any()
	fill = auto.copy() if identidade else _fill(ipoly, idx.shape)   # identity: the automatic mask itself, not a re-traced chain
	return {"mask": fill, "contour": ipoly, "trimap": tri, "trimap_indice": tri_i,
			"area_mm2": float(fill.sum()) * mm_per_px * mm_per_px, "ms": (time.perf_counter() - t0) * 1000.0,
			"solver": solver, "params": pr, "aresta": aresta, "mask_aresta": mask_aresta,
			"area_aresta_mm2": float(mask_aresta.sum()) * mm_per_px * mm_per_px, "mask_bruta": m_i,
			"delta_mm": delta["delta_mm"], "identidade": identidade, "indice_automatico": bool(np.array_equal(fill, auto)),
			"influencia": infl, "tracos_ignorados": [orig[i] for i in ignorados]}


def _fill(poly: np.ndarray, shape: tuple) -> np.ndarray:
	"""Bool mask of ``poly`` (crop px) filled (``cv2.fillPoly`` of the int chain)."""
	f = np.zeros(shape[:2], np.uint8)
	cv2.fillPoly(f, [np.asarray(poly).astype(np.int32).reshape(-1, 1, 2)], 1)
	return f > 0


def raio_influencia(params: dict, delta_mm: float, mm_per_px: float, banda_mm: float = BANDA_MM) -> float:
	"""Radius (px) by which the strokes' footprint grows into the region they may change (:func:`influencia`):
	band + solver reach + δ."""
	return (banda_mm + float((params or {}).get("alcance_mm", 0.0)) + float(delta_mm)) / mm_per_px


def indice_de_aresta(aresta: np.ndarray, ref: np.ndarray, auto_mask: np.ndarray, delta: dict, mm_per_px: float,
					 raio_px: float, raw: Optional[np.ndarray] = None, infl: Optional[np.ndarray] = None,
					 tri: Optional[np.ndarray] = None, limpeza_mm: float = LIMPEZA_MM, ruido_mm: float = 0.0) -> np.ndarray:
	"""The index mask derived from an edge ``aresta`` that was edited beyond the solver's own edge ``ref``
	(a vertex retouch of the orange line, or the twin's edge used as the starting point): where they differ
	(grown by ``raio_px``) the change is carried into the raw mask the index is derived from (``raw``, default
	``ref``) and the region joins ``infl``; then :func:`normalizar` against ``auto_mask`` with ``delta`` (a
	:func:`delta_peca` of ``auto_mask``). ``aresta == ref`` gives :func:`normalizar` of ``raw`` / ``infl``
	unchanged (the plain stroke path; with neither, the automatic mask itself). ``ruido_mm`` > 0: parts of the
	difference thinner than 2 ``ruido_mm`` (a morphological opening) are noise, not edits (the twin's edge
	registered onto the piece differs from its own edge by 0.13 mm median, p95 0.24, CONVENCAO.md §5)."""
	a = np.asarray(aresta, bool)
	r = np.asarray(ref, bool)
	if ruido_mm > 0:
		k = _ellipse(max(1, int(round(ruido_mm / mm_per_px))))
		add = cv2.morphologyEx((a & ~r).astype(np.uint8), cv2.MORPH_OPEN, k) > 0
		cut = cv2.morphologyEx((r & ~a).astype(np.uint8), cv2.MORPH_OPEN, k) > 0
		a = (r | add) & ~cut
	base = r if raw is None else np.asarray(raw, bool)
	raw2 = (base | (a & ~r)) & ~(r & ~a)
	I = np.zeros(a.shape, bool) if infl is None else np.asarray(infl, bool).copy()
	diff = a ^ r
	if diff.any():
		k = int(round(raio_px))
		I |= cv2.dilate(diff.astype(np.uint8), _ellipse(k)) > 0 if k > 0 else diff
	return normalizar(raw2, auto_mask, delta["halo"], I, delta["delta_mm"], mm_per_px, tri, limpeza_mm)



# ---------------------------------------------------------------- convention of the index
def desvio_assinado(ref: np.ndarray, cand: np.ndarray) -> np.ndarray:
	"""Signed distance (px) of every boundary pixel of ``cand`` to the boundary of ``ref``: > 0 outside ``ref``."""
	from src.desenho.maskcmp import boundary
	ref = np.asarray(ref, bool)
	b = boundary(np.asarray(cand, bool))
	if not b.any() or not ref.any() or ref.all():
		return np.zeros(0, np.float32)
	dout = cv2.distanceTransform((~ref).astype(np.uint8), cv2.DIST_L2, 5)
	din = cv2.distanceTransform(ref.astype(np.uint8), cv2.DIST_L2, 5)
	return np.where(ref, -din, dout)[b]


def nucleo_sombra(rgb_crop: np.ndarray, auto_mask: np.ndarray, mm_per_px: float, l_max: float = SOMBRA_L_MAX,
				  chroma_max: float = SOMBRA_CHROMA_MAX, banda_mm: float = SOMBRA_BANDA_MM,
				  seed: Optional[np.ndarray] = None) -> np.ndarray:
	"""Pixels of ``auto_mask`` that look like the black core of the cast shadow: L* < ``l_max`` and chroma <
	``chroma_max`` (OpenCV 8-bit Lab), within ``banda_mm`` of the automatic boundary and 8-connected to its
	outer 0.3 mm or to ``seed`` (the penumbra ``auto & ~s0``, which lies between the core and the paper).
	Part of the silhouette by the convention of the index."""
	auto = np.asarray(auto_mask, bool)
	if not auto.any():
		return auto.copy()
	lab = cv2.cvtColor(np.ascontiguousarray(rgb_crop), cv2.COLOR_RGB2LAB).astype(np.float32)
	chroma = np.hypot(lab[..., 1] - 128.0, lab[..., 2] - 128.0)
	depth = cv2.distanceTransform(auto.astype(np.uint8), cv2.DIST_L2, 5)
	cand = auto & (lab[..., 0] < l_max) & (chroma < chroma_max) & (depth <= banda_mm / mm_per_px)
	if not cand.any():
		return cand
	band = auto & (depth <= max(1.0, 0.3 / mm_per_px))
	seed = band if seed is None else (band | (np.asarray(seed, bool) & auto))
	n, cc = cv2.connectedComponents((cand | seed).astype(np.uint8), connectivity=8)
	keep = np.zeros(n, bool)
	keep[np.unique(cc[seed])] = True
	keep[0] = False
	return cand & keep[cc]


def delta_peca(rgb_crop: np.ndarray, auto_mask: np.ndarray, mm_per_px: float, solver: str = SOLVER_OMISSAO,
			   params: Optional[dict] = None, bg_lab=None, banda_mm: float = BANDA_MM,
			   limpeza_mm: float = LIMPEZA_MM) -> dict:
	"""The piece's own convention offset: ``{s0 (bool mask: the solver without strokes, cleaned), halo
	((auto & ~s0) | nucleo_sombra), nucleo (the shadow core alone), delta_mm (scalar, >= 0),
	delta_bruto_mm (signed median, informative), n}``.

	``s0`` is the solver on the automatic trimap with the uncertain band seeded as background
	(:data:`S0_INCERTO`, GrabCut only): a flat-colour piece otherwise lends a spare GMM component to the
	shadow and keeps it (measured on ``tests/synth.meadow_scan(sombra_mm=0.5)``: 4301 of 4435 shadow
	pixels kept with ``perto``, 0 with ``bgd``, 0 piece pixels lost either way), and a halo estimate must
	err towards the index. ``delta_mm`` = -median of the signed offset of ``s0``'s boundary to the
	automatic boundary; up to :data:`DELTA_ZONA_MORTA_PX` it is 0; a negative median (solver outside the
	automatic) gives 0 as well and is kept in ``delta_bruto_mm``; clamped at :data:`DELTA_MAX_MM`."""
	auto = np.asarray(auto_mask, bool)
	pr = parametros(solver, params)
	if solver == "grabcut":
		pr = dict(pr, incerto=S0_INCERTO)
	tri = trimap(auto, [], mm_per_px, banda_mm)
	raw = SOLVERS[solver](rgb_crop, tri, mm_per_px, bg_lab=bg_lab, **pr)
	s0 = limpar(raw, mm_per_px, tri, limpeza_mm)
	s = desvio_assinado(auto, s0)
	med = float(np.median(s)) if len(s) else 0.0
	d = -med
	if d <= DELTA_ZONA_MORTA_PX:
		d = 0.0
	d_mm = min(d * mm_per_px, DELTA_MAX_MM)
	nucleo = nucleo_sombra(rgb_crop, auto, mm_per_px, seed=auto & ~s0)
	return {"s0": s0, "halo": (auto & ~s0) | nucleo, "nucleo": nucleo, "delta_mm": float(d_mm),
			"delta_bruto_mm": float(med * mm_per_px), "n": int(len(s))}


def tracos_de_sombra(tracos, auto_mask: np.ndarray, halo: np.ndarray, mm_per_px: float, frac: float = SOMBRA_TRACO_FRAC,
					 min_mm2: float = SOMBRA_TRACO_MIN_MM2) -> list:
	"""Indices of the ``fundo`` strokes that only mark the shadow: at least ``frac`` of their footprint
	inside ``auto_mask`` lies on ``halo``, or the footprint enters the piece by less than ``min_mm2`` (a
	graze of the brush along the edge). By the convention of the index these strokes are ignored (the
	GUI shows them greyed)."""
	auto = np.asarray(auto_mask, bool)
	halo = np.asarray(halo, bool)
	out = []
	for i, t in enumerate(tracos or []):
		if t["ferramenta"] == "borracha" or t["marca"] != "fundo":
			continue
		fp = _footprint(t, auto.shape) > 0
		inside = fp & auto
		n = int(inside.sum())
		if n * mm_per_px * mm_per_px < min_mm2 or float((inside & halo).sum()) / n >= frac:
			out.append(i)
	return out


def influencia(tracos, shape: tuple, raio_px: float) -> np.ndarray:
	"""Bool mask of the pixels the strokes may change: the footprint of every ``laco`` / ``pincel``
	grown by ``raio_px`` (the eraser only un-marks: it does not count). ``tracos`` normalised."""
	m = np.zeros(shape[:2], np.uint8)
	for t in tracos or []:
		if t["ferramenta"] == "borracha":
			continue
		m |= _footprint(t, shape)
	if not m.any():
		return m > 0
	r = int(round(raio_px))
	if r > 0:
		m = cv2.dilate(m, _ellipse(r))
	return m > 0


def normalizar(raw_mask: np.ndarray, auto_mask: np.ndarray, halo: np.ndarray, infl: np.ndarray, delta_mm: float,
			   mm_per_px: float, tri: Optional[np.ndarray] = None, limpeza_mm: float = LIMPEZA_MM) -> np.ndarray:
	"""The mask to save, in the convention of the index (module docstring): ``auto`` outside ``infl``;
	inside, ``raw | halo`` plus the regions gained beyond ``auto`` grown by ``delta_mm`` (a gained
	component smaller than :data:`GANHO_MIN_MM2` is edge noise: dropped, the automatic stays there); the result is
	cleaned (:func:`limpar` without marks) inside ``infl`` only, one component, holes filled, and the
	certain-piece marks of ``tri`` re-imposed (certain-background marks are NOT: the halo belongs to the
	silhouette by convention)."""
	auto = np.asarray(auto_mask, bool)
	infl = np.asarray(infl, bool)
	if not infl.any():
		return auto.copy()
	raw = np.asarray(raw_mask, bool)
	gain = raw & ~auto & infl
	if gain.any():
		n, cc, st, _ = cv2.connectedComponentsWithStats(gain.astype(np.uint8), connectivity=8)
		small = np.zeros(n, bool)
		small[1:] = st[1:, cv2.CC_STAT_AREA] * mm_per_px * mm_per_px < GANHO_MIN_MM2
		drop = small[cc]
		raw = raw & ~drop
		gain = gain & ~drop
	inside = raw | np.asarray(halo, bool)
	d = delta_mm / mm_per_px
	if d > 0 and gain.any():
		inside |= cv2.distanceTransform((~gain).astype(np.uint8), cv2.DIST_L2, 5) <= d
	comp = np.where(infl, inside, auto)
	cleaned = limpar(comp, mm_per_px, None, limpeza_mm)
	out = np.where(infl, cleaned, auto)
	out = _fill_holes(_largest(out))
	if tri is not None:
		out |= tri == PECA_CERTA
	return out

def indice_fora_mm2(indice: np.ndarray, aresta: np.ndarray, mm_per_px: float,
					halo_max_mm: float = INDICE_HALO_MAX_MM) -> float:
	"""Area (mm²) of the index mask ``indice`` farther than ``halo_max_mm`` from the edge mask ``aresta``."""
	a = np.asarray(aresta, bool)
	i = np.asarray(indice, bool)
	if not a.any():
		return float(i.sum()) * mm_per_px * mm_per_px
	d = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5)
	return float((i & (d > halo_max_mm / mm_per_px)).sum()) * mm_per_px * mm_per_px


def limitar_indice(indice: np.ndarray, aresta: np.ndarray, rgb_crop: np.ndarray, mm_per_px: float,
				   halo_max_mm: float = INDICE_HALO_MAX_MM, limiar: float = PAPEL_LIMIAR) -> np.ndarray:
	"""The index mask read against the painted edge ``aresta`` (exact, never changed: D5, 2026-11-25): the edge
	plus the pixels of ``indice`` within ``halo_max_mm`` of it that are not paper (the segmenter's threshold
	against the median of the crop outside the index and the band; all pixels count as not paper when there is
	no such background), largest component, holes filled. The halo of the index convention (cast shadow and
	penumbra, dark, within ~1.9 mm) survives; what the automatic contour dragged in from farther away (R0036:
	the scanner strip at the sheet edge, 13.9 mm out, and the paper bridge to it) does not."""
	a = np.asarray(aresta, bool)
	i = np.asarray(indice, bool)
	d = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5)
	band = d <= halo_max_mm / mm_per_px
	tri = np.where(i | band, INCERTO, FUNDO_PROV).astype(np.uint8)
	not_paper = _threshold_fg(rgb_crop, tri, mm_per_px, None, limiar, 0.42, 0.5)
	out = a | (i & band & not_paper)
	return _fill_holes(_largest(out)) | a


def indice_com_aresta(indice: np.ndarray, aresta: np.ndarray) -> np.ndarray:
	"""The index mask that holds the painted edge ``aresta`` whole: ``indice | aresta``, largest component, holes
	filled (4.1 (c), option A, Tiago 2026-11-26; D5: the edge is exact, so no pixel of it may lie outside the index).
	The derivation (:func:`normalizar`) keeps the automatic outside the strokes' influence and drops gains below
	:data:`GANHO_MIN_MM2`; there the edge can lie 1-3 px beyond it (D2: 1086 px on 8 of 10 stroke lines)."""
	a = np.asarray(aresta, bool)
	return _fill_holes(_largest(np.asarray(indice, bool) | a)) | a


# ---------------------------------------------------------------- RLE
def rle_encode(mask: np.ndarray) -> dict:
	"""``{w, h, runs}``: row-major run lengths alternating background / piece, background first."""
	m = np.asarray(mask, bool)
	h, w = m.shape[:2]
	flat = m.ravel().astype(np.int8)
	if flat.size == 0:
		return {"w": int(w), "h": int(h), "runs": []}
	cut = np.flatnonzero(np.diff(flat)) + 1
	runs = np.diff(np.concatenate([[0], cut, [flat.size]])).tolist()
	if flat[0]:
		runs = [0] + runs
	return {"w": int(w), "h": int(h), "runs": [int(r) for r in runs]}


def rle_decode(rle: dict) -> np.ndarray:
	"""Bool ``(h, w)`` mask of :func:`rle_encode`'s dict; ValueError when the runs do not cover it."""
	try:
		w, h = int(rle["w"]), int(rle["h"])
		runs = np.asarray(rle["runs"], np.int64).ravel()
	except (KeyError, TypeError, ValueError):
		raise ValueError("mascara_rle inválida: esperava {w, h, runs}")
	if w < 0 or h < 0 or np.any(runs < 0) or int(runs.sum()) != w * h:
		raise ValueError(f"mascara_rle inválida: as corridas somam {int(runs.sum())}, não {w} x {h}")
	vals = (np.arange(len(runs)) % 2 == 1)
	return np.repeat(vals, runs).reshape(h, w)
