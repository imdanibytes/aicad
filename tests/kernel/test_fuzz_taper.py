"""Fuzzing `Extrude(taper=)` through the DSL (M2b Task 2; spec §3.4, §5.5,
§8.8 "start / end / side[key]", taper): random sketch kinds, sizes, depths,
tapers in [-30deg, 30deg] and turns, add and blind cut. Each case either
fails `feature-failed` because the taper closes the section, its message
naming where (`inradius / tan(taper)`, computed here from the sketch's
sizes), or builds one valid solid with every face tagged, whose volume
is the closed form: the integral of the section's area with every side
moved in by the taper (a prismatoid, a cone frustum, Steiner's formula
for a slot, a hexagon's apothem squared, a D shape's circle less a
segment, the last integrated numerically).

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
from tests.kernel import fuzz_isolation
from tests.kernel.fuzz_isolation import note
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


def _adaptive_simpson(f, a, b, tol=1e-13):
    """The integral of `f` over [a, b] by adaptive Simpson's rule."""
    def simpson(a, fa, b, fb):
        m = (a + b) / 2
        fm = f(m)
        return m, fm, (b - a) / 6 * (fa + 4 * fm + fb)

    def refine(a, fa, b, fb, m, fm, whole, tol, depth):
        lm, flm, left = simpson(a, fa, m, fm)
        rm, frm, right = simpson(m, fm, b, fb)
        if depth > 50 or abs(left + right - whole) <= 15 * tol:
            return left + right + (left + right - whole) / 15
        return (refine(a, fa, m, fm, lm, flm, left, tol / 2, depth + 1)
                + refine(m, fm, b, fb, rm, frm, right, tol / 2, depth + 1))

    fa, fb = f(a), f(b)
    m, fm, whole = simpson(a, fa, b, fb)
    return refine(a, fa, b, fb, m, fm, whole, tol, 0)


def _volume(kind, a, b, depth, taper):
    """The volume of the tapered section, the integral over the depth of
    its area with every side moved in `z tan(taper)`: a rect's shrinking
    rectangle; a circle's cone frustum; a slot's rectangle plus a circle
    (Steiner); a regular hexagon's `6 tan(30deg) (af/2 - d)^2`; a D
    shape's circle below its moved flat (a circle less a segment),
    integrated numerically."""
    t = math.tan(math.radians(taper))
    h = depth
    lo, hi = min(a, b), max(a, b)
    if kind == "rect":
        return a * b * h - (a + b) * t * h ** 2 + (4 / 3) * t * t * h ** 3
    if kind == "circle":
        r2 = a - h * t
        return math.pi * h / 3 * (a * a + a * r2 + r2 * r2)

    def squared(r):  # the integral of (r - t z)^2 over [0, h]
        return r * r * h - r * t * h * h + t * t * h ** 3 / 3

    if kind == "slot":
        length, width = max(hi, lo + 0.1), lo
        straight = length - width
        return straight * (width * h - t * h * h) + math.pi * squared(width / 2)
    if kind == "hexagon":
        return 6 * math.tan(math.pi / 6) * squared(a / 2)
    d, flat = max(hi, lo + 0.1), lo
    radius, level = d / 2, lo - d / 2  # the flat's v, material below it

    def area(z):
        rho, c = radius - z * t, level - z * t
        return math.pi * rho * rho - (rho * rho * math.acos(c / rho) - c * math.sqrt(rho * rho - c * c))

    return _adaptive_simpson(area, 0.0, h, tol=1e-12 * max(1.0, area(0.0) * h))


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
    if kind == "circle" and taper != 0 and abs(depth * t) <= 1e-7:  # MakeCone's two radii must differ
        with pytest.raises(KernelOpError, match=r"too little for the kernel to make a cone") as exc:
            evaluate(p)
        return
    if kind != "circle" and taper != 0 and abs(math.radians(taper)) <= 1e-4:
        # below DraftAngle's smallest angle: refused, not built straight
        with pytest.raises(KernelOpError, match=r"too small for the kernel to tilt a face") as exc:
            evaluate(p)
        assert exc.value.code == "feature-failed"
        return
    ratio = 1 - depth * t / inradius  # end width / start width
    if kind in ("slot", "d_shape") and (ratio >= 19 or ratio <= 1 / 19):
        # measured (M2b Task 2, fix round 1): DraftAngle fails a short slot widened 21 times, a
        # D shape widened about 34 times, and a nearly circular slot narrowed below 1/21;
        # refused with that cause, or built
        try:
            built = evaluate(p)
        except KernelOpError as err:
            assert err.code == "feature-failed"
            if ratio < 1:
                assert f"too close to where it closes ({closes:.4g}mm)" in err.message, err.message
            else:
                assert "the kernel's draft could not follow it" in err.message, err.message
            return
    else:
        built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    feature = p.f
    expected = _volume(kind, a, b, depth, taper)
    got = BLOCK[0] * BLOCK[1] * BLOCK[2] - volume(body.shape) if cut else volume(body.shape)
    assert got == pytest.approx(expected, rel=1e-7), (got, expected)
    # every side's normal leans toward n (+z) by the taper: sin(taper) along it, add and cut alike
    s = math.sin(math.radians(taper))
    for key in feature.sketch.keys or [None]:
        ref = feature.side if key is None else feature.side[key]
        for face_key in built.faces(ref):
            if is_planar(face_key.face):
                assert plane_normal(face_key.face)[2] == pytest.approx(s, abs=1e-7), (key, plane_normal(face_key.face))


