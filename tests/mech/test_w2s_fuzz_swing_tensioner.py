"""Property-based fuzz of a pivoting tensioner (#58.2, W2 spec §2.6): two 20T GT2 pulleys 100mm apart in a closed
loop, the second turned on a random eccentric `e` (its pivot `e` toward the first, then turned `phase` about it) over
a random range through 0. The oracle: the loop's path is 2C + 40mm (C the centre distance), so belt_ok's length rule
names the path's least and greatest over the swing as the closed form's over the whole swing (read densely: an
eccentric's turning point between two of the rule's `SWING_SAMPLES` samples included), and the take-up the tensioner rule reads is their difference: never more than twice the chord the wheel
moves through, and none where the wheel turns about its own axis.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_SWING_TENSIONER` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_w2s_fuzz_swing_tensioner.py --hypothesis-profile=fuzz
"""
import math
import os
import re

from hypothesis import Phase, example, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import Pulley
from aicad.kits.mech.kernel.belt_measured import SWING_SAMPLES

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_SWING_TENSIONER", "60"))
CENTRE = 100.0


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


class Pivot(Part):
    def build(self):
        self.block = Box(8 * mm, 8 * mm, 4 * mm).at(0 * mm, 0 * mm, -30 * mm)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("axis", self.axis_frame)


def rig(e: float, phase: float, lo: float, hi: float):
    """The loop, its eccentric's pivot `e` from the second pulley's axis at `phase` deg off the line to the first."""
    px = CENTRE - e * math.cos(math.radians(phase))
    py = -e * math.sin(math.radians(phase))

    class Eccentric(Assembly):
        def build(self):
            self.a = Pulley(20)
            self.b = Pulley(20).at(CENTRE * mm, 0 * mm, 0 * mm)
            self.pivot = Pivot().at(px * mm, py * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True,
                                  tensioner=mech.Swing(self.b, about=self.pivot.axis, range=(lo * deg, hi * deg),
                                                       at=0 * deg))

        def checks(self):
            yield from mech.belt_ok(self.belt)

    return Eccentric(), (px, py)


def path(t: float, pivot: tuple) -> float:
    """The loop with the wheel turned `t` deg about `pivot` from (CENTRE, 0)."""
    c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
    dx, dy = CENTRE - pivot[0], -pivot[1]
    return 2 * math.hypot(pivot[0] + c * dx - s * dy, pivot[1] + s * dx + c * dy) + 40.0


@examples(4)
@given(st.floats(0.0, 4.0), st.floats(-180, 180), st.floats(-120, -1), st.floats(1, 120))
@example(1.0, 45.0, -100.0, 1.0)  # its shortest between two of 13 samples: the take-up read 0.5% short
def test_the_take_up_is_the_loops_change_over_the_swing(e, phase, lo, hi):
    assembly, pivot = rig(e, phase, lo, hi)
    checks = {c.name.split(": ")[-1]: c for c in build(assembly).checks if c.name.startswith("belt_ok")}
    # the path's true least and greatest over the whole swing (the closed form read densely), not its samples': the
    # rule refines its SWING_SAMPLES samples to SWING_TOL of the range
    dense = 20 * SWING_SAMPLES * 12
    lengths = [path(lo + (hi - lo) * k / dense, pivot) for k in range(dense + 1)]
    least, most = min(lengths), max(lengths)
    found = re.search(r"the path ([\d.]+) to ([\d.]+)mm over its range", checks["length"].message)
    if found:  # a stock loop in reach: the path's range named
        # as printed, to 4 figures: within half a unit of the 4th (0.05mm on a 240mm loop)
        assert abs(float(found.group(1)) - least) <= 0.05 + 1e-6 and abs(float(found.group(2)) - most) <= 0.05 + 1e-6
    taken = re.search(r"its range takes up ([\d.e+-]+)mm of belt", checks["tensioner"].message)
    assert taken, checks["tensioner"].message
    assert abs(float(taken.group(1)) - (most - least)) <= 0.005 * (most - least) + 1e-9  # 3 figures, or noise
    chord = 2 * e * math.sin(math.radians(hi - lo) / 2) if hi - lo < 180 else 2 * e
    assert most - least <= 2 * chord + 1e-9
