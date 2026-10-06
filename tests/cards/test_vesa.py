"""The `vesa` card (M2e Task 5): VESA FDMI's MIS-D, MIS-E and MIS-F mounts. A bracket made with the card's helpers
passes every rule; a bracket that breaks one rule fails that rule alone, citing its source; the helpers give the
research note's values (docs/superpowers/research/cards/vesa.md); `aicad card vesa` shows them."""
import json
import math

import pytest

from aicad import M4, M6, Assembly, Box, Chamfer, Extrude, Holes, Part, Sketch, build, clearance, deg, mm
from aicad.cards import CardError, get_card, spec_call, vesa
from aicad.cli import main
from aicad.core.units import Quantity
from aicad.kernel.cards import KernelMeasure
from aicad.profile import Profile
from tests.cards._helpers import assert_fails_alone, failed, rules_of

D100 = vesa.MIS_D(100)
RULES = ["pattern", "centred", "pad-size", "hole", "reach"]


def rounded(w, h, r):
    """A w x h rectangle about the origin, its corners rounded r."""
    u, v = w / 2, h / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class Bracket(Part):
    """A VESA pad made from the card: the largest pad outline, 6mm thick, its holes counterbored 8mm from the back
    to leave the standard's 2.6mm plate at the holes, the screw heads seated on the counterbores' floors."""

    spec = D100
    hole_d = D100.hole
    shift = (0 * mm, 0 * mm)

    def outline(self):
        return self.spec.pad_outline()

    def places(self):
        return [(u + self.shift[0], v + self.shift[1]) for u, v in self.spec.pattern()]

    def build(self):
        self.plate = Extrude(self.outline(), 6 * mm)
        self.heads = Holes(8 * mm, 6 * mm - self.spec.plate, at=self.places()).through(self.plate.end)
        self.holes = Holes(self.hole_d, at=self.places()).through(self.plate.start)
        self.follows(self.spec, pad=self.plate.start, holes=self.holes, screw_seat=self.heads.bottom)


# --- brackets that follow the card ----------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", [vesa.MIS_D(100), vesa.MIS_D(75), vesa.MIS_E(200, 100), vesa.MIS_E(100, 200)],
                         ids=str)
def test_a_bracket_made_from_the_card_passes_every_rule(spec):
    cls = type("Made", (Bracket,), {"spec": spec, "hole_d": spec.hole})
    result = build(cls())
    checks = rules_of(result)
    assert list(checks) == RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    big, small = sorted((spec.pad_w.value, spec.pad_h.value), reverse=True)
    assert checks["pad-size"].measured == f"{big:g}mm x {small:g}mm"  # the largest pad, exactly at the limit
    assert checks["reach"].measured == spec.plate and checks["hole"].measured == 5 * mm


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = vesa.MIS_D(100)
            self.pad = Extrude(spec.pad_outline(), spec.plate)
            self.holes = Holes(spec.hole, at=spec.pattern()).through(self.pad.start)
            self.follows(spec, pad=self.pad.start, holes=self.holes, screw_seat=self.pad.end)

    assert "self.follows(spec, pad=self.pad.start, holes=self.holes, screw_seat=self.pad.end)" in vesa.__doc__
    result = build(Example())
    assert list(rules_of(result)) == RULES and failed(result) == []


def test_holes_drilled_from_the_back_and_clearance_holes_pass_too():
    class FromBack(Bracket):
        hole_d = clearance(D100.screw)  # 4.5mm + the printing allowance: 4.8mm

        def build(self):
            self.plate = Extrude(self.outline(), D100.plate)
            self.holes = Holes(self.hole_d, at=self.places()).through(self.plate.end)  # centres on the back face
            self.follows(D100, pad=self.plate.start, holes=self.holes, screw_seat=self.plate.end)

    result = build(FromBack())
    assert failed(result) == []
    assert rules_of(result)["hole"].measured == 4.8 * mm


def test_a_bracket_turned_in_an_assembly_passes():
    class Arm(Assembly):
        def build(self):
            self.pad = Bracket().at(120 * mm, -40 * mm, 15 * mm, turn=30 * deg)

    result = build(Arm())
    checks = [c for c in result.checks if c.name.startswith("vesa ")]
    assert len(checks) == 5 and all(c.passed for c in checks), [c.message for c in checks]


def test_a_cut_out_in_the_pad_does_not_move_its_middle():
    # the pad's middle is its bounding box's, so a slot off to one side (a cable slot) leaves the pattern centred,
    # where the area centroid (Measure.center) moves about 1.6mm
    class Slotted(Bracket):
        def build(self):
            super().build()
            self.slot = Extrude(Sketch.slot(60 * mm, 12 * mm).on(self.plate.end, offset=(0 * mm, 30 * mm)), 6 * mm,
                                cut=True)

    result = build(Slotted())
    assert failed(result) == []
    m = KernelMeasure(result.built, result.profile, result.built.part.follows_records[0])
    assert abs(m.center("pad")[1].value) > 1  # the centroid alone would have failed `centred`


