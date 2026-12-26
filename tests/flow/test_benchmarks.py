"""The flow solver, a separate program, against published answers. Skipped where OpenFOAM is not installed."""
import shutil

import numpy as np
import pytest

from aicad import Assembly, Datum, N, Part, Revolve, Sketch, build, mm, s
from aicad.kits import flow
from aicad.kits.flow.mesh_geometry import cell_shapes, face_centres
from aicad.analysis.program import ProgramError
from aicad.kits.flow.blocks import OPEN, round_channel
from aicad.kits.flow.case import FlowCase, FlatSide, Fluid, Inlet, Outlet, WallSide
from aicad.kits.flow.foam_run import solve
from tests.flow.shapes import slab

pytestmark = [pytest.mark.slow, pytest.mark.skipif(shutil.which("simpleFoam") is None, reason="needs OpenFOAM")]


def test_drag_of_a_cylinder_in_a_channel():
    """Schäfer and Turek 1996, case 2D-1: drag 5.57953523384, lift 0.010618948146."""
    mesh = round_channel(2.5, length=2200).mesh(OPEN, 10)
    y = face_centres(mesh, "inlet")[:, 1]
    inlet = np.zeros((len(y), 3))
    inlet[:, 0] = 4 * 0.3 * y * (410 - y) / 410 ** 2
    got = solve(FlowCase(mesh, Fluid(1.0, 1e-3), {"inlet": Inlet(inlet), "outlet": Outlet(), "walls": WallSide(),
                                              "cylinder": WallSide(), "flat": FlatSide()}, tolerance=1e-6))
    drag, lift, _ = got.force("cylinder") / (0.5 * 0.2 ** 2 * 0.1 * 0.01)
    assert drag == pytest.approx(5.5795, rel=0.01) and lift == pytest.approx(0.0106, abs=0.0015)
    assert got.through["inlet"].values.sum() == pytest.approx(-got.through["outlet"].values.sum(), rel=1e-4)


class Ball(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.path(start=(0 * mm, -50 * mm)).arc_to((0 * mm, 50 * mm), center=(0 * mm, 0 * mm)).close()
                            .on(self.axial))


class BallInWind(Assembly):
    def build(self):
        self.ball = Ball()

    def checks(self):
        yield flow.wind([self.ball], speed=1000 * mm / s, fluid=Fluid(1.0, 1e-3), turbulent=False,
                        grid=flow.Grid(150, 8, 1.5, 4))
        yield flow.drag_ok(self.ball, at_most=1.2, area=np.pi * 50 ** 2 * mm * mm)


def test_drag_of_a_ball_in_open_air():
    """Clift, Grace and Weber 1978, the standard drag curve: 1.087 at a Reynolds number of 100. A mesh of tetrahedra, as every
    drawn part gets."""
    drag = next(c for c in build(BallInWind(), level="heavy").checks if c.name.startswith("flow.drag_ok"))
    assert drag.status == "pass", drag.message
    push = 0.5 * 1.0 * 1.0 ** 2 * np.pi * 0.05 ** 2
    low, high = (float(x) for x in drag.message.split("coefficient of ")[1].split("(")[1].split(")")[0].split(" to "))
    assert drag.measured / N / push == pytest.approx(1.087, rel=0.015) and low < 1.087 < high


def test_heat_across_a_square_of_air():
    """de Vahl Davis 1983: Rayleigh 10⁴, Nusselt 2.243."""
    side = 100.0
    way = side * (1 + np.tanh(1.5 * np.linspace(-1, 1, 41)) / np.tanh(1.5)) / 2
    nu, gravity, cp = 1.5e-5, 9.81, 1000.0
    k = nu / 0.71 * cp
    expansion = 1e4 * nu * (nu / 0.71) / (gravity * 0.1 ** 3)
    got = solve(FlowCase(slab(way, way, 5.0), Fluid(1.0, nu, k, cp, expansion, 0.5), {
        "left": WallSide(temperature=1.0), "right": WallSide(temperature=0.0), "top": WallSide(), "bottom": WallSide(), "flat": FlatSide()},
        gravity=(0, -gravity, 0), tolerance=1e-6), steps=6000)
    assert got.heat("left") / (k * 0.005) == pytest.approx(2.243, rel=0.01)


def test_heat_a_flow_carries_is_kept():
    """Air through a warm slot: what its walls give is what leaves with it."""
    mesh = slab(np.linspace(0, 100, 51), np.linspace(0, 10, 21), 5.0)
    fluid = Fluid(1.0, 1e-4, 0.1, 1000.0)
    got = solve(FlowCase(mesh, fluid, {"left": Inlet((0.5, 0, 0), temperature=20.0), "right": Outlet(),
                                    "bottom": WallSide(flux=200.0), "top": WallSide(), "flat": FlatSide()}))
    centres = cell_shapes(mesh)[1]
    last = centres[:, 0] > centres[:, 0].max() - 1e-6
    carried = (got.velocity.values[last, 0] * got.temperature.values[last]).mean() * 5e-5 * 1000
    assert got.heat("bottom") == pytest.approx(200 * 5e-4)
    assert carried - 0.5 * 20 * 5e-5 * 1000 == pytest.approx(0.1, rel=0.03)


def test_a_flow_that_has_not_settled_is_no_answer():
    mesh = slab(np.linspace(0, 100, 21), np.linspace(0, 10, 11), 5.0)
    with pytest.raises(ProgramError, match="had not settled after 5 iterations") as err:
        solve(FlowCase(mesh, Fluid(1.0, 1e-4), {"left": Inlet((0.5, 0, 0)), "right": Outlet(), "bottom": WallSide(),
                                            "top": WallSide(), "flat": FlatSide()}), steps=5)
    assert err.value.code == "program-unsettled"
