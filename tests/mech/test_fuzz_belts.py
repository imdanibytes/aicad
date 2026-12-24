"""Fuzzing G2b's belts (G2b spec §2, §9.2): random pulley layouts round which a belt is solved at its pitch line.

The path solver (`aicad.kits.mech.belt_path`, pure Python):
- a closed loop round wraps in convex position, each wrapped counterclockwise in order round the hull, is the
  perimeter of the convex hull of its pitch circles (brute force: the hull of points sampled on each circle); two
  wraps are the open-belt formula 2·sqrt(C² - (r1 - r2)²) + π(r1 + r2) + 2(r1 - r2)·asin((r1 - r2)/C); its signed
  arcs sum to one turn; every span is tangent to both pitch circles it joins, each centre on the side its sense says;
- the same layout mirrored (clockwise, senses -1), rotated and moved, its wraps listed from another one, or listed
  the other way round (senses flipped) is the same length with the same wraps' arcs;
- an open belt clamped at two points on one of that loop's spans is the loop less the clamps' gap, its wraps' arcs
  the loop's;
- a serpentine loop (a back idler pressed into a span) is tangent everywhere and turns once, or is refused with a
  `PathError`, never another exception.

The kernel (`aicad.kits.mech.kernel.belts.solve_belt`, real `Pulley` and `Idler` parts placed at random):
- a closed loop solves to its closed form, and re-solved per pose (the sweep's world transforms) keeps that length
  when the whole loop moves rigidly (a turn about any vertical axis and a shift), and takes the new closed form when
  one wrap alone moves along the line of centres;
- an open belt clamped on its top run keeps its length (the loop less the clamps' gap) wherever the carriage moves
  along the run, while both clamps stay between the tangent points."""
import math

import pytest
from hypothesis import assume, event, given, settings
from hypothesis import strategies as st

from aicad.kits.mech.belt_path import Circle2, PathError, Point2, solve
from tests.helpers import swept_in_full

TAU = 2 * math.pi

# --- oracles ---------------------------------------------------------------------------------------------------


def _hull(points: list) -> list:
    """Andrew's monotone chain: the convex hull's vertices, counterclockwise."""
    pts = sorted(set(points))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


SAMPLES = 1440  # per circle: an inscribed polygon's perimeter is short of the circle's by 2πr·(π/N)²/6, 2e-5mm at r 15


def _sampled(circles) -> list:
    return [(c[0] + r * math.cos(TAU * k / SAMPLES), c[1] + r * math.sin(TAU * k / SAMPLES))
            for c, r in circles for k in range(SAMPLES)]


def _hull_perimeter(circles) -> float:
    """The convex hull of the discs, by brute force: of points sampled round each circle."""
    hull = _hull(_sampled(circles))
    return sum(math.dist(a, b) for a, b in zip(hull, hull[1:] + hull[:1]))


def _on_hull(circles) -> bool:
    """Every disc reaches the hull of the others (by more than 0.05mm): each one the belt must wrap."""
    for i, (c, r) in enumerate(circles):
        others = [x for j, x in enumerate(circles) if j != i]
        hull = _hull(_sampled(others))
        inside = all((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) >= (r + 0.05) * math.dist(a, b)
                     for a, b in zip(hull, hull[1:] + hull[:1]))
        if inside:
            return False
    return True


def _two_pulleys(r1: float, r2: float, c: float) -> float:
    return 2 * math.sqrt(c * c - (r1 - r2) ** 2) + math.pi * (r1 + r2) + 2 * (r1 - r2) * math.asin((r1 - r2) / c)


def _tangent_everywhere(path, wraps, closed: bool):
    """Each span leaves one pitch circle and meets the next square to their radii, each centre on the side its sense
    puts it (left of the belt's direction for +1)."""
    n = len(wraps)
    for k, span in enumerate(path.spans):
        joins = [(k, "start"), ((k + 1) % n, "end")] if closed else [(k - 1, "start"), (k, "end")]
        d = span.direction
        for i, which in joins:
            if not 0 <= i < n or span.length < 1e-9:
                continue
            c = wraps[i]
            p = getattr(span, which)
            rel = (c.centre[0] - p[0], c.centre[1] - p[1])
            assert math.hypot(*rel) == pytest.approx(c.r, abs=1e-7), (k, i)
            assert rel[0] * d[0] + rel[1] * d[1] == pytest.approx(0.0, abs=1e-7), (k, i)
            left = d[0] * rel[1] - d[1] * rel[0]
            assert left * c.sense == pytest.approx(c.r, abs=1e-7), (k, i)


