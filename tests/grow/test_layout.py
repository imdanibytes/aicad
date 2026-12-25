"""The grown body's layout (grown bodies plan T1, `aicad.kits.grown.kernel.layout`): least-volume trusses against closed forms,
the main bearing cap probe, keeps, sizing, member adding and the errors."""
import math
import re

import numpy as np
import pytest
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowError
from aicad.kits.grown.kernel import layout as grow_layout
from aicad.kits.grown.kernel.layout import layout


def rules(**kw) -> GrowRules:
    base = {"min_member": 1e-3, "min_gap": 0.0, "inside_r": 0.0, "outside_r": 0.0, "tension": 100.0,
            "compression": 100.0, "modulus": 1e12}
    return GrowRules(**{**base, **kw})


def rect(u0, v0, u1, v1):
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


def circle(r, n, c=(0.0, 0.0)):
    return tuple((c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n))


TWO_BAR = Brief2D(space=(rect(-20, -5, 20, 15),), keep=(), avoid=(), cases=((((0, 0), (0, -1000)),),),
                  supports=(((-10, 10), "uv"), ((10, 10), "uv")), thickness=1.0, margin=1.0)


def test_the_two_bar_truss_is_exact():
    """A load hung from two pins at 45deg: both bars in tension. By Maxwell's theorem an all-tension truss is the least
    volume one (sum T L - sum C L is fixed by the loads, so V sigma >= sum T L), here 2 P L / sigma = 200 mm^3. Exact to the forces' rounding step (`DIGITS` digits of the load: 1e-5 N here)."""
    out = layout(TWO_BAR, rules(), spacing=2.5)
    assert out.volume == pytest.approx(200.0, rel=1e-8)
    assert len(out.members) == 2
    for m in out.members:
        assert m.force == pytest.approx(1000 / math.sqrt(2), rel=1e-8)
        assert m.width == pytest.approx(1000 / math.sqrt(2) / 100, rel=1e-8)
        assert (0.0, 0.0) in (m.a, m.b)
    assert out.residual < 1e-8 * 1000
    assert out.envelope_volume == pytest.approx(40 * 20)


def test_every_case_is_carried_by_one_set_of_areas():
    """Two cases on the same two-bar: hung (both bars in tension) and pushed sideways (one in tension, one in
    compression, each P / sqrt 2). Each case alone needs at least 200 (the first by Maxwell), and the two bars carry
    both with the same areas, so the joint optimum is exactly 200."""
    brief = Brief2D(space=TWO_BAR.space, keep=(), avoid=(), supports=TWO_BAR.supports, thickness=1.0, margin=1.0,
                    cases=((((0, 0), (0, -1000)),), (((0, 0), (1000, 0)),)))
    out = layout(brief, rules(), spacing=5.0)
    assert out.volume == pytest.approx(200.0, rel=1e-6)
    assert len(out.members) == 2
    assert out.residual < 1e-6 * 1000
    for m in out.members:
        assert len(m.forces) == 2
        assert max(abs(f) for f in m.forces) == pytest.approx(1000 / math.sqrt(2), rel=1e-6)


def test_a_load_parallel_to_a_straight_support():
    """A load P parallel to a fixed wall at distance L (equal allowables): Michell's optimum is the two-bar at 45deg,
    V = 2 P L / sigma. The bound: the virtual displacement w = (0, 2u / sigma) has principal strains +-1/sigma at
    45deg, vanishes on the wall and does work 2 P L / sigma (Michell 1904; Hemp, Optimum Structures, 1973, ch. 4)."""
    wall = tuple(((0.0, v), "uv") for v in range(-20, 21, 5))
    brief = Brief2D(space=(rect(0, -20, 20, 20),), keep=(), avoid=(), cases=((((20, 0), (0, -500)),),),
                    supports=wall, thickness=2.0, margin=1.0)
    out = layout(brief, rules(), spacing=5.0)
    assert out.volume == pytest.approx(2 * 500 * 20 / 100, rel=1e-6)


