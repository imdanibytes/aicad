"""Fuzz profile cutting (`process = "cut"`): a random plate with random through holes is a profile (no `cut-profile`),
its cut length the outline's perimeter plus each hole's circumference, its pierces one plus a hole each, its blank
the plate's size; a pocket of any depth short of the plate is always off the profile; a hole warns `cut-small-hole`
exactly when it is under the method's least. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Extrude, Holes, Part, Sketch, build, mm
from aicad.kits.cut import cut_rules as rules
from aicad.kits.cut.kernel.cut_lints import describe
from aicad.profile import Profile


def _plate(w, h, t, holes, pocket=None):
    class P(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(w * mm, h * mm), t * mm)
            for i, (d, x) in enumerate(holes):
                setattr(self, f"h{i}", Holes(d * mm, at=[(x * mm, 0 * mm)]).through(self.base.end))
            if pocket is not None:
                self.pocket = Extrude(Sketch.rect(w / 4 * mm, h / 4 * mm).on(self.base.end), pocket * mm, cut=True)

    return P()


@settings(deadline=None, max_examples=12)
@given(st.floats(40, 200), st.floats(30, 120), st.floats(1, 12), st.lists(st.floats(2, 10), max_size=3),
       st.sampled_from(rules.METHODS))
def test_a_drilled_plate_is_a_profile_read_to_the_formula(w, h, t, diameters, method):
    # holes spread along the plate's middle, clear of each other and of its ends
    pitch = w / (len(diameters) + 1)
    holes = [(min(d, pitch * 0.8, h * 0.8), -w / 2 + pitch * (i + 1)) for i, d in enumerate(diameters)]
    profile = Profile(process="cut", material="steel", sections={"cut": {"method": method}})
    r = build(_plate(w, h, t, holes), profile)
    assert not [d for d in r.diagnostics if d.code == "cut-profile"], [d.message for d in r.diagnostics]
    d = describe(r.built, profile)
    assert math.isclose(d["t"], t, abs_tol=1e-6)
    assert d["pierces"] == 1 + len(holes)
    assert math.isclose(d["length"], 2 * (w + h) + sum(math.pi * dia for dia, _ in holes), rel_tol=2e-3)
    assert all(math.isclose(a, b, abs_tol=1e-3) for a, b in zip(sorted(d["size"]), sorted((w, h))))
    least = rules.least_hole(method, t, rules.kerf(profile))
    small = [x for x in r.diagnostics if x.code == "cut-small-hole"]
    assert len(small) == sum(1 for dia, _ in holes if dia < least - 1e-6)
    over = rules.thickest(method, "steel", profile)
    assert bool([x for x in r.diagnostics if x.code == "cut-thickness"]) == (t > over + 1e-6)


@settings(deadline=None, max_examples=10)
@given(st.floats(2, 12), st.floats(0.05, 0.9))
def test_a_pocket_short_of_the_far_side_is_off_the_profile(t, share):
    profile = Profile(process="cut", material="steel")
    r = build(_plate(80, 60, t, [], pocket=share * t), profile)
    assert [d for d in r.diagnostics if d.code == "cut-profile" and "pocket" in d.message]
