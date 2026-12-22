"""Synthetic artwork and scanned pieces for the tests of :mod:`src.imagem.locate` and :mod:`src.encaixe.twin`.

The piece contours come from the generator of ``tests/test_shape.py`` (``make_piece``, mm,
nominal 18.5 mm square with round knobs/sockets). The artwork is a grid of solid random
colours (``cell_px`` art px per cell, ``PITCH_MM`` mm per cell). A "scan" of a piece is
the artwork upsampled to 300 dpi, cut by the piece contour placed on its cell in its board
pose, then rotated by ``psi`` (complex convention, clockwise on screen) to its scan pose,
so the rotation that brings the crop back to the board is ``theta = -psi``.
"""

import cv2
import numpy as np

from src.imagem.locate import CellArt
from src.projeto.profile import PuzzleProfile
from src.leitura.shape import analyse, transform_contour
from test_shape import L0, MMPP, make_piece

PITCH_MM = 18.5
CELL_PX = 25
PAD_COLOUR = (128, 128, 128)

ALPES_CAL = {
    "silhueta_silhueta": {"t95": 0.507, "tmax": 0.637},
    "celula_silhueta": {"t95": None, "tmax": None, "offset_mm": 0.48},
    "chord": {"normal_mm": 1.0, "f_adj_mm": 2.0},
    "margin_min": 1.5,
}


def profile(rows=6, cols=8, symmetry=None, p90=15.0, cal=None):
    """Synthetic profile: square cells of ``PITCH_MM``, 300 dpi, the Alpes calibration."""
    return PuzzleProfile(id="syn", grid={"cols": cols, "rows": rows}, cell_mm={"w": PITCH_MM, "h": PITCH_MM},
                         symmetry=symmetry or {"type": "rot180"}, dpi=300,
                         calibration=cal or {k: dict(v) if isinstance(v, dict) else v for k, v in ALPES_CAL.items()},
                         image_zones={"ceu": {"dE_p90": p90}} if p90 is not None else {})


def art_rgb(rows, cols, seed=0, cell_px=CELL_PX, min_sep=60.0):
    """Solid random colours per cell, each at least ``min_sep`` (RGB distance) from the others when possible."""
    rng = np.random.default_rng(seed)
    cols_rgb = []
    while len(cols_rgb) < rows * cols:
        c = rng.integers(20, 236, 3)
        if all(np.linalg.norm(c - q) >= min_sep for q in cols_rgb) or rng.random() < 0.02:
            cols_rgb.append(c)
    A = np.array(cols_rgb, np.uint8).reshape(rows, cols, 3)
    return np.kron(A, np.ones((cell_px, cell_px, 1), np.uint8)).astype(np.uint8)


def make_art(rgb, rows, cols):
    """CellArt without the scanner L* shift (synthetic crops come from the art itself)."""
    return CellArt.from_rgb(rgb, rows, cols, pitch_mm=(PITCH_MM, PITCH_MM), l_shift=0.0)


def body_mm(kinds="TBTB", deltas=(0, 0, 0, 0), radii=(3, 3, 3, 3), noise=0.0, rng=None):
    """Contour (mm) of a piece in its board pose, body centre at the origin."""
    pts = make_piece(kinds, deltas=deltas, radii=radii, noise=noise, rng=rng) * MMPP
    return pts - (np.array([40.0, 30.0]) + L0 / 2)


