"""M9 fuzz (spec §16, Principle 3): the SVG, PDF and PNG bytes of a sheet do not depend on its primitives' order: a
shuffled, reversed or duplicated list of random lines, texts (WinAnsi, symbols and characters the PNG's font
lacks), symbols and hatches, in a view and in the frame, gives the same bytes in every writer."""
from hypothesis import given, settings
from hypothesis import strategies as st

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
from aicad.drawing.pdf import write_pdf
from aicad.drawing.png import write_png
from aicad.drawing.svg import write_svg

coord = st.floats(0, 290, allow_nan=False).map(lambda x: round(x, 3))
point = st.tuples(coord, coord)
kind = st.sampled_from(KINDS)
seg = st.builds(Seg, point, point, kind).filter(lambda s: s.a != s.b)
arc = st.builds(lambda c, r, a0, sweep, k: Arc(c, r, a0, a0 + sweep, k), point, st.floats(0.5, 60).map(
    lambda x: round(x, 3)), st.floats(0, 360).map(lambda x: round(x, 3)), st.floats(1, 360).map(
    lambda x: round(x, 3)), kind)
poly = st.builds(Poly, st.lists(point, min_size=2, max_size=5).map(tuple), kind)
text = st.builds(Text, point, st.text(alphabet="AZaz09 .:-+×Ø±°–⌀⌴⌵↧□é()\\", min_size=1, max_size=12),
                 st.sampled_from([2.5, 3.5]), st.sampled_from(["start", "middle", "end"]),
                 st.sampled_from([0.0, 90.0, 30.0]))
symbol = st.builds(Symbol, st.sampled_from(["diameter", "depth", "first-angle", "third-angle"]), point,
                   st.sampled_from([2.5, 3.5]))
hatch = st.builds(lambda x, y, w, h, a: Hatch((((x, y), (x + w, y), (x + w, y + h), (x, y + h)),), a),
                  coord, coord, st.floats(5, 40), st.floats(5, 40), st.sampled_from([45.0, 135.0]))
prims = st.lists(st.one_of(seg, arc, poly, text, symbol, hatch), min_size=1, max_size=14)


def _sheet(view, frame):
    return Sheet("A4", 297.0, 210.0, "1:1", (PlacedView("front", "", (0.0, 0.0), 1.0, tuple(view), None),),
                 tuple(frame))


@settings(deadline=None)
@given(prims, prims, st.randoms(use_true_random=False))
def test_writer_bytes_do_not_depend_on_the_order(view, frame, rnd):
    a = _sheet(view, frame)
    v2, f2 = list(view) + view[: len(view) // 2], list(frame)[::-1]
    rnd.shuffle(v2)
    rnd.shuffle(f2)
    b = _sheet(v2, f2)
    assert write_svg(a) == write_svg(b)
    assert write_pdf([a]) == write_pdf([b])
    assert write_png(a, width=300) == write_png(b, width=300)
