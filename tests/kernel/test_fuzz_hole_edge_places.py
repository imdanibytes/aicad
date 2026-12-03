"""Fuzz `hole-edge` by hole (W3 §2): on a plate with a row of pads, a hole through each 4mm off its centre toward the
plate's back edge, the pads set back or forward at random: exactly the holes whose pad stands forward (their side
1mm past the edge) are flagged, one finding each naming its own instance, whatever the order of the pads; and an
allow on those instances covers every finding. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Box, Holes, Part, Pose, build, mm
from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")
XS = (-24, -8, 8, 24)


def _plate(forward: tuple, allowed: bool):
    class Row(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.base = Box(64 * mm, 24 * mm, 6 * mm)
            self.pads = Box(10 * mm, 10 * mm, 2 * mm).at_each([Pose(x * mm, (7 if out else 0) * mm, 5 * mm)
                                                                for x, out in zip(XS, forward)])
            self.holes = Holes(4 * mm, at=[(0 * mm, 4 * mm)]).through(self.pads.top)
            if allowed and any(forward):
                self.allow("hole-edge", on=[self.holes[i] for i, out in enumerate(forward) if out],
                           reason="half holes, meant")

    return Row()


@settings(deadline=None)
@given(st.lists(st.booleans(), min_size=len(XS), max_size=len(XS)), st.booleans())
def test_exactly_the_holes_that_break_out_are_flagged_one_each(forward, allowed):
    found = [d for d in build(_plate(tuple(forward), allowed), CNC).diagnostics
             if d.code == "hole-edge" and d.level == "warning"]
    flagged = sorted(s for d in found for s in d.subject if s.startswith("holes"))
    assert flagged == [f"holes[{i}]" for i, out in enumerate(forward) if out], [d.message for d in found]
    assert all(sum(s.startswith("holes") for s in d.subject) == 1 for d in found)
    assert all(bool(d.suppressed_reason) == allowed for d in found)


@settings(deadline=None)
@given(st.sampled_from((4.0, 5.0, 6.0, 7.0, 8.5, 9.0, 10.0, 12.0)), st.sampled_from((6.0, 8.0, 12.0, 16.0)))
def test_a_hole_breaks_out_into_a_pocket_open_at_its_mouth_exactly_when_its_side_crosses_the_wall(x, depth):
    """A Ø6 hole 20mm deep from a block's top at `x`, beside a 10 x 10 pocket `depth` deep at the centre (its wall at
    x=5): the hole breaks out into the pocket exactly when its side (x-3) lies inside the wall, whatever the pocket's
    depth (the lines beside it that run down the pocket first meet material at its floor; the drill entered on the
    top: #55.3's entry is the top's), and the finding names the pocket. The pocket runs past the hole's first slice,
    5mm down (`DEPTHS`): a break-out above it is not read."""
    from aicad import Extrude, Sketch

    class Notched(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(60 * mm, 40 * mm, 30 * mm)
            self.pocket = Extrude(Sketch.rect(10 * mm, 10 * mm).on(self.body.top), depth * mm, cut=True)
            self.hole = Holes(6 * mm, depth=20 * mm, at=[(x * mm, 0 * mm)]).through(self.body.top)

    found = [d for d in build(Notched(), CNC).diagnostics if d.code == "hole-edge" and d.level == "warning"]
    assert [d.subject for d in found] == ([("hole", "pocket")] if x - 3 < 5 else []), [d.message for d in found]
