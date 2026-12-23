"""Several bodies and surfaces in one part (`aicad.core.multibody`, `aicad.kernel.bodywork`)."""
import pytest

from aicad import Box, Combine, Cylinder, Extrude, Knit, Part, Sketch, Surface, Thicken, Trim, mm
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume_props
from aicad.kernel.tagged import KernelOpError


def _part(build):
    return type("Piece", (Part,), {"build": build})()


def _volume(build):
    return volume_props(evaluate(_part(build)).body.shape).Mass()


def _roles(build):
    return {f"{t.feature.name}.{t.role}" for ts in evaluate(_part(build)).body.table.faces.values() for t in ts}


def _flat(z):
    return Surface([[(x * mm, y * mm, z * mm) for y in (-30, 0, 30)] for x in (-30, 0, 30)])


def test_two_blocks_are_made_apart_and_bridged():
    def build(self):
        self.a = Box(20 * mm, 20 * mm, 10 * mm)
        self.b = Box(10 * mm, 10 * mm, 40 * mm).apart()
        self.whole = Combine(self.b)
    assert _volume(build) == pytest.approx(4000 + 100 * 30)


def test_a_tool_body_is_taken_away_and_names_the_walls_it_left():
    def build(self):
        self.a = Box(40 * mm, 40 * mm, 20 * mm)
        self.core = Cylinder(10 * mm, 40 * mm).apart()
        self.bore = Combine(self.core, how="cut")
    assert _volume(build) < 40 * 40 * 20
    assert "core.side" in _roles(build)


def test_only_what_both_hold():
    def build(self):
        self.a = Box(20 * mm, 20 * mm, 20 * mm)
        self.b = Box(10 * mm, 10 * mm, 50 * mm).apart()
        self.both = Combine(self.b, how="common")
    assert _volume(build) == pytest.approx(10 * 10 * 20)


@pytest.mark.parametrize("keep, height", [("below", 12), ("above", 8)])
def test_a_surface_trims_a_body_to_one_side(keep, height):
    def build(self):
        self.a = Box(20 * mm, 20 * mm, 20 * mm)
        self.s = _flat(12)
        self.t = Trim(self.s, keep)
    assert _volume(build) == pytest.approx(20 * 20 * height)
    assert "s.surface" in _roles(build)


def test_a_surface_is_thickened():
    def build(self):
        self.s = _flat(0)
        self.t = Thicken(self.s, 3 * mm)
    assert _volume(build) == pytest.approx(60 * 60 * 3)
    assert _roles(build) == {"s.surface", "t.offset", "t.side"}


def test_surfaces_that_do_not_close_are_refused():
    def build(self):
        self.low, self.high = _flat(0), _flat(5)
        self.k = Knit([self.low, self.high])
    with pytest.raises(KernelOpError, match="do not close"):
        evaluate(_part(build))


def test_a_body_left_apart_is_refused():
    def build(self):
        self.a = Box(20 * mm, 20 * mm, 20 * mm)
        self.b = Box(5 * mm, 5 * mm, 5 * mm).apart()
    with pytest.raises(ModelError) as err:
        evaluate(_part(build))
    assert err.value.code == "body-left-apart"


def test_a_feature_acts_on_the_body_whose_faces_it_names():
    def build(self):
        self.a = Box(20 * mm, 20 * mm, 10 * mm)
        self.b = Box(10 * mm, 10 * mm, 40 * mm).apart()
        self.pad = Extrude(Sketch.circle(2 * mm).on(self.b.top), 5 * mm)
        self.cut = Combine(self.b, how="cut")
    assert _volume(build) == pytest.approx(20 * 20 * 10 - 10 * 10 * 10)
