"""Fuzz the wood rules (the table): the equilibrium moisture content rises with humidity; a board's movement is
linear in its size and its moisture change, and a year's shrink and swell add to its swing; the stock a thickness is
dressed from is the thinnest that dresses to it; a random mortise and tenon in a leg either builds, its mortise cut to
the tenon and 2mm deeper, or is refused for the one rule the sizes break. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.kits.wood import wood_rules as rules
from aicad.kits import wood
from aicad.profile import Profile

OAK = Profile(process="wood", material="white_oak")
WOODS = [n for n in rules.species_names() if not rules.species(n).stable]


@given(st.floats(0, 94), st.floats(0.1, 5), st.floats(0, 40))
def test_emc_rises_with_humidity(rh, step, temperature):
    hi = min(rh + step, 95)
    assert 0 <= rules.emc(rh, temperature) < rules.emc(hi, temperature) < 40


@given(st.sampled_from(WOODS), st.sampled_from(rules.SAWN), st.sampled_from(("width", "thickness")),
       st.floats(1, 2000), st.floats(0, 95), st.floats(0, 95), st.floats(4, 14))
def test_movement_is_linear_and_a_year_adds_up(name, sawn, across, size, rh1, rh2, made):
    c = rules.coefficient(rules.species(name), sawn, across)
    assert 0 < c < 0.01
    assert math.isclose(rules.movement(2 * size, c, 8, 12), 2 * rules.movement(size, c, 8, 12), rel_tol=1e-12)
    assert math.isclose(rules.movement(size, c, 8, 12), -rules.movement(size, c, 12, 8), rel_tol=1e-12)
    lo, hi = sorted((rh1, rh2))
    s = rules.Season(rules.emc(lo), rules.emc(hi), made)
    shrink, swell = s.strains(c)
    assert shrink >= 0 and swell >= 0
    if s.driest <= made <= s.dampest:
        assert math.isclose(shrink + swell, c * s.swing, rel_tol=1e-9, abs_tol=1e-15)


@given(st.floats(1, 120))
def test_the_quarter_is_the_thinnest_that_dresses_to_it(t):
    q = rules.quarter_for(t)
    if q is None:
        assert t > rules.QUARTERS[-1][2]
        return
    assert q[2] >= t - 1e-6
    i = rules.QUARTERS.index(q)
    assert i == 0 or rules.QUARTERS[i - 1][2] < t - 1e-6


class Post(Part):
    grain = "z"

    def build(self):
        self.stock = Box(68 * mm, 68 * mm, 300 * mm)


@settings(deadline=None, max_examples=12)
@given(st.floats(4, 14), st.floats(20, 90), st.floats(10, 70))
def test_a_mortise_and_tenon_builds_or_names_its_rule(t, w, length):
    class Rail(Part):
        grain = "x"

        def build(self):
            self.board = Box(150 * mm, 22 * mm, 100 * mm).at(75 * mm, 0 * mm, 0 * mm)
            self.tenon = Box(length * mm, t * mm, w * mm).at(-length / 2 * mm, 0 * mm, (100 - w) / 2 * mm)

    class Joined(Assembly):
        def build(self):
            self.leg = Post()
            self.rail = Rail().at(34 * mm, 0 * mm, 100 * mm)
            self.j = wood.mortise_tenon(self.leg, self.rail)

    result = build(Joined(), OAK)
    errors = [d for d in result.diagnostics if d.level == "error"]
    lo, hi = rules.TENON_THICKNESS
    thick_ok = lo * 22 - 1e-6 <= t <= hi * 22 + 1e-6
    deep_ok = length + rules.MORTISE_EXTRA <= 68 - 6 + 1e-6  # the mortise runs 2mm past the tenon
    if thick_ok and deep_ok:
        assert not errors, [str(e) for e in errors]
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps

        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(result.built.children["leg"].local_body.shape, props)
        assert math.isclose(props.Mass(), 68 * 68 * 300 - (length + rules.MORTISE_EXTRA) * t * w, rel_tol=1e-6)
    else:
        assert len(errors) == 1 and errors[0].code == "bad-joinery", [str(e) for e in errors]
        msg = errors[0].message
        if length > 68 + 1e-6:  # a tenon longer than the leg is deep: the rail does not end in it, read first
            assert "runs on past" in msg, msg
        else:
            assert ("a quarter to a half" in msg) if not thick_ok else ("through" in msg or "6mm" in msg), msg
