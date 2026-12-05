"""Fuzz `rests()` (W1, relations spec §5.6, §7): for random supports, the settled part is in contact (its exact
distance to them under 1e-4mm) and never overlapping them (their common volume under 1e-3mm³): a box dropped onto a
plate tilted anywhere up to 35deg, and a bar rocking onto two round posts at random heights and spacings (its tilt
atan(dh/span)). `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given
from hypothesis import strategies as st
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad import Assembly, Box, Cylinder, Part, deg, mm, rests
from aicad.kernel.common import compound
from aicad.kernel.evaluate import evaluate
from aicad.kernel.related import of_kind
from aicad.kernel.rests import TOUCH


class Plate(Part):
    def build(self):
        self.body = Box(120 * mm, 120 * mm, 5 * mm)


class Cube(Part):
    def build(self):
        self.body = Box(10 * mm, 14 * mm, 8 * mm)


class Rod(Part):
    def build(self):
        self.body = Cylinder(2 * mm, 20 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Bar(Part):
    def build(self):
        self.body = Box(100 * mm, 10 * mm, 4 * mm)


def _settled(built, part: str, supports: tuple) -> tuple:
    a = compound([s.shape for s in built.children[part].solids()])
    b = compound([s.shape for n in supports for s in built.children[n].solids()])
    ext = BRepExtrema_DistShapeShape(a, b)
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(BRepAlgoAPI_Common(a, b).Shape(), props)
    return ext.Value(), props.Mass()


@given(st.floats(0.0, 35.0), st.floats(0.0, 360.0), st.floats(-20.0, 20.0), st.floats(-20.0, 20.0),
       st.floats(0.0, 90.0))
def test_a_box_dropped_on_a_tilted_plate_touches_and_never_overlaps(tilt, heading, x, y, turn):
    a, h = math.radians(tilt), math.radians(heading)
    n = (math.sin(a) * math.cos(h), math.sin(a) * math.sin(h), math.cos(a))

    def make(self):
        self.plate = Plate().at(0 * mm, 0 * mm, 0 * mm, axis=n)
        self.cube = Cube().at(x * mm, y * mm, 45 * mm, turn=turn * deg)
        rests(self.cube, on=[self.plate.body.top])

    built = evaluate(type("Drop", (Assembly,), {"build": make})())
    gap, common = _settled(built, "cube", ("plate",))
    assert 0 <= gap < TOUCH and common < 1e-3, (gap, common)


@given(st.floats(-45.0, -12.0), st.floats(12.0, 45.0), st.floats(0.0, 12.0), st.floats(0.0, 12.0))
def test_a_rocker_on_two_round_posts_touches_both_at_its_tilt(x1, x2, h1, h2):
    def make(self):
        self.left = Rod().at(x1 * mm, 0 * mm, h1 * mm, axis="+y")
        self.right = Rod().at(x2 * mm, 0 * mm, h2 * mm, axis="+y")
        self.bar = Bar().at(0 * mm, 0 * mm, 30 * mm)
        rests(self.bar, on=[[self.left], [self.right]], tilt="+y")

    built = evaluate(type("Rocker", (Assembly,), {"build": make})())
    for post in ("left", "right"):
        gap, common = _settled(built, "bar", (post,))
        assert 0 <= gap < TOUCH and common < 1e-3, (post, gap, common)
    rested = of_kind(built, "rests")
    assert len(rested) == 2 and all(r.contacts for r in rested)  # each support group has its contact points
    turn = built.placed_by["bar"]["turn"]["value"]
    assert abs(-turn - math.degrees(math.atan((h2 - h1) / (x2 - x1)))) < 1e-3
