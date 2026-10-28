"""Fuzz the split housing bored together (plan rev 2 item 10): for any bore diameter, any height of the bar about the
split and either way along the housing, the base's and the cap's halves together are the whole cylinder (one bar
cut both), and `mech.split_bores` passes exactly when the split runs through the bar's axis, naming how far off it
passes otherwise. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math
import re

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.kernel.split_bores import halves
from aicad.kits import mech
from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")
SPLIT = 25.0


class Base(Part):
    def build(self):
        self.body = Box(90 * mm, 40 * mm, SPLIT * mm)


class Cap(Part):
    def build(self):
        self.body = Box(90 * mm, 40 * mm, 25 * mm)


def housing(d: float, off: float, along: str):
    a, b = ((-50.0, 0.0), (50.0, 0.0)) if along == "x" else ((0.0, -25.0), (0.0, 25.0))

    class Plummer(Assembly):
        def build(self):
            self.base = Base()
            self.cap = Cap().at(0 * mm, 0 * mm, SPLIT * mm)
            self.seat = mech.split_bore(self.base, self.cap, start=(a[0] * mm, a[1] * mm, (SPLIT + off) * mm),
                                        end=(b[0] * mm, b[1] * mm, (SPLIT + off) * mm), d=d * mm)

        def checks(self):
            yield from mech.split_bores(self)

    return Plummer(), a, b


@settings(deadline=None, max_examples=10)
@given(st.floats(6, 30), st.one_of(st.just(0.0), st.floats(-0.6, 0.6)), st.sampled_from(("x", "y")))
def test_the_halves_make_the_whole_bore_and_the_check_reads_the_split(d, k, along):
    off = k * d / 2
    part, a, b = housing(d, off, along)
    r = build(part, CNC)
    assert r.built is not None, [x.message for x in r.diagnostics if x.level == "error"]
    start = (a[0], a[1], SPLIT + off)
    direction = (1.0, 0.0, 0.0) if along == "x" else (0.0, 1.0, 0.0)
    got = [halves(r.built.children[n], start, direction, d / 2) for n in ("base", "cap")]
    assert abs(sum(h.turn for h in got) - 2 * math.pi) < 1e-6, got
    [c] = [c for c in r.checks if c.name.startswith("split bore")]
    if abs(off) < 1e-9:
        assert c.passed, c.message
    elif abs(off) > 0.05:
        assert not c.passed, c.message
        m = re.search(r"passes ([\d.]+)mm off", c.message)
        assert m and abs(float(m[1]) - abs(off)) < 1e-3 * max(1.0, abs(off)) + 2e-3, (c.message, off)
