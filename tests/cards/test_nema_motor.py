"""The `nema_motor` card (M2e Task 10): NEMA 17 and 23 stepper motor faces. A plate made with the card's helpers
passes every rule; a plate that breaks one rule fails that rule alone, citing its source; the helpers give the research
note's values (docs/superpowers/research/cards/nema_motor.md); `aicad card nema_motor` shows them."""
import json
import math

import pytest

from aicad import M3, M4, M5, Assembly, Box, Extrude, Holes, Part, Sketch, build, clearance, deg, fit, mm
from aicad.cards import CardError, get_card, nema_motor, spec_call
from aicad.cli import main
from aicad.core.units import Quantity
from tests.cards._helpers import assert_fails_alone, failed, rules_of

N17, N23 = nema_motor.face(17), nema_motor.face(23)
RULES = ["pilot-fit", "bolt-square"]


class Plate(Part):
    """A 70mm square plate, 5mm thick, its pilot's hole and the screws' clearance holes through it, made from the
    card: `shift` moves the screws' square off the pilot, `pilot_d` and `places` replace the helpers' own."""

    spec = N17
    pilot_d = None
    places = None
    shift = (0 * mm, 0 * mm)

    def hole_places(self):
        places = self.places if self.places is not None else self.spec.pattern()
        return [(u + self.shift[0], v + self.shift[1]) for u, v in places]

    def build(self):
        self.plate = Box(70 * mm, 70 * mm, 5 * mm)
        self.pilot = Holes(self.pilot_d or self.spec.pilot_hole()).through(self.plate.top)
        self.holes = Holes(clearance(self.spec.screw), at=self.hole_places()).through(self.plate.top)
        self.follows(self.spec, pilot=self.pilot, holes=self.holes)


def plate(**attrs):
    return build(type("P", (Plate,), attrs)())


# --- plates that follow the card ------------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", [N17, N23], ids=str)
def test_a_plate_made_from_the_card_passes_every_rule(spec):
    result = plate(spec=spec)
    checks = rules_of(result)
    assert list(checks) == RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    assert checks["pilot-fit"].measured == spec.pilot + 0.3 * mm
    assert checks["bolt-square"].measured == (f"4 holes on {spec.bolts.value:g}mm x {spec.bolts.value:g}mm, the worst "
                                              "0mm from its place, its centre 0mm from the pilot's")


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = nema_motor.face(17)
            self.plate = Box(60 * mm, 60 * mm, 5 * mm)
            self.pilot = Holes(spec.pilot_hole()).through(self.plate.top)
            self.holes = Holes(clearance(spec.screw), at=spec.pattern()).through(self.plate.top)
            self.follows(spec, pilot=self.pilot, holes=self.holes)

    assert "self.follows(spec, pilot=self.pilot, holes=self.holes)" in nema_motor.__doc__
    result = build(Example())
    assert list(rules_of(result)) == RULES and failed(result) == []


def test_a_pilot_recess_cut_from_the_motor_side_and_fit_clearance_pass():
    class Recess(Plate):  # a blind recess, 2.5mm deep (the boss stands 2mm proud), drawn with fit(..., "clearance")
        def build(self):
            self.plate = Box(70 * mm, 70 * mm, 5 * mm)
            self.pilot = Extrude(Sketch.circle(fit(N17.pilot, "clearance") / 2).on(self.plate.top), 2.5 * mm,
                                 cut=True)
            self.shaft = Holes(8 * mm).through(self.plate.top)
            self.holes = Holes(clearance(M3), at=N17.pattern()).through(self.plate.top)
            self.follows(N17, pilot=self.pilot, holes=self.holes)

    result = build(Recess())
    assert failed(result) == []
    assert rules_of(result)["pilot-fit"].measured == 22.3 * mm


