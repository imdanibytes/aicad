"""Fuzzing cables_ok's seated and clear rules (W1 fix batch 3) on `test_w1_seated_clear`'s rig, against the geometry
worked by hand:

- a clip anywhere round the base plate is seated exactly when its port is within d/2 and aicad's 1mm of the plate:
  moved off it, it never passes;
- a still block standing on the base, anywhere along the cable's run on it, fails clear exactly when it reaches into
  the cable (its section at the radius less aicad's 0.01mm meets the block's)."""
import math

from hypothesis import assume, example, given
from hypothesis import strategies as st

from aicad import Box, Length, Part, mm
from aicad.parts import cable_rules as cr
from tests.mech.test_w1_seated_clear import R, Rig, _rig, _rules

MARGIN = 1e-3  # mm: a drawn place this close to the boundary is left out (the measure's own noise)


# W1 fix batch 5's fuzz run: a port 4mm inside the plate read 4mm off it (to its nearest face), not 0, and failed
@example(y=0.0, z=-4.0)
@given(y=st.floats(-160, 160), z=st.floats(-50, 70))
def test_a_clip_is_seated_exactly_when_it_is_on_its_plate(y, z):
    """The plate is y -100 to 100, z -10 to 0 at the clip's x 0: its distance from the port, worked by hand."""
    dy, dz = max(abs(y) - 100, 0.0), max(z, -10 - z, 0.0)
    gap = math.hypot(dy, dz)
    reach = R + cr.SEAT_CLIP.value
    assume(abs(gap - reach) > MARGIN)
    seated = _rules(_rig(clip_y=y, clip_z=z))["cable:seated"]
    assert seated.passed == (gap <= reach), (gap, seated.message)
    if gap > reach:
        assert f"clip base.c is {round(gap, 1) + 0.0:g}mm off base: put its port on the face the cable lies on" in \
            seated.message, seated.message


class Standing(Part):
    """A block standing on the base, `w` along the run, `d` across it, `h` tall, its middle at (`x`, `y`)."""

    process = "none"
    material = "aluminium_6061"
    x: Length = -75 * mm
    y: Length = 0 * mm
    w: Length = 20 * mm
    d: Length = 20 * mm
    h: Length = 20 * mm

    def build(self):
        self.body = Box(self.w, self.d, self.h).at(self.x, self.y, 0 * mm)


@given(x=st.floats(-130, -20), y=st.floats(-20, 20), w=st.floats(1, 20), d=st.floats(1, 30), h=st.floats(0.5, 30))
def test_a_still_block_on_the_run_fails_clear_exactly_when_it_reaches_into_the_cable(x, y, w, d, h):
    """The run lies along the base from the clip (x 0) to the terminal (x -150), its centre line at y 0, z d/2: the
    block (inside that stretch along x) meets its section, shrunk by aicad's contact, where its rectangle across the
    run comes nearer the centre line than the radius less 0.01mm."""
    near_y = min(max(0.0, y - d / 2), y + d / 2)
    near_z = min(max(R, 0.0), h)
    gap = math.hypot(near_y, near_z - R)
    limit = R - cr.CONTACT.value
    assume(abs(gap - limit) > MARGIN)

    class Blocked(Rig):
        def build(self):
            super().build()
            self.block = Standing(x=x * mm, y=y * mm, w=w * mm, d=d * mm, h=h * mm)

    clear = _rules(Blocked())["cable:clear"]
    assert clear.passed == (gap > limit), (gap, clear.message)
    if gap < limit:
        assert "its span 1 (base.c to base.t) passes into block (as built: they never move apart" in clear.message, \
            clear.message
