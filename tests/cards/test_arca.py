"""The `arca` card (M2e Task 7): the Arca-Swiss dovetail. A plate extruded from the card's `profile()` passes every
rule; the same profile flipped fails `widest-at-clamp` alone; a plate that breaks one rule fails that rule alone,
citing its source; the helpers give the research note's values (docs/sources/cards/arca.md); `aicad
card arca` shows them."""
import json
import math

import pytest

from aicad import Assembly, Datum, Extrude, Part, Sketch, build, clearance, deg, inch, mm
from aicad.cards import CardError, find_cards, get_card, arca, iso_1222, spec_call
from aicad.cards.arca import _section, edge_height, widest_at_clamp, width
from aicad.cli import main
from tests.cards._helpers import assert_fails_alone, failed, rules_of

SPEC = arca.dovetail()
RULES = ["widest-at-clamp", "width", "bevel-angle", "edge-height"]


def section(width=38.0, foot=2.4, edge=5.0, angle=45.0, height=10.16) -> Sketch:
    """A dovetail section drawn by hand, keyed as `profile()`'s, with square clamp-face corners: `width` from the
    clamp face up to `foot`, bevels at `angle` to the clamp face up to `edge`, straight up to `height` (mm)."""
    w = width / 2
    top = w - (edge - foot) / math.tan(math.radians(angle))

    def p(u, v):
        return (u * mm, v * mm)

    path = Sketch.path(start=p(-w, 0)).line_to(p(w, 0), key="clamp")
    if foot:
        path = path.line_to(p(w, foot), key="edge")
    path = (path.line_to(p(top, edge), key="bevel").line_to(p(top, height), key="side")
            .line_to(p(-top, height), key="load").line_to(p(-top, edge), key="other_side"))
    if foot:
        return path.line_to(p(-w, foot), key="other_bevel").close(key="other_edge")
    return path.close(key="other_bevel")


def row(width, neck, edge) -> Sketch:
    """An AFX row (plate width lower / upper, edge height) as a section: 45deg bevels from `width` to `neck`, up to
    `edge`."""
    return section(width=width, foot=edge - (width - neck) / 2, edge=edge)


class Plate(Part):
    """A 90mm plate along y extruded from `profile()`, its clamp face at z=0 facing down; `flip` draws the section
    turned upside down (its narrow side on the clamp) and binds the face then at the bottom as the clamp face."""

    flip = False

    def profile(self):
        return SPEC.profile()

    def build(self):
        self.section = Datum.frame(normal="+y")
        sketch = self.profile().on(self.section, turn=180 * deg) if self.flip else self.profile().on(self.section)
        self.plate = Extrude(sketch, 90 * mm)
        self.port("clamp_face", self.plate.side["load" if self.flip else "clamp"])
        self.port("load_face", self.plate.side["clamp" if self.flip else "load"])
        self.port("bevel", self.plate.side["bevel"])
        self.port("other_bevel", self.plate.side["other_bevel"])
        self.bind()

    def bind(self):
        self.follows(SPEC, clamp_face=self.ports["clamp_face"], load_face=self.ports["load_face"],
                     bevel=self.ports["bevel"], other_bevel=self.ports["other_bevel"])


def plate(**attrs) -> Plate:
    return type("Plate", (Plate,), attrs)()


# --- plates that follow the card ----------------------------------------------------------------------------------


def test_a_plate_extruded_from_the_profile_passes_every_rule():
    result = build(plate())
    checks = rules_of(result)
    assert list(checks) == RULES
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    assert checks["widest-at-clamp"].measured == ("narrowing from 38mm near the clamp face to 32.8mm toward the "
                                                  "load face")
    assert checks["width"].measured == "37.72mm, 2.54mm above the clamp face"
    assert checks["bevel-angle"].measured == "45deg and 45deg"
    assert checks["edge-height"].measured == "5mm from the clamp face"


