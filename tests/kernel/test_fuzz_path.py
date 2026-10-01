"""Fuzzing `Sketch.path` through `Extrude` (M2b Task 2b; spec §3.4): random
outlines of 3-8 segments, lines and arcs (by radius, through a point or
tangent to the edge before), at scales from 0.1 to 30, drawn around a
random centre and placed with a random turn; closed by `close()` (some
with `close(fillet=)`) or, as half profiles, by `mirror("v")`, some with
ends square to the mirror line (merged with their images). Corners are
filleted at random, line-line, line-arc and arc-arc alike.

The test builds its own outline (`_outline`): its own arc centres, its own
mirror and seam merge, and each fillet found by bisection on the first
segment's parameter until the circle of radius r tangent to it there is
also tangent to the next (the reviewer's oracle). From it alone, each case
is classified by a dense polyline: one that crosses itself must be refused
`invalid-sketch` naming two segments that cross; one clearly simple must
build one valid solid with every face tagged, each key naming exactly one
face with the right geometry (a line's plane normal, an arc's cylinder
radius and axis), and the volume of the outline's area (Green's theorem,
segment by segment) times the depth (the M2a review, finding 6).
Near-touching cases are skipped."""
import copy
import math
import re

import pytest
from hypothesis import assume, event, example, given
from hypothesis import strategies as st
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad import Extrude, Part, Sketch, deg, mm
from aicad.core.sketch import InvalidSketchError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, plane_normal, solids_of, volume
from tests.kernel.invariants import assert_all_faces_tagged

# --- the test's own plane geometry ----------------------------------------------------------------


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def mul(a, k):
    return (a[0] * k, a[1] * k)


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def unit(a):
    n = math.hypot(*a)
    return (a[0] / n, a[1] / n)


def left(a):
    return (-a[1], a[0])


def mirror_v(p):
    return (-p[0], p[1])


class Line:
    def __init__(self, a, b, key):
        self.a, self.b, self.key = a, b, key

    def tangent(self, p):
        return unit(sub(self.b, self.a))

    def point(self, t):
        return add(self.a, mul(sub(self.b, self.a), t))

    def signed_off(self, p):  # + left of travel
        return cross(unit(sub(self.b, self.a)), sub(p, self.a))

    def foot(self, c):
        d = unit(sub(self.b, self.a))
        return add(self.a, mul(d, dot(sub(c, self.a), d)))

    def fraction(self, p):
        """How far along (0 at a, 1 at b) the point p lies."""
        d = sub(self.b, self.a)
        return dot(sub(p, self.a), d) / dot(d, d)

    def green(self):
        return cross(self.a, self.b) / 2

    def samples(self, sag):
        return [self.a, self.b]

    def mirrored(self, key):
        return Line(mirror_v(self.b), mirror_v(self.a), key)


class Arc:
    def __init__(self, a, b, c, r, ccw, key):
        self.a, self.b, self.c, self.r, self.ccw, self.key = a, b, c, r, ccw, key

    def _turn_to(self, p):
        d = math.atan2(p[1] - self.c[1], p[0] - self.c[0]) - math.atan2(self.a[1] - self.c[1], self.a[0] - self.c[0])
        return (d if self.ccw else -d) % (2 * math.pi)

    @property
    def sweep(self):
        return self._turn_to(self.b)

    def point(self, t):
        a0 = math.atan2(self.a[1] - self.c[1], self.a[0] - self.c[0])
        ang = a0 + (1 if self.ccw else -1) * self.sweep * t
        return (self.c[0] + self.r * math.cos(ang), self.c[1] + self.r * math.sin(ang))

    def tangent(self, p):
        t = left(unit(sub(p, self.c)))
        return t if self.ccw else mul(t, -1)

    def signed_off(self, p):  # + left of travel
        d = math.dist(p, self.c) - self.r
        return -d if self.ccw else d

    def foot(self, c):
        return add(self.c, mul(unit(sub(c, self.c)), self.r))

    def fraction(self, p):
        turn = self._turn_to(p)
        return 0.0 if turn > 2 * math.pi - 1e-9 else turn / self.sweep

    def green(self):
        """The integral of (x dy - y dx) / 2 along the arc."""
        phi = self.sweep * (1 if self.ccw else -1)
        return (0.5 * (self.c[0] * (self.b[1] - self.a[1]) - self.c[1] * (self.b[0] - self.a[0]))
                + 0.5 * self.r * self.r * phi)

    def samples(self, sag):
        """Points along the arc, no chord between two more than `sag` from it."""
        step = 2 * math.acos(max(1 - sag / self.r, -1.0))
        n = max(48, math.ceil(self.sweep / step))
        return [self.point(i / n) for i in range(n + 1)]

    def mirrored(self, key):
        return Arc(mirror_v(self.b), mirror_v(self.a), mirror_v(self.c), self.r, self.ccw, key)


