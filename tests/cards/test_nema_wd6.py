"""The `nema_wd6` card (M2e Task 6): US single-gang wall plates, toggle, duplex and Decora, standard, midway and jumbo.
A plate made with the card's helpers passes every rule; a plate that breaks one rule fails that rule alone, citing
its source; the helpers give the research note's values (docs/superpowers/research/cards/nema_wd6.md); `aicad card
nema_wd6` shows them."""
import json
import math

import pytest

from aicad import Assembly, Chamfer, Extrude, Holes, Part, Pose, Sketch, build, clearance, deg, inch, mm
from aicad.cards import CardError, find_cards, get_card, nema_wd6, spec_call
from aicad.catalog import UNC6_32
from aicad.cli import main
from aicad.kernel.cards import KernelMeasure
from aicad.profile import Profile
from tests.cards._helpers import assert_fails_alone, failed, rules_of

TOGGLE = nema_wd6.single_gang("toggle")
RULES = ["outline", "screw-centres", "screw-hole", "opening", "countersink", "depth"]
ALL = [nema_wd6.single_gang(d, s) for d in nema_wd6.DEVICES for s in nema_wd6.SIZES]


class WallPlate(Part):
    """A plate made from the card, printed face down: the front (`plate.start`, z=0) 2.5mm thick, a skirt to a rim
    5.6mm behind it, a 10 x 9mm pad round each screw up to the rim's plane, the opening, clearance holes and 82deg
    countersinks from the card's helpers, the front edge bevelled 1mm."""

    spec = TOGGLE
    depth = 5.6 * mm
    hole_d = None  # clearance(spec.screw)
    seat = "cone"
    bevel = True

    def outline(self):
        return self.spec.outline_sketch(3 * mm)

    def screw_places(self):
        return self.spec.screw_points()

    def opening_sketch(self):
        return self.spec.opening_sketch().on(self.plate.start).at_each(self.spec.opening_points())

    def build(self):
        spec, at = self.spec, self.screw_places()
        self.plate = Extrude(self.outline(), self.depth)
        self.pocket = Extrude(Sketch.rect(spec.width - 4 * mm, spec.height - 4 * mm).on(self.plate.end),
                              self.depth - 2.5 * mm, cut=True)
        self.pads = Extrude(Sketch.rect(10 * mm, 9 * mm).on(self.pocket.end).at_each(at), self.depth - 2.5 * mm)
        self.opening = Extrude(self.opening_sketch(), cut=True)
        self.screws = Holes(self.hole_d or clearance(spec.screw), at=at).through(self.plate.start)
        self.seat_screws(at)
        if self.bevel:
            self.edge = Chamfer(1 * mm, edges_between=(self.plate.start, self.plate.side))
        self.bind()

    def seat_screws(self, at):
        spec = self.spec
        if self.seat == "cone":
            self.csk = Extrude(spec.countersink_sketch().on(self.plate.start).at_each(at), spec.countersink_depth(),
                               taper=spec.countersink_taper, cut=True)
        elif self.seat == "chamfer":  # aicad's usual countersink: 90deg
            self.csk = Chamfer(1.6 * mm, edges_between=(self.plate.start, self.screws.wall))
        elif self.seat == "counterbore":
            self.csk = Holes(7.5 * mm, 1.5 * mm, at=at).through(self.plate.start)
        elif self.seat == "small":  # 82deg, but only 5mm across: the head sits proud
            self.csk = Extrude(Sketch.circle(2.5 * mm).on(self.plate.start).at_each(at), 0.9 * mm,
                               taper=spec.countersink_taper, cut=True)
        elif self.seat == "back":  # the cone cut from the pads' side
            self.csk = Extrude(spec.countersink_sketch().on(self.plate.end).at_each(at), spec.countersink_depth(),
                               taper=spec.countersink_taper, cut=True)

    def bind(self):
        self.follows(self.spec, outline=self.plate.start, screws=self.screws, opening=self.opening,
                     back_rim=self.plate.end)


def plate(**attrs) -> WallPlate:
    return type("WallPlate", (WallPlate,), attrs)()