def test_the_same_profile_flipped_fails_widest_at_clamp_alone():
    # 1e's plates: the dovetail upside down, its narrow side on the clamp. Its own sizes still measure right.
    result = build(plate(flip=True))
    check = assert_fails_alone(result, "widest-at-clamp")
    assert check.measured == ("widening from 32.8mm near the clamp face to 38mm toward the load face: the bevels "
                              "face the clamp face, the plate is upside down")
    assert rules_of(result)["width"].measured == "37.72mm, 2.54mm above the load face (the plate is upside down)"


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = arca.dovetail()
            self.section = Datum.frame(normal="+y")                        # the plate runs along y
            self.plate = Extrude(spec.profile().on(self.section), 90 * mm)  # its clamp face at z=0, facing down
            self.follows(spec, clamp_face=self.plate.side["clamp"], load_face=self.plate.side["load"],
                         bevel=self.plate.side["bevel"], other_bevel=self.plate.side["other_bevel"])

    assert 'bevel=self.plate.side["bevel"], other_bevel=self.plate.side["other_bevel"])' in arca.__doc__
    result = build(Example())
    assert list(rules_of(result)) == RULES and failed(result) == []


def test_a_plate_turned_in_an_assembly_passes():
    class Rig(Assembly):
        def build(self):
            self.plate = plate(bind=lambda self: None).at(20 * mm, 30 * mm, 40 * mm, turn=35 * deg)
            self.follows(SPEC, clamp_face=self.plate.ports["clamp_face"], load_face=self.plate.ports["load_face"],
                         bevel=self.plate.ports["bevel"], other_bevel=self.plate.ports["other_bevel"])

    result = build(Rig())
    assert failed(result) == [] and list(rules_of(result)) == RULES and result.ok


def test_a_slotted_arca_plate_follows_both_cards():
    camera = iso_1222.camera_screw("1/4-20")

    class Slotted(Plate):
        def bind(self):
            super().bind()
            clamp = self.plate.side["clamp"]
            self.seat = Extrude(Sketch.slot(50 * mm, camera.screw.head_d + 2 * mm, along="v").on(clamp), 4 * mm, cut=True)
            self.slot = Extrude(Sketch.slot(50 * mm, clearance(camera.screw, "close"), along="v").on(clamp), cut=True)
            self.follows(camera, bearing_face=self.plate.side["load"], screw_seat=self.seat.end)

    result = build(Slotted())
    checks = [c for c in result.checks if c.code == "follows-rule"]
    assert len(checks) == 5 and all(c.passed for c in checks), [c.message for c in checks]


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_bevel_from_the_clamp_faces_edge_fails_the_width_naming_the_cause():
    # 38mm at the clamp face, bevelled from there: FLM's plate, "about 1mm too narrow/thin for most other clamps"
    check = assert_fails_alone(build(plate(profile=lambda self: section(width=38.0, foot=0.0))), "width")
    assert check.measured == ("32.92mm, 2.54mm above the clamp face: its bevels start 0mm above it, from a full width "
                              "of 38mm, where the makers' start 2.4mm up from 38mm (draw the section with "
                              "arca.dovetail().profile())")
    assert check.expected == "34.6mm to 39mm, 2.54mm above its base"


def test_bevels_started_high_on_a_thick_block_fail_the_width_naming_the_cause():
    check = assert_fails_alone(build(plate(profile=lambda self: section(foot=8.0, edge=11.0, height=20.0))), "width")
    assert check.measured.startswith("48.92mm, 2.54mm above the clamp face: its bevels start 8mm above it, from a "
                                     "full width of 38mm,")


def test_a_dovetail_too_wide_fails_the_width():
    check = assert_fails_alone(build(plate(profile=lambda self: section(width=41.0))), "width")
    assert check.measured.startswith("40.72mm, 2.54mm above the clamp face: its bevels start 2.4mm above it")


