"""R2 fix B2's properties: tip_ok's loop is never loaded under the stated force nor under the cut's mean, the cutter's
factors are never under 1 and read the peak over that load; the cutter's band at its peak is its own spring divided
by the factors across and along the tool, its rotations untouched; a guide group lifts off for a load exactly when it
does for the opposite load, and never with its blocks pushed both ways. Fix-B2-rereview: across the tool the cutter
reads the peak's resultant with the radial share (m1), over the loop's own in-plane force for a Cut load (I1)."""
import math
from types import SimpleNamespace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import N, mm
from aicad.kits.structure.kernel import stiffness_measured as tip
from aicad.kits.structure.kernel import stiffness_loops
from aicad.kits.cnc.kernel import tip_tool  # E6: the cutter at its peak is the tool end's
from aicad.kits.cnc import END_MILLS, EndMill
from aicad.kits.cnc.cutting import AXIAL, RADIAL, cutting_force
from aicad.kits.cnc import tool_springs as sp


_TOOL = []


def _tool():
    """One cutter whose tip port the declarations name (built once: the declaration reads only the port)."""
    if not _TOOL:
        _TOOL.append(EndMill("C3D_201"))
    return _TOOL[0]


@given(st.sampled_from(sorted(END_MILLS)), st.floats(0.005, 0.2), st.floats(0.05, 1.0), st.floats(0.0, 0.1),
       st.sampled_from(["hardwood", "mdf", "aluminium_6061"]), st.floats(1.0, 200.0))
def test_the_loop_carries_the_larger_of_the_load_and_the_mean_and_the_cutter_the_peak(name, fz, depth, runout,
                                                                                      material, load):
    from aicad.kits import cnc

    spec = END_MILLS[name]
    tool = _tool()
    cut = cutting_force(material, spec, fz=fz * mm, ap=depth * spec.flute_l.value * mm, ae=spec.d, runout=runout * mm)
    decl = cnc.tip_ok(tool.tip, tool, load=load * N, cut=cut, within=0.1 * mm)
    held = max(load, cut.ft.value)
    assert [f for _, _, f in decl.loads] == pytest.approx([held] * 3, rel=1e-12)
    along, across = decl.peak
    rad = math.hypot(1.0, RADIAL.value)
    assert across == pytest.approx(max(1.0, rad * cut.peak.value / held), rel=1e-12)
    assert along == pytest.approx(max(1.0, AXIAL.value * cut.peak.value / held), rel=1e-12)
    assert along <= across and "the loop at the " in decl.peak_text
    means = cnc.tip_ok(tool.tip, tool, load=cut, within=0.1 * mm)
    r = means.loads[0][2]  # the loop's in-plane mean: the feed and across means' resultant
    assert r == pytest.approx(math.hypot(cut.feed.value, cut.across.value), rel=1e-12)
    assert means.peak == pytest.approx((max(1.0, cut.peak.value / cut.ft.value), max(1.0, rad * cut.peak.value / r)),
                                       rel=1e-12)
    if across > 1 and means.peak[1] > 1:  # the cutter's own force across the tool either way: its peak resultant
        assert means.peak[1] * r == pytest.approx(across * held, rel=1e-12)


@given(st.sampled_from(sorted(END_MILLS)), st.floats(0.05, 0.95), st.floats(1.0, 10.0), st.floats(1.001, 10.0))
def test_the_cutter_at_its_peak_is_its_own_spring_divided_by_the_factors(name, share, along, across):
    spec = END_MILLS[name]
    own = sp.cutter(spec, share * spec.oal.value)
    peaked, words = tip_tool._peaked(own, (along, across))
    for end in ("stiff", "centre", "soft"):
        k, p = own.at(end), peaked.at(end)
        assert p[0] == pytest.approx(k[0] / along) and p[1] == pytest.approx(k[1] / across)
        assert p[2] == pytest.approx(k[2] / across) and p[3:] == k[3:]
    assert peaked.kind == own.kind and f"x{across:.3g} across the tool" in words
    assert tip_tool._peaked(own, ()) == (own, "") and tip_tool._peaked(own, (1.0, 1.0)) == (own, "")


@given(st.lists(st.lists(st.floats(-1e3, 1e3), min_size=1, max_size=4), min_size=1, max_size=3),
       st.sampled_from(["centre", "soft", "pinned"]))
def test_a_group_lifts_off_under_a_load_as_under_its_opposite_and_never_pushed_both_ways(groups, end):
    springs, forces = [], []
    for g, radial in enumerate(groups):
        springs += [stiffness_loops.PoseSpring(0, 1, (), None, f"g{g}", extra={"carriage": f"c{g}{i}"}) for i in range(len(radial))]
        forces += radial
    def sol(fs):
        return SimpleNamespace(modes=[None], spring_forces=[[np.array([0.0, f, 0, 0, 0, 0]) for f in fs]])
    ends = [end] * len(springs)
    lifted = tip._lifted(springs, sol(forces), 0, ends)
    assert lifted == tip._lifted(springs, sol([-f for f in forces]), 0, ends)
    start = 0
    for radial in groups:
        idx = list(range(start, start + len(radial)))
        top = max(abs(f) for f in radial)
        both = any(f > 1e-6 * top for f in radial) and any(f < -1e-6 * top for f in radial)
        assert (set(idx) <= set(lifted)) == (top > 0 and not both)
        start += len(radial)
    assert tip._lifted(springs, sol(forces), 0, ["stiff"] * len(springs)) == []
