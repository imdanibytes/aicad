"""The solid solver against answers that are known: closed forms, and NAFEMS's published benchmarks (LE10, LE11, FV52:
"The Standard NAFEMS Benchmarks", TNSB rev. 3, 1990). Each bound is the accuracy a mesh this size should have."""
import math

import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Ax2, gp_Circ, gp_Dir, gp_Elips, gp_Pnt, gp_Vec

from aicad.kits.solid.joints import pair
from aicad.kits.solid.elements import NotSolved
from aicad.kits.solid.solid_statics import at_gauss, thermal_strain
from tests.solid.shapes import box, face, line, meshed, model, on, pulled, solid, stress_at

E, NU = 210000.0, 0.3
UP = gp_Dir(0, 0, 1)


def near(axis, value, tol=1e-6):
    return lambda p: np.abs(p[:, axis] - value) < tol


def held_planes(mesh, **planes):
    """Freedoms held on planes: x=0 holds the x of every node at x 0."""
    held = np.zeros((len(mesh.points), 3), bool)
    for name, value in planes.items():
        axis = "xyz".index(name)
        held[near(axis, value)(mesh.points), axis] = True
    return held


def prism(profile, up):
    return solid(BRepPrimAPI_MakePrism(profile, gp_Vec(0, 0, up)).Shape())


def test_a_uniform_pull_is_exact_on_any_mesh():
    mesh = meshed(box((0, 0, 0), (30, 20, 10)), size=7)
    state = model(mesh, held_planes(mesh, x=0, y=0, z=0)).settle(pulled(mesh, on(mesh, near(0, 30)), (100, 0, 0)))
    assert np.abs(state.stress - [100, 0, 0, 0, 0, 0]).max() < 1e-4
    assert state.u[:, 0].max() == pytest.approx(100 / E * 30, rel=1e-6)


def test_a_pressed_tube_is_lame_s():
    a, b, p = 20.0, 40.0, 100.0

    def arc(r, one, two):
        circle = gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), UP), r)
        return BRepBuilderAPI_MakeEdge(circle, gp_Pnt(*one), gp_Pnt(*two)).Edge()

    quarter = face(line((a, 0, 0), (b, 0, 0)), arc(b, (b, 0, 0), (0, b, 0)), line((0, b, 0), (0, a, 0)),
                   arc(a, (a, 0, 0), (0, a, 0)))
    mesh = meshed(prism(quarter, 8.0), size=4)
    bore = on(mesh, lambda q: np.abs(np.hypot(q[:, 0], q[:, 1]) - a) < 1e-3)
    held = held_planes(mesh, x=0, y=0, z=0)
    state = model(mesh, held).settle(pulled(mesh, bore, lambda _, n: -p * n))
    hoop = p * (a * a + b * b) / (b * b - a * a)
    s = stress_at(mesh, state, (a, 0, 0))
    assert s[1] == pytest.approx(hoop, rel=0.02)
    assert s[0] == pytest.approx(-p, rel=0.03)


def test_nafems_le10_thick_plate():
    """An elliptic plate 0.6m thick under 1MPa: σyy at D, the hole's edge on top, is -5.38MPa."""
    def arc(a, b, one, two):
        if a > b:
            ellipse = gp_Elips(gp_Ax2(gp_Pnt(0, 0, 0), UP), a, b)
        return BRepBuilderAPI_MakeEdge(ellipse, gp_Pnt(*one), gp_Pnt(*two)).Edge()

    def slab(z):
        profile = face(line((2000, 0, 0), (3250, 0, 0)), arc(3250, 2750, (3250, 0, 0), (0, 2750, 0)),
                       line((0, 2750, 0), (0, 1000, 0)), arc(2000, 1000, (2000, 0, 0), (0, 1000, 0)))
        from OCP.TopLoc import TopLoc_Location
        from OCP.gp import gp_Trsf
        t = gp_Trsf()
        t.SetTranslation(gp_Vec(0, 0, z))
        return BRepPrimAPI_MakePrism(profile.Moved(TopLoc_Location(t)), gp_Vec(0, 0, 300)).Shape()

    mesh = meshed(solid(BRepAlgoAPI_Fuse(slab(0), slab(300)).Shape()), size=200, points=[(2000, 0, 600, 50)])
    held = held_planes(mesh, x=0, y=0)
    outer = np.abs((mesh.points[:, 0] / 3250) ** 2 + (mesh.points[:, 1] / 2750) ** 2 - 1) < 1e-4
    held[outer, :2] = True
    held[outer & (np.abs(mesh.points[:, 2] - 300) < 1e-3), 2] = True
    state = model(mesh, held).settle(pulled(mesh, on(mesh, near(2, 600)), (0, 0, -1)))
    assert stress_at(mesh, state, (2000, 0, 600))[1] == pytest.approx(-5.38, rel=0.02)