@pytest.mark.parametrize("width, neck, edge", [
    (38.0, 32.8, 5.0),  # RRS and Benro, as AFX measures them: the brief's 38 / 32.8 at 5mm
    (38.1, 32.8, 5.2),  # Kirk
    (37.8, 32.8, 5.5),  # Pro Media Gear
    (37.6, 32.2, 5.5),  # Pro Media Gear's generic L plate
    (38.7, 32.3, 5.0),  # Foba
    (39.0, 34.2, 4.9),  # Giottos: about 39mm, working in other makers' clamps
], ids=["rrs-benro", "kirk", "pmg", "pmg-l", "foba", "giottos"])
def test_the_makers_plates_as_afx_measures_them_pass_the_width(width, neck, edge):
    assert failed(build(plate(profile=lambda self: row(width, neck, edge)))) == []


def test_rrs_s_own_drawing_passes():
    # 1.500in wide from 0.075in above the clamp face: 1.45in (36.83mm) at the gauge line
    result = build(plate(profile=lambda self: section(width=38.1, foot=1.905)))
    assert failed(result) == [] and rules_of(result)["width"].measured == "36.83mm, 2.54mm above the clamp face"


def test_a_bevel_at_50deg_fails_the_bevel_angle():
    check = assert_fails_alone(build(plate(profile=lambda self: section(angle=50.0))), "bevel-angle")
    assert check.measured == "50deg and 50deg" and check.expected == "45deg +/- 0.5deg"
    assert failed(build(plate(profile=lambda self: section(angle=45.4)))) == []


def test_a_short_edge_fails_the_edge_height():
    check = assert_fails_alone(build(plate(profile=lambda self: section(edge=4.5))), "edge-height")
    assert check.measured == "4.5mm from the clamp face" and check.expected == ">= 4.83mm from its base"


def test_a_load_face_that_is_not_opposite_fails_widest_at_clamp():
    class Sideways(Plate):
        def bind(self):
            self.follows(SPEC, clamp_face=self.ports["clamp_face"], load_face=self.plate.side["side"],
                         bevel=self.ports["bevel"], other_bevel=self.ports["other_bevel"])

    check = assert_fails_alone(build(Sideways()), "widest-at-clamp")
    assert check.measured.startswith("the load face is not the clamp face's opposite")


def test_a_bevel_bound_to_a_square_face_is_no_dovetail():
    class Square(Plate):
        def bind(self):
            self.follows(SPEC, clamp_face=self.ports["clamp_face"], load_face=self.ports["load_face"],
                         bevel=self.plate.side["side"], other_bevel=self.ports["other_bevel"])

    result = build(Square())
    assert failed(result) == RULES
    assert rules_of(result)["width"].measured == "a bevel stands square to the clamp face: no dovetail"


def test_bevels_facing_different_ways_are_no_dovetail():
    def leaning(self):  # the right bevel rises inward, the left one leans out over the clamp face
        def p(u, v):
            return (u * mm, v * mm)

        return (Sketch.path(start=p(-16, 0)).line_to(p(19, 0), key="clamp").line_to(p(19, 2), key="edge")
                .line_to(p(16, 5), key="bevel").line_to(p(16, 10), key="side").line_to(p(-19, 10), key="load")
                .line_to(p(-19, 5), key="other_side").line_to(p(-16, 2), key="other_bevel")
                .close(key="other_edge"))

    result = build(plate(profile=leaning))
    assert failed(result) == ["widest-at-clamp", "width", "edge-height"]
    assert rules_of(result)["width"].measured == ("the bevels face different ways, one toward the clamp face and one "
                                                  "away: no dovetail")


def test_one_bevel_bound_twice_is_no_dovetail():
    class Twice(Plate):
        def bind(self):
            self.follows(SPEC, clamp_face=self.ports["clamp_face"], load_face=self.ports["load_face"],
                         bevel=self.ports["bevel"], other_bevel=self.ports["bevel"])

    result = build(Twice())
    assert failed(result) == ["widest-at-clamp", "width", "edge-height"]
    assert rules_of(result)["width"].measured == "the two bevels are parallel faces: no dovetail"