# --- plates that follow the card ----------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", ALL, ids=str)
def test_a_plate_made_from_the_card_passes_every_rule(spec):
    result = build(plate(spec=spec))
    checks = rules_of(result)
    assert list(checks) == RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    w, h = spec.width.value, spec.height.value
    wide, high = (float(x.removesuffix("mm")) for x in checks["outline"].measured.split(" x "))
    assert (wide, high) == pytest.approx((w, h), abs=0.006)  # the whole plate: the bevel does not shrink it
    assert checks["depth"].measured == 5.6 * mm and checks["screw-hole"].measured == 4.2 * mm


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = nema_wd6.single_gang("toggle")
            self.plate = Extrude(spec.outline_sketch(), 5.6 * mm)
            self.opening = Extrude(spec.opening_sketch().on(self.plate.start).at_each(spec.opening_points()),
                                   cut=True)
            self.screws = Holes(clearance(spec.screw), at=spec.screw_points()).through(self.plate.start)
            self.csk = Extrude(spec.countersink_sketch().on(self.plate.start).at_each(spec.screw_points()),
                               spec.countersink_depth(), taper=spec.countersink_taper, cut=True)
            self.follows(spec, outline=self.plate.start, screws=self.screws, opening=self.opening)

    assert ("self.follows(spec, outline=self.plate.start, screws=self.screws, opening=self.opening)"
            in nema_wd6.__doc__)
    result = build(Example())
    assert list(rules_of(result)) == RULES[:-1] and failed(result) == []  # no back_rim: depth is skipped


def test_a_plate_turned_in_an_assembly_passes():
    class Wall(Assembly):
        def build(self):
            self.plate = plate(spec=nema_wd6.single_gang("decora")).at(120 * mm, -40 * mm, 15 * mm, turn=30 * deg)

    result = build(Wall())
    checks = [c for c in result.checks if c.name.startswith("nema_wd6 ")]
    assert len(checks) == 6 and all(c.passed for c in checks), [c.message for c in checks]


def test_the_build_s_own_allowance_sizes_the_opening_and_the_holes():
    # a project whose [fits] clearance is 0.2mm: the helpers draw with it, and the rules expect it
    profile = Profile(fits={"clearance": 0.2 * mm, "close": 0.15 * mm, "press": -0.1 * mm})
    result = build(plate(), profile)
    checks = rules_of(result)
    assert failed(result) == []
    assert checks["opening"].measured.startswith("10.51mm x 24.03mm")
    assert checks["screw-hole"].measured == 4.1 * mm and checks["screw-hole"].expected == "3.7mm to 4.4mm"


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_plate_too_wide_fails_the_outline():
    check = assert_fails_alone(build(plate(outline=lambda self: Sketch.rect(72 * mm, 114.3 * mm))), "outline")
    assert check.measured == "72mm x 114.3mm"
    assert check.expected == ("69.6mm to 70.61mm wide and 114.05mm to 115.06mm high (the standard plate's 2.75in x "
                              "4.5in)")


def test_a_5_5in_jumbo_is_not_the_makers_jumbo():
    jumbo = nema_wd6.single_gang("toggle", "jumbo")  # 3.50 x 5.25in; some sellers' "jumbo" is 5.50in high
    check = assert_fails_alone(build(plate(spec=jumbo, outline=lambda self: Sketch.rect(3.5 * inch, 5.5 * inch))),
                               "outline")
    assert check.measured == "88.9mm x 139.7mm"


def test_a_bevelled_front_is_not_measured_as_the_outline():
    # the front face of the bevelled plate is 2mm smaller each way: its own extent would fail; the silhouette passes
    result = build(plate())
    m = KernelMeasure(result.built, result.profile, result.built.part.follows_records[0])
    assert [q.value for q in m.extent("outline")] == pytest.approx([112.3, 67.85])
    assert failed(result) == []


def test_box_mount_centres_fail_screw_centres_naming_the_trap():
    box = [(0 * mm, -3.28125 / 2 * inch), (0 * mm, 3.28125 / 2 * inch)]
    check = assert_fails_alone(build(plate(screw_places=lambda self: box)), "screw-centres")
    assert check.measured == ("2 holes 83.34mm (3.281in) apart, their middle 0mm from the plate's: 3.281in is the "
                              "box's mounting holes (a blank plate's), not the device's")
    assert check.expected == ("2 holes 60.325mm (2.375in) apart on the plate's long centre line, their middle at the "
                              "plate's, each within 0.2mm")


def test_screws_across_the_plate_fail_screw_centres():
    across = [(-TOGGLE.screw_centres / 2, 0 * mm), (TOGGLE.screw_centres / 2, 0 * mm)]
    check = assert_fails_alone(build(plate(screw_places=lambda self: across)), "screw-centres")
    assert check.measured == ("2 holes 60.33mm (2.375in) apart, their middle 0mm from the plate's, but their line is "
                              "90deg off the plate's long axis: the front face's long edge, 33.42mm from its middle, "
                              "does not reach 46.15mm along their line")


@pytest.mark.parametrize("degrees", [2, 10])
def test_a_screw_pair_turned_off_the_long_axis_fails_screw_centres(degrees):
    # turned about the plate's middle: the spacing and the middle are right, the line is not the long axis
    t = math.radians(degrees)
    half = TOGGLE.screw_centres.value / 2
    turned = [(-half * math.sin(t) * mm, -half * math.cos(t) * mm), (half * math.sin(t) * mm, half * math.cos(t) * mm)]
    check = assert_fails_alone(build(plate(screw_places=lambda self: turned)), "screw-centres")
    assert f"their middle 0mm from the plate's, but their line is {degrees}deg off the plate's long axis" in \
        check.measured


def test_a_label_recessed_beside_the_screw_line_does_not_trip_screw_centres():
    class Labelled(WallPlate):
        def bind(self):
            self.label = Extrude(Sketch.rect(10 * mm, 6 * mm).on(self.plate.start, offset=(8 * mm, 46 * mm)), 0.5 * mm,
                                 cut=True)
            super().bind()

    result = build(Labelled())
    assert failed(result) == [] and result.ok


def test_off_centre_screws_fail_screw_centres():
    shifted = [(u, v + 0.5 * mm) for u, v in TOGGLE.screw_points()]
    check = assert_fails_alone(build(plate(screw_places=lambda self: shifted)), "screw-centres")
    assert check.measured == "2 holes 60.33mm (2.375in) apart, their middle 0.5mm from the plate's"


def test_a_duplex_plate_has_one_screw_in_the_middle():
    duplex = nema_wd6.single_gang("duplex")
    two = [(0 * mm, -50 * mm), (0 * mm, 50 * mm)]  # beyond the openings, but a duplex plate has one screw
    check = assert_fails_alone(build(plate(spec=duplex, screw_places=lambda self: two)), "screw-centres")
    assert check.measured == "2 holes" and check.expected == "1 hole at the plate's middle, within 0.2mm"


@pytest.mark.parametrize("d, ok", [(3.6 * mm, False), (3.7 * mm, True), (4.5 * mm, True), (4.6 * mm, False)])
def test_the_screw_hole_rule(d, ok):
    result = build(plate(hole_d=d))
    if ok:
        assert failed(result) == []
    else:
        check = assert_fails_alone(result, "screw-hole")
        assert check.measured == d and check.expected == "3.7mm to 4.5mm"


def test_an_opening_drawn_at_wd6_s_least_without_the_allowance_fails_the_opening():
    least = Sketch.rect(TOGGLE.opening_min_w, TOGGLE.opening_min_h)
    check = assert_fails_alone(build(plate(opening_sketch=lambda self: least.on(self.plate.start))), "opening")
    assert check.measured == "10.19mm x 23.5mm, its middle 0mm from the plate's"
    assert check.expected == ("10.49mm to 11.11mm wide and 23.8mm to 24.73mm high (the toggle opening, 0.3mm "
                              "allowance included), its long side along the plate's, its middle within 0.2mm of the "
                              "plate's")


