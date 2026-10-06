"""The `arca` card (M2e Task 7): the Arca-Swiss dovetail. A plate extruded from the card's `profile()` passes every
rule; the same profile flipped fails `widest-at-clamp` alone; a plate that breaks one rule fails that rule alone,
citing its source; the helpers give the research note's values (docs/superpowers/research/cards/arca.md); `aicad
card arca` shows them."""
import json
import math

import pytest

from aicad import Assembly, Datum, Extrude, Part, Sketch, build, clearance, deg, inch, mm
from aicad.cards import CardError, find_cards, get_card, arca, iso_1222, spec_call
from aicad.cli import main
from tests.cards._helpers import assert_fails_alone, failed, rules_of

SPEC = arca.dovetail()
RULES = ["widest-at-clamp", "width", "bevel-angle", "edge-height"]


def section(width=38.1, foot=1.905, edge=5.0, angle=45.0, height=10.16) -> Sketch:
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
    assert checks["widest-at-clamp"].measured == ("narrowing from 38.1mm near the clamp face to 31.91mm toward the "
                                                  "load face")
    assert checks["width"].measured == "36.83mm, 2.54mm above the clamp face"
    assert checks["bevel-angle"].measured == "45deg and 45deg"
    assert checks["edge-height"].measured == "5mm from the clamp face"


def test_the_same_profile_flipped_fails_widest_at_clamp_alone():
    # 1e's plates: the dovetail upside down, its narrow side on the clamp. Its own sizes still measure right.
    result = build(plate(flip=True))
    check = assert_fails_alone(result, "widest-at-clamp")
    assert check.measured == ("widening from 31.91mm near the clamp face to 38.1mm toward the load face: the bevels "
                              "face the clamp face, the plate is upside down")
    assert rules_of(result)["width"].measured == "36.83mm, 2.54mm above the load face (the plate is upside down)"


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


def test_a_bevel_from_the_clamp_faces_edge_fails_the_width():
    # 38mm at the clamp face, bevelled from there: FLM's plate, "about 1mm too narrow/thin for most other clamps"
    check = assert_fails_alone(build(plate(profile=lambda self: section(width=38.0, foot=0.0))), "width")
    assert check.measured == "32.92mm, 2.54mm above the clamp face"
    assert check.expected == "36.43mm to 37.18mm, 2.54mm above the clamp face"


def test_a_dovetail_too_wide_fails_the_width():
    check = assert_fails_alone(build(plate(profile=lambda self: section(width=39.0))), "width")
    assert check.measured == "37.73mm, 2.54mm above the clamp face"


def test_a_bevel_at_50deg_fails_the_bevel_angle():
    check = assert_fails_alone(build(plate(profile=lambda self: section(angle=50.0))), "bevel-angle")
    assert check.measured == "50deg and 50deg" and check.expected == "45deg +/- 0.5deg"
    assert failed(build(plate(profile=lambda self: section(angle=45.4)))) == []


def test_a_short_edge_fails_the_edge_height():
    check = assert_fails_alone(build(plate(profile=lambda self: section(edge=4.5))), "edge-height")
    assert check.measured == "4.5mm from the clamp face" and check.expected == ">= 4.83mm from the clamp face"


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


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_values():
    assert (SPEC.width, SPEC.foot, SPEC.corner) == (1.5 * inch, 0.075 * inch, 0.063 * inch)
    assert (SPEC.gauge_h, SPEC.gauge_min, SPEC.gauge_max, SPEC.spread) == (
        0.1 * inch, 1.446 * inch, 1.452 * inch, 0.3 * mm)
    assert (SPEC.bevel_angle, SPEC.bevel_tol, SPEC.edge_min, SPEC.edge_h, SPEC.plate_h) == (
        45 * deg, 0.5 * deg, 0.19 * inch, 5 * mm, 0.4 * inch)
    assert SPEC.spread.typical and SPEC.edge_h.typical and SPEC.spread.source.kind == "public"
    assert str(SPEC) == "arca dovetail" and arca.PUBLIC_ONLY == {"spread", "edge_h"}


def test_the_profile():
    sketch = SPEC.profile()
    assert [k for k in sketch.keys if not str(k).startswith("fillet")] == [
        "clamp", "edge", "bevel", "side", "load", "other_side", "other_bevel", "other_edge"]
    segments = {s[0]: s[2] for s in sketch.dims["segments"] if s[1] == "line"}
    (a, b) = segments["bevel"]
    ends = sorted([a, b], key=lambda q: q[1])
    assert ends[0][0] == pytest.approx(19.05) and ends[0][1] == pytest.approx(1.905)
    assert ends[1][1] == pytest.approx(5.0) and ends[0][0] - ends[1][0] == pytest.approx(5.0 - 1.905)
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
        assert (f"{text_mm(spec.gauge_h)} above the dovetail's base, its width across the bevels is "
                f"{text_mm(spec.gauge_min)} to {text_mm(spec.gauge_max)} (RRS's), give or take {spec.spread}") in \
            text["width"]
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
    assert "    width = 38.1mm" in out and "the RRS 1.5in Dovetail Standard drawing" in out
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