def scan_piece(art, contour_mm, cell, psi=0.0, pad_mm=4.0):
    """Scan of a piece whose board-pose contour (mm, body centre at 0) sits on ``cell`` of the RGB ``art``.

    Returns ``(contour_px, rgba)`` both in the frame of the crop (scan pose = board pose
    rotated by ``psi``).
    """
    f = (PITCH_MM / CELL_PX) / MMPP          # scan px per art px
    l, c = cell
    ctr_art = np.array([(c - 0.5) * CELL_PX, (l - 0.5) * CELL_PX])
    pts_board = contour_mm / MMPP + ctr_art * f                       # scan px in the upsampled art
    lo = np.floor(pts_board.min(0) - pad_mm / MMPP).astype(int)
    hi = np.ceil(pts_board.max(0) + pad_mm / MMPP).astype(int)
    # upsample only the needed window of the art (pad outside the art)
    H, W = art.shape[:2]
    xs = np.clip((np.arange(lo[0], hi[0]) / f).astype(int), -1, W)
    ys = np.clip((np.arange(lo[1], hi[1]) / f).astype(int), -1, H)
    big = np.full((len(ys), len(xs), 3), PAD_COLOUR, np.uint8)
    okx, oky = (xs >= 0) & (xs < W), (ys >= 0) & (ys < H)
    big[np.ix_(oky, okx)] = art[np.ix_(ys[oky], xs[okx])]
    pts = pts_board - lo
    alpha = np.zeros(big.shape[:2], np.uint8)
    cv2.fillPoly(alpha, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], 255)
    rgba = np.dstack([big, alpha])
    if psi:
        h, w = alpha.shape
        side = int(np.ceil(np.hypot(h, w))) + 4
        ctr = np.array([w / 2.0, h / 2.0])
        t = np.radians(psi)
        R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        off = np.array([side / 2.0, side / 2.0]) - R @ ctr
        A = np.c_[R, off]
        rgb = cv2.warpAffine(np.ascontiguousarray(big), A, (side, side), flags=cv2.INTER_NEAREST,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=PAD_COLOUR)
        pts = pts @ R.T + off
        alpha = np.zeros((side, side), np.uint8)
        cv2.fillPoly(alpha, [np.round(pts).astype(np.int32).reshape(-1, 1, 2)], 255)
        rgba = np.dstack([rgb, alpha])
    return pts, rgba


def twin_board_contour(contour_mm, profile):
    """Board-pose contour of the twin: the piece turned by the profile's twin rotation."""
    return transform_contour(contour_mm, profile.twin_rotation_deg(), center=(0.0, 0.0))


def shape_of(pts_px):
    return analyse(pts_px, MMPP)


# ---------------------------------------------------------------- synthetic flatbed scans (segment_scan)
SCAN_BG_LAB = (79.2, -50.0, 47.0)   # projects/alpes/puzzle.json background_lab (CIE Lab)


def lab_to_rgb(lab):
    """CIE Lab (L 0..100) -> RGB uint8 triple (OpenCV float conversion)."""
    px = np.array([[lab]], np.float32)
    rgb = cv2.cvtColor(px, cv2.COLOR_Lab2RGB)[0, 0]
    return tuple(int(v) for v in np.clip(np.round(rgb * 255), 0, 255))


def _piece_contour_px(tl_mm, kinds, knobs=None):
    """Contour (scan px, 300 dpi) of a square piece of side ``L0`` with top-left corner ``tl_mm``.

    ``kinds`` = side kinds (top, right, bottom, left); ``knobs`` = optional per-side
    ``(r, d)`` of the knob circle (radius, centre offset from the chord, mm; default (3, 2)).
    """
    from test_shape import _side_points
    knobs = knobs or {}
    Q = np.array([(0, 0), (L0, 0), (L0, L0), (0, L0)], float) + np.asarray(tl_mm, float)
    sides = []
    for i in range(4):
        r, d = knobs.get(i, (3.0, 2.0))
        sides.append(_side_points(Q[i], Q[(i + 1) % 4], kinds[i], 0.0, r, d))
    return np.vstack(sides) / MMPP