def test_an_opening_drawn_with_a_larger_allowance_still_passes():
    # the project's allowance is 0.3mm; an author who draws the opening 0.5mm over stays inside the headroom
    result = build(plate(opening_sketch=lambda self: TOGGLE.opening_sketch(0.5 * mm).on(self.plate.start)))
    assert failed(result) == []
    assert rules_of(result)["opening"].measured.startswith("10.81mm x 24.33mm")


@pytest.mark.parametrize("device", ["toggle", "decora"])
def test_an_opening_turned_across_the_plate_fails_the_opening(device):
    spec = nema_wd6.single_gang(device)
    a = 0.3 * mm
    turned = Sketch.rect(spec.opening_h + a, spec.opening_w + a)  # the right sizes, its long side across the plate
    check = assert_fails_alone(build(plate(spec=spec, opening_sketch=lambda self: turned.on(self.plate.start))),
                               "opening", spec)
    assert check.measured.endswith("but turned 90deg from the plate's long axis: the front face is solid inside its "
                                   "least size")


def test_a_toggle_slot_turned_25deg_fails_the_opening():
    # its extent is measured in its own smallest rectangle, so the sizes still pass: the corners catch the turn
    t, w, h = math.radians(25), 10.61, 24.13  # the drawn slot, allowance included
    corners = [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t))
               for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    slot = Sketch.polygon(points=[(x * mm, y * mm) for x, y in corners])
    check = assert_fails_alone(build(plate(opening_sketch=lambda self: slot.on(self.plate.start))), "opening")
    assert check.measured == ("10.61mm x 24.13mm, its middle 0mm from the plate's, but turned 25deg from the plate's "
                              "long axis: the front face is solid inside its least size")


def test_a_toggle_opening_with_round_ends_names_its_corners_not_a_turn():
    # an obround at the makers' size, square to the plate: its sizes pass, but its round ends leave the least
    # opening's corners solid; it is not turned
    slot = Sketch.slot(24.13 * mm, 10.61 * mm, along="v")
    check = assert_fails_alone(build(plate(opening_sketch=lambda self: slot.on(self.plate.start))), "opening")
    assert check.measured == ("10.61mm x 24.13mm, its middle 0mm from the plate's, but its corners are rounder than "
                              "the least opening's: the front face is solid at its corners, inside its least size")


def test_an_opening_too_large_or_off_centre_fails_the_opening():
    big = Sketch.rect(12 * mm, 26 * mm)
    check = assert_fails_alone(build(plate(opening_sketch=lambda self: big.on(self.plate.start))), "opening")
    assert check.measured.startswith("12mm x 26mm")
    off = TOGGLE.opening_sketch()
    check = assert_fails_alone(build(plate(opening_sketch=lambda self: off.on(self.plate.start,
                                                                              offset=(1 * mm, 0 * mm)))), "opening")
    assert check.measured == "10.61mm x 24.13mm, its middle 1mm from the plate's"


def test_a_duplex_opening_is_both_openings():
    duplex = nema_wd6.single_gang("duplex")
    one = duplex.opening_sketch()  # one round-and-flat opening, where two belong
    upper = duplex.opening_points()[1]
    check = assert_fails_alone(build(plate(spec=duplex, opening_sketch=lambda self: one.on(self.plate.start,
                                                                                         offset=upper))), "opening")
    assert check.measured == "28.88mm x 34.44mm, its middle 19.43mm from the plate's"  # the shorter side first


def test_one_opening_spanning_a_duplex_plates_two_fails_the_opening():
    # one rectangle the size of both openings: no bridge between them for the screw (moved off it, so it fails too)
    duplex = nema_wd6.single_gang("duplex")
    a = 0.3 * mm
    span = Sketch.rect(duplex.opening_w + a, duplex.opening_pitch + duplex.opening_h + a)
    result = build(plate(spec=duplex, opening_sketch=lambda self: span.on(self.plate.start),
                         screw_places=lambda self: [(0 * mm, 50 * mm)]))
    assert failed(result) == ["screw-centres", "opening"]
    assert rules_of(result)["opening"].measured == ("34.44mm x 67.74mm, its middle 0mm from the plate's, but no "
                                                    "bridge between the two openings: the front face is open 15.22mm "
                                                    "from the middle across the plate")