def test_a_plate_turned_in_an_assembly_passes():
    class Frame(Assembly):
        def build(self):
            self.mount = Plate().at(120 * mm, -40 * mm, 15 * mm, turn=30 * deg)

    result = build(Frame())
    checks = [c for c in result.checks if c.name.startswith("nema_motor ")]
    assert len(checks) == 2 and all(c.passed for c in checks), [c.message for c in checks]


def test_a_square_turned_about_the_pilot_passes():
    # the motor turns with its screws: a square at 45deg mounts it at 45deg
    h = 31 * mm / 2 * 2 ** 0.5
    result = plate(places=[(h, 0 * mm), (0 * mm, h), (-h, 0 * mm), (0 * mm, -h)])
    assert failed(result) == []


def test_the_pilot_hole_helper_with_a_larger_allowance_still_passes():
    result = plate(pilot_d=N17.pilot_hole(0.45 * mm))  # the project's 0.3mm, and 0.15mm more for a tight printer
    assert failed(result) == []


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_pilot_hole_at_the_boss_size_fails_pilot_fit_naming_the_missing_allowance():
    check = assert_fails_alone(plate(pilot_d=22 * mm), "pilot-fit")
    assert check.measured == ("22mm: the boss's own size, with no allowance (fit(spec.pilot, \"clearance\") or "
                              "spec.pilot_hole())")
    assert check.expected == "22.3mm to 22.5mm (the 22mm boss plus the 0.3mm allowance, at most 0.2mm more)"
    assert check.message.startswith("the plate's hole for the pilot boss is round, at least the boss's diameter")


@pytest.mark.parametrize("d, ok", [(22.2 * mm, False), (22.3 * mm, True), (22.5 * mm, True), (23 * mm, False)])
def test_the_pilot_fit_band(d, ok):
    result = plate(pilot_d=d)
    if ok:
        assert failed(result) == []
    else:
        assert assert_fails_alone(result, "pilot-fit").measured == d


def test_a_slotted_pilot_fails_pilot_fit_as_not_round():
    class Slotted(Plate):  # the pilot's hole drawn as a slot, 2mm long: the screws still centred on its middle
        def build(self):
            self.plate = Box(70 * mm, 70 * mm, 5 * mm)
            self.pilot = Extrude(Sketch.slot(24.3 * mm, 22.3 * mm).on(self.plate.top), 5 * mm, cut=True)
            self.holes = Holes(clearance(M3), at=N17.pattern()).through(self.plate.top)
            self.follows(N17, pilot=self.pilot, holes=self.holes)

    check = assert_fails_alone(build(Slotted()), "pilot-fit")
    assert check.measured.endswith("not round")


def test_a_30mm_square_fails_bolt_square():
    check = assert_fails_alone(plate(places=[(u * 30 / 31, v * 30 / 31) for u, v in N17.pattern()]), "bolt-square")
    assert check.measured == "4 holes on 30mm x 30mm, the worst 0.71mm from its place"
    assert check.expected == "4 holes on a 31 x 31mm square, each within 0.2mm of its place, its centre within 0.1mm " \
                             "of the pilot's"


def test_a_nema_23_square_on_a_nema_17_plate_is_named():
    check = assert_fails_alone(plate(places=N23.pattern()), "bolt-square")
    assert check.measured.endswith(": the NEMA 23 square")


def test_a_square_off_the_pilot_fails_bolt_square():
    check = assert_fails_alone(plate(shift=(0.5 * mm, 0 * mm)), "bolt-square")
    assert check.measured == "4 holes on 31mm x 31mm, the worst 0mm from its place, its centre 0.5mm from the pilot's"


