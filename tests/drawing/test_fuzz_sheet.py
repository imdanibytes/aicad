"""M9 fuzz (spec §16): the chosen scale is the largest of ISO 5455's list that fits the chosen sheet, no larger
scale fits it, and the laid-out views fit its drawing area."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.drawing import sheet
from aicad.drawing.model import Seg, View2D
from aicad.drawing.sheet import Item
from aicad.errors import AicadError

dim = st.floats(1, 3000)


@given(dim, dim, dim, st.sampled_from(["first", "third"]), st.floats(0, 15))
def test_the_scale_is_the_largest_that_fits(x, y, z, projection, band):
    def v(name, w, h):
        return View2D.of(name, [Seg((0.0, 0.0), (w, h))])

    s = sheet.slots(projection)
    items = [Item("front", v("front", x, z), s["front"], band=band), Item("top", v("top", x, y), s["top"], band=band),
             Item("iso", v("iso", x * 0.8, y * 0.6), None, band=band, label="Iso")]
    size_at = sheet.laid_out_size(items, projection)
    try:
        name, portrait, sc = sheet.choose(size_at)
    except AicadError as e:  # too big even for A2 at 1:50
        assert e.code == "bad-drawing-args"
        assert sheet._fit(size_at, "A2", sheet.SCALES[-1]) is None
        return
    w, h = size_at(sheet.scale_value(sc))
    ax0, ay0, ax1, ay1 = sheet.drawing_area(name, portrait)
    assert w <= ax1 - ax0 + 1e-6 and h <= ay1 - ay0 + 1e-6
    i = sheet.SCALES.index(sc)
    assert all(sheet._fit(size_at, name, t) is None for t in sheet.SCALES[:i])
    if name != "A4":  # a smaller sheet held nothing at 1:5 or larger
        smaller = sheet.ORDER[:sheet.ORDER.index(name)]
        for n in smaller:
            assert all(sheet._fit(size_at, n, t) is None for t in sheet.SCALES[:sheet.SCALES.index(sheet.WIN_AT) + 1])
