"""belt_ok (G2b Task 7, spec §2, §9.2): one check per rule, sourced; geometric rules fail or warn (an allowable code
the build lists as a warning), the tension targets are info."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import BallBearing, Idler, Pulley

R = 20 * 2 / math.pi / 2
PLANE = 10 * mm


class Carriage(Part):
    """Two clamp frames on the top run at x 135 and 165 (u toward the next wraps); `rise` lifts clamp_a off the run
    in y (`rise_b` clamp_b), `skew` turns its u, `dx` moves the whole carriage along x."""

    process = "fdm"
    rise = 0 * mm
    rise_b = 0 * mm
    skew = 0 * deg
    dx = 0 * mm

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm + self.dx, R * mm + 12 * mm, PLANE - 4 * mm)
        self.a = Datum.frame(at=(135 * mm + self.dx, R * mm + self.rise, PLANE), normal="+z",
                             turn=180 * deg + self.skew)
        self.b = Datum.frame(at=(165 * mm + self.dx, R * mm + self.rise_b, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Slider(Part):
    """The idler's slider, a block the tensioner slide moves."""

    def build(self):
        self.body = Box(20 * mm, 30 * mm, 4 * mm).at(300 * mm, 0 * mm, -6 * mm)


class Axis(Assembly):
    """The Task 5 axis with a tensioner: the idler on a slider sliding along x, its range `travel`."""

    carriage_cls = Carriage
    travel = (-5 * mm, 5 * mm)
    stroke = (-100 * mm, 100 * mm)  # the carriage's slide
    tensioned = True
    lockable = True

    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.slider = Slider()
        self.carriage = self.carriage_cls()
        tension = mech.Slide(self.slider, along="+x", range=self.travel, at=0 * mm, carried=[self.idler]) \
            if self.tensioned else None
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=tension,
                              lockable=self.lockable)

    def checks(self):
        slide = mech.Slide(self.carriage, along="+x", range=self.stroke, at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=slide)


def _rules(**attrs) -> dict:
    result = build(type("A", (Axis,), attrs)())
    out = {c.name.split(": ")[-1]: c for c in result.checks if c.name.startswith("belt_ok")}
    out["_warnings"] = [d for d in result.diagnostics if d.level == "warning"]
    return out


@pytest.fixture(scope="module")
def ok():
    return _rules()


def test_an_open_belt_on_a_slide_passes_belt_ok(ok):
    """Spec §9.2: an open belt on a slide solves its length and passes belt_ok."""
    rules = {k: v for k, v in ok.items() if k != "_warnings"}
    assert sorted(rules) == sorted(mech.belt_checks.RULES)
    assert all(c.status == "pass" and c.warns is None for c in rules.values()), {
        k: c.message for k, c in rules.items() if c.status != "pass" or c.warns}
    assert not ok["_warnings"]
    assert "cut 634mm" in ok["length"].message
    assert "at least 6 on each loaded pulley (Gates LP&P pp. 68, 104)" in ok["teeth"].message


def test_the_tension_is_info_with_its_sources(ok):
    text = ok["tension"].message
    assert "minimum 9.34N, general 44.5N (Tables 7, 8)" in text and "11 g/m" in text and "6.7 g/m" in text


def test_the_tensioner_shows_its_record(ok):
    record = {i.name: i for i in ok["tensioner"].inputs}
    assert record["T"].provenance == "datasheet" and record["L"].provenance == "measured"
    assert record["slack"].provenance == "typical" and "determined experimentally" in record["slack"].source