def test_holes_on_no_rectangle_or_a_fifth_hole_fail_bolt_square():
    check = assert_fails_alone(plate(places=N17.pattern()[:3]), "bolt-square")
    assert check.measured == "3 holes, lying on no rectangle"
    check = assert_fails_alone(plate(places=N17.pattern() + [(0 * mm, 15.5 * mm)]), "bolt-square")
    assert check.measured == "5 holes on 31mm x 31mm, the worst 0mm from its place, 1 more, up to 15.5mm from any place"


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_values():
    assert (N17.flange, N17.bolts, N17.pilot, N17.pilot_h, N17.shaft, N17.tapped) == (
        42.3 * mm, 31 * mm, 22 * mm, 2 * mm, 5 * mm, 4.5 * mm)
    assert (N23.flange, N23.bolts, N23.pilot, N23.pilot_h, N23.shaft, N23.flange_hole) == (
        56.4 * mm, 47.14 * mm, 38.1 * mm, 1.6 * mm, 6.35 * mm, 5 * mm)
    assert N17.screw is M3 and N23.screw is M4  # R1: the Ø5.0 +/-0.25 holes clear no M5
    for spec in (N17, N23):
        assert (spec.position, spec.centring, spec.pilot_headroom) == (0.2 * mm, 0.1 * mm, 0.2 * mm)
    assert str(N17) == "nema_motor NEMA 17" and str(N23) == "nema_motor NEMA 23"
    assert N17.pilot_hole() == fit(N17.pilot, "clearance") == 22.3 * mm
    assert [(u.value, v.value) for u, v in N17.pattern()] == [(-15.5, -15.5), (15.5, -15.5), (15.5, 15.5),
                                                             (-15.5, 15.5)]
    assert [(u.value, v.value) for u, v in N23.pattern()] == [(-23.57, -23.57), (23.57, -23.57), (23.57, 23.57),
                                                             (-23.57, 23.57)]
    assert N17.pilot.source.kind == "maker" and N17.position.typical


def test_the_rule_and_convention_text_is_the_specs_values():
    for spec in nema_motor.EXAMPLES:
        text = {r.id: r.text for r in type(spec).rules}
        assert f"at most {spec.pilot_headroom} more" in text["pilot-fit"]
        assert f"each within {spec.position} of its place, the square centred on the pilot within {spec.centring}" \
               in text["bolt-square"]
        conventions = {c.id: c.text for c in type(spec).conventions}
        assert f"({spec.pilot_h} on NEMA {spec.size}" in conventions["pilot-depth"] or \
               f"{spec.pilot_h} on NEMA {spec.size})" in conventions["pilot-depth"]
        assert f"{spec.flange} square on NEMA {spec.size}" in conventions["flange-seat"] or \
               f"{spec.flange} on NEMA {spec.size}" in conventions["flange-seat"]
    assert f"plus at most {N17.tapped}" in {c.id: c.text for c in nema_motor.Nema17.conventions}["screws"]
    assert f"{N23.flange_hole} holes" in {c.id: c.text for c in nema_motor.Nema23.conventions}["flange-bolts"]


@pytest.mark.parametrize("size", [14, 34, 17.5, "17", True, 17 * mm])
def test_a_size_the_card_lacks_is_refused(size):
    with pytest.raises(CardError) as info:
        nema_motor.face(size)
    assert info.value.code == "unknown-spec" and "face(17) or face(23)" in info.value.message


