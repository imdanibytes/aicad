"""The spatial solver against answers published or worked out elsewhere: a swinging pendulum's elliptic integral, two
problems of the IFToMM multibody benchmark (the Bricard loop, over-constrained; a four-bar that passes a position
where it gains a freedom), Andrews' squeezer (the IVP test set's stiff benchmark, to ten digits) and a six-legged
platform's own geometry."""
import math

import numpy as np
import pytest
from scipy.special import ellipk

from aicad.mechanism.spatial import SpatialBody, SpatialJoint, MotionError, MotionState, SpatialSystem, JointTie, turned

G = 9.81
FLAT = (0.0, 0.0, 0.0)  # no gravity


def frame(z, x=None):
    """Axes as columns, z along `z`."""
    z = np.array(z, float) / np.linalg.norm(z)
    x = np.array(x if x is not None else ([1, 0, 0] if abs(z[0]) < 0.9 else [0, 1, 0]), float)
    x -= z * (x @ z)
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z], axis=1)


def rod(name, mass, length, axis=0, thick=0.0):
    i = np.full(3, mass * (length ** 2 + thick ** 2) / 12)
    i[axis] = mass * thick ** 2 / 6
    return SpatialBody(name, mass, np.diag(np.maximum(i, 1e-9)))


def standing(x):
    x = np.array(x, float)
    return MotionState(x, np.tile(np.eye(3), (len(x), 1, 1)), np.zeros_like(x), np.zeros_like(x))


def hinge(name, a, b, at, axis, s, kind="revolute", **more):
    """A joint at a world point of the state `s`, whose bodies all stand unturned."""
    place = lambda e: np.zeros(3) if e is None else s.x[e]  # noqa: E731
    f = frame(axis)
    return SpatialJoint(name, kind, a, b, np.array(at, float) - place(a), f, np.array(at, float) - place(b), f, **more)


def test_a_pendulum_swings_in_the_time_its_elliptic_integral_gives():
    s = standing([[0.5, 0, 0]])
    system = SpatialSystem([rod("bar", 2.0, 1.0)], [hinge("pin", None, 0, (0, 0, 0), (0, 1, 0), s)], gravity=(0, 0, -G))
    # let go level, a quarter period is K(sin²(45deg)) / w0, w0² = 3g / 2L
    quarter = ellipk(0.5) / math.sqrt(1.5 * G)
    down = system.run(s, quarter).states[-1]
    assert down.x[0] == pytest.approx([0, 0, -0.5], abs=1e-6)
    force = system.solve(down).on_b[0]
    assert force[:3] == pytest.approx([0, 0, 2.0 * G * 2.5], abs=1e-4)  # weight and w² r: 5/2 of the weight


def four_bars(n):
    """The benchmark's `n` loops: `n + 1` upright bars from the ground, `n` across their tops, all 1 m and 1 kg."""
    x = [(i, 0.5, 0) for i in range(n + 1)] + [(i + 0.5, 1, 0) for i in range(n)]
    s = standing(x)
    bodies = [rod(f"up{i}", 1, 1, axis=1) for i in range(n + 1)] + [rod(f"across{i}", 1, 1) for i in range(n)]
    joints = [hinge(f"foot{i}", None, i, (i, 0, 0), (0, 0, 1), s) for i in range(n + 1)]
    for i in range(n):
        joints += [hinge(f"left{i}", i, n + 1 + i, (i, 1, 0), (0, 0, 1), s),
                   hinge(f"right{i}", i + 1, n + 1 + i, (i + 1, 1, 0), (0, 0, 1), s)]
    v = np.array([[0.5, 0, 0]] * (n + 1) + [[1.0, 0, 0]] * n)
    w = np.array([[0, 0, -1.0]] * (n + 1) + [[0, 0, 0.0]] * n)
    return SpatialSystem(bodies, joints, gravity=(0, -G, 0)), MotionState(s.x, s.r, v, w)


