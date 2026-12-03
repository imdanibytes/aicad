"""Fuzz of through cuts stopping at their wall (2026-10-27, `kernel.walls`): on a C of two random plates joined at
one end by a spine, a through hole or cut from the top plate's face anywhere clear of the spine ends in the top plate
(its walls span the plate's thickness), `until="all"` cuts both plates, and a blind depth warns `cut-second-wall`
exactly when it runs past the gap into the bottom plate. Expected values come from the plates' own sizes. `ci` and
`fuzz` profiles (`tests/conftest.py`): `--hypothesis-profile=fuzz` for the long run."""
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Extrude, Holes, Part, Sketch, build, mm
from aicad.core.graph import FeatureInstance
from aicad.kernel.faces import extent_along
from aicad.profile import Profile

SLOW = max(4, settings.default.max_examples // 4)  # each example builds a part
Z = (0, 0, 0), (0, 0, 1)


def channel(t1, gap, t2, x, y, r, kind, **kwargs):
    """The C: a bottom plate `t2` thick, a gap, a top plate `t1` thick, a spine at x -30 to -20; a `kind` ("hole" or
    "cut") of radius `r` at (x, y) on the top plate's face."""

    class C(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(60 * mm, 40 * mm), t2 * mm)
            self.spine = Extrude(Sketch.rect(10 * mm, 40 * mm).at(-25 * mm, 0 * mm, t2 * mm), gap * mm)
            self.top = Extrude(Sketch.rect(60 * mm, 40 * mm).at(0 * mm, 0 * mm, (t2 + gap) * mm), t1 * mm)
            if kind == "hole":
                self.cut = Holes(2 * r * mm, at=[(x * mm, y * mm)], **kwargs).through(self.top.end)
            else:
                self.cut = Extrude(Sketch.rect(2 * r * mm, r * mm).on(self.top.end, (x * mm, y * mm)), cut=True,
                                   **kwargs)

    return C()


def _span(built, part):
    ref = part.cut.wall if isinstance(part.cut, Holes) else part.cut.side
    spans = [extent_along(k.face, *Z) for k in built.faces(ref)]
    return min(lo for lo, _ in spans), max(hi for _, hi in spans)


plates = st.tuples(st.floats(1.0, 6.0), st.floats(1.0, 15.0), st.floats(1.0, 6.0))
spots = st.tuples(st.floats(-12.0, 25.0), st.floats(-14.0, 14.0), st.floats(0.5, 4.0))


@settings(max_examples=SLOW)
@given(plates, spots, st.sampled_from(["hole", "cut"]))
def test_a_through_cut_ends_in_its_plate_and_until_all_cuts_both(sizes, spot, kind):
    t1, gap, t2 = sizes
    top = t2 + gap + t1
    part = channel(t1, gap, t2, *spot, kind)
    result = build(part, Profile(process="none"))
    assert result.ok, str(result)
    assert _span(result.built, part) == pytest.approx((t2 + gap, top), abs=1e-6)
    notes = [d for d in result.diagnostics if d.code in ("hole-stops-at-wall", "cut-stops-at-wall")]
    assert len(notes) == 1 and f"{round(gap, 2):g}mm further" in notes[0].message, notes
    part = channel(t1, gap, t2, *spot, kind, until="all")
    assert _span(build(part, Profile(process="none")).built, part) == pytest.approx((0, top), abs=1e-6)


@settings(max_examples=SLOW)
@given(plates, spots, st.sampled_from(["hole", "cut"]), st.floats(0.05, 0.95))
def test_a_blind_depth_warns_only_past_the_gap(sizes, spot, kind, share):
    t1, gap, t2 = sizes
    for depth, warned in ((t1 + share * gap, False), (t1 + gap + share * t2, True)):
        if warned and share * t2 < 2e-3:
            continue  # within the warning's tolerance of the bottom plate's face
        result = build(channel(t1, gap, t2, *spot, kind, depth=depth * mm), Profile(process="none"))
        found = [d for d in result.diagnostics if d.code == "cut-second-wall"]
        assert bool(found) == warned, (depth, [d.message for d in result.diagnostics])


def pads(heights, depth, until=None):
    """A base plate (z 0 to 4), a gap, a top plate (z 14 to 18) on a spine, three pads on it at x -10, 0 and 10 (z 18
    to 20), and under pad i a boss on the base `heights[i]` tall (none at 0); a pattern of Ø3mm holes `depth` deep down
    from the pads' ends (findings and allows round two)."""

    class Pads(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(60 * mm, 20 * mm), 4 * mm)
            self.spine = Extrude(Sketch.rect(10 * mm, 20 * mm).at(-25 * mm, 0 * mm, 4 * mm), 10 * mm)
            self.top = Extrude(Sketch.rect(60 * mm, 20 * mm).at(0 * mm, 0 * mm, 14 * mm), 4 * mm)
            for i, h in enumerate(heights):
                if h:
                    setattr(self, f"boss_{i}", Extrude(Sketch.circle(3 * mm).at((10 * i - 10) * mm, 0 * mm, 4 * mm),
                                                       h * mm))
            self.pads = Extrude(Sketch.circle(4 * mm).on(self.top.end).at_each([(x * mm, 0 * mm) for x in (-10, 0, 10)]),
                                2 * mm)
            self.drill = Holes(3 * mm, depth * mm, **({} if until is None else {"until": until})).through(self.pads.end)

    return Pads()


@settings(max_examples=SLOW)
@given(st.lists(st.sampled_from([0.0, 2.0, 5.0, 8.5]), min_size=3, max_size=3), st.floats(6.5, 15.5))
def test_a_blind_pattern_flags_exactly_the_instances_that_reach_a_second_wall(heights, depth):
    """Each hole's bottom is at z 20 - depth, in the gap (the base never reached); it reaches a boss when that lies
    below the boss's top, z 4 + h. Exactly those instances are flagged, one finding each, its flags the instance;
    until="all" with the same depth flags none."""
    bottom = 20 - depth
    assume(all(not h or abs(bottom - (4 + h)) > 0.01 for h in heights))
    part = pads(heights, depth)
    found = [d for d in build(part, Profile(process="none")).diagnostics if d.code == "cut-second-wall"]
    expected = {FeatureInstance(part.drill, i) for i, h in enumerate(heights) if h and bottom < 4 + h}
    assert all(len(d.flags) == 1 for d in found), [d.flags for d in found]
    assert {f for d in found for f in d.flags} == expected and len(found) == len(expected), [d.message for d in found]
    assert all(d.subject == (f"drill[{next(iter(d.flags)).index}]",) for d in found)
    meant = [d for d in build(pads(heights, depth, until="all"), Profile(process="none")).diagnostics
             if d.code == "cut-second-wall"]
    assert meant == []