def test_mis_f_corners_and_holes_along_the_edges_pass():
    spec = vesa.MIS_F(400, 200)

    class Strips(Part):
        """A Part F plate, its holes 7mm: the four corners and two more on the 400mm edges, 100mm apart."""

        def build(self):
            self.plate = Box(450 * mm, 250 * mm, 3 * mm)
            more = [(0 * mm, 100 * mm), (100 * mm, -100 * mm)]
            self.holes = Holes(7 * mm, at=spec.pattern() + more).through(self.plate.bottom)
            self.follows(spec, holes=self.holes)

    result = build(Strips())
    checks = [c for c in result.checks if c.name.startswith("vesa ")]
    assert [c.name for c in checks] == [f"vesa MIS-F 400 x 200: {r.text}" for r in type(spec).rules]
    assert all(c.passed for c in checks), [c.message for c in checks]


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_4in_square_fails_the_pattern():
    class Inch(Bracket):  # 4 x 4in, 101.6mm: the US near-miss
        def places(self):
            return [(u * 1.016, v * 1.016) for u, v in self.spec.pattern()]

    check = assert_fails_alone(build(Inch()), "pattern")
    assert check.measured == "4 holes on 101.6mm x 101.6mm, the worst 1.13mm from its place"
    assert check.expected == "4 holes on a 100 x 100mm square, each within 0.25mm of its place"
    assert check.message.startswith("the holes are on the pattern, each within 0.25mm of its place: measured 4 holes")


def test_a_fifth_hole_and_a_missing_mis_e_hole_fail_the_pattern():
    class Five(Bracket):
        def places(self):
            return self.spec.pattern() + [(0 * mm, 30 * mm)]

        def build(self):
            self.plate = Extrude(self.outline(), 6 * mm)
            self.heads = Holes(8 * mm, 3.4 * mm, at=self.spec.pattern()).through(self.plate.end)
            self.holes = Holes(self.hole_d, at=self.places()).through(self.plate.start)
            self.follows(self.spec, pad=self.plate.start, holes=self.holes, screw_seat=self.heads.bottom)

    check = assert_fails_alone(build(Five()), "pattern")
    assert check.measured == ("5 holes on 100mm x 100mm, the worst 0mm from its place, 1 more, up to 53.85mm from "
                              "any place")

    class Corners(Bracket):  # MIS-E's six holes cut to its four corners
        spec = vesa.MIS_E(200, 100)

        def places(self):
            return self.spec.pattern()[:4]

    check = assert_fails_alone(build(Corners()), "pattern", vesa.MIS_E(200, 100))
    assert check.measured.startswith("4 holes on 200mm x 100mm") and check.expected.startswith("6 holes")


def test_an_off_centre_pattern_fails_centred():
    class OffCentre(Bracket):  # a smaller pad, its holes 2mm to one side: still inside the envelope
        shift = (2 * mm, 0 * mm)

        def outline(self):
            return rounded(105 * mm, 105 * mm, 6 * mm)

    check = assert_fails_alone(build(OffCentre()), "centred")
    assert check.measured == 2 * mm and check.expected == "<= 1mm from the pad's middle"


def test_a_pad_too_wide_fails_pad_size():
    class Wide(Bracket):  # 110mm high, so the holes' 5mm circles stay inside it: only the extent is wrong
        def outline(self):
            return rounded(125 * mm, 110 * mm, 6 * mm)

    check = assert_fails_alone(build(Wide()), "pad-size", D100)
    assert check.measured == "125mm x 110mm"
    assert check.expected == "at most 115mm x 115mm (the pattern plus 7.5mm all round), corners R >= 6mm"


def test_a_full_size_pad_off_centre_fails_pad_size_as_reaching_past_the_envelope():
    class Shifted(Bracket):  # the largest pad, its holes 0.5mm along u (world -x on the start face): centred passes
        shift = (0.5 * mm, 0 * mm)

    check = assert_fails_alone(build(Shifted()), "pad-size", D100)
    assert check.measured == ("115mm x 115mm, reaching past the pattern plus 7.5mm beside the holes at "
                              "(49.5, -50.0, 0.0)mm and (49.5, 50.0, 0.0)mm, its middle 0.5mm from the pattern's "
                              "centre")
    assert "sharper" not in check.message


def test_the_monitors_flat_area_is_not_the_pads_limit():
    class Flat(Bracket):  # 1e's web sessions: the pad sized to the monitor's 117mm flat area
        def outline(self):
            return rounded(D100.flat_w, D100.flat_h, 6 * mm)

    assert "pad-size" in failed(build(Flat()))


def test_holes_on_no_rectangle_fail_every_rule_measured_from_the_pattern():
    # three holes: no rectangle, so no pattern, no centre and no envelope. A check that measured nothing proves
    # nothing: pad-size fails too, naming why, rather than passing on the extent alone
    class Three(Bracket):
        def places(self):
            return self.spec.pattern()[:3]

    result = build(Three())
    assert failed(result) == ["pattern", "centred", "pad-size"]
    checks = rules_of(result)
    assert checks["pad-size"].measured == ("115mm x 115mm, but the 3 holes lie on no rectangle: no envelope to check "
                                           "the pad against")
    assert checks["centred"].measured == "3 holes, no rectangle to centre"
    assert checks["pattern"].measured == "3 holes, not on a rectangle"


def test_a_sharp_cornered_pad_fails_pad_size():
    class Sharp(Bracket):
        def outline(self):
            return Sketch.rect(115 * mm, 115 * mm)

    check = assert_fails_alone(build(Sharp()), "pad-size", D100)
    assert check.measured.startswith("115mm x 115mm, a corner sharper than R6 by the hole at (")


def test_a_combined_75_100_plate_fails_mis_d_75_pad_size():
    class Combined(Bracket):  # a 115mm plate also drilled for 75: a MIS-D 100 bracket, too big for a 75-only display
        spec = vesa.MIS_D(75)

        def outline(self):
            return D100.pad_outline()

    check = assert_fails_alone(build(Combined()), "pad-size", vesa.MIS_D(75))
    assert check.expected == "at most 90mm x 90mm (the pattern plus 7.5mm all round), corners R >= 6mm"


