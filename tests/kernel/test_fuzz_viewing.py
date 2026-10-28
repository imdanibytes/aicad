"""Fuzz viewing round two's invariants (`ci` and `fuzz` profiles, `--hypothesis-profile=fuzz` for the long run): a GIF
decodes to the frames it was given (one palette, each frame only where it changed); the colour scale runs from its
first stop to its last, NaN left NaN; a point is inside a rectangle's outline exactly when it is; a point placed along
a straight leaf reads back its fraction and offset; the camera path's directions are unit and its up square to them
(an orbit's never along them), and the great circle's ends are its ends; a param sweep reads back as written."""
import math
from io import BytesIO

import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st
from PIL import Image, ImageSequence

from aicad.kernel.animate import _cameras, _gif, _slerp, parse_sweep
from aicad.kernel.fields import SCALE, along, colour_scale, inside

COORD = st.floats(-100, 100, allow_nan=False)


@st.composite
def frames(draw):
    w, h = draw(st.integers(2, 12)), draw(st.integers(2, 10))
    level = st.integers(0, 4).map(lambda k: min(255, 64 * k))  # colours well apart: the palette keeps each exactly
    colours = draw(st.lists(st.tuples(level, level, level), min_size=1, max_size=12, unique=True))
    n = draw(st.integers(1, 5))
    out = []
    for _ in range(n):
        idx = draw(st.lists(st.integers(0, len(colours) - 1), min_size=w * h, max_size=w * h))
        out.append(Image.fromarray(np.array([colours[i] for i in idx], dtype=np.uint8).reshape(h, w, 3), "RGB"))
    return out


@given(frames())
def test_a_gif_decodes_to_its_frames(images):
    data = _gif(images, 80)
    got = []
    for f in ImageSequence.Iterator(Image.open(BytesIO(data))):  # Pillow merges two equal frames into a longer one
        got += [f.convert("RGB").tobytes()] * round(f.info["duration"] / 80)
    assert got == [im.tobytes() for im in images]


@given(st.lists(st.one_of(st.floats(-2, 3, allow_nan=False), st.just(float("nan"))), min_size=1, max_size=20))
def test_the_colour_scale(ts):
    got = colour_scale(np.array(ts))
    for t, c in zip(ts, got):
        if math.isnan(t):
            assert np.isnan(c).all()
        elif t <= 0:
            assert np.allclose(c, SCALE[0])
        elif t >= 1:
            assert np.allclose(c, SCALE[-1])
        else:
            assert np.all(c >= 0) and np.all(c <= 255)


@given(COORD, COORD, st.floats(1, 50), st.floats(1, 50), st.lists(st.tuples(COORD, COORD), min_size=1, max_size=20))
def test_inside_a_rectangle(x0, y0, w, h, points):
    rect = np.array([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)])
    segs = np.stack([rect, np.roll(rect, -1, axis=0)], axis=1)
    pts = np.array(points, dtype=float)
    margin = np.minimum.reduce([np.abs(pts[:, 0] - x0), np.abs(pts[:, 0] - x0 - w), np.abs(pts[:, 1] - y0),
                                np.abs(pts[:, 1] - y0 - h)])
    keep = margin > 1e-3
    assume(keep.any())
    pts = pts[keep]
    got = inside(pts, segs, 0.0)
    want = (pts[:, 0] > x0) & (pts[:, 0] < x0 + w) & (pts[:, 1] > y0) & (pts[:, 1] < y0 + h)
    assert (got == want).all()


@given(COORD, COORD, st.floats(0, 2 * math.pi), st.floats(1, 80), st.integers(2, 13),
       st.floats(0, 1), st.floats(-5, 5))
def test_along_a_straight_leaf(x0, y0, angle, length, n, s, offset):
    u = np.array([math.cos(angle), math.sin(angle)])
    left = np.array([-u[1], u[0]])
    line = np.array([(x0, y0) + u * length * k / (n - 1) for k in range(n)])
    p = np.array([(x0, y0) + u * length * s + left * offset])
    got_s, got_off, k, f = along(p, line)
    assert got_s[0] == np.float64(got_s[0])
    assert abs(got_s[0] - s) < 1e-6 and abs(got_off[0] - offset) < 1e-6
    assert 0 <= f[0] <= 1 and 0 <= k[0] < n - 1


UNIT = st.tuples(*[st.floats(-1, 1, allow_nan=False)] * 3).filter(lambda v: sum(c * c for c in v) > 0.01).map(
    lambda v: np.array(v) / np.linalg.norm(v))


@given(UNIT, UNIT, st.floats(0, 1))
def test_the_great_circle(a, b, f):
    got = _slerp(a, b, f)
    assert abs(np.linalg.norm(got) - 1) < 1e-9
    assert np.allclose(_slerp(a, b, 0.0), a)
    if a @ b > -1 + 1e-6:
        assert np.allclose(_slerp(a, b, 1.0), b, atol=1e-6)


@given(st.sampled_from(["orbit", "iso,front,top", "top,bottom", "front,back,left", "iso,from+x-y-z"]),
       st.sampled_from(["iso", "front", "top", "from+x-y+z"]), st.integers(2, 40))
def test_the_camera_path(path, view, count):
    names = ["orbit"] if path == "orbit" else path.split(",")
    for d, up in _cameras(names, view, count):
        d, up = np.array(d), np.array(up)
        assert abs(np.linalg.norm(d) - 1) < 1e-9 and abs(np.linalg.norm(up) - 1) < 1e-9
        assert abs(d @ up) < (0.99 if path == "orbit" else 1e-9)  # an orbit keeps its view's up (z), never along d


@given(st.from_regex(r"[a-z_][a-z0-9_]{0,8}", fullmatch=True), st.floats(-1e3, 1e3, allow_nan=False),
       st.floats(-1e3, 1e3, allow_nan=False), st.sampled_from(["mm", "deg", ""]))
def test_a_sweep_reads_back(name, lo, hi, unit):
    assert parse_sweep(f"{name}={lo!r}{unit}:{hi!r}{unit}") == (name, lo, hi, unit)