@pytest.mark.slow
def test_the_double_four_bar_ends_where_the_published_runs_converge():
    system, s = four_bars(2)
    m = system.mobility(s)
    assert (m.freedoms, m.redundant) == (1, 6)  # each flat loop of hinges says three things twice
    assert system.energy(s) - system.energy(standing(s.x)) == pytest.approx(1.5)
    end = system.run(s, 10.0).states[-1]
    tip = end.x[0] + end.r[0] @ [0, 0.5, 0]
    # its bars all in line twice a turn, where it could leave for another motion. Exudyn's fourBarMechanismIftomm at
    # h = 0.001 and 0.000125 ends at x 0.3284112 and 0.3284574, so 0.328458, as one pendulum of its energy does
    assert tip == pytest.approx([0.328458, 0.9445185, 0], abs=1e-6)
    assert system.energy(end) == pytest.approx(system.energy(s), abs=1e-6)


def bricard():
    p = np.array([(0, 0, 0), (1, 0, 0), (1, -1, 0), (1, -1, 1), (0, -1, 1), (0, 0, 1)], float)
    axes = [(0, 1, 0), (0, 0, 1), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0)]
    s = standing((p[:-1] + p[1:]) / 2)
    bodies = [rod(f"rod{i}", 1, 1, axis=int(np.abs(p[i + 1] - p[i]).argmax())) for i in range(5)]
    ends = [None, 0, 1, 2, 3, 4, None]
    return SpatialSystem(bodies, [hinge(f"pin{i}", ends[i], ends[i + 1], p[i], axes[i], s) for i in range(6)],
                  gravity=(0, -G, 0)), s


@pytest.mark.slow
def test_the_bricard_loop_moves_though_a_count_of_its_joints_says_it_cannot():
    system, s = bricard()
    assert 6 * 5 - 5 * 6 == 0  # Grübler's count
    m = system.mobility(s)
    assert (m.freedoms, m.redundant) == (1, 1)
    assert set(m.repeated) == {f"pin{i}" for i in range(6)}
    run = system.run(s, 10.0)
    e = [system.energy(k) for k in run.states]
    assert max(e) - min(e) < 1e-6
    assert max(abs(system.residual(k, 0.0)).max() for k in run.states) < 1e-10


def test_andrews_squeezer_matches_the_reference_solution():
    # Andrews' squeezer: seven bodies, three loops, a 4530 N/m spring, a crank at about 1,000 rad/s
    m = [.04325, .00365, .02373, .00706, .07050, .00706, .05498]
    inertia = [2.194e-6, 4.410e-7, 5.255e-6, 5.667e-7, 1.169e-5, 5.667e-7, 1.912e-5]
    xa, ya, xb, yb, xc, yc = -.06934, -.00227, -0.03635, .03273, .014, .072
    d, da, e, ea, rr, ra, l0 = 28e-3, 115e-4, 2e-2, 1421e-5, 7e-3, 92e-5, 7785e-5
    sa, sb, sc, sd = 1874e-5, 1043e-5, 18e-3, 2e-2
    ta, tb, u, ua, ub, zf, zt, fa = 2308e-5, 916e-5, 4e-2, 1228e-5, 449e-5, 2e-2, 4e-2, 1421e-5

    def points(q):
        be, th, ga, ph, de, om, ep = q
        c, sn = math.cos, math.sin
        f = np.array([rr * c(be), rr * sn(be)])
        joint = f - d * np.array([c(be + th), sn(be + th)])
        third = np.array([xb + sa * sn(ga) + sb * c(ga), yb - sa * c(ga) + sb * sn(ga)])
        g = np.array([xa + zt * c(de), ya + zt * sn(de)])
        h = np.array([xa + u * sn(ep), ya - u * c(ep)])
        com = [ra * np.array([c(be), sn(be)]), f - da * np.array([c(be + th), sn(be + th)]), third,
               g + (e - ea) * np.array([sn(ph + de), -c(ph + de)]),
               np.array([xa + ta * c(de) - tb * sn(de), ya + ta * sn(de) + tb * c(de)]),
               h + (zf - fa) * np.array([c(om + ep), sn(om + ep)]),
               np.array([xa + ua * sn(ep) - ub * c(ep), ya - ua * c(ep) - ub * sn(ep)])]
        spring = np.array([xb + sd * c(ga) + sc * sn(ga), yb + sd * sn(ga) - sc * c(ga)])
        return np.array(com), f, joint, g, h, spring

    q0 = [-0.0617138900142764496358948458001, 0.0, 0.455279819163070380255912382449,
          0.222668390165885884674473185609, 0.487364979543842550225598953530,
          -0.222668390165885884674473185609, 1.23054744454982119249735015568]
    com, f, joint, g, h, spring = points(q0)
    s = standing([(*p, 0) for p in com])
    hinges = [("O", None, 0, (0, 0)), ("F", 0, 1, f), ("E3", 1, 2, joint), ("E4", 1, 3, joint), ("E6", 1, 5, joint),
              ("B", None, 2, (xb, yb)), ("G", 3, 4, g), ("A5", None, 4, (xa, ya)), ("H", 5, 6, h),
              ("A7", None, 6, (xa, ya))]
    at = np.array([*(spring - com[2]), 0])

    def load(t, state):
        out = np.zeros((7, 6))
        out[0, 5] = 0.033
        arm = state.r[2] @ at
        pull = np.array([xc, yc, 0]) - state.x[2] - arm
        length = np.linalg.norm(pull)
        force = 4530.0 * (length - l0) / length * pull
        out[2, :3], out[2, 3:] = force, np.cross(arm, force)
        return out

    system = SpatialSystem([SpatialBody(str(i), m[i], np.eye(3) * inertia[i]) for i in range(7)],
                    [hinge(name, a, b, (*p, 0), (0, 0, 1), s) for name, a, b, p in hinges], gravity=FLAT, load=load)
    assert system.mobility(s).freedoms == 1
    end = system.run(s, 0.03, rtol=1e-11, atol=1e-13).states[-1]
    want = [15.8107711963, -15.7563710598, 0.0408222401, -0.5347301163, 0.5244099659, 0.5347301163, 1.0480807410]
    assert end.x[:, :2] == pytest.approx(points(want)[0], abs=1e-10)