@pytest.mark.parametrize("d, ok", [(4 * mm, False), (4.5 * mm, True), (5.3 * mm, True), (5.5 * mm, False)])
def test_the_hole_rule(d, ok):
    result = build(type("Drilled", (Bracket,), {"hole_d": d})())
    if ok:
        assert failed(result) == []
    else:
        check = assert_fails_alone(result, "hole")
        assert check.measured == d
        assert check.expected == "4.5mm to 5.3mm (the standard's 5mm plus the project's 0.3mm allowance)"


def fits(clearance: float) -> Profile:
    """A project whose `[fits] clearance` is `clearance` mm."""
    return Profile(fits={"clearance": clearance * mm, "close": 0.15 * mm, "press": -0.1 * mm})


@pytest.mark.parametrize("allowance, d, ok", [(0.5, 5.5, True), (0.5, 5.6, False), (0.1, 5.3, False),
                                              (0.1, 5.1, True), (0.0, 5.0, True), (0.0, 5.1, False)])
def test_the_hole_rule_reads_the_projects_allowance(allowance, d, ok):
    # the build's own `[fits] clearance`, as the other cards read it: a looser printer's 5.5mm hole passes, a tighter
    # one's 5.3mm fails
    result = build(type("Drilled", (Bracket,), {"hole_d": d * mm})(), fits(allowance))
    if ok:
        assert failed(result) == [], {k: c.message for k, c in rules_of(result).items()}
    else:
        check = assert_fails_alone(result, "hole")
        assert check.expected == (f"4.5mm to {5 + allowance:g}mm (the standard's 5mm plus the project's "
                                  f"{allowance:g}mm allowance)")


@pytest.mark.parametrize("allowance, d, ok", [(0.5, 3.8, True), (0.5, 3.85, False), (0.1, 3.5, False),
                                              (0.0, 3.3, True), (0.0, 3.4, False)])
def test_the_tapped_rule_reads_the_projects_allowance(allowance, d, ok):
    result = build(type("T", (TappedPlate,), {"hole_d": d * mm})(), fits(allowance))
    if ok:
        assert failed(result) == [], {k: c.message for k, c in rules_of(result).items()}
    else:
        check = assert_fails_alone(result, "tapped")
        assert check.expected == (f"3.242mm to {3.3 + allowance:g}mm (the 3.3mm tap drill plus the project's "
                                  f"{allowance:g}mm allowance)")


def test_the_mis_f_hole_rule_reads_the_projects_allowance():
    spec = vesa.MIS_F(200, 200)

    class Plate(Part):
        def build(self):
            self.plate = Box(250 * mm, 250 * mm, 3 * mm)
            self.holes = Holes(8.5 * mm, at=spec.pattern()).through(self.plate.bottom)
            self.follows(spec, holes=self.holes)

    assert failed(build(Plate(), fits(0.5))) == []
    check = assert_fails_alone(build(Plate()), "hole", spec)
    assert check.expected == "6.6mm to 8.3mm (8mm plus the project's 0.3mm allowance)"


def test_a_pad_smaller_than_the_pattern_fails_centred():
    # the bound pad is a 60mm boss on the plate, the holes through the plate outside it: no hole's centre is on the
    # pad, yet the pad stands round none of them
    class Boss(Bracket):
        def build(self):
            self.plate = Extrude(self.outline(), 3 * mm)
            self.boss = Extrude(rounded(60 * mm, 60 * mm, 6 * mm).on(self.plate.start), 2 * mm)
            self.holes = Holes(self.hole_d, at=self.places()).through(self.plate.start)
            self.follows(self.spec, pad=self.boss.end, holes=self.holes)

    check = assert_fails_alone(build(Boss()), "centred")
    assert check.measured.startswith("hole 1 at (") and check.measured.endswith(
        "the pad does not stand round it (a pad smaller than the pattern?)")
    assert check.expected == "each hole opening on the pad, <= 1mm from the pad's middle"


def test_holes_drilled_blind_from_the_far_face_fail_centred():
    # 4mm deep from the back of a 6mm plate: the pattern, the pad and the holes' size are all right, but no screw
    # reaches the display through the pad
    class Blind(Bracket):
        def build(self):
            self.plate = Extrude(self.outline(), 6 * mm)
            self.holes = Holes(self.hole_d, 4 * mm, at=self.places()).through(self.plate.end)
            self.follows(self.spec, pad=self.plate.start, holes=self.holes)

    check = assert_fails_alone(build(Blind()), "centred")
    assert check.measured == "hole 1 at (-50.0, -50.0, 6.0)mm does not open on the pad: drilled from the far face?"
    assert check.expected == "each hole opening on the pad, <= 1mm from the pad's middle"


def test_a_thick_plate_without_counterbores_fails_reach():
    class Thick(Bracket):
        def build(self):
            self.plate = Extrude(self.outline(), 6 * mm)
            self.holes = Holes(self.hole_d, at=self.places()).through(self.plate.start)
            self.follows(self.spec, pad=self.plate.start, holes=self.holes, screw_seat=self.plate.end)

    check = assert_fails_alone(build(Thick()), "reach")
    assert check.measured == 6 * mm
    assert check.expected == "2mm to 3mm (the M4 x 10mm screw reaching 7mm to 8mm past it)"


def test_without_a_screw_seat_reach_is_skipped():
    class Unseated(Bracket):
        def build(self):
            self.plate = Extrude(self.outline(), 6 * mm)
            self.holes = Holes(self.hole_d, at=self.places()).through(self.plate.start)
            self.follows(self.spec, pad=self.plate.start, holes=self.holes)

    result = build(Unseated())
    assert list(rules_of(result)) == ["pattern", "centred", "pad-size", "hole"] and failed(result) == []


def test_mis_f_rules_fail_on_their_own():
    spec = vesa.MIS_F(200, 200)

    class Plate(Part):
        hole_d = 7 * mm
        at = spec.pattern()

        def build(self):
            self.plate = Box(250 * mm, 250 * mm, 3 * mm)
            self.holes = Holes(self.hole_d, at=self.at).through(self.plate.bottom)
            self.follows(spec, holes=self.holes)

    def plate(**attrs):
        return build(type("P", (Plate,), attrs)())

    check = assert_fails_alone(plate(hole_d=6 * mm), "hole", spec)
    assert check.message.startswith("the holes clear the M6 screw")
    assert check.expected == "6.6mm to 8.3mm (8mm plus the project's 0.3mm allowance)"
    check = assert_fails_alone(plate(at=spec.pattern() + [(50 * mm, 100 * mm)]), "pattern", spec)  # off a 100mm step
    assert check.message.startswith("the holes are on the pattern, each within 0.5mm")
    assert check.measured == "5 holes on 200mm x 200mm, the worst 0mm from its place, 1 more, up to 50mm from any place"


def test_lopsided_holes_along_the_edges_leave_the_mis_f_corners_alone():
    # nine holes on the top edge and one on the bottom pull the holes' mean up: the bottom one at x=400 lies further
    # from it than the top corners, so "the four furthest from the mean" took it for a corner
    spec = vesa.MIS_F(1000, 1000)
    top = [((-400 + 100 * i) * mm, 500 * mm) for i in range(9)]

    class Lopsided(Part):
        def build(self):
            self.plate = Box(1050 * mm, 1050 * mm, 3 * mm)
            self.holes = Holes(7 * mm, at=spec.pattern() + top + [(400 * mm, -500 * mm)]).through(self.plate.bottom)
            self.follows(spec, holes=self.holes)

    result = build(Lopsided())
    assert failed(result) == []
    assert rules_of(result)["pattern"].measured == "14 holes on 1000mm x 1000mm, the worst 0mm from its place"


# --- a tapped side: the display's interface, and an adapter that follows both ------------------------------------

D100T = vesa.MIS_D_TAPPED(100)
TAPPED_RULES = ["pattern", "tapped", "flat-face", "thread"]


class TappedPlate(Part):
    """A plate whose holes are tapped, the mount's screws threading into it, as a display's back is: the display's
    least flat area (`flat_outline()`), `t` thick, the tap drill through it."""

    spec = D100T
    t = 8 * mm
    hole_d = None
    outline = None
    places = None

    def build(self):
        self.plate = Extrude(self.outline or self.spec.flat_outline(), self.t)
        self.taps = Holes(self.hole_d or self.spec.hole, at=self.places or self.spec.pattern()).through(self.plate.end)
        self.follows(self.spec, pad=self.plate.end, holes=self.taps)


def tapped(cls=None, **attrs):
    return build(type("T", (cls or TappedPlate,), attrs)())


@pytest.mark.parametrize("spec", [D100T, vesa.MIS_D_TAPPED(75), vesa.MIS_E_TAPPED(200, 100),
                                  vesa.MIS_E_TAPPED(100, 200)], ids=str)
def test_a_tapped_plate_made_from_the_card_passes_every_rule(spec):
    result = tapped(spec=spec)
    checks = rules_of(result)
    assert list(checks) == TAPPED_RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    assert checks["tapped"].measured == 3.3 * mm
    assert checks["thread"].measured == f"{spec.count} holes, each threaded at least 8mm"


class Adapter(Part):
    """A 75-to-100 adapter (the pilot's vesa_adapter): a 75 monitor on its front, a 100 arm on its back. The plate is
    the 100 side's flat area, 8mm thick so the arm's screws thread 8mm; the 75 side is a 90mm pad standing 2mm off
    its front, its clearance holes counterbored from the back to leave the standard's 2.6mm, so the 75 screws' heads
    sit below the face the arm bears on."""

    def build(self):
        d75, d100 = vesa.MIS_D(75), vesa.MIS_D_TAPPED(100)
        self.plate = Extrude(d100.flat_outline(), 8 * mm)
        self.pad = Extrude(d75.pad_outline().on(self.plate.start), 2 * mm)
        self.heads = Holes(8 * mm, 10 * mm - d75.plate, at=d75.pattern()).through(self.plate.end)
        self.screws = Holes(d75.hole, at=d75.pattern()).through(self.pad.end)
        self.taps = Holes(d100.hole, at=d100.pattern()).through(self.plate.end)
        self.follows(d75, pad=self.pad.end, holes=self.screws, screw_seat=self.heads.bottom)  # the bracket side
        self.follows(d100, pad=self.plate.end, holes=self.taps)  # the display's side, for the arm


def test_an_adapter_follows_both_patterns_and_passes():
    result = build(Adapter())
    checks = {c.name: c for c in result.checks if c.name.startswith("vesa ")}
    d75 = [c for n, c in checks.items() if n.startswith("vesa MIS-D 75: ")]
    d100 = [c for n, c in checks.items() if n.startswith("vesa MIS-D 100 tapped: ")]
    assert len(d75) == 5 and len(d100) == 4
    assert all(c.passed for c in checks.values()), {n: c.message for n, c in checks.items() if not c.passed}
    assert result.ok


