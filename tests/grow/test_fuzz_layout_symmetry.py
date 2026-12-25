"""The layout belongs to the brief, not to the solver (grown bodies spec §5b, items 1 and 2): `layout` is equivariant
and symmetric. A random brief moved, turned and mirrored gives the moved, turned and mirrored layout (the members
drawn as strips of their widths: symmetric difference under 0.5% of the area, and the same volume); a brief built
symmetric (a mirror, C3, C4, C6, D4) is found so by `brief_symmetry` and gives a layout every map of its group
carries onto itself, member for member. The main bearing cap's brief (a symmetric bearing load between two
columns) gives a mirror-symmetric layout, held either way. `ci` profile in the suite; `--hypothesis-profile=fuzz`
for more."""
import math

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D
from aicad.kits.grown.kernel.layout import brief_symmetry, layout

RULE = GrowRules(min_member=0.5, min_gap=1.0, inside_r=0.0, outside_r=0.0, tension=200.0, compression=300.0,
                 modulus=200_000.0)
IRON = GrowRules(min_member=6.0, min_gap=6.0, inside_r=3.0, outside_r=3.0, tension=250.0, compression=800.0,
                 modulus=110_000.0)


def matrix(angle, mirror):
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s], [s, c]]) @ (np.diag([1.0, -1.0]) if mirror else np.eye(2))


def moved(brief, M, t=(0.0, 0.0)):
    """The brief under x -> M x + t (supports held both ways: a one-way fix is along the plane's own axes)."""
    t = np.asarray(t, float)

    def p(q):
        return tuple(map(float, M @ np.asarray(q, float) + t))

    def loop(lp):
        return tuple(p(q) for q in lp)

    return Brief2D(space=tuple(map(loop, brief.space)), keep=tuple(map(loop, brief.keep)),
                   avoid=tuple(map(loop, brief.avoid)),
                   cases=tuple(tuple((p(q), tuple(map(float, M @ np.asarray(f, float)))) for q, f in case)
                               for case in brief.cases),
                   supports=tuple((p(q), fixes) for q, fixes in brief.supports), thickness=brief.thickness,
                   margin=brief.margin)


def body(out):
    return unary_union([LineString([m.a, m.b]).buffer(m.width / 2, cap_style="flat") for m in out.members])


def carried(geom, M, t=(0.0, 0.0)):
    return affinity.affine_transform(geom, [M[0, 0], M[0, 1], M[1, 0], M[1, 1], float(t[0]), float(t[1])])


def assert_invariant(out, M, centre, scale):
    """Every member's image under x -> c + M (x - c) is a member of the same width and the same largest force."""
    c = np.asarray(centre, float)
    ends = {}
    for m in out.members:
        ends[(m.a, m.b)] = m
    tol = 1e-6 * scale
    for m in out.members:
        a, b = (c + M @ (np.asarray(e) - c) for e in (m.a, m.b))
        match = [n for n in out.members
                 if (np.hypot(*(np.asarray(n.a) - a)) <= tol and np.hypot(*(np.asarray(n.b) - b)) <= tol)
                 or (np.hypot(*(np.asarray(n.a) - b)) <= tol and np.hypot(*(np.asarray(n.b) - a)) <= tol)]
        assert match, f"no image of the member {m.a}-{m.b}"
        assert match[0].width == pytest.approx(m.width, rel=1e-6, abs=1e-9)
        assert max(map(abs, match[0].forces)) == pytest.approx(max(map(abs, m.forces)), rel=1e-6, abs=1e-6)


# --- moved, turned and mirrored ------------------------------------------------------------------------------------


@st.composite
def briefs(draw):
    w, h = draw(st.floats(20, 80)), draw(st.floats(20, 80))
    outer = ((0.0, 0.0), (w, 0.0), (w, h), (0.0, h))
    hw, hh = draw(st.floats(0.1, 0.35)) * w, draw(st.floats(0.1, 0.35)) * h
    cu, cv = draw(st.floats(0.35, 0.65)) * w, draw(st.floats(0.35, 0.65)) * h
    hole = ((cu - hw / 2, cv - hh / 2), (cu + hw / 2, cv - hh / 2), (cu + hw / 2, cv + hh / 2),
            (cu - hw / 2, cv + hh / 2))
    domain = Polygon(outer).difference(Polygon(hole))

    def point():
        p = (draw(st.floats(0, 1)) * w, draw(st.floats(0, 1)) * h)
        assume(domain.covers(Point(p)))
        return p

    supports = tuple((point(), "uv") for _ in range(draw(st.integers(2, 3))))
    cases = []
    for _ in range(draw(st.integers(1, 2))):
        a, f = draw(st.floats(0, 2 * math.pi)), draw(st.floats(10, 5000))
        cases.append(((point(), (f * math.cos(a), f * math.sin(a))),))
    pts = [p for p, _ in supports] + [c[0][0] for c in cases]
    assume(all(math.dist(p, q) > 1.0 for i, p in enumerate(pts) for q in pts[i + 1:]))
    keep = ()
    if draw(st.booleans()):
        ku, kv = draw(st.sampled_from(pts))
        k = draw(st.floats(0.04, 0.12)) * min(w, h)
        block = Polygon([(ku - k, kv - k), (ku + k, kv - k), (ku + k, kv + k), (ku - k, kv + k)])
        block = block.intersection(Polygon(outer))
        if block.area > 0 and block.distance(Polygon(hole)) > 0.5:
            keep = (tuple(block.exterior.coords)[:-1],)
    return Brief2D(space=(outer,), keep=keep, avoid=(hole,), cases=tuple(cases), supports=supports,
                   thickness=draw(st.floats(1, 20)), margin=draw(st.floats(1, 4))), max(w, h) / 6