def test_nafems_le11_heat():
    """A cylinder, taper and sphere at T = r + z (m, °C), both ends held along z: σzz at A is -105MPa."""
    axis, across = gp_Ax1(gp_Pnt(0, 0, 0), UP), gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, -1, 0))

    def arc(r, one, two):
        return BRepBuilderAPI_MakeEdge(gp_Circ(across, r), gp_Pnt(*one), gp_Pnt(*two)).Edge()

    c, inner = 1400 * math.cos(math.pi / 6), 1000 * math.sqrt(0.5)
    profile = face(line((1000, 0, 0), (1400, 0, 0)), arc(1400, (1400, 0, 0), (c, 0, 700)),
                   line((c, 0, 700), (1000, 0, 1390)), line((1000, 0, 1390), (1000, 0, 1790)),
                   line((1000, 0, 1790), (inner, 0, 1790)), line((inner, 0, 1790), (inner, 0, inner)),
                   arc(1000, (1000, 0, 0), (inner, 0, inner)))
    mesh = meshed(solid(BRepPrimAPI_MakeRevol(profile, axis, math.pi / 2).Shape()), size=90)
    held = held_planes(mesh, x=0, y=0, z=0) | held_planes(mesh, z=1790)
    m = model(mesh, held)
    rise = (np.hypot(mesh.points[:, 0], mesh.points[:, 1]) + mesh.points[:, 2]) / 1000
    given = thermal_strain(np.full(len(mesh.tets), 2.3e-4), at_gauss(mesh, rise))
    state = m.settle(np.zeros_like(mesh.points), given)
    assert stress_at(mesh, state, (1000, 0, 0))[2] == pytest.approx(-105.0, rel=0.03)


def test_nafems_fv52_plate_vibrates():
    """A 10 by 10 by 1m plate resting on its lower edges, free to slide: its modes 4 to 10 (after three slides)."""
    mesh = meshed(box((0, 0, 0), (10000, 10000, 1000)), size=1000)
    x, y, z = mesh.points.T
    held = np.zeros((len(x), 3), bool)
    held[(z < 1e-6) & ((x < 1e-6) | (x > 9999.99) | (y < 1e-6) | (y > 9999.99)), 2] = True
    hz, _ = model(mesh, held, e=200000.0, density=8000e-12).modes(7)
    # thick-plate theory's; solid elements come out up to 4% under it, NAFEMS's own solid meshes too
    assert hz == pytest.approx([45.897, 109.44, 109.44, 167.89, 193.59, 206.19, 206.19], rel=0.04)


def test_a_free_bar_rings_at_its_own_note():
    """Held by nothing: the six rigid movements are left out and the first bending mode is the beam's."""
    length, b, h, rho = 200.0, 12.0, 8.0, 7.85e-9
    mesh = meshed(box((0, 0, 0), (length, b, h)), size=5)
    hz, _ = model(mesh, np.zeros_like(mesh.points, bool)).modes(2)
    beam = [4.73004 ** 2 / (2 * math.pi) * math.sqrt(E * w * d ** 3 / 12 / (rho * w * d * length ** 4))
            for w, d in ((b, h), (h, b))]
    assert hz == pytest.approx(beam, rel=0.015)


def test_a_strut_buckles_at_euler_s_load():
    length = 200.0
    mesh = meshed(box((0, 0, 0), (length, 12, 8)), size=5)
    held = np.repeat(near(0, 0)(mesh.points)[:, None], 3, axis=1)
    m = model(mesh, held)
    state = m.settle(pulled(mesh, on(mesh, near(0, length)), (-1, 0, 0)))
    factor, _ = m.buckling(state)
    assert factor[0] * 96 == pytest.approx(math.pi ** 2 * E * 12 * 8 ** 3 / 12 / (4 * length ** 2), rel=0.01)