def test_the_cards_summary_says_how_an_adapter_follows_both():
    summary = get_card("vesa").summary
    assert "MIS_D_TAPPED(100)" in summary and "the clearance side as the bracket" in summary


@pytest.mark.parametrize("attrs, rule, measured", [
    ({"hole_d": 4.8 * mm}, "tapped", "4.8mm: a clearance hole, nothing for the screw to thread: the bracket side "
                                     "follows MIS_D(100)"),
    ({"hole_d": 3 * mm}, "tapped", "3mm: under the thread's minor diameter, the tap binds"),
    ({"t": 6 * mm}, "thread", "hole 1 at (-50.0, -50.0, 6.0)mm: threaded 6mm deep"),
    ({"places": [(u * 1.016, v * 1.016) for u, v in D100T.pattern()]}, "pattern",
     "4 holes on 101.6mm x 101.6mm, the worst 1.13mm from its place"),
])
def test_each_tapped_rule_broken_alone(attrs, rule, measured):
    check = assert_fails_alone(tapped(**attrs), rule)
    assert check.measured == measured


def test_a_face_short_of_the_flat_area_fails_flat_face():
    check = assert_fails_alone(tapped(outline=rounded(110 * mm, 110 * mm, 7 * mm)), "flat-face")
    assert check.measured.startswith("110mm x 110mm, short of the pattern plus 8.5mm beside the holes at (")
    assert check.expected == "at least 117mm x 117mm flat (the pattern plus 8.5mm all round), corners R <= 7mm"
    check = assert_fails_alone(tapped(outline=rounded(117 * mm, 117 * mm, 12 * mm)), "flat-face")
    assert check.measured.startswith("117mm x 117mm, a corner rounder than R7 by the hole at (")


def test_each_tapped_hole_is_threaded_on_its_own():
    # a 4mm plate with an 8mm strip under two of its holes: all the holes' walls together span 12mm, but the two
    # holes in the plate alone thread 4mm
    class Raised(TappedPlate):
        def build(self):
            self.plate = Extrude(self.spec.flat_outline(), 4 * mm)
            self.strip = Extrude(Sketch.rect(117 * mm, 20 * mm).on(self.plate.start, offset=(0 * mm, 50 * mm)),
                                 8 * mm)
            self.taps = Holes(self.spec.hole, at=self.spec.pattern()).through(self.plate.end)
            self.follows(self.spec, pad=self.plate.end, holes=self.taps)

    check = assert_fails_alone(build(Raised()), "thread")
    assert check.measured.endswith(": threaded 4mm deep")


class Chamfered(TappedPlate):
    """A tapped plate whose holes have a 0.5mm lead chamfer at the mouth, as a tapped hole is usually given."""

    def build(self):
        super().build()
        self.lead = Chamfer(0.5 * mm, edges_between=(self.plate.end, self.taps.wall))


def test_a_lead_chamfer_starts_the_thread_below_it():
    # the chamfer leaves the first 0.4mm of each hole without material just outside its wall: the run starts below it
    result = tapped(cls=Chamfered, t=9 * mm)
    assert failed(result) == [], {k: c.message for k, c in rules_of(result).items()}
    check = assert_fails_alone(tapped(cls=Chamfered, t=8 * mm), "thread")
    run = float(check.measured.split("threaded ")[1].removesuffix("mm deep"))
    assert 7.4 < run < 7.7, check.measured


def _runs(result) -> list[float]:
    """Each tapped hole's threaded run (mm), as the `thread` rule measures it."""
    from aicad.cards._geometry import xyz

    m = KernelMeasure(result.built, result.profile, result.built.part.follows_records[0])
    axis, r = m.axis("holes"), m.diameter("holes").value / 2
    lo, hi = m.span("holes", axis)
    return [vesa._thread_run(m, xyz(p), axis, r, D100T.thread_min.value, hi.value - lo.value)
            for p in m.points("holes")]


class Relieved(TappedPlate):
    """A tapped plate whose holes' mouths are relieved: a `chamfer` on each, or a `counterbore` (6mm across) that
    deep."""

    chamfer = None
    counterbore = None

    def build(self):
        self.plate = Extrude(self.spec.flat_outline(), self.t)
        if self.counterbore:
            self.bores = Holes(6 * mm, self.counterbore, at=self.spec.pattern()).through(self.plate.end)
        self.taps = Holes(self.spec.hole, at=self.spec.pattern()).through(self.plate.end)
        if self.chamfer:
            self.lead = Chamfer(self.chamfer, edges_between=(self.plate.end, self.taps.wall))
        self.follows(self.spec, pad=self.plate.end, holes=self.taps)


@pytest.mark.parametrize("attrs, run", [
    ({"chamfer": 1 * mm, "t": 12 * mm}, 11.1), ({"counterbore": 2 * mm, "t": 12 * mm}, 10.0),
    ({"chamfer": 1 * mm, "t": 9.5 * mm}, 8.6), ({"chamfer": 0.75 * mm, "t": 20 * mm}, 19.35),
])
def test_the_thread_run_is_measured_from_below_the_mouth_relief(attrs, run):
    # the run starts below the relief and is followed as far as it goes, not to a window fixed from the face
    result = tapped(cls=Relieved, **attrs)
    assert failed(result) == [], {k: c.message for k, c in rules_of(result).items()}
    assert all(abs(x - run) < 0.1 for x in _runs(result)), _runs(result)


def test_holes_in_another_part_than_the_pad_say_so():
    class Plate(Part):
        def build(self):
            self.plate = Extrude(D100T.flat_outline(), 8 * mm)
            self.port("face", self.plate.end)

    class Drilled(Part):
        def build(self):
            self.block = Extrude(D100T.flat_outline(), 8 * mm)
            self.drill = Holes(D100T.hole, at=D100T.pattern()).through(self.block.end)
            self.port("taps", self.drill)

    class Pair(Assembly):
        def build(self):
            self.plate = Plate()
            self.drilled = Drilled().at(0 * mm, 0 * mm, 20 * mm)
            self.follows(D100T, pad=self.plate.ports["face"], holes=self.drilled.ports["taps"])

    result = build(Pair())
    [check] = [c for c in result.checks if c.name.startswith(f"{D100T}: each tapped hole")]
    assert not check.passed and check.code == "follows-rule"
    assert check.measured.endswith(": no material round it in the pad's part (the holes in another part? bind the face "
                                   "of the part they are drilled in)")


def test_tapped_holes_drilled_blind_from_the_far_face_fail_thread():
    # 9mm deep into a 10mm plate from the side away from the mount: threaded 9mm, but the mount's screws cannot enter
    class FromBehind(TappedPlate):
        def build(self):
            self.plate = Extrude(self.spec.flat_outline(), 10 * mm)
            self.taps = Holes(self.spec.hole, 9 * mm, at=self.spec.pattern()).through(self.plate.start)
            self.follows(self.spec, pad=self.plate.end, holes=self.taps)

    check = assert_fails_alone(build(FromBehind()), "thread")
    assert check.measured == "hole 1 at (50.0, -50.0, 0.0)mm does not open on the pad: drilled from the far face?"


def test_a_blind_hole_among_through_holes_fails_thread():
    # four holes through an 8mm plate, one of them filled from below up to 3mm under the face: a blind hole among
    # through holes, all one pattern
    class OneBlind(TappedPlate):
        def build(self):
            self.plate = Extrude(self.spec.flat_outline(), 8 * mm)
            self.taps = Holes(self.spec.hole, at=self.spec.pattern()).through(self.plate.end)
            self.fill = Extrude(Sketch.circle(2.5 * mm).on(self.origin, offset=(-50 * mm, -50 * mm)), 5 * mm)
            self.follows(self.spec, pad=self.plate.end, holes=self.taps)

    check = assert_fails_alone(build(OneBlind()), "thread")
    assert check.measured == "hole 1 at (-50.0, -50.0, 8.0)mm: threaded 3mm deep"


def test_tapped_values():
    assert (D100T.hole, D100T.hole_min, D100T.hole_max, D100T.thread_min) == (3.3 * mm, 3.242 * mm, 3.3 * mm, 8 * mm)
    assert D100T.hole.source is vesa.FULLER_TAP and D100T.hole_min.source is vesa.OPTIMAS
    assert str(D100T) == "vesa MIS-D 100 tapped" and not isinstance(D100T, vesa.MisD)
    assert str(vesa.MIS_E_TAPPED(100, 200)) == "vesa MIS-E 100 x 200 tapped" and vesa.MIS_E_TAPPED().count == 6
    assert (D100T.flat_w, D100T.flat_corner, D100T.screw_length, D100T.reach_min, D100T.reach_max) == (
        117 * mm, 7 * mm, 10 * mm, 7 * mm, 8 * mm)
    # the bracket's values do not apply to the display's side
    assert not {"pad_w", "pad_h", "pad_margin", "pad_corner", "plate", "reach", "centring"} & set(D100T.values())
    assert D100T.bracket == "MIS_D(100)" and vesa.MIS_E_TAPPED(200, 100).bracket == "MIS_E(200, 100)"
    for call in (lambda: vesa.MIS_D_TAPPED(90), lambda: vesa.MIS_E_TAPPED(200, 200), lambda: vesa.MIS_D_TAPPED("100")):
        with pytest.raises(CardError) as info:
            call()
        assert info.value.code == "unknown-spec"
    with pytest.raises(TypeError):  # the side is the constructor, not an argument
        vesa.MIS_D(100, holes="tapped")


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_mis_d_values():
    d75 = vesa.MIS_D(75)
    assert (D100.pitch, D100.pad_max, D100.pad_h, d75.pitch, d75.pad_max) == (100 * mm, 115 * mm, 115 * mm, 75 * mm,
                                                                             90 * mm)
    assert (D100.flat_w, d75.flat_w, D100.flat_corner, D100.pad_corner) == (117 * mm, 92 * mm, 7 * mm, 6 * mm)
    # the largest hole before the project's allowance, which the rule adds as it runs
    assert (D100.hole, D100.hole_min, D100.hole_max, D100.position_tol) == (5 * mm, 4.5 * mm, 5 * mm, 0.25 * mm)
    assert (D100.screw_length, D100.reach, D100.reach_min, D100.reach_max, D100.plate) == (
        10 * mm, 7.4 * mm, 7 * mm, 8 * mm, 2.6 * mm)
    assert D100.centring == 1 * mm
    assert (D100.max_mass, d75.max_mass) == (Quantity(14000, "mass"), Quantity(8000, "mass"))
    assert D100.screw is M4 and str(D100) == "vesa MIS-D 100"
    allowance = Profile().fits["clearance"]
    assert D100.hole_min <= clearance(D100.screw) <= D100.hole_max + allowance  # clearance(M4) on FDM: 4.8mm
    assert D100.reach_min <= D100.screw_length - D100.plate <= D100.reach_max