def test_a_bevel_parallel_to_the_base_is_no_dovetail():
    class Measure:
        """Face normals, centers and spans given directly, for a role binding no solid has."""
        normals = {"clamp_face": (0.0, 0.0, -1.0), "load_face": (0.0, 0.0, 1.0),
                   "bevel": (0.0, 0.0, -1.0), "other_bevel": (math.sqrt(0.5), 0.0, -math.sqrt(0.5))}
        centers = {"clamp_face": (0.0, 0.0, 0.0), "load_face": (0.0, 0.0, 10.0),
                   "bevel": (-10.0, 0.0, 2.0), "other_bevel": (19.0, 0.0, 2.0)}
        spans = {"bevel": (2.0, 2.0), "other_bevel": (0.0, 4.0)}

        def normal(self, role):
            return self.normals[role]

        def center(self, role):
            return tuple(c * mm for c in self.centers[role])

        def span(self, role, direction):
            return tuple(v * mm for v in self.spans[role])

    text = "a bevel is parallel to the base face: no dovetail"
    assert _section(Measure()) == text
    check = widest_at_clamp.fn(Measure(), SPEC)
    assert not check.ok and check.measured == text
    assert width.fn(Measure(), SPEC).measured == text
    assert edge_height.fn(Measure(), SPEC).measured == text


def test_a_groove_is_no_dovetail():
    def notched(self):  # a 45deg V notch along the load face
        top, h = 16.4, 10.16

        def p(u, v):
            return (u * mm, v * mm)

        return (Sketch.path(start=p(-19, 0)).line_to(p(19, 0), key="clamp").line_to(p(19, 2.4), key="edge")
                .line_to(p(top, 5), key="bevel").line_to(p(top, h), key="side").line_to(p(4, h), key="load")
                .line_to(p(0, h - 4), key="notch").line_to(p(-4, h), key="other_notch")
                .line_to(p(-top, h), key="load_2").line_to(p(-top, 5), key="other_side")
                .line_to(p(-19, 2.4), key="other_bevel").close(key="other_edge"))

    class Grooved(Plate):
        def profile(self):
            return notched(self)

        def bind(self):
            self.follows(SPEC, clamp_face=self.ports["clamp_face"], load_face=self.ports["load_face"],
                         bevel=self.plate.side["notch"], other_bevel=self.plate.side["other_notch"])

    result = build(Grooved())
    assert failed(result) == ["widest-at-clamp", "width", "edge-height"]
    assert rules_of(result)["width"].measured == "the bevels face each other (a groove, not a dovetail)"


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_values():
    assert (SPEC.full_w, SPEC.neck, SPEC.corner, SPEC.foot) == (38 * mm, 32.8 * mm, 0.063 * inch, 2.4 * mm)
    assert (SPEC.gauge_h, SPEC.gauge_lo, SPEC.gauge_hi) == (0.1 * inch, 34.6 * mm, 39 * mm)
    assert (SPEC.bevel_angle, SPEC.bevel_tol, SPEC.edge_min, SPEC.edge_h, SPEC.plate_h) == (
        45 * deg, 0.5 * deg, 0.19 * inch, 5 * mm, 0.4 * inch)
    assert SPEC.neck.typical and SPEC.edge_h.typical
    assert {SPEC.gauge_lo.source.kind, SPEC.gauge_hi.source.kind, SPEC.neck.source.kind} == {"public"}
    assert SPEC.full_w.source.kind == "maker"
    assert 32.5 <= SPEC.neck.value <= 35  # 1e's must-have: about 32.8mm (32.5 to 35)
    assert str(SPEC) == "arca dovetail"
    assert arca.PUBLIC_ONLY == {"neck", "edge_h", "gauge_lo", "gauge_hi", "width"}


