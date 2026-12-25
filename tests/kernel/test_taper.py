"""`Extrude(taper=)`, add and cut (M2b Task 2; spec §3.4, §5.2, §5.5 and
the §8.8 `start`/`end`/`side[key]` row, taper).

Every expected value here is computed in the test from closed forms
(frustum and prismatoid volumes, trapezoid areas) and vector arithmetic on
the sketch frame, never from `sweeps`, `frames`, `explain` or `evaluate`
helpers (the M2a review, finding 6)."""
import math
import time

import numpy as np
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Circle

from aicad import Box, Datum, Extrude, Part, Pose, Sketch, build, deg, grid, mm, polar
from aicad.kernel import feature_apply
from aicad.kernel import sweeps
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import area, centroid, edges_of, exact_volume, faces_of, is_planar, is_valid, plane_normal, volume
from aicad.kernel.fingerprint import describe
from aicad.kernel.frames import WORLD
from aicad.kernel.nondestructive import BooleanFailed
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError

T5 = math.tan(math.radians(5))
C5, S5 = math.cos(math.radians(5)), math.sin(math.radians(5))


def rect_frustum(du, dv, depth, taper):
    """Volume of a du x dv rect swept `depth`, each side moving in
    depth*tan(taper): the integral of (du - 2zt)(dv - 2zt) over z."""
    t = math.tan(math.radians(taper))
    return du * dv * depth - (du + dv) * t * depth ** 2 + (4 / 3) * t * t * depth ** 3


def cone_frustum(r, depth, taper):
    r2 = r - depth * math.tan(math.radians(taper))
    return math.pi * depth / 3 * (r * r + r * r2 + r2 * r2)


def one(built, ref):
    return built.faces(ref).one().face


def close(a, b, tol=1e-6):
    assert a == pytest.approx(b, abs=tol), (a, b)


def rotz(v, deg_):
    c, s = math.cos(math.radians(deg_)), math.sin(math.radians(deg_))
    return (c * v[0] - s * v[1], s * v[0] + c * v[1], v[2])


# --- an add through the DSL: the Task 1 numbers ----------------------------------------------------


def post(taper, depth=10, *, turn=0, on_frame=None):
    class Post(Part):
        def build(self):
            sketch = Sketch.rect(30 * mm, 20 * mm)
            if on_frame is not None:
                self.f = Datum.frame(normal=on_frame)
                sketch = sketch.on(self.f)
            elif turn:
                sketch = sketch.at(0 * mm, 0 * mm, turn=turn * deg)
            self.post = Extrude(sketch, depth * mm, taper=taper * deg)

    return Post()


def test_a_tapered_add_has_the_frustum_volume_and_tilted_sides():
    p = post(5)
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(rect_frustum(30, 20, 10, 5), rel=1e-9)
    close(plane_normal(one(built, p.post.side["+u"])), (C5, 0, S5))
    close(plane_normal(one(built, p.post.side["-v"])), (0, -C5, S5))
    assert area(one(built, p.post.end)) == pytest.approx((30 - 20 * T5) * (20 - 20 * T5), rel=1e-9)
    assert len(faces_of(built.body.shape)) == 6


def test_a_negative_taper_widens_toward_end():
    p = post(-5)
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(rect_frustum(30, 20, 10, -5), rel=1e-9)
    assert volume(built.body.shape) > 6000
    close(plane_normal(one(built, p.post.side["+u"])), (C5, 0, -S5))
    assert area(one(built, p.post.end)) == pytest.approx((30 + 20 * T5) * (20 + 20 * T5), rel=1e-9)


def test_a_tapered_adds_frames():
    p = post(5)
    built = evaluate(p)
    side = built.frame_of(p.post.side["+u"])
    assert p.post.side["+u"].tag in built.body.frames  # nominal: a primitive face
    close(side.n, (0.9961946980917455, 0, 0.08715574274765817))
    # its u and v lie in the tilted face: perpendicular to n
    assert sum(a * b for a, b in zip(side.u, side.n)) == pytest.approx(0, abs=1e-9)
    end = built.frame_of(p.post.end)
    close(end.n, (0, 0, 1)), close(end.u, (1, 0, 0)), close(end.v, (0, 1, 0)), close(end.origin, (0, 0, 10))
    start = built.frame_of(p.post.start)
    close(start.n, (0, 0, -1)), close(start.u, (-1, 0, 0)), close(start.v, (0, 1, 0)), close(start.origin, (0, 0, 0))


def test_a_turned_tapered_add_turns_its_sides_and_ends():
    p = post(5, turn=30)
    built = evaluate(p)
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    close(plane_normal(one(built, p.post.side["+u"])), (C5 * c30, C5 * s30, S5))
    close(built.frame_of(p.post.side["+u"]).n, (C5 * c30, C5 * s30, S5))
    # the +v side: the frame's v (-sin 30, cos 30) tilted up by the taper
    close(plane_normal(one(built, p.post.side["+v"])), (-C5 * s30, C5 * c30, S5))
    end = built.frame_of(p.post.end)
    close(end.u, (c30, s30, 0)), close(end.n, (0, 0, 1)), close(end.origin, (0, 0, 10))
    assert volume(built.body.shape) == pytest.approx(rect_frustum(30, 20, 10, 5), rel=1e-9)


def test_a_tapered_add_on_a_tilted_frame():
    """On `Datum.frame(normal="+x")`: n = +x, v = +z (the part's +z
    projected), u = v x n = +y."""
    p = post(5, on_frame="+x")
    built = evaluate(p)
    end = built.frame_of(p.post.end)
    close(end.n, (1, 0, 0)), close(end.origin, (10, 0, 0))
    assert centroid(one(built, p.post.end))[0] == pytest.approx(10, abs=1e-9)
    # side[+u]: u = +y tilted toward n = +x
    close(plane_normal(one(built, p.post.side["+u"])), (S5, C5, 0))
    close(plane_normal(one(built, p.post.side["+v"])), (S5, 0, C5))
    assert volume(built.body.shape) == pytest.approx(rect_frustum(30, 20, 10, 5), rel=1e-9)


