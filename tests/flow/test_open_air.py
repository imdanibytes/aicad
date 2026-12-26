"""Wind in the open past a round post, how hard it holds it back and how sure that is. The solver itself is stood in for by a
wind that sucks at whatever looks downwind; `test_benchmarks` holds the real one to a published drag."""
import numpy as np
import pytest

from aicad import Assembly, Cylinder, N, Part, Sim, Surroundings, build, deg, degC, kPa, mm, s
from aicad.analysis.elements import Sizing
from aicad.analysis.field_mesh import Field
from aicad.analysis.kernel.part_mesh import part_mesh
from aicad.analysis.program import Program
from aicad.core.graph import ModelError
from aicad.kits import flow
from aicad.kits.flow import coupled
from aicad.kits.flow.case import FlowResult, Mirror
from aicad.kits.flow.foam_run import _agreed
from aicad.kits.flow.kernel import flow_reader, region
from aicad.kits.flow.kernel.region import open_mesh, wetted
from aicad.kits.flow.mesh_geometry import cell_shapes, face_vectors, sharp_edges
from aicad.profile import Profile

pytest.importorskip("netgen")
WIDE, HIGH, FRONT = 80.0, 40.0, 3200.0
SUCK = 250e-6  # N/mm²
GRID = flow.Grid(80, 8, 1.0, 2)


class Post(Part):
    process = "turn"
    material = "aluminium_6061"

    def build(self):
        self.body = Cylinder(WIDE / 2 * mm, HIGH * mm)


class Stand(Assembly):
    def build(self):
        self.post = Post()

    def checks(self):
        yield flow.wind([self.post], speed=20000 * mm / s, along="+x", ground="-z", grid=GRID)
        yield flow.drag_ok(self.post, at_most=1 * N, area=FRONT * mm * mm)
        yield flow.drag_ok(self.post, at_most=0.1, area=FRONT * mm * mm, name="coefficient")


class Yard(Assembly):
    def build(self):
        self.stand = Stand().at(300 * mm, 100 * mm, 50 * mm, turn=90 * deg)


def _wind(share, rub=0.0):
    """Suction on what looks downwind, `share` more of it on a coarse mesh, and `rub` N/mm² along the wall."""
    def solve(case, **how):
        mesh, way = case.mesh, np.array(case.heeds)
        cells, faces = mesh.size("cells"), face_vectors(mesh, "post")
        normal = faces / np.linalg.norm(faces, axis=1)[:, None]
        coarse = case.start is None  # solved first, for the fine one to start from
        push = normal * (normal @ way > 0)[:, None] * SUCK * (1 + share * coarse)
        push = push + rub * np.cross(normal, way)
        solve.cases.append(case)
        return FlowResult(Field(mesh, np.zeros((cells, 3)), "m/s", "cells"), Field(mesh, np.zeros(cells), "Pa", "cells"), None,
                          {"post": Field(mesh, push, "N/mm²", "post")}, {}, {}, {}, {}, "a hand formula", 1, 0.0)
    solve.cases = []
    return solve


def _checks(monkeypatch, wind, whole=Stand):
    monkeypatch.setattr(coupled, "solve", wind)
    monkeypatch.setattr(Program, "version", "by hand")
    return {c.name: c for c in build(whole(), Profile(process="turn"), level="heavy").checks}


def _space(whole=Stand):
    node = build(whole(), Profile(process="turn")).built
    node = node.children.get("stand", node)
    decl = next(iter(node.part.checks()))
    return node, flow_reader._open_air(node, decl)


def test_open_air_is_a_box_round_the_parts_standing_on_the_ground():
    node, room = _space()
    mesh = open_mesh(node, room, ("post",), GRID)
    volumes = cell_shapes(mesh)[0]
    low, high = mesh.points.min(axis=0), mesh.points.max(axis=0)
    assert set(mesh.patches) == {"upwind", "downwind", "ground", "open0", "open1", "open2", "post"} and volumes.min() > 0
    assert volumes.sum() == pytest.approx(np.prod(high - low) - np.pi * WIDE ** 2 / 4 * HIGH, rel=1e-3)
    width = np.sqrt(FRONT)
    assert np.allclose(low, [-WIDE / 2 - 6 * width, -WIDE / 2 - 8 * width, 0], atol=0.02)
    assert np.allclose(high, [WIDE / 2 + 15 * width, WIDE / 2 + 8 * width, HIGH + 8 * width], atol=0.02)
    assert face_vectors(mesh, "ground").sum(axis=0)[2] < 0 and face_vectors(mesh, "upwind").sum(axis=0)[0] < 0


def test_a_grid_refined_or_coarsened_still_meshes():
    """Refining kept the layers' whole thickness while the cells under them shrank, and no mesh could be made."""
    node, room = _space()
    sizes = [open_mesh(node, room, ("post",), g).size("cells") for g in (GRID.finer(1 / 1.5), GRID, GRID.finer(1.5))]
    assert sizes == sorted(sizes) and GRID.finer(1.5).layers == GRID.layers


def test_air_is_finer_along_a_sharp_edge_and_not_on_a_round():
    """Half of a car's drag on its upright back was a false suction in the cells along its edges."""
    mesh = open_mesh(*_space(), ("post",), GRID)
    faces = mesh.patches["post"]
    size = np.sqrt(np.linalg.norm(face_vectors(mesh, "post"), axis=1))
    middle = mesh.points[faces[:, :3]].mean(axis=1)
    rim = np.hypot(np.hypot(middle[:, 0], middle[:, 1]) - WIDE / 2, middle[:, 2] - HIGH)
    side = (middle[:, 2] > 12) & (middle[:, 2] < HIGH - 12)
    assert np.median(size[rim < 2]) < 0.5 * np.median(size[side])


def test_a_sharp_edge_is_an_outside_corner_between_two_faces():
    box = np.array([[x, y, z] for z in (0, 1) for y in (0, 1) for x in (0, 1)], float)
    skin = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2],
                     [2, 4, 6], [1, 3, 5], [3, 7, 5]])
    faces = np.repeat(np.arange(6), 2)
    assert len(sharp_edges(box, skin, faces, 20.0)) == 12 and len(sharp_edges(box, skin, faces, 95.0)) == 0
    assert len(sharp_edges(box, skin[:, ::-1], faces, 20.0)) == 0  # the same corners seen from inside
    assert len(sharp_edges(box, skin, np.zeros(12, int), 20.0)) == 0


@pytest.mark.parametrize("size", [6.0, 25.0])
def test_a_round_part_is_met_however_coarse_and_held_only_where_no_air_reaches(size):
    node, room = _space()
    mesh = open_mesh(node, room, ("post",), GRID)
    made = part_mesh(node.children["post"], [Sizing(size=size)], node)
    body, wet = wetted("post", mesh, made)
    assert np.all(body.el.points[body.held][:, 2] < 1e-6) and len(body.held)
    area = np.linalg.norm(face_vectors(mesh, "post"), axis=1)
    assert wet.faces.back(area).sum() == pytest.approx(area.sum())


def test_a_drag_is_said_with_its_range_its_coefficient_and_the_faces_it_is_on(monkeypatch):
    wind = _wind(0.1)
    checks = _checks(monkeypatch, wind)
    drag, share = checks["flow.drag_ok(post)"], checks["coefficient"]
    assert drag.status == "pass" and share.status == "fail" and share.code == "too-much-drag"
    held = drag.measured / N
    assert held == pytest.approx(SUCK * FRONT, rel=0.02)
    low, high = (float(x.strip("N)")) for x in drag.message.split("(")[1].split(")")[0].split(" to "))
    assert high - held == pytest.approx(3 * 0.1 * held / (1.5 ** 2 - 1), rel=0.1) and low < held < high
    pressure = flow.air(20.0).density * 20 ** 2 / 2 * 1e-6
    assert f"coefficient of {held / pressure / FRONT:.3g}" in drag.message and "post.body.side" in drag.message
    ground = [c.boundaries["ground"].velocity for c in wind.cases]
    assert np.allclose(ground, [[20, 0, 0]] * len(ground)) and isinstance(wind.cases[0].boundaries["open0"], Mirror)


def test_a_drag_whose_range_goes_past_the_limit_is_not_passed(monkeypatch):
    drag = _checks(monkeypatch, _wind(0.5))["flow.drag_ok(post)"]
    assert drag.measured / N < 1 and drag.status == "fail" and drag.code == "too-much-drag"


def test_no_coarser_mesh_leaves_a_drag_unshown(monkeypatch):
    real = region._meshed

    def only_fine(*args):
        if args[-1] != GRID:
            raise region.AnalysisError("no room")
        return real(*args)
    monkeypatch.setattr(region, "_meshed", only_fine)
    checks = _checks(monkeypatch, _wind(0.0))
    assert checks["flow.drag_ok(post)"].status == "fail" and checks["flow.drag_ok(post)"].code == "not-shown"
    assert "no error band" in checks["flow.wind(post)"].message


def test_a_first_cell_thicker_than_the_slow_air_leaves_a_drag_unshown(monkeypatch):
    """Under cells 100 of the wall's own lengths thick a rounded front's drag read four times the measured one, and a second
    mesh with cells as thick in proportion did not show it."""
    rub = 5e-6
    checks = _checks(monkeypatch, _wind(0.0, rub))
    assert checks["flow.drag_ok(post)"].status == "fail" and checks["flow.drag_ok(post)"].code == "not-shown"
    assert "of the wall's own lengths" in checks["flow.wind(post)"].message


def test_a_fitted_grid_has_layers_thin_enough_for_the_speed_and_as_deep_as_ever():
    slow, fast = (flow.Grid.fitted(100, 10, v, flow.air(20.0)) for v in (1.0, 60.0))
    deep = [g.first * (1.25 ** g.layers - 1) / 0.25 for g in (slow, fast)]
    assert slow.layers == 6 and fast.layers > 10 and fast.first < 0.2 < slow.first
    assert all(7 <= d < 7 * 1.25 + fast.first for d in deep)


def test_the_wind_turns_with_the_assembly_it_blows_on(monkeypatch):
    wind = _wind(0.0)
    checks = _checks(monkeypatch, wind, Yard)
    assert np.allclose(wind.cases[0].heeds, [0, 1, 0])
    assert checks["flow.drag_ok(post)"].measured / N == pytest.approx(SUCK * FRONT, rel=0.02)


def test_a_flow_is_settled_by_the_push_it_is_solved_for():
    """A lift that wanders does not hold back a drag that stands still: it is said how far it wandered."""
    mesh = open_mesh(*_space(), ("post",), GRID)
    n = len(mesh.patches["post"])

    def look(lift):
        return FlowResult(Field(mesh, np.zeros(mesh.size("cells")), "Pa", "cells"), None, None,
                          {"post": Field(mesh, np.tile([1e-4, 0, lift], (n, 1)), "N/mm²", "post")}, {}, {}, {}, {}, "", 1, 0.0)
    looks = [look(1e-5 * i) for i in range(4)]
    _, all_ways = _agreed(looks)
    mean, along = _agreed(looks, (1.0, 0, 0))
    area = np.linalg.norm(face_vectors(mesh, "post"), axis=1).sum()
    assert along == pytest.approx(0, abs=1e-9) and all_ways > 0.1
    assert np.allclose(mean.wobbles["post"], [0, 0, 2e-5 * area])


@pytest.mark.parametrize("told, said", [
    (dict(speed=1000 * mm / s, ground="+x"), "blows along the ground"), (dict(speed=1000 * mm / s, along="up"), "is one of"),
    (dict(speed=0 * mm / s), "is over 0"), (dict(speed=1000 * mm / s, turbulence=5), "share of its speed")])
def test_a_wind_is_checked(told, said):
    with pytest.raises(ModelError, match=said):
        flow.wind([Post()], **told)


def test_a_coefficient_needs_its_area():
    with pytest.raises(ModelError, match="area="):
        flow.drag_ok(Post(), at_most=0.3)


def test_the_wind_is_of_what_the_sim_stands_it_in(monkeypatch):
    class Abroad(Stand):
        def sims(self):
            yield Sim("helium", surroundings=Surroundings(gas="helium", temperature=20 * degC))
            yield Sim("Venus", surroundings=Surroundings("venus"))
            yield Sim("vacuum", surroundings=Surroundings(pressure=0 * kPa))

    wind = _wind(0.0)
    checks = _checks(monkeypatch, wind, Abroad)
    densities = sorted({case.fluid.density for case in wind.cases})
    assert densities == pytest.approx([0.1663, 1.204, 65.2], rel=0.01)
    assert "there is no air here" in checks["flow.drag_ok(post) in 'vacuum'"].message