def test_a_belt_leaving_a_20t_at_a_right_angle_warns_at_5_teeth():
    """Spec §9.2: a belt leaving a 20T at a right angle warns at 5 teeth (a U: the pulley over a 20T idler 200mm
    below, both wrapped 90deg, the clamps on the top and bottom runs)."""

    class L(Part):
        def build(self):
            self.top = Datum.frame(at=(-100 * mm, R * mm, PLANE), normal="+z")
            self.bottom = Datum.frame(at=(-100 * mm, -200 * mm - R * mm, PLANE), normal="+z")
            self.port("a", self.top)
            self.port("b", self.bottom)

    class U(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(0 * mm, -200 * mm, 5.75 * mm)
            self.clamps = L()
            self.belt = mech.Belt([(self.pulley, "cw"), (self.idler, "cw")], ends=(self.clamps.a, self.clamps.b))

        def checks(self):
            yield from mech.belt_ok(self.belt)

    result = build(U())
    teeth = next(c for c in result.checks if c.name.endswith(": teeth"))
    assert teeth.status == "pass" and teeth.warns == "belt-mesh" and "5 teeth in mesh over its 90deg" in teeth.message
    assert "x0.8" in teeth.message
    assert any(d.code == "belt-mesh" and d.level == "warning" for d in result.diagnostics)


def test_f623_idlers_on_the_tooth_side_warn():
    """Spec §9.2: F623 idlers on the tooth side warn (the probe's idler)."""

    class Bearings(Axis):
        def build(self):
            self.pulley = Pulley(20)
            self.stack = BallBearing("F623").at_each([(300 * mm, 0 * mm, 6 * mm), (300 * mm, 0 * mm, 10 * mm)])
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.stack, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    rules = _rules(build=Bearings.build)
    assert rules["idlers"].warns == "belt-idler" and "under Gates' 25.4mm" in rules["idlers"].message
    assert any(d.code == "belt-idler" for d in rules["_warnings"])


class BackStack(Axis):
    """The CoreXY probe's gantry wrap, first along the belt: an F695 stack (mech.IdlerStack) above the top run, which the
    belt passes under clockwise on its back, before the pulley and the far idler (both counterclockwise)."""

    stroke = (-20 * mm, 20 * mm)  # clamp_a stays right of the stack

    def build(self):
        self.b1 = BallBearing("F695").at(70 * mm, (R + 7) * mm, 6 * mm)
        self.b2 = BallBearing("F695").at(70 * mm, (R + 7) * mm, 14 * mm, axis="-z")
        self.stack = mech.IdlerStack([self.b1, self.b2])
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carriage = type("Raised", (Carriage,), {"rise": 3 * mm})()
        self.belt = mech.Belt([(self.stack, "cw"), (self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b))


def test_faces_measures_a_smooth_stack_on_the_belts_back_first_along_it():
    """The CoreXY probe: a belt whose first wrap is a smooth idler stack on its back failed to measure faces (an
    UnboundLocalError reached the user). Its 8mm face (two F695) holds the 6mm belt: a pass."""
    rules = _rules(build=BackStack.build, stroke=BackStack.stroke)
    assert "on its back" in rules["idlers"].message
    faces = rules["faces"]
    assert faces.status == "pass" and faces.warns is None, faces.message
    assert faces.message.startswith("every face holds the belt"), faces.message


def test_a_narrow_idler_after_the_pulley_names_its_own_rule():
    """An idler's face is judged against the belt's width (6mm), not the pulley's belt + 1mm read before it."""

    class Narrow(Axis):
        def build(self):
            self.pulley = Pulley(20)
            self.bearing = BallBearing("F695").at(300 * mm, 0 * mm, 8 * mm)
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.bearing, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

    faces = _rules(build=Narrow.build)["faces"]
    assert faces.warns == "belt-face", faces.message
    assert "face is 4mm, under the belt's width, 6mm (an idler: aicad's rule)" in faces.message, faces.message
    assert "the belt overhangs its edge" in faces.message, faces.message  # one F695: no flanges to rub


def test_a_warning_is_allowed_with_a_reason():
    class Allowed(Axis):
        tensioned = False

        def build(self):
            super().build()
            self.allow("belt-tensioner", reason="a fixed test rig")

    result = build(Allowed())
    warned = [d for d in result.diagnostics if d.code == "belt-tensioner"]
    assert warned and warned[0].suppressed_reason == "a fixed test rig"


def test_a_warning_allowed_on_its_belt_leaves_a_second_belt_s():
    """#58.3: a belt rule's warning flags its belt, so `allow("belt-tensioner", on=<the belt>)` covers that belt's
    alone: of two axes with no tensioner, the other's still warns; its message names the scoped form."""
    from aicad.diagnostics import scopable

    class Fixed(Axis):
        tensioned = False

    class Two(Assembly):
        def build(self):
            self.x = Fixed()
            self.y = Fixed().at(0 * mm, 0 * mm, 50 * mm)
            self.allow("belt-tensioner", on=self.x.belt, reason="a fixed test rig")

    assert {"belt-mesh", "belt-idler", "belt-face", "belt-tensioner", "belt-align"} <= set(scopable())
    result = build(Two())
    warned = {d.path: d for d in result.diagnostics if d.code == "belt-tensioner"}
    assert set(warned) == {"two.x", "two.y"}, warned
    assert warned["two.x"].suppressed_reason == "a fixed test rig" and warned["two.y"].suppressed_reason is None
    assert warned["two.x"].subject == ("two.x.belt",), warned["two.x"].subject
    assert "allow('belt-tensioner', on=self.belt, reason=...)" in warned["two.y"].message, warned["two.y"].message
    assert not [u for u in result.diagnostics if u.code == "unused-allow"]


@pytest.mark.parametrize("attrs, rule, words", [
    ({"travel": (0 * mm, 0.8 * mm)}, "tensioner", "its range takes up 1.6mm of belt; it needs"),
    ({"lockable": False}, "tensioner", "a free spring on an axis that reverses"),
    ({"tensioned": False}, "tensioner", "no tensioner: its clamps adjust in whole teeth"),
])
def test_tensioner_warnings(attrs, rule, words):
    rules = _rules(**attrs)
    assert rules[rule].status == "pass" and rules[rule].warns == "belt-tensioner", rules[rule].message
    assert words in rules[rule].message


def test_a_span_off_its_slide_fails():
    """Round 2 (the coordinator): the spans rule judges the loop's length change, not the angle. A clamp 10mm off
    its pulley's tangent line over a 200mm stroke changes the loop 1.17mm (Rehorst's warning, at a smaller scale: his
    case changes it about 10mm over 200mm), the belt's tension 31.1N, more than Gates' minimum running tension: an
    error."""
    rules = _rules(carriage_cls=type("Up", (Carriage,), {"rise": 10 * mm}))
    assert rules["spans"].status == "fail" and "off the slide" in rules["spans"].message, rules["spans"].message
    assert "Rehorst" in rules["spans"].message and "more than Gates' minimum running tension 9.34N" in \
        rules["spans"].message


def test_a_clamp_off_its_tangent_fails():
    rules = _rules(carriage_cls=type("Skewed", (Carriage,), {"skew": 2 * deg}))
    assert rules["clamps"].status == "fail" and "off its span's tangent" in rules["clamps"].message


class Loop(Assembly):
    """Two 20T pulleys `centre` apart, a closed loop; with `tension`, the second on a slide of that range."""

    centre = 99.5 * mm
    tension = None

    def build(self):
        self.a = Pulley(20)
        self.b = Pulley(20).at(self.centre, 0 * mm, 0 * mm)
        slide = mech.Slide(self.b, along="+x", range=self.tension, at=0 * mm) if self.tension else None
        self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True, tensioner=slide)

    def checks(self):
        yield from mech.belt_ok(self.belt)


def test_a_closed_loop_snaps_to_stock():
    """Spec §9.2: a closed loop between two shafts snaps to stock: 239mm reaches Gates' 240 on a ±2mm slide."""
    result = build(type("T", (Loop,), {"tension": (-2 * mm, 2 * mm)})())
    length = next(c for c in result.checks if c.name.endswith(": length"))
    assert length.status == "pass" and "a 240mm stock loop (Gates 2MR)" in length.message, length.message
    fixed = build(Loop())
    length = next(c for c in fixed.checks if c.name.endswith(": length"))
    assert length.status == "fail" and "the nearest are 236mm and 240mm" in length.message, length.message


def test_a_clamp_turned_half_a_degree_passes():
    """The clamp rule's tolerance is over the clamp's engagement (0.2mm over 12mm, about 0.95deg), not over the span:
    a clamp 0.5deg off a 135mm span holds the belt (the span itself is the spans rule's)."""
    rules = _rules(carriage_cls=type("Turned", (Carriage,), {"skew": 0.5 * deg}))
    assert rules["clamps"].status == "pass", rules["clamps"].message


def test_a_span_slightly_off_its_slide_warns():
    """A 1mm rise: 0.424deg off the slide as built and 1.63deg at the stroke's end nearest the pulley (fix round 1: the
    most over the stroke), over Gates' 1/4 (read as degrees, assumed), but the belt's length changes 0.0121mm over the
    stroke, its tension 0.322N: a warning, its record the angle and the tension change."""
    rules = _rules(carriage_cls=type("Up", (Carriage,), {"rise": 1 * mm}))
    spans = rules["spans"]
    assert spans.status == "pass" and spans.warns == "belt-align", spans.message
    assert "span not parallel to the slide (1.63deg): the belt tracks toward lower tension (Gates)" in spans.message
    record = {i.name: i for i in spans.inputs}
    assert record["angle"].value.value == pytest.approx(math.degrees(math.atan(1 / 35)), abs=0.02)
    assert record["dL"].value.value == pytest.approx(0.0121, abs=1e-4)
    assert record["dT"].value.value == pytest.approx(16903.2 * 0.0121 / 634, rel=0.02)
    assert any(d.code == "belt-align" for d in rules["_warnings"])


def test_spans_on_the_slide_pass_with_their_record(ok):
    record = {i.name: i for i in ok["spans"].inputs}
    assert set(record) == {"angle", "dL", "L", "EA", "dT", "T_min"} and record["T_min"].provenance == "datasheet"


def test_belt_ok_takes_the_slide_that_carries_the_clamps():
    class Wrong(Axis):
        def checks(self):
            yield from mech.belt_ok(self.belt, slide=mech.Slide(self.slider, along="+x", range=(-5 * mm, 5 * mm)))

    result = build(Wrong())
    assert not result.ok
    found = [d for d in result.diagnostics if d.code == "bad-check-args"] + [
        c for c in result.checks if c.code == "bad-check-args"]
    assert found and "the clamps' part" in found[0].message


def test_a_belt_round_idlers_alone_has_no_loaded_pulley():
    """Gates exempts idlers from the teeth-in-mesh and wrap rules: a belt round two toothed idlers passes them."""

    class Idlers(Axis):
        def build(self):
            self.pulley = Idler(20).at(0 * mm, 0 * mm, 5.75 * mm)
            self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

        def checks(self):
            yield from mech.belt_ok(self.belt)

    rules = _rules(build=Idlers.build, checks=Idlers.checks)
    for rule in ("teeth", "wrap"):
        assert rules[rule].status == "pass" and "exempt" in rules[rule].message, rules[rule].message
    assert rules["faces"].status == "pass" and rules["faces"].warns is None, rules["faces"].message


def test_the_record_is_text_and_json(ok):
    from aicad.checks import Input
    from aicad.diagnostics import format_result

    tensioner = ok["tensioner"]
    assert str(Input("T", 44.5 * mm, "datasheet", "Gates Table 8")) == "T = 44.5mm (datasheet: Gates Table 8)"
    record = {i.name: str(i) for i in tensioner.inputs}
    assert record["T"] == "T = 44.5N (datasheet: Gates Table 8 (general))" and record["EA"].startswith("EA = 16.9kN")
    assert tensioner.to_dict()["inputs"][0]["value"] == {"value": pytest.approx(44.4822), "unit": "N"}
    data = tensioner.to_dict()
    assert "warns" not in data and [i["name"] for i in data["inputs"]] == ["T", "L", "EA", "slack"]
    assert data["inputs"][1] == {"name": "L", "value": {"value": 634.0, "unit": "mm"}, "provenance": "measured",
                                 "source": "a.belt"}
    assert "warns" not in ok["teeth"].to_dict() and "inputs" not in ok["teeth"].to_dict()
    text = format_result(build(Axis()), passed=True)
    assert "    inputs: T = 44.5N (datasheet: Gates Table 8 (general)); L = 634mm (measured: axis.belt)" in text
    warned = build(type("A", (Axis,), {"tensioned": False})())
    check = next(c for c in warned.checks if c.name.endswith(": tensioner"))
    assert check.to_dict()["warns"] == "belt-tensioner"


def test_the_verdict_cache_keeps_the_warning_and_the_record():
    """A warm build reads its checks from the verdict cache (`aicad.verdicts`): a check's warns and inputs survive."""
    from aicad import verdicts

    stored = [c for attrs in ({}, {"lockable": False}) for c in build(type("A", (Axis,), attrs)()).checks
              if c.name.endswith(": tensioner")]
    assert stored[0].inputs and stored[1].warns
    data = verdicts.dump([], stored, True, [], [])
    assert data is not None  # every value has an exact form: the verdicts are stored
    _, loaded, _, _ = verdicts.load(data)
    assert [(c.warns, c.inputs) for c in loaded] == [(c.warns, c.inputs) for c in stored]
    assert any(c.warns == "belt-tensioner" for c in loaded)


def test_force_text_rounds_to_three_figures():
    from aicad.core.units import N, force_text, record_text

    assert (force_text(44.4822 * N), force_text(16903.2 * N), force_text(9.34126 * N)) == ("44.5N", "16.9kN", "9.34N")
    shown = (record_text(634 * mm), record_text(1164 * mm), record_text(0.012149 * mm))
    assert shown == ("634mm", "1164mm", "0.0121mm")


def test_a_tensioner_end_that_cannot_be_routed_fails_in_its_own_words():
    """The idler's slide reaching back onto the pulley: at that end of its range the belt cannot be routed. An open
    belt's tensioner rule re-solves there; a closed loop's length rule too (an open belt's length does not)."""
    rules = _rules(travel=(-300 * mm, 5 * mm))
    assert rules["tensioner"].status == "fail" and rules["tensioner"].code == "bad-belt"
    assert rules["tensioner"].message.startswith("at the tensioner's end -300mm, the belt can't be routed: "), \
        rules["tensioner"].message
    loop = build(type("T", (Loop,), {"tension": (-99.5 * mm, 2 * mm)})())
    for rule in ("length", "tensioner"):
        check = next(c for c in loop.checks if c.name.endswith(f": {rule}"))
        assert check.status == "fail" and check.message.startswith(
            "at the tensioner's end -99.5mm, the belt can't be routed: "), check.message


@pytest.mark.parametrize("dx, stroke", [(0, (-100, 100)), (-100, (0, 200))])
def test_the_spans_rule_finds_the_length_change_inside_the_stroke(dx, stroke):
    """Fix round 1 I1: both clamps 10mm off the run, the loop shortest mid-stroke (its length convex in the carriage's
    position): built mid-stroke or at a range end, the stroke's whole length change is found, an error."""
    carriage = type("Both", (Carriage,), {"rise": 10 * mm, "rise_b": 10 * mm, "dx": dx * mm})
    rules = _rules(carriage_cls=carriage, stroke=tuple(x * mm for x in stroke))
    spans = rules["spans"]
    assert spans.status == "fail", spans.message
    assert {i.name: i for i in spans.inputs}["dL"].value.value == pytest.approx(0.852, abs=2e-3)


def test_a_record_snaps_float_noise_to_zero(ok):
    record = {i.name: str(i) for i in ok["spans"].inputs}
    assert record["dL"].startswith("dL = 0mm") and record["dT"].startswith("dT = 0N (derived")
    assert "changes 0mm, so its tension changes 0N" in ok["spans"].message


def test_the_stroke_limit_is_one_sourced_value():
    """Fix round 1 I2: belt_ok's spans rule and turns' stroke guard share one limit, the length change that moves the
    tension by Gates' minimum running tension: T_min·L/EA."""
    from aicad.kits.mech import drive_data as dd

    limit = dd.stroke_limit(dd.GT2_6, 634 * mm)
    assert limit.value == pytest.approx(9.34126 * 634 / 16903.2, rel=1e-4) and limit.source.kind == "typical"
    assert dd.CLAMP_LINE == 0.2 * mm and dd.CLAMP_LINE.source.note.startswith("assumed:")


class Stroked(Axis):
    """The Axis's carriage swept over its slide by turns, no belt_ok."""

    tensioned = False

    def checks(self):
        yield mech.turns_ok(self, mech.Slide(self.carriage, along="+x", range=self.stroke, at=0 * mm))


def test_turns_passes_a_drift_under_the_shared_limit():
    """A 1mm rise: the loop changes 0.0121mm over the stroke, its tension 0.32N: turns passes (belt_ok warns)."""
    result = build(type("S", (Stroked,), {"carriage_cls": type("Up", (Carriage,), {"rise": 1 * mm})})())
    [check] = [c for c in result.checks if c.name.startswith("turns")]
    assert check.status == "pass", check.message


def test_turns_fails_a_drift_over_the_shared_limit_naming_the_tension():
    result = build(type("S", (Stroked,), {"carriage_cls": type("Up", (Carriage,), {"rise": 10 * mm})})())
    [check] = [c for c in result.checks if c.name.startswith("turns")]
    assert check.status == "fail" and "Gates' minimum running tension 9.34N" in check.message, check.message
    assert "its tension" in check.message and "runs into or past" not in check.message, check.message


BELTED = """
import math

from aicad import Assembly, Datum, Part, deg, mm
from aicad.kits import mech
from aicad.kits.mech import Idler, Pulley

R = 20 * 2 / math.pi / 2


class Clamps(Part):
    def build(self):
        self.a = Datum.frame(at=(135 * mm, R * mm, 10 * mm), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, 10 * mm), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Belted(Assembly):
    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.clamps = Clamps()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.clamps.clamp_a, self.clamps.clamp_b))

    def checks(self):
        yield from mech.belt_ok(self.belt)


__main_part__ = Belted
"""


def test_a_warm_build_still_warns(tmp_path, monkeypatch):
    """Fix round 1 (review): a rebuild whose verdicts come from the cache lists the checks' warnings as before."""
    import aicad._build as build_module
    from aicad import build_file
    from aicad.cache import BuildCache

    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "belted.py").write_text(BELTED)
    (tmp_path / "project.toml").write_text("")
    linted, real = [], build_module.lint
    monkeypatch.setattr(build_module, "lint", lambda built, profile, kept: linted.append(1) or real(built, profile, kept))
    cache = BuildCache(None)
    first = build_file("parts/belted.py", root=tmp_path, cache=cache)
    second = build_file("parts/belted.py", root=tmp_path, cache=cache)
    assert len(linted) == 1  # the second build read its verdicts from the cache
    warned = [(d.code, d.message) for d in second.diagnostics if d.level == "warning"]
    assert ("belt-tensioner" in [code for code, _ in warned] and
            warned == [(d.code, d.message) for d in first.diagnostics if d.level == "warning"])
    assert str(second) == str(first)