def test_a_tapered_circle_is_a_cone_frustum():
    class Rod(Part):
        def build(self):
            self.rod = Extrude(Sketch.circle(5 * mm), 10 * mm, taper=10 * deg)

    p = Rod()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(cone_frustum(5, 10, 10), rel=1e-9)
    assert not is_planar(one(built, p.rod.side))


def test_a_zero_taper_keeps_the_primitive_route(monkeypatch):
    called = []
    monkeypatch.setattr(sweeps, "tapered_prism", lambda *a, **k: called.append(a))
    evaluate(post(0))
    assert called == []


# --- closing (spec §5.5) --------------------------------------------------------------------------


class Closes(Part):
    depth = 150

    def build(self):
        self.post = Extrude(Sketch.rect(40 * mm, 60 * mm), self.depth * mm, taper=10 * deg)


def test_a_taper_that_closes_before_depth_is_feature_failed_naming_where():
    with pytest.raises(KernelOpError) as exc:
        evaluate(Closes())
    err = exc.value
    assert err.code == "feature-failed"
    assert err.path == "closes.post"
    expected = "taper 10deg closes a 40mm section 113.4mm from its start; depth is 150mm"
    assert err.cause == expected
    assert err.message == expected
    assert err.to_dict()["cause"] == expected
    assert 20 / math.tan(math.radians(10)) == pytest.approx(113.4, abs=0.05)  # the oracle the text shows


def test_a_taper_that_closes_just_past_depth_builds():
    class JustOpen(Closes):
        depth = 113

    built = evaluate(JustOpen())
    top = 40 - 2 * 113 * math.tan(math.radians(10)), 60 - 2 * 113 * math.tan(math.radians(10))
    assert volume(built.body.shape) == pytest.approx(rect_frustum(40, 60, 113, 10), rel=1e-7)
    assert area(one(built, built.part.post.end)) == pytest.approx(top[0] * top[1], rel=1e-6)


def _hexagon_points(apothem):
    """A regular hexagon as a `points` polygon, counterclockwise, of the
    given apothem (its inradius): corners at the circumradius."""
    r = apothem / math.cos(math.pi / 6)
    return [(r * math.cos(math.radians(-30 + 60 * k)) * mm, r * math.sin(math.radians(-30 + 60 * k)) * mm)
            for k in range(6)]


def test_a_points_polygons_inradius_is_found_by_the_kernel():
    corners = [(u.value, v.value) for u, v in _hexagon_points(5)]
    sf = sketch_face("polygon", {"points": corners}, WORLD)
    assert sf.inradius == pytest.approx(5, abs=1e-4)
    for taper in (5, 10, 30):
        assert sweeps.closing_depth(sf, taper) == pytest.approx(5 / math.tan(math.radians(taper)), abs=1e-3)
    assert sweeps.closing_depth(sf, 0) is None and sweeps.closing_depth(sf, -5) is None


@pytest.mark.parametrize("extra, closes", [(-0.01, False), (0.01, True)])
def test_a_points_polygon_closes_at_its_inradius(extra, closes):
    oracle = 5 / math.tan(math.radians(10))

    class Hex(Part):
        def build(self):
            self.post = Extrude(Sketch.polygon(points=_hexagon_points(5)), (oracle + extra) * mm, taper=10 * deg)

    if not closes:
        evaluate(Hex())
        return
    with pytest.raises(KernelOpError) as exc:
        evaluate(Hex())
    assert exc.value.code == "feature-failed"
    assert exc.value.cause.startswith(f"taper 10deg closes a 10mm section {oracle:.4g}mm from its start")


def test_the_closing_depth_is_the_closed_form_for_each_kind():
    frame = WORLD
    cases = [(("rect", {"du": 40, "dv": 60}), 20), (("circle", {"r": 5}), 5), (("slot", {"length": 20, "width": 6}), 3),
             (("d_shape", {"d": 10, "across_flat": 8}), 4)]
    for (kind, dims), r in cases:
        sf = sketch_face(kind, dims, frame)
        assert sf.inradius == r
        assert sweeps.closing_depth(sf, 10) == pytest.approx(r / math.tan(math.radians(10)), rel=1e-12)


# --- a tapered cut --------------------------------------------------------------------------------


def pocket(taper, depth=4, *, turn=0):
    class Pocketed(Part):
        def build(self):
            self.box = Box(30 * mm, 20 * mm, 10 * mm)
            self.pocket = Extrude(Sketch.rect(10 * mm, 6 * mm).on(self.box.top, turn=turn * deg), depth * mm,
                                  taper=taper * deg, cut=True)

    return Pocketed()


def test_a_tapered_cut_is_a_drafted_pocket():
    p = pocket(5)
    built = evaluate(p)
    removed = 10 * 6 * 4 - 16 * T5 * 16 + (4 / 3) * T5 ** 2 * 64
    assert volume(built.body.shape) == pytest.approx(6000 - removed, rel=1e-9)
    floor = one(built, p.pocket.end)
    assert centroid(floor)[2] == pytest.approx(6, abs=1e-9)
    assert area(floor) == pytest.approx((10 - 8 * T5) * (6 - 8 * T5), rel=1e-9)
    frame = built.frame_of(p.pocket.end)
    close(frame.origin, (0, 0, 6)), close(frame.n, (0, 0, 1)), close(frame.u, (1, 0, 0))
    # the +u wall leans into the pocket: the material's outward normal points -x and up
    close(plane_normal(one(built, p.pocket.side["+u"])), (-C5, 0, S5))
    close(plane_normal(one(built, p.pocket.side["-v"])), (0, C5, S5))
    assert p.pocket.side["+u"].tag not in built.body.frames  # walls are derived faces
    assert built.why_no_face(p.pocket.start) == "never produced (a cut Extrude's start is its opening, which has no face)"


def test_a_turned_tapered_cut_turns_its_walls():
    p = pocket(5, turn=30)
    built = evaluate(p)
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    close(plane_normal(one(built, p.pocket.side["+u"])), (-C5 * c30, -C5 * s30, S5))
    close(built.frame_of(p.pocket.end).u, (c30, s30, 0))


