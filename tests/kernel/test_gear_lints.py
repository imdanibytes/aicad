"""The gear-cutting process (plan rev 2 item 10, the reducer's finding 1): a `gear` part is a turned blank whose teeth
are hobbed or shaped. Its teeth are read off the body (`gear-teeth`), a shoulder in the cutter's way is an error
(`gear-runout`), a hub keyway a broach can't cut a warning (`gear-keyway`); the turned part's lints run too, but
`turn-off-axis` no longer reads the teeth or the hub's keyways, while a shaft's milled keyseat still is one."""
import pytest

from aicad import Cylinder, Datum, Extrude, Part, Sketch, build, deg, mm, sqrt
from aicad import gear_rules as rules
from aicad.kits import mech
from aicad.profile import Profile

GEAR = Profile(process="gear", material="steel")
SPEC = mech.GearSpec(19, 1.5 * mm)  # root Ø24.75, tip Ø31.5: 3.375mm deep, a Ø56 hob's 13.3mm run-out
WIDTH = 12.0


def codes(result, code):
    return [d for d in result.diagnostics if d.code == code]


def keyed(d, key):
    """A hub's bore `d` with `key`'s keyway on +y, as the reducer's wheels have."""
    r, w = d / 2, key.b / 2
    y0 = sqrt(r * r - w * w)
    return (Sketch.path(start=(w, y0)).line_to((w, r + key.t2)).line_to((-w, r + key.t2)).line_to((-w, y0))
            .arc_to((w, y0), through=(0 * mm, -r)).close())


class Wheel(mech.SpurGear):  # a spur gear on a plain bore
    pass


class KeyedWheel(mech.SpurGear):  # its keyway through the bore, along the axis: broached
    pass


class BlindKeyway(mech.SpurGear):  # a keyway cut only 5mm in from the bottom face: not through the bore
    def build(self):
        super().build()
        self.keyway = Extrude(Sketch.rect(3 * mm, 6 * mm).at(0 * mm, 5 * mm, 5 * mm), 5 * mm, cut=True)  # down to 0


def pinion_shaft(gap: float, collar_d: float = 30.0, **attrs):
    """A shaft with SPEC's teeth cut on it from z 0 to WIDTH, a Ø20 neck `gap` long above them and a collar
    `collar_d` over it; a Ø20 seat below with a milled keyseat."""

    def build(self):
        self.seat = Cylinder(10 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.teeth = Extrude(mech.gear_sketch(SPEC), WIDTH * mm)
        self.neck = Cylinder(10 * mm, gap * mm).at(0 * mm, 0 * mm, WIDTH * mm)
        self.collar = Cylinder(collar_d / 2 * mm, 8 * mm).at(0 * mm, 0 * mm, (WIDTH + gap) * mm)
        self.key_at = Datum.frame(at=(0 * mm, 10 * mm, -10 * mm), normal="+y")
        self.key = Extrude(Sketch.slot(12 * mm, 4 * mm, along="v").on(self.key_at), 2.5 * mm, cut=True)

    return type("PinionShaft", (Part,), {"build": build, "spec": SPEC, **attrs})()


@pytest.fixture(scope="module")
def wheel():
    return build(Wheel(SPEC, WIDTH * mm, bore=10 * mm), GEAR)


def test_the_teeth_are_read_off_the_body(wheel):
    [d] = codes(wheel, "gear-teeth")
    assert "teeth hobbed, m1.5, 19 teeth, spur (its spec)" in d.message, d.message
    assert f"root Ø{SPEC.root_d.value:.4g}, tip Ø{SPEC.tip_d.value:.4g}" in d.message, d.message
    need = rules.hob_runout((SPEC.tip_d.value - SPEC.root_d.value) / 2, rules.hob_for(1.5))
    assert f"{need:.3g}mm clear below the root past each end" in d.message and "Ø56 hob" in d.message
    assert codes(wheel, "turn-off-axis") == [] and codes(wheel, "gear-runout") == []
    assert [d.measured for d in codes(wheel, "turn-stock")] == ["Ø31.5mm"]


def test_a_broached_keyway_is_no_finding_and_a_blind_one_is():
    key = mech.parallel_key(12 * mm)
    through = build(KeyedWheel(SPEC, WIDTH * mm, bore=keyed(12 * mm, key)), GEAR)
    assert codes(through, "gear-keyway") == [] and codes(through, "turn-off-axis") == []
    blind = build(BlindKeyway(SPEC, WIDTH * mm, bore=8 * mm), GEAR)
    [d] = codes(blind, "gear-keyway")
    assert d.level == "warning" and "keyway" in d.message and "Ø8 bore" in d.message, d.message
    assert "runs 0 to 5mm of its bore's 0 to 12" in d.message and "slot it" in d.message, d.message
    assert codes(blind, "turn-off-axis") == []  # the gear lints read it


def test_a_shoulder_in_the_hobs_run_out_errs_and_naming_it_allows_it():
    near = build(pinion_shaft(5.0), GEAR)
    [d] = codes(near, "gear-runout")
    assert d.level == "error" and not near.ok, d.message
    assert "Ø30, wider than the teeth's root Ø24.75, 5mm past the teeth's end" in d.message, d.message
    assert d.measured == "5mm" and d.expected == ">= 13.3mm", (d.measured, d.expected)
    assert "collar" in d.message and 'gear_method = "shape"' in d.message
    off = codes(near, "turn-off-axis")  # its keyseat is milled, a second setup; its teeth are not
    assert off and all(".key" in x.message.split(":")[0] for x in off), [x.message for x in off]
    base = type(pinion_shaft(5.0)).build

    def allowed(self):
        base(self)
        self.allow("gear-runout", on=self.collar, reason="the teeth are ground on a profile grinder")

    ok = build(type("PinionShaft", (Part,), {"build": allowed, "spec": SPEC})(), GEAR)
    assert ok.ok and [d.suppressed_reason for d in codes(ok, "gear-runout")] == [
        "the teeth are ground on a profile grinder"]


def test_a_shoulder_clear_of_the_run_out_or_under_the_root_is_none():
    assert codes(build(pinion_shaft(15.0), GEAR), "gear-runout") == []
    assert codes(build(pinion_shaft(2.0, collar_d=24.0), GEAR), "gear-runout") == []  # under the root: no shoulder


def test_a_shaper_needs_only_its_over_travel_and_a_hob_of_the_shops():
    shaped = build(pinion_shaft(5.0, gear_method="shape"), GEAR)  # 2.5 + 0.75 = 3.25mm
    assert codes(shaped, "gear-runout") == []
    [d] = codes(shaped, "gear-teeth")
    assert "teeth shaped" in d.message and "3.25mm clear" in d.message, d.message
    tight = build(pinion_shaft(2.0, gear_method="shape"), GEAR)
    [e] = codes(tight, "gear-runout")
    assert "relief groove" in e.message and e.expected == ">= 3.25mm", e.message
    small = build(pinion_shaft(10.0, hob_d=32 * mm), GEAR)  # sqrt(3.375 x 28.625) = 9.83mm
    assert codes(small, "gear-runout") == []


@pytest.mark.parametrize("attrs, words", [({"gear_method": "grind"}, "gear_method is how the teeth are cut"),
                                          ({"hob_d": 63}, "hob_d is the hob's outside diameter")])
def test_a_bad_method_or_hob_is_bad_profile(attrs, words):
    r = build(pinion_shaft(15.0, **attrs), GEAR)
    [d] = [d for d in r.diagnostics if d.level == "error"]
    assert d.code == "bad-profile" and words in d.message, d.message


def test_a_gear_part_with_no_teeth_says_so_and_a_hexagon_is_no_gear():
    class Hex(Part):
        def build(self):
            self.body = Extrude(Sketch.polygon(6, across_flats=20 * mm), 10 * mm)

    r = build(Hex(), GEAR)
    [d] = codes(r, "gear-teeth")
    assert "no teeth found" in d.message and codes(r, "gear-runout") == []
    assert codes(r, "turn-off-axis")  # its flats are milled


def test_the_bom_and_the_drawing_say_how_the_teeth_are_cut(wheel):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.gear_lints import drawing_notes
    from aicad.kernel.drawing import fields, find_made

    bom = bom_build(wheel, GEAR)
    node, _, row = find_made(wheel, wheel.built.part.path, bom)
    assert "turned from Ø35mm round bar" in row.stock and row.stock.endswith(", its teeth hobbed (m1.5, 19 teeth)")
    assert fields(wheel, node, row, bom, GEAR)["tolerance"] == GEAR.cnc_tolerance
    assert drawing_notes(node, GEAR) == ["TEETH: hobbed (m1.5, 19 teeth); the blank turned, then the teeth cut to the "
                                         "gear's data"]


def test_a_helical_gears_helix_is_in_its_run_out():
    spec = mech.GearSpec(19, 1.5 * mm, helix_angle=15 * deg, hand="left")
    r = build(Wheel(spec, 10 * mm, bore=10 * mm), GEAR)
    [d] = codes(r, "gear-teeth")
    assert "15deg left-hand helix (its spec)" in d.message and "/ cos 15deg" in d.message, d.message
    assert codes(r, "turn-off-axis") == []