def test_michell_s_cantilever_on_a_circle_converges():
    """Michell's cantilever: a load P square to the radius at distance L from the centre of a fixed circle of radius
    r (equal allowables sigma). The virtual rotation field of the torque wheel below, w_theta = 2 rho ln(rho / r) /
    sigma, has principal strains +-1/sigma along the 45deg log-spirals and vanishes on the circle, so every truss
    carrying the load needs V >= P w_theta(L) = 2 P L ln(L / r) / sigma (the virtual work bound, Michell 1904;
    Hemp, Optimum Structures, 1973, ch. 4). Michell's cantilever on a circle is a net of those spirals, so the bound
    should be its volume; the test does not rest on that closed form (its derivation is not repeated here) but is a
    refinement study, as the review asked where no exact form is proved: the space a disk of radius 36 round the
    r = 10 circle (room for the spiral fan, which spans +-ln 3 rad), the layout above the bound at every spacing, the
    gap closing as the ground structure refines (measured: 4.0%, 2.5%, 1.6% at 4, 3 and 2mm; 1.3% at 1.5mm, not run
    here) and within the spec's 2% at 2mm."""
    r, L, P = 10.0, 30.0, 100.0
    inner = circle(r, 48)
    brief = Brief2D(space=(circle(36.0, 96), inner), keep=(), avoid=(), cases=((((L, 0.0), (0.0, -P)),),),
                    supports=tuple((p, "uv") for p in inner), thickness=1.0, margin=1.0)
    bound = 2 * P * L * math.log(L / r)
    gaps = [layout(brief, rules(tension=1.0, compression=1.0), spacing=h).volume / bound - 1 for h in (4.0, 3.0, 2.0)]
    assert all(g >= -1e-9 for g in gaps)
    assert gaps[0] > gaps[1] > gaps[2]
    assert gaps[2] < 0.02


def test_michell_s_torque_wheel_within_a_few_percent():
    """Michell's torque problem (Michell 1904, "The limits of economy of material in frame-structures", Phil. Mag. 8,
    589-597; Hemp 1973 §4.4): a moment M carried from a circle of radius R to a fixed concentric circle of radius r,
    equal allowables sigma, has least volume 2 M ln(R / r) / sigma (the virtual rotation w_theta = 2 rho ln(rho / r) /
    sigma has shear strain 1 / sigma everywhere, so this is a lower bound for any truss too). Here M is 16 tangential
    point loads on R = 30 around r = 10; the ground structure lands within 4% above the bound (2.5% at 3mm spacing,
    1.6% at 2mm)."""
    r, R, n, F = 10.0, 30.0, 16, 100.0
    inner = circle(r, 48)
    loads = tuple(((R * math.cos(2 * math.pi * k / n), R * math.sin(2 * math.pi * k / n)),
                   (-F * math.sin(2 * math.pi * k / n), F * math.cos(2 * math.pi * k / n))) for k in range(n))
    brief = Brief2D(space=(circle(R, 4 * n), inner), keep=(), avoid=(), cases=(loads,),
                    supports=tuple((p, "uv") for p in inner), thickness=1.0, margin=1.0)
    out = layout(brief, rules(tension=1.0, compression=1.0), spacing=4.0)
    exact = 2 * n * F * R * math.log(R / r)
    assert exact <= out.volume <= 1.04 * exact
    assert out.residual < 1e-6 * F


def bearing_cap(sign=1.0, bolts="uv", registers=("u", "u")) -> Brief2D:
    """The main bearing cap probe: a 96 x 40 section below the joint face, the R30 bore avoided, 20.3kN spread
    cosine-wise over the lower half of the bore (13 points), downward (pressing the cap away from the block) for
    sign 1. Held by default as a simplification: the bolts at (+-38, -2) fixed both ways ("uv", as if fitted bolts
    or dowels took shear) and the register sides at (+-48, -20) held both ways along u (as if they could pull as well
    as push). `bolts` and `registers` override that; the honest cap (bolts in clearance holes "v", registers contacts
    pushing inward "u+" and "u-") is `test_the_cap_held_honestly`'s."""
    phis = [math.radians(-90 + 15 * k) for k in range(13)]
    k = 20300 / sum(math.cos(p) ** 2 for p in phis)
    loads = tuple(((30 * math.sin(p), -30 * math.cos(p)),
                   (sign * k * math.cos(p) * math.sin(p), -sign * k * math.cos(p) ** 2)) for p in phis)
    return Brief2D(space=(rect(-48, -40, 48, 0),), keep=(), avoid=(circle(30, 96),), cases=(loads,),
                   supports=(((-38, -2), bolts), ((38, -2), bolts), ((-48, -20), registers[0]),
                             ((48, -20), registers[1])),
                   thickness=20.0, margin=3.0)


IRON = GrowRules(min_member=6.0, min_gap=6.0, inside_r=3.0, outside_r=3.0, tension=250.0, compression=800.0,
                 modulus=110_000.0)


def drawn_volume(out, brief) -> float:
    """The members drawn as flat-ended strips of their widths, unioned and clipped to the space minus avoid."""
    space = Polygon(brief.space[0]).difference(Polygon(brief.avoid[0]))
    strips = [LineString([m.a, m.b]).buffer(m.width / 2, cap_style="flat") for m in out.members]
    return unary_union(strips).intersection(space).area * brief.thickness


def bolt_lift(out, brief) -> float:
    """The vertical force the members bring to the two bolts."""
    total = 0.0
    bolts = [p for p, _ in brief.supports[:2]]
    for m in out.members:
        for end, other in ((m.a, m.b), (m.b, m.a)):
            if end in bolts:
                d = (other[0] - end[0], other[1] - end[1])
                total += m.force * d[1] / math.hypot(*d)
    return total


def test_the_main_bearing_cap_probe():
    """The probe's brief, laid out as grey iron. Pressed away from the block, the cap hangs from its bolts: a tension
    sling around the bore to each bolt, braced by compression members, the registers taking the sling's spread. The
    members' summed volume (every one at least 6mm wide) sits under the envelope; drawn as strips and unioned, as the
    form will draw them, it is well under."""
    brief = bearing_cap()
    out = layout(brief, IRON)
    assert out.residual < 1e-6 * 20300
    assert bolt_lift(out, brief) == pytest.approx(-20300, rel=1e-6)   # members pull the bolts down by the load
    assert out.volume < out.envelope_volume
    assert drawn_volume(out, brief) < 0.6 * out.envelope_volume
    assert all(m.width >= 6.0 for m in out.members)
    at_bolt = [m for m in out.members if (-38.0, -2.0) in (m.a, m.b)]
    assert max(at_bolt, key=lambda m: abs(m.force)).force > 0   # the sling's end: tension


def test_the_cap_pressed_toward_the_block_makes_compression_arches():
    """The probe's own sign (the bore pressed toward the block): the same paths flip to compression, arches from the
    bore to the bolts, which compression-strong iron carries in less material than the tension sling."""
    up, down = layout(bearing_cap(-1.0), IRON), layout(bearing_cap(1.0), IRON)
    assert bolt_lift(up, bearing_cap(-1.0)) == pytest.approx(20300, rel=1e-6)
    at_bolt = [m for m in up.members if (38.0, -2.0) in (m.a, m.b)]
    assert max(at_bolt, key=lambda m: abs(m.force)).force < 0
    plain = rules(tension=250.0, compression=800.0)
    arch, sling = (layout(bearing_cap(s), plain, spacing=6.0) for s in (-1.0, 1.0))
    assert arch.volume < sling.volume
    assert up.residual < 1e-6 * 20300 and down.residual < 1e-6 * 20300


def test_a_keep_is_rigid_and_members_stop_at_it():
    """A load inside a keep square goes to the keep's boundary: no member enters the keep, and the keep's rigid body
    carries the load's moment."""
    keep = rect(-5, -5, 5, 5)
    brief = Brief2D(space=(rect(-30, -20, 30, 20),), keep=(keep,), avoid=(), cases=((((0, 0), (0, -800)),),),
                    supports=(((-30, 10), "uv"), ((30, 10), "uv"), ((-30, -10), "uv"), ((30, -10), "uv")),
                    thickness=5.0, margin=2.0)
    out = layout(brief, rules(), spacing=5.0)
    assert out.members
    inner = Polygon(keep).buffer(-1e-6)
    assert all(not LineString([m.a, m.b]).intersects(inner) for m in out.members)
    assert out.residual < 1e-6 * 800


def test_sizes_and_buckling():
    """A single strut: its width is its force over the compression allowable / margin, then widened for buckling as a
    pin-ended strip, then snapped up to the next size."""
    brief = Brief2D(space=(rect(0, -2, 100, 2),), keep=(), avoid=(), cases=((((100, 0), (-4000, 0)),),),
                    supports=(((0, 0), "uv"), ((100, 0), "v")), thickness=4.0, margin=2.0)
    soft = rules(compression=200.0, modulus=70_000.0)
    out = layout(brief, soft, spacing=25.0)
    (m,) = out.members
    assert m.force == pytest.approx(-4000)
    need = 12 * 2 * 4000 * 100 ** 2 / (math.pi ** 2 * 70_000)     # E I >= margin P L^2 / pi^2, I = w t^3 / 12
    assert m.width == pytest.approx(need / 4 ** 3)
    assert m.width > 4000 / (200 / 2) / 4                            # buckling governs over strength
    sized = layout(brief, rules(compression=200.0, modulus=70_000.0, sizes=(10.0, 20.0, 30.0, 40.0)), spacing=25.0)
    assert sized.members[0].width == 30.0
    stiff = layout(brief, rules(compression=200.0), spacing=25.0)
    assert stiff.members[0].width == pytest.approx(4000 / 100 / 4)


def test_member_adding_finds_the_direct_optimum(monkeypatch):
    """Member adding (Gilbert and Tyas 2003) ends at the optimum over every candidate, to its tolerance."""
    brief = Brief2D(space=(rect(0, -15, 30, 15),), keep=(), avoid=(circle(4, 24, (15, 0)),),
                    cases=((((30, 0), (0, -100)),),), supports=(((0, -15), "uv"), ((0, 15), "uv")),
                    thickness=1.0, margin=1.0)
    direct = layout(brief, rules(), spacing=3.0)
    monkeypatch.setattr(grow_layout, "DIRECT_LIMIT", 50)
    adding = layout(brief, rules(), spacing=3.0)
    assert adding.volume == pytest.approx(direct.volume, rel=2 * grow_layout.ADD_TOL)


def test_a_load_nothing_can_carry_is_named():
    brief = Brief2D(space=(rect(0, 0, 20, 20),), keep=(), avoid=(), cases=((((10, 10), (0, -100)),),),
                    supports=(((0, 10), "uv"), ((20, 10), "uv")), thickness=1.0, margin=1.0)
    with pytest.raises(ValueError, match=r"\(10, 10\)"):
        layout(brief, rules(directions=(0.0,)), spacing=5.0)
    outside = Brief2D(space=brief.space, keep=(), avoid=(), cases=((((30, 10), (0, -100)),),),
                      supports=brief.supports, thickness=1.0, margin=1.0)
    with pytest.raises(ValueError, match=r"\(30, 10\)"):
        layout(outside, rules(), spacing=5.0)


def test_the_same_brief_gives_the_same_layout():
    assert layout(bearing_cap(), IRON) == layout(bearing_cap(), IRON)


# --- review fixes -------------------------------------------------------------------------------------------------


def hung(fixes) -> Brief2D:
    """The two-bar's load hung from two supports both held as `fixes`."""
    return Brief2D(space=TWO_BAR.space, keep=(), avoid=(), cases=TWO_BAR.cases,
                   supports=(((-10, 10), fixes), ((10, 10), fixes)), thickness=1.0, margin=1.0)


def test_one_sided_supports_only_push():
    """A signed contact takes a reaction only the way its sign names. Hung from above, the supports pull the body up
    (+v): seats that push +v carry it as the pins do (200 mm^3, the reactions +500 N each); seats that push -v
    cannot, and the brief is refused naming the load."""
    pins, seats = layout(hung("uv"), rules(), spacing=2.5), layout(hung("uv+"), rules(), spacing=2.5)
    assert seats.volume == pytest.approx(pins.volume, rel=1e-9) == pytest.approx(200.0, rel=1e-8)
    for (ru, rv), in seats.reactions:
        assert rv == pytest.approx(500.0, rel=1e-9)
    assert pins.reactions[0][0][0] == pytest.approx(-500.0, rel=1e-9)   # the left pin pulls the body left
    with pytest.raises(GrowError, match=r"\(0, 0\).*one-sided"):
        layout(hung("uv-"), rules(), spacing=2.5)


@pytest.mark.parametrize("fixes", ["x", "vu", "u+-", "", "uu", "U"])
def test_an_unknown_fixes_string_is_named(fixes):
    with pytest.raises(GrowError, match=re.escape(repr(fixes))):
        layout(hung(fixes), rules(), spacing=2.5)


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_the_cap_held_honestly(sign):
    """The cap as it is held: the bolts pass through clearance holes, so they take only their axial load ("v": a
    clearance hole takes no shear), and the register sides are faces of the block's register that can only push the
    cap inward (the left one +u, the right one -u). Pressed away from the block (sign 1) or toward it, the layout
    holds equilibrium, the registers only push, and the bolts take no u."""
    brief = bearing_cap(sign, bolts="v", registers=("u+", "u-"))
    out = layout(brief, IRON)
    assert out.residual < 1e-6 * 20300
    (bl,), (br,), (rl,), (rr,) = out.reactions
    assert bl[0] == br[0] == 0.0
    assert rl[1] == rr[1] == 0.0
    assert rl[0] >= -1e-6 * 20300 and rr[0] <= 1e-6 * 20300   # pushes, inward
    for axis in (0, 1):
        load = sum(f[axis] for _, f in brief.cases[0])
        assert sum(r[0][axis] for r in out.reactions) == pytest.approx(-load, abs=1e-6 * 20300)


def test_a_width_over_every_size_is_named():
    """The strut needs about 25mm (buckling): with sizes up to 20 it is refused, naming the member and the size."""
    brief = Brief2D(space=(rect(0, -2, 100, 2),), keep=(), avoid=(), cases=((((100, 0), (-4000, 0)),),),
                    supports=(((0, 0), "uv"), ((100, 0), "v")), thickness=4.0, margin=2.0)
    with pytest.raises(GrowError, match=r"\(0, 0\)-\(100, 0\).*largest size 20mm"):
        layout(brief, rules(compression=200.0, modulus=70_000.0, sizes=(10.0, 20.0)), spacing=25.0)


class _FakeGround:
    def __init__(self, n):
        self.length, self.st, self.sc = np.ones(n), np.ones(n), np.ones(n)
        self.cost, self.images, self.orbit = np.ones(n), [np.arange(n)], np.arange(n)  # no symmetry: each its own orbit
        self.xy, self.mi, self.mj = np.zeros((2 * n, 2)), np.arange(n), np.arange(n, 2 * n)  # no two members meet


class _FakeLP:
    """A programme whose re-solves are scripted: `solve(idx, weight)` returns `script(idx, weight)`'s forces."""

    def __init__(self, n, script):
        self.g, self.cases, self.script = _FakeGround(n), 1, script

    def solve(self, idx, weight=None, **_):
        f = np.asarray(self.script(np.asarray(idx), weight), float)[None, :]
        return np.abs(f[0]), f, None


def test_clean_up_does_not_compound_its_allowance():
    """Each round drops one member under DROP and its re-solve costs 1.5% more volume than the last: within DROP_COST
    (2%) per round, but compounding past it. Clean-up compares with the volume before it began, so it stops once the
    total passes 2%."""
    n = 12

    def forces(idx, weight=None):
        k = len(idx)
        volume = 100.0 * 1.015 ** (n - k)
        rest = 0.1 + 5.0 * (k - 3)
        return [(volume - rest) / 2, (volume - rest) / 2, 0.1] + [5.0] * (k - 3)

    lp = _FakeLP(n, forces)
    chosen = np.arange(n)
    start = forces(chosen)
    kept, f = grow_layout._clean(lp, chosen, np.asarray(start, float)[None, :])
    assert float(np.abs(f).sum()) <= 100.0 * (1 + grow_layout.DROP_COST) + 1e-9
    assert len(kept) == n - 1   # one drop (1.5%) is allowed, a second (3.0%) is not


def test_fewer_keeps_the_plain_start_when_its_last_solve_is_worse():
    """The reweighted solves find one member carrying the load; the final unweighted re-solve on that set (scripted
    here to come back heavier) would be worse than the plain start, so the plain start stands."""
    n = 6
    start = np.array([[10.0, 0.1, 0.1, 0.1, 0.1, 0.1]])

    def forces(idx, weight=None):
        if weight is not None:
            return [10.5] + [0.0] * (len(idx) - 1)
        return [50.0] * len(idx)

    lp = _FakeLP(n, forces)
    chosen, f = grow_layout._fewer(lp, np.arange(n), start, least=1.0)
    sized = float(np.maximum(np.abs(f[0]), 1.0).sum())
    assert sized <= float(np.maximum(np.abs(start[0]), 1.0).sum())
    assert list(chosen) == list(range(n))


@pytest.mark.parametrize("status,words", [(1, "limit"), (4, "numerical trouble"), (3, "unbounded")])
def test_a_solver_stop_is_not_called_infeasible(monkeypatch, status, words):
    """HiGHS stopping for a limit or numerical trouble is reported as that, not as a load no member can carry."""
    class Result:
        message = "scripted"
    Result.status = status
    monkeypatch.setattr(grow_layout, "linprog", lambda *a, **k: Result())
    with pytest.raises(GrowError, match=words) as err:
        layout(TWO_BAR, rules(), spacing=2.5)
    assert "no member" not in str(err.value)


def test_forces_are_rounded_to_one_step():
    """Forces and reactions are whole multiples of one step, DIGITS digits of the largest load (the cap's largest
    point load is about 2.6kN: a step of 1e-5 N), so a layout is the same across BLAS builds and its equilibrium
    still holds to far under 1e-6 of the load."""
    brief = bearing_cap()
    out = layout(brief, IRON)
    largest = max(math.hypot(*f) for _, f in brief.cases[0])
    step = 10.0 ** (math.floor(math.log10(largest)) - grow_layout.DIGITS + 1)
    values = [f for m in out.members for f in (m.force, *m.forces)]
    values += [x for r in out.reactions for case in r for x in case]
    assert all(abs(x / step - round(x / step)) < 1e-6 for x in values)
    assert out.residual < 1e-6 * 20300


def test_rounding_keeps_a_near_mechanism_in_equilibrium():
    """A 10 N load square to a nearly straight two-bar (its bars 0.015deg off the line of the supports, inside the
    boxy directions' 1deg) whose members carry over 1000 times it: rounded each to its own digits such forces left a
    residual of 7e-5 N (the fuzz's first case, a near-mechanism through an avoid's corner, which the brief-framed
    ground structure no longer lays); on the load's step, under 1e-6 of it."""
    directions = (0.0, 45.0, 90.0, 135.0)
    brief = Brief2D(space=(rect(0, -1, 100, 1),), keep=(), avoid=(), cases=((((50.0, 0.013), (0.0, -10.0)),),),
                    supports=(((0.0, 0.0), "uv"), ((100.0, 0.0), "uv")), thickness=1.0, margin=1.0)
    rule = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, directions=directions, tension=50.0,
                     compression=50.0, modulus=5000.0)
    out = layout(brief, rule, spacing=25.0)
    assert max(abs(m.force) for m in out.members) > 1000 * 10
    assert out.residual < 1e-6 * 10


def test_a_solver_stop_is_retried_by_the_other_method(monkeypatch):
    """Numerical trouble in the dual simplex (as a badly scaled member set gave in the fuzz) is retried once by the
    interior point method, which solves it."""
    real = grow_layout.linprog

    class Trouble:
        status, message = 4, "scripted"

    def flaky(*a, method=None, **k):
        return Trouble() if method == grow_layout.METHOD else real(*a, method=method, **k)

    monkeypatch.setattr(grow_layout, "linprog", flaky)
    assert layout(TWO_BAR, rules(), spacing=2.5).volume == pytest.approx(200.0, rel=1e-6)
