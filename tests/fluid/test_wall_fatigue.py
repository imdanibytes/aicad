"""`fluid.walls(..., cycles=)`: pressure-cycled walls' fatigue (loads from the model, task E). The pure pieces by hand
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
from aicad.kits.fluid import fatigue
from aicad.profile import Profile

from .test_passages import Pipe


def test_marin_basquin_and_goodman_by_hand():
    # machined brass, Sut 330: ka = 4.51 x 330^-0.265 = 0.970
    assert fatigue.surface_factor("machined", 330) == pytest.approx(4.51 * 330 ** -0.265)
    assert fatigue.surface_factor("ground", 200) == 1.0  # 1.58 x 200^-0.085 = 1.01: held at 1
    # kb for a 20mm wall, d_e 16.16mm: 1.24 x 16.16^-0.107 = 0.92; a thin wall's is held at 1
    assert fatigue.size_factor(20) == pytest.approx(1.24 * 16.16 ** -0.107)
    assert fatigue.size_factor(2) == 1.0
    # brass at 10^6 in tension: Se = 97 x 0.970 x 0.85 = 80.0 at 10^8; Basquin from 0.9 x 330 = 297 at 10^3,
    # 3/5 of the way down in log: 10^(log 297 + 0.6 (log 80.0 - log 297)) = 135.2
    se = 97 * 4.51 * 330 ** -0.265 * 0.85
    assert fatigue.fatigue_strength("brass", 1e8) == pytest.approx(se)
    assert fatigue.fatigue_strength("brass", 1e6) == pytest.approx(10 ** (math.log10(297) + 0.6 * math.log10(se / 297)))
    assert fatigue.fatigue_strength("brass", 1e6) == pytest.approx(135.2, abs=0.1)
    # a steel's knee is 10^6: flat past it; a bending plate's 20mm wall takes kb
    assert fatigue.fatigue_strength("steel", 1e9) == fatigue.fatigue_strength("steel", 1e6)
    assert fatigue.fatigue_strength("steel", 1e6, t=20, load="bending") == pytest.approx(
        200 * 4.51 * 400 ** -0.265 * 1.24 * 16.16 ** -0.107)
    # Goodman: 1/n = 20/100 + 20/400 = 0.25
    assert fatigue.goodman_safety(20, 20, 100, 400) == pytest.approx(4.0)
    assert fatigue.goodman_safety(0, 0, 100, 400) == math.inf


def test_a_thread_roots_kt_by_hand():
    # G3/4: Whitworth depth 0.640327P over its root radius 0.137329P: 1 + 2 sqrt(4.663) = 5.32
    assert fatigue.thread_kt(thread.pipe("G3/4")) == pytest.approx(1 + 2 * math.sqrt(0.640327 / 0.137329))
    # M36x1.5: depth 5/8 x 0.866 x 1.5 = 0.812 over 0.125 x 1.5 = 0.1875: 1 + 2 sqrt(4.33) = 5.16
    assert fatigue.thread_kt(thread.metric("M36x1.5")) == pytest.approx(1 + 2 * math.sqrt(5 / 8 * math.sqrt(3) / 2 / 0.125))
    assert fatigue.cycles_text(1e6) == "10^6" and fatigue.cycles_text(2.5e5) == "2.5e+05"


class Cycled(Pipe):
    """The test pipe (`test_passages`) cycled: its tube's side port is a cross-drilled hole in its bore."""

    cycles: Length = 6 * mm  # log10 of the cycles, as a length for a parameter

    def checks(self):
        inlet = fluid.opening(self.tube.inlet, 24 * mm)
        side = fluid.opening(self.tube.side, 6 * mm)
        yield fluid.passages(inlet, side)
        yield fluid.walls(inlet, side, pressure=self.pressure.value * fluid.bar, safety=1,
                          cycles=10 ** self.cycles.value)


def _walls(**params):
    result = build(Cycled(**params), Profile(process="turn"))
    [walls] = [c for c in result.checks if c.name.startswith("walls")]
    return walls


def test_a_cross_drilled_port_takes_kt_3():
    walls = _walls()
    assert walls.name == "walls at 15bar, 10^6 cycles"
    assert walls.status == "pass", walls.message
    # Lamé at r 10 and 15, 1.5MPa: 3.9MPa; Kt 3: 11.7, so 5.85 amplitude and mean; brass at 10^6 135MPa:
    # 1/n = 5.85/135.2 + 5.85/330 = 0.0610, n 16.4
    assert "a cylinder of bore r 10.0mm, a cross-drilled port, Kt 3: 5.85MPa amplitude and mean" in walls.message
    assert "against Sf 135MPa and Sut 330MPa): Goodman safety 16.4" in walls.message


def test_a_thin_wall_tires_where_it_holds():
    # 2mm at 100 bar: Lamé (144 + 100)/(144 - 100) x 10 = 55.5MPa, under brass's 200MPa yield (safety 1); Kt 3:
    # 83.2 amplitude and mean, 1/n = 83.2/135.2 + 83.2/330 = 0.867, n 1.15 under 1.5
    walls = _walls(wall=2 * mm, pressure=100 * mm)
    assert walls.status == "fail"
    assert "tube's wall tires at" in walls.message and "Goodman safety 1.15, under 1.5" in walls.message
    assert "tube's wall is" not in walls.message  # its static check holds
    # 3mm: Lamé 39.0MPa, half of Kt 3 58.5: n 1.64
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
        yield fluid.walls(*ends, pressure=10 * fluid.bar, cycles=1e6)


def test_a_thread_root_bounds_the_wall():
    [walls] = build(Fitting(), Profile(process="turn")).checks
    assert walls.status == "pass", walls.message
    # the bore r 10 to M36x1.5's minor radius 17.19: a closed end's axial stress 1 x 100/(295.4 - 100) = 0.512MPa,
    # Kt 5.16: 1.32MPa amplitude and mean (over the plain wall's Lamé at r 20, 1.67MPa / 2, and the root's hoop
    # 2.02MPa / 2); 1/n = 1.32/135.2 + 1.32/330, n 72.4
    assert "the M36x1.5 thread's root, the wall r 10.00 to 17.19mm: the end load's axial stress, Kt 5.2: 1.32MPa" in \
        walls.message, walls.message
    assert "Goodman safety 72." in walls.message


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
        fluid.walls(fluid.opening(P().p, 5 * mm), pressure=1 * fluid.bar, **kwargs)