def test_a_strut_held_by_nothing_buckles_at_euler_s_load_between_its_ends():
    """Pressed at both ends alike, as a pin would: its rigid movements are left out and it bows as if pinned."""
    length = 200.0
    mesh = meshed(box((0, 0, 0), (length, 12, 8)), size=5)
    m = model(mesh, np.zeros_like(mesh.points, bool))
    state = m.settle(pulled(mesh, on(mesh, near(0, length)), (-1, 0, 0)) + pulled(mesh, on(mesh, near(0, 0)), (1, 0, 0)))
    factor, _ = m.buckling(state)
    assert factor[0] * 96 == pytest.approx(math.pi ** 2 * E * 12 * 8 ** 3 / 12 / length ** 2, rel=0.02)


def test_a_pull_never_buckles():
    mesh = meshed(box((0, 0, 0), (100, 12, 8)), size=6)
    m = model(mesh, np.repeat(near(0, 0)(mesh.points)[:, None], 3, axis=1))
    factor, _ = m.buckling(m.settle(pulled(mesh, on(mesh, near(0, 100)), (100, 0, 0))))
    euler = math.pi ** 2 * E * 12 * 8 ** 3 / 12 / (4 * 100 ** 2) / 9600
    assert factor[0] > 5 * euler


def test_hertz_ball_on_a_flat():
    """A quarter ball pressed on a block without friction: the peak pressure, and none lost on the way."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere

    r, force = 10.0, 500.0
    star = E / (1 - NU ** 2) / 2
    peak = (6 * force * star ** 2 / (math.pi ** 3 * r ** 2)) ** (1 / 3)
    a = (3 * force * r / (4 * star)) ** (1 / 3)
    ball = solid(BRepPrimAPI_MakeSphere(gp_Ax2(gp_Pnt(0, 0, r), UP), r, -math.pi / 2, 0.0, math.pi / 2).Shape())
    fine = [(a * i / 4, a * j / 4, 0.0, a / 6) for i in range(5) for j in range(5)]
    mesh = meshed(ball, box((0, 0, -8), (8, 8, 0)), size=2.5, points=fine)
    ours, theirs = np.flatnonzero(mesh.tri_body == 0), np.flatnonzero(mesh.tri_body == 1)
    under = ours[mesh.points[mesh.tris[ours]][:, :, 2].max(axis=1) < 0.2]
    top = theirs[mesh.points[mesh.tris[theirs]][:, :, 2].min(axis=1) > -1e-9]
    touch = pair(mesh, under, top, reach=0.2, modulus=E)
    held = held_planes(mesh, x=0, y=0, z=-8)
    m = model(mesh, held, meetings=[touch])
    state = m.settle(pulled(mesh, on(mesh, near(2, r)), (0, 0, -force / 4 / (math.pi * r * r / 4))))
    assert -touch.carried()[2] == pytest.approx(-force / 4, rel=1e-3)
    middle = np.hypot(touch.points[:, 0], touch.points[:, 1]) < a / 3
    assert touch.push[middle].mean() == pytest.approx(peak * 0.97, rel=0.05)
    assert state.overlap < 0.01 * float(np.abs(state.u).max())


@pytest.mark.parametrize("share, slides", [(0.5, False), (1.5, True)])
def test_friction_holds_up_to_coulomb_s_limit(share, slides):
    """A block pressed on another at 20MPa with μ 0.2, pushed sideways at a share of what friction can hold."""
    mesh = meshed(box((0, 0, 0), (20, 20, 10)), box((3, 3, 10), (17, 17, 16)), size=5)
    touch = pair(mesh, np.flatnonzero(mesh.tri_body == 1), np.flatnonzero(mesh.tri_body == 0), reach=0.01, modulus=E,
                 mu=0.2)
    held = np.repeat(near(2, 0)(mesh.points)[:, None], 3, axis=1)
    m = model(mesh, held, meetings=[touch])
    # sideways at the joint's own height, so nothing tips
    force = pulled(mesh, on(mesh, near(2, 16)), (0, 0, -20))
    side = on(mesh, lambda p: np.abs(p[:, 0] - 3) < 1e-6)
    force += pulled(mesh, side, lambda _, n: np.array([1.0, 0, 0]) * np.ones_like(n)) * (share * 0.2 * 20 * 196 / 84)
    if slides:
        with pytest.raises(NotSolved):
            m.settle(force)
    else:
        m.settle(force)
        assert touch.carried()[0] == pytest.approx(-share * 0.2 * 20 * 196, rel=1e-3)
