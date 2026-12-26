"""CalculiX, a separate program, as the overload kit asks it, against closed forms. Skipped where it is not installed."""
import shutil
from dataclasses import dataclass

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from aicad.analysis.program import ProgramError
from aicad.kits.overload import ccx_run
from aicad.kits.overload.ccx_run import OFF, OVER, WORKING, OverloadCase, Stuff, followed, overloaded
from aicad.kits.overload.pushing import read_push
from aicad.kits.solid.solid_loads import ForceLoad, MovedFace, PressureLoad
from tests.solid.shapes import box, meshed, model, pulled

pytestmark = pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
E, YIELD = 210000.0, 250.0


def face_at(mesh, axis, end) -> int:
    """The number of the box face whose middle is the furthest (`end` 1) or least (-1) along `axis`."""
    middles = [mesh.points[mesh.tris[mesh.tri_face == f]].reshape(-1, 3).mean(axis=0) for f in range(6)]
    return int(np.argmax([end * m[axis] for m in middles]))


def bar(size, long, wide, deep):
    """A bar along x and its freedoms, the end at x = 0 fast."""
    mesh = meshed(box((0, 0, 0), (long, wide, deep)), size=size)
    return mesh, np.repeat(np.abs(mesh.points[:, :1]) < 1e-6, 3, axis=1)


def elastica(k: float) -> tuple:
    """How far a cantilever's tip comes in and goes down, as shares of its length, under an end load of k·EI/L² that keeps its
    direction: θ'' = -k cos θ, θ(0) = 0, θ'(1) = 0."""
    def end(curve):
        return solve_ivp(lambda s, y: (y[1], -k * np.cos(y[0]), np.cos(y[0]), np.sin(y[0])), (0, 1), (0, curve, 0, 0),
                         rtol=1e-10, atol=1e-12).y[:, -1]
    y = end(brentq(lambda c: end(c)[1], 0, 2 * k))
    return 1 - y[2], y[3]


def test_a_strip_bends_as_the_elastica():
    long, wide, deep, k = 100.0, 5.0, 2.0, 3.0
    mesh, held = bar(2.0, long, wide, deep)
    load = k * E * wide * deep ** 3 / 12 / long ** 2
    case = OverloadCase(mesh, held, (ForceLoad(0, (face_at(mesh, 0, 1),), (0, 0, -load)),), (Stuff(E, 0.0),))
    moved = overloaded(case).value[WORKING].moved[np.abs(mesh.points[:, 0] - long) < 1e-6].mean(axis=0)
    inward, down = elastica(k)
    assert down > 0.6 and -moved[2] / long == pytest.approx(down, rel=0.01)
    assert -moved[0] / long == pytest.approx(inward, rel=0.01)


def test_a_strip_pushed_by_a_distance_takes_the_elastica_s_force():
    """Its end pushed evenly, free to turn and to come in: the force at each distance, and the work done on the way."""
    long, wide, deep, k = 100.0, 5.0, 2.0, 1.5
    mesh, held = bar(3.0, long, wide, deep)
    unit = E * wide * deep ** 3 / 12 / long ** 2
    ks = np.linspace(0, k, 16)
    down = np.array([0.0, *(elastica(x)[1] for x in ks[1:])]) * long
    way = np.array((0, 0, -down[-1]))
    case = OverloadCase(mesh, held, (MovedFace(0, (face_at(mesh, 0, 1),), tuple(way), free=True),), (Stuff(E, 0.0),))
    got = read_push(case, way, followed(case).value)
    assert got.peak == pytest.approx(k * unit, rel=0.02) and got.at == pytest.approx(down[-1])
    assert got.energy * 1000 == pytest.approx(np.trapezoid(ks * unit, down), rel=0.02)
    assert got.doubt is None


def test_a_bar_pulled_past_its_peak_shows_considere_s():
    """A metal that hardens as K strain^n, pulled evenly, carries K ln(1 + e)^n / (1 + e) of its first section stretched by e:
    the most, K n^n e^-n, at e^n - 1, and less from there on, where no force put on it reaches."""
    long, side, strength, n = 30.0, 6.0, 500.0, 0.15
    mesh, _ = bar(4.0, long, side, side)
    held = np.abs(mesh.points) < 1e-6  # each axis stopped on its own plane alone, so that the bar thins as it stretches
    strains = np.concatenate([(0, 0.0005, 0.002, 0.005, 0.01, 0.02), np.linspace(0.04, 0.4, 19)])
    curve = tuple(zip(np.maximum(strength * strains ** n, 100.0), strains))
    way = np.array((0.3 * long, 0, 0))
    case = OverloadCase(mesh, held, (MovedFace(0, (face_at(mesh, 0, 1),), tuple(way), free=True),), (Stuff(E, 0.3, curve),))
    gone = followed(case).value
    got = read_push(case, way, gone)
    assert got.peak == pytest.approx(strength * n ** n * np.exp(-n) * side ** 2, rel=0.01)
    assert got.at == pytest.approx((np.exp(n) - 1) * long, rel=0.1)
    e = 0.3 * gone.shares[gone.shares > 0.2]
    assert gone.force[gone.shares > 0.2, 0] == pytest.approx(strength * np.log(1 + e) ** n / (1 + e) * side ** 2, rel=0.01)


