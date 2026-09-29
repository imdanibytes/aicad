"""Fuzzing `Extrude(taper=)` through the DSL (M2b Task 2; spec §3.4, §5.5,
§8.8 "start / end / side[key]", taper): random sketch kinds, sizes, depths,
tapers in [-30deg, 30deg] and turns, add and blind cut. Each case either
fails `feature-failed` because the taper closes the section, its message
naming where (`inradius / tan(taper)`, computed here from the sketch's
sizes), or builds one valid solid with every face tagged, whose volume
for a rect or circle is the closed form (a prismatoid, a cone frustum).

Oracles are written here, never taken from `sweeps`, `explain` or
`evaluate` (the M2a review, finding 6)."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import Box, Extrude, Part, Sketch, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_planar, is_valid, plane_normal, solids_of, volume
from aicad.kernel.tagged import KernelOpError
from tests.kernel.invariants import assert_all_faces_tagged

BLOCK = (200.0, 200.0, 100.0)


def _sketch(kind, a, b):
    """A sketch of `kind` from two sizes, and its inradius (the half-width
    at which an inward taper closes it) from those sizes."""
    lo, hi = min(a, b), max(a, b)
    if kind == "rect":
        return Sketch.rect(a * mm, b * mm), lo / 2
    if kind == "circle":
        return Sketch.circle(a * mm), a
    if kind == "slot":
        if hi - lo < 0.1:
            hi = lo + 0.1
        return Sketch.slot(hi * mm, lo * mm), lo / 2
    if kind == "hexagon":
        return Sketch.polygon(6, across_flats=a * mm), a / 2
    if hi - lo < 0.1:
        hi = lo + 0.1
    return Sketch.d_shape(hi * mm, lo * mm), lo / 2


def _volume(kind, a, b, depth, taper):
    """The closed-form volume of a tapered rect (the integral of its
    shrinking section) or circle (a cone frustum); None for other kinds."""
    t = math.tan(math.radians(taper))
    if kind == "rect":
        return a * b * depth - (a + b) * t * depth ** 2 + (4 / 3) * t * t * depth ** 3
    if kind == "circle":
        r2 = a - depth * t
        return math.pi * depth / 3 * (a * a + a * r2 + r2 * r2)
    return None


def _part(sketch, depth, taper, turn, cut):
    class Tapered(Part):
        def build(self):
            if cut:
                self.block = Box(BLOCK[0] * mm, BLOCK[1] * mm, BLOCK[2] * mm)
                placed = sketch.on(self.block.top, turn=turn * deg)
            else:
                placed = sketch.at(0 * mm, 0 * mm, turn=turn * deg)
            self.f = Extrude(placed, depth * mm, taper=taper * deg, cut=cut)

    return Tapered()


cases = st.tuples(
    st.sampled_from(["rect", "circle", "slot", "hexagon", "d_shape"]),
    st.floats(1, 40), st.floats(1, 40),  # sizes, mm
    st.floats(0.5, 80),  # depth, mm (below the block's 100)
    st.one_of(st.just(0.0), st.floats(-30, 30)),  # taper, deg
    st.floats(0, 360),  # turn, deg
    st.booleans(),  # cut
)


def _off_boundary(ok: bool) -> None:
    assert ok, "an example on the closing boundary itself"


def check(kind, a, b, depth, taper, turn, cut, off_boundary=_off_boundary):
    sketch, inradius = _sketch(kind, a, b)
    t = math.tan(math.radians(taper))
    closes = (inradius / t if t > 0 else math.inf) if taper > 0 else None
    if closes is not None and math.isfinite(closes):
        off_boundary(abs(depth - closes) > 1e-6 * closes)  # the boundary itself is rounding either way
    p = _part(sketch, depth, taper, turn, cut)
    if closes is not None and depth > closes:
        with pytest.raises(KernelOpError) as exc:
            evaluate(p)
        err = exc.value
        assert err.code == "feature-failed", err.message
        assert f"closes a {2 * inradius:.4g}mm section {closes:.4g}mm from its start" in err.message, err.message
        assert err.cause == err.message
        return
    if taper != 0 and abs(math.radians(taper)) <= 1e-4:  # below DraftAngle's smallest angle: refused, not built straight
        with pytest.raises(KernelOpError, match=r"too small for the kernel to tilt a face") as exc:
            evaluate(p)
        assert exc.value.code == "feature-failed"
        return
    ratio = 1 - depth * math.tan(math.radians(taper)) / inradius  # end half-width / start half-width
    if ratio < 1 / 19 or ratio > 19:
        # OCCT's DraftAngle cannot follow a section that shrinks below ~1/21 of its start
        # (a circle) or grows past ~21 times it (a slot; a circle cut) (measured, M2b Task 2):
        # it may build, or be refused with that cause, naming where the taper closes
        try:
            built = evaluate(p)
        except KernelOpError as err:
            assert err.code == "feature-failed"
            if ratio < 1:
                assert f"too close to where it closes ({closes:.4g}mm)" in err.message, err.message
            else:
                assert "too far for the kernel's draft" in err.message, err.message
            return
    else:
        built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    feature = p.f
    expected = _volume(kind, a, b, depth, taper)
    got = BLOCK[0] * BLOCK[1] * BLOCK[2] - volume(body.shape) if cut else volume(body.shape)
    if expected is not None:
        assert got == pytest.approx(expected, rel=1e-7), (got, expected)
    # every side's normal leans toward n (+z) by the taper: sin(taper) along it, add and cut alike
    s = math.sin(math.radians(taper))
    for key in feature.sketch.keys or [None]:
        ref = feature.side if key is None else feature.side[key]
        for face_key in built.faces(ref):
            if is_planar(face_key.face):
                assert plane_normal(face_key.face)[2] == pytest.approx(s, abs=1e-7), (key, plane_normal(face_key.face))


@given(cases)
def test_random_tapered_extrudes_close_or_build_the_closed_form(case):
    check(*case, off_boundary=assume)


@pytest.mark.parametrize("case", [
    ("rect", 40, 60, 150, 10, 0, False),  # the §5.5 example: closes at 113.4mm
    ("rect", 40, 60, 113, 10, 30, False),  # just open
    ("circle", 3, 3, 16.9, 10, 45, True),  # a cut closing at 17.01mm: too narrow at the floor to build
    ("circle", 3, 3, 16, 10, 45, True),  # 1mm short of closing: builds
    ("circle", 3, 3, 17.1, 10, 45, True),  # and just closed
    ("slot", 20, 6, 5, 30, 90, False),  # closes at 5.196mm, just open
    ("hexagon", 10, 10, 10, -30, 15, True),  # widening, never closes
    ("rect", 10, 10, 5, 0.00390625, 0, False),  # below DraftAngle's smallest angle: refused
    ("circle", 1, 1, 75, -15, 0, True),  # a cut widening 21.1 times: too far for the draft
    ("rect", 1, 1, 1, 5e-324, 0, False),  # a taper whose tangent underflows: refused as too small
    ("d_shape", 10, 8, 20, 12, 200, False),  # closes at 18.82mm
])
def test_tapered_extrude_examples(case):
    check(*case)
