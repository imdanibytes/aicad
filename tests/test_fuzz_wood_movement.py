"""Fuzz solid wood's movement, round two: a year's movement is linear in the season (in a size, in each way's
moisture change) and the boards of a glued-up top add up to it; a board's cup grows as its width squared over its
thickness, linearly in the swing, and a quartersawn or riftsawn board takes none; a random panel in a random groove
(any wood, any sawing, the rail oak or steel, any gap) passes `wood.movement_ok` exactly when the gap either side takes
the panel's faces' movement less the rail's walls', in both seasons. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Extrude, Part, Sketch, build, mm
from aicad.kits.wood import wood_rules as rules
from aicad.kits import wood
from aicad.profile import Profile

WOODS = [n for n in rules.species_names() if not rules.species(n).stable]


@given(st.sampled_from(WOODS), st.sampled_from(rules.SAWN), st.sampled_from(("width", "thickness")),
       st.floats(1, 1000), st.floats(0, 6), st.floats(0, 6), st.floats(1, 4), st.integers(1, 8))
def test_movement_is_linear_in_the_season(name, sawn, across, size, dry, damp, k, boards):
    c = rules.coefficient(rules.species(name), sawn, across)
    s = rules.Season(8 - dry, 8 + damp, 8)
    scaled = rules.Season(8 - k * dry, 8 + k * damp, 8)
    shrink, swell = s.strains(c)
    assert math.isclose(shrink, c * dry, rel_tol=1e-9, abs_tol=1e-15)
    assert math.isclose(swell, c * damp, rel_tol=1e-9, abs_tol=1e-15)
    for a, b in zip(scaled.strains(c), (shrink, swell)):
        assert math.isclose(a, k * b, rel_tol=1e-9, abs_tol=1e-15)
    # a top's boards, each moving by its own width, add up to the whole top's movement
    each = sum(size / boards * (shrink + swell) for _ in range(boards))
    assert math.isclose(each, size * c * s.swing, rel_tol=1e-9, abs_tol=1e-12)


@given(st.sampled_from(WOODS), st.sampled_from(rules.SAWN), st.floats(10, 600), st.floats(5, 100), st.floats(0.1, 10),
       st.floats(1.1, 4))
def test_cup_grows_as_width_squared_over_thickness(name, sawn, w, t, swing, k):
    cup = rules.cup(name, sawn, w, t, swing)
    if sawn != "flat":
        assert cup == 0
        return
    assert cup > 0
    assert math.isclose(rules.cup(name, sawn, k * w, t, swing), k * k * cup, rel_tol=1e-9)
    assert math.isclose(rules.cup(name, sawn, w, k * t, swing), cup / k, rel_tol=1e-9)
    assert math.isclose(rules.cup(name, sawn, w, t, k * swing), k * cup, rel_tol=1e-9)


class Panel(Part):
    grain = "x"

    def build(self):
        self.board = Box(200 * mm, 300 * mm, 20 * mm)


class Groove(Part):
    grain = "x"

    def build(self):
        self.block = Box(200 * mm, 30 * mm, 40 * mm)
        self.face = Datum.frame(at=(0 * mm, -15 * mm, 20 * mm), normal="-y")
        self.groove = Extrude(Sketch.rect(200 * mm, (20 + self.gap) * mm).on(self.face), 20 * mm, cut=True)


@settings(deadline=None, max_examples=10)
@given(st.sampled_from(WOODS), st.sampled_from(rules.SAWN), st.sampled_from(rules.SAWN), st.booleans(),
       st.floats(0, 0.6))
def test_a_panel_in_its_groove_passes_when_the_gap_takes_it(name, panel_sawn, rail_sawn, oak, gap):
    profile = Profile(process="wood", material=name)
    s = rules.season(profile)
    sp = rules.species(name)

    class P(Panel):
        sawn = panel_sawn

    class G(Groove):
        sawn = rail_sawn

    G.gap = gap
    if not oak:
        G.process, G.material = "none", "steel"

    class Framed(Assembly):
        def build(self):
            self.panel = P().at(0 * mm, 0 * mm, -10 * mm)
            self.rail = G().at(0 * mm, 155 * mm, -20 * mm)  # 10mm of the panel in its 20mm deep groove

        def checks(self):
            yield wood.movement_ok(self.panel, held_by=[self.rail])

    # the panel's faces move about its middle; an oak rail's walls about its own (its z: its width's coefficient)
    p_shrink, p_swell = s.strains(rules.coefficient(sp, panel_sawn, "thickness"))
    r_shrink, r_swell = s.strains(rules.coefficient(sp, rail_sawn, "width")) if oak else (0.0, 0.0)
    wall = 10 + gap / 2
    closes = max(10 * p_swell - wall * r_swell, wall * r_shrink - 10 * p_shrink)
    assume(abs(closes - gap / 2) > 0.01)  # clear of the threshold (the slices' exactness, OCCT's tolerance)
    [c] = build(Framed(), profile).checks
    assert c.passed == (closes < gap / 2), (closes, gap, c.message)
