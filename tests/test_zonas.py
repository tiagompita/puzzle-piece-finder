"""Per-cell zone map from the art (src/imagem/zonas.py, 2026-12-11): the sky is what the art shows, not a band of rows."""

import json
import os

import numpy as np
import pytest

from src.encaixe import fit
from src.imagem import zonas
from src.projeto.profile import ZONE_MAP_FILE, PuzzleProfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZONES = {"ceu": {"rows": [1, 3], "dE_p90": 50.0, "rotulo": "céu"}, "terra": {"rows": [4, 8], "dE_p90": None}}


def _prof():
    return PuzzleProfile(id="z", grid={"cols": 8, "rows": 8}, symmetry={"type": "rot180"}, image_zones=ZONES)


def _art():
    """8 x 8 cells of 10 px: smooth light sky with a dark smooth cloud; textured ground whose top is a skyline at
    rows 2 / 4 (columns 1-4 / 5-8) as seen by the grid."""
    rng = np.random.default_rng(0)
    im = np.zeros((80, 80, 3), np.uint8)
    im[:] = (150, 190, 235)                                   # sky (L* ≈ 75)
    im[5:12, 10:30] = (90, 95, 105)                            # dark cloud, smooth: still sky (inside the sky)
    ground = rng.integers(0, 120, size=(80, 80, 3)).astype(np.uint8)
    top = np.where(np.arange(80) < 40, 20, 40)                 # skyline px: cell rows 2 / 4
    for x in range(80):
        im[top[x]:, x] = ground[top[x]:, x]
    return im


def test_sky_mask_follows_the_skyline_not_the_rows():
    sky = zonas.sky_mask(_art())
    frac = zonas.cell_fraction(sky, 8, 8)
    assert (frac[0] == 1).all() and (frac[1] >= 0.75).all()    # the dark cloud is sky too; the window eats 2 px at the skyline
    assert (frac[2:4, 4:] >= 0.5).all() and (frac[3:4, :4] == 0).all()
    assert (frac[5:] == 0).all()


def test_zone_map_and_profile(tmp_path):
    p = _prof()
    frac = zonas.cell_fraction(zonas.sky_mask(_art()), 8, 8)
    doc = zonas.zone_map(p, frac)
    assert doc["codigos"] == {"C": "ceu", "T": "terra"}
    assert doc["linhas"][1] == "CCCCCCCC" and doc["linhas"][2] == "TTTTCCCC" and doc["linhas"][4] == "TTTTTTTT"
    p.set_cell_zones(doc)
    assert p.has_zone_rows()
    assert p.zone_of(4, 8) == "ceu"                            # sky below the sky's row band
    assert p.zone_of(3, 1) == "terra"                          # ground inside the sky's row band
    assert p.zone_of(1, 1) == "ceu" and p.zone_of(8, 8) == "terra"
    assert fit.uma_zone_ok(p, (4, 8)) and not fit.uma_zone_ok(p, (3, 1))
    assert fit.zone_of((4, 8), p) == "céu" and fit.zone_of((3, 1), p) == "terra"
    # load() reads the map next to puzzle.json; save() leaves it out of puzzle.json
    p.save(str(tmp_path / "puzzle.json"))
    assert "cell_zones" not in json.loads((tmp_path / "puzzle.json").read_text(encoding="utf-8"))
    assert PuzzleProfile.load(str(tmp_path / "puzzle.json")).cell_zones is None
    zonas.write(doc, str(tmp_path / ZONE_MAP_FILE))
    q = PuzzleProfile.load(str(tmp_path / "puzzle.json"))
    assert q.zone_of(4, 8) == "ceu" and q.zone_of(3, 1) == "terra"
    p.set_cell_zones(None)
    assert p.zone_of(4, 8) == "terra" and p.zone_of(3, 1) == "ceu"   # back to the row bands


@pytest.mark.parametrize("bad", [
    {"codigos": {"C": "ceu"}, "linhas": ["C" * 8] * 7},                       # wrong number of lines
    {"codigos": {"C": "ceu"}, "linhas": ["C" * 7] * 8},                       # wrong length
    {"codigos": {"C": "ceu"}, "linhas": ["C" * 7 + "X"] + ["C" * 8] * 7},     # unknown code
    {"codigos": {"C": "nada"}, "linhas": ["C" * 8] * 8},                      # not a zone of image_zones
    {"codigos": {"CC": "ceu"}, "linhas": ["C" * 8] * 8},
])
def test_map_validation(bad):
    with pytest.raises(ValueError):
        _prof().set_cell_zones(bad)


def test_alpes_map_is_the_art_today():
    """The committed map is what src/imagem/zonas.py gives on the art (nobody edits it by hand)."""
    p = PuzzleProfile.load(os.path.join(REPO, "projects", "alpes", "puzzle.json"))
    with open(os.path.join(REPO, "projects", "alpes", ZONE_MAP_FILE), encoding="utf-8") as f:
        saved = json.load(f)
    p.set_cell_zones(None)
    doc, _sky, _frac = zonas.build(p, REPO)
    assert doc["linhas"] == saved["linhas"] and doc["codigos"] == saved["codigos"]
