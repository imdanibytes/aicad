"""Fuzz `parts-overlap` (`kernel.overlaps`) on two boxes, one moved by a random offset: it warns exactly when the
boxes overlap by more than `TOUCH` on every axis and by more than `MIN_VOLUME`, and then measures the overlap written
out (the product of the three overlaps). `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.kernel.overlaps import MIN_VOLUME, TOUCH
from aicad.profile import Profile

SIZE = (20.0, 12.0, 6.0)
BAND = 0.002  # mm: offsets this near a line are not judged


class Block(Part):
    process = "none"

    def build(self):
        self.body = Box(SIZE[0] * mm, SIZE[1] * mm, SIZE[2] * mm)


@settings(deadline=None)
@given(st.floats(-22, 22), st.floats(-14, 14), st.floats(-8, 8))
def test_it_warns_exactly_where_the_boxes_overlap(dx, dy, dz):
    depths = [s - abs(d) for s, d in zip(SIZE, (dx, dy, dz))]
    assume(all(abs(depth - TOUCH) > BAND and abs(depth) > BAND for depth in depths))
    volume = depths[0] * depths[1] * depths[2]
    assume(not all(depth > 0 for depth in depths) or abs(volume - MIN_VOLUME) > 1e-4)

    class Pair(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(dx * mm, dy * mm, dz * mm)

    found = [d for d in build(Pair(), profile=Profile(process="none")).diagnostics if d.code == "parts-overlap"]
    if all(depth > TOUCH for depth in depths) and volume > MIN_VOLUME:
        [d] = found
        assert abs(d.measured.value - volume) < 1e-6 * max(1.0, volume), (d.measured, volume)
    else:
        assert found == [], [d.message for d in found]
