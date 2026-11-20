"""W3 fix batch 14 (the Task 11 review's critical): a slotted clearance hole, `hole.clearance(M4, slot=4*mm,
along="x")`, for a part set at assembly. The spec and its refusals; the cut (a stadium through, its counterbore
slotted with it); screw_fits passing a screw anywhere along the slot and failing one past its end; reach trying the
head along it; and the fab hole table listing it as a slot, its ends' axes not an unlisted hole."""
import pytest

from aicad import (
    M3,
    M3_FLAT,
    M4,
    Assembly,
    Box,
    Datum,
    Holes,
    Part,
    build,
    hole,
    mm,
    reach,
    screw_fits,
    xyz,
)
from aicad.hole import HoleError
from aicad.profile import Profile

NONE = Profile()


def test_the_spec_carries_its_free_length_and_direction():
    spec = hole.clearance(M4, seat="counterbore", slot=4 * mm, along="x")
    assert (spec.slot_length.value, spec.slot_along) == (4.0, "+x")
    assert str(spec) == "hole.clearance(M4, seat='counterbore', slot=4*mm, along='x')"
    got = spec.resolve("cnc", NONE)
    assert got.slot == (4.0, "+x")
    assert "slot" in spec.explain(process="fdm") and "4mm" in spec.explain(process="fdm")
    assert hole.clearance(M3, slot=2 * mm, along="+v").slot_along == "+v"


@pytest.mark.parametrize("kw, words", [
    ({"slot": 4 * mm}, "slot= and along= go together"),
    ({"along": "x"}, "slot= and along= go together"),
    ({"slot": 0 * mm, "along": "x"}, "over 0mm"),
    ({"slot": 2 * mm, "along": "w"}, "the direction the slot runs"),
])
def test_a_slot_half_given_or_wrong_is_refused(kw, words):
    with pytest.raises(HoleError, match=words):
        hole.clearance(M3, **kw)


def test_a_slot_along_the_holes_axis_is_refused_at_the_users_line():
    """W3 fix batch 15 (review M7): along= the hole's own axis has no direction in the drilled face: refused naming an
    axis across it, at the line that drilled it."""
    import inspect

    class Plate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            self.h = Holes(hole.clearance(M3, slot=2 * mm, along="z")).through(self.body.top)

    result = build(Plate())
    [err] = [d for d in result.diagnostics if d.level == "error"]
    assert err.code == "bad-hole" and "lies along the hole's axis" in err.message and "'x'" in err.message, err.message
    line = inspect.getsourcelines(Plate.build)[1] + 2
    assert err.source is not None and err.source.endswith(f"test_slots.py:{line}"), err.source


def test_a_countersunk_slot_is_refused():
    with pytest.raises(HoleError, match="countersink's cone is not slotted"):
        hole.clearance(M3_FLAT, seat="countersink", slot=2 * mm, along="x")


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    slot = 4.0
    seat = "counterbore"

    def build(self):
        self.body = Box(60 * mm, 30 * mm, 8 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        spec = (hole.clearance(M4, seat=self.seat, slot=self.slot * mm, along="x") if self.slot else
                hole.clearance(M4, seat=self.seat))
        self.screws = Holes(spec, at=[xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)]).through(self.top)


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 40 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.taps = Holes(hole.tapped(M4), 10 * mm, at=[xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)]
                          ).through(self.top)


class Joint(Assembly):
    shift = 1.0  # the plate's offset along x from the taps, mm

    def build(self):
        self.block = Block()
        self.plate = Plate().at(self.shift * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield screw_fits(M4, 12 * mm, through=self.plate.screws, into=self.block.taps)
        yield reach(self.plate.screws)


def _plain(slot):
    return build(type("_P", (Plate,), {"slot": slot})(), checks=False)


def test_the_slot_cuts_its_stadium_and_its_counterbore_with_it():
    """Two M4 normal (4.5mm) slots 4mm free through 8mm under a slotted 8mm counterbore: each removes its free
    length times its width over the bore's run and the seat's width over the seat's, more than the round hole."""
    from aicad.kernel.faces import volume

    round_, slotted = (volume(_plain(s).built.shape) for s in (0.0, 4.0))
    seat_d, seat_len = 8.0, hole.clearance(M4, seat="counterbore").seat_length.value
    want = 2 * 4.0 * (4.5 * (8.0 - seat_len) + seat_d * seat_len)
    assert round_ - slotted == pytest.approx(want, rel=0.01), (round_ - slotted, want)


def _fit(shift):
    a = type("_J", (Joint,), {"shift": shift})()
    r = build(a)
    return {c.name.split(" ")[0]: c for c in r.checks}


def test_screw_fits_passes_a_screw_anywhere_along_the_slot():
    got = _fit(1.0)
    c = got["screw_fits(M4x12)"]
    assert c.passed, c.message
    assert "slots (4mm free, +/-2mm)" in c.message and "-1.00mm along them" in c.message, c.message


def test_a_screw_past_the_slots_end_fails_naming_the_slot():
    c = _fit(3.0)["screw_fits(M4x12)"]
    assert not c.passed and "slot" in c.message, c.message


class RoundJoint(Joint):
    def build(self):
        self.block = Block()
        self.plate = type("_RP", (Plate,), {"slot": 0.0})().at(self.shift * mm, 0 * mm, 0 * mm)


def test_a_round_hole_off_its_tap_still_fails():
    r = build(RoundJoint())
    [c] = [c for c in r.checks if c.name.startswith("screw_fits")]
    assert not c.passed, c.message


def test_reach_reaches_the_slots_heads():
    c = _fit(1.0)["reach(plate.screws)"]
    assert c.passed, c.message


def test_the_hole_table_lists_a_slot_and_no_unlisted_hole():
    from aicad.hole.kernel.fab_holes import hole_rows
    from aicad.kernel.shop_frame import shop_frame

    r = _plain(4.0)
    node = r.built
    rows, diags = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    assert len(rows) == 2 and not diags, (rows, diags)
    for row in rows:
        assert row.kind == "slot, counterbore", row
        assert row.size.startswith("slot 4.5 wide x 8.5 long along ") and "(4 free), normal fit for M4" in row.size, row
        assert row.seat.startswith("slot 8 wide x 12 long x "), row


def test_the_connections_graph_finds_a_screw_off_centre_in_its_slot_and_no_other():
    """The graph reads a slotted bore's free length as on its axis, and no further: each M4 off its slot's middle
    by 1mm is a screw into its tap, and nothing pairs bores farther apart than a slot's half length."""
    from aicad.kernel.connections import graph
    from aicad.kernel.units import view

    for shift, count in ((0.0, 2), (1.0, 2), (1.9, 2), (2.5, 0)):
        r = build(type("_J", (Joint,), {"shift": shift})(), checks=False)
        screws = [sc for sc in graph(view(r.built)).all_screws if {sc.a, sc.b} == {"plate", "block"}]
        assert len(screws) == count, (shift, screws)
