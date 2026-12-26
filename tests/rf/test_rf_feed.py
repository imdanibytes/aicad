"""The rf kit's losses, taper ranges and margins (#383, #385, #386).

- The printed line's loss against Rogers' published split for 50Ω microstrip on RO4350B at 10GHz (Coonrod, "Circuit
  Materials and High-Frequency Losses of PCBs"): copper and board apart, on three thicknesses. Nothing is fitted.
- A feed's loss from its lines' lengths: by hand for one row, a tree over a series line, a taper under a uniform feed.
- `rf.beam_ok(gain=)` holds the gain with its losses in, and warns `rf-loss-unknown` when none are stated.
- `rf.between` bands every figure over its tapers; `margin` takes a pair; what each refuses."""
import math

import numpy as np
import pytest

from aicad.kits.rf.array import Taper
from aicad.kits.rf.feed import PrintedFeed, line, loss_per_mm

INCH = 25.4


@pytest.mark.parametrize("mil, copper, board", [(20, 0.14, 0.14), (10, 0.27, 0.13), (6.6, 0.42, 0.13)])
def test_a_printed_lines_loss_against_rogers_figures(mil, copper, board):
    """dB/in at 10GHz: RO4350B, design Dk 3.66, Df 0.0037, foil 2.8µm RMS."""
    got = [x * INCH for x in loss_per_mm(10e9, 50, 3.66, mil * 0.0254, 0.0037, 2.8)]
    assert got[0] == pytest.approx(copper, rel=0.15)
    assert got[1] == pytest.approx(board, rel=0.10)


def test_a_lines_width_and_permittivity_are_the_usual_ones():
    """50Ω on 0.508mm RO4003C is about 1.1 to 1.2mm wide, its εeff between air's and the board's."""
    w, eff = line(50, 3.55, 0.508)
    assert 1.05 < w < 1.2 and (1 + 3.55) / 2 < eff < 3.55


def _feed(*routes, rough=None):
    return PrintedFeed(routes, "ro4003c", 0.508, 50, rough, er=3.55, tan_d=0.0027)


def test_a_feeds_loss_follows_its_lines_lengths():
    xs, one = np.array([-30.0, -10.0, 10.0, 30.0]), np.array([0.0])
    per = sum(loss_per_mm(10e9, 50, 3.55, 0.508, 0.0027, 2.8))
    even = np.ones((1, 4))
    tree = _feed("tree", "tree").losses(10e9, xs, one, even)
    assert tree[1] == pytest.approx(30 * per)
    series = _feed("series", "tree").losses(10e9, xs, one, even)
    by_hand = 10 * math.log10((10 ** (per * 1.0) + 10 ** (per * 3.0)) / 2)
    assert series[1] == pytest.approx(by_hand)
    assert series[0] < series[1] < series[2] and series[1] < tree[1]
    # less power goes the long way when the outer elements get less
    tapered = _feed("series", "tree").losses(10e9, xs, one, np.array([[0.3, 1.0, 1.0, 0.3]]))
    assert tapered[1] < series[1]
    assert _feed("series", "tree", rough=0.0).losses(10e9, xs, one, even)[1] == series[0]


def test_rows_fed_apart_lose_their_own_lines_alone_and_what_is_stated_beyond():
    from dataclasses import replace

    from aicad.kits.rf.feed import StatedLoss

    xs, ys, even = np.array([-30.0, -10.0, 10.0, 30.0]), np.array([-20.0, 20.0]), np.ones((2, 4))
    rows = _feed("series", "apart").losses(10e9, xs, ys, even)
    assert rows == pytest.approx(_feed("series", "tree").losses(10e9, xs, np.array([0.0]), even[:1]))
    more = replace(_feed("series", "apart"), beyond=StatedLoss(0, 2)).losses(10e9, xs, ys, even)
    assert more == pytest.approx((rows[0], rows[1] + 1, rows[2] + 2))


def _solve(tmp_path, body, checks, material=""):
    from aicad.analyse import analyse
    from aicad.cache import BuildCache

    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text('[project]\nprocess = "none"\nmaterial = "aluminium_6061"\n'
                                           f'[materials.ro4003c]\ndensity = "1.79g/cm3"\n{material}')
    lines = "".join(f"        yield {c}\n" for c in checks)
    (tmp_path / "parts" / "a.py").write_text(
        "from aicad import Assembly, mm\nfrom aicad.kits import rf\n\n\nclass Ant(rf.PatchArray):\n"
        f"    freq = 10 * rf.GHz\n    elements = (4, 2)\n    substrate = \"ro4003c\"\n{body}\n\n"
        f"class Holder(Assembly):\n    def build(self):\n        self.ant = Ant()\n\n    def checks(self):\n{lines}\n\n"
        "__main_part__ = Holder\n")
    return analyse("parts/a.py", tmp_path, cache=BuildCache.for_root(tmp_path))


def _of(out, facet):
    [(_, fv)] = out.of(facet)
    [(k, v)] = fv.values.items()
    return v, fv.bands[k]


def test_gain_is_directivity_less_the_feeds_loss(tmp_path):
    out = _solve(tmp_path, "    feed = rf.feed_loss(1, 3)", ["rf.pattern(self.ant)", "rf.beam_ok(self.ant, gain=13)"])
    assert not out.errors, out.errors
    (d, _), (g, (lo, hi)), (loss, band) = (_of(out, f) for f in ("directivity", "gain", "loss"))
    assert (loss, band) == (2, (1, 3))
    assert g == pytest.approx(d - 2) and (lo, hi) == pytest.approx((d - 3, d - 1))
    assert d > 13 > hi - 2  # the limit its directivity meets
    beam = out.results[1]
    assert (beam.status, beam.warns or beam.code) == (("pass", "rf-beam-band") if hi >= 13 else ("fail", "rf-beam"))


def test_a_gain_met_with_no_losses_stated_warns(tmp_path):
    out = _solve(tmp_path, "", ["rf.pattern(self.ant)", "rf.beam_ok(self.ant, gain=10)"])
    pattern, beam = out.results
    assert "directivity" in pattern.message and "not stated" in pattern.message
    assert (beam.status, beam.warns) == ("pass", "rf-loss-unknown")


def test_a_gain_over_its_directivity_fails_whatever_its_losses(tmp_path):
    out = _solve(tmp_path, "", ["rf.pattern(self.ant)", "rf.beam_ok(self.ant, gain=40)"])
    assert (out.results[1].status, out.results[1].code) == ("fail", "rf-beam")


def test_a_taper_between_two_bands_every_figure(tmp_path):
    from aicad.kits.rf.array import Array, ElementPattern, TaperRange, beam
    from aicad.kits.rf.rf_solve import ArrayView

    out = _solve(tmp_path, "    taper = rf.between(rf.uniform, rf.taylor(-30), likely=rf.taylor(-25))",
                 ["rf.pattern(self.ant)"])
    assert not out.errors, out.errors
    width, (narrow, wide) = _of(out, "beamwidth")
    assert narrow[0] < width[0] < wide[0]
    lobe, (least, most) = _of(out, "sidelobe")
    assert least <= lobe <= most and least < most
    rng = TaperRange(Taper("taylor", -25), (Taper(), Taper("taylor", -30)))
    view = ArrayView((1e10,) * 3, 4, 2, 15, 15, ElementPattern("aperture"), (rng, Taper()), None, (), (), "", (), "",
                     1, "", None, "")
    assert view.taper_pairs() == [(t, Taper()) for t in (Taper("taylor", -25), Taper(), Taper("taylor", -30))]
    assert beam(view.array(1e10, (0, 0))).gain == beam(
        Array(1e10, 4, 2, 15, 15, ElementPattern("aperture"), Taper("taylor", -25))).gain


def test_a_feed_on_a_board_with_no_loss_tangent_says_so(tmp_path):
    out = _solve(tmp_path, '    feed = rf.printed_feed("tree", "tree", board="fr4", thickness=1.6 * mm)',
                 ["rf.pattern(self.ant)"])
    said = " ".join(str(e) for e in out.errors) + " ".join(r.message for r in out.results)
    assert "no loss_tangent for fr4" in said


def test_a_projects_loss_tangent_takes_the_tables_place(tmp_path):
    feed = '    feed = rf.printed_feed("tree", "tree", board="ro4003c", thickness=0.508 * mm)'
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    low = _of(_solve(tmp_path / "a", feed, ["rf.pattern(self.ant)"]), "loss")[0]
    high = _of(_solve(tmp_path / "b", feed, ["rf.pattern(self.ant)"], "loss_tangent = 0.02\n"), "loss")[0]
    assert high > 2 * low


def test_a_margin_along_each_axis():
    from aicad import build, mm
    from aicad.kits import rf

    class Uneven(rf.PatchArray):
        elements = (4, 2)
        spacing = (18.8 * mm, 21 * mm)
        margin = (9.4 * mm, 10.5 * mm)

    board = build(Uneven()).part.board
    assert (board.width.value, board.depth.value) == pytest.approx((4 * 18.8, 2 * 21))


@pytest.mark.parametrize("call", [
    lambda rf, mm: rf.feed_loss(2, 1), lambda rf, mm: rf.feed_loss(-1),
    lambda rf, mm: rf.printed_feed("star", "tree", board="ro4003c", thickness=0.5 * mm),
    lambda rf, mm: rf.printed_feed("tree", "tree", board="ro4003c", thickness=0.5),
    lambda rf, mm: rf.printed_feed("tree", "tree", board="ro4003c", thickness=0.5 * mm, impedance=0),
    lambda rf, mm: rf.printed_feed("tree", "tree", board="ro4003c", thickness=0.5 * mm, beyond=2),
    lambda rf, mm: rf.between(rf.uniform, -30, likely=rf.uniform)])
def test_what_a_feed_or_a_taper_refuses(call):
    from aicad import mm
    from aicad.core.graph import ModelError
    from aicad.kits import rf

    with pytest.raises(ModelError):
        call(rf, mm)
