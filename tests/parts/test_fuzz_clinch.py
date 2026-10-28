"""Fuzzing the sheet and moulded hardware rules (hardware spec §5) with the `ci` and `fuzz` profiles
(`--hypothesis-profile=fuzz`).

- A clinch fastener's sheet findings: "sheet" exactly when the sheet is thinner than its least, "edge" and "bend"
  exactly when the centreline is nearer than its edge distance; a thicker sheet or a farther hole never adds one.
- The `sheet-clinch` lint on a built plate agrees with them, the hole anywhere across it (a few builds).
- A thread-forming screw's boss in any plastic of the table: the pilot under the screw's d, the boss over it, its wall
  the two's half difference, the engagement 1.7 to 2.2·d; `hole.pilot` sizes the same; rule C picks the shortest of
  the screw's own lengths that engages it; the sink rule is monotone in the wall."""
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Extrude, Holes, Part, Sketch, build, hole, mm, xyz
from aicad.hole.checks import fitting_length, min_engagement
from aicad.parts import CLINCH, PLASTIC_SCREWS, PT_BOSS, boss, clinch, sheet_findings, sinks
from aicad.profile import Profile

NAMES = sorted(CLINCH)
SCREWS = sorted(PLASTIC_SCREWS)
PLASTICS = sorted(PT_BOSS)


@given(st.sampled_from(NAMES), st.floats(0.3, 4), st.floats(0, 30), st.floats(0, 30),
       st.sampled_from(["steel", "aluminium_6061", "stainless_316", None]))
def test_the_sheet_findings_are_the_rules(name, t, edge, bend, material):
    spec = clinch(name)
    rules = {f.rule for f in sheet_findings(spec, t, edge, bend, material)}
    assert ("sheet" in rules) == (t < spec.min_sheet.value - 1e-9)
    assert ("edge" in rules) == (edge < spec.edge.value - 1e-9)
    assert ("bend" in rules) == (bend < spec.edge.value - 1e-9)
    assert ("hard" in rules) == (material == "stainless_316")


@given(st.sampled_from(NAMES), st.floats(0.3, 4), st.floats(0, 30), st.floats(0, 30), st.floats(0, 3),
       st.floats(0, 10))
def test_more_sheet_or_more_room_never_adds_a_finding(name, t, edge, bend, more_t, more_room):
    spec = clinch(name)
    before = {f.rule for f in sheet_findings(spec, t, edge, bend)}
    after = {f.rule for f in sheet_findings(spec, t + more_t, edge + more_room, bend + more_room)}
    assert after <= before


@st.composite
def plate_case(draw):
    name = draw(st.sampled_from(["CLS-M3-1", "CLS-M4-1", "TSO-M3-8", "SO-M3-8"]))
    t = draw(st.sampled_from([0.8, 1.0, 1.5]))
    x = draw(st.floats(-27, 0))  # the hole's centre across a 60mm plate, from its middle toward an edge
    return name, t, x


@settings(max_examples=8)
@given(plate_case())
def test_the_lint_agrees_with_the_rules_on_a_built_plate(case):
    name, t, x = case
    spec = clinch(name)
    assume(30 + x - spec.hole.value / 2 > 2 * t + 0.3)  # clear of sheet-hole-edge's 2t, so the hole is cut whole

    class Plate(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(60 * mm, 40 * mm), t * mm)
            self.h = Holes(hole.clinch(name), t * mm, at=[xyz(x=x * mm, y=0 * mm)]).through(self.base.end)

    result = build(Plate(), Profile(process="sheet", material="steel"))
    found = [d for d in result.diagnostics if d.code == "sheet-clinch"]
    want = {f.rule for f in sheet_findings(spec, t, 30 + x, None, "steel")}
    assert len(found) == len(want)
    if "edge" in want:
        [edge] = [d for d in found if "edge" in d.message]
        assert edge.measured == pytest.approx(30 + x, abs=1e-3)


@given(st.sampled_from(SCREWS), st.sampled_from(PLASTICS))
def test_a_boss_in_any_plastic(name, plastic):
    screw = PLASTIC_SCREWS[name]
    b = boss(screw, plastic)
    d = screw.d.value
    assert 0.7 * d - 1e-9 <= b.pilot < d and 1.8 * d - 1e-9 <= b.outside <= 2.5 * d + 1e-9
    assert b.wall == pytest.approx((b.outside - b.pilot) / 2) and b.wall > 0.4 * d
    assert 1.7 * d - 1e-9 <= b.engagement <= 2.2 * d + 1e-9
    spec = hole.pilot(screw, "forming", material=plastic)
    assert spec.segments[0].d.value == pytest.approx(b.pilot)
    assert spec.checks[0].minimum.value == pytest.approx(b.wall)
    assert min_engagement(spec)[0].value == pytest.approx(b.engagement)


@given(st.sampled_from(SCREWS), st.sampled_from(PLASTICS), st.floats(0, 20))
def test_rule_c_picks_the_shortest_own_length_that_engages(name, plastic, grip):
    screw = PLASTIC_SCREWS[name]
    least = boss(screw, plastic).engagement
    n = fitting_length(screw, grip, least, None)
    fits = [v for v in screw.lengths if v - grip >= least - 1e-9]
    assert n == (fits[0] if fits else None)
    if n is not None:
        assert n in screw.lengths and n - grip >= least - 1e-9


@given(st.floats(0.1, 6), st.floats(0.5, 5), st.floats(0, 3))
def test_the_sink_rule_is_monotone(wall, nominal, more):
    assert not sinks(wall, nominal) or sinks(wall + more, nominal)
    assert not sinks(wall, nominal + more) or sinks(wall, nominal)
