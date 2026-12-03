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