def arc_by_radius(a, b, r, ccw, key):
    ch = math.dist(a, b)
    h = math.sqrt(max(r * r - ch * ch / 4, 0.0))
    c = add(mul(add(a, b), 0.5), mul(left(unit(sub(b, a))), h if ccw else -h))
    return Arc(a, b, c, r, ccw, key)


def arc_through(a, m, b, key):
    """By intersecting the perpendicular bisectors of a-m and m-b."""
    p1, d1 = mul(add(a, m), 0.5), left(sub(m, a))
    p2, d2 = mul(add(m, b), 0.5), left(sub(b, m))
    t = cross(sub(p2, p1), d2) / cross(d1, d2)
    c = add(p1, mul(d1, t))
    return Arc(a, b, c, math.dist(a, c), cross(sub(m, a), sub(b, m)) > 0, key)


class Straight(Exception):
    """A tangent arc whose end lies (nearly) on the tangent line: skipped."""


def arc_tangent(before, a, b, key):
    n = left(before.tangent(a))
    w = sub(b, a)
    if abs(dot(n, w)) <= 0.02 * math.hypot(*w):
        raise Straight
    s = dot(w, w) / (2 * dot(n, w))
    return Arc(a, b, add(a, mul(n, s)), abs(s), s > 0, key)


def _bisect(f, lo, hi, n=200):
    flo = f(lo)
    for _ in range(n):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def fillet(c1, c2, r, key):
    """The fillet of radius r between c1 (ending at the corner) and c2
    (starting there): scanning back from the corner along c1 for where the
    circle of radius r tangent to c1, on the inside of the turn, is also
    tangent to c2. `(P, Q, arc)` (its tangent points), or None."""
    s = 1 if cross(c1.tangent(c1.b), c2.tangent(c2.a)) > 0 else -1

    def centre(t):
        p = c1.point(t)
        return add(p, mul(left(c1.tangent(p)), s * r))

    def f(t):
        return c2.signed_off(centre(t)) - s * r

    steps, prev_t, fp = 4000, 1.0, f(1.0)
    for i in range(1, steps + 1):
        t = 1 - i / steps
        ft = f(t)
        if (ft > 0) != (fp > 0):
            root = _bisect(f, t, prev_t)
            c = centre(root)
            p, q = c1.point(root), c2.foot(c)
            return p, q, Arc(p, q, c, r, s > 0, key)
        prev_t, fp = t, ft
    return None


def trimmed(seg, a=None, b=None):
    out = copy.copy(seg)
    if a is not None:
        out.a = a
    if b is not None:
        out.b = b
    return out


# --- cases --------------------------------------------------------------------------------------------
#
# A case: `start`; `steps`, each (kind, to, extra, key): ("line", to, None, key), ("radius", to, (r, ccw), key),
# ("through", to, mid, key), ("tangent", to, None, key); `fillets`, {i: r} a fillet after step i; `end`,
# ("close", key, fillet r | None) or ("mirror",); `turn`, `depth`, `scale`.


def _segments(case):
    """The drawn segments, the test's own geometry."""
    out, at = [], case["start"]
    for i, (kind, to, extra, key) in enumerate(case["steps"]):
        key = i if key is None else key
        if kind == "line":
            seg = Line(at, to, key)
        elif kind == "radius":
            seg = arc_by_radius(at, to, extra[0], extra[1], key)
        elif kind == "through":
            seg = arc_through(at, extra, to, key)
        else:
            seg = arc_tangent(out[-1], at, to, key)
        out.append(seg)
        at = to
    return out