def test_a_placed_turned_axis_judges_its_spans_in_its_own_axes():
    """Fix round 1 (M5): the Axis placed in an outer assembly, turned 90deg: its slide's +x is its own, turned with
    it (`_placed`), so its spans still run with the slide."""

    class Outer(Assembly):
        def build(self):
            self.axis = Axis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    result = build(Outer())
    spans = next(c for c in result.checks if c.name.endswith(": spans"))
    assert spans.status == "pass" and spans.warns is None, spans.message


def test_a_belt_rule_s_allow_hint_names_the_belt_from_its_declaring_part():
    """The hint's `on=` is the belt's path below the part that declared the rule (`self.x.belt` for a child's belt),
    `<the belt>` where that part is not above it (the review's minor: `self.{belt.name}` misnamed a belt that is not
    a direct attribute)."""
    from types import SimpleNamespace

    from aicad.kits.mech.kernel.belt_measured import _on

    belt = SimpleNamespace(path="rig.x.belt", name="belt")
    assert _on(belt, SimpleNamespace(path="rig")) == "self.x.belt"
    assert _on(belt, SimpleNamespace(path="rig.x")) == "self.belt"
    assert _on(belt, SimpleNamespace(path="rig.xx")) == "<the belt>"
    assert _on(belt, None) == "<the belt>"
