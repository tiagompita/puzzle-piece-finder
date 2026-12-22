"""Image test by rank per zone (ronda 2026-12-06, src/imagem/imagerank.py, docs/diagnostico/imagem/ZONAS_CRITERIOS.md)."""

import numpy as np
import pytest

import synth
from src.encaixe import fit
from src.imagem import imagerank
from src.imagem.locate import snap_theta
from src.projeto.profile import PuzzleProfile
from src.encaixe.twin import TwinItem, find_twin
from test_twin import _decoys_img, _image_world, _item

ROWS, COLS = 6, 8


def _zoned(prof, *, vale_rank=None, vale_p90=None):
    d = prof.to_dict()
    vale = {"rows": [4, 6], "dE_p90": vale_p90, "rotulo": "vale/aldeia"}
    if vale_rank is not None:
        vale.update(vale_rank)
    d["image_zones"] = {"ceu": {"rows": [1, 3], "dE_p90": 15.0, "rotulo": "céu"}, "vale": vale}
    return PuzzleProfile.from_dict(d)


# ---------------------------------------------------------------- profile
def test_zone_rank_reads_and_defaults():
    p = _zoned(synth.profile(ROWS, COLS), vale_rank={"rank_q": 0.05})
    assert p.zone_rank("vale") == {"q": 0.05, "estado": "a_testar", "blur_px": None}
    assert p.zone_rank("ceu") is None and p.zone_rank(None) is None and p.zone_rank("nada") is None
    assert p.zone_image_decides("ceu") and not p.zone_image_decides("vale")
    p2 = _zoned(synth.profile(ROWS, COLS), vale_rank={"rank_q": 0.1, "rank_estado": "calibrada", "rank_blur_px": 1.5})
    assert p2.zone_rank("vale") == {"q": 0.1, "estado": "calibrada", "blur_px": 1.5}
    assert p2.zone_image_decides("vale")


@pytest.mark.parametrize("bad", [{"rank_q": 0}, {"rank_q": 1.0}, {"rank_q": "0.1"}, {"rank_q": True},
                                 {"rank_q": 0.05, "rank_estado": "ligada"}, {"rank_q": 0.05, "rank_blur_px": -1}])
def test_zone_rank_validation(bad):
    with pytest.raises(ValueError):
        _zoned(synth.profile(ROWS, COLS), vale_rank=bad)


# ---------------------------------------------------------------- rank_pct
def test_rank_pct_excludes_the_3x3():
    sc = np.arange(1, 25, dtype=float).reshape(4, 6)
    mask = np.ones((4, 6), bool)
    sc[0, 0] = 0.5                                   # best of all
    pct, n = imagerank.rank_pct(sc, (1, 1), mask)
    assert pct == 0.0 and n == 24 - 4                # the 2x2 corner of the 3x3 is out
    sc[1, 1] = -1.0                                  # a better neighbour inside the 3x3 does not count
    assert imagerank.rank_pct(sc, (1, 1), mask)[0] == 0.0
    pct, _ = imagerank.rank_pct(sc, (4, 6), mask)    # the worst cell
    assert pct == 1.0
    sc[3, 5] = np.inf
    assert np.isnan(imagerank.rank_pct(sc, (4, 6), mask)[0])


# ---------------------------------------------------------------- rank_test on the synthetic art
def _world():
    prof, rgb, art, q, tw, tcell = _image_world({"type": "rot180"})
    return prof, rgb, art, tw, tcell