def platform(drives=None):
    """A six-legged platform: each leg a cylinder on a universal joint and a rod on a spherical one."""
    base, top = [], []
    for i in range(6):
        a = math.radians(60 * (i // 2) * 2 + (12 if i % 2 else -12))
        b = math.radians(60 * ((i + 1) // 2 * 2 - 1) + (12 if i % 2 == 0 else -12))
        base.append((0.5 * math.cos(a), 0.5 * math.sin(a), 0))
        top.append((0.3 * math.cos(b), 0.3 * math.sin(b), 0.6))
    base, top = np.array(base), np.array(top)
    along = top - base
    length = np.linalg.norm(along, axis=1)
    along /= length[:, None]
    x = np.concatenate([[[0, 0, 0.62]], base + 0.15 * along, top - 0.15 * along])
    axes = np.array([frame(a) for a in along])
    s = MotionState(x, np.concatenate([[np.eye(3)], axes, axes]), np.zeros_like(x), np.zeros_like(x))
    slim = np.diag([4e-3, 4e-3, 2e-4])
    bodies = [SpatialBody("plate", 20.0, np.diag([0.5, 0.5, 0.9])), *(SpatialBody(f"cylinder{i}", 1.5, slim) for i in range(6)),
              *(SpatialBody(f"rod{i}", 0.8, slim) for i in range(6))]
    joints, eye = [], np.eye(3)
    for i in range(6):
        joints += [
            SpatialJoint(f"foot{i}", "universal", None, 1 + i, base[i], axes[i], np.array([0, 0, -0.15]), eye),
            SpatialJoint(f"leg{i}", "prismatic", 1 + i, 7 + i, np.array([0, 0, -0.15]), eye, np.array([0, 0, 0.15]), eye,
                  drive=None if drives is None else drives(i, base[i], top[i])),
            SpatialJoint(f"ball{i}", "spherical", 7 + i, 0, np.array([0, 0, 0.15]), eye, top[i] - x[0], eye)]
    return SpatialSystem(bodies, joints), s, base, top


def test_a_six_legged_platform_has_six_freedoms_and_its_drives_take_them_all():
    system, s, *_ = platform()
    m = system.mobility(s)
    assert (m.freedoms, m.redundant, m.repeated) == (6, 0, ())
    held, s, *_ = platform(lambda i, a, b: lambda t: (np.linalg.norm(b - a), 0, 0))
    assert held.mobility(s).freedoms == 0
    # at rest the legs' forces carry the whole weight
    forces = held.solve(held.assemble(s))
    feet = [i for i, j in enumerate(held.joints) if j.kind == "universal"]
    assert forces.on_b[feet, :3].sum(0) == pytest.approx([0, 0, held.mass.sum() * 9.80665], abs=1e-6)


def test_driven_legs_move_the_platform_as_the_geometry_says_and_do_the_work_it_takes():
    def pose(t):  # heave, sway and a turn together
        return (np.array([0.05 * math.sin(3 * t), 0.03 * (1 - math.cos(4 * t)), 0.04 * math.sin(5 * t)]),
                turned(np.array([0.1 * math.sin(4 * t), 0.08 * math.sin(3 * t), 0.2 * math.sin(2 * t)])))

    centre = np.array([0, 0, 0.62])

    def drives(i, a, b):
        def length(t):
            move, turn = pose(t)
            return np.linalg.norm(centre + move + turn @ (b - centre) - a)

        def drive(t, h=1e-4):
            lo, at, hi = length(t - h), length(t), length(t + h)
            return at, (hi - lo) / (2 * h), (hi - 2 * at + lo) / h ** 2
        return drive

    system, s, *_ = platform(drives)
    legs = [i for i, j in enumerate(system.joints) if j.kind == "prismatic"]

    def power(t, s):
        _, on_b = system._blocks(s)
        out = 0.0
        push = system.solve(s, t).drives
        for i in legs:
            out += push[system.joints[i].name] * system.joints[i].drive(t)[1]
        return out

    times = np.linspace(0, 0.6, 61)
    work, energy = [], []
    for t in times:
        s = system.assemble(s, t)
        move, turn = pose(t)
        assert s.x[0] == pytest.approx(centre + move, abs=1e-9)
        assert s.r[0] == pytest.approx(turn, abs=1e-9)
        work.append(power(t, s))
        energy.append(system.energy(s))
    h = times[1]
    total = h / 3 * (work[0] + 4 * sum(work[1:-1:2]) + 2 * sum(work[2:-1:2]) + work[-1])  # Simpson's
    assert total == pytest.approx(energy[-1] - energy[0], rel=1e-4)


def test_a_tie_holds_two_turns_at_their_ratio():
    s = standing([[0, 0, 0], [1, 0, 0]])
    bodies = [SpatialBody("small", 1, np.eye(3) * 0.01), SpatialBody("large", 4, np.eye(3) * 0.16)]
    joints = [hinge("a", None, 0, (0, 0, 0), (0, 0, 1), s), hinge("b", None, 1, (1, 0, 0), (0, 0, 1), s)]

    def load(t, state):
        out = np.zeros((2, 6))
        out[0, 5] = 0.05
        return out

    system = SpatialSystem(bodies, joints, ties=[JointTie(1, 0, -0.25)], load=load)
    assert system.mobility(s).freedoms == 1
    run = system.run(s, 4.0)
    small, large = system.coordinates(run.states[-1], np.array([20.0, -5.0]))
    assert small > 3 * 2 * math.pi
    assert small == pytest.approx(0.5 * 0.05 / (0.01 + 0.16 / 16) * 16, rel=1e-6)
    assert large == pytest.approx(-small / 4, rel=1e-9)


def test_joints_that_cannot_close_are_refused_by_name():
    s = standing([[0.5, 0, 0]])
    joints = [hinge("left", None, 0, (0, 0, 0), (0, 1, 0), s),
              SpatialJoint("right", "spherical", None, 0, np.array([1.5, 0, 0]), np.eye(3), np.array([0.5, 0, 0]), np.eye(3))]
    with pytest.raises(MotionError, match="cannot be closed: (left|right)"):
        SpatialSystem([rod("bar", 1, 1)], joints).assemble(s)
    with pytest.raises(MotionError, match="no single coordinate"):
        SpatialSystem([rod("bar", 1, 1)], [hinge("x", None, 0, (0, 0, 0), (0, 1, 0), s, "spherical", drive=lambda t: (0, 0, 0))])


def test_the_work_of_a_solve_grows_with_the_bodies_not_their_square():
    system, s = four_bars(40)
    a = system.jacobian(s)
    assert a.nnz <= 40 * a.shape[0] and system.n == 81
    assert system.mobility(s).freedoms == 1