# --- layouts ---------------------------------------------------------------------------------------------------

radius = st.floats(3.0, 15.0)


@st.composite
def convex_layouts(draw, low=2, high=5):
    """2-5 circles round an ellipse, in counterclockwise order, apart (a 1mm gap at least) and each on the hull."""
    n = draw(st.integers(low, high))
    a, b = draw(st.floats(40.0, 160.0)), draw(st.floats(40.0, 160.0))
    gaps = draw(st.lists(st.floats(0.3, 1.0), min_size=n, max_size=n))
    total = sum(gaps)
    start = draw(st.floats(0.0, TAU))
    angles, acc = [], start
    for g in gaps:
        angles.append(acc)
        acc += TAU * g / total
    circles = [((a * math.cos(t), b * math.sin(t)), draw(radius)) for t in angles]
    for i, (c, r) in enumerate(circles):
        for d, s in circles[i + 1:]:
            assume(math.dist(c, d) > r + s + 1.0)
    assume(_on_hull(circles))
    return circles


def _wraps(circles, sense=1):
    return [Circle2(c, r, sense) for c, r in circles]


def _signed_turn(path) -> float:
    """The belt's total turning round a closed loop: each arc's sweep (a span turns nothing)."""
    return sum(a.sweep for a in path.arcs)


def _moved(circles, turn: float, shift: tuple):
    cs, sn = math.cos(turn), math.sin(turn)
    return [((c[0] * cs - c[1] * sn + shift[0], c[0] * sn + c[1] * cs + shift[1]), r) for c, r in circles]


# --- the path solver -----------------------------------------------------------------------------------------------


@given(convex_layouts())
def test_a_closed_loop_round_a_convex_layout_is_the_hull_of_its_pitch_circles(circles):
    path = solve(_wraps(circles), None)
    assert path.closed and len(path.arcs) == len(circles)
    assert path.length == pytest.approx(_hull_perimeter(circles), abs=1e-3)
    if len(circles) == 2:
        (c1, r1), (c2, r2) = circles
        assert path.length == pytest.approx(_two_pulleys(r1, r2, math.dist(c1, c2)), abs=1e-9)
    assert _signed_turn(path) == pytest.approx(TAU, abs=1e-6)
    assert all(a.sweep > 0 for a in path.arcs)
    _tangent_everywhere(path, _wraps(circles), closed=True)


@given(convex_layouts(), st.floats(-math.pi, math.pi), st.tuples(st.floats(-500, 500), st.floats(-500, 500)),
       st.integers(0, 4))
def test_a_loops_length_and_arcs_hold_however_it_is_drawn(circles, turn, shift, first):
    path = solve(_wraps(circles), None)
    arcs = [a.degrees for a in path.arcs]
    n = len(circles)
    # turned and moved
    moved = solve(_wraps(_moved(circles, turn, shift)), None)
    assert moved.length == pytest.approx(path.length, abs=1e-7)
    assert [a.degrees for a in moved.arcs] == pytest.approx(arcs, abs=1e-7)
    # mirrored: clockwise round the mirrored hull
    mirror = [((c[0], -c[1]), r) for c, r in circles]
    mirrored = solve(_wraps(mirror, -1), None)
    assert mirrored.length == pytest.approx(path.length, abs=1e-7)
    assert _signed_turn(mirrored) == pytest.approx(-TAU, abs=1e-9)
    assert [a.degrees for a in mirrored.arcs] == pytest.approx(arcs, abs=1e-7)
    # listed from another wrap
    k = first % n
    rolled = solve(_wraps(circles[k:] + circles[:k]), None)
    assert rolled.length == pytest.approx(path.length, abs=1e-7)
    assert [a.degrees for a in rolled.arcs] == pytest.approx(arcs[k:] + arcs[:k], abs=1e-7)
    # listed the other way round: the same belt, clockwise
    back = solve(_wraps(circles[::-1], -1), None)
    assert back.length == pytest.approx(path.length, abs=1e-7)
    assert [a.degrees for a in back.arcs] == pytest.approx(arcs[::-1], abs=1e-7)


@given(convex_layouts(), st.integers(0, 4), st.floats(0.05, 0.45), st.floats(0.55, 0.95))
def test_an_open_belt_clamped_on_a_span_is_the_loop_less_the_clamps_gap(circles, which, f0, f1):
    """Clamps at fractions f0 < f1 along the loop's span k (from wrap k to wrap k + 1): the open belt leaves the
    clamp at f1 toward wrap k + 1, goes round every wrap and reaches the clamp at f0 from wrap k."""
    loop = solve(_wraps(circles), None)
    n = len(circles)
    k = which % n
    span = loop.spans[k]
    assume(span.length > 2.0)
    at = [(span.start[0] + f * (span.end[0] - span.start[0]), span.start[1] + f * (span.end[1] - span.start[1]))
          for f in (f0, f1)]
    order = circles[k + 1:] + circles[:k + 1]  # from wrap k + 1 round to wrap k
    path = solve(_wraps(order), (Point2(at[1]), Point2(at[0])))
    gap = math.dist(*at)
    assert path.length == pytest.approx(loop.length - gap, abs=1e-7)
    arcs = [a.degrees for a in loop.arcs]
    assert [a.degrees for a in path.arcs] == pytest.approx(arcs[k + 1:] + arcs[:k + 1], abs=1e-7)
    assert sum(s.length for s in path.spans) == pytest.approx(sum(s.length for s in loop.spans) - gap, abs=1e-7)


@given(convex_layouts(low=2, high=4), st.integers(0, 3), st.floats(0.2, 0.8), st.floats(-3.0, 12.0),
       st.floats(3.0, 12.0))
def test_a_serpentine_loop_is_tangent_and_turns_once_or_is_refused(circles, which, along, press, r):
    """A back idler (sense -1) of radius r put on span k's outside at `along`, its rim `press` into the run (a
    negative press: clear of it): solved, every span is tangent and the loop turns once; else a PathError."""
    loop = solve(_wraps(circles), None)
    k = which % len(circles)
    span = loop.spans[k]
    d = span.direction
    out = (d[1], -d[0])  # the loop's outside: right of a counterclockwise belt
    p = (span.start[0] + along * (span.end[0] - span.start[0]), span.start[1] + along * (span.end[1] - span.start[1]))
    centre = (p[0] + out[0] * (r - press), p[1] + out[1] * (r - press))
    wraps = _wraps(circles)
    wraps.insert(k + 1, Circle2(centre, r, -1))
    try:
        path = solve(wraps, None)
    except PathError as err:
        event(f"refused: {str(err)[:30]}")
        return
    event("solved")
    _tangent_everywhere(path, wraps, closed=True)
    assert _signed_turn(path) == pytest.approx(TAU, abs=1e-6)
    assert path.arcs[k + 1].sweep <= 1e-12  # the back idler turns the belt clockwise
    if press > 1e-6:  # pressed in: the belt is longer than the loop it deflects
        assert path.length > loop.length
    if -press > 1e-6:  # clear of the run: refused, never a belt looped round it the wrong way
        raise AssertionError(f"a back idler {-press:g}mm clear of the run was solved: {path}")


@given(st.lists(st.tuples(st.tuples(st.floats(-100, 100), st.floats(-100, 100)), radius, st.sampled_from([1, -1])),
                min_size=2, max_size=5))
def test_any_closed_layout_is_a_simple_loop_or_refused(wraps):
    """Any 2-5 circles in any senses: refused (PathError), or a loop tangent everywhere that turns once (a simple
    closed curve: +-360deg; a belt looped round a wrap turns more), no two spans crossing, its length its pieces'."""
    from aicad.kits.mech.belt_path import crossing

    circles = [Circle2(c, r, s) for c, r, s in wraps]
    for i, a in enumerate(circles):  # wraps apart: two pulleys cannot share the plane's room
        for b in circles[i + 1:]:
            assume(math.dist(a.centre, b.centre) > a.r + b.r + 0.5)
    try:
        path = solve(circles, None)
    except PathError as err:
        event(f"refused: {str(err)[:30]}")
        return
    event(f"solved: {len(circles)} wraps")
    _tangent_everywhere(path, circles, closed=True)
    assert abs(_signed_turn(path)) == pytest.approx(TAU, abs=1e-6), [a.degrees for a in path.arcs]
    assert crossing(path) is None
    assert path.length == pytest.approx(sum(s.length for s in path.spans) + sum(a.length for a in path.arcs))