def _square(seg):
    return isinstance(seg, Line) and seg.a[1] == seg.b[1]


def _outline(case, with_fillets=True):
    """The outline as the test builds it: segments in order, each with the
    fillet `(r, key)` asked for at the corner after it; then the fillets,
    and the segments trimmed to their tangent points. None when a fillet
    is not found, or a tangent arc is all but straight."""
    try:
        segs = _segments(case)
    except Straight:
        return None
    order = sorted(case["fillets"])
    names = {i: f"fillet[{n}]" for n, i in enumerate(order)}
    after = [None] * len(segs)
    for i, r in case["fillets"].items():
        after[i] = (r, names[i])
    end = case["end"]
    if end[0] == "close":
        if math.dist(segs[-1].b, case["start"]) > 1e-12:
            segs.append(Line(segs[-1].b, case["start"], len(segs) if end[1] is None else end[1]))
            after.append(None)
        if end[2] is not None:
            after[-1] = (end[2], f"fillet[{len(order)}]")
    else:
        m = len(segs)
        copies = [s.mirrored(f"mirror[{s.key}]") for s in reversed(segs)]
        # the copy of half corner i (after segment i) is after the copy of segment i + 1
        copy_after = [None] * m
        for i in range(m - 1):
            if after[i] is not None:
                copy_after[m - 2 - i] = (after[i][0], f"mirror[{after[i][1]}]")
        full, full_after = segs + copies, after + copy_after
        if _square(segs[-1]):  # the last segment runs square into the line: one segment with its image
            full[m - 1] = Line(segs[-1].a, copies[0].b, segs[-1].key)
            full_after[m - 1] = full_after[m]
            del full[m], full_after[m]
        if _square(segs[0]):
            full[0] = Line(full[-1].a, segs[0].b, segs[0].key)
            del full[-1], full_after[-1]
        segs, after = full, full_after
    if not with_fillets:
        return segs, {}
    n = len(segs)
    made = {}
    for i in range(n):
        if after[i] is not None:
            got = fillet(segs[i], segs[(i + 1) % n], after[i][0], after[i][1])
            if got is None:
                return None
            made[i] = got
    out = []
    for i, s in enumerate(segs):
        out.append(trimmed(s, made[(i - 1) % n][1] if (i - 1) % n in made else None,
                           made[i][0] if i in made else None))
        if i in made:
            out.append(made[i][2])
    return out, made


def _fillet_fits(case):
    """Whether every fillet is found, its tangent points within 40% of
    each segment next to it, at a corner turning between 0.1 rad and 0.1
    rad short of a reversal."""
    plain, got = _outline(case, with_fillets=False), _outline(case)
    if plain is None or got is None:
        return False
    plain = plain[0]
    _, made = got
    n = len(plain)
    for i, (p, q, _) in made.items():
        a, b = plain[i], plain[(i + 1) % n]
        turn = abs(math.atan2(cross(a.tangent(a.b), b.tangent(b.a)), dot(a.tangent(a.b), b.tangent(b.a))))
        if not 0.1 < turn < math.pi - 0.1 or a.fraction(p) < 0.6 or b.fraction(q) > 0.4:
            return False
    return True


def _star(draw, k, scale, centre, half):
    """k corners around `centre` in angular order: all round (a closed
    outline), or from -90deg to 90deg (a half profile, first and last on
    the v axis through the centre, u = 0)."""
    pts = []
    for i in range(k):
        if half:
            a = -math.pi / 2 + math.pi * (i + draw(st.floats(-0.2, 0.2)) * (0 < i < k - 1)) / (k - 1)
        else:
            a = 2 * math.pi / k * (i + draw(st.floats(-0.2, 0.2)))
        r = draw(st.floats(8, 20)) * scale
        pts.append((centre[0] + r * math.cos(a), centre[1] + r * math.sin(a)))
    if half:
        pts[0], pts[-1] = (0.0, pts[0][1]), (0.0, pts[-1][1])
    return pts


