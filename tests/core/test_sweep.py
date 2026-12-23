"""Path sweeps: a profile carried along a `Spine` (`Sweep`), the spines themselves, and the closed and elliptic
sketches (`Sketch.spline`, `Sketch.ellipse`). Volumes are read against Pappus (a profile square to its path sweeps
its area times the path's length) and against exact blends."""
import math

import pytest

from aicad import Extrude, Loft, Part, Sketch, Spine, Sweep, build, deg, mm
from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError
from aicad.core.spine import transport
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_valid, solids_of, volume
from tests.kernel.invariants import assert_all_faces_tagged


def P(x, y, z):
    return (x * mm, y * mm, z * mm)


BENT = Spine.lines([P(0, 0, 0), P(0, 0, 100), P(60, 0, 160), P(60, 80, 250)], bend=30 * mm)


def _built(part):
    b = evaluate(part() if isinstance(part, type) else part)
    shape = b.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert_all_faces_tagged(b.body)
    return b


# --- spines ----------------------------------------------------------------------------------------------------

def test_a_bent_spine_is_its_legs_and_arcs():
    bends = BENT.bends()
    assert len(bends) == 2
    legs = BENT.legs()
    straight = sum(math.dist(a, b) for a, b in legs)
    arcs = sum(b.radius * b.angle for b in bends)
    assert BENT.length == pytest.approx(straight + arcs)
    for b in bends:  # each arc's ends are a radius from its centre, and tangent to its legs
        assert math.dist(b.a, b.centre) == pytest.approx(30) and math.dist(b.b, b.centre) == pytest.approx(30)
        assert sum((p - c) * d for p, c, d in zip(b.a, b.centre, b.d0)) == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize("points, bend, words", [
    ([P(0, 0, 0), P(0, 0, 10), P(10, 0, 10)], None, "give bend="),
    ([P(0, 0, 0), P(0, 0, 10), P(10, 0, 10)], 20 * mm, "take"),  # a 90deg bend of r20 needs 20mm of each leg
    ([P(0, 0, 0), P(0, 0, 50), P(0, 0, 0.5)], 1 * mm, "folds back"),
    ([P(0, 0, 0), P(0, 0, 0)], None, "same point"),
])
def test_a_bad_lines_spine_is_refused(points, bend, words):
    with pytest.raises(ModelError, match=words):
        Spine.lines(points, bend=bend)


def test_a_closed_spline_refuses_tangents_and_a_repeated_point():
    with pytest.raises(ModelError, match="no ends"):
        Spine.spline([P(0, 0, 0), P(10, 0, 0), P(0, 10, 0)], closed=True, start_tangent=(1, 0, 0))
    with pytest.raises(ModelError, match="leave the repeated"):
        Spine.spline([P(0, 0, 0), P(10, 0, 0), P(0, 10, 0), P(0, 0, 0)], closed=True)


def test_transport_turns_by_the_bend_and_keeps_square():
    u = transport((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))  # a bend about x leaves x alone
    assert u == pytest.approx((1.0, 0.0, 0.0))
    u = transport((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))  # y, in the bend's plane, turns to -z
    assert u == pytest.approx((0.0, 0.0, -1.0))


# --- sweeps ----------------------------------------------------------------------------------------------------

class BentTube(Part):
    def build(self):
        self.pipe = Sweep(Sketch.circle(10 * mm), BENT)
        self.bore = Sweep(Sketch.circle(9 * mm), BENT, cut=True)


def test_a_bent_tube_is_its_annulus_times_its_centreline():
    b = _built(BentTube)
    assert volume(b.body.shape) == pytest.approx(math.pi * (100 - 81) * BENT.length, rel=1e-9)


class RectAlongSpline(Part):
    spine = Spine.spline([P(0, 0, 0), P(10, 0, 50), P(40, 20, 90), P(80, 20, 120)])

    def build(self):
        self.bar = Sweep(Sketch.rect(20 * mm, 8 * mm), self.spine)


def test_a_rect_along_a_spline_is_keyed_and_pappus():
    from aicad.kernel import spines

    p = RectAlongSpline()
    b = evaluate(p)
    track = spines.Track(p.spine, spines.wire(p.spine))
    assert volume(b.body.shape) == pytest.approx(160 * track.length, rel=1e-6)
    for key in ("+u", "-u", "+v", "-v"):
        assert len(b.faces(p.bar.side[key])) == 1
    assert len(b.faces(p.bar.start)) == 1 and len(b.faces(p.bar.end)) == 1


