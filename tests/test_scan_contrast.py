"""Synthetic scan regressions independent of the local photo collection."""
import cv2
import numpy as np
from PIL import Image

from src import scan_face, segmentation as sg, shape, sombra
from synth import MMPP, interlocked_scan, meadow_scan


def _piece(m):
	c = max(cv2.findContours(np.uint8(m), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
	return dict(contour=c[:, 0], area_px=np.count_nonzero(m), is_cluster=False, refined=True)


def _recover(pieces, mask, rgb):
	lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
	sg._full_scan_regions(pieces, np.uint8(mask) * 255, lab, rgb, MMPP, 0.02, False)


def test_dark_lobe_beyond_band_on_print_close_to_paper():
	"""The full-res evidence connects a lobe dropped by the working detection."""
	img, masks, _ = meadow_scan()
	gt = masks[0]
	broken = gt.copy()
	broken[:417] = False
	p = _piece(broken)
	_recover([p], gt, np.asarray(img))
	assert p["regiao_mm2"] > 60
	assert p["area_px"] >= 0.99 * gt.sum()
	assert shape.analyse(p["contour"], MMPP).ok


def test_print_with_the_mean_colour_of_the_paper():
	"""Colour alone misses a printed area. Its local halftone survives erosion."""
	bg = np.float32([180, 95, 160])
	lab = np.full((300, 300, 3), bg)
	lab[90:210, 80:210, 0] += np.tile([-22, 22], (120, 65))
	m = sg._scan_open_mask(lab, bg, 28, 5)
	assert not m.any()
	assert sg._scan_texture_mask(lab, MMPP)[120:180, 100:180].all()
	# The conventional gain still rejects the patch because its median
	# distance is too low. The high-pass test can follow the attached ink.
	assert not sg._scan_texture_gain(m, lab, MMPP, bg, 28).any()
	rgb = cv2.cvtColor(np.uint8(lab), cv2.COLOR_LAB2RGB)
	body = np.zeros(m.shape, np.uint8)
	body[106:210, 80:210] = 1
	grown = scan_face._printed_patch(rgb, body, MMPP)
	assert grown[96:106, 90:200].all() and not grown[:80].any()


def test_broken_white_stripe_inside_the_frame():
	lab = np.full((700, 500, 3), [181, 166, 162], np.float32)
	lab[:, -20:-13] = [231, 125, 137]
	lab[285:293, -20:-13] = [181, 166, 162]
	lab[150:245, :18] = [249, 128, 128]  # short light shoulder
	s = sg._broken_strip(lab, MMPP)
	assert s[:, -17].all() and not s[:, :20].any()
	assert not s[:, 60:-60].any()


def test_dark_piece_shadow_is_removed_without_recolouring():
	"""Identical black ink and shadow. Their direction separates them."""
	p = np.zeros((330, 330), np.uint8)
	p[50:270, 50:270] = 1
	sil = np.maximum(p, np.roll(p, (12, -12), axis=(0, 1)))
	rgb = np.where(sil[..., None] > 0, np.uint8([8, 8, 8]), np.uint8([220, 92, 40]))
	original = rgb.copy()
	face = sombra.face_by_shift(sil, MMPP, (12 * MMPP, -12 * MMPP))
	assert np.array_equal(face, p) and np.array_equal(rgb, original)
	assert np.all(rgb[face] == 8)


def test_single_component_with_two_owners_cannot_reassign_a_contact():
	im, gt = interlocked_scan(gap_px=0)
	pieces = [_piece(m) for m in gt[:2]]
	before = [p["contour"].copy() for p in pieces]
	_recover(pieces, gt[0] | gt[1], np.asarray(im))
	assert all(np.array_equal(c, p["contour"]) for c, p in zip(before, pieces))


def test_another_saturated_paper_and_index_contract():
	im, masks, _ = meadow_scan(colour=(60, 110, 30))
	rgb = np.array(im)
	rgb[~np.logical_or.reduce(masks)] = [175, 42, 207]
	r = sg.segment_scan(Image.fromarray(rgb), normalize_rotation=False)
	assert r["count"] == 4
	for gt in masks:
		p = max(r["pieces"], key=lambda a: cv2.contourArea(np.int32(a["contour"])) if
				cv2.pointPolygonTest(np.int32(a["contour"]), tuple(np.mean(np.nonzero(gt), 1)[::-1]), False) >= 0 else 0)
		m = cv2.fillPoly(np.zeros(gt.shape, np.uint8), [np.int32(p["contour"])], 1)
		assert (gt & m).sum() / (gt | m).sum() > 0.98
		assert "face_contour" not in p


def test_flat_side_with_damage_is_not_a_second_socket():
	m = np.zeros((320, 320), np.uint8)
	m[50:270, 50:270] = 1
	m[50:59, 105:110] = 0
	sh = shape.analyse(_piece(m)["contour"], MMPP)
	assert sh.ok and scan_face.shoulder_notches(sh)


def test_lab_threshold_matches_original_float32_formula():
	rng = np.random.default_rng(42)
	lab = rng.integers(0, 256, (400, 400, 3), dtype=np.uint8).astype(np.float32)
	bg = np.float32([191, 82, 176])
	d = np.sqrt((((lab - bg) ** 2) * np.float32([.5, 1, 1])).sum(-1))
	assert np.array_equal(sg._scan_open_mask(lab, bg, 28, 1) > 0, d > 28)


def test_optional_face_leaves_the_index_and_colour_untouched():
	"""Exercise both trained trees, the contact limit and the threaded path."""
	m = np.zeros((320, 320), np.uint8)
	m[50:270, 50:270] = 1
	sil = np.maximum(m, np.roll(m, (12, -12), axis=(0, 1)))
	rgb = np.where(sil[..., None] > 0, np.uint8([8, 8, 8]), np.uint8([220, 92, 40]))
	bg = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[0, 0]
	shifts = [(12 * MMPP, -12 * MMPP)]
	rng = np.random.default_rng(42)
	models = scan_face.train([scan_face.samples(rgb, sil, m, bg, MMPP, shifts, rng)])
	p = _piece(sil)
	p["contacto"] = {"confianca": "baixa"}
	before, original = p["contour"].copy(), rgb.copy()
	scan_face.extract_sheet([p], rgb, bg, MMPP, shifts, models)
	assert np.array_equal(p["contour"], before) and np.array_equal(rgb, original)
	assert "contacto" in p["face_review"]
	face = cv2.fillPoly(np.zeros_like(m), [np.rint(p["face_contour"]).astype(np.int32)], 1)
	assert (face & m).sum() / (face | m).sum() > .97


def test_unobservable_face_is_flagged():
	sil = np.zeros((100, 100), np.uint8)
	rgb = np.zeros((*sil.shape, 3), np.uint8)
	face, why = scan_face.extract(rgb, sil, (0, 128, 128), MMPP, [(1., -1.)], [None, None])
	assert face is None and why == ["sem_borda"]


def test_smoothing_cannot_bridge_a_contact_inside_a_socket():
	sil = np.zeros((320, 320), np.uint8)
	sil[50:270, 50:270] = 1
	sil[50:95, 155:179] = 0
	c = shape._ccw(shape._resample_closed(_piece(sil)["contour"], 720))
	poly = shape._smooth_closed(c, 1.65)

	def raster(p):
		return cv2.fillPoly(np.zeros_like(sil), [np.rint(p).astype(np.int32)], 1)

	assert np.any(raster(poly) > sil)
	clipped = scan_face._clip_contact(poly, sil)
	assert not np.any(raster(clipped) > sil)
	assert raster(clipped)[96, 167]


def test_strip_recovery_is_local_to_the_frame():
	"""A real stripe at the top does not justify deleting ink on the opposite side."""
	lab = np.full((640, 640, 3), [181, 166, 162], np.float32)
	lab[8:15] = [235, 128, 128]
	rgb = cv2.cvtColor(np.uint8(lab), cv2.COLOR_LAB2RGB)
	body = np.zeros(lab.shape[:2], np.uint8)
	body[13:237, 200:422] = 1
	p = _piece(body)
	threshold = body * 255
	threshold[213:] = 0
	sg._full_scan_regions([p], threshold, lab, rgb, MMPP, .02, False)
	c = np.asarray(p["contour"]).reshape(-1, 2)
	assert c[:, 1].min() > 14
	assert c[:, 1].max() == 236


def test_dark_ink_continuation_is_directional_and_bounded():
	"""Dark pixels across the estimated edge support a small correction on the shadow side."""
	mask = np.zeros((320, 320), np.uint8)
	mask[50:270, 50:270] = 1
	c = shape._ccw(shape._resample_closed(_piece(mask)["contour"], 720))
	lab = np.full((320, 320, 3), [175, 85, 165], np.uint8)
	lab[42:278, 42:278] = [5, 128, 128]
	before = lab.copy()
	new = scan_face._protect_edge(c, lab, MMPP, (1., -1.))
	mid = (c[:, 0] > 120) & (c[:, 0] < 190)
	dy = (new - c)[:, 1] * MMPP
	assert .2 < np.median(dy[mid & (c[:, 1] > 250)]) < .35
	assert abs(np.median(dy[mid & (c[:, 1] < 60)])) < .03
	assert np.array_equal(before, lab)


def test_appendage_diameter_is_translation_invariant():
	m = np.zeros((420, 400), np.uint8)
	m[90:310, 80:300] = 1
	m[48:91, 150:155] = 1
	m[304:315, 219:223] = 1
	c = _piece(m)["contour"]
	a = sg._appendage(c, MMPP)
	assert a[0] > 3 and a[1] > 1
	assert a == sg._appendage(c + [1400, 900], MMPP)