class _OnBoundary(Exception):
    pass


def _reject_on_boundary(ok: bool) -> None:
    if not ok:
        raise _OnBoundary


def _check_off_boundary(case) -> bool:
    """`check(*case)`; False (not checked) for a case on the closing
    boundary itself. Runs in the fuzz worker, where `assume` cannot."""
    note("extrude")  # a native crash in here is not a known one (fuzz_isolation)
    try:
        check(*case, off_boundary=_reject_on_boundary)
    except _OnBoundary:
        return False
    return True


@given(cases)
def test_random_tapered_extrudes_close_or_build_the_closed_form(case):
    assume(fuzz_isolation.run(_check_off_boundary, case))  # in a worker process (fuzz_isolation)


@pytest.mark.parametrize("case", [
    ("rect", 40, 60, 150, 10, 0, False),  # the §5.5 example: closes at 113.4mm
    ("rect", 40, 60, 113, 10, 30, False),  # just open
    ("circle", 3, 3, 16.9, 10, 45, True),  # a cut closing at 17.01mm: a 0.04mm floor, an exact cone
    ("circle", 3, 3, 16, 10, 45, True),  # 1mm short of closing: builds
    ("circle", 3, 3, 17.1, 10, 45, True),  # and just closed
    ("slot", 20, 6, 5, 30, 90, False),  # closes at 5.196mm, just open
    ("hexagon", 10, 10, 10, -30, 15, True),  # widening, never closes
    ("rect", 10, 10, 5, 0.00390625, 0, False),  # below DraftAngle's smallest angle: refused
    ("circle", 1, 1, 75, -15, 0, True),  # a cut widening 21.1 times: a cone
    ("slot", 4, 2, 74.7, -15, 0, False),  # a short slot widened past 21 times: refused
    ("d_shape", 6, 4, 32, -6, 0, False),  # DraftAngle's cone fails BRepCheck alone: repaired
    ("slot", 2, 2, 28, 2, 0, False),  # a nearly circular slot (2.1 x 2mm) narrowed to 1/45: refused
    ("rect", 1, 1, 1, 5e-324, 0, False),  # a taper whose tangent underflows: refused as too small
    ("d_shape", 10, 8, 20, 12, 200, False),  # closes at 18.82mm
])
def test_tapered_extrude_examples(case):
    check(*case)
