"""`fluid.walls_ok(..., cycles=)`: pressure-cycled walls' fatigue (loads from the model, task E). The pure pieces by hand
(Marin's factors, Basquin's line, Goodman's safety, a thread root's Kt), and on small assemblies: a brass tube with a
cross-drilled side port (Kt 3 on its bore), a thin one that tires though it holds its pressure, and a threaded
nipple whose worst reading is its thread's root."""
import math

import pytest

from aicad import (
    Assembly,
    Datum,
    Length,
    Part,
    Revolve,
    Sketch,
    Thread,
    build,
    mm,
    thread,
)
from aicad.core.graph import ModelError
from aicad.kits import fluid
from aicad.kits.fluid.wall_notches import root_radius, thread_kt
from aicad.profile import Profile
from aicad.structure import fatigue

from .test_passages import Pipe


def test_marin_basquin_and_goodman_by_hand():
    # machined brass, Sut 330: ka = 4.51 x 330^-0.265 = 0.970
    assert fatigue.surface_factor("machined", 330) == pytest.approx(4.51 * 330 ** -0.265)
    assert fatigue.surface_factor("ground", 200) == 1.0  # 1.58 x 200^-0.085 = 1.01: held at 1
    # kb for a 20mm wall, d_e 16.16mm: 1.24 x 16.16^-0.107 = 0.92; a thin wall's is held at 1
    assert fatigue.size_factor(20) == pytest.approx(1.24 * 16.16 ** -0.107)
    assert fatigue.size_factor(2) == 1.0
    # brass at 10^6 in tension: Se = 97 x 0.970 x 0.85 = 80.0 at 10^8; Basquin from 0.75 x 330 = 247.5 at 10^3 (0.9
    # in bending), 3/5 of the way down in log: 10^(log 247.5 + 0.6 (log 80.0 - log 247.5)) = 125.7
    se = 97 * 4.51 * 330 ** -0.265 * 0.85
    assert fatigue.fatigue_strength("brass", 1e8) == pytest.approx(se)
    assert fatigue.fatigue_strength("brass", 1e6) == pytest.approx(
        10 ** (math.log10(247.5) + 0.6 * math.log10(se / 247.5)))
    assert fatigue.fatigue_strength("brass", 1e6) == pytest.approx(125.7, abs=0.1)
    # in bending (t 1mm: kb 1, kc 1): from 0.9 x 330 = 297 down to 97 x 0.970 = 94.1
    bend = 97 * 4.51 * 330 ** -0.265
    assert fatigue.fatigue_strength("brass", 1e6, load="bending") == pytest.approx(
        10 ** (math.log10(297) + 0.6 * math.log10(bend / 297)))
    # brass has no knee: held flat past its figure's 10^8
    assert fatigue.fatigue_strength("brass", 1e10) == pytest.approx(se)
    # a steel's knee is 10^6: flat past it; a bending plate's 20mm wall takes kb
    assert fatigue.fatigue_strength("steel", 1e9) == fatigue.fatigue_strength("steel", 1e6)
    assert fatigue.fatigue_strength("steel", 1e6, t=20, load="bending") == pytest.approx(
        200 * 4.51 * 400 ** -0.265 * 1.24 * 16.16 ** -0.107)
    # Goodman: 1/n = 20/100 + 20/400 = 0.25
    assert fatigue.goodman_safety(20, 20, 100, 400) == pytest.approx(4.0)
    assert fatigue.goodman_safety(0, 0, 100, 400) == math.inf


def test_a_thread_roots_kt_by_hand():
    # G3/4: Whitworth depth 0.640327P over its root radius 0.137329P: 1 + 2 sqrt(4.663) = 5.32
    assert thread_kt(thread.pipe("G3/4")) == pytest.approx(1 + 2 * math.sqrt(0.640327 / 0.137329))
    # M36x1.5: depth 5/8 x 0.866 x 1.5 = 0.812 over 0.125 x 1.5 = 0.1875: 1 + 2 sqrt(4.33) = 5.16
    assert thread_kt(thread.metric("M36x1.5")) == pytest.approx(1 + 2 * math.sqrt(5 / 8 * math.sqrt(3) / 2 / 0.125))
    assert fatigue.cycles_text(1e6) == "10^6" and fatigue.cycles_text(2.5e5) == "2.5e+05"


class Cycled(Pipe):
    """The test pipe (`test_passages`) cycled: its tube's side port is a cross-drilled hole in its bore."""

    cycles: Length = 6 * mm  # log10 of the cycles, as a length for a parameter

    def checks(self):
        inlet = fluid.opening(self.tube.inlet, 24 * mm)
        side = fluid.opening(self.tube.side, 6 * mm)
        yield fluid.passages_ok(inlet, side)
        yield fluid.walls_ok(inlet, side, pressure=self.pressure.value * fluid.bar, safety=1,
                          cycles=10 ** self.cycles.value)


def _walls(**params):
    result = build(Cycled(**params), Profile(process="turn"), level="medium")  # walls read the chambers
    [walls] = [c for c in result.checks if c.name.startswith("walls")]
    return walls


def test_a_cross_drilled_port_takes_kt_3():
    walls = _walls()
    assert walls.name == "walls at 15bar, 10^6 cycles"
    assert walls.status == "pass", walls.message
    # Lamé at r 10 and 15, 1.5MPa: 3.9MPa; Kt 3: 11.7, so 5.85 amplitude and mean; brass at 10^6 in tension
    # 125.7MPa: 1/n = 5.85/125.7 + 5.85/330 = 0.0643, n 15.6
    assert "a cylinder of bore r 10.0mm, a cross-drilled port, Kt 3: 5.85MPa amplitude and mean" in walls.message
    assert "against Sf 126MPa and Sut 330MPa): Goodman safety 15.6" in walls.message


def test_a_thin_wall_tires_where_it_holds():
    # 2mm at 100 bar: Lamé (144 + 100)/(144 - 100) x 10 = 55.5MPa, under brass's 200MPa yield (safety 1); Kt 3:
    # 83.2 amplitude and mean, 1/n = 83.2/125.7 + 83.2/330 = 0.914, n 1.09 under 1.5
    walls = _walls(wall=2 * mm, pressure=100 * mm)
    assert walls.status == "fail"
    assert "tube's wall tires at" in walls.message and "Goodman safety 1.09, under 1.5" in walls.message
    assert "tube's wall is" not in walls.message  # its static check holds
    # 3mm: Lamé 39.0MPa, half of Kt 3 58.5: 1/n = 58.5/125.7 + 58.5/330, n 1.56
    assert _walls(wall=3 * mm, pressure=100 * mm).status == "pass"


class Nipple(Part):
    """A brass nipple: a Ø40 body z 0 to 30, an M36x1.5 thread on it to z 42, a Ø20 bore through. Ports `inlet`
    (its bottom, n -z) and `outlet` (the thread's end, n +z)."""

    process = "turn"
    material = "brass"

    def build(self):
        self.axial = Datum.axial("+z")
        self.blank = Revolve(Sketch.polygon(points=[(0 * mm, 0 * mm), (20 * mm, 0 * mm), (20 * mm, 30 * mm),
                                                    (0 * mm, 30 * mm)]).on(self.axial))
        self.thread = Thread(thread.metric("M36x1.5"), 12 * mm).on(self.blank.side[2])
        self.bore = Revolve(Sketch.polygon(points=[(0 * mm, -1 * mm), (10 * mm, -1 * mm), (10 * mm, 43 * mm),
                                                   (0 * mm, 43 * mm)]).on(self.axial), cut=True)
        self.inlet_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.outlet_at = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="+z")
        self.port("inlet", self.inlet_at)
        self.port("outlet", self.outlet_at)


class Fitting(Assembly):
    def build(self):
        self.nipple = Nipple()

    def checks(self):
        ends = (fluid.opening(self.nipple.inlet, 24 * mm), fluid.opening(self.nipple.outlet, 24 * mm))
        yield fluid.walls_ok(*ends, pressure=10 * fluid.bar, cycles=1e6)


def test_a_thread_root_bounds_the_wall():
    [walls] = build(Fitting(), Profile(process="turn"), level="medium").checks
    assert walls.status == "pass", walls.message
    # the bore r 10 to M36x1.5's minor radius 17.19: a closed end's axial stress 1 x 100/(295.4 - 100) = 0.512MPa,
    # Kt 5.16: 1.32MPa amplitude and mean (over the plain wall's Lamé at r 20, 1.67MPa / 2, and the root's hoop
    # 2.02MPa / 2); the end load is p inside the largest wetted radius, the bore's 10: 1/n = 1.32/125.7 + 1.32/330,
    # n 68.9
    assert ("the M36x1.5 thread's root, the wall r 10.00 to 17.19mm: the end load's axial stress (p inside r "
            "10.0mm), Kt 5.2: 1.32MPa") in \
        walls.message, walls.message
    assert "Goodman safety 68.9" in walls.message


@pytest.mark.parametrize("kwargs, words", [
    ({"cycles": 100}, r"10\^3 or more"),
    ({"cycles": True}, r"10\^3 or more"),
    ({"cycles": 1e6, "surface": "polished"}, "surface= is one of"),
    ({"cycles": 1e6, "fatigue_safety": 0.5}, "fatigue_safety is a number, at least 1"),
])
def test_refusals(kwargs, words):
    from aicad import Datum as D

    class P(Part):
        def build(self):
            self.at_ = D.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
            self.port("p", self.at_)

    with pytest.raises(ModelError, match=words):
        fluid.walls_ok(fluid.opening(P().p, 5 * mm), pressure=1 * fluid.bar, **kwargs)


class Collar(Part):
    """A brass ring over the nipple's thread, z 30 to 42, from r 17 (inside the thread's root) to 25: the part a
    joint's thread mates with, its far side loaded."""

    process = "turn"
    material = "brass"

    def build(self):
        self.axial = Datum.axial("+z")
        self.ring = Revolve(Sketch.polygon(points=[(17 * mm, 30 * mm), (25 * mm, 30 * mm), (25 * mm, 42 * mm),
                                                   (17 * mm, 42 * mm)]).on(self.axial))


class Joint(Fitting):
    def build(self):
        super().build()
        self.collar = Collar()


def test_a_thread_under_its_mating_part_is_read():
    """Review fix 1: the wall's ray comes out on the nipple's thread under the collar, not in the air; it is read to
    the thread's root, statically (Lamé r 10 to 17.19 at 1MPa: (295.4 + 100)/(295.4 - 100) = 2.02MPa) and for
    fatigue (the same root reading as the free thread's, n 68.9)."""
    [walls] = build(Joint(), Profile(process="turn"), level="medium").checks
    assert walls.status == "pass", walls.message
    assert "nipple 7.19mm at" in walls.message
    assert "(a cylinder of bore r 10.0mm to the M36x1.5 thread's root under its mating part): 2.0MPa" in walls.message
    assert "Goodman safety 68.9" in walls.message


def _flat_faces(part):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer

    from aicad.kernel.faces import faces_of

    shape = build(part, Profile(process="turn")).built.local_body.shape

    def wires(face):
        e, n = TopExp_Explorer(face, TopAbs_WIRE), 0
        while e.More():
            n, _ = n + 1, e.Next()
        return n

    return shape, [f for f in faces_of(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane and wires(f) > 1]


class Disc(Part):
    """A brass disc Ø40 x 6 with a Ø10 bore on its axis, and with `off` a Ø4 hole 12mm off it."""

    process = "turn"
    material = "brass"
    off: Length = 0 * mm

    def build(self):
        from aicad import Holes

        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[(5 * mm, 0 * mm), (20 * mm, 0 * mm), (20 * mm, 6 * mm),
                                                   (5 * mm, 6 * mm)]).on(self.axial))
        if self.off.value:
            self.top = Datum.frame(at=(12 * mm, 0 * mm, 6 * mm), normal="+z")
            self.hole = Holes(4 * mm).through(self.top)
            self.allow("turn-off-axis", on=self.hole, reason="a test")


def test_a_concentric_bore_is_no_port_an_off_axis_hole_is():
    """Review fix 3: an annulus turned about its axis has two wires but no port; a hole off the axis is one."""
    from aicad.kits.fluid.kernel.fluid_checks import _Ported

    shape, faces = _flat_faces(Disc())
    assert len(faces) == 2 and not any(_Ported(shape)(f) for f in faces)
    shape, faces = _flat_faces(Disc(off=1 * mm))
    assert len(faces) == 2 and all(_Ported(shape)(f) for f in faces)


def test_an_unknown_thread_family_has_no_root_radius():
    from aicad.thread.spec import ThreadError, ThreadSpec

    with pytest.raises(ThreadError, match="no root radius for ACME1, a thread of family .acme."):
        root_radius(ThreadSpec("ACME1", "acme", 25 * mm, 5 * mm))
    assert root_radius(thread.trapezoidal("Tr10x2")) == pytest.approx(0.125)  # R1 = 0.5 x a_c 0.25