def interlocked_scan(gap_px=1, seed=0, body_gap_mm=1.0, colours=((50, 90, 180), (75, 115, 205))):
    """Synthetic 300 dpi scan on the project's green: piece A's right tab inside piece B's left blank.

    A = sides (B, T, T, B), B = sides (T, T, B, B) (top, right, bottom, left): no flat side.
    The bodies are ``body_gap_mm`` apart (0 = fully mated); A's right tab (r 3 mm, protruding
    5 mm) enters B's left blank, concentric with it, the blank wider by the gap (bodies
    >= 1.5 mm apart: a plain blank, the pieces are separated); the
    rasterised masks are forced at least ``gap_px`` pixels apart (4-connected; 0 = touching
    all along the tab arc). Two more isolated pieces (C, D) set the median piece area.
    Pieces are blue with per-pixel noise (A and B two slightly different blues).

    Returns ``(PIL image, [mask_A, mask_B, mask_C, mask_D])`` (full-size bool GT masks).
    """
    from PIL import Image
    rng = np.random.default_rng(seed)
    H, W = 900, 1900
    g_mm = gap_px * MMPP
    y_mm = 450 * MMPP - L0 / 2
    xa = 380 * MMPP
    specs = [
        ((xa, y_mm), "BTTB", {1: (3.0, 2.0)}),
        ((xa + L0 + body_gap_mm, y_mm), "TTBB", {3: (3.0 + g_mm, 2.0 - body_gap_mm if body_gap_mm < 1.5 else 2.0)}),
        ((1000 * MMPP, y_mm), "TBTB", None),
        ((1330 * MMPP, y_mm), "BTBT", None),
    ]
    masks = []
    for tl, kinds, knobs in specs:
        c = _piece_contour_px(tl, kinds, knobs)
        m = np.zeros((H, W), np.uint8)
        cv2.fillPoly(m, [np.round(c * 16).astype(np.int32).reshape(-1, 1, 2)], 1, shift=4)
        masks.append(m > 0)
    a, b = masks[0], masks[1]
    sep = a.astype(np.uint8)
    cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)
    for _ in range(int(gap_px)):
        sep = cv2.dilate(sep, cross)
    masks[1] = b & ~(sep > 0) & ~a
    img = np.empty((H, W, 3), np.uint8)
    img[:] = lab_to_rgb(SCAN_BG_LAB)
    noise = rng.normal(0, 3, (H, W, 3))
    img = np.clip(img + noise, 0, 255).astype(np.uint8)
    cols = [colours[0], colours[1], colours[0], colours[1]]
    for m, col in zip(masks, cols):
        tex = np.asarray(col, float) + rng.normal(0, 12, (int(m.sum()), 1))
        img[m] = np.clip(tex, 0, 255).astype(np.uint8)
    return Image.fromarray(img), masks


# Light, paper-like art patch (CIE Lab): the measured eaten meadow of S0009 (P0218), about
# (dL, da, db) = (-40, +25, -1) OpenCV 8-bit units from the green paper.
MEADOW_LAB = (62.0, -26.0, 47.0)