def test_a_widening_cut_undercuts():
    p = pocket(-5)
    built = evaluate(p)
    removed = rect_frustum(10, 6, 4, -5)
    assert volume(built.body.shape) == pytest.approx(6000 - removed, rel=1e-9)
    close(plane_normal(one(built, p.pocket.side["+u"])), (-C5, 0, -S5))


def test_a_tapered_blind_cut_that_closes_is_feature_failed():
    with pytest.raises(KernelOpError) as exc:
        evaluate(pocket(45, depth=4))
    assert exc.value.code == "feature-failed"
    assert exc.value.cause == "taper 45deg closes a 6mm section 3mm from its start; depth is 4mm"


def block(taper, thick, **kwargs):
    class Block(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, thick * mm)
            self.bore = Extrude(Sketch.circle(3 * mm).on(self.base.top), taper=taper * deg, cut=True, **kwargs)

    return Block()


def test_a_tapered_through_cut_that_closes_inside_the_body_is_feature_failed():
    with pytest.raises(KernelOpError) as exc:
        evaluate(block(20, 26))
    err = exc.value
    assert err.code == "feature-failed" and err.path == "block.bore"
    assert err.cause == "taper 20deg closes a 6mm section 8.242mm from its start; a through cut needs 26mm"
    assert 3 / math.tan(math.radians(20)) == pytest.approx(8.2424, abs=1e-4)


def test_a_tapered_through_cut_goes_through():
    p = block(5, 10)
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(40 * 40 * 10 - cone_frustum(3, 10, 5), rel=1e-9)
    assert built.why_no_face(p.bore.end) == "never produced (a through cut has no floor)"
    # the bottom opening: a circle of radius 3 - 10 tan 5
    bottom = one(built, p.base.start)
    radii = sorted(BRepAdaptor_Curve(e).Circle().Radius() for e in edges_of(bottom)
                   if BRepAdaptor_Curve(e).GetType() == GeomAbs_Circle)
    assert radii == pytest.approx([3 - 10 * T5], abs=1e-7)


# --- scoped selectors: the tilted normal recorded when applied ---------------------------------------


@pytest.mark.parametrize("taper", [5, -5, 30, -30, 44])
def test_face_plus_x_is_the_tapered_plus_u_side(taper):
    class Pin(Part):
        def build(self):
            self.pin = Extrude(Sketch.rect(30 * mm, 20 * mm), 5 * mm, taper=taper * deg)

    p = Pin()
    built = evaluate(p)
    assert built.selected(p.pin.face("+x")).tag == p.pin.side["+u"].tag
    assert built.selected(p.pin.face("+z")).tag == p.pin.end.tag


# --- patterns -------------------------------------------------------------------------------------