# --- the kernel: real pulleys placed at random, re-solved per pose ------------------------------------------------

PLANES = {16: 9.5, 20: 10.0}  # Pulley(n)'s belt mid-plane over its base
FLANGE = 9.0  # mm: more than a 20T pulley's flange radius: wraps this far apart (and a 1mm gap) never touch


def _pitch_r(teeth: int) -> float:
    return teeth * 2.0 / TAU  # GT2: a 2mm pitch round the pitch circle


def _budget(n: int) -> int:
    """`n` examples under the `ci` profile (each one builds real pulleys); the profile's own count under `fuzz`."""
    return n if settings.default.max_examples <= 25 else settings.default.max_examples


@st.composite
def pulley_layouts(draw):
    """2-3 pulleys (16T or 20T) round an ellipse, counterclockwise, flanges apart, each on the pitch circles' hull."""
    n = draw(st.integers(2, 3))
    teeth = draw(st.lists(st.sampled_from([16, 20]), min_size=n, max_size=n))
    a, b = draw(st.floats(40.0, 120.0)), draw(st.floats(40.0, 120.0))
    start = draw(st.floats(0.0, TAU))
    gaps = draw(st.lists(st.floats(0.4, 1.0), min_size=n, max_size=n))
    angles, acc = [], start
    for g in gaps:
        angles.append(acc)
        acc += TAU * g / sum(gaps)
    centres = [(round(a * math.cos(t), 3), round(b * math.sin(t), 3)) for t in angles]
    for i, c in enumerate(centres):
        for d in centres[i + 1:]:
            assume(math.dist(c, d) > 2 * FLANGE + 1.0)
    assume(_on_hull([(c, _pitch_r(t)) for c, t in zip(centres, teeth)]))
    return list(zip(centres, teeth))


def _loop(layout, stroke=None):
    """The layout's pulleys (`p0`, `p1`, ...) on one belt plane, a closed loop round them; `stroke` ((dx, dy),
    length): a plate under them that a slide moves, carrying every pulley."""
    from aicad import Assembly, Box, Part, mm
    from aicad.kits import mech
    from aicad.kits.mech import Pulley

    class Plate(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 2 * mm).at(0 * mm, 0 * mm, -30 * mm)

    class Loop(Assembly):
        def build(self):
            for i, ((x, y), t) in enumerate(layout):
                setattr(self, f"p{i}", Pulley(t).at(x * mm, y * mm, (10.0 - PLANES[t]) * mm))
            self.plate = Plate()
            self.belt = mech.Belt([(getattr(self, f"p{i}"), "ccw") for i in range(len(layout))], closed=True)

        def checks(self):
            if stroke is not None:
                (dx, dy), length = stroke
                slide = mech.Slide(self.plate, along=(dx, dy, 0.0), range=(0 * mm, length * mm),
                                   carried=[getattr(self, f"p{i}") for i in range(len(layout))])
                yield mech.turns_ok(self, slide, name="carried")

    return Loop()


def _trsf(turn: float, pivot: tuple, shift: tuple):
    """A turn about the vertical axis through `pivot`, then a shift in the plane: a world transform."""
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

    rot, move = gp_Trsf(), gp_Trsf()
    rot.SetRotation(gp_Ax1(gp_Pnt(pivot[0], pivot[1], 0.0), gp_Dir(0.0, 0.0, 1.0)), turn)
    move.SetTranslation(gp_Vec(shift[0], shift[1], 0.0))
    return move.Multiplied(rot)