def meadow_scan(seed=0, patch_mm=5.0, colour=(50, 90, 180), sombra_mm=0.0, sombra_dl=-45.0):
    """Synthetic 300 dpi scan on the project green: a corner of piece A painted the meadow colour.

    Four separated pieces (top, right, bottom, left kinds): A = ``BTBT`` (blanks on top and
    bottom) with a ``patch_mm`` square of :data:`MEADOW_LAB` at the top-right corner of its
    body (touching the edge of the top blank's mouth side), B = ``BTBT`` without a patch (a
    control with real blanks), C = ``TBTB``, D = ``BTBT``. The low-resolution, chroma-weighted
    separation of ``segment_pieces`` sees the patch as background and cuts it out of A (deeper
    than the 1.5 mm band); the full-resolution threshold holds it. Pieces are ``colour`` with
    per-pixel noise.

    ``sombra_mm`` > 0 paints a cast shadow outside every piece on its left and bottom sides (the scanner
    frame of the real scans): a ``sombra_mm`` band of the paper darkened by ``sombra_dl`` L* units (chroma
    kept, like the real shadow: TRACOS.md §2.1). The returned masks stay the true piece masks.

    Returns ``(PIL image, [mask_A, mask_B, mask_C, mask_D], patch_mask)`` (full-size bool).
    """
    from PIL import Image
    rng = np.random.default_rng(seed)
    H, W = 900, 1900
    y_mm = 450 * MMPP - L0 / 2
    specs = [((300 * MMPP, y_mm), "BTBT"), ((700 * MMPP, y_mm), "BTBT"),
             ((1100 * MMPP, y_mm), "TBTB"), ((1500 * MMPP, y_mm), "BTBT")]
    masks = []
    for tl, kinds in specs:
        c = _piece_contour_px(tl, kinds)
        m = np.zeros((H, W), np.uint8)
        cv2.fillPoly(m, [np.round(c * 16).astype(np.int32).reshape(-1, 1, 2)], 1, shift=4)
        masks.append(m > 0)
    x0, y0 = specs[0][0]
    patch = np.zeros((H, W), bool)
    px0, py0 = int(round((x0 + L0 - patch_mm) / MMPP)), int(round(y0 / MMPP))
    pw = int(round(patch_mm / MMPP))
    patch[py0 - 2:py0 + pw, px0:px0 + pw + 2] = True
    patch &= masks[0]
    img = np.empty((H, W, 3), np.uint8)
    img[:] = lab_to_rgb(SCAN_BG_LAB)
    if sombra_mm and sombra_mm > 0:
        r = int(round(sombra_mm / MMPP))
        union = np.zeros((H, W), bool)
        for m in masks:
            union |= m
        shifted = np.zeros_like(union)
        shifted[r:, :W - r] = union[:-r, r:]            # the shadow falls down-left of the piece
        band = (cv2.dilate(shifted.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & ~union
        band |= (cv2.dilate(union.astype(np.uint8), np.ones((2 * r + 1, 2 * r + 1), np.uint8)) > 0) & shifted & ~union
        lab = list(SCAN_BG_LAB)
        img[band] = lab_to_rgb((lab[0] + sombra_dl, lab[1], lab[2]))
    img = np.clip(img + rng.normal(0, 3, (H, W, 3)), 0, 255).astype(np.uint8)
    for m in masks:
        sel = m & ~patch
        tex = np.asarray(colour, float) + rng.normal(0, 12, (int(sel.sum()), 1))
        img[sel] = np.clip(tex, 0, 255).astype(np.uint8)
    tex = np.asarray(lab_to_rgb(MEADOW_LAB), float) + rng.normal(0, 4, (int(patch.sum()), 3))
    img[patch] = np.clip(tex, 0, 255).astype(np.uint8)
    return Image.fromarray(img), masks, patch


def contact_tongue_labels(tongue_mm=1.2, thread_mm=0.0):
    """Label image (300 dpi) of a watershed partition of two touching pieces, S0023 #3/#4 style.

    Member 1 (A): a square body of side ``L0`` with a right tab (disk r 3 mm, centre 2 mm out,
    so it protrudes 5 mm); member 2 (B): a square body whose left side the tab tip touches.
    The cast shadow under A's tab (background within ``tongue_mm`` of the tab's lower half,
    between A's side and B's side) is labelled 2, as the priority flood of S0023 handed it to
    P0778 (the plateau-with-a-ring tie, docs/diagnostico/segmentacao/CONTACTOS.md §6). With
    ``thread_mm`` > 0 a dark thread of that width, 4 mm long, leaves the junction downwards
    along B's side, also labelled 2.

    Returns ``(labels int32, tongue_mask bool, body_masks [A, B] bool)``; ``tongue_mask`` holds
    the tongue and the thread, which belong to neither body.
    """
    H, W = 520, 720
    s = 1.0 / MMPP
    x0, y0 = 60, 60
    side = int(round(L0 * s))
    cy = y0 + side // 2
    r_tab = 3.0 * s
    cx_tab = x0 + side + 2.0 * s
    xb = int(round(cx_tab + r_tab))   # B's left side, at the tab tip
    yy, xx = np.mgrid[0:H, 0:W]
    a_body = (xx >= x0) & (xx < x0 + side) & (yy >= y0) & (yy < y0 + side)
    tab = ((xx - cx_tab) ** 2 + (yy - cy) ** 2 <= r_tab ** 2) & (xx >= x0 + side)
    a = a_body | tab
    b = (xx >= xb) & (xx < xb + side) & (yy >= y0) & (yy < y0 + side) & ~a
    d_tab = cv2.distanceTransform((~tab).astype(np.uint8), cv2.DIST_L2, 5) / s
    tongue = (~a & ~b & (d_tab <= tongue_mm) & (yy > cy) & (xx >= x0 + side) & (xx < xb))
    if thread_mm > 0:
        tw = max(1, int(round(thread_mm * s)))
        thread = np.zeros((H, W), bool)
        thread[cy:cy + int(round(4.0 * s)), xb - tw:xb] = True
        tongue |= thread & ~a & ~b
    lbl = np.zeros((H, W), np.int32)
    lbl[a] = 1
    lbl[b | tongue] = 2
    return lbl, tongue, [a, b]


def mask_iou(contour_px, gt_mask):
    """IoU between the filled ``contour_px`` (full-image px) and a full-size bool GT mask."""
    m = np.zeros(gt_mask.shape, np.uint8)
    cv2.drawContours(m, [np.asarray(contour_px).astype(np.int32).reshape(-1, 1, 2)], -1, 1, thickness=cv2.FILLED)
    m = m > 0
    u = float((m | gt_mask).sum())
    return float((m & gt_mask).sum()) / u if u else 0.0


# ---------------------------------------------------------------- sheets on any paper (extraction round 2026-12-18)
# Papers as CIE Lab: the project green, the orange measured on the 2026-12-18 sheets (OpenCV 8-bit 186, 163, 160)
# and a pink no sheet of the project ever had.
PAPERS = {"verde": SCAN_BG_LAB, "laranja": (72.9, 35.0, 32.0), "rosa": (70.0, 40.0, 0.0)}
SHEET_SPECS = [((300 * MMPP, 450 * MMPP - L0 / 2), "BTBT"), ((700 * MMPP, 450 * MMPP - L0 / 2), "BTBT"),
               ((1100 * MMPP, 450 * MMPP - L0 / 2), "TBTB"), ((1500 * MMPP, 450 * MMPP - L0 / 2), "BTBT")]


def paper_sheet(paper="verde", seed=0, colour=(50, 90, 180), specs=None, size=(900, 1900)):
    """Synthetic 300 dpi sheet on ``paper`` (a key of :data:`PAPERS` or a CIE Lab triple): separated pieces of
    ``colour`` with per-pixel noise. Returns ``(rgb uint8 array, [bool masks])``; the callers paint what they test
    (a patch of the paper's colour, a shadow, a line) on the array."""
    rng = np.random.default_rng(seed)
    H, W = size
    masks = []
    for tl, kinds in (specs or SHEET_SPECS):
        c = _piece_contour_px(tl, kinds)
        m = np.zeros((H, W), np.uint8)
        cv2.fillPoly(m, [np.round(c * 16).astype(np.int32).reshape(-1, 1, 2)], 1, shift=4)
        masks.append(m > 0)
    img = np.empty((H, W, 3), np.uint8)
    img[:] = lab_to_rgb(PAPERS.get(paper, paper) if isinstance(paper, str) else paper)
    img = np.clip(img + rng.normal(0, 3, (H, W, 3)), 0, 255).astype(np.uint8)
    for m in masks:
        tex = np.asarray(colour, float) + rng.normal(0, 12, (int(m.sum()), 1))
        img[m] = np.clip(tex, 0, 255).astype(np.uint8)
    return img, masks


def paint_lab(img, mask, lab, noise=3.0, seed=1):
    """Paint ``mask`` of the RGB array ``img`` with the CIE Lab colour ``lab`` plus per-pixel noise (in place)."""
    rng = np.random.default_rng(seed)
    tex = np.asarray(lab_to_rgb(lab), float) + rng.normal(0, noise, (int(mask.sum()), 3))
    img[mask] = np.clip(tex, 0, 255).astype(np.uint8)
    return img


def segment_eaten(img, **kw):
    """``segment_scan`` como era antes das recuperações: sem o passo das baías e sem o passo «peça inteira».

    O passo «peça inteira» (2026-12-18) devolve a mesma parte que o das baías quando este está desligado; os
    testes que precisam de um contorno comido (o editor por traços, o controlo do passo das baías) usam isto.
    O interruptor do módulo volta ao que estava.
    """
    import src.leitura.segmentation as SEG
    old = SEG._SCAN_WHOLE
    SEG._SCAN_WHOLE = False
    try:
        return SEG.segment_scan(img, dpi=300, normalize_rotation=False, recover_bays=False, **kw)
    finally:
        SEG._SCAN_WHOLE = old
