"""Fuzz `weld.tab`: a radial lug of any width and thickness on a tube of any size, its foot anywhere in the wall,
touches it in one piece, stays a profile (no `cut-profile`), welds 2 x its width (one run down each side) and meets
the tube at 90deg + atan(t/2 / r) on both sides, r the fit's radius; turned with its plate normal along the tube (a
gusset square across the tube) it meets it at 90deg. `ci` profile in the suite; `--hypothesis-profile=fuzz` for
more."""
import math
import re

from hypothesis import example, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.kits import weld
from aicad.profile import Profile

STEEL = Profile(process="none", material="steel")


def _frame(r, wall, w, t, sink, across):
    class Lug(Part):
        process = "cut"

        def build(self):
            start = r - sink * wall  # the foot inside the tube's wall
            length = r + 20
            self.bar = Box(w * mm, length * mm, t * mm).at(0 * mm, (start + length / 2) * mm, -t / 2 * mm)

    class Frame(Assembly):
        def build(self):
            self.leg = weld.tube((-100 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 0 * mm), od=2 * r * mm,
                                 wall=wall * mm)
            lug = Lug()
            if across:
                lug.at(0 * mm, 0 * mm, 0 * mm, axis=(1, 0, 0))  # its own z (the plate normal) along the tube
            self.lug = lug
            self.j = weld.tab(self.lug, onto=self.leg)

        def checks(self):
            yield from weld.checks(self)

    return Frame()


@settings(deadline=None, max_examples=8)
@given(st.floats(8, 25), st.floats(1.2, 3), st.floats(0.3, 0.7), st.floats(0.2, 0.7), st.floats(0.2, 0.8),
       st.booleans())
def test_a_lug_welds_both_sides_at_the_formula(r, wall, w_of_r, t_of_r, sink, across):
    w, t = 2 * r * w_of_r, r * t_of_r  # the tab narrower than the tube, thinner than its radius
    res = build(_frame(r, wall, w, t, sink, across), STEEL)
    assert res.built is not None, [(d.code, d.message) for d in res.diagnostics]
    assert not [d for d in res.diagnostics if d.code in ("cut-profile", "parts-overlap", "invalid-solid")], \
        [(d.code, d.message) for d in res.diagnostics]
    c = next(c for c in res.checks if c.name.startswith("weld j:"))
    assert c.passed, c.message
    m = re.search(r"weld ([\d.]+)mm down both sides, dihedral ([\d.]+) to ([\d.]+)deg", c.message)
    assert m, c.message
    if across:
        assert math.isclose(float(m[2]), 90, abs_tol=0.2) and math.isclose(float(m[3]), 90, abs_tol=0.2), c.message
    else:
        assert math.isclose(float(m[1]), 2 * w, rel_tol=0.01, abs_tol=0.1), c.message
        edge = 90 + math.degrees(math.atan2(t / 2, r + weld.FIT))
        assert math.isclose(float(m[2]), edge, abs_tol=0.2) and math.isclose(float(m[3]), edge, abs_tol=0.2), \
            c.message


def _tee(r, wall, t, x, first):
    class Gusset(Part):  # a lug along +y beside the branch, its near side `x` mm out from the branch's outside
        process = "cut"

        def build(self):
            start, length = r - wall / 2, 2 * r + 10
            self.bar = Box(15 * mm, length * mm, t * mm).at((r + x + 7.5) * mm, (start + length / 2) * mm,
                                                            -t / 2 * mm)

    class Tee(Assembly):
        def build(self):
            self.leg = weld.tube((-100 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 0 * mm), od=2 * r * mm,
                                 wall=wall * mm)
            self.up = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 120 * mm, 0 * mm), od=2 * r * mm,
                                wall=wall * mm, up=(0, 0, 1))
            self.g = Gusset()
            if first == "tab":
                self.j = weld.tab(self.g, onto=self.leg)
            self.c = weld.cope(self.up, onto=self.leg, leg=wall * mm)
            if first == "cope":
                self.j = weld.tab(self.g, onto=self.leg)

        def checks(self):
            yield from weld.checks(self)

    return Tee()


@settings(deadline=None, max_examples=6)
@given(st.floats(8, 20), st.floats(1.2, 2.5), st.floats(3, 6), st.floats(0, 6), st.sampled_from(("cope", "tab")))
@example(8, 1.2578125, 3, 0.88671875, "cope")  # the plate grazes the bead by 0.0027mm: 0.0007mm3, under the plate's
@example(8, 1.2578125, 3, 0.88671875, "tab")  # noise but not the bead's, so `_reaches` must read the smaller's
def test_a_tab_beside_a_coped_joint_shares_no_metal_with_its_bead(r, wall, t, x, first):
    """Review: whichever call comes first, a plate beside a bead trims it (or, clear of it, is passed over): the
    bead and the plate never share metal and `parts-overlap` stays quiet."""
    from aicad.kernel.faces import solids_of, volume
    from aicad.kernel.nondestructive import nd_common

    res = build(_tee(r, wall, t, x, first), STEEL)
    assert res.built is not None, [(d.code, d.message) for d in res.diagnostics]
    assert not [d for d in res.diagnostics if d.code == "parts-overlap" or d.level == "error"], \
        [(d.code, d.message) for d in res.diagnostics if d.level != "info"]
    bead, plate = (res.built.children[n].body.shape for n in ("c_bead_leg", "g"))
    assert sum(volume(s) for s in solids_of(nd_common(bead, plate).Shape())) < 1e-6