def test_mis_e_and_mis_f_values():
    e, f = vesa.MIS_E(200, 100), vesa.MIS_F(200, 200)
    assert (e.width, e.height, e.pad_w, e.pad_h, e.flat_w, e.flat_h) == (200 * mm, 100 * mm, 215 * mm, 115 * mm,
                                                                         217 * mm, 117 * mm)
    assert e.screw is M4 and e.count == 6 and e.max_mass == Quantity(22700, "mass") and str(e) == "vesa MIS-E 200 x 100"
    assert f.screw is M6 and (f.width, f.height, f.position_tol) == (200 * mm, 200 * mm, 0.5 * mm)
    assert (f.hole_min, f.hole_max) == (6.6 * mm, 8 * mm)
    assert (f.reach_min, f.reach_max, f.hole_depth_max) == (9 * mm, 10 * mm, 12 * mm)
    assert (f.strip_max, f.contact_min, f.grip_min, f.max_mass) == (100 * mm, 35 * mm, 10 * mm,
                                                                   Quantity(50000, "mass"))
    assert f.hole_min <= clearance(f.screw) <= f.hole_max + Profile().fits["clearance"]  # clearance(M6): 6.6 + 0.3mm
    assert vesa.MIS_F(400, 200).width.source.where == "deviations from Part F"  # non-square: makers' practice
    assert f.step == 100 * mm and f.step.source is vesa.W_F


def test_the_rule_and_convention_text_is_the_specs_values():
    # each number a rule states is formatted from the Sourced it rests on: every example's values say the same
    for spec in vesa.EXAMPLES:
        text = {r.id: r.text for r in type(spec).rules}
        assert f"each within {spec.position_tol} of its place" in text["pattern"], spec
        if isinstance(spec, vesa._Tapped):
            assert f"from its thread's least minor diameter, {spec.hole_min}, to the tap drill, {spec.hole}, plus" \
                   in text["tapped"]
            assert (f"at least the pattern plus {spec.flat_margin} all round, its corners rounded at most "
                    f"{spec.flat_corner}") in text["flat-face"]
            assert f"threaded at least {spec.thread_min} deep" in text["thread"]
            continue
        if isinstance(spec, vesa.MisF):
            assert f"every {spec.step} along the edges" in text["pattern"]
            assert f"at most {spec.hole_max} ({spec.screw} and twice the {spec.position_tol} " \
                   "tolerance" in text["hole"]
            screw_reach = next(c.text for c in spec.conventions if c.id == "screw-reach")
            assert f"plus {spec.reach_min.value:g} to {spec.reach_max} (the display's holes are at most " \
                   f"{spec.hole_depth_max} deep)" in screw_reach
            continue
        assert f"at most the standard's {spec.hole} plus" in text["hole"]
        assert f"within {spec.centring} of the middle" in text["centred"]
        assert f"plus {spec.pad_margin} all round, its corners rounded at least {spec.pad_corner}" in text["pad-size"]
        lo, hi = spec.screw_length - spec.reach_max, spec.screw_length - spec.reach_min
        assert (f"the plate is {lo.value:g} to {hi} thick at the holes, so the {spec.screw} x {spec.screw_length} "
                f"screw reaches {spec.reach_min.value:g} to {spec.reach_max} into the display") == text["reach"]


def test_the_patterns():
    def plain(points):
        return [(u.value, v.value) for u, v in points]

    assert plain(D100.pattern()) == [(-50, -50), (50, -50), (50, 50), (-50, 50)]
    assert plain(vesa.MIS_D(75).pattern()) == [(-37.5, -37.5), (37.5, -37.5), (37.5, 37.5), (-37.5, 37.5)]
    assert plain(vesa.MIS_E(200, 100).pattern()) == [(-100, -50), (100, -50), (100, 50), (-100, 50), (0, -50), (0, 50)]
    assert plain(vesa.MIS_E(100, 200).pattern()) == [(-50, -100), (50, -100), (50, 100), (-50, 100), (-50, 0), (50, 0)]
    assert plain(vesa.MIS_F(400, 200).pattern()) == [(-200, -100), (200, -100), (200, 100), (-200, 100)]


def test_the_pad_outline_is_the_largest_pad():
    class Outline(Part):
        def build(self):
            self.plate = Extrude(D100.pad_outline(), 3 * mm)
            self.holes = Holes(5 * mm, at=D100.pattern()).through(self.plate.start)
            self.follows(D100, pad=self.plate.start, holes=self.holes)

    result = build(Outline())
    m = KernelMeasure(result.built, result.profile, result.built.part.follows_records[0])
    assert m.extent("pad") == (115 * mm, 115 * mm)
    hole_area = 4 * math.pi * 2.5 ** 2
    assert m.area("pad").value == pytest.approx(115 ** 2 - (4 - math.pi) * 6 ** 2 - hole_area)


@pytest.mark.parametrize("call, sizes", [
    (lambda: vesa.MIS_D(90), "MIS_D(75) or MIS_D(100)"),
    (lambda: vesa.MIS_E(200, 200), "MIS_E(200, 100), or MIS_E(100, 200) turned"),
    (lambda: vesa.MIS_F(250, 200), "200, 300, 400, 500, 600, 700, 800, 900, 1000"),
])
def test_a_size_the_card_lacks_is_refused_naming_the_sizes(call, sizes):
    with pytest.raises(CardError) as info:
        call()
    assert info.value.code == "unknown-spec" and sizes in info.value.message


def test_an_integral_float_size_is_its_int_and_any_other_size_is_refused():
    assert vesa.MIS_D(100.0) == vesa.MIS_D(100) and str(vesa.MIS_D(100.0)) == "vesa MIS-D 100"
    assert str(vesa.MIS_E(200.0, 100)) == "vesa MIS-E 200 x 100"
    assert str(vesa.MIS_F(400.0, 200.0)) == "vesa MIS-F 400 x 200"
    for call in (lambda: vesa.MIS_D(100.5), lambda: vesa.MIS_D("100"), lambda: vesa.MIS_D(100 * mm),
                 lambda: vesa.MIS_D(True), lambda: vesa.MIS_E(200.5, 100), lambda: vesa.MIS_F(400, 200.2)):
        with pytest.raises(CardError) as info:
            call()
        assert info.value.code == "unknown-spec"


def test_a_build_that_asks_for_a_missing_size_reports_unknown_spec():
    class Wrong(Part):
        def build(self):
            self.plate = Box(100 * mm, 100 * mm, 3 * mm)
            self.follows(vesa.MIS_D(90), pad=self.plate.top)

    result = build(Wrong())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "unknown-spec" and "MIS_D(75) or MIS_D(100)" in error.message


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_vesa_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "vesa"]) == 0
    out = capsys.readouterr().out
    for line in ("spec MIS_D(pitch: int = 100) -> MisD", "spec MIS_E(w: int = 200, h: int = 100) -> MisE",
                 "spec MIS_F(w: int = 200, h: int = 200) -> MisF", "spec MIS_D_TAPPED(pitch: int = 100) -> MisDTapped",
                 "spec MIS_E_TAPPED(w: int = 200, h: int = 100) -> MisETapped",
                 "  follow: self.follows(vesa.MIS_D_TAPPED(...), pad=<face>, holes=<pattern>)",
                 "  example vesa MIS-D 100 tapped", "  example vesa MIS-E 200 x 100 tapped",
                 "  follow: self.follows(vesa.MIS_D(...), pad=<face>, holes=<pattern>, screw_seat=<face, optional>)",
                 "  follow: self.follows(vesa.MIS_F(...), holes=<pattern>)",
                 "  example vesa MIS-D 100", "  example vesa MIS-D 75",
                 "    pad_w = 115mm  (VESA FDMI (2006), per Wikipedia 'VESA mount', notes on Parts B to E)",
                 "    pad_w = 90mm  (VESA FDMI (2006), per Wikipedia 'VESA mount', notes on Parts B to E)",
                 "    screw_length = 10mm  (Dell E2214H User's Guide, Wall Mounting (Optional))",
                 "    reach_min = 7mm typical  (aicad 1e research, the VESA bracket reference, must-have m4-screws)",
                 "    hole_max = 8mm typical  (aicad, from FDMI's Part F tolerance, M6 + 4 x 0.5mm, as B to E's 5mm "
                 "is M4 + 4 x 0.25mm)"):
        assert line in out.splitlines(), line
    for rule_id in RULES + ["pad-only", "flat-area", "install-order", "screws", "strips", "screw-reach"]:
        assert f"    {rule_id}: " in out, rule_id
    assert main(["card", "vesa", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [s["name"] for s in card["specs"]] == ["MIS_D", "MIS_E", "MIS_F", "MIS_D_TAPPED", "MIS_E_TAPPED"]
    assert [e["spec"] for e in card["specs"][0]["examples"]] == ["vesa MIS-D 100", "vesa MIS-D 75"]
    assert [r["id"] for r in card["specs"][0]["rules"]] == RULES
    tapped = card["specs"][3]
    assert [e["spec"] for e in tapped["examples"]] == ["vesa MIS-D 100 tapped"]
    assert [r["id"] for r in tapped["rules"]] == TAPPED_RULES
    assert [r["name"] for r in tapped["roles"]] == ["pad", "holes"]
    assert tapped["roles"][0]["doc"].startswith("the face the mount's bracket bears on")
    values = {v["name"] for v in tapped["examples"][0]["values"]}
    assert {"hole", "flat_w", "thread_min", "screw_length"} <= values and not {"pad_w", "plate", "reach"} & values
    assert [r["id"] for r in card["specs"][2]["rules"]] == ["pattern", "hole"]


def test_the_card_is_found_by_its_keywords(capsys):
    from aicad.cards import find_cards

    for query in ("VESA", "mis-d", "100x100", "monitor mount"):
        assert get_card("vesa") in find_cards(query), query
    assert main(["catalog", "VESA"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: vesa (aicad card vesa)"
    assert spec_call(get_card("vesa")) == "vesa.MIS_D(...)"


PART = '''"""A pad for a VESA 100 monitor."""
from aicad import Box, Part, mm


class Pad(Part):
    def build(self):
        self.plate = Box(115 * mm, 115 * mm, 3 * mm)  # 100x100 holes to come
'''


def test_a_part_naming_vesa_gets_the_hint_and_a_bare_100x100_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "pad.py").write_text(PART)
    assert main(["build", str(root / "parts" / "pad.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    assert hint["message"] == ("parts/pad.py:1 names VESA 100: aicad has the card 'vesa' (aicad card vesa); follow it "
                               "with self.follows(vesa.MIS_D(...), ...) so the build checks it")
    (root / "parts" / "pad.py").write_text(PART.replace("for a VESA 100 monitor", "100x100 square"))
    assert main(["build", str(root / "parts" / "pad.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == []
