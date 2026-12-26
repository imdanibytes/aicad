"""Two parts that press on each other, solved by CalculiX: against Hertz's ball, a beam's own bending and Coulomb's friction;
what is said where no real part would show it; and what a print bears as it bends. The solves need CalculiX."""
import shutil

import numpy as np
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
from OCP.gp import gp_Pnt

from aicad.analysis.kernel.mesher import Sizing, mesh_bodies
from aicad.analysis.program import ProgramError
from aicad.kernel.faces import edges_of
from aicad.kits.overload import ccx_run
from aicad.kits.overload.ccx_run import MEETS, OverloadCase, Stance, Stuff, followed, overloaded
from aicad.kits.overload.meeting import edges_cross, passed_in, pressed_on, sharp_edges
from aicad.kits.overload.pushing import read_push
from aicad.kits.overload.worn import Bearer
from aicad.kits.solid.peaks import Unreadable
from aicad.kits.solid.solid_loads import MovedFace
from tests.overload.test_benchmarks import face_at
from tests.solid.shapes import box, meshed, solid

solved = pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
E = 2000.0


def end_of(mesh, body: int, axis: int, end: int) -> int:
    """`test_benchmarks.face_at` of one of two boxes."""
    middles = [mesh.points[mesh.tris[(mesh.tri_face == f) & (mesh.tri_body == body)]].reshape(-1, 3).mean(axis=0) for f in range(6)]
    return int(np.argmax([end * m[axis] for m in middles]))


def two(low, high, *, size, held, moved, by, friction=0.0, glide=0.05, stuff=Stuff(E, 0.0), stops=()):
    """Two boxes, the face `held` (body, axis, end) of one fast and `moved` of the other moved `by`."""
    mesh = meshed(low, high, size=size)
    fast = np.zeros_like(mesh.points, bool)
    fast[np.unique(mesh.tris[mesh.on(held[0], (end_of(mesh, *held),))])] = True
    for axis in stops:
        fast[:, axis] = True
    load = MovedFace(moved[0], (end_of(mesh, *moved),), by)
    return OverloadCase(mesh, fast, (load,), (stuff, stuff), friction=friction, glide=glide)


@solved
def test_a_ball_on_a_block_takes_hertz_s_force(monkeypatch):
    """A quarter of it. How far the two came together is read some way into each, past what the contact squeezes, and what
    is squeezed further in still is the pull of a point force on a half space."""
    monkeypatch.setattr(ccx_run, "PACE", (0.25, 1e-5, 0.25))  # nothing slides here
    e, r, deep, by = 210000.0, 10.0, 8.0, 0.01
    ball = solid(BRepAlgoAPI_Common(BRepPrimAPI_MakeSphere(gp_Pnt(0, 0, r), r).Shape(), box((0, 0, -1), (deep, deep, r))).Shape())
    fine = Sizing(2.5, points=((0, 0, 0, 0.06),), grading=0.3)
    mesh = mesh_bodies([ball, box((0, 0, -deep), (deep, deep, 0))], [fine, fine])
    x, y, z = mesh.points.T
    fast = np.column_stack([x < 1e-6, y < 1e-6, z < 1e-6 - deep]) & (z < r - 1e-6)[:, None]
    top = int(mesh.tri_face[(np.abs(z[mesh.tris] - r) < 1e-6).all(axis=1)][0])
    way = followed(OverloadCase(mesh, fast, (MovedFace(0, (top,), (0.0, 0.0, -by)),), (Stuff(e, 0.3),) * 2, glide=by / 5)).value
    got = way.shapes[-1].moved
    force = -4 * way.force[-1, 2]
    axis = (x < 1e-6) & (y < 1e-6)
    near = [min(np.flatnonzero(axis & side), key=lambda n: abs(abs(z[n]) - 2)) for side in (z > 0.5, z < -0.5)]
    further = sum(force * 1.3 * 2.4 / (2 * np.pi * e * abs(z[n])) for n in near)
    together = got[near[1], 2] - got[near[0], 2] + further
    assert force == pytest.approx(4 / 3 * e / 0.91 / 2 * r ** 0.5 * together ** 1.5, rel=0.06)


@solved
def test_a_strip_dragged_over_a_block_bends_it_and_rubs():
    """A bar pressed down by a block sinks as a cantilever; dragged on, the block pulls it by the friction and no more."""
    long, thick, wide, down, mu = 40.0, 3.0, 4.0, 0.5, 0.3
    case = two(box((0, 0, 0), (long, wide, thick)), box((30, -1, thick), (34, wide + 1, thick + 3)), size=1.6,
               held=(0, 0, -1), moved=(1, 2, 1), by=(-3.0, 0.0, -down), friction=mu)
    got = followed(case).value
    x, _, push = got.force[-1]
    at = 27.0  # from the root to the block's near edge, which the strip leaves as it goes down
    slope = np.arctan(1.5 * down / at)  # the strip's there, up which the block is dragged
    assert abs(x / push) == pytest.approx(np.tan(np.arctan(mu) + slope), rel=0.03)
    assert 0 < passed_in(case.mesh, got.shapes[-1].moved) <= case.glide / 4
    assert abs(push) == pytest.approx(3 * E * wide * thick ** 3 / 12 / at ** 3 * down, rel=0.12)


@solved
def test_two_parts_that_are_not_kept_apart_are_no_answer(monkeypatch):
    asked = []
    monkeypatch.setattr(ccx_run, "_contacts", lambda case: asked.append(case.meets) or [])
    case = two(box((0, 0, 0), (6, 6, 6)), box((1, 1, 6.2), (5, 5, 9)), size=2.0, held=(0, 2, -1), moved=(1, 2, 1), by=(0.0, 0.0, -2.0))
    with pytest.raises(ProgramError, match="pass into each other") as err:
        overloaded(case)
    assert err.value.code == "program-unsettled" and asked == list(MEETS)


def boxes(shift):
    """A thin box over a block, as drawn clear of it, and that box moved by `shift`."""
    mesh = meshed(box((0, 0, 0), (10, 10, 4)), box((-6, 2, 4.5), (-1, 8, 6)), size=1.5)
    return mesh, np.where((np.isin(np.arange(len(mesh.points)), mesh.tets[mesh.body == 1]))[:, None], np.array(shift, float), 0.0)


@pytest.mark.parametrize("down", [0.4, 0.6, 0.9])
def test_how_far_a_body_is_in_another(down):
    mesh, moved = boxes((5, 0, -down))
    assert passed_in(mesh, moved) == pytest.approx(max(down - 0.5, 0))
    at = pressed_on(mesh, moved, (0.12, 0.12))
    assert at.any() == (down > 0.38)
    assert (np.abs(mesh.points[at] + moved[at])[:, 2] > 3).all()


def test_sharp_edges_that_pass_over_each_other_are_seen():
    mesh, _ = boxes((0, 0, 0))
    edges = sharp_edges(mesh)
    ends = mesh.points[edges[:, :2]]
    assert np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1).sum() == pytest.approx(4 * (10 + 10 + 4) + 4 * (5 + 6 + 1.5))
    way = np.array((1.0, 0, 0))
    for shift, cross in (((0.95, 0, -0.45), True), ((5, 0, -0.45), False)):
        assert edges_cross(mesh, edges, boxes(shift)[1], way, 0.1) == cross, shift


def test_a_cut_that_the_whole_is_alike_across_has_no_edge():
    mesh, _ = boxes((0, 0, 0))
    y = mesh.points[:, 1]
    block = np.isin(np.arange(len(y)), mesh.tets[mesh.body == 0])
    stopped = np.zeros((len(y), 3), bool)
    stopped[block & ((y == 0) | (y == 10)), 1] = True  # the block is a slice, cut at both its ends
    ends = mesh.points[sharp_edges(mesh, stopped)[:, :2]]
    assert np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1).sum() == pytest.approx(4 * 10 + 4 * (5 + 6 + 1.5))
    stopped[block & (y == 0)] = True  # one end held fast: nothing goes on past it
    ends = mesh.points[sharp_edges(mesh, stopped)[:, :2]]
    assert np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1).sum() == pytest.approx(4 * 10 + 2 * (10 + 4) + 4 * (5 + 6 + 1.5))


def test_a_rounding_one_element_wide_is_not_sharp():
    block = box((0, 0, 0), (10, 4, 4))
    rounding = BRepFilletAPI_MakeFillet(block)
    curves = [BRepAdaptor_Curve(e) for e in edges_of(block)]
    middles = [c.Value((c.FirstParameter() + c.LastParameter()) / 2) for c in curves]
    rounding.Add(1.0, curves[int(np.argmin([at.Distance(gp_Pnt(10, 4, 2)) for at in middles]))].Edge())
    mesh = mesh_bodies([solid(rounding.Shape())], [Sizing(2.0, curvature=1.0)])
    ends = mesh.points[sharp_edges(mesh)[:, :2]]
    upright = ends[np.ptp(ends[..., 2], axis=1) > 1e-6]
    assert {tuple(at) for at in upright[:, 0, :2].round(6)} == {(0, 0), (10, 0), (0, 4)}, "the rounding's seams are no edges"


def test_what_a_print_bears_turns_with_it():
    """A bar pulled along itself, its layers stacked across it, then stood on end by the push: they are still along the pull, and
    what is read against them is what is along them."""
    mesh = meshed(box((0, 0, 0), (10, 4, 4)), size=2.0)
    x, y, z = mesh.points.T
    upright = np.column_stack([-z, y, x]) - mesh.points  # turned a quarter about y: what was along x is along z
    clear = Unreadable(np.full(len(x), -1), [])
    case = OverloadCase(mesh, np.zeros_like(mesh.points, bool), (), (Stuff(E, 0.3),))
    pulled = np.tile((0.0, 0.0, 10.0, 0.0, 0.0, 0.0), (len(x), 1))  # 10MPa along z, as it stands now
    for up, used in (((0, 0, 1), 10 / 40), ((1, 0, 0), 10 / 40 / 0.5)):
        bears = Bearer(("bar",), (4.0,), ((40.0, 2.5, up, 0.5),), clear)
        share, *_, bare = bears.used(case, Stance(1.0, upright, pulled, None))
        assert (share, bare) == pytest.approx((2.5 * used, used))


def test_a_metal_uses_more_than_its_yield_once_it_yields():
    mesh = meshed(box((0, 0, 0), (10, 4, 4)), size=2.0)
    n = len(mesh.points)
    case = OverloadCase(mesh, np.zeros((n, 3), bool), (), (Stuff(200000.0, 0.3, ((200.0, 0.0),)),))
    bears = Bearer(("bar",), (4.0,), (None,), Unreadable(np.full(n, -1), []))
    stress = np.tile((200.0, 0, 0, 0, 0, 0), (n, 1))
    assert bears.used(case, Stance(1.0, np.zeros((n, 3)), stress, np.full(n, 0.002)))[0] == pytest.approx(3.0)


@solved
def test_a_print_bent_past_its_strength_is_said_to_break():
    long, thick, far = 40.0, 3.0, 8.0
    mesh = meshed(box((0, 0, 0), (long, 6, thick)), size=2.0)
    fast = np.repeat(np.abs(mesh.points[:, :1]) < 1e-6, 3, axis=1)
    way = (0.0, 0.0, -far)
    case = OverloadCase(mesh, fast, (MovedFace(0, (face_at(mesh, 0, 1),), way, free=True),), (Stuff(E, 0.0),))
    root = np.where(mesh.points[:, 0] < thick / 8, 0, -1)
    bears = Bearer(("bar",), (thick,), ((20.0, 2.5, (0.0, 1.0, 0.0), 0.5),), Unreadable(root, [(0, "its held edge")]))
    got = read_push(case, np.array(way), followed(case).value, bears)
    strain = 1.5 * thick * far / long ** 2 * (1 - thick / 8 / long)  # a cantilever's, so near its root
    assert got.used == pytest.approx(2.5 * E * strain / 20, rel=0.08)
    broke = 20 / E * long ** 2 / 1.5 / thick
    assert got.broke and got.doubt[0] == pytest.approx(broke, rel=0.15) and "it breaks there" in got.doubt[1]
