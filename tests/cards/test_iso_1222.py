"""The `iso_1222` card (M2e Task 7): the camera tripod screws, 1/4-20 and 3/8-16. A plate made with the card's helpers
passes every rule; a plate that breaks one rule fails that rule alone, citing its source; the helpers give the
research note's values (docs/superpowers/research/cards/iso_1222.md); `aicad card iso_1222` shows them."""
import json

import pytest

from aicad import Assembly, Extrude, Holes, Part, Sketch, build, clearance, deg, inch, mm
from aicad.cards import CardError, find_cards, get_card, iso_1222, spec_call
from aicad.catalog import UNC1_4_20, UNC3_8_16
from aicad.cli import main
from tests.cards._helpers import assert_fails_alone, failed, rules_of

QUARTER = iso_1222.camera_screw("1/4-20")
THREE_EIGHTHS = iso_1222.camera_screw("3/8-16")
RULES = ["protrusion", "bearing-face", "pin-offset", "pin-size"]
SEAT_DEPTH = 4 * mm  # the counterbore from the plate's bottom


class CameraPlate(Part):
    """A 40 x 60 x 10mm plate (z 0..10), the camera on its top (`plate.end`): the screw's clearance hole through it,
    a counterbore 2mm wider than the head and 4mm deep from the bottom (its floor the seat), and, with `with_pin`, an
    anti-twist pin from `pin_sketch()` standing `pin_h` on the top at `pin_point()`. `recess` cuts a 1mm recess
    that wide round the screw on the top."""

    spec = QUARTER
    with_pin = True
    pin_h = 4.5 * mm
    recess = None

    def pin_sketch(self):
        return self.spec.pin_sketch()

    def pin_point(self):
        return self.spec.pin_point()

    def build(self):
        spec = self.spec
        self.plate = Extrude(Sketch.rect(40 * mm, 60 * mm), 10 * mm)
        self.seat = Holes(spec.screw.head_d + 2 * mm, SEAT_DEPTH).through(self.plate.start)
        self.hole = Holes(clearance(spec.screw)).through(self.plate.start)
        if self.recess is not None:
            self.pocket = Holes(self.recess, 1 * mm).through(self.plate.end)
        self.port("bearing", self.plate.end)
        self.port("seat_face", self.seat.bottom)
        if self.with_pin:
            self.pin = Extrude(self.pin_sketch().on(self.plate.end, offset=self.pin_point()), self.pin_h)
            self.port("pin_side", self.pin.side)
        self.bind()

    def bind(self):
        roles = dict(bearing_face=self.plate.end, screw_seat=self.seat.bottom)
        if self.with_pin:
            roles["pin"] = self.pin.side
        self.follows(self.spec, **roles)


def plate(**attrs) -> CameraPlate:
    return type("CameraPlate", (CameraPlate,), attrs)()


class Screw(Part):
    """A socket head cap screw of `bolt`, `length` under its head, pointing up from its head's underside at z=0."""

    bolt = UNC1_4_20
    length = 10.5 * mm

    def build(self):
        self.head = Extrude(Sketch.circle(self.bolt.head_d / 2), self.bolt.head_h)
        self.shank = Extrude(Sketch.circle(self.bolt.d / 2).on(self.head.end), self.length)


class Rig(Assembly):
    """The plate with its screw, its head on the seat (`lift` off it): the assembly follows the spec, the plate's
    faces through its ports."""

    spec = QUARTER
    length = None  # spec.screw_length(the seat's depth under the top)
    lift = 0 * mm

    def build(self):
        spec = self.spec
        self.plate = plate(spec=spec)
        length = self.length or spec.screw_length(10 * mm - SEAT_DEPTH)
        screw = type("Screw", (Screw,), {"bolt": spec.screw, "length": length})()
        self.screw = screw.at(0 * mm, 0 * mm, SEAT_DEPTH - spec.screw.head_h + self.lift)
        self.follows(spec, bearing_face=self.plate.ports["bearing"], screw_seat=self.plate.ports["seat_face"],
                     screw=self.screw, pin=self.plate.ports["pin_side"])


def rig(**attrs) -> Rig:
    return type("Rig", (Rig,), attrs)()