def _step(draw, a, b, i, first):
    kind = draw(st.sampled_from(["line", "line", "radius", "through"] + ([] if first else ["tangent"])))
    key = draw(st.sampled_from([None, None, f"s{i}"]))
    if kind in ("line", "tangent"):
        return (kind, b, None, key)
    bulge = draw(st.floats(0.02, 0.3)) * draw(st.sampled_from([1, -1]))  # sagitta / chord, + to the right (out)
    c = math.dist(a, b)
    s = bulge * c
    r = (c * c / 4 + s * s) / (2 * abs(s))
    if kind == "radius":
        return (kind, b, (r, bulge > 0), key)
    n = (sub(b, a)[1] / c, -sub(b, a)[0] / c)
    return (kind, b, add(mul(add(a, b), 0.5), mul(n, s)), key)


@st.composite
def cases(draw):
    mirrored = draw(st.integers(0, 2)) == 0
    k = draw(st.integers(3, 6) if mirrored else st.integers(3, 8))
    scale = draw(st.sampled_from([1.0, 1.0, 0.1, 30.0]))
    centre = (0.0 if mirrored else draw(st.floats(-10, 10)) * scale, draw(st.floats(-10, 10)) * scale)
    pts = _star(draw, k, scale, centre, mirrored)
    if mirrored:
        if draw(st.booleans()):  # the first segment square to the mirror line: merged with its image
            pts[1] = (pts[1][0], pts[0][1])
        if draw(st.booleans()):
            pts[-2] = (pts[-2][0], pts[-1][1])
    last = k - 1 if mirrored else k
    drawn = last if mirrored or draw(st.booleans()) else last - 1  # the rest is close()'s line
    steps = [_step(draw, pts[i], pts[(i + 1) % k], i, i == 0) for i in range(drawn)]
    if mirrored:
        for end in (0, len(steps) - 1):
            if pts[end][1] == pts[end + 1][1]:
                steps[end] = ("line", steps[end][1], None, steps[end][3])
    case = {"start": pts[0], "steps": steps, "fillets": {}, "turn": draw(st.sampled_from([0.0, 30.0, -75.0, 140.0])),
            "depth": draw(st.floats(1, 20)), "scale": scale,
            "end": ("mirror",) if mirrored else ("close", draw(st.sampled_from([None, "back"])) if drawn < k else None,
                                                  None)}
    corners = range(len(steps) if mirrored else len(steps) - 1)
    for i in corners:
        if mirrored and i == len(steps) - 1 and steps[-1][0] == "line" and steps[-1][1][1] == pts[-2][1]:
            continue  # a merged seam has no corner
        if draw(st.integers(0, 2)) == 0:
            size = min(math.dist(pts[i], pts[i + 1]), math.dist(pts[i + 1], pts[(i + 2) % k]))
            case["fillets"][i] = draw(st.floats(0.02, 0.25)) * size
            if not _fillet_fits(case):
                del case["fillets"][i]
    if not mirrored and draw(st.integers(0, 3)) == 0:
        size = math.dist(pts[0], pts[1])
        case["end"] = ("close", case["end"][1], draw(st.floats(0.02, 0.2)) * size)
        if not _fillet_fits(case):
            case["end"] = ("close", case["end"][1], None)
    return case


def _sketch(case):
    path = Sketch.path(start=(case["start"][0] * mm, case["start"][1] * mm))
    for i, (kind, to, extra, key) in enumerate(case["steps"]):
        to = (to[0] * mm, to[1] * mm)
        if kind == "line":
            path = path.line_to(to, key=key)
        elif kind == "tangent":
            path = path.tangent_arc_to(to, key=key)
        elif kind == "radius":
            path = path.arc_to(to, radius=extra[0] * mm, ccw=extra[1], key=key)
        else:
            path = path.arc_to(to, through=(extra[0] * mm, extra[1] * mm), key=key)
        if i in case["fillets"]:
            path = path.fillet(case["fillets"][i] * mm)
    end = case["end"]
    if end[0] == "mirror":
        return path.mirror("v")
    return path.close(key=end[1], fillet=None if end[2] is None else end[2] * mm)