@given(briefs(), st.floats(0, 2 * math.pi), st.booleans(), st.floats(-100, 100), st.floats(-100, 100))
def test_a_moved_turned_or_mirrored_brief_gives_the_moved_layout(drawn, angle, mirror, du, dv):
    brief, spacing = drawn
    M, t = matrix(angle, mirror), (du, dv)
    try:
        out = layout(brief, RULE, spacing=spacing)
    except ValueError:
        with pytest.raises(ValueError):
            layout(moved(brief, M, t), RULE, spacing=spacing)
        return
    there = layout(moved(brief, M, t), RULE, spacing=spacing)
    assert there.volume == pytest.approx(out.volume, rel=1e-6)
    here, image = carried(body(out), M, t), body(there)
    assert here.symmetric_difference(image).area < 0.005 * image.area


# --- briefs built symmetric -----------------------------------------------------------------------------------------


def polygon(n, r, phase=0.0, c=(0.0, 0.0)):
    return tuple((c[0] + r * math.cos(phase + 2 * math.pi * k / n), c[1] + r * math.sin(phase + 2 * math.pi * k / n))
                 for k in range(n))


def radial(n, mirrored, r_in, r_out, load, phase, sides):
    """A ring (outer polygon of `sides` sides, a round bore of 48) held at n points of the bore, loaded at n points
    of the rim: square to the radius (a torque: C_n, no mirror) or along it (D_n)."""
    inner = polygon(48, r_in, phase)
    held = tuple((p, "uv") for p in polygon(n, r_in, phase))
    loads = []
    for k in range(n):
        a = phase + math.pi / n + 2 * math.pi * k / n
        p = (0.6 * r_out * math.cos(a), 0.6 * r_out * math.sin(a))
        f = (load * math.cos(a), load * math.sin(a)) if mirrored else (-load * math.sin(a), load * math.cos(a))
        loads.append((p, f))
    return Brief2D(space=(polygon(sides, r_out, phase), inner), keep=(), avoid=(), cases=(tuple(loads),),
                   supports=held, thickness=4.0, margin=2.0)


@pytest.mark.parametrize("n,mirrored,sides", [(3, False, 6), (4, False, 8), (6, False, 12), (4, True, 4)])
@given(r_in=st.floats(6, 12), r_out=st.floats(30, 45), load=st.floats(50, 3000), phase=st.floats(0, 2 * math.pi))
def test_radial_briefs_give_invariant_layouts(n, mirrored, sides, r_in, r_out, load, phase):
    """C3, C4, C6 (loads square to the radius: no mirror) and D4 (a square plate, loads along the radius)."""
    brief = radial(n, mirrored, r_in, r_out, load, phase, sides)
    sym = brief_symmetry(brief, RULE)
    assert sym.order == n and sym.mirrored == mirrored
    out = layout(brief, RULE, spacing=r_out / 5)
    c = sym.maps[0].centre
    for m in sym.maps:
        assert_invariant(out, m.matrix, c, 2 * r_out)
    assert len(sym.maps) == (2 * n if mirrored else n)