def test_an_integral_float_size_is_its_int():
    assert nema_motor.face(23.0) == N23 and str(nema_motor.face(17.0)) == "nema_motor NEMA 17"


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_nema_motor_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "nema_motor"]) == 0
    out = capsys.readouterr().out
    for line in ("spec face(size: int = 17) -> NemaFace",
                 "  follow: self.follows(nema_motor.face(...), pilot=<feature>, holes=<pattern>)",
                 "  example nema_motor NEMA 17", "  example nema_motor NEMA 23",
                 "    bolts = 31mm  (Trinamic, QSH4218 Manual (V1.03, 2007), figure 3.2, dimensions)",
                 "    pilot = 38.1mm  (Omega Engineering, OMHT series stepper motors, NEMA 11 to 34, p. D-2, OMHT17 "
                 "and OMHT23 drawings)"):
        assert line in out.splitlines(), line
    for item in RULES + ["pilot-depth", "flange-seat", "screws", "flange-bolts"]:
        assert f"    {item}: " in out, item
    assert main(["card", "nema_motor", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [s["name"] for s in card["specs"]] == ["face"]
    assert [r["id"] for r in card["specs"][0]["rules"]] == RULES


def test_the_card_is_found_by_its_keywords(capsys):
    from aicad.cards import find_cards

    for query in ("NEMA 17", "nema23", "stepper"):
        assert get_card("nema_motor") in find_cards(query), query
    assert main(["catalog", "stepper"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: nema_motor (aicad card nema_motor)"
    assert spec_call(get_card("nema_motor")) == "nema_motor.face(...)"
    assert "NEMA" in nema_motor.WEAK_KEYWORDS


PART = '''"""A mount for a NEMA 17 stepper."""
from aicad import Box, Part, mm


class Mount(Part):
    def build(self):
        self.plate = Box(60 * mm, 60 * mm, 5 * mm)
'''


def _hints(tmp_path, capsys, text: str) -> list[dict]:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "mount.py").write_text(text)
    assert main(["build", str(root / "parts" / "mount.py"), "--json"]) == 0
    return [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "card-available"]


def test_nema_17_hints_the_motor_card_alone_and_a_wall_plate_the_wall_plate_card_alone(tmp_path, capsys):
    [hint] = _hints(tmp_path, capsys, PART)
    assert hint["message"] == ("parts/mount.py:1 names NEMA 17: aicad has the card 'nema_motor' (aicad card "
                               "nema_motor); follow it with self.follows(nema_motor.face(...), ...) so the build "
                               "checks it")
    [hint] = _hints(tmp_path, capsys, PART.replace("mount for a NEMA 17 stepper", "NEMA WD 6 wall plate"))
    assert "aicad has the card 'nema_wd6'" in hint["message"]
    assert _hints(tmp_path, capsys, PART.replace("mount for a NEMA 17 stepper", "NEMA motor mount")) == []


def test_a_build_that_asks_for_a_missing_size_reports_unknown_spec():
    class Wrong(Part):
        def build(self):
            self.plate = Box(60 * mm, 60 * mm, 5 * mm)
            self.follows(nema_motor.face(34), pilot=self.plate)

    result = build(Wrong())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "unknown-spec" and "face(17) or face(23)" in error.message


def test_a_quantity_pilot_hole_helper_is_plain():
    hole = N17.pilot_hole()
    assert type(hole) is Quantity and hole == 22.3 * mm


# --- D1 Task 3: the shaft, and a teardropped pilot ------------------------------------------------------------------


def test_the_shaft_fields_are_the_shared_data():
    from aicad.kits.mech.catalogue import data

    assert (N17.shaft_length, N17.flat_length, N17.flat) == (24 * mm, 15 * mm, 4.5 * mm)
    assert (N23.shaft_length, N23.flat_length, N23.flat) == (20.6 * mm, 15 * mm, 5.8 * mm)
    assert data.nema(17).shaft_length is N17.shaft_length and data.nema(23).flat is N23.flat
    assert N17.shaft_length.source.kind == "maker" and "MOONS" in str(N17.shaft_length.source)


def test_aicad_card_nema_motor_lists_the_shaft(capsys):
    assert main(["card", "nema_motor"]) == 0
    out = capsys.readouterr().out
    assert "    flat_length = 15mm  (MOONS' hybrid stepper motors catalog, p. 37, MS17HD dimensional drawing)" in \
        out.splitlines()


class Upright(Part):
    """A plate standing upright (its face square to y), printed flat side down on FDM: the pilot's axis is
    horizontal, so a spec-made bore is a teardrop; `pilot_d` is that bore's nominal diameter."""

    process = "fdm"
    spec = N17
    size = 70 * mm
    pilot_d = 21.95 * mm  # hole.bore(21.95, "slide") prints 22.35mm: inside 22.3 to 22.5mm
    shift = (0 * mm, 0 * mm)

    def pilot_hole(self):
        from aicad import hole

        return Holes(hole.bore(self.pilot_d, fit="slide"), at=[(0 * mm, 0 * mm)]).through(self.plate.front)

    def build(self):
        self.plate = Box(self.size, 5 * mm, self.size)
        self.pilot = self.pilot_hole()
        places = [(u + self.shift[0], v + self.shift[1]) for u, v in self.spec.pattern()]
        self.holes = Holes(clearance(self.spec.screw), at=places).through(self.plate.front)
        self.follows(self.spec, pilot=self.pilot, holes=self.holes)


def fdm():
    from aicad.profile import Profile

    return Profile(process="fdm")


def test_a_teardropped_pilot_on_fdm_passes_both_rules():
    """Spec §5: the card measures the pilot's round part and checks the teardrop's point lies outside the boss."""
    result = build(Upright(), fdm())
    rules = rules_of(result)
    assert list(rules) == RULES
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items()}
    assert "teardrop" in str(rules["pilot-fit"].measured)
    assert rules["pilot-fit"].measured.startswith("22.35mm (a teardrop's round part")


def test_a_teardrop_whose_round_part_is_small_fails_pilot_fit():
    small = type("Small", (Upright,), {"pilot_d": 21.5 * mm})
    check = assert_fails_alone(build(small(), fdm()), "pilot-fit")
    assert "21.9mm" in str(check.measured)


def test_bolt_square_centres_on_the_teardrops_round_part():
    off = type("Off", (Upright,), {"shift": (0 * mm, 0.5 * mm)})
    assert_fails_alone(build(off(), fdm()), "bolt-square")


def test_a_d_shaped_pilot_still_fails_as_not_round():
    class DPilot(Plate):
        def build(self):
            self.plate = Box(70 * mm, 70 * mm, 5 * mm)
            self.pilot = Extrude(Sketch.d_shape(22.4 * mm, 20 * mm).on(self.plate.top), 5 * mm, cut=True)
            self.holes = Holes(clearance(M3), at=N17.pattern()).through(self.plate.top)
            self.follows(N17, pilot=self.pilot, holes=self.holes)

    check = assert_fails_alone(build(DPilot()), "pilot-fit")
    assert str(check.measured).endswith("not round")


def test_a_teardrop_a_fifth_of_a_millimetre_under_the_band_fails_and_names_how_to_make_the_hole():
    under = type("Under", (Upright,), {"pilot_d": 21.7 * mm})  # prints 22.1mm round: 0.2mm under 22.3
    check = assert_fails_alone(build(under(), fdm()), "pilot-fit")
    assert check.measured.startswith("22.1mm (a teardrop's round part")
    assert "hole.bore(spec.pilot, fit=" in check.expected and "teardrop=False" in check.expected


def test_a_round_hole_on_a_part_that_is_not_fdm_does_not_name_the_teardrop():
    check = assert_fails_alone(plate(pilot_d=22 * mm), "pilot-fit")
    assert "teardrop" not in check.expected


def test_a_nema_23_teardrop_passes():
    class Upright23(Upright):
        spec = N23
        size = 90 * mm
        pilot_d = 38.05 * mm  # prints 38.45mm: inside 38.4 to 38.6mm

    result = build(Upright23(), fdm())
    checks = rules_of(result)
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert checks["pilot-fit"].measured.startswith("38.45mm (a teardrop's round part")


@pytest.mark.parametrize("point", [0, 30, 90, 180])
def test_a_teardrop_whose_point_is_not_up_passes(point):
    """A drawn teardrop (45deg sides, R 11.2mm) with its point `point`deg round from +u: the hole still holds the
    boss's circle every way, so it fits; where the point points is the printability lints' business."""
    r, a = 11.2, math.radians(point)
    tip = (r * math.sqrt(2) * math.cos(a), r * math.sqrt(2) * math.sin(a))
    t1, t2 = (tuple(r * f(a + s * math.pi / 4) for f in (math.cos, math.sin)) for s in (1, -1))
    teardrop = lambda: (Sketch.path(start=tuple(c * mm for c in tip)).line_to(tuple(c * mm for c in t1))
                        .arc_to(tuple(c * mm for c in t2), center=(0 * mm, 0 * mm), ccw=True).close())

    class Drawn(Upright):
        def pilot_hole(self):
            return Extrude(teardrop().on(self.plate.front), 5 * mm, cut=True)

    checks = rules_of(build(Drawn(), fdm()))
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert checks["pilot-fit"].measured.startswith("22.4mm (a teardrop's round part")


@pytest.mark.parametrize("turn", [0, 25, 45, 65, 90])
def test_a_d_hole_whose_flat_cuts_the_boss_fails_however_it_is_turned(turn):
    """The D is 22.4mm across with its flat 8.8mm from the centre: inside the 22mm boss's circle. Turned 25 to 65deg
    its bounding box is square (equal spans), but its flat still cuts the boss."""

    class DPilot(Plate):
        def build(self):
            self.plate = Box(70 * mm, 70 * mm, 5 * mm)
            self.pilot = Extrude(Sketch.d_shape(22.4 * mm, 20 * mm).on(self.plate.top, turn=turn * deg), 5 * mm,
                                 cut=True)
            self.holes = Holes(clearance(M3), at=N17.pattern()).through(self.plate.top)
            self.follows(N17, pilot=self.pilot, holes=self.holes)

    check = assert_fails_alone(build(DPilot()), "pilot-fit")
    assert str(check.measured).endswith("not round")


# --- Measure.round_wall ---------------------------------------------------------------------------------------------


def measure_of(part, profile=None):
    from aicad.kernel.cards import KernelMeasure

    result = build(part, profile) if profile is not None else build(part)
    assert result.built is not None, result.diagnostics
    return KernelMeasure(result.built, result.profile, result.built.part.follows_records[0])


def test_round_wall_of_a_round_pilot_is_its_diameter_and_a_point_on_its_axis():
    d, point = measure_of(Plate()).round_wall("pilot")
    assert d == 22.3 * mm
    assert (point[0].value, point[1].value) == (0, 0)


def test_round_wall_of_a_teardrop_is_its_round_part():
    d, point = measure_of(Upright(), fdm()).round_wall("pilot")
    assert d == 22.35 * mm
    assert (point[0].value, point[2].value) == (0, 35)  # on the hole's axis (along y), mid-height


def test_round_wall_of_a_slot_is_not_measurable():
    class Slotted(Plate):
        def build(self):
            self.plate = Box(70 * mm, 70 * mm, 5 * mm)
            self.pilot = Extrude(Sketch.slot(24.3 * mm, 22.3 * mm).on(self.plate.top), 5 * mm, cut=True)
            self.holes = Holes(clearance(M3), at=N17.pattern()).through(self.plate.top)
            self.follows(N17, pilot=self.pilot, holes=self.holes)

    with pytest.raises(CardError) as info:
        measure_of(Slotted()).round_wall("pilot")
    assert info.value.code == "not-measurable" and "different axes" in info.value.message


def test_round_wall_of_holes_on_different_axes_is_not_measurable():
    with pytest.raises(CardError) as info:
        measure_of(Plate()).round_wall("holes")  # the four screw holes: four axes
    assert info.value.code == "not-measurable" and "different axes" in info.value.message


def test_round_wall_of_round_faces_of_two_radii_is_not_measurable(monkeypatch):
    import aicad.kernel.cards

    real = aicad.kernel.cards._radii  # the pilot's one wall read with a second, wider one beside it
    monkeypatch.setattr(aicad.kernel.cards, "_radii", lambda faces: [*real(faces), real(faces)[0] + 0.5])
    with pytest.raises(CardError) as info:
        measure_of(Plate()).round_wall("pilot")
    assert info.value.code == "not-measurable" and "different radii" in info.value.message