# --- the classifier -----------------------------------------------------------------------------------


def _proper_cross(a, b, c, d):
    o1, o2 = cross(sub(b, a), sub(c, a)), cross(sub(b, a), sub(d, a))
    o3, o4 = cross(sub(d, c), sub(a, c)), cross(sub(d, c), sub(b, c))
    return o1 * o2 < 0 and o3 * o4 < 0


def _point_segment(p, a, b):
    ab, ap = sub(b, a), sub(p, a)
    t = max(0.0, min(1.0, dot(ab, ap) / dot(ab, ab)))
    return math.dist(p, add(a, mul(ab, t)))


def _crossing(a, b, c, d):
    t = cross(sub(c, a), sub(d, c)) / cross(sub(b, a), sub(d, c))
    return add(a, mul(sub(b, a), t))


def _classify(case, outline):
    """`("crosses", {pairs of keys that may be named})`, `("simple", None)`
    (every pair of non-adjacent segments 0.05mm apart at scale 1, adjacent
    ones meeting only at their corner) or `("near", None)` (also a corner
    turning within 0.1 rad of a full reversal, or crossings found only
    within 0.05mm of a corner, where the samples cannot tell which of the
    corner's two segments is crossed). A crossing near a corner may be
    named with either segment at that corner."""
    near = 0.05 * case["scale"]
    k = len(outline)
    for i in range(k):
        a, b = outline[i], outline[(i + 1) % k]
        d1, d2 = a.tangent(a.b), b.tangent(b.a)
        if abs(math.atan2(cross(d1, d2), dot(d1, d2))) > math.pi - 0.1:
            return "near", None
    lines = [s.samples(near / 10) for s in outline]
    corners = [(outline[i].b, (i, (i + 1) % k)) for i in range(k)]
    gap, pairs, clear = math.inf, set(), False
    for i in range(k):
        for j in range(i + 1, k):
            adjacent = j == i + 1 or (i == 0 and j == k - 1)
            si, sj = list(zip(lines[i], lines[i][1:])), list(zip(lines[j], lines[j][1:]))
            for x, (a, b) in enumerate(si):
                for y, (c, d) in enumerate(sj):
                    if adjacent and ((j == i + 1 and x == len(si) - 1 and y == 0)
                                     or (i == 0 and j == k - 1 and x == 0 and y == len(sj) - 1)):
                        continue  # the two sample pieces at their shared corner
                    if _proper_cross(a, b, c, d):
                        at = _crossing(a, b, c, d)
                        crossed = {(i, j)}
                        for v, (p, q) in corners:
                            if math.dist(at, v) < near:  # also the other segment at that corner
                                crossed |= {(x, y) for x in (i, j) for y in (p, q) if x != y}
                        clear = clear or len(crossed) == 1
                        pairs |= {frozenset((str(outline[x].key), str(outline[y].key))) for x, y in crossed}
                    elif not adjacent:
                        gap = min(gap, _point_segment(a, c, d), _point_segment(c, a, b))
    if pairs:
        return ("crosses", pairs) if clear else ("near", None)
    return ("simple" if gap > 0.05 * case["scale"] else "near"), None


# --- the test -----------------------------------------------------------------------------------------


def _placed(p, turn):
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return (c * p[0] - s * p[1], s * p[0] + c * p[1])


def _cylinder(face):
    s = BRepAdaptor_Surface(face)
    assert s.GetType() == GeomAbs_Cylinder
    cyl = s.Cylinder()
    return cyl.Radius(), (cyl.Location().X(), cyl.Location().Y())


_MEETS = re.compile(r"path (?:segment )?(\S+) (?:meets|folds back along) (?:segment )?(\S+)$")