# --- plates that follow the card ----------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", iso_1222.EXAMPLES, ids=str)
def test_a_plate_with_its_screw_passes_every_rule(spec):
    result = build(rig(spec=spec))
    checks = rules_of(result)
    assert list(checks) == RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    assert checks["protrusion"].measured == "4.5mm over the bearing face"
    assert checks["pin-offset"].measured == 14 * mm
    assert checks["pin-size"].measured == "4mm across, 4.5mm tall"


@pytest.mark.parametrize("spec", iso_1222.EXAMPLES, ids=str)
def test_a_plate_without_a_modelled_screw_skips_the_protrusion(spec):
    result = build(plate(spec=spec))
    assert list(rules_of(result)) == RULES[1:] and failed(result) == [] and result.ok


def test_a_rig_turned_in_an_assembly_passes():
    class Bench(Assembly):
        def build(self):
            self.rig = rig().at(30 * mm, -20 * mm, 5 * mm, turn=40 * deg)

    result = build(Bench())
    checks = [c for c in result.checks if c.name.startswith("iso_1222 ")]  # the rig's 4, its plate's own 3
    assert len(checks) == 7 and all(c.passed for c in checks), [c.message for c in checks]


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = iso_1222.camera_screw("1/4-20")
            self.plate = Extrude(Sketch.rect(40 * mm, 60 * mm), 10 * mm)        # the camera sits on plate.end
            self.seat = Holes(spec.screw.head_d + 1 * mm, 4 * mm).through(self.plate.start)
            self.hole = Holes(clearance(spec.screw)).through(self.plate.start)
            self.follows(spec, bearing_face=self.plate.end, screw_seat=self.seat.bottom)

    assert "self.follows(spec, bearing_face=self.plate.end, screw_seat=self.seat.bottom)" in iso_1222.__doc__
    result = build(Example())
    assert list(rules_of(result)) == ["bearing-face"] and failed(result) == []


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_screw_too_long_fails_the_protrusion():
    check = assert_fails_alone(build(rig(length=12 * mm)), "protrusion")
    assert check.measured == "6mm over the bearing face, deeper than the camera's 5.5mm socket"
    assert check.expected == ("4.5mm +/- 0.2mm over the bearing face, the screw's head on its seat (the 1/4-20 screw "
                              "x 4.5mm plus the seat's depth under the face)")


@pytest.mark.parametrize("length, ok", [(10.3 * mm, True), (10.7 * mm, True), (10.2 * mm, False), (10.8 * mm, False)])
def test_the_protrusion_tolerance(length, ok):
    result = build(rig(length=length))
    if ok:
        assert failed(result) == []
    else:
        assert_fails_alone(result, "protrusion")


def test_a_screw_not_on_its_seat_fails_the_protrusion():
    check = assert_fails_alone(build(rig(lift=-1 * mm, length=11.5 * mm)), "protrusion")
    assert check.measured == ("the screw does not touch its seat (0.54mm from it): its protrusion depends on where "
                              "it is drawn, not on the plate")


def test_a_counterbore_on_the_bearing_side_fails_the_bearing_face():
    check = assert_fails_alone(build(plate(recess=14 * mm)), "bearing-face")
    assert check.measured == ("one plane, but open 6.05mm from the screw's axis in every direction round it: a "
                              "recess or counterbore over 12mm across on the bearing side")
    assert check.expected == "one plane, the opening round the 1/4-20 screw at most 12mm across"


def test_a_recess_within_the_limit_passes_and_the_3_8_limit_is_20mm():
    assert failed(build(plate(recess=11 * mm))) == []
    assert failed(build(plate(spec=THREE_EIGHTHS, recess=19 * mm))) == []
    check = assert_fails_alone(build(plate(spec=THREE_EIGHTHS, recess=21 * mm)), "bearing-face")
    assert "over 20mm across" in check.measured


def test_a_slotted_plate_passes_the_bearing_face():
    class Slotted(CameraPlate):
        with_pin = False

        def build(self):
            spec = self.spec
            self.plate = Extrude(Sketch.rect(40 * mm, 90 * mm), 10 * mm)
            self.seat = Extrude(Sketch.slot(50 * mm, spec.screw.head_d + 2 * mm, along="v").on(self.plate.start),
                                SEAT_DEPTH, cut=True)
            self.slot = Extrude(Sketch.slot(50 * mm, clearance(spec.screw, "close"), along="v").on(self.plate.start),
                                cut=True)
            self.follows(spec, bearing_face=self.plate.end, screw_seat=self.seat.end)

    result = build(Slotted())
    assert failed(result) == [] and list(rules_of(result)) == ["bearing-face"]