def test_the_profile():
    sketch = SPEC.profile()
    assert [k for k in sketch.keys if not str(k).startswith("fillet")] == [
        "clamp", "edge", "bevel", "side", "load", "other_side", "other_bevel", "other_edge"]
    segments = {s[0]: s[2] for s in sketch.dims["segments"] if s[1] == "line"}
    (a, b) = segments["bevel"]
    ends = sorted([a, b], key=lambda q: q[1])
    assert ends[0] == pytest.approx((19.0, 2.4)) and ends[1] == pytest.approx((16.4, 5.0))  # 38mm in to 32.8mm
    assert max(q[1] for s in segments.values() for q in s) == pytest.approx(10.16)  # plate_h
    assert max(q[1] for s in SPEC.profile(12 * mm).dims["segments"] for q in s[2]) == pytest.approx(12)


@pytest.mark.parametrize("height", [5 * mm, 3 * mm, 12, 12 * deg])
def test_a_profile_no_taller_than_the_bevels_is_refused(height):
    with pytest.raises(CardError) as info:
        SPEC.profile(height)
    assert info.value.code == "unknown-spec" and "over the bevels' 5mm" in info.value.message


def test_the_rule_and_convention_text_is_the_specs_values():
    def text_mm(q):
        return f"{round(q.value, 2) + 0.0:g}mm"

    for spec in arca.EXAMPLES:
        text = {r.id: r.text for r in type(spec).rules}
        assert (f"across the bevels' line, {text_mm(spec.gauge_h)} above the dovetail's base (RRS's gauge line), it is "
                f"{text_mm(spec.gauge_lo)} to {text_mm(spec.gauge_hi)}:") in text["width"]
        assert f"at {spec.bevel_angle} +/- {spec.bevel_tol} to the clamp face" in text["bevel-angle"]
        assert f"at least {text_mm(spec.edge_min)} from the dovetail's base" in text["edge-height"]
        conventions = {c.id: c.text for c in type(spec).conventions}
        assert "M3 x 6mm socket head screws" in conventions["stops"]
        assert "1/4-20 x 12.7mm" in conventions["slot"]
        assert f"up to {text_mm(spec.edge_min)} above the clamp face" in conventions["jaws"]


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_arca_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "arca"]) == 0
    out = capsys.readouterr().out
    for line in ("spec dovetail() -> Dovetail",
                 "  follow: self.follows(arca.dovetail(...), clamp_face=<face>, load_face=<face>, bevel=<face>, "
                 "other_bevel=<face>)",
                 "  example arca dovetail"):
        assert line in out.splitlines(), line
    assert "    full_w = 38mm" in out and "the RRS 1.5in Dovetail Standard drawing" in out
    for item in RULES + ["stops", "slot", "anti-twist", "jaws"]:
        assert f"    {item}: " in out, item
    assert main(["card", "arca", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [r["id"] for r in card["specs"][0]["rules"]] == RULES


def test_the_card_is_found_by_its_keywords(capsys):
    for query in ("Arca-Swiss", "arca plate", "quick release plate", "dovetail"):
        assert get_card("arca") in find_cards(query), query
    assert main(["catalog", "arca"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: arca (aicad card arca)"
    assert spec_call(get_card("arca")) == "arca.dovetail(...)"
    assert "dovetail" in arca.WEAK_KEYWORDS


PART = '''"""An Arca-Swiss plate for my camera."""
from aicad import Box, Part, mm


class Plate(Part):
    def build(self):
        self.plate = Box(38 * mm, 90 * mm, 10 * mm)
'''


def test_a_part_naming_an_arca_plate_gets_the_hint_and_a_bare_dovetail_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "plate.py").write_text(PART)
    assert main(["build", str(root / "parts" / "plate.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    assert "aicad has the card 'arca'" in hint["message"]
    (root / "parts" / "plate.py").write_text(PART.replace("An Arca-Swiss plate for my camera", "A dovetail joint"))
    assert main(["build", str(root / "parts" / "plate.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == []
