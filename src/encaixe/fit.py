"""Hole mould (M11, first half of ``src/encaixe/fit.py``): rank the loose pieces for an EMPTY cell from the free
sides of its mounted neighbours. A **ranking**, never an autonomous proposal (E-fit, docs/diagnostico/fit/
RESULTADOS.md §13 and §15.6; criteria fixed before the code in M11_CRITERIOS.md).

Pipeline of :func:`rank_hole` for one hole (cell with m >= 1 mounted neighbours):

1. every neighbour contributes the side that faces the hole (:class:`HoleSide`: kind, chord, profile,
   Lab strip of the inner band); the candidate pool is the loose pieces (:class:`FitItem`), each with its
   4 sides and 4 strips, optionally after the same silhouette erosion (:func:`eroded_sides`);
2. side cost (vectorised, :func:`side_costs`): ``rms / RMS_SCALE + dE / DE_SCALE + penalty`` with ``rms``
   the profile RMS of :func:`src.leitura.shape.side_complement`, ``dE`` the median Lab distance of the mirrored
   strips (>= ``MIN_VALID`` points, else the side is infinite, as in the E-fit), and the **soft chord
   filter**: 0 within the per-type tolerance, ``SOFT_SLOPE_PER_MM`` per mm above it, infinite above
   ``chord_cut`` tolerances. T<->B is hard (F with nothing, T-T / B-B impossible);
3. joint cost (:func:`joint_costs`): ``J_r(Z) = mean_k cost(side_k, side (sigma * dir_k + r) mod 4 of Z)``,
   ``J = min_r J_r`` (the rotation of the loose piece is unknown and must be the same for every
   neighbour); the F sides required by the cell (border) are a hard rule on the rotation
   (``f_rule``); the side map has a single orientation ``sigma`` (:func:`side_orientation`), asserted;
4. ranking by ``J``, ``d1 / d2`` and margin ``d2 / d1``, **absolute rejection** (``d1 <= t_abs``,
   calibrated on holes with the right piece, out of the validation sample) and the fixed 3-level
   confidence of :func:`confidence` (``alta`` / ``media`` / ``sem`` reliable candidate; one neighbour is
   never ``alta``);
5. :func:`assign` (joint assignment holes x pieces, greedy by ``J``: each piece in one hole, each hole
   with one piece) when several holes are ranked together (:func:`rank_all`).

Nothing puzzle-specific in the code: the border sides come from the profile. The pure part (top of the
module) takes arrays and dataclasses; the project glue (``hole_queries``, ``pool_items``, ``rank_all``,
``report``) and the CLI ``python -m src.encaixe.fit`` are below it. Confirmations / rejections are logged by
:mod:`src.projeto.confirm` (events ``hole_confirmed`` / ``hole_rejected`` with rank, cost, margin, confidence and
``FIT_VERSION``): they are the ground truth that :func:`report` accumulates.
"""

from __future__ import annotations

import argparse
import bisect
import collections
import json
import math
import os
import sys
import threading
import time
import zipfile
from dataclasses import dataclass, field, replace as dc_replace
from typing import Optional

import cv2
import numpy as np

from src.imagem.locate import body_center_mm, wrap_deg
from src.projeto.npz import read_npz
from src.leitura.shape import (N_SIDE, Shape, Side, analyse, corner_dist, f_adjacent, _neg_inv, _smooth_closed)
from src.projeto.state import read_retry, write_atomic

__all__ = [
	"FIT_VERSION", "DIRS", "DIR_IDX", "OPP", "STEP", "NORMAL_DEG", "ZONES", "CONFIDENCES",
	"RMS_SCALE", "DE_SCALE", "SOFT_SLOPE_PER_MM", "N_STRIP", "BAND_MM", "MIN_VALID",
	"HoleSide", "HoleQuery", "FitItem", "FitCalibration", "PoolArrays",
	"lab_of", "eroded_sides", "side_strips", "side_orientation", "board_dirs", "zone_of", "wilson",
	"pool_arrays", "side_costs", "joint_costs", "theta_for", "confidence", "rank_hole", "assign",
	"calibration", "piece_strips", "strip_key", "side_key", "SidesStore", "hole_queries", "pool_items", "pool_ids", "board_sigma", "rank_all", "report", "main",
	"ALTA_JANELA", "ALTA_MAX_FALHAS", "alta_counter", "alta_suggestions",
	"REGRA_ALTA", "REGRA_UMA_VIZINHA", "SUGGESTION_RULES", "suggestion_rule", "uma_zone_ok", "suggestions", "rule_counter", "placed_theta",
	"TESTAR_RULES", "TESTAR_LABELS", "RULE_LABELS", "testar_band", "absent_hint", "AUSENTE_MIN_M",
	"MROT_AMBIGUA", "ROT_IMG_DELTA", "REGRAS_UMA", "rotation_alt", "rot_ambiguous", "orient_by_image", "chain_open",
	"REGRA_FIM", "REGRA_ZONA", "ZONA_MAX_FALHAS", "ZONA_CAL_N", "ZONA_CAL_LO", "ZONA_OFF_LO", "zone_rank_check", "zone_rank_report", "zone_gate", "FIM_FAIXAS", "FIM_MAX_FALHAS", "RULE_MAX_FALHAS", "fim_band", "fim_zone_ok",
	"FIM_FAIXA_IDS", "REGRA_RESGATE", "RESGATE_MIN_M", "RESGATE_MARGEM", "PAUSA_LUGAR_MIN", "RECUSA_EXPIRA_TXT",
	"rule_enabled", "rejection_history", "place_pause", "expirable", "previsoes_top3",
]

FIT_VERSION = "m11-1"
DIRS = ("N", "E", "S", "W")
DIR_IDX = {d: i for i, d in enumerate(DIRS)}
OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}
STEP = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}
NORMAL_DEG = {"N": -90.0, "E": 0.0, "S": 90.0, "W": 180.0}   # outward normal of a cell side, image frame (y down)
SIDE_TOL_DEG = 25.0            # a side faces a board direction if its outward normal is within this of it
ZONES = (("céu", 1, 14), ("montanha/floresta", 15, 27), ("vale/aldeia", 28, 40), ("relva", 41, 47))  # fixed row bands (GT.md)
CONFIDENCES = ("alta", "media", "sem")
# «Vai buscar» pause rule (M11_CRITERIOS §8, decided by Tiago 2026-11-08): the last ALTA_JANELA ``alta`` rank-1 decisions
# after the last ``holes_alta_resumed``; >= ALTA_MAX_FALHAS rejections among them pause the suggestions.
ALTA_JANELA = 20
PAUSE_SINCE = "2026-12-22"       # answers before it do not pause a rule where the pictures filter the pieces (_pause_since)
ALTA_MAX_FALHAS = 3
# Rotation ambiguity with one neighbour (ronda 2026-12-01 tarde, D; rule fixed before measuring in
# privado/prompts/2026-12-01-defeitos-tarde.md, leave-one-out docs/diagnostico/ceu/d1201t/rot.json): with m = 1, when the 2nd
# best rotation of the SAME candidate costs < MROT_AMBIGUA x the best one, the card shows both orientations («confirma a
# orientação»). Measured (m = 1, top-1 right, 828 samples): rotation wrong 4/611 above 1.15 (Wilson sup. 1.7 %), 4/217 below,
# right one among the 2 best in 217/217 below -> the smallest of {1.15, 1.30, 1.50} that passes is 1.15. Raised to 1.30 by
# Tiago (ronda 2026-12-01 «rotação e recorte»): 32/828 samples below it (14 below 1.15; the 203 without a 2nd finite
# rotation are never ambiguous), 7 of the 8 wrong rotations among them (P0955, margin 1.236, too), 1 above (P0129, 1.316).
MROT_AMBIGUA = 1.30
# Image order of the two orientations of an ambiguous card (ronda 2026-12-01 «rotação e recorte», 2b, criterion fixed
# before measuring): dE of the crop against the cell art at each orientation (``locate.de_cell``, the twin test); when the
# alternative is at least ROT_IMG_DELTA lower, it becomes the first orientation (the other stays beside it). Measured on
# the 32 ambiguous leave-one-out samples (m = 1, top-1 right, margin < 1.30): the image decides 20, right 20/20 (Wilson
# 84-100 %), the shape right in 17 of those 20; not enough to drop the ambiguity (needs Wilson inf >= 95 %).
ROT_IMG_DELTA = 1.0
ORIENT_TOP = 1                 # only the rank-1 candidate (the one a card shows) gets the image order (0.5 s -> 0.2 s per rank_all)
# Chain without closure (D, R2): no 1-neighbour card on a hole whose only neighbour was placed by a 1-neighbour rule and
# still has only the neighbour it was placed against (the log had 4 such decisions, < 10: the rule stays on).
REGRAS_UMA = ("uma_vizinha", "testar_1a", "testar_1b")
AUSENTE_MIN_M = 1              # absent_hint: from this many neighbours on (leave-one-out 2026-12-01: 0/2179 with the piece present, m 1-4)
# Rules that put a hole suggestion on screen (rank_hole ``sugestao``; ceu-regra-a, decided by Tiago 2026-11-30):
# ``alta`` (m >= 2, M11_CRITERIOS §3) and ``uma_vizinha`` (m = 1, margin >= ``FitCalibration.margin_one``, d1 <= t_abs:
# variant V1 of docs/diagnostico/ceu/DIAGNOSTICO.md §4), each with its own counter and pause (same window / limit).
REGRA_ALTA = "alta"
REGRA_UMA_VIZINHA = "uma_vizinha"
# Level «a testar» (ronda 2026-12-01, bands fixed BEFORE measuring in privado/prompts/2026-12-01-nivel-a-testar.md): below the
# two rules above, only in zones with a calibrated ``dE_p90`` (as ``uma_vizinha``), d1 <= t_abs, always «a confirmar»; each
# band has its own counter and pause (same window / limit). Margin cuts: ``FitCalibration.testar_cuts`` (hi, lo).
#   testar_2a: m >= 2, cut_hi <= margin < margin_min      testar_1a: m = 1, cut_hi <= margin < margin_one
#   testar_2b: m >= 2, cut_lo <= margin < cut_hi          testar_1b: m = 1, cut_lo <= margin < cut_hi
#   testar_2c: m >= 2, margin < cut_lo                    (m = 1 below cut_lo: no band)
#   testar_3 (ronda 2026-12-01 tarde, E, rule of Tiago «nenhum buraco com >= 3 vizinhas sem cartão quando a 1.ª tem
#   d1 <= t_abs»): m >= 3, margin < cut_hi (it takes the m >= 3 part of testar_2b / testar_2c); last tier, own counter.
# «Fim da zona» (ronda 2026-12-02 «o céu parou», criteria fixed before measuring in privado/prompts/2026-12-02-ceu-parou.md): in
# a zone the user declared fully scanned (``calibration.buraco.fim_de_zona``, off by default; never inferred) the right piece
# is present with probability ~1, so a hole shown by no rule above gets the card ``fim_zona`` when its (m, margin) cell
# was measured at precision >= 0.70 with n >= 20 holes in the joint simulation B2 (60 trials x 30 frontier sky pieces
# removed, the server's rank_all and assign; d1 <= t_abs). FIM_FAIXAS = (m, margin_lo, margin_hi, measured precision):
# m = 2 below 1.15 30/30 and 1.15-1.30 51/51; m = 1 1.15-1.30 25/29; m = 1 below 1.15 63/82. Measured on holes of pieces the
# program had placed (the easy ones): a ceiling, not a forecast. Pause: >= FIM_MAX_FALHAS failures in the last 20 (smallest
# k with P(Bin(20, 1 - 0.768) >= k) <= 0.05). Same tier as the holes shown nowhere in :func:`assign` (as measured).
REGRA_FIM = "fim_zona"
FIM_FAIXAS = ((2, 0.0, 1.30, 1.0), (1, 1.15, 1.30, 0.862), (1, 0.0, 1.15, 0.768))
# names of the FIM_FAIXAS bands for ``calibration.buraco.fim_faixas_off`` (ronda 2026-12-03: Tiago turned «m = 1, margin
# < 1.15» off after the table measured 11/31 = 0.35 there, docs/diagnostico/registo/RESULTADOS.md §3)
FIM_FAIXA_IDS = ("m2_lt130", "m1_115_130", "m1_lt115")
FIM_MAX_FALHAS = 9
# «Resgate das cordas» (ronda 2026-12-03, A = the R2a measured in docs/diagnostico/registo/RESULTADOS.md §2b, criterion C2a
# of privado/prompts/2026-12-03-registo.md, switch ``calibration.buraco.resgate_cordas``): a hole with m >= RESGATE_MIN_M in a
# zone with ``dE_p90`` that the normal ranking leaves without a rule because d1 > t_abs or no candidate is finite is ranked
# again with ``chord_cut = None`` (only the soft chord penalty); a rank-1 with d1 <= t_abs and margin >= RESGATE_MARGEM
# gets the card «a testar» ``resgate_cordas`` (P1029 / P1013: one side measured 2.1 mm off the neighbour's, the other three
# fitting). Its own counter and pause; a tier of :func:`assign` after the measured bands.
REGRA_RESGATE = "resgate_cordas"
RESGATE_MIN_M = 3
RESGATE_MARGEM = 1.30
# «Pausa por lugar» (ronda 2026-12-03, C = R4 with «pool mudou», criterion C4b of privado/prompts/2026-12-03-regras-redigitalizar.md,
# switch ``calibration.buraco.pausa_por_lugar``): a hole with >= PAUSA_LUGAR_MIN standing rejections since its last new
# neighbour shows no card, until it gains a neighbour or the pool changes after the last rejection (:func:`place_pause`).
PAUSA_LUGAR_MIN = 2
# «Recusa que expira» (ronda 2026-12-03, D = R5 of privado/prompts/2026-12-03-registo.md, switch
# ``calibration.buraco.recusa_expira``; on by Tiago's choice with C5 [F], 1 hit and 0 nuisances: too few cases)
RECUSA_EXPIRA_TXT = "já recusaste esta peça aqui; agora tem mais peças à volta"
# «Imagem por zona» (ronda 2026-12-06, docs/diagnostico/imagem/ZONAS_CRITERIOS.md): in a zone without ``dE_p90`` whose
# ``image_zones`` entry has a rank test (:mod:`src.imagem.imagerank`) in state ``a_testar``, a hole whose rank-1 would be shown by
# ``uma_vizinha`` or a band «a testar» that is on (the sky's rules) gets this card instead, only if the rank-1 candidate
# passes the rank test at the hole; the answers are the zone's calibration (:func:`zone_rank_report`). Pause: >=
# ZONA_MAX_FALHAS failures in the last 20 (a precision about <= 0.60, the back-out of the plan). In state ``calibrada``
# the original rule is kept (still only when the candidate passes).
REGRA_ZONA = "imagem_zona"
ZONA_MAX_FALHAS = 8
ZONA_CAL_N = 30        # calibration of a zone (plan, ZONAS_CRITERIOS.md): n >= 30 answers and
ZONA_CAL_LO = 0.80     # Wilson lower >= 0.80 -> «calibrar» (same bar as «quase certo», src/interface/montar.py);
ZONA_OFF_LO = 0.65     # Wilson lower < 0.65 -> «desligar»
TESTAR_RULES = ("testar_2a", "testar_2b", "testar_2c", "testar_1a", "testar_1b", "testar_3", REGRA_RESGATE, REGRA_FIM, REGRA_ZONA)
SUGGESTION_RULES = (REGRA_ALTA, REGRA_UMA_VIZINHA) + TESTAR_RULES
# words of each rule for the GUI and the reports (the band of the level «a testar» in plain words)
TESTAR_LABELS = {
	"testar_2a": "encaixa nas peças ao lado, mas há outra quase tão boa",
	"testar_2b": "encaixa nas peças ao lado, mas há outras parecidas",
	"testar_2c": "encaixa nas peças ao lado, mas há várias muito parecidas: pode não ser esta",
	"testar_1a": "só uma peça ao lado, e há outra quase tão boa",
	"testar_1b": "só uma peça ao lado, e há outras parecidas: pode não ser esta",
	"testar_3": "encaixa nas peças à volta, mas há outras perto: se não encaixar, a peça certa pode ainda não ter sido digitalizada",
	REGRA_RESGATE: "um lado não mede o que devia: a peça pode estar mal lida",
	REGRA_FIM: "todas as peças desta zona estão digitalizadas: é a que melhor encaixa aqui; se não encaixar, «Não encaixa» e vem a seguinte",
	REGRA_ZONA: "zona nova: a forma encaixa e a imagem bate com este sítio, mas ainda estamos a aprender esta zona: experimenta na mesa",
}
RULE_MAX_FALHAS = {REGRA_FIM: FIM_MAX_FALHAS, REGRA_ZONA: ZONA_MAX_FALHAS}   # pause limit per rule (others: ALTA_MAX_FALHAS)
RULE_LABELS = {REGRA_ALTA: "alta", REGRA_UMA_VIZINHA: "1 vizinha", **{r: "a testar · " + t for r, t in TESTAR_LABELS.items()}}
PROGRESS_EVERY_N = 20          # rank_all(progress=): a line every this many strips computed ...
PROGRESS_EVERY_S = 5.0         # ... or every this many seconds

# E5 constants (GT.md §5, RESULTADOS.md §11): fixed, never tuned
RMS_SCALE = 1.1                # mm: median profile RMS of true adjacencies (LEGADO.md)
DE_SCALE = 10.0                # dE of "same piece" (src/leitura/legacy.py)
SOFT_SLOPE_PER_MM = 1.0        # soft chord filter: cost units per mm above the per-type tolerance (fixed, M11_CRITERIOS §3)
N_STRIP = 12                   # points along the side arc
T0, T1 = 0.08, 0.92
BAND_MM = (1.0, 2.5)           # depth of the inner band from the silhouette
HALF_WIN = 1.0 / 24.0          # half-width of the window (fraction of the arc)
MIN_VALID = 6                  # strip points needed on both sides for a finite dE
ERODE_SMOOTH_SIGMA = 3.0       # contour smoothing (samples) for the normals of the erosion
MIN_D1 = 1e-9
ALONE_MARGIN = 1000.0          # margin of a candidate whose every rival is out by the picture (rank_hole, exclude_image)

CALIB_KEY = "buraco"           # block of profile.calibration written by the tuning step


# ================================================================ pure part
@dataclass
class HoleSide:
	"""One mounted neighbour's side facing the hole.

	piece_id: the neighbour. direction: where the neighbour is, seen from the hole (``'N'`` = the
	neighbour is above the hole). side: its :class:`src.leitura.shape.Side` facing the hole (already eroded when
	the calibration says so). f_adj: that side is F or adjacent to an F in the neighbour (chord tolerance
	2 mm). strip: ``(N_STRIP, 3)`` Lab strip of that side (NaN where missing) or None. scan_id: for the
	cross-scan colour note.
	"""

	piece_id: str
	direction: str
	side: Side
	f_adj: bool = False
	strip: Optional[np.ndarray] = None
	scan_id: Optional[str] = None


@dataclass
class HoleQuery:
	"""An empty cell and the sides of its mounted neighbours. ``f_required``: directions where the cell
	needs a flat side (puzzle border, from the profile)."""

	cell: tuple
	sides: list
	zone: Optional[str] = None
	f_required: tuple = ()

	@property
	def m(self) -> int:
		return len(self.sides)


@dataclass
class FitItem:
	"""A loose candidate: its 4 sides (eroded or not) and 4 strips ``(4, N_STRIP, 3)``."""

	id: str
	shape: Shape
	sides: list
	strips: Optional[np.ndarray] = None
	lote: Optional[int] = None
	n_no_lote: Optional[int] = None
	scan_id: Optional[str] = None


@dataclass
class FitCalibration:
	"""Parameters of the hole ranking. Only ``erosion_mm``, ``chord_cut`` and ``t_abs`` are tuned
	(M11_CRITERIOS §4); the rest are the fixed E-fit constants.

	chord_cut: multiple of the per-type chord tolerance above which a side is infinite (1.0 = the hard
	filter of the E-fit; None = never infinite by chord). t_abs: absolute rejection on the joint cost
	(None = off). calibrated: read from the profile (False = defaults, not calibrated). margin_one: margin
	of the ``uma_vizinha`` suggestion rule (:func:`suggestion_rule`); None = the rule is off. From the profile:
	``calibration.buraco.margem_uma_vizinha``, else ``margin_min`` (the same margin as ``alta``, the V1 of the sky
	diagnosis); ``calibration.buraco.uma_vizinha: false`` turns it off. testar_cuts: the two margin cuts (hi, lo) of the
	level «a testar» (:func:`testar_band`); testar_off: its bands turned off. From the profile: ``calibration.buraco.testar
	= {cortes: [hi, lo], desligadas: [...]}`` (``testar: false`` turns the whole level off), else the defaults (bands of
	privado/prompts/2026-12-01-nivel-a-testar.md). fim_zonas: zone keys of ``calibration.buraco.fim_de_zona`` (the zones the user
	declared fully scanned, ronda 2026-12-02); empty = the rule ``fim_zona`` is off (default). Switches of ronda 2026-12-03,
	all off by default (:meth:`switches`): ``resgate_cordas`` (A, :data:`REGRA_RESGATE`), ``pausa_por_lugar`` (C,
	:func:`place_pause`), ``pausa_regra_off`` (rules without the window pause of :func:`rule_counter`), ``recusa_expira``
	(D, :func:`expirable`), ``fim_faixas_off`` (:data:`FIM_FAIXA_IDS` dropped by :func:`fim_band`).
	"""

	erosion_mm: float = 0.0
	chord_cut: Optional[float] = 1.0
	t_abs: Optional[float] = None
	margin_min: float = 1.5
	chord_normal_mm: float = 1.0
	chord_f_adj_mm: float = 2.0
	soft_slope: float = SOFT_SLOPE_PER_MM
	f_rule: bool = True
	calibrated: bool = False
	margin_one: Optional[float] = None
	testar_cuts: tuple = (1.30, 1.15)
	testar_off: tuple = ("testar_2b", "testar_2c", "testar_1b")   # leave-one-out 2026-12-01: precision < 0.70 at pi 0.78
	fim_zonas: tuple = ()          # zones the user declared fully scanned (calibration.buraco.fim_de_zona); () = «fim da zona» off
	# switches of ronda 2026-12-03 (all off by default; off = the ranking of before, byte for byte)
	resgate_cordas: bool = False   # A: REGRA_RESGATE
	pausa_por_lugar: bool = False  # C: place_pause
	pausa_regra_off: tuple = ()    # C: rules whose window pause is off (rule_counter); the place pause covers them
	recusa_expira: bool = False    # D: expirable
	fim_faixas_off: tuple = ()     # FIM_FAIXA_IDS turned off in fim_band
	zonas_rank: tuple = ()         # zones with a rank test in state «a_testar» (ronda 2026-12-06): () = REGRA_ZONA off
	forma: str = ""                # "" = the index shape; else the learned cut's identity (:func:`calibration`, 2026-12-15)
	rms_max: Optional[float] = None  # mm: a side whose shape is worse than this pays ``rms_slope`` per mm above it (:meth:`shape_excess`)
	rms_slope: float = 0.0

	def shape_excess(self, rms: np.ndarray):
		"""Extra cost of a side of a hole with several neighbours whose shape misses by more than true seams do (2026-12-22).
		``J`` is a mean, so one side that does not fit hid behind the others: ``RMS_SCALE`` is the median true seam of the
		old cut, in the learned one 99 in 100 true seams are under 0.8 mm, and a side 1.2 mm off cost no more than an
		ordinary difference of colour in the grass. Below ``rms_max`` nothing changes, so the thresholds stay the calibrated
		ones. It matters where the picture says nothing (a cell without art); where it does, the ranking is the same
		(docs/diagnostico/imagem/LOCALIZAR.md §4)."""
		return self.rms_slope * np.maximum(rms - self.rms_max, 0.0) if self.rms_max is not None else 0.0

	def switches(self) -> dict:
		"""The switches of ronda 2026-12-03 that are on (only those: an empty dict with every one off)."""
		out = {}
		for k in ("resgate_cordas", "pausa_por_lugar", "recusa_expira"):
			if getattr(self, k):
				out[k] = True
		for k in ("pausa_regra_off", "fim_faixas_off", "zonas_rank"):
			if getattr(self, k):
				out[k] = list(getattr(self, k))
		return out

	def to_dict(self) -> dict:
		return {"erosion_mm": self.erosion_mm, "chord_cut": self.chord_cut, "t_abs": self.t_abs,
				"margin_min": self.margin_min, "chord_normal_mm": self.chord_normal_mm,
				"chord_f_adj_mm": self.chord_f_adj_mm, "soft_slope": self.soft_slope, "f_rule": self.f_rule,
				"calibrated": self.calibrated, "margin_one": self.margin_one, "testar_cuts": list(self.testar_cuts),
				"testar_off": list(self.testar_off), "fit_version": FIT_VERSION,
				**({"fim_zonas": list(self.fim_zonas)} if self.fim_zonas else {}), **self.switches(),
				**({"forma": self.forma} if self.forma else {}),
				**({"rms_max": self.rms_max, "rms_slope": self.rms_slope} if self.rms_max is not None else {})}

	@classmethod
	def from_profile(cls, profile) -> "FitCalibration":
		"""``calibration['buraco']`` of the profile (tuned values) over the chord / margin blocks."""
		cal = getattr(profile, "calibration", None) or {}
		ch = cal.get("chord") or {}
		b = cal.get(CALIB_KEY) or {}
		mmin = float(cal.get("margin_min", 1.5))
		one = None
		if b.get("uma_vizinha", True) is not False:
			one = float(b["margem_uma_vizinha"]) if b.get("margem_uma_vizinha") is not None else mmin
		tb = b.get("testar", {})
		cuts, off = cls.testar_cuts, cls.testar_off
		if tb is False:
			off = TESTAR_RULES
		elif isinstance(tb, dict):
			if tb.get("cortes") is not None:
				cuts = (float(tb["cortes"][0]), float(tb["cortes"][1]))
			if tb.get("desligadas") is not None:
				off = tuple(str(x) for x in tb["desligadas"])
		return cls(erosion_mm=float(b.get("erosion_mm", 0.0)),
				   chord_cut=(None if b.get("chord_cut", 1.0) is None else float(b.get("chord_cut", 1.0))),
				   t_abs=(None if b.get("t_abs") is None else float(b["t_abs"])),
				   margin_min=mmin, margin_one=one,
				   chord_normal_mm=float(ch.get("normal_mm", 1.0)), chord_f_adj_mm=float(ch.get("f_adj_mm", 2.0)),
				   f_rule=bool(b.get("f_rule", True)), calibrated=bool(b), testar_cuts=cuts, testar_off=off,
				   fim_zonas=tuple(str(z) for z in (b.get("fim_de_zona") or ())),
				   resgate_cordas=bool(b.get("resgate_cordas", False)), pausa_por_lugar=bool(b.get("pausa_por_lugar", False)),
				   pausa_regra_off=tuple(str(x) for x in (b.get("pausa_regra_off") or ())),
				   recusa_expira=bool(b.get("recusa_expira", False)),
				   fim_faixas_off=tuple(str(x) for x in (b.get("fim_faixas_off") or ())),
				   zonas_rank=_zonas_a_testar(profile))


def _zonas_a_testar(profile) -> tuple:
	"""Zones of ``profile`` without a ``dE_p90`` whose rank test (:meth:`PuzzleProfile.zone_rank`) is ``a_testar``."""
	f = getattr(profile, "zone_rank", None)
	if not callable(f):
		return ()
	out = []
	for z, v in profile.zones().items():
		zr = f(z)
		if zr is not None and zr["estado"] == "a_testar" and v.get("dE_p90") is None:
			out.append(str(z))
	return tuple(out)


def _fmt(x, nd: int = 2) -> str:
	if x is None or (isinstance(x, float) and not math.isfinite(x)):
		return "—"
	return f"{x:.{nd}f}".replace(".", ",")


def wilson(k: int, n: int, z: float = 1.96):
	"""Wilson 95 % interval of ``k / n`` (``(nan, nan)`` if n = 0)."""
	if n == 0:
		return (float("nan"), float("nan"))
	p = k / n
	d = 1 + z * z / n
	c = (p + z * z / (2 * n)) / d
	h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
	return (max(0.0, c - h), min(1.0, c + h))


def zone_of(cell, profile=None) -> str:
	"""Row band of a cell (to slice reports; GT.md): céu / montanha-floresta / vale-aldeia / relva.

	With a ``profile`` whose ``image_zones`` have ``rows``, the zone of the profile (its ``rotulo``;
	``'?'`` for a row outside every zone); otherwise the fixed :data:`ZONES` (same labels for the Alpes)."""
	if cell is None:
		return "sem posição"
	if profile is not None and getattr(profile, "has_zone_rows", None) and profile.has_zone_rows():
		l, c = int(cell[0]), int(cell[1])
		z = profile.zone_of(l, c) if profile.in_grid(l, c) else None
		return profile.zone_label(z) if z is not None else "?"
	for name, a, b in ZONES:
		if a <= int(cell[0]) <= b:
			return name
	return "?"


