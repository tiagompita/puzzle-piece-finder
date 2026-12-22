"""Synthetic tests for :mod:`src.desenho.render` (fast, no project files).

* corner registration: a synthetic piece in its board pose, turned by 3 deg and shifted
  1.2 mm in the scan, is brought back onto its cell within 0.2 mm / 0.5 deg;
* image refinement: on a synthetic art (solid colour cells), a start translation ~1.4 mm off
  is corrected within 0.2 mm (the code path, not the real art; the rotation is not observable
  at the art scale, see RENDER.md);
* fringe cleaning: a 0.5 mm green rim goes, an interior green patch stays, and nothing
  deeper than 0.7 mm is ever touched;
* composition: 4 interlocking pieces (silhouettes grown by 0.48 mm like the real ones) on a
  2 x 2 board leave no background pixel inside the block.
"""

import os

import cv2
import numpy as np
import pytest
from PIL import Image

from src.desenho import render as R
from src.imagem.locate import body_center_mm
from src.projeto.profile import PuzzleProfile
from src.leitura.shape import analyse, transform_contour
from src.projeto.state import Project
from synth import art_rgb, body_mm, make_art, scan_piece
from test_shape import L0, MMPP, make_piece

BG_LAB = [79.2, -50.0, 47.0]


def _profile(rows, cols, offset=0.48, w=18.5, h=18.5):
    return PuzzleProfile(id="r", grid={"cols": cols, "rows": rows}, cell_mm={"w": w, "h": h},
                         symmetry={"type": "rot180"}, dpi=300, background_lab=BG_LAB,
                         calibration={"silhueta_silhueta": {"t95": None, "tmax": None},
                                      "celula_silhueta": {"t95": None, "tmax": None, "offset_mm": offset},
                                      "chord": {"normal_mm": 1.0, "f_adj_mm": 2.0}, "margin_min": 1.5})


def _bg_rgb():
    lab = np.array([[BG_LAB]], np.float32)
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)[0, 0] * 255 + 0.5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- registration
@pytest.mark.parametrize("psi,shift", [(3.0, (1.2, 0.0)), (-3.0, (0.0, -1.2)), (93.0, (0.85, 0.85))])
def test_corner_register_recovers_pose(psi, shift):
    prof = _profile(6, 8)
    cell = (3, 4)
    board = body_mm("TBTB") + R.cell_centre_mm(prof, *cell)            # board pose, body centre on the cell centre
    scan = transform_contour(board, psi, center=(0.0, 0.0)) + np.asarray(shift)
    sh = analyse(scan / MMPP, MMPP)
    assert sh.ok
    cr = R.corner_register(sh, prof, cell, theta0=-psi + 4.0)
    assert cr["ok"]
    assert abs(float(R.wrap_deg(cr["theta_deg"] + psi))) < 0.5
    A = R.pose_matrix(cr["theta_deg"], body_center_mm(sh), R.cell_centre_mm(prof, *cell))
    back = R._apply(A, sh.c[sh.corners])
    true_corners = R.cell_corners_mm(prof, *cell)                     # the generator's corners are the cell's
    err = [np.min(np.linalg.norm(true_corners - q, axis=1)) for q in back]
    assert max(err) < 0.2
    assert cr["shape_residual_mm"] < 0.2


def test_corner_register_flat_rule_picks_assignment():
    prof = _profile(6, 8)
    cell = (1, 4)                                                     # border cell: N must be F
    board = body_mm("FTBT") + R.cell_centre_mm(prof, *cell)           # sides top, right, bottom, left
    sh = analyse(board / MMPP, MMPP)
    cr = R.corner_register(sh, prof, cell, theta0=None)
    assert cr["f_ok"] and not cr["ambiguous"]
    assert abs(float(R.wrap_deg(cr["theta_deg"]))) < 0.5


def test_image_refine_synthetic_art():
    rows, cols, cell, psi = 6, 8, (3, 4), 20.0
    rgb = art_rgb(rows, cols, seed=3)
    art = make_art(rgb, rows, cols)
    pts, rgba = scan_piece(rgb, body_mm("TBBT"), cell, psi=psi)
    sh = analyse(pts, MMPP)
    piv = body_center_mm(sh)
    d0 = (1.2, -0.8)
    r = R.image_refine(rgba, (0.0, 0.0), MMPP, piv, cell, -psi, art, d_mm=d0, rot_deg=0)
    assert "error" not in r
    assert abs(d0[0] + r["ddx_mm"]) < 0.2 and abs(d0[1] + r["ddy_mm"]) < 0.2
    assert r["score"] < r["score0"]
    # with the rotation search, the translation is still found even from a 2 deg-off start
    r2 = R.image_refine(rgba, (0.0, 0.0), MMPP, piv, cell, -psi + 2.0, art, d_mm=d0)
    assert abs(d0[0] + r2["ddx_mm"]) < 0.3 and abs(d0[1] + r2["ddy_mm"]) < 0.3


# ---------------------------------------------------------------- fringe cleaning
def _fringe_rgba():
    H = W = 320
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., :3] = (120, 80, 50)                                     # brown piece
    a = np.zeros((H, W), np.uint8)
    cv2.circle(a, (160, 160), 140, 255, -1)
    rgba[..., 3] = a
    alpha = rgba[..., 3] > 0
    depth = R._depth_px(alpha)
    rim = alpha & (depth <= 0.5 / MMPP)                              # 0.5 mm green rim
    rgba[rim, :3] = _bg_rgb()
    patch = np.zeros((H, W), bool)
    patch[150:175, 150:175] = True                                    # interior green patch (drawn green, deep)
    rgba[patch, :3] = _bg_rgb()
    return rgba, rim, patch, depth


def test_clean_crop_band_only():
    rgba, rim, patch, depth = _fringe_rgba()
    out = R.clean_crop(rgba, BG_LAB, MMPP, band_mm=0.7)
    removed = (rgba[..., 3] > 0) & (out[..., 3] == 0)
    assert removed[rim].all()                                         # the whole rim goes
    assert not removed[patch].any()                                   # the interior green stays
    assert not removed[depth > 0.7 / MMPP].any()                      # nothing beyond the band, ever
    deep = depth > 0.7 / MMPP
    assert np.array_equal(out[deep], rgba[deep])                      # alpha and colour untouched beyond the band
    # band clamp: asking for a wider band never widens it
    out2 = R.clean_crop(rgba, BG_LAB, MMPP, band_mm=3.0)
    assert not ((rgba[..., 3] > 0) & (out2[..., 3] == 0) & (depth > 0.7 / MMPP)).any()


def test_clean_crop_green_not_touching_boundary_stays():
    rgba, rim, patch, depth = _fringe_rgba()
    rgba[rim, :3] = (120, 80, 50)
    inner = (depth > 3) & (depth <= 6)                               # green ring inside the band, not on the boundary
    rgba[inner, :3] = _bg_rgb()
    out = R.clean_crop(rgba, BG_LAB, MMPP)
    assert (out[..., 3] == rgba[..., 3]).all()
    vis = rgba[..., 3] > 0
    assert np.array_equal(out[..., :3][vis], rgba[..., :3][vis])     # colour of visible pixels untouched too


# ---------------------------------------------------------------- composition
_KINDS = {(1, 1): "FTBF", (1, 2): "FFTB", (2, 1): "TBFF", (2, 2): "BFFT"}    # top, right, bottom, left
_COLOURS = {(1, 1): (200, 40, 40), (1, 2): (40, 40, 200), (2, 1): (220, 200, 30), (2, 2): (200, 40, 200)}


def _grown_contour(board_px: np.ndarray, grow_px: int):
    lo = np.floor(board_px.min(0)).astype(int) - grow_px - 4
    m = np.zeros((int(np.ceil(board_px[:, 1].max())) - lo[1] + grow_px + 6,
                  int(np.ceil(board_px[:, 0].max())) - lo[0] + grow_px + 6), np.uint8)
    cv2.fillPoly(m, [np.round(board_px - lo).astype(np.int32).reshape(-1, 1, 2)], 255)
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow_px + 1, 2 * grow_px + 1)))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return max(cs, key=cv2.contourArea).reshape(-1, 2).astype(float) + lo


def test_compose_board_no_gaps(tmp_path):
    prof = _profile(2, 2)
    pp = tmp_path / "puzzle.json"
    prof.save(str(pp))
    pr = Project.create(str(tmp_path / "proj"), str(pp))
    sid = pr.add_scan(None, dpi=300)
    grow = int(round(0.48 / MMPP))
    for k, (cell, kinds) in enumerate(sorted(_KINDS.items())):
        psi = [7.0, -12.0, 95.0, 181.0][k]
        board = make_piece(kinds, offset=(0, 0)) * MMPP + R.cell_corners_mm(prof, *cell)[0]   # board mm, exact cut
        scan_mm = transform_contour(board, psi, center=board.mean(0)) + np.array([30.0 + 40.0 * k, 30.0])
        cnt = _grown_contour(scan_mm / MMPP, grow)
        x, y, w, h = cv2.boundingRect(cnt.astype(np.int32).reshape(-1, 1, 2))
        x, y, w, h = x - 3, y - 3, w + 6, h + 6
        alpha = np.zeros((h, w), np.uint8)
        cv2.fillPoly(alpha, [(cnt - [x, y]).astype(np.int32).reshape(-1, 1, 2)], 255)
        rgba = np.dstack([np.zeros((h, w, 3), np.uint8) + np.array(_COLOURS[cell], np.uint8), alpha])
        rel = f"crops/P{k + 1:04d}.png"
        Image.fromarray(rgba).save(pr.p(rel))
        pid = pr.add_piece(sid, {"index_in_scan": k, "shape": analyse(cnt, MMPP), "contour": cnt.astype(np.int32),
                                 "bbox": [x, y, w, h], "crop_path": rel})
        pr.place(pid, cell, theta_deg=-psi)
    pr.save()
    pls = {pid: R.register_piece(pr, pid, image=False) for pid in R.placed_ids(pr)}
    assert all(p["method"] == "corners" for p in pls.values())
    gaps = R.seam_gaps(pr, pls)
    assert len(gaps) == 4
    assert max(abs(g["gap_mm"]) for g in gaps) < 0.3
    img = R.compose_board(pr, 100, layers=("pieces",), placements=pls, bleed_mm=0)   # geometry only, no gap filler
    hh, ww = img.shape[:2]
    inner = img[3:hh - 3, 3:ww - 3].astype(int)
    dist_bg = np.abs(inner - 40).max(-1)
    assert dist_bg.min() > 25, "background visible between pieces"


def test_decontaminate_band_blend():
    """A blue piece whose outer band is a 15 % blend with the green paper gets its blue back (colour
    only, band only); a fully green rim outside it is removed."""
    H = W = 200
    blue = np.array((70, 120, 190), np.float32)
    a = np.zeros((H, W), np.uint8)
    cv2.rectangle(a, (20, 20), (180, 180), 255, -1)
    rgba = np.dstack([np.zeros((H, W, 3), np.uint8) + blue.astype(np.uint8), a])
    depth = R._depth_px(a > 0)
    rgba[depth <= 2, :3] = _bg_rgb()                                  # pure green, outermost 2 px
    mix = (depth > 2) & (depth <= 5)
    rgba[mix, :3] = (0.85 * blue + 0.15 * _bg_rgb()).astype(np.uint8)  # light blend, kept by the threshold
    out = R.clean_crop(rgba, BG_LAB, MMPP)
    assert (out[depth <= 2, 3] == 0).all()
    kept = mix & (out[..., 3] > 0)
    assert kept.any()
    lab_blue = R._lab(blue.astype(np.uint8).reshape(1, 1, 3))[0, 0]
    err_before = np.linalg.norm(R._lab(rgba[..., :3])[kept] - lab_blue, axis=1).mean()
    err_after = np.linalg.norm(R._lab(out[..., :3])[kept] - lab_blue, axis=1).mean()
    assert err_after < 0.6 * err_before                               # sRGB blend unmixed in Lab: about halved
    deep = depth > 0.7 / MMPP
    assert np.array_equal(out[deep], rgba[deep])


def test_light_band_only_on_light_pieces():
    """Default: 1.2 mm band only for light pieces (interior p5 bg distance > LIGHT_PIECE_P5_MIN);
    a green-grass-like piece keeps 0.7 mm even with green reaching 1.0 mm deep."""
    H = W = 240
    a = np.zeros((H, W), np.uint8)
    cv2.rectangle(a, (20, 20), (220, 220), 255, -1)
    depth = R._depth_px(a > 0)
    rim = (a > 0) & (depth <= 1.0 / MMPP)                             # green 1.0 mm deep
    for colour, light in (((70, 120, 190), True), ((95, 140, 60), False)):   # blue sky / green grass
        rgba = np.dstack([np.zeros((H, W, 3), np.uint8) + np.array(colour, np.uint8), a])
        rgba[rim, :3] = _bg_rgb()
        m = R.fringe_masks(rgba, BG_LAB, MMPP)
        assert R.is_light(m) == light
        out = R.clean_crop(rgba, BG_LAB, MMPP)
        removed = (rgba[..., 3] > 0) & (out[..., 3] == 0)
        lim = (R.LIGHT_BAND_MM if light else R.BAND_MM) / MMPP
        assert not removed[depth > lim].any()
        assert np.array_equal(out[depth > lim], rgba[depth > lim])
        assert removed[rim & (depth <= lim)].all()
        if light:
            assert removed[rim].all()                                 # the whole 1.0 mm rim goes on sky
        else:
            assert not removed[depth > R.BAND_MM / MMPP].any()        # grass: never beyond 0.7 mm


# ---------------------------------------------------------------- pose of a GUI placement
def test_confirmed_placement_renders_in_proposal_pose(tmp_path):
    """'Coloquei' on a twin proposal: the piece is drawn in the list's pose. A dark mark painted
    halfway between the body centre and a corner (scan frame) must land where that pose puts it, not 180 deg away
    (where the corner assignment with the lowest residual put it when the pose was dropped)."""
    from src.projeto.confirm import confirm
    from src.encaixe.query import _body_center, load_fetch, run_query
    from test_query import _project
    pr, placed, tw, dec = _project(tmp_path)
    run_query(pr, use_image=False)
    e = next(x for x in load_fetch(pr)["entries"] if x["piece"] == tw)
    assert e["pose_known"]
    p = pr.piece(tw)
    sh = pr.shape(tw)
    piv = _body_center(sh)
    mark_mm = piv + 0.5 * (sh.c[sh.corners[0]] - piv)                 # halfway to a corner: always inside the body
    fp = pr.p(p.crop_path)
    rgba = np.asarray(Image.open(fp).convert("RGBA")).copy()
    cx, cy = np.round(mark_mm / MMPP - np.asarray(p.bbox[:2], float)).astype(int)
    r = int(round(1.5 / MMPP))
    rgba[cy - r:cy + r, cx - r:cx + r, :3] = (120, 0, 160)              # a purple mark (black is the synthetic paper colour)
    Image.fromarray(rgba).save(fp)
    out = confirm(pr, tw, cell=(3, 4), use_image=False)
    assert "error" not in out
    assert rgba[cy, cx, 3] == 255
    cell = (3, 4)
    ppc = 200.0
    img = R.compose_board(pr, ppc, region=(cell[0], cell[1], cell[0], cell[1]), layers=("pieces",))
    ppm = ppc / float(pr.profile.cell_mm["w"])
    ys, xs = np.nonzero(np.abs(img.astype(int) - (160, 0, 120)).max(-1) < 25)   # the mark (BGR)
    assert len(xs) > 100
    got = np.array([xs.mean(), ys.mean()]) / ppm                       # mm in the cell's box
    origin = np.array([(cell[1] - 1) * pr.profile.cell_mm["w"], (cell[0] - 1) * pr.profile.cell_mm["h"]])
    want = R._R(e["theta_deg"]) @ (mark_mm - piv) + R.cell_centre_mm(pr.profile, *cell) - origin
    assert np.linalg.norm(got - want) < 1.5, (got, want)


# ---------------------------------------------------------------- display of single pieces (cards, sheets)
def _bg_lab_dist(rgb_u8):
    return np.linalg.norm(R._lab(rgb_u8) - np.array(BG_LAB, np.float32), axis=-1)


def _disc_project(tmp_path, colour=(70, 120, 190), patch=False):
    """Project with one loose disc piece: green under alpha 0, a 0.5 mm green band inside alpha > 0
    at the boundary (the scan fringe) and, optionally, a green patch > 1.5 mm inside (grass)."""
    prof = _profile(4, 4)
    pp = tmp_path / "puzzle.json"
    prof.save(str(pp))
    pr = Project.create(str(tmp_path / "proj"), str(pp))
    sid = pr.add_scan(None, dpi=300)
    H = W = 340
    a = np.zeros((H, W), np.uint8)
    cv2.circle(a, (170, 170), 140, 255, -1)
    a = cv2.GaussianBlur(a, (3, 3), 0)                                # anti-aliased edge like a real crop
    rgba = np.dstack([np.zeros((H, W, 3), np.uint8) + _bg_rgb(), a])
    inside = a > 0
    depth = R._depth_px(inside)
    rgba[inside & (depth > 0.5 / MMPP), :3] = colour
    pmask = np.zeros((H, W), bool)
    if patch:
        pmask[150:190, 150:190] = True                                # ~3.4 mm square, > 9 mm from the edge
        assert depth[pmask].min() > 1.5 / MMPP
        rgba[pmask, :3] = _bg_rgb()
    os.makedirs(pr.p("crops"), exist_ok=True)
    Image.fromarray(rgba).save(pr.p("crops", "P0001.png"))
    cnt = max(cv2.findContours((a > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
              key=cv2.contourArea).reshape(-1, 2).astype(float) + [500, 400]
    pid = pr.add_piece(sid, {"index_in_scan": 0, "shape": analyse(cnt, MMPP), "contour": cnt.astype(np.int32),
                             "bbox": [500, 400, W, H], "crop_path": "crops/P0001.png"})
    pr.save()
    return pr, pid, rgba, pmask


@pytest.mark.parametrize("px_per_mm", [4.0, 1.0 / MMPP])
def test_piece_image_no_green_rim(tmp_path, px_per_mm):
    """Cards / fetch sheets: the piece turned by 37 deg keeps no background-coloured pixel where alpha > 0."""
    from src.encaixe.query import _piece_image
    pr, pid, rgba, _ = _disc_project(tmp_path)
    size = int(np.ceil(rgba.shape[0] * MMPP * px_per_mm)) + 8
    bgr, al = _piece_image(pr, pid, 37.0, None, size, px_per_mm)
    vis = al[..., 0] >= 1.0 / 255
    assert vis.sum() > 100
    rgb = np.clip(bgr[..., ::-1] + 0.5, 0, 255).astype(np.uint8)
    bad = vis & (_bg_lab_dist(rgb) < 20)
    assert bad.sum() == 0, f"{bad.sum()} rim pixels with dE < 20 to the background"
    # the public helper returns straight RGBA uint8 of the same image
    out = R.piece_rgba_for_display(pr, pid, theta_deg=37.0, size=size, px_per_mm=px_per_mm)
    assert out.dtype == np.uint8 and out.shape == (size, size, 4)
    assert ((out[..., 3] > 0) & (_bg_lab_dist(out[..., :3]) < 20)).sum() == 0


def test_piece_rgba_final_desenha_como_o_tabuleiro(tmp_path):
    """2026-12-16: the card image is the piece as the board draws it (:func:`piece_ready`, the board's piece loop):
    RGBA uint8 of the asked size, the same area as the drawn crop (scaled) and no background-coloured rim."""
    pr, pid, rgba, _ = _disc_project(tmp_path)
    px_per_mm = 4.0
    size = int(np.ceil(rgba.shape[0] * MMPP * px_per_mm)) + 8
    out = R.piece_rgba_final(pr, pid, theta_deg=37.0, size=size, px_per_mm=px_per_mm)
    assert out.dtype == np.uint8 and out.shape == (size, size, 4)
    rd = R.piece_ready(pr, pid)
    area_drawn = (rd[0][..., 3].astype(float) / 255.0).sum() * (rd[3] * px_per_mm) ** 2
    area_out = (out[..., 3].astype(float) / 255.0).sum()
    assert abs(area_out - area_drawn) <= 0.03 * area_drawn
    assert ((out[..., 3] > 0) & (_bg_lab_dist(out[..., :3]) < 20)).sum() == 0
    # the same piece through the server's cache gives the same bytes
    again = R.piece_rgba_final(pr, pid, theta_deg=37.0, size=size, px_per_mm=px_per_mm, ready=lambda q: rd)
    assert np.array_equal(out, again)


def test_display_keeps_interior_green(tmp_path):
    """Grass: a green patch > 1.5 mm inside the piece survives the display pipeline (>= 99 %)."""
    pr, pid, rgba, pmask = _disc_project(tmp_path, colour=(95, 140, 60), patch=True)
    out = R.piece_rgba_for_display(pr, pid)
    kept = pmask & (out[..., 3] == 255) & (_bg_lab_dist(out[..., :3]) < 20)
    assert kept.sum() >= 0.99 * pmask.sum()
    assert ((out[..., 3] > 0) & ~pmask & (_bg_lab_dist(out[..., :3]) < 20)).sum() == 0


def _lab_to_rgb(L, a, b):
    lab = np.array([[[L, a, b]]], np.float32)
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)[0, 0] * 255 + 0.5, 0, 255).astype(np.uint8)