def test_duplex_openings_turned_across_the_plate_fail_the_opening():
    duplex = nema_wd6.single_gang("duplex")
    half = duplex.opening_pitch / 2
    turned = [Pose(-half, 0 * mm, 0 * mm, 90 * deg), Pose(half, 0 * mm, 0 * mm, 90 * deg)]
    check = assert_fails_alone(build(plate(spec=duplex, opening_sketch=lambda self: duplex.opening_sketch().on(
        self.plate.start).at_each(turned))), "opening", duplex)
    assert "but turned 90deg from the plate's long axis" in check.measured


def test_a_90deg_chamfer_fails_the_countersink_naming_the_fix():
    check = assert_fails_alone(build(plate(seat="chamfer")), "countersink")
    assert check.measured == ("hole 1: a 90deg cone (a Chamfer cuts 90deg: use countersink_sketch() with "
                              "countersink_taper)")
    assert check.expected == "a 80 to 82deg cone at each hole, opening on the front face, at least 7.09mm across"
    # the angle failed: the message cites the band's source (AMESweb's ASME B18.6.3 table), not only the plate's
    assert check.message.endswith(f"({nema_wd6.CSK_RULE})") and "AMESweb" in str(nema_wd6.CSK_RULE)


@pytest.mark.parametrize("seat, measured", [
    ("counterbore", "hole 1 has no cone: a flat seat (a counterbore or a plain hole)"),
    (None, "hole 1 has no cone: a flat seat (a counterbore or a plain hole)"),
    ("small", "hole 1: the cone is 5mm across, the head sits proud"),
    ("back", "hole 1: its cone opens 5.6mm off the front face (countersunk from the back?)"),
])
def test_a_seat_that_is_no_countersink_for_the_oval_head_fails_the_countersink(seat, measured):
    check = assert_fails_alone(build(plate(seat=seat)), "countersink")
    assert check.measured == measured


def test_a_rim_too_deep_fails_the_depth_and_an_unbound_rim_skips_it():
    check = assert_fails_alone(build(plate(depth=8 * mm)), "depth")
    assert check.measured == 8 * mm and check.expected == "3.97mm to 6.6mm"
    unbound = plate(bind=lambda self: self.follows(self.spec, outline=self.plate.start, screws=self.screws,
                                                   opening=self.opening))
    result = build(unbound)
    assert list(rules_of(result)) == RULES[:-1] and failed(result) == []


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_plate_sizes():
    sizes = {s: nema_wd6.single_gang("toggle", s) for s in nema_wd6.SIZES}
    assert [(p.width, p.height) for p in sizes.values()] == [
        (2.75 * inch, 4.5 * inch), (3.125 * inch, 4.875 * inch), (3.5 * inch, 5.25 * inch)]
    assert (TOGGLE.outline_minus, TOGGLE.outline_plus) == (0.01 * inch, 0.03 * inch)
    assert str(TOGGLE) == "nema_wd6 1-gang toggle (standard)" and TOGGLE.screw is UNC6_32


def test_the_device_values():
    duplex, decora = nema_wd6.single_gang("duplex"), nema_wd6.single_gang("decora")
    assert (TOGGLE.screw_centres, decora.screw_centres, duplex.screw_centres) == (2.375 * inch, 3.8125 * inch, None)
    assert TOGGLE.box_centres == 3.28125 * inch
    assert (TOGGLE.opening_w, TOGGLE.opening_h) == (0.406 * inch, 0.938 * inch)
    assert (TOGGLE.opening_min_w, TOGGLE.opening_min_h, TOGGLE.opening_max_w, TOGGLE.opening_max_h) == (
        0.401 * inch, 0.925 * inch, 0.406 * inch, 0.942 * inch)
    assert (decora.opening_w, decora.opening_h, decora.opening_corner) == (1.31 * inch, 2.64 * inch, 0.09 * inch)
    assert (decora.opening_min_w, decora.opening_min_h, decora.opening_max_w, decora.opening_max_h) == (
        1.31 * inch, 2.63 * inch, 1.32 * inch, 2.64 * inch)
    assert (duplex.opening_w, duplex.opening_h, duplex.opening_pitch) == (1.344 * inch, 1.125 * inch, 1.53 * inch)
    assert duplex.opening_min_h == 1.53 * inch + 1.125 * inch and duplex.opening_max_h == 2.66 * inch
    assert TOGGLE.opening_margin == 0.5 * mm and TOGGLE.opening_margin.typical
    assert (TOGGLE.hole_min, TOGGLE.hole_max) == (3.7 * mm, 4.2 * mm)
    assert TOGGLE.hole_min <= clearance(UNC6_32) <= TOGGLE.hole_max + Profile().fits["clearance"]
    assert (TOGGLE.head_d, TOGGLE.head_angle, TOGGLE.head_angle_min, TOGGLE.head_angle_max) == (
        0.279 * inch, 82 * deg, 80 * deg, 82 * deg)
    assert TOGGLE.countersink_taper == 41 * deg and TOGGLE.face_min == 0.1 * inch
    assert (TOGGLE.screw_length, decora.screw_length) == (0.5 * inch, 5 / 16 * inch)
    assert (TOGGLE.depth_min, TOGGLE.depth_max) == (3.97 * mm, 6.6 * mm)


def test_the_points():
    def plain(points):
        return [c.value for p in points for c in p]

    assert plain(TOGGLE.screw_points()) == pytest.approx([0, -30.1625, 0, 30.1625])
    assert plain(nema_wd6.single_gang("decora").screw_points()) == pytest.approx([0, -48.41875, 0, 48.41875])
    assert plain(nema_wd6.single_gang("duplex").screw_points()) == [0, 0]
    assert plain(TOGGLE.opening_points()) == [0, 0]
    assert plain(nema_wd6.single_gang("duplex").opening_points()) == pytest.approx([0, -19.431, 0, 19.431])


def test_the_sketches():
    assert (TOGGLE.opening_sketch(0 * mm).dims) == pytest.approx({"du": 0.406 * 25.4, "dv": 0.938 * 25.4})
    assert TOGGLE.opening_sketch(0.5 * mm).dims == pytest.approx({"du": 0.406 * 25.4 + 0.5, "dv": 0.938 * 25.4 + 0.5})
    assert TOGGLE.countersink_sketch(0 * mm).dims == pytest.approx({"r": 0.279 * 25.4 / 2})
    # the cone narrows from the head's 7.09mm to the screw's 3.5mm: (7.0866 - 3.5052) / 2 / tan(41deg)
    assert TOGGLE.countersink_depth(0 * mm).value == pytest.approx((0.279 - 0.138) * 25.4 / 2 / math.tan(
        math.radians(41)))
    assert TOGGLE.outline_sketch().dims == pytest.approx({"du": 69.85, "dv": 114.3})


def test_the_rule_and_convention_text_is_the_specs_values():
    # each number a rule states is formatted from the Sourced it rests on: every example's values say the same
    for spec in nema_wd6.EXAMPLES:
        text = {r.id: r.text for r in type(spec).rules}
        assert f"from {spec.outline_minus} under to {spec.outline_plus} over" in text["outline"], spec
        assert f"each within {spec.position} of its place" in text["screw-centres"]
        assert f"{spec.hole_min}, at most its coarse, {spec.hole_max}," in text["screw-hole"]
        assert f"its middle within {spec.position} of the plate's" in text["opening"]
        assert f"at most the makers' largest plus it and {spec.opening_margin}," in text["opening"]
        assert (f"a cone of {spec.head_angle_min.value:g} to {spec.head_angle_max} (the head's), at least the "
                f"head's {spec.head_d} across") in text["countersink"]
        assert f"lies {spec.depth_min.value:g} to {spec.depth_max} behind" in text["depth"]
        conventions = {c.id: c.text for c in type(spec).conventions}
        assert f"at least {spec.face_min} thick" in conventions["not-listed"]
        assert f"{spec.screw_length} long for toggle and duplex" in conventions["screws"] or spec.device == "decora"
        assert f"the countersinks' {spec.head_angle} cones" in conventions["face-down"]