def test_rank_test_passes_at_own_cell_and_fails_elsewhere():
    imagerank.clear_cache()
    prof, rgb, art, tw, tcell = _world()
    zp = _zoned(prof, vale_rank={"rank_q": 0.10})
    cont = synth.body_mm("TBTB", deltas=(0.3, -0.2, 0.1, 0.4))
    pts, rgba = synth.scan_piece(rgb, cont, (5, 3), psi=0.0)
    sh = synth.shape_of(pts)
    th = snap_theta(sh, 0.0)[0]
    mmpp = zp.mm_per_px()
    own = imagerank.rank_test(rgba, sh, th, (5, 3), profile=zp, art=art, mm_per_px=mmpp, pid="X")
    assert own["zona"] == "vale" and own["passa"] and own["pct"] == 0.0, own
    far = imagerank.rank_test(rgba, sh, th, (4, 7), profile=zp, art=art, mm_per_px=mmpp, pid="X")
    assert not far["passa"] and far["pct"] > 0.10, far
    # without a pose: the best of 4 rotations everywhere, the own cell still first
    own4 = imagerank.rank_test(rgba, sh, None, (5, 3), profile=zp, art=art, mm_per_px=mmpp)
    assert own4["passa"]
    # a zone without rank_q (the sky) and a profile without zones: no test
    assert imagerank.rank_test(rgba, sh, th, (2, 3), profile=zp, art=art, mm_per_px=mmpp) is None
    assert imagerank.rank_test(rgba, sh, th, (5, 3), profile=prof, art=art, mm_per_px=mmpp) is None
    # blur variant gives the same verdict on solid colours
    zb = _zoned(prof, vale_rank={"rank_q": 0.10, "rank_blur_px": 1.5})
    assert imagerank.rank_test(rgba, sh, th, (5, 3), profile=zb, art=art, mm_per_px=mmpp)["passa"]
    # no crop: never a pass
    assert not imagerank.rank_test(None, sh, th, (5, 3), profile=zp, art=art, mm_per_px=mmpp)["passa"]


# ---------------------------------------------------------------- find_twin
def _twin_world():
    prof, rgb, art, q, tw, tcell = _image_world({"type": "rot180"})
    rng = np.random.default_rng(9)
    pool = [_item(rgb, "T", tw, tcell, 90.0)] + _decoys_img(rgb, 20, rng, [(3, 3), (4, 5), (5, 2)])
    return prof, art, q, tcell, pool


def test_twin_rank_calibrada_accepts_a_testar_does_not():
    imagerank.clear_cache()
    prof, art, q, tcell, pool = _twin_world()
    zc = _zoned(prof, vale_rank={"rank_q": 0.10, "rank_estado": "calibrada"})
    res = find_twin(q, pool, profile=zc, art=art, zone="vale")
    assert res["decision"] == "aceite", res["reasons"]
    assert res["candidates"][0]["image"]["rank"]["passa"]
    assert any(r.startswith("imagem por posto: melhor aqui") for r in res["reasons"]), res["reasons"]
    zt = _zoned(prof, vale_rank={"rank_q": 0.10})
    res2 = find_twin(q, pool, profile=zt, art=art, zone="vale")
    assert res2["decision"] == "ambigua" and res2["decision_shape"] == "aceite"
    assert any("ainda está a ser testada" in r for r in res2["reasons"]), res2["reasons"]
    # no rank test in the zone: the reason of before, unchanged
    res3 = find_twin(q, pool, profile=_zoned(prof), art=art, zone="vale")
    assert any(r.startswith("zona vale/aldeia sem p90 calibrado: a imagem não decide") for r in res3["reasons"])


# ---------------------------------------------------------------- fit: calibration, rule, report
def test_fit_calibration_zonas_rank_and_rule_enabled():
    prof = synth.profile(ROWS, COLS)
    cal0 = fit.FitCalibration.from_profile(_zoned(prof))
    assert cal0.zonas_rank == () and not fit.rule_enabled(cal0, fit.REGRA_ZONA)
    assert "zonas_rank" not in cal0.to_dict()                     # off: the dict of before
    cal = fit.FitCalibration.from_profile(_zoned(prof, vale_rank={"rank_q": 0.05}))
    assert cal.zonas_rank == ("vale",) and fit.rule_enabled(cal, fit.REGRA_ZONA)
    assert cal.to_dict()["zonas_rank"] == ["vale"]
    calc = fit.FitCalibration.from_profile(_zoned(prof, vale_rank={"rank_q": 0.05, "rank_estado": "calibrada"}))
    assert calc.zonas_rank == ()                                   # calibrated: the sky's rules, no card of its own
    assert fit.REGRA_ZONA in fit.TESTAR_RULES and fit.RULE_MAX_FALHAS[fit.REGRA_ZONA] == fit.ZONA_MAX_FALHAS


class _P:
    def __init__(self, profile, events):
        self.profile, self._ev = profile, events

    def events(self):
        return self._ev


def _dec(action, cell, regra=fit.REGRA_ZONA, rank=1):
    return {"action": action, "cell": list(cell), "origin": "buraco", "rank": rank, "regra": regra, "piece": "P"}


def test_zone_rank_report_verdicts():
    prof = _zoned(synth.profile(ROWS, COLS), vale_rank={"rank_q": 0.05})
    ev = [_dec("hole_confirmed", (5, 1))] * 29 + [_dec("hole_rejected", (5, 1))]
    ev += [_dec("hole_confirmed", (2, 1))]                                         # a sky cell: counted in its zone
    ev += [_dec("hole_rejected", (5, 2), regra="testar_2a")]                       # another rule: not counted
    ev += [_dec("hole_rejected", (5, 2), rank=2)]                                  # not rank 1: not counted
    r = fit.zone_rank_report(_P(prof, ev))
    assert r["vale"]["acertos"] == 29 and r["vale"]["falhas"] == 1 and r["vale"]["veredicto"] == "calibrar"
    assert r["vale"]["estado"] == "a_testar"
    assert r["ceu"]["total"] == 1 and r["ceu"]["veredicto"] == "continuar"
    bad = [_dec("hole_confirmed", (5, 1))] * 22 + [_dec("hole_rejected", (5, 1))] * 8
    assert fit.zone_rank_report(_P(prof, bad))["vale"]["veredicto"] == "desligar"
    mid = [_dec("hole_confirmed", (5, 1))] * 27 + [_dec("hole_rejected", (5, 1))] * 3
    assert fit.zone_rank_report(_P(prof, mid))["vale"]["veredicto"] == "continuar"
    assert fit.zone_rank_report(_P(prof, []))["vale"]["total"] == 0


def _hole(sug):
    return {"cell": (5, 1), "m": 1, "sugestao": sug, "reasons": [], "candidates": [{"id": "A", "rank": 1}]}


def test_zone_gate():
    prof_t = _zoned(synth.profile(ROWS, COLS), vale_rank={"rank_q": 0.05})
    prof_c = _zoned(synth.profile(ROWS, COLS), vale_rank={"rank_q": 0.05, "rank_estado": "calibrada"})
    ok = lambda est: (lambda pr, r, cell: {"zona": "vale", "q": 0.05, "estado": est, "pct": 0.01, "n": 50, "passa": True})
    ko = lambda pr, r, cell: {"zona": "vale", "q": 0.05, "estado": "a_testar", "pct": 0.4, "n": 50, "passa": False}
    none = lambda pr, r, cell: None
    # where the image decides nothing changes (the check is not even called)
    r = fit.zone_gate(_P(prof_t, []), _hole("uma_vizinha"), (5, 1), True, check=lambda *a: 1 / 0)
    assert r["sugestao"] == "uma_vizinha" and "imagem_rank" not in r
    # alta and None are never touched
    assert fit.zone_gate(_P(prof_t, []), _hole("alta"), (5, 1), False, check=lambda *a: 1 / 0)["sugestao"] == "alta"
    assert fit.zone_gate(_P(prof_t, []), _hole(None), (5, 1), False, check=lambda *a: 1 / 0)["sugestao"] is None
    # a testar + pass -> REGRA_ZONA, the rule it replaced kept
    r = fit.zone_gate(_P(prof_t, []), _hole("testar_1a"), (5, 1), False, check=ok("a_testar"))
    assert r["sugestao"] == fit.REGRA_ZONA and r["regra_base"] == "testar_1a" and r["imagem_rank"]["passa"]
    assert any("zona a testar" in x for x in r["reasons"])
    # calibrated + pass -> the rule stays
    r = fit.zone_gate(_P(prof_c, []), _hole("uma_vizinha"), (5, 1), False, check=ok("calibrada"))
    assert r["sugestao"] == "uma_vizinha" and "regra_base" not in r
    # fail -> dropped with the rank in the reason; no test -> dropped as before
    r = fit.zone_gate(_P(prof_t, []), _hole("uma_vizinha"), (5, 1), False, check=ko)
    assert r["sugestao"] is None and any("a imagem não confirma (posto 40 %" in x for x in r["reasons"]), r["reasons"]
    r = fit.zone_gate(_P(prof_t, []), _hole("testar_2a"), (5, 1), False, check=none)
    assert r["sugestao"] is None and r["reasons"] == ["a testar: nesta zona a imagem ainda não decide (sem dE_p90 calibrado): não é sugerida"]


def test_rank_keys_do_not_change_the_fit_cache_key():
    import json
    from src.projeto.profile import without_drawing, without_fit_neutral
    old = (b'{\n  "image_zones": {\n    "vale": {"rows": [28, 40], "dE_p90": null, "rotulo": "vale"},\n'
           b'    "nota": "x"}\n}\n')
    new = old.replace(b'"rotulo": "vale"}', b'"rotulo": "vale", "rank_q": 0.02, "rank_estado": "a_testar", "rank_blur_px": null}')
    assert json.loads(new)["image_zones"]["vale"]["rank_q"] == 0.02
    assert without_fit_neutral(new) == without_drawing(old) == old
    other = old.replace(b'"dE_p90": null', b'"dE_p90": 12.0')          # a real change still changes the key
    assert without_fit_neutral(other) != old


def test_real_profile_keeps_the_fit_cache_key():
    """The Alpes profile with the rank test on has the fit key of the file without it (no strip recomputed)."""
    import os
    from src.projeto.profile import without_fit_neutral
    fp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "projects", "alpes", "puzzle.json")
    raw = open(fp, "rb").read()
    if b'"rank_q"' not in raw:
        pytest.skip("perfil sem teste por posto")
    assert b'"rank_q"' not in without_fit_neutral(raw)


def test_rank_test_with_the_scores_already_made():
    """The scores of the localisation answer the same question without comparing the piece again; only when the pose asked
    for is the best one at the cell."""
    from src.imagem.cores import as_scanned
    from src.imagem.locate import body_beta_deg, match_render, match_scores_many
    imagerank.clear_cache()
    prof, rgb, art, tw, tcell = _world()
    zp = _zoned(prof, vale_rank={"rank_q": 0.10})
    pts, rgba = synth.scan_piece(rgb, synth.body_mm("TBTB", deltas=(0.3, -0.2, 0.1, 0.4)), (5, 3), psi=0.0)
    sh, mmpp = synth.shape_of(pts), zp.mm_per_px()
    b = body_beta_deg(sh)
    s = match_scores_many([match_render(rgba, sh, b + 90.0 * k, art, mmpp) for k in range(4)], as_scanned(zp, art))
    made = (s.min(0), s.argmin(0).astype(np.uint8))
    n = []

    def scores():
        n.append(1)
        return made
    th = snap_theta(sh, 0.0)[0]
    kw = dict(profile=zp, art=art, mm_per_px=mmpp)
    for cell in ((5, 3), (4, 7)):
        a, w = imagerank.rank_test(rgba, sh, th, cell, **kw), imagerank.rank_test(rgba, sh, th, cell, scores=scores, **kw)
        assert a["passa"] == w["passa"] == (cell == (5, 3)) and a["n"] == w["n"], (a, w)
    assert n and imagerank._made(scores, sh, th, (5, 3)) is made[0]
    assert imagerank._made(scores, sh, th + 90.0, (5, 3)) is None               # another way round: it has to be compared
    assert imagerank._made(lambda: None, sh, th, (5, 3)) is None                # not compared yet