def lab_of(rgb: np.ndarray) -> np.ndarray:
	"""uint8 RGB -> float32 Lab (L* 0..100, a*/b* centred), the E-fit conversion (``fit_eval.lab_of``)."""
	lab = cv2.cvtColor(np.ascontiguousarray(rgb, np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
	lab[..., 0] *= 100.0 / 255.0
	lab[..., 1:] -= 128.0
	return lab


def _area(p: np.ndarray) -> float:
	return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def eroded_sides(shape: Shape, d_mm: float):
	"""Sides of the silhouette eroded ``d_mm`` along the inward normal, aligned to the side indices of
	``shape`` (``fit_eval.shrink_sides``: the E-real offset of +0.48 mm, EREAL.md). None if the eroded
	contour has no 4 corners; ``d_mm <= 0`` returns the original sides."""
	if d_mm <= 0:
		return list(shape.sides)
	c = np.asarray(shape.c, float)
	cs = _smooth_closed(c, ERODE_SMOOTH_SIGMA)
	t = np.roll(cs, -1, 0) - np.roll(cs, 1, 0)
	t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
	nrm = np.stack([t[:, 1], -t[:, 0]], 1)
	a0 = abs(_area(c))
	cand = c + d_mm * nrm
	if abs(_area(cand)) > a0:
		cand = c - d_mm * nrm
	sh2 = analyse(cand, 1.0)                    # contour already in mm
	if not sh2.ok:
		return None
	k = corner_dist(shape, sh2)[1]
	return [sh2.sides[(i + k) % 4] for i in range(4)]


def _depth_px(alpha: np.ndarray) -> np.ndarray:
	a = np.pad((alpha > 0).astype(np.uint8), 1)
	return cv2.distanceTransform(a, cv2.DIST_L2, 5)[1:-1, 1:-1]


NEAR_TILE_PX = 16


def _nearest_index(P: np.ndarray, Q: np.ndarray) -> np.ndarray:
	"""Index of the point of ``Q`` nearest to each point of ``P`` (float32 ``(n, 2)``; the first one on a tie), the same as
	comparing every pair. 2026-12-22: the points of a tile of :data:`NEAR_TILE_PX` px only look at the points of ``Q`` that
	can be the nearest to something in it (no farther from the centre of the tile than the nearest one plus the diagonal);
	the strips of a piece take 15 ms instead of 0.3 s, and they are made for every new piece."""
	out = np.empty(len(P), np.int32)
	t = np.floor(P / NEAR_TILE_PX).astype(np.int64)
	t -= t.min(0)
	key = t[:, 0] * (int(t[:, 1].max()) + 1) + t[:, 1]
	order = np.argsort(key, kind="stable")
	cuts = np.flatnonzero(np.diff(key[order])) + 1
	for idx in np.split(order, cuts):
		p = P[idx]
		mid = p.mean(0)
		r = float(np.sqrt(((p - mid) ** 2).sum(1).max()))
		d = np.sqrt(((Q - mid) ** 2).sum(1))
		near = np.flatnonzero(d <= float(d.min()) + 2.0 * r + 1e-2)
		out[idx] = near[np.argmin(((p[:, None, :] - Q[None, near, :]) ** 2).sum(-1), 1)]
	return out


def side_strips(rgba: np.ndarray, shape: Shape, mmpp: float, origin_px) -> np.ndarray:
	"""``(4, N_STRIP, 3)`` Lab of the inner band (``BAND_MM``) of each side, ``N_STRIP`` points along the
	arc from ``T0`` to ``T1`` (median of the pixels within ``HALF_WIN`` of each point); NaN where fewer
	than 5 pixels. ``rgba``: the display crop (RGB order, alpha), ``origin_px``: its top-left in the scan.
	Pure part of :func:`piece_strips` (``fit_eval.piece_strips``)."""
	out = np.full((4, N_STRIP, 3), np.nan, np.float32)
	if shape is None or not shape.ok or rgba is None:
		return out
	origin = np.asarray(origin_px, float)
	alpha = rgba[..., 3] > 0
	depth = _depth_px(alpha) * mmpp
	band = alpha & (depth >= BAND_MM[0]) & (depth <= BAND_MM[1])
	ys, xs = np.nonzero(band)
	if len(xs) == 0:
		return out
	lab = lab_of(rgba[..., :3])[ys, xs]
	cpx = shape.c / mmpp - origin
	n = len(cpx)
	P = np.stack([xs, ys], 1).astype(np.float32)
	near = _nearest_index(P, cpx[::2].astype(np.float32)) * 2
	cor = list(shape.corners)
	for i in range(4):
		a, b = cor[i], cor[(i + 1) % 4]
		length = (b - a) % n
		if length <= 0:
			continue
		frac = ((near - a) % n) / float(length)
		inside = frac <= 1.0
		for k in range(N_STRIP):
			t = T0 + (T1 - T0) * k / (N_STRIP - 1)
			m = inside & (np.abs(frac - t) <= HALF_WIN)
			if m.sum() >= 5:
				out[i, k] = np.median(lab[m], 0)
	return out


def board_dirs(shape: Shape, theta_deg: float) -> Optional[dict]:
	"""``{'N': i, 'E': j, ...}``: the side index of ``shape`` facing each board direction when the piece
	is turned by ``theta_deg`` (image frame, y down); None unless the 4 sides map 1-to-1 within
	``SIDE_TOL_DEG`` (``tools/diagnostico/fit/gt.py``)."""
	if shape is None or not shape.ok or theta_deg is None:
		return None
	ctr = body_center_mm(shape)
	cx, cy, th, out = float(ctr[0]), float(ctr[1]), float(theta_deg), {}
	for i, s in enumerate(shape.sides):                # plain numbers: asked some 4000 times per ranking
		(x0, y0), (x1, y1) = s.p0_mm, s.p1_mm
		a = math.degrees(math.atan2(0.5 * (float(y0) + float(y1)) - cy, 0.5 * (float(x0) + float(x1)) - cx)) + th
		off = [abs((a - NORMAL_DEG[k] + 180.0) % 360.0 - 180.0) for k in DIRS]
		o = min(off)
		d = DIRS[off.index(o)]
		if o > SIDE_TOL_DEG or d in out:
			return None
		out[d] = i
	return out if len(out) == 4 else None


def side_orientation(dirs_by_piece: dict) -> dict:
	"""Orientation ``sigma`` of the side map: +1 if the side index grows N -> E -> S -> W, -1 if it
	decreases; **must be unanimous** over the given pieces (``{pid: board_dirs}``), else ``{'error'}``
	with the offenders (the invariant of M11_CRITERIOS §3: +1 in 603/603 placed pieces today)."""
	plus, minus, bad = [], [], []
	for pid, dr in dirs_by_piece.items():
		if not dr:
			continue
		k = (dr["E"] - dr["N"]) % 4
		(plus if k == 1 else minus if k == 3 else bad).append(pid)
	if bad:
		return {"error": f"mapa de lados não cíclico em {len(bad)} peça(s): {bad[:5]}", "n": len(plus) + len(minus) + len(bad)}
	if plus and minus:
		return {"error": f"orientação do mapa de lados não é única: +1 em {len(plus)}, -1 em {len(minus)} "
						 f"(ex. {minus[:3] if len(minus) <= len(plus) else plus[:3]})", "n_plus": len(plus), "n_minus": len(minus)}
	if not plus and not minus:
		return {"error": "sem peças colocadas com pose e 4 lados para fixar a orientação do mapa de lados", "n": 0}
	return {"sigma": 1 if plus else -1, "n": len(plus) + len(minus)}


@dataclass
class PoolArrays:
	"""Vectorised view of a candidate pool: per piece and side."""

	ids: list
	kind: np.ndarray        # (P, 4) '<U1'
	chord: np.ndarray       # (P, 4) mm
	negprof: np.ndarray     # (P, 4, N_SIDE, 2): _neg_inv(profile) (the mating side as the hole sees it)
	fadj: np.ndarray        # (P, 4) bool
	strips: np.ndarray      # (P, 4, N_STRIP, 3) Lab (NaN where missing)
	items: list = field(default_factory=list)
	mates: dict = field(default_factory=dict)          # kind -> the sides of that kind side by side (:meth:`sides_of`)
	memo: object = None                                # :class:`CostMemo` of the cache that made the pool (None = no memo)
	rows: object = None                                # (P,) row of each candidate in ``memo``
	pos: object = None                                 # {id: position}, made by :meth:`where`
	gen: int = 0                                       # the life of ``memo`` these rows belong to

	def where(self, ids) -> list:
		"""Positions of the pieces ``ids`` that are in the pool."""
		if self.pos is None:
			self.pos = {pid: i for i, pid in enumerate(self.ids)}
		return [self.pos[p] for p in ids if p in self.pos]

	def sides_of(self, kind: str) -> tuple:
		"""``(p, i, negprof, strips mirrored, chord, fadj)`` of every side of the pool of ``kind`` ('T' | 'B'), one row per
		side (made once)."""
		if kind not in self.mates:
			p, i = np.nonzero(self.kind == kind)
			self.mates[kind] = (p, i, self.negprof[p, i], np.ascontiguousarray(self.strips[p, i][:, ::-1]), self.chord[p, i],
								self.fadj[p, i])
		return self.mates[kind]


def pool_arrays(items: list) -> PoolArrays:
	P = len(items)
	kind = np.empty((P, 4), dtype="<U1")
	chord = np.zeros((P, 4))
	negprof = np.zeros((P, 4, N_SIDE, 2))
	fadj = np.zeros((P, 4), bool)
	strips = np.full((P, 4, N_STRIP, 3), np.nan, np.float32)
	for p, it in enumerate(items):
		fa = f_adjacent([s.kind for s in it.sides])
		for i, s in enumerate(it.sides):
			kind[p, i] = s.kind
			chord[p, i] = float(s.chord_mm)
			negprof[p, i] = _neg_inv(np.asarray(s.profile, float))
			fadj[p, i] = fa[i]
		if it.strips is not None:
			strips[p] = it.strips
	return PoolArrays([it.id for it in items], kind, chord, negprof, fadj, strips, list(items))


def _rms(d: np.ndarray) -> np.ndarray:
	"""Root of the mean squared distance of profiles: ``d`` is ``(..., N_SIDE, 2)`` differences."""
	return np.sqrt(np.mean(d[..., 0] ** 2 + d[..., 1] ** 2, -1))


def _seam(hs: HoleSide, negprof: np.ndarray, strips: np.ndarray, chord: np.ndarray) -> tuple:
	"""``(rms, dE)`` ``(P, 4)`` of ``hs`` against the sides of a pool, the slow part of :func:`side_costs`: nothing of the
	calibration but the erosion the sides were read with."""
	sa = hs.side
	rms = _rms(np.asarray(sa.profile, float)[None, None] - negprof) * (float(sa.chord_mm) + chord) / 2.0
	if hs.strip is None or np.isfinite(hs.strip).all(1).sum() < MIN_VALID:
		return rms, np.full(chord.shape, np.nan)
	d = hs.strip[None, None] - strips[:, :, ::-1]                                        # (P, 4, N_STRIP, 3), mirrored
	return rms, _nanmedian_last(np.linalg.norm(d, axis=-1))


class CostMemo:
	"""The :func:`_seam` of the sides around the holes against the pool, kept from one ranking to the next (2026-12-22). An
	answer of the user changes one piece of the pool and the holes next to it; every other pair of sides was measured
	again at each click (a third of the ranking). A row per piece ever in the pool, a new one when its sides or its strips
	are other objects (:class:`_Cache` returns the same ones while the piece does not change); shared by the threads of the
	server and by the speculative copies. The numbers are the ones of :func:`side_costs` (``tests/test_fit.py``)."""

	MAX_SIDES = 1500           # sides around the holes kept (some 60 kB each with 1000 pieces)

	def __init__(self):
		self.lock = threading.Lock()
		self._reset()

	def _reset(self) -> None:
		self.at = {}                 # piece -> (its sides, its strips, row)
		self.n = 0
		self.negprof = self.strips = self.chord = None
		self.sides = collections.OrderedDict()       # id(side) -> [side, strip, rms, dE]
		self.gen = getattr(self, "gen", 0) + 1

	def attach(self, pa: "PoolArrays") -> None:
		"""Give each candidate of ``pa`` its row (new rows for the new ones)."""
		with self.lock:
			if self.n > 2 * len(pa.ids) + 200:
				self._reset()                          # mostly pieces that left the pool
			rows, new = np.empty(len(pa.ids), int), []
			for i, it in enumerate(pa.items):
				e = self.at.get(it.id)
				if e is None or e[0] is not it.sides or e[1] is not it.strips:
					e = self.at[it.id] = (it.sides, it.strips, self.n)
					self.n += 1
					new.append(i)
				rows[i] = e[2]
			if new:
				add = pa.negprof[new], pa.strips[new], pa.chord[new]
				old = (self.negprof, self.strips, self.chord)
				self.negprof, self.strips, self.chord = add if old[0] is None else tuple(np.concatenate([a, b]) for a, b in zip(old, add))
			pa.memo, pa.rows, pa.gen = self, rows, self.gen

	def seam(self, hs: HoleSide, pa: "PoolArrays") -> tuple:
		""":func:`_seam` of ``hs`` against ``pa`` (attached): only the rows not measured yet."""
		with self.lock:
			if pa.gen != self.gen:
				return _seam(hs, pa.negprof, pa.strips, pa.chord)      # emptied by another ranking meanwhile
			k = id(hs.side)
			e = self.sides.get(k)
			if e is not None and (e[0] is not hs.side or not _same_strip(e[1], hs.strip)):
				e = None
			n0 = 0 if e is None else len(e[2])
			if n0 < self.n:
				rms, de = _seam(hs, self.negprof[n0:], self.strips[n0:], self.chord[n0:])
				if e is None:
					e = [hs.side, None if hs.strip is None else np.array(hs.strip), rms, de]
				else:
					e[2], e[3] = np.concatenate([e[2], rms]), np.concatenate([e[3], de])
				self.sides[k] = e
				while len(self.sides) > self.MAX_SIDES:
					self.sides.popitem(last=False)
			self.sides.move_to_end(k)
			return e[2][pa.rows], e[3][pa.rows]


def _same_strip(a, b) -> bool:
	return a is b or (a is not None and b is not None and np.array_equal(a, b, equal_nan=True))


def side_costs(hs: HoleSide, pool: PoolArrays, calib: FitCalibration, several: bool = False) -> dict:
	"""Cost of ``hs`` against every side of every candidate: ``(P, 4)`` arrays ``rms`` (mm), ``dl`` (mm),
	``dE``, ``pen`` (soft chord penalty), ``cost`` (inf where impossible: wrong kind, chord above the
	cut, no valid image). ``several``: the hole has two or more neighbours (:meth:`FitCalibration.shape_excess`)."""
	sa = hs.side
	rms, de = _seam(hs, pool.negprof, pool.strips, pool.chord) if pool.memo is None else pool.memo.seam(hs, pool)
	comp = ((pool.kind == "T") & (sa.kind == "B")) | ((pool.kind == "B") & (sa.kind == "T"))
	dl = np.abs(float(sa.chord_mm) - pool.chord)
	tol = np.where(pool.fadj | bool(hs.f_adj), calib.chord_f_adj_mm, calib.chord_normal_mm)
	pen = np.where(dl <= tol, 0.0, calib.soft_slope * (dl - tol))
	hard = np.zeros_like(comp) if calib.chord_cut is None else (dl > calib.chord_cut * tol)
	cost = rms / RMS_SCALE + de / DE_SCALE + pen + (calib.shape_excess(rms) if several else 0.0)
	cost = np.where(comp & ~hard & np.isfinite(cost), cost, np.inf)
	return {"rms": rms, "dl": dl, "dE": de, "pen": pen, "cost": cost, "comp": comp, "hard": hard}


def side_cost(hs: HoleSide, pool: PoolArrays, calib: FitCalibration) -> np.ndarray:
	"""The ``cost`` of :func:`side_costs` alone, the same numbers (``tests/test_fit.py``): only the pairs of sides that can
	mate are measured (half of them are not, before looking at them), for whoever needs every side against every side
	(:func:`src.encaixe.soltas.custos`: 16 million pairs in a pool of 1000 pieces)."""
	sa = hs.side
	out = np.full(pool.chord.shape, np.inf)
	if sa.kind not in ("T", "B") or hs.strip is None or np.isfinite(hs.strip).all(1).sum() < MIN_VALID:
		return out
	p, i, neg, strips, chord, fadj = pool.sides_of("B" if sa.kind == "T" else "T")
	dl = np.abs(float(sa.chord_mm) - chord)
	tol = np.where(fadj | bool(hs.f_adj), calib.chord_f_adj_mm, calib.chord_normal_mm)
	rms = _rms(np.asarray(sa.profile, float)[None] - neg) * (float(sa.chord_mm) + chord) / 2.0
	d = hs.strip[None] - strips
	de = _nanmedian_last(np.sqrt(d[..., 0] ** 2 + d[..., 1] ** 2 + d[..., 2] ** 2))
	cost = rms / RMS_SCALE + de / DE_SCALE + np.where(dl <= tol, 0.0, calib.soft_slope * (dl - tol))
	ok = np.isfinite(cost)
	if calib.chord_cut is not None:
		ok &= ~(dl > calib.chord_cut * tol)
	out[p, i] = np.where(ok, cost, np.inf)
	return out


def _nanmedian_last(x: np.ndarray, min_valid: int = MIN_VALID) -> np.ndarray:
	"""Median over the last axis ignoring NaN (same values as ``np.nanmedian``), NaN where fewer than ``min_valid``
	finite entries; a sort with NaN pushed to +inf, much faster than ``nanmedian`` on (P, 4, 12) blocks."""
	fin = np.isfinite(x)
	v = fin.sum(-1)
	d = np.sort(np.where(fin, x, np.inf), axis=-1)
	lo = np.maximum((v - 1) // 2, 0)
	hi = np.maximum(v // 2, 0)
	a = np.take_along_axis(d, lo[..., None], -1)[..., 0]
	b = np.take_along_axis(d, hi[..., None], -1)[..., 0]
	med = 0.5 * (a + b)
	return np.where(v >= min_valid, med, np.nan)


def _f_mask(hole: HoleQuery, pool: PoolArrays, sigma: int) -> np.ndarray:
	"""``(4, P)`` True where rotation ``r`` of candidate ``p`` puts an F exactly on the required directions."""
	P = len(pool.ids)
	ok = np.ones((4, P), bool)
	req = set(hole.f_required)
	for r in range(4):
		for d in DIRS:
			j = (sigma * DIR_IDX[d] + r) % 4
			is_f = pool.kind[:, j] == "F"
			ok[r] &= is_f if d in req else ~is_f
	return ok


def joint_costs(hole: HoleQuery, pool: PoolArrays, calib: FitCalibration, sigma: int = 1, rots=None):
	"""``J`` (P,), ``rot`` (P,), per-side cost dicts (list of m) for one hole against a pool.

	``J_r = mean_k C_k[:, (sigma * dir_k + r) % 4]`` and ``J = min_r J_r`` (RESULTADOS.md §11.3); with
	``calib.f_rule`` the rotations that violate the required F sides are infinite; ``rots`` (P,): the only rotation of each
	piece that counts (the one its picture has in this cell, 2026-12-22), -1 = any."""
	if sigma not in (1, -1):
		raise ValueError(f"sigma inválido {sigma!r}: a orientação do mapa de lados tem de ser +1 ou -1")
	per = [side_costs(hs, pool, calib, len(hole.sides) > 1) for hs in hole.sides]
	P = len(pool.ids)
	xs = np.array([(sigma * DIR_IDX[hs.direction]) % 4 for hs in hole.sides])
	best, arg = np.full(P, np.inf), np.zeros(P, int)
	fmask = _f_mask(hole, pool, sigma) if calib.f_rule else np.ones((4, P), bool)
	for r in range(4):
		Jr = np.mean(np.stack([per[k]["cost"][:, (xs[k] + r) % 4] for k in range(len(per))]), 0)
		Jr = np.where(fmask[r] & ((rots < 0) | (rots == r)) if rots is not None else fmask[r], Jr, np.inf)
		upd = Jr < best
		best, arg = np.where(upd, Jr, best), np.where(upd, r, arg)
	return best, arg, per, xs


def theta_for(hole: HoleQuery, item: FitItem, rot: int, sigma: int = 1) -> Optional[float]:
	"""Board pose (deg, image frame, as ``theta_deg`` of the log) of the candidate in rotation ``rot``:
	circular mean over the neighbours of ``NORMAL_DEG[dir_k] - angle(side (sigma*dir_k + rot) % 4)``."""
	sh = item.shape
	if sh is None or not sh.ok:
		return None
	ctr = body_center_mm(sh)
	z = 0j
	for hs in hole.sides:
		j = (sigma * DIR_IDX[hs.direction] + rot) % 4
		s = sh.sides[j]
		v = 0.5 * (np.asarray(s.p0_mm) + np.asarray(s.p1_mm)) - ctr
		a = float(np.degrees(np.arctan2(v[1], v[0])))
		z += np.exp(1j * np.radians(NORMAL_DEG[hs.direction] - a))
	if z == 0:
		return None
	return float(wrap_deg(np.degrees(np.angle(z))))


def confidence(m: int, d1, d2, calib: FitCalibration) -> str:
	"""Fixed rule (M11_CRITERIOS §3): ``alta`` iff m >= 2, d1 <= t_abs and d2/d1 >= margin_min;
	``media`` iff d1 <= t_abs and (m = 1 with margin >= margin_min, or m >= 2 with margin below);
	``sem`` otherwise (no finite d1, d1 > t_abs, no second finite candidate, or m = 1 with a low margin)."""
	if d1 is None or not np.isfinite(d1):
		return "sem"
	if calib.t_abs is not None and d1 > calib.t_abs:
		return "sem"
	if d2 is None or not np.isfinite(d2):
		return "sem"
	margin = d2 / max(d1, MIN_D1)
	if margin >= calib.margin_min:
		return "alta" if m >= 2 else "media"
	return "media" if m >= 2 else "sem"


def zone_rank_check(project, r: dict, cell) -> Optional[dict]:
	"""The rank test (:func:`src.imagem.imagerank.rank_test`) of the rank-1 candidate of hole result ``r`` at ``cell`` in its pose
	(``theta_deg``); None when the cell's zone has no rank test, the profile no zones, or ``r`` no candidate."""
	prof = getattr(project, "profile", None)
	f = getattr(prof, "zone_rank", None)
	if prof is None or not callable(f) or not prof.has_zone_rows():
		return None
	try:
		z = prof.zone_of(int(cell[0]), int(cell[1]))
	except (ValueError, TypeError):
		return None
	if z is None or f(z) is None:
		return None
	cands = r.get("candidates") or []
	if "error" in r or not cands:
		return None
	c0 = cands[0]
	from src.imagem import imagerank
	art = _cell_art(project)
	try:
		rgba, sh = project.crop_rgba(c0["id"]), project.shape(c0["id"])
	except Exception:  # noqa: BLE001 - no crop: the test fails (never a card on no evidence)
		rgba, sh = None, None
	if art is None:
		zr = f(z)
		return {"zona": z, "q": zr["q"], "estado": zr["estado"], "pct": float("nan"), "n": 0, "passa": False,
				"blur_px": zr.get("blur_px")}
	from src.imagem import localizar
	pid = c0["id"]
	out = imagerank.rank_test(rgba, sh, c0.get("theta_deg"), cell, profile=prof, art=art, mm_per_px=project.piece_mm_per_px(pid), pid=pid,
							  scores=lambda: localizar.score_maps(project, art).get(project, [pid], art, write=False, limit=0).get(pid))
	if out is not None:
		out["peca"] = c0["id"]
	return out


def project_zone_label(project, z) -> str:
	f = getattr(project.profile, "zone_label", None)
	return str(f(z) if callable(f) else z)


def zone_rank_report(project, events: Optional[list] = None) -> dict:
	"""Table answers of the cards :data:`REGRA_ZONA` per zone (the calibration of ronda 2026-12-06): ``{zone: {'acertos',
	'falhas', 'total', 'ic95', 'estado', 'veredicto'}}``; ``veredicto``: ``'calibrar'`` (n >= ZONA_CAL_N and Wilson lower
	>= ZONA_CAL_LO), ``'desligar'`` (n >= ZONA_CAL_N and Wilson lower < ZONA_OFF_LO), else ``'continuar'``. Undone
	decisions do not count."""
	from src.projeto.state import undone_decisions
	prof = project.profile
	evs = project.events() if events is None else events
	gone = undone_decisions(evs)
	per = {}
	for i, e in enumerate(evs):
		if i in gone or not _rule_decision(e, REGRA_ZONA):
			continue
		try:
			z = prof.zone_of(int(e["cell"][0]), int(e["cell"][1]))
		except (KeyError, ValueError, TypeError):
			continue
		d = per.setdefault(z, [0, 0])
		d[0 if e["action"] == "hole_confirmed" else 1] += 1
	out = {}
	zones = set(per) | {z for z in prof.zones() if prof.zone_rank(z) is not None}
	for z in sorted(zones, key=str):
		ok, bad = per.get(z, (0, 0))
		n = ok + bad
		lo, hi = wilson(ok, n)
		zr = prof.zone_rank(z)
		ver = "continuar"
		if n >= ZONA_CAL_N:
			ver = "calibrar" if lo >= ZONA_CAL_LO else ("desligar" if lo < ZONA_OFF_LO else "continuar")
		out[z] = {"acertos": ok, "falhas": bad, "total": n, "ic95": ([lo, hi] if n else None),
				  "estado": (zr["estado"] if zr else None), "veredicto": ver}
	return out


def zone_gate(project, r: dict, cell, zok: bool, check=None) -> dict:
	"""The zone condition of the hole rules other than ``alta`` (in place, returns ``r``): where the image decides
	(``zok``, :func:`uma_zone_ok`) nothing changes; elsewhere a rule is dropped (the behaviour before 2026-12-06) unless the
	zone has a rank test and the rank-1 candidate passes it (``check``, default :func:`zone_rank_check`): in a zone
	``a_testar`` the card becomes :data:`REGRA_ZONA` (``regra_base`` keeps the rule it replaced), in a ``calibrada`` one the
	rule stays. ``imagem_rank`` records the test whenever it ran."""
	check = check or zone_rank_check
	if r.get("sugestao") not in (None, REGRA_ALTA) and not zok:
		rk = check(project, r, cell)
		if rk is not None and rk["passa"]:
			r["imagem_rank"] = rk
			txt = (f"imagem por posto: a 1.ª fica melhor aqui do que em {_fmt(100 * (1 - rk['pct']), 0)} % das células "
				   f"da zona {project.profile.zone_label(rk['zona'])} (limite {_fmt(100 * (1 - rk['q']), 0)} %)")
			if rk["estado"] == "a_testar":
				r["regra_base"], r["sugestao"] = r["sugestao"], REGRA_ZONA
				r["reasons"].append(txt + f": zona a testar, cartão «{TESTAR_LABELS[REGRA_ZONA]}»")
			else:
				r["reasons"].append(txt + ": zona calibrada")
		else:
			why = "nesta zona a imagem ainda não decide (sem dE_p90 calibrado)"
			if rk is not None:
				r["imagem_rank"] = rk
				why = (f"a imagem não confirma (posto {_fmt(100 * rk['pct'], 0)} % das células da zona, limite "
					   f"{_fmt(100 * rk['q'], 0)} %)")
			r["reasons"].append(("1 vizinha" if r["sugestao"] == REGRA_UMA_VIZINHA else "a testar") + f": {why}: não é sugerida")
			r["sugestao"] = None
	return r


def uma_zone_ok(profile, cell) -> bool:
	"""The ``uma_vizinha`` rule only where the image decides: in a profile with row zones, a zone with a calibrated
	``dE_p90`` (the same condition that lets a twin be ``aceite``, src/encaixe/twin.py; in the Alpes only the sky). Visual check
	of 2026-11-30: the 3 suggestions outside the sky (grass, valley, mountain) had pieces of the wrong colour for the cell
	in at least one case. A profile without zones: everywhere."""
	if profile is None or not getattr(profile, "has_zone_rows", None) or not profile.has_zone_rows():
		return True
	try:
		z = profile.zone_of(int(cell[0]), int(cell[1]))
	except (ValueError, TypeError):
		return False
	return z is not None and (profile.zones().get(z) or {}).get("dE_p90") is not None


def testar_band(m: int, d1, d2, calib: FitCalibration) -> Optional[str]:
	"""The band of the level «a testar» (:data:`TESTAR_RULES`) of a hole whose rank-1 is NOT shown by ``alta`` /
	``uma_vizinha``: d1 <= a calibrated ``t_abs`` and a finite 2nd candidate, then by m and the margin d2/d1 against
	``calib.testar_cuts`` (bands of privado/prompts/2026-12-01-nivel-a-testar.md); None outside every band (no ``t_abs``, d1
	above it, no 2nd candidate, m = 1 below the low cut or without ``margin_one``, or a margin that ``alta`` /
	``uma_vizinha`` already shows). Bands turned off (``calib.testar_off``) are returned too: :func:`suggestion_rule`
	drops them."""
	if calib.t_abs is None or d1 is None or not np.isfinite(d1) or d1 > calib.t_abs or d2 is None or not np.isfinite(d2):
		return None
	mg = d2 / max(d1, MIN_D1)
	hi, lo = calib.testar_cuts
	if m >= 2:
		if mg >= calib.margin_min:
			return None
		if mg >= hi:
			return "testar_2a"
		if m >= 3:
			return "testar_3"
		return "testar_2b" if mg >= lo else "testar_2c"
	if m == 1 and calib.margin_one is not None and mg < calib.margin_one:
		return "testar_1a" if mg >= hi else ("testar_1b" if mg >= lo else None)
	return None


def suggestion_rule(m: int, d1, d2, calib: FitCalibration) -> Optional[str]:
	"""The rule that would put this hole's rank-1 candidate on screen: ``'alta'`` (:func:`confidence` ``alta``),
	``'uma_vizinha'`` (m = 1, d1 <= t_abs, a finite 2nd candidate and d2/d1 >= ``calib.margin_one``; never with
	``margin_one`` None nor without a calibrated ``t_abs``: one side alone is never shown uncalibrated), a band of the level
	«a testar» that is on (:func:`testar_band`, ronda 2026-12-01) or None (shown nowhere but the hole list). The zone
	condition (:func:`uma_zone_ok`, for every rule but ``alta``) is applied by :func:`rank_all`."""
	if confidence(m, d1, d2, calib) == "alta":
		return REGRA_ALTA
	if m == 1 and calib.margin_one is not None and d1 is not None and np.isfinite(d1) and d2 is not None and np.isfinite(d2) 			and calib.t_abs is not None and d1 <= calib.t_abs and d2 / max(d1, MIN_D1) >= calib.margin_one:
		return REGRA_UMA_VIZINHA
	band = testar_band(m, d1, d2, calib)
	return band if band is not None and band not in calib.testar_off else None


def fim_band(m: int, d1, d2, calib: FitCalibration) -> Optional[float]:
	"""The measured precision of the (m, margin) cell of :data:`FIM_FAIXAS` this hole falls in (rule ``fim_zona``), else None:
	needs a calibrated ``t_abs``, d1 <= t_abs and a finite 2nd candidate (the conditions of the measurement). The zone and
	«shown by no other rule» conditions are applied by :func:`rank_all`."""
	if calib.t_abs is None or d1 is None or not np.isfinite(d1) or d1 > calib.t_abs or d2 is None or not np.isfinite(d2):
		return None
	mg = d2 / max(d1, MIN_D1)
	for fid, (fm, lo, hi, prec) in zip(FIM_FAIXA_IDS, FIM_FAIXAS):
		if m == fm and lo <= mg < hi:
			return None if fid in calib.fim_faixas_off else prec
	return None


def fim_zone_ok(profile, cell, calib: FitCalibration) -> bool:
	"""The rule ``fim_zona`` may show a card at ``cell``: its zone is one the user declared fully scanned
	(``calib.fim_zonas``) and the image decides there (:func:`uma_zone_ok`: the measurement was in such a zone)."""
	if not calib.fim_zonas or REGRA_FIM in calib.testar_off or profile is None:
		return False
	if not getattr(profile, "has_zone_rows", None) or not profile.has_zone_rows():
		return False
	try:
		z = profile.zone_of(int(cell[0]), int(cell[1]))
	except (ValueError, TypeError):
		return False
	return z in calib.fim_zonas and uma_zone_ok(profile, cell)


def zone_calib(profile, calib: FitCalibration, cell, m: int) -> FitCalibration:
	"""``calib`` with the absolute limit of the zone of ``cell`` for ``m`` neighbours (``molde_t_abs`` / ``molde_t_abs_1`` in
	``image_zones``, :meth:`src.projeto.profile.PuzzleProfile.zone_mould`): the foliage changes more across a cut than the sky, so the
	limit of the sky threw away 4 right pieces in 10 there. Only with the learned cut (the costs the limits were measured
	on) and in a zone where the picture keeps the pieces of other places out (``loc_razao``)."""
	f = getattr(profile, "zone_mould", None)
	if calib.t_abs is None or not calib.forma or not callable(f):
		return calib
	try:
		lim = f(profile.zone_of(int(cell[0]), int(cell[1])))
	except (ValueError, TypeError):
		return calib
	t = None if lim is None else (lim["t_abs"] if m >= 2 else lim["t_abs_1"])
	return calib if t is None else dc_replace(calib, t_abs=float(t))


def rule_enabled(calib: FitCalibration, regra: str) -> bool:
	"""A rule of :data:`TESTAR_RULES` that exists only with its switch: ``fim_zona`` with a zone in ``fim_de_zona``,
	``resgate_cordas`` with ``resgate_cordas``; every other rule always (its bands are turned off by ``testar_off``)."""
	if regra == REGRA_FIM:
		return bool(calib.fim_zonas)
	if regra == REGRA_RESGATE:
		return bool(calib.resgate_cordas)
	if regra == REGRA_ZONA:
		return bool(calib.zonas_rank)
	return True


_PLACE_ACTIONS = ("placed", "section_anchored")
_STEPS4 = ((-1, 0), (1, 0), (0, -1), (0, 1))


def _placed_cells(ev: dict) -> list:
	"""``[(piece, cell)]`` a placing event puts on the board (``placed``, ``section_anchored``)."""
	if ev.get("action") == "placed":
		return [(ev.get("piece"), tuple(ev["cell"]))] if ev.get("cell") is not None else []
	return [(pl.get("piece"), tuple(pl["cell"])) for pl in ev.get("placements") or [] if pl.get("cell") is not None]


def rejection_history(events: list) -> dict:
	"""One pass over the log (pure) for the place pause (C) and the expiring rejection (D), ronda 2026-12-03:

	* ``rej``: ``{cell: [{i, piece, origin, m0, top3}]}`` the standing ``hole_rejected`` (any origin; a
	  ``rejection_undone`` of the same piece, cell and origin takes back the last one, as :func:`src.projeto.state.undone_decisions`),
	  ``m0`` = the placed 4-neighbours of the cell right before the rejection (board occupancy from the placing / removing
	  events), ``top3`` = the event's field (None on the events before 2026-12-03);
	* ``gain``: ``{cell: i}`` the last event that put a piece on a 4-neighbour of the cell (its last new neighbour);
	* ``added``: indices of ``piece_added`` (a new piece in the pool); ``placed``: ``{piece: [(i, cell)]}``;
	* ``occ``: the occupied cells at the end; ``m``: ``{cell: placed 4-neighbours at the end}`` is :func:`_occ_m`."""
	stacks: dict = {}
	gain: dict = {}
	added: list = []
	placed: dict = {}
	occ: set = set()
	for i, ev in enumerate(events):
		a = ev.get("action")
		if a in _PLACE_ACTIONS:
			for pid, cell in _placed_cells(ev):
				occ.add(cell)
				placed.setdefault(pid, []).append((i, cell))
				for dl, dc in _STEPS4:
					gain[(cell[0] + dl, cell[1] + dc)] = i
		elif a == "unplaced" and ev.get("cell") is not None:
			occ.discard(tuple(ev["cell"]))
		elif a == "section_unanchored":
			for pl in ev.get("placements") or []:
				if pl.get("cell") is not None:
					occ.discard(tuple(pl["cell"]))
		elif a == "piece_added":
			added.append(i)
		elif a == "hole_rejected" and ev.get("cell") is not None:
			cell = tuple(ev["cell"])
			m0 = sum(1 for dl, dc in _STEPS4 if (cell[0] + dl, cell[1] + dc) in occ)
			top = ev.get("top3")
			stacks.setdefault((ev.get("piece"), cell, ev.get("origin")), []).append(
				{"i": i, "piece": ev.get("piece"), "origin": ev.get("origin"), "m0": m0, "top3": (list(top) if top else None)})
		elif a == "rejection_undone":
			ks = stacks.get((ev.get("piece"), tuple(ev["cell"]) if ev.get("cell") is not None else None, ev.get("origin")))
			if ks:
				ks.pop()
	rej: dict = {}
	for (_pid, cell, _o), ks in stacks.items():
		for r in ks:
			rej.setdefault(cell, []).append(r)
	for v in rej.values():
		v.sort(key=lambda r: r["i"])
	return {"rej": rej, "gain": gain, "added": added, "placed": placed, "occ": occ}


def _occ_m(hist: dict, cell) -> int:
	return sum(1 for dl, dc in _STEPS4 if (cell[0] + dl, cell[1] + dc) in hist["occ"])


def place_pause(hist: dict, cell, top3_of=None) -> Optional[dict]:
	"""C (R4 with «pool mudou», criterion C4b): the hole ``cell`` is paused when it has >= :data:`PAUSA_LUGAR_MIN`
	standing rejections (``hist`` of :func:`rejection_history`) after its last new neighbour, unless after the last of
	them a piece entered the pool (``piece_added``) or one of the 3 first candidates of the hole at that rejection was
	placed in another cell (the event's ``top3``, else ``top3_of(i, cell)``, e.g. :func:`previsoes_top3`; without either
	only the first exit). Returns ``{recusas, ultima_recusa_i, vizinha_i}`` or None."""
	cell = tuple(cell)
	g = hist["gain"].get(cell, -1)
	rs = [r for r in hist["rej"].get(cell, []) if r["i"] > g]
	if len(rs) < PAUSA_LUGAR_MIN:
		return None
	last = rs[-1]
	i = last["i"]
	if hist["added"] and hist["added"][-1] > i:
		return None
	top = last["top3"]
	if top is None and top3_of is not None:
		top = top3_of(i, cell)
	for pid in top or ():
		if any(j > i and c != cell for j, c in hist["placed"].get(pid, ())):
			return None
	return {"recusas": len(rs), "ultima_recusa_i": i, "vizinha_i": (g if g >= 0 else None)}


def expirable(hist: dict, cell) -> list:
	"""D (R5): the pieces whose rejection at ``cell`` may expire now: exactly one standing rejection of that piece there
	(a second one means «never again»), made with ``m0`` placed neighbours, and the cell has more now. The caller ranks
	the hole with that piece back in and shows it only if it is the rank-1 with rule ``alta`` / ``uma_vizinha``."""
	cell = tuple(cell)
	by: dict = {}
	for r in hist["rej"].get(cell, []):
		by.setdefault(r["piece"], []).append(r)
	m_now = _occ_m(hist, cell)
	return sorted(pid for pid, rs in by.items() if len(rs) == 1 and m_now > rs[0]["m0"])


_PREV_TOP3: dict = {}


def previsoes_top3(project):
	"""``top3_of(i, cell)`` for :func:`place_pause` on the rejections logged before the ``top3`` field (2026-12-03): the 3
	first candidates of ``cell`` in the last state of the predictions log (``previsoes.jsonl``, :mod:`src.encaixe.previsoes`) with
	``log_n <= i``, or None. Read once per process and file on the first question (past states never change)."""
	from src.encaixe import previsoes as PV
	fp = PV.prev_path(project)

	def top3_of(i, cell):
		key = os.path.abspath(fp)
		st = _PREV_TOP3.get(key)
		if st is None:
			st = []
			try:
				for s in PV.read_states(fp):
					st.append((int(s["log_n"]), {tuple(c): [x.get("id") for x in (r.get("top") or [])[:3]] for c, r in s["buracos"].items()}))
			except OSError:
				st = []
			st.sort(key=lambda x: x[0])
			_PREV_TOP3[key] = st
		ks = [n for n, _b in st]
		k = bisect.bisect_right(ks, int(i)) - 1
		if k < 0:
			return None
		return st[k][1].get(tuple(cell))
	return top3_of


def absent_hint(m: int, d1, calib: FitCalibration, zone_ok: bool = True, picture: bool = False) -> bool:
	"""The place panel says «A peça deste lugar provavelmente ainda não foi digitalizada» (ronda 2026-12-01, A(3)): a hole
	in a zone where the image decides (``zone_ok``, :func:`uma_zone_ok`) with m >= :data:`AUSENTE_MIN_M` mounted neighbours
	whose best candidate is above a calibrated ``t_abs`` (or there is none). Criterion measured in the leave-one-out of the
	placed sky pieces (privado/prompts/2026-12-01-nivel-a-testar.md): with the piece in the pool, d1 > t_abs only rarely
	from that m on. ``picture``: the pictures filtered this hole (:func:`src.imagem.localizar.misfits`) and the user rejected
	nobody here; there no candidate at all says it (2026-12-22: 0 of 3446 with the piece in the pool, 1 in 3 with one
	neighbour and 2 in 3 with two without it), and a cost above ``t_abs`` does not (434 of them)."""
	if picture and m >= AUSENTE_MIN_M and (d1 is None or not np.isfinite(d1)):
		return True
	if not zone_ok or calib.t_abs is None or m < AUSENTE_MIN_M:
		return False
	return d1 is None or not np.isfinite(d1) or d1 > calib.t_abs


def rotation_alt(hole: HoleQuery, pa: PoolArrays, per: list, xs, i: int, calib: FitCalibration, sigma: int = 1):
	"""The 4 rotation costs of candidate ``i`` (the ``J_r`` of :func:`joint_costs`, F rule included) -> ``(r_best, J_best,
	r_alt, J_alt)``: the best rotation and the 2nd best one of the SAME piece (``J_alt`` inf when no other rotation is
	finite). D of ronda 2026-12-01 tarde: with one neighbour two T/B sides of a piece can both fit (P0955, R0038)."""
	fm = _f_mask(hole, pa, sigma)[:, i] if calib.f_rule else np.ones(4, bool)
	Jr = np.array([np.mean([per[k]["cost"][i, (xs[k] + r) % 4] for k in range(len(per))]) for r in range(4)], float)
	Jr = np.where(fm, Jr, np.inf)
	o = np.argsort(Jr, kind="stable")
	return int(o[0]), float(Jr[o[0]]), int(o[1]), float(Jr[o[1]])


def rot_ambiguous(m: int, margem_rot) -> bool:
	"""Rotation ambiguity (D, R1): one neighbour and the 2nd best rotation of the same piece costs < ``MROT_AMBIGUA`` x the
	best (``margem_rot`` None = no other finite rotation)."""
	return bool(m == 1 and margem_rot is not None and margem_rot < MROT_AMBIGUA)


def _cell_art(project):
	"""The project's :class:`src.imagem.locate.CellArt`, or None when it cannot be loaded. The same object the queries read
	(:func:`src.encaixe.query._cached_art`; until 2026-12-22 this was a second copy, with its own colours and margins: 200 MB)."""
	from src.encaixe.query import _cached_art
	try:
		return _cached_art(project.profile)
	except Exception:  # noqa: BLE001 - no art: the order stays the shape's
		return None


_ORIENT_MEMO: "collections.OrderedDict" = collections.OrderedDict()   # (project, piece, cell, theta, crop / edge / shape, art, mm/px) -> dE
ORIENT_MEMO_N = 4096


def _orient_de(project, pid: str, rgba, sh, theta: float, l: int, c: int, art, mmpp: float) -> float:
	"""``de_cell(render_item(...))['dE']`` of :func:`orient_by_image`, memoised across ranking passes (2026-12-15: the
	same ambiguous candidates were drawn again at every pass, ~0,85 s of the ~2,2 s ranking). Key = everything the
	value is made of: the piece's display assets (:func:`src.desenho.render.piece_asset_sig`: bbox, crop file, painted edge),
	the generation of its index shape, theta, the cell, the art object and mm/px."""
	from src.desenho import render as R
	from src.imagem.locate import de_cell, render_item
	key = (os.path.abspath(project.path), pid, int(l), int(c), float(theta), R.piece_asset_sig(project, pid),
		   getattr(project, "_shape_gen", {}).get(pid, 0), id(art), float(mmpp))
	v = _ORIENT_MEMO.get(key)
	if v is not None and v[0] is art:
		_ORIENT_MEMO.move_to_end(key)
		return v[1]
	d = float(de_cell(render_item(rgba, sh, theta, art, mmpp), l, c, art)["dE"])
	_ORIENT_MEMO[key] = (art, d)
	while len(_ORIENT_MEMO) > ORIENT_MEMO_N:
		_ORIENT_MEMO.popitem(last=False)
	return d


def orient_by_image(project, holes: list, art=None) -> int:
	"""Order the two orientations of every ambiguous candidate (``rot_ambigua``) by the image (see
	:data:`ROT_IMG_DELTA`): ``orient_dE`` = [dE first, dE alternative] after the order, ``orient_imagem`` =
	``'trocada'`` (the image put the alternative first: ``theta_deg``/``theta_alt``, ``rot``/``rot_alt`` and
	``J``-of-the-orientation swapped; ``J`` itself, the ranking cost, is kept), ``'mantida'`` or ``'indecisa'`` (no art,
	no crop, or a difference below the threshold). ``per_side`` keeps the shape's best rotation. Returns how many
	were swapped. Changes ``holes`` in place; only ambiguous candidates of rank <= :data:`ORIENT_TOP` are touched."""
	from src.imagem.locate import de_cell, render_item
	amb = [(h, c) for h in holes for c in (h.get("candidates") or []) if c.get("rot_ambigua") and (c.get("rank") or 99) <= ORIENT_TOP
		   and c.get("theta_deg") is not None and c.get("theta_alt") is not None]
	if not amb:
		return 0
	art = art if art is not None else _cell_art(project)
	n = 0
	for h, c in amb:
		c["orient_imagem"] = "indecisa"
		if art is None:
			continue
		try:
			rgba, sh = project.crop_rgba(c["id"]), project.shape(c["id"])
		except Exception:  # noqa: BLE001
			rgba, sh = None, None
		l, cc = h["cell"]
		if rgba is None or sh is None or not art.has_art(l, cc):
			continue
		mmpp = project.piece_mm_per_px(c["id"])
		d0 = _orient_de(project, c["id"], rgba, sh, c["theta_deg"], l, cc, art, mmpp)
		d1 = _orient_de(project, c["id"], rgba, sh, c["theta_alt"], l, cc, art, mmpp)
		if not (np.isfinite(d0) and np.isfinite(d1)):
			continue
		if d1 + ROT_IMG_DELTA <= d0:
			c["theta_deg"], c["theta_alt"] = c["theta_alt"], c["theta_deg"]
			c["rot"], c["rot_alt"] = c["rot_alt"], c["rot"]
			c["J_orient"], c["J_alt"] = c["J_alt"], c.get("J_orient", c["J"])
			c["orient_dE"], c["orient_imagem"] = [d1, d0], "trocada"
			n += 1
			if c.get("rank") == 1:
				h.setdefault("reasons", []).append(f"orientação pela imagem: a 2.ª rotação da forma fica mais parecida com a arte "
													f"(ΔE {_fmt(d1)} contra {_fmt(d0)}): passa a ser a 1.ª")
		else:
			c["orient_dE"] = [d0, d1]
			c["orient_imagem"] = "mantida" if d0 + ROT_IMG_DELTA <= d1 else "indecisa"
	return n


def rank_hole(hole: HoleQuery, pool, *, calib: FitCalibration, sigma: int = 1, top: int = 3, exclude=(), exclude_image=(), rot_image=None) -> dict:
	"""Rank the pool for one hole.

	Returns ``{'cell', 'm', 'n_pool', 'n_finite', 'd1', 'd2', 'margin', 'confidence', 'sugestao', 'candidates':
	[{id, lote, n_no_lote, J, rot, theta_deg, per_side: [{direction, piece, rms, dl, dE, pen, cost}],
	rank}], 'ranking': [{id, J, rot}] (all finite, best first), 'reasons': [str], 'version', 'calib'}``
	or ``{'error': str}``. ``pool``: a list of :class:`FitItem` or a :class:`PoolArrays`. ``exclude``:
	piece ids never proposed for this cell (rejected pairs); ``exclude_image``: the ones whose picture belongs to another
	place (:func:`src.imagem.localizar.misfits`), out of the ranking too and told apart in the reasons; ``rot_image``: the rotation
	``r`` of each piece of the pool that its picture allows in this cell (:func:`joint_costs` ``rots``)."""
	if hole.m < 1:
		return {"error": f"célula {tuple(hole.cell)} sem vizinhas montadas"}
	if sigma not in (1, -1):
		return {"error": f"orientação do mapa de lados inválida: {sigma!r}"}
	pa = pool if isinstance(pool, PoolArrays) else pool_arrays(list(pool))
	if not pa.ids:
		return {"error": "pool vazio"}
	J, rot, per, xs = joint_costs(hole, pa, calib, sigma, rot_image)
	ex = set(exclude or ())
	n_img = int(np.isfinite(J[pa.where(set(exclude_image) - ex)]).sum()) if exclude_image else 0
	if ex or exclude_image:
		J[pa.where(ex | set(exclude_image))] = np.inf
	order = [int(i) for i in np.argsort(J, kind="stable") if np.isfinite(J[i])]
	d1 = float(J[order[0]]) if order else None
	d2 = float(J[order[1]]) if len(order) > 1 else None
	alone = bool(n_img and d1 is not None and d2 is None)
	if alone:
		# every rival was put aside by its picture: nothing is left to compare with, which is the best margin there is
		d2 = ALONE_MARGIN * max(d1, MIN_D1)
	margin = (d2 / max(d1, MIN_D1)) if (d1 is not None and d2 is not None) else None
	conf = confidence(hole.m, d1, d2, calib)
	cands = []
	for rk, i in enumerate(order[:top], start=1):
		it = pa.items[i] if pa.items else None
		r = int(rot[i])
		ps = []
		for k, hs in enumerate(hole.sides):
			j = (xs[k] + r) % 4
			c = per[k]
			ps.append({"direction": hs.direction, "piece": hs.piece_id, "side": int(j),
					   "rms": float(c["rms"][i, j]), "dl": float(c["dl"][i, j]),
					   "dE": (None if not np.isfinite(c["dE"][i, j]) else float(c["dE"][i, j])),
					   "pen": float(c["pen"][i, j]), "cost": float(c["cost"][i, j])})
		_rb, jb, ra, ja = rotation_alt(hole, pa, per, xs, i, calib, sigma)
		mrot = (ja / max(jb, MIN_D1)) if np.isfinite(ja) and np.isfinite(jb) else None
		if rot_image is not None and rot_image[i] >= 0:
			mrot = None                          # the picture says which way round: nothing to ask the user
		cands.append({"id": pa.ids[i], "lote": getattr(it, "lote", None), "n_no_lote": getattr(it, "n_no_lote", None),
					  "scan_id": getattr(it, "scan_id", None), "J": float(J[i]), "rot": r,
					  "theta_deg": (theta_for(hole, it, r, sigma) if it is not None else None), "per_side": ps, "rank": rk,
					  "rot_alt": (ra if mrot is not None else None), "J_alt": (ja if mrot is not None else None), "margem_rot": mrot,
					  "theta_alt": (theta_for(hole, it, ra, sigma) if (it is not None and mrot is not None) else None),
					  "rot_ambigua": rot_ambiguous(hole.m, mrot)})
	reasons = [f"{hole.m} vizinha(s): " + ", ".join(f"{hs.direction} {hs.piece_id}" for hs in hole.sides)
			   + f"; {len(pa.ids)} candidatas, {len(order)} com custo finito"
			   + (f", {len(ex)} excluídas (rejeitadas)" if ex else "")
			   + (f", {n_img} afastadas porque a imagem é claramente de outro sítio livre" if n_img else "")]
	if d1 is None:
		reasons.append("nenhuma candidata passa tipo / cordas / lados F / imagem")
	else:
		reasons.append(f"melhor {pa.ids[order[0]]}: custo {_fmt(d1)}" + (", sem rival: a imagem afastou todas as outras" if alone else f", margem {_fmt(margin)} para a 2.ª" if margin is not None else ", sem 2.ª candidata finita (margem indefinida)"))
		if calib.t_abs is not None:
			reasons.append(f"custo {'<=' if d1 <= calib.t_abs else '>'} limiar absoluto {_fmt(calib.t_abs)}" + ("" if d1 <= calib.t_abs else ": rejeitada"))
		else:
			reasons.append("sem limiar absoluto calibrado: a rejeição só pela margem")
	if hole.m == 1:
		reasons.append("só uma vizinha: confiança baixa (nunca «alta»)")
	reasons.append({"alta": "confiança alta", "media": "confiança média", "sem": "sem candidata fiável"}[conf]
				   + (f" (margem {_fmt(margin)} {'>=' if margin is not None and margin >= calib.margin_min else '<'} {_fmt(calib.margin_min, 1)})"
					  if margin is not None else ""))
	if not calib.calibrated:
		reasons.append("parâmetros por calibrar (valores por omissão)")
	sug = suggestion_rule(hole.m, d1, d2, calib)
	if sug in TESTAR_LABELS:
		reasons.append(f"nível «a testar» ({sug}): {TESTAR_LABELS[sug]}")
	if cands and cands[0]["rot_ambigua"]:
		reasons.append(f"rotação ambígua: a 2.ª rotação da mesma peça fica a {_fmt(cands[0]['margem_rot'])}× (< {_fmt(MROT_AMBIGUA)}): "
					   "o cartão mostra as duas orientações")
	return {"cell": tuple(hole.cell), "m": hole.m, "zone": hole.zone, "n_pool": len(pa.ids), "n_finite": len(order),
			"sides": [{"direction": hs.direction, "piece": hs.piece_id, "kind": hs.side.kind, "scan_id": hs.scan_id} for hs in hole.sides],
			"f_required": list(hole.f_required),
			"d1": d1, "d2": d2, "margin": margin, "confidence": conf, "sugestao": sug,
			"candidates": cands,
			"ranking": [{"id": pa.ids[i], "J": float(J[i]), "rot": int(rot[i])} for i in order],
			"reasons": reasons, "version": FIT_VERSION, "calib": calib.to_dict()}


_TIER = {REGRA_UMA_VIZINHA: 1, **{r: 2 + i for i, r in enumerate(TESTAR_RULES) if r != REGRA_FIM}}   # fim_zona: the last tier (as measured)


def _assign_tier(r: dict) -> int:
	"""Tier of a hole in :func:`assign`: 0 ``alta``, 1 ``uma_vizinha`` (``sugestao``), then the bands of the level «a
	testar» in :data:`TESTAR_RULES` order (2026-12-01: they only get the pieces the rules above left), last the holes shown
	nowhere."""
	if r.get("confidence") == "alta":
		return 0
	return _TIER.get(r.get("sugestao"), 2 + len(TESTAR_RULES))


def assign(results: list) -> dict:
	"""Joint assignment holes x pieces over several :func:`rank_hole` results, by tiers: first the ``alta`` holes among
	themselves, then the ``uma_vizinha`` holes (``sugestao``) with the pieces left, then every other hole (ceu-regra-a,
	2026-11-30: a hole that shows nothing, or a 1-neighbour hole with its lower and noisier one-side cost, never takes the
	rank-1 piece of an ``alta`` hole; DIAGNOSTICO.md §5.1). Inside a tier greedy by ``J`` over every finite (hole, piece)
	pair (ties broken towards the hole with more neighbours, then hole order, then piece id); each piece ends in one hole
	and each hole with one piece. Annotates each result with ``assigned`` (piece id or None) and, on its candidates,
	``melhor_para`` = the cell that took that piece when it is not this one. Returns ``{cell: piece}``."""
	pairs = []
	for h, r in enumerate(results):
		if "error" in r:
			continue
		t = _assign_tier(r)
		for e in r.get("ranking", []):
			pairs.append((t, round(float(e["J"]), 6), -int(r.get("m", 0)), h, e["id"]))     # ties (to 1e-6): more neighbours first
	pairs.sort()
	hole_of, piece_of = {}, {}
	for _t, J, _negm, h, pid in pairs:
		if h in hole_of or pid in piece_of:
			continue
		hole_of[h], piece_of[pid] = pid, h
	out = {}
	for h, r in enumerate(results):
		if "error" in r:
			continue
		r["assigned"] = hole_of.get(h)
		if r["assigned"] is not None:
			out[tuple(r["cell"])] = r["assigned"]
		for c in r.get("candidates", []):
			other = piece_of.get(c["id"])
			c["melhor_para"] = (None if other is None or other == h else tuple(results[other]["cell"]))
	return out


# ================================================================ project glue (I/O)
def calibration(project) -> FitCalibration:
	"""The fit calibration of the project. 2026-12-15 (Tiago: «sugestões primeiro»): with a block
	``calibration.buraco.aprendido = {erosion_mm, t_abs, testar_desligadas, ...}`` in the profile AND a trained model of the learned cut
	(:func:`src.desenho.recorte_aprendido.pronto`), the mould reads every piece in the learned cut (``forma`` = the model's
	identity) with that block's values over the others; ``ligado: false`` in the block turns it off. Without a model
	the calibration is the one of before, value for value."""
	c = FitCalibration.from_profile(project.profile)
	b = ((getattr(project.profile, "calibration", None) or {}).get(CALIB_KEY) or {}).get("aprendido")
	if not isinstance(b, dict) or b.get("ligado", True) is False:
		return c
	from src.desenho import recorte_aprendido as APR
	mid = APR.ident(project)
	if not mid:
		return c
	from dataclasses import replace
	kw = {"forma": mid}
	for k in ("erosion_mm", "t_abs", "chord_cut", "margin_min", "margin_one", "rms_max", "rms_slope"):
		if b.get(k) is not None:
			kw[k] = float(b[k])
	if b.get("testar_cortes") is not None:
		kw["testar_cuts"] = (float(b["testar_cortes"][0]), float(b["testar_cortes"][1]))
	if b.get("testar_desligadas") is not None:
		kw["testar_off"] = tuple(str(x) for x in b["testar_desligadas"])
	return replace(c, **kw)


def piece_strips(project, pid: str, shape=None) -> np.ndarray:
	"""``(4, N_STRIP, 3)`` strips of a piece of the project from its display crop (``fit_eval.piece_strips``);
	``shape`` = the shape whose sides are read (default: the index shape)."""
	from src.desenho import render
	sh = project.shape(pid) if shape is None else shape
	if sh is None or not sh.ok:
		return np.full((4, N_STRIP, 3), np.nan, np.float32)
	rgba = render.piece_rgba_for_display(project, pid)
	if rgba is None:
		return np.full((4, N_STRIP, 3), np.nan, np.float32)
	p = project.piece(pid)
	return side_strips(rgba, sh, render._scan_mmpp(project, p.scan_id), np.asarray(p.bbox[:2], float))


def _profile_sha(project) -> str:
	"""sha1 of the project's ``puzzle.json`` (calibration, background, grid: part of every fit cache key), cached by
	the file's size and mtime; without the ``calibration.desenho`` block (2026-12-03: drawing only,
	:func:`src.projeto.profile.without_drawing`), so today's file has the same sha1 as before and the switch keeps the strips; nor the ``rank_*`` keys of ``image_zones``
	(:func:`src.projeto.profile.without_fit_neutral`)."""
	fp = project.p(project.meta.get("puzzle", "puzzle.json"))
	try:
		st = os.stat(fp)
	except OSError:
		return ""
	k = (os.path.abspath(fp), st.st_size, st.st_mtime_ns)
	v = _PROFILE_SHA.get(k[0])
	if v is None or v[0] != k:
		import hashlib
		from src.projeto.profile import without_fit_neutral
		with open(fp, "rb") as f:
			# the drawing rule (calibration.desenho, display only) and the rank test of the zones (which cards are shown,
			# 2026-12-06) are not part of the fit key: the file without them
			v = (k, hashlib.sha1(without_fit_neutral(f.read())).hexdigest())
		_PROFILE_SHA[k[0]] = v
	return v[1]


_PROFILE_SHA: dict = {}


def strip_key(project, pid: str, forma: str = "") -> str:
	"""Key of a piece's strips in ``render/fit/strips.npz``: the display crop they are measured on
	(:func:`src.desenho.render.piece_asset_sig`: bbox, crop file, painted edge, scan mm/px, background), the display constants,
	the strip parameters and the profile. Until 2026-11-15 (part 1c of the performance phase) the key was the id and
	the bbox: a crop corrected with the same bbox kept its old strips."""
	import hashlib
	from src.desenho import render
	sig = (render.piece_asset_sig(project, pid), render.display_params(), BAND_MM, N_STRIP, HALF_WIN, _profile_sha(project))
	if forma:                                    # the learned cut (2026-12-15): other sides, other strips
		sig = sig + (forma,)
	return hashlib.sha1(repr(sig).encode()).hexdigest()


def side_key(shape: Shape, erosion_mm: float, profile_sha: str) -> str:
	"""Key of a piece's eroded sides in ``render/fit/sides.npz``: the shape itself (contour and corners, not the
	bbox: a manual contour may keep it), the erosion and its constants, ``FIT_VERSION`` and the profile."""
	import hashlib
	h = hashlib.sha1(np.ascontiguousarray(shape.c, np.float64).tobytes())
	h.update(np.ascontiguousarray(shape.corners, np.int64).tobytes())
	h.update(repr((float(erosion_mm), ERODE_SMOOTH_SIGMA, N_SIDE, FIT_VERSION, profile_sha)).encode())
	return h.hexdigest()


class SidesStore:
	"""Eroded sides per piece, shared by every :class:`_Cache` of one project folder (the hole ranking, the «verificar»
	of the GUI, the cross-check of :func:`src.encaixe.query.run_query`) and kept on disk in ``render/fit/sides.npz``
	(2026-11-15, part 1b of the performance phase: computing them was 34 of the 46 s of a cold ranking).

	One entry per piece: ``(key, sides)`` with :func:`side_key`; a piece whose shape changed gets a new key and is
	computed again. Thread-safe: the dictionary under a lock, the computation outside it. ``save()`` writes the file
	atomically when something changed (``state.write_atomic``); the reader goes through ``state.read_retry``."""

	_stores: dict = {}
	_stores_lock = threading.Lock()

	@classmethod
	def for_project(cls, project) -> "SidesStore":
		path = os.path.abspath(project.p(os.path.join("render", "fit", "sides.npz")))
		with cls._stores_lock:
			st = cls._stores.get(path)
			if st is None:
				st = cls._stores[path] = cls(path)
			return st

	def __init__(self, path: str):
		self.path = path
		self.lock = threading.Lock()
		self.mem: dict = {}                    # pid -> (key, sides | None)
		self.disk: Optional[dict] = None       # pid -> (key, kind, num, prof), read once
		self.disk_sha = ""                     # the profile the file was last written with (progress estimate only)
		self.dirty = False
		self.n_disk = self.n_computed = 0

	def _load(self) -> dict:
		if not os.path.exists(self.path):
			return {}
		try:
			def rd():
				d = {}
				z = read_npz(self.path)
				self.disk_sha = str(z["profile"]) if "profile" in z else ""
				for k in z:
					if not k.startswith("key__"):
						continue
					pid = k[5:]
					kind = str(z[f"kind__{pid}"])
					num = z[f"num__{pid}"] if kind else None
					prof = z[f"prof__{pid}"] if kind else None
					d[pid] = (str(z[k]), kind, num, prof)
				return d
			return read_retry(rd)
		except (OSError, ValueError, KeyError, zipfile.BadZipFile):
			return {}

	@staticmethod
	def _decode(kind, num, prof):
		if not kind:
			return None
		return [Side(kind[i], float(num[i, 0]), prof[i], float(num[i, 1]), num[i, 2:4], num[i, 4:6]) for i in range(4)]

	def known(self, pid: str, profile_sha: str) -> bool:
		"""An entry exists for ``pid``, of this session or of a file written with this profile (for a progress estimate
		only: the key itself needs the shape)."""
		with self.lock:
			if self.disk is None:
				self.disk = self._load()
			if self.disk_sha != profile_sha:
				self.dirty = True                  # the next save says which profile the file is of
				return pid in self.mem
			return pid in self.mem or pid in self.disk

	def get(self, pid: str, shape: Optional[Shape], erosion_mm: float, profile_sha: str):
		"""The eroded sides of ``pid`` (what :meth:`_Cache.eroded` returned before: :func:`eroded_sides`, or the
		shape's own sides when the eroded contour has no 4 corners); None when the shape is missing or not ok."""
		if shape is None or not shape.ok:
			return None
		k = side_key(shape, erosion_mm, profile_sha)
		with self.lock:
			e = self.mem.get(pid)
			if e is not None and e[0] == k:
				return e[1]
			if self.disk is None:
				self.disk = self._load()
			d = self.disk.get(pid)
			if d is not None and d[0] == k:
				sides = self._decode(*d[1:])
				self.mem[pid] = (k, sides)
				self.n_disk += 1
				return sides
		sides = eroded_sides(shape, erosion_mm) or list(shape.sides)
		with self.lock:
			self.mem[pid] = (k, sides)
			self.dirty = True
			self.n_computed += 1
		return sides

	def forget(self, pid: str) -> None:
		with self.lock:
			self.mem.pop(pid, None)

	def save(self, profile_sha: str = "") -> None:
		"""Write ``sides.npz`` (the entries in memory plus the ones read from disk that were not touched), marked with the
		profile they were made with (:meth:`known`)."""
		with self.lock:
			if not self.dirty:
				return
			ent = dict(self.disk or {})
			for pid, (k, sides) in self.mem.items():
				if sides is None:
					ent[pid] = (k, "", None, None)
				else:
					ent[pid] = (k, "".join(sd.kind for sd in sides),
								np.array([[sd.chord_mm, sd.direction_deg, *np.asarray(sd.p0_mm, float),
										   *np.asarray(sd.p1_mm, float)] for sd in sides], np.float64),
								np.stack([np.asarray(sd.profile) for sd in sides]))
			self.disk, self.disk_sha = ent, profile_sha
			self.dirty = False
		arrs = {"profile": np.array(profile_sha)}
		for pid, (k, kind, num, prof) in ent.items():
			arrs[f"key__{pid}"] = np.array(k)
			arrs[f"kind__{pid}"] = np.array(kind)
			if kind:
				arrs[f"num__{pid}"] = num
				arrs[f"prof__{pid}"] = prof
		os.makedirs(os.path.dirname(self.path), exist_ok=True)
		write_atomic(self.path, lambda tmp: np.savez(tmp, **arrs))


class _Cache:
	"""Strips (disk, ``render/fit/strips.npz``, keyed by :func:`strip_key`) and eroded sides (:class:`SidesStore`,
	shared by the project's caches, on disk in ``render/fit/sides.npz``)."""

	def __init__(self, project, calib: FitCalibration):
		self.pr, self.calib = project, calib
		self.path = project.p(os.path.join("render", "fit", "strips.npz"))
		self.strips, self.keys = {}, {}
		self.unsaved = set()          # pieces whose strips are not on disk yet (shared with the views of the cache)
		self.store = SidesStore.for_project(project)
		self.profile_sha = _profile_sha(project)
		self.on_compute = None        # callback(pid) each time a strip is computed (progress of rank_all)
		self.on_side = None           # callback(pid) each time eroded sides are computed (not read) (progress of rank_all)
		self.pause = None             # callable or None: called before each piece's work (rank_all(pause=); the server
		                              # yields to the GUI there, 2026-11-15 (b)); it only waits, the results are the same
		self.n_loaded = 0
		self.costs = CostMemo()       # seams measured by the rankings before this one
		self.pass_ = threading.local()                # of the ranking running in this thread: ``.shapes`` {pid: shape} it
		                                              # has read, ``.strips`` {pid} whose key it has checked
		self.dirs_memo = {}           # pid -> (shape object, theta, board_dirs): :func:`_placed_dirs` across passes
		if os.path.exists(self.path):
			try:
				file_mtime = os.stat(self.path).st_mtime_ns

				def rd():
					out, old = {}, {}
					names = read_npz(self.path)                  # closed: a writer replaces the file (Windows)
					for k, v in names.items():
						if k.startswith("key__"):
							pid = k[5:]
							if pid in project.pieces and pid in names:
								out[pid] = (str(v), names[pid])
						elif k.startswith("bbox__"):
							pid = k[6:]
							if pid in project.pieces and pid in names and f"key__{pid}" not in names:
								old[pid] = (v, names[pid])
					return out, old
				new, old = read_retry(rd)
				for pid, (k, v) in new.items():
					if k == strip_key(project, pid, calib.forma):
						self.strips[pid], self.keys[pid] = v, k
				# the format before 2026-11-15 (id + bbox): kept once, converted to the new key, only when the bbox is the
				# same and the crop file is not newer than strips.npz (a crop corrected after the strips were measured is
				# measured again); otherwise the next ranking recomputes it
				from src.desenho import render as _render
				for pid, (bb, v) in old.items():
					p = project.pieces[pid]
					if _render.has_aresta(project, pid) or calib.forma:
						continue                                   # a painted edge was never part of the old key
					try:
						crop_new = p.crop_path is not None and os.stat(project.p(p.crop_path)).st_mtime_ns > file_mtime
					except OSError:
						crop_new = True
					if list(bb) == list(p.bbox) and not crop_new:
						self.strips[pid], self.keys[pid] = v, strip_key(project, pid)
						self.unsaved.add(pid)
				self.n_loaded = len(self.strips)
			except (OSError, ValueError, zipfile.BadZipFile):
				self.strips, self.keys = {}, {}

	@property
	def dirty(self) -> bool:
		return bool(self.unsaved)

	def rebind(self, project) -> "_Cache":
		"""Point the cache at a reopened project object: strips whose :func:`strip_key` changed (crop re-segmented or
		corrected, painted edge) or of pieces that disappeared are dropped; the eroded sides are checked by their own
		key at every use (:class:`SidesStore`)."""
		self.pr = project
		self.profile_sha = _profile_sha(project)
		for pid in list(self.strips):
			if pid not in project.pieces or self.keys.get(pid) != strip_key(project, pid, self.calib.forma):
				self.strips.pop(pid, None)
				self.keys.pop(pid, None)
		return self

	def shape(self, pid):
		if self.pause is not None:
			self.pause()
		seen = getattr(self.pass_, "shapes", None)
		if seen is None:
			return self._shape(pid)
		if pid not in seen:
			seen[pid] = self._shape(pid)
		return seen[pid]

	def _shape(self, pid):
		if self.calib.forma:
			from src.desenho import recorte_aprendido as APR
			sh = APR.forma(self.pr, pid)
			if sh is not None:
				return sh
		return self.pr.shape(pid)

	def strip(self, pid):
		if self.pause is not None:
			self.pause()
		seen = getattr(self.pass_, "strips", None)
		if seen is not None and pid in seen and pid in self.strips:
			return self.strips[pid]
		# the key is looked at once per ranking: until 2026-12-22 only when the program started, so after «Corrigir
		# recorte» the holes went on comparing the colours of the old cut (with the sides of the new one) until a restart
		k = strip_key(self.pr, pid, self.calib.forma)
		if seen is not None:
			seen.add(pid)
		if pid not in self.strips or self.keys.get(pid) != k:
			self.keys[pid] = k
			self.strips[pid] = piece_strips(self.pr, pid, self.shape(pid) if self.calib.forma else None)
			self.unsaved.add(pid)
			if self.on_compute is not None:
				self.on_compute(pid)
		return self.strips[pid]

	def involved(self, cells=None, lote=None) -> list:
		"""The pieces :func:`rank_all` reads: the placed pieces that touch an empty cell (``cells`` limits them) and the
		loose pool."""
		pr = self.pr
		out = set()
		cell_set = None if cells is None else {tuple(c) for c in cells}
		for pid, p in list(pr.pieces.items()):
			if p.estado != "colocada" or p.celula is None:
				continue
			for n in pr.board.neighbours(tuple(p.celula)):
				if not pr.board.occupied(n) and (cell_set is None or tuple(n) in cell_set):
					out.add(pid)
					break
		out.update(pool_ids(pr, lote))
		return sorted(out)

	def strips_todo(self, cells=None, lote=None) -> list:
		"""Pieces whose strips :func:`rank_all` will compute (not in the cache, or of an older crop or calibration), out of
		:meth:`involved`. A cheap upper bound for the progress line, not the ranking itself."""
		return [pid for pid in self.involved(cells, lote)
				if pid not in self.strips or self.keys.get(pid) != strip_key(self.pr, pid, self.calib.forma)]

	def sides_todo(self, cells=None, lote=None) -> list:
		"""Pieces of :meth:`involved` with no eroded sides in memory or on disk (progress estimate only)."""
		return [pid for pid in self.involved(cells, lote) if not self.store.known(pid, self.profile_sha)]

	def eroded(self, pid):
		if self.pause is not None:
			self.pause()
		n0 = self.store.n_computed
		sds = self.store.get(pid, self.shape(pid), self.calib.erosion_mm, self.profile_sha)
		if self.on_side is not None and self.store.n_computed != n0:
			self.on_side(pid)
		return sds

	def save(self):
		self.store.save(self.profile_sha)
		if self.calib.forma:
			from src.desenho import recorte_aprendido as APR
			APR.guardar_formas(self.pr)
		if not self.unsaved:
			return
		os.makedirs(os.path.dirname(self.path), exist_ok=True)
		self.unsaved.clear()
		arrs = {}
		for k, v in list(self.strips.items()):         # another thread (the GUI's «verificar») may add strips meanwhile
			if k not in self.pr.pieces or k not in self.keys:
				continue
			arrs[k] = v
			arrs[f"key__{k}"] = np.array(self.keys[k])
		write_atomic(self.path, lambda tmp: np.savez_compressed(tmp, **arrs))


def placed_theta(project, pid: str, rc: Optional[dict] = None) -> Optional[float]:
	"""Board rotation of a placed piece for the mould: :func:`src.desenho.render.initial_theta` (the log ``theta_deg`` or the
	anchored section), else the registered pose the board draws (:func:`src.desenho.render.registered_theta`: the
	``placements.json`` entry, or the corner registration). The fallback is for a piece placed without a pose in the
	log (P0099, placed from a position known without pose: it was nobody's neighbour, DIAGNOSTICO.md §5.2); None when
	neither exists."""
	from src.desenho import render
	th = render.initial_theta(project, pid, rc)
	if th is not None:
		return th
	try:
		return render.registered_theta(project, pid)
	except Exception:  # noqa: BLE001 - no pose = not a neighbour, as before
		return None


def _placed_dirs(project, cache: _Cache, dcache: dict):
	"""``{pid: board_dirs}`` of the placed pieces with shape and pose (None when either is missing)."""
	rc = {}
	for pid, p in project.pieces.items():
		if p.estado != "colocada" or p.celula is None:
			continue
		if pid not in dcache:
			sh = cache.shape(pid)
			th = placed_theta(project, pid, rc)
			if sh is not None and sh.ok and th is not None:
				# 2026-12-15: memo across passes by the shape object (the shape caches return the same object while the
				# piece's crop / edge / model do not change) and theta; board_dirs is pure
				m = cache.dirs_memo.get(pid)
				if m is not None and m[0] is sh and m[1] == th:
					dcache[pid] = m[2]
				else:
					dcache[pid] = board_dirs(sh, th)
					cache.dirs_memo[pid] = (sh, th, dcache[pid])
			else:
				dcache[pid] = None
	return {pid: dcache[pid] for pid, p in project.pieces.items() if p.estado == "colocada" and pid in dcache}


def board_sigma(project, cache: Optional[_Cache] = None, dcache: Optional[dict] = None) -> dict:
	"""Orientation of the side map measured on the placed pieces (:func:`side_orientation`)."""
	cache = cache or _Cache(project, calibration(project))
	return side_orientation(_placed_dirs(project, cache, {} if dcache is None else dcache))


def hole_queries(project, *, cells=None, min_neighbours: int = 1, cache: Optional[_Cache] = None,
				 dcache: Optional[dict] = None, exclude_piece: Optional[str] = None, include_marked: bool = False) -> list:
	"""Holes of the board: cells that are not occupied (photo-only cells count as empty, user hints are
	not neighbours) with >= ``min_neighbours`` placed 4-neighbours with shape and pose. ``cells`` limits
	the search; ``exclude_piece`` removes one placed piece (its cell becomes a hole: the inverse-direction
	measurement). ``include_marked``: a cell the user marked full (no scanned piece) is a hole too: the «verificar»
	of «Pôr uma peça à mão» asks about that one place (GUI nova F2); the ranking never does."""
	cache = cache or _Cache(project, calibration(project))
	dcache = {} if dcache is None else dcache
	prof = project.profile
	todo = [tuple(c) for c in cells] if cells is not None else [lc for lc, _ in project.board.iter_cells()]
	out = []
	for lc in todo:
		b = project.board[lc]
		if b["estado"] == "colocada" and b.get("peca_id") != exclude_piece:
			continue
		if b["estado"] == "ocupada_legado" and b.get("fonte") != "foto" and not include_marked:
			continue
		sides = []
		for d in DIRS:
			nb = (lc[0] + STEP[d][0], lc[1] + STEP[d][1])
			if not prof.in_grid(*nb):
				continue
			bn = project.board[nb]
			pid = bn.get("peca_id")
			if bn["estado"] != "colocada" or not pid or pid == exclude_piece:
				continue
			if pid not in dcache:
				sh = cache.shape(pid)
				th = placed_theta(project, pid)
				dcache[pid] = board_dirs(sh, th) if (sh is not None and sh.ok and th is not None) else None
			dr = dcache[pid]
			if dr is None:
				continue
			sds = cache.eroded(pid)
			if sds is None:
				continue
			i = dr[OPP[d]]                       # the neighbour's side that faces the hole
			fa = f_adjacent([s.kind for s in sds])
			sides.append(HoleSide(piece_id=pid, direction=d, side=sds[i], f_adj=bool(fa[i]), strip=cache.strip(pid)[i],
								  scan_id=project.piece(pid).scan_id))
		if len(sides) >= min_neighbours:
			out.append(HoleQuery(cell=lc, sides=sides, zone=zone_of(lc, prof), f_required=tuple(sorted(prof.flat_directions(*lc)))))
	return out


def pool_ids(project, lote: Optional[int] = None) -> list:
	"""Ids of the pool of the hole ranking, sorted: the loose pieces (``solta`` / ``emparelhada``, not re-scans) plus,
	as individual pieces exactly as before they were grouped (F4b, fallback of Tiago 2026-12-01: no rotation
	restriction, no footprint reserved), the ``em_seccao`` members of every loose group (a section that is not
	anchored); the server turns a hole won by one of them into the group's anchor. Until 2026-12-11 only the groups
	the user assembled among loose pieces (``fonte == 'tiago'``): the legacy groups (pieces scanned already joined)
	stayed out, and with them the pieces of 19 of the 23 empty sky cells (4 members of one group of 8 then agreed on
	one place for the group). Without loose groups: the loose pieces only, as before."""
	ids = {p.id for p in project.loose_pieces(lote)}
	for _gid, s in project.sections.items():
		if s.anchor.get("anchored"):
			continue
		for pid in s.cells_local:
			p = project.piece(pid)
			if p.estado == "em_seccao" and not p.same_as and (lote is None or p.lote == lote):
				ids.add(pid)
	return sorted(ids)


def pool_items(project, *, lote: Optional[int] = None, pieces=None, cache: Optional[_Cache] = None) -> list:
	"""The pool of :func:`pool_ids` (loose pieces + members of the user's loose groups) as :class:`FitItem` (eroded
	sides, strips)."""
	cache = cache or _Cache(project, calibration(project))
	ids = list(pieces) if pieces is not None else pool_ids(project, lote)
	out = []
	for pid in ids:
		sh = cache.shape(pid)
		if sh is None or not sh.ok:
			continue
		sds = cache.eroded(pid)
		if sds is None:
			continue
		p = project.piece(pid)
		out.append(FitItem(id=pid, shape=sh, sides=sds, strips=cache.strip(pid), lote=p.lote, n_no_lote=p.n_no_lote, scan_id=p.scan_id))
	return out


def _placed_by(project) -> dict:
	"""``{piece: rule}`` of the placed pieces: the ``regra`` of the hole decision written right before their current
	``placed`` (``alta`` for the old events without it), else the ``placed`` origin; a piece whose rotation the user
	corrected (a standing ``piece_rotated``, R0038) maps to ``'rodada_por_ti'``: its pose was checked on the table."""
	out, last, rot = {}, {}, {}
	for e in project.events():
		a = e.get("action")
		pid = e.get("piece")
		if a == "hole_confirmed":
			last[pid] = e.get("regra") or ("alta" if e.get("confianca") == "alta" else e.get("origin"))
		elif a == "placed":
			out[pid] = last.pop(pid, None) if e.get("origin") == "buraco" else e.get("origin")
			rot[pid] = 0
		elif a == "unplaced":
			out.pop(pid, None)
			rot.pop(pid, None)
		elif a == "piece_rotated":
			rot[pid] = max(0, rot.get(pid, 0) + (-1 if e.get("desfaz") else 1))
	return {pid: ("rodada_por_ti" if rot.get(pid) else r) for pid, r in out.items()}


def chain_open(project, hole: dict, placed_by: dict) -> Optional[str]:
	"""D (R2) of ronda 2026-12-01 tarde: the hole (a :func:`rank_hole` dict) has ONE neighbour X placed by a 1-neighbour
	rule (:data:`REGRAS_UMA`) and X still has only the neighbour it was placed against (no other placed 4-neighbour but
	the hole): a 1-neighbour card there would stand on an unchecked rotation (P0955 -> P1318). Returns X, else None."""
	if hole.get("m") != 1 or not hole.get("sides"):
		return None
	x = hole["sides"][0]["piece"]
	if placed_by.get(x) not in REGRAS_UMA + (REGRA_FIM,):     # fim_zona (2026-12-02): an m = 2 placement has 2 neighbours, never blocks
		return None
	p = project.piece(x)
	if p.celula is None:
		return None
	cell = tuple(hole["cell"])
	n = 0
	for d in DIRS:
		q = (p.celula[0] + STEP[d][0], p.celula[1] + STEP[d][1])
		if q != cell and project.profile.in_grid(*q) and project.board[q]["estado"] == "colocada":
			n += 1
	return x if n <= 1 else None


def _rejected_for(project) -> dict:
	out = collections.defaultdict(set)
	for pid, cell, _origin in project.model.rejections:
		if cell is not None:
			out[tuple(cell)].add(pid)
	return out


def _image_misfits(project, ids, cells, *, pause=None, limit: Optional[int] = None) -> dict:
	"""``{cell: {pieces}}`` of :func:`src.imagem.localizar.misfits` for the pool and the holes; ``{}`` when the profile has no limit
	or there is no art (the ranking is then the one of the shape and the seam)."""
	prof = getattr(project, "profile", None)
	f = getattr(prof, "zone_locate", None)
	if not callable(f) or not cells or not any((f(prof.zone_of(*c)) or {}).get("razao") for c in cells):
		return {}
	art = _cell_art(project)
	if art is None:
		return {}
	from src.imagem import localizar
	return localizar.misfits(project, ids, cells, art, pause=pause, limit=limit, write=not getattr(project, "spec", False))


_ROT_TAB: dict = {}          # (project, piece) -> (shape, learned shape, sigma, its row of ``tab``)


def _image_rotations(project, pa: PoolArrays, cells, sigma: int, *, pause=None, limit: Optional[int] = None) -> dict:
	"""``{cell: r}``: the rotation ``r`` (of :func:`joint_costs`, -1 = any) that the picture of each piece of the pool has in
	each cell (:func:`src.imagem.localizar.rotations`, in the zones with ``loc_rotacao``); ``{}`` elsewhere."""
	prof = getattr(project, "profile", None)
	f = getattr(prof, "zone_locate", None)
	if not callable(f) or not pa.items or not any((f(prof.zone_of(*c)) or {}).get("rotacao") for c in cells):
		return {}
	art = _cell_art(project)
	if art is None:
		return {}
	from src.imagem import localizar
	K = localizar.rotations(project, pa.ids, cells, art, pause=pause, limit=limit, write=not getattr(project, "spec", False))
	if not K:
		return {}
	from src.imagem.locate import body_beta_deg
	tab = np.full((len(pa.ids), 4), -1, int)            # picture rotation k -> r: side (sigma * N + r) % 4 looks north
	at = os.path.abspath(project.path)
	for i, it in enumerate(pa.items):
		sh = project.shape(it.id)                        # the shape the scores were made with (``it.shape`` is the learned one)
		m = _ROT_TAB.get((at, it.id))
		if m is None or m[0] is not sh or m[1] is not it.shape or m[2] != sigma:
			b = body_beta_deg(sh)
			ds = [board_dirs(it.shape, b + 90.0 * k) for k in range(4)]
			m = _ROT_TAB[(at, it.id)] = (sh, it.shape, sigma, [(d["N"] - sigma * DIR_IDX["N"]) % 4 for d in ds] if all(ds) else None)
		if m[3] is not None:
			tab[i] = m[3]
	n = np.arange(len(pa.ids))
	return {c: np.where(k >= 0, tab[n, np.maximum(k, 0)], -1) for c, k in K.items()}


def _expired_rejection(r: dict, h: HoleQuery, pa, calib: FitCalibration, sigma: int, top: int, ex, hist: dict, pool_set: set,
					   zok: bool, img: Optional[dict] = None) -> dict:
	"""D (R5): for each piece whose single rejection at this hole may expire (:func:`expirable`, still in the pool), the
	hole ranked with that piece back in (the other rejections still out); the first such ranking whose rank-1 is that
	piece with rule ``alta`` or ``uma_vizinha`` (this one only where the image decides, ``zok``) replaces ``r``, marked
	``recusa_expirada`` = the piece. Else ``r`` unchanged. ``img``: ``exclude_image`` and ``rot_image`` of the hole."""
	img = img or {}
	for pid in expirable(hist, h.cell):
		if pid not in pool_set or pid not in set(ex) or pid in img.get("exclude_image", ()):
			continue
		r2 = rank_hole(h, pa, calib=calib, sigma=sigma, top=top, exclude=set(ex) - {pid}, **img)
		if "error" in r2 or not r2.get("candidates") or r2["candidates"][0]["id"] != pid:
			continue
		rg = r2.get("sugestao")
		if rg == REGRA_UMA_VIZINHA and not zok:
			rg = None
		if rg not in (REGRA_ALTA, REGRA_UMA_VIZINHA):
			continue
		r2["recusa_expirada"] = pid
		r2["reasons"].append(f"recusa que expira: {pid} foi recusada aqui com menos peças à volta; agora é a 1.ª ({rg}); "
							 f"{RECUSA_EXPIRA_TXT} (uma só vez)")
		return r2
	return r


def _chord_rescue(r: dict, h: HoleQuery, pa, calib: FitCalibration, sigma: int, top: int, ex, zok: bool, img: Optional[dict] = None) -> dict:
	"""A (R2a, «resgate das cordas»): a hole with m >= :data:`RESGATE_MIN_M` where the image decides (``zok``) and the
	normal ranking ``r`` gives no rule because d1 > t_abs or no candidate is finite, ranked again with ``chord_cut = None``
	(the rejections still out); a rank-1 with d1 <= t_abs and margin >= :data:`RESGATE_MARGEM` makes that ranking the
	hole's with rule :data:`REGRA_RESGATE` (``confidence`` stays the normal one: it is never ``alta``; ``resgate`` keeps the
	normal d1). Else ``r`` unchanged."""
	if calib.t_abs is None or not zok or r.get("m", 0) < RESGATE_MIN_M:
		return r
	d1 = r.get("d1")
	if d1 is not None and d1 <= calib.t_abs:
		return r
	r3 = rank_hole(h, pa, calib=dc_replace(calib, chord_cut=None), sigma=sigma, top=top, exclude=ex, **(img or {}))
	if "error" in r3 or r3.get("d1") is None or r3["d1"] > calib.t_abs or r3.get("margin") is None or r3["margin"] < RESGATE_MARGEM:
		return r
	r3["sugestao"] = REGRA_RESGATE
	r3["confidence"] = r["confidence"]
	r3["calib"] = r["calib"]
	r3["resgate"] = {"d1_normal": d1, "n_finite_normal": r.get("n_finite")}
	r3["reasons"] = list(r["reasons"])
	r3["reasons"].append(f"resgate das cordas: com o corte duro das cordas {('nenhuma candidata é finita' if d1 is None else 'a melhor fica a ' + _fmt(d1))}; "
						 f"sem ele a 1.ª fica a {_fmt(r3['d1'])} (≤ {_fmt(calib.t_abs)}) com margem {_fmt(r3['margin'])} "
						 f"(≥ {_fmt(RESGATE_MARGEM)}): nível «a testar» ({TESTAR_LABELS[REGRA_RESGATE]})")
	return r3


_CONF_ORDER = {"alta": 0, "media": 1, "sem": 2}


def rank_all(project, *, calib: Optional[FitCalibration] = None, lote: Optional[int] = None, cells=None, top: int = 3,
			 min_neighbours: int = 1, joint: bool = True, cache: Optional[_Cache] = None, progress=None,
			 pause=None, image=True) -> dict:
	"""Every hole of the board against the loose pool: ``{'holes': [rank_hole dicts, ordered by confidence
	(alta with m >= 2 first, then alta, media, sem; margin within)], 'sigma', 'n_pool', 'n_holes', 'calib',
	'assigned': {cell: piece}, 'tiras': {'calculadas', 'previstas', 'em_cache', 'segundos'}}`` or ``{'error'}``.

	``progress(n, N, segundos)``: called while the image strips and the eroded sides are computed (the slow parts of
	a cold start, about 0.3 s per strip and 24 ms per piece's sides; the sides are on disk since 2026-11-15): once at
	the start with ``n = 0`` when ``N > 0``, then every :data:`PROGRESS_EVERY_N` items or :data:`PROGRESS_EVERY_S`
	seconds, and at the end. ``N`` = :meth:`_Cache.strips_todo` + :meth:`_Cache.sides_todo` (an upper bound). The
	ranking itself does not change with ``progress``.

	``pause``: a callable run before each piece's work and each hole (it may block: the server yields to the GUI's
	detail and «verificar» requests there, 2026-11-15 (b)); the ranking does not change with it.

	``image`` (2026-12-22): the pieces whose picture clearly belongs to another free cell are no candidates of a hole
	(:func:`src.imagem.localizar.misfits`, in the zones of the profile with ``loc_razao``), and the others only count the way round
	their picture has there (:func:`src.imagem.localizar.rotations`, ``loc_rotacao``); ``'pronta'`` = only with the scores
	already computed (an interactive request never waits for them), False = the shape and the seam alone."""
	calib = calib or calibration(project)
	cache = cache or _Cache(project, calib)
	dcache = {}
	todo = cache.strips_todo(cells=cells, lote=lote)
	todo_l = cache.sides_todo(cells=cells, lote=lote)
	n_todo = len(todo) + len(todo_l)
	n_cache0 = len(cache.strips)
	done, done_l = [0], [0]
	t0 = time.time()
	cache.pause = pause
	cache.pass_.shapes, cache.pass_.strips = {}, set()              # each piece is asked for three times or so, and checking its files is slow
	if progress is not None and n_todo:
		progress(0, n_todo, 0.0)
		last = [t0, 0]

		def tick():
			n = done[0] + done_l[0]
			now = time.time()
			if last[1] < n_todo and (n >= n_todo or n - last[1] >= PROGRESS_EVERY_N or now - last[0] >= PROGRESS_EVERY_S):
				last[0], last[1] = now, n
				progress(min(n, n_todo), n_todo, now - t0)

		def hook(pid):
			done[0] += 1
			tick()

		def hook_l(pid):
			done_l[0] += 1
			tick()
		cache.on_compute, cache.on_side = hook, hook_l
	else:
		cache.on_compute = (lambda pid: done.__setitem__(0, done[0] + 1))
		cache.on_side = (lambda pid: done_l.__setitem__(0, done_l[0] + 1))
	try:
		sg = board_sigma(project, cache, dcache)
		if "error" in sg:
			return {"error": sg["error"], "sigma": None}
		holes = hole_queries(project, cells=cells, min_neighbours=min_neighbours, cache=cache, dcache=dcache)
		items = pool_items(project, lote=lote, cache=cache)
	finally:
		cache.on_compute = cache.on_side = None
		cache.pause = None
		cache.pass_.shapes = cache.pass_.strips = None
	tiras = {"calculadas": done[0], "previstas": len(todo), "em_cache": n_cache0, "segundos": round(time.time() - t0, 1),
			 "lados_calculados": done_l[0], "lados_previstos": len(todo_l)}
	if progress is not None and n_todo and done[0] + done_l[0] < n_todo:
		progress(done[0] + done_l[0], n_todo, time.time() - t0)      # fewer than predicted (pieces without shape): close the line
	cache.save()
	if not items:
		return {"error": "sem peças soltas no índice" + (f" (lote {lote})" if lote else ""), "sigma": sg["sigma"], "n_holes": len(holes),
				"tiras": tiras}
	pa = pool_arrays(items)
	cache.costs.attach(pa)
	rej = _rejected_for(project)
	pby = _placed_by(project)
	sw = calib.pausa_por_lugar or calib.recusa_expira
	hist = rejection_history(project.events()) if sw else None
	top3_of = previsoes_top3(project) if calib.pausa_por_lugar else None
	pool_set = set(pa.ids) if calib.recusa_expira else set()
	calib0 = calib
	fora = _image_misfits(project, pa.ids, [h.cell for h in holes], pause=pause, limit=0 if image == "pronta" else None) if image else {}
	vira = _image_rotations(project, pa, [h.cell for h in holes], sg["sigma"], pause=pause, limit=0 if image == "pronta" else None) if image else {}
	res = []
	for h in holes:
		if pause is not None:
			pause()
		img = {"exclude_image": fora.get(tuple(h.cell), ()), "rot_image": vira.get(tuple(h.cell))}
		calib = zone_calib(project.profile, calib0, h.cell, h.m)
		r = rank_hole(h, pa, calib=calib, sigma=sg["sigma"], top=top, exclude=rej.get(tuple(h.cell), ()), **img)
		zok = uma_zone_ok(project.profile, h.cell)
		if calib.recusa_expira and "error" not in r:
			r = _expired_rejection(r, h, pa, calib, sg["sigma"], top, rej.get(tuple(h.cell), ()), hist, pool_set, zok, img)
		r = zone_gate(project, r, h.cell, zok)
		if "error" not in r and (r.get("sugestao") in REGRAS_UMA or (r.get("sugestao") == REGRA_ZONA and r.get("regra_base") in REGRAS_UMA)):
			x = chain_open(project, r, pby)
			if x is not None:
				r["cadeia_sem_fecho"] = x
				r["reasons"].append(f"cadeia sem fecho: a única vizinha {x} foi posta com 1 vizinha e ainda só tem essa: "
									"não é sugerida até ganhar outra vizinha")
				r["sugestao"] = None
		if "error" not in r and r.get("sugestao") is None and not r.get("cadeia_sem_fecho") and fim_zone_ok(project.profile, h.cell, calib):
			prec = fim_band(r["m"], r.get("d1"), r.get("d2"), calib)
			x = chain_open(project, r, pby) if (prec is not None and r["m"] == 1) else None
			if x is not None:
				r["cadeia_sem_fecho"] = x
				r["reasons"].append(f"fim da zona: cadeia sem fecho (a única vizinha {x} foi posta com 1 vizinha e ainda só tem essa)")
			elif prec is not None:
				r["sugestao"], r["fim_prec"] = REGRA_FIM, prec
				r["reasons"].append(f"fim da zona: todas as peças desta zona estão digitalizadas; precisão medida nesta faixa "
									f"{round(100 * prec)} % (simulação, teto)")
		if calib.resgate_cordas and "error" not in r and r.get("sugestao") is None:
			r = _chord_rescue(r, h, pa, calib, sg["sigma"], top, rej.get(tuple(h.cell), ()), zok, img)
		r["ausente_provavel"] = absent_hint(r.get("m", 0), r.get("d1"), calib, zok, tuple(h.cell) in fora and not rej.get(tuple(h.cell))) if "error" not in r else False
		if calib.pausa_por_lugar and "error" not in r:
			pp = place_pause(hist, h.cell, top3_of)
			if pp is not None:
				r["lugar_em_pausa"] = pp
				r["reasons"].append(f"lugar em pausa: {pp['recusas']} recusas desde a última peça ao lado"
									+ (f" (a sugestão {r['sugestao']} não é mostrada)" if r.get("sugestao") else "")
									+ "; volta quando ganhar uma vizinha nova ou quando o pool mudar (peça nova, ou uma das 3 primeiras posta noutro lugar)")
				r["sugestao"] = None
				r.pop("fim_prec", None)
				r.pop("recusa_expirada", None)
		res.append(r)
	try:
		orient_by_image(project, [r for r in res if "error" not in r])
	except Exception:  # noqa: BLE001 - the order stays the shape's
		pass
	calib = calib0
	assigned = assign(res) if joint else {}
	res.sort(key=lambda r: (_CONF_ORDER.get(r.get("confidence"), 3), 0 if r.get("m", 0) >= 2 else 1,
							-(r.get("margin") or 0.0), r.get("d1") if r.get("d1") is not None else np.inf))
	for r in res:
		r.pop("ranking", None)
	return {"holes": res, "sigma": sg["sigma"], "n_sigma": sg["n"], "n_pool": len(items), "n_holes": len(holes),
			"calib": calib.to_dict(), "assigned": {f"{c[0]},{c[1]}": p for c, p in assigned.items()}, "tiras": tiras}


def suggestions(holes: list, regra: str = REGRA_ALTA) -> list:
	"""The suggestions of one rule (:data:`SUGGESTION_RULES`) out of ``rank_all()['holes']``: one dict per hole of that
	rule (``alta``: ``confidence == 'alta'``; the others: ``sugestao == regra``) whose rank-1 candidate
	agrees with the joint assignment (``assigned`` is that piece, or there is no assignment); ``{'hole': rank_hole dict,
	'candidate': its rank-1 candidate}``. Holes whose assignment goes to another piece are left out (``conflito``)."""
	if regra not in SUGGESTION_RULES:
		raise ValueError(f"regra desconhecida {regra!r}")
	out = []
	for h in holes:
		ok = h.get("confidence") == "alta" if regra == REGRA_ALTA else h.get("sugestao") == regra
		if not ok or not h.get("candidates"):
			continue
		c0 = h["candidates"][0]
		if int(c0.get("rank") or 0) != 1:
			continue
		asg = h.get("assigned")
		if asg is not None and asg != c0["id"]:
			continue
		out.append({"hole": h, "candidate": c0})
	return out


def alta_suggestions(holes: list) -> list:
	"""The ``alta`` suggestions for «Vai buscar» (M11_CRITERIOS §8): :func:`suggestions` with ``regra='alta'``."""
	return suggestions(holes, REGRA_ALTA)


def _rule_decision(e: dict, regra: str) -> bool:
	"""A decision of rule ``regra``: ``hole_confirmed`` / ``hole_rejected``, origin ``buraco``, rank 1, and for ``alta``
	``confianca == 'alta'`` (as since 2026-11-08), for the others the event's ``regra``."""
	if not (e.get("action") in ("hole_confirmed", "hole_rejected") and e.get("origin") == "buraco"
			and e.get("rank") is not None and int(e["rank"]) == 1):
		return False
	return e.get("confianca") == "alta" if regra == REGRA_ALTA else e.get("regra") == regra


def _alta_decision(e: dict) -> bool:
	return _rule_decision(e, REGRA_ALTA)


def _resume_rule(e: dict) -> str:
	"""Rule a ``holes_alta_resumed`` restarts (no ``regra`` = ``alta``, the events before 2026-11-30)."""
	return e.get("regra") or REGRA_ALTA


def _pause_since(project) -> Optional[str]:
	"""The day the pictures started to keep wrong pieces out of the holes (:data:`PAUSE_SINCE`), in a project where they do:
	the answers from before are to suggestions the program no longer makes, so they do not pause the ones it makes now
	(they still count in the totals). None elsewhere."""
	prof = getattr(project, "profile", None)
	f = getattr(prof, "zone_locate", None)
	if not callable(f) or not any((f(z) or {}).get("razao") for z in prof.zones()):
		return None
	return PAUSE_SINCE


def rule_counter(project, regra: str = REGRA_ALTA, events: Optional[list] = None, calib: Optional[FitCalibration] = None) -> dict:
	"""Counter and pause state of the suggestions of rule ``regra`` (:func:`alta_counter` for ``alta``): the same window
	(:data:`ALTA_JANELA`) and limit (:data:`ALTA_MAX_FALHAS`), independent per rule (a ``holes_alta_resumed`` with
	``regra`` restarts only that rule's window). Same return as :func:`alta_counter` plus ``regra``.

	«Lugar certo, rotação errada» (ronda 2026-12-01 tarde, C): a confirmation whose placement was later corrected by a
	standing ``piece_rotated`` (:func:`src.projeto.state.rotation_failures`) is a hit of the PLACE (``acertos`` / ``lugar``) and a
	miss of the ROTATION (``rotacao.erradas``); the window counts both misses (``janela.falhas`` = ``falhas_lugar`` +
	``falhas_rotacao``) and the pause uses that sum.

	A rule in ``calibration.buraco.pausa_regra_off`` (ronda 2026-12-03, C: the place pause covers it) is never paused: the
	window is still counted, ``em_pausa`` stays False and ``pausa_desligada`` is True (absent otherwise). ``calib``: default
	the project's (none without a project). Answers from before :func:`_pause_since` never pause."""
	if regra not in SUGGESTION_RULES:
		raise ValueError(f"regra desconhecida {regra!r}")
	if calib is None and project is not None and getattr(project, "profile", None) is not None:
		calib = calibration(project)
	off = bool(calib is not None and regra in calib.pausa_regra_off)
	from src.projeto.state import rotation_failures, undone_decisions
	evs = project.events() if events is None else events
	gone = undone_decisions(evs)
	rot_bad = rotation_failures(evs)
	dec, start, resumed = [], 0, None
	for i, e in enumerate(evs):
		if i in gone:
			continue
		if e.get("action") == "holes_alta_resumed":
			if _resume_rule(e) == regra:
				start, resumed = len(dec), e.get("t")
		elif _rule_decision(e, regra):
			dec.append((e, e["action"] == "hole_confirmed" and i in rot_bad))
	ok = sum(1 for e, _r in dec if e["action"] == "hole_confirmed")
	bad = len(dec) - ok
	rbad = sum(1 for _e, r in dec if r)
	lo, hi = wilson(ok, len(dec))
	since = _pause_since(project)
	win = [x for x in dec[start:] if since is None or str(x[0].get("t") or "") >= since][-ALTA_JANELA:]
	wbad_l = sum(1 for e, _r in win if e["action"] == "hole_rejected")
	wbad_r = sum(1 for _e, r in win if r)
	wbad = wbad_l + wbad_r
	max_bad = RULE_MAX_FALHAS.get(regra, ALTA_MAX_FALHAS)
	paused = wbad >= max_bad and not off
	out = {"regra": regra, "acertos": ok, "falhas": bad, "total": len(dec), "precisao": (ok / len(dec) if dec else None),
		   "ic95": ([lo, hi] if dec else None),
		   "lugar": {"acertos": ok, "falhas": bad},
		   "rotacao": {"certas": ok - rbad, "erradas": rbad, "total": ok},
		   "janela": {"n": len(win), "falhas": wbad, "falhas_lugar": wbad_l, "falhas_rotacao": wbad_r,
					  "acertos": len(win) - wbad, "tamanho": ALTA_JANELA, "max_falhas": max_bad, "em_pausa": paused},
		   "em_pausa": paused, "reativado_em": resumed, "ultima_decisao": (dec[-1][0].get("t") if dec else None)}
	if off:
		out["pausa_desligada"] = True
	return out


def alta_counter(project, events: Optional[list] = None) -> dict:
	"""Counter and pause state of the ``alta`` suggestions (M11_CRITERIOS §8). A decision is a ``hole_confirmed`` /
	``hole_rejected`` with origin ``buraco``, ``confianca == 'alta'`` and ``rank == 1`` (the suggested piece); the
	window is the last :data:`ALTA_JANELA` decisions after the last ``holes_alta_resumed``; the suggestions are
	paused while the window holds >= :data:`ALTA_MAX_FALHAS` rejections. Returns ``{acertos, falhas, total,
	precisao, ic95, janela: {n, falhas, acertos, tamanho, max_falhas, em_pausa}, em_pausa, reativado_em,
	ultima_decisao}``; everything is derived from the log. A decision undone afterwards
	(:func:`src.projeto.state.undone_decisions`: «desfazer» of «Encaixa» / of «Não encaixa») does not count (ESPEC §8.1)."""
	return rule_counter(project, REGRA_ALTA, events)


def format_counter(c: dict) -> str:
	ic = f" (Wilson {_pct(*c['ic95'])})" if c.get("ic95") else ""
	prec = f"{100 * c['precisao']:.0f} %" if c.get("precisao") is not None else "—"
	w = c["janela"]
	nome = RULE_LABELS.get(c.get("regra") or REGRA_ALTA, c.get("regra"))
	rot = c.get("rotacao") or {}
	rtxt = f"; rotação errada em {rot['erradas']} das {rot['total']} certas" if rot.get("erradas") else ""
	return (f"sugestões {nome} em «Vai buscar» (rank 1): acertos {c['acertos']} / falhas {c['falhas']} / total {c['total']}{rtxt}; precisão {prec}{ic}; "
			f"janela {w['falhas']} falhas em {w['n']} (pausa a partir de {w['max_falhas']} em {w['tamanho']}): "
			+ ("EM PAUSA" if c["em_pausa"] else "ativas") + (f"; reativadas em {c['reativado_em']}" if c.get("reativado_em") else ""))


# ---------------------------------------------------------------- report over the confirmations (GT)
def _hole_events(project) -> list:
	"""``hole_confirmed`` / ``hole_rejected`` with origin ``buraco``, without the decisions undone afterwards (ESPEC §8.1)."""
	from src.projeto.state import undone_decisions
	evs = project.events()
	gone = undone_decisions(evs)
	return [e for i, e in enumerate(evs) if i not in gone and e["action"] in ("hole_confirmed", "hole_rejected")
			and e.get("origin") == "buraco"]


def report(project) -> dict:
	"""Top-1 / top-3 with Wilson over the physical confirmations of hole candidates (``hole_confirmed``
	with ``rank``), by zone, number of neighbours and confidence; rejections by confidence; whether the
	threshold of RESULTADOS.md §15.6 (n >= 60, >= 40 with >= 2 neighbours, cases outside the sky) is met."""
	evs = _hole_events(project)
	prof = project.profile
	conf = [e for e in evs if e["action"] == "hole_confirmed" and e.get("rank") is not None]
	rej = [e for e in evs if e["action"] == "hole_rejected"]

	def agg(rows):
		n = len(rows)
		k1 = sum(1 for e in rows if int(e["rank"]) == 1)
		k3 = sum(1 for e in rows if int(e["rank"]) <= 3)
		return {"n": n, "top1": k1, "top3": k3, "wilson1": list(wilson(k1, n)), "wilson3": list(wilson(k3, n))}

	by = {"zona": collections.defaultdict(list), "vizinhas": collections.defaultdict(list), "confianca": collections.defaultdict(list)}
	for e in conf:
		by["zona"][zone_of(e.get("cell"), prof)].append(e)
		by["vizinhas"][str(e.get("m"))].append(e)
		by["confianca"][str(e.get("confianca"))].append(e)
	n_m2 = sum(1 for e in conf if (e.get("m") or 0) >= 2)
	n_fora_ceu = sum(1 for e in conf if zone_of(e.get("cell"), prof) != "céu")
	return {"n": len(conf), "n_m2": n_m2, "n_fora_ceu": n_fora_ceu, "total": agg(conf),
			"por": {k: {kk: agg(v) for kk, v in sorted(d.items())} for k, d in by.items()},
			"rejeicoes": {"n": len(rej), "por_confianca": dict(collections.Counter(str(e.get("confianca")) for e in rej)),
						  "por_motivo": _motives(project, rej)},
			"limiar_15_6": {"n_ge_60": len(conf) >= 60, "n_m2_ge_40": n_m2 >= 40, "fora_do_ceu": n_fora_ceu > 0,
							"atingido": len(conf) >= 60 and n_m2 >= 40 and n_fora_ceu > 0},
			"versoes": sorted({str(e.get("fit_version")) for e in evs}),
			"alta": alta_counter(project), "uma_vizinha": rule_counter(project, REGRA_UMA_VIZINHA),
			"testar": {r: rule_counter(project, r) for r in TESTAR_RULES if rule_enabled(calibration(project), r)}}


def _motives(project, rej: list) -> dict:
	"""``{motivo: n}`` of the «Porquê?» answers (``rejection_noted``, ESPEC §4.2) of the rejections in ``rej``
	(matched by piece, cell and ``ref_t``; the last answer wins); rejections without an answer are ``sem_resposta``."""
	notes = {}
	for e in project.events():
		if e.get("action") == "rejection_noted" and e.get("origin") == "buraco":
			notes[(e.get("piece"), tuple(e.get("cell") or ()), e.get("ref_t"))] = e.get("motivo")
	out = collections.Counter(notes.get((e.get("piece"), tuple(e.get("cell") or ()), e.get("t")), "sem_resposta") for e in rej)
	return dict(out)


def _pct(lo, hi):
	return f"{100 * lo:.0f}–{100 * hi:.0f} %"


def format_report(r: dict) -> str:
	t = r["total"]
	lines = [f"confirmações físicas de candidatas de buraco: n = {r['n']} ({r['n_m2']} com ≥ 2 vizinhas, {r['n_fora_ceu']} fora do céu); rejeições: {r['rejeicoes']['n']} {r['rejeicoes']['por_confianca']}"
			 + (f", por motivo {r['rejeicoes']['por_motivo']}" if r["rejeicoes"].get("por_motivo") else "")]
	if r["n"]:
		lines.append(f"  top-1 {t['top1']}/{t['n']} (Wilson {_pct(*t['wilson1'])}), top-3 {t['top3']}/{t['n']} ({_pct(*t['wilson3'])})")
		for k, d in r["por"].items():
			for kk, a in d.items():
				lines.append(f"  por {k} {kk}: n={a['n']} top-1 {a['top1']} ({_pct(*a['wilson1'])}) top-3 {a['top3']}")
	lim = r["limiar_15_6"]
	lines.append("limiar do §15.6 (n ≥ 60, ≥ 40 com ≥ 2 vizinhas, casos fora do céu): " + ("ATINGIDO" if lim["atingido"] else "não atingido")
				 + f" [n ≥ 60: {lim['n_ge_60']}, ≥ 2 viz. ≥ 40: {lim['n_m2_ge_40']}, fora do céu: {lim['fora_do_ceu']}]")
	if r.get("alta"):
		lines.append(format_counter(r["alta"]))
	if r.get("uma_vizinha"):
		lines.append(format_counter(r["uma_vizinha"]))
	for c in (r.get("testar") or {}).values():
		if c.get("total"):
			lines.append(format_counter(c))
	return "\n".join(lines)


def format_hole(r: dict) -> str:
	if "error" in r:
		return f"erro: {r['error']}"
	head = f"({r['cell'][0]},{r['cell'][1]}) {r['zone']} m={r['m']} {r['confidence']}: d1 {_fmt(r['d1'])} margem {_fmt(r['margin'])}"
	cs = "; ".join(f"#{c['rank']} {c['id']} (saco {c['lote']} nº {c['n_no_lote']}) J {_fmt(c['J'])} rot {c['rot']}"
				   + (f" → melhor para {c['melhor_para']}" if c.get("melhor_para") else "") for c in r["candidates"])
	return head + (" | " + cs if cs else " | sem candidatas finitas")


def main(argv=None) -> int:
	ap = argparse.ArgumentParser(prog="python -m src.encaixe.fit", description=__doc__.split("\n")[0])
	ap.add_argument("--project", default="projects/alpes")
	ap.add_argument("--lote", type=int, default=None, help="só as soltas deste saco")
	ap.add_argument("--cell", nargs=2, type=int, metavar=("L", "C"), help="só este buraco")
	ap.add_argument("--top", type=int, default=3)
	ap.add_argument("--json", metavar="FILE", help="escreve o resultado completo em JSON")
	ap.add_argument("--relatorio", action="store_true", help="top-1/top-3 e Wilson sobre as confirmações físicas acumuladas")
	a = ap.parse_args(argv)
	from src.projeto import activity
	from src.projeto.state import Project
	activity.setup(console=True)
	pr = Project.open(a.project)
	if a.relatorio:
		r = report(pr)
		print(format_report(r))
		zr = zone_rank_report(pr)
		if zr:
			print(f"\nimagem por zona (cartões «{REGRA_ZONA}»; calibrar com n >= {ZONA_CAL_N} e Wilson inf. >= {_fmt(ZONA_CAL_LO)}):")
			for z, v in zr.items():
				ic = "—" if not v["ic95"] else f"{_fmt(v['ic95'][0])}–{_fmt(v['ic95'][1])}"
				print(f"  {project_zone_label(pr, z)}: {v['acertos']}/{v['total']} (IC95 {ic}), estado {v['estado']}, {v['veredicto']}")
			r["imagem_zonas"] = zr
		if a.json:
			json.dump(r, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
		return 0
	def prog(n, N, s):
		activity.get("progresso").info(f"tiras das peças: {n}/{N} ({s:.0f} s)")
	res = rank_all(pr, lote=a.lote, cells=([tuple(a.cell)] if a.cell else None), top=a.top, progress=prog)
	if "error" in res:
		print("erro:", res["error"])
		return 1
	c = res["calib"]
	print(f"σ = {res['sigma']:+d} ({res['n_sigma']} peças colocadas); {res['n_holes']} buracos, {res['n_pool']} soltas; "
		  f"calibração {'do perfil' if c['calibrated'] else 'POR CALIBRAR'}: erosão {c['erosion_mm']} mm, corte {c['chord_cut']}, T_abs {c['t_abs']}")
	cnt = collections.Counter(r["confidence"] for r in res["holes"])
	print("por confiança:", dict(cnt))
	for r in res["holes"]:
		if a.cell or r["confidence"] != "sem":
			print(format_hole(r))
			if a.cell:
				for s in r["reasons"]:
					print("   ", s)
	if a.json:
		json.dump(res, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda o: float(o) if isinstance(o, np.floating) else int(o))
	return 0


if __name__ == "__main__":
	sys.exit(main())