@settings(max_examples=_budget(12))
@given(pulley_layouts(), st.floats(-math.pi, math.pi), st.tuples(st.floats(-60, 60), st.floats(-60, 60)),
       st.tuples(st.floats(-60, 60), st.floats(-60, 60)), st.integers(0, 2),
       st.tuples(st.floats(-12, 12), st.floats(-12, 12)), st.floats(-math.pi, math.pi), st.floats(5, 60))
def test_a_closed_loop_of_pulleys_is_re_solved_per_pose(layout, turn, pivot, shift, which, nudge, heading, length):
    from aicad import build
    build = swept_in_full(build)  # check levels: the certified sweep
    from aicad.kits.mech.kernel.belts import solve_belt

    stroke = ((math.cos(heading), math.sin(heading)), length)
    result = build(_loop(layout, stroke))
    assert not [d.message for d in result.diagnostics if d.level == "error"]
    node, belt = result.built, result.built.part.belt
    circles = [(c, _pitch_r(t)) for c, t in layout]
    solved = solve_belt(node, belt)
    assert solved.length == pytest.approx(_hull_perimeter(circles), abs=1e-3)
    if len(layout) == 2:
        (c1, r1), (c2, r2) = circles
        assert solved.length == pytest.approx(_two_pulleys(r1, r2, math.dist(c1, c2)), abs=1e-6)
    names = [f"p{i}" for i in range(len(layout))]
    # the whole loop moved rigidly: the same length, the same arcs
    rigid = solve_belt(node, belt, {n: _trsf(turn, pivot, shift) for n in names})
    assert rigid.length == pytest.approx(solved.length, abs=1e-6)
    assert [rigid.arc_deg(i) for i in range(len(names))] == pytest.approx(
        [solved.arc_deg(i) for i in range(len(names))], abs=1e-6)
    # one wrap moved alone: the loop re-solved round where it now is (the path solver's own answer there)
    k = which % len(layout)
    moved = [((c[0] + nudge[0], c[1] + nudge[1]) if i == k else c, r) for i, (c, r) in enumerate(circles)]
    try:
        want = solve(_wraps(moved), None).length
    except PathError:
        want = None
    if want is not None:
        got = solve_belt(node, belt, {names[k]: _trsf(0.0, (0.0, 0.0), nudge)})
        assert got.length == pytest.approx(want, abs=1e-6)
        if len(layout) == 2:
            (c1, r1), (c2, r2) = moved
            assert got.length == pytest.approx(_two_pulleys(r1, r2, math.dist(c1, c2)), abs=1e-6)
    # a stroke carrying every pulley: the band re-solved at every step, nothing in its way
    [carried] = [c for c in result.checks if c.name == "carried"]
    assert carried.status == "pass" and "belt re-solved at every step" in carried.message, carried.message


def _axis(c: float, a: float, b: float, lo: float, hi: float):
    """A 20T pulley at the origin and a 20T idler `c` along x, an open belt clamped on the top run at x `a` and `b`
    (a carriage's two clamp frames, its block well clear of the pulleys), a slide over (lo, hi) built at 0."""
    from aicad import Assembly, Box, Datum, Part, deg, mm
    from aicad.kits import mech
    from aicad.kits.mech import Idler, Pulley

    r = _pitch_r(20)

    class Carriage(Part):
        process = "fdm"

        def build(self):
            self.block = Box(10 * mm, 10 * mm, 4 * mm).at((a + b) / 2 * mm, r * mm + 40 * mm, 8 * mm)
            self.a = Datum.frame(at=(a * mm, r * mm, 10 * mm), normal="+z", turn=180 * deg)
            self.b = Datum.frame(at=(b * mm, r * mm, 10 * mm), normal="+z")
            self.port("clamp_a", self.a)
            self.port("clamp_b", self.b)

    class Axis(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(c * mm, 0 * mm, 5.75 * mm)
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                  ends=(self.carriage.clamp_a, self.carriage.clamp_b))

        def checks(self):
            yield mech.turns_ok(self, mech.Slide(self.carriage, along="+x", range=(lo * mm, hi * mm), at=0 * mm),
                             name="stroke")

    return Axis()