class Pins(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.pins = Extrude(Sketch.circle(3 * mm).on(self.base.top).at_each(grid(3, 1, 10 * mm, 0 * mm)), 5 * mm,
                            taper=10 * deg)


class Sockets(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.sockets = Extrude(Sketch.circle(3 * mm).on(self.base.top).at_each(grid(3, 1, 10 * mm, 0 * mm)), 3 * mm,
                               taper=10 * deg, cut=True)


class Ribs(Part):
    def build(self):
        self.base = Box(40 * mm, 40 * mm, 5 * mm)
        self.ribs = Extrude(Sketch.rect(4 * mm, 2 * mm).on(self.base.top).at_each(polar(4, 12 * mm)), 3 * mm,
                            taper=10 * deg)


class Notches(Part):
    def build(self):
        self.base = Box(40 * mm, 40 * mm, 5 * mm)
        self.notches = Extrude(Sketch.rect(4 * mm, 2 * mm).on(self.base.top).at_each(polar(4, 12 * mm)), 3 * mm,
                               taper=10 * deg, cut=True)


def _circle_of(face):
    (edge,) = [e for e in edges_of(face) if BRepAdaptor_Curve(e).GetType() == GeomAbs_Circle]
    circle = BRepAdaptor_Curve(edge).Circle()
    c = circle.Location()
    return circle.Radius(), (c.X(), c.Y(), c.Z())


def test_each_tapered_pattern_instance_is_built_in_its_own_frame():
    p = Pins()
    built = evaluate(p)
    assert p.pins.count == 3
    r_end = 3 - 5 * math.tan(math.radians(10))
    assert r_end == pytest.approx(2.11837, abs=1e-5)
    for i, x in enumerate((-10, 0, 10)):
        radius, centre = _circle_of(one(built, p.pins[i].end))
        assert radius == pytest.approx(r_end, abs=1e-7)
        close(centre, (x, 0, 10))
        close(built.frame_of(p.pins[i].end).origin, (x, 0, 10))
    assert volume(built.body.shape) == pytest.approx(40 * 20 * 5 + 3 * cone_frustum(3, 5, 10), rel=1e-9)


@pytest.mark.parametrize("case", [Pins, Sockets, Ribs, Notches], ids=lambda c: c.__name__)
def test_tapered_patterns_batched_match_one_at_a_time(case, monkeypatch):
    batched = evaluate(case())
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", False)
    single = evaluate(case())
    assert describe(batched) == describe(single)
    a = {t.canonical(): f for t, f in batched.body.frames.items()}
    b = {t.canonical(): f for t, f in single.body.frames.items()}
    assert a.keys() == b.keys()
    for key in a:
        for x, y in zip((a[key].origin, a[key].u, a[key].v, a[key].n), (b[key].origin, b[key].u, b[key].v, b[key].n)):
            assert x == pytest.approx(y, abs=1e-9), key


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
@pytest.mark.parametrize("case, sign", [(Ribs, 1), (Notches, -1)], ids=["add", "cut"])
def test_a_polar_tapered_pattern_tilts_each_instance_along_its_own_u(case, sign, batch, monkeypatch):
    """polar(4, r) turns instance i by 90deg * i, so its +u side faces out
    along 90deg * i; the taper tilts it up (an add's side) or its wall
    leans into the notch (a cut's)."""
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
    p = case()
    built = evaluate(p)
    feature = p.features[-1]
    s10, c10 = math.sin(math.radians(10)), math.cos(math.radians(10))
    for i in range(4):
        out = rotz((1, 0, 0), 90 * i)
        expected = (sign * c10 * out[0], sign * c10 * out[1], s10)
        close(plane_normal(one(built, feature[i].side["+u"])), expected)


class OffPlate(Part):
    """Instance 2 of a tapered cut pattern lies off the plate."""

    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.pins = Extrude(Sketch.circle(2 * mm).on(self.base.top).at_each(
            [(-10 * mm, 0 * mm), (0 * mm, 0 * mm), (100 * mm, 0 * mm)]), 3 * mm, taper=5 * deg, cut=True)


class OffPlateAdd(Part):
    """Instance 1 of a tapered add pattern is sunk inside the plate."""

    def build(self):
        self.base = Box(40 * mm, 20 * mm, 10 * mm)
        self.pins = Extrude(Sketch.circle(2 * mm).on(self.base.top).at_each(
            [Pose(-10 * mm, 0 * mm), Pose(10 * mm, 0 * mm, -8 * mm)]), 3 * mm, taper=5 * deg)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
@pytest.mark.parametrize("case, index, where", [(OffPlate, 2, "does not reach the body"),
                                                (OffPlateAdd, 1, "lies inside the body")], ids=["cut", "add"])
def test_a_tapered_instance_with_no_effect_is_named_on_both_routes(case, index, where, batch, monkeypatch):
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
    p = case()
    with pytest.raises(KernelOpError) as exc:
        evaluate(p)
    err = exc.value
    assert err.code == "no-effect"
    assert err.path == f"{p.features[-1].path}[{index}]"
    assert where in err.message


class DeepBores(Part):
    """A tapered through-cut pattern on two faces: instance 0 on the plate
    (the body reaches 5mm below it), instance 1 on top of a tall step (35mm
    below it), where its taper closes before the far side of the body."""

    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.step = Box(10 * mm, 20 * mm, 30 * mm).on(self.base.top, offset=(15 * mm, 0 * mm))  # at the edge
        self.bores = Extrude(Sketch.circle(2 * mm).on([self.base.top, self.step.top]), taper=10 * deg, cut=True)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_a_through_cut_instance_that_closes_is_named_on_both_routes(batch, monkeypatch):
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
    p = DeepBores()
    with pytest.raises(KernelOpError) as exc:
        evaluate(p)
    err = exc.value
    assert err.code == "feature-failed"
    assert err.path == f"{p.bores.path}[1]", err.path
    closing = 2 / math.tan(math.radians(10))
    assert err.cause == f"taper 10deg closes a 4mm section {closing:.4g}mm from its start; a through cut needs 35mm"


@pytest.mark.parametrize("cut", [False, True], ids=["add", "cut"])
def test_a_40_instance_tapered_pattern_is_fast(cut):
    class Many(Part):
        def build(self):
            self.base = Box(100 * mm, 60 * mm, 5 * mm)
            self.f = Extrude(Sketch.rect(4 * mm, 3 * mm).on(self.base.top).at_each(grid(8, 5, 10 * mm, 10 * mm)),
                             2 * mm, taper=10 * deg, cut=cut)

    p = Many()
    start = time.process_time()
    built = evaluate(p)
    elapsed = time.process_time() - start
    assert p.f.count == 40
    assert all(len(built.faces(p.f[i].side["+u"])) == 1 for i in range(40))
    assert elapsed < 5.0, f"{elapsed:.2f}s"


# --- the kernel's limits: refused with a cause, never built wrong (M2b Task 2, from the fuzz) ----------


def rod(r, depth, taper, cut=False):
    class Rod(Part):
        def build(self):
            if cut:
                self.base = Box(100 * mm, 100 * mm, 100 * mm)
                self.rod = Extrude(Sketch.circle(r * mm).on(self.base.top), depth * mm, taper=taper * deg, cut=True)
            else:
                self.rod = Extrude(Sketch.circle(r * mm), depth * mm, taper=taper * deg)

    return Rod()


@pytest.mark.parametrize("taper", [0.004, -0.004, 5e-324])
def test_a_taper_too_small_to_draft_is_refused_not_built_straight(taper):
    """`DraftAngle` leaves a face untouched below 1e-4 rad (0.0057deg)."""
    with pytest.raises(KernelOpError) as exc:
        evaluate(post(taper))
    assert exc.value.code == "feature-failed"
    assert "too small for the kernel to tilt a face (the smallest is 0.0057deg)" in exc.value.cause


def test_the_smallest_draftable_taper_builds():
    p = post(0.006)
    built = evaluate(p)
    s = math.sin(math.radians(0.006))
    assert plane_normal(one(built, p.post.side["+u"]))[2] == pytest.approx(s, abs=1e-12)


def test_a_circle_tapered_almost_shut_is_an_exact_cone():
    """The cone primitive route (M2 decision, 2026-09-29): exact up to
    where the taper closes, where DraftAngle's cone failed below ~1/21 of
    its radius (a 0.02mm tip at 16.9mm here)."""
    for depth in (16, 16.9, 17.0):
        built = evaluate(rod(3, depth, 10))
        assert volume(built.body.shape) == pytest.approx(cone_frustum(3, depth, 10), rel=1e-9)
    built = evaluate(rod(1, 75, -15, cut=True))  # a cut widening 21 times
    assert volume(built.body.shape) == pytest.approx(1e6 - cone_frustum(1, 75, -15), rel=1e-9)


def test_a_cone_too_slight_for_the_kernel_is_refused():
    """MakeCone refuses radii closer than 1e-7mm; a larger change builds,
    even at a taper DraftAngle could not tilt."""
    tiny = math.degrees(math.atan(0.9e-7 / 1))  # 0.9e-7mm over 1mm
    with pytest.raises(KernelOpError) as exc:
        evaluate(rod(3, 1, tiny))
    assert exc.value.code == "feature-failed"
    assert "too little for the kernel to make a cone" in exc.value.cause
    ok = math.degrees(math.atan(1.1e-7 / 1))
    built = evaluate(rod(3, 1, ok))
    assert volume(built.body.shape) == pytest.approx(cone_frustum(3, 1, ok), rel=1e-12)
    built = evaluate(rod(3, 100, 0.004))  # below DraftAngle's 0.0057deg, a 0.007mm change over 100mm
    assert volume(built.body.shape) == pytest.approx(cone_frustum(3, 100, 0.004), rel=1e-12)


def test_the_smallest_draft_is_pinned_at_its_boundary():
    with pytest.raises(KernelOpError, match="too small for the kernel to tilt a face"):
        evaluate(post(math.degrees(0.99e-4)))
    p = post(math.degrees(1.01e-4))
    built = evaluate(p)
    assert plane_normal(one(built, p.post.side["+u"]))[2] == pytest.approx(1.01e-4, abs=1e-9)


def slot_post(depth, taper=-15, length=4, width=2):
    class SlotPost(Part):
        def build(self):
            self.post = Extrude(Sketch.slot(length * mm, width * mm), depth * mm, taper=taper * deg)

    return SlotPost()


def test_a_short_slot_widened_past_21_times_is_refused_at_its_boundary():
    """Measured: a 4 x 2mm slot add fails in DraftAngle once its end is 21
    times its start width (a 20 x 2mm slot does not, to 100 times)."""
    boundary = 20 / math.tan(math.radians(15))  # 74.64mm: width 2 -> 42
    evaluate(slot_post(boundary * 0.999))
    with pytest.raises(KernelOpError) as exc:
        evaluate(slot_post(boundary * 1.001))
    end = 2 + 2 * boundary * 1.001 * math.tan(math.radians(15))
    assert exc.value.cause == (f"taper -15deg widens a 2mm section to {end:.4g}mm ({end / 2:.3g} times) at "
                               f"{boundary * 1.001:.4g}mm from its start: the kernel's draft could not follow it")
    evaluate(slot_post(100 / math.tan(math.radians(15)), length=20))


def test_a_draft_whose_cone_fails_brepcheck_alone_is_repaired_keeping_every_tag():
    """A D shape widened 6deg over 32mm: `DraftAngle` gives the right volume
    but a cone face `BRepCheck` rejects (not over 16mm or 64mm). The repair
    (`ShapeFix_Shape`) rebuilds that face's curves and maps every face one
    to one."""
    class D(Part):
        def build(self):
            self.d = Extrude(Sketch.d_shape(6 * mm, 4 * mm), 32 * mm, taper=-6 * deg)

    p = D()
    built = evaluate(p)
    assert len(faces_of(built.body.shape)) == 4
    for ref in (p.d.start, p.d.end, p.d.side["arc"], p.d.side["flat"]):
        assert len(built.faces(ref)) == 1, ref
    close(plane_normal(one(built, p.d.side["flat"])), (0, math.cos(math.radians(6)), -math.sin(math.radians(6))))
    close(built.frame_of(p.d.end).origin, (0, 0, 32))


# --- fix round 1: through-cut reach, batching diagnostics, concave sketches -------------------------


class Flange(Part):
    """A 3mm plate with a 50mm tower under it, away from the hole."""

    taper = 10

    def build(self):
        self.base = Box(100 * mm, 40 * mm, 3 * mm)
        self.tower = Box(20 * mm, 40 * mm, 50 * mm).on(self.base.bottom)
        self.hole = Extrude(Sketch.circle(3 * mm).on(self.base.top, offset=(40 * mm, 0 * mm)),
                            taper=self.taper * deg, cut=True)


def test_a_through_cut_reaches_only_the_material_under_its_own_footprint():
    """The tower is 50mm deep but not under the hole: a 10deg r=3 hole
    (closing at 17.01mm) through the 3mm plate builds."""
    built = evaluate(Flange())
    assert volume(built.body.shape) == pytest.approx(100 * 40 * 3 + 20 * 40 * 50 - cone_frustum(3, 3, 10), rel=1e-9)


def test_a_widening_through_cut_reaches_past_the_whole_body():
    class Widening(Flange):
        taper = -10

    built = evaluate(Widening())
    # r grows to 3 + 53 tan 10 = 12.3 by the tower's bottom, still clear of it (x 30..50 against -10..10)
    assert volume(built.body.shape) == pytest.approx(100 * 40 * 3 + 20 * 40 * 50 - cone_frustum(3, 3, -10), rel=1e-9)


@pytest.mark.parametrize("thick", [7.0, 7.5, 8.2])
def test_a_through_cut_close_to_closing_overshoots_only_a_little(thick):
    """r=3 at 20deg closes at 8.242mm: every block thinner goes through,
    the tool reaching only a twentieth of the margin past the far side."""
    built = evaluate(block(20, thick))
    assert volume(built.body.shape) == pytest.approx(40 * 40 * thick - cone_frustum(3, thick, 20), rel=1e-9)


class ThroughSockets(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.sockets = Extrude(Sketch.circle(3 * mm).on(self.base.top).at_each(grid(3, 1, 10 * mm, 0 * mm)),
                               taper=10 * deg, cut=True)


def _fail_instance(monkeypatch, bad: int):
    """Make building instance `bad`'s tapered tool fail."""
    real = sweeps.tapered_prism

    def failing(feature, sf, depth, taper, *, direction=1, index=None):
        if index == bad:
            raise KernelOpError(feature, "tool failed")
        return real(feature, sf, depth, taper, direction=direction, index=index)

    monkeypatch.setattr(sweeps, "tapered_prism", failing)


class Mixed(Part):
    """Instance 0 misses the plate; instance 1 stands 30mm above it."""

    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.bores = Extrude(Sketch.circle(2 * mm).on(self.base.top).at_each(
            [Pose(100 * mm, 0 * mm), Pose(0 * mm, 0 * mm, 30 * mm)]), taper=3.1 * deg, cut=True)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_an_instance_that_misses_is_named_whatever_the_others_do(batch, monkeypatch):
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
    with pytest.raises(KernelOpError) as exc:
        evaluate(Mixed())
    assert (exc.value.code, exc.value.path) == ("no-effect", "mixed.bores[0]")
    _fail_instance(monkeypatch, 1)  # a later instance's tool failing must not hide it either
    with pytest.raises(KernelOpError) as exc:
        evaluate(Mixed())
    assert (exc.value.code, exc.value.path) == ("no-effect", "mixed.bores[0]")


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
@pytest.mark.parametrize("case", [Pins, Sockets, ThroughSockets], ids=["add", "cut", "through"])
def test_a_tool_that_fails_to_build_names_its_instance(case, batch, monkeypatch):
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
    _fail_instance(monkeypatch, 1)
    p = case()
    with pytest.raises(KernelOpError) as exc:
        evaluate(p)
    assert exc.value.code == "feature-failed"
    assert exc.value.path == f"{p.features[-1].path}[1]"


def test_a_through_cut_failure_names_no_depth(monkeypatch):
    _fail_instance(monkeypatch, None)
    with pytest.raises(KernelOpError) as exc:
        evaluate(block(5, 10))
    assert "depth" not in exc.value.message
    assert exc.value.message.startswith("extrude cut through taper=5deg failed")


L_SHAPE = [(0, 0), (20, 0), (20, 4), (4, 4), (4, 20), (0, 20)]  # arms 4mm wide
DUMBBELL = [(-20, -8), (-6, -8), (-6, -1), (6, -1), (6, -8), (20, -8), (20, 8), (6, 8), (6, 1), (-6, 1), (-6, 8),
            (-20, 8)]  # two 14 x 16 lobes joined by a 2mm neck


def points_post(points, depth, taper, cut=False):
    class Concave(Part):
        def build(self):
            sketch = Sketch.polygon(points=[(u * mm, v * mm) for u, v in points])
            if cut:
                self.base = Box(100 * mm, 100 * mm, 100 * mm)
                self.x = Extrude(sketch.on(self.base.top), depth * mm, taper=taper * deg, cut=True)
            else:
                self.x = Extrude(sketch, depth * mm, taper=taper * deg)

    return Concave()


def test_a_concave_sketch_closes_where_its_mitred_offset_changes_shape():
    """The L's 4mm arms vanish at a 2mm offset (sharp corners, as a draft
    keeps them); the dumbbell's neck pinches in two at 1mm, long before
    its 7mm lobes would close."""
    assert sketch_face("polygon", {"points": L_SHAPE}, WORLD).inradius == pytest.approx(2, abs=1e-4)
    assert sketch_face("polygon", {"points": DUMBBELL}, WORLD).inradius == pytest.approx(1, abs=1e-4)


@pytest.mark.parametrize("cut", [False, True], ids=["add", "cut"])
def test_an_l_shape_builds_to_where_its_arms_close(cut):
    t = math.tan(math.radians(10))
    closes = 2 / t  # 11.34mm

    def area(d):  # the L offset d inward, sharp corners: two (20 - 2d) x (4 - 2d) arms overlapping in a square
        return 2 * (20 - 2 * d) * (4 - 2 * d) - (4 - 2 * d) ** 2

    depth = closes - 0.05
    n = 2000  # Simpson's rule on the quadratic section area is exact
    h = depth / n
    expected = h / 3 * sum((1 if i in (0, n) else 4 if i % 2 else 2) * area(i * h * t) for i in range(n + 1))
    built = evaluate(points_post(L_SHAPE, depth, 10, cut))
    got = 1e6 - volume(built.body.shape) if cut else volume(built.body.shape)
    assert got == pytest.approx(expected, rel=1e-9)
    with pytest.raises(KernelOpError) as exc:
        evaluate(points_post(L_SHAPE, closes + 0.05, 10, cut))
    assert exc.value.cause.startswith(f"taper 10deg closes a 4mm section {closes:.4g}mm from its start")


@pytest.mark.parametrize("cut", [False, True], ids=["add", "cut"])
def test_a_dumbbell_is_refused_where_its_neck_pinches(cut):
    closes = 1 / math.tan(math.radians(10))  # 5.671mm
    with pytest.raises(KernelOpError) as exc:
        evaluate(points_post(DUMBBELL, 8, 10, cut))
    assert exc.value.code == "feature-failed"
    assert exc.value.cause == f"taper 10deg closes a 2mm section {closes:.4g}mm from its start; depth is 8mm"
    built = evaluate(points_post(DUMBBELL, 5, 10, cut))
    assert is_valid(built.body.shape)
    assert all(tags for tags in built.body.table.faces.values())


def _drafted_d_shape():
    """DraftAngle's D shape widened 6deg over 32mm, before any repair: the
    right volume, one cone face failing BRepCheck on its own."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
    from OCP.gp import gp_Dir, gp_Pln
    from OCP.TopoDS import TopoDS

    from aicad.kernel.faces import FaceKey
    from aicad.kernel.history import shapes_of
    from aicad.kernel.ops import _prism

    sf = sketch_face("d_shape", {"d": 6, "across_flat": 4}, WORLD)
    prism, roles = _prism("p", sf, (0, 0, 32), None, "h")
    op = BRepOffsetAPI_DraftAngle(prism)
    sides = [f for f in faces_of(prism) if roles[FaceKey(f)].role == "side"]
    for f in sides:
        op.Add(f, gp_Dir(0, 0, 1), math.radians(-6), gp_Pln(sf.frame.ax3()))
    op.Build()
    tilted = {FaceKey(TopoDS.Face(i)) for f in sides for i in shapes_of(op.Generated(f)) + shapes_of(op.Modified(f))}
    return op.Shape(), tilted


def test_the_repair_is_only_for_a_curved_drafted_face_failing_alone():
    from OCP.BRepCheck import BRepCheck_Analyzer

    from aicad.kernel.faces import FaceKey
    from aicad.kernel.faces import is_valid as valid

    # a fresh draft each time: ShapeFix repairs the shape it is given in place
    shape, tilted = _drafted_d_shape()
    assert not valid(shape)
    failing = [f for f in faces_of(shape) if not BRepCheck_Analyzer(f).IsValid()]
    assert len(failing) == 1 and not is_planar(failing[0]) and FaceKey(failing[0]) in tilted
    fixed, _ = sweeps._repaired(shape, tilted)
    assert fixed is not None and valid(fixed)
    # the same fault on a face the draft did not tilt: refused
    shape, tilted = _drafted_d_shape()
    assert sweeps._repaired(shape, set()) == (None, None)
    shape, tilted = _drafted_d_shape()
    assert sweeps._repaired(shape, {k for k in tilted if is_planar(k.face)}) == (None, None)


def test_a_nearly_circular_slot_narrowed_below_a_21st_is_refused_at_its_boundary():
    """Measured: a slot whose straight part is under ~0.15 of its width
    fails in DraftAngle once narrowed below 1/21, as DraftAngle's circle
    did (a 2.2 x 2mm slot builds to where it closes)."""
    closes = 1 / math.tan(math.radians(10))
    evaluate(slot_post(closes * (1 - 0.048), taper=10, length=2.1))
    depth = closes * (1 - 0.047)
    with pytest.raises(KernelOpError) as exc:
        evaluate(slot_post(depth, taper=10, length=2.1))
    left = 2 * 0.047
    assert exc.value.cause == (f"taper 10deg narrows a 2mm section to {left:.4g}mm at {depth:.4g}mm from its start, "
                               f"too close to where it closes ({closes:.4g}mm)")
    evaluate(slot_post(closes * (1 - 1e-4), taper=10, length=2.2))


# --- fix round 2: through-cut overshoot, an unchecked reach, near-closing failures -------------------


def slot_block(thick, depth):
    class SlotBlock(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, thick * mm)
            self.slot = Extrude(Sketch.slot(2.1 * mm, 2 * mm).on(self.base.top),
                                None if depth is None else depth * mm, taper=10 * deg, cut=True)

    return SlotBlock()


@pytest.mark.parametrize("short", [0.05, 0.03])
def test_a_through_cut_near_closing_removes_what_the_blind_cut_to_the_far_side_does(short):
    """The 2.1 x 2mm slot at 10deg closes at 1/tan 10deg = 5.671mm, and its
    drafted tool fails once its end is narrowed below about 0.026 of its
    width (measured). A through cut 5% or 3% short of closing must build,
    since the blind cut to the block's depth does, and remove the same.
    Its tool overshoots the far side by a twentieth of the margin left: a
    tool reaching half the margin past it (before fix round 1) ends at
    2.5% and fails at 5%; a quarter (fix round 1) fails at 3%."""
    thick = (1 - short) / math.tan(math.radians(10))
    through = evaluate(slot_block(thick, None))
    blind = evaluate(slot_block(thick, thick))
    assert volume(through.body.shape) == pytest.approx(volume(blind.body.shape), rel=1e-9)
    assert volume(through.body.shape) < 20 * 20 * thick - 0.1 * 2 * 2 * thick  # it did cut


def _empty_compound():
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    shape = TopoDS_Compound()
    BRep_Builder().MakeCompound(shape)
    return shape


def test_a_through_cut_that_stops_short_of_the_far_side_is_refused(monkeypatch):
    """A reach that comes back short (here a Common that silently finds no
    material under the footprint) must never leave a pocket: a through
    cut whose floor is still in the body is `feature-failed`."""
    from aicad.kernel import ops

    monkeypatch.setattr(ops, "_footprint_common", lambda *args: _empty_compound())
    with pytest.raises(KernelOpError) as exc:
        evaluate(block(5, 20, until="all"))  # the footprint's reach: through everything (`kernel.walls` reads rays)
    err = exc.value
    assert (err.code, err.path) == ("feature-failed", "block.bore")
    assert err.cause == ("the tool stops short of the far side of the material it cuts, leaving its end face inside the "
                         'body: give a depth=, or until="all" to cut through everything')
    assert err.message == f"extrude cut through taper=5deg failed: {err.cause}"


def test_a_reach_whose_common_fails_falls_back_to_the_whole_body(monkeypatch):
    from aicad.kernel import ops

    def failed(*args):
        raise BooleanFailed("intersect")

    monkeypatch.setattr(ops, "_footprint_common", failed)
    built = evaluate(block(5, 20))
    assert volume(built.body.shape) == pytest.approx(40 * 40 * 20 - cone_frustum(3, 20, 5), rel=1e-9)


HEX_CLOSES = 2.5 / math.tan(math.radians(10))  # across flats 5mm


def hex_block(eps):
    class Hex(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, (HEX_CLOSES - eps) * mm)
            self.bore = Extrude(Sketch.polygon(6, across_flats=5 * mm).on(self.base.top), taper=10 * deg, cut=True)

    return Hex()


def test_a_hexagon_through_cut_3e_6mm_short_of_closing_builds():
    """The hole narrows as a similar hexagon: its section at depth z has
    area A0 (1 - z/closes)^2, A0 = 2 sqrt(3) 2.5^2."""
    thick = HEX_CLOSES - 3e-6
    built = evaluate(hex_block(3e-6))
    a0 = 2 * math.sqrt(3) * 2.5 ** 2
    hole = a0 * HEX_CLOSES / 3 * (1 - (1 - thick / HEX_CLOSES) ** 3)
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(30 * 30 * thick - hole, rel=1e-9)


@pytest.mark.parametrize("eps", [1e-6, 1e-7])
def test_a_hexagon_through_cut_at_its_closing_depth_gets_the_narrowing_cause(eps):
    """Within a hair of closing, the boolean of the needle-tipped tool
    fails: that is put down to the narrowing, never `result is not a valid
    solid`."""
    with pytest.raises(KernelOpError) as exc:
        evaluate(hex_block(eps))
    err = exc.value
    assert (err.code, err.path) == ("feature-failed", "hex.bore")
    assert err.cause == (f"taper 10deg narrows a 5mm section too close to where it closes ({HEX_CLOSES:.4g}mm) "
                         "to reach through the body")


def test_footprint_reach_conservatively_refuses_material_the_tool_never_touches():
    """Spec §5.2: a 0.4mm wall 40mm deep under the rim of an r=5 hole in a
    3mm plate sets the reach through everything (43mm, past where 10deg
    closes, 28.36mm), though the narrowing tool (r=4.47 at the plate's
    bottom) never reaches it: refused. The blind cut to the depth needed
    builds, and so does the through cut to its wall (2026-10-27: the
    rays inside the section meet the plate alone)."""

    class Rim(Part):
        depth = None
        until = "all"

        def build(self):
            self.plate = Box(60 * mm, 60 * mm, 3 * mm)
            self.wall = Box(0.4 * mm, 20 * mm, 40 * mm).on(self.plate.bottom, offset=(4.8 * mm, 0 * mm))
            self.hole = Extrude(Sketch.circle(5 * mm).on(self.plate.top), self.depth, taper=10 * deg, cut=True,
                                until=self.until)

    class RimBlind(Rim):
        depth, until = 10 * mm, None

    class RimWall(Rim):
        until = None

    with pytest.raises(KernelOpError) as exc:
        evaluate(Rim())
    assert exc.value.cause == "taper 10deg closes a 10mm section 28.36mm from its start; a through cut needs 43mm"
    built = evaluate(RimBlind())
    assert volume(built.body.shape) == pytest.approx(60 * 60 * 3 + 0.4 * 20 * 40 - cone_frustum(5, 3, 10), rel=1e-9)
    assert volume(evaluate(RimWall()).body.shape) == pytest.approx(volume(built.body.shape), rel=1e-9)


def test_an_untapered_through_cut_from_a_far_datum_builds():
    """An untapered through tool reaches from its sketch plane to the
    body's far side and 1mm past it: from a datum 100mm above a 20mm
    block (more than the block's bounds diagonal + 2mm, 36.6mm, which the
    tool once was, so it ended inside the block and was refused) the hole
    goes through, leaving no `end` face."""

    class Far(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 20 * mm)
            self.above = Datum.offset(self.base.top, 100 * mm)
            self.hole = Extrude(Sketch.circle(3 * mm).on(self.above), cut=True)

    built = evaluate(Far())
    body = built.body
    assert is_valid(body.shape)
    assert volume(body.shape) == pytest.approx(20 ** 3 - math.pi * 9 * 20, rel=1e-12)
    tags = {str(t) for ts in body.table.faces.values() for t in ts}
    assert "far.hole.side" in tags
    assert not any(t.startswith("far.hole.end") for t in tags)
    z = [centroid(f)[2] for f in faces_of(body.shape) if is_planar(f)]
    assert min(z) == pytest.approx(0, abs=1e-9)  # the bottom, pierced: two circular edges on it
    bottom = next(f for f in faces_of(body.shape) if is_planar(f) and abs(centroid(f)[2]) < 1e-9)
    assert sum(BRepAdaptor_Curve(e).GetType() == GeomAbs_Circle for e in edges_of(bottom)) >= 1


def test_a_narrowing_through_cut_from_a_far_datum_builds():
    """A narrowing tool reaches the far side of the material under its
    footprint, found in the straight prism of the sketch from its plane:
    that prism reaches past the body's far side too (it was the body's
    bounds diagonal + 2mm long, and from 100mm above found nothing, so the
    tool was 1mm long and the cut `no-effect`). r8 narrowing 3deg is r2.29
    at the block's bottom, 120mm down."""

    class FarTapered(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 20 * mm)
            self.above = Datum.offset(self.base.top, 100 * mm)
            self.hole = Extrude(Sketch.circle(8 * mm).on(self.above), cut=True, taper=3 * deg)

    body = evaluate(FarTapered()).body
    t = math.tan(math.radians(3))
    assert volume(body.shape) == pytest.approx(20 ** 3 - cone_frustum(8 - 100 * t, 20, 3), rel=1e-9)
    tags = {str(tag) for ts in body.table.faces.values() for tag in ts}
    assert not any(tag.startswith("far_tapered.hole.end") for tag in tags)


def test_an_untapered_through_tool_that_stops_short_is_still_refused(monkeypatch):
    """The end-face post-check stays: a through tool that ends inside the
    body (here forced 5mm short) is `feature-failed`, never kept."""
    from aicad.kernel import ops

    monkeypatch.setattr(ops, "_untapered_length", lambda target, face, depth: 20.0)

    class Short(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 20 * mm)
            self.above = Datum.offset(self.base.top, 5 * mm)
            self.hole = Extrude(Sketch.circle(3 * mm).on(self.above), cut=True, until="all")

    with pytest.raises(KernelOpError) as exc:
        evaluate(Short())
    assert (exc.value.code, exc.value.path) == ("feature-failed", "short.hole")
    assert exc.value.cause == ("the tool stops short of the far side of the material it cuts, leaving its end face inside the "
                         'body: give a depth=, or until="all" to cut through everything')


@pytest.mark.parametrize("taper", [-2, 0.5, 2, 10])
@pytest.mark.parametrize("lobes, high", [(5, 2.5), (12, 1.0)])
def test_a_lobed_outline_tapers(lobes, high, taper):
    """#257: a knob's Fourier outline: its far edge's fit missed, so the sides did not close. Held to the outline's own
    offsets: a region moved in by d everywhere loses L·d - pi·d²."""
    class Knob(Part):
        def build(self):
            self.body = Extrude(Sketch.fourier(16 * mm, cos={lobes: high * mm}), 6 * mm, taper=taper * deg)

    result = build(Knob(), checks=False)
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    turn = np.linspace(0, 2 * math.pi, 20001)
    r = 16 + high * np.cos(lobes * turn)
    x, y = r * np.cos(turn), r * np.sin(turn)
    region = 0.5 * abs(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))
    length = np.sum(np.hypot(np.diff(x), np.diff(y)))
    d = 6 * math.tan(math.radians(taper))
    assert exact_volume(result.built.body.shape) == pytest.approx(6 * (region - length * d / 2 + math.pi * d * d / 3), rel=2e-4)