class RectBent(Part):
    def build(self):
        self.bar = Sweep(Sketch.rect(20 * mm, 8 * mm), BENT)


def test_the_profile_is_carried_by_the_least_rotation():
    """The end face's corners where `transport` carries the profile's u and v through both bends."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    p = RectBent()
    b = evaluate(p)
    [end] = [k.face for k in b.faces(p.bar.end)]
    got = set()
    e = TopExp_Explorer(end, TopAbs_VERTEX)
    while e.More():
        q = BRep_Tool.Pnt_s(TopoDS.Vertex(e.Current()))
        got.add(tuple(round(c, 4) for c in (q.X(), q.Y(), q.Z())))
        e.Next()
    u, v = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)  # the face-frame rule on a spine starting along +z
    for bend in BENT.bends():
        u, v = transport(u, bend.d0, bend.d1), transport(v, bend.d0, bend.d1)
    o = BENT.end
    want = {tuple(round(o[i] + a * u[i] + c * v[i], 4) for i in range(3)) for a in (10, -10) for c in (4, -4)}
    assert got == want


class Ring(Part):
    spine = Spine.spline([P(30, 0, 0), P(0, 20, 5), P(-30, 0, 0), P(0, -20, -5)], closed=True)

    def build(self):
        self.ring = Sweep(Sketch.circle(3 * mm), self.spine)


def test_a_closed_spine_makes_a_ring_with_no_ends():
    from aicad.kernel import spines

    p = Ring()
    b = _built(p)
    track = spines.Track(p.spine, spines.wire(p.spine))
    # a periodic spine's sweep is an approximated surface: Pappus to 1e-3 (7e-4 here)
    assert volume(b.body.shape) == pytest.approx(math.pi * 9 * track.length, rel=1e-3)
    assert p.ring.role_names() == ["side"]
    assert "never produced" in b.why_no_face(p.ring.start)


class Ovalising(Part):
    def build(self):
        spine = Spine.lines([P(0, 0, 0), P(0, 0, 300)])
        self.stay = Sweep(Sketch.circle(11 * mm), spine,
                          sections=[(200 * mm, Sketch.circle(11 * mm)), (260 * mm, Sketch.circle(9 * mm))])


def test_sections_are_held_and_blended_linearly():
    """r11 held to 200mm, blended to r9 by 260 and held to the end (OCCT-271: one sweep through them bulges)."""
    b = _built(Ovalising)
    assert volume(b.body.shape) == pytest.approx(math.pi * (121 * 200 + 60 * (121 + 99 + 81) / 3 + 81 * 40), rel=1e-6)


class ToEllipse(Part):
    def build(self):
        spine = Spine.lines([P(0, 0, 0), P(0, 0, 100)])
        self.stay = Sweep(Sketch.circle(10 * mm), spine, sections=[(50 * mm, Sketch.ellipse(14 * mm, 26 * mm))])


def test_a_circle_blends_into_an_ellipse_with_no_twist():
    """Area at t of the blend from r10 to semi-axes (7, 13) is π(10 - 3t)(10 + 3t): its integral 97π per mm."""
    b = _built(ToEllipse)
    assert volume(b.body.shape) == pytest.approx(97 * math.pi * 50 + math.pi * 7 * 13 * 50, rel=1e-6)


class Horn(Part):
    def build(self):
        spine = Spine.lines([P(0, 0, 0), P(0, 0, 100)])
        rail = Spine.spline([P(10, 0, 0), P(12.5, 0, 50), P(20, 0, 100)])
        self.horn = Sweep(Sketch.rect(20 * mm, 10 * mm), spine, guide=rail, scale="u")


def test_a_guide_scales_the_profile_to_reach_it():
    """The rail runs out from 10 to 20mm (about x = 10 + z²/1000): only u scales, so the volume is 20∫x dz."""
    b = _built(Horn)
    assert volume(b.body.shape) == pytest.approx(20 * (1000 + 1000 / 3), rel=1e-4)


class Grooved(Part):
    def build(self):
        self.block = Extrude(Sketch.rect(100 * mm, 100 * mm), 20 * mm)
        spine = Spine.lines([P(-60, -30, 20), P(0, -30, 20), P(0, 60, 20)], bend=20 * mm)
        self.groove = Sweep(Sketch.circle(3 * mm), spine, cut=True)


def test_a_cut_sweep_grooves_the_body():
    p = Grooved()
    b = evaluate(p)
    assert is_valid(b.body.shape)
    spine = p.groove.along
    # half of each circle lies in the block; the groove runs out of the block at x -50 and y 50
    inside = spine.length - 10 - 10
    assert 100 * 100 * 20 - volume(b.body.shape) == pytest.approx(math.pi * 9 / 2 * inside, rel=1e-6)
    assert b.faces(p.groove.side)


def test_a_profile_wider_than_a_bend_is_refused():
    with pytest.raises(ModelError, match="fold over"):
        Sweep(Sketch.circle(31 * mm), BENT)


def test_sections_run_in_order_and_take_no_guide():
    spine = Spine.lines([P(0, 0, 0), P(0, 0, 100)])
    with pytest.raises(ModelError, match="in order"):
        Sweep(Sketch.circle(1 * mm), spine, sections=[(50 * mm, Sketch.circle(1 * mm)), (40 * mm, Sketch.circle(1 * mm))])
    with pytest.raises(ModelError, match="past the spine's end"):
        Sweep(Sketch.circle(1 * mm), spine, sections=[(150 * mm, Sketch.circle(1 * mm))])
    with pytest.raises(ModelError, match="not both"):
        Sweep(Sketch.circle(1 * mm), spine, sections=[(50 * mm, Sketch.circle(1 * mm))], guide=spine)
    with pytest.raises(ModelError, match="no .on"):
        Sweep(Sketch.circle(1 * mm), spine).on(None)


class Mismatched(Part):
    def build(self):
        spine = Spine.lines([P(0, 0, 0), P(0, 0, 100)])
        self.bad = Sweep(Sketch.circle(5 * mm), spine, sections=[(50 * mm, Sketch.rect(5 * mm, 5 * mm))])


def test_sections_of_different_edge_counts_are_refused():
    with pytest.raises(AicadError, match="different numbers of edges"):
        evaluate(Mismatched())


class OffSpine(Part):
    def build(self):
        self.bar = Sweep(Sketch.rect(4 * mm, 4 * mm).at(10 * mm, 0 * mm), Spine.lines([P(0, 0, 0), P(0, 0, 50)]))


def test_a_profile_moves_in_its_plane():
    b = evaluate(OffSpine())
    from aicad.kernel.explain import bounds

    x0, _, _, x1, _, _ = bounds(b.body.shape)
    assert (x0, x1) == pytest.approx((8, 12))


# --- closed and elliptic sketches ----------------------------------------------------------------------------

OV = [(30 * mm, 0 * mm), (0 * mm, 15 * mm), (-30 * mm, 0 * mm), (0 * mm, -12 * mm)]


class Pebble(Part):
    def build(self):
        self.body = Extrude(Sketch.spline(OV), 10 * mm)


def test_a_closed_spline_is_one_smooth_edge():
    p = Pebble()
    b = _built(p)
    assert len(faces_of(b.body.shape)) == 3  # the sides one face: no seam between two splines
    assert len(b.faces(p.body.side)) == 1


class SplineLoft(Part):
    def build(self):
        self.shell = Loft([Sketch.spline(OV), Sketch.spline([(u * 0.8, v * 0.8) for u, v in OV]).at(0 * mm, 0 * mm,
                                                                                                     20 * mm)])


def test_closed_splines_loft():
    b = _built(SplineLoft)
    assert len(faces_of(b.body.shape)) == 3


def test_a_clockwise_spline_is_reversed_and_a_crossing_one_refused():
    assert Sketch.spline(list(reversed(OV))).dims["points"][0] == (30.0, 0.0)
    with pytest.raises(InvalidSketchError, match="cross"):
        Sketch.spline([(0 * mm, 0 * mm), (10 * mm, 10 * mm), (10 * mm, 0 * mm), (0 * mm, 10 * mm)])
    with pytest.raises(InvalidSketchError, match="at least 3"):
        Sketch.spline([(0 * mm, 0 * mm), (10 * mm, 10 * mm)])


class Ellipses(Part):
    def build(self):
        self.wide = Extrude(Sketch.ellipse(30 * mm, 10 * mm), 10 * mm)
        self.tall = Extrude(Sketch.ellipse(10 * mm, 30 * mm).at(0 * mm, 0 * mm, 10 * mm), 10 * mm)


def test_an_ellipse_is_either_way_round():
    b = _built(Ellipses)
    assert volume(b.body.shape) == pytest.approx(2 * math.pi * 15 * 5 * 10, rel=1e-9)
    assert Sketch.ellipse(10 * mm, 30 * mm).span("u") == (-15, 15)  # across a line along u: its v extent
    assert Sketch.ellipse(10 * mm, 30 * mm).inradius() == 5


@pytest.mark.parametrize("du, dv, turn", [(0, 0, 0), (10, 0, 90), (10, 10, 45), (-3, 1, 200)])
def test_a_sections_reach_counts_its_offset_and_its_turn(du, dv, turn):
    """#104: against the farthest of many points on the placed outline."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    round_ = [2 * math.pi * i / 20000 for i in range(20000)]
    outlines = [
        (Sketch.rect(20 * mm, 2 * mm), [(x, y) for x in (-10, 10) for y in (-1, 1)]),
        (Sketch.ellipse(20 * mm, 6 * mm), [(10 * math.cos(t), 3 * math.sin(t)) for t in round_]),
        (Sketch.slot(16 * mm, 4 * mm), [(math.copysign(6, math.cos(t)) + 2 * math.cos(t), 2 * math.sin(t))
                                        for t in round_]),
        (Sketch.circle(5 * mm), [(5 * math.cos(t), 5 * math.sin(t)) for t in round_]),
    ]
    for sketch, points in outlines:
        far = max(math.hypot(x * c - y * s + du, x * s + y * c + dv) for x, y in points)
        assert sketch.at(du * mm, dv * mm, turn=turn * deg).reach() == pytest.approx(far, abs=2e-3), sketch.kind