def test_display_drops_shadow_darkened_paper(tmp_path):
    """Display only: a 0.3 mm dark-green band (paper darkened by the cast shadow: L* 52, a* -33,
    distance ~31 to the paper, above BG_DIST_MAX so the cleaning keeps it) on the left and bottom
    sides goes; the grass-textured interior (with some paper-like green deep inside) and the lit
    sides stay; the cleaning used by the index / board (``clean_crop``) is not changed."""
    prof = _profile(4, 4)
    pp = tmp_path / "puzzle.json"
    prof.save(str(pp))
    pr = Project.create(str(tmp_path / "proj"), str(pp))
    sid = pr.add_scan(None, dpi=300)
    H = W = 300
    a = np.zeros((H, W), np.uint8)
    cv2.rectangle(a, (30, 30), (270, 270), 255, -1)
    rng = np.random.default_rng(5)
    tex = np.where(rng.random((H, W, 1)) < 0.5, _lab_to_rgb(60, -15, 45), _lab_to_rgb(30, -10, 20))
    deep_green = rng.random((H, W)) < 0.02                            # paper-like green inside the grass
    tex[deep_green] = _lab_to_rgb(50, -34, 32)
    rgba = np.dstack([tex.astype(np.uint8), a])
    yy, xx = np.mgrid[0:H, 0:W]
    band_px = 0.3 / MMPP                                               # within the 0.4 mm display band (depth counts from 1 px)
    shadow = (a > 0) & (((xx - 30) < band_px) | ((270 - yy) < band_px))   # left and bottom sides
    rgba[shadow, :3] = _lab_to_rgb(52, -33, 30)
    os.makedirs(pr.p("crops"), exist_ok=True)
    Image.fromarray(rgba).save(pr.p("crops", "P0001.png"))
    pid = pr.add_piece(sid, {"index_in_scan": 0, "bbox": [100, 100, W, H], "crop_path": "crops/P0001.png"})
    pr.save()
    clean = R.clean_crop(rgba, BG_LAB, MMPP)
    assert (clean[shadow, 3] > 0).mean() > 0.9                        # the cleaning keeps it (index / board)
    out = R.piece_rgba_for_display(pr, pid)
    assert (out[shadow, 3] > 0).mean() < 0.05                         # gone from the thumbnails
    depth = R._depth_px(a > 0)
    inner = (a > 0) & (depth > 0.4 / MMPP)
    assert (out[inner, 3] == 255).all() and np.array_equal(out[inner, :3], rgba[inner, :3])
    lit = (a > 0) & ~shadow & (depth <= 0.4 / MMPP) & ((xx - 30) > 1.0 / MMPP) & ((270 - yy) > 1.0 / MMPP)
    assert (out[lit, 3] > 0).mean() > 0.99                            # lit sides (grass texture) stay


def _esverdeado(img_bgr):
    lab = R._lab(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
    return (lab[..., 1] < -30) & (R.bg_distance(lab, BG_LAB) < 40) & (lab[..., 0] < 62)


def test_board_drops_shadow_darkened_paper(tmp_path):
    """Board drawing (RENDER.md §7): a placed piece whose cleaned crop keeps a 0.3 mm dark-green rim (paper
    darkened by the cast shadow) on two sides is drawn by ``compose_board`` without that rim (the rule of the
    thumbnails, ``BOARD_SHADOW``); with ``board_shadow=False`` the rim shows (as before); the inside of the
    piece is drawn the same either way."""
    prof = _profile(3, 3)
    pp = tmp_path / "puzzle.json"
    prof.save(str(pp))
    pr = Project.create(str(tmp_path / "proj"), str(pp))
    sid = pr.add_scan(None, dpi=300)
    cell = (2, 2)
    board = make_piece("TBTB", offset=(0, 0)) * MMPP + R.cell_corners_mm(prof, *cell)[0]
    cnt = _grown_contour(board / MMPP, int(round(0.48 / MMPP)))
    x, y, w, h = cv2.boundingRect(cnt.astype(np.int32).reshape(-1, 1, 2))
    x, y, w, h = x - 3, y - 3, w + 6, h + 6
    alpha = np.zeros((h, w), np.uint8)
    cv2.fillPoly(alpha, [(cnt - [x, y]).astype(np.int32).reshape(-1, 1, 2)], 255)
    rng = np.random.default_rng(7)
    tex = np.where(rng.random((h, w, 1)) < 0.5, _lab_to_rgb(60, -15, 45), _lab_to_rgb(30, -10, 20)).astype(np.uint8)
    depth = R._depth_px(alpha > 0)
    yy, xx = np.mgrid[0:h, 0:w]
    ys, xs = np.nonzero(alpha)
    rim = (alpha > 0) & (depth <= 0.3 / MMPP) & ((xx < xs.mean()) | (yy > ys.mean()))   # left and bottom of the scan
    tex[rim] = _lab_to_rgb(52, -33, 30)
    rgba = np.dstack([tex, alpha])
    rel = "crops/P0001.png"
    os.makedirs(pr.p("crops"), exist_ok=True)
    Image.fromarray(rgba).save(pr.p(rel))
    pid = pr.add_piece(sid, {"index_in_scan": 0, "shape": analyse(cnt, MMPP), "contour": cnt.astype(np.int32),
                             "bbox": [x, y, w, h], "crop_path": rel})
    pr.place(pid, cell, theta_deg=0.0)
    pr.save()
    assert (R.clean_crop(rgba, BG_LAB, MMPP)[rim, 3] > 0).mean() > 0.9      # the cleaning keeps it (index)
    pls = {pid: R.register_piece(pr, pid, image=False)}
    ppc = 18.5 / MMPP                                                      # 300 dpi, as the GUI cell view
    on = R.compose_board(pr, ppc, layers=("pieces",), placements=pls)     # default: the board drawing of the GUI
    off = R.compose_board(pr, ppc, layers=("pieces",), placements=pls, board_shadow=False)
    assert _esverdeado(off).sum() > 300                                   # before: the dark-green rim is drawn
    assert _esverdeado(on).sum() < 0.05 * _esverdeado(off).sum()          # now: gone
    drawn = (np.abs(off.astype(int) - 40).max(-1) > 0).astype(np.uint8)  # piece (and its bleed) over the grey base
    k = int(round(1.5 / MMPP))                                             # 1.5 mm inside what is drawn (0.3 mm bleed + 0.4 mm band + 1 px)
    inner = cv2.erode(drawn, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))).astype(bool)
    assert inner.sum() > 10000 and np.array_equal(on[inner], off[inner])  # the inside of the piece is not touched


