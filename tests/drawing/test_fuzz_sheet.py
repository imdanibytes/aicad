"""M9 fuzz (spec §16, §4): the chosen sheet and scale are the first step of the rule's ladder that fits (5:1 then
2:1 on A4 for a part under 50mm, 1:1 then 1:2 on the smaller of A4 and A3, 1:5 on the smallest sheet, else A2 at the
largest scale that fits), no earlier step fits, and the laid-out views fit the chosen sheet's drawing area."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.drawing import sheet
from aicad.drawing.model import Seg, View2D
from aicad.drawing.sheet import Item
from aicad.errors import AicadError

dim = st.one_of(st.floats(1, 60), st.floats(1, 3000))


@given(dim, dim, dim, st.sampled_from(["first", "third"]), st.floats(0, 15))
def test_the_scale_is_the_first_step_that_fits(x, y, z, projection, band):
    largest = max(x, y, z)

    def v(name, w, h):
        return View2D.of(name, [Seg((0.0, 0.0), (w, h))])

    s = sheet.slots(projection)
    items = [Item("front", v("front", x, z), s["front"], band=band), Item("top", v("top", x, y), s["top"], band=band),
             Item("iso", v("iso", x * 0.8, y * 0.6), None, band=band, label="Iso")]
    size_at = sheet.laid_out_size(items, projection)
    try:
        name, portrait, sc = sheet.choose(size_at, largest=largest)
    except AicadError as e:  # too big even for A2 at 1:50
        assert e.code == "bad-drawing-args"
        assert sheet._fit(size_at, "A2", sheet.SCALES[-1]) is None
        return
    w, h = size_at(sheet.scale_value(sc))
    ax0, ay0, ax1, ay1 = sheet.drawing_area(name, portrait)
    assert w <= ax1 - ax0 + 1e-6 and h <= ay1 - ay0 + 1e-6
    small = [((5, 1), "A4"), ((2, 1), "A4")] if largest < 50 else []  # the spec's steps, written out
    steps = small + [((1, 1), "A4"), ((1, 1), "A3"), ((1, 2), "A4"), ((1, 2), "A3"),
                     ((1, 5), "A4"), ((1, 5), "A3"), ((1, 5), "A2")]
    first = next(((t, n) for t, n in steps if sheet._fit(size_at, n, t) is not None), None)
    if first is not None:  # the first step that fits wins: no earlier one fits
        assert (sc, name) == first
    else:  # none fits: A2 at the largest scale that fits it, under 1:5
        assert name == "A2" and sheet.scale_value(sc) < sheet.scale_value((1, 5))
        i = sheet.SCALES.index(sc)
        assert all(sheet._fit(size_at, name, t) is None for t in sheet.SCALES[:i])
    if largest >= sheet.ENLARGE_UNDER:
        assert sheet.scale_value(sc) <= 1  # only a small part is enlarged