@st.composite
def mirrored_briefs(draw):
    """A random brief's right half, mirrored in the v axis: a hole across the axis, loads and supports in pairs (or
    one on the axis, a load along it)."""
    w, h = draw(st.floats(20, 60)), draw(st.floats(20, 60))
    outer = ((-w, 0.0), (w, 0.0), (w, h), (-w, h))
    hw, hv, hh = draw(st.floats(0.1, 0.4)) * w, draw(st.floats(0.3, 0.7)) * h, draw(st.floats(0.1, 0.3)) * h
    hole = ((-hw, hv - hh / 2), (hw, hv - hh / 2), (hw, hv + hh / 2), (-hw, hv + hh / 2))
    domain = Polygon(outer).difference(Polygon(hole))

    def point():
        p = (draw(st.floats(0.05, 1)) * w, draw(st.floats(0, 1)) * h)
        assume(domain.covers(Point(p)))
        return p

    s = point()
    supports = ((s, "uv"), ((-s[0], s[1]), "uv"))
    loads = []
    if draw(st.booleans()):
        p, a, f = point(), draw(st.floats(0, 2 * math.pi)), draw(st.floats(10, 3000))
        loads += [(p, (f * math.cos(a), f * math.sin(a))), ((-p[0], p[1]), (-f * math.cos(a), f * math.sin(a)))]
    else:
        v = draw(st.floats(0, 1)) * h
        assume(domain.covers(Point(0.0, v)))
        loads.append(((0.0, v), (0.0, draw(st.floats(-3000, 3000)))))
        assume(abs(loads[0][1][1]) > 1)
    pts = [p for p, _ in supports] + [p for p, _ in loads]
    assume(all(math.dist(p, q) > 1.0 for i, p in enumerate(pts) for q in pts[i + 1:]))
    return Brief2D(space=(outer,), keep=(), avoid=(hole,), cases=(tuple(loads),), supports=supports,
                   thickness=draw(st.floats(1, 20)), margin=draw(st.floats(1, 4))), max(w, h) / 6


@given(mirrored_briefs(), st.floats(0, 2 * math.pi))
def test_a_brief_with_a_mirror_gives_a_mirrored_layout(drawn, angle):
    """Built about the v axis, then turned: the mirror is found wherever it lies, and the layout keeps it."""
    brief, spacing = drawn
    brief = moved(brief, matrix(angle, False))
    sym = brief_symmetry(brief, RULE)
    assert sym.mirrored and sym.order == 1
    try:
        out = layout(brief, RULE, spacing=spacing)
    except ValueError:
        return
    m = next(m for m in sym.maps if m.mirror)
    assert abs(math.sin(m.angle - (angle + math.pi / 2))) < 1e-6   # the mirror line: the turned v axis
    assert_invariant(out, m.matrix, m.centre, 2 * spacing * 6)


def bearing_cap(sign=1.0, bolts="uv", registers=("u", "u")) -> Brief2D:
    """The main bearing cap's brief (`test_layout.bearing_cap`): a symmetric bearing load between two columns."""
    phis = [math.radians(-90 + 15 * k) for k in range(13)]
    k = 20300 / sum(math.cos(p) ** 2 for p in phis)
    loads = tuple(((30 * math.sin(p), -30 * math.cos(p)),
                   (sign * k * math.cos(p) * math.sin(p), -sign * k * math.cos(p) ** 2)) for p in phis)
    return Brief2D(space=(((-48, -40), (48, -40), (48, 0), (-48, 0)),), keep=(), avoid=(polygon(96, 30),),
                   cases=(loads,), supports=(((-38, -2), bolts), ((38, -2), bolts), ((-48, -20), registers[0]),
                                             ((48, -20), registers[1])), thickness=20.0, margin=3.0)


@pytest.mark.parametrize("sign,bolts,registers", [(1.0, "uv", ("u", "u")), (-1.0, "uv", ("u", "u")),
                                                  (1.0, "v", ("u+", "u-")), (-1.0, "v", ("u+", "u-"))])
def test_the_main_cap_is_laid_out_mirror_symmetric(sign, bolts, registers):
    """The cap's brief is symmetric about its centre line (the registers' one-way contacts mirror into each other),
    and so is its layout, member for member: no longer a little off its centre line."""
    brief = bearing_cap(sign, bolts, registers)
    sym = brief_symmetry(brief, IRON)
    assert sym.mirrored and sym.order == 1
    (m,) = [m for m in sym.maps if m.mirror]
    assert m.centre[0] == pytest.approx(0.0, abs=1e-9) and abs(math.cos(m.angle)) < 1e-9
    out = layout(brief, IRON)
    assert_invariant(out, np.diag([-1.0, 1.0]), (0.0, 0.0), 96.0)


def test_a_brief_asymmetric_in_load_only_is_not_symmetric():
    """Symmetric in shape, not in load (one torque direction on a mirrored ring): the turns stay, the mirrors go."""
    brief = radial(4, False, 10.0, 40.0, 100.0, 0.0, 8)
    sym = brief_symmetry(brief)
    assert sym.order == 4 and not sym.mirrored
    one_way = Brief2D(space=brief.space, keep=(), avoid=(), cases=(brief.cases[0][:1],), supports=brief.supports,
                      thickness=4.0, margin=2.0)
    assert brief_symmetry(one_way).order == 1