@st.composite
def open_axes(draw):
    c = draw(st.integers(120, 300))
    a = draw(st.integers(20, c // 2 - 10))
    b = a + draw(st.integers(10, 40))
    lo = -draw(st.integers(0, a + 15))
    hi = draw(st.integers(1, c - b + 15))
    return c, a, b, lo, hi


@settings(max_examples=_budget(12))
@given(open_axes(), st.floats(0, 1))
def test_an_open_belt_keeps_its_length_as_its_carriage_runs_along_the_run(axis, at):
    """The loop less the clamps' gap, 2c + 2πR - (b - a), at every position that keeps both clamps between the
    tangent points (x 0 and c); the stroke passes, re-solving the band, exactly when it keeps them there."""
    from aicad import build
    build = swept_in_full(build)  # check levels: the certified sweep
    from aicad.kits.mech.kernel.belts import solve_belt

    c, a, b, lo, hi = axis
    result = build(_axis(c, a, b, lo, hi))
    assert not [d.message for d in result.diagnostics if d.level == "error"]
    node, belt = result.built, result.built.part.belt
    want = 2 * c + TAU * _pitch_r(20) - (b - a)
    assert solve_belt(node, belt).length == pytest.approx(want, abs=1e-6)
    inside = (max(lo, -a + 0.01), min(hi, c - b - 0.01))  # the positions with both clamps on the run
    if inside[0] < inside[1]:
        d = inside[0] + at * (inside[1] - inside[0])
        moved = solve_belt(node, belt, {"carriage": _trsf(0.0, (0.0, 0.0), (d, 0.0))})
        assert moved.length == pytest.approx(want, abs=1e-6), d
    [stroke] = [ch for ch in result.checks if ch.name == "stroke"]
    past = max(-a - lo, hi - (c - b))  # how far a clamp runs past its wrap's tangent point (<= 0: never)
    if past < 0:
        assert stroke.status == "pass" and "belt re-solved at every step" in stroke.message, stroke.message
    else:  # a clamp onto or past its tangent point (B12, R1 batch 10: a millimetre or two past it passed)
        assert stroke.status == "fail" and "axis.belt" in stroke.message, stroke.message


@pytest.mark.parametrize("axis_name", ["+z", "-z", "+x", "-x", "+y", "-y"])
@pytest.mark.parametrize("turn", [0.0, 3.0])
def test_an_open_belt_axis_turned_over_reads_as_flat(axis_name, turn):
    """B1 (R1 batch 10): the flat-vs-placed twin. The senses are read in the declaring assembly's axes, so the axis
    mounted upside down or on a -x/-y face gives the flat stroke's verdict and message (it failed on a 3.2mm length
    change at lo -10, and 'pulley lies behind the clamp' at lo -19)."""
    from aicad import Assembly, build, deg, mm
    build = swept_in_full(build)  # check levels: the certified sweep

    for lo in (-10, -19):
        class Outer(Assembly):
            def build(self):
                self.axis = _axis(120, 20, 30, lo, 1).at(3 * mm, -4 * mm, 5 * mm, axis=axis_name, turn=turn * deg)

        [flat] = [ch for ch in build(_axis(120, 20, 30, lo, 1)).checks if ch.name == "stroke"]
        [placed] = [ch for ch in build(Outer()).checks if ch.name == "stroke"]
        assert flat.status == "pass", flat.message
        assert (placed.status, placed.code, placed.message) == (flat.status, flat.code, flat.message)


def _stroke(lo: float):
    from aicad import build
    build = swept_in_full(build)  # check levels: the certified sweep

    [stroke] = [ch for ch in build(_axis(120, 20, 30, lo, 1)).checks if ch.name == "stroke"]
    return stroke


def test_a_stroke_past_the_tangent_point_fails_as_one_onto_it():
    """B12 (R1 batch 10): a stroke ending with a clamp exactly on its pulley's tangent point fails ('too close'), but
    a longer one taking it 1-2mm past passed, the belt bent ~17-35deg at the clamp's mouth, its length changed under
    the 0.162mm limit. A clamp past where its span met its wrap as built fails, naming how far."""
    onto = _stroke(-20)  # clamp_a (built at x 20) taken to x 0: the 20T pulley's tangent point
    assert onto.status == "fail" and "too close" in onto.message, onto.message
    for lo in (-20.5, -21, -22):  # the same stroke and more: clamp_a 0.5 to 2mm past the tangent point
        longer = _stroke(lo)
        assert longer.status == "fail", (lo, longer.message)
        assert f"carriage.clamp_a has run {-20 - lo:g}mm past the tangent point of its wrap" in longer.message, \
            longer.message


# --- belt_ok's per-wrap rules: any wraps, in any order ------------------------------------------------------------


@st.composite
def wrap_lists(draw):
    """2-5 wraps in any order: pulleys (loaded), toothed or smooth idlers, bearing stacks, each wrapped either way,
    its face 3-16mm (half the draws 12mm or more, wide enough for any need, so whole belts hold as often as not),
    flanged or not; one toothed at least (`mech.Belt` refuses a belt without)."""
    from types import SimpleNamespace

    from aicad.kits.mech.belt import WrapSpec

    wraps = []
    for i in range(draw(st.integers(2, 5))):
        kind = draw(st.sampled_from(["pulley", "idler", "bearing"]))
        teeth = draw(st.sampled_from([16, 20])) if kind == "pulley" else (
            draw(st.sampled_from([None, 20])) if kind == "idler" else None)
        od = teeth * 2 / math.pi - 0.5 if teeth else draw(st.sampled_from([10.0, 13.0, 18.0, 25.4]))
        face = draw(st.floats(12.0, 16.0)) if draw(st.booleans()) else draw(st.floats(3.0, 12.0))
        spec = WrapSpec(kind, teeth, od, teeth * 2 / math.pi if teeth else None, face, draw(st.booleans()), 1.0,
                        kind == "pulley", f"w{i} ({kind})")
        wraps.append(SimpleNamespace(spec=spec, sense=draw(st.sampled_from([1, -1]))))
    assume(any(w.spec.teeth for w in wraps))
    return tuple(wraps)


@given(wrap_lists(), st.sampled_from([6, 9]), st.lists(st.floats(1.0, 400.0), min_size=1, max_size=6), st.data())
def test_belt_oks_wrap_rules_judge_any_wraps_in_any_order(wraps, width, spans, data):
    """The CoreXY probe: `faces` read an idler's need before setting it, so a belt whose first wrap was an idler (its
    smooth stack on the belt's back) failed to measure, a Python error in the report, and an idler after a pulley was
    judged in the pulley's words. Every rule that walks the wraps returns a verdict, whatever their kinds and order;
    faces flags the first wrap under its own need (the belt + Gates' allowance on a pulley, the belt's width on an
    idler), naming that need."""
    from types import SimpleNamespace

    from aicad import mm
    from aicad.checks import FAIL, PASS
    from aicad.kits.mech.kernel import belt_measured as bc
    from aicad.kits.mech.kernel.belts import Solved
    from aicad.kits.mech import drive_data as dd

    belt = SimpleNamespace(wraps=wraps, spec=dd.gt2_belt(width * mm), closed=False, name="belt")
    arcs = [SimpleNamespace(degrees=data.draw(st.floats(1.0, 270.0))) for _ in wraps]
    path = SimpleNamespace(arcs=arcs, spans=[SimpleNamespace(length=L) for L in spans])
    driver = next((w for w in wraps if w.spec.loaded), None) or next(w for w in wraps if w.spec.teeth)
    solved = Solved(belt, None, path, (), (), driver.sense, 1.38, 0.254, float(width))
    for rule in (bc._teeth, bc._wrap, bc._smallest, bc._idlers, bc._faces):
        status, message, _warns, _measured = rule(solved, belt)
        assert status in (PASS, FAIL) and isinstance(message, str), rule.__name__

    def need(s) -> float:
        return width + (dd.FACE_FLANGED if s.flanged else dd.FACE_UNFLANGED).value if s.loaded else float(width)

    _status, message, warns, _measured = bc._faces(solved, belt)
    under = [w.spec for w in wraps if w.spec.face < need(w.spec) - 1e-9]
    event(f"{'under' if under else 'holds'}, first wrap {wraps[0].spec.kind}")
    if not under:
        assert warns is None and message.startswith("every face holds the belt"), message
        return
    first = under[0]
    assert warns == "belt-face" and message.startswith(f"{first.label}'s face is {first.face:g}mm, under "), message
    assert f", {need(first):g}mm (" in message, message
