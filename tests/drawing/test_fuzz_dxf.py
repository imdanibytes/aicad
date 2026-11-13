"""M9 fuzz (spec §16, Principle 3) for the DXF writer: a shuffled, reversed or duplicated list of random lines, texts,
symbols and hatches, in views at a random sheet scale and in the frame, gives the same bytes; every file reads back
in ezdxf with no audit errors; and the plan view's (0, 0) lands on the DXF's (0, 0) at 1:1 wherever it sat on the
sheet."""
import io

import ezdxf
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.drawing.dxf import write_dxf
from aicad.drawing.model import (
    KINDS,
    Arc,
    Hatch,
    PlacedView,
    Poly,
    Seg,
    Sheet,
    Symbol,
    Text,
)
from aicad.drawing.sheet import SCALES, scale_text, scale_value

coord = st.floats(0, 290, allow_nan=False).map(lambda x: round(x, 3))
point = st.tuples(coord, coord)
kind = st.sampled_from(KINDS)
seg = st.builds(Seg, point, point, kind).filter(lambda s: s.a != s.b)
arc = st.builds(lambda c, r, a0, sweep, k: Arc(c, r, a0, a0 + sweep, k), point, st.floats(0.5, 60).map(
    lambda x: round(x, 3)), st.floats(0, 360).map(lambda x: round(x, 3)), st.floats(1, 360).map(
    lambda x: round(x, 3)), kind)
poly = st.builds(Poly, st.lists(point, min_size=2, max_size=5).map(tuple), kind)
text = st.builds(Text, point, st.text(alphabet="AZaz09 .:-+×Ø±°–⌀⌴⌵↧□é()%\\\n", min_size=1, max_size=12),
                 st.sampled_from([2.5, 3.5]), st.sampled_from(["start", "middle", "end"]),
                 st.sampled_from([0.0, 90.0, 30.0]), st.sampled_from(["text", "dims"]))
symbol = st.builds(Symbol, st.sampled_from(["diameter", "depth", "first-angle", "third-angle"]), point,
                   st.sampled_from([2.5, 3.5]))
hatch = st.builds(lambda x, y, w, h, a: Hatch((((x, y), (x + w, y), (x + w, y + h), (x, y + h)),), a),
                  coord, coord, st.floats(5, 40), st.floats(5, 40), st.sampled_from([45.0, 135.0]))
prims = st.lists(st.one_of(seg, arc, poly, text, symbol, hatch), min_size=1, max_size=14)
scale = st.sampled_from([s for s in SCALES if scale_value(s) <= 2])


def _sheet(s, top, front, frame, origin):
    k = scale_value(s)
    views = (PlacedView("front", "", (origin[0], origin[1] + 40.0), k, tuple(front), None),
             PlacedView("top", "", origin, k, tuple(top), None))
    return Sheet("A4", 297.0, 210.0, scale_text(s), views, tuple(frame))


def _audit(text):
    doc = ezdxf.read(io.StringIO(text))
    assert not doc.audit().has_errors
    return doc


@settings(deadline=None)
@given(scale, prims, prims, prims, point, st.booleans(), st.randoms(use_true_random=False))
def test_dxf_bytes_do_not_depend_on_the_order(s, top, front, frame, origin, with_frame, rnd):
    a = _sheet(s, top, front, frame, origin)
    t2, f2, fr2 = list(top) + top[: len(top) // 2], list(front)[::-1], list(frame)
    for x in (t2, f2, fr2):
        rnd.shuffle(x)
    b = _sheet(s, t2, f2, fr2, origin)
    text = write_dxf(a, frame=with_frame)
    assert text == write_dxf(b, frame=with_frame) and text.isascii()
    _audit(text)


@settings(deadline=None)
@given(scale, point, st.floats(1, 100).map(lambda x: round(x, 3)))
def test_the_plan_view_origin_is_the_dxf_origin(s, origin, length):
    k = scale_value(s)
    top = [Seg(origin, (origin[0] + length * k, origin[1]))]
    doc = _audit(write_dxf(_sheet(s, top, top, (), origin), views=["top"]))
    line = doc.modelspace().query("LINE").first
    got = sorted([tuple(line.dxf.start)[:2], tuple(line.dxf.end)[:2]])
    assert abs(got[0][0]) < 1e-5 and abs(got[0][1]) < 1e-5
    assert abs(got[1][0] - length) < 1e-6 / k + 1e-9 and abs(got[1][1]) < 1e-5
