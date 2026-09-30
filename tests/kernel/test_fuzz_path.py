"""Fuzzing `Sketch.path` through `Extrude` (M2b Task 2b; spec §3.4): random
outlines of 3-8 segments, lines and arcs (by radius, through a point or
tangent to the edge before), at scales from 0.1 to 30,
some corners filleted, some keys named, drawn around a random centre and
placed with a random turn.

Each case is classified by the test alone, from a dense polyline of the
outline: one that crosses itself must be refused `invalid-sketch` naming
a segment; one clearly simple must build one valid solid with every face
tagged, each key naming exactly one face with the right geometry (a line's
plane normal, an arc's or fillet's cylinder radius and axis), and the
volume of the oracle area times the depth. The area is the shoelace of the
corners plus a circular segment per arc and a fillet corner per fillet,
written here (the M2a review, finding 6). Near-touching cases (neither
clearly crossing nor clearly apart) are skipped."""
import math

import pytest
from hypothesis import assume, event, given
from hypothesis import strategies as st
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad import Extrude, Part, Sketch, deg, mm
from aicad.core.sketch import InvalidSketchError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, plane_normal, solids_of, volume
from tests.kernel.invariants import assert_all_faces_tagged


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _outward(a, b):
    """The unit normal to the right of travel a -> b: outward on a
    counterclockwise outline."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    return (dy / n, -dx / n)


@st.composite
def cases(draw):
    k = draw(st.integers(3, 8))
    scale = draw(st.sampled_from([1.0, 1.0, 0.1, 30.0]))
    centre = (draw(st.floats(-10, 10)) * scale, draw(st.floats(-10, 10)) * scale)
    step = 2 * math.pi / k
    corners = []
    for i in range(k):
        a = step * i + draw(st.floats(-0.2, 0.2)) * step
        r = draw(st.floats(8, 20)) * scale
        corners.append((centre[0] + r * math.cos(a), centre[1] + r * math.sin(a)))
    edges = []
    for i in range(k):
        kind = draw(st.sampled_from(["line", "line", "radius", "through"] + (["tangent"] if i else [])))
        bulge = 0.0 if kind == "line" else draw(st.floats(0.02, 0.3)) * draw(st.sampled_from([1, -1]))
        key = draw(st.sampled_from([None, None, f"s{i}"]))
        edges.append((kind, bulge, key))
    drawn_last = draw(st.booleans())  # draw the last edge, or leave it to close() as a line
    if not drawn_last:
        edges[-1] = ("line", 0.0, edges[-1][2])
    fillets = {}
    for v in range(k if drawn_last else k - 1):
        # vertex v joins edge v-1 (arriving) and edge v (leaving); only line-line corners take a fillet here
        before, after = edges[(v - 1) % k], edges[v]
        if v == 0 and not drawn_last:
            continue
        if before[0] == after[0] == "line" and draw(st.integers(0, 3)) == 0:
            fillets[v] = draw(st.floats(0.05, 0.3))  # a fraction of the most the corner allows
    return {"corners": corners, "edges": edges, "drawn_last": drawn_last, "fillets": fillets, "scale": scale,
            "turn": draw(st.sampled_from([0.0, 30.0, -75.0, 140.0])), "depth": draw(st.floats(1, 20))}


def _arc(a, b, bulge):
    """(centre, radius, sweep, mid) of the arc a -> b whose midpoint lies
    `bulge` x chord to the right of travel (outward): sagitta s, radius
    (c^2/4 + s^2) / 2|s|, the centre r - |s| from the chord on the other side."""
    c = math.dist(a, b)
    s = bulge * c
    r = (c * c / 4 + s * s) / (2 * abs(s))
    n = _outward(a, b)
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    off = s - math.copysign(r, s)
    centre = (m[0] + n[0] * off, m[1] + n[1] * off)
    mid = (m[0] + n[0] * s, m[1] + n[1] * s)
    return centre, r, 2 * math.asin(c / (2 * r)), mid


def _curve(case, i):
    """None for a line; else (centre, radius, sweep, ccw) of edge i's arc:
    from its bulge, or (a tangent arc) the circle through its ends tangent
    at its start to edge i-1's end direction d: the centre s along d's left
    normal n, where |a + s n - b| = |s|, so s = |b - a|^2 / (2 n.(b - a))."""
    p, (kind, bulge, _) = case["corners"], case["edges"][i]
    a, b = p[i], p[(i + 1) % len(p)]
    if kind == "line":
        return None
    if kind != "tangent":
        centre, r, sweep, _ = _arc(a, b, bulge)
        return centre, r, sweep, bulge > 0
    d = _direction(case, i - 1, True)
    size = math.hypot(*d)
    n = (-d[1] / size, d[0] / size)
    w = _sub(b, a)
    s = (w[0] ** 2 + w[1] ** 2) / (2 * (n[0] * w[0] + n[1] * w[1]))
    centre = (a[0] + s * n[0], a[1] + s * n[1])
    turn = math.atan2(b[1] - centre[1], b[0] - centre[0]) - math.atan2(a[1] - centre[1], a[0] - centre[0])
    ccw = s > 0
    return centre, abs(s), (turn if ccw else -turn) % (2 * math.pi), ccw


def _straightness(case, i):
    """How far (as a fraction of its chord) a tangent edge's end lies off
    the tangent line: near 0 it is barely an arc."""
    p = case["corners"]
    a, b = p[i], p[(i + 1) % len(p)]
    d = _direction(case, i - 1, True)
    return abs(_cross(d, _sub(b, a))) / (math.hypot(*d) * math.dist(a, b))


def _turn(case, v):
    """The signed turn (radians, left positive) at corner v between two lines."""
    p = case["corners"]
    k = len(p)
    d1, d2 = _sub(p[v], p[(v - 1) % k]), _sub(p[(v + 1) % k], p[v])
    return math.atan2(_cross(d1, d2), d1[0] * d2[0] + d1[1] * d2[1])


def _fillet_radius(case, v):
    """The fillet at v as its fraction of the largest radius whose tangent
    points stay within 40% of both lines (r tan(turn/2) is the distance
    from the corner to each tangent point)."""
    p = case["corners"]
    k = len(p)
    shortest = min(math.dist(p[v], p[(v - 1) % k]), math.dist(p[v], p[(v + 1) % k]))
    return case["fillets"][v] * 0.4 * shortest / math.tan(abs(_turn(case, v)) / 2)


def _sketch(case):
    p, edges, k = case["corners"], case["edges"], len(case["corners"])
    path = Sketch.path(start=(p[0][0] * mm, p[0][1] * mm))
    for i in range(k if case["drawn_last"] else k - 1):
        kind, bulge, key = edges[i]
        a, b = p[i], p[(i + 1) % k]
        to = (b[0] * mm, b[1] * mm)
        if kind == "line":
            path = path.line_to(to, key=key)
        elif kind == "tangent":
            path = path.tangent_arc_to(to, key=key)
        else:
            centre, r, _, mid = _arc(a, b, bulge)
            if kind == "radius":
                path = path.arc_to(to, radius=r * mm, ccw=bulge > 0, key=key)
            else:
                path = path.arc_to(to, through=(mid[0] * mm, mid[1] * mm), key=key)
        v = (i + 1) % k
        if v in case["fillets"]:
            path = path.fillet(_fillet_radius(case, v) * mm)
    return path.close(key=None if case["drawn_last"] else edges[-1][2])


def _area(case):
    p, edges, k = case["corners"], case["edges"], len(case["corners"])
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2
    for i in range(k):
        curve = _curve(case, i)
        if curve is not None:
            _, r, sweep, ccw = curve
            area += (1 if ccw else -1) * r * r / 2 * (sweep - math.sin(sweep))
    for v in case["fillets"]:
        turn, r = _turn(case, v), _fillet_radius(case, v)
        # a left (convex) corner loses the corner region; a right (concave) one gains it
        area -= math.copysign(r * r * (math.tan(abs(turn) / 2) - abs(turn) / 2), turn)
    return area


def _polyline(case, n=48):
    """The outline as one list of sample points per edge (fillets ignored:
    they only round line-line corners within 40% of each line)."""
    p, edges, k = case["corners"], case["edges"], len(case["corners"])
    out = []
    for i in range(k):
        a, b = p[i], p[(i + 1) % k]
        curve = _curve(case, i)
        if curve is None:
            out.append([a, b])
            continue
        centre, r, sweep, ccw = curve
        start = math.atan2(a[1] - centre[1], a[0] - centre[0])
        sign = 1 if ccw else -1
        out.append([(centre[0] + r * math.cos(start + sign * sweep * t / n),
                     centre[1] + r * math.sin(start + sign * sweep * t / n)) for t in range(n + 1)])
    return out


def _proper_cross(a, b, c, d):
    o1, o2 = _cross(_sub(b, a), _sub(c, a)), _cross(_sub(b, a), _sub(d, a))
    o3, o4 = _cross(_sub(d, c), _sub(a, c)), _cross(_sub(d, c), _sub(b, c))
    return o1 * o2 < 0 and o3 * o4 < 0


def _point_segment(p, a, b):
    ab, ap = _sub(b, a), _sub(p, a)
    t = max(0.0, min(1.0, (ab[0] * ap[0] + ab[1] * ap[1]) / (ab[0] ** 2 + ab[1] ** 2)))
    return math.dist(p, (a[0] + t * ab[0], a[1] + t * ab[1]))


def _direction(case, i, at_end):
    """The direction of travel of edge i at its end (or start)."""
    p = case["corners"]
    a, b = p[i], p[(i + 1) % len(p)]
    curve = _curve(case, i)
    if curve is None:
        return _sub(b, a)
    centre, _, _, ccw = curve
    radial = _sub(b if at_end else a, centre)
    left = (-radial[1], radial[0])
    return left if ccw else (-left[0], -left[1])


def _classify(case):
    """"crosses", "simple" (every pair of non-adjacent edges 0.05mm or more
    apart, at scale 1, adjacent ones meeting only at their corner) or "near" (also: a
    corner turning within 0.1 rad of a full reversal, where a crossing may
    hide inside the first sample piece)."""
    lines = _polyline(case)
    k = len(lines)
    for v in range(k):
        d1, d2 = _direction(case, (v - 1) % k, True), _direction(case, v, False)
        if abs(math.atan2(_cross(d1, d2), d1[0] * d2[0] + d1[1] * d2[1])) > math.pi - 0.1:
            return "near"
    gap = math.inf
    for i in range(k):
        for j in range(i + 1, k):
            adjacent = j == i + 1 or (i == 0 and j == k - 1)
            si = list(zip(lines[i], lines[i][1:]))
            sj = list(zip(lines[j], lines[j][1:]))
            for x, (a, b) in enumerate(si):
                for y, (c, d) in enumerate(sj):
                    if adjacent and ((j == i + 1 and x == len(si) - 1 and y == 0)
                                     or (i == 0 and j == k - 1 and x == 0 and y == len(sj) - 1)):
                        continue  # the two sample pieces at their shared corner
                    if _proper_cross(a, b, c, d):
                        return "crosses"
                    if not adjacent:
                        gap = min(gap, _point_segment(a, c, d), _point_segment(c, a, b))
    return "simple" if gap > 0.05 * case["scale"] else "near"


def _placed(p, turn):
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return (c * p[0] - s * p[1], s * p[0] + c * p[1])


def _cylinder(face):
    s = BRepAdaptor_Surface(face)
    assert s.GetType() == GeomAbs_Cylinder
    cyl = s.Cylinder()
    return cyl.Radius(), (cyl.Location().X(), cyl.Location().Y())


@given(cases())
def test_random_paths_build_their_oracle_or_are_refused(case):
    assume(all(_straightness(case, i) > 0.02 for i, e in enumerate(case["edges"]) if e[0] == "tangent"))
    verdict = _classify(case)
    event(verdict)
    assume(verdict != "near")
    if verdict == "crosses":
        with pytest.raises(InvalidSketchError) as exc:
            _sketch(case)
        assert exc.value.code == "invalid-sketch"
        assert str(exc.value).startswith("path segment") or str(exc.value).startswith("path fillet")
        return
    sketch = _sketch(case)

    class Prism(Part):
        def build(self):
            self.prism = Extrude(sketch.at(0 * mm, 0 * mm, turn=case["turn"] * deg), case["depth"] * mm)

    part = Prism()
    built = evaluate(part)
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert_all_faces_tagged(built.body)
    # a signed area (Green's theorem, piece by piece): negative for an outline drawn clockwise, which is
    # built all the same; its outward normals are then to the left of travel
    signed = _area(case)
    assert volume(shape) == pytest.approx(abs(signed) * case["depth"], rel=1e-7)
    out = 1 if signed > 0 else -1
    p, edges, k = case["corners"], case["edges"], len(case["corners"])
    fillet_keys = [f"fillet[{n}]" for n in range(len(case["fillets"]))]
    assert set(sketch.keys) == {e[2] if e[2] is not None else i for i, e in enumerate(edges)} | set(fillet_keys)
    for i, (kind, bulge, key) in enumerate(edges):
        face = built.faces(part.prism.side[i if key is None else key]).one().face
        a, b = p[i], p[(i + 1) % k]
        if kind == "line":
            n = _placed(tuple(out * x for x in _outward(a, b)), case["turn"])
            assert plane_normal(face) == pytest.approx((n[0], n[1], 0.0), abs=1e-6)
        else:
            centre, r, _, _ = _curve(case, i)
            radius, at = _cylinder(face)
            assert radius == pytest.approx(r, rel=1e-7)
            assert at == pytest.approx(_placed(centre, case["turn"]), abs=1e-6 * max(1.0, r))
    called = sorted(case["fillets"], key=lambda v: v or k)  # in the order drawn: vertex 0's comes last
    for n, v in enumerate(called):
        radius, _ = _cylinder(built.faces(part.prism.side[f"fillet[{n}]"]).one().face)
        assert radius == pytest.approx(_fillet_radius(case, v), rel=1e-7)