@pytest.mark.parametrize("free", [False, True])
def test_a_face_let_go_springs_back(free):
    """Moved, let go, moved again and further: elastic, so nothing is left of it, and the force is as the distance."""
    mesh, held = bar(5.0, 80.0, 10.0, 12.0)
    by = (0.0, 0.0, -0.2)
    got = overloaded(OverloadCase(mesh, held, (MovedFace(0, (face_at(mesh, 0, 1),), by, free),), (Stuff(E, 0.3),), margin=1.5)).value
    end = np.abs(mesh.points[:, 0] - 80) < 1e-6
    assert np.abs(got[OFF].moved).max() < 1e-5
    assert got[OVER].moved[end, 2].mean() == pytest.approx(1.5 * by[2], rel=0.05 if free else 1e-4)


def test_small_loads_move_a_part_as_the_solid_kit_s_own_solver_does():
    """The same mesh and loads through two solvers: what goes out says what was meant, a pressure and a force alike."""
    mesh, held = bar(5.0, 80.0, 10.0, 12.0)
    loads = (PressureLoad(0, (face_at(mesh, 2, 1),), 0.02), ForceLoad(0, (face_at(mesh, 0, 1),), (3.0, 5.0, -4.0)))
    ours = model(mesh, held, e=E).settle(sum(load.forces(mesh, None) for load in loads)).u
    got = overloaded(OverloadCase(mesh, held, loads, (Stuff(E, 0.3),), margin=2.0)).value
    assert np.abs(got[WORKING].moved - ours).max() < 2e-3 * np.abs(ours).max()
    assert np.abs(got[OVER].moved - 2 * ours).max() < 5e-3 * np.abs(ours).max()


@dataclass(frozen=True)
class Couple:
    """The stresses a bar's cross-section carries once it has yielded down to `core` of its half depth, put on its end."""

    face: int
    core: float
    middle: float

    def forces(self, mesh, density):
        tris = mesh.on(0, (self.face,))
        return pulled(mesh, tris, lambda p, n: YIELD * np.clip((p[..., 2:] - self.middle) / (self.core * self.middle), -1, 1) * n)


def test_a_bar_bent_past_its_yield_stays_bent_by_what_theory_leaves():
    """Pure bending at 1.3 times the moment it first yields at. Plastic beam theory: M/My = (3 - core²)/2, the curvature is
    My's over the core, and what is left of it is what springing back elastically by M leaves."""
    long, deep, over = 100.0, 10.0, 1.3
    mesh, held = bar(3.3, long, 10.0, deep)
    core = (3 - 2 * over) ** 0.5
    got = overloaded(OverloadCase(mesh, held, (Couple(face_at(mesh, 0, 1), core, deep / 2),), (Stuff(E, 0.0, ((YIELD, 0.0),)),))).value
    first = 2 * YIELD / E / deep  # the curvature it yields at
    tip = np.abs(mesh.points[:, 0] - long) < 1e-6
    for stage, curvature in ((WORKING, first / core), (OFF, first * (1 / core - over))):
        assert np.abs(got[stage].moved[tip, 2].mean()) == pytest.approx(curvature * long ** 2 / 2, rel=0.05), stage


def test_a_pulled_bar_gives_way_at_its_yield_and_is_no_answer():
    mesh, held = bar(5.0, 50.0, 10.0, 10.0)
    pull = (ForceLoad(0, (face_at(mesh, 0, 1),), (0.8 * YIELD * 100, 0, 0)),)
    case = OverloadCase(mesh, held, pull, (Stuff(E, 0.3, ((YIELD, 0.0),)),), margin=1.5)
    with pytest.raises(ProgramError, match="short of 1.5") as err:
        overloaded(case)
    assert err.value.code == "program-unsettled"
    assert float(str(err.value).split("stopped at ")[1].split()[0]) == pytest.approx(1 / 0.8, rel=0.05)


def test_a_load_that_went_astray_is_no_answer(monkeypatch):
    """What the holds carry is worked out apart from what CalculiX was told."""
    mesh, held = bar(5.0, 50.0, 10.0, 10.0)
    case = OverloadCase(mesh, held, (PressureLoad(0, (face_at(mesh, 2, 1),), 1.0),), (Stuff(E, 0.3),))
    whole = ccx_run._pressed
    monkeypatch.setattr(ccx_run, "_pressed", lambda c: whole(c)[1:])
    with pytest.raises(ProgramError, match="holds do not carry") as err:
        overloaded(case)
    assert err.value.code == "program-unsettled"


def test_loads_on_a_face_that_meets_a_mirror_are_all_carried():
    """A corner of a block, stopped on each of three planes that way alone: some of the load goes straight into them."""
    mesh, _ = bar(5.0, 10.0, 10.0, 12.0)
    top = (face_at(mesh, 2, 1),)
    held = np.abs(mesh.points) < 1e-6
    for load in (ForceLoad(0, top, (5.0, 0.0, -10.0)), PressureLoad(0, top, 1.0)):
        got = overloaded(OverloadCase(mesh, held, (load,), (Stuff(E, 0.3),)))
        assert got.settled[0].left < 1e-5


def test_a_warm_bar_grows():
    mesh, held = bar(5.0, 50.0, 10.0, 10.0)
    got = overloaded(OverloadCase(mesh, held, (), (Stuff(E, 0.0, rise=100.0, expansion=12e-6),))).value
    end = np.abs(mesh.points[:, 0] - 50) < 1e-6
    assert got[WORKING].moved[end, 0].mean() == pytest.approx(50 * 12e-4, rel=0.03)
    assert np.abs(got[OFF].moved).max() < 1e-6