# --- a sweep that runs into itself (#294) ---------------------------------------------------------------------------


def _swept(profile, spine):
    class Tube(Part):
        def build(self):
            self.tube = Sweep(profile, spine)

    return build(Tube())


def _met(result) -> list:
    return [d.message for d in result.diagnostics if d.level == "error"]


EIGHT = [(0, 0), (30, 20), (60, 0), (30, -20), (-30, 20), (-60, 0), (-30, -20)]


def test_a_figure_of_eight_runs_into_itself_and_one_that_climbs_over_does_not():
    flat = Spine.spline([(x * mm, y * mm, 0 * mm) for x, y in EIGHT], closed=True)
    [said] = _met(_swept(Sketch.circle(4 * mm), flat))
    assert "it runs into itself: the spine passes" in said and "closer than the profile is wide" in said, said
    over = [(x * mm, y * mm, z * mm) for (x, y), z in zip(EIGHT, (0, 6, 12, 12, 12, 6, 6))]
    assert _met(_swept(Sketch.circle(4 * mm), Spine.spline([*over, (-10 * mm, -8 * mm, 0 * mm)]))) == []


@pytest.mark.parametrize("gap, meets", [(7.9, True), (8.1, False)])
def test_a_hairpins_legs_meet_when_nearer_than_the_tube_is_wide(gap, meets):
    legs = [(0, 0), (0, 60), (30, 60), (30, 30), (gap, 30), (gap, 0)]
    spine = Spine.lines([(x * mm, y * mm, 0 * mm) for x, y in legs], bend=5 * mm)
    assert bool(_met(_swept(Sketch.circle(4 * mm), spine))) == meets


@pytest.mark.parametrize("pitch, meets", [(1.5, False), (0.8, True)])
def test_a_coiled_strip_is_read_across_its_thickness(pitch, meets):
    """A 10 x 1 strip wound flat, `pitch` a turn: the turns are nearer than it is wide and clear all the same."""
    turns = [(r * math.cos(a), r * math.sin(a)) for a in (k * math.pi / 6 for k in range(37))
             for r in (20 + pitch * a / (2 * math.pi),)]
    spine = Spine.spline([(x * mm, y * mm, 0 * mm) for x, y in turns])
    assert bool(_met(_swept(Sketch.rect(1 * mm, 10 * mm), spine))) == meets
