"""Fuzz the `hole-edge` lint on a plate's cut holes (`kernel.hole_edge.plate_holes`): a random plate with one round
hole cut by a `Tool`, the plate and its tool placed together anywhere (shifted and turned in their assembly): the info
fires exactly where the hole's centre lies under 1.2·d0 from the nearest edge (written out: the plate's half side
less the centre's offset), and reports that distance, whatever the placement; and a pin's tab read along a direction
(`PinPlate.reach`, `mech.stands_ok`' e1) is the plate's outline that way, the same wherever the plate is placed.
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import (
    Angle,
    Assembly,
    Box,
    Cut,
    Cylinder,
    Length,
    Part,
    Tool,
    build,
    deg,
    mm,
)
from aicad.profile import Profile

BAND = 0.02  # mm: centres this near 1.2·d0 are not judged (the rays and the boolean's noise)


class Plate(Part):
    process = "cnc"
    material = "steel"
    w: Length = 40 * mm
    h: Length = 30 * mm

    def build(self):
        self.body = Box(self.w, self.h, 5 * mm)


class Room(Tool):
    x: Length = 0 * mm
    y: Length = 0 * mm
    d: Length = 8.4 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, 30 * mm).at(self.x, self.y, -10 * mm)


class Placed(Assembly):
    w: Length = 40 * mm
    h: Length = 30 * mm
    x: Length = 0 * mm
    y: Length = 0 * mm
    d: Length = 8.4 * mm
    px: Length = 0 * mm
    py: Length = 0 * mm
    pz: Length = 0 * mm
    turn: Angle = 0 * deg

    def build(self):
        self.plate = Plate(w=self.w, h=self.h).at(self.px, self.py, self.pz, turn=self.turn)
        self.room = Room(x=self.x, y=self.y, d=self.d).at(self.px, self.py, self.pz, turn=self.turn)
        self.hole = Cut(self.plate, by=self.room)


@settings(deadline=None)
@given(st.floats(20, 80), st.floats(20, 80), st.floats(3, 12), st.floats(-1, 1), st.floats(-1, 1),
       st.floats(-200, 200), st.floats(-200, 200), st.floats(-200, 200), st.floats(-180, 180))
def test_the_info_and_its_distance_do_not_depend_on_the_placement(w, h, d, fx, fy, px, py, pz, turn):
    x, y = fx * (w / 2 - d / 2 - 0.5), fy * (h / 2 - d / 2 - 0.5)  # the hole inside the plate, 0.5mm of wall
    centre = min(w / 2 - abs(x), h / 2 - abs(y))
    assume(abs(centre - 1.2 * d) > BAND)
    asm = Placed(w=w * mm, h=h * mm, x=x * mm, y=y * mm, d=d * mm, px=px * mm, py=py * mm, pz=pz * mm,
                 turn=turn * deg)
    found = [f for f in build(asm, Profile()).diagnostics if f.code == "hole-edge"]
    if centre < 1.2 * d:
        assert [f.level for f in found] == ["info"], [f.message for f in found]
        assert abs(float(found[0].measured.removesuffix("mm")) - centre) < 0.006
    else:
        assert found == [], [f.message for f in found]


@settings(deadline=None, max_examples=max(10, settings.default.max_examples // 2))
@given(st.floats(-1, 1), st.floats(-1, 1), st.floats(-200, 200), st.floats(-200, 200), st.floats(-180, 180),
       st.floats(0, 360))
def test_a_tabs_reach_along_a_direction_is_its_outline_that_way(fx, fy, px, py, turn, toward):
    from aicad.hole.kernel.hole_edge import _Near, plate_holes, reach

    w, h, d = 40.0, 30.0, 8.4
    x, y = fx * (w / 2 - 5), fy * (h / 2 - 5)
    asm = Placed(x=x * mm, y=y * mm, px=px * mm, py=py * mm, turn=turn * deg)
    plate = build(asm, Profile()).built.children["plate"]
    shape = plate.body.shape  # placed: world coordinates
    near = _Near(shape)
    (found,) = plate_holes(shape, (), near)
    assert abs(found.t - 5) < 1e-6 and abs(found.d0 - d) < 1e-6
    # the direction `toward` in the plate's own axes: to the box's outline from (x, y)
    c, s = math.cos(math.radians(toward)), math.sin(math.radians(toward))
    ts = [t for t in ((w / 2 - x) / c if c > 1e-9 else math.inf, (-w / 2 - x) / c if c < -1e-9 else math.inf,
                      (h / 2 - y) / s if s > 1e-9 else math.inf, (-h / 2 - y) / s if s < -1e-9 else math.inf)]
    written = min(ts)
    g = math.radians(turn)
    e = (c * math.cos(g) - s * math.sin(g), c * math.sin(g) + s * math.cos(g), 0.0)  # turned with the plate
    assert abs(reach(near, found, e, 200.0) - written) < 1e-3