def test_a_seat_that_does_not_mark_the_screw_fails_the_bearing_face():
    class OffCentre(CameraPlate):  # the screw 10mm off the middle, the seat bound to the whole underside
        with_pin = False

        def build(self):
            self.plate = Extrude(Sketch.rect(40 * mm, 60 * mm), 10 * mm)
            self.hole = Holes(clearance(self.spec.screw), at=[(0 * mm, 10 * mm)]).through(self.plate.start)
            self.follows(self.spec, bearing_face=self.plate.end, screw_seat=self.plate.start)

    check = assert_fails_alone(build(OffCentre()), "bearing-face")
    assert check.measured.startswith("no opening in the bearing face at the screw's axis")


def test_a_bearing_face_that_is_not_one_plane_fails_the_bearing_face():
    class Sides(CameraPlate):
        with_pin = False

        def bind(self):
            self.follows(self.spec, bearing_face=self.plate.side, screw_seat=self.seat.bottom)

    check = assert_fails_alone(build(Sides()), "bearing-face")
    assert check.measured.startswith("not one planar face set: ")


def test_a_pin_off_its_place_fails_the_pin_offset():
    check = assert_fails_alone(build(plate(pin_point=lambda self: (0 * mm, 15 * mm))), "pin-offset")
    assert check.measured == 15 * mm and check.expected == "14mm +/- 0.4mm"
    assert failed(build(plate(pin_point=lambda self: (0 * mm, 14.4 * mm)))) == []  # type A's limit


@pytest.mark.parametrize("attrs, measured", [
    (dict(pin_sketch=lambda self: Sketch.circle(2.5 * mm)), "5mm across, 4.5mm tall"),
    (dict(pin_h=6 * mm), "4mm across, 6mm tall"),
    (dict(pin_h=3 * mm), "4mm across, 3mm tall"),
])
def test_a_pin_of_the_wrong_size_fails_the_pin_size(attrs, measured):
    check = assert_fails_alone(build(plate(**attrs)), "pin-size")
    assert check.measured == measured and check.expected == "3.9 to 4.6mm across, 3.5 to 5mm tall"


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_values():
    for spec in (QUARTER, THREE_EIGHTHS):
        assert (spec.protrusion, spec.protrusion_tol, spec.socket_depth, spec.socket_thread) == (
            4.5 * mm, 0.2 * mm, 5.5 * mm, 4 * mm)
        assert (spec.screw_thread, spec.tip_chamfer, spec.socket_chamfer) == (3.5 * mm, 1.3 * mm, 1 * mm)
        assert (spec.pin_offset, spec.pin_offset_tol, spec.pin_d, spec.pin_d_min, spec.pin_d_max) == (
            14 * mm, 0.4 * mm, 4 * mm, 3.9 * mm, 4.6 * mm)
        assert (spec.pin_h, spec.pin_h_min, spec.pin_h_max, spec.pin_hole_d, spec.pin_hole_depth) == (
            4.5 * mm, 3.5 * mm, 5 * mm, 4.8 * mm, 4.5 * mm)
        assert spec.protrusion.tolerance is None  # its tolerance is protrusion_tol alone
    assert (QUARTER.recess_max, THREE_EIGHTHS.recess_max) == (12 * mm, 20 * mm)
    assert (QUARTER.screw, THREE_EIGHTHS.screw) == (UNC1_4_20, UNC3_8_16)
    assert str(QUARTER) == "iso_1222 1/4-20" and QUARTER.size == "1/4-20"


def test_the_helpers():
    assert QUARTER.screw_length(5.5 * mm) == 10 * mm
    assert QUARTER.pin_point() == (0 * mm, 14 * mm)
    assert QUARTER.pin_point((3 * mm, -2 * mm)) == (3 * mm, 12 * mm)
    assert QUARTER.pin_sketch().dims == pytest.approx({"r": 2.0})