# forced crossings, so the refusal runs in the ci profile too: a triangle whose first side bows in across the
# other two; a half profile whose middle corner reaches across the mirror line; a filleted outline whose last
# arc swings out across its first side
CROSSING = [
    {"start": (10.0, 0.0), "steps": [("radius", (-5.0, 8.66), (9.0, False), "bow"), ("line", (-5.0, -8.66), None, None)],
     "fillets": {}, "end": ("close", None, None), "turn": 0.0, "depth": 2.0, "scale": 1.0},
    {"start": (0.0, -10.0), "steps": [("line", (8.0, -10.0), None, "foot"), ("line", (-3.0, 0.0), None, "over"),
                                      ("line", (6.0, 10.0), None, None), ("line", (0.0, 12.0), None, None)],
     "fillets": {0: 1.0}, "end": ("mirror",), "turn": 30.0, "depth": 2.0, "scale": 1.0},
    {"start": (0.0, 0.0), "steps": [("line", (20.0, 0.0), None, None), ("line", (20.0, 10.0), None, None),
                                    ("through", (0.0, 10.0), (10.0, -6.0), "swing")],
     "fillets": {0: 2.0}, "end": ("close", None, None), "turn": 0.0, "depth": 2.0, "scale": 1.0},
]


# found by the fuzz profile: a tangent arc looping round to cross segment 3 0.01mm past its corner with segment 2
# (the implementation named 3 and 1, rightly; the samples had put the crossing on 2)
LOOP = {"start": (0.0, -14.125),
        "steps": [("radius", (12.536665044114667, -13.900490319919417), (8.536374836881691, False), None),
                  ("tangent", (7.677952297254859, -2.2470087941703354), None, None),
                  ("line", (8.262303485314145, 2.6845851386323556), None, None),
                  ("line", (4.702282018339785, 6.47213595499958), None, None), ("line", (0.0, 8.0), None, None)],
        "fillets": {4: 1.2360679774997898}, "turn": 0.0, "depth": 1.0, "scale": 1.0, "end": ("mirror",)}


@example(case=LOOP)
@example(case=CROSSING[0])
@example(case=CROSSING[1])
@example(case=CROSSING[2])
@given(case=cases())
def test_random_paths_build_their_oracle_or_are_refused(case):
    got = _outline(case)
    assume(got is not None)
    outline, _ = got
    verdict, pairs = _classify(case, outline)
    event(verdict)
    event("mirrored" if case["end"][0] == "mirror" else "closed")
    for j, s in enumerate(outline):
        if isinstance(s, Arc) and str(s.key).startswith(("fillet[", "mirror[fillet[")):
            sides = sorted(type(x).__name__.lower() for x in (outline[j - 1], outline[(j + 1) % len(outline)]))
            event(f"a {'-'.join(sides)} fillet")
    if case["end"][0] == "mirror" and not any(str(s.key) == "mirror[0]" or str(s.key).startswith("mirror[s0")
                                              for s in outline):
        event("a merged first segment")
    assume(verdict != "near")
    if verdict == "crosses":
        with pytest.raises(InvalidSketchError) as exc:
            _sketch(case)
        assert exc.value.code == "invalid-sketch"
        named = _MEETS.fullmatch(str(exc.value))
        assert named is not None, str(exc.value)
        assert frozenset(named.groups()) in pairs, (str(exc.value), pairs)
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
    # a signed area: negative for an outline drawn clockwise, which is built all the same (outward is then left)
    signed = sum(s.green() for s in outline)
    assert volume(shape) == pytest.approx(abs(signed) * case["depth"], rel=1e-7)
    out = 1 if signed > 0 else -1
    assert set(sketch.keys) == {s.key for s in outline}
    tol = 1e-6 * case["scale"]
    for s in outline:
        face = built.faces(part.prism.side[s.key]).one().face
        if isinstance(s, Line):
            d = unit(sub(s.b, s.a))
            n = _placed((out * d[1], -out * d[0]), case["turn"])
            assert plane_normal(face) == pytest.approx((n[0], n[1], 0.0), abs=1e-6), s.key
        else:
            radius, at = _cylinder(face)
            assert radius == pytest.approx(s.r, rel=1e-7), s.key
            assert at == pytest.approx(_placed(s.c, case["turn"]), abs=max(tol, 1e-7 * s.r)), s.key


def test_the_forced_crossings_do_cross():
    """The `@example` cases are crossings by the test's own classifier."""
    for case in CROSSING:
        outline, _ = _outline(case)
        assert _classify(case, outline)[0] == "crosses"
