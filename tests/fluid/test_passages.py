"""`fluid.passages` and `fluid.walls` on a small assembly (the hose valve's checks): a brass tube, open at the bottom
(the inlet) and plugged at the top by a piston with two O-rings in glands; a side port through the wall. The chamber
joins the inlet and the side port and is sealed; without the O-rings it leaks through the plug's 0.05mm gap; the
plug moved down until its rings straddle the side port shuts it off; a thin tube fails `walls`."""
import pytest

from aicad import Assembly, Datum, Holes, Length, Part, Revolve, Sketch, build, mm
from aicad.core.graph import ModelError
from aicad.kits import fluid
from aicad.profile import Profile

GLAND = fluid.Gland(fluid.oring(17.4 * mm, 2 * mm), "piston", 20 * mm)


def section(points):
    return Sketch.polygon(points=[(r * mm, z * mm) for r, z in points])


class Tube(Part):
    """A tube Ø20 inside, z 0 to 50, `wall` thick; a Ø3 side port at z 20. Ports: `inlet` (its bottom, n -z) and
    `side` (the port's mouth, n +x)."""

    process = "turn"
    material = "brass"
    wall: Length = 5 * mm

    def build(self):
        self.axial = Datum.axial("+z")
        r = 10 + self.wall.value
        self.body = Revolve(section([(10, 0), (r, 0), (r, 50), (10, 50)]).on(self.axial))
        self.side_at = Datum.frame(at=(r * mm, 0 * mm, 20 * mm), normal="+x")
        self.side_hole = Holes(3 * mm).through(self.side_at)
        self.inlet_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("inlet", self.inlet_at)
        self.port("side", self.side_at)
        self.allow("turn-off-axis", on=self.side_hole, reason="a test")


class Plug(Part):
    """A plug in the tube's top, z 30 to 55, its glands' grooves at z 33 and 40."""

    process = "turn"
    material = "brass"

    def build(self):
        self.axial = Datum.axial("+z")
        r = GLAND.part_d.value / 2
        self.body = Revolve(section([(0, 30), (r, 30), (r, 55), (0, 55)]).on(self.axial))
        self.groove = Revolve(GLAND.section(33 * mm).on(self.axial), cut=True)
        self.upper = Revolve(GLAND.section(40 * mm).on(self.axial), cut=True)


class Pipe(Assembly):
    wall: Length = 5 * mm
    ring: Length = 1 * mm  # 0: no O-ring
    shift: Length = 0 * mm  # the plug moved down in passages' second check
    pressure: Length = 15 * mm  # bar, as a length for a parameter

    def build(self):
        self.tube = Tube(wall=self.wall)
        self.plug = Plug()
        if self.ring.value:
            self.o_ring = fluid.ORing(GLAND, 33 * mm)
            self.upper_ring = fluid.ORing(GLAND, 40 * mm)

    def checks(self):
        inlet = fluid.opening(self.tube.inlet, 24 * mm)
        side = fluid.opening(self.tube.side, 6 * mm)
        yield fluid.passages(inlet, side)
        if self.shift.value:
            down = (0 * mm, 0 * mm, -self.shift)
            yield fluid.passages(inlet, side, joined=(), apart=[("inlet", "side")],
                                 moved={self.plug: down, self.o_ring: down, self.upper_ring: down})
        yield fluid.walls(inlet, side, pressure=self.pressure.value * fluid.bar)


def _checks(**params):
    result = build(Pipe(**params), Profile(process="turn"))
    return {c.name: c for c in result.checks}


def test_the_chamber_joins_the_openings_and_is_sealed():
    checks = _checks()
    joined = checks["passages(inlet, side)"]
    assert joined.status == "pass", joined.message
    assert "inlet and side: " in joined.message and "wetting tube, plug, o_ring;" in joined.message
    walls = checks["walls at 15bar"]
    assert walls.status == "pass", walls.message
    assert "tube 5.00mm" in walls.message and "a cylinder of bore r 10.0mm" in walls.message
    # Lamé at r 10 and 15: 1.5 (225 + 100) / (225 - 100) = 3.9MPa
    assert "3.9MPa against 50MPa (brass 200MPa / 4)" in walls.message


def test_without_its_o_ring_it_leaks():
    joined = _checks(ring=0 * mm)["passages(inlet, side)"]
    assert joined.status == "fail"
    assert "opening inlet's chamber reaches the outside air" in joined.message


def test_the_plug_moved_past_the_side_port_shuts_it():
    shut = _checks(shift=18 * mm)["passages(inlet, side) shut"]
    assert shut.status == "pass", shut.message
    assert "(moved: plug by (0, 0, -18)mm, o_ring by (0, 0, -18)mm, upper_ring by (0, 0, -18)mm)" in shut.message
    open_ = _checks(shift=1 * mm)["passages(inlet, side) shut"]
    assert open_.status == "fail" and "inlet and side share a chamber" in open_.message


def test_a_thin_wall_fails_at_its_pressure():
    walls = _checks(wall=0.3 * mm, pressure=100 * mm)["walls at 100bar"]
    assert walls.status == "fail"
    assert "tube's wall is 0.30mm" in walls.message and "a thicker wall" in walls.message


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.opening("inlet", 10 * mm), "frame port"),
    (lambda: fluid.passages(), "at least one opening"),
    (lambda: fluid.walls(pressure=1 * fluid.bar), "at least one opening"),
])
def test_refusals(call, words):
    with pytest.raises(ModelError, match=words):
        call()