def test_the_catalog_screws():
    assert (UNC1_4_20.d, UNC1_4_20.head_d, UNC1_4_20.head_h) == (0.25 * inch, 0.375 * inch, 0.25 * inch)
    assert (UNC3_8_16.d, UNC3_8_16.head_d, UNC3_8_16.head_h) == (0.375 * inch, 0.5625 * inch, 0.375 * inch)
    assert clearance(UNC1_4_20, "close").value == pytest.approx(0.266 * 25.4 + 0.3)  # 6.76mm: 1e's 6.5 to 6.8mm slot


def test_the_rule_and_convention_text_is_the_specs_values():
    for spec in iso_1222.EXAMPLES:
        text = {r.id: r.text for r in type(spec).rules}
        assert f"protrudes {spec.protrusion} +/- {spec.protrusion_tol} over" in text["protrusion"]
        assert f"({spec.socket_depth} deep at least)" in text["protrusion"]
        assert f"at most {QUARTER.recess_max} across for a 1/4-20 screw, {THREE_EIGHTHS.recess_max} for a 3/8-16" in \
            text["bearing-face"]
        assert f"{spec.recess_max}" in text["bearing-face"]
        assert f"is {spec.pin_offset} +/- {spec.pin_offset_tol} from" in text["pin-offset"]
        assert (f"{spec.pin_d_min.value:g} to {spec.pin_d_max} across and stands {spec.pin_h_min.value:g} to "
                f"{spec.pin_h_max} over") in text["pin-size"]
        assert f"({spec.pin_hole_d} across, {spec.pin_hole_depth} deep at least)" in text["pin-size"]
        conventions = {c.id: c.text for c in type(spec).conventions}
        assert f"plus {spec.protrusion} (spec.screw_length(t))" in conventions["screw"]
        assert f"at least {spec.screw_thread} long" in conventions["screw"]
        assert f"({spec.pin_hole_d} across, {spec.pin_offset} from the socket)" in conventions["pin"]


@pytest.mark.parametrize("size", ["1/4", "M6", "1/4-28", 1])
def test_a_size_the_card_lacks_is_refused_naming_them(size):
    with pytest.raises(CardError) as info:
        iso_1222.camera_screw(size)
    assert info.value.code == "unknown-spec" and '"1/4-20"' in info.value.message and '"3/8-16"' in info.value.message


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_iso_1222_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "iso_1222"]) == 0
    out = capsys.readouterr().out
    for line in ("spec camera_screw(size: str = '1/4-20') -> CameraScrew",
                 "  follow: self.follows(iso_1222.camera_screw(...), bearing_face=<face>, screw_seat=<face>, "
                 "screw=<part, optional>, pin=<face, optional>)",
                 "  example iso_1222 1/4-20", "  example iso_1222 3/8-16"):
        assert line in out.splitlines(), line
    assert "    protrusion = 4.5mm" in out and "figure 1 b), the bolt" in out
    for item in RULES + ["captive", "slot", "no-protrusions", "screw", "pin"]:
        assert f"    {item}: " in out, item
    assert main(["card", "iso_1222", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [e["spec"] for e in card["specs"][0]["examples"]] == [str(s) for s in iso_1222.EXAMPLES]
    assert [r["id"] for r in card["specs"][0]["rules"]] == RULES


def test_the_card_is_found_by_its_keywords(capsys):
    for query in ("tripod screw", "ISO 1222", "1/4-20", "camera screw"):
        assert get_card("iso_1222") in find_cards(query), query
    assert main(["catalog", "tripod screw"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: iso_1222 (aicad card iso_1222)"
    assert spec_call(get_card("iso_1222")) == "iso_1222.camera_screw(...)"
    assert "1/4-20" in iso_1222.WEAK_KEYWORDS


PART = '''"""A plate for a tripod screw."""
from aicad import Box, Part, mm


class Plate(Part):
    def build(self):
        self.plate = Box(40 * mm, 60 * mm, 10 * mm)
'''


def test_a_part_naming_a_tripod_screw_gets_the_hint_and_a_bare_thread_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "plate.py").write_text(PART)
    assert main(["build", str(root / "parts" / "plate.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    assert hint["message"].startswith("parts/plate.py:1 names tripod screw: aicad has the card 'iso_1222'")
    (root / "parts" / "plate.py").write_text(PART.replace("a tripod screw", "a 1/4-20 bolt"))
    assert main(["build", str(root / "parts" / "plate.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == []
