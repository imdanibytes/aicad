"""The grown body's layout (grown bodies plan T1, `aicad.kernel.grow.layout`): least-volume trusses against closed forms,
the main bearing cap probe, keeps, sizing, member adding and the errors."""
import math

import pytest
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from aicad.kernel.grow import layout as grow_layout
from aicad.core.grow_types import Brief2D, GrowRules
from aicad.kernel.grow.layout import layout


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
    volume one (sum T L - sum C L is fixed by the loads, so V sigma >= sum T L), here 2 P L / sigma = 200 mm^3."""
    out = layout(TWO_BAR, rules(), spacing=2.5)
    assert out.volume == pytest.approx(200.0, rel=1e-9)
    assert len(out.members) == 2
    for m in out.members:
        assert m.force == pytest.approx(1000 / math.sqrt(2), rel=1e-9)
        assert m.width == pytest.approx(1000 / math.sqrt(2) / 100, rel=1e-9)
        assert (0.0, 0.0) in (m.a, m.b)
    assert out.residual < 1e-9 * 1000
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


def test_michell_s_cantilever_on_a_straight_support():
    """A load P parallel to a fixed wall at distance L (equal allowables): Michell's optimum is the two-bar at 45deg,
    V = 2 P L / sigma. The bound: the virtual displacement w = (0, 2u / sigma) has principal strains +-1/sigma at
    45deg, vanishes on the wall and does work 2 P L / sigma (Michell 1904; Hemp, Optimum Structures, 1973, ch. 4)."""
    wall = tuple(((0.0, v), "uv") for v in range(-20, 21, 5))
    brief = Brief2D(space=(rect(0, -20, 20, 20),), keep=(), avoid=(), cases=((((20, 0), (0, -500)),),),
                    supports=wall, thickness=2.0, margin=1.0)
    out = layout(brief, rules(), spacing=5.0)
    assert out.volume == pytest.approx(2 * 500 * 20 / 100, rel=1e-6)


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


def bearing_cap(sign=1.0) -> Brief2D:
    """The main bearing cap probe: a 96 x 40 section below the joint face, the R30 bore avoided, bolts fixed at
    (+-38, -2), the register sides guided in u, 20.3kN spread cosine-wise over the lower half of the bore (13 points),
    downward (pressing the cap away from the block) for sign 1."""
    phis = [math.radians(-90 + 15 * k) for k in range(13)]
    k = 20300 / sum(math.cos(p) ** 2 for p in phis)
    loads = tuple(((30 * math.sin(p), -30 * math.cos(p)),
                   (sign * k * math.cos(p) * math.sin(p), -sign * k * math.cos(p) ** 2)) for p in phis)
    return Brief2D(space=(rect(-48, -40, 48, 0),), keep=(), avoid=(circle(30, 96),), cases=(loads,),
                   supports=(((-38, -2), "uv"), ((38, -2), "uv"), ((-48, -20), "u"), ((48, -20), "u")),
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
    bolts = [p for p, fixes in brief.supports if fixes == "uv"]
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