def test_paper_pocket_dropped_on_display_and_board(tmp_path):
    """A blank filled with paper by the segmentation (very paper colour, 2 mm deep, open to the boundary) is
    dropped by the display (thumbnails and board, ``PAPER_POCKETS``) and left open on the board (the bleed
    does not paint it); the grass interior, including paper-like green that is not the paper colour, stays."""
    prof = _profile(3, 3)
    pp = tmp_path / "puzzle.json"
    prof.save(str(pp))
    pr = Project.create(str(tmp_path / "proj"), str(pp))
    sid = pr.add_scan(None, dpi=300)
    cell = (2, 2)
    board = make_piece("FFFF", offset=(0, 0)) * MMPP + R.cell_corners_mm(prof, *cell)[0]
    cnt = _grown_contour(board / MMPP, int(round(0.48 / MMPP)))
    x, y, w, h = cv2.boundingRect(cnt.astype(np.int32).reshape(-1, 1, 2))
    x, y, w, h = x - 3, y - 3, w + 6, h + 6
    alpha = np.zeros((h, w), np.uint8)
    cv2.fillPoly(alpha, [(cnt - [x, y]).astype(np.int32).reshape(-1, 1, 2)], 255)
    rng = np.random.default_rng(11)
    tex = np.where(rng.random((h, w, 1)) < 0.5, _lab_to_rgb(60, -15, 45), _lab_to_rgb(30, -10, 20)).astype(np.uint8)
    deep_green = (rng.random((h, w)) < 0.02) & (alpha > 0)
    tex[deep_green] = _lab_to_rgb(50, -34, 32)                             # paper-like, not the paper (distance ~30)
    ys, xs = np.nonzero(alpha)
    cy = int(ys.mean())
    xx_p = np.mgrid[0:h, 0:w][1]
    pocket = np.zeros((h, w), bool)
    pocket[cy - int(1.5 / MMPP):cy + int(1.5 / MMPP), :xs.min() + int(2.0 / MMPP)] = True   # 3 x 2 mm, open on the left
    pocket &= alpha > 0
    tex[pocket] = _bg_rgb()
    mouth = pocket & (xx_p < xs.min() + int(round(0.4 / MMPP)))            # a 0.4 mm layer of blended paper at the mouth (P0778)
    tex[mouth] = _lab_to_rgb(65, -40, 40)                                  # distance ~16: not the paper colour itself
    rgba = np.dstack([tex, alpha])
    rel = "crops/P0001.png"
    os.makedirs(pr.p("crops"), exist_ok=True)
    Image.fromarray(rgba).save(pr.p(rel))
    pid = pr.add_piece(sid, {"index_in_scan": 0, "shape": analyse(cnt, MMPP), "contour": cnt.astype(np.int32),
                             "bbox": [x, y, w, h], "crop_path": rel})
    pr.place(pid, cell, theta_deg=0.0)
    pr.save()
    out = R.piece_rgba_for_display(pr, pid)
    deep = R._depth_px(alpha > 0) > 0.7 / MMPP
    assert (out[pocket & deep, 3] == 0).all()                              # the pocket is gone from the thumbnail
    keep = (alpha > 0) & ~pocket & deep & ~cv2.dilate(pocket.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    assert (out[keep, 3] == 255).all() and (out[deep_green & keep, 3] == 255).all()   # grass and paper-like green stay
    pls = {pid: R.register_piece(pr, pid, image=False)}
    img = R.compose_board(pr, 18.5 / MMPP, layers=("pieces",), placements=pls)
    lab = R._lab(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    assert (R.bg_distance(lab, BG_LAB) < R.PAPER_POCKET_DIST_MAX).sum() == 0   # no paper drawn
    off = R.compose_board(pr, 18.5 / MMPP, layers=("pieces",), placements=pls, board_shadow=False)
    lab0 = R._lab(cv2.cvtColor(off, cv2.COLOR_BGR2RGB))
    assert (R.bg_distance(lab0, BG_LAB) < R.PAPER_POCKET_DIST_MAX).sum() > 0.5 * pocket.sum()  # before: the pocket was drawn (minus the cleaned band)
    base = np.all(img == 40, -1).sum() - np.all(off == 40, -1).sum()
    assert base > 0.4 * pocket.sum()                                       # the pocket is left open (base shows), not painted



# ---------------------------------------------------------------- F rotation (RENDER.md §8)
def _f_board_tilt(pr, pid, pl):
    """Tilt (deg) of the line fitted to the F side, on the board, against the border line it must lie on."""
    sh = pr.shape(pid)
    k = int(pl["corner"]["k"])
    i = next(i for i, s in enumerate(sh.sides) if s.kind == "F")
    ang, _ = R.f_side_line(sh, i)
    return float(R.wrap_deg(ang + pl["theta_deg"] - 90.0 * ((i + k) % 4)))


def _short_side_border_piece(tmp_path):
    """A border piece (cell (1, 4): N must be F) from a non-rectangular cell: E side 16.5 mm, the rest
    18.5 mm (like P0240 / P0590), scanned turned by 23 deg; returns ``(project, pid)``."""
    prof = _profile(6, 8)
    pp = tmp_path / "puzzle.json"
    prof.save(str(pp))
    pr = Project.create(str(tmp_path / "proj"), str(pp))
    sid = pr.add_scan(None, dpi=300)
    corners = [(0.0, 0.0), (L0, 0.0), (L0, 16.5), (0.0, L0)]          # TL, TR, BR, BL (mm): the F side (top) is straight
    board = make_piece("FTBT", corners=corners, offset=(0, 0)) * MMPP
    scan_mm = transform_contour(board, 23.0, center=board.mean(0)) + np.array([40.0, 40.0])
    cnt = scan_mm / MMPP
    x, y, w, h = cv2.boundingRect(np.round(cnt).astype(np.int32).reshape(-1, 1, 2))
    pid = pr.add_piece(sid, {"index_in_scan": 0, "shape": analyse(cnt, MMPP), "contour": np.round(cnt).astype(np.int32),
                             "bbox": [x - 3, y - 3, w + 6, h + 6], "crop_path": None})
    pr.place(pid, (1, 4), theta_deg=-23.0)
    pr.save()
    return pr, pid


def test_corner_pose_tilts_border_piece_of_short_cell(tmp_path, monkeypatch):
    """Precondition of the F rule: with the corners alone the 4-corner Kabsch against the nominal
    rectangle spreads the short side and tilts the F side off the border line (> 1 deg)."""
    pr, pid = _short_side_border_piece(tmp_path)
    monkeypatch.setattr(R, "F_ROTATION", False)
    pl = R.register_piece(pr, pid, image=False)
    assert pl["method"] == "corners" and pl["rotation"] == "corners"
    assert abs(_f_board_tilt(pr, pid, pl)) > 1.0


def test_f_side_parallel_to_border_after_registration(tmp_path):
    """With ``F_ROTATION`` (module default) the F side of the short-cell border piece lies on the
    border line after :func:`register_piece` (GUI path, no image) and :func:`registered_theta`;
    the body centre stays on the cell centre. Fails with ``F_ROTATION = False``."""
    pr, pid = _short_side_border_piece(tmp_path)
    pl = R.register_piece(pr, pid, image=False)
    assert pl["method"] == "corners"
    assert abs(_f_board_tilt(pr, pid, pl)) < 0.2
    assert pl["dx_mm"] == 0.0 and pl["dy_mm"] == 0.0
    assert abs(float(R.wrap_deg(R.registered_theta(pr, pid) - pl["theta_deg"]))) < 1e-9


def _f_board_offset(pr, pid, pl):
    """Signed distance (mm, + = outside the board) of the F line (8-92 % fit, midpoint) from the border line."""
    sh = pr.shape(pid)
    k = int(pl["corner"]["k"])
    i = next(i for i, s in enumerate(sh.sides) if s.kind == "F")
    assert R.DIRS[(i + k) % 4] == "N"
    q = R._apply(R.placement_matrix(pl, pr.profile), R.f_side_fit(sh, i)["mid_mm"])[0]
    return -float(q[1])                                                # N border of row 1: y = 0, outward = -y


def test_f_side_on_border_line_for_short_cell(tmp_path, monkeypatch):
    """With ``F_TRANSLATION`` the F line of the short-cell border piece lies on the target line (border
    + silhouette offset outside, ``F_TARGET_GROW``) within 0.1 mm, still parallel; the move is normal to
    the border only (dx = 0 on an N border) and is recorded in ``f_offset``. Off: the corner centroid
    leaves it ~0.7 mm off (the RENDER.md §9 defect). Target ``borda``: on the border line itself."""
    pr, pid = _short_side_border_piece(tmp_path)
    grow = R._grow(pr.profile)
    monkeypatch.setattr(R, "F_TRANSLATION", False)
    off = R.register_piece(pr, pid, image=False)
    assert off["dx_mm"] == 0.0 and off["dy_mm"] == 0.0 and "f_offset" not in off
    assert abs(_f_board_offset(pr, pid, off) - grow) > 0.3
    monkeypatch.setattr(R, "F_TRANSLATION", True)
    pl = R.register_piece(pr, pid, image=False)
    assert pl["method"] == "corners" and pl["rotation"] == "F"
    assert abs(_f_board_offset(pr, pid, pl) - grow) < 0.1
    assert abs(_f_board_tilt(pr, pid, pl)) < 0.2
    assert pl["dx_mm"] == 0.0 and abs(pl["dy_mm"]) > 0.3
    (i, dr, e), = pl["f_offset"]["per_side"]
    assert dr == "N" and abs(pl["dy_mm"] - e) < 1e-9                   # N: outward normal (0, -1), d = -e n
    monkeypatch.setattr(R, "F_TARGET_GROW", False)
    pb = R.register_piece(pr, pid, image=False)
    assert abs(_f_board_offset(pr, pid, pb)) < 0.1


def test_drop_f_normal_keeps_border_offset():
    """A later move (image refinement, :func:`relax`) loses its component normal to a used F side:
    the F line stays on its target; tangential moves pass; corners lose both."""
    fo = {"per_side": [(0, "N", 0.4)], "dx_mm": 0.0, "dy_mm": -0.4}
    assert np.allclose(R._drop_f_normal([0.3, 0.2], fo), [0.3, 0.0])
    assert np.allclose(R._drop_f_normal([0.3, 0.2], {"per_side": [(0, "N", 0.1), (3, "W", 0.2)]}), [0.0, 0.0])
    assert np.allclose(R._drop_f_normal([0.3, 0.2], None), [0.3, 0.2])


def test_placements_cache_stale_when_f_translation_switches(tmp_path, monkeypatch):
    """``placements.json`` written under another F_TRANSLATION / target is ignored (the piece is registered
    on the fly), so switching the rule reaches the GUI."""
    pr, pid = _short_side_border_piece(tmp_path)
    monkeypatch.setattr(R, "F_TRANSLATION", False)
    R.save_placements(pr, {"log_len": 1, "version": R.PLACEMENTS_VERSION, "placements": {pid: {"theta_deg": 1.0}}})
    assert pid in R.load_placements(pr)["placements"]
    monkeypatch.setattr(R, "F_TRANSLATION", True)
    assert R.load_placements(pr)["placements"] == {}
    R.save_placements(pr, {"log_len": 1, "version": R.PLACEMENTS_VERSION, "placements": {pid: {"theta_deg": 1.0}}})
    assert pid in R.load_placements(pr)["placements"]
    monkeypatch.setattr(R, "F_TARGET_GROW", not R.F_TARGET_GROW)
    assert R.load_placements(pr)["placements"] == {}


# ---------------------------------------------------------------- rebuild of the assets (force_scans)
def _synthetic_sheet(rects):
    bg = np.full((1000, 1400, 3), (40, 160, 60), np.uint8)
    for x, y, w, h, col in rects:
        bg[y:y + h, x:x + w] = col
    return bg


_RECTS = [(940, 310, 220, 210, (210, 170, 30)), (300, 320, 220, 210, (200, 40, 40)), (620, 330, 220, 210, (40, 60, 200))]


def _ingested(tmp_path):
    from src.leitura.ingest import ingest_scan
    scan = tmp_path / "scan.png"
    Image.fromarray(_synthetic_sheet(_RECTS)).save(scan)
    pp = tmp_path / "puzzle.json"
    PuzzleProfile(id="t", grid={"cols": 6, "rows": 4}, symmetry={"type": "rot180"}).save(str(pp))
    pr = Project.create(str(tmp_path / "proj"), str(pp))
    r = ingest_scan(pr, str(scan), lote=1)
    assert "error" not in r and len(r["pieces"]) == 3
    return pr, r["scan_id"]


def _fake_segment(rects):
    """``segment_scan`` of another (in-memory) sheet, whatever photo it is given (the sha256 check stays real)."""
    from src.leitura.segmentation import segment_scan

    def seg(photo, dpi=300, normalize_rotation=False):
        return segment_scan(Image.fromarray(_synthetic_sheet(rects)), dpi=dpi, normalize_rotation=normalize_rotation)
    return seg


def test_rebuild_force_scans_records_resegmented_piece(tmp_path):
    pr, sid = _ingested(tmp_path)
    red = next(p for p in pr.pieces.values() if p.bbox[0] < 400)          # the (300, 320) rectangle
    others = {p.id: (list(p.bbox), p.area_mm2) for p in pr.pieces.values() if p.id != red.id}
    with np.load(pr.p("pieces", f"{sid}.npz")) as z:
        before = {k: z[k] for k in z.files}
    w_crop = pr.crop_rgba(red.id).shape[1]
    n_log = len(pr.events())
    grown = [r if r[0] != 300 else (300, 320, 240, 210, r[4]) for r in _RECTS]     # 20 px wider: bbox IoU ~0.92
    out = R.rebuild_assets(pr, force_scans=[sid], segment=_fake_segment(grown), clean=False, register=False)
    assert out["errors"] == [] and [c["piece"] for c in out["changed"]] == [red.id]
    c = out["changed"][0]
    assert abs(c["bbox_new"][2] - c["bbox_old"][2] - 20) <= 3 and c["area_new"] > c["area_old"]
    evs = pr.events()[n_log:]
    assert [e["action"] for e in evs] == ["piece_resegmented"] and evs[0]["piece"] == red.id
    assert evs[0]["motivo"] == "recover_bays"
    q = Project.open(pr.path)
    assert q.piece(red.id).bbox == c["bbox_new"] and q.piece(red.id).area_mm2 == c["area_new"]
    assert {pid: (list(q.piece(pid).bbox), q.piece(pid).area_mm2) for pid in others} == others
    assert q.check_invariants(disk=True) == []
    with np.load(q.p("pieces", f"{sid}.npz")) as z:
        after = {k: z[k] for k in z.files}
    assert not np.array_equal(after[f"{red.id}__contour_px"], before[f"{red.id}__contour_px"])
    for pid in others:                                                     # unchanged pieces keep their arrays
        assert np.array_equal(after[f"{pid}__contour_px"], before[f"{pid}__contour_px"])
    assert q.crop_rgba(red.id).shape[1] - w_crop == c["bbox_new"][2] - c["bbox_old"][2]
    # the same segmentation again: nothing to record
    out2 = R.rebuild_assets(q, force_scans=[sid], segment=_fake_segment(grown), clean=False, register=False)
    assert out2["errors"] == [] and out2["changed"] == [] and len(q.events()) == n_log + 1


def test_rebuild_force_scans_aborts_sheet_when_count_changes(tmp_path):
    pr, sid = _ingested(tmp_path)
    npz = pr.p("pieces", f"{sid}.npz")
    st = (os.path.getsize(npz), os.path.getmtime(npz), len(pr.events()))
    crops = {p.id: os.path.getmtime(pr.p(p.crop_path)) for p in pr.pieces.values()}
    extra = _RECTS + [(300, 700, 220, 210, (230, 230, 230))]
    out = R.rebuild_assets(pr, force_scans=[sid], segment=_fake_segment(extra), clean=False, register=False)
    assert out["changed"] == [] and len(out["errors"]) == 1 and "contagem" in out["errors"][0]
    assert (os.path.getsize(npz), os.path.getmtime(npz), len(pr.events())) == st
    assert {pid: os.path.getmtime(pr.p(pr.piece(pid).crop_path)) for pid in crops} == crops
    moved = [(r[0], r[1] + 400, *r[2:]) if r[0] == 300 else r for r in _RECTS]     # same count, a box moved away
    out = R.rebuild_assets(pr, force_scans=[sid], segment=_fake_segment(moved), clean=False, register=False)
    assert out["changed"] == [] and len(out["errors"]) == 1 and "ordem" in out["errors"][0]
    assert len(pr.events()) == st[2]


# ---------------------------------------------------------------- stale assets (log pulled, npz/crops not)
def test_stale_assets_empty_on_coherent_project(tmp_path):
    pr, sid = _ingested(tmp_path)
    st = R.stale_assets(pr)
    assert st["n_pecas"] == 0 and st["n_folhas"] == 0 and st["sheets"] == {}


def _shrink_npz_contour(pr, sid, pid, f=0.85):
    npz = pr.p("pieces", f"{sid}.npz")
    with np.load(npz) as z:
        d = {k: z[k] for k in z.files}
    c = d[f"{pid}__contour_px"].astype(float)
    ctr = c.mean(0)
    d[f"{pid}__contour_px"] = np.round((c - ctr) * f + ctr).astype(np.int32)
    np.savez_compressed(npz, **d)


def test_stale_assets_lists_shrunk_contour_and_rebuild_stale_restores(tmp_path):
    pr, sid = _ingested(tmp_path)
    pid = sorted(pr.pieces)[1]
    with np.load(pr.p("pieces", f"{sid}.npz")) as z:
        good = z[f"{pid}__contour_px"].copy()
    _shrink_npz_contour(pr, sid, pid)
    st = R.stale_assets(pr)
    assert st["n_folhas"] == 1 and st["sheets"][sid]["pecas"] == [pid]
    assert {"bbox", "área"} <= set(st["pecas"][pid])
    n_log = len(pr.events())
    out = R.rebuild_stale(pr, progress=None)
    assert out["folhas"] == [sid] and out["pecas"] == [pid] and out["errors"] == []
    assert out["eventos"] == 0 and out["aviso"] is None and out["depois"]["n_pecas"] == 0
    assert len(pr.events()) == n_log
    q = Project.open(pr.path)
    assert R.stale_assets(q)["n_pecas"] == 0 and q.check_invariants(disk=True) == []
    with np.load(q.p("pieces", f"{sid}.npz")) as z:
        assert np.array_equal(z[f"{pid}__contour_px"], good)


def test_stale_assets_crop_of_other_size_is_refreshed(tmp_path):
    pr, sid = _ingested(tmp_path)
    pid = sorted(pr.pieces)[0]
    fp = pr.p(pr.piece(pid).crop_path)
    good = np.asarray(Image.open(fp)).copy()
    Image.fromarray(np.ascontiguousarray(good[5:-5, 5:-5])).save(fp)
    st = R.stale_assets(pr)
    assert st["pecas"] == {pid: ["recorte"]}
    out = R.rebuild_stale(pr, progress=None)
    assert out["eventos"] == 0 and out["depois"]["n_pecas"] == 0
    assert np.array_equal(np.asarray(Image.open(fp)), good)


def test_clean_or_crop_ignores_stale_clean_file(tmp_path):
    pr, sid = _ingested(tmp_path)
    pid = sorted(pr.pieces)[0]
    crop = pr.p(pr.piece(pid).crop_path)
    fresh = R._clean_or_crop(pr, pid)                       # no render/clean: computed on the fly
    os.makedirs(pr.p("render", "clean"), exist_ok=True)
    fp = pr.p("render", "clean", f"{pid}.png")
    bogus = np.zeros_like(fresh)
    bogus[..., 0] = 255
    bogus[..., 3] = 255
    Image.fromarray(bogus).save(fp)
    t = os.path.getmtime(crop)
    os.utime(fp, (t - 100, t - 100))                         # older than the crop -> stale
    assert np.array_equal(R._clean_or_crop(pr, pid), fresh) and not os.path.exists(fp)
    Image.fromarray(bogus[2:, 2:]).save(fp)                  # newer but another size -> stale
    assert np.array_equal(R._clean_or_crop(pr, pid), fresh) and not os.path.exists(fp)
    Image.fromarray(bogus).save(fp)                          # newer and same size -> used as is
    os.utime(fp, (t + 100, t + 100))
    assert np.array_equal(R._clean_or_crop(pr, pid), bogus)


def test_clean_or_crop_survives_clean_file_deleted_by_another_thread(tmp_path, monkeypatch):
    """Ronda 2 do detalhe: com as regiões compostas fora do rlock, outro fio pode apagar um ``render/clean`` velho
    entre o ``exists`` e o ``getmtime`` (visto no arranque de uma cópia: a composição do tabuleiro inteiro morreu
    com FileNotFoundError). Um ficheiro que desaparece conta como velho: a peça limpa-se na hora."""
    pr, sid = _ingested(tmp_path)
    pid = sorted(pr.pieces)[0]
    fresh = R._clean_or_crop(pr, pid)
    os.makedirs(pr.p("render", "clean"), exist_ok=True)
    fp = pr.p("render", "clean", f"{pid}.png")
    Image.fromarray(np.zeros_like(fresh)).save(fp)
    real = os.path.getmtime

    def gone(path):
        if os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(fp)):
            os.remove(fp)                                       # the other thread got there first
            raise FileNotFoundError(path)
        return real(path)
    monkeypatch.setattr(R.os.path, "getmtime", gone)
    assert np.array_equal(R._clean_or_crop(pr, pid), fresh) and not os.path.exists(fp)


# ---------------------------------------------------------------- manual pose («Editar posicionamento»)
def _mark_piece(pr, pid):
    """Paint a purple mark halfway between the body centre and a corner of ``pid``'s crop; ``(mark_mm, pivot)``."""
    from src.encaixe.query import _body_center
    p = pr.piece(pid)
    sh = pr.shape(pid)
    piv = _body_center(sh)
    mark_mm = piv + 0.5 * (sh.c[sh.corners[0]] - piv)
    fp = pr.p(p.crop_path)
    rgba = np.asarray(Image.open(fp).convert("RGBA")).copy()
    cx, cy = np.round(mark_mm / MMPP - np.asarray(p.bbox[:2], float)).astype(int)
    r = int(round(1.5 / MMPP))
    rgba[cy - r:cy + r, cx - r:cx + r, :3] = (120, 0, 160)
    Image.fromarray(rgba).save(fp)
    return mark_mm, piv


def _mark_at(pr, cell, ppc=200.0):
    img = R.compose_board(pr, ppc, region=(cell[0], cell[1], cell[0], cell[1]), layers=("pieces",))
    ppm = ppc / float(pr.profile.cell_mm["w"])
    ys, xs = np.nonzero(np.abs(img.astype(int) - (160, 0, 120)).max(-1) < 25)
    assert len(xs) > 100
    origin = np.array([(cell[1] - 1) * pr.profile.cell_mm["w"], (cell[0] - 1) * pr.profile.cell_mm["h"]])
    return np.array([xs.mean(), ys.mean()]) / ppm + origin, img


def test_register_piece_returns_manual_pose_and_board_draws_it(tmp_path):
    from test_query import _project
    pr, placed, tw, dec = _project(tmp_path)
    cell = (2, 3)
    mark_mm, piv = _mark_piece(pr, placed)
    auto = R.register_piece(pr, placed, art=None, image=False)
    assert auto["method"] != "manual" and not auto.get("manual")
    key0 = R._entry_key(pr, placed)
    got0, img0 = _mark_at(pr, cell)
    want0 = R._R(auto["theta_deg"]) @ (mark_mm - np.asarray(auto["pivot_mm"])) + R.cell_centre_mm(pr.profile, *cell)
    assert np.linalg.norm(got0 - want0) < 1.0
    th, dx, dy = auto["theta_deg"] + 25.0, 1.5, -1.0
    pr.set_pose(placed, th, dx, dy, pivot_mm=auto["pivot_mm"])
    e = R.register_piece(pr, placed, art=None, image=True)
    assert e["method"] == "manual" and e["manual"] is True and e["rotation"] == "manual" and e["image"] is None
    assert abs(R.wrap_deg(e["theta_deg"] - th)) < 1e-9 and (e["dx_mm"], e["dy_mm"]) == (dx, dy)
    assert e["pivot_mm"] == auto["pivot_mm"] and e["theta0"] == pr.piece(placed).theta_deg
    # corner.k: the assignment whose corner rotation is closest to theta (here the automatic one, 25° away)
    assert e["corner"]["k"] == auto["corner"]["k"] and e["corner"]["residual_mm"] is None
    a2 = R.register_piece(pr, placed, art=None, image=False, manual=False)
    assert a2["theta_deg"] == auto["theta_deg"] and a2["manual_ignorada"] is True and not a2.get("manual")
    assert R._entry_key(pr, placed) != key0
    assert R.effective_pose(pr, placed, {placed: dict(auto, key=key0)})["method"] == "manual"   # stale entry dropped
    # the board shows the manual pose, also when handed the stale automatic entry
    want = R._R(th) @ (mark_mm - np.asarray(auto["pivot_mm"])) + R.cell_centre_mm(pr.profile, *cell) + np.array([dx, dy])
    got, img = _mark_at(pr, cell)
    assert np.linalg.norm(got - want) < 1.0, (got, want)
    img2 = R.compose_board(pr, 200.0, region=(2, 3, 2, 3), layers=("pieces",), placements={placed: auto})
    assert np.array_equal(img2, img)
    assert not np.array_equal(img, img0)
    assert R.registered_theta(pr, placed) == e["theta_deg"]
    assert "1 peças com pose manual" in R.manual_pose_note(pr)


def test_relax_keeps_manual_pose_and_seam_gaps_see_candidate(tmp_path):
    from test_consistency import _row_project
    pr, ids = _row_project(tmp_path)
    c, a, b = ids["C"], ids["A"], ids["B"]
    pl = {q: R.register_piece(pr, q, art=None, image=False) for q in (c, a, b)}
    g0 = {g["dir"] + g["a"]: g["gap_mm"] for g in R.seam_gaps(pr, pl)}
    # the candidate of the pose editor: A 1 mm towards B
    cand = R.candidate_entry(pr, a, pl[a]["theta_deg"], 1.0, 0.0)
    assert cand["method"] == "manual" and cand["corner"]["k"] == pl[a]["corner"]["k"]
    g1 = {g["dir"] + g["a"]: g["gap_mm"] for g in R.seam_gaps(pr, dict(pl, **{a: cand}), shapes={})}
    # A-B closes and C-A opens by the same amount; the median over a tab / blank side moves ~0.67 mm per mm
    # (the side is not normal to the move everywhere), measured 0.96 -> 0.289 / 1.631
    assert g0["E" + a] - g1["E" + a] > 0.5 and g1["E" + c] - g0["E" + c] > 0.5
    assert abs((g0["E" + a] - g1["E" + a]) - (g1["E" + c] - g0["E" + c])) < 0.05
    # relax never moves a manual pose (and still moves the others)
    pr.set_pose(a, pl[a]["theta_deg"], 0.45, 0.0)
    pm = dict(pl, **{a: R.register_piece(pr, a, art=None, image=False)})
    out = R.relax(pr, pm)
    assert (out[a]["dx_mm"], out[a]["dy_mm"]) == (0.45, 0.0) and not out[a].get("relaxed")
    assert out[b].get("relaxed") or out[c].get("relaxed")


def test_display_crop_uses_the_painted_edge(tmp_path):
    """A2: a piece whose last override line carries ``aresta_px`` is shown with that edge (alpha = the edge,
    inside the crop's own alpha, no fringe / shadow rule); a piece without one keeps the cleaned crop."""
    from src.desenho import overrides as OV
    from test_query import _project
    pr, placed, tw, dec = _project(tmp_path)
    before = R.piece_rgba_for_display(pr, placed)
    c = OV.resample_closed(pr.contour_px(placed), 12.0)
    edge = (c - c.mean(0)) * 0.9 + c.mean(0)
    rec = OV.append_override(pr, placed, np.asarray(pr.contour_px(placed), float),
                             extra={"metodo": "tracos", "aresta_px": edge, "convencao": OV.CONVENCAO_ARESTA,
                                    "indice": OV.INDICE_AUTOMATICO})
    assert "error" not in rec and R.has_aresta(pr, placed) and not R.has_aresta(pr, tw)
    ar = R.aresta_rgba(pr, placed)
    crop = pr.crop_rgba(placed)
    assert ar.shape == crop.shape
    n_edge = (ar[..., 3] > 0).sum()
    assert abs(n_edge / (crop[..., 3] > 0).sum() - 0.81) < 0.03                    # 0.9² of the index area
    shown = R.piece_rgba_for_display(pr, placed)
    assert np.array_equal(shown[..., 3] > 0, ar[..., 3] > 0)
    assert (before[..., 3] > 0).sum() > n_edge
    assert np.array_equal(R._clean_or_crop(pr, tw), R.clean_crop(pr.crop_rgba(tw), pr.profile.background_lab,
                                                                 R._scan_mmpp(pr, pr.piece(tw).scan_id)))