@pytest.mark.parametrize("call, words", [
    (lambda: nema_wd6.single_gang("rocker"), "device is one of toggle, duplex, decora (a Decora rocker or a GFCI"),
    (lambda: nema_wd6.single_gang("toggle", "oversize"), "size one of standard, midway, jumbo (the makers' oversize"),
    (lambda: nema_wd6.single_gang(1), "device is one of"),
])
def test_a_device_or_size_the_card_lacks_is_refused_naming_them(call, words):
    with pytest.raises(CardError) as info:
        call()
    assert info.value.code == "unknown-spec" and words in info.value.message


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_nema_wd6_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "nema_wd6"]) == 0
    out = capsys.readouterr().out
    for line in ("spec single_gang(device: str = 'toggle', size: str = 'standard') -> SingleGang",
                 "  follow: self.follows(nema_wd6.single_gang(...), outline=<face>, screws=<pattern>, "
                 "opening=<feature>, back_rim=<face, optional>)",
                 "  example nema_wd6 1-gang toggle (standard)", "  example nema_wd6 1-gang decora (jumbo)",
                 "    screw_centres = 60.325mm  (Leviton, Wallplate Size Guide (Q-1289, 2021), single-gang standard, "
                 "midway and oversize plates)",
                 "    box_centres = 83.3438mm  (Hubbell Wiring, Wall Plates (catalog section K), p. K-28, product "
                 "dimensions; openings and mounting dimensions)",
                 "    position = 0.2mm typical  (aicad 1e research, the switch plate reference, must-haves "
                 "standard-outline and screw-holes)"):
        assert line in out.splitlines(), line
    for item in RULES + ["skirt", "face-down", "front-edge", "screws", "not-listed"]:
        assert f"    {item}: " in out, item
    assert main(["card", "nema_wd6", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [s["name"] for s in card["specs"]] == ["single_gang"]
    assert [e["spec"] for e in card["specs"][0]["examples"]] == [str(s) for s in nema_wd6.EXAMPLES]
    assert [r["id"] for r in card["specs"][0]["rules"]] == RULES


def test_the_card_is_found_by_its_keywords(capsys):
    for query in ("wall plate", "switch plate", "WD 6", "decora", "NEMA"):
        assert get_card("nema_wd6") in find_cards(query), query
    assert main(["catalog", "switch plate"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: nema_wd6 (aicad card nema_wd6)"
    assert spec_call(get_card("nema_wd6")) == "nema_wd6.single_gang(...)"
    assert "NEMA" in nema_wd6.WEAK_KEYWORDS and "wall plate" in nema_wd6.WEAK_KEYWORDS


PART = '''"""A cover plate for a light switch."""
from aicad import Box, Part, mm


class Plate(Part):
    def build(self):
        self.plate = Box(70 * mm, 114 * mm, 3 * mm)
'''


def test_a_part_naming_a_switch_plate_gets_the_hint_and_a_bare_nema_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "plate.py").write_text(PART.replace("cover plate for a light switch", "switch plate"))
    assert main(["build", str(root / "parts" / "plate.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    assert hint["message"] == ("parts/plate.py:1 names switch plate: aicad has the card 'nema_wd6' (aicad card "
                               "nema_wd6); follow it with self.follows(nema_wd6.single_gang(...), ...) so the build "
                               "checks it")
    # "NEMA" alone is weak for both NEMA cards: a NEMA 17 mount hints the motor card (M2e Task 10), never this one
    (root / "parts" / "plate.py").write_text(PART.replace("cover plate for a light switch", "NEMA 17 mount"))
    assert main(["build", str(root / "parts" / "plate.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d["message"].split("aicad has the card ")[1].split(" ")[0] for d in reply["diagnostics"]
            if d["code"] == "card-available"] == ["'nema_motor'"]
    (root / "parts" / "plate.py").write_text(PART.replace("cover plate for a light switch", "NEMA rated"))
    assert main(["build", str(root / "parts" / "plate.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == []
