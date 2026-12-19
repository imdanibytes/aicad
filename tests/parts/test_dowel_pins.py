"""Dowel pins and screws up through a base (hardware spec §3): ISO 8734 and ISO 2338 pins as sourced bought parts,
`hole.dowel` (reamed H7, slip F7, the class on the drawing; a print's allowance instead), a wood screw's shank hole and
pilot, rule C over a wood screw's inch lengths, and the fab pack finding a screw driven against its clearance hole."""
import pytest

from aicad import M5, WOOD_8, WOOD_8_PAN, Assembly, Box, Holes, Part, build, hole, mm, reach, xyz
from aicad.library.catalogue_search import lookup
from aicad.hole.checks import WOOD_STOCK_MM, derived_length, min_engagement, size_name
from aicad.parts import DOWEL_PINS, DowelPin, PartError, dowel_pin


# --- the pins -------------------------------------------------------------------------------------------------------

def test_every_pin_is_sourced_and_its_band_is_iso_286s():
    for spec in DOWEL_PINS.values():
        src = spec.source_text
        assert "ISO 8734:1997" in src or "ISO 2338:1997" in src, spec.name
        assert spec.lengths and all(a < b for a, b in zip(spec.lengths, spec.lengths[1:])), spec.name
    lo, hi = dowel_pin("ISO 8734 2").limits()
    assert (lo, hi) == pytest.approx((2.002, 2.008))  # m6 at 2mm: +0.002/+0.008
    lo, hi = dowel_pin("ISO 2338 6 h8").limits()
    assert (lo, hi) == pytest.approx((5.982, 6.0))  # h8 at 6mm: 0/-0.018


def test_each_range_runs_between_lengths_of_its_standards_own_series():
    from aicad.parts.pin_data import _2338, _8734, _SERIES_2338, _SERIES_8734

    assert 18 not in _SERIES_8734 and 18 in _SERIES_2338  # ISO 8734 Table 1: 16 then 20; ISO 2338 has 18
    for table, series in ((_8734, _SERIES_8734), (_2338, _SERIES_2338)):
        for d, (_c, lo, hi) in table.items():
            assert lo in series and hi in series, d
    assert dowel_pin("ISO 8734 8").lengths[0] == 20
    assert [_8734[d][0] for d in (1, 3, 6, 20)] == [0.2, 0.5, 1.2, 3.5]  # ISO 8734's own "c ≈" row
    assert "c ≈" in dowel_pin("ISO 8734 8").source_text


def test_a_pin_is_found_by_a_word_naming_it_and_iso_2338_defaults_to_m6():
    names = [i.name for i in lookup("dowel pin")]
    assert "ISO 8734 2" in names and "ISO 2338 6 h8" in names
    assert not [i for i in lookup("pin") if getattr(i, "kind", "") == "dowel_pin"]
    assert dowel_pin("iso 2338 6").name == "ISO 2338 6 m6"
    with pytest.raises(PartError, match="ISO 8734 1 to 20"):
        dowel_pin("ISO 8734 7")


def test_a_pin_comes_at_a_stock_length_and_names_itself_in_the_bom():
    pin = DowelPin("ISO 8734 2", length=12 * mm)
    assert pin.designation == "ISO 8734 2 m6 x 12, type A, hardened steel"
    with pytest.raises(PartError, match="not a stock length: ISO 8734 2 comes in 5, 6, 8"):
        DowelPin("ISO 8734 2", length=11 * mm)


# --- hole.dowel -----------------------------------------------------------------------------------------------------

class Plate(Part):
    process = "cnc"
    material = "steel"
    fit = "press"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 10 * mm)
        self.dowels = Holes(hole.dowel("ISO 8734 4", fit=self.fit), 8 * mm, at=[xyz(x=5 * mm, y=0 * mm)]
                            ).through(self.body.top)


def _callout(part_cls):
    from aicad.drawing.callouts import hole_callouts
    from aicad.hole.kernel.fab_holes import hole_rows
    from aicad.kernel.shop_frame import shop_frame

    r = build(part_cls(), checks=False)
    rows, _ = hole_rows(r.built, shop_frame(r.built, r.profile), r.profile, {})
    [c] = hole_callouts(rows)
    return c


def test_the_press_side_is_reamed_h7_on_the_drawing():
    spec = hole.dowel(DowelPin("ISO 8734 4", length=16 * mm))
    assert spec.purpose == "bore" and spec.resolve("cnc").fit_class == "H7"
    assert spec.resolve("cnc").segments[0].d == pytest.approx(4.0)
    c = _callout(Plate)
    assert c.text == "⌀4 H7 (+0.012/0) ↧8" and not c.gaps, c


def test_the_slip_side_is_f7_and_a_print_takes_its_allowance_instead():
    class Slip(Plate):
        fit = "slip"

    assert _callout(Slip).text.startswith("⌀4 F7 (+0.022/+0.01)")
    printed = hole.dowel("ISO 8734 4", fit="slip").resolve("fdm")
    assert printed.fit_class is None and printed.segments[0].d == pytest.approx(4.4)
    assert hole.dowel("ISO 8734 4").resolve("fdm").segments[0].d == pytest.approx(4.1)
    with pytest.raises(Exception, match="'press'.*'slip'"):
        hole.dowel("ISO 8734 4", fit="snug")


# --- wood screws ----------------------------------------------------------------------------------------------------

def test_a_wood_screws_holes_are_the_makers_charts():
    assert hole.clearance(WOOD_8_PAN).resolve("wood").segments[-1].d == pytest.approx(11 / 64 * 25.4)
    assert hole.pilot(WOOD_8_PAN, "hardwood").resolve("wood").segments[0].d == pytest.approx(25.4 / 8)
    assert hole.pilot(WOOD_8_PAN, "softwood").resolve("wood").segments[0].d == pytest.approx(7 / 64 * 25.4)
    sunk = hole.clearance(WOOD_8, seat="countersink").resolve("wood").segments[0]
    assert sunk.shape == "cone" and sunk.angle == pytest.approx(82)
    with pytest.raises(Exception, match="pan head"):
        hole.clearance(WOOD_8_PAN, seat="countersink")
    with pytest.raises(Exception, match="'hardwood' or 'softwood'"):
        hole.pilot(WOOD_8_PAN, "forming")


def test_rule_c_takes_a_wood_screws_inch_lengths_engaging_three_d():
    pilot = hole.pilot(WOOD_8_PAN, "hardwood")
    least = min_engagement(pilot)[0].value
    assert least == pytest.approx(3 * 0.164 * 25.4) and size_name(WOOD_8_PAN) == "#8"
    assert derived_length(WOOD_8_PAN, 19.0, least, least, 16.0) == (31.75, False)  # the table's buttons: 1-1/4in
    assert derived_length(WOOD_8_PAN, 19.0, least, least, 5.0) == (None, True)
    assert 31.75 in WOOD_STOCK_MM and derived_length(M5, 6.0, 5.0, 5.0, None) == (12.0, False)


# --- a screw up through a base --------------------------------------------------------------------------------------

def _stack(clearance_from_top: bool, screw=M5, depth=None, reached=False, checks=False):
    """A 6mm base, its clearance hole drilled from its top or its underside (`depth` mm deep: blind; None through),
    and a block on it with a blind tap up into its underside: the screw comes up through the base. `reached`: the
    stack declares `reach(base.holes)`; `checks`: the build result, else its screw rows."""

    class Base(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 6 * mm)
            face = self.body.top if clearance_from_top else self.body.bottom
            args = () if depth is None else (depth * mm,)
            self.holes = Holes(hole.clearance(screw), *args, at=[xyz(x=0 * mm, y=0 * mm)]).through(face)

    class Block(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm).at(0 * mm, 0 * mm, 6 * mm)
            self.taps = Holes(hole.tapped(screw), 12 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.bottom)

    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()

        def checks(self):
            if reached:
                yield reach(self.base.holes)

    from aicad.kernel.fab_screws import screw_rows

    r = build(Stack(), checks=checks)
    return r if checks else screw_rows(r.built, r.profile)


@pytest.mark.parametrize("from_top", [True, False])
def test_a_screw_up_through_a_base_is_found_and_sized_by_rule_c(from_top):
    [row], gaps = _stack(from_top)
    assert (row.screw.name, row.length, row.grip, row.source) == ("M5", 12.0, pytest.approx(6.0), "derived"), row
    assert row.path_a.endswith("base") and row.path_b.endswith("block") and not gaps


def test_a_screw_up_into_a_blind_clearance_hole_from_the_far_face_has_no_head_side():
    # drilled 3mm down from the base's top, the hole leaves 3mm of the base under it: the screw from below cannot pass
    [row], gaps = _stack(True, depth=3)
    assert row.length is None and row.grip is None, row
    [gap] = gaps
    assert "blind, 3mm into the 6mm part from its far face" in gap.what and "meets 3mm of material" in gap.what
    assert "drill the clearance hole through" in gap.fill


@pytest.mark.parametrize("from_top", [True, False])
def test_reach_and_the_steps_put_an_upward_screws_head_under_the_base(from_top):
    # the head bears on the base's underside (z = 0), its key pointing down, either way the hole is drilled: not at a
    # top mouth with the key up into the block it is driven into
    from aicad.kernel import states as S
    from aicad.kernel.connections import graph
    from aicad.kernel.units import view

    r = _stack(from_top, reached=True, checks=True)
    [c] = [c for c in r.checks if c.name.startswith("reach")]
    assert c.passed, c.message
    flat = view(r.built)
    heads, count = S._screw_heads(r.built, flat, graph(flat).all_screws, None, r.profile)
    [head] = heads({}, frozenset())
    assert count == 1 and head.out == pytest.approx((0, 0, -1))
    assert head.point == pytest.approx((0, 0, -M5.head_h.value))  # its top a head's height under the base


def test_a_wood_screw_longer_than_50mm_is_still_found():
    # a #8 through a 50mm rail into a pilot: 50 + 3·d (12.5mm) wants a 2-1/2in screw, past the metric 50mm stock
    class Rail(Part):
        process = "wood"
        material = "oak"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 50 * mm)
            self.holes = Holes(hole.clearance(WOOD_8_PAN), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    class Leg(Part):
        process = "wood"
        material = "oak"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 40 * mm).at(0 * mm, 0 * mm, -40 * mm)
            self.pilot = Holes(hole.pilot(WOOD_8_PAN, "hardwood"), 25 * mm,
                               at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    class Joint(Assembly):
        def build(self):
            self.rail = Rail()
            self.leg = Leg()

    from aicad.kernel.fab_screws import screw_rows

    r = build(Joint(), checks=False)
    [row], gaps = screw_rows(r.built, r.profile)
    assert row.screw is WOOD_8_PAN and row.length == pytest.approx(63.5) and row.grip == pytest.approx(50.0), row
